# 64-D · 前端 UI（Bridge / 主题 / 控件 / 卡组 / 战斗）

> 提交：`785168d fix(195补): ResolveEventRef 兜底 EntitySnapshot 补填基础身材，避免同包内召唤即死实体替身 0 血`
> 文件数：55　总计：1.1 MB

## 文件树

```
scenes/
  DeckManagement.tscn
  Shot.tscn
src/
  Ui/
    Battle/
      AbilityActivationToastStack.cs
      Anim.cs
      AnimQueue.cs
      BattleInfoModal.cs
      BattleScreenRoot.cs
      BattleVfxDirector.cs
      BattlefieldCanvas.cs
      BoardAnimDirector.cs
      BoardUnitWidget.cs
      DamageFloat.cs
      Ease.cs
      KeywordSvgAtlas.cs
      LeaderMedallionWidget.cs
      MatchResultOverlay.cs
      MulliganOverlay.cs
      ParticleBurst.cs
      PendingChoiceOverlay.cs
      RightCommandColumnWidget.cs
      TopLeftCardActionPanel.cs
    Bridge/
      AadSessionController.cs
      BattleSessionController.cs
      ClanDependencyScanner.cs
      DeckEditorViewModel.cs
      DiyWorkshopController.cs
      GameSessionStore.cs
    Decks/
      CardGalleryView.cs
      CreateDeckWizardModal.cs
      DeckBuilderView.cs
      DeckListView.cs
      DeckManagementRoot.cs
    Diy/
      AadAssistantPanel.cs
      AstCodeEdit.cs
      BlockTreeEditorWidget.cs
      DefineEntryDialog.cs
      DiyWorkshopView.cs
      DiyZh.cs
      PackAndPoolManagerView.cs
    Net/
      LanLobbyModal.cs
      LanRoomView.cs
      RemoteBattleClient.cs
    Theme/
      SvWbTheme.cs
    Widgets/
      AstralBackgroundCanvas.cs
      CardHoverTooltip.cs
      CardInspectorModal.cs
      CardVisualWidget.cs
      CostCurveWidget.cs
      DeckStripWidget.cs
    BattleSelectDialog.cs
    CardArtLoader.cs
    ContentPaths.cs
    DevShot.cs
    MainMenuView.cs
project.godot
```

## 文件内容

### `project.godot`

```text
; Engine configuration file.
; It's best edited using the editor UI and not directly,
; since the parameters that go here are not all obvious.
;
; Format:
;   [section] ; section goes between []
;   param=value ; assign values to parameters

config_version=5

[application]

config/name="Reshadow"
run/main_scene="res://scenes/DeckManagement.tscn"
config/features=PackedStringArray("4.7", "C#", "GL Compatibility")

[display]

window/size/viewport_width=1280
window/size/viewport_height=720
window/size/window_width_override=1280
window/size/window_height_override=720
window/stretch/mode="canvas_items"
window/stretch/aspect="expand"
# 允许高分屏按物理像素渲染：1080p/2K/4K 下不再被强行拉伸成 720p（187 号文档 专题一 ③）
window/dpi/allow_hidpi=true

[dotnet]

project/assembly_name="ShadowverseFan"

[rendering]

renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"
# 2D 多重采样抗锯齿：卡框圆角、图标边缘、棋子多边形裁剪不再起锯齿
anti_aliasing/quality/msaa_2d=2
# 默认纹理过滤改为 Linear Mipmap：大图缩到手牌/棋子时由硬件做三线性平滑采样
textures/canvas_textures/default_texture_filter=2
```

### `scenes/DeckManagement.tscn`

```ini
[gd_scene load_steps=3 format=3]

[ext_resource type="Script" path="res://src/Ui/Decks/DeckManagementRoot.cs" id="1_root"]
[ext_resource type="Script" path="res://src/Ui/DevShot.cs" id="2_shot"]

[node name="DeckManagementRoot" type="Control"]
layout_mode = 3
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2
script = ExtResource("1_root")

[node name="DevShot" type="Node" parent="."]
script = ExtResource("2_shot")
```

### `scenes/Shot.tscn`

```ini
[gd_scene load_steps=3 format=3]

[ext_resource type="Script" path="res://src/Ui/Decks/DeckManagementRoot.cs" id="1_root"]
[ext_resource type="Script" path="res://src/Ui/DevShot.cs" id="2_shot"]

[node name="ShotRoot" type="Control"]
layout_mode = 3
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2

[node name="DeckManagementRoot" type="Control" parent="."]
layout_mode = 1
anchors_preset = 15
anchor_right = 1.0
anchor_bottom = 1.0
grow_horizontal = 2
grow_vertical = 2
script = ExtResource("1_root")

[node name="DevShot" type="Node" parent="."]
script = ExtResource("2_shot")
```

### `src/Ui/Battle/AbilityActivationToastStack.cs`

```csharp
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 画面左下角（纹章/信仰区正上方）的效果发动实时日志栈。
public partial class AbilityActivationToastStack : Control
{
    private BattleSessionController _ctrl;
    private VBoxContainer _stack;

    public void Setup(BattleSessionController ctrl)
    {
        _ctrl = ctrl;
        MouseFilter = MouseFilterEnum.Ignore;
        ZIndex = 63;

        _stack = new VBoxContainer
        {
            MouseFilter = MouseFilterEnum.Ignore,
            Alignment = BoxContainer.AlignmentMode.End,
        };
        _stack.AddThemeConstantOverride("separation", 6);
        AddChild(_stack);
    }

    /// 锚定在左下角纹章圆槽的正上方。
    public void UpdateAnchor(Vector2 viewportSize)
    {
        float h = viewportSize.Y > 0f ? viewportSize.Y : 720f;
        Position = new Vector2(18f, h - 188f - 280f);
        Size = new Vector2(304f, 280f);
        _stack.Position = Vector2.Zero;
        _stack.Size = Size;
    }

    public void PushToast(CardDef card, AbilityDef ability, int playerId)
    {
        if (card == null || ability == null || _ctrl?.Store?.CardPrinter == null) return;

        string line = _ctrl.Store.CardPrinter.PrintAbility(ability);
        if (string.IsNullOrWhiteSpace(line)) return;

        // 最多同时保留 4 条，超出时立刻移除最旧的一条。
        while (_stack.GetChildCount() >= 4)
        {
            var oldest = _stack.GetChild(0);
            _stack.RemoveChild(oldest);
            oldest.QueueFree();
        }

        var item = new ToastItem();
        item.Setup(card, line, playerId == _ctrl.MyPlayerId);
        _stack.AddChild(item);
    }

    private sealed partial class ToastItem : ArtCenterBannerBox
    {
        private float _age;
        private const float TotalLife = 3.0f;

        public void Setup(CardDef card, string effectSentence, bool isAlly)
        {
            CardId = card.CardId;
            ArtCardId = card.ArtCardId;
            DimAlpha = 0.72f;
            Selected = isAlly;
            CustomMinimumSize = new Vector2(304f, 56f);
            MouseFilter = MouseFilterEnum.Ignore;
            AddThemeStyleboxOverride("panel", new StyleBoxEmpty());

            var margin = new MarginContainer { MouseFilter = MouseFilterEnum.Ignore };
            margin.AddThemeConstantOverride("margin_left", 10);
            margin.AddThemeConstantOverride("margin_right", 10);
            margin.AddThemeConstantOverride("margin_top", 5);
            margin.AddThemeConstantOverride("margin_bottom", 5);
            AddChild(margin);

            var col = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
            col.AddThemeConstantOverride("separation", 2);
            margin.AddChild(col);

            string sideTag = isAlly ? "" : "【敌方】";
            var title = new Label
            {
                Text = sideTag + DeckEditorViewModel.DisplayName(card),
                ClipText = true,
                MouseFilter = MouseFilterEnum.Ignore,
            };
            title.AddThemeFontSizeOverride("font_size", 13);
            title.AddThemeColorOverride("font_color", isAlly ? new Color("FEF08A") : new Color("FCA5A5"));
            title.AddThemeConstantOverride("outline_size", 4);
            title.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0, 0.92f));
            col.AddChild(title);

            var body = new RichTextLabel
            {
                BbcodeEnabled = true,
                Text = SvWbTheme.FormatRichCardText(effectSentence),
                FitContent = true,
                ScrollActive = false,
                MouseFilter = MouseFilterEnum.Ignore,
            };
            body.AddThemeFontSizeOverride("normal_font_size", 11);
            body.AddThemeFontSizeOverride("bold_font_size", 11);
            body.AddThemeConstantOverride("outline_size", 3);
            body.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0, 0.90f));
            col.AddChild(body);
        }

        public override void _Process(double delta)
        {
            _age += (float)delta;
            if (_age >= TotalLife)
            {
                QueueFree();
                return;
            }
            // 前 0.15s 淡入，最后 0.35s 淡出。
            float alpha = _age < 0.15f ? (_age / 0.15f)
                        : _age > TotalLife - 0.35f ? ((TotalLife - _age) / 0.35f)
                        : 1f;
            Modulate = new Color(1, 1, 1, Mathf.Clamp(alpha, 0f, 1f));
        }
    }
}
```

### `src/Ui/Battle/Anim.cs`

```csharp
using System;
using Godot;

namespace ShadowverseFan.Ui.Battle;

/// 可逐帧推进的动画。
public sealed class Anim
{
    public float Duration { get; }
    public float Elapsed { get; private set; }
    public Func<float, float> Curve { get; }
    public Action<float> OnUpdate { get; }
    public Action OnDone { get; private set; }

    private bool _instantDone;

    public bool Finished => Duration <= 0f ? _instantDone : Elapsed >= Duration - 1e-5f;
    public float T => Duration <= 0f ? 1f : Mathf.Clamp(Elapsed / Duration, 0f, 1f);
    public float Value => Curve(T);

    public Anim(float duration, Func<float, float> curve, Action<float> onUpdate, Action onDone = null)
    {
        Duration = Mathf.Max(0f, duration);
        Curve = curve ?? Ease.Linear;
        OnUpdate = onUpdate;
        OnDone = onDone;
    }

    public bool Step(float dt)
    {
        if (Finished) return false;

        if (Duration <= 0f)
        {
            _instantDone = true;
            OnUpdate?.Invoke(1f);
            var done0 = OnDone;
            OnDone = null;
            done0?.Invoke();
            return false;
        }

        Elapsed += dt;
        if (Elapsed >= Duration - 1e-5f)
        {
            Elapsed = Duration;
            OnUpdate?.Invoke(1f);
            var done = OnDone;
            OnDone = null;
            done?.Invoke();
            return false;
        }

        OnUpdate?.Invoke(Value);
        return true;
    }

    public void Cancel() { OnDone = null; }
}
```

### `src/Ui/Battle/AnimQueue.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;

namespace ShadowverseFan.Ui.Battle;

/// 单段顺序演出序列（内部步骤严格串行）。
public sealed class Seq
{
    private readonly List<Anim> _steps = new();

    public bool IsBlocking { get; private set; }
    public bool IsEmpty => _steps.Count == 0;
    public int Count => _steps.Count;

    public Seq MarkBlocking(bool blocking = true)
    {
        IsBlocking = blocking;
        return this;
    }

    public Seq Then(Anim a)
    {
        if (a != null) _steps.Add(a);
        return this;
    }

    /// 追加一段纯等待。
    /// 必须作为**步骤**排进 _steps，不能累加到单独的 _gap 字段 ——
    public Seq Wait(float seconds)
    {
        if (seconds > 0f)
            _steps.Add(new Anim(seconds, Ease.Linear, null));
        return this;
    }

    /// 追加一个瞬时动作（Duration = 0，不占帧、不吞时间）。
    public Seq Do(Action act)
    {
        bool fired = false;
        _steps.Add(new Anim(0f, Ease.Linear, _ =>
        {
            if (fired) return;
            fired = true;
            act?.Invoke();
        }));
        return this;
    }

    /// 推进本序列。返回 true 表示尚未播完；
    public bool Step(float dt, out float leftover)
    {
        float remain = Mathf.Max(0f, dt);

        while (_steps.Count > 0)
        {
            var a = _steps[0];
            if (a.Finished)
            {
                _steps.RemoveAt(0);
                continue;
            }

            if (a.Duration <= 0f)
            {
                a.Step(0f);
                _steps.RemoveAt(0);
                continue;
            }

            float left = Mathf.Max(0f, a.Duration - a.Elapsed);
            if (remain < left - 1e-5f)
            {
                a.Step(remain);
                leftover = 0f;
                return true;
            }

            a.Step(left);
            remain = Mathf.Max(0f, remain - left);
            _steps.RemoveAt(0);
        }

        leftover = remain;
        return false;
    }

    public void Clear() => _steps.Clear();
}

/// 表演队列：先进先出。
public sealed class AnimQueue
{
    private readonly Queue<Seq> _pending = new();
    private Seq _current;

    public int PendingCount => _pending.Count + (_current != null ? 1 : 0);
    public bool IsPlaying => _current != null;
    public bool Busy => _current != null || _pending.Count > 0;

    public bool HasBlocking
        => (_current != null && _current.IsBlocking) || _pending.Any(s => s.IsBlocking);

    public void Enqueue(Seq seq)
    {
        if (seq == null || seq.IsEmpty) return;
        _pending.Enqueue(seq);
    }

    /// 推进队列。同一帧内的剩余时间无缝结转给下一段 Seq，绝不吞帧。
    public bool Step(float dt)
    {
        float remain = Mathf.Max(0f, dt);
        bool anyStepped = false;

        while (true)
        {
            if (_current == null)
            {
                if (_pending.Count == 0) return anyStepped;
                _current = _pending.Dequeue();
            }

            anyStepped = true;
            bool alive = _current.Step(remain, out float leftover);
            if (alive) return true;

            _current = null;
            remain = leftover;
            if (_pending.Count == 0) return anyStepped;
        }
    }

    public void Clear()
    {
        _pending.Clear();
        _current = null;
    }
}
```

### `src/Ui/Battle/BattleInfoModal.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 书页按钮弹出的对局信息统计界面（四页签：日志 / 使用 / 破坏 / 计数）。
public partial class BattleInfoModal : Control
{
    private BattleSessionController _ctrl;
    private int _activeTab;
    private HBoxContainer _tabRow;
    private VBoxContainer _body;

    public void Setup(BattleSessionController ctrl)
    {
        _ctrl = ctrl;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;
        ZIndex = 82;

        var dim = new ColorRect { Color = new Color(0, 0, 0, 0.72f) };
        dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        dim.GuiInput += e =>
        {
            if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
                QueueFree();
        };
        AddChild(dim);

        var panel = new PanelContainer();
        panel.SetAnchorsPreset(LayoutPreset.TopLeft);
        SvWbTheme.KeepCentered(this, panel, new Vector2(820, 560));
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, new Color("D4AF37"), 12, 2, 18));
        AddChild(panel);

        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", 10);
        panel.AddChild(root);

        var head = new HBoxContainer();
        root.AddChild(head);

        var title = new Label { Text = "对局信息统计", SizeFlagsHorizontal = SizeFlags.ExpandFill };
        title.AddThemeFontSizeOverride("font_size", 20);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        head.AddChild(title);

        var close = new Button { Text = "X" };
        SvWbTheme.StyleButton(close);
        close.Pressed += QueueFree;
        head.AddChild(close);

        _tabRow = new HBoxContainer();
        _tabRow.AddThemeConstantOverride("separation", 8);
        root.AddChild(_tabRow);

        var scroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        root.AddChild(scroll);
        SvWbTheme.StyleScroll(scroll);

        _body = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _body.AddThemeConstantOverride("separation", 6);
        scroll.AddChild(_body);

        SwitchTab(0);
    }

    private void SwitchTab(int tabIndex)
    {
        _activeTab = tabIndex;
        foreach (var c in _tabRow.GetChildren())
        {
            _tabRow.RemoveChild(c);
            c.QueueFree();
        }

        string[] tabs = { "1 日志", "2 使用", "3 破坏", "4 计数" };
        for (int i = 0; i < tabs.Length; i++)
        {
            int idx = i;
            var btn = new Button
            {
                Text = tabs[i],
                CustomMinimumSize = new Vector2(180, 38),
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
            };
            SvWbTheme.StyleButton(btn, isPrimary: _activeTab == idx,
                                  customAccent: _activeTab == idx ? SvWbTheme.AccentGold : (Color?)null);
            btn.Pressed += () => SwitchTab(idx);
            _tabRow.AddChild(btn);
        }

        RebuildBody();
    }

    private void RebuildBody()
    {
        foreach (var c in _body.GetChildren())
        {
            _body.RemoveChild(c);
            c.QueueFree();
        }
        if (_ctrl?.State == null) return;

        switch (_activeTab)
        {
            case 0: BuildLogTab(); break;
            case 1: BuildPlayedCardsTab(); break;
            case 2: BuildDestroyedCardsTab(); break;
            case 3: BuildCountersTab(); break;
        }
    }

    // ---------------- Tab 1：日志 ----------------
    private void BuildLogTab()
    {
        var logs = _ctrl.State.BattleLogs;
        if (logs == null || logs.Count == 0)
        {
            _body.AddChild(EmptyHint("（暂无对局日志）"));
            return;
        }
        foreach (var line in logs)
        {
            bool isTurnHeader = line.StartsWith("\u2014\u2014");
            var lbl = new RichTextLabel
            {
                BbcodeEnabled = true,
                Text = isTurnHeader
                    ? "[color=#FDE047][b]" + line + "[/b][/color]"
                    : SvWbTheme.FormatRichCardText(line),
                FitContent = true,
                ScrollActive = false,
            };
            lbl.AddThemeFontSizeOverride("normal_font_size", isTurnHeader ? 13 : 12);
            _body.AddChild(lbl);
        }
    }

    // ---------------- Tab 2：使用 ----------------
    private void BuildPlayedCardsTab()
    {
        var p0 = _ctrl.State.Players[0].PlayedThisMatch;
        var p1 = _ctrl.State.Players[1].PlayedThisMatch;
        _body.AddChild(BuildTwoColumnCardTally(
            "我方本局已使用卡牌", p0, "敌方本局已使用卡牌", p1));
    }

    // ---------------- Tab 3：破坏 ----------------
    private void BuildDestroyedCardsTab()
    {
        var d0 = _ctrl.State.Players[0].DestroyedThisMatch
            .Select(s => s.Def ?? _ctrl.State.CardDefOf(s.CardId))
            .Where(d => d != null).ToList();
        var d1 = _ctrl.State.Players[1].DestroyedThisMatch
            .Select(s => s.Def ?? _ctrl.State.CardDefOf(s.CardId))
            .Where(d => d != null).ToList();
        _body.AddChild(BuildTwoColumnCardTally(
            "我方本局被破坏卡牌", d0, "敌方本局被破坏卡牌", d1));
    }

    private Control BuildTwoColumnCardTally(
        string leftTitle, IEnumerable<CardDef> leftCards,
        string rightTitle, IEnumerable<CardDef> rightCards)
    {
        var cols = new HBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        cols.AddThemeConstantOverride("separation", 18);
        cols.AddChild(BuildCardTallyColumn(leftTitle, leftCards, new Color("38BDF8")));
        cols.AddChild(BuildCardTallyColumn(rightTitle, rightCards, new Color("F87171")));
        return cols;
    }

    private Control BuildCardTallyColumn(string title, IEnumerable<CardDef> cards, Color headerColor)
    {
        var col = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        col.AddThemeConstantOverride("separation", 6);

        var head = new Label { Text = "-- " + title + " --" };
        head.AddThemeFontSizeOverride("font_size", 14);
        head.AddThemeColorOverride("font_color", headerColor);
        col.AddChild(head);

        var grouped = (cards ?? Enumerable.Empty<CardDef>())
            .Where(c => c != null)
            .GroupBy(c => DeckEditorViewModel.DisplayName(c))
            .Select(g => (Def: g.First(), Name: g.Key, Count: g.Count()))
            .OrderBy(x => x.Def.BaseCost)
            .ThenBy(x => x.Def.CardId)
            .ToList();

        if (grouped.Count == 0)
        {
            col.AddChild(EmptyHint("（无记录）"));
            return col;
        }

        foreach (var item in grouped)
        {
            var bar = new ArtCenterBannerBox
            {
                CardId = item.Def.CardId,
                ArtCardId = item.Def.ArtCardId,
                DimAlpha = 0.68f,
                CustomMinimumSize = new Vector2(0, 36),
            };
            bar.AddThemeStyleboxOverride("panel", new StyleBoxEmpty());

            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 10);
            var margin = new MarginContainer();
            margin.AddThemeConstantOverride("margin_left", 10);
            margin.AddThemeConstantOverride("margin_right", 12);
            margin.AddChild(row);
            bar.AddChild(margin);

            var costLbl = new Label
            {
                Text = "[" + item.Def.BaseCost + "费]",
                CustomMinimumSize = new Vector2(42, 0),
                VerticalAlignment = VerticalAlignment.Center,
            };
            costLbl.AddThemeFontSizeOverride("font_size", 12);
            costLbl.AddThemeColorOverride("font_color", new Color("4ADE80"));
            row.AddChild(costLbl);

            var nameLbl = new Label
            {
                Text = item.Name,
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
                VerticalAlignment = VerticalAlignment.Center,
                ClipText = true,
            };
            nameLbl.AddThemeFontSizeOverride("font_size", 13);
            nameLbl.AddThemeColorOverride("font_color", Colors.White);
            nameLbl.AddThemeConstantOverride("outline_size", 3);
            nameLbl.AddThemeColorOverride("font_outline_color", Colors.Black);
            row.AddChild(nameLbl);

            var cntLbl = new Label
            {
                Text = "* " + item.Count,
                VerticalAlignment = VerticalAlignment.Center,
            };
            cntLbl.AddThemeFontSizeOverride("font_size", 14);
            cntLbl.AddThemeColorOverride("font_color", new Color("FEF08A"));
            row.AddChild(cntLbl);

            col.AddChild(bar);
        }
        return col;
    }

    // ---------------- Tab 4：计数（过滤 0） ----------------
    private void BuildCountersTab()
    {
        string[] counters = { "rally", "combo", "evolve_count", "shadow", "faith",
                              "earth_sigil", "clues", "wrath" };
        string[] zh = { "协作数 (Rally)", "本回合连击 (Combo)", "本局进化次数", "墓场数 (Shadows)",
                        "信仰值 (Faith)", "土之印层数", "线索层数", "狂乱次数 (Wrath)" };

        int shown = 0;
        for (int i = 0; i < counters.Length; i++)
        {
            int mine = _ctrl.ReadCounter(0, counters[i]);
            int foe = _ctrl.ReadCounter(1, counters[i]);
            if (mine == 0 && foe == 0) continue;
            _body.AddChild(CounterRow(zh[i], mine, foe));
            shown++;
        }

        // 卡池自定义主战者计数器（如【剑意】sword_intent）。
        // 点开书页统计也完全看不到（180 号文档 D2）。
        foreach (var pc in _ctrl.State.PoolCounterDefs
                     ?? Array.Empty<ShadowverseFan.KernelV3.Packs.PoolCounterDef>())
        {
            if (pc == null || pc.IsBuiltin || string.IsNullOrWhiteSpace(pc.Name)) continue;
            int mine = _ctrl.ReadCounter(0, pc.Name);
            int foe = _ctrl.ReadCounter(1, pc.Name);
            if (mine == 0 && foe == 0) continue;
            string label = string.IsNullOrWhiteSpace(pc.NameChs)
                ? pc.Name : pc.NameChs + " (" + pc.Name + ")";
            _body.AddChild(CounterRow(label, mine, foe));
            shown++;
        }

        if (shown == 0)
            _body.AddChild(EmptyHint("（当前所有特殊计数器均为 0）"));
    }

    private static Control CounterRow(string label, int mine, int foe)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 16);

        var a = new Label { Text = label, CustomMinimumSize = new Vector2(200, 30), VerticalAlignment = VerticalAlignment.Center };
        a.AddThemeFontSizeOverride("font_size", 13);
        a.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        row.AddChild(a);

        var b = new Label { Text = "我方：" + mine, CustomMinimumSize = new Vector2(140, 30), VerticalAlignment = VerticalAlignment.Center };
        b.AddThemeFontSizeOverride("font_size", 14);
        b.AddThemeColorOverride("font_color", new Color("38BDF8"));
        row.AddChild(b);

        var c = new Label { Text = "敌方：" + foe, VerticalAlignment = VerticalAlignment.Center };
        c.AddThemeFontSizeOverride("font_size", 14);
        c.AddThemeColorOverride("font_color", new Color("F87171"));
        row.AddChild(c);

        return row;
    }

    private static Label EmptyHint(string t)
    {
        var l = new Label { Text = t };
        l.AddThemeFontSizeOverride("font_size", 13);
        l.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        return l;
    }
}
```

### `src/Ui/Battle/BattleScreenRoot.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui.Battle;

/// 战斗桌面根节点：实现《影之诗：超凡世界》三层动画与输入管理架构。
public partial class BattleScreenRoot : Control
{
    private GameSessionStore _store;
    private BattleSessionController _ctrl;

    private BattlefieldCanvas _field;
    private LeaderMedallionWidget _allyLeader;
    private LeaderMedallionWidget _foeLeader;
    private RightCommandColumnWidget _rightCol;
    private TopLeftCardActionPanel _actionPanel;
    private Control _handLayer;
    private Control _overlayLayer;

    /// 左下角效果发动浮窗栈。
    private AbilityActivationToastStack _toastStack;

    private readonly BoardAnimDirector _anims = new();
    private readonly AnimQueue _seq = new();

    private bool _lastHitBySuperEvolved;
    private VBoxContainer _boardAlly;
    private VBoxContainer _boardFoe;
    private Button _pageBtn;
    private Button _menuBtn;
    private BattleVfxDirector _vfx;
    private MulliganOverlay _mulligan;
    private PendingChoiceOverlay _pending;
    private MatchResultOverlay _result;
    private double _aiTimer;
    private int _lastEventIdx;

    private readonly Dictionary<long, Vector2> _unitCenters = new();
    private readonly Dictionary<long, Vector2> _unitTops = new();
    private readonly Dictionary<long, RuntimeEntity> _lastBoardEntities = new();
    private readonly Dictionary<long, BoardUnitWidget> _dyingProxies = new();

    /// 未播伤害账本：entityId -> 需要**补回去**的生命值。
    private readonly Dictionary<long, int> _pendingLifeDelta = new();
    private readonly Dictionary<long, int> _pendingAtkDelta = new();

    /// 未播进化账本：后端已进化但翻面动画还在排队时，
    private readonly HashSet<long> _pendingEvolveVisual = new();

    private bool _handExpanded;

    /// 当前手牌区矩形（全局坐标），由 RebuildHand 更新。
    private Rect2 _handRect;

    /// 按下瞬间命中的那张手牌。
    private RuntimeEntity _pressedCard;

    /// 缩小态下每张手牌的左边界，供按下时的命中判定。
    private readonly List<(Rect2 Rect, RuntimeEntity Card)> _handHitRects = new();

    /// 手牌展开/收起的过渡进度：0 = 常态（缩小），1 = 放大。
    private float _handAnim;
    private bool _handAnimTarget;
    private RuntimeEntity _attacker;
    private bool _draggingPlay;
    private RuntimeEntity _draggingCard;

    private CardVisualWidget _dragGhost;
    private bool _dragFollow;
    private Vector2 _dragPos;
    private Vector2 _dragTarget;

    private ConstructedDeck _myDeck;
    private ConstructedDeck _foeDeck;

    public event Action OnExitToDecks;

    /// 三层输入门禁：
    public bool IsInputBlocked
        => _seq.HasBlocking
        || _ctrl?.IsWaitingForInput == true
        || _ctrl?.IsFinished == true;

    public void Boot(GameSessionStore store, ConstructedDeck mine, ConstructedDeck foe, int firstPlayer = 0)
    {
        _store = store;
        _myDeck = mine;
        _foeDeck = foe;
        _ctrl = new BattleSessionController(store, mine, foe, seed: 0,
                                            startInMulligan: true, firstPlayer: firstPlayer);
        BoardUnitWidget.CurrentController = _ctrl;

        _lastEventIdx = _ctrl.State.EventLog.Count;

        BuildUi();
        Rebuild();
        RefreshOverlays();
    }

    /// 客机模式启动：本地 State 只作只读镜像，所有操作上行给权威端。
    public void BootRemote(GameSessionStore store, ConstructedDeck mine, ConstructedDeck foe,
                           ShadowverseFan.Ui.Net.RemoteBattleClient client, int firstPlayer = 0)
    {
        _store = store;
        _myDeck = mine;
        _foeDeck = foe;
        _remoteClient = client;

        // firstPlayer 是本地视角（0=我方先手，1=敌方先手）；权威端下发的
        // ResolvedFirstPlayer 用服务端座位号，客机换算由调用方负责，这里原样传入。
        _ctrl = new BattleSessionController(store, mine, foe, seed: 0,
                                            startInMulligan: false, firstPlayer: firstPlayer);
        _ctrl.IsPvpMatch = true;
        _ctrl.RemoteClient = client;
        BoardUnitWidget.CurrentController = _ctrl;

        // 193 号文档 BUG1 清单 3：清空本地假开局的残留事件，游标归零。
        // 现在统一在开局清空，快照侧不再 Clear。
        _ctrl.State.EventLog.Clear();
        _ctrl.State.BattleLogs.Clear();
        _lastEventIdx = 0;

        BuildUi();
        Rebuild();
        RefreshOverlays();

        if (_remoteClient != null)
        {
            _remoteClient.SnapshotReceived += OnRemoteSnapshot;
            if (_pending != null)
                _pending.RemoteSubmit = (cid, sel) => RemoteSubmitChoice(cid, sel);
            _remoteClient.Failed += msg =>
            {
                System.Console.WriteLine("[联机] " + msg);
                CallDeferred(MethodName.ShowDisconnectNotification, msg);
            };

            // 关键：消费在 CallDeferred 切场景期间**已经到达**的首包快照
            // 订阅之后立刻补读一次 Latest，把这个窗口补上。
            if (_remoteClient.Latest != null)
                OnRemoteSnapshot(_remoteClient.Latest);
        }
    }

    /// 房主端权威服务（客机模式为 null）。
    private ShadowverseFan.KernelV3.Net.AuthoritativeMatchHost _authHost;

    /// 房主模式启动：本地就是权威对局，客机通过快照跟随。
    public void BootHost(GameSessionStore store, ConstructedDeck mine, ConstructedDeck foe,
                         ShadowverseFan.KernelV3.Net.AuthoritativeMatchHost host,
                         int firstPlayer = 0)
    {
        _authHost = host;
        // 房主就是权威端 player0：ResolvedFirstPlayer 直接用服务端编号。
        Boot(store, mine, foe, firstPlayer);
        if (_ctrl != null) _ctrl.IsPvpMatch = true;

        // 联机不做本地换牌遮罩：双方直接进第 1 回合。
        if (_ctrl.IsInMulligan)
            _ctrl.ConfirmPlayerMulligan(Array.Empty<RuntimeEntity>());

        _authHost?.Attach(_ctrl.State, _ctrl.Runner);
        if (_authHost != null)
        {
            _authHost.ClientDisconnected += pid => CallDeferred(MethodName.ShowDisconnectNotification, "客机已断开连接");
        }
        Rebuild();
    }

    private void ShowDisconnectNotification(string message)
    {
        if (IsInstanceValid(_result)) return;
        var panel = new PanelContainer();
        _overlayLayer.AddChild(panel);
        SvWbTheme.KeepCentered(this, panel, new Vector2(460, 200));
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            new Color(0.12f, 0.04f, 0.05f, 0.96f), new Color("DC2626"), 14, 2, 20));

        var v = new VBoxContainer();
        v.AddThemeConstantOverride("separation", 14);
        v.Alignment = BoxContainer.AlignmentMode.Center;
        panel.AddChild(v);

        var title = new Label { Text = "⚠ 联机对局中断", HorizontalAlignment = HorizontalAlignment.Center };
        title.AddThemeFontSizeOverride("font_size", 20);
        title.AddThemeColorOverride("font_color", new Color("DC2626"));
        v.AddChild(title);

        var note = new Label { Text = message ?? "网络连接已中断", HorizontalAlignment = HorizontalAlignment.Center };
        note.AddThemeFontSizeOverride("font_size", 14);
        note.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        v.AddChild(note);

        var backBtn = new Button { Text = "← 返回牌组与大厅", CustomMinimumSize = new Vector2(180, 40) };
        SvWbTheme.StyleButton(backBtn, isPrimary: true, customAccent: new Color("DC2626"));
        backBtn.Pressed += () => OnExitToDecks?.Invoke();
        v.AddChild(backBtn);
    }

    private ShadowverseFan.Ui.Net.RemoteBattleClient _remoteClient;

    public override void _ExitTree()
    {
        if (_remoteClient != null)
        {
            _remoteClient.SnapshotReceived -= OnRemoteSnapshot;
        }
    }

    // ---------------------------------------------------------------- 远程模式输入路由

    /// 客机模式下所有操作都必须上行给权威端，绝不在本地结算。
    private bool IsRemote => _remoteClient != null;

    private void RemotePlayCard(int entityId) { if (_remoteClient != null) _ = _remoteClient.PlayCard(entityId); }
    private void RemoteAttack(int attackerId, int targetId) { if (_remoteClient != null) _ = _remoteClient.Attack(attackerId, targetId); }
    private void RemoteEvolve(int entityId, bool super) { if (_remoteClient != null) _ = _remoteClient.Evolve(entityId, super); }
    private void RemoteEngage(int entityId) { if (_remoteClient != null) _ = _remoteClient.EngageAmulet(entityId); }
    private void RemoteEndTurn() { if (_remoteClient != null) _ = _remoteClient.EndTurn(); }
    private void RemoteSubmitChoice(int choiceId, int[] selected) { if (_remoteClient != null) _ = _remoteClient.SubmitChoice(choiceId, selected); }

    /// 最近一帧远端快照。网络线程只写它，主线程取走消费。
    private readonly System.Collections.Concurrent.ConcurrentQueue<ShadowverseFan.KernelV3.Net.NetStateSnapshot> _remoteSnapQueue = new();

    private void OnRemoteSnapshot(ShadowverseFan.KernelV3.Net.NetStateSnapshot snap)
    {
        // ReceiveLoop 跑在 Task.Run 的后台线程。直接在这里动 Godot 场景树
        // 只入队，切回主线程再应用。
        if (snap == null) return;
        _remoteSnapQueue.Enqueue(snap);
        CallDeferred(MethodName.ApplyRemoteSnapshotOnMainThread);
    }

    private void ApplyRemoteSnapshotOnMainThread()
    {
        if (_ctrl == null) return;

        // 把这一帧积压的所有快照按到达顺序全部应用，再统一重绘一次。
        // 队列两者都根治了。
        bool appliedAny = false;
        while (_remoteSnapQueue.TryDequeue(out var snap))
        {
            if (snap == null) continue;
            _ctrl.ApplyRemoteSnapshot(snap);
            appliedAny = true;
        }
        if (!appliedAny) return;

        Rebuild();
        RefreshOverlays();
    }

    private void RefreshOverlays()
    {
        if (_ctrl == null) return;

        // ① 换牌阶段
        if (_ctrl.IsInMulligan)
        {
            if (_mulligan == null || !IsInstanceValid(_mulligan))
            {
                _mulligan = new MulliganOverlay();
                AddChild(_mulligan);
                _mulligan.Setup(_ctrl);
                _mulligan.OnMulliganConfirmed += () => { _mulligan = null; Rebuild(); };
            }
            return;
        }
        else if (_mulligan != null && IsInstanceValid(_mulligan))
        {
            _mulligan.QueueFree();
            _mulligan = null;
        }

        // ② 终局：必须等待前置动画（如最后一击、超进化击飞、主战者掉血飘字）全部播完才弹出结算窗
        if (_ctrl.IsFinished)
        {
            if (_seq.Busy) return;

            if (_result == null || !IsInstanceValid(_result))
            {
                int winner = _ctrl.Winner;
                bool victory = winner == _ctrl.MyPlayerId;
                bool isNet = IsRemote || _authHost != null;
                _result = new MatchResultOverlay();
                AddChild(_result);
                _result.Setup(victory, _ctrl.State.TurnNumber, isNet);
                if (isNet)
                {
                    _result.OnRematch += () => OnExitToDecks?.Invoke();
                    _result.OnBackToDecks += () => OnExitToDecks?.Invoke();
                }
                else
                {
                    _result.OnRematch += () => RestartMatch();
                    _result.OnBackToDecks += () => OnExitToDecks?.Invoke();
                } 
            }
            return;
        }

        // ③ VM 挂起（Choose 目标/模式/发现）：
        // 铁律：打出需要 Choose 的卡片或触发 Choose 时，玩家输入已被 IsInputBlocked 锁定，
        // 但必须等此前的动画队列（_seq.Busy）全部播放完毕后，才展示选择界面与金色候选高亮！
        if (_pending == null || !IsInstanceValid(_pending))
        {
            _pending = new PendingChoiceOverlay();
            AddChild(_pending);
            _pending.Setup(_ctrl);
            _pending.OnChoiceSubmitted += Rebuild;
        }

        if (_ctrl.IsWaitingForInput && _seq.Busy)
        {
            _pending.Visible = false;
            return;
        }

        _pending.RefreshState();
    }

    private void BuildUi()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        Resized += LayoutBattlefield;

        _field = new BattlefieldCanvas { Controller = _ctrl };
        _field.OnCrestClicked += e => _actionPanel.ShowForEntity(e);
        AddChild(_field);

        _foeLeader = new LeaderMedallionWidget();
        _foeLeader.Setup(_ctrl, 1, true);
        _foeLeader.OnLeaderClicked += () =>
        {
            var ldr = _ctrl.Leader(1);
            if (!_seq.Busy && _pending != null && IsInstanceValid(_pending)
                && _pending.TryPickBoardOrHandEntity(ldr.EntityId)) return;
            _actionPanel.ShowForEntity(ldr);
        };
        AddChild(_foeLeader);

        _allyLeader = new LeaderMedallionWidget();
        _allyLeader.Setup(_ctrl, 0, false);
        _allyLeader.OnLeaderClicked += () =>
        {
            var ldr = _ctrl.Leader(0);
            if (!_seq.Busy && _pending != null && IsInstanceValid(_pending)
                && _pending.TryPickBoardOrHandEntity(ldr.EntityId)) return;
            _actionPanel.ShowForEntity(ldr);
        };

        _allyLeader.OnEvolveOrbClicked += isSuper =>
        {
            if (IsInputBlocked) return;
            var target = _actionPanel.BoundEntity;
            if (target == null) return;
            // 进入预选后收起左上角详情面板：否则它会挡在画面左侧（174 号文档 BUG4）。
            _actionPanel.HidePanel();
            if (IsRemote) { RemoteEvolve(target.EntityId, isSuper); return; }
            if (_ctrl.TryEvolve(target, isSuper)) Rebuild();
        };
        // 敌方主战者的进化球**不接线**（179 号文档 D3）：
        // 早先这里也绑了 TryEvolve，点敌方 EP/SEP 球会触发我方进化。
        AddChild(_allyLeader);

        _rightCol = new RightCommandColumnWidget();
        _rightCol.Setup(_ctrl);
        _rightCol.OnEndTurnClicked += () =>
        {
            if (IsInputBlocked) return;
            if (IsRemote) { RemoteEndTurn(); return; }
            _ctrl.EndTurn();
            Rebuild();
        };
        _rightCol.OnExtraPpClicked += () =>
        {
            if (IsInputBlocked) return;
            if (IsRemote) { _ = _remoteClient.UseExtraPp(); return; }
            _ctrl.TryUseExtraPp();
            Rebuild();
        };
        AddChild(_rightCol);

        _boardFoe = new VBoxContainer { MouseFilter = MouseFilterEnum.Pass };
        AddChild(_boardFoe);

        _boardAlly = new VBoxContainer { MouseFilter = MouseFilterEnum.Pass };
        AddChild(_boardAlly);

        _handLayer = new Control { MouseFilter = MouseFilterEnum.Pass };
        AddChild(_handLayer);

        _overlayLayer = new Control { MouseFilter = MouseFilterEnum.Ignore };
        _overlayLayer.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(_overlayLayer);

        _toastStack = new AbilityActivationToastStack();
        _toastStack.Setup(_ctrl);
        AddChild(_toastStack);

        _vfx = new BattleVfxDirector();
        AddChild(_vfx);

        _actionPanel = new TopLeftCardActionPanel();
        // 左上角面板的进化/超进化/启动/融合按钮同样受阻塞门禁约束。
        _actionPanel.IsInputBlocked = () => IsInputBlocked;
        _actionPanel.Setup(_ctrl);
        _actionPanel.OnEntityChanged += _ => Rebuild();
        AddChild(_actionPanel);

        _pageBtn = new Button { Text = "", Position = new Vector2(52, 312) };
        _pageBtn.CustomMinimumSize = new Vector2(52, 52);
        _pageBtn.Size = new Vector2(52, 52);
        SvWbTheme.StyleButton(_pageBtn);
        _pageBtn.Pressed += OpenInfoModal;
        _pageBtn.Draw += () => DrawPageIcon(_pageBtn);
        AddChild(_pageBtn);

        _menuBtn = new Button { Text = "", Position = new Vector2(52, 24) };
        _menuBtn.CustomMinimumSize = new Vector2(52, 52);
        _menuBtn.Size = new Vector2(52, 52);
        SvWbTheme.StyleButton(_menuBtn);
        _menuBtn.Pressed += () => OnExitToDecks?.Invoke();
        _menuBtn.Draw += () => DrawMenuIcon(_menuBtn);
        AddChild(_menuBtn);

        // 手牌收起与弹窗消隐统一由 _Input 判定。
        // 点非空纹章槽时先被它关掉面板，纹章详情就再也打不开。
        _field.GuiInput += (InputEvent e) =>
        {
            if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
            {
                // 只吞掉战场空白处的点击，不做任何面板操作。
            }
        };

        LayoutBattlefield();
        CallDeferred(nameof(LayoutBattlefield));
    }

    public override void _Process(double delta)
    {
        float dt = (float)delta;

        // 房主端：主线程单线程出队执行客机网络指令，有指令被处理时只重绘本地画面、不再重入触发快照（177 号文档 一.1）
        if (_authHost != null && _authHost.PumpActionsOnMainThread())
            Rebuild(broadcastToGuest: false);

        if (_draggingPlay && _draggingCard != null)
        {
            var mp = GetGlobalMousePosition();
            _dragTarget = mp;
            _field.IsDraggingPlayCard = mp.Y < PlayLineY;
            _field.QueueRedraw();
        }

        // 0. 手牌展开/收起的过渡：每帧逼近目标，变化时重排手牌。
        //    真正的尺寸/位置由 _handAnim 连续插出来。
        {
            float target = _handExpanded ? 1f : 0f;
            if (Mathf.Abs(_handAnim - target) > 0.001f)
            {
                float speed = 6.5f;          // 约 0.15 秒走完
                _handAnim = Mathf.MoveToward(_handAnim, target, speed * dt);
                // 过渡期间只做纯几何重排：这里每帧调 RebuildHand 会把
                // 全部手牌控件销毁重建，0.15 秒内造出上百个对象。
                LayoutHandWidgetsOnly();
            }
            else if (_handAnim != target)
            {
                _handAnim = target;
                LayoutHandWidgetsOnly();
            }
        }

        // 1. 第一层（无条件动画）：手牌拖拽跟随 + 棋子瞄准浮动与轨道推进
        StepDragFollow(dt);
        _anims.Step(dt);
        ApplyMotionsToWidgets();

        // 2. 第二/三层（事件动画队列）：FIFO 推进
        bool wasBusy = _seq.Busy;
        if (_seq.Step(dt))
        {
            _boardAlly?.QueueRedraw();
            _boardFoe?.QueueRedraw();
            foreach (var p in _dyingProxies.Values)
                if (IsInstanceValid(p)) p.QueueRedraw();
        }

        // 当队列刚好从 Busy 变为 Idle 时：立刻唤醒等待中的 Choose 弹窗、候选高亮或终局结算窗！
        if (wasBusy && !_seq.Busy)
        {
            ApplyChoiceHighlightToLeaders();
            ApplyChoiceHighlightToBoards();
            RefreshOverlays();
        }

        StepOpponentIfNeeded(delta);
        UpdateAimLine();
    }

    /// 出牌判定线：距窗口底部恒定 220px，随视口高度走。
    private float PlayLineY
    {
        get
        {
            var vp = Size;
            if (vp.Y <= 0f) vp = GetViewportRect().Size;
            return BattleSessionController.HandZoneTopYFor(vp.Y);
        }
    }

    private void UpdateAimLine()
    {
        if (_field == null || _ctrl == null) return;

        // 客机模式下 Runner.PendingChoice 恒为 null —— 必须走 EffectivePendingChoice。
        var p = _ctrl?.EffectivePendingChoice;
        bool aiming = !_seq.Busy
                      && p != null
                      && p.Kind == ChoiceKind.SelectTarget
                      && p.PlayerId == _ctrl.MyPlayerId
                      && _pending != null && IsInstanceValid(_pending);

        if (_field.IsAiming != aiming || aiming)
        {
            _field.IsAiming = aiming;
            if (aiming) _field.AimTarget = GetGlobalMousePosition();
            _field.QueueRedraw();
        }
    }

    private void StepOpponentIfNeeded(double delta)
    {
        // 联机模式下绝不跑本地 AI：
        // 替对手乱出牌；客机自己也不该有任何本地推进。
        if (IsRemote || _authHost != null) return;
        StepOpponentIfNeededCore(delta);
    }

    private void StepOpponentIfNeededCore(double delta)
    {
        if (_ctrl == null || _ctrl.IsFinished) return;
        if (_ctrl.IsInMulligan) return;
        if (_ctrl.IsMyTurn || _ctrl.IsWaitingForInput) { _aiTimer = 0; return; }
        // 对手回合等待当前动画段播完再走下一步，防止动作堆叠
        if (_seq.Busy) return;

        _aiTimer += delta;
        if (_aiTimer < 0.35) return;
        _aiTimer = 0;

        _ctrl.StepOpponentTurn();
        Rebuild();
    }

    // ---------------------------------------------------------------- 重建与坐标计算

    public void Rebuild() => Rebuild(true);

    public void Rebuild(bool broadcastToGuest)
    {
        LayoutBattlefield();
        ConsumeNewEventsToVfx();
        RebuildBoards();
        RebuildHand();
        ApplyChoiceHighlightToLeaders();
        ApplyChoiceHighlightToBoards();

        _allyLeader.QueueRedraw();
        _foeLeader.QueueRedraw();
        _rightCol.QueueRedraw();
        _field.QueueRedraw();

        RefreshOverlays();

        // 房主每次状态变化后把脱敏快照推给客机。
        // 当由客机指令出队驱动刷新时，避免重入再次广播。
        if (broadcastToGuest) _authHost?.BroadcastSnapshot();
    }

    private void ApplyChoiceHighlightToLeaders()
    {
        var p = _ctrl?.EffectivePendingChoice;
        bool choosing = !_seq.Busy
                        && p != null
                        && p.Kind == ChoiceKind.SelectTarget
                        && p.PlayerId == _ctrl.MyPlayerId;

        ApplyLeader(_allyLeader, _ctrl.Leader(0), choosing, p);
        ApplyLeader(_foeLeader, _ctrl.Leader(1), choosing, p);

        static void ApplyLeader(LeaderMedallionWidget w, RuntimeEntity e,
                                bool choosing, PendingChoice p)
        {
            if (w == null || e == null) return;
            if (!choosing) { w.SetChoiceState(false, false); return; }
            bool isCand = p.Candidates.Contains(e.EntityId);
            w.SetChoiceState(isCand, !isCand);
        }
    }

    private void ApplyChoiceHighlightToBoards()
    {
        var p = _ctrl?.EffectivePendingChoice;
        bool choosing = !_seq.Busy
                        && p != null
                        && p.Kind == ChoiceKind.SelectTarget
                        && p.PlayerId == _ctrl.MyPlayerId;

        foreach (var w in BoardUnitsOf(_boardAlly).Concat(BoardUnitsOf(_boardFoe)))
        {
            if (w.Entity == null) continue;
            if (!choosing) { w.SetChoiceState(false, false); continue; }
            bool isCand = p.Candidates.Contains(w.Entity.EntityId);
            w.SetChoiceState(isCand, !isCand);
        }

        // 手牌高亮：融合模式下高亮可选材料，选牌模式下高亮目标候选（178 号文档 3.1）
        var hand = _ctrl.Hand(_ctrl.MyPlayerId);
        if (_ctrl.IsInFuseMode)
        {
            for (int i = 0; i < _handWidgets.Count && i < hand.Count; i++)
            {
                var card = hand[i];
                bool valid = _ctrl.CanUseAsFuseMaterial(card);
                bool picked = _ctrl.SelectedFuseMaterials.Any(m => m.EntityId == card.EntityId);
                _handWidgets[i].SetCandidate(valid, picked);
            }
        }
        else
        {
            for (int i = 0; i < _handWidgets.Count && i < hand.Count; i++)
            {
                var wd = _handWidgets[i];
                if (!IsInstanceValid(wd)) continue;
                if (!choosing) { wd.SetCandidate(false); continue; }
                int eid = hand[i].EntityId;
                bool cand = p.Candidates.Contains(eid);
                wd.SetCandidate(cand, false);
            }
        }

        // 候选里包含手牌时自动展开手牌托盘：
        // 玩家必须连点两次才选得上（174 号文档 4.2）。
        if (choosing)
        {
            bool anyHandCand = p.Candidates.Any(id => hand.Any(h => h.EntityId == id));
            if (anyHandCand && !_handExpanded)
            {
                _handExpanded = true;
                RebuildHand();
            }
        }
    }

    /// 确定性计算某玩家场上第 index/count 颗棋子的左上角全局坐标。
    private Vector2 ComputeSlotTopLeft(int playerId, int index, int count)
    {
        var vp = GetEffectiveViewportSize();
        float sx = vp.X / DesignW;
        float sy = vp.Y / DesignH;
        Vector2 arena = new(BattlefieldCanvas.ArenaCenter.X * sx,
                            BattlefieldCanvas.ArenaCenter.Y * sy);

        const float sep = 14f;
        float totalW = count <= 0 ? BoardUnitWidget.UnitW
                     : count * BoardUnitWidget.UnitW + (count - 1) * sep;
        float startX = arena.X - totalW * 0.5f;

        float halfUnit = BoardUnitWidget.UnitH * 0.5f;
        // 与 LayoutBattlefield 共用常量，绝不再各写一个数字。
        float rowY = playerId == 1
            ? arena.Y - FoeRowGap * sy - halfUnit
            : arena.Y + AllyRowGap * sy - halfUnit;

        return new Vector2(startX + index * (BoardUnitWidget.UnitW + sep), rowY);
    }

    private void RebuildBoards()
    {
        foreach (var c in _boardAlly.GetChildren()) c.QueueFree();
        foreach (var c in _boardFoe.GetChildren()) c.QueueFree();

        AddBoardRow(_boardFoe, 1);
        AddBoardRow(_boardAlly, 0);
        ApplyMotionsToWidgets();
    }

    private void AddBoardRow(VBoxContainer host, int playerId)
    {
        var row = new HBoxContainer
        {
            Alignment = BoxContainer.AlignmentMode.Center,
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        row.AddThemeConstantOverride("separation", 14);
        host.AddChild(row);

        var boardList = _ctrl.Board(playerId).Take(5).ToList();
        int count = boardList.Count;

        for (int i = 0; i < count; i++)
        {
            var e = boardList[i];
            _lastBoardEntities[e.EntityId] = e;

            Vector2 topLeft = ComputeSlotTopLeft(playerId, i, count);

            // 取「上一帧的真实视觉位置」：旧槽位 + 尚未走完的 LayoutOffset。
            // 再按它判断就会把「还在滑动的随从」当成没动过，位移直接吞掉。
            Vector2 prevVisualTop = _unitTops.TryGetValue(e.EntityId, out var oldSlotTop)
                ? oldSlotTop + _anims.MotionOf(e.EntityId).LayoutOffset
                : topLeft;

            bool movedSlot = _unitTops.ContainsKey(e.EntityId)
                             && prevVisualTop.DistanceTo(topLeft) > 1f;

            _unitTops[e.EntityId] = topLeft;
            _unitCenters[e.EntityId] = topLeft + new Vector2(BoardUnitWidget.UnitW * 0.5f,
                                                             BoardUnitWidget.UnitH * 0.5f);

            var w = new BoardUnitWidget();
            w.BindDirector(_anims);
            bool canAtk = playerId == 0 && _ctrl.CanAttackWith(e);
            bool selected = _actionPanel.BoundEntity != null
                            && _actionPanel.BoundEntity.EntityId == e.EntityId;
            // 能否打脸直接问游戏规则本身 —— CanAttack 已经把守护挡路、
            // 界面另写一套判断只会跟规则漂移。
            bool canAtkLeader = canAtk
                                && _ctrl?.Runner?.Combat != null
                                && _ctrl.State?.Players[1].Leader != null
                                && _ctrl.Runner.Combat.CanAttack(e, _ctrl.State.Players[1].Leader, out _);
            w.Setup(e, selected, canAtk, canAtkLeader);

            if (movedSlot)
            {
                _anims.PinAtOldSlot(e.EntityId, prevVisualTop, topLeft);

                // 两种重排语义完全不同，必须分开处理：
                // 触发 —— 新随从入场时旧随从被永久钉死，和第 4 个随从叠在一起。
                bool hasDyingOnThisSide = _dyingProxies.Values.Any(
                    p => p != null && IsInstanceValid(p)
                         && p.Entity != null && p.Entity.PlayerId == playerId);
                if (!hasDyingOnThisSide)
                    _anims.PlayLayoutReflow(new[] { (long)e.EntityId }, 0.20f);
            }
            w.ApplyMotion(_anims.MotionOf(e.EntityId));

            w.OnClicked = ent =>
            {
                // 本次点击被「选择目标」消费时必须返回 true：
                // 告诉大家不要再启动拖拽攻击，否则选我方随从当目标会让它上浮成攻击姿态。
                if (!_seq.Busy && _pending != null && IsInstanceValid(_pending)
                    && _pending.TryPickBoardOrHandEntity(ent.EntityId))
                    return true;

                _actionPanel.ShowForEntity(ent);
                return false;
            };
            w.OnRightClicked += ent => _actionPanel.ShowForEntity(ent);

            // 第一层（无条件动画）：只要未处于阻塞态，随时可拿起就绪随从进入浮动瞄准状态！
            w.OnDragAttackStarted += (ent, pos) =>
            {
                if (IsInputBlocked) return;
                // 发起攻击时绝不保留详情弹窗：它会挡住瞄准线，
                // 而且玩家此刻的注意力在攻击目标上。
                _actionPanel?.HidePanel();
                _anims.SetAiming(ent.EntityId);
                _attacker = ent;
                _field.IsDraggingAttack = true;
                _field.AttackDragStart = _unitCenters.TryGetValue(ent.EntityId, out var c) ? c : pos;
                _field.AttackDragCurrent = pos;
                _field.QueueRedraw();
                // 立刻把敌方所有合法目标点亮、非法目标标好原因。
                RefreshAttackTargetStates(pos);
            };
            w.OnDragAttackMoved += (ent, pos) =>
            {
                if (_attacker == null) return;
                _field.AttackDragCurrent = pos;
                _field.QueueRedraw();
                RefreshAttackTargetStates(pos);
            };
            w.OnDragAttackReleased += (ent, pos) => ReleaseAttack(pos);

            row.AddChild(w);
        }
    }

    /// 为已被破坏/消失、但死亡动画还在 _seq 中排队的随从生成视觉替身棋子（Dying Proxy）。
    private void EnsureDyingProxy(long entityId, EntityRef? subjRef)
    {
        if (entityId < 0 || _overlayLayer == null) return;
        if (_dyingProxies.TryGetValue(entityId, out var existing) && IsInstanceValid(existing))
            return;

        RuntimeEntity ent = null;

        // 195 号文档 修改 2（双保险）：
        // 一旦带着「受击前的满血」去叠 _pendingLifeDelta，就会凭空多出 +dmg。
        if (_lastBoardEntities.TryGetValue(entityId, out ent) && ent != null
            && subjRef?.Snapshot != null)
        {
            // 195 号文档原稿：无条件对齐，不加任何「有效性」判断。
            // 放过满血实体，让 _pendingLifeDelta 再叠一次伤害 —— 正是要修的 bug。
            var fixSn = subjRef.Value.Snapshot;
            ent.Life = fixSn.Life;
            ent.MaxLife = fixSn.MaxLife;
            ent.Attack = fixSn.Attack;
        }
        else if (ent == null && subjRef?.Snapshot != null)
        {
            var sn = subjRef.Value.Snapshot;
            var def = sn.Def ?? _ctrl.State.CardDefOf(sn.CardId);
            if (def != null)
            {
                ent = new RuntimeEntity
                {
                    EntityId = sn.EntityId,
                    EntrySerial = sn.EntrySerial,
                    Def = def,
                    PlayerId = sn.PlayerId,
                    Zone = ZoneRef.Board,
                    Attack = sn.Attack,
                    Life = sn.Life,
                    MaxLife = sn.MaxLife,
                    Cost = sn.Cost,
                    IsEvolved = sn.IsEvolved,
                    IsSuperEvolved = sn.IsSuperEvolved,
                };
            }
        }
        if (ent?.Def == null) return;

        int pid = ent.PlayerId >= 0 ? ent.PlayerId : 1;
        Vector2 topLeft = _unitTops.TryGetValue(entityId, out var t0)
            ? t0
            : ComputeSlotTopLeft(pid, 0, 1);

        var proxy = new BoardUnitWidget();
        proxy.BindDirector(_anims);
        proxy.Setup(ent, false, false);
        proxy.MouseFilter = MouseFilterEnum.Ignore;
        proxy.Position = topLeft;
        proxy.ZIndex = 52;
        _overlayLayer.AddChild(proxy);
        _dyingProxies[entityId] = proxy;
    }

    private void RemoveDyingProxy(long entityId)
    {
        if (_dyingProxies.TryGetValue(entityId, out var proxy))
        {
            if (IsInstanceValid(proxy)) proxy.QueueFree();
            _dyingProxies.Remove(entityId);
        }
        _anims.Clear(entityId);
    }

    private Vector2 CenterOf(EntityRef? r, int fallbackPlayerId)
    {
        if (r != null)
        {
            long id = r.Value.EntityId;
            if (_unitCenters.TryGetValue(id, out var c)) return c;
            if (r.Value.Snapshot?.Zone == ZoneRef.Leader)
                return LeaderCenterOf(r.Value.Snapshot.PlayerId);
        }
        return LeaderCenterOf(fallbackPlayerId >= 0 ? fallbackPlayerId : 1);
    }

    private Vector2 LeaderCenterOf(int playerId)
    {
        var leader = _ctrl?.Leader(playerId);
        if (leader != null && _unitCenters.TryGetValue(leader.EntityId, out var lp))
            return lp;
        var w = playerId == 0 ? _allyLeader : _foeLeader;
        if (w != null && IsInstanceValid(w))
            return w.Position + w.Size * 0.5f;
        return new Vector2(595f, playerId == 0 ? 650f : 65f);
    }

    /// 消费 BattleState.EventLog 中新增的事件并排入 _seq 队列。
    /// 注意：先在 RebuildBoards 之前消费事件，这样刚阵亡的随从坐标和实体快照仍在，可生成 DyingProxy！
    private void ConsumeNewEventsToVfx()
    {
        if (_vfx == null || _ctrl?.State == null) return;

        // 只登记实体，**绝不在这里覆盖 _unitTops**。
        // 坐标一律由 RebuildBoards / RelayoutBoardAnimated 负责。
        for (int pid = 0; pid <= 1; pid++)
            foreach (var e in _ctrl.Board(pid).Take(5).ToList())
                _lastBoardEntities[e.EntityId] = e;

        var log = _ctrl.State.EventLog;
        for (int i = _lastEventIdx; i < log.Count; i++)
        {
            var ev = log[i];

            // 手动超进化会先后发出 OnEvolve 与 OnSuperEvolve 两条事件；
            // 合并为一次【超进化阻塞动画】，避免同一个随从连翻两次面。
            if (ev.Kind == CoreEvent.OnEvolve
                && i + 1 < log.Count
                && log[i + 1].Kind == CoreEvent.OnSuperEvolve
                && log[i + 1].Subject?.EntityId == ev.Subject?.EntityId)
            {
                continue;
            }

            EnqueueEvent(ev);
        }

        _lastEventIdx = log.Count;
        _lastHitBySuperEvolved = false;
    }

    private void EnqueueEvent(VmEvent ev)
    {
        int ownerPid = ev.Subject?.Snapshot?.PlayerId ?? (ev.PlayerId >= 0 ? ev.PlayerId : 1);
        Vector2 center = CenterOf(ev.Subject, ownerPid);
        long sid = ev.Subject?.EntityId ?? -1;

        bool hitBySuper = ev.KnockedBackBySuperEvolve || _lastHitBySuperEvolved;

        switch (ev.Kind)
        {
            case CoreEvent.OnAttack:
            {
                if (sid >= 0 && ev.Object != null)
                {
                    var subjRef = ev.Subject;
                    var objRef = ev.Object;
                    int atkPid = ownerPid;
                    int defPid = objRef.Value.Snapshot?.PlayerId ?? (1 - ownerPid);

                    _seq.Enqueue(new Seq()
                        .Then(CreateAttackLungeAnim(sid, subjRef, atkPid, objRef, defPid))
                        .Wait(0.26f));
                }
                break;
            }
            case CoreEvent.OnDamaged:
            {
                int dmg = ev.Amount;

                // 先在账上记一笔「已扣但还没播」的血量，让盾牌维持受击前的数值。
                if (sid >= 0 && dmg > 0)
                    _pendingLifeDelta[sid] = _pendingLifeDelta.GetValueOrDefault(sid) + dmg;

                _seq.Enqueue(new Seq()
                    .Do(() =>
                    {
                        Vector2 c = CenterOf(ev.Subject, ownerPid);
                        _vfx.PlayDamage(c, dmg);
                        if (dmg > 0) SpawnDamageFloat(c, dmg, false);
                        if (sid >= 0) _anims.PlayHitShake(sid);

                        // 播到这一帧才销账：盾牌数字与伤害飘字同帧跳变。
                        if (sid >= 0 && dmg > 0)
                        {
                            int left = _pendingLifeDelta.GetValueOrDefault(sid) - dmg;
                            if (left > 0) _pendingLifeDelta[sid] = left;
                            else _pendingLifeDelta.Remove(sid);
                            ApplyMotionsToWidgets();
                        }
                    })
                    .Wait(0.18f));
                break;
            }

            case CoreEvent.OnHealed:
            {
                int heal = ev.Amount;

                // 治疗同理但方向相反：显示治疗前的血量，播到该段才补上。
                if (sid >= 0 && heal > 0)
                    _pendingLifeDelta[sid] = _pendingLifeDelta.GetValueOrDefault(sid) - heal;

                _seq.Enqueue(new Seq()
                    .Do(() =>
                    {
                        Vector2 c = CenterOf(ev.Subject, ownerPid);
                        _vfx.PlayHeal(c, heal);
                        if (heal > 0) SpawnDamageFloat(c, heal, true);

                        if (sid >= 0 && heal > 0)
                        {
                            int left = _pendingLifeDelta.GetValueOrDefault(sid) + heal;
                            if (left < 0) _pendingLifeDelta[sid] = left;
                            else _pendingLifeDelta.Remove(sid);
                            ApplyMotionsToWidgets();
                        }
                    })
                    .Wait(0.16f));
                break;
            }

            case CoreEvent.OnDestroy:
            {
                if (sid >= 0 && ev.Subject?.Snapshot?.Zone == ZoneRef.Board)
                    EnsureDyingProxy(sid, ev.Subject);

                Vector2 unitCenter = center;
                if (sid >= 0 && _unitTops.TryGetValue(sid, out var t0))
                    unitCenter = t0 + new Vector2(BoardUnitWidget.UnitW * 0.5f, BoardUnitWidget.UnitH * 0.5f);

                if (hitBySuper && sid >= 0)
                {
                    Vector2 leaderCenter = LeaderCenterOf(ownerPid);
                    Vector2 toward = leaderCenter - unitCenter;

                    // 超进化击飞演出：替身棋子高速撞向所属主战者 → 主战者处爆开紫金粒子与斩击 → 销毁替身
                    _seq.Enqueue(new Seq()
                        .Do(() =>
                        {
                            _anims.PlayKnockToLeader(sid, toward);
                        })
                        .Wait(0.34f)
                        .Do(() =>
                        {
                            _vfx.PlayDestroy(leaderCenter);
                            SpawnBurst(leaderCenter, 24, 165f, new Color("C084FC"), 0.65f);
                            RemoveDyingProxy(sid);
                        })
                        .Wait(0.12f)
                        // 飞走之后再让幸存者合拢。
                        .Do(() => TriggerBoardReflow(ownerPid))
                        .Wait(0.22f));
                }
                else
                {
                    // 普通破坏演出：在原座位碎裂成蓝白光点并缩小消散
                    _seq.Enqueue(new Seq()
                        .Do(() =>
                        {
                            _vfx.PlayDestroy(unitCenter);
                            SpawnBurst(unitCenter, 22, 150f, new Color("93C5FD"), 0.65f);
                            if (sid >= 0) _anims.PlayLeave(sid);
                        })
                        .Wait(0.26f)
                        .Do(() =>
                        {
                            if (sid >= 0) RemoveDyingProxy(sid);
                        })
                        // 碎裂播完再合拢。
                        .Do(() => TriggerBoardReflow(ownerPid))
                        .Wait(0.22f));
                }
                break;
            }

            case CoreEvent.OnBanish:
            {
                if (sid >= 0 && ev.Subject?.Snapshot?.Zone == ZoneRef.Board)
                    EnsureDyingProxy(sid, ev.Subject);

                Vector2 unitCenter = center;
                if (sid >= 0 && _unitTops.TryGetValue(sid, out var t0))
                    unitCenter = t0 + new Vector2(BoardUnitWidget.UnitW * 0.5f, BoardUnitWidget.UnitH * 0.5f);

                _seq.Enqueue(new Seq()
                    .Do(() =>
                    {
                        _vfx.PlayBanish(unitCenter);
                        SpawnBurst(unitCenter, 18, 140f, new Color("A78BFA"), 0.60f);
                        if (sid >= 0) _anims.PlayLeave(sid);
                    })
                    .Wait(0.24f)
                    .Do(() =>
                    {
                        if (sid >= 0) RemoveDyingProxy(sid);
                    })
                    // 放逐播完再合拢。
                    .Do(() => TriggerBoardReflow(ownerPid))
                    .Wait(0.22f));
                break;
            }

            case CoreEvent.OnPlay:
            {
                // 按值捕获这张卡的定义。用成员变量的话，一回合内连续出牌
                // 会让后一张覆盖前一张，前面排队的动画全部画成同一张卡。
                bool isMine = ev.PlayerId < 0 || ev.PlayerId == _ctrl.MyPlayerId;
                var playedDef = ev.Subject?.Snapshot?.Def
                             ?? _ctrl.State.CardDefOf(ev.Subject?.Snapshot?.CardId ?? 0);
                if (!isMine && playedDef != null)
                    _seq.Enqueue(BuildEnemyPlayCardSeq(playedDef));
                break;
            }
            case CoreEvent.OnAbilityActivated:
            {
                // 按值捕获：AbilityDef 与卡定义都可能在后续被改写。
                var abDef = ev.ActivatedAbility;
                var cardDef = ev.Subject?.Snapshot?.Def
                           ?? _ctrl.State.CardDefOf(ev.Subject?.Snapshot?.CardId ?? 0);
                int pid2 = ev.PlayerId >= 0 ? ev.PlayerId : ownerPid;
                if (cardDef != null && abDef != null)
                    _seq.Enqueue(new Seq().Do(() => _toastStack?.PushToast(cardDef, abDef, pid2)));
                break;
            }

            case CoreEvent.OnStatsModified:
            {
                // 身材变化：接入视觉账本，动画播放前先抵消后端立即修改，播放时同步跳变（178 号文档 4.1）
                if (sid >= 0)
                {
                    int da = ev.Amount;
                    int dl = ev.SecondaryAmount;
                    bool buff = da + dl >= 0;
                    _pendingAtkDelta[sid] = _pendingAtkDelta.GetValueOrDefault(sid) - da;
                    _pendingLifeDelta[sid] = _pendingLifeDelta.GetValueOrDefault(sid) - dl;

                    _seq.Enqueue(new Seq().Do(() =>
                    {
                        _pendingAtkDelta[sid] = _pendingAtkDelta.GetValueOrDefault(sid) + da;
                        _pendingLifeDelta[sid] = _pendingLifeDelta.GetValueOrDefault(sid) + dl;
                        if (_pendingAtkDelta[sid] == 0) _pendingAtkDelta.Remove(sid);
                        if (_pendingLifeDelta[sid] == 0) _pendingLifeDelta.Remove(sid);
                        ApplyMotionsToWidgets();

                        var c = CenterOf(ev.Subject, ownerPid);
                        _anims.PlayStatPulse(sid, buff);
                        // 攻击/生命两个分量都显示：「+2/+2」「-2/-0」。
                        string S(int v) => (v >= 0 ? "+" : "") + v;
                        string txt = S(da) + "/" + S(dl);
                        if (buff) _vfx.PlayBuff(c, txt); else _vfx.PlayDebuff(c, txt);
                    }));
                }
                break;
            }

            case CoreEvent.OnKeywordModified:
            {
                if (sid >= 0)
                {
                    _seq.Enqueue(new Seq().Do(() =>
                    {
                        var c = CenterOf(ev.Subject, ownerPid);
                        int kind = ev.Amount;
                        if (kind == -99) _vfx.PlaySilence(c);
                        else if (kind > 0)
                        {
                            // 按实际被赋予的关键词挑贴图，不能一律用护盾徽章。
                            string key = ev.CounterName switch
                            {
                                "bane" => "badge_bane",
                                "drain" => "badge_drain",
                                "free_evolve" or "free_super_evolve" => "badge_free_evolve",
                                "max_attacks_per_turn" => "badge_multi_attack",
                                _ => "badge_shield",
                            };
                            _vfx.PlayKeywordGrant(c, key);
                        }
                    }));
                }
                break;
            }

            case CoreEvent.OnCardRevealed:
            {
                // 公开手牌：只是可见性变化，播一圈提示光即可。
                if (sid >= 0) RebuildHand();
                break;
            }
            case CoreEvent.OnEnterField:
            {
                // 入队瞬间先将随从设为隐身预备态（Alpha = 0），
                // 等队列真正轮到这一段播放时才钻出地面！
                if (sid >= 0) _anims.PrepareEnter(sid, BoardUnitWidget.UnitH);

                _seq.Enqueue(new Seq()
                    .Do(() =>
                    {
                        Vector2 c = CenterOf(ev.Subject, ownerPid);
                        _vfx.PlayEnterField(c);
                        SpawnBurst(c + new Vector2(0f, BoardUnitWidget.UnitH * 0.4f),
                                   12, 95f, new Color("A5B4FC"), 0.45f, -40f, 2.6f);
                        if (sid >= 0) _anims.PlayEnter(sid, BoardUnitWidget.UnitH);
                    })
                    .Wait(0.22f));
                break;
            }

            case CoreEvent.OnDraw:
            {
                // 只有我方抽牌才播「飞进手牌区」的动画。
                // 看起来像是自己在抽牌。
                bool isMine = ev.PlayerId < 0 || ev.PlayerId == _ctrl.MyPlayerId;

                if (isMine)
                {
                    _seq.Enqueue(new Seq()
                        .Then(CreateDrawFlyIn())
                        .Do(RebuildHand));
                }
                else
                {
                    // 敌方抽牌：只在屏幕右上（敌方牌库计数）给一个轻微提示
                    _seq.Enqueue(new Seq()
                        .Do(() => _rightCol?.QueueRedraw())
                        .Wait(0.12f));
                }
                break;
            }

            case CoreEvent.TurnStart:
                _seq.Enqueue(new Seq()
                    .Do(() => _rightCol?.QueueRedraw())
                    .Wait(0.18f));
                break;

            case CoreEvent.TurnEnd:
                _seq.Enqueue(new Seq()
                    .Do(() => _rightCol?.QueueRedraw())
                    .Wait(0.15f));
                break;

            case CoreEvent.OnTransform:
                _seq.Enqueue(new Seq()
                    .Do(() => _vfx.PlayTransform(CenterOf(ev.Subject, ownerPid)))
                    .Wait(0.16f));
                break;

            // 第三层（阻塞性动画）：进化与超进化标记 MarkBlocking(true)！
            // 一旦进入队列，IsInputBlocked 立即为 true，玩家必须等待进化动画播完才能继续操作！
            case CoreEvent.OnEvolve:
                // 后端已结算 +2/+2，但翻面动画还排在队列里。
                // 先挂进「未播进化」账本，棋子保持进化前的外框与身材。
                if (sid >= 0) _pendingEvolveVisual.Add(sid);

                _seq.Enqueue(new Seq()
                    .MarkBlocking(true)
                    .Do(() =>
                    {
                        // 192 号文档 3-A：CenterOf 给的是**新槽位**中心，
                        // 不补这份偏移，金色光柱会劈在旁边的空地上。
                        Vector2 c = CenterOf(ev.Subject, ownerPid)
                                   + (sid >= 0 ? _anims.MotionOf(sid).LayoutOffset : Vector2.Zero);
                        _vfx.PlayEvolve(c, false);
                        SpawnBurst(c, 26, 170f, new Color("F59E0B"), 0.65f, -30f, 3.2f);
                        if (sid >= 0)
                        {
                            // 翻面开始的这一刻才切换成进化态：金框与身材同帧到位。
                            _pendingEvolveVisual.Remove(sid);
                            ApplyMotionsToWidgets();
                            _anims.PlayEvolve(sid, false);
                        }
                    })
                    .Wait(0.58f));
                break;

            case CoreEvent.OnSuperEvolve:
                if (sid >= 0) _pendingEvolveVisual.Add(sid);

                _seq.Enqueue(new Seq()
                    .MarkBlocking(true)
                    .Do(() =>
                    {
                        Vector2 c = CenterOf(ev.Subject, ownerPid)
                                   + (sid >= 0 ? _anims.MotionOf(sid).LayoutOffset : Vector2.Zero);
                        _vfx.PlayEvolve(c, true);
                        SpawnBurst(c, 32, 200f, new Color("C084FC"), 0.70f, -40f, 3.5f);
                        if (sid >= 0)
                        {
                            _pendingEvolveVisual.Remove(sid);
                            ApplyMotionsToWidgets();
                            _anims.PlayEvolve(sid, true);
                        }
                    })
                    .Wait(0.58f));
                break;
        }
    }

    /// 敌方手牌区中心（顶部约 (265,4) 起的一排牌背）。
    private Vector2 EnemyHandAnchor()
    {
        var vp = GetEffectiveViewportSize();
        float sx = vp.X / 1280f;
        return new Vector2(265f * sx, 48f * (vp.Y / 720f));
    }

    /// 敌方出牌：一张牌背从敌方手牌区微微抬起并放大。
    private Anim CreateAttackLungeAnim(
        long atkId, EntityRef? atkRef, int atkPid,
        EntityRef? defRef, int defPid)
    {
        BoardUnitWidget actor = null;
        Vector2 startTopLeft = Vector2.Zero;
        Vector2 targetDelta = Vector2.Zero;
        bool hitFired = false;

        void SetStationaryVisible(bool vis)
        {
            // 只隐藏绘制，绝不改 Visible：
            // 表现就是「一个随从攻击，其他随从瞬间位移」。
            foreach (var wd in BoardUnitsOf(_boardAlly).Concat(BoardUnitsOf(_boardFoe)))
                if (wd.Entity != null && wd.Entity.EntityId == atkId) wd.SuppressDraw = !vis;
            if (_dyingProxies.TryGetValue(atkId, out var dp) && IsInstanceValid(dp))
                dp.SuppressDraw = !vis;
        }

        return new Anim(0.34f, Ease.Linear, v =>
        {
            if (actor == null)
            {
                // 第一帧才建节点：入队时建会让多段动画同时抢同一个位置。
                RuntimeEntity ent = null;
                if (!_lastBoardEntities.TryGetValue(atkId, out ent) && atkRef?.Snapshot != null)
                {
                    var sn = atkRef.Value.Snapshot;
                    var df = sn.Def ?? _ctrl.State.CardDefOf(sn.CardId);
                    if (df != null)
                    {
                        ent = new RuntimeEntity
                        {
                            EntityId = sn.EntityId,
                            EntrySerial = sn.EntrySerial,
                            Def = df,
                            PlayerId = sn.PlayerId,
                            Attack = sn.Attack,
                            Life = Math.Max(1, sn.Life),
                            MaxLife = sn.MaxLife,
                            Cost = sn.Cost,
                            IsEvolved = sn.IsEvolved,
                            IsSuperEvolved = sn.IsSuperEvolved,
                        };
                    }
                }
                if (ent?.Def == null || _overlayLayer == null) return;

                Vector2 atkCenter = CenterOf(atkRef, atkPid);
                Vector2 defCenter = CenterOf(defRef, defPid);
                startTopLeft = _unitTops.TryGetValue(atkId, out var tl)
                    ? tl
                    : atkCenter - new Vector2(BoardUnitWidget.UnitW * 0.5f,
                                              BoardUnitWidget.UnitH * 0.5f);
                targetDelta = defCenter - atkCenter;

                actor = new BoardUnitWidget();
                actor.Setup(ent, false, false);
                actor.VisualLifeOffset = _pendingLifeDelta.GetValueOrDefault(atkId, 0);
                actor.MouseFilter = MouseFilterEnum.Ignore;
                actor.Position = startTopLeft;
                actor.ZIndex = 62;
                _overlayLayer.AddChild(actor);

                SetStationaryVisible(false);
            }

            if (!IsInstanceValid(actor)) return;

            Vector2 offset;
            float scale;
            var dir = targetDelta.Length() > 0.01f ? targetDelta.Normalized() : Vector2.Zero;
            if (v < 0.25f)
            {
                float k = Ease.OutQuad(v / 0.25f);
                offset = -dir * (18f * k);
                scale = 1f + 0.12f * k;
            }
            else if (v < 0.52f)
            {
                float k = Ease.InQuad((v - 0.25f) / 0.27f);
                Vector2 windup = -dir * 18f;
                offset = windup.Lerp(targetDelta * 0.84f, k);
                scale = 1.12f + 0.06f * k;
            }
            else
            {
                if (!hitFired)
                {
                    hitFired = true;
                    Vector2 atkC = CenterOf(atkRef, atkPid);
                    Vector2 defC = CenterOf(defRef, defPid);
                    _vfx?.PlayAttackLunge(null, atkC, defC);
                }
                float k = Ease.OutCubic((v - 0.52f) / 0.48f);
                offset = targetDelta * (0.84f * (1f - k));
                scale = 1.18f - 0.18f * k;
            }

            // 194 号文档 缺陷 1：冲锋这 0.34 秒里必须实时同步视觉账本。
            // 表现为血量显示滞后，撞上去那一刻才突然跳到正确值。
            if (actor != null && IsInstanceValid(actor))
            {
                actor.VisualLifeOffset = _pendingLifeDelta.GetValueOrDefault(atkId, 0);
                actor.VisualAttackOffset = _pendingAtkDelta.GetValueOrDefault(atkId, 0);
            }

            actor.Position = startTopLeft + offset;
            actor.Scale = new Vector2(scale, scale);
        }, () =>
        {
            if (actor != null && IsInstanceValid(actor)) actor.QueueFree();
            SetStationaryVisible(true);
        });
    }

    /// 敌方出牌：从我方手牌区方向飞出一张**完整正面卡**，停留 1 秒后淡出。
    /// 节点必须在轮到这一段播放时才创建 ——
    private Seq BuildEnemyPlayCardSeq(ShadowverseFan.KernelV3.Ast.CardDef def)
    {
        CardVisualWidget widget = null;
        Vector2 from = Vector2.Zero;
        Vector2 showPos = Vector2.Zero;

        return new Seq()
            .Then(new Anim(0.28f, Ease.OutCubic, v =>
            {
                if (widget == null && _overlayLayer != null)
                {
                    from = EnemyHandAnchor();
                    showPos = from + new Vector2(0f, 68f);

                    widget = new CardVisualWidget();
                    widget.Setup(def, _ctrl.Store.CardPrinter, showCopyPips: false);
                    widget.SetCardSize(138f, 182f);
                    widget.MouseFilter = MouseFilterEnum.Ignore;
                    widget.Position = from;
                    widget.ZIndex = 64;
                    _overlayLayer.AddChild(widget);
                }
                if (widget == null || !IsInstanceValid(widget)) return;
                widget.Position = from.Lerp(showPos, v);
                widget.Scale = Vector2.One * (0.85f + 0.15f * v);
                widget.Modulate = new Color(1, 1, 1, v);
            }))
            // 停留时长：敌方出牌的卡面亮多久再淡出。
            .Wait(0.75f)
            .Then(new Anim(0.26f, Ease.InCubic, v =>
            {
                if (widget == null || !IsInstanceValid(widget)) return;
                widget.Position = showPos.Lerp(showPos + new Vector2(0f, -28f), v);
                widget.Modulate = new Color(1, 1, 1, 1f - v);
            }, () =>
            {
                if (widget != null && IsInstanceValid(widget)) widget.QueueFree();
            }));
    }
    private Anim CreateDrawFlyIn()
    {
        if (_overlayLayer == null)
            return new Anim(0f, Ease.Linear, _ => { });

        var vp = GetEffectiveViewportSize();
        var card = new PanelContainer();
        card.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            new Color("1A2438"), SvWbTheme.AccentCyan, 8, 2, 10));
        card.Size = new Vector2(64, 88);
        var from = new Vector2(vp.X + 20f, vp.Y - 124f);
        var to = new Vector2(vp.X - 160f, vp.Y - 110f);
        card.Position = from;
        card.MouseFilter = MouseFilterEnum.Ignore;
        card.ZIndex = 57;
        _overlayLayer.AddChild(card);

        return new Anim(0.22f, Ease.OutCubic, v =>
        {
            if (!IsInstanceValid(card)) return;
            card.Position = from.Lerp(to, v);
            card.Modulate = new Color(1, 1, 1, 1f - Mathf.Max(0f, (v - 0.7f) / 0.3f));
        }, () => { if (IsInstanceValid(card)) card.QueueFree(); });
    }

    private static IEnumerable<BoardUnitWidget> BoardUnitsOf(Node container)
    {
        if (container == null) yield break;
        foreach (var child in container.GetChildren())
        {
            if (child is BoardUnitWidget w) { yield return w; continue; }
            foreach (var sub in BoardUnitsOf(child)) yield return sub;
        }
    }

    private void ApplyMotionsToWidgets()
    {
        ApplyMotionsIn(_boardAlly);
        ApplyMotionsIn(_boardFoe);

        foreach (var kv in _dyingProxies)
        {
            if (IsInstanceValid(kv.Value))
            {
                kv.Value.ApplyMotion(_anims.MotionOf(kv.Key));
                kv.Value.VisualLifeOffset = _pendingLifeDelta.GetValueOrDefault(kv.Key, 0);
                kv.Value.HideEvolveVisual = _pendingEvolveVisual.Contains(kv.Key);
            }
        }

        // 主战者的盾牌同样要延后跳变
        if (_allyLeader?.Leader != null)
            _allyLeader.VisualLifeOffset =
                _pendingLifeDelta.GetValueOrDefault(_allyLeader.Leader.EntityId, 0);
        if (_foeLeader?.Leader != null)
            _foeLeader.VisualLifeOffset =
                _pendingLifeDelta.GetValueOrDefault(_foeLeader.Leader.EntityId, 0);
    }

    private void ApplyMotionsIn(Node container)
    {
        if (container == null || _anims == null) return;
        foreach (var w in BoardUnitsOf(container))
        {
            if (w.Entity == null) continue;
            w.ApplyMotion(_anims.MotionOf(w.Entity.EntityId));

            // 视觉血量 / 进化延迟：账本上是「已扣但未播」的部分
            w.VisualAttackOffset = _pendingAtkDelta.GetValueOrDefault(w.Entity.EntityId, 0);
            w.VisualLifeOffset = _pendingLifeDelta.GetValueOrDefault(w.Entity.EntityId, 0);
            w.HideEvolveVisual = _pendingEvolveVisual.Contains(w.Entity.EntityId);

            // 不再用控件的实时坐标回写 _unitTops / _unitCenters。
            // 坐标一律只信 ComputeSlotTopLeft。
        }
    }

    private void SpawnBurst(Vector2 globalPos, int count, float spread, Color tint,
                            float life = 0.7f, float gravity = 60f, float size = 3.2f)
    {
        if (_overlayLayer == null) return;
        var b = new ParticleBurst();
        _overlayLayer.AddChild(b);
        b.Setup(globalPos, count, spread, tint, life, gravity, size);
    }

    private void SpawnDamageFloat(Vector2 center, int amount, bool heal)
    {
        if (amount == 0 || _overlayLayer == null) return;
        var f = new DamageFloat();
        _overlayLayer.AddChild(f);
        f.Setup(amount, center, heal);
    }

    /// 拖拽攻击时刷新所有敌方单位的目标态。
    /// 原因来自 Combat.CanAttack 的具体拒绝理由，不是笼统的「不能攻击」。
    private void RefreshAttackTargetStates(Vector2 pointer)
    {
        if (_attacker == null || _ctrl == null) return;

        HashSet<long> legal = null;
        try { legal = _ctrl.LegalAttackTargets(_attacker); }
        catch { }

        // 命中判定用控件真实矩形，不用 _unitCenters 的距离：
        // _unitCenters 是上一帧的缓存，已阵亡随从的残留坐标会让判定飘到空地。
        BoardUnitWidget hoveredW = null;
        foreach (var wd in BoardUnitsOf(_boardFoe))
        {
            if (wd.Entity == null || !IsInstanceValid(wd)) continue;
            if (wd.GetGlobalRect().HasPoint(pointer)) { hoveredW = wd; break; }
        }
        long hoveredId = hoveredW?.Entity?.EntityId ?? -1;
        bool hoverLeader = _foeLeader != null && IsInstanceValid(_foeLeader)
                           && _foeLeader.GetGlobalRect().HasPoint(pointer);

        foreach (var wd in BoardUnitsOf(_boardFoe))
        {
            var e = wd.Entity;
            if (e == null) continue;
            bool isLegal = legal != null && legal.Contains(e.EntityId);
            bool hover = e.EntityId == hoveredId;
            string reason = null;
            if (!isLegal && hover)
            {
                try
                {
                    _ctrl.Runner.Combat.CanAttack(_attacker, e, out string why);
                    reason = why;
                }
                catch { reason = "不可攻击"; }
            }
            wd.SetAttackTargetState(isLegal, hover, reason);
        }

        // 敌方主战者
        if (_foeLeader != null)
        {
            int lid = _ctrl.State?.Players[1].Leader?.EntityId ?? -1;
            bool isLegal = legal != null && legal.Contains(lid);
            bool hover = hoverLeader;
            string reason = null;
            if (!isLegal && hover)
            {
                try
                {
                    _ctrl.Runner.Combat.CanAttack(_attacker, _ctrl.State.Players[1].Leader, out string why);
                    reason = why;
                }
                catch { reason = "不可攻击"; }
            }
            _foeLeader.SetAttackTargetState(isLegal, hover, reason);
        }
    }

    /// 拖拽结束时把所有单位的目标态清空。
    private void ClearAttackTargetStates()
    {
        foreach (var wd in BoardUnitsOf(_boardFoe)) wd.SetAttackTargetState(false, false);
        _foeLeader?.SetAttackTargetState(false, false);
    }
    private void ReleaseAttack(Vector2 screenPos)
    {
        // 必须在最前面清态：玩家拖起来又松手取消时，敌方身上的红框/准星
        // 没有这一句就永远留在屏幕上。
        ClearAttackTargetStates();

        _field.IsDraggingAttack = false;
        _field.QueueRedraw();
        _anims.ClearAiming();

        if (_attacker == null) return;

        // 只有在阻塞状态（IsInputBlocked）下才拒绝攻击；
        // 普通非阻塞动画播放期间完全允许发起攻击，攻击动画会自动排进 _seq 尾部！
        if (IsInputBlocked)
        {
            _attacker = null;
            RebuildBoards();
            return;
        }

        var atk = _attacker;
        _attacker = null;

        var legal = _ctrl.LegalAttackTargets(atk);

        var foeLeader = _ctrl.Leader(1);
        if (foeLeader != null && legal.Contains(foeLeader.EntityId)
            && _foeLeader.GetGlobalRect().HasPoint(screenPos))
        {
            _lastHitBySuperEvolved = atk.IsSuperEvolved;
            if (IsRemote) { RemoteAttack(atk.EntityId, foeLeader.EntityId); return; }
            _ctrl.TryAttack(atk, foeLeader, out _);
            Rebuild();
            return;
        }

        foreach (var w in BoardUnitsOf(_boardFoe))
        {
            if (w.Entity == null) continue;
            if (!w.GetGlobalRect().HasPoint(screenPos)) continue;
            if (!legal.Contains(w.Entity.EntityId)) continue;

            _lastHitBySuperEvolved = atk.IsSuperEvolved;
            if (IsRemote) { RemoteAttack(atk.EntityId, w.Entity.EntityId); return; }
            _ctrl.TryAttack(atk, w.Entity, out _);
            Rebuild();
            return;
        }
    }

    /// 手牌控件池。数量只跟手牌张数走，不随布局变化重建。
    private readonly List<CardVisualWidget> _handWidgets = new();
    private Control _handTray;

    private void RebuildHand()
    {
        if (_handLayer == null || _ctrl == null) return;

        var hand = _ctrl.Hand(0);
        int n = hand.Count;

        // 多退少补：只在手牌张数变化时增删控件。
        // 每帧都会把全部手牌销毁重建，一秒钟造出上百个控件。
        while (_handWidgets.Count > n)
        {
            var last = _handWidgets[^1];
            _handWidgets.RemoveAt(_handWidgets.Count - 1);
            if (IsInstanceValid(last)) last.QueueFree();
        }
        while (_handWidgets.Count < n)
        {
            var nw = new CardVisualWidget();
            _handLayer.AddChild(nw);
            _handWidgets.Add(nw);
        }

        // 逐张换绑：牌变了才重新 Setup，同一个实体只刷新运行时数值。
        for (int i = 0; i < n; i++)
        {
            var card = hand[i];
            var wd = _handWidgets[i];
            if (!IsInstanceValid(wd)) continue;
            wd.Rebind(card.Def, card, _store.CardPrinter);
            BindHandCardClicks(wd, card);

            // 专题二：按当前 PP 刷新这张手牌的形态与显示费用（决定光圈颜色）。
            var (mode, displayCost) = _ctrl.Runner.EvaluateHandCardPresentation(
                _ctrl.MyPlayerId, card, _ctrl.IsMyTurn && !_ctrl.IsWaitingForInput);
            wd.SetHandPlayState(mode, displayCost);
        }

        LayoutHandWidgetsOnly();
    }

    /// 给手牌控件挂点击与右键回调（先清空再挂，避免复用后叠加）。
    private void BindHandCardClicks(CardVisualWidget wd, RuntimeEntity card)
    {
        wd.ClearClickHandlers();

        var bound = card;
        wd.OnLeftClick += _ =>
        {
            if (!_seq.Busy && _pending != null && IsInstanceValid(_pending)
                && _pending.TryPickBoardOrHandEntity(bound.EntityId))
                return;

            _actionPanel.ShowForEntity(bound);
            if (!IsInputBlocked && _ctrl.IsInFuseMode && !ReferenceEquals(_ctrl.FuseBaseCard, bound))
            {
                _ctrl.ToggleFuseMaterial(bound);
                _actionPanel.ShowForEntity(_ctrl.FuseBaseCard);
                RebuildHand();
                // RebuildHand 只重排位置，不刷候选高亮 ——
                // 必须补一次 ApplyChoiceHighlightToBoards，否则手牌顶的
                // 「✔ 已选 / ▼ 可选」标记与绿框点了没反应（179 号文档 D3）。
                ApplyChoiceHighlightToBoards();
                return;
            }
            if (IsInputBlocked) return;

            // 若这次按下发生在「缩小态 -> 放大态」那一瞬间，
            // 用按下时按原布局算出的那张牌，而不是重建后正好压在这个位置的牌。
            var pressed = _pressedCard;
            _pressedCard = null;
            _draggingCard = pressed ?? bound;
            _draggingPlay = true;
        };
        wd.OnRightClick += _ => _actionPanel.ShowForEntity(bound);
    }

    /// 纯几何重排：只改位置与尺寸，零节点分配。
    private void LayoutHandWidgetsOnly()
    {
        if (_handLayer == null || _ctrl == null) return;

        var hand = _ctrl.Hand(0);
        int n = hand.Count;

        var vp = GetEffectiveViewportSize();
        float sx = vp.X / DesignW;

        // 手牌尺寸与距窗口底部距离（HandTrayBottomGap = 8px）保持恒定，不随窗口宽度纵向膨胀。
        float t = Ease.OutCubic(Mathf.Clamp(_handAnim, 0f, 1f));
        float cardW = Mathf.Lerp(88f, 138f, t);
        float cardH = Mathf.Lerp(116f, 182f, t);

        // 手牌托盘固定在**右下角、能量点面板正下方**，右边界贴窗口内边距。
        // ⚠ 绝不能用「指令栏左边缘」当右边界：那会把整块手牌向左推 240px，
        // （见 LayoutBattlefield 里 _rightCol 的 Y 偏移）。
        float rightEdge = vp.X - 14f;

        float minLeft = Mathf.Lerp(750f, 420f, t) * sx;
        float maxTrayW = Mathf.Max(220f, rightEdge - minLeft);

        float idealStep = cardW + Mathf.Lerp(4f, 6f, t);
        float neededW = n <= 0 ? 180f : cardW + (n - 1) * idealStep + 20f;
        float trayW = Mathf.Clamp(neededW, 180f, maxTrayW);
        float trayLeft = rightEdge - trayW;
        float bottomY = vp.Y - HandTrayBottomGap;
        float trayH = cardH + 14f;
        float trayTop = bottomY - trayH;

        if (_handTray == null || !IsInstanceValid(_handTray))
        {
            _handTray = new Control { MouseFilter = MouseFilterEnum.Ignore };
            _handLayer.AddChild(_handTray);
        }
        _handTray.Position = new Vector2(trayLeft, trayTop);
        _handTray.Size = new Vector2(trayW, trayH);

        // 记下当前手牌区矩形，供 _Input 判断「按下是否落在手牌区」。
        _handRect = new Rect2(trayLeft, trayTop, trayW, trayH);
        _handHitRects.Clear();

        if (n == 0) return;

        float stepX = n == 1 ? 0f : Mathf.Min(idealStep, (trayW - 20f - cardW) / (n - 1));
        float startX = trayLeft + 10f;

        for (int i = 0; i < n && i < _handWidgets.Count; i++)
        {
            var wd = _handWidgets[i];
            if (!IsInstanceValid(wd)) continue;
            wd.Position = new Vector2(startX + i * stepX, trayTop + 7f);
            wd.SetCardSize(cardW, cardH);
            _handHitRects.Add((new Rect2(wd.Position, new Vector2(cardW, cardH)), hand[i]));
        }
    }

    /// 离场动画播完后调用：让本侧所有被钉在旧槽位的幸存者滑到新槽位。
    /// 必须等 RemoveDyingProxy 之后 —— 先看着阵亡者碎裂/击飞播完，
    private void TriggerBoardReflow(int playerId)
    {
        if (_ctrl == null || _anims == null) return;
        var ids = _ctrl.Board(playerId).Take(5).Select(e => (long)e.EntityId).ToList();
        _anims.PlayLayoutReflow(ids);
    }

    /// 该点是否落在某个合法候选（棋子 / 主战者）上。
    private bool HitAnyCandidate(Vector2 at)
    {
        var pending = _ctrl?.EffectivePendingChoice;
        if (pending == null) return false;

        foreach (var id in pending.Candidates)
        {
            foreach (var w in BoardUnitsOf(_boardAlly).Concat(BoardUnitsOf(_boardFoe)))
            {
                if (w.Entity == null || w.Entity.EntityId != id) continue;
                if (w.GetGlobalRect().HasPoint(at)) return true;
            }
            if (_allyLeader?.Leader?.EntityId == id
                && _allyLeader.GetGlobalRect().HasPoint(at)) return true;
            if (_foeLeader?.Leader?.EntityId == id
                && _foeLeader.GetGlobalRect().HasPoint(at)) return true;

            // 手牌候选：如「选择 1 张手牌舍弃」
            foreach (var (rect, card) in _handHitRects)
                if (card != null && card.EntityId == id && rect.HasPoint(at)) return true;
        }
        return false;
    }

    /// 按当前已布局的手牌矩形做命中判定。
    private RuntimeEntity HitTestHandCard(Vector2 at)
    {
        foreach (var (rect, card) in _handHitRects)
        {
            if (rect.HasPoint(at)) return card;
        }
        return null;
    }

    // ---------------------------------------------------------------- 输入

    /// 该屏幕坐标是否落在左上角详情弹窗（含二级历史弹窗）内。
    // 必须问面板自己的子控件矩形：本类继承 Control，Size.Y 恒为 0，
    // 于是 _Input 先 HidePanel，弹窗里的进化/启动按钮永远点不中。
    private bool IsPointOnActionPanel(Vector2 globalPos)
        => _actionPanel != null && _actionPanel.HasGlobalPoint(globalPos);

    /// 该屏幕坐标是否落在手牌区、场上随从或纹章槽上。
    private bool IsPointOnAnyCardOrUnit(Vector2 globalPos)
    {
        // 展开态要判是否真的命中了某张手牌：手牌少时托盘里大块是空白，
        // 直接按矩形判会把「点托盘缝隙」也当成点中卡牌，弹窗就关不掉了。
        if (_handExpanded ? HitTestHandCard(globalPos) != null : _handRect.HasPoint(globalPos))
            return true;

        if (_boardAlly != null)
            foreach (var w in BoardUnitsOf(_boardAlly))
                if (IsInstanceValid(w) && w.GetGlobalRect().HasPoint(globalPos)) return true;
        if (_boardFoe != null)
            foreach (var w in BoardUnitsOf(_boardFoe))
                if (IsInstanceValid(w) && w.GetGlobalRect().HasPoint(globalPos)) return true;

        // 双方主战者：点它会打开详情面板，不该同时把手牌收起来。
        if (_allyLeader != null && IsInstanceValid(_allyLeader)
            && _allyLeader.GetGlobalRect().HasPoint(globalPos)) return true;
        if (_foeLeader != null && IsInstanceValid(_foeLeader)
            && _foeLeader.GetGlobalRect().HasPoint(globalPos)) return true;

        // 纹章槽：只认**非空**槽位。空槽点上去是地面，不该豁免 ——
        // 否则每局开头 5 个空槽各自一块 44px 的死区，点哪儿都不收手牌。
        var sz = GetEffectiveViewportSize();
        var allyCenters = BattlefieldCanvas.GetAllyCrestCenters(sz);
        var allyCrests = _ctrl?.Crests(0);
        for (int i = 0; i < allyCenters.Length && allyCrests != null && i < allyCrests.Count; i++)
            if (allyCrests[i] != null && globalPos.DistanceTo(allyCenters[i]) <= 22f) return true;

        var foeCenters = BattlefieldCanvas.GetEnemyCrestCenters(sz);
        var foeCrests = _ctrl?.Crests(1);
        for (int i = 0; i < foeCenters.Length && foeCrests != null && i < foeCrests.Count; i++)
            if (foeCrests[i] != null && globalPos.DistanceTo(foeCenters[i]) <= 22f) return true;

        return false;
    }

    /// 手牌收起豁免：命中任一情况说明玩家不是「点空地」，手牌保持展开。
    private bool IsHandCollapseExempt(Vector2 globalPos)
    {
        // 豁免 1：正在选目标（此时点击是游戏输入，不是界面操作）
        if (_ctrl != null && _ctrl.IsWaitingForInput) return true;
        // 豁免 2a：书页统计弹窗正打开时，点它内部任何地方都不收起手牌。
        // 只豁免 52x52 的按钮本身不够 —— 弹窗会盖住大半个屏幕。
        if (_infoModal != null && IsInstanceValid(_infoModal) && _infoModal.Visible) return true;
        // 豁免 2b：右侧指令栏（能量点+1 / 结束回合）。
        // 后手玩家经常展开手牌算费用再点 +1，那一下不该把手牌缩回去。
        if (_rightCol != null && IsInstanceValid(_rightCol)
            && _rightCol.GetGlobalRect().HasPoint(globalPos)) return true;
        // 豁免 2c：左侧书页 / 左上角菜单
        if (_pageBtn != null && IsInstanceValid(_pageBtn)
            && _pageBtn.GetGlobalRect().HasPoint(globalPos)) return true;
        if (_menuBtn != null && IsInstanceValid(_menuBtn)
            && _menuBtn.GetGlobalRect().HasPoint(globalPos)) return true;
        // 豁免 3：正在拖拽攻击，或点在场上单位/纹章/手牌上
        if (_attacker != null) return true;
        if (IsPointOnAnyCardOrUnit(globalPos)) return true;
        // 豁免 4：点在左上角详情弹窗内部
        if (IsPointOnActionPanel(globalPos)) return true;
        return false;
    }

    public override void _Input(InputEvent @event)
    {
        if (@event is InputEventMouseMotion mm && _draggingPlay && _draggingCard != null)
        {
            _dragTarget = mm.Position;

            const float PLAY_THRESHOLD = 20f;
            if (!_dragFollow && mm.Position.Y < PlayLineY - PLAY_THRESHOLD)
                BeginDragFollow();
            return;
        }

        // ---- 发动前预选：右键或点空白处取消 ----
        // 取消是零成本的。结算中必选（已抽牌 / 已发现）不允许反悔。
        if (_ctrl != null && _ctrl.CanCancelPending)
        {
            if (@event is InputEventMouseButton rmb
                && rmb.Pressed && rmb.ButtonIndex == MouseButton.Right)
            {
                // 网络上行统一由 Controller 收敛（179 号文档 暗坑二）：
                // 权威端第二包必然被丢弃，只留下并发抖动与日志脏数据。
                _ctrl.CancelPendingChoice();
                Rebuild();
                GetViewport().SetInputAsHandled();
                return;
            }

            if (@event is InputEventMouseButton lmb
                && lmb.Pressed && lmb.ButtonIndex == MouseButton.Left)
            {
                // 点在模式弹窗 / 查看战场 / 多选确认按钮上时交给控件自己处理。
                // 预选阶段任何模式都点不了，一点就被当成「点空白取消」。
                if (_pending != null && IsInstanceValid(_pending)
                    && _pending.IsPointOnOverlayUi(lmb.GlobalPosition))
                    return;

                // 191 号文档 问题 4：预选阶段点空白必须能放弃本次进化/出牌。
                // 客机模式本地不跑 VM，Runner 里永远空；必须读远端快照带来的那一份。
                var pc = _ctrl.EffectivePendingChoice;
                bool onTarget = pc != null && pc.Kind == ChoiceKind.SelectTarget
                                && HitAnyCandidate(lmb.GlobalPosition);
                bool cancelOnBlank = pc != null
                    && (pc.Kind == ChoiceKind.SelectTarget
                        // 模式抉择：只要没点在挂起弹窗的 UI 上就算点空白
                        || pc.Kind == ChoiceKind.SelectMode);
                if (cancelOnBlank && !onTarget)
                {
                    // 同上：发包由 Controller 统一负责，不在这里重复。
                    _ctrl.CancelPendingChoice();
                    Rebuild();
                    GetViewport().SetInputAsHandled();
                    return;
                }
            }
        }


        if (@event is not InputEventMouseButton mb || mb.ButtonIndex != MouseButton.Left) return;

        // ---- 左上角详情弹窗消隐 ----
        // 规则：点在弹窗自身、手牌、场上单位/纹章之外 → 关闭。
        if (mb.Pressed && _actionPanel != null && _actionPanel.Visible
            && !IsPointOnActionPanel(mb.GlobalPosition)
            && !IsPointOnAnyCardOrUnit(mb.GlobalPosition))
        {
            _actionPanel.HidePanel();
        }

        // ---- 手牌展开态：只有点到**真正的空白**才收起 ----
        // 拖拽中不收起：手上的牌还举着，这时候收手牌会把它一起抹掉。
        if (mb.Pressed && _handExpanded && !_draggingPlay
            && !_handRect.HasPoint(mb.GlobalPosition)
            && !IsHandCollapseExempt(mb.GlobalPosition))
        {
            _handExpanded = false;
            RebuildHand();
            return;
        }

        // ---- 手牌区：按下即展开 ----
        // 在按下时也会触发拖拽，所以必须靠 _draggingPlay 做互斥。
        if (mb.Pressed && !_handExpanded && !_draggingPlay && _handRect.HasPoint(mb.GlobalPosition))
        {
            // 按下这一刻必须**先按当前（缩小态）布局**算出命中的是哪张牌。
            // 表现就是「拖出来的不是我按的那张」。
            _pressedCard = HitTestHandCard(mb.GlobalPosition);

            _handExpanded = true;
            RebuildHand();
            // 若正在选目标或融合选材，第一次点击仅展开手牌，吞掉事件防止盲选误触（178 号文档 3.2）
            if (_ctrl.IsWaitingForInput || _ctrl.IsInFuseMode)
            {
                _pressedCard = null;
                GetViewport().SetInputAsHandled();
            }
            return;
        }

        if (!mb.Pressed && _draggingPlay && _draggingCard != null)
        {
            if (IsInputBlocked)
            {
                _draggingPlay = false;
                _draggingCard = null;
                _field.IsDraggingPlayCard = false;
                _field.QueueRedraw();
                EndDragFollow();
                RebuildHand();
                return;
            }

            _draggingPlay = false;
            var card = _draggingCard;
            _draggingCard = null;
            _field.IsDraggingPlayCard = false;
            _field.QueueRedraw();

            // 松手判定必须与拖拽时的高亮用同一条动态线。
            // 松手却判为不出牌。
            bool shouldPlay = _dragFollow && mb.GlobalPosition.Y < PlayLineY;
            EndDragFollow();

            if (shouldPlay)
            {
                SpawnBurst(_dragPos, 26, 190f, new Color("FDE68A"), 0.62f, -20f, 3.0f);
                if (IsRemote) { RemotePlayCard(card.EntityId); return; }
                _ctrl.TryPlayCard(card, out _);
                Rebuild();
            }
            else
            {
                RebuildHand();
            }
        }
    }

    private void BeginDragFollow()
    {
        if (_draggingCard == null) return;
        _dragFollow = true;

        _dragGhost = new CardVisualWidget();
        _dragGhost.Setup(_draggingCard.Def, _store.CardPrinter, 0, 3, false);
        _dragGhost.SetCardSize(150f, 198f);
        _dragGhost.MouseFilter = MouseFilterEnum.Ignore;
        _dragGhost.ZIndex = 55;
        _dragGhost.Modulate = new Color(1, 1, 1, 0.94f);
        _overlayLayer.AddChild(_dragGhost);

        _dragPos = _dragTarget;
        _dragGhost.Position = _dragPos - new Vector2(75f, 99f);
    }

    private void EndDragFollow()
    {
        _dragFollow = false;
        if (_dragGhost != null && IsInstanceValid(_dragGhost))
            _dragGhost.QueueFree();
        _dragGhost = null;
    }

    private void StepDragFollow(float dt)
    {
        if (!_dragFollow || _dragGhost == null || !IsInstanceValid(_dragGhost)) return;

        float k = 1f - Mathf.Pow(0.001f, dt * 1.9f);
        _dragPos = _dragPos.Lerp(_dragTarget, Mathf.Clamp(k, 0f, 1f));
        _dragGhost.Position = _dragPos - new Vector2(75f, 99f);

        float inHand = Mathf.Clamp((PlayLineY - _dragPos.Y) / 120f, 0f, 1f);
        _dragGhost.Scale = Vector2.One * (0.96f + 0.10f * inHand);
    }

    private static void DrawPageIcon(Control host)
    {
        var rect = new Rect2(14f, 12f, 24f, 28f);
        host.DrawRect(new Rect2(4f, 4f, 44f, 44f), new Color(0.06f, 0.09f, 0.16f, 0.9f));
        host.DrawRect(new Rect2(4f, 4f, 44f, 44f), new Color("D4AF37"), false, 1.5f);

        Vector2[] page =
        {
            new(rect.Position.X, rect.Position.Y),
            new(rect.Position.X + rect.Size.X - 8f, rect.Position.Y),
            new(rect.Position.X + rect.Size.X, rect.Position.Y + 8f),
            new(rect.Position.X + rect.Size.X, rect.Position.Y + rect.Size.Y),
            new(rect.Position.X, rect.Position.Y + rect.Size.Y),
        };
        host.DrawColoredPolygon(page, new Color("F8FAFC"));

        Vector2[] fold =
        {
            new(rect.Position.X + rect.Size.X - 8f, rect.Position.Y),
            new(rect.Position.X + rect.Size.X - 8f, rect.Position.Y + 8f),
            new(rect.Position.X + rect.Size.X, rect.Position.Y + 8f),
        };
        host.DrawColoredPolygon(fold, new Color("CBD5E1"));

        for (int i = 0; i < 3; i++)
        {
            float y = rect.Position.Y + 12f + i * 6f;
            host.DrawLine(new Vector2(rect.Position.X + 5f, y),
                          new Vector2(rect.Position.X + rect.Size.X - 5f, y),
                          new Color(0.35f, 0.40f, 0.50f), 1.2f);
        }
    }

    private static void DrawMenuIcon(Control host)
    {
        host.DrawRect(new Rect2(4f, 4f, 44f, 44f), new Color(0.06f, 0.09f, 0.16f, 0.9f));
        host.DrawRect(new Rect2(4f, 4f, 44f, 44f), new Color("D4AF37"), false, 1.5f);
        for (int i = 0; i < 3; i++)
        {
            float y = 19f + i * 7f;
            host.DrawLine(new Vector2(15f, y), new Vector2(37f, y), new Color("F8FAFC"), 2.4f);
        }
    }

    private void RestartMatch()
    {
        foreach (var ov in new Control[] { _mulligan, _pending, _result })
        {
            if (ov != null && IsInstanceValid(ov)) ov.QueueFree();
        }
        _mulligan = null;
        _pending = null;
        _result = null;
        _aiTimer = 0;
        _lastEventIdx = 0;
        _unitCenters.Clear();
        _unitTops.Clear();
        _lastBoardEntities.Clear();
        _pendingLifeDelta.Clear();
        _pendingAtkDelta.Clear();
        _pendingEvolveVisual.Clear();
        foreach (var p in _dyingProxies.Values)
            if (IsInstanceValid(p)) p.QueueFree();
        _dyingProxies.Clear();
        _anims.ClearAll();
        _seq.Clear();

        Boot(_store, _myDeck, _foeDeck);
    }

    /// 左侧书页统计弹窗。记下引用是为了让手牌收起判定能豁免它：
    private BattleInfoModal _infoModal;

    private void OpenInfoModal()
    {
        if (_infoModal != null && IsInstanceValid(_infoModal)) return;
        _infoModal = new BattleInfoModal();
        AddChild(_infoModal);
        _infoModal.Setup(_ctrl);
        _infoModal.TreeExited += () => _infoModal = null;
    }

    // ---------------------------------------------------------------- 布局与截图辅助

    public void SpawnBadgeDemo()
    {
        if (_ctrl == null) return;
        var pool = _ctrl.Store.GetPoolView("all-clans");
        var cards = pool.EnumerateCollectibleCards().ToList();

        var none = cards.FirstOrDefault(c => UnitAbilityBadgeResolver.Resolve(c) == UnitAbilityBadge.None);
        var lw = cards.FirstOrDefault(c => UnitAbilityBadgeResolver.Resolve(c) == UnitAbilityBadge.LastWords);
        var trg = cards.FirstOrDefault(c => UnitAbilityBadgeResolver.Resolve(c) == UnitAbilityBadge.Triggered);

        foreach (var def in new[] { lw, trg, none })
        {
            if (def == null) continue;
            var e = _ctrl.State.SpawnCard(def.CardId, ZoneRef.Board, 0);
            if (e != null) e.EnteredTurn = _ctrl.State.TurnNumber - 1;
        }

        // 与 SpawnBoardDemo 同理：推游标必须在 Rebuild 之前。
        _lastEventIdx = _ctrl.State.EventLog.Count;
        _seq.Clear();
        _anims.ClearAll();
        Rebuild();
    }

    public void PlayDamageDemo()
    {
        if (_ctrl?.State == null) return;

        var foeUnits = _ctrl.State.EnumerateZone(ZoneRef.Board, 1).Take(2).ToList();
        foreach (var u in foeUnits)
            _ctrl.State.ApplyDamage(u, 3, _ctrl.MyPlayerId);

        _ctrl.State.ApplyDamage(_ctrl.Leader(_ctrl.MyPlayerId), 5, 1);

        Rebuild();
    }

    private const float DesignW = 1280f;
    private const float DesignH = 720f;

    // 战场两排随从相对竞技场中心的垂直间距。
    // （真正摆放 HBoxContainer）必须共用同一组常量 ——
    // 早先一个写 96f、一个写 64f，导致攻击/破坏时视觉替身瞬间下跳 32 像素。
    private const float FoeRowGap = 104f;
    private const float AllyRowGap = 64f;
    private const float HandTrayBottomGap = 8f;
    private const float RightColumnRightMargin = 245f;

    private Vector2 GetEffectiveViewportSize()
    {
        var vp = Size;
        if (vp.X <= 0f || vp.Y <= 0f) vp = GetViewportRect().Size;
        if (vp.X <= 0f || vp.Y <= 0f) vp = new Vector2(DesignW, DesignH);
        return vp;
    }

    /// 按实际视口重排全部战场元素。
    /// 铁律：手牌区、纹章区、三个信息栏（左下/右上计数栏、右侧能量点栏、左侧书页按钮）、主战者
    private void LayoutBattlefield()
    {
        var vp = GetEffectiveViewportSize();

        // 浮窗栈锚在左下角纹章区正上方，跟随视口高度。
        _toastStack?.UpdateAnchor(vp);
        float sx = vp.X / DesignW;
        float sy = vp.Y / DesignH;

        Vector2 arena = new(
            BattlefieldCanvas.ArenaCenter.X * sx,
            BattlefieldCanvas.ArenaCenter.Y * sy);

        const float LeaderHalfW = 120f;

        if (_foeLeader != null)
        {
            _foeLeader.Position = new Vector2(
                arena.X - LeaderHalfW, -LeaderMedallionWidget.DomeTopY);
            var ldr1 = _ctrl?.Leader(1);
            if (ldr1 != null)
                _unitCenters[ldr1.EntityId] = _foeLeader.Position + new Vector2(LeaderHalfW, 58f);
        }

        if (_allyLeader != null)
        {
            // 我方主战者距窗口底部距离恒定（FlatEdgeY = 112px）
            _allyLeader.Position = new Vector2(
                arena.X - LeaderHalfW,
                vp.Y - LeaderMedallionWidget.FlatEdgeY);
            var ldr0 = _ctrl?.Leader(0);
            if (ldr0 != null)
                _unitCenters[ldr0.EntityId] = _allyLeader.Position + new Vector2(LeaderHalfW, 54f);
        }

        // 右侧指令栏：距窗口底部恒定（720 - 115 = 605）。
        // 修法只能是**把指令栏整体上移**，绝不能反过来把手上托盘左移：
        // 手牌必须留在右下角（能量点面板正下方），这是原始版面。
        // 上移量按「按钮底边 + 留白 <= 托盘顶边」实时算，随窗口高度自适应。
        if (_rightCol != null)
        {
            const float extraLift = 10f;   // 留白余量
            float trayTopNow = (vp.Y - HandTrayBottomGap) - (Mathf.Lerp(116f, 182f, 1f) + 14f);
            float btnBottomRel = 374f + 42f;   // 栏内局部：按钮底边
            float wantedRailTop = trayTopNow - extraLift - btnBottomRel;
            float baseRailTop = vp.Y - 605f;
            // 只在会重叠时上移，且不许顶出屏幕上缘。
            float railTop = Mathf.Min(baseRailTop, Mathf.Max(0f, wantedRailTop));
            _rightCol.Position = new Vector2(vp.X - RightColumnRightMargin, railTop);
        }

        // 左侧对局信息书页按钮：距窗口底部距离恒定（720 - 312 = 408）
        if (_pageBtn != null)
        {
            _pageBtn.Position = new Vector2(52f, vp.Y - 408f);
        }

        float boardW = 700f * sx;
        float boardX = arena.X - boardW * 0.5f;
        float halfUnit = BoardUnitWidget.UnitH * 0.5f;

        // 两排棋子的竖直偏移**不对称**：
        //   敌方可以贴中线往上，我方必须给「出牌判定线」留出空间。
        // 现在把我方那排上收，底边与判定线保持 24px 间隔。
        float foeGap = FoeRowGap * sy;
        float allyGap = AllyRowGap * sy;

        if (_boardFoe != null)
        {
            _boardFoe.Position = new Vector2(boardX, arena.Y - foeGap - halfUnit);
            _boardFoe.Size = new Vector2(boardW, 0);
            _boardFoe.CustomMinimumSize = new Vector2(boardW, 0);
        }

        if (_boardAlly != null)
        {
            _boardAlly.Position = new Vector2(boardX, arena.Y + allyGap - halfUnit);
            _boardAlly.Size = new Vector2(boardW, 0);
            _boardAlly.CustomMinimumSize = new Vector2(boardW, 0);
        }

        if (_handLayer != null && _ctrl != null)
            RebuildHand();

        _field?.QueueRedraw();
    }


    public void SpawnBoardDemo()
    {
        if (_ctrl?.State == null) return;
        var ids = new[] { 10001120, 10001110, 10001130, 10002120 };
        for (int i = 0; i < ids.Length; i++)
        {
            // EnteredTurn 设为上一回合，解除召唤失调 ——
            // 否则演示场面里的随从全都不能攻击，
            // 实机摸不到「按住随从选目标」那套交互。
            var ally = _ctrl.State.SpawnCard(ids[i], ZoneRef.Board, _ctrl.MyPlayerId);
            if (ally != null) ally.EnteredTurn = _ctrl.State.TurnNumber - 1;

            var foe = _ctrl.State.SpawnCard(ids[i], ZoneRef.Board,
                                            _ctrl.MyPlayerId == 0 ? 1 : 0);
            if (foe != null) foe.EnteredTurn = _ctrl.State.TurnNumber - 1;
        }

        // 演示随从应当**直接就位**，不要排队播入场动画。
        // 仍停在 Alpha=0 —— 第 0 帧整排随从全是隐形的。
        _lastEventIdx = _ctrl.State.EventLog.Count;
        _seq.Clear();
        _anims.ClearAll();
        Rebuild();
    }

    public void SetHandExpanded(bool v) { _handExpanded = v; RebuildHand(); }
    public BattleSessionController Controller => _ctrl;
}
```

### `src/Ui/Battle/BattleVfxDirector.cs`

```csharp
using System;
using System.Collections.Generic;
using Godot;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.Ui.Battle;

/// 战斗视觉特效导演（全程序化几何光效，零外部贴图依赖）。
public partial class BattleVfxDirector : Control
{
    private sealed class ActiveFx
    {
        public string Kind;
        public Vector2 Pos;
        public string Text;
        public Color PrimaryColor;
        public float Elapsed;
        public float Duration;
    }

    private readonly List<ActiveFx> _effects = new();

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;
        ZIndex = 80;
    }

    public int ActiveEffectCount => _effects.Count;

    public override void _Process(double delta)
    {
        if (_effects.Count == 0) return;
        float dt = (float)delta;
        for (int i = _effects.Count - 1; i >= 0; i--)
        {
            _effects[i].Elapsed += dt;
            if (_effects[i].Elapsed >= _effects[i].Duration) _effects.RemoveAt(i);
        }
        QueueRedraw();
    }

    private void Push(string kind, Vector2 pos, Color col, float dur, string text = null)
    {
        _effects.Add(new ActiveFx
        {
            Kind = kind, Pos = pos, PrimaryColor = col, Duration = dur, Text = text,
        });
        QueueRedraw();
    }

    // ---------------------------------------------------------------- 触发接口

    public void PlayAttackLunge(Control attackerWidget, Vector2 attackerCenter, Vector2 defenderCenter)
    {
        // 棋子本体的位移**不在这里做**。
        // 这里只负责「命中闪光」这一层纯特效，它与控件生命周期无关。
        Push("slash", defenderCenter, new Color("FDE047"), 0.35f);
    }

    public void PlayDamage(Vector2 targetCenter, int amount, Control targetWidget = null)
    {
        if (targetWidget != null && IsInstanceValid(targetWidget))
        {
            var tw = CreateTween();
            tw.TweenProperty(targetWidget, "modulate", new Color(2.2f, 0.45f, 0.45f), 0.06f);
            tw.TweenProperty(targetWidget, "modulate", Colors.White, 0.18f);
        }
        Push(amount > 0 ? "damage" : "barrier", targetCenter,
             amount > 0 ? new Color("EF4444") : new Color("38BDF8"), 0.75f,
             amount > 0 ? $"-{amount}" : "✦ 屏障 0");
    }

    public void PlayHeal(Vector2 targetCenter, int amount)
        => Push("heal", targetCenter, new Color("10B981"), 0.75f, $"+{amount}");

    public void PlayDestroy(Vector2 unitCenter, string cardName = "")
        => Push("destroy", unitCenter, new Color("DC2626"), 0.48f,
                string.IsNullOrEmpty(cardName) ? "破坏" : $"💀 {cardName}");

    public void PlayBanish(Vector2 unitCenter, string cardName = "")
        => Push("banish", unitCenter, new Color("38BDF8"), 0.48f, "🌀 消失");

    public void PlayEnterField(Vector2 unitCenter, Control unitWidget = null)
    {
        if (unitWidget != null && IsInstanceValid(unitWidget))
        {
            unitWidget.PivotOffset = unitWidget.Size * 0.5f;
            unitWidget.Scale = new Vector2(1.30f, 1.30f);
            var tw = CreateTween();
            tw.TweenProperty(unitWidget, "scale", Vector2.One, 0.22f)
              .SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        }
        Push("summon", unitCenter, new Color("FBBF24"), 0.40f);
    }

    /// 身材增益：脚下金绿光环 + 向上光柱 + 飘字。
    /// 扩散光环（复用 summon 的环形绘制）。
    private void PlayRing(Vector2 center, Color col, float dur)
        => Push("summon", center, col, dur);

    /// 飘字（复用 damage 的文本绘制）。
    private void PlayFloatText(Vector2 center, string text, Color col)
        => Push("damage", center, col, 0.75f, text);

    /// 把一张贴图从 1.8x 缩到 1.0x 镶进棋子。
    private void PlayStampTexture(Vector2 center, Texture2D tex)
    {
        var spr = new TextureRect
        {
            Texture = tex,
            Size = new Vector2(26, 26),
            PivotOffset = new Vector2(13, 13),
            Position = center - new Vector2(13, 13),
            MouseFilter = MouseFilterEnum.Ignore,
        };
        AddChild(spr);
        var tw = CreateTween();
        tw.TweenProperty(spr, "scale", Vector2.One, 0.22f)
          .From(Vector2.One * 1.8f)
          .SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        tw.TweenInterval(0.35f);
        tw.TweenProperty(spr, "modulate", new Color(1, 1, 1, 0f), 0.25f);
        tw.TweenCallback(Callable.From(() => { if (IsInstanceValid(spr)) spr.QueueFree(); }));
    }

    public void PlayBuff(Vector2 center, string text = "")
    {
        PlayRing(center, new Color(0.35f, 1f, 0.62f), 0.55f);
        if (!string.IsNullOrEmpty(text)) PlayFloatText(center, text, new Color(0.55f, 1f, 0.72f));
    }

    /// 身材减益：暗紫红收缩环 + 下沉飘字。
    public void PlayDebuff(Vector2 center, string text = "")
    {
        PlayRing(center, new Color(0.72f, 0.28f, 0.55f), 0.42f);
        if (!string.IsNullOrEmpty(text)) PlayFloatText(center, text, new Color(0.95f, 0.45f, 0.55f));
    }

    /// 关键词赋予：徽章从 1.8x 缩到 1.0x 镶进棋子。
    public void PlayKeywordGrant(Vector2 center, string svgKey)
    {
        var tex = KeywordSvgAtlas.Get(svgKey);
        if (tex != null) PlayStampTexture(center, tex);
        PlayRing(center, new Color(1f, 0.86f, 0.35f), 0.38f);
    }

    /// 沉默：一圈灰白震动环。
    public void PlaySilence(Vector2 center)
    {
        PlayRing(center, new Color(0.78f, 0.80f, 0.86f), 0.50f);
        PlayFloatText(center, "沉默", new Color(0.85f, 0.87f, 0.92f));
    }

    public void PlayEvolve(Vector2 unitCenter, bool isSuper)
        => Push("evolve", unitCenter,
                isSuper ? new Color("C084FC") : new Color("F59E0B"), 0.65f,
                isSuper ? "★ 超进化!" : "✦ 进化!");

    public void PlayTransform(Vector2 unitCenter)
        => Push("transform", unitCenter, new Color("22D3EE"), 0.48f, "❖ 变身");

    // ---------------------------------------------------------------- 绘制

    public override void _Draw()
    {
        if (_effects.Count == 0) return;
        var font = ThemeDB.FallbackFont;

        foreach (var fx in _effects)
        {
            float t = Mathf.Clamp(fx.Elapsed / fx.Duration, 0f, 1f);
            float alpha = 1f - t;

            switch (fx.Kind)
            {
                case "slash":
                {
                    float r = 18f + t * 48f;
                    DrawArc(fx.Pos, r, 0, Mathf.Tau, 32,
                            new Color(1f, 0.9f, 0.4f, alpha), 3.5f);
                    Vector2 d1 = new Vector2(1, -1).Normalized() * (36f * (0.4f + t * 0.8f));
                    Vector2 d2 = new Vector2(1, 1).Normalized() * (32f * (0.4f + t * 0.8f));
                    DrawLine(fx.Pos - d1, fx.Pos + d1, new Color(1f, 1f, 1f, alpha), 4f);
                    DrawLine(fx.Pos - d2, fx.Pos + d2, new Color(1f, 0.8f, 0.2f, alpha), 3f);
                    break;
                }
                case "damage":
                case "barrier":
                case "heal":
                {
                    // 只画扩散圆环 —— 数字统一交给 DamageFloat。
                    // 看起来就是「糊成一团」。
                    float r = 18f + t * 44f;
                    DrawCircle(fx.Pos, r * 0.55f, fx.PrimaryColor with { A = alpha * 0.28f });
                    DrawArc(fx.Pos, r, 0, Mathf.Tau, 32,
                            fx.PrimaryColor with { A = alpha * 0.90f }, 3.5f);

                    if (fx.Kind == "barrier" && !string.IsNullOrEmpty(fx.Text))
                    {
                        Vector2 p = fx.Pos + new Vector2(-32f, -12f - t * 32f);
                        DrawString(font, p + new Vector2(2f, 2f), fx.Text,
                                   HorizontalAlignment.Left, -1, 22, new Color(0, 0, 0, alpha));
                        DrawString(font, p, fx.Text, HorizontalAlignment.Left, -1, 22,
                                   fx.PrimaryColor.Lightened(0.25f) with { A = alpha });
                    }
                    break;
                }
                case "destroy":
                {
                    float r = 14f + t * 52f;
                    DrawCircle(fx.Pos, r * 0.65f, new Color(0.55f, 0.05f, 0.08f, alpha * 0.45f));
                    DrawArc(fx.Pos, r, 0, Mathf.Tau, 28, new Color(0.95f, 0.2f, 0.2f, alpha), 3f);
                    for (int i = 0; i < 6; i++)
                    {
                        float a = i * Mathf.Tau / 6f + 0.3f;
                        Vector2 dir = new(Mathf.Cos(a), Mathf.Sin(a));
                        DrawLine(fx.Pos + dir * (t * 12f), fx.Pos + dir * r,
                                 new Color(1f, 0.4f, 0.4f, alpha), 2.2f);
                    }
                    break;
                }
                case "banish":
                {
                    float r = Mathf.Max(2f, 52f * (1f - t));
                    DrawArc(fx.Pos, r, t * 6f, t * 6f + Mathf.Pi * 1.6f, 28,
                            new Color(0.22f, 0.88f, 1f, alpha), 3.5f);
                    DrawArc(fx.Pos, r * 0.6f, -t * 8f, -t * 8f + Mathf.Pi * 1.5f, 24,
                            new Color(0.75f, 0.52f, 0.98f, alpha), 2.5f);
                    break;
                }
                case "summon":
                case "transform":
                {
                    float r = 20f + t * 44f;
                    DrawArc(fx.Pos, r, 0, Mathf.Tau, 36,
                            fx.PrimaryColor with { A = alpha }, 2.5f);
                    DrawArc(fx.Pos, r * 0.7f, 0, Mathf.Tau, 24,
                            Colors.White with { A = alpha * 0.7f }, 1.5f);
                    break;
                }
                case "evolve":
                {
                    float pillarW = 54f * (1f - t * 0.6f);
                    DrawRect(new Rect2(fx.Pos.X - pillarW * 0.5f, fx.Pos.Y - 120f,
                                       pillarW, 160f),
                             fx.PrimaryColor with { A = alpha * 0.38f });
                    DrawArc(fx.Pos, 22f + t * 64f, 0, Mathf.Tau, 40,
                            fx.PrimaryColor with { A = alpha }, 3.5f);
                    DrawArc(fx.Pos, 12f + t * 42f, 0, Mathf.Tau, 32,
                            new Color(1f, 0.96f, 0.75f, alpha), 2.5f);
                    DrawString(font, fx.Pos + new Vector2(-36f, -32f - t * 28f), fx.Text,
                               HorizontalAlignment.Left, -1, 20,
                               new Color(1f, 0.96f, 0.7f, alpha));
                    break;
                }
            }
        }
    }
}
```

### `src/Ui/Battle/BattlefieldCanvas.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 战场底层画布：中央暖沙石板竞技场 + 四周暗石外环 +
public partial class BattlefieldCanvas : Control
{
    public BattleSessionController Controller { get; set; }

    public bool IsDraggingPlayCard { get; set; }
    public bool IsDraggingAttack { get; set; }
    public Vector2 AttackDragStart { get; set; }
    public Vector2 AttackDragCurrent { get; set; }

    /// 挂了 SelectTarget 时是否要画「底部中央 → 鼠标」的金色虚线瞄准线。
    public bool IsAiming { get; set; }

    /// 鼠标当前位置（瞄准线终点）。
    public Vector2 AimTarget { get; set; }

    public event Action<RuntimeEntity> OnCrestClicked;

    // 敌方右上 5 个纹章圆槽（上 3 下 2）
    public static readonly Vector2[] EnemyCrestCenters =
    {
        new(902, 42), new(956, 42), new(1010, 42),
        new(929, 92), new(983, 92),
    };

    // 我方左下 5 个纹章圆槽（上 2 下 3）
    public static readonly Vector2[] AllyCrestCenters =
    {
        new(124, 566), new(178, 566),
        new(97, 618), new(151, 618), new(205, 618),
    };

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Pass;
    }

    /// 中央竞技场椭圆的中心与半轴（设计基准 1280x720 下的局部坐标）。
    /// 布局必须引用这组数字 —— 棋盘、主战者都要对齐到竞技场，
    public static Vector2[] GetAllyCrestCenters(Vector2 sz)
    {
        float h = sz.Y > 0f ? sz.Y : 720f;
        return new Vector2[]
        {
            new(124f, h - 154f), new(178f, h - 154f),
            new(97f,  h - 102f), new(151f, h - 102f), new(205f, h - 102f),
        };
    }

    /// 敌方右上 5 个纹章圆槽：距窗口右缘与顶边距离恒定。
    public static Vector2[] GetEnemyCrestCenters(Vector2 sz)
    {
        float w = sz.X > 0f ? sz.X : 1280f;
        float dx = w - 1280f;
        return new Vector2[]
        {
            new(902f + dx, 42f), new(956f + dx, 42f), new(1010f + dx, 42f),
            new(929f + dx, 92f), new(983f + dx, 92f),
        };
    }

    public static readonly Vector2 ArenaCenter = new(595f, 352f);
    public const float ArenaRadiusX = 368f;
    public const float ArenaRadiusY = 208f;

    public override void _Draw()
    {
        Vector2 sz = Size;
        if (sz.X <= 0 || sz.Y <= 0) return;
        var font = ThemeDB.FallbackFont;

        // 1. 外围暗石与林木
        DrawRect(new Rect2(0, 0, sz.X, sz.Y), new Color("1B2A26"));
        DrawCircle(new Vector2(sz.X * 0.10f, sz.Y * 0.22f), 300f, new Color("2E4A3A"));
        DrawCircle(new Vector2(sz.X * 0.92f, sz.Y * 0.78f), 280f, new Color("264034"));

        // 按实际视口缩放竞技场，使它与 LayoutBattlefield 摆的棋子对齐
        float sx = sz.X / 1280f;
        float sy = sz.Y / 720f;

        // 2. 中央暖沙竞技场（外暗内明的对比是这块的灵魂）
        Vector2 arena = new(ArenaCenter.X * sx, ArenaCenter.Y * sy);
        DrawEllipse(arena, 470f * sx, 285f * sy, new Color("6E8560") { A = 0.45f });
        DrawEllipse(arena, 420f * sx, 250f * sy, new Color("C9AE86"));
        DrawEllipse(arena, 368f * sx, 208f * sy, new Color("E0CCA6"));
        DrawLine(new Vector2(arena.X - 355f * sx, arena.Y - 22f * sy),
                 new Vector2(arena.X + 355f * sx, arena.Y - 22f * sy),
                 new Color(0.48f, 0.39f, 0.28f, 0.30f), 2.0f);

        if (IsDraggingPlayCard)
        {
            var dropZone = new Rect2(arena.X - 345f * sx, arena.Y - 177f * sy,
                                     700f * sx, 315f * sy);
            DrawRect(dropZone, new Color(0.0f, 0.90f, 1.0f, 0.13f));
            DrawRect(dropZone, SvWbTheme.AccentCyan, false, 2.5f);
        }

        if (Controller?.State == null) return;

        DrawCrestCluster(1, GetEnemyCrestCenters(sz), font);
        DrawCrestCluster(0, GetAllyCrestCenters(sz), font);

        // 敌方信息栏固定右上角；我方信息栏固定在距窗口底部 54px 处
        DrawZoneCounterBar(1, new Rect2(sz.X - 238f, 18f, 218f, 34f), true, font);
        DrawZoneCounterBar(0, new Rect2(68f, sz.Y - 54f, 206f, 34f), false, font);

        DrawEnemyHandBacks(Controller.Hand(1).Count, new Vector2(265f, 4f), font);

        // 3. 攻击瞄准箭头（最上层）
        if (IsDraggingAttack)
            DrawAttackArrow(AttackDragStart, AttackDragCurrent);

        // 4. SelectTarget 瞄准虚线：从底部中央指向鼠标。
        //    让人一眼知道「现在这一下点击会作用到哪」。
        if (IsAiming)
            DrawAimDashedLine(AimTarget);
    }

    /// 56 段单位圆的 (cos, sin)，进程内只算一次。
    private static readonly Vector2[] UnitCircle56 = BuildUnitCircle(56);

    private static Vector2[] BuildUnitCircle(int seg)
    {
        var pts = new Vector2[seg];
        for (int i = 0; i < seg; i++)
        {
            float a = i * Mathf.Tau / seg;
            pts[i] = new Vector2(Mathf.Cos(a), Mathf.Sin(a));
        }
        return pts;
    }

    /// 复用的顶点缓冲：_Draw 每帧都跑，不能再 new。
    private readonly Vector2[] _ellipsePts = new Vector2[56];

    private void DrawEllipse(Vector2 c, float rx, float ry, Color col)
    {
        // 每帧 new Vector2[56] 是纯垃圾：三个椭圆就是 168 个对象，
        // 拖拽手牌时每帧都跑。单位圆预先算好，只做缩放平移写入复用缓冲。
        for (int i = 0; i < _ellipsePts.Length; i++)
        {
            var u = UnitCircle56[i];
            _ellipsePts[i] = new Vector2(c.X + u.X * rx, c.Y + u.Y * ry);
        }
        DrawColoredPolygon(_ellipsePts, col);
    }

    /// 从底部中央向我方鼠标位置画一条金色虚线瞄准线，末端带小箭头。
    private void DrawAimDashedLine(Vector2 target)
    {
        Vector2 start = new(Size.X * 0.5f, Size.Y - 40f);
        Vector2 delta = target - start;
        float dist = delta.Length();
        if (dist < 24f) return;

        Vector2 dir = delta / dist;
        const float dash = 14f, gap = 9f;
        var col = new Color(0.98f, 0.85f, 0.28f, 0.80f);

        for (float d = 0; d < dist - 12f; d += dash + gap)
        {
            float e = Mathf.Min(d + dash, dist - 12f);
            DrawLine(start + dir * d, start + dir * e, col, 2.5f);
        }

        // 末端箭头
        Vector2 perp = new(-dir.Y, dir.X);
        Vector2 tip = target;
        var head = new[]
        {
            tip,
            tip - dir * 18f + perp * 9f,
            tip - dir * 18f - perp * 9f,
        };
        DrawColoredPolygon(head, new Color(0.98f, 0.85f, 0.28f, 0.9f));
    }

    private void DrawAttackArrow(Vector2 from, Vector2 to)
    {
        if (from.DistanceTo(to) < 8f) return;
        DrawLine(from, to, new Color("FDE047") { A = 0.85f }, 5f);
        DrawLine(from, to, new Color(1f, 1f, 1f, 0.55f), 2f);

        Vector2 dir = (to - from).Normalized();
        Vector2 perp = new(-dir.Y, dir.X);
        var head = new[]
        {
            to,
            to - dir * 22f + perp * 11f,
            to - dir * 22f - perp * 11f,
        };
        DrawColoredPolygon(head, new Color("FDE047"));
    }

    private void DrawCrestCluster(int playerId, Vector2[] centers, Font font)
    {
        var crests = Controller.Crests(playerId);

        for (int i = 0; i < centers.Length; i++)
        {
            Vector2 c = centers[i];
            DrawCircle(c, 22f, new Color(0.14f, 0.18f, 0.16f, 0.62f));
            DrawArc(c, 22f, 0, Mathf.Tau, 24, new Color(0.45f, 0.52f, 0.48f, 0.40f), 1.5f);

            if (i >= crests.Count) continue;
            var ent = crests[i];
            if (ent == null) continue;

            // 圆槽底色先铺满：立绘加载失败时它就是兜底外观，不会露出透明洞。
            DrawCircle(c, 21f, new Color("0284C7"));

            // 纹章 / 信仰圆槽改用**卡面立绘的中心圆形**填充（取代原先的卡名首字）。
            // 一个根本不存在的 11514120.png，圆槽就退回卡名首字。
            int artId = ent.Def?.ArtCardId ?? 0;
            if (artId <= 0) artId = ent.Def?.CardId ?? 0;

            var art = artId > 0
                ? ShadowverseFan.Ui.CardArtLoader.LoadCircleCenter(artId)
                : null;
            if (art != null)
                DrawTextureRect(art, new Rect2(c - new Vector2(21f, 21f), new Vector2(42f, 42f)), false);
            else
            {
                // 没有立绘才退回首字，保证圆槽永远不为空。
                string full = DeckEditorViewModel.DisplayName(ent.Def);
                string nm = full.Length > 0 ? full.Substring(0, 1) : "?";
                Vector2 tw = font.GetStringSize(nm, HorizontalAlignment.Left, -1, 15);
                SvWbTheme.DrawGradientString(this, font,
                    new Vector2(c.X - tw.X * 0.5f, c.Y + 6f), nm,
                    15, SvWbTheme.GradGold.Light, SvWbTheme.GradGold.Main);
            }

            DrawArc(c, 22f, 0, Mathf.Tau, 28, new Color("FDE047"), 2.5f);

            // 右下角数值角标：吟唱倒计时或信仰值
            int badgeVal = 0;
            bool isFaith = ent.IsFaith
                           || ent.Def?.Kind == ShadowverseFan.KernelV3.Ast.CardKind.Faith;
            bool showBadge = false;
            try
            {
                if (isFaith)
                {
                    // 信仰是整局永驻资源：值为 0 也必须常驻显示角标，
                    // 否则玩家会以为信仰图标丢了。
                    var faKey = Controller.Schema.Counter("faith");
                    if (ent.Counters != null) ent.Counters.TryGetValue(faKey, out badgeVal);
                    showBadge = true;
                }
                else
                {
                    var cdKey = Controller.Schema.Counter("countdown");
                    if (ent.Counters != null
                        && ent.Counters.TryGetValue(cdKey, out int cdv) && cdv > 0)
                    {
                        badgeVal = cdv;
                        showBadge = true;
                    }
                }
            }
            catch { }

            if (showBadge)
            {
                Vector2 bc = new(c.X + 14f, c.Y + 14f);
                DrawCircle(bc, 9f, isFaith ? new Color("6D28D9") : new Color("B45309"));
                DrawArc(bc, 9f, 0, Mathf.Tau, 18, new Color("FDE047"), 1.2f);
                string bs = badgeVal.ToString();
                Vector2 bsz = font.GetStringSize(bs, HorizontalAlignment.Left, -1, 11);
                DrawString(font, new Vector2(bc.X - bsz.X * 0.5f, bc.Y + 4f), bs,
                           HorizontalAlignment.Left, -1, 11, Colors.White);
            }
        }
    }

    private void DrawZoneCounterBar(int playerId, Rect2 r, bool showHand, Font font)
    {
        DrawRect(r, new Color(0.06f, 0.08f, 0.08f, 0.88f));
        DrawRect(r, new Color(0.40f, 0.44f, 0.40f, 0.65f), false, 1f);

        // 直接读列表长度：EnumerateZone 会建枚举器 + LINQ Count，
        // _Draw 每帧跑两次，属于纯开销。
        int deck = Controller.State.Players[playerId].Deck.Count;
        int grave = Controller.State.Players[playerId].Cemetery.Count;
        int crest = Controller.Crests(playerId).Count;

        // 193 号文档 问题 1：不再用 Emoji 图标。
        // 改用简中标签，字形 100% 存在，语义还更清楚。
        int firstVal = showHand ? Controller.Hand(playerId).Count : crest;
        string firstLabel = showHand ? "手牌" : "纹章";
        string txt = $"{firstLabel} {firstVal}   牌库 {deck}   墓场 {grave}";

        // 计数栏整句渐变（190 号文档 问题 3 ①）。
        SvWbTheme.DrawGradientString(this, font, r.Position + new Vector2(10f, 23f), txt,
            13, SvWbTheme.GradGold.Light, SvWbTheme.GradGold.Main);
    }

    private void DrawEnemyHandBacks(int count, Vector2 origin, Font font)
    {
        // 标准卡牌比例 52x72（不是 24x82 的细长蓝条）。
        // 牌多时自适应收紧间距，绝不向右/向上溢出。
        int n = Math.Min(count, 9);
        const float cw = 52f, ch = 72f;
        float step = n <= 1 ? cw : Math.Min(cw - 6f, (420f - cw) / (n - 1));

        for (int i = 0; i < n; i++)
        {
            float x = origin.X + i * step;
            var r = new Rect2(x, origin.Y, cw, ch);

            // 深酒红底 + 鎏金描边
            DrawRect(r, new Color("3B1220"));
            DrawRect(r, new Color("B45309"), false, 1.6f);

            // 中心菱形背纹
            Vector2 c = new(x + cw * 0.5f, origin.Y + ch * 0.5f);
            Vector2[] gem =
            {
                new(c.X, c.Y - 12f), new(c.X + 9f, c.Y),
                new(c.X, c.Y + 12f), new(c.X - 9f, c.Y),
            };
            DrawPolyline(new[] { gem[0], gem[1], gem[2], gem[3], gem[0] },
                         new Color("FCD34D") { A = 0.75f }, 1.4f);
            DrawCircle(c, 3f, new Color("FCD34D") { A = 0.55f });
        }

        if (count > 9)
            DrawString(font, new Vector2(origin.X + 9 * step + 4f, origin.Y + 40f),
                       "+" + (count - 9), HorizontalAlignment.Left, -1, 13,
                       new Color("FCD34D"));
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is not InputEventMouseButton mb || !mb.Pressed) return;
        if (mb.ButtonIndex != MouseButton.Left) return;

        // 命中判定必须用与绘制同一套动态坐标。
        // 窗口一拉高，纹章画在底部、判定却留在半空，点上去毫无反应。
        Vector2 sz = Size;
        if (sz.X <= 0 || sz.Y <= 0) return;

        if (TryHitCrest(mb.Position, GetAllyCrestCenters(sz), 0)) return;
        TryHitCrest(mb.Position, GetEnemyCrestCenters(sz), 1);
    }

    /// 命中某个纹章圆槽就派发事件并吃掉这次点击。
    private bool TryHitCrest(Vector2 at, Vector2[] centers, int playerId)
    {
        for (int i = 0; i < centers.Length; i++)
        {
            if (at.DistanceTo(centers[i]) > 22f) continue;

            var crests = Controller?.Crests(playerId);
            if (crests != null && i < crests.Count && crests[i] != null)
            {
                OnCrestClicked?.Invoke(crests[i]);
                AcceptEvent();
                return true;
            }
        }
        return false;
    }
}
```

### `src/Ui/Battle/BoardAnimDirector.cs`

```csharp
using System;
using System.Collections.Generic;
using Godot;

namespace ShadowverseFan.Ui.Battle;

/// 棋子当前的动画变换（全部由 BoardAnimDirector 驱动）。
public struct UnitMotion
{
    public Vector2 Offset;

    /// 布局重排偏移：与 Offset 分开一通道，因为两者语义不同。
    public Vector2 LayoutOffset;

    public float Scale;
    public float FlipX;
    public float Alpha;

    public static UnitMotion Idle => new()
    {
        Offset = Vector2.Zero,
        LayoutOffset = Vector2.Zero,
        Scale = 1f,
        FlipX = 0f,
        Alpha = 1f,
    };

    public bool IsIdle => Offset == Vector2.Zero
                         && LayoutOffset == Vector2.Zero
                         && Mathf.IsEqualApprox(Scale, 1f)
                         && Mathf.IsEqualApprox(FlipX, 0f)
                         && Mathf.IsEqualApprox(Alpha, 1f);
}

/// 战场棋子动画调度器（按 EntityId 存储轨道状态，跨 Rebuild 存活）。
public sealed class BoardAnimDirector
{
    private sealed class Track
    {
        public UnitMotion Motion = UnitMotion.Idle;
        public readonly List<Anim> Running = new();
    }

    /// 动画结束复位 Motion，但**保留 LayoutOffset**。
    private static void ResetKeepLayout(Track t)
    {
        if (t == null) return;
        // 192 号文档 3-B：动作动画结束时若队列里已经没有别的动画，
        // 此时保留残余 LayoutOffset 会把它永久锁死在旧槽位。
        bool othersPending = t.Running != null && t.Running.Count > 0;
        if (!othersPending)
        {
            t.Motion = UnitMotion.Idle;
            return;
        }
        var keep = t.Motion.LayoutOffset;
        t.Motion = UnitMotion.Idle;
        t.Motion.LayoutOffset = keep;
    }

    private readonly Dictionary<long, Track> _tracks = new();

    private long _aimingEntity = -1;
    private float _aimPhase;

    /// 无条件动画：玩家按住随从准备攻击选目标时，随从立即上浮并呼吸浮动。
    /// 必须调用 TrackOf 确保轨道存在 —— 早先只写了 _aimingEntity，
    public void SetAiming(long entityId)
    {
        if (_aimingEntity == entityId) return;
        ClearAiming();
        _aimingEntity = entityId;
        _aimPhase = 0f;
        var t = TrackOf(entityId);
        t.Motion.Offset = new Vector2(0f, -18f);
        t.Motion.Scale = 1.06f;
        t.Motion.Alpha = 1f;
    }

    public void ClearAiming()
    {
        if (_aimingEntity >= 0 && _tracks.TryGetValue(_aimingEntity, out var t))
        {
            if (t.Running.Count == 0) ResetKeepLayout(t);
        }
        _aimingEntity = -1;
    }

    private Track TrackOf(long id)
    {
        if (!_tracks.TryGetValue(id, out var t))
        {
            t = new Track();
            _tracks[id] = t;
        }
        return t;
    }

    public UnitMotion MotionOf(long entityId)
        => _tracks.TryGetValue(entityId, out var t) ? t.Motion : UnitMotion.Idle;

    public bool IsAnimating(long entityId)
        => entityId == _aimingEntity
        || (_tracks.TryGetValue(entityId, out var t) && (t.Running.Count > 0 || !t.Motion.IsIdle));

    public void Clear(long entityId) => _tracks.Remove(entityId);

    public void ClearAll()
    {
        _tracks.Clear();
        _aimingEntity = -1;
    }


    /// 把随从**视觉上钉在旧槽位**：控件已经在新槽位，用 LayoutOffset 把它拉回去。
    /// 这时候幸存者绝不能提前补位，否则碎裂动画还没演完，人已经被别人顶走了。
    public void PinAtOldSlot(long entityId, Vector2 oldTopLeft, Vector2 newTopLeft)
    {
        var t = TrackOf(entityId);
        if (t == null) return;
        t.Motion.LayoutOffset = oldTopLeft - newTopLeft;
    }

    /// 离场动画播完后调用：把钉住的随从用 0.22s OutCubic 滑到新槽位。
    public void PlayLayoutReflow(IEnumerable<long> entityIds, float duration = 0.22f)
    {
        if (entityIds == null) return;
        foreach (var id in entityIds)
        {
            if (!_tracks.TryGetValue(id, out var t)) continue;
            Vector2 start = t.Motion.LayoutOffset;
            if (start.LengthSquared() < 1f)
            {
                t.Motion.LayoutOffset = Vector2.Zero;
                continue;
            }

            Play(id, new Anim(duration, Ease.OutCubic, v =>
            {
                t.Motion.LayoutOffset = start * (1f - v);
            }, () =>
            {
                t.Motion.LayoutOffset = Vector2.Zero;
            }));
        }
    }

    public void Play(long entityId, Anim anim)
    {
        if (anim == null) return;
        var t = TrackOf(entityId);
        t.Running.Add(anim);
    }

    public void Step(float dt)
    {
        // 无条件动画：选目标浮动独立于事件队列，每帧实时更新
        if (_aimingEntity >= 0)
        {
            var aiming = TrackOf(_aimingEntity);
            _aimPhase += dt;
            float bob = Mathf.Sin(_aimPhase * 6.5f) * 5.5f;
            aiming.Motion.Offset = new Vector2(0f, -18f + bob);
            aiming.Motion.Scale = 1.06f;
            aiming.Motion.Alpha = 1f;
        }

        if (_tracks.Count == 0) return;

        List<long> finished = null;

        foreach (var kv in _tracks)
        {
            var t = kv.Value;
            if (t.Running.Count > 0)
            {
                for (int i = t.Running.Count - 1; i >= 0; i--)
                {
                    if (!t.Running[i].Step(dt))
                        t.Running.RemoveAt(i);
                }
            }

            if (t.Running.Count == 0 && t.Motion.IsIdle && kv.Key != _aimingEntity)
            {
                (finished ??= new List<long>()).Add(kv.Key);
            }
        }

        if (finished != null)
            foreach (var id in finished) _tracks.Remove(id);
    }

    // ---------------------------------------------------------------- 预设动画

    /// 预备入场：随从在后端已入场、但入场动画还在队列中排队时，
    public void PrepareEnter(long entityId, float height = 124f)
    {
        var t = TrackOf(entityId);
        t.Running.Clear();
        t.Motion = new UnitMotion
        {
            Offset = new Vector2(0f, height),
            Scale = 1f,
            FlipX = 0f,
            Alpha = 0f,
        };
    }

    /// 入场：从座位下方钻出。
    /// 身材增益/减益弹跳：buff 时向上膨胀发光，否则下压收缩。
    public void PlayStatPulse(long entityId, bool isBuff)
    {
        var t = TrackOf(entityId);
        if (t == null) return;
        float peak = isBuff ? 0.24f : -0.16f;
        float lift = isBuff ? -12f : 8f;
        Play(entityId, new Anim(0.28f, Ease.OutBack, v =>
        {
            float wave = Mathf.Sin(v * Mathf.Pi);
            t.Motion.Scale = 1f + peak * wave;
            t.Motion.Offset = new Vector2(0f, lift * wave);
        }, () => { ResetKeepLayout(t); }));
    }

    public void PlayEnter(long entityId, float height = 124f)
    {
        var t = TrackOf(entityId);
        // 192 号文档 3-B：Clear 会杀掉正在跑的槽位重排，
        // 这里像 PlayEvolve 一样先把残余偏移抓下来，在入场过程中顺滑归零。
        Vector2 startLayoutOffset = t.Motion.LayoutOffset;
        t.Running.Clear();

        Play(entityId, new Anim(0.28f, Ease.OutBack, v =>
        {
            if (_aimingEntity == entityId) return;
            float lk = Mathf.Clamp(v, 0f, 1f);
            t.Motion.LayoutOffset = startLayoutOffset * (1f - lk);
            t.Motion.Offset = new Vector2(0f, height * (1f - v));
            t.Motion.Alpha = Mathf.Clamp(v * 2.0f, 0f, 1f);
            t.Motion.Scale = 1f;
        }, () =>
        {
            if (_aimingEntity != entityId) t.Motion = UnitMotion.Idle;
        }));
    }

    /// 普通破坏/消失离场：原地缩小、上浮并淡出。
    public void PlayLeave(long entityId, Action onDone = null)
    {
        var t = TrackOf(entityId);
        t.Running.Clear();

        Play(entityId, new Anim(0.26f, Ease.InCubic, v =>
        {
            t.Motion.Scale = Mathf.Max(0.15f, 1f - v * 0.75f);
            t.Motion.Alpha = Mathf.Clamp(1f - v, 0f, 1f);
            t.Motion.Offset = new Vector2(0f, -v * 20f);
        }, () =>
        {
            ResetKeepLayout(t);
            onDone?.Invoke();
        }));
    }

    /// 进化 / 超进化（阻塞性）：升空 → 顶点翻面 → 砸落。
    public void PlayEvolve(long entityId, bool super)
    {
        var t = TrackOf(entityId);

        // 191 号文档 问题 3：进化动画会把「槽位重排」的平移动画杀掉，
        // 砸落时自然落进新分配的槽位。
        Vector2 startLayoutOffset = t.Motion.LayoutOffset;
        t.Running.Clear();

        float rise = super ? 92f : 74f;

        Play(entityId, new Anim(0.58f, Ease.Linear, v =>
        {
            t.Motion.Alpha = 1f;

            // 前 42%（升空阶段）把旧槽位偏移插值归零，
            // 砸落结束时 LayoutOffset 已经是 0，不会被 ResetKeepLayout 锁死。
            float layoutT = Mathf.Clamp(v / 0.42f, 0f, 1f);
            t.Motion.LayoutOffset = startLayoutOffset * (1f - Ease.OutCubic(layoutT));

            if (v < 0.42f)
            {
                float k = Ease.OutCubic(v / 0.42f);
                t.Motion.Offset = new Vector2(0f, -rise * k);
                t.Motion.FlipX = Ease.InOutCubic(k) * 0.5f;
                t.Motion.Scale = 1f + 0.12f * k;
            }
            else if (v < 0.58f)
            {
                float k = (v - 0.42f) / 0.16f;
                t.Motion.Offset = new Vector2(0f, -rise);
                t.Motion.FlipX = 0.5f + k * 0.5f;
                t.Motion.Scale = 1.12f;
            }
            else
            {
                float k = Ease.InCubic((v - 0.58f) / 0.42f);
                t.Motion.Offset = new Vector2(0f, -rise * (1f - k));
                t.Motion.FlipX = 0f;
                t.Motion.Scale = 1f + 0.12f * Mathf.Sin(k * Mathf.Pi);
            }
        }, () => { ResetKeepLayout(t); }));
    }

    /// 被超进化随从击杀：高速弹射砸向其所属主战者，撞击后碎裂。
    public void PlayKnockToLeader(long entityId, Vector2 targetOffset, Action onDone = null)
    {
        var t = TrackOf(entityId);
        t.Running.Clear();

        Play(entityId, new Anim(0.36f, Ease.InQuad, v =>
        {
            t.Motion.Offset = targetOffset * v;
            t.Motion.Scale = 1.05f - v * 0.25f;
            t.Motion.FlipX = v * 0.25f;
            t.Motion.Alpha = v < 0.85f ? 1f : Mathf.Clamp((1f - v) / 0.15f, 0f, 1f);
        }, () =>
        {
            ResetKeepLayout(t);
            onDone?.Invoke();
        }));
    }

    /// 攻击冲锋：撞向目标再弹回原位。
    public void PlayLunge(long entityId, Vector2 targetOffset, Action onHit = null)
    {
        var t = TrackOf(entityId);
        t.Running.Clear();
        bool hitFired = false;

        Play(entityId, new Anim(0.28f, Ease.Linear, v =>
        {
            t.Motion.Alpha = 1f;
            if (v < 0.45f)
            {
                t.Motion.Offset = targetOffset * Ease.InQuad(v / 0.45f) * 0.82f;
            }
            else
            {
                if (!hitFired)
                {
                    hitFired = true;
                    onHit?.Invoke();
                }
                float k = (v - 0.45f) / 0.55f;
                t.Motion.Offset = targetOffset * 0.82f * (1f - Ease.OutQuad(k));
            }
        }, () =>
        {
            if (!hitFired) onHit?.Invoke();
            ResetKeepLayout(t);
        }));
    }

    /// 受击抖动。
    public void PlayHitShake(long entityId)
    {
        var t = TrackOf(entityId);
        Play(entityId, new Anim(0.18f, Ease.Linear, v =>
        {
            float amp = 7f * (1f - v);
            t.Motion.Offset = new Vector2(Mathf.Sin(v * 48f) * amp, 0f);
        }, () =>
        {
            if (_aimingEntity != entityId) ResetKeepLayout(t);
        }));
    }
}
```

### `src/Ui/Battle/BoardUnitWidget.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 场上棋子（随从 / 护符）。
public partial class BoardUnitWidget : Control
{
    public RuntimeEntity Entity { get; private set; }

    /// 本棋子所属战斗界面的动画调度器。
    /// **不能是 static**：截图模式与正常流程都可能各建一个 BattleScreenRoot，
    private BoardAnimDirector _director;

    public void BindDirector(BoardAnimDirector d) => _director = d;


    /// 点击回调。返回 true 表示这次点击已被「选择目标（PendingChoice）」消费，
    public Func<RuntimeEntity, bool> OnClicked;

    private bool _suppressDraw;

    /// 只隐藏绘制、仍占住容器格子。
    /// 绝不能用 <c>Visible = false</c>：Godot 的 HBoxContainer 一旦看到子节点不可见，
    public bool SuppressDraw
    {
        get => _suppressDraw;
        set
        {
            if (_suppressDraw == value) return;
            _suppressDraw = value;
            QueueRedraw();
        }
    }
    public event Action<RuntimeEntity> OnRightClicked;
    public event Action<RuntimeEntity, Vector2> OnDragAttackStarted;
    public event Action<RuntimeEntity, Vector2> OnDragAttackMoved;
    public event Action<RuntimeEntity, Vector2> OnDragAttackReleased;

    private bool _selected;
    private bool _canAttack;

    /// 左键已按下但尚未松开。用于区分「轻点查看」与「拖拽攻击」。
    private bool _pointerDown;
    /// 按下时的全局坐标，松手时比较位移量。
    private Vector2 _pressGlobalPos;
    /// 超过这个位移量才算拖拽，否则算轻点。8px 是常见触控阈值。
    private const float DragThreshold = 8f;
    /// 能否攻击敌方主战者。false 表示只能攻击随从（画橙圈）。
    private bool _canAttackLeader;

    /// 候选态：当前有一处挂起选择正在等玩家点它。
    private bool _isCandidate;

    private bool _isAttackLegal;
    private bool _isAttackHovered;
    private string _attackDenyReason;

    /// 拖拽攻击时的目标态。
    public void SetAttackTargetState(bool isLegal, bool isHovered, string denyReason = null)
    {
        if (_isAttackLegal == isLegal && _isAttackHovered == isHovered
            && _attackDenyReason == denyReason) return;
        _isAttackLegal = isLegal;
        _isAttackHovered = isHovered;
        _attackDenyReason = denyReason;
        QueueRedraw();
    }

    /// 压暗态：有挂起选择时，非候选棋子要淡出，
    private bool _dimmed;
    private UnitAbilityBadge _badge = UnitAbilityBadge.None;
    private float _triggerFlash;
    private float _pulseTime;
    private bool _dragging;

    public const float UnitW = 96f;
    public const float UnitH = 124f;
    private const float W = UnitW;
    private const float H = UnitH;

    /// 设置挂起选择的候选态。
    public void SetChoiceState(bool isCandidate, bool dimmed)
    {
        _isCandidate = isCandidate;
        // 攻击瞄准态：合法目标亮绯红呼吸框，非法目标压暗并可带原因。
        _dimmed = dimmed;
        QueueRedraw();
    }

    public void Setup(RuntimeEntity e, bool selected, bool canAttack, bool canAttackLeader = true)
    {
        Entity = e ?? throw new ArgumentNullException(nameof(e));
        _selected = selected;
        _canAttack = canAttack;
        _canAttackLeader = canAttackLeader;
        _badge = UnitAbilityBadgeResolver.Resolve(e.Def);

        CustomMinimumSize = new Vector2(W, H);
        Size = new Vector2(W, H);
        MouseFilter = MouseFilterEnum.Stop;
        MouseDefaultCursorShape = CursorShape.PointingHand;
        QueueRedraw();
    }

    /// 把动画状态写进控件的**真实** Position / Scale / Modulate。
    /// 为什么不能用 DrawSetTransform 在 _Draw 里偏移：
    /// 当前动画变换（只读，供 _Draw 应用）。
    public UnitMotion Motion => _motion;

    private UnitMotion _motion = UnitMotion.Idle;

    /// 视觉血量补偿：后端已扣血、但受击动画还在 _seq 排队未播时，
    public int VisualLifeOffset
    {
        get => _visualLifeOffset;
        set
        {
            if (_visualLifeOffset == value) return;
            _visualLifeOffset = value;
            // 必须主动重绘：控件只在「有动画在跑」时每帧 QueueRedraw，
            // 静止状态下改了血量不重画，盾牌会一直停在旧数字上。
            QueueRedraw();
        }
    }

    private int _visualLifeOffset;

    public int VisualAttackOffset
    {
        get => _visualAttackOffset;
        set
        {
            if (_visualAttackOffset == value) return;
            _visualAttackOffset = value;
            QueueRedraw();
        }
    }

    private int _visualAttackOffset;

    /// 视觉进化延迟：后端已进化、但进化翻面动画还在队列里没播时，
    public bool HideEvolveVisual
    {
        get => _hideEvolveVisual;
        set
        {
            if (_hideEvolveVisual == value) return;
            _hideEvolveVisual = value;
            QueueRedraw();
        }
    }

    private bool _hideEvolveVisual;

    /// 接收动画状态。
    public void ApplyMotion(UnitMotion m)
    {
        bool changed = !_motion.Equals(m);
        _motion = m;
        if (changed) QueueRedraw();
    }



    /// 触发时机能力时调用：播放一圈光效。
    public void PlayTriggerFlash()
    {
        if (!UnitAbilityBadgeResolver.FlashesOnTrigger(_badge)) return;
        _triggerFlash = 1f;
    }

    public override void _Process(double delta)
    {
        // 有动画在跑就每帧重绘（变换在 _Draw 里应用）。
        if (Entity != null && _director != null && _director.IsAnimating(Entity.EntityId))
            QueueRedraw();

        // 候选圈需要持续脉动，所以有候选时也必须每帧重绘。
        if (_isCandidate)
        {
            _pulseTime += (float)delta;
            QueueRedraw();
        }

        // 底部正中徽章有 2 个以上时要轮播，必须持续推进时间并重绘。
        _badgeCycleTime += (float)delta;
        if (CollectBottomCenterBadges().Count > 1) QueueRedraw();

        if (_triggerFlash <= 0f) return;
        _triggerFlash = Mathf.Max(0f, _triggerFlash - (float)delta * 1.6f);
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (_suppressDraw) return;
        if (Entity?.Def == null) return;

        // 处于 PrepareEnter 隐身预备态（已入场但入场动画还在排队）时
        // 自绘内容在 _Draw 里，光靠 Modulate 仍会因为残留帧而闪一下。
        if (_motion.Alpha <= 0.001f)
        {
            Modulate = new Color(1, 1, 1, 0f);
            return;
        }

        var def = Entity.Def;

        // ---- 应用动画变换（只影响绘制，不动控件本体）----
        // —— 玩家看到「打出后随从直接消失」。
        var mo = _motion;
        bool moved = !mo.IsIdle;

        if (moved)
        {
            float squeeze = Mathf.Abs(Mathf.Cos(Mathf.Pi * mo.FlipX));

            // DrawSetTransform 会改变后续绘制的坐标系**原点**。
            // 变换必须以控件的左上角为原点、把偏移折算进 origin：
            //   origin = 控件原点 + 偏移 + (1-s)*中心  ← 让缩放绕中心发生
            float sxScale = mo.Scale * squeeze;
            var pivotShift = new Vector2(
                W * 0.5f * (1f - sxScale),
                H * 0.5f * (1f - mo.Scale));

            // 总位移 = 一次性演出（攻击/受击）+ 布局重排残留。
            // 两个通道分开存，攻击动画不会把布板位移冲掉。
            DrawSetTransform(mo.Offset + mo.LayoutOffset + pivotShift, 0f, new Vector2(sxScale, mo.Scale));

            Modulate = new Color(1, 1, 1, Mathf.Clamp(mo.Alpha, 0f, 1f));
        }
        else
        {
            DrawSetTransform(Vector2.Zero, 0f, Vector2.One);
            Modulate = Colors.White;
        }
        var font = ThemeDB.FallbackFont;
        Color clanCol = SvWbTheme.ClanColor(def.Clan.IsValid ? def.Clan.Name : null);

        bool isAmulet = def.Kind is CardKind.Amulet or CardKind.Crest;

        DrawCardFrame(clanCol, def);

        DrawArtwork(clanCol, def, isAmulet);

        if (def.Kind == CardKind.Follower)
        {
            // 进化动画还没播时，身材要显示**进化前**的数值。
            // 提前显示会让玩家看到「卡还没翻，身材先涨」。
            int evoAtk = 0, evoLife = 0;
            if (HideEvolveVisual && (Entity.IsEvolved || Entity.IsSuperEvolved))
            {
                var rules = CurrentController?.State?.Rules;
                evoAtk = Entity.IsSuperEvolved
                    ? (rules?.SuperEvolveBonusAttack ?? 3)
                    : (rules?.EvolveBonusAttack ?? 2);
                evoLife = Entity.IsSuperEvolved
                    ? (rules?.SuperEvolveBonusLife ?? 3)
                    : (rules?.EvolveBonusLife ?? 2);
            }

            int shownAtk = Math.Max(0, Entity.Attack + VisualAttackOffset - evoAtk);
            // VisualLifeOffset 是**已扣但未播**的伤害，符号为正表示「补回去」。
            int shownLife = Math.Max(0, Entity.Life + VisualLifeOffset - evoLife);

            // 攻防数字按 Buff / 受伤变色：+2/+2 变绿、掉血变红，
            // 否则玩家看不出这个随从被加强过还是被打残了。
            Color atkCol = shownAtk > def.BaseAttack ? new Color("4ADE80")
                         : shownAtk < def.BaseAttack ? new Color("F87171") : Colors.White;
            Color lifeCol = shownLife > def.BaseLife ? new Color("4ADE80")
                          : shownLife < def.BaseLife ? new Color("F87171") : Colors.White;
            DrawSwordBadge(new Vector2(16f, H - 22f), shownAtk, font, atkCol);
            DrawShieldBadge(new Vector2(W - 16f, H - 22f), shownLife, font, lifeCol);
        }

        DrawAbilityBadge(new Vector2(W * 0.5f, H - 12f), font);

        if (isAmulet) DrawCountdown(def, font);

        if (!HideEvolveVisual && (Entity.IsEvolved || Entity.IsSuperEvolved))
        {
            Color glow = Entity.IsSuperEvolved ? SvWbTheme.AccentPurple : SvWbTheme.AccentGold;
            DrawRect(new Rect2(0, 0, W, H), glow, false, 3f);
        }

        // 候选态：金色呼吸瞄准圈。
        // 没有它，玩家只能靠「点了有反应/没反应」来猜哪些是合法目标。
        if (_isCandidate)
        {
            float pulse = 0.55f + 0.45f * Mathf.Sin(_pulseTime * 4f);
            var gold = new Color(0.98f, 0.85f, 0.28f, pulse);
            DrawRect(new Rect2(-5, -5, W + 10, H + 10), gold, false, 3f);
            DrawRect(new Rect2(-9, -9, W + 18, H + 18),
                     new Color(0.98f, 0.85f, 0.28f, pulse * 0.35f), false, 1.5f);

            // 四角瞄准刻线
            float c = 14f;
            var corners = new[]
            {
                (new Vector2(-5, -5), new Vector2(-5 + c, -5), new Vector2(-5, -5 + c)),
                (new Vector2(W + 5, -5), new Vector2(W + 5 - c, -5), new Vector2(W + 5, -5 + c)),
                (new Vector2(-5, H + 5), new Vector2(-5 + c, H + 5), new Vector2(-5, H + 5 - c)),
                (new Vector2(W + 5, H + 5), new Vector2(W + 5 - c, H + 5), new Vector2(W + 5, H + 5 - c)),
            };
            foreach (var (o, a, b) in corners)
            {
                DrawLine(o, a, gold, 2.5f);
                DrawLine(o, b, gold, 2.5f);
            }
        }

        // 攻击瞄准态：合法目标绯红呼吸框；悬停叠锁定准星。
        if (_isAttackLegal)
        {
            float ap = 0.55f + 0.45f * Mathf.Sin(_pulseTime * 5f);
            var crimson = new Color(0.98f, 0.30f, 0.35f, ap);
            DrawRect(new Rect2(-5, -5, W + 10, H + 10), crimson, false, 3f);
            if (_isAttackHovered)
            {
                var ctr = new Vector2(W * 0.5f, H * 0.5f);
                DrawArc(ctr, 26f, 0, Mathf.Tau, 32, crimson, 2.5f);
                DrawArc(ctr, 20f, 0, Mathf.Tau, 32, new Color(1f, 0.85f, 0.35f, ap), 1.5f);
                DrawLine(ctr + new Vector2(-30, 0), ctr + new Vector2(-16, 0), crimson, 2f);
                DrawLine(ctr + new Vector2(16, 0), ctr + new Vector2(30, 0), crimson, 2f);
                DrawLine(ctr + new Vector2(0, -30), ctr + new Vector2(0, -16), crimson, 2f);
                DrawLine(ctr + new Vector2(0, 16), ctr + new Vector2(0, 30), crimson, 2f);
            }
        }
        else if (_isAttackHovered)
        {
            // 非法敌方目标：红叉 + 原因
            var deny = new Color(0.92f, 0.25f, 0.25f, 0.95f);
            DrawLine(new Vector2(-4, -4), new Vector2(W + 4, H + 4), deny, 3.5f);
            DrawLine(new Vector2(W + 4, -4), new Vector2(-4, H + 4), deny, 3.5f);
            if (!string.IsNullOrEmpty(_attackDenyReason))
            {
                var fs = ThemeDB.FallbackFont;
                var sz = fs.GetStringSize(_attackDenyReason, HorizontalAlignment.Left, -1, 11);
                var bp = new Vector2((W - sz.X) * 0.5f - 4f, -22f);
                DrawRect(new Rect2(bp, new Vector2(sz.X + 8f, 18f)), new Color(0.10f, 0.02f, 0.02f, 0.92f));
                DrawString(fs, bp + new Vector2(4f, 13f), _attackDenyReason,
                           HorizontalAlignment.Left, -1, 11, new Color(1f, 0.75f, 0.75f));
            }
        }

        // 压暗态：非候选棋子淡出
        if (_dimmed)
            DrawRect(new Rect2(0, 0, W, H), new Color(0.02f, 0.03f, 0.06f, 0.62f));

        if (_selected) DrawRect(new Rect2(-3, -3, W + 6, H + 6), SvWbTheme.AccentCyan, false, 2.5f);

        // 可攻击光环分两档：
        // 两者都画绿圈会让玩家误以为可以直接糊脸，点下去才被拒。
        if (_canAttack && !_selected)
        {
            var ring = _canAttackLeader
                ? new Color(0.20f, 0.83f, 0.60f, 0.85f)   // 绿
                : new Color(0.95f, 0.60f, 0.15f, 0.90f);  // 橙
            DrawRect(new Rect2(-2, -2, W + 4, H + 4), ring, false, 2.5f);
        }

        // ---- 关键词与光环贴图 ----
        // 守护/屏障/潜行在战场上完全不可见。
        DrawKeywordVisuals();
        // 时机能力触发光效：一圈扩散的光环
        if (_triggerFlash > 0f)
        {
            float a = _triggerFlash;
            float r = (1f - a) * 42f;
            DrawArc(new Vector2(W * 0.5f, H * 0.5f), 40f + r, 0, Mathf.Tau, 36,
                    new Color(0.35f, 1.0f, 0.55f, a * 0.9f), 3f);
        }
    }

    /// 绘制关键词外框与角落徽章。
    private void DrawKeywordVisuals()
    {
        var e = Entity;
        if (e == null) return;
        var schema = CurrentController?.Schema;
        if (schema == null) return;

        // 必须走 HasEffectiveKeyword：由场上常驻光环赋予的
        // 【守护】【屏障】【潜行】【不受能力影响】也要能画出外框。
        var stKw = CurrentController?.State;
        bool Has(string kw)
            => stKw != null ? stKw.HasEffectiveKeyword(e, schema.Keyword(kw))
                            : e.Keywords.Contains(schema.Keyword(kw));

        // 外框装甲：铺在棋子外围，稍微超出边界制造「装甲包边」的观感
        void Frame(string key)
        {
            var tex = KeywordSvgAtlas.Get(key);
            if (tex != null)
                DrawTextureRect(tex, new Rect2(-4, -6, W + 8, H + 12), false);
        }

        if (Has("ward")) Frame("frame_ward");
        if (Has("barrier")) Frame("frame_barrier");
        if (Has("ambush")) Frame("frame_ambush");
        if (Has("intimidate")) Frame("frame_intimidate");
        if (Has("aura")) Frame("frame_aura");
        if (Has("immune_effects") || Has("immune_effects_except_stats")
            || Has("immune_damage") || Has("immune_ability_damage")
            || Has("immune_combat_damage"))
        {
            Frame("frame_immune");
            var ring = KeywordSvgAtlas.Get("ring_immune");
            if (ring != null)
                DrawTextureRect(ring, new Rect2(W * 0.5f - 66, H * 0.5f - 66, 132, 132), false);
        }

        // 关键词徽章（毁灭 / 虹吸 / 免进化点 / 多次攻击）已统一移到
        // DrawAbilityBadge 的底部正中轮播里 —— 画在左下角会挡住攻击力数字。

        // 减伤 / 上限光环：生命值正上方一枚琥珀符文小盾
        var st = CurrentController?.State;
        if (st != null)
        {
            var mods = new System.Collections.Generic.List<ShadowverseFan.KernelV3.Ast.DamageModifierNode>();
            foreach (var pair in st.QueryDamageModifiers(e)) mods.Add(pair.Node);
            if (mods.Count > 0)
            {
                var sh = KeywordSvgAtlas.Get("badge_shield");
                if (sh != null)
                {
                    var sp = new Vector2(W - 26, 2);
                    DrawTextureRect(sh, new Rect2(sp, new Vector2(22, 22)), false);

                    // 必须印出数值：只画盾牌图标，玩家分不清是 -1 还是 -5，
                    // 也分不清是减伤还是伤害上限。
                    var dm0 = mods[0];
                    int amt = 0;
                    try
                    {
                        var ev0 = CurrentController?.State;
                        if (ev0 != null)
                        {
                            var eval0 = new ShadowverseFan.KernelV3.Vm.VmEval(ev0);
                            foreach (var pair in ev0.QueryDamageModifiers(e))
                            {
                                amt = eval0.EvalNum(pair.Node.Amount, pair.Scope);
                                break;
                            }
                        }
                    }
                    catch { amt = 0; }

                    string tip = dm0.Kind == ShadowverseFan.KernelV3.Ast.DamageAuraKind.TakenCap
                        ? "<=" + amt
                        : (dm0.IsReduction ? "-" : "+") + amt;
                    DrawString(ThemeDB.FallbackFont, sp + new Vector2(-12, 30), tip,
                               HorizontalAlignment.Center, 34, 10,
                               new Color(1f, 0.92f, 0.55f));
                }
            }
        }
    }

    /// 随从与护符共用的卡框。
    private void DrawCardFrame(Color clanCol, CardDef def)
    {
        // 1) 外描边：比主框外扩 2px 的深色边 —— 让框从战场底色里分离出来。
        Vector2[] outer =
        {
            new(1f, 36f),
            new(W * 0.22f - 2f, 6f),
            new(W * 0.5f, 0f),
            new(W * 0.78f + 2f, 6f),
            new(W - 1f, 36f),
            new(W - 1f, H - 4f),
            new(1f, H - 4f),
        };
        DrawColoredPolygon(outer, new Color("0B0F1A"));

        // 2) 主框：稀有度色（与手牌稀有度配色一致）。
        // 桌面上卡很小，只染最外一圈 —— 整块铺满稀有度色会让场面花掉。
        Vector2[] frame =
        {
            new(3f, 34f),
            new(W * 0.22f, 8f),
            new(W * 0.5f, 2f),
            new(W * 0.78f, 8f),
            new(W - 3f, 34f),
            new(W - 3f, H - 6f),
            new(3f, H - 6f),
        };
        DrawColoredPolygon(frame, RarityRim(def));

        // 3) 内描边：比内框外扩 2px 的深色边 —— 让立绘不直接压在主框上。
        Vector2[] bevel =
        {
            new(4f, 38f),
            new(W * 0.24f - 2f, 14f),
            new(W * 0.5f, 8f),
            new(W * 0.76f + 2f, 14f),
            new(W - 4f, 38f),
            new(W - 4f, H - 7f),
            new(4f, H - 7f),
        };
        DrawColoredPolygon(bevel, new Color("0B0F1A"));

        // 4) 内底：深色，托住立绘。
        Vector2[] inner =
        {
            new(6f, 36f),
            new(W * 0.24f, 12f),
            new(W * 0.5f, 6f),
            new(W * 0.76f, 12f),
            new(W - 6f, 36f),
            new(W - 6f, H - 9f),
            new(6f, H - 9f),
        };
        DrawColoredPolygon(inner, new Color("161228"));

        // 5) 顶部内高光：沿内框上沿的一道 1px 浅线，给框一点立体感。
        DrawPolyline(new[] { inner[1], inner[2], inner[3] },
                     new Color(1f, 1f, 1f, 0.30f), 1f);
    }

    /// 稀有度外框色（与 CardVisualWidget.RarityPalette 的 rim 一致）。
    private static Color RarityRim(CardDef d) => (d?.Rarity ?? 0) switch
    {
        1 => new Color("B07A4A"),
        2 => new Color("C8D0DC"),
        3 => new Color("E6B23C"),
        4 => new Color("C77DFF"),
        _ => new Color("B07A4A"),
    };

    /// 把立绘按棋子外轮廓逐行裁切后画出来。
    private static readonly Dictionary<(int, bool, bool), Texture2D> _clippedCache = new();

    /// 玩家切换了某卡的立绘版本（原画⇄异画）时调用：
    public static void InvalidateArtCache(int cardId)
    {
        foreach (var key in _clippedCache.Keys.Where(k => k.Item1 == cardId).ToList())
            _clippedCache.Remove(key);
    }

    /// 双线性插值采样（187 号文档 专题一 ②）。
    private static Color SampleBilinear(Image img, float u, float v)
    {
        int w = img.GetWidth(), h = img.GetHeight();
        if (w <= 0 || h <= 0) return new Color(0, 0, 0, 0);

        float x = Mathf.Clamp(u - 0.5f, 0f, w - 1f);
        float y = Mathf.Clamp(v - 0.5f, 0f, h - 1f);
        int x0 = (int)x, y0 = (int)y;
        int x1 = Mathf.Min(x0 + 1, w - 1), y1 = Mathf.Min(y0 + 1, h - 1);
        float fx = x - x0, fy = y - y0;

        Color c00 = img.GetPixel(x0, y0), c10 = img.GetPixel(x1, y0);
        Color c01 = img.GetPixel(x0, y1), c11 = img.GetPixel(x1, y1);
        return c00.Lerp(c10, fx).Lerp(c01.Lerp(c11, fx), fy);
    }

    private static Texture2D GetClippedArt(int cardId, bool isAmulet, bool evolved = false)
    {
        var key = (cardId, isAmulet, evolved);
        if (_clippedCache.TryGetValue(key, out var hit)) return hit;

        // 进化后优先用进化立绘；没有 _e 图时回落进化前，缓存键不同互不污染。
        var tex = evolved
            ? ShadowverseFan.Ui.CardArtLoader.LoadEvolved(cardId)
              ?? ShadowverseFan.Ui.CardArtLoader.Load(cardId)
            : ShadowverseFan.Ui.CardArtLoader.Load(cardId);
        if (tex == null) { _clippedCache[key] = null; return null; }

        var img = tex.GetImage();
        if (img == null || img.IsEmpty()) { _clippedCache[key] = null; return null; }
        img = img.Duplicate() as Image;
        if (img == null) { _clippedCache[key] = null; return null; }
        if (img.IsCompressed()) img.Decompress();
        img.Convert(Image.Format.Rgba8);

        var art = OutlineBounds(InnerOutline(isAmulet));
        var poly = InnerOutline(isAmulet);
        var src = FitSourceRect(tex.GetSize(), art.Size);

        // 3 倍超采样（187 号文档 专题一 ②）：
        // 边缘与细节都能保住。
        const int SS = 3;
        int logicalW = Mathf.Max(1, Mathf.RoundToInt(art.Size.X));
        int logicalH = Mathf.Max(1, Mathf.RoundToInt(art.Size.Y));
        int dstW = logicalW * SS;
        int dstH = logicalH * SS;
        var outImg = Image.CreateEmpty(dstW, dstH, false, Image.Format.Rgba8);

        for (int y = 0; y < dstH; y++)
        {
            // 逻辑坐标：把超采样行号折回控件坐标，多边形跨度仍按逻辑像素算。
            float logicalY = art.Position.Y + (y + 0.5f) / SS;
            var (left, right) = SpanAt(poly, logicalY);
            if (right - left <= 0.5f) continue;

            // SpanAt 返回的是**控件坐标系**的绝对 X（例如 8..88），
            // 右边被裁掉一条、左边留一条透明 —— 表现为棋子和卡框之间有黑边。
            float ox = art.Position.X;
            int x0 = Mathf.Clamp(Mathf.FloorToInt((left - ox) * SS), 0, dstW - 1);
            int x1 = Mathf.Clamp(Mathf.CeilToInt((right - ox) * SS), 0, dstW);
            if (x1 <= x0) continue;

            for (int x = x0; x < x1; x++)
            {
                float u = src.Position.X + (x + 0.5f) / dstW * src.Size.X;
                float v = src.Position.Y + (y + 0.5f) / dstH * src.Size.Y;
                // 双线性插值替代最近邻 GetPixel，消除硬边与锯齿。
                outImg.SetPixel(x, y, SampleBilinear(img, u, v));
            }
        }

        // 超采样图同样要带 Mipmaps：绘制时缩回 1/3 尺寸，由硬件平滑降采样。
        try { outImg.GenerateMipmaps(); } catch { }
        var outTex = ImageTexture.CreateFromImage(outImg);
        _clippedCache[key] = outTex;
        return outTex;
    }

    private void DrawArtClippedToOutline(Texture2D tex, Rect2 dst, Rect2 src, bool isAmulet)
    {
        const int ROW = 2;
        int rows = Mathf.CeilToInt(dst.Size.Y / ROW);
        var poly = InnerOutline(isAmulet);

        for (int i = 0; i < rows; i++)
        {
            float y0 = dst.Position.Y + i * ROW;
            float h = Mathf.Min(ROW, dst.Position.Y + dst.Size.Y - y0);
            if (h <= 0f) break;

            // 取该行中线问轮廓边界，避免边缘抖动
            var (left, right) = SpanAt(poly, y0 + h * 0.5f);
            if (right - left <= 0.5f) continue;

            float x0 = left;
            float full = right - left;

            // 对应的源矩形：按比例映射到 src
            float v0 = (y0 - dst.Position.Y) / dst.Size.Y;
            float vh = h / dst.Size.Y;
            var s = new Rect2(
                src.Position.X + (0f) * src.Size.X,
                src.Position.Y + v0 * src.Size.Y,
                src.Size.X,
                vh * src.Size.Y);

            DrawTextureRectRegion(tex, new Rect2(x0, y0, full, h), s);
        }
    }

    /// 立绘可绘区域的**外框内沿**多边形。
    /// 必须与 DrawFollowerArch / DrawAmuletFrame 里那个 inner 多边形是同一组坐标 ——
    private static Vector2[] InnerOutline(bool isAmulet)
    {
        // 随从与护符共用同一组内框坐标 —— 用户要求「与随从一致的卡框」。
        // isAmulet 入参保留只为兼容现有调用点，不再区分形状。
        _ = isAmulet;
        return new Vector2[]
        {
            new(6f, 36f),
            new(W * 0.24f, 12f),
            new(W * 0.5f, 6f),
            new(W * 0.76f, 12f),
            new(W - 6f, 36f),
            new(W - 6f, H - 9f),
            new(6f, H - 9f),
        };
    }

    /// 多边形的外接矩形。
    private static Rect2 OutlineBounds(Vector2[] poly)
    {
        float minX = float.MaxValue, minY = float.MaxValue;
        float maxX = float.MinValue, maxY = float.MinValue;

        foreach (var p in poly)
        {
            if (p.X < minX) minX = p.X;
            if (p.X > maxX) maxX = p.X;
            if (p.Y < minY) minY = p.Y;
            if (p.Y > maxY) maxY = p.Y;
        }

        return new Rect2(minX, minY, maxX - minX, maxY - minY);
    }

    /// 求多边形在水平线 y 处的左右边界（扫描线裁剪的核心）。
    private static (float left, float right) SpanAt(Vector2[] poly, float y)
    {
        float min = float.MaxValue, max = float.MinValue;

        for (int i = 0; i < poly.Length; i++)
        {
            var a = poly[i];
            var b = poly[(i + 1) % poly.Length];

            // 水平边不参与求交
            if (Mathf.IsEqualApprox(a.Y, b.Y)) continue;

            float lo = Mathf.Min(a.Y, b.Y);
            float hi = Mathf.Max(a.Y, b.Y);
            if (y < lo || y > hi) continue;

            float t = (y - a.Y) / (b.Y - a.Y);
            float x = a.X + (b.X - a.X) * t;

            if (x < min) min = x;
            if (x > max) max = x;
        }

        return min > max ? (0f, 0f) : (min, max);
    }

    /// 从纹理里取一块与目标区域等宽高比的源矩形（居中裁切）。
    private static Rect2 FitSourceRect(Vector2 texSize, Vector2 boxSize)
    {
        if (texSize.X <= 0 || texSize.Y <= 0 || boxSize.X <= 0 || boxSize.Y <= 0)
            return new Rect2(0, 0, texSize.X, texSize.Y);

        float boxAspect = boxSize.X / boxSize.Y;
        float texAspect = texSize.X / texSize.Y;

        if (texAspect > boxAspect)
        {
            // 纹理更宽：左右各裁掉一部分
            float w = texSize.Y * boxAspect;
            return new Rect2((texSize.X - w) * 0.5f, 0, w, texSize.Y);
        }
        else
        {
            // 纹理更高：上下各裁掉一部分
            float h = texSize.X / boxAspect;
            return new Rect2(0, (texSize.Y - h) * 0.5f, texSize.X, h);
        }
    }

    /// 棋子的可绘区域多边形（上拱下方）。
    /// 立绘必须被这个形状裁掉 —— 之前用的是矩形 Rect2，
    private static Vector2[] ArtClipPolygon(bool isAmulet)
    {
        if (isAmulet)
        {
            return new Vector2[]
            {
                new(11f, 9f), new(W - 11f, 9f),
                new(W - 6f, 20f), new(W - 6f, H - 12f),
                new(6f, H - 12f), new(6f, 20f),
            };
        }

        // 随从：与 DrawFollowerArch 的 inner 多边形一致，再内缩 2px
        return new Vector2[]
        {
            new(9f, 38f),
            new(W * 0.24f, 14f),
            new(W * 0.5f, 8f),
            new(W * 0.76f, 14f),
            new(W - 9f, 38f),
            new(W - 9f, H - 11f),
            new(9f, H - 11f),
        };
    }

    private void DrawArtwork(Color clanCol, CardDef def, bool isAmulet)
    {
        // 立绘区域必须是**内框的外接矩形**，不能手写常量。
        // 拱顶那 7px 根本没画立绘，露出底色，看起来就是「上方有黑色缺口」。
        var art = OutlineBounds(InnerOutline(isAmulet));

        // 进化后换进化立绘：Entity.IsEvolved 的用 <id>_e.png，
        // 没有进化立绘的卡回落进化前（LoadEvolved 返回 null）。
        bool wantEvolved = Entity?.IsEvolved == true;
        var tex = wantEvolved
            ? ShadowverseFan.Ui.CardArtLoader.LoadEvolved(def.CardId)
              ?? ShadowverseFan.Ui.CardArtLoader.Load(def.CardId)
            : ShadowverseFan.Ui.CardArtLoader.Load(def.CardId);
        if (tex != null)
        {
            // 立绘必须被棋子边框裁掉。
            // 做到不变形且绝不越界。
            var src = FitSourceRect(tex.GetSize(), art.Size);

            // DrawTextureRectRegion 的源矩形必须落在纹理内。
            // 表现就是「路径对、文件在、却是白块」。这里钳到纹理边界内。
            var ts = tex.GetSize();
            float sw = Mathf.Min(src.Size.X, ts.X);
            float sh = Mathf.Min(src.Size.Y, ts.Y);
            float sx = Mathf.Clamp(src.Position.X, 0f, Mathf.Max(0f, ts.X - sw));
            float sy = Mathf.Clamp(src.Position.Y, 0f, Mathf.Max(0f, ts.Y - sh));

            // 按拱形轮廓逐行裁切。
            // 预裁切缓存：命中时每帧只剩 1 次 DrawTextureRect。
            var clipped = GetClippedArt(def.CardId, isAmulet, wantEvolved);
            if (clipped != null)
            {
                DrawTextureRect(clipped, art, false);
                return;
            }

            // 缓存不可用（图片读不出来）时退回扫描线，至少不会白块。
            DrawArtClippedToOutline(tex, art, new Rect2(sx, sy, sw, sh), isAmulet);
            return;
        }

        // 没有立绘的卡（DIY 卡、新卡）也要按拱形轮廓画，
        // 不能画成一块方形黑底 —— 那样一眼就能看出「这张卡没做」。
        // 逐行裁切到轮廓内，与有立绘的卡保持同一种外形。
        DrawProceduralArtClipped(clanCol, art, isAmulet);
    }

    /// 程序化卡面（无立绘时）。形状与有立绘时一致，按轮廓逐行裁切。
    private void DrawProceduralArtClipped(Color clanCol, Rect2 box, bool isAmulet)
    {
        const int ROW = 2;
        int rows = Mathf.CeilToInt(box.Size.Y / ROW);
        var poly = InnerOutline(isAmulet);

        Color top = clanCol.Darkened(0.45f).Lerp(new Color("141020"), 0.30f);
        Color bot = clanCol.Darkened(0.20f).Lerp(new Color("0B0F1A"), 0.35f);

        for (int i = 0; i < rows; i++)
        {
            float y0 = box.Position.Y + i * ROW;
            float h = Mathf.Min(ROW, box.Position.Y + box.Size.Y - y0);
            if (h <= 0f) break;

            var (left, right) = SpanAt(poly, y0 + h * 0.5f);
            if (right - left <= 0.5f) continue;

            // 上下渐变：越靠下越亮
            float t = (y0 - box.Position.Y) / Mathf.Max(1f, box.Size.Y);
            DrawRect(new Rect2(left, y0, right - left, h), top.Lerp(bot, t));
        }

        // 纹样（同样受轮廓约束：只在轮廓内画）
        Vector2 c = box.Position + box.Size * 0.5f;
        float r1 = box.Size.X * 0.34f;
        float r2 = box.Size.X * 0.20f;

        if (PointInsideOutline(c, poly))
        {
            DrawCircle(c, r1, clanCol.Lightened(0.45f) with { A = 0.38f });
            DrawCircle(c, r2, clanCol.Lightened(0.65f) with { A = 0.30f });
            DrawArc(c, box.Size.X * 0.32f, 0, Mathf.Tau, 30,
                    new Color(0.90f, 0.94f, 1f, 0.16f), 1.2f);
            DrawArc(c, box.Size.X * 0.22f, 0, Mathf.Tau, 24,
                    new Color(0.90f, 0.94f, 1f, 0.12f), 1.0f);
        }
    }

    /// 点是否在轮廓多边形内（射线法）。
    private static bool PointInsideOutline(Vector2 p, Vector2[] poly)
    {
        bool inside = false;
        int n = poly.Length;
        for (int i = 0, j = n - 1; i < n; j = i++)
        {
            if ((poly[i].Y > p.Y) != (poly[j].Y > p.Y)
                && p.X < (poly[j].X - poly[i].X) * (p.Y - poly[i].Y)
                         / (poly[j].Y - poly[i].Y) + poly[i].X)
            {
                inside = !inside;
            }
        }
        return inside;
    }

    private void DrawSwordBadge(Vector2 c, int atk, Font font, Color numCol)
    {
        Vector2[] poly =
        {
            new(c.X, c.Y - 15f), new(c.X + 10f, c.Y - 2f), new(c.X + 5f, c.Y + 3f),
            new(c.X + 8f, c.Y + 8f), new(c.X + 3f, c.Y + 13f),
            new(c.X - 3f, c.Y + 13f), new(c.X - 8f, c.Y + 8f),
            new(c.X - 5f, c.Y + 3f), new(c.X - 10f, c.Y - 2f),
        };
        DrawColoredPolygon(poly, new Color("D97706"));
        var inner = new Vector2[poly.Length];
        for (int i = 0; i < poly.Length; i++)
            inner[i] = c + (poly[i] - c) * 0.80f;
        DrawColoredPolygon(inner, new Color("1D4ED8"));

        string t = atk.ToString();
        var sz = font.GetStringSize(t, HorizontalAlignment.Left, -1, 15);
        DrawString(font, new Vector2(c.X - sz.X * 0.5f, c.Y + 6f), t,
                   HorizontalAlignment.Left, -1, 15, numCol);
    }

    private void DrawShieldBadge(Vector2 c, int life, Font font, Color numCol)
    {
        Vector2[] poly =
        {
            new(c.X, c.Y - 15f), new(c.X + 11f, c.Y - 10f), new(c.X + 10f, c.Y + 2f),
            new(c.X + 6f, c.Y + 10f), new(c.X, c.Y + 15f), new(c.X - 6f, c.Y + 10f),
            new(c.X - 10f, c.Y + 2f), new(c.X - 11f, c.Y - 10f),
        };
        DrawColoredPolygon(poly, new Color("D97706"));
        var inner = new Vector2[poly.Length];
        for (int i = 0; i < poly.Length; i++)
            inner[i] = c + (poly[i] - c) * 0.80f;
        DrawColoredPolygon(inner, new Color("991B1B"));

        string t = life.ToString();
        var sz = font.GetStringSize(t, HorizontalAlignment.Left, -1, 15);
        DrawString(font, new Vector2(c.X - sz.X * 0.5f, c.Y + 6f), t,
                   HorizontalAlignment.Left, -1, 15, numCol);
    }

    /// 徽章轮换计时（秒）。
    private float _badgeCycleTime;

    /// 收集要画在**底部正中**的徽章。
    private List<(string Kind, int Param)> CollectBottomCenterBadges()
    {
        var list = new List<(string Kind, int Param)>();
        var e = Entity;
        if (e == null || e.IsSilenced) return list;

        // 谢幕曲被移除（或从未有过）的随从不再轮播红书页。
        if (_badge == UnitAbilityBadge.LastWords && !e.LastWordsRemoved)
            list.Add(("last_words", 0));
        else if (_badge == UnitAbilityBadge.Triggered) list.Add(("triggered", 0));

        var schema = CurrentController?.Schema;
        var st = CurrentController?.State;
        if (schema == null) return list;

        bool Has(string kw)
        {
            var key = schema.Keyword(kw);
            return st != null ? st.HasEffectiveKeyword(e, key) : e.Keywords.Contains(key);
        }

        if (Has("bane")) list.Add(("badge_bane", 0));
        if (Has("drain")) list.Add(("badge_drain", 0));
        if (Has("free_evolve") || Has("free_super_evolve")) list.Add(("badge_free_evolve", 0));

        var mkKey = schema.Keyword("max_attacks_per_turn");
        if (e.KeywordValues.TryGetValue(mkKey, out int maxAtk) && maxAtk > 1)
            list.Add(("badge_multi_attack", maxAtk));

        return list;
    }

    /// 底部正中徽章。
    private void DrawAbilityBadge(Vector2 c, Font font)
    {
        var badges = CollectBottomCenterBadges();
        if (badges.Count == 0) return;

        const float Period = 2.0f;
        int idx = 0;
        float alpha = 1f;

        if (badges.Count > 1)
        {
            float total = _badgeCycleTime;
            idx = Mathf.PosMod(Mathf.FloorToInt(total / Period), badges.Count);
            float phase = total - Mathf.Floor(total / Period) * Period;
            if (phase < 0.22f) alpha = phase / 0.22f;
            else if (phase > Period - 0.22f) alpha = (Period - phase) / 0.22f;
            alpha = Mathf.Clamp(alpha, 0.15f, 1f);
        }

        var (kind, param) = badges[idx];
        if (kind == "last_words") { DrawRedPageIcon(c, alpha); return; }
        if (kind == "triggered") { DrawGreenFlagIcon(c, alpha); return; }

        var tex = KeywordSvgAtlas.Get(kind);
        if (tex == null) return;
        DrawCircle(c, 10.5f, new Color(0.05f, 0.06f, 0.09f, 0.88f * alpha));
        DrawTextureRect(tex, new Rect2(c - new Vector2(10, 10), new Vector2(20, 20)),
                        false, new Color(1, 1, 1, alpha));
        if (kind == "badge_multi_attack" && param > 1)
        {
            DrawString(font, c + new Vector2(8, 5), "x" + param,
                       HorizontalAlignment.Left, -1, 10, new Color(1f, 0.92f, 0.55f, alpha));
        }
    }

    /// 红色书页：一个上窄下宽的书页轮廓 + 两道书页纹。
    private void DrawRedPageIcon(Vector2 c, float alpha = 1f)
    {
        float w = 13f, h = 15f;
        DrawCircle(c, 9.5f, new Color(0.05f, 0.06f, 0.09f, 0.85f * alpha));

        Vector2[] page =
        {
            new(c.X - w * 0.5f, c.Y - h * 0.5f),
            new(c.X + w * 0.5f, c.Y - h * 0.5f),
            new(c.X + w * 0.42f, c.Y + h * 0.5f),
            new(c.X - w * 0.42f, c.Y + h * 0.5f),
        };
        DrawColoredPolygon(page, new Color(0.86f, 0.15f, 0.15f, alpha));
        DrawPolyline(new[] { page[0], page[1], page[2], page[3], page[0] },
                     new Color(0.99f, 0.65f, 0.65f, alpha), 1.2f);

        DrawLine(new Vector2(c.X - w * 0.25f, c.Y - h * 0.22f),
                 new Vector2(c.X + w * 0.25f, c.Y - h * 0.22f),
                 new Color(1f, 0.85f, 0.85f, 0.75f * alpha), 1f);
        DrawLine(new Vector2(c.X - w * 0.22f, c.Y + h * 0.05f),
                 new Vector2(c.X + w * 0.22f, c.Y + h * 0.05f),
                 new Color(1f, 0.85f, 0.85f, 0.6f * alpha), 1f);
    }

    /// 绿色旗帜：旗杆 + 三角旗面。
    private void DrawGreenFlagIcon(Vector2 c, float alpha = 1f)
    {
        DrawCircle(c, 9.5f, new Color(0.05f, 0.06f, 0.09f, 0.85f * alpha));

        // 旗杆
        DrawLine(new Vector2(c.X - 4f, c.Y - 8f), new Vector2(c.X - 4f, c.Y + 8f),
                 new Color(0.89f, 0.91f, 0.94f, alpha), 1.6f);

        Vector2[] flag =
        {
            new(c.X - 4f, c.Y - 8f),
            new(c.X + 7f, c.Y - 4.5f),
            new(c.X - 4f, c.Y - 1f),
        };
        DrawColoredPolygon(flag, new Color(0.13f, 0.77f, 0.37f, alpha));
        DrawPolyline(new[] { flag[0], flag[1], flag[2], flag[0] },
                     new Color(0.73f, 0.97f, 0.82f, alpha), 1.1f);
    }

    private void DrawCountdown(CardDef def, Font font)
    {
        // 191 号文档 问题 2：可堆叠护符（土之印 / 证据）的层数此前完全没画 ——
        // 并用「琥珀金圆章」与吟唱的冰蓝大数字区分开，一眼能分清是哪种资源。
        try
        {
            var schema = CurrentController?.Schema;
            if (schema != null && Entity?.Counters != null)
            {
                foreach (var counterName in schema.StackableAmulets.Keys)
                {
                    var skey = schema.Counter(counterName);
                    if (!skey.IsValid) continue;
                    if (!Entity.Counters.TryGetValue(skey, out int stackVal) || stackVal <= 0) continue;

                    // 层数圆章：右下角，暖金描边与吟唱的冰蓝数字形成对比。
                    Vector2 badge = new(W - 18f, H - 18f);
                    DrawCircle(badge, 13f, new Color(0.10f, 0.08f, 0.04f, 0.92f));
                    DrawArc(badge, 13f, 0, Mathf.Tau, 24, new Color("F59E0B"), 2.0f);

                    string st = stackVal.ToString();
                    var ssz = font.GetStringSize(st, HorizontalAlignment.Left, -1, 18);
                    var spos = new Vector2(badge.X - ssz.X * 0.5f, badge.Y + 6f);
                    DrawString(font, spos + new Vector2(1f, 1f), st,
                               HorizontalAlignment.Left, -1, 18, Colors.Black);
                    DrawString(font, spos, st,
                               HorizontalAlignment.Left, -1, 18, new Color("FEF08A"));
                    return;   // 可堆叠护符不再画吟唱数字，避免两个角标叠在一起
                }
            }
        }
        catch { }

        int cd = 0;
        try
        {
            var key = CurrentController?.Schema.Counter("countdown");
            if (key.HasValue && Entity.Counters != null
                && Entity.Counters.TryGetValue(key.Value, out int v)) cd = v;
        }
        catch { }

        if (cd <= 0) return;

        string t = cd.ToString();
        var sz = font.GetStringSize(t, HorizontalAlignment.Left, -1, 28);
        var pos = new Vector2(W - sz.X - 6f, H - 10f);
        DrawString(font, pos + new Vector2(1.5f, 1.5f), t,
                   HorizontalAlignment.Left, -1, 28, new Color(0, 0, 0, 0.8f));
        DrawString(font, pos, t, HorizontalAlignment.Left, -1, 28, new Color("E0F2FE"));
    }

    public static BattleSessionController CurrentController { get; set; }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is InputEventMouseButton mb)
        {
            if (mb.ButtonIndex == MouseButton.Left)
            {
                if (mb.Pressed)
                {
                    // 挂起选目标时当场消费点击 —— 这是唯一需要在按下瞬间响应的情形。
                    if (CurrentController?.IsWaitingForInput == true
                        && OnClicked?.Invoke(Entity) == true)
                    {
                        AcceptEvent();
                        return;
                    }

                    // 其余情况**按下不弹窗**：玩家可能只是按住随从准备拖拽攻击，
                    // 改为只记起点，等松手时按位移量决定是「轻点查看」还是「拖拽攻击」。
                    _pointerDown = true;
                    _dragging = false;
                    _pressGlobalPos = mb.GlobalPosition;
                    AcceptEvent();
                }
                else if (_pointerDown)
                {
                    _pointerDown = false;
                    if (_dragging)
                    {
                        _dragging = false;
                        OnDragAttackReleased?.Invoke(Entity, mb.GlobalPosition);
                    }
                    else
                    {
                        // 位移没超过阈值 = 轻点查看，此时才打开左上角详情弹窗。
                        OnClicked?.Invoke(Entity);
                    }
                    AcceptEvent();
                }
            }
            else if (mb.ButtonIndex == MouseButton.Right && mb.Pressed)
            {
                OnRightClicked?.Invoke(Entity);
                AcceptEvent();
            }
        }
        else if (@event is InputEventMouseMotion mm)
        {
            if (_dragging)
            {
                OnDragAttackMoved?.Invoke(Entity, mm.GlobalPosition);
            }
            else if (_pointerDown && _canAttack
                     && mm.GlobalPosition.DistanceTo(_pressGlobalPos) >= DragThreshold)
            {
                // 位移超过阈值才升级成拖拽攻击 —— 这一步之后松手不会再弹详情窗。
                _dragging = true;
                OnDragAttackStarted?.Invoke(Entity, mm.GlobalPosition);
            }
        }
    }
}
```

### `src/Ui/Battle/DamageFloat.cs`

```csharp
using System;
using Godot;

namespace ShadowverseFan.Ui.Battle;

/// 伤害/治疗飘字：在目标中心点上方弹出、放大回弹、上飘并淡出。
/// 层级必须高于 BattleVfxDirector（ZIndex 88），否则会被特效层的
/// 扩散圆环盖住；描边必须双层（外黑内亮），否则在深色立绘与浅色沙地
public partial class DamageFloat : Control
{
    private float _age;
    private float _life;
    private Vector2 _from;
    private Vector2 _rise;
    private string _text;
    private bool _heal;

    public void Setup(int amount, Vector2 centerPos, bool heal = false)
    {
        _heal = heal;
        _text = (heal ? "+" : "-") + Math.Abs(amount);
        Size = new Vector2(120, 52);

        // 以传入的实体中心点为基准居中偏上定位
        _from = centerPos - new Vector2(Size.X * 0.5f, 36f);
        _rise = new Vector2(0f, -56f);
        _life = 0.90f;
        _age = 0f;
        Position = _from;
        MouseFilter = MouseFilterEnum.Ignore;
        ZIndex = 88;
        QueueRedraw();
    }

    public override void _Process(double delta)
    {
        _age += (float)delta;
        if (_age >= _life) { QueueFree(); return; }

        float t = _age / _life;
        float e = Ease.OutCubic(t);
        Position = _from + _rise * e;
        QueueRedraw();
    }

    public override void _Draw()
    {
        float t = Mathf.Clamp(_age / _life, 0f, 1f);
        float pop = t < 0.18f ? Ease.OutBack(t / 0.18f) : 1f;
        float scale = 0.75f + 0.35f * pop;
        float alpha = t < 0.65f ? 1f : 1f - (t - 0.65f) / 0.35f;

        var font = ThemeDB.FallbackFont;
        int fontSize = Mathf.RoundToInt(32 * scale);
        var size = font.GetStringSize(_text, HorizontalAlignment.Left, -1, fontSize);

        var drawPos = new Vector2((Size.X - size.X) * 0.5f, 36f);

        Color main = _heal ? new Color("4ADE80") : new Color("EF4444");
        Color rim = _heal ? new Color("DCFCE7") : new Color("FEF08A");
        Color dark = new Color(0.04f, 0.02f, 0.02f, 0.92f * alpha);

        // 外圈黑底描边 + 内圈高光描边，确保在任何卡面和沙地上都醒目
        Vector2[] outerOffsets =
        {
            new(3, 0), new(-3, 0), new(0, 3), new(0, -3),
            new(2, 2), new(-2, 2), new(2, -2), new(-2, -2),
        };
        foreach (var off in outerOffsets)
            DrawString(font, drawPos + off, _text, HorizontalAlignment.Left, -1, fontSize, dark);

        foreach (var off in new[] { new Vector2(1, 0), new Vector2(-1, 0), new Vector2(0, 1), new Vector2(0, -1) })
            DrawString(font, drawPos + off, _text, HorizontalAlignment.Left, -1, fontSize, rim with { A = alpha * 0.85f });

        DrawString(font, drawPos, _text, HorizontalAlignment.Left, -1, fontSize, main with { A = alpha });
    }
}
```

### `src/Ui/Battle/Ease.cs`

```csharp
using System;
using Godot;

namespace ShadowverseFan.Ui.Battle;

/// 缓动曲线集合。
public static class Ease
{
    public static float Linear(float t) => t;

    public static float OutCubic(float t)
    {
        float u = 1f - t;
        return 1f - u * u * u;
    }

    public static float InCubic(float t) => t * t * t;

    public static float InOutCubic(float t)
        => t < 0.5f ? 4f * t * t * t : 1f - Mathf.Pow(-2f * t + 2f, 3f) * 0.5f;

    /// 末尾过冲的弹性曲线：入场「弹」起来的观感来源。
    public static float OutBack(float t)
    {
        const float c1 = 1.70158f;
        const float c3 = c1 + 1f;
        float u = t - 1f;
        return 1f + c3 * u * u * u + c1 * u * u;
    }

    public static float OutQuint(float t)
    {
        float u = 1f - t;
        return 1f - u * u * u * u * u;
    }

    public static float InQuad(float t) => t * t;
    public static float OutQuad(float t) => 1f - (1f - t) * (1f - t);
}
```

### `src/Ui/Battle/KeywordSvgAtlas.cs`

```csharp
using System.Collections.Generic;
using Godot;

namespace ShadowverseFan.Ui.Battle;

/// 关键词与光环的 SVG 矢量贴图生成与缓存池（Godot 4 内置 ThorVG）。
public static class KeywordSvgAtlas
{
    private static readonly Dictionary<string, Texture2D> _cache = new();

    /// 取一张贴图；未登记的 key 返回 null（调用方回落到纯色绘制）。
    public static Texture2D Get(string key, float scale = 2.0f)
    {
        if (string.IsNullOrEmpty(key)) return null;
        string ck = key + "@" + scale.ToString("F1");
        if (_cache.TryGetValue(ck, out var hit)) return hit;

        string svg = BuildSvgXml(key);
        if (string.IsNullOrEmpty(svg)) return null;

        var img = new Image();
        if (img.LoadSvgFromString(svg, scale) != Error.Ok) return null;
        var tex = ImageTexture.CreateFromImage(img);
        _cache[ck] = tex;
        return tex;
    }

    public static void ClearCache() => _cache.Clear();

    private const string FrameWard = $"""
        <svg width="104" height="132" viewBox="0 0 104 132" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="wg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#FEF08A"/>
              <stop offset="35%" stop-color="#F59E0B"/>
              <stop offset="70%" stop-color="#B45309"/>
              <stop offset="100%" stop-color="#FDE047"/>
            </linearGradient>
          </defs>
          <path d="M52 1 L84 10 L102 36 L102 96 L84 126 L52 131 L20 126 L2 96 L2 36 L20 10 Z"
                fill="none" stroke="url(#wg)" stroke-width="5.5" stroke-linejoin="bevel"/>
          <path d="M52 5 L80 13 L96 38 L96 94 L80 121 L52 126 L24 121 L8 94 L8 38 L24 13 Z"
                fill="none" stroke="#FFFBEB" stroke-width="1.3" stroke-opacity="0.85"/>
          <polygon points="52,0 61,8 52,18 43,8" fill="url(#wg)" stroke="#78350F" stroke-width="1"/>
        </svg>
        """;
    private const string FrameBarrier = $"""
        <svg width="104" height="132" viewBox="0 0 104 132" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <radialGradient id="bg" cx="50%" cy="50%" r="55%">
              <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.06"/>
              <stop offset="72%" stop-color="#0284C7" stop-opacity="0.22"/>
              <stop offset="100%" stop-color="#E0F2FE" stop-opacity="0.72"/>
            </radialGradient>
          </defs>
          <path d="M52 4 L96 28 L96 104 L52 128 L8 104 L8 28 Z" fill="url(#bg)"
                stroke="#7DD3FC" stroke-width="2.5"/>
          <path d="M52 4 L52 36 M96 28 L68 46 M8 28 L36 46 M36 46 L68 46 L82 76 L68 104 L36 104 L22 76 Z"
                fill="none" stroke="#E0F2FE" stroke-width="1.1" stroke-opacity="0.45"/>
        </svg>
        """;
    private const string FrameImmune = $"""
        <svg width="104" height="132" viewBox="0 0 104 132" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="ig" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#A78BFA"/>
              <stop offset="50%" stop-color="#FDE047"/>
              <stop offset="100%" stop-color="#38BDF8"/>
            </linearGradient>
          </defs>
          <path d="M52 2 L98 26 L98 106 L52 130 L6 106 L6 26 Z" fill="none"
                stroke="url(#ig)" stroke-width="3" stroke-linejoin="round"/>
          <path d="M52 10 L90 31 L90 101 L52 122 L14 101 L14 31 Z" fill="none"
                stroke="#F5F3FF" stroke-width="1" stroke-opacity="0.55"/>
        </svg>
        """;
    private const string FrameAmbush = $"""
        <svg width="104" height="132" viewBox="0 0 104 132" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="ag" x1="0" y1="1" x2="0" y2="0">
              <stop offset="0%" stop-color="#4C1D95" stop-opacity="0.85"/>
              <stop offset="100%" stop-color="#1E1B4B" stop-opacity="0"/>
            </linearGradient>
          </defs>
          <rect x="4" y="60" width="96" height="68" fill="url(#ag)"/>
          <path d="M40 12 A16 16 0 1 0 64 12 A12 12 0 1 1 40 12 Z" fill="#C4B5FD" opacity="0.9"/>
        </svg>
        """;
    private const string FrameAura = $"""
        <svg width="104" height="132" viewBox="0 0 104 132" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="ug" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stop-color="#34D399" stop-opacity="0.9"/>
              <stop offset="100%" stop-color="#A7F3D0" stop-opacity="0.25"/>
            </linearGradient>
          </defs>
          <path d="M52 66 C24 44 8 52 2 74 C16 70 28 72 40 80 Z" fill="url(#ug)"/>
          <path d="M52 66 C80 44 96 52 102 74 C88 70 76 72 64 80 Z" fill="url(#ug)"/>
        </svg>
        """;
    private const string BadgeBane = $"""
        <svg width="28" height="28" viewBox="0 0 28 28" xmlns="http://www.w3.org/2000/svg">
          <defs><linearGradient id="gn" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#6EE7B7"/><stop offset="100%" stop-color="#065F46"/>
          </linearGradient></defs>
          <circle cx="14" cy="14" r="12" fill="#052E16" stroke="url(#gn)" stroke-width="2"/>
          <path d="M8 8 L20 20 M20 8 L8 20" stroke="#6EE7B7" stroke-width="2.4"/>
        </svg>
        """;
    private const string BadgeDrain = $"""
        <svg width="28" height="28" viewBox="0 0 28 28" xmlns="http://www.w3.org/2000/svg">
          <defs><radialGradient id="bd" cx="50%" cy="40%" r="60%">
            <stop offset="0%" stop-color="#F87171"/><stop offset="100%" stop-color="#7F1D1D"/>
          </radialGradient></defs>
          <circle cx="14" cy="14" r="12" fill="#1C0A0A" stroke="#B91C1C" stroke-width="1.6"/>
          <path d="M14 5 C19 12 20 16 14 22 C8 16 9 12 14 5 Z" fill="url(#bd)"/>
        </svg>
        """;
    private const string BadgeFreeEvolve = $"""
        <svg width="28" height="28" viewBox="0 0 28 28" xmlns="http://www.w3.org/2000/svg">
          <defs><linearGradient id="fe" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#FDE047"/><stop offset="100%" stop-color="#F59E0B"/>
          </linearGradient></defs>
          <path d="M14 2 L17 11 L26 14 L17 17 L14 26 L11 17 L2 14 L11 11 Z" fill="url(#fe)"/>
        </svg>
        """;
    private const string BadgeShield = $"""
        <svg width="28" height="28" viewBox="0 0 28 28" xmlns="http://www.w3.org/2000/svg">
          <defs><linearGradient id="sh" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#FEF3C7"/><stop offset="100%" stop-color="#B45309"/>
          </linearGradient></defs>
          <path d="M14 3 L24 8 L24 15 C24 21 19 24 14 26 C9 24 4 21 4 15 L4 8 Z"
                fill="url(#sh)" stroke="#78350F" stroke-width="1.4"/>
        </svg>
        """;
    private const string RingImmune = $"""
        <svg width="132" height="132" viewBox="0 0 132 132" xmlns="http://www.w3.org/2000/svg">
          <defs><linearGradient id="ri" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#FDE047" stop-opacity="0.9"/>
            <stop offset="100%" stop-color="#A78BFA" stop-opacity="0.35"/>
          </linearGradient></defs>
          <circle cx="66" cy="66" r="58" fill="none" stroke="url(#ri)" stroke-width="3"
                  stroke-dasharray="10 6"/>
          <circle cx="66" cy="66" r="48" fill="none" stroke="#FEF08A" stroke-width="1"
                  stroke-opacity="0.4"/>
        </svg>
        """;

    private const string FrameIntimidate = $"""
        <svg width="104" height="132" viewBox="0 0 104 132"
             xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="itg" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#7F1D1D"/>
              <stop offset="55%" stop-color="#3B0764"/>
              <stop offset="100%" stop-color="#1E1B4B"/>
            </linearGradient>
          </defs>
          <path d="M52 2 L94 20 L100 70 L52 130 L4 70 L10 20 Z"
                fill="none" stroke="url(#itg)" stroke-width="4"/>
          <path d="M14 30 L22 44 L14 58 M90 30 L82 44 L90 58 M30 118 L38 106 L46 118"
                fill="none" stroke="#DC2626" stroke-width="2.2"/>
        </svg>
        """;

    private const string BadgeMultiAttack = $"""
        <svg width="28" height="28" viewBox="0 0 28 28"
             xmlns="http://www.w3.org/2000/svg">
          <defs><linearGradient id="ma" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#FDE047"/>
            <stop offset="100%" stop-color="#B45309"/>
          </linearGradient></defs>
          <circle cx="14" cy="14" r="12" fill="#1C1207" stroke="url(#ma)" stroke-width="1.8"/>
          <path d="M8 19 L17 6 M12 20 L21 7" stroke="#FDE047"
                stroke-width="2" stroke-linecap="round"/>
        </svg>
        """;


    private static string BuildSvgXml(string key) => key switch
    {
        "frame_ward" => FrameWard,
        "frame_barrier" => FrameBarrier,
        "frame_immune" => FrameImmune,
        "frame_ambush" => FrameAmbush,
        "frame_intimidate" => FrameIntimidate,
        "frame_aura" => FrameAura,
        "badge_bane" => BadgeBane,
        "badge_drain" => BadgeDrain,
        "badge_free_evolve" => BadgeFreeEvolve,
        "badge_multi_attack" => BadgeMultiAttack,
        "badge_shield" => BadgeShield,
        "ring_immune" => RingImmune,
        _ => null,
    };
}
```

### `src/Ui/Battle/LeaderMedallionWidget.cs`

```csharp
using System;
using Godot;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 主战者勋章：半圆拱形立绘框 + 镶嵌式 EP/SEP 双进化球 + 右侧红盾生命。
public partial class LeaderMedallionWidget : Control
{
    /// 主战者实例，**实时**从控制器读取。
    public RuntimeEntity Leader => _ctrl?.Leader(_playerId);
    public bool IsEnemy { get; private set; }

    public event Action OnLeaderClicked;
    public event Action<bool> OnEvolveOrbClicked;   // true = 超进化

    private BattleSessionController _ctrl;
    private int _playerId;

    private bool _isCandidate;

    private bool _isAttackLegal;
    private bool _isAttackHovered;
    private string _attackDenyReason;

    /// 拖拽攻击时的目标态。主战者与随从走同一套反馈：
    public void SetAttackTargetState(bool isLegal, bool isHovered, string denyReason = null)
    {
        if (_isAttackLegal == isLegal && _isAttackHovered == isHovered
            && _attackDenyReason == denyReason) return;
        _isAttackLegal = isLegal;
        _isAttackHovered = isHovered;
        _attackDenyReason = denyReason;
        QueueRedraw();
    }
    private bool _dimmed;
    private float _pulseTime;

    /// 挂起选择时的候选态（金色呼吸圈）/ 压暗态。
    public void SetChoiceState(bool isCandidate, bool dimmed)
    {
        _isCandidate = isCandidate;
        _dimmed = dimmed;
        QueueRedraw();
    }

    public override void _Process(double delta)
    {
        // 攻击瞄准态同样需要呼吸动画：
        // 也要有准星/红叉的脉动反馈，不能只在候选态才动。
        if (!_isCandidate && !_isAttackLegal && !_isAttackHovered) return;
        _pulseTime += (float)delta;
        QueueRedraw();
    }

    // 紧贴拱框左右肩部（拱框 l=34, w=172 -> 左肩 36 / 右肩 202），
    // 早先写 -34 会让进化球脱离拱框飞到沙地上。
    private static readonly Vector2 EpOrbOffset = new(2f, 0f);
    private static readonly Vector2 SepOrbOffset = new(168f, 0f);
    private const float OrbRadius = 20f;

    public void Setup(BattleSessionController ctrl, int playerId, bool isEnemy)
    {
        _ctrl = ctrl;
        _playerId = playerId;
        IsEnemy = isEnemy;
        // 不再缓存 Leader 引用（见 Leader 属性注释）。

        CustomMinimumSize = new Vector2(240, 150);
        Size = new Vector2(240, 150);
        MouseFilter = MouseFilterEnum.Stop;
        MouseDefaultCursorShape = CursorShape.PointingHand;
        QueueRedraw();
    }

    // 拱框几何（唯一真相：下面所有球与盾都从这几个常量推出来，
    // 距中线差了 118 与 48，肉眼一看就是歪的）。
    private const float FrameL = 34f;
    private const float FrameW = 172f;
    // 拱框在控件内的上边距。
    // 否则贴边后框会被窗口边缘切掉。
    private const float FrameT = 4f;
    private const float FrameH = 108f;
    private const float FrameR = FrameL + FrameW;           // 206
    private const float FrameCx = FrameL + FrameW * 0.5f;   // 120 —— 拱框中线

    /// 拱顶在控件内的 y（翻转前）。
    public int VisualLifeOffset
    {
        get => _visualLifeOffset;
        set
        {
            if (_visualLifeOffset == value) return;
            _visualLifeOffset = value;
            // 与 BoardUnitWidget 同理：控件不是每帧重绘的，
            // 受击销账把值归零时盾牌数字会一直停在旧值上。
            QueueRedraw();
        }
    }

    private int _visualLifeOffset;

    public const float DomeTopY = FrameT;

    /// 平直边在控件内的 y（翻转前）。
    public const float FlatEdgeY = FrameT + FrameH;

    /// 拱顶朝上画（我方），或垂直翻转画（敌方）。
    private float FlipY(float y) => IsEnemy ? (FrameT + FrameH - (y - FrameT)) : y;

    public override void _Draw()
    {
        // Leader 是实时属性（每次访问都会查控制器）。
        // 所以开头取一次存进局部变量，本帧统一用它。
        var leader = Leader;
        if (leader?.Def == null) return;
        var font = ThemeDB.FallbackFont;

        var clanCol = SvWbTheme.ClanColor(leader.Def.Clan.IsValid ? leader.Def.Clan.Name : null);

        float l = FrameL, w = FrameW, t = FrameT, h = FrameH;

        // 半圆拱形框：敌方把拱顶翻到下方
        Vector2[] arch =
        {
            new(l, FlipY(t + h)),
            new(l, FlipY(t + 42f)),
            new(l + w * 0.16f, FlipY(t + 12f)),
            new(l + w * 0.5f, FlipY(t)),
            new(l + w * 0.84f, FlipY(t + 12f)),
            new(l + w, FlipY(t + 42f)),
            new(l + w, FlipY(t + h)),
        };
        DrawColoredPolygon(arch, new Color("D6C7B2"));

        // 内层轮廓：把外轮廓的每个顶点向形状中心收缩。
        // 不能拿「翻转后的基点」去做仿射 —— arch 已经是翻转坐标，
        // 再减一次翻转基点会把比例算反，敌方框会缩成一条缝。
        Vector2 shapeCenter = new(FrameCx, FlipY(t + h * 0.5f));
        Vector2[] inner = new Vector2[arch.Length];
        for (int i = 0; i < arch.Length; i++)
            inner[i] = shapeCenter + (arch[i] - shapeCenter) * 0.92f;
        DrawColoredPolygon(inner, clanCol.Darkened(0.72f).Lerp(new Color("141020"), 0.5f));

        // 立绘窗内的职业纹章
        Vector2 c = new(l + w * 0.5f, FlipY(t + h * 0.55f));
        DrawCircle(c, 30f, clanCol.Lightened(0.10f) with { A = 0.35f });
        DrawArc(c, 30f, 0, Mathf.Tau, 32, new Color(0.9f, 0.94f, 1f, 0.25f), 1.5f);
        string initial = SvWbTheme.ClanDisplayZh(leader.Def.Clan.IsValid ? leader.Def.Clan.Name : null);
        if (initial.Length > 1) initial = initial.Substring(0, 1);
        var isz = font.GetStringSize(initial, HorizontalAlignment.Left, -1, 30);
        // 职业汉字纹章整句渐变（190 号文档 问题 3 ③）。
        SvWbTheme.DrawGradientString(this, font,
            new Vector2(c.X - isz.X * 0.5f, c.Y + 10f), initial,
            30, SvWbTheme.GradGold.Light, SvWbTheme.GradGold.Main);

        // 生命红盾（右侧，垂直位置同样跟随翻转）
        Vector2 shield = new(FrameR - 4f, FlipY(t + 46f));
        Vector2[] sp =
        {
            new(shield.X, shield.Y - 26f), new(shield.X + 22f, shield.Y - 18f),
            new(shield.X + 21f, shield.Y + 6f), new(shield.X + 12f, shield.Y + 22f),
            new(shield.X, shield.Y + 30f), new(shield.X - 12f, shield.Y + 22f),
            new(shield.X - 21f, shield.Y + 6f), new(shield.X - 22f, shield.Y - 18f),
        };
        DrawColoredPolygon(sp, new Color("D97706"));
        var spi = new Vector2[sp.Length];
        for (int i = 0; i < sp.Length; i++) spi[i] = shield + (sp[i] - shield) * 0.82f;
        DrawColoredPolygon(spi, new Color("991B1B"));

        int shownLife = Math.Max(0, leader.Life + VisualLifeOffset);
        string life = shownLife.ToString();
        var lsz = font.GetStringSize(life, HorizontalAlignment.Left, -1, 22);
        DrawString(font, new Vector2(shield.X - lsz.X * 0.5f, shield.Y + 8f), life,
                   HorizontalAlignment.Left, -1, 22, Colors.White);

        // 不再印「XX主战者」—— 职业已经由立绘窗里的汉字纹章表达了，
        // 框下再写一遍是冗余，而且会顶到窗口边界。

        if (_ctrl == null) return;

        // EP / SEP 进化球：必须关于拱框中线 FrameCx **严格对称**。
        // 肉眼看起来就是「EP 悬空吊在左边、SEP 贴着框」。
        int ep = _ctrl.ReadCounter(_playerId, "ep");
        int sep = _ctrl.ReadCounter(_playerId, "sep");

        // 球心落在拱框两肩上，且左右等距；
        // 纵向贴着横梁内侧（我方在上沿、敌方在下沿）。
        float orbY = FlipY(t + 8f);
        float orbDx = FrameW * 0.5f - 14f;   // 距中线的水平偏移，左右同值
        DrawEvolutionOrb(new Vector2(FrameCx - orbDx, orbY), ep,
                         new Color("F59E0B"), "EP", font);
        DrawEvolutionOrb(new Vector2(FrameCx + orbDx, orbY), sep,
                         new Color("A855F7"), "SEP", font);

        // 候选态：主战者也能被点选时，套一圈金色呼吸光环。
        // 没有它，玩家会以为「只有随从能选」，对着主战者犹豫。
        if (_isCandidate)
        {
            float pulse = 0.55f + 0.45f * Mathf.Sin(_pulseTime * 4f);
            var gold = new Color(0.98f, 0.85f, 0.28f, pulse);
            DrawRect(new Rect2(FrameL - 8f, FrameT - 8f, FrameW + 16f, FrameH + 16f),
                     gold, false, 3f);
            DrawRect(new Rect2(FrameL - 13f, FrameT - 13f, FrameW + 26f, FrameH + 26f),
                     new Color(0.98f, 0.85f, 0.28f, pulse * 0.32f), false, 1.5f);
        }

        // 攻击瞄准态：与随从一致 —— 合法绯红呼吸框 + 双环准星，非法红叉 + 原因。
        if (_isAttackLegal)
        {
            float ap = 0.55f + 0.45f * Mathf.Sin(_pulseTime * 5f);
            var crimson = new Color(0.98f, 0.30f, 0.35f, ap);
            DrawRect(new Rect2(FrameL - 8f, FrameT - 8f, FrameW + 16f, FrameH + 16f),
                     crimson, false, 3f);
            if (_isAttackHovered)
            {
                var ctr = new Vector2(FrameCx, FrameT + FrameH * 0.5f);
                DrawArc(ctr, 34f, 0, Mathf.Tau, 32, crimson, 2.5f);
                DrawArc(ctr, 26f, 0, Mathf.Tau, 32, new Color(1f, 0.85f, 0.35f, ap), 1.5f);
                DrawLine(ctr + new Vector2(-40, 0), ctr + new Vector2(-22, 0), crimson, 2f);
                DrawLine(ctr + new Vector2(22, 0), ctr + new Vector2(40, 0), crimson, 2f);
                DrawLine(ctr + new Vector2(0, -40), ctr + new Vector2(0, -22), crimson, 2f);
                DrawLine(ctr + new Vector2(0, 22), ctr + new Vector2(0, 40), crimson, 2f);
            }
        }
        else if (_isAttackHovered)
        {
            var deny = new Color(0.92f, 0.25f, 0.25f, 0.95f);
            DrawLine(new Vector2(FrameL - 6f, FrameT - 6f),
                     new Vector2(FrameL + FrameW + 6f, FrameT + FrameH + 6f), deny, 3.5f);
            DrawLine(new Vector2(FrameL + FrameW + 6f, FrameT - 6f),
                     new Vector2(FrameL - 6f, FrameT + FrameH + 6f), deny, 3.5f);
            if (!string.IsNullOrEmpty(_attackDenyReason))
            {
                var fs = ThemeDB.FallbackFont;
                var sz = fs.GetStringSize(_attackDenyReason, HorizontalAlignment.Left, -1, 11);
                var bp = new Vector2(FrameCx - sz.X * 0.5f - 4f, FrameT - 24f);
                DrawRect(new Rect2(bp, new Vector2(sz.X + 8f, 18f)), new Color(0.10f, 0.02f, 0.02f, 0.92f));
                DrawString(fs, bp + new Vector2(4f, 13f), _attackDenyReason,
                           HorizontalAlignment.Left, -1, 11, new Color(1f, 0.75f, 0.75f));
            }
        }

        if (_dimmed)
            DrawRect(new Rect2(0, 0, Size.X, Size.Y), new Color(0.02f, 0.03f, 0.06f, 0.62f));
        DrawAuraShieldBadge();
    }

    private void DrawEvolutionOrb(Vector2 c, int count, Color tint, string label, Font font)
    {
        bool usable = count > 0;
        DrawCircle(c + new Vector2(1.5f, 2f), OrbRadius + 2f, new Color(0, 0, 0, 0.55f));
        DrawCircle(c, OrbRadius + 2f, new Color("92400E"));
        DrawCircle(c, OrbRadius, usable ? tint.Darkened(0.35f) : new Color("1E293B"));
        DrawArc(c, OrbRadius, 0, Mathf.Tau, 28,
                usable ? new Color("FEF08A") : new Color("475569"), 2f);

        // 球内菱形豆：数量即剩余进化点
        int shown = Math.Min(count, 3);
        for (int i = 0; i < shown; i++)
        {
            Vector2 d = c + new Vector2((i - (shown - 1) * 0.5f) * 9f, 0f);
            Vector2[] bean =
            {
                new(d.X, d.Y - 4f), new(d.X + 3f, d.Y),
                new(d.X, d.Y + 4f), new(d.X - 3f, d.Y),
            };
            DrawColoredPolygon(bean, new Color("FEF3C7"));
        }

        var sz = font.GetStringSize(label, HorizontalAlignment.Left, -1, 9);
        // EP / SEP 标签：可用时走金色渐变，不可用时走灰阶渐变。
        var orbPair = usable ? SvWbTheme.GradGold
                             : (new Color("CBD5E1"), new Color("64748B"));
        SvWbTheme.DrawGradientString(this, font,
            new Vector2(c.X - sz.X * 0.5f, c.Y + OrbRadius + 12f), label,
            9, orbPair.Item1, orbPair.Item2);
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is not InputEventMouseButton mb || !mb.Pressed) return;
        if (mb.ButtonIndex != MouseButton.Left) return;

        // 与绘制用同一套推导，避免「看到的球」和「点得到的球」错位。
        float orbY = FlipY(FrameT + 8f);
        float orbDx = FrameW * 0.5f - 14f;
        var epC = new Vector2(FrameCx - orbDx, orbY);
        var sepC = new Vector2(FrameCx + orbDx, orbY);

        if (mb.Position.DistanceTo(sepC) <= OrbRadius + 3f) { OnEvolveOrbClicked?.Invoke(true); AcceptEvent(); }
        else if (mb.Position.DistanceTo(epC) <= OrbRadius + 3f) { OnEvolveOrbClicked?.Invoke(false); AcceptEvent(); }
        else { OnLeaderClicked?.Invoke(); AcceptEvent(); }
    }

    /// 主战者挂着减伤/上限光环时，在红盾上方挂一枚护盾徽章。
    private void DrawAuraShieldBadge()
    {
        var st = BoardUnitWidget.CurrentController?.State;
        var e = Leader;
        if (st == null || e == null) return;

        ShadowverseFan.KernelV3.Ast.DamageModifierNode first = null;
        int amt = 0;
        var eval = new ShadowverseFan.KernelV3.Vm.VmEval(st);
        foreach (var pair in st.QueryDamageModifiers(e))
        {
            first = pair.Node;
            try { amt = eval.EvalNum(pair.Node.Amount, pair.Scope); } catch { amt = 0; }
            break;
        }
        if (first == null) return;

        var tex = KeywordSvgAtlas.Get("badge_shield");
        if (tex == null) return;
        var pos = new Vector2(Size.X + 2f, 4f);
        DrawTextureRect(tex, new Rect2(pos, new Vector2(22, 22)), false);

        // 数值必须显示：只挂图标看不出是 -1 还是 -5，也分不清减伤与上限。
        string tip = first.Kind == ShadowverseFan.KernelV3.Ast.DamageAuraKind.TakenCap
            ? "<=" + amt
            : (first.IsReduction ? "-" : "+") + amt;
        DrawString(ThemeDB.FallbackFont, pos + new Vector2(-12, 30), tip,
                   HorizontalAlignment.Center, 34, 10,
                   new Color(1f, 0.92f, 0.55f));
    }
}
```

### `src/Ui/Battle/MatchResultOverlay.cs`

```csharp
using System;
using Godot;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 终局胜负结算浮层：VICTORY（璀璨金）/ DEFEAT（深绯红）。
public partial class MatchResultOverlay : Control
{
    public event Action OnRematch;
    public event Action OnBackToDecks;

    public void Setup(bool isVictory, int turnCount, bool isNetworkMatch = false)
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;
        ZIndex = 85;

        var dim = new ColorRect
        {
            Color = isVictory ? new Color(0.04f, 0.06f, 0.10f, 0.82f)
                              : new Color(0.10f, 0.02f, 0.03f, 0.85f),
        };
        dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(dim);

        Color accent = isVictory ? new Color("FDE047") : new Color("DC2626");

        var panel = new PanelContainer();
        AddChild(panel);
        panel.SetAnchorsPreset(LayoutPreset.TopLeft);
        SvWbTheme.KeepCentered(this, panel, new Vector2(560, 320));
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            isVictory ? new Color(0.10f, 0.09f, 0.04f, 0.96f)
                      : new Color(0.12f, 0.04f, 0.05f, 0.96f),
            accent, 14, 3, 20));

        var v = new VBoxContainer();
        v.AddThemeConstantOverride("separation", 14);
        v.Alignment = BoxContainer.AlignmentMode.Center;
        panel.AddChild(v);

        var main = new Label
        {
            Text = isVictory ? "VICTORY" : "DEFEAT",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        main.AddThemeFontSizeOverride("font_size", 52);
        main.AddThemeColorOverride("font_color", accent);
        v.AddChild(main);

        var sub = new Label
        {
            Text = isVictory ? "胜  利" : "败  北",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        sub.AddThemeFontSizeOverride("font_size", 22);
        sub.AddThemeColorOverride("font_color", Colors.White);
        v.AddChild(sub);

        var turns = new Label
        {
            Text = "共 " + turnCount + " 回合",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        turns.AddThemeFontSizeOverride("font_size", 13);
        turns.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        v.AddChild(turns);

        var row = new HBoxContainer { Alignment = BoxContainer.AlignmentMode.Center };
        row.AddThemeConstantOverride("separation", 16);
        v.AddChild(row);

        if (!isNetworkMatch)
        {
            var rematch = new Button { Text = "⚔ 再战一局", CustomMinimumSize = new Vector2(200, 48) };
            SvWbTheme.StyleButton(rematch, isPrimary: true, customAccent: accent);
            rematch.Pressed += () => OnRematch?.Invoke();
            row.AddChild(rematch);
        }

        var back = new Button
        {
            Text = isNetworkMatch ? "← 返回主菜单" : "← 返回牌组一览",
            CustomMinimumSize = new Vector2(200, 48)
        };
        SvWbTheme.StyleButton(back, isPrimary: isNetworkMatch, customAccent: isNetworkMatch ? accent : null);
        back.Pressed += () => OnBackToDecks?.Invoke();
        row.AddChild(back);
    }
}
```

### `src/Ui/Battle/MulliganOverlay.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui.Battle;

/// 开局起手换牌（Mulligan）全屏浮层。
public partial class MulliganOverlay : Control
{
    public event Action OnMulliganConfirmed;

    private BattleSessionController _ctrl;
    private readonly HashSet<int> _selectedIds = new();
    private Control _cardsHost;
    private Button _confirmBtn;
    private CardHoverTooltip _tooltip;

    public void Setup(BattleSessionController ctrl)
    {
        _ctrl = ctrl;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;
        ZIndex = 75;

        var dim = new ColorRect { Color = new Color(0.03f, 0.05f, 0.10f, 0.78f) };
        dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(dim);

        // 横幅水平居中、贴上方；用 KeepCentered 带负偏移实现「不居中但跟随窗口」。
        var banner = new PanelContainer { Size = new Vector2(600, 74) };
        SvWbTheme.KeepCentered(this, banner, new Vector2(600, 74),
            new Vector2(0f, -292f));
        banner.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            new Color(0.07f, 0.10f, 0.18f, 0.95f), new Color("D4AF37"), 12, 2, 12));
        AddChild(banner);

        var bv = new VBoxContainer { Alignment = BoxContainer.AlignmentMode.Center };
        banner.AddChild(bv);

        string orderTag = _ctrl.IsSecondPlayer(_ctrl.MyPlayerId) ? "【后手】" : "【先手】";
        var title = new Label
        {
            Text = orderTag + "  决定起手牌 / MULLIGAN",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        title.AddThemeFontSizeOverride("font_size", 20);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        bv.AddChild(title);

        var sub = new Label
        {
            Text = "点击要换掉的手牌（先抽取等量新牌，再洗回牌组）",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        sub.AddThemeFontSizeOverride("font_size", 12);
        sub.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        bv.AddChild(sub);

        _cardsHost = new Control { MouseFilter = MouseFilterEnum.Pass };
        _cardsHost.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(_cardsHost);

        _confirmBtn = new Button
        {
            Text = "✔ 全部保留并开局",
            CustomMinimumSize = new Vector2(240, 52),
            Size = new Vector2(240, 52),
        };
        SvWbTheme.KeepCentered(this, _confirmBtn, new Vector2(240, 52),
            new Vector2(0f, 205f));
        SvWbTheme.StyleButton(_confirmBtn, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        _confirmBtn.AddThemeFontSizeOverride("font_size", 18);
        _confirmBtn.Pressed += Confirm;
        AddChild(_confirmBtn);

        _tooltip = new CardHoverTooltip { ZIndex = 95 };
        AddChild(_tooltip);

        // 窗口尺寸变化时重排起手牌：只算一次会在切换全屏后全部错位。
        Resized += RebuildCards;

        RebuildCards();
    }

    private void RebuildCards()
    {
        foreach (var c in _cardsHost.GetChildren()) c.QueueFree();

        var hand = _ctrl.Hand(_ctrl.MyPlayerId);
        int n = hand.Count;
        const float cardW = 168f, cardH = 222f, gap = 24f;
        float totalW = n * cardW + Math.Max(0, n - 1) * gap;
        // 跟随视口宽度居中：写死 1280 会让全屏下的起手牌偏在左边。
        var mvp = Size.X > 0 ? Size : GetViewportRect().Size;
        float startX = (mvp.X - totalW) * 0.5f;
        const float baseY = 230f;

        for (int i = 0; i < n; i++)
        {
            var ent = hand[i];
            bool marked = _selectedIds.Contains(ent.EntityId);

            var slot = new Control
            {
                Position = new Vector2(startX + i * (cardW + gap), marked ? baseY - 22f : baseY),
                Size = new Vector2(cardW, cardH + 36f),
                MouseFilter = MouseFilterEnum.Pass,
            };
            _cardsHost.AddChild(slot);

            var cardWdg = new CardVisualWidget();
            cardWdg.Setup(ent.Def, _ctrl.Store.CardPrinter, 0, 3, showCopyPips: false);
            cardWdg.SetCardSize(cardW, cardH);

            var bound = ent;
            cardWdg.OnLeftClick += _ => ToggleCard(bound.EntityId);
            cardWdg.OnHoverEntered += (cd, cc) => _tooltip.ShowForCard(cd, _ctrl.Store.CardPrinter, cc);
            cardWdg.OnHoverExited += _ => _tooltip.HideTooltip();
            slot.AddChild(cardWdg);

            var tag = new PanelContainer
            {
                Position = new Vector2(24f, cardH + 6f),
                Size = new Vector2(cardW - 48f, 26f),
                MouseFilter = MouseFilterEnum.Ignore,
            };
            tag.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
                marked ? new Color("B45309") : new Color(0.08f, 0.11f, 0.18f, 0.85f),
                marked ? new Color("FDE047") : SvWbTheme.BorderSubtle, 6, 1, 2));
            var lbl = new Label
            {
                Text = marked ? "↻ 换掉此牌" : "✔ 保留",
                HorizontalAlignment = HorizontalAlignment.Center,
            };
            lbl.AddThemeFontSizeOverride("font_size", 12);
            lbl.AddThemeColorOverride("font_color", marked ? Colors.White : SvWbTheme.TextMuted);
            tag.AddChild(lbl);
            slot.AddChild(tag);
        }

        _confirmBtn.Text = _selectedIds.Count == 0
            ? "✔ 全部保留并开局"
            : $"↻ 替换 {_selectedIds.Count} 张卡牌并开局";
    }

    private void ToggleCard(int entityId)
    {
        if (!_selectedIds.Remove(entityId)) _selectedIds.Add(entityId);
        RebuildCards();
    }

    private void Confirm()
    {
        var hand = _ctrl.Hand(_ctrl.MyPlayerId);
        var returning = hand.Where(e => _selectedIds.Contains(e.EntityId)).ToList();

        _ctrl.ConfirmPlayerMulligan(returning);
        OnMulliganConfirmed?.Invoke();
        QueueFree();
    }
}
```

### `src/Ui/Battle/ParticleBurst.cs`

```csharp
using System;
using Godot;

namespace ShadowverseFan.Ui.Battle;

/// 一簇会自己飘散并淡出的光点。
public partial class ParticleBurst : Control
{
    private struct P
    {
        public Vector2 Pos;
        public Vector2 Vel;
        public float Life;
        public float Age;
        public float Size;
        public Color Tint;
    }

    private P[] _pts = Array.Empty<P>();
    private float _total;

    /// 配置一簇光点。
    /// 正的向下坠，负的向上飘。
    public void Setup(Vector2 origin, int count, float spread, Color tint,
                      float life = 0.7f, float gravity = 60f, float size = 3.2f)
    {
        var rng = new Random(1337 + count * 31);
        _pts = new P[count];
        _total = life;

        for (int i = 0; i < count; i++)
        {
            float ang = (float)(rng.NextDouble() * Math.PI * 2.0);
            float spd = spread * (0.35f + (float)rng.NextDouble() * 0.65f);
            _pts[i] = new P
            {
                Pos = origin + new Vector2(
                    (float)(rng.NextDouble() - 0.5) * 46f,
                    (float)(rng.NextDouble() - 0.5) * 62f),
                Vel = new Vector2(Mathf.Cos(ang) * spd, Mathf.Sin(ang) * spd - gravity * 0.4f),
                Life = life * (0.55f + (float)rng.NextDouble() * 0.45f),
                Age = 0f,
                Size = size * (0.5f + (float)rng.NextDouble() * 0.9f),
                Tint = tint.Lerp(Colors.White, (float)rng.NextDouble() * 0.55f),
            };
        }

        MouseFilter = MouseFilterEnum.Ignore;
        ZIndex = 58;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
    }

    public override void _Process(double delta)
    {
        float dt = (float)delta;
        bool alive = false;

        for (int i = 0; i < _pts.Length; i++)
        {
            ref var p = ref _pts[i];
            if (p.Age >= p.Life) continue;
            p.Age += dt;
            p.Vel += new Vector2(0, 130f * dt);
            p.Vel *= 1f - 1.6f * dt;
            p.Pos += p.Vel * dt;
            alive = true;
        }

        if (!alive) { QueueFree(); return; }
        QueueRedraw();
    }

    public override void _Draw()
    {
        for (int i = 0; i < _pts.Length; i++)
        {
            var p = _pts[i];
            if (p.Age >= p.Life) continue;
            float t = p.Age / p.Life;
            float alpha = 1f - t;
            float r = p.Size * (1f - t * 0.55f);
            DrawCircle(p.Pos, r, p.Tint with { A = alpha * 0.95f });
            // 一点外发光，让光点在深色底上更亮
            DrawCircle(p.Pos, r * 2.1f, p.Tint with { A = alpha * 0.20f });
        }
    }
}
```

### `src/Ui/Battle/PendingChoiceOverlay.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui.Battle;

/// VM 挂起交互总控（SelectTarget / SelectMode / DiscoverCard 三合一）。
public partial class PendingChoiceOverlay : Control
{
    public event Action OnChoiceSubmitted;

    private BattleSessionController _ctrl;
    private int _boundChoiceId = -1;
    private readonly List<int> _selected = new();
    private bool _peekingField;

    private Control _modalContent;

    /// 该全局坐标是否落在挂起选择浮层的交互控件上
    public bool IsPointOnOverlayUi(Vector2 globalPos)
    {
        if (!Visible) return false;
        if (_modalContent != null && IsInstanceValid(_modalContent) && _modalContent.Visible
            && _modalContent.GetGlobalRect().HasPoint(globalPos))
            return true;
        if (_peekBtn != null && IsInstanceValid(_peekBtn) && _peekBtn.Visible
            && _peekBtn.GetGlobalRect().HasPoint(globalPos))
            return true;
        if (_bannerConfirmBtn != null && IsInstanceValid(_bannerConfirmBtn) && _bannerConfirmBtn.Visible
            && _bannerConfirmBtn.GetGlobalRect().HasPoint(globalPos))
            return true;
        return false;
    }
    private Button _peekBtn;
    private Label _bannerLabel;
    private Button _bannerConfirmBtn;

    public IReadOnlyList<int> SelectedItems => _selected;

    public void Setup(BattleSessionController ctrl)
    {
        _ctrl = ctrl;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;
        ZIndex = 70;
        Visible = false;
    }

    /// 战场棋子 / 主战者 / 手牌被点击时调用，尝试作为 SelectTarget 候选响应。
    public bool TryPickBoardOrHandEntity(int entityId)
    {
        // 客机模式下 Runner.PendingChoice 恒为 null，必须走 EffectivePendingChoice。
        var p = _ctrl?.EffectivePendingChoice;
        if (p == null || p.Kind != ChoiceKind.SelectTarget) return false;
        if (!p.Candidates.Contains(entityId)) return false;

        if (_selected.Contains(entityId))
        {
            _selected.Remove(entityId);
        }
        else
        {
            if (p.MaxSelect == 1)
            {
                Submit(p.ChoiceId, entityId);
                return true;
            }
            if (_selected.Count < p.MaxSelect) _selected.Add(entityId);
        }

        RefreshState();
        return true;
    }

    public void RefreshState()
    {
        // 客机不跑本地 VM，Runner 里永远没有挂起选择；
        // 必须读 EffectivePendingChoice（远端快照带来的那一份）。
        var p = _ctrl?.EffectivePendingChoice;
        if (p == null || !_ctrl.IsWaitingForInput || p.PlayerId != _ctrl.MyPlayerId)
        {
            _boundChoiceId = -1;
            _selected.Clear();
            Visible = false;
            return;
        }

        if (_boundChoiceId != p.ChoiceId)
        {
            _boundChoiceId = p.ChoiceId;
            _selected.Clear();
            _peekingField = false;
        }

        Visible = true;
        foreach (var c in GetChildren()) c.QueueFree();

        switch (p.Kind)
        {
            case ChoiceKind.SelectTarget: BuildSelectTargetUi(p); break;
            case ChoiceKind.SelectMode:   BuildSelectModeUi(p);   break;
            case ChoiceKind.DiscoverCard: BuildDiscoverUi(p);     break;
        }
    }

    // ---------------------------------------------------------------- SelectTarget
    private void BuildSelectTargetUi(PendingChoice p)
    {
        bool onFieldOrHand = p.Candidates.All(id =>
            _ctrl.Board(0).Any(e => e.EntityId == id) ||
            _ctrl.Board(1).Any(e => e.EntityId == id) ||
            _ctrl.Leader(0)?.EntityId == id ||
            _ctrl.Leader(1)?.EntityId == id ||
            _ctrl.Hand(0).Any(e => e.EntityId == id));

        if (onFieldOrHand)
        {
            MouseFilter = MouseFilterEnum.Ignore;

            var banner = new PanelContainer
            {
                Size = new Vector2(520, 48),
                MouseFilter = MouseFilterEnum.Stop,
            };
            SvWbTheme.KeepCentered(this, banner, new Vector2(520, 48),
                new Vector2(0f, -252f));
            banner.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
                new Color(0.06f, 0.10f, 0.18f, 0.94f), new Color("FDE047"), 10, 2, 10));
            AddChild(banner);

            var row = new HBoxContainer { Alignment = BoxContainer.AlignmentMode.Center };
            row.AddThemeConstantOverride("separation", 14);
            banner.AddChild(row);

            var srcEnt = _ctrl.GetPendingSourceEntity();
            string srcName = srcEnt?.Def != null
                ? "《" + DeckEditorViewModel.DisplayName(srcEnt.Def) + "》" : "";
            string needTxt = p.MinSelect == p.MaxSelect
                ? p.MaxSelect.ToString()
                : p.MinSelect + "~" + p.MaxSelect;

            _bannerLabel = new Label
            {
                Text = "🎯 " + srcName + " 请在场上或手牌点选目标 ("
                       + _selected.Count + " / " + needTxt + ")",
            };
            _bannerLabel.AddThemeFontSizeOverride("font_size", 15);
            _bannerLabel.AddThemeColorOverride("font_color", new Color("FEF08A"));
            row.AddChild(_bannerLabel);

            if (p.MaxSelect > 1)
            {
                _bannerConfirmBtn = new Button
                {
                    Text = "✔ 确认 (" + _selected.Count + ")",
                    Disabled = _selected.Count < p.MinSelect,
                };
                SvWbTheme.StyleButton(_bannerConfirmBtn, isPrimary: true,
                                      customAccent: SvWbTheme.StatusValid);
                var boundChoice = p.ChoiceId;
                _bannerConfirmBtn.Pressed += () => Submit(boundChoice, _selected.ToArray());
                row.AddChild(_bannerConfirmBtn);
            }
            return;
        }

        // 候选在牌库/墓场等不可直点区域 -> 弹卡片选择浮层
        BuildModalShell("🎯 请选择目标 (" + _selected.Count + " / " + p.MaxSelect + ")",
                        out var content);

        var hbox = new HBoxContainer { Alignment = BoxContainer.AlignmentMode.Center };
        hbox.AddThemeConstantOverride("separation", 14);
        content.AddChild(hbox);

        foreach (int eid in p.Candidates)
        {
            var ent = FindEntityAnyZone(eid);
            if (ent?.Def == null) continue;
            bool picked = _selected.Contains(eid);

            var w = new CardVisualWidget();
            w.Setup(ent.Def, _ctrl.Store.CardPrinter, picked ? 1 : 0, 1, showCopyPips: true);
            w.SetCardSize(156, 218);
            int boundId = eid;
            w.OnLeftClick += _ => ToggleModalItem(p, boundId);
            hbox.AddChild(w);
        }
    }

    // ---------------------------------------------------------------- SelectMode
    private void BuildSelectModeUi(PendingChoice p)
    {
        var srcEnt = _ctrl.GetPendingSourceEntity();
        string srcTitle = srcEnt?.Def != null
            ? "《" + DeckEditorViewModel.DisplayName(srcEnt.Def) + "》" : "卡牌能力";
        BuildModalShell("❖ " + srcTitle + " — 请选择 " + p.MaxSelect + " 个【模式】发动",
                        out var content);

        var bodyRow = new HBoxContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        bodyRow.AddThemeConstantOverride("separation", 20);
        content.AddChild(bodyRow);

        if (srcEnt?.Def != null)
        {
            var leftCard = new CardVisualWidget();
            leftCard.Setup(srcEnt.Def, _ctrl.Store.CardPrinter, 0, 3, showCopyPips: false);
            leftCard.SetCardSize(192, 254);
            bodyRow.AddChild(leftCard);
        }

        var optCol = new VBoxContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            Alignment = BoxContainer.AlignmentMode.Center,
        };
        optCol.AddThemeConstantOverride("separation", 12);
        bodyRow.AddChild(optCol);

        var branch = _ctrl.GetPendingBranchModeNode();
        foreach (int modeIdx in p.Candidates)
        {
            bool picked = _selected.Contains(modeIdx);
            string optDesc = (branch != null && modeIdx >= 0 && modeIdx < branch.Options.Count)
                ? _ctrl.Store.CardPrinter.PrintNodes(branch.Options[modeIdx])
                : "模式选项 " + (modeIdx + 1);

            var optBox = new PanelContainer
            {
                CustomMinimumSize = new Vector2(520, 68),
                MouseFilter = MouseFilterEnum.Stop,
                MouseDefaultCursorShape = CursorShape.PointingHand,
            };
            optBox.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
                picked ? new Color(0.14f, 0.24f, 0.36f, 0.96f) : SvWbTheme.BgSurface,
                picked ? new Color("FDE047") : new Color("D4AF37"),
                10, picked ? 3 : 1, picked ? 10 : 4));

            var h = new HBoxContainer();
            h.AddThemeConstantOverride("separation", 14);
            optBox.AddChild(h);

            var numLbl = new Label
            {
                Text = picked ? "✔ 模式 " + (modeIdx + 1) : "【模式 " + (modeIdx + 1) + "】",
                CustomMinimumSize = new Vector2(92, 0),
                VerticalAlignment = VerticalAlignment.Center,
            };
            numLbl.AddThemeFontSizeOverride("font_size", 16);
            numLbl.AddThemeColorOverride("font_color",
                picked ? new Color("FEF08A") : SvWbTheme.AccentCyan);
            h.AddChild(numLbl);

            var rich = new RichTextLabel
            {
                BbcodeEnabled = true,
                Text = SvWbTheme.FormatRichCardText(optDesc),
                FitContent = true,
                ScrollActive = false,
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
                MouseFilter = MouseFilterEnum.Ignore,
            };
            rich.AddThemeFontSizeOverride("normal_font_size", 14);
            rich.AddThemeFontSizeOverride("bold_font_size", 14);
            h.AddChild(rich);

            int boundIdx = modeIdx;
            optBox.GuiInput += e =>
            {
                if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
                    ToggleModalItem(p, boundIdx);
            };
            optCol.AddChild(optBox);
        }

        if (p.MaxSelect > 1)
        {
            var confirm = new Button
            {
                Text = "✔ 确认发动已选模式 (" + _selected.Count + " / " + p.MaxSelect + ")",
                Disabled = _selected.Count < p.MinSelect,
                CustomMinimumSize = new Vector2(240, 42),
            };
            SvWbTheme.StyleButton(confirm, isPrimary: true, customAccent: SvWbTheme.AccentGold);
            var boundChoice2 = p.ChoiceId;
            confirm.Pressed += () => Submit(boundChoice2, _selected.ToArray());
            optCol.AddChild(confirm);
        }
    }

    // ---------------------------------------------------------------- DiscoverCard
    private void BuildDiscoverUi(PendingChoice p)
    {
        BuildModalShell(
            "✦ 发现卡牌 — 请选择 " + p.MaxSelect + " 张 (" + _selected.Count + "/" + p.MaxSelect + ")",
            out var content);

        var row = new HBoxContainer
        {
            Alignment = BoxContainer.AlignmentMode.Center,
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        row.AddThemeConstantOverride("separation", 16);
        content.AddChild(row);

        foreach (int cardId in p.Candidates)
        {
            var def = _ctrl.State.CardDefOf(cardId) ?? _ctrl.Store.Catalog.TryGetCard(cardId);
            if (def == null) continue;
            bool picked = _selected.Contains(cardId);

            var col = new VBoxContainer { CustomMinimumSize = new Vector2(188, 0) };
            col.AddThemeConstantOverride("separation", 6);
            row.AddChild(col);

            var cardWdg = new CardVisualWidget();
            cardWdg.Setup(def, _ctrl.Store.CardPrinter, picked ? 1 : 0, 1, showCopyPips: false);
            cardWdg.SetCardSize(184, 242);
            int boundCid = cardId;
            cardWdg.OnLeftClick += _ => ToggleModalItem(p, boundCid);
            col.AddChild(cardWdg);

            // 卡下直接印效果：一屏看完 X 张，不用挨个悬停
            var descBox = new PanelContainer { CustomMinimumSize = new Vector2(184, 88) };
            descBox.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
                picked ? new Color(0.16f, 0.26f, 0.38f, 0.95f) : SvWbTheme.BgSurface,
                picked ? new Color("FDE047") : SvWbTheme.BorderSubtle, 8, picked ? 2 : 1, 2));

            var rich = new RichTextLabel
            {
                BbcodeEnabled = true,
                Text = SvWbTheme.FormatRichCardText(_ctrl.Store.CardPrinter.PrintCard(def)),
                FitContent = true,
                ScrollActive = false,
                MouseFilter = MouseFilterEnum.Ignore,
            };
            rich.AddThemeFontSizeOverride("normal_font_size", 11);
            rich.AddThemeFontSizeOverride("bold_font_size", 11);
            descBox.AddChild(rich);
            col.AddChild(descBox);
        }

        if (p.MaxSelect > 1)
        {
            var confirm = new Button
            {
                Text = "✔ 确认选择 (" + _selected.Count + " / " + p.MaxSelect + ")",
                Disabled = _selected.Count < p.MinSelect,
                CustomMinimumSize = new Vector2(220, 42),
            };
            SvWbTheme.StyleButton(confirm, isPrimary: true, customAccent: SvWbTheme.AccentGold);
            var boundChoice3 = p.ChoiceId;
            confirm.Pressed += () => Submit(boundChoice3, _selected.ToArray());
            content.AddChild(confirm);
        }
    }

    // ---------------------------------------------------------------- 公共外壳与提交
    private void BuildModalShell(string titleText, out VBoxContainer contentBox)
    {
        MouseFilter = _peekingField ? MouseFilterEnum.Ignore : MouseFilterEnum.Stop;

        if (!_peekingField)
        {
            var dim = new ColorRect { Color = new Color(0.02f, 0.04f, 0.09f, 0.76f) };
            dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
            AddChild(dim);
        }

        _modalContent = new PanelContainer
        {
            Size = new Vector2(1000, 490),
            Visible = !_peekingField,
        };
        _modalContent.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, new Color("D4AF37"), 12, 2, 16));
        AddChild(_modalContent);

        contentBox = new VBoxContainer();
        contentBox.AddThemeConstantOverride("separation", 12);
        _modalContent.AddChild(contentBox);

        var head = new Label { Text = titleText, HorizontalAlignment = HorizontalAlignment.Center };
        head.AddThemeFontSizeOverride("font_size", 20);
        head.AddThemeColorOverride("font_color", new Color("FEF08A"));
        contentBox.AddChild(head);

        _peekBtn = new Button
        {
            Text = _peekingField ? "↩ 返回选择窗口" : "👁 查看战场",

            Size = new Vector2(130, 38),
            CustomMinimumSize = new Vector2(130, 38),
        };
        SvWbTheme.StyleButton(_peekBtn, isPrimary: true, customAccent: SvWbTheme.AccentCyan);
        _peekBtn.Pressed += () => { _peekingField = !_peekingField; RefreshState(); };
        AddChild(_peekBtn);

        // 不再写死 (140,92) / (1010,42)：那两个坐标是按 1280x720 算的，
        // 全屏下弹窗会跑到左上、按钮会飘到屏幕中间。
        SvWbTheme.KeepCentered(this, _modalContent, new Vector2(1000, 490), new Vector2(0, -16));
        SvWbTheme.KeepCentered(this, _peekBtn, new Vector2(130, 38), new Vector2(435, -295));
    }

    private void ToggleModalItem(PendingChoice p, int val)
    {
        if (p.MaxSelect == 1) { Submit(p.ChoiceId, val); return; }
        if (!_selected.Remove(val) && _selected.Count < p.MaxSelect) _selected.Add(val);
        RefreshState();
    }

    /// 远程模式下取代本地 SubmitChoice（客机只发意图）。
    public Action<int, int[]> RemoteSubmit { get; set; }

    private void Submit(int choiceId, params int[] chosen)
    {
        _boundChoiceId = -1;
        _selected.Clear();
        Visible = false;
        // 客机模式：选择也必须上行给权威端，本地不结算；先乐观清空挂起防止闪回（178 号文档 2.2）
        if (RemoteSubmit != null)
        {
            _ctrl?.ClearRemotePendingChoice();
            RemoteSubmit(choiceId, chosen);
            OnChoiceSubmitted?.Invoke();
            return;
        }
        _ctrl.SubmitChoice(choiceId, chosen);
        OnChoiceSubmitted?.Invoke();
    }

    private RuntimeEntity FindEntityAnyZone(int entityId)
    {
        foreach (ZoneRef z in new[]
        {
            ZoneRef.Board, ZoneRef.Hand, ZoneRef.Cemetery, ZoneRef.Deck,
            ZoneRef.Banished, ZoneRef.CrestArea, ZoneRef.Leader,
        })
        {
            foreach (var e in _ctrl.State.EnumerateZone(z, -1))
                if (e != null && e.EntityId == entityId) return e;
        }
        return null;
    }
}
```

### `src/Ui/Battle/RightCommandColumnWidget.cs`

```csharp
using System;
using Godot;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 右侧垂直指挥列：
public partial class RightCommandColumnWidget : Control
{
    public event Action OnEndTurnClicked;
    public event Action OnExtraPpClicked;

    private BattleSessionController _ctrl;
    private bool _turnBtnHovered;

    /// 敌方后手时的 Extra PP 框（画在敌方能量牌上方，**不可点**）。
    private static readonly Rect2 FoeExtraPpRect = new(10, 0, 196, 42);
    /// 我方后手时的 Extra PP 框（画在我方能量牌下方，唯一可点的那个）。
    private static readonly Rect2 AllyExtraPpRect = new(10, 374, 196, 42);
    private static readonly Rect2 EnemyPpRect = new(14, 52, 188, 62);
    private static readonly Vector2 TurnBtnCenter = new(108, 198);
    private const float TurnBtnRadius = 68f;
    private static readonly Rect2 AllyPpRect = new(10, 282, 196, 86);

    public void Setup(BattleSessionController ctrl)
    {
        _ctrl = ctrl;
        // 高 420：下方 Extra PP 框底边在 374+42=416，
        // 控件只有 380 高的话那块会落在控件外，鼠标事件根本收不到。
        CustomMinimumSize = new Vector2(216, 420);
        Size = new Vector2(216, 420);
        MouseFilter = MouseFilterEnum.Stop;
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (_ctrl?.State == null) return;
        var font = ThemeDB.FallbackFont;

        // 1. 能量点 +1 —— 只有「后手那一侧」才画。
        //    我方后手 -> 画在我方 PP 牌下方；敌方后手 -> 画在敌方 PP 牌上方。
        bool foeIsSecond = _ctrl.IsSecondPlayer(1);
        bool allyIsSecond = _ctrl.IsSecondPlayer(0);

        if (foeIsSecond)
            DrawExtraPpBox(FoeExtraPpRect, 1, font);
        if (allyIsSecond)
            DrawExtraPpBox(AllyExtraPpRect, 0, font);

        // 2. 敌方能量点
        // 与对方实际的可用费用对不上（180 号文档 C2）。
        int foePp = _ctrl.ReadCounter(1, "pp") + _ctrl.State.Players[1].BonusPp;
        int foeMax = _ctrl.ReadCounter(1, "max_pp");
        DrawTrapezoid(EnemyPpRect, 0f, 14f);
        // 通道 C 示范点：手绘文字同样走「浅主色 -> 主色」渐变（187 号文档 专题二）。
        // 逐字按「字符中心 / 整句宽度」插值，并保留深色描边保证可读性。
        SvWbTheme.DrawGradientString(this, font, EnemyPpRect.Position + new Vector2(22, 38),
            "能量点", 13, SvWbTheme.GradGold.Light, SvWbTheme.GradGold.Main);
        DrawString(font, EnemyPpRect.Position + new Vector2(80, 40), foePp.ToString(),
                   HorizontalAlignment.Left, -1, 22, Colors.White);
        DrawString(font, EnemyPpRect.Position + new Vector2(108, 38), "/ " + foeMax,
                   HorizontalAlignment.Left, -1, 13, new Color("94A3B8"));

        // 3. 回合按钮 —— 只有两种状态：
        //    而且灰底既不表示「等待」也不表示「可操作」。
        bool myTurn = _ctrl.IsMyTurn && !_ctrl.IsWaitingForInput;

        DrawCircle(TurnBtnCenter, TurnBtnRadius + 5f, new Color("D4AF37"));
        DrawCircle(TurnBtnCenter, TurnBtnRadius,
                   myTurn ? (_turnBtnHovered ? new Color("1D4ED8") : new Color("1E3A8A"))
                          : (_turnBtnHovered ? new Color("B91C1C") : new Color("7F1D1D")));
        DrawArc(TurnBtnCenter, TurnBtnRadius + 5f, 0, Mathf.Tau, 48,
                myTurn ? new Color("FEF08A") : new Color("FCA5A5"), 2.2f);

        string label = myTurn ? "回合结束" : "敌方回合";
        // 回合按钮文字整句渐变：我方金 / 敌方绯红（188 号文档 缺陷二 ①）。
        {
            var sz = font.GetStringSize(label, HorizontalAlignment.Left, -1, 21);
            var pair = myTurn ? SvWbTheme.GradGold : SvWbTheme.GradCrimson;
            SvWbTheme.DrawGradientString(this, font,
                new Vector2(TurnBtnCenter.X - sz.X * 0.5f, TurnBtnCenter.Y + 8f),
                label, 21, pair.Light, pair.Main);
        }

        // 4. 我方能量点
        int bonus = _ctrl.State.Players[0].BonusPp;
        int myPp = _ctrl.ReadCounter(0, "pp") + bonus;
        int myMax = _ctrl.ReadCounter(0, "max_pp");
        int cap = Math.Max(1, Math.Min(12, _ctrl.State.Rules.MaxPpCap));
        DrawTrapezoid(AllyPpRect, 14f, 0f);

        SvWbTheme.DrawGradientString(this, font, AllyPpRect.Position + new Vector2(22, 34),
            "能量点", 13, SvWbTheme.GradGold.Light, SvWbTheme.GradGold.Main);
        DrawString(font, AllyPpRect.Position + new Vector2(80, 36), myPp.ToString(),
                   HorizontalAlignment.Left, -1, 24, Colors.White);
        DrawString(font, AllyPpRect.Position + new Vector2(112, 34), "/" + myMax,
                   HorizontalAlignment.Left, -1, 14, new Color("94A3B8"));

        float orbY = AllyPpRect.Position.Y + 64f;
        float spacing = 166f / cap;
        for (int i = 0; i < cap; i++)
        {
            Vector2 oc = new(AllyPpRect.Position.X + 22f + i * spacing, orbY);
            Color fill = i < myPp ? new Color("22C55E")
                       : i < myMax ? new Color("334155")
                       : new Color("0F172A");
            DrawCircle(oc, 5.5f, fill);
            DrawArc(oc, 5.5f, 0, Mathf.Tau, 16,
                    i < myPp ? new Color("86EFAC") : new Color("64748B"), 1.2f);
        }
    }

    /// 画 Extra PP 指示框。
    private void DrawExtraPpBox(Rect2 r, int playerId, Font font)
    {
        bool avail = _ctrl.IsExtraPpAvailableInPhase(playerId);
        Color gold = new Color("F59E0B");
        Color goldLight = new Color("FDE047");
        Color gray = new Color("475569");
        Color grayDim = new Color("334155");

        DrawRect(r, avail ? new Color(0.28f, 0.20f, 0.04f, 0.92f)
                          : new Color(0.10f, 0.13f, 0.16f, 0.88f));
        DrawRect(r, avail ? gold : gray, false, 1.8f);

        Vector2 dot = new(r.Position.X + 16f, r.Position.Y + r.Size.Y * 0.5f);
        DrawCircle(dot, 8f, avail ? goldLight : grayDim);
        DrawArc(dot, 8f, 0, Mathf.Tau, 20, avail ? gold : gray, 1.4f);

        {
            var exPair = avail ? SvWbTheme.GradGold
                               : (new Color("94A3B8"), new Color("64748B"));
            SvWbTheme.DrawGradientString(this, font,
                new Vector2(r.Position.X + 32f, r.Position.Y + r.Size.Y * 0.5f + 5f),
                "能量点 +1", 15, exPair.Item1, exPair.Item2);
        }
    }

    private void DrawCentered(Font font, Vector2 c, string t, int size, Color col)
    {
        var sz = font.GetStringSize(t, HorizontalAlignment.Left, -1, size);
        DrawString(font, new Vector2(c.X - sz.X * 0.5f, c.Y), t,
                   HorizontalAlignment.Left, -1, size, col);
    }

    private void DrawTrapezoid(Rect2 r, float topInset, float botInset)
    {
        Vector2[] poly =
        {
            new(r.Position.X + topInset, r.Position.Y),
            new(r.End.X - topInset, r.Position.Y),
            new(r.End.X - botInset, r.End.Y),
            new(r.Position.X + botInset, r.End.Y),
        };
        DrawColoredPolygon(poly, new Color(0.11f, 0.24f, 0.23f, 0.92f));
        DrawPolyline(new[] { poly[0], poly[1], poly[2], poly[3], poly[0] },
                     new Color("D4AF37"), 2f);
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is InputEventMouseMotion mm)
        {
            bool hov = mm.Position.DistanceTo(TurnBtnCenter) <= TurnBtnRadius;
            if (hov != _turnBtnHovered) { _turnBtnHovered = hov; QueueRedraw(); }
        }
        else if (@event is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
        {
            if (mb.Position.DistanceTo(TurnBtnCenter) <= TurnBtnRadius)
            {
                // 敌方回合时按钮画的是红色「敌方回合」，点击必须无效 ——
                // 原来这里无条件 Invoke，玩家能把 AI 的回合点掉。
                bool canEnd = _ctrl.IsMyTurn && !_ctrl.IsWaitingForInput;
                if (canEnd) OnEndTurnClicked?.Invoke();
                AcceptEvent();
            }
            // 只有「我方确为后手」且精准点在我方那块框上才算激活（179 号文档 暗坑一）。
            // 我方后手时上方本就没画东西，却仍能隔着空白把我方额度用掉。
            else if (_ctrl != null && _ctrl.IsSecondPlayer(0)
                     && AllyExtraPpRect.HasPoint(mb.Position))
            {
                OnExtraPpClicked?.Invoke();
                AcceptEvent();
            }
        }
    }
}
```

### `src/Ui/Battle/TopLeftCardActionPanel.cs`

```csharp
using System;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Battle;

/// 左上角卡牌详情与操作弹窗（X:18, Y:82, 宽 336）。
/// 基类必须是 Control 而不是 PanelContainer：
/// 表现就是「点开历史条目，弹窗糊在主弹窗脸上」。
public partial class TopLeftCardActionPanel : Control
{
    private BattleSessionController _ctrl;
    private RuntimeEntity _bound;

    /// 由 BattleScreenRoot 注入的阻塞门禁判定。
    public Func<bool> IsInputBlocked { get; set; }

    private Label _nameLbl;
    private Label _metaLbl;
    private RichTextLabel _effectRich;
    private HBoxContainer _actionRow;

    /// 「曾受能力影响」列表容器。
    private VBoxContainer _historyList;

    /// 主详情窗：用选中卡的立绘中心填充做背景。
    private ArtCenterBannerBox _mainCardBox;
    private VBoxContainer _mainCardInner;

    /// 点开某条历史后在右侧展开的二级来源详情。
    private PanelContainer _secondaryPopup;
    private Label _secondaryTitle;
    private RichTextLabel _secondaryRich;

    /// 当前展开的那条历史；用于再次点击时收起。
    private AppliedEffectRecord _activeRecord;

    public event Action<RuntimeEntity> OnEntityChanged;

    public void Setup(BattleSessionController ctrl)
    {
        _ctrl = ctrl;
        Visible = false;
        Position = new Vector2(18, 82);
        Size = new Vector2(336, 0);
        CustomMinimumSize = new Vector2(336, 0);
        ZIndex = 65;

        // 主弹窗不能是纯色块：需求要的是「弹窗背景用选中卡的立绘中心填充」。
        // Control 没有 panel 样式，不需要清理；背景由内部 _mainCardBox 提供。

        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", 6);
        AddChild(root);

        _mainCardBox = new ArtCenterBannerBox
        {
            DimAlpha = 0.78f,
            CustomMinimumSize = new Vector2(336, 0),
        };
        _mainCardBox.AddThemeStyleboxOverride("panel", new StyleBoxEmpty());
        root.AddChild(_mainCardBox);

        // 主窗内容装在内层容器里，叠在立绘背景之上。
        _mainCardInner = new VBoxContainer();
        _mainCardInner.AddThemeConstantOverride("separation", 6);
        _mainCardBox.AddChild(_mainCardInner);

        var head = new HBoxContainer();
        _mainCardInner.AddChild(head);

        _nameLbl = new Label { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _nameLbl.AddThemeFontSizeOverride("font_size", 16);
        _nameLbl.AddThemeColorOverride("font_color", new Color("FEF08A"));
        _nameLbl.AddThemeConstantOverride("outline_size", 4);
        _nameLbl.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0, 0.9f));
        head.AddChild(_nameLbl);

        var close = new Button { Text = "✕" };
        SvWbTheme.StyleButton(close);
        close.Pressed += HidePanel;
        head.AddChild(close);

        _metaLbl = new Label();
        _metaLbl.AddThemeFontSizeOverride("font_size", 12);
        _metaLbl.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        _mainCardInner.AddChild(_metaLbl);

        _effectRich = new RichTextLabel
        {
            BbcodeEnabled = true,
            FitContent = true,
            ScrollActive = false,
            CustomMinimumSize = new Vector2(310, 0),
        };
        _effectRich.AddThemeFontSizeOverride("normal_font_size", 12);
        _effectRich.AddThemeFontSizeOverride("bold_font_size", 12);
        _mainCardInner.AddChild(_effectRich);

        _actionRow = new HBoxContainer();
        _actionRow.AddThemeConstantOverride("separation", 8);
        _mainCardInner.AddChild(_actionRow);
        // ── 曾受能力影响（点击展开来源）──
        _historyList = new VBoxContainer();
        _historyList.AddThemeConstantOverride("separation", 4);
        _historyList.Visible = false;
        root.AddChild(_historyList);

        BuildSecondaryPopup();
    }

    /// 延迟到下一帧再重建面板与战场。
    private RuntimeEntity _pendingRefresh;

    private void DeferRefresh(RuntimeEntity entity)
    {
        // CallDeferred 只能传 Godot 的 Variant 参数，RuntimeEntity 是纯 C# 对象，
        // 因此把待刷新实体存在字段里，延迟调用自己不带参数。
        _pendingRefresh = entity;
        CallDeferred(nameof(DoRefresh));
    }

    private void DoRefresh()
    {
        var entity = _pendingRefresh;
        _pendingRefresh = null;
        if (entity == null) { HidePanel(); return; }
        ShowForEntity(entity);
        OnEntityChanged?.Invoke(entity);
    }

    /// 当前是否处于阻塞状态（进化演出 / Choose 挂起 / 终局）。
    private bool Blocked => IsInputBlocked != null && IsInputBlocked();

    public void ShowForEntity(RuntimeEntity entity)
    {
        if (entity?.Def == null || _ctrl == null) { HidePanel(); return; }
        _bound = entity;
        var def = entity.Def;

        string silPart = entity.IsSilenced ? " 【沉默】" : "";
        _nameLbl.Text = DeckEditorViewModel.DisplayName(def)
            + (entity.IsSuperEvolved ? " 【超进化】" : entity.IsEvolved ? " 【进化】" : "")
            + silPart;

        string stat = def.Kind == CardKind.Follower
            ? $"费用 {entity.Cost}  |  ⚔ {entity.Attack}  |  【盾】{entity.Life}/{entity.MaxLife}"
            : $"费用 {entity.Cost}  |  {def.Kind}";

        // 兵种显示**运行时实体**的完整列表，不是卡面印刷的那一个。
        // 被亡者召还的随从同时拥有原兵种与「亡者」，只看 def.Traits 会完全漏掉。
        string traitPart = "";
        try
        {
            var traitList = (entity.Traits != null && entity.Traits.Count > 0
                                ? entity.Traits.AsEnumerable()
                                : (def.Traits ?? Array.Empty<SymbolId<TraitTag>>()).AsEnumerable())
                            .Where(t => t.IsValid && !string.IsNullOrWhiteSpace(t.Name))
                            .Select(t =>
                            {
                                try { return _ctrl.Store.CardPrinter.TraitZh(t.Name) ?? t.Name; }
                                catch { return t.Name; }
                            })
                            .Distinct()
                            .ToList();
            if (traitList.Count > 0) traitPart = "·" + string.Join("·", traitList);
        }
        catch { }

        var dynamicStats = new System.Collections.Generic.List<string>();
        foreach (var kv in entity.Counters)
        {
            if (!kv.Key.IsValid || kv.Value <= 0) continue;
            string cName = kv.Key.Name;
            string zh = cName switch
            {
                "spellboost" => $"⚡魔力增幅: {kv.Value}",
                "skybound_gauge" => $"⚔奥义槽: {kv.Value}",
                "fuse_count" => $"◆融合数: {kv.Value}",
                // 179 号文档 D4：漏了这两项，玩家看不到已融合的**种类数**与总费，
                // 而融合变身表正是按总费决定变出哪一档。
                "fuse_kinds" => $"◆融合种类: {kv.Value}",
                "fuse_cost" => $"◆融合总费: {kv.Value}",
                "countdown" => $"⏳倒计时: {kv.Value}",
                "earth_sigil" => $"🪨土之印: {kv.Value}",
                "clues" => $"🔍线索: {kv.Value}",
                _ => $"{cName}: {kv.Value}"
            };
            dynamicStats.Add(zh);
        }
        string dynPart = dynamicStats.Count > 0 ? "  |  " + string.Join("  ", dynamicStats) : "";
        _metaLbl.Text = $"【{SvWbTheme.ClanDisplayZh(def.Clan.IsValid ? def.Clan.Name : null)}{traitPart}】 {stat}{dynPart}";

        // 必须走 FormatFullCardText：只打本体的话，玩家点开带纹章 / 信仰 /
        // 激奏 / 结晶的卡完全看不到那些子卡的效果（179 号文档 D4）。
        _effectRich.Text = SvWbTheme.FormatFullCardText(def, _ctrl.Store.CardPrinter);

        // 主窗背景换成这张卡的立绘中心填充。
        if (_mainCardBox != null)
        {
            // 分开填：CardId 是这张卡本身，ArtCardId 是立绘来源。
            // 塞进同一个字段会让 _Draw 里的回落判断失去意义。
            _mainCardBox.CardId = def.CardId;
            _mainCardBox.ArtCardId = def.ArtCardId;
            _mainCardBox.QueueRedraw();
        }

        // 不能在按钮自己的 Pressed 回调里销毁按钮本身。
        // 这里延到下一帧再清，回调结束时控件仍然有效。
        foreach (var c in _actionRow.GetChildren())
        {
            _actionRow.RemoveChild(c);
            c.QueueFree();
        }

        // 191 号文档 问题 4：点进化后必须**立刻收起详情面板**。
        // 预选的瞄准线与候选高亮全被挡住，玩家点不到目标，也点不到空白取消。
        if (_ctrl.CanEvolveUnit(entity))
        {
            var b = new Button { Text = "✦ 进化 (+2/+2)" };
            SvWbTheme.StyleButton(b, isPrimary: true, customAccent: SvWbTheme.AccentGold);
            b.Pressed += () =>
            {
                if (Blocked) return;
                var target = entity;
                HidePanel();
                if (_ctrl.TryEvolve(target, false)) OnEntityChanged?.Invoke(target);
            };
            _actionRow.AddChild(b);
        }
        if (_ctrl.CanSuperEvolveUnit(entity))
        {
            var b = new Button { Text = "★ 超进化 (+3/+3)" };
            SvWbTheme.StyleButton(b, isPrimary: true, customAccent: SvWbTheme.AccentPurple);
            b.Pressed += () =>
            {
                if (Blocked) return;
                var target = entity;
                HidePanel();
                if (_ctrl.TryEvolve(target, true)) OnEntityChanged?.Invoke(target);
            };
            _actionRow.AddChild(b);
        }
        if (_ctrl.CanEngageUnit(entity, out int cost))
        {
            var b = new Button { Text = $"⚡ 启动 ({cost}费)" };
            SvWbTheme.StyleButton(b, isPrimary: true, customAccent: SvWbTheme.AccentCyan);
            b.Pressed += () => { if (Blocked) return; if (_ctrl.TryEngage(entity)) DeferRefresh(entity); };
            _actionRow.AddChild(b);
        }
        if (entity.Zone == ZoneRef.Hand && _ctrl.CanStartFuse(entity))
        {
            var b = new Button { Text = "◆ 进行融合" };
            SvWbTheme.StyleButton(b, isPrimary: true, customAccent: SvWbTheme.AccentPurple);
            b.Pressed += () => { if (Blocked) return; _ctrl.StartFuseMode(entity); DeferRefresh(entity); };
            _actionRow.AddChild(b);
        }

        if (_ctrl.IsInFuseMode && ReferenceEquals(_ctrl.FuseBaseCard, entity))
        {
            var ok = new Button
            {
                Text = $"✔ 确认融合 (已选 {_ctrl.SelectedFuseMaterials.Count} 张)",
                Disabled = _ctrl.SelectedFuseMaterials.Count == 0,
            };
            SvWbTheme.StyleButton(ok, isPrimary: true, customAccent: SvWbTheme.StatusValid);
            ok.Pressed += () => { _ctrl.ConfirmFuse(); DeferRefresh(entity); };
            _actionRow.AddChild(ok);

            var cancel = new Button { Text = "取消融合" };
            SvWbTheme.StyleButton(cancel);
            cancel.Pressed += () => { _ctrl.CancelFuseMode(); DeferRefresh(entity); };
            _actionRow.AddChild(cancel);
        }

        Visible = true;

        // 历史区随实体切换重建；二级弹窗在 RebuildHistory 里先收起。
        RebuildHistory(entity);
    }

    // ---------------------------------------------------------------- 历史溯源

    private void BuildSecondaryPopup()
    {
        _secondaryPopup = new PanelContainer();
        _secondaryPopup.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            new Color(0.05f, 0.07f, 0.13f, 0.97f), new Color("D4AF37"), 8, 2, 10));
        _secondaryPopup.CustomMinimumSize = new Vector2(300, 0);
        _secondaryPopup.Visible = false;
        _secondaryPopup.ZIndex = 70;
        AddChild(_secondaryPopup);

        var v = new VBoxContainer();
        v.AddThemeConstantOverride("separation", 6);
        _secondaryPopup.AddChild(v);

        _secondaryTitle = new Label();
        _secondaryTitle.AddThemeFontSizeOverride("font_size", 13);
        _secondaryTitle.AddThemeColorOverride("font_color", new Color("FEF08A"));
        v.AddChild(_secondaryTitle);

        _secondaryRich = new RichTextLabel
        {
            BbcodeEnabled = true,
            FitContent = true,
            ScrollActive = false,
            CustomMinimumSize = new Vector2(286, 0),
        };
        _secondaryRich.AddThemeFontSizeOverride("normal_font_size", 11);
        v.AddChild(_secondaryRich);
    }

    /// 汇总该实体受过的全部影响：历史记录在前，当前生效的常驻光环补在后面。
    /// 光环必须实时扫描 —— 它不在 EffectHistory 里（没有「某次触发」这个时点），
    private System.Collections.Generic.List<AppliedEffectRecord> CollectAllEffects(RuntimeEntity entity)
    {
        var list = new System.Collections.Generic.List<AppliedEffectRecord>();
        if (entity == null) return list;

        foreach (var r in entity.EffectHistory) list.Add(r);

        var st = _ctrl?.State;
        if (st == null) return list;
        foreach (var (node, scope) in st.QueryDamageModifiers(entity))
        {
            var snap = scope.Source?.Snapshot;
            var def = snap?.Def ?? st.CardDefOf(snap?.CardId ?? 0);
            if (def == null) continue;
            bool dup = false;
            foreach (var old in list)
                if (ReferenceEquals(old.SourceCard, def)) { dup = true; break; }
            if (dup) continue;
            list.Insert(0, new AppliedEffectRecord
            {
                SourceCard = def,
                SourceAbility = scope.SourceAbility,
                Tag = "光环",
            });
        }

        // 关键词光环（「当本卡在场时，我方随从获得【守护】」）不在
        // 不单独扫一遍，这类光环在溯源面板上完全不出现。
        for (int pid = 0; pid < 2; pid++)
        {
            var srcs = new System.Collections.Generic.List<ShadowverseFan.KernelV3.Vm.RuntimeEntity>();
            srcs.AddRange(st.Players[pid].Board);
            srcs.AddRange(st.Players[pid].CrestArea);
            foreach (var src in srcs)
            {
                if (src?.Def?.Abilities == null || src.IsSilenced) continue;
                if (src.EntityId == entity.EntityId) continue;
                foreach (var ab in src.Def.Abilities)
                {
                    if (ab?.Trigger == null || ab.Trigger.Event != ShadowverseFan.KernelV3.Core.CoreEvent.PassiveAura) continue;
                    if (ab.Body == null) continue;
                    bool grants = false;
                    foreach (var n in ab.Body)
                        if (n is ShadowverseFan.KernelV3.Ast.ModifyKeywordNode mk
                            && mk.Op == ShadowverseFan.KernelV3.Ast.KeywordOp.Grant
                            && st.HasEffectiveKeyword(entity, mk.Keyword))
                        { grants = true; break; }
                    if (!grants) continue;
                    bool dup2 = false;
                    foreach (var old in list)
                        if (ReferenceEquals(old.SourceCard, src.Def)) { dup2 = true; break; }
                    if (dup2) continue;
                    list.Insert(0, new AppliedEffectRecord
                    {
                        SourceCard = src.Def,
                        SourceAbility = ab,
                        Tag = "光环",
                    });
                }
            }
        }
        return list;
    }

    private void RebuildHistory(RuntimeEntity entity)
    {
        if (_historyList == null) return;
        foreach (var c in _historyList.GetChildren())
        {
            _historyList.RemoveChild(c);
            c.QueueFree();
        }
        _secondaryPopup.Visible = false;
        _activeRecord = null;

        var records = CollectAllEffects(entity);
        if (records.Count == 0) { _historyList.Visible = false; return; }

        _historyList.Visible = true;
        var header = new Label { Text = "▾ 受到的能力影响 (" + records.Count + ")" };
        header.AddThemeFontSizeOverride("font_size", 11);
        header.AddThemeColorOverride("font_color", new Color("FDE68A"));
        _historyList.AddChild(header);

        foreach (var rec in records)
        {
            if (rec?.SourceCard == null) continue;
            var captured = rec;
            var box = new ArtCenterBannerBox
            {
                ArtCardId = rec.SourceCard.ArtCardId,
                CardId = rec.SourceCard.CardId,
                DimAlpha = 0.62f,
                CustomMinimumSize = new Vector2(310, 38),
                MouseFilter = MouseFilterEnum.Stop,
                MouseDefaultCursorShape = CursorShape.PointingHand,
            };
            box.AddThemeStyleboxOverride("panel", new StyleBoxEmpty());

            var margin = new MarginContainer();
            margin.AddThemeConstantOverride("margin_left", 10);
            margin.AddThemeConstantOverride("margin_right", 10);
            box.AddChild(margin);

            var title = new Label
            {
                // 严格只显示来源卡的中文卡名，不拼内部 Tag（Grant ward / TakenDelta 这类英文枚举）。
                Text = DeckEditorViewModel.DisplayName(rec.SourceCard),
                VerticalAlignment = VerticalAlignment.Center,
                ClipText = true,
            };
            title.AddThemeFontSizeOverride("font_size", 13);
            title.AddThemeColorOverride("font_color", Colors.White);
            title.AddThemeConstantOverride("outline_size", 4);
            title.AddThemeColorOverride("font_outline_color", new Color(0, 0, 0, 0.9f));
            margin.AddChild(title);

            box.GuiInput += e =>
            {
                if (e is InputEventMouseButton mb && mb.Pressed
                    && mb.ButtonIndex == MouseButton.Left)
                {
                    ShowSecondary(captured, box);
                    box.AcceptEvent();
                }
            };
            _historyList.AddChild(box);
        }
    }

    private void ShowSecondary(AppliedEffectRecord rec, Control anchor)
    {
        if (ReferenceEquals(_activeRecord, rec) && _secondaryPopup.Visible)
        {
            _secondaryPopup.Visible = false;
            _activeRecord = null;
            return;
        }
        _activeRecord = rec;
        _secondaryTitle.Text = "《" + DeckEditorViewModel.DisplayName(rec.SourceCard) + "》";
        // 高亮那一行已经是 ▶ 开头的纯文本；转 RichText 前先把它包成
        // 金底亮字，否则在长卡面里只有一个箭头，根本定位不到。
        string raw = _ctrl.Store.CardPrinter.PrintCardWithHighlight(rec.SourceCard, rec.SourceAbility);
        var sb = new System.Text.StringBuilder();
        foreach (var ln in raw.Replace("\r", "").Split('\n'))
        {
            if (ln.StartsWith("▶ "))
                sb.Append("[bgcolor=#451A03][color=#FEF08A][b]").Append(ln).Append("[/b][/color][/bgcolor]").Append('\n');
            else if (!string.IsNullOrWhiteSpace(ln))
                sb.Append("[color=#94A3B8]").Append(SvWbTheme.FormatRichCardText(ln)).Append("[/color]").Append('\n');
        }
        _secondaryRich.Text = sb.ToString();
        _secondaryPopup.Visible = true;
        // 基类改成 Control 后不会再篡改子节点坐标。
        // anchor.Position.Y 是它在 _historyList 内部的相对值，直接用会错位。
        float rightX = (_mainCardBox != null && _mainCardBox.Size.X > 0
                        ? _mainCardBox.Size.X : 336f) + 10f;
        float alignY = anchor != null
            ? Mathf.Max(0f, anchor.GlobalPosition.Y - GlobalPosition.Y) : 0f;
        _secondaryPopup.Position = new Vector2(rightX, alignY);
    }


    /// 这个全局坐标是否真的落在弹窗的可见内容上。
    /// 不能用 GetGlobalRect()：本类继承 Control，Size.Y 恒为 0
    public bool HasGlobalPoint(Vector2 globalPos)
    {
        if (!Visible) return false;
        if (_mainCardBox != null && IsInstanceValid(_mainCardBox) && _mainCardBox.Visible
            && _mainCardBox.GetGlobalRect().HasPoint(globalPos)) return true;
        if (_historyList != null && IsInstanceValid(_historyList) && _historyList.Visible
            && _historyList.GetGlobalRect().HasPoint(globalPos)) return true;
        if (_secondaryPopup != null && IsInstanceValid(_secondaryPopup) && _secondaryPopup.Visible
            && _secondaryPopup.GetGlobalRect().HasPoint(globalPos)) return true;
        return false;
    }

    public void HidePanel()
    {
        // 融合选材期间关面板必须一并退出融合模式（179 号文档 D3）。
        // 仍为 true —— 玩家既拖不出牌、手牌也一直卡在选材态，只能重开一局。
        if (_ctrl?.IsInFuseMode == true) _ctrl.CancelFuseMode();
        _bound = null;
        if (_secondaryPopup != null) _secondaryPopup.Visible = false;
        _activeRecord = null;
        Visible = false;
    }

    public RuntimeEntity BoundEntity => _bound;
}

/// 用指定 CardId 的立绘中心裁切填充背景、并叠暗色可读遮罩与金边的矩形容器。
public partial class ArtCenterBannerBox : PanelContainer
{
    public int CardId { get; set; }
    public int ArtCardId { get; set; }
    public bool Selected { get; set; }
    public float DimAlpha { get; set; } = 0.76f;

    public override void _Draw()
    {
        var rect = new Rect2(Vector2.Zero, Size);
        if (rect.Size.X <= 1f || rect.Size.Y <= 1f) return;

        // 纹章/信仰没有自己的立绘，回落到主人卡。
        var tex = ShadowverseFan.Ui.CardArtLoader.Load(ArtCardId > 0 ? ArtCardId : CardId);
        if (tex != null)
        {
            // 取立绘正中心偏上（y=0.38 是角色面部/胸像的黄金区）做等比裁切填充。
            var ts = tex.GetSize();
            float boxAspect = rect.Size.X / rect.Size.Y;
            float texAspect = ts.X / Mathf.Max(1f, ts.Y);
            Rect2 src;
            if (texAspect > boxAspect)
            {
                float sw = ts.Y * boxAspect;
                src = new Rect2((ts.X - sw) * 0.5f, 0f, sw, ts.Y);
            }
            else
            {
                float sh = ts.X / boxAspect;
                float sy = Mathf.Clamp(ts.Y * 0.38f - sh * 0.5f, 0f, Mathf.Max(0f, ts.Y - sh));
                src = new Rect2(0f, sy, ts.X, sh);
            }
            DrawTextureRectRegion(tex, rect, src);
        }
        else
        {
            DrawRect(rect, new Color("141C2E"));
        }

        // 暗化遮罩：保证前景卡名在任意立绘上都清晰可读。
        DrawRect(rect, new Color(0.04f, 0.06f, 0.12f, DimAlpha));
        DrawRect(rect, Selected ? new Color("FDE047") : new Color("D4AF37"),
                 false, Selected ? 2.5f : 1.5f);
    }
}
```

### `src/Ui/BattleSelectDialog.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui;

/// 对战选择窗：先挑赛制卡池 → 再挑我方牌组 → 再挑 AI 牌组 → 开打。
public partial class BattleSelectDialog : Control
{
    public event Action<ConstructedDeck, ConstructedDeck, int> OnStart;
    public event Action OnCancelled;

    private GameSessionStore _store;
    private string _poolId;
    private ConstructedDeck _myDeck;
    private ConstructedDeck _foeDeck;

    private VBoxContainer _poolCol;
    private VBoxContainer _myCol;
    private VBoxContainer _foeCol;
    private Button _startBtn;
    private Label _status;
    private VBoxContainer _firstCol;
    private int _firstPlayer = 0;   // 0 = 我方先手，1 = AI 先手

    public void Boot(GameSessionStore store, ConstructedDeck presetMine = null)
    {
        _store = store;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;
        ZIndex = 90;

        var dim = new ColorRect { Color = new Color(0, 0, 0, 0.74f) };
        dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(dim);

        var panel = new PanelContainer();
        AddChild(panel);
        panel.SetAnchorsPreset(LayoutPreset.TopLeft);
        // 宽度必须容得下四列最小宽 + 间距 + 内边距，否则子容器会把面板
        //   + 16×3 = 48（列间距） + 12×2 = 24（面板内边距）= 1152 <= 1180 ✓
        SvWbTheme.KeepCentered(this, panel, new Vector2(1180, 620));
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.AccentGold, 14, 2, 20));

        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", 14);
        panel.AddChild(root);

        var title = new Label { Text = "⚔  开 始 对 战" };
        title.AddThemeFontSizeOverride("font_size", 26);
        title.AddThemeColorOverride("font_color", new Color("FDE68A"));
        root.AddChild(title);

        var hint = new Label { Text = "先选赛制卡池，再选我方牌组与对手牌组。" };
        hint.AddThemeFontSizeOverride("font_size", 12);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        root.AddChild(hint);

        var cols = new HBoxContainer();
        cols.AddThemeConstantOverride("separation", 16);
        cols.SizeFlagsVertical = SizeFlags.ExpandFill;
        root.AddChild(cols);

        _poolCol = AddColumn(cols, "① 赛制卡池", 210, 1.0f);
        _myCol = AddColumn(cols, "② 我方牌组", 340, 1.6f);
        _foeCol = AddColumn(cols, "③ 对手（AI）牌组", 340, 1.6f);
        _firstCol = AddColumn(cols, "④ 先后手", 190, 0.9f);
        RefreshFirstPlayer();

        var bar = new HBoxContainer();
        bar.AddThemeConstantOverride("separation", 12);
        root.AddChild(bar);

        _status = new Label { Text = "" };
        _status.AddThemeFontSizeOverride("font_size", 12);
        _status.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        bar.AddChild(_status);

        bar.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        var cancel = new Button { Text = "取消", CustomMinimumSize = new Vector2(120, 44) };
        SvWbTheme.StyleButton(cancel);
        cancel.Pressed += () => OnCancelled?.Invoke();
        bar.AddChild(cancel);

        _startBtn = new Button { Text = "⚔  出 战", CustomMinimumSize = new Vector2(200, 44) };
        SvWbTheme.StyleButton(_startBtn, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        _startBtn.Pressed += () =>
        {
            if (_myDeck != null && _foeDeck != null) OnStart?.Invoke(_myDeck, _foeDeck, _firstPlayer);
        };
        bar.AddChild(_startBtn);

        // 默认选中第一个卡池
        var first = presetMine != null ? presetMine.PoolId
            : _store.PoolConfigs.Keys.OrderBy(x => x, StringComparer.Ordinal).FirstOrDefault();
        SelectPool(first);
        if (presetMine != null) { _myDeck = presetMine; RefreshDeckColumns(); UpdateStatus(); }
    }

    private static VBoxContainer AddColumn(HBoxContainer host, string title, int width,
                                           float stretchRatio = 1f)
    {
        // 既受最小宽度保护，又能随窗口弹性伸缩。
        // ClipContents 防止长牌组名把列撑破、进而把整个面板推出屏幕。
        var wrap = new VBoxContainer
        {
            CustomMinimumSize = new Vector2(width, 0),
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = stretchRatio,
            ClipContents = true,
        };
        wrap.AddThemeConstantOverride("separation", 8);
        host.AddChild(wrap);

        var lbl = new Label { Text = title };
        lbl.AddThemeFontSizeOverride("font_size", 14);
        lbl.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        wrap.AddChild(lbl);

        var scroll = new ScrollContainer();
        scroll.SizeFlagsVertical = SizeFlags.ExpandFill;
        scroll.HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled;
        wrap.AddChild(scroll);
        SvWbTheme.StyleScroll(scroll);

        var col = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        col.AddThemeConstantOverride("separation", 6);
        scroll.AddChild(col);
        return col;
    }

    private void Clear(VBoxContainer col)
    {
        foreach (var c in col.GetChildren()) c.QueueFree();
    }

    private void SelectPool(string poolId)
    {
        _poolId = poolId;
        _myDeck = null;
        _foeDeck = null;
        RefreshPools();
        RefreshDeckColumns();
        UpdateStatus();
    }

    private void RefreshPools()
    {
        Clear(_poolCol);
        foreach (var kv in _store.PoolConfigs.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            string pid = kv.Key;
            bool on = pid == _poolId;
            _poolCol.AddChild(MakePickButton(
                (kv.Value.Name ?? pid) + "  (" + CountOf(pid) + " 副)",
                on, SvWbTheme.AccentCyan,
                () => SelectPool(pid)));
        }
    }

    private int CountOf(string poolId)
        => _store.SavedDecks.Count(d => string.Equals(d.PoolId, poolId, StringComparison.OrdinalIgnoreCase));

    private void RefreshDeckColumns()
    {
        Clear(_myCol);
        Clear(_foeCol);

        var decks = _store.SavedDecks
            .Where(d => string.Equals(d.PoolId, _poolId, StringComparison.OrdinalIgnoreCase))
            .OrderByDescending(d => d.Cards.Count).ToList();

        if (decks.Count == 0)
        {
            var none = new Label { Text = "（该卡池下没有牌组）", AutowrapMode = TextServer.AutowrapMode.WordSmart };
            none.AddThemeFontSizeOverride("font_size", 12);
            none.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _myCol.AddChild(none);
            var none2 = new Label { Text = "（该卡池下没有牌组）" };
            none2.AddThemeFontSizeOverride("font_size", 12);
            none2.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _foeCol.AddChild(none2);
            return;
        }

        // 已选的牌组可能不属于当前卡池（刚切过池）—— 那种情况下必须重选，
        // 出战按钮亮着、点下去却拿另一套卡池的牌组开局。
        if (_myDeck != null && !decks.Any(d => ReferenceEquals(d, _myDeck))) _myDeck = null;
        if (_foeDeck != null && !decks.Any(d => ReferenceEquals(d, _foeDeck))) _foeDeck = null;

        // 默认：我方选第一副，AI 选第二副（没有就同一副）
        _myDeck ??= decks[0];
        _foeDeck ??= decks.Count > 1 ? decks[1] : decks[0];

        foreach (var d in decks)
        {
            var capture = d;
            _myCol.AddChild(MakePickButton(DeckLabel(d), ReferenceEquals(d, _myDeck), SvWbTheme.AccentGold,
                () => { _myDeck = capture; RefreshDeckColumns(); UpdateStatus(); }));
            _foeCol.AddChild(MakePickButton(DeckLabel(d), ReferenceEquals(d, _foeDeck), SvWbTheme.StatusDanger,
                () => { _foeDeck = capture; RefreshDeckColumns(); UpdateStatus(); }));
        }
    }

    private static string DeckLabel(ConstructedDeck d)
    {
        int n = d.Cards?.Sum(x => x.count) ?? 0;
        return d.Name + "\n" + n + " 张 · " + (d.LeaderClan ?? "中立");
    }

    private static Button MakePickButton(string text, bool active, Color accent, Action onPressed)
    {
        var b = new Button
        {
            Text = text,
            Alignment = HorizontalAlignment.Left,
            CustomMinimumSize = new Vector2(0, 52),
        };
        b.AddThemeFontSizeOverride("font_size", 13);
        if (active)
        {
            // 选中态：深底 + 该强调色的边光与辉光，文字同色提亮。
            // 不再用「accent 分通道乘 0.25」那种算法 —— 它会把金色压成污浊橄榄褐。
            var accentLit = SvWbTheme.Brighten(accent, 1.15f);
            var box = SvWbTheme.ButtonBox(new Color("1A2438"), accentLit, 2, 14, accentLit);
            b.AddThemeStyleboxOverride("normal", box);
            b.AddThemeStyleboxOverride("hover", box);
            b.AddThemeStyleboxOverride("pressed", box);
            b.AddThemeStyleboxOverride("focus", box);
            b.AddThemeColorOverride("font_color", SvWbTheme.Brighten(accent, 2.0f));
            b.AddThemeColorOverride("font_hover_color", Colors.White);
            b.MouseDefaultCursorShape = CursorShape.PointingHand;
        }
        else
        {
            SvWbTheme.StyleButton(b);
        }
        b.Pressed += onPressed;
        return b;
    }

    /// 先后手选择：默认我方先手；后手由内核按 FirstPlayer 给补偿。
    private void RefreshFirstPlayer()
    {
        if (_firstCol == null) return;
        Clear(_firstCol);
        var hint = new Label
        {
            Text = "后手可获额外能量点、进化/超进化更早解锁。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        _firstCol.AddChild(hint);

        _firstCol.AddChild(MakePickButton("① 我方先手", _firstPlayer == 0, SvWbTheme.AccentGold,
            () => { _firstPlayer = 0; RefreshFirstPlayer(); UpdateStatus(); }));
        _firstCol.AddChild(MakePickButton("② 我方后手", _firstPlayer == 1, SvWbTheme.AccentCyan,
            () => { _firstPlayer = 1; RefreshFirstPlayer(); UpdateStatus(); }));
    }

    private void UpdateStatus()
    {
        if (_startBtn == null) return;
        bool ready = _myDeck != null && _foeDeck != null;
        _startBtn.Disabled = !ready;

        if (_status != null)
        {
            _status.Text = ready
                ? "我方：" + _myDeck.Name + "　vs　AI：" + _foeDeck.Name
                  + "　·　" + (_firstPlayer == 0 ? "我方先手" : "我方后手（多得额外能量点）")
                : "请先选择卡池与双方牌组";
        }
    }
}
```

### `src/Ui/Bridge/AadSessionController.cs`

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace ShadowverseFan.Ui.Bridge;

// ============================================================================
// AAD（AI 辅助 DIY）会话控制器 —— 纯 C#，零 Godot 依赖。
// ============================================================================

public sealed class LlmConfig
{
    public string BaseUrl { get; set; } = "https://api.openai.com/v1";
    public string ApiKey { get; set; } = "";
    public string Model { get; set; } = "gpt-4o-mini";
    public float Temperature { get; set; } = 0.2f;
}

public sealed class AadChatMessage
{
    public string Id { get; init; } = Guid.NewGuid().ToString("N").Substring(0, 8);
    /// "system" | "user" | "assistant"
    public string Role { get; set; } = "user";
    public string Content { get; set; } = "";
    /// 允许临时勾选 / 屏蔽某条上下文，不必删除。
    public bool Enabled { get; set; } = true;
}

public sealed class PromptAsset
{
    public string Name { get; set; } = "默认语法规范";
    public string Content { get; set; } = "";
}

public sealed class AadSessionController
{
    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(90) };

    public LlmConfig Config { get; set; } = new();
    public List<PromptAsset> PromptAssets { get; } = new();
    public List<AadChatMessage> ContextMessages { get; } = new();

    /// 当前卡池的卡名+卡号名单提供器。
    /// 里面既有官方卡也有他自己造的卡。所以名单不能固化进静态提示词，
    /// 必须在每次发请求时现取 —— 否则切池后 LLM 会一直用旧名单。
    public Func<IEnumerable<(int Id, string Name)>> CardRosterSource { get; set; }

    /// 系统提示词的附加段（卡池名单等），每次发送时重新生成。
    private string BuildRosterSection()
    {
        var src = CardRosterSource;
        if (src == null) return "";

        List<(int Id, string Name)> list;
        try { list = src()?.Where(x => x.Id > 0).ToList() ?? new List<(int, string)>(); }
        catch { return ""; }
        if (list.Count == 0) return "";

        var sb = new StringBuilder();
        sb.Append("===== 当前卡池卡表（引用卡牌时只能从下表里选） =====").Append('\n');
        sb.Append("格式：#卡号 《卡名》").Append('\n');
        foreach (var (id, name) in list)
            sb.Append('#').Append(id).Append(" 《").Append(name).Append("》").Append('\n');
        sb.Append("===== 卡表结束（共 ").Append(list.Count).Append(" 张） =====");
        return sb.ToString();
    }

    /// 最近一次请求的原始回复（供 UI 显示排查）。
    public string LastRawReply { get; private set; } = "";

    /// 最近一次错误（空 = 无错）。
    public string LastError { get; private set; } = "";

    public string AadRoot(string writableRoot)
        => Path.Combine(writableRoot ?? ".", "aad");

    // ---------------------------------------------------------------- 上下文编辑

    public AadChatMessage AddMessage(string role, string content = "")
    {
        var m = new AadChatMessage { Role = role, Content = content };
        ContextMessages.Add(m);
        return m;
    }

    public void RemoveMessage(int index)
    {
        if (index < 0 || index >= ContextMessages.Count) return;
        ContextMessages.RemoveAt(index);
    }

    public void MoveMessage(int index, int dir)
    {
        int dst = index + dir;
        if (index < 0 || index >= ContextMessages.Count) return;
        if (dst < 0 || dst >= ContextMessages.Count) return;
        (ContextMessages[index], ContextMessages[dst]) = (ContextMessages[dst], ContextMessages[index]);
    }

    public void ClearMessages() => ContextMessages.Clear();

    /// 把提示词资产插到最前面作为 system 消息。
    public AadChatMessage InjectPromptAsset(PromptAsset asset)
        => InsertAt(0, "system", asset?.Content ?? "");

    public AadChatMessage InsertAt(int index, string role, string content)
    {
        var m = new AadChatMessage { Role = role, Content = content };
        index = Math.Clamp(index, 0, ContextMessages.Count);
        ContextMessages.Insert(index, m);
        return m;
    }

    // ---------------------------------------------------------------- 请求

    /// 发起一次对话补全。返回 (是否成功, 原始回复, 提取出的 PyAST, 错误)。
    public async Task<(bool Ok, string RawReply, string ExtractedPyAst, string Error)>
        SendAsync(CancellationToken ct = default)
    {
        LastError = "";
        try
        {
            var enabled = ContextMessages.Where(m => m.Enabled && !string.IsNullOrWhiteSpace(m.Content)).ToList();
            if (enabled.Count == 0)
            {
                LastError = "上下文为空：至少需要一条启用的消息";
                return (false, "", "", LastError);
            }

            // 卡池名单在**每次发送时**现取并拼到 system 消息末尾。
            // 切池后 LLM 仍按旧名单造卡 —— 召唤出来的卡号当前池里根本不存在。
            string roster = BuildRosterSection();
            var payload = new List<object>(enabled.Count);
            foreach (var m in enabled)
            {
                bool isSystem = string.Equals(m.Role, "system", StringComparison.OrdinalIgnoreCase);
                string content = (!string.IsNullOrEmpty(roster) && isSystem)
                    ? m.Content + "\n\n" + roster
                    : m.Content;
                payload.Add(new { role = m.Role, content });
            }

            string url = (Config.BaseUrl ?? "").TrimEnd('/') + "/chat/completions";
            var bodyJson = new
            {
                model = Config.Model,
                temperature = Config.Temperature,
                messages = payload.ToArray(),
            };

            using var req = new HttpRequestMessage(HttpMethod.Post, url);
            if (!string.IsNullOrWhiteSpace(Config.ApiKey))
                req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", Config.ApiKey);
            req.Content = new StringContent(JsonSerializer.Serialize(bodyJson),
                                            Encoding.UTF8, "application/json");

            using var resp = await Http.SendAsync(req, ct);
            string json = await resp.Content.ReadAsStringAsync(ct);
            LastRawReply = json;

            if (!resp.IsSuccessStatusCode)
            {
                LastError = "HTTP " + (int)resp.StatusCode + ": " + Clip(json, 300);
                return (false, json, "", LastError);
            }

            using var doc = JsonDocument.Parse(json);
            if (!doc.RootElement.TryGetProperty("choices", out var choices)
                || choices.GetArrayLength() == 0)
            {
                LastError = "回复里没有 choices：" + Clip(json, 300);
                return (false, json, "", LastError);
            }

            string reply = "";
            var first = choices[0];
            if (first.TryGetProperty("message", out var msgEl)
                && msgEl.TryGetProperty("content", out var contentEl))
                reply = contentEl.GetString() ?? "";

            return (true, reply, ExtractPyAstCode(reply), "");
        }
        catch (OperationCanceledException)
        {
            LastError = "请求超时或被取消";
            return (false, "", "", LastError);
        }
        catch (Exception ex)
        {
            LastError = ex.Message;
            return (false, "", "", LastError);
        }
    }


    private static string Clip(string s, int max)
        => string.IsNullOrEmpty(s) ? "" : (s.Length <= max ? s : s.Substring(0, max) + "…");

    // ---------------------------------------------------------------- 落盘

    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        WriteIndented = true,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
    };

    public bool SaveConfig(string writableRoot, out string msg)
        => SaveJson(Path.Combine(AadRoot(writableRoot), "llm_config.json"), Config, out msg);

    public bool LoadConfig(string writableRoot, out string msg)
    {
        string p = Path.Combine(AadRoot(writableRoot), "llm_config.json");
        if (!File.Exists(p)) { msg = "尚无配置文件，使用默认值"; return false; }
        try
        {
            var c = JsonSerializer.Deserialize<LlmConfig>(File.ReadAllText(p, Encoding.UTF8));
            if (c != null) Config = c;
            msg = "已加载配置";
            return true;
        }
        catch (Exception ex) { msg = "配置读取失败：" + ex.Message; return false; }
    }

    /// 加载 aad/prompts/*.md 作为提示词资产。
    public int LoadPromptAssets(string writableRoot, out string msg)
    {
        PromptAssets.Clear();
        string dir = Path.Combine(AadRoot(writableRoot), "prompts");
        try
        {
            Directory.CreateDirectory(dir);
            var files = Directory.GetFiles(dir, "*.*")
                                  .Where(f => f.EndsWith(".md", StringComparison.OrdinalIgnoreCase)
                                           || f.EndsWith(".txt", StringComparison.OrdinalIgnoreCase))
                                  .OrderBy(f => f, StringComparer.Ordinal).ToList();

            // 空目录：写一份内置规范，避免下拉框永远是空。
            if (files.Count == 0)
            {
                string sample = Path.Combine(dir, "00_内置PyAST语法规范.md");
                File.WriteAllText(sample, DefaultSystemPrompt(), new UTF8Encoding(false));
                files.Add(sample);
            }

            foreach (var f in files)
            {
                PromptAssets.Add(new PromptAsset
                {
                    Name = Path.GetFileNameWithoutExtension(f),
                    Content = File.ReadAllText(f, Encoding.UTF8),
                });
            }
            msg = "已加载 " + PromptAssets.Count + " 个提示词资产";
            return PromptAssets.Count;
        }
        catch (Exception ex) { msg = "提示词读取失败：" + ex.Message; return 0; }
    }

    public bool SaveSession(string writableRoot, string name, out string msg)
    {
        string safe = string.Join("_", (name ?? "session").Split(Path.GetInvalidFileNameChars()));
        string p = Path.Combine(AadRoot(writableRoot), "sessions", safe + ".json");
        return SaveJson(p, ContextMessages, out msg);
    }

    public bool LoadSession(string writableRoot, string name, out string msg)
    {
        string safe = string.Join("_", (name ?? "session").Split(Path.GetInvalidFileNameChars()));
        string p = Path.Combine(AadRoot(writableRoot), "sessions", safe + ".json");
        if (!File.Exists(p)) { msg = "会话不存在：" + safe; return false; }
        try
        {
            var list = JsonSerializer.Deserialize<List<AadChatMessage>>(File.ReadAllText(p, Encoding.UTF8));
            ContextMessages.Clear();
            if (list != null) ContextMessages.AddRange(list);
            msg = "已加载会话（" + ContextMessages.Count + " 条）";
            return true;
        }
        catch (Exception ex) { msg = "会话读取失败：" + ex.Message; return false; }
    }

    private static bool SaveJson<T>(string path, T value, out string msg)
    {
        try
        {
            string dir = Path.GetDirectoryName(path);
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            File.WriteAllText(path, JsonSerializer.Serialize(value, JsonOpts), new UTF8Encoding(false));
            msg = "已保存：" + path;
            return true;
        }
        catch (Exception ex) { msg = "保存失败：" + ex.Message; return false; }
    }

    /// 内置默认提示词：把 PyAST 语法要点压成一段可直接发送的 system 内容。
    ///   · 代码必须包在 <ast></ast> 标签里，标签外的一切文字都会被正则丢弃；
    public static string DefaultSystemPrompt()
    {
        string body;
        try
        {
            // 优先用打包后的可写目录副本（ContentPaths.Root/docs），开发期回落仓库根。
            string p1 = Path.Combine(ContentPaths.Root, "docs", "语法PyAST.md");
            string p2 = Path.Combine(ContentPaths.Root, "..", "docs", "语法PyAST.md");
            string p3 = ContentPaths.Root;
            // 开发期 Root=game/，仓库根的 docs 在上一级；打包后可能与 exe 同级。
            string[] candidates =
            {
                p1,
                p2,
                // 逐级向上找（最多 3 层）。
                Path.Combine(Directory.GetParent(p3)?.FullName ?? p3, "docs", "语法PyAST.md"),
                Path.Combine(Directory.GetParent(Directory.GetParent(p3)?.FullName ?? p3)?.FullName ?? p3,
                             "docs", "语法PyAST.md"),
            };
            body = null;
            foreach (var c in candidates)
                if (File.Exists(c)) { body = File.ReadAllText(c, Encoding.UTF8); break; }
        }
        catch { body = null; }

        if (string.IsNullOrWhiteSpace(body))
            body = "（语法手册缺失：请把 docs/语法PyAST.md 放到程序目录旁）";

        return string.Join("\n", new[]
        {
            "你是同人卡牌引擎 Reshadow 的造卡助手。下面是 PyAST 规范语法手册全文，必须严格遵守其中的语法，",
            "禁止发明手册中不存在的触发词、动作指令或目标写法。",
            "",
            "输出约定：",
            "1. 只把 PyAST 代码放在 <ast></ast> 标签内输出，标签外不要写任何解释文字。",
            "2. 引用卡牌一律写 #卡号（如 #90011110），不要写卡名。",
            "3. 不要使用 markdown 代码围栏（```）。",
            "4. DIY 编辑器场景省略最外层 card 头，直接以 0 缩进写能力块。",
            "",
            "===== 语法手册 =====",
            body,
            "===== 手册结束 =====",
        });
    }

    /// 从回复中提取 PyAST 代码：优先 <ast></ast> 标签；
    public static string ExtractPyAstCode(string reply)
    {
        if (string.IsNullOrWhiteSpace(reply)) return "";

        // ① <ast> 标签（约定的主格式）
        var tag = Regex.Match(reply, @"<ast>([\s\S]*?)</ast>", RegexOptions.IgnoreCase);
        if (tag.Success)
        {
            var inner = tag.Groups[1].Value.Trim();
            // 有些模型会把代码再裹一层 ```，剥掉。
            var fence = Regex.Match(inner, @"```[a-zA-Z]*\r?\n([\s\S]*?)```");
            return fence.Success ? fence.Groups[1].Value.Trim() : inner;
        }

        // ② 兼容：普通代码围栏
        var tagged = Regex.Match(reply, @"```(?:pyast|python|ast|text)?\s*\r?\n([\s\S]*?)```");
        if (tagged.Success) return tagged.Groups[1].Value.Trim();

        // ③ 都没有：退回全文（模型偶尔直接吐裸代码）
        return reply.Trim();
    }

    /// 拉取模型列表（OpenAI 兼容 GET /v1/models）。
    public async Task<(bool Ok, List<string> Models, string Error)> FetchModelsAsync(
        CancellationToken ct = default)
    {
        try
        {
            string url = (Config.BaseUrl ?? "").TrimEnd('/') + "/models";
            using var req = new HttpRequestMessage(HttpMethod.Get, url);
            if (!string.IsNullOrWhiteSpace(Config.ApiKey))
                req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", Config.ApiKey);

            using var resp = await Http.SendAsync(req, ct);
            string json = await resp.Content.ReadAsStringAsync(ct);
            if (!resp.IsSuccessStatusCode)
                return (false, new List<string>(), "HTTP " + (int)resp.StatusCode + ": " + Clip(json, 200));

            using var doc = JsonDocument.Parse(json);
            var list = new List<string>();
            if (doc.RootElement.TryGetProperty("data", out var data))
                foreach (var m in data.EnumerateArray())
                    if (m.TryGetProperty("id", out var idEl))
                    {
                        var id = idEl.GetString();
                        if (!string.IsNullOrWhiteSpace(id)) list.Add(id);
                    }
            list.Sort(StringComparer.Ordinal);
            return (true, list, "");
        }
        catch (Exception ex)
        {
            return (false, new List<string>(), ex.Message);
        }
    }
}
```

### `src/Ui/Bridge/BattleSessionController.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.Ui.Bridge;

/// 战斗桌面的纯 C# 控制器（零 Godot 依赖，可在无头工程里直接单测）。
public sealed class BattleSessionController
{
    public GameSessionStore Store { get; }
    public BattleState State { get; }
    public MatchRunner Runner { get; }
    public GameSchema Schema => State.Schema;

    /// 我方玩家 id（本地视角）。
    public int MyPlayerId { get; }

    public BattleSessionController(GameSessionStore store, ConstructedDeck myDeck,
                                   ConstructedDeck foeDeck, int seed = 0,
                                   bool startInMulligan = false, int firstPlayer = 0)
    {
        Store = store ?? throw new ArgumentNullException(nameof(store));
        Store.Initialize();

        var pool = Store.GetPoolRuntime(myDeck.PoolId)
                   ?? throw new InvalidOperationException("找不到卡池：" + myDeck.PoolId);

        MyPlayerId = 0;

        State = pool.CreateBattleState(seed);
        Runner = new MatchRunner(State, State.Schema);

        // 关键：**不设** AutoChoicePolicy。
        // 只有 AI 对手的选择才走 ResolveAiPendingIfAny 自动消解。
        Runner.AutoChoicePolicy = null;

        // firstPlayer 由开局界面传入：0 = 我方先手，1 = 我方后手（AI 先手）。
        // 内核按 State.FirstPlayer 决定后手补偿，不再写死玩家 0 先手。
        Runner.StartWithConstructedDecks(pool, firstPlayer, myDeck, foeDeck ?? myDeck);

        if (startInMulligan)
            ResolveAiPendingIfAny();
        else
            ConfirmPlayerMulligan(Array.Empty<RuntimeEntity>());
    }


    // ---------------------------------------------------------------- 联机镜像

    /// 客机模式：把权威端下发的裁剪快照铺到本地 State 上。
    /// 注入 RemoteClient，统一拦截所有主动操作入口（176 号文档 二.1）。
    public ShadowverseFan.Ui.Net.RemoteBattleClient RemoteClient { get; set; }
    public bool IsRemote => RemoteClient != null;

    /// 远端权威端推过来的挂起选择（客机模式专用）。
    public PendingChoice RemotePendingChoice { get; private set; }
    public int RemotePendingChoiceSourceEntityId { get; private set; } = -1;
    public int RemotePendingChoiceSourceCardId { get; private set; } = 0;

    /// 当前生效的挂起选择：客机优先读远端快照带来的那一份。
    public PendingChoice EffectivePendingChoice => RemotePendingChoice ?? Runner.PendingChoice;

    /// 是否为真人联机对战（房主或客机）。真人对战下彻底禁用 AI 代选与自动换牌逻辑（178 号文档 2.1）。
    public bool IsPvpMatch { get; set; }

    /// 清空客机本地保存的远端挂起对象（乐观清理，避免弹窗重绘闪烁，178 号文档 2.2）。
    public void ClearRemotePendingChoice() => RemotePendingChoice = null;

    public MatchPhase? RemotePhase { get; private set; }
    public int? RemoteWinner { get; private set; }

    /// 上一包已应用的快照引用（幂等守卫用）。
    private ShadowverseFan.KernelV3.Net.NetStateSnapshot _lastAppliedSnap;
    private int _lastAppliedEventIndex = -1;
    private bool _hasAppliedOnce;

    public void ApplyRemoteSnapshot(ShadowverseFan.KernelV3.Net.NetStateSnapshot snap)
    {
        if (snap == null || State == null) return;

        // 幂等守卫：拦掉真正的重发包，但**绝不拦纯状态包**。
        // 正确条件：必须**携带非空增量事件**且起点游标与上一条有事件包相同，
        // 才是真正的重发包。EventStartIndex 只在有事件时才推进记录。
        if (ReferenceEquals(snap, _lastAppliedSnap)) return;
        if (_hasAppliedOnce
            && snap.NewEvents is { Count: > 0 }
            && snap.EventStartIndex >= 0
            && snap.EventStartIndex == _lastAppliedEventIndex)
        {
            return;
        }
        _lastAppliedSnap = snap;
        // 只有带事件的包才推进游标基准：纯状态包不推进，
        // 否则下一个真正的事件包会被误判成重复。
        if (snap.NewEvents is { Count: > 0 })
            _lastAppliedEventIndex = snap.EventStartIndex;
        _hasAppliedOnce = true;

        // 在清空旧的 Board/Hand 之前，拍下上一帧所有存活实体的快照索引，
        // 193 号文档 真凶二：这里还必须**保留活体本身**（不只是 Snapshot）。
        // 再叠加前端 _pendingLifeDelta 就会凭空多加一次伤害值。
        var prevLiveEntities = State.Players
            .SelectMany(pl => pl.Board.Concat(pl.Hand).Concat(pl.CrestArea)
                                .Append(pl.Leader).Where(x => x != null))
            .GroupBy(x => x.EntityId)
            .ToDictionary(g => g.Key, g => g.First());

        var prevEntities = prevLiveEntities.ToDictionary(kv => kv.Key, kv => EntityRef.From(kv.Value));

        // ★ 视角归一化：本地 UI 永远以 0 = 我方（屏幕下方）、1 = 敌方（屏幕上方）。
        // EntityId 一律保持原样 —— 客机上行 PlayCard(entityId) 仍旧精确命中。
        int me = snap.ViewerPlayerId is 0 or 1 ? snap.ViewerPlayerId : 0;
        int MapPid(int serverPid) => serverPid < 0 ? serverPid : (serverPid == me ? 0 : 1);

        // 映射先后手与当前活跃玩家（176 号文档 二.2）
        State.FirstPlayer = MapPid(snap.FirstPlayer);
        State.ActivePlayer = MapPid(snap.ActivePlayer);
        State.TurnNumber = snap.TurnNumber;

        // 终局状态同步（176 号文档 一.4）
        if (Enum.TryParse<MatchPhase>(snap.Phase, out var ph)) RemotePhase = ph;
        RemoteWinner = snap.Winner is 0 or 1 ? MapPid(snap.Winner) : snap.Winner;

        for (int serverPid = 0; serverPid < 2 && serverPid < snap.Players.Length; serverPid++)
        {
            var dto = snap.Players[serverPid];
            if (dto == null) continue;
            int localPid = MapPid(serverPid);
            var p = State.Players[localPid];

            p.Deck.Clear();
            p.Hand.Clear();
            p.Board.Clear();
            p.CrestArea.Clear();
            p.Cemetery.Clear();
            p.Banished.Clear();

            // 牌库只发张数：补等量的占位，让界面上的张数正确，
            // 但没有任何真实卡号可读。
            for (int i = 0; i < dto.DeckCount; i++) p.Deck.Add(PlaceholderEntity(localPid, ZoneRef.Deck));
            for (int i = 0; i < dto.CemeteryCount; i++) p.Cemetery.Add(PlaceholderEntity(localPid, ZoneRef.Cemetery));
            for (int i = 0; i < dto.BanishedCount; i++) p.Banished.Add(PlaceholderEntity(localPid, ZoneRef.Banished));

            // 193 号文档 BUG1 断链 A：主战者必须**原位更新**，不能 new 一个覆盖。
            // 原位覆写既保住引用，又避免每次快照重建一个主战者实体。
            if (dto.Leader != null)
            {
                if (p.Leader != null && p.Leader.Def != null)
                {
                    p.Leader.EntityId = dto.Leader.EntityId;
                    p.Leader.Life = dto.Leader.Life;
                    p.Leader.MaxLife = dto.Leader.MaxLife;
                    p.Leader.Attack = dto.Leader.Attack;
                    // 关键词与计数器也同步：护盾、狂乱这类状态全挂在上面，
                    // 只同步血量会让客机看不到这些状态变化。
                    if (dto.Leader.Keywords != null)
                    {
                        p.Leader.Keywords.Clear();
                        foreach (var kw in dto.Leader.Keywords)
                            if (!string.IsNullOrEmpty(kw)) p.Leader.Keywords.Add(State.Schema.Keyword(kw));
                    }
                    if (dto.Leader.Counters != null)
                    {
                        p.Leader.Counters.Clear();
                        foreach (var kv in dto.Leader.Counters)
                            if (!string.IsNullOrEmpty(kv.Key)) p.Leader.Counters[State.Schema.Counter(kv.Key)] = kv.Value;
                    }
                }
                else
                {
                    p.Leader = MaterializeEntity(dto.Leader, localPid, ZoneRef.Leader) ?? p.Leader;
                }
            }

            foreach (var e in dto.Board)
            {
                var made = MaterializeEntity(e, localPid, ZoneRef.Board, prevLiveEntities);
                if (made != null) p.Board.Add(made);
            }
            foreach (var e in dto.Crests)
            {
                var made = MaterializeEntity(e, localPid, ZoneRef.CrestArea, prevLiveEntities);
                if (made != null) p.CrestArea.Add(made);
            }
            foreach (var e in dto.Hand)
            {
                var made = MaterializeEntity(e, localPid, ZoneRef.Hand, prevLiveEntities);
                if (made != null) p.Hand.Add(made);
            }

            p.EpUnlocked = dto.EpUnlocked;
            p.SepUnlocked = dto.SepUnlocked;
            p.ManualEvolvedThisTurn = dto.ManualEvolvedThisTurn;
            p.UsedEarlyExtraPp = dto.UsedEarlyExtraPp;
            p.UsedLateExtraPp = dto.UsedLateExtraPp;
            p.UsedExtraPpThisTurn = dto.UsedExtraPpThisTurn;
            // 后手额外能量点独立槽位：不还原会让客机界面的可用 PP 与权威端不一致。
            p.BonusPp = dto.BonusPp;

            // 客机纯镜像写入，不走 WriteCounter 业务副作用（土印/线索召唤破坏、进化点覆写等，176 号文档 一.2）
            p.Counters.Clear();
            foreach (var kv in dto.Counters ?? new System.Collections.Generic.Dictionary<string, int>())
            {
                var key = State.Schema.Counter(kv.Key);
                p.Counters[key.Id] = kv.Value;
                if (kv.Key == "faith" && State.FindFaith(localPid) is { } faith)
                    faith.Counters[key] = kv.Value;
            }

            // 对局信息统计页签数据：使用与破坏历史还原（177 号文档 二.2）
            p.PlayedThisMatch.Clear();
            foreach (var cid in dto.PlayedCardIds ?? new List<int>())
                if (State.CardDefOf(cid) is { } cd) p.PlayedThisMatch.Add(cd);

            p.DestroyedThisMatch.Clear();
            foreach (var cid in dto.DestroyedCardIds ?? new List<int>())
                if (State.CardDefOf(cid) is { } cd)
                    p.DestroyedThisMatch.Add(new EntitySnapshot
                    {
                        CardId = cd.CardId, Def = cd, Name = cd.Name, Kind = cd.Kind, PlayerId = localPid,
                        Cost = cd.BaseCost, BaseCost = cd.BaseCost,
                        Attack = cd.BaseAttack, BaseAttack = cd.BaseAttack,
                        Life = cd.BaseLife, BaseLife = cd.BaseLife, MaxLife = cd.BaseLife,
                        Traits = cd.Traits ?? Array.Empty<SymbolId<TraitTag>>(),
                    });
        }

        // 双方区域都铺完之后**必须**重建活体索引（179 号文档 D1）。
        // 结果所有指向性法术永远被判成「场上无合法目标」，既不亮绿圈也打不出去。
        State.RebuildLiveIndexFromZones();

        // 还原挂起选择：客机打出一张需要选目标/选模式/发现的牌时，
        // 权威端把 Pending 发过来，不还原就永远弹不出选择框。
        if (snap.Pending != null)
        {
            RemotePendingChoiceSourceEntityId = snap.Pending.SourceEntityId;
            RemotePendingChoiceSourceCardId = snap.Pending.SourceCardId;
            System.Enum.TryParse<ChoiceKind>(snap.Pending.Kind, true, out var ck);
            RemotePendingChoice = new PendingChoice
            {
                ChoiceId = snap.Pending.ChoiceId,
                PlayerId = MapPid(snap.Pending.PlayerId),
                Kind = ck,
                MinSelect = snap.Pending.MinSelect,
                MaxSelect = snap.Pending.MaxSelect,
                CanCancel = snap.Pending.CanCancel,
                Prompt = snap.Pending.Prompt ?? "",
                Candidates = snap.Pending.Candidates ?? new System.Collections.Generic.List<int>(),
            };
        }
        else
        {
            RemotePendingChoice = null;
            RemotePendingChoiceSourceEntityId = -1;
            RemotePendingChoiceSourceCardId = 0;
        }

        // ---- 还原增量事件日志 ----
        // 超进化砸地在客机端全部瘫痪，只剩属性僵硬跳变。
        EntityRef? ResolveEventRef(int entityId, int cardId, int mappedPid, string zoneStr)
        {
            if (entityId < 0) return null;
            if (FindLiveRef(entityId) is { } live) return live;
            // 193 号文档 真凶二：优先从**已同步过伤害**的活体取快照。
            // 这里必须读它而不是残留快照，否则 DyingProxy 拿到的还是满血。
            if (prevLiveEntities.TryGetValue(entityId, out var prevEnt))
                return EntityRef.From(prevEnt);
            if (prevEntities.TryGetValue(entityId, out var prev)) return prev;
            var def = cardId > 0 ? State.CardDefOf(cardId) : null;
            if (def == null) return null;
            Enum.TryParse<ZoneRef>(zoneStr, out var z);
            return new EntityRef(entityId, 1, new EntitySnapshot
            {
                EntityId = entityId,
                CardId = cardId,
                Def = def,
                Name = def.Name,
                Kind = def.Kind,
                PlayerId = mappedPid,
                Zone = z == ZoneRef.None ? ZoneRef.Board : z,

                // 兜底分支必须给出基础身材。
                // 替身象棋血量变成 0，画面上就是一刀砍出个 0 血残影。
                Attack = def.BaseAttack,
                // Life 填 0 是有意的：它在本包里被打死了，真实血量本就 <= 0；
                // 前端的 _pendingLifeDelta 会在此基础上还原到受击前的数字。
                Life = 0,
                MaxLife = def.BaseLife,
            });
        }

        // 193 号文档 BUG1 清单 3：这里**不再**清空事件日志。
        // 表现为攻击时陈年 OnDamaged 诈尸、血量凭空 +1。

        if (snap.NewEvents != null && snap.NewEvents.Count > 0)
        {
            foreach (var ne in snap.NewEvents)
            {
                if (!Enum.TryParse<CoreEvent>(ne.Kind, out var kind)) continue;
                // 防范 ne.PlayerId == -1 导致 MapPid 返回 -1 越界崩溃（177 号文档 一.2）
                int rawPid = ne.PlayerId >= 0 ? ne.PlayerId : ne.SubjectPlayerId;
                int mappedPid = rawPid >= 0 ? MapPid(rawPid) : 0;
                int subjPid = ne.SubjectPlayerId >= 0 ? MapPid(ne.SubjectPlayerId) : mappedPid;

                // 193 号文档 真凶二：若事件主体在最新快照里已不存在（本次交战阵亡），
                // 必须把这次的伤害/治疗/身材变化同步到上一帧遗留的旧实体上。
                // 表现就是冲锋撞上去之前，敌方随从血量突然从 2 跳成 5。
                if (ne.SubjectEntityId >= 0
                    && FindLiveRef(ne.SubjectEntityId) is null
                    && prevLiveEntities.TryGetValue(ne.SubjectEntityId, out var deadEnt))
                {
                    if (kind == CoreEvent.OnDamaged)
                        deadEnt.Life -= ne.Amount;
                    else if (kind == CoreEvent.OnHealed)
                        deadEnt.Life = Math.Min(deadEnt.MaxLife, deadEnt.Life + ne.Amount);
                    else if (kind == CoreEvent.OnStatsModified)
                    {
                        deadEnt.Attack += ne.Amount;
                        deadEnt.Life += ne.SecondaryAmount;
                        deadEnt.MaxLife += ne.SecondaryAmount;
                    }
                }

                var subj = ResolveEventRef(ne.SubjectEntityId, ne.SubjectCardId, subjPid, ne.SubjectZone);
                var obj = ResolveEventRef(ne.ObjectEntityId, 0, 1 - subjPid, "");

                AbilityDef activatedAb = null;
                if (ne.AbilityIndex >= 0 && (subj?.Snapshot?.Def?.Abilities?.Count > ne.AbilityIndex))
                {
                    activatedAb = subj.Value.Snapshot.Def.Abilities[ne.AbilityIndex];
                }

                var vmEv = new VmEvent
                {
                    Kind = kind,
                    PlayerId = mappedPid,
                    Subject = subj,
                    Object = obj,
                    Amount = ne.Amount,
                    SecondaryAmount = ne.SecondaryAmount,
                    CounterName = ne.CounterName ?? "",
                    KnockedBackBySuperEvolve = ne.KnockedBackBySuperEvolve,
                    ActivatedAbility = activatedAb,
                };
                State.EventLog.Add(vmEv);
                State.AppendBattleLog(vmEv);
            }
        }

        // 客机全盘镜像刷新后作废合法动作缓存，保证按钮状态与手牌光圈实时准确（177 号深度走查 1）
        InvalidateLegalActions();
    }

    /// 按 EntityId 在双方的手牌/场上/主战者里找回活体引用。
    private EntityRef? FindLiveRef(int entityId)
    {
        if (entityId < 0) return null;
        foreach (var p in State.Players)
        {
            if (p == null) continue;
            var live = p.Board.FirstOrDefault(x => x.EntityId == entityId)
                    ?? p.Hand.FirstOrDefault(x => x.EntityId == entityId);
            if (live != null) return EntityRef.From(live);
            if (p.Leader != null && p.Leader.EntityId == entityId)
                return EntityRef.From(p.Leader);
        }
        return null;
    }

    /// 隐藏卡：没有卡号，用一张中性占位立绘撑住手牌张数。
    private RuntimeEntity PlaceholderEntity(int playerId, ZoneRef zone)
    {
        return new RuntimeEntity
        {
            EntityId = -9000 - playerId,
            EntrySerial = 0,
            Def = null,
            PlayerId = playerId,
            Zone = zone,
            Cost = 0,
            Attack = 0,
            Life = 1,
            MaxLife = 1,
        };
    }

    /// 上一帧的存活实体池。命中同 EntityId 时**原位复用**而不是 new，
    private RuntimeEntity MaterializeEntity(ShadowverseFan.KernelV3.Net.NetEntityDto d, int playerId, ZoneRef zone,
                                             System.Collections.Generic.Dictionary<int, RuntimeEntity> reusePool = null)
    {
        if (d == null) return null;
        if (d.IsHidden || d.CardId <= 0) return PlaceholderEntity(playerId, zone);

        var def = State.CardDefOf(d.CardId);
        // 结晶随从作为护符入场：卡种与原卡不同，必须切为 CrystallizeDef 并补齐母卡立绘与命名（177 号深度走查 2）
        if (def != null && d.Kind == nameof(CardKind.Amulet)
            && def.Kind != CardKind.Amulet && def.CrystallizeDef != null)
        {
            var cDef = def.CrystallizeDef;
            def = cDef.CardId > 0 ? cDef : new CardDef
            {
                CardId = def.CardId,
                ArtCardId = def.ArtCardId > 0 ? def.ArtCardId : def.CardId,
                Name = cDef.Name ?? def.Name,
                NameChs = !string.IsNullOrEmpty(cDef.NameChs) ? cDef.NameChs : def.NameChs,
                Kind = CardKind.Amulet,
                BaseCost = cDef.BaseCost,
                Abilities = cDef.Abilities,
                InnateKeywords = cDef.InnateKeywords,
                InnateCounters = cDef.InnateCounters,
                Traits = cDef.Traits ?? def.Traits,
                Clan = def.Clan,
            };
        }

        // 纹章/信仰溯源：按 d.IsFaith 区分，且当 sub == null 时用 hostDef 兜底构造而非丢弃（177 号深度走查 2）
        if (def == null && d.ArtCardId > 0)
        {
            var hostDef = State.CardDefOf(d.ArtCardId);
            if (hostDef != null)
            {
                var sub = d.IsFaith ? (hostDef.FaithDef ?? hostDef.CrestDef)
                                    : (hostDef.CrestDef ?? hostDef.FaithDef);
                def = new CardDef
                {
                    CardId = d.CardId,
                    ArtCardId = d.ArtCardId,
                    Name = sub?.Name ?? hostDef.Name,
                    NameChs = !string.IsNullOrEmpty(sub?.NameChs) ? sub.NameChs : hostDef.NameChs,
                    Kind = d.IsFaith ? CardKind.Faith : (sub?.Kind ?? CardKind.Crest),
                    BaseCost = sub?.BaseCost ?? 0,
                    Abilities = sub?.Abilities ?? Array.Empty<AbilityDef>(),
                    InnateKeywords = sub?.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>(),
                    InnateCounters = sub?.InnateCounters ?? new Dictionary<SymbolId<CounterTag>, int>(),
                    Traits = sub?.Traits ?? hostDef.Traits,
                    Clan = hostDef.Clan,
                };
                State.RegisterCard(def);
            }
        }
        if (def == null) return PlaceholderEntity(playerId, zone);

        // 195 号文档 致命缺陷 2：优先原位复用上一帧的同名实例。
        // EnsureDyingProxy 拿到满血 E_v1 再加 _pendingLifeDelta → 血量暴涨。
        RuntimeEntity e = null;
        if (reusePool != null && d.EntityId >= 0
            && reusePool.TryGetValue(d.EntityId, out var reused) && reused != null)
        {
            e = reused;
            e.EntrySerial = d.EntrySerial;
            e.Def = def;
            e.PlayerId = playerId;
            e.Zone = zone;
            e.Cost = d.Cost;
            e.Attack = d.Attack;
            e.Life = d.Life;
            e.MaxLife = d.MaxLife;
            e.IsEvolved = d.IsEvolved;
            e.IsSuperEvolved = d.IsSuperEvolved;
            e.IsSilenced = d.IsSilenced;
            e.IsRevealed = d.IsRevealed;
            e.EnteredTurn = d.EnteredTurn;
            e.AttacksThisTurn = d.AttacksThisTurn;
            e.AttackedThisTurn = d.AttackedThisTurn;
            e.EngagedThisTurn = d.EngagedThisTurn;
            e.FusedThisTurn = d.FusedThisTurn;
            e.IsFaith = d.IsFaith;
            // 集合类字段先清空，下面统一重填，避免旧关键词叠加。
            e.Keywords.Clear();
            e.KeywordValues.Clear();
            e.Traits.Clear();
            e.Counters.Clear();
        }
        else
        {
            e = new RuntimeEntity
            {
                EntityId = d.EntityId,
                EntrySerial = d.EntrySerial,
                Def = def,
                PlayerId = playerId,
                Zone = zone,
                Cost = d.Cost,
                Attack = d.Attack,
                Life = d.Life,
                MaxLife = d.MaxLife,
                IsEvolved = d.IsEvolved,
                IsSuperEvolved = d.IsSuperEvolved,
                IsSilenced = d.IsSilenced,
                IsRevealed = d.IsRevealed,
                EnteredTurn = d.EnteredTurn,
                AttacksThisTurn = d.AttacksThisTurn,
                AttackedThisTurn = d.AttackedThisTurn,
                EngagedThisTurn = d.EngagedThisTurn,
                FusedThisTurn = d.FusedThisTurn,
                IsFaith = d.IsFaith,
            };
        }

        // 关键词 / 兵种 / 计数器：快照里已经发过来了，不还原的话
        // 客机画面上看不到守护外框、必杀图标，也看不到护符的吟唱倒计时。
        foreach (var kw in d.Keywords ?? new System.Collections.Generic.List<string>())
            if (!string.IsNullOrEmpty(kw)) e.Keywords.Add(State.Schema.Keyword(kw));
        foreach (var kv in d.KeywordValues ?? new System.Collections.Generic.Dictionary<string, int>())
            if (!string.IsNullOrEmpty(kv.Key)) e.KeywordValues[State.Schema.Keyword(kv.Key)] = kv.Value;
        foreach (var tr in d.Traits ?? new System.Collections.Generic.List<string>())
            if (!string.IsNullOrEmpty(tr)) e.Traits.Add(State.Schema.Trait(tr));
        foreach (var kv in d.Counters ?? new System.Collections.Generic.Dictionary<string, int>())
            if (!string.IsNullOrEmpty(kv.Key)) e.Counters[State.Schema.Counter(kv.Key)] = kv.Value;

        return e;
    }

    // ---------------------------------------------------------------- 换牌

    public bool IsInMulligan => Runner.Phase == MatchPhase.Mulligan;

    /// 确认我方起手换牌，同时替 AI 对手换掉高费牌，然后正式进入第 1 回合。
    public void ConfirmPlayerMulligan(IReadOnlyList<RuntimeEntity> myReturningCards)
    {
        if (Runner.Phase != MatchPhase.Mulligan) return;

        if (myReturningCards != null && myReturningCards.Count > 0)
            Runner.Mulligan(MyPlayerId, myReturningCards);

        // 仅在单机 AI 模式下替对手换牌；真人对战绝不篡改对手手牌（178 号文档 2.1）
        if (!IsPvpMatch && !IsRemote)
        {
            int foeId = 1 - MyPlayerId;
            var foeReturn = Hand(foeId).Where(c => c.Cost >= 5).ToList();
            if (foeReturn.Count > 0)
                Runner.Mulligan(foeId, foeReturn);
        }

        Runner.ConfirmMulligan();
        ResolveAiPendingIfAny();
    }

    /// 若当前挂起的选择属于 AI 对手，自动替它完成；
    public void ResolveAiPendingIfAny()
    {
        if (IsPvpMatch || IsRemote) return; // 真人联机严禁 AI 接管对手的选择！（178 号文档 2.1）
        int guard = 0;
        while (Runner.IsWaitingForInput && Runner.PendingChoice != null)
        {
            if (Runner.PendingChoice.PlayerId == MyPlayerId) return;
            if (++guard > 200) break;

            var chosen = FirstLegalChoicePolicy.Instance.Select(State, Runner.PendingChoice);
            Runner.SubmitChoice(Runner.PendingChoice.ChoiceId, chosen);
        }
    }

    /// 当前挂起的 BranchModeNode（供 SelectMode 弹窗渲染每个选项的中文描述）。
    public BranchModeNode GetPendingBranchModeNode()
    {
        if (EffectivePendingChoice?.Kind != ChoiceKind.SelectMode) return null;

        // 客机模式：从权威端下发的 SourceCardId 里反查 BranchModeNode（176 号文档 一.5）
        if (RemotePendingChoice != null && RemotePendingChoiceSourceCardId > 0)
        {
            var cardDef = State.CardDefOf(RemotePendingChoiceSourceCardId);
            if (cardDef?.Abilities != null)
            {
                foreach (var ab in cardDef.Abilities)
                {
                    var found = FindBranchModeRecursive(ab.Body);
                    if (found != null) return found;
                }
            }
        }

        // 发动前预选阶段 VM 还没开始跑、没有任何帧，
        // 此时要从这张卡的 AST 里把那个 BranchModeNode 找回来。
        if (Runner.PreAction?.Subject != null)
        {
            // 必须按当前动作时机匹配触发器：否则打牌时会拿进化能力里的模式节点，
            // 进化时又可能拿不到（174 号文档 BUG4）。
            var kind = Runner.PreAction.ActionKind;
            foreach (var ab in Runner.PreAction.Subject.Def?.Abilities ??
                                new System.Collections.Generic.List<AbilityDef>())
            {
                if (ab?.Trigger == null || ab.Body == null) continue;
                bool match = kind switch
                {
                    PlayerActionKind.Evolve => ab.Trigger.Event == CoreEvent.OnEvolve,
                    // 手动超进化会同时触发 Evolve: 与 Super-Evolve: 两个头，
                    // 选项文字退化成空白占位符（175 号第二部分 4-4）。
                    PlayerActionKind.SuperEvolve => ab.Trigger.Event is CoreEvent.OnEvolve or CoreEvent.OnSuperEvolve,
                    PlayerActionKind.EngageAmulet => ab.Trigger.Event == CoreEvent.OnEngage,
                    _ => ab.Trigger.Event == CoreEvent.OnPlay,
                };
                if (!match) continue;
                // 经 MetaModeWeaver / InsteadWeaver 编织后，BranchModeNode 通常包在
                // ConditionalNode 的 Then/Else 里，必须递归查找。
                var found = FindBranchModeRecursive(ab.Body);
                if (found != null) return found;
            }
            return null;
        }

        var frames = Runner.Vm?.Frames;
        if (frames == null || frames.Count == 0) return null;
        var top = frames[^1];
        return top.Ip < top.Code.Count ? top.Code[top.Ip] as BranchModeNode : null;
    }

    private static BranchModeNode FindBranchModeRecursive(IReadOnlyList<EffectNode> nodes)
    {
        if (nodes == null) return null;
        foreach (var n in nodes)
        {
            if (n is BranchModeNode bm && bm.Kind == ModeDispatchKind.Choose) return bm;
            if (n is ConditionalNode c)
            {
                var r = FindBranchModeRecursive(c.Then) ?? FindBranchModeRecursive(c.Else);
                if (r != null) return r;
            }
        }
        return null;
    }

    /// 当前挂起选择的来源实体（弹窗左侧展示「是哪张卡发起的」）。
    // 客机模式下 Runner.PendingChoice 恒为 null，必须走 EffectivePendingChoice。
    public bool CanCancelPending => EffectivePendingChoice?.CanCancel == true;

    /// 取消发动前预选：客机模式清理本地 RemotePendingChoice 并向权威端发送网络取消指令（177 号文档 二.1）。
    public bool CancelPendingChoice()
    {
        if (IsRemote)
        {
            if (RemotePendingChoice == null || !RemotePendingChoice.CanCancel) return false;
            RemotePendingChoice = null;
            _ = RemoteClient?.CancelPending();
            return true;
        }
        return Runner.CancelPendingChoice();
    }

    public RuntimeEntity GetPendingSourceEntity()
    {
        // 客机模式：从权威端下发的 SourceEntityId / SourceCardId 提取来源（176 号文档 一.5）
        if (RemotePendingChoice != null)
        {
            if (RemotePendingChoiceSourceEntityId >= 0)
            {
                var ent = State.Players.SelectMany(p => p.Board.Concat(p.Hand).Concat(p.CrestArea).Append(p.Leader))
                                       .FirstOrDefault(e => e?.EntityId == RemotePendingChoiceSourceEntityId);
                if (ent != null) return ent;
            }
            if (RemotePendingChoiceSourceCardId > 0)
            {
                var def = State.CardDefOf(RemotePendingChoiceSourceCardId);
                if (def != null) return new RuntimeEntity { Def = def, EntityId = RemotePendingChoiceSourceEntityId };
            }
        }

        // 预选阶段 VM 还没有帧，来源就是 PreAction.Subject
        if (Runner.PreAction?.Subject != null) return Runner.PreAction.Subject;

        var frames = Runner.Vm?.Frames;
        if (frames == null || frames.Count == 0) return null;
        var srcRef = frames[^1].Scope?.Source;
        if (srcRef == null) return null;
        return State.GetLive(srcRef.Value.EntityId, srcRef.Value.EntrySerial);
    }

    /// 推进 AI 对手回合一步（UI 定时器每 0.35s 调一次，让玩家看清对手在做什么）。
    public bool StepOpponentTurn()
    {
        ResolveAiPendingIfAny();
        if (IsFinished || IsMyTurn || IsWaitingForInput) return false;

        var actions = Runner.GetLegalActions();
        if (actions.Count == 0)
        {
            Runner.EndTurn();
            ResolveAiPendingIfAny();
            return false;
        }

        // 优先级：额外PP → 出牌 → 进化 → 启动护符 → 攻击 → 结束回合
        var pick = actions.FirstOrDefault(a => a.Kind == PlayerActionKind.UseExtraPp)
                ?? actions.FirstOrDefault(a => a.Kind == PlayerActionKind.PlayCard)
                ?? actions.FirstOrDefault(a => a.Kind is PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve)
                ?? actions.FirstOrDefault(a => a.Kind == PlayerActionKind.EngageAmulet)
                ?? actions.FirstOrDefault(a => a.Kind == PlayerActionKind.Attack)
                ?? actions.FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);

        if (pick == null) return false;
        Runner.Execute(pick);
        ResolveAiPendingIfAny();
        return true;
    }

    // ---------------------------------------------------------------- 回合状态

    public bool IsMyTurn => State.ActivePlayer == MyPlayerId;
    // 客机模式本地不跑 VM，Runner 里永远不是「等待输入」；
    // 真正在等选目标是权威端，靠远端快照的 Pending 体现。
    public bool IsWaitingForInput => RemotePendingChoice != null || Runner.IsWaitingForInput;
    public bool IsFinished => (RemotePhase ?? Runner.Phase) == MatchPhase.Finished;
    public int Winner => RemoteWinner ?? Runner.Winner();

    // ---------------------------------------------------------------- 计数读取

    public int ReadCounter(int playerId, string counterName)
    {
        if (string.IsNullOrEmpty(counterName)) return 0;
        try
        {
            var key = Schema.Counter(counterName);
            // 必须走 BattleState.ReadCounter，不能直接查字典：
            // 那里有进化/超进化解锁守卫，未解锁时恒读 0。
            return State.ReadCounter(playerId, key);
        }
        catch
        {
            return 0;
        }
    }

    public IReadOnlyList<RuntimeEntity> Hand(int playerId)
        => State.EnumerateZone(ZoneRef.Hand, playerId).ToList();

    public IReadOnlyList<RuntimeEntity> Board(int playerId)
        => State.EnumerateZone(ZoneRef.Board, playerId).ToList();

    public IReadOnlyList<RuntimeEntity> Crests(int playerId)
        => State.EnumerateZone(ZoneRef.CrestArea, playerId).ToList();

    public RuntimeEntity Leader(int playerId) => State.Players[playerId].Leader;

    // ---------------------------------------------------------------- 手牌

    public bool TryPlayCard(RuntimeEntity card, out string reason)
    {
        reason = "";
        if (card == null) { reason = "卡不存在"; return false; }
        if (IsRemote) { _ = RemoteClient.PlayCard(card.EntityId); return true; }
        if (!Runner.PlayCard(card))
        {
            reason = "无法打出（费用不足、时机不对或该卡不可用）";
            return false;
        }
        InvalidateLegalActions();
        ResolveAiPendingIfAny();
        return true;
    }

    public bool CanPlayCard(RuntimeEntity card)
    {
        if (card == null) return false;
        if (!IsMyTurn || IsWaitingForInput) return false;
        return GetLegalActionsCached().Any(a =>
            a.Kind == PlayerActionKind.PlayCard && a.Subject?.EntityId == card.EntityId);
    }

    // ---------------------------------------------------------------- 攻击

    public bool TryAttack(RuntimeEntity attacker, RuntimeEntity defender, out string reason)
    {
        reason = "";
        if (attacker == null || defender == null) { reason = "目标无效"; return false; }
        if (IsRemote) { _ = RemoteClient.Attack(attacker.EntityId, defender.EntityId); return true; }
        // Attack 是 void：先确认「这一对 (attacker, defender) 在合法动作里」，
        // 再调用。否则调用会被内部守卫静默吞掉，UI 却以为打出去了。
        bool legal = GetLegalActionsCached().Any(a =>
            a.Kind == PlayerActionKind.Attack
            && a.Subject?.EntityId == attacker.EntityId
            && a.Target?.EntityId == defender.EntityId);

        if (!legal)
        {
            reason = "无法攻击（未就绪、目标不合法或非我方回合）";
            return false;
        }

        Runner.Attack(attacker, defender);
        ResolveAiPendingIfAny();
        return true;
    }

    /// 该随从本回合能否攻击（决定是否画绿/黄光环）。
    public bool CanAttackWith(RuntimeEntity unit)
    {
        if (unit == null) return false;
        if (!IsMyTurn || IsWaitingForInput) return false;
        return GetLegalActionsCached().Any(a =>
            a.Kind == PlayerActionKind.Attack && a.Subject?.EntityId == unit.EntityId);
    }

    /// 当前合法攻击目标集合（用于拖拽时点亮红色锁定圈）。
    public HashSet<long> LegalAttackTargets(RuntimeEntity attacker)
    {
        var set = new HashSet<long>();
        if (attacker == null) return set;
        foreach (var a in GetLegalActionsCached())
        {
            if (a.Kind != PlayerActionKind.Attack) continue;
            if (a.Subject?.EntityId != attacker.EntityId) continue;
            if (a.Target != null) set.Add(a.Target.EntityId);
        }
        return set;
    }

    // ---------------------------------------------------------------- 进化 / 超进化

    public bool CanEvolveUnit(RuntimeEntity e)
        => e != null && e.Zone == ZoneRef.Board
           && !e.IsEvolved && !e.IsSuperEvolved
           && GetLegalActionsCached().Any(a =>
                a.Kind == PlayerActionKind.Evolve && a.Subject?.EntityId == e.EntityId);

    public bool CanSuperEvolveUnit(RuntimeEntity e)
        => e != null && e.Zone == ZoneRef.Board
           && !e.IsEvolved && !e.IsSuperEvolved
           && GetLegalActionsCached().Any(a =>
                a.Kind == PlayerActionKind.SuperEvolve && a.Subject?.EntityId == e.EntityId);

    public bool TryEvolve(RuntimeEntity e, bool super)
    {
        if (e == null) return false;
        if (IsRemote) { _ = RemoteClient.Evolve(e.EntityId, super); return true; }
        bool ok = Runner.Evolve(e, super);
        if (ok) { InvalidateLegalActions(); ResolveAiPendingIfAny(); }
        return ok;
    }

    // ---------------------------------------------------------------- 启动 / 融合

    public bool CanEngageUnit(RuntimeEntity e, out int cost)
    {
        cost = 0;
        if (e == null || e.Zone != ZoneRef.Board) return false;
        Runner.Turns.CanEngageAmulet(MyPlayerId, e, out cost);
        return GetLegalActionsCached().Any(a =>
            a.Kind == PlayerActionKind.EngageAmulet && a.Subject?.EntityId == e.EntityId);
    }

    public bool TryEngage(RuntimeEntity e)
    {
        if (e == null) return false;
        if (IsRemote) { _ = RemoteClient.EngageAmulet(e.EntityId); return true; }
        bool ok = Runner.EngageAmulet(e);
        if (ok) { InvalidateLegalActions(); ResolveAiPendingIfAny(); }
        return ok;
    }

    public bool CanStartFuse(RuntimeEntity card)
    {
        if (card == null || card.Zone != ZoneRef.Hand) return false;
        return GetLegalActionsCached().Any(a =>
            a.Kind == PlayerActionKind.FuseCards && a.Subject?.EntityId == card.EntityId);
    }

    // ---- 融合选材模式（状态保存在控制器里，UI 只读） ----
    public bool IsInFuseMode { get; private set; }
    public RuntimeEntity FuseBaseCard { get; private set; }
    public List<RuntimeEntity> SelectedFuseMaterials { get; } = new();

    public void StartFuseMode(RuntimeEntity baseCard)
    {
        if (!CanStartFuse(baseCard)) return;
        IsInFuseMode = true;
        FuseBaseCard = baseCard;
        SelectedFuseMaterials.Clear();
    }

    public bool CanUseAsFuseMaterial(RuntimeEntity mat)
    {
        if (!IsInFuseMode || FuseBaseCard == null || mat == null) return false;
        if (mat.Zone != ZoneRef.Hand || ReferenceEquals(mat, FuseBaseCard)) return false;
        return Runner.Turns.CanFuseCards(MyPlayerId, FuseBaseCard, new[] { mat }, out _);
    }

    public void ToggleFuseMaterial(RuntimeEntity mat)
    {
        if (!CanUseAsFuseMaterial(mat)) return;
        if (SelectedFuseMaterials.Any(m => m.EntityId == mat.EntityId))
            SelectedFuseMaterials.RemoveAll(m => m.EntityId == mat.EntityId);
        else
            SelectedFuseMaterials.Add(mat);
    }

    public bool ConfirmFuse()
    {
        if (!IsInFuseMode || FuseBaseCard == null || SelectedFuseMaterials.Count == 0) return false;
        if (IsRemote)
        {
            _ = RemoteClient.Fuse(FuseBaseCard.EntityId, SelectedFuseMaterials.Select(m => m.EntityId));
            CancelFuseMode();
            return true;
        }
        bool ok = Runner.FuseCards(FuseBaseCard, SelectedFuseMaterials.ToList());
        if (ok) { CancelFuseMode(); ResolveAiPendingIfAny(); }
        return ok;
    }

    public void CancelFuseMode()
    {
        IsInFuseMode = false;
        FuseBaseCard = null;
        SelectedFuseMaterials.Clear();
    }

    // ---------------------------------------------------------------- 回合推进

    public void EndTurn()
    {
        if (IsWaitingForInput) return;

        // 只能结束自己的回合。
        // 表现出来就是玩家能替 AI 结束它的回合。
        if (!IsMyTurn) return;

        Runner.EndTurn();
        ResolveAiPendingIfAny();
    }

    // ---------------------------------------------------------------- 规则求值缓存

    private List<PlayerAction> _cachedLegalActions;
    private int _cachedEventCount = -1;
    private int _cachedTurn = -1;
    private int _cachedActivePlayer = -1;
    private int _cachedPp = -1;

    /// 带版本脏标记的合法动作查询。
    private List<PlayerAction> GetLegalActionsCached()
    {
        int evCnt = State.EventLog.Count;
        int turn = State.TurnNumber;
        int ap = State.ActivePlayer;
        int pp = ReadCounter(ap, "pp");

        if (_cachedLegalActions == null
            || _cachedEventCount != evCnt
            || _cachedTurn != turn
            || _cachedActivePlayer != ap
            || _cachedPp != pp
            || Runner.IsWaitingForInput)
        {
            _cachedLegalActions = Runner.GetLegalActions();
            _cachedEventCount = evCnt;
            _cachedTurn = turn;
            _cachedActivePlayer = ap;
            _cachedPp = pp;
        }
        return _cachedLegalActions;
    }

    /// 动作已执行：立刻作废缓存，避免读到上一帧的旧结论。
    private void InvalidateLegalActions() => _cachedLegalActions = null;

    public bool CanUseExtraPp()
        => GetLegalActionsCached().Any(a => a.Kind == PlayerActionKind.UseExtraPp);

    public bool TryUseExtraPp()
    {
        if (IsRemote) { _ = RemoteClient?.UseExtraPp(); return true; }
        bool ok = Runner.UseExtraPp();
        if (ok) { InvalidateLegalActions(); ResolveAiPendingIfAny(); }
        return ok;
    }

    // ---------------------------------------------------------------- Extra PP

    /// 该玩家是否是后手（只有后手才有 Extra PP 框）。
    /// 注意 State.FirstPlayer 是 int（玩家 id），不是 PlayerState 对象 ——
    /// 早先拿它跟 PlayerState 比 Equals，永远不等，于是两边都被判成后手。
    public bool IsSecondPlayer(int playerId)
        => playerId != State.FirstPlayer;

    /// 后手的 Extra PP 当前是否处于「耀金可用态」。
    public bool IsExtraPpAvailableInPhase(int playerId)
    {
        if (!State.Rules.EnableExtraPpForSecondPlayer) return false;
        if (!IsSecondPlayer(playerId)) return false;

        var p = State.Players[playerId];
        if (p.UsedExtraPpThisTurn) return false;
        bool early = State.TurnNumber <= State.Rules.ExtraPpEarlyPhaseLastTurn;
        return early ? !p.UsedEarlyExtraPp : !p.UsedLateExtraPp;
    }

    // ---------------------------------------------------------------- 拖拽判定

    /// 手牌区上沿：松手位置高于这条线才算「拖到战场」。
    /// 真正的判定必须用 HandZoneTopYFor(视口高) —— 手牌区锚在窗口底部，
    /// 判定线也必须跟着走。窗口拉到 1080 时手牌在 Y≈950，
    public const float HandZoneTopY = 500f;

    /// 出牌判定线距窗口底部的恒定距离（720 - 500 = 220）。
    public const float HandZoneBottomGap = 220f;

    /// 按实际视口高度算出的出牌判定线。
    public static float HandZoneTopYFor(float viewportHeight)
        => viewportHeight > 0f ? viewportHeight - HandZoneBottomGap : HandZoneTopY;

    /// 拖拽松手时是否应当打出这张牌。
    public static bool ShouldPlayOnRelease(float releaseGlobalY, bool isDraggingCard)
        => isDraggingCard && releaseGlobalY < HandZoneTopY;

    /// 攻击松手时该打谁：先判主战者，再判随从。
    public RuntimeEntity ResolveAttackTarget(
        RuntimeEntity attacker,
        (Rect2Like rect, RuntimeEntity entity)[] candidates,
        float releaseX, float releaseY)
    {
        if (attacker == null) return null;
        var legal = LegalAttackTargets(attacker);

        foreach (var (rect, entity) in candidates)
        {
            if (entity == null) continue;
            if (!legal.Contains(entity.EntityId)) continue;
            if (releaseX >= rect.X && releaseX <= rect.X + rect.W
                && releaseY >= rect.Y && releaseY <= rect.Y + rect.H)
                return entity;
        }
        return null;
    }

    // ---------------------------------------------------------------- 挂起选择

    public bool HasPendingChoice => Runner.IsWaitingForInput;

    public void SubmitChoice(int choiceId, params int[] selected)
    {
        Runner.SubmitChoice(choiceId, selected);
        // 玩家做完选择后，若接下来轮到 AI 的选择就替它消解；
        // 若又轮到我方则保持挂起继续等 UI。
        ResolveAiPendingIfAny();
    }
}

/// 卡面上的能力类型标记（由「红色书页 / 绿色旗子 / 空」三态驱动）。
public enum UnitAbilityBadge
{
    /// 无谢幕曲也无时机能力 —— 底部留空，不画图标。
    None,
    /// 有谢幕曲（Last Words）—— 红色书页图标。
    LastWords,
    /// 有时机能力（在 XX 时）—— 绿色旗帜图标。
    Triggered,
}

/// 从 CardDef 判定该显示哪种底部标记。
public static class UnitAbilityBadgeResolver
{
    public static UnitAbilityBadge Resolve(CardDef def)
    {
        if (def?.Abilities == null || def.Abilities.Count == 0) return UnitAbilityBadge.None;

        bool hasLastWords = false;
        bool hasTriggered = false;

        foreach (var ab in def.Abilities)
        {
            if (ab?.Trigger == null) continue;
            var ev = ab.Trigger.Event;

            // (1) 谢幕曲 -> 红色书页
            if (ev == CoreEvent.OnDestroy)
            {
                hasLastWords = true;
                continue;
            }

            // (2) 明确排除：这些不是「在场上持续监听的时机能力」。
            //     把这几类画成绿旗，会让每张普通随从底部都亮一个图标。
            if (ev is CoreEvent.OnPlay or CoreEvent.PassiveAura
                   or CoreEvent.OnEngage or CoreEvent.BattleStart)
                continue;

            // (3) 手动进化冒号头也即时结算，不常驻监听
            if ((ev is CoreEvent.OnEvolve or CoreEvent.OnSuperEvolve) && ab.Trigger.ManualEvolveOnly)
                continue;

            // (4) 必须在场上才监听的才算
            if (ab.Trigger.ActiveZone != ActiveZoneScope.Board)
                continue;

            hasTriggered = true;
        }

        if (hasLastWords) return UnitAbilityBadge.LastWords;
        if (hasTriggered) return UnitAbilityBadge.Triggered;
        return UnitAbilityBadge.None;
    }

    /// 该能力是否会在触发时发出一圈光效（时机能力）。
    public static bool FlashesOnTrigger(UnitAbilityBadge badge)
        => badge == UnitAbilityBadge.Triggered;
}

/// 与 Godot.Rect2 字段兼容的最小矩形（避免 Bridge 层引用 Godot）。
public readonly struct Rect2Like
{
    public readonly float X, Y, W, H;
    public Rect2Like(float x, float y, float w, float h) { X = x; Y = y; W = w; H = h; }
}
```

### `src/Ui/Bridge/ClanDependencyScanner.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.Ui.Bridge;

/// ============================================================================
/// 从卡池删掉一个职业之前必须知道有没有卡在用它 —— 否则删完那一瞬看不出异常，
/// ============================================================================
public static class ClanDependencyScanner
{
    /// 返回依赖该职业的卡牌显示名列表；空列表表示可以安全删除。
    public static List<string> FindCardsDependingOnClan(CardPoolRuntime rt, string clanName)
    {
        var dependents = new List<string>();
        if (rt == null || string.IsNullOrWhiteSpace(clanName)) return dependents;

        foreach (var card in rt.AllCards.Values)
        {
            bool hit =
                // 第 1 层：卡头职业归属
                (card.Clan.IsValid && string.Equals(card.Clan.Name, clanName, StringComparison.OrdinalIgnoreCase))
                // 第 2 层：构筑期修正引用
                || (card.DeckModifiers != null && card.DeckModifiers.Any(dm =>
                        dm != null && dm.Kind == DeckModKind.AllowSpecificClan &&
                        string.Equals(dm.TargetClan, clanName, StringComparison.OrdinalIgnoreCase)))
                // 第 3 层：AST 效果树
                || MentionsInCard(card, clanName);

            if (hit) dependents.Add("《" + DeckEditorViewModel.DisplayName(card) + "》(#" + card.CardId + ")");
        }
        return dependents;
    }

    private static bool MentionsInCard(CardDef card, string clanName)
    {
        bool AnyAbilities(IReadOnlyList<AbilityDef> abs)
        {
            if (abs == null) return false;
            foreach (var ab in abs)
            {
                if (ab == null) continue;
                if (MentionsBool(ab.Condition, clanName)) return true;
                if (ab.Body != null && ab.Body.Any(n => MentionsNode(n, clanName))) return true;
            }
            return false;
        }

        return AnyAbilities(card.Abilities)
            || AnyAbilities(card.AccelerateDef?.Abilities)
            || AnyAbilities(card.CrystallizeDef?.Abilities)
            || AnyAbilities(card.CrestDef?.Abilities)
            || AnyAbilities(card.FaithDef?.Abilities);
    }

    private static bool MentionsBool(BoolExpr e, string clanName)
    {
        if (e == null) return false;
        switch (e)
        {
            case HasClanExpr hc:
                if (hc.Clan.IsValid && string.Equals(hc.Clan.Name, clanName, StringComparison.OrdinalIgnoreCase)) return true;
                if (hc.Clans != null && hc.Clans.Any(c =>
                        c.IsValid && string.Equals(c.Name, clanName, StringComparison.OrdinalIgnoreCase))) return true;
                return false;
            case AndExpr a: return a.Items != null && a.Items.Any(x => MentionsBool(x, clanName));
            case OrExpr o: return o.Items != null && o.Items.Any(x => MentionsBool(x, clanName));
            case NotExpr n: return MentionsBool(n.Inner, clanName);
            case ExistsExpr ex: return MentionsBool(ex.Target?.Where, clanName);
            default: return false;
        }
    }

    private static bool MentionsNode(EffectNode node, string clanName)
    {
        if (node == null) return false;
        if (MentionsBool(node.If, clanName)) return true;
        switch (node)
        {
            case SelectTargetNode s: return MentionsBool(s.Target?.Where, clanName);
            case DealDamageNode d: return MentionsBool(d.Target?.Where, clanName);
            case RestoreLifeNode r: return MentionsBool(r.Target?.Where, clanName);
            case ModifyStatsNode m: return MentionsBool(m.Target?.Where, clanName);
            case MoveZoneNode mv: return MentionsBool(mv.Target?.Where, clanName);
            case SpawnCardNode sp: return MentionsBool(sp.CopyFrom?.Where, clanName);
            case ModifyKeywordNode mk: return MentionsBool(mk.Target?.Where, clanName);
            case ConditionalNode c:
                return MentionsBool(c.Condition, clanName)
                       || (c.Then != null && c.Then.Any(x => MentionsNode(x, clanName)))
                       || (c.Else != null && c.Else.Any(x => MentionsNode(x, clanName)));
            case LoopNode l:
                return MentionsBool(l.Collection?.Where, clanName)
                       || MentionsBool(l.Until, clanName)
                       || (l.Body != null && l.Body.Any(x => MentionsNode(x, clanName)));
            case BranchModeNode bm:
                return bm.Options != null && bm.Options.Any(opt => opt != null && opt.Any(x => MentionsNode(x, clanName)));
            default: return false;
        }
    }
}
```

### `src/Ui/Bridge/DeckEditorViewModel.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Lang;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.Ui.Bridge;

/// 卡组构筑工作台的纯 C# 视图模型。
/// 铁律：构筑是否合法、能带几张、能混哪些职业，
public sealed class DeckEditorViewModel
{
    private readonly GameSessionStore _store;

    public ConstructedDeck WorkingDeck { get; private set; }
    public CardPool CurrentPool { get; private set; }
    public EffectiveDeckProfile CurrentProfile { get; private set; }

    // ---- 筛选状态 ----
    public string ActiveClanFilter { get; set; } = "SELF_NEUTRAL";
    public int? ActiveCostFilter { get; set; }
    public CardKind? ActiveKindFilter { get; set; }
    public bool OnlyDeckModCards { get; set; }
    public string SearchQuery { get; set; } = "";

    // ---- 牌组编辑器的完整筛选项 ----
    public int? ActiveAtkFilter { get; set; }
    public int? ActiveLifeFilter { get; set; }
    public string ActiveTraitFilter { get; set; }     // 兵种
    public string ActiveKeywordFilter { get; set; }   // 关键词
    public int? ActiveRarityFilter { get; set; }      // 稀有度（CardDef.Rarity 是 int）
    public string ActivePackFilter { get; set; }      // 卡包
    public int? ActiveCardIdFilter { get; set; }      // 卡牌 ID 精确匹配

    public event Action OnStateChanged;

    public DeckEditorViewModel(GameSessionStore store, ConstructedDeck deck)
    {
        _store = store ?? throw new ArgumentNullException(nameof(store));
        WorkingDeck = deck ?? throw new ArgumentNullException(nameof(deck));
        CurrentPool = _store.GetPoolView(deck.PoolId);
        RecalculateProfile();
    }

    public int TotalCardCount => WorkingDeck.Cards.Sum(c => c.count);

    public int GetCopyCount(int cardId)
    {
        foreach (var c in WorkingDeck.Cards)
            if (c.cardId == cardId) return c.count;
        return 0;
    }

    /// 某张卡在当前动态规则下的同名投入上限。
    public int GetMaxLimitForCard(int cardId)
        => CurrentProfile.CardSpecificCopyLimits.TryGetValue(cardId, out int custom)
           ? custom
           : CurrentProfile.DefaultMaxCopiesPerCard;

    /// 尝试投入 1 张卡。
    /// 所以判定上限时必须**先试探性加入、用新规则算一遍、不合规再回滚**。
    public bool TryAddCard(int cardId, out string reason)
    {
        reason = "";
        var def = CurrentPool.Catalog.TryGetCard(cardId);
        if (def == null) { reason = "未找到卡牌定义"; return false; }

        int cur = GetCopyCount(cardId);
        SetCopyCountInternal(cardId, cur + 1);

        var trialProfile = DeckRuleResolver.ResolveAndValidate(WorkingDeck, CurrentPool);

        int allowedLimit = trialProfile.CardSpecificCopyLimits.TryGetValue(cardId, out int sp)
            ? sp : trialProfile.DefaultMaxCopiesPerCard;

        if (cur + 1 > allowedLimit)
        {
            SetCopyCountInternal(cardId, cur);
            reason = $"《{DisplayName(def)}》最多只能投入 {allowedLimit} 张";
            return false;
        }

        if (!trialProfile.AllowCrossCraft && def.Clan.IsValid
            && !trialProfile.AllowedClans.Contains(def.Clan.Name))
        {
            SetCopyCountInternal(cardId, cur);
            reason = $"当前牌组不允许投入【{SvWbClanName.Of(def.Clan.Name)}】职业卡";
            return false;
        }

        CurrentProfile = trialProfile;
        OnStateChanged?.Invoke();
        return true;
    }

    /// 批量修改期间抑制 OnStateChanged。
    /// 批量操作必须只在结束时通知一次。
    private bool _suppressNotify;

    public void RemoveCard(int cardId)
    {
        int cur = GetCopyCount(cardId);
        if (cur <= 0) return;
        SetCopyCountInternal(cardId, cur - 1);
        RecalculateProfile();
        if (!_suppressNotify) OnStateChanged?.Invoke();
    }

    /// 清空整副牌组：一次性移除，只通知一次。
    public void ClearAll()
    {
        bool prev = _suppressNotify;
        _suppressNotify = true;
        try
        {
            // 先把卡号快照下来：SetCopyCountInternal 会改写 Cards 列表。
            foreach (var (cid, _) in WorkingDeck.Cards.ToList())
            {
                int n = GetCopyCount(cid);
                for (int i = 0; i < n; i++) RemoveCard(cid);
            }
        }
        finally
        {
            _suppressNotify = prev;
        }

        RecalculateProfile();
        OnStateChanged?.Invoke();
    }

    public void ToggleChosenExtraClan(string clanName)
    {
        if (string.IsNullOrWhiteSpace(clanName)) return;
        bool has = WorkingDeck.ChosenExtraClans
            .Any(c => string.Equals(c, clanName, StringComparison.OrdinalIgnoreCase));
        if (has)
            WorkingDeck.ChosenExtraClans.RemoveAll(
                c => string.Equals(c, clanName, StringComparison.OrdinalIgnoreCase));
        else if (WorkingDeck.ChosenExtraClans.Count < CurrentProfile.AllowedChosenClanSlots)
            WorkingDeck.ChosenExtraClans.Add(clanName);

        RecalculateProfile();
        OnStateChanged?.Invoke();
    }

    /// 经过当前筛选器过滤后的可收藏卡列表。

    /// 卡牌是否持有某关键词。
    private static bool CardHasKeyword(CardDef c, string keyword)
    {
        if (c.InnateKeywords != null &&
            c.InnateKeywords.Any(k => string.Equals(k.Name, keyword, StringComparison.OrdinalIgnoreCase)))
            return true;

        foreach (var ab in c.Abilities ?? new System.Collections.Generic.List<AbilityDef>())
        {
            if (ab?.Body == null) continue;
            foreach (var n in ab.Body)
                if (n is ModifyKeywordNode mk &&
                    string.Equals(mk.Keyword.Name, keyword, StringComparison.OrdinalIgnoreCase))
                    return true;
        }
        return false;
    }

    public List<CardDef> GetFilteredPoolCards()
    {
        IEnumerable<CardDef> query = CurrentPool.EnumerateCollectibleCards();

        if (ActiveClanFilter == "SELF_NEUTRAL")
        {
            // 本职业 + 中立 + 构筑卡解锁的合法副职业
            var allowed = CurrentProfile?.AllowedClans;
            query = query.Where(c =>
                !c.Clan.IsValid
                || string.Equals(c.Clan.Name, "中立", StringComparison.OrdinalIgnoreCase)
                || string.Equals(c.Clan.Name, WorkingDeck.LeaderClan, StringComparison.OrdinalIgnoreCase)
                || (allowed != null && allowed.Contains(c.Clan.Name)));
        }
        else if (ActiveClanFilter == "SELF")
            query = query.Where(c => string.Equals(c.Clan.Name, WorkingDeck.LeaderClan,
                                                   StringComparison.OrdinalIgnoreCase));
        else if (ActiveClanFilter != "ALL")
            query = query.Where(c => string.Equals(c.Clan.Name, ActiveClanFilter,
                                                   StringComparison.OrdinalIgnoreCase));

        if (ActiveCostFilter.HasValue)
        {
            int cf = ActiveCostFilter.Value;
            query = cf >= 8
                ? query.Where(c => c.BaseCost >= 8)
                : query.Where(c => c.BaseCost == cf);
        }

        if (ActiveKindFilter.HasValue)
            query = query.Where(c => c.Kind == ActiveKindFilter.Value);
        if (OnlyDeckModCards)
            query = query.Where(c => c.DeckModifiers != null && c.DeckModifiers.Count > 0);

        if (ActiveCardIdFilter.HasValue)
            query = query.Where(c => c.CardId == ActiveCardIdFilter.Value);

        if (!string.IsNullOrWhiteSpace(ActiveTraitFilter))
            query = query.Where(c => c.Traits != null &&
                c.Traits.Any(t => string.Equals(t.Name, ActiveTraitFilter, StringComparison.OrdinalIgnoreCase)));

        if (!string.IsNullOrWhiteSpace(ActiveKeywordFilter))
            query = query.Where(c => CardHasKeyword(c, ActiveKeywordFilter));

        if (ActiveRarityFilter.HasValue)
            query = query.Where(c => c.Rarity == ActiveRarityFilter.Value);

        if (!string.IsNullOrWhiteSpace(ActivePackFilter))
            query = query.Where(c => string.Equals(c.PackId, ActivePackFilter, StringComparison.OrdinalIgnoreCase));

        if (ActiveAtkFilter.HasValue)
        {
            int af = ActiveAtkFilter.Value;
            query = query.Where(c => af >= 8 ? c.BaseAttack >= 8 : c.BaseAttack == af);
        }

        if (ActiveLifeFilter.HasValue)
        {
            int lf = ActiveLifeFilter.Value;
            query = query.Where(c => lf >= 8 ? c.BaseLife >= 8 : c.BaseLife == lf);
        }

        if (!string.IsNullOrWhiteSpace(SearchQuery))
        {
            string kw = SearchQuery.Trim();
            query = query.Where(c =>
                (c.NameChs != null && c.NameChs.Contains(kw, StringComparison.OrdinalIgnoreCase)) ||
                (c.Name != null && c.Name.Contains(kw, StringComparison.OrdinalIgnoreCase)) ||
                _store.CardPrinter.PrintCard(c).Contains(kw, StringComparison.OrdinalIgnoreCase));
        }

        return query.OrderBy(c => c.BaseCost).ThenBy(c => c.CardId).ToList();
    }

    /// 1~8+ 费用曲线（长度 8，下标 0..7 对应 1..8+ 费）。
    public int[] GetCostCurve()
    {
        var bins = new int[8];
        foreach (var (cid, count) in WorkingDeck.Cards)
        {
            var def = CurrentPool.Catalog.TryGetCard(cid);
            if (def == null) continue;
            int idx = Math.Clamp(def.BaseCost - 1, 0, 7);
            bins[idx] += count;
        }
        return bins;
    }

    /// 牌组清单（按费用升序、卡号升序）。
    public List<(CardDef def, int count, int limit)> GetDeckEntries()
    {
        var list = new List<(CardDef, int, int)>();
        foreach (var (cid, count) in WorkingDeck.Cards)
        {
            var def = CurrentPool.Catalog.TryGetCard(cid);
            if (def == null) continue;
            list.Add((def, count, GetMaxLimitForCard(cid)));
        }
        return list.OrderBy(x => x.Item1.BaseCost).ThenBy(x => x.Item1.CardId).ToList();
    }

    private void SetCopyCountInternal(int cardId, int newCount)
    {
        int idx = WorkingDeck.Cards.FindIndex(c => c.cardId == cardId);
        if (newCount <= 0)
        {
            if (idx >= 0) WorkingDeck.Cards.RemoveAt(idx);
        }
        else
        {
            if (idx >= 0) WorkingDeck.Cards[idx] = (cardId, newCount);
            else WorkingDeck.Cards.Add((cardId, newCount));
        }
    }

    private void RecalculateProfile()
        => CurrentProfile = DeckRuleResolver.ResolveAndValidate(WorkingDeck, CurrentPool);

    /// 显示名：优先中文名，没有则回落英文原名。
    public static string DisplayName(CardDef d)
        => d == null ? "?"
         : !string.IsNullOrWhiteSpace(d.NameChs) ? d.NameChs
         : (!string.IsNullOrWhiteSpace(d.Name) ? d.Name : $"#{d.CardId}");
}

/// 职业名的显示形式。
/// 而本文件必须保持零 Godot 依赖才能被无头测试工程引用。
public static class SvWbClanName
{
    public static string Of(string clanName) => clanName ?? "";
}

```

### `src/Ui/Bridge/DiyWorkshopController.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Diy;
using ShadowverseFan.KernelV3.Lang;

namespace ShadowverseFan.Ui.Bridge;

public enum DiyEndpointKind
{
    Form = 0,
    Block = 1,
    Script = 2,
    EnglishCnl = 3,
    /// AAD（AI 辅助 DIY）。
    AiAssistant = 4,
}

/// DIY 四端造卡工坊的纯 C# 控制器（零 Godot 依赖，可在 .et 门禁里直接单测）。
public sealed class DiyWorkshopController
{
    public GameSessionStore Store { get; }
    public DiyWorkspace Workspace { get; private set; }

    public CardDef CurrentDef { get; private set; }
    public CardFormModel FormModel { get; private set; }
    public CardBlockWorkspace BlockModel { get; private set; }
    public string ScriptText { get; set; } = "";

    /// 当前卡片的 AST JSON 文本（第三端改为直接编辑语法树）。
    public string AstJsonText { get; set; } = "";

    public DiyWorkspace.CnlCardSpec CnlSpec { get; set; }

    public bool FormIsReadOnly { get; private set; }
    public string FormReadOnlyReason { get; private set; } = "";
    public List<string> LastErrors { get; } = new();
    public string LastStatusMessage { get; private set; } = "就绪";

    public event Action OnCardUpdated;

    /// 工坊当前绑定的卡池。工坊不是「无环境」的造卡器 ——
    /// 造卡时必须拿得到，否则造出来的卡在自己的卡池里编译不过。
    public string ActivePoolId { get; private set; } = "standard";

    public DiyWorkshopController(GameSessionStore store)
    {
        Store = store ?? throw new ArgumentNullException(nameof(store));
        Store.Initialize();

        BindPool(ActivePoolId, loadSample: true);
    }

    /// 切换工坊绑定的卡池并把符号表/词法表重建到该卡池的环境上。
    public void BindPool(string poolId, bool loadSample = false)
    {
        ActivePoolId = string.IsNullOrWhiteSpace(poolId) ? "standard" : poolId;

        CompileContext ctx = null;
        Glossary glossary = Store.Catalog.Glossary;
        try
        {
            var rt = Store.GetPoolRuntime(ActivePoolId);
            if (rt != null)
            {
                ctx = CompileContext.For(rt.CreateBattleState(seed: 7));
                if (rt.Glossary != null) glossary = rt.Glossary;
            }
        }
        catch (Exception)
        {
            // 卡池没配好时退回默认环境：工坊不该因为池子坏了就打不开。
            ctx = null;
        }

        Workspace = ctx != null
            ? DiyWorkspace.For(ctx, glossary)
            : DiyWorkspace.Create(7, glossary);

        // 词法表只灌**当前卡池**的卡名。
        // 每个卡池有自己的符号表，DIY 就该只认自己池子里的东西。
        if (ctx != null)
        {
            var rt = Store.GetPoolRuntime(ActivePoolId);
            if (rt != null)
            {
                foreach (var kv in rt.CardsByName)
                {
                    if (kv.Value != null) Workspace.Lexicon.AddCard(kv.Key, kv.Value.CardId);
                }
            }
        }
        Workspace.Lexicon.Build();

        if (loadSample) LoadSampleCard();
        LastStatusMessage = "当前卡池：" + ActivePoolId;
    }

    /// 加载一张带构筑规则与入场曲的示例卡，让工坊一打开就有东西看。
    /// 语法必须是 PyAST（缩进体 + 冒号头）。旧的花括号脚本语法已经下线，
    public void LoadSampleCard()
    {
        string sample = string.Join("\n",
            "card 950001 \"星界旅者\" (Follower, clan=皇家, cost=3, atk=3, life=4):",
            "    deck_mod: ModifyDeckSize 10 0",
            "    keywords: [ward, rush]",
            "    fanfare:",
            "        draw 1");
        CompileFromScript(sample);
    }


    // ---- 168 专项三：保存时区分「覆盖修改原卡」与「另存为新卡」----

    /// 当前卡牌是否源自已有卡（决定保存时要不要问「覆盖还是另存」）。
    public int? LoadedOriginCardId { get; private set; }
    public string LoadedOriginPackId { get; private set; }

    public bool IsEditingExistingCard =>
        LoadedOriginCardId.HasValue && CurrentDef != null &&
        Store.Catalog.AllCards.ContainsKey(LoadedOriginCardId.Value);

    /// 分配一个够用的新卡 ID（DIY 段 950000 之后取最大值 +1）。
    public int AllocateNewCardId()
    {
        int maxId = 950000;
        foreach (var id in Store.Catalog.AllCards.Keys)
            if (id >= 950000 && id < 10000000 && id > maxId) maxId = id;
        return maxId + 1;
    }

    /// 保存当前卡牌到指定卡包。
    public bool SaveCurrentCardToPackAny(string packId, bool overwriteExisting, out string message)
    {
        message = "";
        if (CurrentDef == null) { message = "当前没有可保存的卡牌"; return false; }

        // 占位文字「（选择卡包）」绝不能被当成目录名写进磁盘。
        if (string.IsNullOrWhiteSpace(packId) || packId.StartsWith("（", StringComparison.Ordinal))
            packId = !string.IsNullOrWhiteSpace(LoadedOriginPackId) ? LoadedOriginPackId : "testset-v2";

        int targetId = overwriteExisting && LoadedOriginCardId.HasValue
            ? LoadedOriginCardId.Value
            : (overwriteExisting ? CurrentDef.CardId : AllocateNewCardId());

        // 覆盖模式但换了卡包：必须先从原卡包删掉旧卡，否则两个包同号，
        // 总表按卡号去重后只剩一张，另一张永远查不到。
        if (overwriteExisting && LoadedOriginCardId.HasValue &&
            !string.IsNullOrWhiteSpace(LoadedOriginPackId) &&
            !string.Equals(LoadedOriginPackId, packId, StringComparison.OrdinalIgnoreCase))
        {
            Store.DeleteCardFromPack(LoadedOriginPackId, targetId, out _);
        }

        var saved = CloneDefWithId(CurrentDef, targetId, packId);
        CurrentDef = saved;
        SyncAllEndpointsFromCurrentDef();
        Store.SaveCardIntoPack(packId, saved, AstCanonicalPrinter.PrintCard(saved));

        LoadedOriginCardId = saved.CardId;
        LoadedOriginPackId = packId;

        string tag = overwriteExisting ? "覆盖修改原卡" : "另存为新卡 (#" + targetId + ")";
        LastStatusMessage = "✔ 已" + tag + "《" + DeckEditorViewModel.DisplayName(saved) + "》至卡包 [" + packId + "]";
        message = LastStatusMessage;
        OnCardUpdated?.Invoke();
        return true;
    }

    /// 复制一份卡定义并改掉卡号与所属卡包（其余字段原样保留）。
    private static ShadowverseFan.KernelV3.Ast.CardDef CloneDefWithId(
        ShadowverseFan.KernelV3.Ast.CardDef src, int newId, string packId)
    {
        if (src == null) return null;
        var c = src;
        return new ShadowverseFan.KernelV3.Ast.CardDef
        {
            CardId = newId,
            // 另存新卡要继承原卡立绘号，否则新卡去找 950002.png 找不到，
            // 手牌、构筑台、战场全是黑底无图。
            ArtCardId = c.ArtCardId > 0 ? c.ArtCardId : (c.CardId > 0 ? c.CardId : 0),
            PackId = packId,
            Name = c.Name,
            NameChs = c.NameChs,
            Kind = c.Kind,
            Clan = c.Clan,
            Traits = c.Traits,
            BaseCost = c.BaseCost,
            BaseAttack = c.BaseAttack,
            BaseLife = c.BaseLife,
            Rarity = c.Rarity,
            IsToken = c.IsToken,
            InnateKeywords = c.InnateKeywords,
            InnateCounters = c.InnateCounters,
            Abilities = c.Abilities,
            DeckModifiers = c.DeckModifiers,
            HasFuse = c.HasFuse,
            FuseMaterialFilter = c.FuseMaterialFilter,
            CrestDef = c.CrestDef,
            FaithDef = c.FaithDef,
            AccelerateDef = c.AccelerateDef,
            CrystallizeDef = c.CrystallizeDef,
            SourceText = c.SourceText,
        };
    }

    public void LoadExistingCard(CardDef def)
    {
        if (def == null) return;
        // 记下来源：保存时要靠它判断「这是改出来的卡」并弹出
        // 玩家想留个原版时会直接把原卡改没。
        LoadedOriginCardId = def.CardId > 0 ? def.CardId : (int?)null;
        LoadedOriginPackId = def.PackId;
        CurrentDef = def;
        LastErrors.Clear();
        SyncAllEndpointsFromCurrentDef();
        LastStatusMessage = "已加载《" + DeckEditorViewModel.DisplayName(def) + "》(ID: " + def.CardId + ")";
        OnCardUpdated?.Invoke();
    }

    // ---------------------------------------------------------------- 四端编译入口

    public bool CompileFromForm(CardFormModel form)
    {
        LastErrors.Clear();
        if (form == null) { LastStatusMessage = "表单为空"; return false; }

        var fc = new DiyFormCompiler(Workspace.Schema, Workspace.Lexicon);
        var def = fc.FormToCardDef(form);
        if (def == null || fc.Errors.Count > 0)
        {
            LastErrors.AddRange(fc.Errors);
            LastStatusMessage = "表单编译失败：" + string.Join("；", LastErrors);
            return false;
        }

        // 只读模式守卫：本卡的效果超出表单表达能力（有纹章/信仰/激奏/结晶/融合…），
        // 只允许用表单更新**头部属性**，复杂能力原样保留。
        if (FormIsReadOnly && CurrentDef != null)
        {
            var merged = new CardDef
            {
                CardId = CurrentDef.CardId,
                // 179 号文档 D5：只读表单也必须完整保留元属性。
                // 漏了 Rarity 会让稀有度框掉回普通。
                ArtCardId = CurrentDef.ArtCardId,
                Rarity = CurrentDef.Rarity,
                PackId = CurrentDef.PackId,
                IsToken = CurrentDef.IsToken,
                Name = string.IsNullOrWhiteSpace(form.NameEng) ? CurrentDef.Name : form.NameEng,
                NameChs = !string.IsNullOrWhiteSpace(form.NameChs) ? form.NameChs : CurrentDef.NameChs,
                // 卡种必须听表单的：只读的是「效果能力」，不是「这张卡是什么」。
                // 保存后还是随从，而界面上完全看不出被回退了。
                Kind = ParseKindOrKeep(form.Kind, CurrentDef.Kind),
                Clan = ParseClanOrKeep(form.Clan, CurrentDef.Clan),
                Traits = ParseTraitsOrKeep(form.Traits, CurrentDef.Traits),
                BaseCost = form.Cost,
                BaseAttack = form.Attack,
                BaseLife = form.Life,
                // 常驻关键词允许在只读表单里改（它属于头部属性，不是复杂能力）。
                // 只认表单里非空的情况，空则沿用原值，避免清空玩家没动过的那一栏。
                InnateKeywords = (form.Keywords != null && form.Keywords.Count > 0)
                    ? ParseKeywordsOrKeep(form.Keywords, CurrentDef.InnateKeywords)
                    : CurrentDef.InnateKeywords,
                InnateCounters = CurrentDef.InnateCounters,
                // 以下全部原样保留
                Abilities = CurrentDef.Abilities,
                DeckModifiers = CurrentDef.DeckModifiers,
                HasFuse = CurrentDef.HasFuse,
                FuseMaterialFilter = CurrentDef.FuseMaterialFilter,
                CrestDef = CurrentDef.CrestDef,
                FaithDef = CurrentDef.FaithDef,
                AccelerateDef = CurrentDef.AccelerateDef,
                CrystallizeDef = CurrentDef.CrystallizeDef,
                SourceText = CurrentDef.SourceText,
            };

            CurrentDef = merged;
            SyncAllEndpointsFromCurrentDef();
            LastStatusMessage = "✔ 已更新基础属性（本卡效果超出表单表达，复杂能力已保留）";
            OnCardUpdated?.Invoke();
            return true;
        }

        CurrentDef = PreserveChineseName(def, form.NameChs);
        SyncAllEndpointsFromCurrentDef();
        LastStatusMessage = "✔ 从【表单向导端】编译成功，已同步至其余三端";
        OnCardUpdated?.Invoke();
        return true;
    }

    public bool CompileFromBlocks(CardBlockWorkspace blocks)
    {
        LastErrors.Clear();
        if (blocks == null) { LastStatusMessage = "积木为空"; return false; }

        var bc = new DiyBlockCompiler(Workspace.Schema, Workspace.Lexicon);
        var res = bc.Compile(blocks);
        if (!res.Ok)
        {
            LastErrors.AddRange(res.Errors);
            LastStatusMessage = "积木编译失败：" + string.Join("；", LastErrors);
            return false;
        }

        CurrentDef = PreserveChineseName(res.Def, blocks.Name);
        SyncAllEndpointsFromCurrentDef();
        LastStatusMessage = "✔ 从【Scratch 积木端】编译成功，已同步至其余三端";
        OnCardUpdated?.Invoke();
        return true;
    }

    /// ③ AST 端：编辑 PyAST DSL 的**效果块**（无卡头）。
    public bool CompileFromCanonicalAst(string dsl)
    {
        LastErrors.Clear();
        if (string.IsNullOrWhiteSpace(dsl))
        {
            LastStatusMessage = "AST 效果块为空";
            return false;
        }

        var parser = new AstCanonicalParser(Workspace.Schema, Workspace.Lexicon);
        List<AbilityDef> abilities = null;
        CardDef parsedCrest = null, parsedFaith = null, parsedAccel = null, parsedCryst = null;
        try
        {
            // 必须走带子卡段的版本：手写 crest / faith 段时 ParseAbilities 会抛
            // 未捕获的 SubDefException 直接崩掉（174 号文档 五.3.1）。
            var parsed = parser.ParseAbilitiesWithSubDefs(dsl);
            abilities = parsed.Abilities;
            parsedCrest = parsed.Crest;
            parsedFaith = parsed.Faith;
            parsedAccel = parsed.Accel;
            parsedCryst = parsed.Cryst;
        }
        catch (Exception ex)
        {
            LastErrors.Add("AST 解析失败：" + ex.Message);
            LastStatusMessage = "AST 解析失败";
            return false;
        }

        if (parser.Errors.Count > 0)
        {
            LastErrors.AddRange(parser.Errors);
            LastStatusMessage = "AST 解析失败：" + parser.Errors[0];
            return false;
        }

        var head = CurrentDef ?? new CardDef { Kind = CardKind.Follower, Name = "DIY" };
        CurrentDef = new CardDef
        {
            CardId = head.CardId,
            ArtCardId = head.ArtCardId,
            PackId = head.PackId,
            Rarity = head.Rarity,
            IsToken = head.IsToken,
            Name = head.Name,
            NameChs = head.NameChs,
            Kind = head.Kind,
            BaseCost = head.BaseCost,
            BaseAttack = head.BaseAttack,
            BaseLife = head.BaseLife,
            Clan = head.Clan,
            Traits = head.Traits,
            InnateKeywords = head.InnateKeywords,
            DeckModifiers = head.DeckModifiers,
            HasFuse = head.HasFuse,
            FuseMaterialFilter = head.FuseMaterialFilter,
            // 允许删除子卡，直接使用解析结果；元属性完整保留（178 号文档 5.1 & 二.1）
            CrestDef = parsedCrest,
            FaithDef = parsedFaith,
            AccelerateDef = parsedAccel,
            CrystallizeDef = parsedCryst,
            Abilities = abilities,
            SourceText = head.SourceText,
        };

        // 同步其余三端；同步会重算 AstJsonText，所以最后覆盖回用户手写的文本，
        // 避免「刚敲的效果块被格式化结果顶掉」。
        string userText = dsl;
        SyncAllEndpointsFromCurrentDef();
        AstJsonText = userText;
        LastStatusMessage = "✔ 从【AST 端】编译成功（PyAST 效果块，卡头沿用原卡）";
        OnCardUpdated?.Invoke();
        return true;
    }

    /// ③ 端整卡编译：吃 PyAST 规范语法（含 card 头）。
    public bool CompileFromScript(string script)
    {
        LastErrors.Clear();
        ScriptText = script ?? "";

        var parser = new AstCanonicalParser(Workspace.Schema, Workspace.Lexicon);
        CardDef def = null;
        try { def = parser.ParseCard(ScriptText); }
        catch (Exception ex) { LastErrors.Add("PyAST 解析失败：" + ex.Message); }

        if (def == null || parser.Errors.Count > 0)
        {
            LastErrors.AddRange(parser.Errors);
            if (LastErrors.Count == 0) LastErrors.Add("PyAST 中没有 card 声明");
            LastStatusMessage = "编译失败：" + string.Join("；", LastErrors);
            return false;
        }

        CurrentDef = PreserveChineseName(def, def.Name);
        SyncAllEndpointsFromCurrentDef();
        LastStatusMessage = "✔ 从【AST 规范语法】编译成功，已同步至其余三端";
        OnCardUpdated?.Invoke();
        return true;
    }

    public bool CompileFromEnglishCnl(DiyWorkspace.CnlCardSpec spec)
    {
        LastErrors.Clear();
        if (spec == null) { LastStatusMessage = "英文规格为空"; return false; }

        // ④ 端支持内联子段标记：[Crest] / [Faith] / [Accelerate (N)] / [Crystallize (N)]。
        // 用户在同一个文本框里写完本体再换行写子段即可（174 号文档 五.3.2 / 3.3）。
        var (bodyText, inlineAlts) = SplitInlineAltModes(spec.EngText);
        if (inlineAlts.Count > 0)
        {
            spec = new DiyWorkspace.CnlCardSpec
            {
                CardId = spec.CardId, Name = spec.Name, NameChs = spec.NameChs,
                Kind = spec.Kind, Cost = spec.Cost, Attack = spec.Attack, Life = spec.Life,
                Clan = spec.Clan, Traits = spec.Traits,
                EngText = bodyText, AltModes = inlineAlts,
            };
        }
        CnlSpec = spec;

        var def = Workspace.CompileFromEnglishCnl(spec, out var errs);
        if (def == null || (errs != null && errs.Count > 0))
        {
            if (errs != null) LastErrors.AddRange(errs);
            LastStatusMessage = "英文编译失败：" + string.Join("；", LastErrors);
            return false;
        }

        CurrentDef = PreserveChineseName(def, spec.NameChs);
        SyncAllEndpointsFromCurrentDef();
        LastStatusMessage = "✔ 从【受限英文端】编译成功，已同步至其余三端";
        OnCardUpdated?.Invoke();
        return true;
    }

    /// 把英文文本里内联的子段标记切出来：
    private static (string Body, List<(string typeEng, int cost, string textEng)> Alts)
        SplitInlineAltModes(string text)
    {
        var alts = new List<(string, int, string)>();
        if (string.IsNullOrEmpty(text)) return ("", alts);

        var body = new List<string>();
        var cur = new List<string>();
        string curTag = null;
        int curCost = 0;

        void Flush()
        {
            if (curTag == null) return;
            alts.Add((curTag, curCost, string.Join("\n", cur).Trim()));
            curTag = null; curCost = 0; cur.Clear();
        }

        foreach (var raw in text.Split('\n'))
        {
            string line = raw.TrimEnd('\r');
            string t = line.Trim();
            if (t.Length > 2 && t[0] == '[' && t[^1] == ']')
            {
                string inner = t.Substring(1, t.Length - 2).Trim();
                int cost = 0;
                string tag = inner;
                int lp = inner.IndexOf('(');
                if (lp > 0 && inner.EndsWith(")"))
                {
                    tag = inner.Substring(0, lp).Trim();
                    int.TryParse(inner.Substring(lp + 1, inner.Length - lp - 2).Trim(), out cost);
                }
                if (tag is "Crest" or "Faith" or "Accelerate" or "Crystallize")
                {
                    Flush();
                    curTag = tag; curCost = cost;
                    continue;
                }
            }
            (curTag != null ? cur : body).Add(line);
        }
        Flush();
        return (string.Join("\n", body).Trim(), alts);
    }

    // ---------------------------------------------------------------- 反向投影

    /// 用 CurrentDef 反向生成四端模型，保证四端时刻同构。
    private void SyncAllEndpointsFromCurrentDef()
    {
        if (CurrentDef == null) return;

        // ① 脚本端：204/206 号文档后统一用 PyAST 规范语法。
        // 旧 ReshadowScriptCompiler.Print 已不再参与生产，只在读旧卡包时保留兼容。
        ScriptText = AstCanonicalPrinter.PrintCard(CurrentDef);

        // ② 积木端
        BlockModel = new DiyBlockDecompiler(Workspace.Schema).Decompile(CurrentDef);

        // ③ AST 端：直接把当前 CardDef 展开成可读的 JSON 语法树。
        // 必须连子卡段一起打印：只打本体的 Abilities 会让纹章 / 信仰在 ③ 端彻底消失（174 号文档 五.3.1）。
        AstJsonText = AstCanonicalPrinter.PrintBodyAndSubDefs(CurrentDef);

        // ③ 表单端：超纲时标只读并保留原因，绝不静默丢效果
        var fc = new DiyFormCompiler(Workspace.Schema, Workspace.Lexicon);
        if (fc.TryCardDefToForm(CurrentDef, out var fm, out var reason))
        {
            FormModel = fm;
            FormIsReadOnly = false;
            FormReadOnlyReason = "";
        }
        else
        {
            FormIsReadOnly = true;
            FormReadOnlyReason = string.IsNullOrEmpty(reason) ? "该效果超出表单表达能力" : reason;
            // 兜底也要把卡号/英文名/卡种/职业/兵种填上 ——
            // 完全认不出这是自己刚导入的那张卡。
            FormModel = new CardFormModel
            {
                CardId = CurrentDef.CardId,
                NameChs = DeckEditorViewModel.DisplayName(CurrentDef),
                NameEng = CurrentDef.Name ?? "",
                Kind = CurrentDef.Kind.ToString(),
                Clan = CurrentDef.Clan.IsValid ? CurrentDef.Clan.Name : "中立",
                Traits = (CurrentDef.Traits ?? Array.Empty<SymbolId<TraitTag>>())
                         .Select(t => t.Name).ToList(),
                Cost = CurrentDef.BaseCost,
                Attack = CurrentDef.BaseAttack,
                Life = CurrentDef.BaseLife,
                // 180 号文档 C1：只读兜底表单也必须回填这两项，
                // 玩家会以为原卡没有这些属性。
                Rarity = CurrentDef.Rarity,
                Keywords = (CurrentDef.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>())
                           .Where(k => k.IsValid).Select(k => k.Name).ToList(),
            };
        }

        // ④ 受限英文端
        var np = new NaturalPrinter(Workspace.Glossary, RenderLang.English);
        // SourceText 只在「原文本来就是英文 CNL」时才是英文。
        // （179 号文档 C2）。必须识别并改走 NaturalPrinter 重新打印标准英文。
        string engText = (!string.IsNullOrWhiteSpace(CurrentDef.SourceText)
                          && !LooksLikePyAst(CurrentDef.SourceText))
            ? CurrentDef.SourceText
            : np.PrintCard(CurrentDef.Abilities);

        // 子卡段内联进英文文本：只写本体的话，④ 端看不到也写不了纹章 / 信仰（174 号文档 五.3.2）。
        {
            var sb = new StringBuilder(engText);
            void AppendAlt(string tag, CardDef sub, bool withCost)
            {
                if (sub == null) return;
                string subTxt = (!string.IsNullOrWhiteSpace(sub.SourceText)
                                 && !LooksLikePyAst(sub.SourceText))
                    ? sub.SourceText : np.PrintCard(sub.Abilities);
                sb.Append("\n\n[").Append(withCost ? $"{tag} ({sub.BaseCost})" : tag)
                  .Append("]\n").Append(subTxt);
            }
            AppendAlt("Crest", CurrentDef.CrestDef, false);
            AppendAlt("Faith", CurrentDef.FaithDef, false);
            AppendAlt("Accelerate", CurrentDef.AccelerateDef, true);
            AppendAlt("Crystallize", CurrentDef.CrystallizeDef, true);
            engText = sb.ToString();
        }

        CnlSpec = new DiyWorkspace.CnlCardSpec
        {
            CardId = CurrentDef.CardId,
            Name = CurrentDef.Name,
            NameChs = DeckEditorViewModel.DisplayName(CurrentDef),
            Kind = CurrentDef.Kind,
            Cost = CurrentDef.BaseCost,
            Attack = CurrentDef.BaseAttack,
            Life = CurrentDef.BaseLife,
            Clan = CurrentDef.Clan.IsValid ? CurrentDef.Clan.Name : "中立",
            Traits = (CurrentDef.Traits ?? Array.Empty<SymbolId<TraitTag>>())
                     .Select(t => t.Name).ToList(),
            EngText = engText,
        };
    }

    public string GetChineseCardText()
        => CurrentDef == null ? "" : Workspace.PrintChinese(CurrentDef);

    /// 左侧「AST 规范形」预览。
    /// 必须走 PrintBodyAndSubDefs：只打本体 Abilities 的话，
    public string GetCanonicalAstText()
        => CurrentDef == null ? "" : AstCanonicalPrinter.PrintBodyAndSubDefs(CurrentDef);

    /// 这段文本像不像 PyAST 源码（而不是英文 CNL）。
    private static bool LooksLikePyAst(string text)
    {
        if (string.IsNullOrWhiteSpace(text)) return false;
        string t = text.TrimStart();
        return t.StartsWith("card ", StringComparison.Ordinal)
            || t.StartsWith("fanfare:", StringComparison.Ordinal)
            || t.StartsWith("aura:", StringComparison.Ordinal)
            || t.StartsWith("last_words:", StringComparison.Ordinal)
            || t.Contains("\n    ", StringComparison.Ordinal);
    }

    /// 四端往返同构自检：Script 打印 → 重编译 → 结构化判等。
    public bool VerifyRoundTripIsomorphism(out string diff)
    {
        diff = "";
        if (CurrentDef == null) { diff = "当前无卡牌定义"; return false; }

        // PyAST 往返：打印 → 解析 → 结构判等。
        // 这是唯一的 AST 文本格式，旧 ReshadowScript / ast_json 已全部下线。
        string printed = AstCanonicalPrinter.PrintCard(CurrentDef);
        var parser = new AstCanonicalParser(Workspace.Schema, Workspace.Lexicon);
        CardDef recompiled = parser.ParseCard(printed);
        if (recompiled == null || parser.Errors.Count > 0)
        {
            diff = "PyAST 重解析失败：" + (parser.Errors.FirstOrDefault() ?? "null");
            return false;
        }
        if (!DiyWorkspace.StructurallyEqual(CurrentDef, recompiled, out diff))
        {
            diff = "PyAST 端：" + diff;
            return false;
        }
        // 二次打印必须字节级一致（证明是自给自足的双向序列化）。
        string again = AstCanonicalPrinter.PrintCard(recompiled);
        if (again != printed)
        {
            diff = "PyAST 二次打印不一致";
            return false;
        }
        return true;
    }

    // ---------------------------------------------------------------- 自定义词条

    // ---------------------------------------------------------------- 自定义词条
    // 注册必须落盘到当前卡池：只写内存的话，下一次 Reload 重建 Catalog 就没了，
    // 玩家看到刚加的职业/兵种/计数器凭空消失。

    public void DefineCustomTrait(string name, int min, int max, bool persist = true)
    {
        string n = (name ?? "").Trim();
        if (string.IsNullOrWhiteSpace(n)) { LastStatusMessage = "名称不能为空"; return; }
        Workspace.DefineTrait(n, n);
        Store.Catalog.Schema.Trait(n);
        Store.Catalog.Lexicon.AddTrait(n);
        if (persist) PersistPackEntry("traits", n, min, max);
        LastStatusMessage = "已注册新兵种：" + n;
        OnCardUpdated?.Invoke();
    }

    public void DefineCustomCounter(string name, int min, int max, bool persist = true)
        => DefineCustomCounter(name, null, min, max, persist);

    /// 注册自定义计数器。name 是英文内部 ID（写进 AST：ctr:sword_intent），
    public void DefineCustomCounter(string name, string nameChs, int min, int max,
                                    bool persist = true)
    {
        string n = (name ?? "").Trim();
        if (string.IsNullOrWhiteSpace(n)) { LastStatusMessage = "名称不能为空"; return; }
        string zh = string.IsNullOrWhiteSpace(nameChs) ? n : nameChs.Trim();

        Workspace.DefineCounter(n, zh, min, max);
        Store.Catalog.Schema.Counter(n);
        Store.Catalog.Schema.CounterLimits[n] = (min, max);
        // 中文名注入术语表，卡面上的 ctr:sword_intent 才能渲染成【剑意】
        if (zh != n) Store.Catalog.Glossary.Add(n, zh);
        if (persist) PersistPackEntry("counters", n, zh, min, max);
        LastStatusMessage = "已注册新计数器：" + (zh == n ? n : zh + " (" + n + ")")
                            + "（范围 " + min + ".." + max + "）";
        OnCardUpdated?.Invoke();
    }

    public void DefineCustomClan(string name, bool persist = true)
    {
        string n = (name ?? "").Trim();
        if (string.IsNullOrWhiteSpace(n)) { LastStatusMessage = "名称不能为空"; return; }
        Workspace.DefineClan(n, n);
        Store.Catalog.Schema.Clan(n);
        Store.Catalog.Lexicon.AddClan(n);
        if (persist) PersistPoolClan(n);
        LastStatusMessage = "已注册新职业：" + n;
        OnCardUpdated?.Invoke();
    }

    /// 把自定义兵种 / 计数器写进当前卡池的第一个启用卡包并落盘。
    private void PersistPackEntry(string kind, string name, int min, int max)
        => PersistPackEntry(kind, name, null, min, max);

    /// 把词条写进目标卡包。nameChs 必须一起落盘：
    private void PersistPackEntry(string kind, string name, string nameChs, int min, int max)
    {
        try
        {
            if (!Store.PoolConfigs.TryGetValue(ActivePoolId ?? "", out var cfg))
                cfg = Store.PoolConfigs.Values.FirstOrDefault();
            // 必须避开 official-sv：几乎每个卡池的 EnabledPackIds[0] 都是它，
            // 直接取第一个会把自定义兵种/计数器写进官方核心包。
            string packId = cfg?.EnabledPackIds?
                .FirstOrDefault(x => !string.Equals(x, "official-sv", StringComparison.OrdinalIgnoreCase))
                ?? "testset-v2";
            Store.AddPackSymbolEntry(packId, kind, name, nameChs, min, max, out _);
        }
        catch (Exception) { }
    }

    /// 把自定义职业写进当前卡池的 pool_clans 并落盘。
    private void PersistPoolClan(string name)
    {
        try
        {
            // 找当前卡池；ActivePoolId 可能是个还没落盘的默认值（"standard"），
            // 那就退到第一个真实存在的卡池，总比静默丢弃强。
            if (!Store.PoolConfigs.TryGetValue(ActivePoolId ?? "", out var cfg))
            {
                cfg = Store.PoolConfigs.Values.FirstOrDefault();
                if (cfg == null) return;
            }
            var clans = new System.Collections.Generic.List<string>(cfg.PoolClans ?? new System.Collections.Generic.List<string>());
            if (clans.Contains(name, StringComparer.OrdinalIgnoreCase)) return;
            clans.Add(name);
            Store.SavePoolConfigFull(cfg.PoolId, cfg.Name, cfg.EnabledPackIds, cfg.Rules,
                                     cfg.NamedDecks, out _, clans, cfg.LeaderCounters);
        }
        catch (Exception) { }
    }
    // ---------------------------------------------------------------- 保存

    public bool SaveCurrentCardToPack(string packId, out string message)
    {
        message = "";
        if (CurrentDef == null) { message = "当前没有可保存的卡牌"; return false; }
        if (string.IsNullOrWhiteSpace(packId)) packId = "testset-v2";

        Store.SaveCardIntoPack(packId, CurrentDef, ScriptText);
        LastStatusMessage = "✔ 已将《" + DeckEditorViewModel.DisplayName(CurrentDef)
                          + "》保存至卡包 [" + packId + "] 并热重载卡池";
        message = LastStatusMessage;
        OnCardUpdated?.Invoke();
        return true;
    }

    /// 保留中文名。

    /// 解析卡种；表单没给或给错时保留原值。
    private static ShadowverseFan.KernelV3.Ast.CardKind ParseKindOrKeep(
        string kind, ShadowverseFan.KernelV3.Ast.CardKind fallback)
    {
        if (string.IsNullOrWhiteSpace(kind)) return fallback;
        return Enum.TryParse<ShadowverseFan.KernelV3.Ast.CardKind>(kind.Trim(), ignoreCase: true, out var k)
            ? k : fallback;
    }

    private SymbolId<ClanTag> ParseClanOrKeep(string clanName, SymbolId<ClanTag> keep)
    {
        if (string.IsNullOrWhiteSpace(clanName)) return keep;
        if (string.Equals(clanName, "中立", StringComparison.OrdinalIgnoreCase))
            return SymbolId<ClanTag>.Invalid;
        return Workspace.Schema.Clan(clanName);
    }

    /// 把表单里的关键词名字解析成 SymbolId；空则沿用原值。
    private IReadOnlyList<SymbolId<KeywordTag>> ParseKeywordsOrKeep(
        List<string> names, IReadOnlyList<SymbolId<KeywordTag>> keep)
    {
        if (names == null || names.Count == 0) return keep;
        var list = new List<SymbolId<KeywordTag>>();
        foreach (var n in names)
        {
            if (string.IsNullOrWhiteSpace(n)) continue;
            var k = Store.Catalog.Schema.Keyword(n.Trim());
            if (k.IsValid && !list.Contains(k)) list.Add(k);
        }
        return list.Count > 0 ? list : keep;
    }

    private IReadOnlyList<SymbolId<TraitTag>> ParseTraitsOrKeep(
        List<string> names, IReadOnlyList<SymbolId<TraitTag>> keep)
    {
        if (names == null || names.Count == 0) return keep;
        return names.Select(n => Workspace.Schema.Trait(n)).ToList();
    }

    private CardDef PreserveChineseName(CardDef d, string nameChs)
    {
        if (d == null) return null;
        var prev = CurrentDef;
        return new CardDef
        {
            CardId = d.CardId > 0 ? d.CardId : (prev?.CardId ?? 0),
            ArtCardId = d.ArtCardId > 0 ? d.ArtCardId : (prev?.ArtCardId ?? 0),
            PackId = !string.IsNullOrEmpty(d.PackId) ? d.PackId : (prev?.PackId ?? ""),
            Rarity = d.Rarity > 0 ? d.Rarity : (prev?.Rarity ?? 0),
            IsToken = d.IsToken || (prev?.IsToken ?? false),
            Name = d.Name,
            NameChs = !string.IsNullOrWhiteSpace(nameChs) ? nameChs : (d.NameChs ?? prev?.NameChs),
            Kind = d.Kind,
            Clan = d.Clan,
            Traits = d.Traits,
            BaseCost = d.BaseCost,
            BaseAttack = d.BaseAttack,
            BaseLife = d.BaseLife,
            InnateKeywords = d.InnateKeywords,
            InnateCounters = d.InnateCounters,
            Abilities = d.Abilities,
            DeckModifiers = d.DeckModifiers,
            HasFuse = d.HasFuse,
            FuseMaterialFilter = d.FuseMaterialFilter,
            CrestDef = d.CrestDef,
            FaithDef = d.FaithDef,
            AccelerateDef = d.AccelerateDef,
            CrystallizeDef = d.CrystallizeDef,
            SourceText = d.SourceText,
        };
    }

    // ---------------------------------------------------------------- 积木编辑

    /// 往某个事件帽下追加一个动作块。
    public bool AddActionBlock(int hatIndex, string opcode = "act_draw", int amount = 1)
    {
        var hats = BlockModel?.Hats;
        if (hats == null || hatIndex < 0 || hatIndex >= hats.Count) return false;

        var hat = hats[hatIndex];
        hat.Stacks ??= new List<Block>();

        // act_draw / act_damage 这类动作块的数值挂在 **Number** 上，
        // 早先按 IntA 塞值，反编译回来时数量整个丢失（全变成 0）。
        hat.Stacks.Add(new Block
        {
            Opcode = opcode,
            Number = new Block { Opcode = "num_const", IntA = amount },
        });

        return CompileFromBlocks(BlockModel);
    }

    /// 删掉某个动作块（在任一事件帽的 Stacks / ElseStacks 里查找）。
    public bool RemoveActionBlock(Block blk)
    {
        var hats = BlockModel?.Hats;
        if (hats == null || blk == null) return false;

        foreach (var h in hats)
        {
            if (h.Stacks != null && h.Stacks.Remove(blk)) return CompileFromBlocks(BlockModel);
            if (h.ElseStacks != null && h.ElseStacks.Remove(blk)) return CompileFromBlocks(BlockModel);
        }
        return false;
    }

    /// 在同一事件帽内上移/下移一个动作块（dir = -1 上移，+1 下移）。
    public bool MoveActionBlock(int hatIndex, int slotIndex, int dir)
    {
        var hats = BlockModel?.Hats;
        if (hats == null || hatIndex < 0 || hatIndex >= hats.Count) return false;

        var list = hats[hatIndex].Stacks;
        if (list == null || slotIndex < 0 || slotIndex >= list.Count) return false;

        int ni = slotIndex + dir;
        if (ni < 0 || ni >= list.Count) return false;

        (list[slotIndex], list[ni]) = (list[ni], list[slotIndex]);
        return CompileFromBlocks(BlockModel);
    }

    /// 按对象删除（会在各帽子的 Stacks 里找同一实例）。
    public bool RemoveActionAt(int hatIndex, int slotIndex)
    {
        var hats = BlockModel?.Hats;
        if (hats == null || hatIndex < 0 || hatIndex >= hats.Count) return false;

        var list = hats[hatIndex].Stacks;
        if (list == null || slotIndex < 0 || slotIndex >= list.Count) return false;

        list.RemoveAt(slotIndex);
        return CompileFromBlocks(BlockModel);
    }

    // ---------------------------------------------------------------- 全树操作（支持任意嵌套）

    /// 当前选中的插入焦点列表；null 表示未指定。
    public List<Block> ActiveInsertList { get; private set; }

    /// 最近插入的积木。界面据此把选中推进过去，连续点击就能一路往下搭。
    public Block LastInsertedBlock { get; private set; }

    /// 插入目标分支：null=主 Stacks，"else"=ElseStacks，"branch"=Branches[i]。
    public string ActiveBranch { get; set; }

    /// ActiveBranch == "branch" 时的分支下标。
    public int ActiveBranchIndex { get; set; } = -1;

    /// 把某个列表设为当前的插入焦点（画布上的「设为插入点」按钮）。
    public void SetActiveInsertList(List<Block> list) => ActiveInsertList = list;

    /// 取某个能力域（0 本体 / 1 纹章 / 2 信仰 / 3 激奏 / 4 结晶 / 5 构筑）的根列表。
    public List<Block> RootListOf(int scope)
    {
        var ws = BlockModel;
        if (ws == null) return null;
        return scope switch
        {
            0 => ws.Hats,
            1 => ws.CrestHats,
            2 => ws.FaithHats,
            3 => ws.AccelerateHats,
            4 => ws.CrystallizeHats,
            5 => ws.DeckModBlocks,
            _ => ws.Hats,
        };
    }

    /// 按 opcode 追加一颗积木（调色盘点击）。
    ///   · 动作块与控制流必须落到某个事件帽的 Stacks 里。
    public bool InsertBlock(string opcode, int scope = 0, Block selectedBlock = null)
    {
        if (BlockModel == null) return false;
        var blk = DiyBlockTree.CreateDefaultBlock(opcode);
        if (blk == null) return false;

        var root = RootListOf(scope);
        if (root == null) return false;

        List<Block> targetList = null;
        int insertIdx = -1;

        // 规则 1：事件帽永远挂在能力域根列表。
        if (opcode.StartsWith("hat_"))
        {
            targetList = root;
            insertIdx = root.Count;
        }
        // 规则 2：构筑修正永远进 DeckModBlocks，混进事件帽会让编译报「不是事件帽」。
        else if (opcode == "act_deck_mod")
        {
            BlockModel.DeckModBlocks ??= new List<Block>();
            targetList = BlockModel.DeckModBlocks;
            insertIdx = targetList.Count;
        }
        // 规则 3b：选中的是控制流块 -> 落到它的分支槽。
        else if (selectedBlock != null && (selectedBlock.Opcode ?? "").StartsWith("c_"))
        {
            switch (ActiveBranch)
            {
                case "else":
                    targetList = selectedBlock.ElseStacks ??= new List<Block>();
                    break;
                case "branch" when ActiveBranchIndex >= 0:
                    selectedBlock.Branches ??= new List<List<Block>>();
                    while (selectedBlock.Branches.Count <= ActiveBranchIndex)
                        selectedBlock.Branches.Add(new List<Block>());
                    targetList = selectedBlock.Branches[ActiveBranchIndex];
                    break;
                default:
                    targetList = selectedBlock.Stacks ??= new List<Block>();
                    break;
            }
            insertIdx = targetList.Count;
        }
        // 规则 3：选中了某颗非帽积木 -> 插在它同级正下方。
        else if (selectedBlock != null && !(selectedBlock.Opcode ?? "").StartsWith("hat_"))
        {
            var parent = DiyBlockTree.FindParentContainer(BlockModel, selectedBlock);
            if (parent != null)
            {
                targetList = parent;
                int idx = parent.IndexOf(selectedBlock);
                insertIdx = idx >= 0 ? idx + 1 : parent.Count;
            }
        }

        // 规则 4：有明确插入点（且不是域根）。
        // 必须排除域根：Hats 只收事件帽，动作块塞进去编译会报
        // 「不是事件帽积木」，而玩家看到的是「点了没反应」。
        if (targetList == null && ActiveInsertList != null && !ReferenceEquals(ActiveInsertList, root))
        {
            targetList = ActiveInsertList;
            insertIdx = targetList.Count;
        }

        // 规则 5：兜底落到本域最后一顶帽子的 Stacks（没帽子就补一顶）。
        if (targetList == null)
        {
            if (root.Count == 0 || !(root[root.Count - 1].Opcode ?? "").StartsWith("hat_"))
                root.Add(DiyBlockTree.CreateDefaultBlock("hat_self_event"));
            var lastHat = root[root.Count - 1];
            targetList = lastHat.Stacks ??= new List<Block>();
            insertIdx = targetList.Count;
        }

        // 统一在插入前记容器路径，重编译后从新树精准取回新节点。
        // 这一步必须在**末尾统一做**：早期只在分支槽那条路上写了路径恢复，
        // UI 的选中绑在死节点上，右侧检视器改任何属性都不生效。
        var slotPath = PathOfListIn(BlockModel, targetList);
        targetList.Insert(insertIdx, blk);
        if (!CompileFromBlocks(BlockModel)) return false;

        LastInsertedBlock = ResolveBlockAt(BlockModel, slotPath, insertIdx);
        ActiveInsertList = LastInsertedBlock != null
            ? ((LastInsertedBlock.Opcode ?? "").StartsWith("hat_")
                ? (LastInsertedBlock.Stacks ??= new List<Block>())
                : DiyBlockTree.FindParentContainer(BlockModel, LastInsertedBlock))
            : null;
        return true;
    }


    /// 把 List&lt;Block&gt; 编码成从域根出发的路径：每步是「第几个块 + 哪个子槽」。
    private static List<(int Index, string Slot)> PathOfListIn(CardBlockWorkspace ws, List<Block> target)
    {
        if (ws == null || target == null) return null;
        List<(int, string)> found = null;

        void WalkBlock(Block b, List<(int, string)> prefix)
        {
            if (found != null || b == null) return;
            void Try(List<Block> lst, string slot)
            {
                if (found != null || lst == null) return;
                if (ReferenceEquals(lst, target)) { found = new List<(int, string)>(prefix) { (-1, slot) }; return; }
                for (int i = 0; i < lst.Count; i++)
                {
                    var child = lst[i];
                    if (child == null) continue;
                    var next = new List<(int, string)>(prefix) { (i, slot) };
                    WalkBlock(child, next);
                }
            }
            Try(b.Stacks, "stacks");
            Try(b.ElseStacks, "else");
            if (b.Branches != null)
                for (int bi = 0; bi < b.Branches.Count; bi++) Try(b.Branches[bi], "branch:" + bi);
        }

        foreach (var (lst, slot) in new[]{
            (ws.Hats, "hats"), (ws.CrestHats, "crests"), (ws.FaithHats, "faiths"),
            (ws.AccelerateHats, "accel"), (ws.CrystallizeHats, "cryst"), (ws.DeckModBlocks, "deckmod") })
        {
            if (found != null) break;
            if (lst == null) continue;
            if (ReferenceEquals(lst, target)) { return new List<(int, string)> { (-1, slot) }; }
            for (int i = 0; i < lst.Count; i++)
            {
                var child = lst[i];
                if (child == null) continue;
                WalkBlock(child, new List<(int, string)> { (i, slot) });
            }
        }
        return found;
    }

    /// 按路径在新树上找回某个列表里的第 index 个块。
    private static Block ResolveBlockAt(CardBlockWorkspace ws, List<(int Index, string Slot)> path, int index)
    {
        if (ws == null || path == null || path.Count == 0 || index < 0) return null;
        List<Block> cur = path[0].Slot switch
        {
            "hats" => ws.Hats,
            "crests" => ws.CrestHats,
            "faiths" => ws.FaithHats,
            "accel" => ws.AccelerateHats,
            "cryst" => ws.CrystallizeHats,
            "deckmod" => ws.DeckModBlocks,
            _ => null,
        };
        if (cur == null) return null;

        // 单层路径 = 直接插在域根（事件帽 / 构筑修正），
        // 进下面的循环会在 bi < 0 处直接返回 null，选中焦点随之丢失。
        if (path.Count == 1)
            return index < cur.Count ? cur[index] : null;

        // path[0].Slot 是域根槽；后续元素依次是 (块下标, 该块内的子槽)
        for (int i = 0; i < path.Count; i++)
        {
            if (cur == null) return null;
            int bi = path[i].Index;
            if (i == 0)
            {
                if (bi < 0 || bi >= cur.Count) return null;
                var blk0 = cur[bi];
                cur = SubListOf(blk0, path.Count > 1 ? path[1].Slot : null);
                continue;
            }
            var slotName = path[i].Slot;
            if (i + 1 >= path.Count)
            {
                // 最后一层：bi 是 index 之前的位置，直接取 index
                return index < cur.Count ? cur[index] : null;
            }
            if (bi < 0 || bi >= cur.Count) return null;
            cur = SubListOf(cur[bi], path[i + 1].Slot);
        }
        return index < cur.Count ? cur[index] : null;
    }

    private static List<Block> SubListOf(Block b, string slot)
    {
        if (b == null || slot == null) return null;
        if (slot == "stacks") return b.Stacks ??= new List<Block>();
        if (slot == "else") return b.ElseStacks ??= new List<Block>();
        if (slot.StartsWith("branch:"))
        {
            int bi = int.Parse(slot.Substring(7));
            b.Branches ??= new List<List<Block>>();
            while (b.Branches.Count <= bi) b.Branches.Add(new List<Block>());
            return b.Branches[bi];
        }
        return null;
    }

    /// 在整棵树里递归上下移动（支持嵌套在 if / repeat / mode 里的积木）。
    public bool MoveBlockInTree(Block blk, int dir)
    {
        if (BlockModel == null || blk == null) return false;
        if (!DiyBlockTree.Move(BlockModel, blk, dir)) return false;
        return CompileFromBlocks(BlockModel);
    }

    /// 在整棵树里递归删除。
    public bool RemoveBlockFromTree(Block blk)
    {
        if (BlockModel == null || blk == null) return false;
        if (!DiyBlockTree.Remove(BlockModel, blk)) return false;
        return CompileFromBlocks(BlockModel);
    }

    /// 在同级位置复制一份（深拷贝）。
    public bool DuplicateBlockInTree(Block blk)
    {
        if (BlockModel == null || blk == null) return false;
        if (!DiyBlockTree.Duplicate(BlockModel, blk)) return false;
        return CompileFromBlocks(BlockModel);
    }

    /// 整棵树定位某个积木的父列表（UI 判断能否上下移/删除时用）。
    public List<Block> ParentContainerOf(Block blk)
        => BlockModel == null ? null : DiyBlockTree.FindParentContainer(BlockModel, blk);

    /// 某个积木在兄弟列表里的位置（-1 表示不在树里）。
    public int IndexOfBlock(Block blk)
    {
        var list = ParentContainerOf(blk);
        return list == null ? -1 : list.IndexOf(blk);
    }

    /// 当前第一顶事件帽下的动作块条数（供 UI 与门禁查询）。
    public int ActionCountOfHat(int hatIndex)
    {
        var hats = BlockModel?.Hats;
        if (hats == null || hatIndex < 0 || hatIndex >= hats.Count) return 0;
        return hats[hatIndex].Stacks?.Count ?? 0;
    }
}
```

### `src/Ui/Bridge/GameSessionStore.cs`

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Lang;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.Ui.Bridge;

/// 全局前端数据仓：加载卡包总表、卡池环境、构筑存档，并负责磁盘持久化。
public sealed class GameSessionStore
{
    public GlobalCatalog Catalog { get; private set; }
    public Dictionary<string, CardPoolConfig> PoolConfigs { get; } = new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string, CardPoolRuntime> PoolRuntimes { get; } = new(StringComparer.OrdinalIgnoreCase);

    /// PoolId → 该卡池来自的 .pool.json 绝对路径（保存时写回原文件）。
    public Dictionary<string, string> PoolFilePaths { get; } = new(StringComparer.OrdinalIgnoreCase);
    public List<ConstructedDeck> SavedDecks { get; } = new();
    public ChineseCardPrinter CardPrinter { get; private set; }

    /// 只读内容根（data/packs、data/pools 所在）。
    public string DataRoot { get; private set; } = "";

    /// 玩家存档根：exe 根目录下的 decks/。
    /// 而牌组必须可写。玩家在资源管理器里打开 exe 所在文件夹就能看到自己的牌组。
    public string DeckRoot { get; private set; } = "";

    /// 推导可写存档目录：优先 exe（可执行文件）所在目录下的 decks/。
    private string ResolveWritableDeckRoot()
    {
        // 判据只有一个：**这个目录里有 data/ 吗**。
        //   导出后 = exe 所在目录；开发期 = 仓库根。
        string exeDir = null;

        // 1) 优先：从程序集位置向上找带 data/ 的目录
        var dir0 = AppContext.BaseDirectory;
        for (int i = 0; i < 10 && !string.IsNullOrEmpty(dir0); i++)
        {
            if (Directory.Exists(Path.Combine(dir0, "data"))) { exeDir = dir0; break; }
            var parent = Path.GetDirectoryName(dir0);
            if (parent == dir0) break;
            dir0 = parent;
        }

        // 2) 兜底：真实 exe 所在目录
        if (string.IsNullOrEmpty(exeDir))
        {
            try
            {
                var procPath = Environment.ProcessPath;
                if (!string.IsNullOrEmpty(procPath) && File.Exists(procPath))
                    exeDir = Path.GetDirectoryName(procPath);
            }
            catch { }
        }

        if (string.IsNullOrEmpty(exeDir)) exeDir = Directory.GetCurrentDirectory();

        var decks = Path.Combine(exeDir, "decks");
        try { Directory.CreateDirectory(decks); }
        catch
        {
            // 实在写不了（只读安装目录）才退到用户目录
            decks = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                "Reshadow", "decks");
            Directory.CreateDirectory(decks);
        }
        return decks;
    }

    /// 加载全部内容。已加载过则直接返回（幂等）。
    public void Initialize()
    {
        if (Catalog != null) return;

        // 先把内容定位结果打出来 —— 打包后加载失败时这是唯一线索。
        // 用 Console 而不是 GD.Print：Bridge 层必须保持零 Godot 依赖，
        // 否则无头门禁工程将无法引用它。
        Console.WriteLine(ShadowverseFan.Ui.ContentPaths.Diagnose());

        var packsRoot = CardPackLoader.ResolvePacksRoot()
            ?? throw new DirectoryNotFoundException("找不到 data/packs 目录");

        // DataRoot = 只读内容根（data/packs / data/pools 所在）。
        // 那里没有写权限，所以**玩家存档不能写这里**。
        DataRoot = Directory.GetParent(packsRoot)?.FullName ?? packsRoot;

        // DeckRoot = 玩家可写根。固定落在 exe 根目录下的 decks/。
        // 开发期（从 .godot 目录跑）会推到仓库根的 decks/，同样可用。
        DeckRoot = ResolveWritableDeckRoot();

        // 1. 全量宇宙总表
        Catalog = GlobalCatalog.LoadAll(packsRoot);
        CardPrinter = new ChineseCardPrinter(Catalog.Glossary);

        // 2. 全部赛制卡池
        var poolsDir = Path.Combine(DataRoot, "pools");
        PoolFilePaths.Clear();
        foreach (var (cfg, path) in PoolConfigLoader.LoadAllPoolsWithPaths(poolsDir))
        {
            PoolConfigs[cfg.PoolId] = cfg;
            // 记住原文件：official-standard.pool.json 里的 id 是 "standard"，
            // 按 id 拼文件名会在磁盘上造出第二个同 id 文件互相打架。
            PoolFilePaths[cfg.PoolId] = path;

            // 卡池自定义的职业与计数器存在 .pool.json 里，不在 pack.json 里。
            // 自定义职业从勾选栏里消失，引用它的效果也拿不到符号。
            foreach (var cn in cfg.PoolClans ?? new List<string>())
            {
                if (string.IsNullOrWhiteSpace(cn)) continue;
                Catalog.Schema.Clan(cn, cfg.PoolId);
                Catalog.Lexicon.AddClan(cn);
            }
            foreach (var ctr in cfg.LeaderCounters ?? new List<KernelV3.Packs.PoolCounterDef>())
            {
                if (ctr == null || string.IsNullOrWhiteSpace(ctr.Name)) continue;
                Catalog.Schema.Counter(ctr.Name, cfg.PoolId);
                Catalog.Schema.CounterLimits[ctr.Name] = (ctr.Min, ctr.Max);
                if (!string.IsNullOrWhiteSpace(ctr.NameChs)) Catalog.Glossary.Add(ctr.Name, ctr.NameChs);
            }
            var built = CardPoolBuilder.Build(cfg, Catalog.Packs);
            if (built.Ok)
            {
                PoolRuntimes[cfg.PoolId] = built.Pool;

                // 卡号被自动隔离的卡：把「原号 -> 所属卡包」喂给找图器，
                // 让两张撞号的卡各自去自己的 cards/ 目录取立绘，绝不串图。
                foreach (var kv in built.ArtPackMap)
                    CardArtLoader.RegisterCardPack(kv.Key, kv.Value);
            }
        }

        // 3. 玩家构筑存档（写在 exe 旁的 decks/，不是只读的 data/）
        var decksDir = DeckRoot;
        Directory.CreateDirectory(decksDir);
        SavedDecks.Clear();
        SavedDecks.AddRange(PoolConfigLoader.LoadAllDecks(decksDir));
    }

    /// 取某个卡池的轻量视图；找不到时回落到第一个可用卡池。
    public CardPool GetPoolView(string poolId)
    {
        Initialize();
        if (!string.IsNullOrEmpty(poolId)
            && PoolRuntimes.TryGetValue(poolId, out var rt))
            return rt.ToCardPoolView();

        var fallback = PoolRuntimes.Values.FirstOrDefault();
        return fallback?.ToCardPoolView()
               ?? new CardPool { PoolId = poolId ?? "standard", Catalog = Catalog };
    }

    public CardPoolRuntime GetPoolRuntime(string poolId)
    {
        Initialize();
        if (!string.IsNullOrEmpty(poolId) && PoolRuntimes.TryGetValue(poolId, out var rt)) return rt;
        return PoolRuntimes.Values.FirstOrDefault();
    }

    /// 新建一副牌组并登记（不落盘，由 SaveDeck 负责）。
    public ConstructedDeck CreateDeck(string poolId, string leaderClan, string name)
    {
        var deck = new ConstructedDeck
        {
            DeckId = Guid.NewGuid().ToString("N").Substring(0, 8),
            Name = string.IsNullOrWhiteSpace(name)
                ? "新建" + SvWbClanName.Of(leaderClan) + "牌组"
                : name,
            PoolId = string.IsNullOrEmpty(poolId) ? "standard" : poolId,
            LeaderClan = string.IsNullOrEmpty(leaderClan) ? "中立" : leaderClan,
        };
        SavedDecks.Add(deck);
        return deck;
    }

    /// 把构筑存成 data/decks/{DeckId}.deck.json。
    public void SaveDeck(ConstructedDeck deck)
    {
        if (deck == null) return;
        Initialize();

        int idx = SavedDecks.FindIndex(d => d.DeckId == deck.DeckId);
        if (idx >= 0) SavedDecks[idx] = deck;
        else SavedDecks.Add(deck);

        var decksDir = DeckRoot;
        Directory.CreateDirectory(decksDir);
        var path = Path.Combine(decksDir, deck.DeckId + ".deck.json");

        var payload = new
        {
            deck_id = deck.DeckId,
            name = deck.Name,
            pool_id = deck.PoolId,
            leader_clan = deck.LeaderClan,
            chosen_extra_clans = deck.ChosenExtraClans,
            cards = deck.Cards.Select(c => new { card_id = c.cardId, count = c.count }).ToList(),
        };
        var json = JsonSerializer.Serialize(payload,
            new JsonSerializerOptions { WriteIndented = true });
        File.WriteAllText(path, json, new UTF8Encoding(false));
    }

    /// 重命名一副牌组。
    /// ConstructedDeck.Name 是 init-only，改不了 —— 必须重建一份并把原对象换掉。
    public ConstructedDeck RenameDeck(ConstructedDeck deck, string newName)
    {
        if (deck == null) return null;
        var renamed = new ConstructedDeck
        {
            DeckId = deck.DeckId,
            Name = string.IsNullOrWhiteSpace(newName) ? deck.Name : newName,
            PoolId = deck.PoolId,
            LeaderClan = deck.LeaderClan,
            ChosenExtraClans = new List<string>(deck.ChosenExtraClans ?? new List<string>()),
            Cards = new List<(int cardId, int count)>(deck.Cards ?? new List<(int, int)>()),
        };
        int idx = SavedDecks.FindIndex(d => d.DeckId == deck.DeckId);
        if (idx >= 0) SavedDecks[idx] = renamed;
        return renamed;
    }

    public void DeleteDeck(string deckId)
    {
        if (string.IsNullOrEmpty(deckId)) return;
        Initialize();
        SavedDecks.RemoveAll(d => d.DeckId == deckId);
        var path = Path.Combine(DeckRoot, deckId + ".deck.json");
        if (File.Exists(path)) File.Delete(path);
    }

    /// 复制一副牌组（新 DeckId，其余字段照抄）。
    public ConstructedDeck DuplicateDeck(ConstructedDeck src)
    {
        if (src == null) return null;
        var copy = new ConstructedDeck
        {
            DeckId = Guid.NewGuid().ToString("N").Substring(0, 8),
            Name = src.Name + " 副本",
            PoolId = src.PoolId,
            LeaderClan = src.LeaderClan,
            ChosenExtraClans = new List<string>(src.ChosenExtraClans ?? new List<string>()),
            Cards = new List<(int cardId, int count)>(src.Cards ?? new List<(int, int)>()),
        };
        SavedDecks.Add(copy);
        return copy;
    }

    // ---------------------------------------------------------------- DIY 落盘与热重载

    /// 重新扫描加载所有卡包与卡池（DIY 保存卡牌或改卡池规则后调用）。
    public void ReloadCatalogAndPools()
    {
        Catalog = null;
        PoolConfigs.Clear();
        PoolRuntimes.Clear();
        Initialize();
    }

    /// 把一张 DIY 编译好的 CardDef（以 reshadow_script 格式）写入指定卡包的 pack.json，
    public void SaveCardIntoPack(string packId, CardDef card, string scriptText)
    {
        if (card == null) return;
        Initialize();

        var packDir = Path.Combine(DataRoot, "packs", packId);
        Directory.CreateDirectory(packDir);
        var packFile = Path.Combine(packDir, "pack.json");

        CardPackDef pack = File.Exists(packFile)
            ? CardPackLoader.LoadFromFile(packFile)
            : new CardPackDef { PackId = packId, Name = packId, NativePoolId = "standard" };

        var entry = new CardRawEntry
        {
            CardId = card.CardId,
            NameEng = card.Name ?? ("DIY_" + card.CardId),
            NameChs = !string.IsNullOrWhiteSpace(card.NameChs) ? card.NameChs : card.Name,
            Kind = card.Kind,
            IsToken = card.IsToken,
            // 立绘来源必须落盘：另存新卡的卡号变了但图仍属原卡，
            // 不写这一行，重载后新卡去找不存在的 png，当场黑底。
            ArtCardId = card.ArtCardId > 0 ? card.ArtCardId : (card.CardId > 0 ? card.CardId : 0),
            Clan = card.Clan.IsValid ? card.Clan.Name : "中立",
            Traits = (card.Traits ?? Array.Empty<SymbolId<TraitTag>>())
                     .Select(t => t.Name).ToList(),
            Cost = card.BaseCost,
            Attack = card.BaseAttack,
            Life = card.BaseLife,
            // 204/206 号文档后，新存档统一写规范 AST 语法。
            // 不再作为写入格式。
            SourceFormat = "py_ast",
            Text = scriptText ?? "",
            DeckModifiers = card.DeckModifiers ?? new(),
            // 稀有度与常驻关键词必须带上：漏了它们，保存一张 DIY 卡
            // 会让这张卡（以及重写后的整个 cards 段）的稀有度归零。
            Rarity = card.Rarity,
            Keywords = (card.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>())
                       .Select(k => k.Name).ToList(),
        };

        int existing = pack.Cards.FindIndex(c => c.CardId == card.CardId);
        if (existing >= 0) pack.Cards[existing] = entry;
        else pack.Cards.Add(entry);

        // 整个 pack.json 重写：只需保留原有字段并替换 cards 段。
        // 只读派生字段也写进去，再读回来时字段多出来就报错。
        var json = SerializePacket(pack);
        File.WriteAllText(packFile, json, new UTF8Encoding(false));

        ReloadCatalogAndPools();
    }

    /// 把 CardPackDef 序列化回 pack.json。
    /// 两条铁律：
    ///   1) **kind 必须按 CardPackLoader 的编码写**（2=护符 3=法术 4=纹章 5=信仰 其余=随从），
    ///      不能直接 (int)CardKind —— 枚举里 Spell=1，而加载器把 1 当随从，
    private static string SerializePacket(CardPackDef pack)
    {
        var sb = new StringBuilder();
        sb.Append("{\n");
        sb.Append("  \"pack_id\": ").Append(JsonStr(pack.PackId)).Append(",\n");
        sb.Append("  \"name\": ").Append(JsonStr(pack.Name)).Append(",\n");
        sb.Append("  \"author\": ").Append(JsonStr(pack.Author ?? "")).Append(",\n");
        sb.Append("  \"version\": ").Append(JsonStr(pack.Version ?? "1.0.0")).Append(",\n");
        sb.Append("  \"native_pool_id\": ").Append(JsonStr(pack.NativePoolId ?? "standard")).Append(",\n");
        sb.Append("  \"dependencies\": ").Append(JsonArr(pack.Dependencies)).Append(",\n");
        sb.Append("  \"clans\": ").Append(JsonSymbolArr(pack.Clans)).Append(",\n");
        sb.Append("  \"traits\": ").Append(JsonSymbolArr(pack.Traits)).Append(",\n");
        sb.Append("  \"keywords\": ").Append(JsonSymbolArr(pack.Keywords)).Append(",\n");
        sb.Append("  \"counters\": ").Append(JsonCounterArr(pack.Counters)).Append(",\n");
        sb.Append("  \"stackable_amulets\": ").Append(JsonStackableArr(pack.StackableAmulets)).Append(",\n");
        sb.Append("  \"named_decks\": ").Append(JsonNamedDeckArr(pack.NamedDecks)).Append(",\n");
        sb.Append("  \"cards\": [\n");

        for (int i = 0; i < pack.Cards.Count; i++)
        {
            var c = pack.Cards[i];
            sb.Append("    {\n");
            sb.Append("      \"card_id\": ").Append(c.CardId).Append(",\n");
            if (!string.IsNullOrEmpty(c.LocalId))
                sb.Append("      \"local_id\": ").Append(JsonStr(c.LocalId)).Append(",\n");
            sb.Append("      \"name_eng\": ").Append(JsonStr(c.NameEng)).Append(",\n");
            sb.Append("      \"name_chs\": ").Append(JsonStr(c.NameChs ?? "")).Append(",\n");
            sb.Append("      \"kind\": ").Append(KindCode(c.Kind)).Append(",\n");
            sb.Append("      \"is_token\": ").Append(c.IsToken ? "true" : "false").Append(",\n");
            // 立绘来源：另存新卡 / 改号时图仍属原卡，不写这一行重载后就是黑底。
            if (c.ArtCardId > 0)
                sb.Append("      \"art_card_id\": ").Append(c.ArtCardId).Append(",\n");
            sb.Append("      \"clan\": ").Append(JsonStr(c.Clan ?? "中立")).Append(",\n");
            sb.Append("      \"traits\": ").Append(JsonArr(c.Traits)).Append(",\n");
            if (c.Keywords != null && c.Keywords.Count > 0)
                sb.Append("      \"keywords\": ").Append(JsonArr(c.Keywords)).Append(",\n");
            sb.Append("      \"cost\": ").Append(c.Cost).Append(",\n");
            sb.Append("      \"attack\": ").Append(c.Attack).Append(",\n");
            sb.Append("      \"life\": ").Append(c.Life).Append(",\n");
            // rarity：漏写这一行会把整个卡包里所有卡的稀有度清空。
            if (c.Rarity > 0)
                sb.Append("      \"rarity\": ").Append(c.Rarity).Append(",\n");
            sb.Append("      \"source_format\": ").Append(JsonStr(c.SourceFormat ?? "eng_cnl")).Append(",\n");

            if (c.DeckModifiers != null && c.DeckModifiers.Count > 0)
                sb.Append("      \"deck_modifiers\": ").Append(JsonDeckModArr(c.DeckModifiers)).Append(",\n");

            if (c.AltModes != null && c.AltModes.Count > 0)
                sb.Append("      \"alt_modes\": ").Append(JsonAltModeArr(c.AltModes)).Append(",\n");

            sb.Append("      \"text\": ").Append(JsonStr(c.Text ?? "")).Append("\n");
            sb.Append("    }").Append(i < pack.Cards.Count - 1 ? "," : "").Append("\n");
        }

        sb.Append("  ]\n");
        sb.Append("}\n");
        return sb.ToString();
    }

    /// CardKind → pack.json 的整数编码。
    /// 必须与 CardPackLoader 的读取侧严格对齐：2=护符 3=法术 4=纹章 5=信仰 其余=随从。
    private static int KindCode(CardKind k) => k switch
    {
        CardKind.Amulet => 2,
        CardKind.Spell => 3,
        CardKind.Crest => 4,
        CardKind.Faith => 5,
        _ => 1,
    };

    private static string JsonSymbolArr(IEnumerable<SymbolRawEntry> items)
    {
        if (items == null) return "[]";
        var parts = items.Where(x => x != null && !string.IsNullOrEmpty(x.Name))
            .Select(x => string.IsNullOrEmpty(x.NameChs)
                ? "{ \"name\": " + JsonStr(x.Name) + " }"
                : "{ \"name\": " + JsonStr(x.Name) + ", \"name_chs\": " + JsonStr(x.NameChs) + " }");
        return "[" + string.Join(", ", parts) + "]";
    }

    private static string JsonCounterArr(IEnumerable<CounterRawEntry> items)
    {
        if (items == null) return "[]";
        var parts = items.Where(x => x != null && !string.IsNullOrEmpty(x.Name))
            .Select(x => "{ \"name\": " + JsonStr(x.Name)
                       + ", \"name_chs\": " + JsonStr(x.NameChs ?? x.Name)
                       + ", \"min\": " + x.Min + ", \"max\": " + x.Max + " }");
        return "[" + string.Join(", ", parts) + "]";
    }

    private static string JsonStackableArr(IEnumerable<StackableAmuletSpec> items)
    {
        if (items == null) return "[]";
        var parts = items.Where(x => x != null).Select(x =>
            "{ \"counter_name\": " + JsonStr(x.CounterName)
            + ", \"default_token_card_id\": " + x.DefaultTokenCardId
            + ", \"match_trait_name\": " + JsonStr(x.MatchTraitName ?? "")
            + ", \"merge_policy\": " + JsonStr(x.MergePolicy.ToString())
            + ", \"protected_from_abilities\": " + (x.ProtectedFromAbilities ? "true" : "false") + " }");
        return "[" + string.Join(", ", parts) + "]";
    }

    private static string JsonNamedDeckArr(IEnumerable<NamedDeckRawDef> items)
    {
        if (items == null) return "[]";
        var parts = items.Where(x => x != null).Select(nd =>
        {
            var es = (nd.Entries ?? new List<NamedDeckEntryRaw>())
                .Select(e => "{ \"card_id\": " + e.CardId
                           + ", \"card_name\": " + JsonStr(e.CardName ?? "")
                           + ", \"copies\": " + e.Copies + " }");
            return "{ \"deck_name\": " + JsonStr(nd.DeckName)
                 + ", \"deck_name_chs\": " + JsonStr(nd.DeckNameChs ?? "")
                 + ", \"entries\": [" + string.Join(", ", es) + "] }";
        });
        return "[" + string.Join(", ", parts) + "]";
    }

    /// 构筑修正的序列化。
    /// kind 必须写 CardPackLoader.ParseDeckMods 认的**短名**（size / leader_life /
    /// allow_clan_choose …），不能写枚举名。加载器遇到不认识的 kind 会静默落到
    /// 另外必须带 clan 与 value2，否则「允许指定职业」「超进化点」这些字段会丢。
    private static string JsonDeckModArr(IEnumerable<DeckBuildModifier> items)
    {
        if (items == null) return "[]";
        var parts = items.Where(x => x != null).Select(m =>
        {
            string kindStr = m.Kind switch
            {
                DeckModKind.ModifyDeckSize => "size",
                DeckModKind.ModifyLeaderStartLife => "leader_life",
                DeckModKind.ModifyStartingHandSize => "hand",
                DeckModKind.ModifyStartEvolvePoints => m.Value2 != 0 && m.Value == 0 ? "sep" : "ep",
                DeckModKind.OverrideSelfCopyLimit => "self_copy",
                DeckModKind.AllowSpecificClan => "allow_clan_fixed",
                DeckModKind.AllowChosenClans => "allow_clan_choose",
                _ => "size",
            };
            int val = kindStr == "sep" ? m.Value2 : m.Value;
            return "{ \"kind\": " + JsonStr(kindStr)
                 + ", \"value\": " + val
                 + ", \"value2\": " + m.Value2
                 + ", \"clan\": " + JsonStr(m.TargetClan ?? "")
                 + ", \"stack_per_copy\": " + (m.StackPerCopy ? "true" : "false")
                 + ", \"exclusive_group\": " + JsonStr(m.ExclusiveGroup ?? "") + " }";
        });
        return "[" + string.Join(", ", parts) + "]";
    }

    private static string JsonAltModeArr(IEnumerable<AltModeRawEntry> items)
    {
        if (items == null) return "[]";
        var parts = items.Where(x => x != null).Select(a =>
            "{ \"type_eng\": " + JsonStr(a.TypeEng ?? "")
            + ", \"cost\": " + a.Cost
            + ", \"text_eng\": " + JsonStr(a.TextEng ?? "") + " }");
        return "[" + string.Join(", ", parts) + "]";
    }

    private static string JsonStr(string s)
    {
        if (s == null) return "\"\"";
        var sb = new StringBuilder("\"");
        foreach (var ch in s)
        {
            switch (ch)
            {
                case '\"': sb.Append("\\\""); break;
                case '\\': sb.Append("\\\\"); break;
                case '\n': sb.Append("\\n"); break;
                case '\r': break;
                case '\t': sb.Append("\\t"); break;
                default: sb.Append(ch); break;
            }
        }
        sb.Append("\"");
        return sb.ToString();
    }

    private static string JsonArr(IEnumerable<string> items)
    {
        if (items == null) return "[]";
        return "[" + string.Join(", ", items.Where(x => x != null).Select(JsonStr)) + "]";
    }

    private static string JsonNameArr(IEnumerable<string> items)
    {
        if (items == null) return "[]";
        return "[" + string.Join(", ", items.Where(x => x != null)
                                     .Select(x => "{ \"name\": " + JsonStr(x) + " }")) + "]";
    }

    /// 把一份 MatchRules 写回 data/pools/&lt;id&gt;.pool.json 并热重载。
    public bool SavePoolRules(string poolId, MatchRules rules, out string message)
    {
        message = "";
        Initialize();
        if (!PoolConfigs.TryGetValue(poolId, out var cfg))
        {
            message = "找不到卡池 " + poolId;
            return false;
        }

        var poolsDir = Path.Combine(DataRoot, "pools");
        Directory.CreateDirectory(poolsDir);

        // 优先写回原文件。PoolId 与文件名未必同名
        // 按 id 拼名会造出第二个同 id 文件，两边的规则互相覆盖。
        var path = PoolFilePaths.TryGetValue(poolId, out var existingPath)
                   && !string.IsNullOrEmpty(existingPath)
            ? existingPath
            : Path.Combine(poolsDir, poolId + ".pool.json");

        var sb = new StringBuilder();
        sb.Append("{\n");
        sb.Append("  \"pool_id\": ").Append(JsonStr(cfg.PoolId)).Append(",\n");
        sb.Append("  \"name\": ").Append(JsonStr(cfg.Name ?? cfg.PoolId)).Append(",\n");
        sb.Append("  \"enabled_packs\": ").Append(JsonArr(cfg.EnabledPackIds)).Append(",\n");

        // 卡池级职业与主战者计数器（165 专题二断链 A）。
        // 不写回的话，界面上勾选的职业与新增的计数器在下一次重载时全部丢失。
        sb.Append("  \"pool_clans\": ").Append(JsonArr(cfg.PoolClans ?? new List<string>())).Append(",\n");
        sb.Append("  \"leader_counters\": [\n");
        var ctrs = (cfg.LeaderCounters ?? new List<ShadowverseFan.KernelV3.Packs.PoolCounterDef>())
            .Where(x => x != null && !x.IsBuiltin).ToList();
        for (int ci = 0; ci < ctrs.Count; ci++)
        {
            var c = ctrs[ci];
            sb.Append("    { \"name\": ").Append(JsonStr(c.Name))
              .Append(", \"name_chs\": ").Append(JsonStr(c.NameChs ?? ""))
              .Append(", \"min\": ").Append(c.Min)
              .Append(", \"max\": ").Append(c.Max)
              .Append(", \"initial\": ").Append(c.Initial)
              .Append(", \"lifecycle\": ").Append(JsonStr(c.Lifecycle.ToString()))
              // 规则脚本必须落盘，否则玩家配好的计数器触发条件重载后全丢（179 号文档 C6）
              .Append(", \"rules_script\": ").Append(JsonStr(c.RulesScript ?? ""))
              .Append(" }").Append(ci < ctrs.Count - 1 ? ",\n" : "\n");
        }
        sb.Append("  ],\n");
        sb.Append("  \"rules\": {\n");

        var props = typeof(MatchRules).GetProperties()
            .Where(p => p.CanRead && p.CanWrite && p.GetIndexParameters().Length == 0)
            .OrderBy(p => p.Name, StringComparer.Ordinal)
            .ToList();

        for (int i = 0; i < props.Count; i++)
        {
            var p = props[i];
            object v;
            try { v = p.GetValue(rules); }
            catch { continue; }
            if (v == null) continue;

            // 字段名转 snake_case，与现有 pool.json 的写法一致
            sb.Append("    \"").Append(ToSnake(p.Name)).Append("\": ");
            if (v is bool b) sb.Append(b ? "true" : "false");
            else if (v is int n) sb.Append(n);
            else if (v is string sv) sb.Append(JsonStr(sv));
            else sb.Append(JsonStr(v.ToString()));
            sb.Append(i < props.Count - 1 ? ",\n" : "\n");
        }

        sb.Append("  },\n");

        // 具名牌组归属卡池：写回时必须原样带上，否则保存一次卡池规则
        // 就会把 .pool.json 里的 named_decks 整段抹掉。
        sb.Append("  \"named_decks\": [");
        var nds = cfg.NamedDecks ?? new List<NamedDeckRawDef>();
        if (nds.Count == 0) sb.Append("],\n");
        else
        {
            sb.Append('\n');
            for (int i = 0; i < nds.Count; i++)
            {
                var nd = nds[i];
                sb.Append("    {\n");
                sb.Append("      \"deck_name\": ").Append(JsonStr(nd.DeckName)).Append(",\n");
                sb.Append("      \"deck_name_chs\": ").Append(JsonStr(nd.DeckNameChs ?? "")).Append(",\n");
                sb.Append("      \"entries\": [");
                var es = nd.Entries ?? new List<NamedDeckEntryRaw>();
                if (es.Count == 0) sb.Append("]\n");
                else
                {
                    sb.Append('\n');
                    for (int k = 0; k < es.Count; k++)
                    {
                        var e = es[k];
                        sb.Append("        { \"card_id\": ").Append(e.CardId)
                          .Append(", \"card_name\": ").Append(JsonStr(e.CardName ?? ""))
                          .Append(", \"copies\": ").Append(e.Copies).Append(" }")
                          .Append(k < es.Count - 1 ? ",\n" : "\n");
                    }
                    sb.Append("      ]\n");
                }
                sb.Append("    }").Append(i < nds.Count - 1 ? ",\n" : "\n");
            }
            sb.Append("  ],\n");
        }

        // 末尾补一个无害字段收尾，保证上一段逗号合法。
        sb.Append("  \"_rev\": \"reshadow\"\n");
        sb.Append("}\n");

        File.WriteAllText(path, sb.ToString(), new UTF8Encoding(false));

        ReloadCatalogAndPools();
        message = "已保存卡池 [" + poolId + "] 的 " + props.Count + " 项规则并热重载";
        return true;
    }

    private static string ToSnake(string name)
    {
        var sb = new StringBuilder();
        for (int i = 0; i < name.Length; i++)
        {
            char c = name[i];
            if (char.IsUpper(c) && i > 0) sb.Append('_');
            sb.Append(char.ToLowerInvariant(c));
        }
        return sb.ToString();
    }

    // ================================================================ 卡包 / 卡池 CRUD

    /// 新建空白卡包，或更新已有卡包的元信息（保留其卡牌与符号表）。
    public bool CreateOrUpdatePack(string packId, string name, string author, string nativePoolId,
                                   out string message)
    {
        message = "";
        if (string.IsNullOrWhiteSpace(packId)) { message = "卡包 ID 不能为空"; return false; }
        packId = packId.Trim();
        Initialize();

        var packDir = Path.Combine(DataRoot, "packs", packId);
        Directory.CreateDirectory(packDir);
        Directory.CreateDirectory(Path.Combine(packDir, "cards"));
        var packFile = Path.Combine(packDir, "pack.json");

        // 所属卡池**必须显式指定**：卡包不能凭空存在，它一定属于某个卡池。
        // 而 CardPoolBuilder 有「原生池脱离就拒绝构建」的铁律 —— 整座池当场炸掉。
        if (string.IsNullOrWhiteSpace(nativePoolId))
        { message = "必须指定所属卡池"; return false; }
        string nativeId = nativePoolId.Trim();
        if (!PoolConfigs.ContainsKey(nativeId))
        { message = "卡池 [" + nativeId + "] 不存在，无法把卡包挂上去"; return false; }

        CardPackDef existing = File.Exists(packFile) ? CardPackLoader.LoadFromFile(packFile) : null;
        var pack = new CardPackDef
        {
            PackId = packId,
            Name = string.IsNullOrWhiteSpace(name) ? packId : name.Trim(),
            Author = author?.Trim() ?? "",
            Version = existing?.Version ?? "1.0.0",
            NativePoolId = nativeId,
            Dependencies = existing?.Dependencies ?? new(),
            Traits = existing?.Traits ?? new(),
            Clans = existing?.Clans ?? new(),
            Keywords = existing?.Keywords ?? new(),
            Counters = existing?.Counters ?? new(),
            StackableAmulets = existing?.StackableAmulets ?? new(),
            NamedDecks = existing?.NamedDecks ?? new(),
            Cards = existing?.Cards ?? new(),
        };

        File.WriteAllText(packFile, SerializePacket(pack), new UTF8Encoding(false));

        // 断链 1（168 验收）：新包必须自动进原生卡池的启用列表。
        // CardPoolBuilder 有一条铁律：某卡包的 NativePoolId 指向本卡池、
        // 表现为「新建空卡包后卡池消失了」。
        if (PoolConfigs.TryGetValue(pack.NativePoolId, out var nativeCfg) &&
            !nativeCfg.EnabledPackIds.Any(x => string.Equals(x, packId, StringComparison.OrdinalIgnoreCase)))
        {
            nativeCfg.EnabledPackIds.Add(packId);
            SavePoolRules(nativeCfg.PoolId, nativeCfg.Rules, out _);
            // 这里曾经写成 PoolConfigs[packId] = nativeCfg —— 把包 ID 当成卡池 ID 塞进字典，
            // nativeCfg 已经在 PoolConfigs[nativeCfg.PoolId] 里，不需要再写一次。
        }

        ReloadCatalogAndPools();
        message = existing == null ? $"已新建空白卡包 [{packId}]" : $"已更新卡包 [{packId}] 信息";
        return true;
    }

    /// 删除整个卡包。官方核心包不可删，并会从所有卡池的启用列表里摘掉。
    public bool DeletePack(string packId, out string message)
    {
        message = "";
        if (string.IsNullOrWhiteSpace(packId)) { message = "未选择卡包"; return false; }
        if (string.Equals(packId, "official-sv", StringComparison.OrdinalIgnoreCase))
        { message = "官方卡包 [official-sv] 不可删除"; return false; }

        var packDir = Path.Combine(DataRoot, "packs", packId);
        if (Directory.Exists(packDir)) Directory.Delete(packDir, recursive: true);

        // 同步从所有卡池的启用列表移除，否则卡池会因「引用了不存在的包」而建不起来。
        foreach (var kv in PoolConfigs.ToList())
        {
            if (kv.Value.EnabledPackIds.RemoveAll(x => string.Equals(x, packId, StringComparison.OrdinalIgnoreCase)) > 0)
                SavePoolRules(kv.Key, kv.Value.Rules, out _);
        }

        ReloadCatalogAndPools();
        message = $"已删除卡包 [{packId}]";
        return true;
    }

    /// 从指定卡包里删掉一张卡。
    public bool DeleteCardFromPack(string packId, int cardId, out string message)
    {
        message = "";
        var packFile = Path.Combine(DataRoot, "packs", packId ?? "", "pack.json");
        if (!File.Exists(packFile)) { message = "找不到卡包文件"; return false; }

        var pack = CardPackLoader.LoadFromFile(packFile);
        int removed = pack.Cards.RemoveAll(c => c.CardId == cardId);
        if (removed == 0) { message = $"卡包 [{packId}] 中未找到卡号 {cardId}"; return false; }

        File.WriteAllText(packFile, SerializePacket(pack), new UTF8Encoding(false));
        ReloadCatalogAndPools();
        message = $"已从 [{packId}] 删除卡牌 {cardId}";
        return true;
    }

    /// 整体保存一个卡池（名称 / 启用卡包 / 规则 / 具名牌组）。
    public bool SavePoolConfigFull(
        string poolId, string poolName, List<string> enabledPacks,
        MatchRules rules, List<NamedDeckRawDef> namedDecks, out string message,
        List<string> poolClans = null, List<ShadowverseFan.KernelV3.Packs.PoolCounterDef> leaderCounters = null,
        Dictionary<string, string> poolClanNames = null)
    {
        message = "";
        if (string.IsNullOrWhiteSpace(poolId)) { message = "卡池 ID 不能为空"; return false; }
        poolId = poolId.Trim();
        Initialize();

        var updated = new CardPoolConfig
        {
            PoolId = poolId,
            Name = string.IsNullOrWhiteSpace(poolName) ? poolId : poolName.Trim(),
            EnabledPackIds = enabledPacks ?? new List<string> { "official-sv" },
            Rules = rules ?? MatchRules.CreateStandard(),
            NamedDecks = namedDecks ?? new List<NamedDeckRawDef>(),
            // 职业与主战者计数器归属卡池（164 专题二）。
            // 不传就沿用已有值：只改规则的调用方不该把它们抹掉。
            PoolClans = poolClans ?? (PoolConfigs.TryGetValue(poolId, out var prev) ? prev.PoolClans : new List<string>()),
            LeaderCounters = leaderCounters ?? (PoolConfigs.TryGetValue(poolId, out var prev2) ? prev2.LeaderCounters : new List<ShadowverseFan.KernelV3.Packs.PoolCounterDef>()),
        };
        PoolConfigs[poolId] = updated;
        return SavePoolRules(poolId, updated.Rules, out message);
    }


    /// 把卡池连同它启用的全部卡包导出成单个 JSON（167 专项二）。
    public bool ExportPoolBundleToFile(string poolId, string targetFilePath, out string message)
    {
        message = "";
        Initialize();
        if (!PoolConfigs.TryGetValue(poolId, out var cfg))
        {
            message = "找不到卡池 [" + poolId + "]";
            return false;
        }

        try
        {
            var bundle = new System.Text.Json.Nodes.JsonObject
            {
                ["bundle_format"] = "reshadow_pool_bundle_v1",
            };

            // 1) 卡池自身：优先读原文件，保证字段一个不漏
            string poolPath = PoolFilePaths.TryGetValue(poolId, out var p) && File.Exists(p)
                ? p : Path.Combine(DataRoot, "pools", poolId + ".pool.json");
            if (!File.Exists(poolPath)) SavePoolRules(poolId, cfg.Rules, out _);
            bundle["pool"] = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(poolPath, System.Text.Encoding.UTF8));

            // 2) 依赖闭包：把启用包 + 它们依赖的包全部收进来
            var wanted = new List<string>();
            void Collect(string id)
            {
                if (string.IsNullOrWhiteSpace(id) || wanted.Contains(id)) return;
                if (!Catalog.Packs.TryGetValue(id, out var pk)) return;
                wanted.Add(id);
                foreach (var dep in pk.Dependencies ?? new List<string>()) Collect(dep);
            }
            foreach (var id in cfg.EnabledPackIds ?? new List<string>()) Collect(id);

            var packsArr = new System.Text.Json.Nodes.JsonArray();
            foreach (var id in wanted)
            {
                string packPath = Path.Combine(DataRoot, "packs", id, "pack.json");
                if (!File.Exists(packPath)) continue;
                packsArr.Add(System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(packPath, System.Text.Encoding.UTF8)));
            }
            bundle["packs"] = packsArr;

            var opt = new System.Text.Json.JsonSerializerOptions
            {
                WriteIndented = true,
                Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            };
            File.WriteAllText(targetFilePath, bundle.ToJsonString(opt) + "\n", new System.Text.UTF8Encoding(false));
            message = "已导出卡池【" + (cfg.Name ?? poolId) + "】含 " + packsArr.Count + " 个卡包";
            return true;
        }
        catch (Exception ex)
        {
            message = "导出失败：" + ex.Message;
            return false;
        }
    }

    /// 导入单个 JSON 整合包（167 专项二）。
    public bool ImportPoolBundleFromFile(string sourceFilePath, out string message)
    {
        message = "";
        Initialize();
        try
        {
            if (!File.Exists(sourceFilePath)) { message = "文件不存在"; return false; }
            var root = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(sourceFilePath, System.Text.Encoding.UTF8));
            if (root == null) { message = "文件内容为空"; return false; }
            string fmt = root["bundle_format"]?.GetValue<string>();
            if (fmt != "reshadow_pool_bundle_v1")
            {
                message = "不是卡池整合包（bundle_format=" + (fmt ?? "缺失") + "）";
                return false;
            }

            string poolsDir = Path.Combine(DataRoot, "pools");
            Directory.CreateDirectory(poolsDir);

            // 1) 先落卡包：建池时要用它们
            int packCount = 0;
            if (root["packs"] is System.Text.Json.Nodes.JsonArray packs)
            {
                var opt = new System.Text.Json.JsonSerializerOptions
                {
                    WriteIndented = true,
                    Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
                };
                foreach (var pk in packs)
                {
                    string pid = pk?["pack_id"]?.GetValue<string>();
                    if (string.IsNullOrWhiteSpace(pid)) continue;
                    string dir = Path.Combine(DataRoot, "packs", pid);
                    Directory.CreateDirectory(dir);
                    File.WriteAllText(Path.Combine(dir, "pack.json"),
                                      pk.ToJsonString(opt) + "\n", new System.Text.UTF8Encoding(false));
                    packCount++;
                }
            }

            // 2) 再落卡池配置
            string poolId = root["pool"]?["pool_id"]?.GetValue<string>();
            if (string.IsNullOrWhiteSpace(poolId)) { message = "卡池缺少 pool_id"; return false; }
            var pOpt = new System.Text.Json.JsonSerializerOptions
            {
                WriteIndented = true,
                Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            };
            File.WriteAllText(Path.Combine(poolsDir, poolId + ".pool.json"),
                              root["pool"].ToJsonString(pOpt) + "\n", new System.Text.UTF8Encoding(false));

            ReloadCatalogAndPools();
            message = "已导入卡池 [" + poolId + "] 与 " + packCount + " 个卡包";
            return true;
        }
        catch (Exception ex)
        {
            message = "导入失败：" + ex.Message;
            return false;
        }
    }


    /// 把一个自定义符号（兵种 / 计数器）写进指定卡包并落盘。
    public bool AddPackSymbolEntry(string packId, string kind, string name,
                                   int min, int max, out string message)
        => AddPackSymbolEntry(packId, kind, name, null, min, max, out message);

    /// 往卡包写入一个词条（兵种 / 计数器）。
    /// nameChs 必须一起落盘（181 号文档 4）：方法末尾会立即
    public bool AddPackSymbolEntry(string packId, string kind, string name,
                                   string nameChs, int min, int max, out string message)
    {
        message = "";
        if (string.IsNullOrWhiteSpace(packId) || string.IsNullOrWhiteSpace(name))
        { message = "卡包或名称为空"; return false; }

        try
        {
            string file = Path.Combine(DataRoot, "packs", packId, "pack.json");
            if (!File.Exists(file)) { message = "找不到卡包 " + packId; return false; }

            var node = System.Text.Json.Nodes.JsonNode.Parse(File.ReadAllText(file, System.Text.Encoding.UTF8))
                       as System.Text.Json.Nodes.JsonObject;
            if (node == null) { message = "卡包文件格式异常"; return false; }

            string key = kind == "counters" ? "counters" : "traits";
            if (node[key] is not System.Text.Json.Nodes.JsonArray arr)
            {
                arr = new System.Text.Json.Nodes.JsonArray();
                node[key] = arr;
            }
            foreach (var e in arr)
                if (string.Equals(e?["name"]?.GetValue<string>(), name, StringComparison.OrdinalIgnoreCase))
                { message = "已存在：" + name; return true; }

            var entry = new System.Text.Json.Nodes.JsonObject { ["name"] = name };
            // 中文显示名一并写入，否则热重载后 Glossary 里没有它（181 号文档 4）。
            if (!string.IsNullOrWhiteSpace(nameChs)
                && !string.Equals(nameChs, name, StringComparison.Ordinal))
                entry["name_chs"] = nameChs;
            if (kind == "counters")
            {
                entry["min"] = min;
                entry["max"] = max;
            }
            arr.Add(entry);

            var opt = new System.Text.Json.JsonSerializerOptions
            {
                WriteIndented = true,
                Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            };
            File.WriteAllText(file, node.ToJsonString(opt) + "\n", new UTF8Encoding(false));
            ReloadCatalogAndPools();
            message = "已写入卡包 " + packId;
            return true;
        }
        catch (Exception ex)
        {
            message = "写入失败：" + ex.Message;
            return false;
        }
    }


    /// 把卡包数据里的旧职业名换成新名。
    public bool RenameClanInPacks(string oldName, string newName, out string message)
        => RenameClanInPacks(oldName, newName, null, out message);

    /// 重命名职业。
    /// 由卡池编辑器调用时必须传入该卡池的 EnabledPackIds —— 早先无条件全盘扫
    public bool RenameClanInPacks(string oldName, string newName,
                                  IEnumerable<string> targetPackIds, out string message)
    {
        message = "";
        if (string.IsNullOrWhiteSpace(oldName) || string.IsNullOrWhiteSpace(newName))
        { message = "名称不能为空"; return false; }

        // 目标包集合：null = 全部非官方包；否则严格限定。
        HashSet<string> allowed = null;
        if (targetPackIds != null)
            allowed = new HashSet<string>(targetPackIds, StringComparer.OrdinalIgnoreCase);

        int touched = 0;
        try
        {
            string root = Path.Combine(DataRoot, "packs");
            if (!Directory.Exists(root)) { message = "没有卡包目录"; return false; }

            var opt = new System.Text.Json.JsonSerializerOptions
            {
                WriteIndented = true,
                Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
            };

            foreach (var dir in Directory.GetDirectories(root))
            {
                // 官方核心包不参与改名：那是编译产物，改了就与数据源脱节。
                string dirName = Path.GetFileName(dir);
                if (string.Equals(dirName, "official-sv", StringComparison.OrdinalIgnoreCase))
                    continue;
                // 限定卡池时只处理该池启用的包，绝不跨池误伤（179 号文档 C5c）。
                if (allowed != null && !allowed.Contains(dirName)) continue;
                string file = Path.Combine(dir, "pack.json");
                if (!File.Exists(file)) continue;
                string raw = File.ReadAllText(file, System.Text.Encoding.UTF8);
                if (!raw.Contains(oldName, StringComparison.Ordinal)) continue;

                var node = System.Text.Json.Nodes.JsonNode.Parse(raw) as System.Text.Json.Nodes.JsonObject;
                if (node == null) continue;

                // clans 声明
                if (node["clans"] is System.Text.Json.Nodes.JsonArray arr)
                    foreach (var e in arr)
                        if (e is System.Text.Json.Nodes.JsonObject o &&
                            string.Equals(o["name"]?.GetValue<string>(), oldName, StringComparison.Ordinal))
                            o["name"] = newName;

                // 卡片头部 clan=
                if (node["cards"] is System.Text.Json.Nodes.JsonArray cards)
                    foreach (var e in cards)
                    {
                        if (e is not System.Text.Json.Nodes.JsonObject c) continue;
                        string cl = c["clan"]?.GetValue<string>();
                        if (string.Equals(cl, oldName, StringComparison.Ordinal))
                        {
                            c["clan"] = newName;
                            string txt = c["text"]?.GetValue<string>();
                            if (!string.IsNullOrEmpty(txt))
                                c["text"] = txt.Replace("clan=" + oldName, "clan=" + newName);
                            touched++;
                        }
                    }

                File.WriteAllText(file, node.ToJsonString(opt) + "\n", new UTF8Encoding(false));
            }

            ReloadCatalogAndPools();
            message = "已把卡包里的「" + oldName + "」改为「" + newName + "」（" + touched + " 张卡）";
            return true;
        }
        catch (Exception ex)
        {
            message = "改名失败：" + ex.Message;
            return false;
        }
    }

    /// 删除一个卡池。标准卡池不可删。
    public bool DeletePool(string poolId, out string message)
    {
        message = "";
        if (string.Equals(poolId, "standard", StringComparison.OrdinalIgnoreCase))
        { message = "标准卡池 [standard] 不可删除"; return false; }

        if (PoolFilePaths.TryGetValue(poolId, out var path) && File.Exists(path))
            File.Delete(path);
        else
        {
            var fallback = Path.Combine(DataRoot, "pools", poolId + ".pool.json");
            if (File.Exists(fallback)) File.Delete(fallback);
        }

        PoolConfigs.Remove(poolId);
        PoolFilePaths.Remove(poolId);
        ReloadCatalogAndPools();
        message = $"已删除卡池 [{poolId}]";
        return true;
    }
}
```

### `src/Ui/CardArtLoader.cs`

```csharp
using System.Collections.Generic;
using System.IO;
using Godot;

namespace ShadowverseFan.Ui;

/// 立绘加载器（Godot 侧）。
/// 因为 Image / ImageTexture 是 Godot 类型，不能污染 Bridge 层。
/// **必须缓存**：一张立绘 PNG 动辄 70 万字节，解码 + 建纹理要几十毫秒。
public static class CardArtLoader
{
    private static readonly Dictionary<int, Texture2D> _cache = new();

    /// cardId -> 所属卡包（让 ResolveArtFile 优先查该包自己的 cards/）。
    private static readonly Dictionary<int, string> _cardPackId = new();

    /// 登记某张卡属于哪个卡包（卡池构建时调用，供查找立绘时优先定位）。
    public static void RegisterCardPack(int cardId, string packId)
    {
        if (cardId > 0 && !string.IsNullOrEmpty(packId)) _cardPackId[cardId] = packId;
    }
    private static readonly HashSet<int> _missing = new();

    /// 加载一张卡牌立绘：先读 exe 旁热加载的 png，再退回 pck 内的 res://。
    public static Texture2D Load(int cardId)
    {
        // 玩家切换过异画版本时走变体路径（一处切换，手牌/详情/棋子全生效）。
        // 默认 0 号变体仍走原来的 _cache 快路径，行为不变。
        int variant = GetPreferredVariant(cardId);
        if (variant != 0) return LoadVariant(cardId, variant, evolved: false);

        if (_cache.TryGetValue(cardId, out var cached)) return cached;
        if (_missing.Contains(cardId)) return null;

        var tex = LoadUncached(cardId);
        if (tex != null) _cache[cardId] = tex;
        else _missing.Add(cardId);
        return tex;
    }

    /// 统一的高清纹理构建：Any 立绘在缩放到手牌（88×116）或棋子（84×109）时，
    private static Texture2D CreateHighQualityTexture(Image img)
    {
        if (img == null || img.IsEmpty()) return null;
        try
        {
            if (img.IsCompressed()) img.Decompress();
            img.Convert(Image.Format.Rgba8);
            img.GenerateMipmaps();
            // 注意：这里必须是 ImageTexture.CreateFromImage，
            // 不能在辅助方法内部再调自己（会无限递归爆栈）。
            return ImageTexture.CreateFromImage(img);
        }
        catch
        {
            // 生成 Mipmaps 失败不该让立绘整个消失：退回无 Mipmap 的原图。
            return ImageTexture.CreateFromImage(img);
        }
    }

    /// res:// 分支的补救（188 号文档 缺陷三 ②）：
    private static Texture2D UpgradeResourceTexture(Texture2D tex)
    {
        if (tex == null) return null;
        try
        {
            var img = tex.GetImage();
            if (img == null || img.IsEmpty()) return tex;
            var dup = img.Duplicate() as Image;
            if (dup == null) return tex;
            return CreateHighQualityTexture(dup) ?? tex;
        }
        catch { return tex; }
    }

    private static readonly System.Collections.Generic.Dictionary<(int, bool), Texture2D> _circleCache = new();

    /// 取卡面立绘的**居中方形**部分，裁成圆形透明底纹理（给纹章 / 信仰圆槽用）。
    public static Texture2D LoadCircleCenter(int cardId, bool evolved = false)
    {
        if (cardId <= 0) return null;
        var key = (cardId, evolved);
        if (_circleCache.TryGetValue(key, out var cached)) return cached;

        Texture2D result = null;
        try
        {
            var tex = evolved ? (LoadEvolved(cardId) ?? Load(cardId)) : Load(cardId);
            var img = tex?.GetImage();
            if (img != null && !img.IsEmpty())
            {
                var dup = img.Duplicate() as Image;
                if (dup != null)
                {
                    if (dup.IsCompressed()) dup.Decompress();
                    dup.Convert(Image.Format.Rgba8);

                    // 取居中正方形，再按圆裁掉四角。
                    int side = Mathf.Min(dup.GetWidth(), dup.GetHeight());
                    int sx = (dup.GetWidth() - side) / 2;
                    int sy = (dup.GetHeight() - side) / 2;
                    var sq = dup.GetRegion(new Rect2I(sx, sy, side, side));
                    var round = MakeRound(sq, 96);
                    if (round != null) result = CreateHighQualityTexture(round);
                }
            }
        }
        catch { }

        _circleCache[key] = result;
        return result;
    }

    /// 把方形图缩放到 size×size，并按内切圆把圆外像素清零。
    private static Image MakeRound(Image square, int size)
    {
        if (square == null || square.IsEmpty()) return null;
        var scaled = square.Duplicate() as Image;
        if (scaled == null) return null;
        scaled.Resize(size, size, Image.Interpolation.Bilinear);
        scaled.Convert(Image.Format.Rgba8);

        float r = size / 2f;
        // 边缘留 0.5px 过渡带，避免硬锯齿。
        const float feather = 0.8f;
        for (int y = 0; y < size; y++)
            for (int x = 0; x < size; x++)
            {
                float dx = x + 0.5f - r;
                float dy = y + 0.5f - r;
                float d = Mathf.Sqrt(dx * dx + dy * dy);
                if (d <= r - feather) continue;
                var c = scaled.GetPixel(x, y);
                float a = d >= r ? 0f : (r - d) / feather;
                scaled.SetPixel(x, y, new Color(c.R, c.G, c.B, c.A * a));
            }

        scaled.GenerateMipmaps();
        return scaled;
    }

    /// 清空圆形立绘缓存（换素材后用）。
    public static void ClearCircleCache() => _circleCache.Clear();

    private static Texture2D LoadUncached(int cardId)
    {
        try
        {
            var abs = ContentPaths.CardArtPath(cardId);
            if (File.Exists(abs))
            {
                var img = Image.LoadFromFile(abs);
                if (img != null && img.GetWidth() > 0 && img.GetHeight() > 0)
                    return CreateHighQualityTexture(img);
            }
        }
        catch { }

        try
        {
            string resPath = "res://assets/cards/" + cardId + ".png";
            if (ResourceLoader.Exists(resPath)) return UpgradeResourceTexture(GD.Load<Texture2D>(resPath));
        }
        catch { }

        return null;
    }

    private static readonly Dictionary<int, Texture2D> _evolvedCache = new();
    private static readonly HashSet<int> _evolvedMissing = new();

    /// 加载一张卡的**进化后**立绘（assets/cards/&lt;id&gt;_e.png）。
    public static Texture2D LoadEvolved(int cardId)
    {
        int variant = GetPreferredVariant(cardId);
        if (variant != 0) return LoadVariant(cardId, variant, evolved: true);

        if (_evolvedCache.TryGetValue(cardId, out var cached)) return cached;
        if (_evolvedMissing.Contains(cardId)) return null;

        var tex = LoadEvolvedUncached(cardId);
        if (tex != null) _evolvedCache[cardId] = tex;
        else _evolvedMissing.Add(cardId);
        return tex;
    }

    private static Texture2D LoadEvolvedUncached(int cardId)
    {
        try
        {
            var abs = ContentPaths.CardArtPath(cardId, evolved: true);
            if (File.Exists(abs))
            {
                var img = Image.LoadFromFile(abs);
                if (img != null && img.GetWidth() > 0 && img.GetHeight() > 0)
                    return CreateHighQualityTexture(img);
            }
        }
        catch { }

        try
        {
            string resPath = "res://assets/cards/" + cardId + "_e.png";
            if (ResourceLoader.Exists(resPath)) return UpgradeResourceTexture(GD.Load<Texture2D>(resPath));
        }
        catch { }

        return null;
    }


    // ---------------------------------------------------------------- 多变体异画（126 轮）

    /// cardId -> 当前选用立绘变体代号（0=原画，3=异画I，5=异画II…）。
    private static readonly Dictionary<int, int> _preferredVariant = new();

    /// 某卡当前选用的变体代号（默认 0 原画）。
    private static bool _prefsLoaded;
    private static string PrefsPath => ContentPaths.FilePath("decks", "art_variants.json");

    /// 首次访问时把玩家选过的异画偏好从磁盘读回来。
    private static void EnsurePrefsLoaded()
    {
        if (_prefsLoaded) return;
        _prefsLoaded = true;
        try
        {
            if (!File.Exists(PrefsPath)) return;
            using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(PrefsPath));
            foreach (var prop in doc.RootElement.EnumerateObject())
                if (int.TryParse(prop.Name, out int cid) && prop.Value.TryGetInt32(out int v) && v > 0)
                    _preferredVariant[cid] = v;
        }
        catch { }
    }

    private static void SavePrefs()
    {
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(PrefsPath)!);
            var dict = new Dictionary<string, int>();
            foreach (var kv in _preferredVariant) dict[kv.Key.ToString()] = kv.Value;
            File.WriteAllText(PrefsPath, System.Text.Json.JsonSerializer.Serialize(dict));
        }
        catch { }
    }

    public static int GetPreferredVariant(int cardId)
    {
        EnsurePrefsLoaded();
        return _preferredVariant.TryGetValue(cardId, out int v) ? v : 0;
    }

    /// 切换某卡的立绘版本（0=原画，3=异画I…）。一处切换，全场景生效：
    public static void SetPreferredVariant(int cardId, int variantCode)
    {
        EnsurePrefsLoaded();
        if (variantCode <= 0) _preferredVariant.Remove(cardId);
        else _preferredVariant[cardId] = variantCode;
        ShadowverseFan.Ui.Battle.BoardUnitWidget.InvalidateArtCache(cardId);
        // 落盘：不存的话重启游戏后图鉴里选好的异画会全部丢失。
        SavePrefs();
    }

    /// 探测某卡磁盘上可用的立绘档位（图鉴渲染切换按钮用）。
    public static List<(int Code, string Label)> GetAvailableVariants(int cardId)
    {
        var list = new List<(int, string)> { (0, "原画") };
        int[] altCodes = { 3, 5, 7, 9 };
        string[] altNames = { "异画 I", "异画 II", "异画 III", "异画 IV" };
        for (int i = 0; i < altCodes.Length; i++)
            if (ResolveArtFile(cardId, altCodes[i], evolved: false) != null)
                list.Add((altCodes[i], altNames[i]));
        return list;
    }

    public static Texture2D LoadVariant(int cardId, int variant, bool evolved)
    {
        var key = (cardId, variant, evolved);
        if (_variantCache.TryGetValue(key, out var hit)) return hit;

        string path = ResolveArtFile(cardId, variant, evolved);
        // 异画往往只有进化前一张（只有末位3没有末位4）：进化后回落异画进化前。
        if (path == null && evolved && variant > 0)
            path = ResolveArtFile(cardId, variant, evolved: false);
        // 异画文件不存在整体回落原画。
        if (path == null && variant > 0)
            path = ResolveArtFile(cardId, 0, evolved);

        Texture2D tex = null;
        if (path != null)
        {
            try
            {
                var img = Image.LoadFromFile(path);
                if (img != null && img.GetWidth() > 0 && img.GetHeight() > 0)
                    tex = CreateHighQualityTexture(img);
            }
            catch { }
        }
        _variantCache[key] = tex;
        return tex;
    }

    private static readonly Dictionary<(int, int, bool), Texture2D> _variantCache = new();

    /// 按优先级找立绘文件：卡包自包含目录 data/packs/&lt;packId&gt;/cards/ 优先，
    private static string ResolveArtFile(int cardId, int variant, bool evolved)
    {
        // 查找优先级（126 专题三「卡包自包含目录」）：
        //   3. 全局 assets/cards/ 兜底（官方基础图库）。
        var dirs = new List<string>();

        string packId = _cardPackId.TryGetValue(cardId, out var pid) ? pid : null;
        if (!string.IsNullOrEmpty(packId))
            dirs.Add(ContentPaths.FilePath("data", "packs", packId, "cards"));

        var packsRoot = ContentPaths.FilePath("data", "packs");
        try
        {
            if (System.IO.Directory.Exists(packsRoot))
                foreach (var d in System.IO.Directory.GetDirectories(packsRoot))
                    dirs.Add(System.IO.Path.Combine(d, "cards"));
        }
        catch { }
        dirs.Add(ContentPaths.FilePath("assets", "cards"));

        // 末位映射：原画 0/1；异画 n 的进化前是 n、进化后是 n+1（3->3/4，5->5/6）。
        string[] names = variant switch
        {
            0 => evolved ? new[] { $"{cardId}_e.png", $"{cardId}1.png" }
                         : new[] { $"{cardId}.png", $"{cardId}0.png" },
            _ => evolved ? new[] { $"{cardId}_{variant}_e.png", $"{cardId}_{variant + 1}.png", $"{cardId}{variant + 1}.png" }
                         : new[] { $"{cardId}_{variant}.png", $"{cardId}{variant}.png" },
        };

        foreach (var dir in dirs)
        {
            if (!System.IO.Directory.Exists(dir)) continue;
            foreach (var fn in names)
            {
                string full = System.IO.Path.Combine(dir, fn);
                if (File.Exists(full)) return full;
            }
        }
        return null;
    }

    /// 清空缓存（换素材、热重载时调用）。
    public static void ClearCache()
    {
        _cache.Clear();
        _missing.Clear();
        // 早先只清了这两张表：在 DIY 里上传进化后立绘或异画后预览不刷新，
        // 因为进化/异画各有自己的缓存与缺失表。
        _evolvedCache.Clear();
        _evolvedMissing.Clear();
        _variantCache.Clear();
    }
}
```

### `src/Ui/ContentPaths.cs`

```csharp
using System;
using System.IO;

namespace ShadowverseFan.Ui;

/// 热加载内容定位器。
/// **本类绝不能引用 Godot** —— Bridge 层要能在无头测试工程里直接跑。
public static class ContentPaths
{
    private static string _root;

    /// 内容根（含 assets/ 与 data/ 的那个目录）。
    public static string Root
    {
        get
        {
            if (_root != null) return _root;

            // 1) 进程所在目录（导出后 = exe 目录）
            var procDir = ProcDir();
            if (!string.IsNullOrEmpty(procDir) && HasContent(procDir))
            {
                _root = procDir;
                return _root;
            }

            // 2) 程序集目录向上找（开发期从 .godot 或 .et 启动）
            var dir = AppContext.BaseDirectory;
            for (int i = 0; i < 10 && !string.IsNullOrEmpty(dir); i++)
            {
                if (HasContent(dir)) { _root = dir; return _root; }
                var parent = Path.GetDirectoryName(dir);
                if (parent == dir) break;
                dir = parent;
            }

            // 3) 当前工作目录向上找
            dir = Directory.GetCurrentDirectory();
            for (int i = 0; i < 10 && !string.IsNullOrEmpty(dir); i++)
            {
                if (HasContent(dir)) { _root = dir; return _root; }
                var parent = Path.GetDirectoryName(dir);
                if (parent == dir) break;
                dir = parent;
            }

            _root = Directory.GetCurrentDirectory();
            return _root;
        }
    }

    private static bool HasContent(string dir)
    {
        try
        {
            return Directory.Exists(Path.Combine(dir, "assets"))
                || Directory.Exists(Path.Combine(dir, "data", "packs"));
        }
        catch { return false; }
    }

    /// 进程所在目录。
    private static string ProcDir()
    {
        try
        {
            var p = Environment.ProcessPath;
            return string.IsNullOrEmpty(p) ? null : Path.GetDirectoryName(p);
        }
        catch { return null; }
    }

    /// 拼出文件系统上的绝对路径（不保证存在）。
    public static string FilePath(params string[] parts)
        => Path.Combine(Root, Path.Combine(parts));

    /// 卡牌立绘的绝对路径（不保证存在）。
    public static string CardArtPath(int cardId)
        => Path.Combine(Root, "assets", "cards", cardId + ".png");

    /// 进化后立绘：源素材文件名 {id}+1，导入时落成 &lt;id&gt;_e.png。
    public static string CardArtPath(int cardId, bool evolved)
        => Path.Combine(Root, "assets", "cards", cardId + (evolved ? "_e" : "") + ".png");

    /// 启动自检：把定位结果打成文本。
    /// 打包后「内容到底有没有读到」不能靠猜 —— 上一轮我以为 exe 旁边
    public static string Diagnose()
    {
        var sb = new System.Text.StringBuilder();
        sb.AppendLine("[ContentPaths] root = " + Root);
        sb.AppendLine("  proc = " + (ProcDir() ?? "?"));
        sb.AppendLine("  base = " + AppContext.BaseDirectory);
        sb.AppendLine("  cwd  = " + Directory.GetCurrentDirectory());
        sb.AppendLine("  assets/      " + (Directory.Exists(Path.Combine(Root, "assets")) ? "OK" : "MISSING"));
        sb.AppendLine("  data/packs/  " + (Directory.Exists(Path.Combine(Root, "data", "packs")) ? "OK" : "MISSING"));
        sb.AppendLine("  data/pools/  " + (Directory.Exists(Path.Combine(Root, "data", "pools")) ? "OK" : "MISSING"));

        int n = 0;
        try
        {
            var cardsDir = Path.Combine(Root, "assets", "cards");
            if (Directory.Exists(cardsDir)) n = Directory.GetFiles(cardsDir, "*.png").Length;
        }
        catch { }
        sb.AppendLine("  assets/cards/*.png  " + n);
        return sb.ToString();
    }
}
```

### `src/Ui/Decks/CardGalleryView.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Diy;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Decks;

/// 卡片一览 / 图鉴：全量浏览卡池，查看大图与完整效果，切换原画⇄异画。
public partial class CardGalleryView : Control
{
    public event Action OnBack;

    private GameSessionStore _store;
    private GridContainer _grid;

    // 分页：千卡一次性实例化会卡死 UI。
    // 每页 2 行 —— 3 行时最后一排会被窗口裁掉，必须滚动才看得到，
    // 而分页存在的意义就是「一屏看全」。
    private const int PageSize = 10;   // 5 列 × 2 行
    private int _currentPage;
    private int _totalPages = 1;
    private Label _pageLabel;
    private Button _prevPageBtn;
    private Button _nextPageBtn;
    private int _lastFilteredCount;
    private ScrollContainer _gridScroll;
    private VBoxContainer _detail;
    private LineEdit _search;
    private OptionButton _kindPicker;
    private readonly List<CardDef> _shown = new();
    private CardDef _selected;
    private bool _showEvolved;

    public void Boot(GameSessionStore store)
    {
        _store = store;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);

        // 三块内容（顶栏 / 筛选栏 / 卡片区）放进一个纵向容器，让 Godot 自己算高度。
        // 第二行直接压到从 76px 开始的卡片网格上，按钮和卡图重叠。
        var root = new VBoxContainer();
        root.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        root.AddThemeConstantOverride("separation", 6);
        AddChild(root);

        var bar = new HBoxContainer();
        bar.AddThemeConstantOverride("separation", 8);

        var back = new Button { Text = "← 返回主菜单" };
        SvWbTheme.StyleButton(back);
        back.Pressed += () => OnBack?.Invoke();
        bar.AddChild(back);

        _search = new LineEdit { PlaceholderText = "搜卡名 / 效果…", CustomMinimumSize = new Vector2(220, 30) };
        _search.TextChanged += _ => { _currentPage = 0; RefreshGrid(); };
        bar.AddChild(_search);

        _kindPicker = new OptionButton { CustomMinimumSize = new Vector2(120, 30) };
        SvWbTheme.StyleButton(_kindPicker);
        SvWbTheme.StyleOptionPopup(_kindPicker);
        _kindPicker.AddItem("全部卡种", 0);
        _kindPicker.AddItem("随从", 1);
        _kindPicker.AddItem("法术", 2);
        _kindPicker.AddItem("护符", 3);
        _kindPicker.ItemSelected += _ => { _currentPage = 0; RefreshGrid(); };
        bar.AddChild(_kindPicker);

        root.AddChild(bar);
        root.AddChild(BuildFilterBar());

        var split = new HBoxContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        split.AddThemeConstantOverride("separation", 12);
        root.AddChild(split);

        // 左半屏：网格 + 底部分页栏
        var gridCol = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill, SizeFlagsVertical = SizeFlags.ExpandFill };
        gridCol.AddThemeConstantOverride("separation", 6);
        split.AddChild(gridCol);

        _gridScroll = new ScrollContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill, SizeFlagsVertical = SizeFlags.ExpandFill };
        SvWbTheme.StyleScroll(_gridScroll);
        gridCol.AddChild(_gridScroll);

        _grid = new GridContainer { Columns = 5 };
        _grid.AddThemeConstantOverride("h_separation", 8);
        _grid.AddThemeConstantOverride("v_separation", 8);
        _gridScroll.AddChild(_grid);

        // 分页栏：千卡图鉴只实例化当前页，翻页不重建整表。
        var pageBar = new HBoxContainer { CustomMinimumSize = new Vector2(0, 34) };
        pageBar.AddThemeConstantOverride("separation", 8);
        _prevPageBtn = new Button { Text = "◀ 上一页", CustomMinimumSize = new Vector2(96, 30) };
        SvWbTheme.StyleButton(_prevPageBtn);
        _prevPageBtn.Pressed += () => { if (_currentPage > 0) { _currentPage--; RefreshGrid(); } };
        pageBar.AddChild(_prevPageBtn);

        _pageLabel = new Label
        {
            Text = "第 1 / 1 页",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
        };
        _pageLabel.AddThemeFontSizeOverride("font_size", 12);
        pageBar.AddChild(_pageLabel);

        _nextPageBtn = new Button { Text = "下一页 ▶", CustomMinimumSize = new Vector2(96, 30) };
        SvWbTheme.StyleButton(_nextPageBtn);
        _nextPageBtn.Pressed += () => { if (_currentPage < _totalPages - 1) { _currentPage++; RefreshGrid(); } };
        pageBar.AddChild(_nextPageBtn);

        gridCol.AddChild(pageBar);

        _detail = new VBoxContainer { CustomMinimumSize = new Vector2(360, 0) };
        _detail.AddThemeConstantOverride("separation", 6);
        split.AddChild(_detail);

        RefreshGrid();
    }


    // ---------------- 多维筛选器（126 专题六） ----------------

    private OptionButton _clanPicker;
    private OptionButton _costPicker;
    private OptionButton _rarityPicker;
    private OptionButton _packPicker;
    private OptionButton _traitPicker;
    private OptionButton _keywordPicker;
    private CheckBox _altOnlyCheck;
    private CheckBox _tokenCheck;

    private Control BuildFilterBar()
    {
        var flow = new HFlowContainer();
        flow.AddThemeConstantOverride("h_separation", 6);
        flow.AddThemeConstantOverride("v_separation", 4);

        // 职业
        _clanPicker = new OptionButton { CustomMinimumSize = new Vector2(110, 28) };
        SvWbTheme.StyleButton(_clanPicker); SvWbTheme.StyleOptionPopup(_clanPicker);
        _clanPicker.AddItem("全部职业", 0);
        var clans = (_store.Catalog.AllCards.Values
            .Select(c => c.Clan.IsValid ? c.Clan.Name : "中立")
            .Distinct().OrderBy(x => x, StringComparer.Ordinal)).ToList();
        for (int i = 0; i < clans.Count; i++) _clanPicker.AddItem(clans[i], i + 1);
        _clanPicker.ItemSelected += _ => { _currentPage = 0; RefreshGrid(); };
        flow.AddChild(_clanPicker);

        // 费用
        _costPicker = new OptionButton { CustomMinimumSize = new Vector2(96, 28) };
        SvWbTheme.StyleButton(_costPicker); SvWbTheme.StyleOptionPopup(_costPicker);
        _costPicker.AddItem("全部费用", 0);
        for (int i = 0; i <= 8; i++) _costPicker.AddItem(i == 8 ? "8+ 费" : i + " 费", i + 1);
        _costPicker.ItemSelected += _ => { _currentPage = 0; RefreshGrid(); };
        flow.AddChild(_costPicker);

        // 稀有度
        _rarityPicker = new OptionButton { CustomMinimumSize = new Vector2(100, 28) };
        SvWbTheme.StyleButton(_rarityPicker); SvWbTheme.StyleOptionPopup(_rarityPicker);
        _rarityPicker.AddItem("全部稀有度", 0);
        _rarityPicker.AddItem("青铜", 1); _rarityPicker.AddItem("白银", 2);
        _rarityPicker.AddItem("黄金", 3); _rarityPicker.AddItem("虹彩", 4);
        _rarityPicker.ItemSelected += _ => { _currentPage = 0; RefreshGrid(); };
        flow.AddChild(_rarityPicker);

        // 卡包
        _packPicker = new OptionButton { CustomMinimumSize = new Vector2(120, 28) };
        SvWbTheme.StyleButton(_packPicker); SvWbTheme.StyleOptionPopup(_packPicker);
        _packPicker.AddItem("全部卡包", 0);
        var packs = (_store.Catalog.Packs?.Keys ?? Enumerable.Empty<string>())
            .OrderBy(x => x, StringComparer.Ordinal).ToList();
        for (int i = 0; i < packs.Count; i++) _packPicker.AddItem(packs[i], i + 1);
        _packPicker.ItemSelected += _ => { _currentPage = 0; RefreshGrid(); };
        flow.AddChild(_packPicker);

        // 兵种
        _traitPicker = new OptionButton { CustomMinimumSize = new Vector2(120, 28) };
        SvWbTheme.StyleButton(_traitPicker); SvWbTheme.StyleOptionPopup(_traitPicker);
        _traitPicker.AddItem("全部兵种", 0);
        var traitNames = _store.Catalog.Schema.Traits.All
            .Select(t => t.Name).Where(n => !string.IsNullOrWhiteSpace(n))
            .OrderBy(x => x, StringComparer.Ordinal).ToList();
        for (int i = 0; i < traitNames.Count; i++) _traitPicker.AddItem(traitNames[i], i + 1);
        _traitPicker.ItemSelected += _ => { _currentPage = 0; RefreshGrid(); };
        flow.AddChild(_traitPicker);

        // 关键词
        _keywordPicker = new OptionButton { CustomMinimumSize = new Vector2(130, 28) };
        SvWbTheme.StyleButton(_keywordPicker); SvWbTheme.StyleOptionPopup(_keywordPicker);
        _keywordPicker.AddItem("全部关键词", 0);
        var kwNames = DiyZh.Keywords.ToList();
        for (int i = 0; i < kwNames.Count; i++) _keywordPicker.AddItem(kwNames[i].Zh, i + 1);
        _keywordPicker.ItemSelected += _ => { _currentPage = 0; RefreshGrid(); };
        flow.AddChild(_keywordPicker);

        // 特殊筛选
        _altOnlyCheck = new CheckBox { Text = "★ 仅看含异画" };
        _altOnlyCheck.Toggled += _ => { _currentPage = 0; RefreshGrid(); };
        flow.AddChild(_altOnlyCheck);

        _tokenCheck = new CheckBox { Text = "含衍生 Token" };
        _tokenCheck.Toggled += _ => RefreshGrid();
        flow.AddChild(_tokenCheck);

        return flow;
    }


    /// 卡牌是否持有某关键词（含带参关键词，它们存在 PassiveAura 里）。
    private static bool GalleryHasKeyword(CardDef c, string keyword)
    {
        if (c.InnateKeywords != null &&
            c.InnateKeywords.Any(k => string.Equals(k.Name, keyword, StringComparison.OrdinalIgnoreCase)))
            return true;
        foreach (var ab in c.Abilities ?? new List<AbilityDef>())
        {
            if (ab?.Body == null) continue;
            foreach (var n in ab.Body)
                if (n is ModifyKeywordNode mk &&
                    string.Equals(mk.Keyword.Name, keyword, StringComparison.OrdinalIgnoreCase))
                    return true;
        }
        return false;
    }

    private void RefreshGrid()
    {
        foreach (var c in _grid.GetChildren()) { _grid.RemoveChild(c); c.QueueFree(); }
        _shown.Clear();
        if (_store?.Catalog == null) return;

        string q = (_search?.Text ?? "").Trim();
        int kindSel = _kindPicker?.Selected ?? 0;

        // 逐维叠加：任何一种筛选都是「再加一层 where」，互不覆盖。
        IEnumerable<CardDef> query = _store.Catalog.AllCards.Values;

        if (_tokenCheck?.ButtonPressed != true) query = query.Where(c => !c.IsToken);
        if (kindSel != 0) query = query.Where(c => (int)c.Kind == kindSel);

        // 职业
        if (_clanPicker != null && _clanPicker.Selected > 0)
        {
            string want = _clanPicker.GetItemText(_clanPicker.Selected);
            query = query.Where(c =>
                string.Equals(c.Clan.IsValid ? c.Clan.Name : "中立", want, StringComparison.OrdinalIgnoreCase));
        }

        // 费用（下标 1..9 对应 0..8，8 是 8+）
        if (_costPicker != null && _costPicker.Selected > 0)
        {
            int costSel = _costPicker.Selected - 1;
            query = costSel >= 8
                ? query.Where(c => c.BaseCost >= 8)
                : query.Where(c => c.BaseCost == costSel);
        }

        // 稀有度
        if (_rarityPicker != null && _rarityPicker.Selected > 0)
        {
            int rar = _rarityPicker.Selected;
            query = query.Where(c => c.Rarity == rar);
        }

        // 卡包
        if (_packPicker != null && _packPicker.Selected > 0)
        {
            string pack = _packPicker.GetItemText(_packPicker.Selected);
            query = query.Where(c => string.Equals(c.PackId, pack, StringComparison.OrdinalIgnoreCase));
        }

        // 兵种
        if (_traitPicker != null && _traitPicker.Selected > 0)
        {
            string trait = _traitPicker.GetItemText(_traitPicker.Selected);
            query = query.Where(c => c.Traits != null &&
                c.Traits.Any(t => string.Equals(t.Name, trait, StringComparison.OrdinalIgnoreCase)));
        }

        // 关键词
        // 与「兵种」那里的处理一样，必须回到 Key。
        if (_keywordPicker != null && _keywordPicker.Selected > 0 &&
            _keywordPicker.Selected <= DiyZh.Keywords.Length)
        {
            string kw = DiyZh.Keywords[_keywordPicker.Selected - 1].Key;
            query = query.Where(c => GalleryHasKeyword(c, kw));
        }

        // 仅看含异画
        if (_altOnlyCheck?.ButtonPressed == true)
            query = query.Where(c => CardArtLoader.GetAvailableVariants(c.CardId).Count > 1);

        // 搜索
        if (q.Length > 0)
            query = query.Where(c =>
                (c.Name ?? "").Contains(q, StringComparison.OrdinalIgnoreCase)
                || (c.NameChs ?? "").Contains(q)
                || _store.CardPrinter.PrintCard(c).Contains(q));

        var all = query.OrderBy(c => c.CardId).ToList();
        _lastFilteredCount = all.Count;

        _totalPages = Math.Max(1, (all.Count + PageSize - 1) / PageSize);
        _currentPage = Math.Clamp(_currentPage, 0, _totalPages - 1);
        var cards = all.Skip(_currentPage * PageSize).Take(PageSize).ToList();

        if (_pageLabel != null)
            _pageLabel.Text = $"第 {_currentPage + 1} / {_totalPages} 页　（共 {all.Count} 张）";
        if (_prevPageBtn != null) _prevPageBtn.Disabled = _currentPage <= 0;
        if (_nextPageBtn != null) _nextPageBtn.Disabled = _currentPage >= _totalPages - 1;

        foreach (var def in cards)
        {
            _shown.Add(def);
            int idx = _shown.Count - 1;
            var w = new Widgets.CardVisualWidget();
            w.Setup(def, _store.CardPrinter, 0, 3, showCopyPips: false);
            w.SetCardSize(150f, 197f);
            w.OnLeftClick += _ => ShowDetail(_shown[idx]);
            _grid.AddChild(w);
        }
    }


    /// 在图鉴里直接导入/替换某张卡的异画。
    private void OpenImportAltArt(CardDef def)
    {
        if (def == null) return;

        var dlg = new FileDialog
        {
            FileMode = FileDialog.FileModeEnum.OpenFile,
            Access = FileDialog.AccessEnum.Filesystem,
            Filters = new[] { "*.png, *.jpg, *.jpeg, *.webp ; 图片文件" },
            Title = "选择异画图片（" + (def.NameChs ?? def.Name) + "）",
            Size = new Vector2I(760, 480),
        };
        dlg.FileSelected += srcPath =>
        {
            try
            {
                var img = Image.LoadFromFile(srcPath);
                if (img == null || img.IsEmpty()) { dlg.QueueFree(); return; }

                // 沿用源素材原号，跨创作者撞号时各读各的目录。
                int artId = def.ArtCardId > 0 ? def.ArtCardId : def.CardId;
                string packId = string.IsNullOrEmpty(def.PackId) ? "testset-v2" : def.PackId;

                string dir = System.IO.Path.Combine(
                    ShadowverseFan.Ui.ContentPaths.Root, "data", "packs", packId, "cards");
                System.IO.Directory.CreateDirectory(dir);
                string dst = System.IO.Path.Combine(dir, artId + "_3.png");
                img.SavePng(dst);

                CardArtLoader.ClearCache();
                CardArtLoader.SetPreferredVariant(def.CardId, 3);

                ShowDetail(def);
                RefreshGrid();
            }
            catch { }
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    private void ShowDetail(CardDef def)
    {
        _selected = def;
        foreach (var c in _detail.GetChildren()) { _detail.RemoveChild(c); c.QueueFree(); }
        if (def == null) return;

        var title = new Label { Text = def.NameChs ?? def.Name, AutowrapMode = TextServer.AutowrapMode.WordSmart };
        title.AddThemeFontSizeOverride("font_size", 17);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        _detail.AddChild(title);

        var sub = new Label
        {
            Text = $"{def.CardId}　{(def.Name ?? "")}　{(def.Clan.IsValid ? def.Clan.Name : "")}　{(def.IsToken ? "Token" : "")}",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        sub.AddThemeFontSizeOverride("font_size", 11);
        sub.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        _detail.AddChild(sub);

        // 形态切换：进化前 / 进化后。
        var formRow = new HBoxContainer();
        formRow.AddThemeConstantOverride("separation", 6);
        var f0 = new Button { Text = "👁 进化前", CustomMinimumSize = new Vector2(0, 30) };
        var f1 = new Button { Text = "🔥 进化后", CustomMinimumSize = new Vector2(0, 30) };
        SvWbTheme.StyleButton(f0, isPrimary: !_showEvolved);
        SvWbTheme.StyleButton(f1, isPrimary: _showEvolved);
        f0.Pressed += () => { _showEvolved = false; ShowDetail(def); };
        f1.Pressed += () => { _showEvolved = true; ShowDetail(def); };
        formRow.AddChild(f0);
        formRow.AddChild(f1);
        _detail.AddChild(formRow);

        // 大图预览（当前形态 + 当前变体）。
        var art = new TextureRect
        {
            ExpandMode = TextureRect.ExpandModeEnum.IgnoreSize,
            StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
            CustomMinimumSize = new Vector2(0, 320),
        };
        var tex = _showEvolved
            ? CardArtLoader.LoadEvolved(def.CardId) ?? CardArtLoader.Load(def.CardId)
            : CardArtLoader.Load(def.CardId);
        if (tex != null) art.Texture = tex;
        _detail.AddChild(art);

        // 立绘版本切换台（原画 ⇄ 异画）+
        // ★ 无论有没有现成异画文件都要显示 —— 早先整个区块包在
        //   variants.Count > 1 里，没异画的卡连「导入异画」的入口都没有。
        {
            var vHead = new Label { Text = "立绘版本" };
            vHead.AddThemeFontSizeOverride("font_size", 13);
            vHead.AddThemeColorOverride("font_color", new Color("FDE68A"));
            _detail.AddChild(vHead);

            var variants = CardArtLoader.GetAvailableVariants(def.CardId);
            var vRow = new HFlowContainer();
            vRow.AddThemeConstantOverride("h_separation", 6);
            int cur = CardArtLoader.GetPreferredVariant(def.CardId);
            foreach (var (code, label) in variants)
            {
                var b = new Button { Text = (code == cur ? "● " : "") + label, CustomMinimumSize = new Vector2(0, 28) };
                SvWbTheme.StyleButton(b, isPrimary: code == cur);
                int captured = code;
                b.Pressed += () =>
                {
                    CardArtLoader.SetPreferredVariant(def.CardId, captured);
                    ShowDetail(def);   // 详情大图跟着换
                    RefreshGrid();     // 网格立绘也换（文档 Bug 6 点名的第二点）
                };
                vRow.AddChild(b);
            }

            // 图鉴里直接导入/替换异画：选一张本地图片落盘为 _3，并立刻切过去。
            var importBtn = new Button { Text = "🎨 导入/替换异画", CustomMinimumSize = new Vector2(0, 28) };
            SvWbTheme.StyleButton(importBtn);
            importBtn.Pressed += () => OpenImportAltArt(def);
            vRow.AddChild(importBtn);

            _detail.AddChild(vRow);
        }

        // 完整效果文本。
        var body = new RichTextLabel
        {
            BbcodeEnabled = true,
            // 图鉴同样要带子卡（179 号文档 D4）。
            Text = SvWbTheme.FormatFullCardText(def, _store.CardPrinter),
            FitContent = true,
            ScrollActive = false,
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        body.AddThemeFontSizeOverride("normal_font_size", 12);
        _detail.AddChild(body);
    }
}
```

### `src/Ui/Decks/CreateDeckWizardModal.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Decks;

/// 界面 2：三步引导创建向导弹窗（880×540）。
public partial class CreateDeckWizardModal : Control
{
    public event Action<ConstructedDeck> OnCreated;
    public event Action OnCancelled;

    private readonly GameSessionStore _store;
    private int _step = 1;
    private string _poolId;
    // 默认不预选职业：列表里已经没有「中立」，预选它会让界面出现一个选不中的高亮。
    private string _clan = "";

    private VBoxContainer _body;
    private Label _stepLabel;
    private Button _nextBtn;
    private LineEdit _nameEdit;

    /// 构造时**从卡池读**职业列表，不硬编码。
    private readonly List<string> Clans;

    public CreateDeckWizardModal(GameSessionStore store)
    {
        _store = store ?? throw new ArgumentNullException(nameof(store));

        // 职业来自卡池配置；卡池没配就用卡包里声明过的职业。
        // 「中立」是公共归属、不是主战者职业，选它做牌组没有意义 —— 过滤掉。
        Clans = StoreClansFor(store);
    }

    public override void _Ready()
    {
        SetAnchorsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;

        var dim = new ColorRect { Color = new Color(0, 0, 0, 0.72f) };
        dim.SetAnchorsPreset(LayoutPreset.FullRect);
        AddChild(dim);

        var panel = new PanelContainer();
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.AccentCyan, 12, 2, 18));
        AddChild(panel);

        // 必须先 AddChild 再定位：Position 在未入树时会被父级布局覆盖。
        // PanelContainer 会按锚点拉伸填满父容器（这里就是整屏）。
        panel.SetAnchorsPreset(LayoutPreset.TopLeft);
        SvWbTheme.KeepCentered(this, panel, new Vector2(880, 540));
        panel.Position = new Vector2(
            Mathf.Max(0, (GetViewportRect().Size.X - 880) / 2),
            Mathf.Max(0, (GetViewportRect().Size.Y - 540) / 2));

        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", 12);
        panel.AddChild(root);

        _stepLabel = new Label { Text = "Step 1 / 3  选择所属赛制卡池" };
        _stepLabel.AddThemeFontSizeOverride("font_size", 20);
        _stepLabel.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        root.AddChild(_stepLabel);

        // _body 必须包在 ScrollContainer 里：
        // 底部的「取消 / 下一步」栏就被挤出弹窗下边缘。
        var bodyScroll = new ScrollContainer
        {
            SizeFlagsVertical = SizeFlags.ExpandFill,
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            CustomMinimumSize = new Vector2(0, 380),
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        SvWbTheme.StyleScroll(bodyScroll);
        root.AddChild(bodyScroll);

        _body = new VBoxContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        _body.AddThemeConstantOverride("separation", 10);
        bodyScroll.AddChild(_body);

        var bottom = new HBoxContainer();
        bottom.AddThemeConstantOverride("separation", 10);
        root.AddChild(bottom);

        var cancel = new Button { Text = "取消" };
        SvWbTheme.StyleButton(cancel);
        cancel.Pressed += () => { OnCancelled?.Invoke(); QueueFree(); };
        bottom.AddChild(cancel);

        bottom.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        _nextBtn = new Button { Text = "下一步 →", Disabled = true };
        SvWbTheme.StyleButton(_nextBtn, isPrimary: true);
        _nextBtn.Pressed += OnNext;
        bottom.AddChild(_nextBtn);

        RenderStep();
    }

    private void RenderStep()
    {
        foreach (var c in _body.GetChildren()) c.QueueFree();
        _nextBtn.Disabled = true;

        switch (_step)
        {
            case 1: RenderPoolStep(); break;
            case 2: RenderClanStep(); break;
            case 3: RenderNameStep(); break;
        }
    }

    private void RenderPoolStep()
    {
        _stepLabel.Text = "Step 1 / 3  选择所属赛制卡池";
        _nextBtn.Text = "下一步 →";

        // 卡池多时自动折行，不再横向撑爆弹窗。
        var row = new HFlowContainer
        {
            SizeFlagsVertical = SizeFlags.ShrinkBegin,
        };
        row.AddThemeConstantOverride("separation", 12);
        _body.AddChild(row);

        foreach (var kv in _store.PoolConfigs)
        {
            var cfg = kv.Value;
            var rules = cfg.Rules;
            bool selected = string.Equals(_poolId, cfg.PoolId, StringComparison.OrdinalIgnoreCase);

            // 高度只到内容所需即可 —— 撑到 320 会在下方留一大片空白。
            var card = new PanelContainer
            {
                CustomMinimumSize = new Vector2(260, 0),
                SizeFlagsVertical = SizeFlags.ShrinkBegin,
            };
            card.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
                selected ? new Color(0.05f, 0.18f, 0.24f, 0.95f) : SvWbTheme.BgSurface,
                selected ? SvWbTheme.AccentCyan : SvWbTheme.BorderSubtle,
                10, selected ? 2 : 1, selected ? 10 : 2));
            card.MouseFilter = MouseFilterEnum.Stop;
            row.AddChild(card);

            var v = new VBoxContainer();
            v.AddThemeConstantOverride("separation", 6);
            card.AddChild(v);

            var nm = new Label { Text = cfg.Name };
            nm.AddThemeFontSizeOverride("font_size", 16);
            nm.AddThemeColorOverride("font_color", SvWbTheme.TextPrimary);
            v.AddChild(nm);

            var id = new Label { Text = $"({cfg.PoolId})" };
            id.AddThemeFontSizeOverride("font_size", 11);
            id.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            v.AddChild(id);

            // 规则摘要：全部来自 MatchRules
            v.AddChild(RuleLine($"主战者初始生命: {rules.LeaderInitialLife}"));
            v.AddChild(RuleLine($"能量上限: {rules.MaxPpCap} (每回合+{rules.PpGainPerTurn})"));
            v.AddChild(RuleLine($"基础构筑: {rules.MinDeckSize}~{rules.MaxDeckSize}张 (同名限{rules.MaxCopiesPerCard}张)"));
            v.AddChild(RuleLine($"起手抽牌: {rules.StartingHandSize} 张"));
            v.AddChild(RuleLine($"进化解锁: 先手{rules.EvolveUnlockTurnFirstPlayer} / 后手{rules.EvolveUnlockTurnSecondPlayer} 回合"));

            string pid = cfg.PoolId;
            card.GuiInput += (InputEvent e) =>
            {
                if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
                {
                    _poolId = pid;
                    RenderStep();
                }
            };
        }

        if (!string.IsNullOrEmpty(_poolId)) _nextBtn.Disabled = false;
    }


    /// 取出该卡池可选的职业。
    private static List<string> StoreClansFor(GameSessionStore store)
    {
        var list = new List<string>();
        try
        {
            // 先把所有卡池声明的职业并起来，再与卡包声明的职业合并。
            // 明明声明了八大职业。合并而不是取第一个，才能容忍这种局部配置。
            foreach (var cfg in store.PoolConfigs.Values)
                if (cfg.PoolClans is { Count: > 0 })
                    foreach (var cn in cfg.PoolClans)
                        if (!string.IsNullOrWhiteSpace(cn) && !list.Contains(cn))
                            list.Add(cn);
        }
        catch (Exception) { }

        // 无论如何都并上总表里的职业：卡池配置只声明自定义项，
        // 标准八大职业来自卡包数据，缺了它向导就选不到正常职业。
        try
        {
            foreach (var c in store.Catalog.Schema.Clans.All)
                if (!string.IsNullOrWhiteSpace(c.Name) && !list.Contains(c.Name))
                    list.Add(c.Name);
        }
        catch (Exception) { }

        // 「中立」不是主战者职业：无论哪个卡池、它在不在配置里，都不该出现在选择项里。
        return list
            .Where(c => !string.IsNullOrWhiteSpace(c))
            .Where(c => !string.Equals(c, "中立", StringComparison.OrdinalIgnoreCase))
            .Where(c => !string.Equals(c, "中立", StringComparison.Ordinal))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderBy(c => c, StringComparer.Ordinal)
            .ToList();
    }

    private void RenderClanStep()
    {
        _stepLabel.Text = "Step 2 / 3  选择主战者职业";
        _nextBtn.Text = "下一步 →";

        var grid = new GridContainer
        {
            Columns = 8,
            SizeFlagsVertical = SizeFlags.ShrinkBegin,
        };
        grid.AddThemeConstantOverride("h_separation", 10);
        _body.AddChild(grid);

        foreach (var clan in Clans)
        {
            Color col = SvWbTheme.ClanColor(clan);
            bool selected = string.Equals(_clan, clan, StringComparison.OrdinalIgnoreCase);

            var card = new PanelContainer { CustomMinimumSize = new Vector2(96, 140) };
            card.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
                col.Darkened(0.65f), selected ? col : SvWbTheme.BorderSubtle,
                8, selected ? 3 : 1, selected ? 10 : 0));
            // 选中时向上浮起 8px（对齐文档要求）
            card.Position = new Vector2(0, selected ? -8 : 0);
            card.MouseFilter = MouseFilterEnum.Stop;
            grid.AddChild(card);

            var center = new CenterContainer();
            card.AddChild(center);
            var lbl = new Label
            {
                Text = SvWbTheme.ClanDisplayZh(clan),
                HorizontalAlignment = HorizontalAlignment.Center,
            };
            lbl.AddThemeFontSizeOverride("font_size", 14);
            lbl.AddThemeColorOverride("font_color", selected ? Colors.White : SvWbTheme.TextSecondary);
            center.AddChild(lbl);

            string c = clan;
            card.GuiInput += (InputEvent e) =>
            {
                if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
                {
                    _clan = c;
                    RenderStep();
                }
            };
        }

        if (!string.IsNullOrEmpty(_clan)) _nextBtn.Disabled = false;
    }

    private void RenderNameStep()
    {
        _stepLabel.Text = "Step 3 / 3  确认牌组名称";
        _nextBtn.Text = "确认并进入构筑 →";

        _nameEdit = new LineEdit
        {
            Text = $"新建{SvWbTheme.ClanDisplayZh(_clan)}牌组",
            CustomMinimumSize = new Vector2(0, 40),
        };
        _nameEdit.AddThemeFontSizeOverride("font_size", 15);
        _body.AddChild(_nameEdit);
        _nextBtn.Disabled = false;
    }

    private void OnNext()
    {
        if (_step < 3) { _step++; RenderStep(); return; }

        string name = _nameEdit != null && !string.IsNullOrWhiteSpace(_nameEdit.Text)
            ? _nameEdit.Text.Trim()
            : $"新建{SvWbTheme.ClanDisplayZh(_clan)}牌组";

        var deck = _store.CreateDeck(_poolId, _clan, name);
        OnCreated?.Invoke(deck);
        QueueFree();
    }

    private static Label RuleLine(string t)
    {
        var l = new Label { Text = "· " + t, AutowrapMode = TextServer.AutowrapMode.WordSmart };
        l.AddThemeFontSizeOverride("font_size", 11);
        l.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        return l;
    }
}
```

### `src/Ui/Decks/DeckBuilderView.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Diy;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui.Decks;

/// 界面 3：卡组构筑工作台。
public partial class DeckBuilderView : Control
{
    public event Action<ConstructedDeck> OnSaveAndBack;

    private readonly GameSessionStore _store;
    private readonly DeckEditorViewModel _vm;

    private Label _capacityLabel;
    private Label _startupLabel;
    private Label _statusLabel;
    private Button _extraClanBtn;
    private LineEdit _nameEdit;
    private CostCurveWidget _curve;
    private GridContainer _cardGrid;

    // 分页：一次只造当页的卡，避免上千张卡实例化卡死 UI。
    // 每页 2 行。4 行时最后一排会被窗口裁掉，玩家必须滚动才看得到，
    // 而分页存在的意义就是「一屏看全」，要滚动就失去意义了。
    private const int PageSize = 8;    // 4 列 × 2 行
    private int _currentPage;
    private int _totalPages = 1;
    private Label _pageLabel;
    private Button _prevPageBtn;
    private Button _nextPageBtn;

    /// 左侧卡池网格的控件缓存（按卡号）。只在筛选条件变化时重建。
    private readonly Dictionary<int, CardVisualWidget> _gridWidgets = new();
    private VBoxContainer _deckList;
    private Label _statsLabel;
    private Label _errorLabel;

    private bool _bigView;
    private HBoxContainer _extraClanTabs;
    private CardHoverTooltip _tooltip;

    private static readonly string[] AllClans =
    {
        "精灵", "皇家护卫", "巫师", "龙族",
        "梦魇", "主教", "超越者", "中立",
    };

    public DeckBuilderView(GameSessionStore store, ConstructedDeck deck)
    {
        _store = store ?? throw new ArgumentNullException(nameof(store));
        _vm = new DeckEditorViewModel(store, deck);
        _vm.OnStateChanged += RefreshAll;
    }

    public override void _Ready()
    {
        SetAnchorsPreset(LayoutPreset.FullRect);

        // 背景由 DeckManagementRoot 的 AstralBackgroundCanvas 提供，这里不铺纯色。

        var root = new VBoxContainer();
        root.SetAnchorsPreset(LayoutPreset.FullRect);
        root.AddThemeConstantOverride("separation", 0);
        AddChild(root);

        root.AddChild(BuildTopBar());

        var body = new HBoxContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        body.AddThemeConstantOverride("separation", 8);
        root.AddChild(body);

        body.AddChild(BuildLeftPane());
        body.AddChild(BuildRightPane());

        // 悬停浮窗：卡面本体现在不印效果文字，效果统一由它承载。
        _tooltip = new CardHoverTooltip { ZIndex = 90 };
        AddChild(_tooltip);

        RefreshAll();
    }

    // ---------------------------------------------------------------- 顶部
    private Control BuildTopBar()
    {
        var bar = new PanelContainer { CustomMinimumSize = new Vector2(0, 64) };
        bar.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.BorderSubtle, 0, 0, 4));

        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);
        bar.AddChild(row);

        var back = new Button { Text = "← 保存并返回" };
        SvWbTheme.StyleButton(back);
        back.Pressed += () =>
        {
            // Name 是 init-only：RenameDeck 会**返回一个新实例**。
            // 必须把返回值一路传下去 —— 拿着旧的 WorkingDeck 去 SaveDeck，
            // 写回磁盘的就是改名前的名字，UI 上看着像"改名没生效"。
            var toSave = _nameEdit != null
                ? _store.RenameDeck(_vm.WorkingDeck, _nameEdit.Text)
                : _vm.WorkingDeck;
            _store.SaveDeck(toSave);
            OnSaveAndBack?.Invoke(toSave);
        };
        row.AddChild(back);

        Color clanCol = SvWbTheme.ClanColor(_vm.WorkingDeck.LeaderClan);
        var badge = new PanelContainer { CustomMinimumSize = new Vector2(32, 32) };
        badge.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            clanCol.Darkened(0.55f), clanCol, 16, 2, 3));
        var bt = new Label
        {
            Text = SvWbTheme.ClanDisplayZh(_vm.WorkingDeck.LeaderClan).Substring(0, 1),
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
        };
        bt.AddThemeColorOverride("font_color", Colors.White);
        badge.AddChild(bt);
        row.AddChild(badge);

        _nameEdit = new LineEdit
        {
            Text = _vm.WorkingDeck.Name,
            CustomMinimumSize = new Vector2(160, 32),
        };
        row.AddChild(_nameEdit);

        // 中区：费用曲线
        _curve = new CostCurveWidget { CustomMinimumSize = new Vector2(180, 56) };
        row.AddChild(_curve);

        _statsLabel = new Label();
        _statsLabel.AddThemeFontSizeOverride("font_size", 11);
        _statsLabel.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        row.AddChild(_statsLabel);

        row.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        // 右区：动态规则状态
        _capacityLabel = new Label();
        _capacityLabel.AddThemeFontSizeOverride("font_size", 13);
        row.AddChild(_capacityLabel);

        _startupLabel = new Label();
        // 多条构筑规则会把右侧的「构筑合法」顶出屏幕：限宽 + 省略号。
        _startupLabel.ClipText = true;
        _startupLabel.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
        _startupLabel.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        _startupLabel.AddThemeFontSizeOverride("font_size", 12);
        row.AddChild(_startupLabel);

        _extraClanBtn = new Button { Text = "+ 选择副职业", Visible = false };
        SvWbTheme.StyleButton(_extraClanBtn, customAccent: SvWbTheme.AccentPurple);
        _extraClanBtn.Pressed += ShowExtraClanPicker;
        row.AddChild(_extraClanBtn);

        _statusLabel = new Label();
        _statusLabel.AddThemeFontSizeOverride("font_size", 13);
        row.AddChild(_statusLabel);

        return bar;
    }

    // ---------------------------------------------------------------- 左侧
    private Control BuildLeftPane()
    {
        var pane = new VBoxContainer();
        // 去掉原来的硬编码 860：那个宽度在窄窗口下会直接把右栏挤出屏幕。
        // 改成弹性比例（左 2.3 份 / 右 1 份），随窗口自适应。
        pane.CustomMinimumSize = new Vector2(420, 0);
        pane.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        pane.SizeFlagsStretchRatio = 2.3f;
        pane.AddThemeConstantOverride("separation", 6);

        // 第一行：职业页签 + 搜索
        var filterRow = new HBoxContainer();
        filterRow.AddThemeConstantOverride("separation", 6);
        pane.AddChild(filterRow);

        AddClanTab(filterRow, "本职业+中立", "SELF_NEUTRAL");
        AddClanTab(filterRow, "本职业", "SELF");
        AddClanTab(filterRow, "中立", "中立");
        AddClanTab(filterRow, "全部", "ALL");

        // 副职业页签：由 profile.AllowedClans 动态追加。
        // 只有 AllowSpecificClan / AllowChosenClans 解锁后才会出现。
        _extraClanTabs = new HBoxContainer();
        _extraClanTabs.AddThemeConstantOverride("separation", 4);
        filterRow.AddChild(_extraClanTabs);

        filterRow.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        // 卡种下拉
        var kindOpt = new OptionButton { CustomMinimumSize = new Vector2(140, 32) };
        kindOpt.AddItem("卡种: 全部", 0);
        kindOpt.AddItem("随从", 1);
        kindOpt.AddItem("法术", 2);
        kindOpt.AddItem("护符", 3);
        kindOpt.AddItem("★含构筑规则", 4);
        SvWbTheme.StyleButton(kindOpt);
        SvWbTheme.StyleOptionPopup(kindOpt);
        kindOpt.ItemSelected += idx =>
        {
            switch (idx)
            {
                case 1: _vm.ActiveKindFilter = CardKind.Follower; _vm.OnlyDeckModCards = false; break;
                case 2: _vm.ActiveKindFilter = CardKind.Spell;    _vm.OnlyDeckModCards = false; break;
                case 3: _vm.ActiveKindFilter = CardKind.Amulet;   _vm.OnlyDeckModCards = false; break;
                case 4: _vm.ActiveKindFilter = null; _vm.OnlyDeckModCards = true; break;
                default: _vm.ActiveKindFilter = null; _vm.OnlyDeckModCards = false; break;
            }
            _currentPage = 0;
            RefreshCardGrid();
        };
        filterRow.AddChild(kindOpt);

        var search = new LineEdit
        {
            PlaceholderText = "搜索卡名 / 兵种 / 效果文本",
            CustomMinimumSize = new Vector2(240, 32),
        };
        search.TextChanged += t => { _vm.SearchQuery = t; _currentPage = 0; RefreshCardGrid(); };
        filterRow.AddChild(search);

        // ---- 牌组编辑器完整筛选栏 ----
        // 一行放不下 12 个筛选项，用 HFlowContainer 自动折行。
        var advRow = new HFlowContainer();
        advRow.AddThemeConstantOverride("h_separation", 6);
        advRow.AddThemeConstantOverride("v_separation", 4);
        pane.AddChild(advRow);

        // 兵种
        var traitOpt = new OptionButton { CustomMinimumSize = new Vector2(120, 30) };
        traitOpt.AddItem("兵种: 全部");
        var traits = new List<string>();
        try
        {
            foreach (var t in _store.Catalog.Schema.Traits.All.OrderBy(x => x.Name, StringComparer.Ordinal))
                if (!string.IsNullOrWhiteSpace(t.Name)) { traits.Add(t.Name); traitOpt.AddItem(t.Name); }
        }
        catch (Exception) { }
        SvWbTheme.StyleButton(traitOpt);
        SvWbTheme.StyleOptionPopup(traitOpt);
        traitOpt.ItemSelected += i =>
        {
            int k = (int)i;
            _vm.ActiveTraitFilter = k <= 0 || k - 1 >= traits.Count ? null : traits[k - 1];
            _currentPage = 0; RefreshCardGrid();
        };
        advRow.AddChild(traitOpt);

        // 关键词
        var kwOpt = new OptionButton { CustomMinimumSize = new Vector2(130, 30) };
        kwOpt.AddItem("关键词: 全部");
        var kws = new List<string>();
        try
        {
            foreach (var kv in DiyZh.Keywords) { kws.Add(kv.Key); kwOpt.AddItem(kv.Zh); }
        }
        catch (Exception) { }
        SvWbTheme.StyleButton(kwOpt);
        SvWbTheme.StyleOptionPopup(kwOpt);
        kwOpt.ItemSelected += i =>
        {
            int k = (int)i;
            _vm.ActiveKeywordFilter = k <= 0 || k - 1 >= kws.Count ? null : kws[k - 1];
            _currentPage = 0; RefreshCardGrid();
        };
        advRow.AddChild(kwOpt);

        // 稀有度
        var rarOpt = new OptionButton { CustomMinimumSize = new Vector2(110, 30) };
        rarOpt.AddItem("稀有度: 全部");
        for (int r = 1; r <= 4; r++) rarOpt.AddItem("★" + r);
        SvWbTheme.StyleButton(rarOpt);
        SvWbTheme.StyleOptionPopup(rarOpt);
        rarOpt.ItemSelected += i =>
        {
            int k = (int)i;
            _vm.ActiveRarityFilter = k <= 0 ? (int?)null : k;
            _currentPage = 0; RefreshCardGrid();
        };
        advRow.AddChild(rarOpt);

        // 卡包
        var packOpt = new OptionButton { CustomMinimumSize = new Vector2(130, 30) };
        packOpt.AddItem("卡包: 全部");
        var packs = new List<string>();
        try
        {
            var poolIds = _vm.CurrentPool.EnabledPackIds != null
                ? new List<string>(_vm.CurrentPool.EnabledPackIds)
                : new List<string>();
            if (poolIds.Count == 0) poolIds.AddRange(_store.Catalog.Packs.Keys);
            foreach (var pid in poolIds.OrderBy(x => x, StringComparer.Ordinal))
                { packs.Add(pid); packOpt.AddItem(pid); }
        }
        catch (Exception) { }
        SvWbTheme.StyleButton(packOpt);
        SvWbTheme.StyleOptionPopup(packOpt);
        packOpt.ItemSelected += i =>
        {
            int k = (int)i;
            _vm.ActivePackFilter = k <= 0 || k - 1 >= packs.Count ? null : packs[k - 1];
            _currentPage = 0; RefreshCardGrid();
        };
        advRow.AddChild(packOpt);

        // 攻击力 / 生命值（8 代表 >=8）
        advRow.AddChild(MakeNumberFilter("攻击力", v => { _vm.ActiveAtkFilter = v; _currentPage = 0; RefreshCardGrid(); }));
        advRow.AddChild(MakeNumberFilter("生命值", v => { _vm.ActiveLifeFilter = v; _currentPage = 0; RefreshCardGrid(); }));

        // 卡牌 ID
        var idEdit = new LineEdit { PlaceholderText = "卡牌 ID", CustomMinimumSize = new Vector2(110, 30) };
        idEdit.TextChanged += t =>
        {
            _vm.ActiveCardIdFilter = long.TryParse(t?.Trim(), out long id) && id > 0 ? (int)id : (int?)null;
            _currentPage = 0; RefreshCardGrid();
        };
        advRow.AddChild(idEdit);

        // 重置
        var resetBtn = new Button { Text = "重置筛选", CustomMinimumSize = new Vector2(88, 30) };
        SvWbTheme.StyleButton(resetBtn);
        resetBtn.Pressed += () =>
        {
            _vm.ActiveTraitFilter = null; _vm.ActiveKeywordFilter = null;
            _vm.ActiveRarityFilter = null; _vm.ActivePackFilter = null;
            _vm.ActiveAtkFilter = null; _vm.ActiveLifeFilter = null;
            _vm.ActiveCardIdFilter = null; _vm.ActiveCostFilter = null;
            _vm.ActiveKindFilter = null; _vm.SearchQuery = "";
            idEdit.Text = ""; traitOpt.Selected = 0; kwOpt.Selected = 0;
            rarOpt.Selected = 0; packOpt.Selected = 0;
            _currentPage = 0; RefreshCardGrid();
        };
        advRow.AddChild(resetBtn);

        // 第二行：费用圆钮
        var costRow = new HBoxContainer();
        costRow.AddThemeConstantOverride("separation", 4);
        pane.AddChild(costRow);

        var allBtn = new Button { Text = "全部" };
        SvWbTheme.StyleButton(allBtn);
        allBtn.Pressed += () => { _vm.ActiveCostFilter = null; _currentPage = 0; RefreshCardGrid(); };
        costRow.AddChild(allBtn);

        for (int i = 0; i <= 8; i++)
        {
            int cost = i;
            var b = new Button
            {
                Text = i < 8 ? i.ToString() : "8+",
                CustomMinimumSize = new Vector2(34, 30),
            };
            SvWbTheme.StyleButton(b);
            b.Pressed += () =>
            {
                _vm.ActiveCostFilter = _vm.ActiveCostFilter == cost ? (int?)null : cost;
                _currentPage = 0;
                RefreshCardGrid();
            };
            costRow.AddChild(b);
        }

        // 卡牌网格 + 底部分页栏
        var scroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        pane.AddChild(scroll);
        SvWbTheme.StyleScroll(scroll);

        var pageBar = new HBoxContainer { CustomMinimumSize = new Vector2(0, 32) };
        pageBar.AddThemeConstantOverride("separation", 6);
        _prevPageBtn = new Button { Text = "◀ 上一页", CustomMinimumSize = new Vector2(88, 28) };
        SvWbTheme.StyleButton(_prevPageBtn);
        _prevPageBtn.Pressed += () => { if (_currentPage > 0) { _currentPage--; RefreshCardGrid(); } };
        pageBar.AddChild(_prevPageBtn);

        _pageLabel = new Label
        {
            Text = "第 1 / 1 页",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
        };
        _pageLabel.AddThemeFontSizeOverride("font_size", 11);
        pageBar.AddChild(_pageLabel);

        _nextPageBtn = new Button { Text = "下一页 ▶", CustomMinimumSize = new Vector2(88, 28) };
        SvWbTheme.StyleButton(_nextPageBtn);
        _nextPageBtn.Pressed += () => { if (_currentPage < _totalPages - 1) { _currentPage++; RefreshCardGrid(); } };
        pageBar.AddChild(_nextPageBtn);

        pane.AddChild(pageBar);

        _cardGrid = new GridContainer { Columns = 4 };
        // 列数跟随可用宽度：标准窗口 4 列，宽屏自动扩到 5~6 列。
        scroll.Resized += () =>
        {
            if (_cardGrid == null || !IsInstanceValid(_cardGrid)) return;
            float w = scroll.Size.X;
            if (w <= 0f) return;
            int cols = Mathf.Max(2, (int)((w - 24f) / 196f));
            if (_cardGrid.Columns != cols) _cardGrid.Columns = cols;
        };
        _cardGrid.AddThemeConstantOverride("h_separation", 8);
        _cardGrid.AddThemeConstantOverride("v_separation", 8);
        scroll.AddChild(_cardGrid);

        return pane;
    }

    private void AddClanTab(HBoxContainer row, string caption, string filter)
    {
        var b = new Button { Text = caption };
        SvWbTheme.StyleButton(b);
        b.Pressed += () => { _vm.ActiveClanFilter = filter; _currentPage = 0; RefreshCardGrid(); };
        row.AddChild(b);
    }

    // ---------------------------------------------------------------- 右侧
    private Control BuildRightPane()
    {
        var pane = new VBoxContainer { CustomMinimumSize = new Vector2(390, 0) };
        pane.AddThemeConstantOverride("separation", 6);

        var head = new HBoxContainer();
        pane.AddChild(head);

        var t = new Label { Text = "当前牌组清单" };
        t.AddThemeFontSizeOverride("font_size", 15);
        t.AddThemeColorOverride("font_color", SvWbTheme.TextPrimary);
        head.AddChild(t);
        head.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        var toggle = new Button { Text = "切换视图" };
        SvWbTheme.StyleButton(toggle);
        toggle.Pressed += () => { _bigView = !_bigView; RefreshDeckList(); };
        head.AddChild(toggle);

        var clear = new Button { Text = "清空" };
        SvWbTheme.StyleButton(clear, customAccent: SvWbTheme.StatusDanger);
        // 走 ClearAll：内部抑制逐张通知，只在最后刷新一次。
        // RefreshAll 全量重建控件，30 张卡就是 1800 次重建 —— 界面卡死。
        clear.Pressed += () => _vm.ClearAll();
        head.AddChild(clear);

        var scroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        pane.AddChild(scroll);

        _deckList = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _deckList.AddThemeConstantOverride("separation", 3);
        scroll.AddChild(_deckList);

        _errorLabel = new Label { AutowrapMode = TextServer.AutowrapMode.WordSmart };
        _errorLabel.AddThemeFontSizeOverride("font_size", 11);
        _errorLabel.AddThemeColorOverride("font_color", SvWbTheme.StatusDanger);
        pane.AddChild(_errorLabel);

        return pane;
    }

    // ---------------------------------------------------------------- 刷新
    private void RefreshAll()
    {
        RefreshExtraClanTabs();
        RefreshTopBar();
        // 投入 / 移除一张卡不该重建整个卡池网格 ——
        // ⚠ 这里**绝不能**重置 _currentPage：
        // 就被弹回第 1 页。页码只在筛选条件变更时重置。
        if (_gridWidgets.Count == 0) RefreshCardGrid();
        else UpdateCardGridInPlace();
        RefreshDeckList();
    }

    /// 原作「投入 / 移除」只改的豆子数与锁定态，原位刷新即可。
    private void UpdateCardGridInPlace()
    {
        var allowed = _vm.CurrentProfile.AllowedClans;
        bool cross = _vm.CurrentProfile.AllowCrossCraft;
        foreach (var (cid, w) in _gridWidgets)
        {
            if (!IsInstanceValid(w) || w.Card == null) continue;
            bool locked = !cross && w.Card.Clan.IsValid && !allowed.Contains(w.Card.Clan.Name);
            w.SetLocked(locked);
            w.UpdateDeckCopyState(_vm.GetCopyCount(cid), _vm.GetMaxLimitForCard(cid));
        }
    }

    /// 重建副职业页签。
    private void RefreshExtraClanTabs()
    {
        if (_extraClanTabs == null) return;
        foreach (var c in _extraClanTabs.GetChildren()) c.QueueFree();

        var allowed = _vm.CurrentProfile.AllowedClans;
        string self = _vm.WorkingDeck.LeaderClan ?? "中立";

        foreach (var clan in allowed)
        {
            if (string.Equals(clan, self, StringComparison.OrdinalIgnoreCase)) continue;
            if (string.Equals(clan, "中立", StringComparison.OrdinalIgnoreCase)) continue;

            string c = clan;
            var b = new Button { Text = "★ 副职业: " + SvWbTheme.ClanDisplayZh(clan) };
            SvWbTheme.StyleButton(b, customAccent: SvWbTheme.AccentPurple);
            // 页码重置必须在回调**内**（179 号文档 D5）：
            // 写在外面会让玩家翻到第 3 页点一张卡就被弹回第 1 页。
            b.Pressed += () => { _vm.ActiveClanFilter = c; _currentPage = 0; RefreshCardGrid(); };
            _extraClanTabs.AddChild(b);
        }
    }

    private void RefreshTopBar()
    {
        var p = _vm.CurrentProfile;
        var baseRules = _vm.CurrentPool.BaseRules;
        int total = _vm.TotalCardCount;

        bool expanded = p.MaxDeckSize != baseRules.MaxDeckSize;
        _capacityLabel.Text = $"卡牌: {total} / {p.MaxDeckSize}" + (expanded ? " ★" : "");
        _capacityLabel.AddThemeColorOverride("font_color",
            expanded ? SvWbTheme.AccentGold
          : total == p.MaxDeckSize ? SvWbTheme.StatusValid
          : SvWbTheme.StatusWarn);

        var extra = new List<string>();
        if (p.LeaderInitialLife != baseRules.LeaderInitialLife)
            extra.Add($"{p.LeaderInitialLife}血");
        if (p.StartingHandSize != baseRules.StartingHandSize)
            extra.Add($"起手{p.StartingHandSize}张");
        if (p.InitialEpBonus != 0) extra.Add($"EP+{p.InitialEpBonus}");
        _startupLabel.Text = extra.Count > 0 ? $"★ 开局: {string.Join(" | ", extra)}" : "";
        _startupLabel.AddThemeColorOverride("font_color", SvWbTheme.AccentGold);

        _extraClanBtn.Visible = p.AllowedChosenClanSlots > 0;
        if (_extraClanBtn.Visible)
        {
            int chosen = _vm.WorkingDeck.ChosenExtraClans?.Count ?? 0;
            _extraClanBtn.Text = $"+ 副职业 ({chosen}/{p.AllowedChosenClanSlots})";
        }

        _statusLabel.Text = p.IsValid ? "✔ 构筑合法" : $"⚠ {p.Errors.Count} 项规则未满足";
        _statusLabel.AddThemeColorOverride("font_color",
            p.IsValid ? SvWbTheme.StatusValid : SvWbTheme.StatusDanger);

        _errorLabel.Text = p.IsValid ? "" : string.Join("\n", p.Errors.Take(4));

        _curve.SetData(_vm.GetCostCurve());
        int followers = 0, spells = 0, amulets = 0;
        foreach (var (def, count, _) in _vm.GetDeckEntries())
        {
            if (def.Kind == CardKind.Follower) followers += count;
            else if (def.Kind == CardKind.Spell) spells += count;
            else amulets += count;
        }
        _statsLabel.Text = $"随从: {followers}  法术: {spells}  护符: {amulets}";
    }


    /// 攻击力 / 生命值筛选下拉：0..8，8 表示 8 以上。
    private static OptionButton MakeNumberFilter(string label, Action<int?> onChange)
    {
        var opt = new OptionButton { CustomMinimumSize = new Vector2(112, 30) };
        opt.AddItem(label + ": 全部");
        for (int i = 0; i <= 8; i++) opt.AddItem(i < 8 ? (label + " " + i) : (label + " 8+"));
        SvWbTheme.StyleButton(opt);
        SvWbTheme.StyleOptionPopup(opt);
        opt.ItemSelected += i =>
        {
            int k = (int)i;
            onChange(k <= 0 ? (int?)null : k - 1);
        };
        return opt;
    }

    private void RefreshCardGrid()
    {
        _tooltip?.HideTooltip();
        foreach (var c in _cardGrid.GetChildren()) c.QueueFree();
        _gridWidgets.Clear();

        var pool = _vm.CurrentPool;
        var allowed = _vm.CurrentProfile.AllowedClans;
        bool cross = _vm.CurrentProfile.AllowCrossCraft;

        var all = _vm.GetFilteredPoolCards();
        _totalPages = Math.Max(1, (all.Count + PageSize - 1) / PageSize);
        _currentPage = Math.Clamp(_currentPage, 0, _totalPages - 1);
        var page = all.Skip(_currentPage * PageSize).Take(PageSize).ToList();

        if (_pageLabel != null)
            _pageLabel.Text = $"第 {_currentPage + 1} / {_totalPages} 页　（共 {all.Count} 张）";
        if (_prevPageBtn != null) _prevPageBtn.Disabled = _currentPage <= 0;
        if (_nextPageBtn != null) _nextPageBtn.Disabled = _currentPage >= _totalPages - 1;

        foreach (var def in page)
        {
            var w = new CardVisualWidget();
            bool locked = !cross && def.Clan.IsValid && !allowed.Contains(def.Clan.Name);
            w.Setup(def, _store.CardPrinter,
                    _vm.GetCopyCount(def.CardId), _vm.GetMaxLimitForCard(def.CardId));
            w.SetLocked(locked);
            _gridWidgets[def.CardId] = w;

            var d = def;
            w.OnLeftClick += _ =>
            {
                if (!_vm.TryAddCard(d.CardId, out string _why))
                {
                    // 加不进去时轻微抖动，给出可感知的反馈
                    var tw = CreateTween();
                    tw.TweenProperty(w, "position:x", w.Position.X + 4, 0.04f);
                    tw.TweenProperty(w, "position:x", w.Position.X - 4, 0.04f);
                    tw.TweenProperty(w, "position:x", w.Position.X, 0.04f);
                }
            };
            w.OnRightClick += cd => ShowInspector(cd);
            w.OnHoverEntered += (cd, ctrl) => _tooltip?.ShowForCard(cd, _store.CardPrinter, ctrl);
            w.OnHoverExited += _ => _tooltip?.HideTooltip();
            _cardGrid.AddChild(w);
        }
    }

    private void RefreshDeckList()
    {
        _tooltip?.HideTooltip();
        foreach (var c in _deckList.GetChildren()) c.QueueFree();

        foreach (var (def, count, limit) in _vm.GetDeckEntries())
        {
            if (_bigView)
            {
                var w = new CardVisualWidget();
                w.Setup(def, _store.CardPrinter, count, limit);
                var d0 = def;
                w.OnLeftClick += _ => _vm.RemoveCard(d0.CardId);
                w.OnRightClick += cd => ShowInspector(cd);
                w.OnHoverEntered += (cd, ctrl) => _tooltip?.ShowForCard(cd, _store.CardPrinter, ctrl);
                w.OnHoverExited += _ => _tooltip?.HideTooltip();
                _deckList.AddChild(w);
            }
            else
            {
                var strip = new DeckStripWidget();
                strip.Setup(def, count, limit);
                var d = def;
                strip.OnLeftClick += _ => _vm.RemoveCard(d.CardId);
                strip.OnRightClick += cd => ShowInspector(cd);
                strip.OnHoverEntered += (cd, ctrl) => _tooltip?.ShowForCard(cd, _store.CardPrinter, ctrl);
                strip.OnHoverExited += _ => _tooltip?.HideTooltip();
                _deckList.AddChild(strip);
            }
        }
    }

    /// 开发期入口：强制让浮窗显示卡池里第一张卡的效果（截图用）。
    public void ShowFirstTooltipForShot()
    {
        var first = _vm.GetFilteredPoolCards().FirstOrDefault();
        if (first == null || _tooltip == null) return;

        // 造一个锚点控件包住第一格，让浮窗有位置可依。
        var anchorCtrl = _cardGrid.GetChildren().OfType<CardVisualWidget>().FirstOrDefault();
        if (anchorCtrl != null)
            _tooltip.ShowForCard(first, _store.CardPrinter, anchorCtrl);
    }

    private void ShowInspector(CardDef def)
    {
        var modal = CardInspectorModal.Create(def, _store.CardPrinter);
        AddChild(modal);
        modal.OnClosed += () => { };
    }

    private void ShowExtraClanPicker()
    {
        var dlg = new AcceptDialog { Title = "选择副职业" };
        var list = new VBoxContainer();
        dlg.AddChild(list);

        foreach (var clan in AllClans)
        {
            if (string.Equals(clan, _vm.WorkingDeck.LeaderClan, StringComparison.OrdinalIgnoreCase))
                continue;
            string c = clan;
            var b = new Button { Text = SvWbTheme.ClanDisplayZh(clan) };
            SvWbTheme.StyleButton(b);
            b.Pressed += () => { _vm.ToggleChosenExtraClan(c); dlg.QueueFree(); };
            list.AddChild(b);
        }

        AddChild(dlg);
        dlg.PopupCentered();
    }
}
```

### `src/Ui/Decks/DeckListView.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Decks;

/// 界面 1：卡组一览（卡组盒陈列架）。
public partial class DeckListView : Control
{
    public event Action<ConstructedDeck> OnEditDeck;
    public event Action OnCreateDeck;
    public event Action<ConstructedDeck> OnBattleDeck;
    public event Action OnOpenDiyWorkshop;
    public event Action OnOpenPackManager;
    /// 顶部「← 返回」：回到主界面，而不是什么都不做。
    public event Action OnExitToMainMenu;

    private readonly GameSessionStore _store;
    private string _poolFilter;

    private GridContainer _grid;
    private ScrollContainer _scrollHost;
    private HBoxContainer _poolTabs;
    private Label _countLabel;

    public DeckListView(GameSessionStore store, string poolFilter = null)
    {
        _store = store ?? throw new ArgumentNullException(nameof(store));
        _poolFilter = poolFilter;
    }

    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);

        // 背景由 DeckManagementRoot 的 AstralBackgroundCanvas 提供，这里不铺纯色。

        var root = new VBoxContainer();
        root.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        root.AddThemeConstantOverride("separation", 0);
        AddChild(root);

        root.AddChild(BuildTopBar());

        // 主陈列区
        // MarginContainer / ScrollContainer 都必须**双向** ExpandFill。
        // 编译期完全正常，只有真正跑起来才暴露。
        var margin = new MarginContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        margin.AddThemeConstantOverride("margin_left", 24);
        margin.AddThemeConstantOverride("margin_right", 24);
        margin.AddThemeConstantOverride("margin_top", 20);
        margin.AddThemeConstantOverride("margin_bottom", 20);
        root.AddChild(margin);

        var scroll = new ScrollContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        margin.AddChild(scroll);
        _scrollHost = scroll;
        SvWbTheme.StyleScroll(scroll);

        // 网格宽度跟着滚动容器走。
        // 网格按内容撑开，最后一列直接顶到窗口外 —— 三列四列都会裁掉一张。
        _grid = new GridContainer
        {
            Columns = 4,
            SizeFlagsHorizontal = SizeFlags.Fill,
        };
        _grid.AddThemeConstantOverride("h_separation", 20);
        _grid.AddThemeConstantOverride("v_separation", 20);
        scroll.AddChild(_grid);

        // 列数按实际可用宽度算。
        // 宽度不受窗口约束，1280 宽下第 4 张牌组会被窗口右缘裁掉。
        scroll.Resized += OnViewResized;
        CallDeferred(nameof(OnViewResized));

        BuildPoolTabs();
        Refresh();
    }

    /// 顶栏分两行。
    /// 行二：赛制卡池页签（数量随 data/pools/ 增长，必须独占一行）
    private void OnViewResized()
    {
        RecomputeColumns();
        // 列数变了必须重新排一次，否则 GridContainer 仍按旧列数摆位。
        if (_grid != null) _grid.QueueSort();
    }

    /// 按当前可用宽度重算网格列数。
    private void RecomputeColumns()
    {
        if (_grid == null) return;

        const float CARD_W = 300f, H_GAP = 20f, MARGIN = 56f;

        // 用滚动容器的实际宽度，不用本视图的 Size ——
        // 视图在 _Ready 阶段 Size 仍是 0，按 0 算会永远得到默认列数。
        float avail = _scrollHost != null && _scrollHost.Size.X > 0
            ? _scrollHost.Size.X - MARGIN
            : 1280f - MARGIN;
        int cols = Math.Max(1, (int)((avail + H_GAP) / (CARD_W + H_GAP)));

        // 实际卡宽 280 + 条纹/描边会略微撑开，按 300 估一个安全档，
        // 宁可少一列也不让最右侧那张被窗口裁掉一半。

        if (_grid.Columns != cols) _grid.Columns = cols;
    }

    private Control BuildTopBar()
    {
        var bar = new PanelContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        bar.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.BorderSubtle, 0, 0, 4));

        var col = new VBoxContainer();
        col.AddThemeConstantOverride("separation", 8);
        bar.AddChild(col);

        // ---------------- 行一 ----------------
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);
        col.AddChild(row);

        var back = new Button { Text = "← 返回" };
        SvWbTheme.StyleButton(back);
        back.Pressed += () => OnExitToMainMenu?.Invoke();
        row.AddChild(back);

        var title = new Label { Text = "牌组一览 / DECKS" };
        title.AddThemeFontSizeOverride("font_size", 22);
        title.AddThemeColorOverride("font_color", SvWbTheme.TextPrimary);
        row.AddChild(title);

        row.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        var diyBtn = new Button { Text = "🛠 DIY 造卡工坊" };
        SvWbTheme.StyleButton(diyBtn, isPrimary: true, customAccent: SvWbTheme.AccentPurple);
        diyBtn.Pressed += () => OnOpenDiyWorkshop?.Invoke();
        row.AddChild(diyBtn);

        var packBtn = new Button { Text = "🌐 卡包/卡池管理" };
        SvWbTheme.StyleButton(packBtn);
        packBtn.Pressed += () => OnOpenPackManager?.Invoke();
        row.AddChild(packBtn);

        var importBtn = new Button { Text = "📥 导入牌组代码" };
        SvWbTheme.StyleButton(importBtn);
        importBtn.Pressed += ShowImportDialog;
        row.AddChild(importBtn);

        _countLabel = new Label();
        _countLabel.AddThemeFontSizeOverride("font_size", 13);
        _countLabel.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        row.AddChild(_countLabel);

        // ---------------- 行二 ----------------
        // 而数量会随卡池增加而增长，所以必须独占一行并允许横向滚动。
        var tabScroll = new ScrollContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            CustomMinimumSize = new Vector2(0, 44),
            HorizontalScrollMode = ScrollContainer.ScrollMode.Auto,
            VerticalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        SvWbTheme.StyleScroll(tabScroll);
        col.AddChild(tabScroll);

        _poolTabs = new HBoxContainer();
        _poolTabs.AddThemeConstantOverride("separation", 6);
        tabScroll.AddChild(_poolTabs);

        return bar;
    }

    /// 重建卡池过滤页签。选中项由 _poolFilter 决定，空串代表「全部卡池」。
    private void BuildPoolTabs()
    {
        if (_poolTabs == null) return;
        foreach (var c in _poolTabs.GetChildren()) c.QueueFree();

        AddPoolTab("全部卡池", null);
        // Dictionary 遍历顺序不稳定，页签位置每次启动都可能变。
        // 按 PoolId 排序保证顺序固定（standard 会在最后，符合「官方标准」的定位）。
        foreach (var kv in _store.PoolConfigs.OrderBy(k => k.Key, StringComparer.Ordinal))
            AddPoolTab(kv.Value.Name ?? kv.Key, kv.Key);
    }

    private void AddPoolTab(string caption, string poolId)
    {
        bool selected = string.IsNullOrEmpty(poolId)
            ? string.IsNullOrEmpty(_poolFilter)
            : string.Equals(_poolFilter, poolId, StringComparison.OrdinalIgnoreCase);

        var b = new Button { Text = caption };
        SvWbTheme.StyleButton(b, isPrimary: selected);
        string pid = poolId;
        b.Pressed += () =>
        {
            _poolFilter = pid;
            BuildPoolTabs();
            Refresh();
        };
        _poolTabs.AddChild(b);
    }

    public void Refresh()
    {
        if (_grid == null) return;
        foreach (var c in _grid.GetChildren()) c.QueueFree();

        _grid.AddChild(BuildNewDeckTile());

        var decks = _store.SavedDecks
            .Where(d => string.IsNullOrEmpty(_poolFilter) || d.PoolId == _poolFilter)
            .ToList();

        foreach (var d in decks) _grid.AddChild(BuildDeckBox(d));

        if (_countLabel != null) _countLabel.Text = $"已创建: {decks.Count} 副";
    }

    /// 第一格：新建牌组引导卡。
    private Control BuildNewDeckTile()
    {
        var box = new PanelContainer { CustomMinimumSize = new Vector2(280, 180) };
        box.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            new Color(0.02f, 0.08f, 0.12f, 0.9f), SvWbTheme.AccentCyan, 12, 2, 8));
        box.MouseDefaultCursorShape = CursorShape.PointingHand;
        box.MouseFilter = MouseFilterEnum.Stop;

        var v = new VBoxContainer();
        v.Alignment = BoxContainer.AlignmentMode.Center;
        box.AddChild(v);

        var plus = new Label
        {
            Text = "＋",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        plus.AddThemeFontSizeOverride("font_size", 48);
        plus.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        v.AddChild(plus);

        var cap = new Label
        {
            Text = "新建牌组 / CREATE DECK",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        cap.AddThemeFontSizeOverride("font_size", 14);
        cap.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        v.AddChild(cap);

        box.GuiInput += (InputEvent e) =>
        {
            if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
                OnCreateDeck?.Invoke();
        };
        return box;
    }

    /// 已有卡组盒。
    private Control BuildDeckBox(ConstructedDeck deck)
    {
        var pool = _store.GetPoolView(deck.PoolId);
        // 状态数字 100% 来自后端：UI 不自己数牌。
        var profile = DeckRuleResolver.ResolveAndValidate(deck, pool);
        int total = deck.Cards.Sum(c => c.count);

        Color clanCol = SvWbTheme.ClanColor(deck.LeaderClan);
        var box = new PanelContainer { CustomMinimumSize = new Vector2(280, 180) };
        box.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.BorderSubtle, 12, 1, 6));

        var outer = new VBoxContainer();
        outer.AddThemeConstantOverride("separation", 6);
        box.AddChild(outer);

        // 职业代表色发光横条
        var stripe = new ColorRect { Color = clanCol, CustomMinimumSize = new Vector2(0, 6) };
        outer.AddChild(stripe);

        // 上半：职业徽章 + 名称 + 卡池胶囊
        var top = new HBoxContainer();
        outer.AddChild(top);

        var badge = new PanelContainer { CustomMinimumSize = new Vector2(40, 40) };
        badge.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            clanCol.Darkened(0.55f), clanCol, 20, 2, 3));
        var badgeTxt = new Label
        {
            Text = SvWbTheme.ClanDisplayZh(deck.LeaderClan).Substring(0, 1),
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
        };
        badgeTxt.AddThemeFontSizeOverride("font_size", 18);
        badgeTxt.AddThemeColorOverride("font_color", Colors.White);
        badge.AddChild(badgeTxt);
        top.AddChild(badge);

        var nameCol = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        top.AddChild(nameCol);

        var nameLbl = new Label { Text = deck.Name, ClipText = true };
        nameLbl.AddThemeFontSizeOverride("font_size", 18);
        nameLbl.AddThemeColorOverride("font_color", SvWbTheme.TextPrimary);
        nameCol.AddChild(nameLbl);

        var poolTag = new Label { Text = $"[{deck.PoolId}]" };
        poolTag.AddThemeFontSizeOverride("font_size", 11);
        poolTag.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        nameCol.AddChild(poolTag);

        // 中部：费用最高的 3 张核心卡（原版卡组盒的招牌展示位）
        var core = deck.Cards
            .Select(c => (def: pool.Catalog.TryGetCard(c.cardId), count: c.count))
            .Where(x => x.def != null)
            .OrderByDescending(x => x.def.BaseCost)
            .ThenBy(x => x.def.CardId)
            .Take(3)
            .ToList();
        if (core.Count > 0)
        {
            var coreRow = new HBoxContainer();
            coreRow.AddThemeConstantOverride("separation", 6);
            outer.AddChild(coreRow);
            foreach (var (d, _) in core)
            {
                var chip = new Label
                {
                    Text = "◆ " + DeckEditorViewModel.DisplayName(d),
                    ClipText = true,
                    // 不能 ExpandFill：三张卡名各自撑一份最小宽，
                    // 会把整个网格单元顶到 430+，右边那张牌组卡被窗口裁掉。
                    SizeFlagsHorizontal = SizeFlags.ShrinkBegin,
                    CustomMinimumSize = new Vector2(72, 0),
                };
                chip.AddThemeFontSizeOverride("font_size", 10);
                chip.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
                coreRow.AddChild(chip);
            }
        }

        // 中部：构筑修正徽章
        var mods = new HBoxContainer();
        mods.AddThemeConstantOverride("separation", 8);
        outer.AddChild(mods);
        if (profile.MaxDeckSize != 40)
            mods.AddChild(Tag($"★ {profile.MaxDeckSize}张构筑", SvWbTheme.AccentGold));
        if (profile.LeaderInitialLife != 20)
            mods.AddChild(Tag($"★ 主战者{profile.LeaderInitialLife}血", SvWbTheme.AccentGold));
        if (profile.AllowedChosenClanSlots > 0)
            mods.AddChild(Tag($"★ 副职业{profile.AllowedChosenClanSlots}", SvWbTheme.AccentPurple));

        var spacer = new Control { SizeFlagsVertical = SizeFlags.ExpandFill };
        outer.AddChild(spacer);

        // 下部：状态徽章 + 操作按钮。
        // 改成两行：状态单独一行，四个按钮一行且尺寸收紧。
        var statusRow = new HBoxContainer();
        outer.AddChild(statusRow);

        bool ok = profile.IsValid;
        var status = Tag(
            ok ? $"✔ {total} / {profile.MaxDeckSize} 可出战"
               : $"⚠ {total} / {profile.MaxDeckSize} 未完成",
            ok ? SvWbTheme.StatusValid : SvWbTheme.StatusWarn);
        statusRow.AddChild(status);
        statusRow.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        var bottom = new HBoxContainer();
        bottom.AddThemeConstantOverride("separation", 4);
        outer.AddChild(bottom);
        bottom.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        // 【⚔ 出战】：带这副牌组直接进战斗桌面。
        // 与其弹个错误框，不如直接禁掉。
        var battleBtn = new Button
        {
            Text = "⚔ 出战",
            Disabled = !ok,
            CustomMinimumSize = new Vector2(72, 34),
        };
        battleBtn.AddThemeFontSizeOverride("font_size", 13);
        SvWbTheme.StyleButton(battleBtn, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        battleBtn.Pressed += () => OnBattleDeck?.Invoke(deck);
        bottom.AddChild(battleBtn);

        var editBtn = new Button { Text = "编辑", CustomMinimumSize = new Vector2(52, 34) };
        editBtn.AddThemeFontSizeOverride("font_size", 13);
        SvWbTheme.StyleButton(editBtn, isPrimary: true);
        editBtn.Pressed += () => OnEditDeck?.Invoke(deck);
        bottom.AddChild(editBtn);

        var dupBtn = new Button { Text = "复制", CustomMinimumSize = new Vector2(52, 34) };
        dupBtn.AddThemeFontSizeOverride("font_size", 13);
        SvWbTheme.StyleButton(dupBtn);
        dupBtn.Pressed += () =>
        {
            var copy = _store.DuplicateDeck(deck);
            _store.SaveDeck(copy);
            Refresh();
        };
        bottom.AddChild(dupBtn);

        var delBtn = new Button { Text = "🗑" };
        SvWbTheme.StyleButton(delBtn, customAccent: SvWbTheme.StatusDanger);
        delBtn.Pressed += () => ConfirmDelete(deck);
        bottom.AddChild(delBtn);

        return box;
    }

    private static Label Tag(string text, Color color)
    {
        var l = new Label { Text = text };
        l.AddThemeFontSizeOverride("font_size", 11);
        l.AddThemeColorOverride("font_color", color);
        return l;
    }

    /// 导入牌组代码：接受一个 .deck.json 的裸 JSON 或完整路径。
    private void ShowImportDialog()
    {
        var dlg = new AcceptDialog { Title = "导入牌组代码" };
        var v = new VBoxContainer();
        dlg.AddChild(v);

        var input = new TextEdit
        {
            CustomMinimumSize = new Vector2(520, 180),
            PlaceholderText = "粘贴 .deck.json 内容，或填写 data/decks/ 下的文件名",
        };
        v.AddChild(input);

        dlg.Confirmed += () =>
        {
            string raw = (input.Text ?? "").Trim();
            if (raw.Length == 0) { dlg.QueueFree(); return; }
            try
            {
                var d = System.Text.Json.JsonDocument.Parse(raw);
                var r = d.RootElement;
                var deck = new ConstructedDeck
                {
                    DeckId = Guid.NewGuid().ToString("N").Substring(0, 8),
                    Name = r.TryGetProperty("name", out var n) ? (n.GetString() ?? "导入牌组") : "导入牌组",
                    PoolId = r.TryGetProperty("pool_id", out var pi) ? (pi.GetString() ?? "standard") : "standard",
                    LeaderClan = r.TryGetProperty("leader_clan", out var lc) ? (lc.GetString() ?? "中立") : "中立",
                };
                if (r.TryGetProperty("cards", out var cs) && cs.ValueKind == System.Text.Json.JsonValueKind.Array)
                {
                    foreach (var c in cs.EnumerateArray())
                    {
                        int id = c.TryGetProperty("card_id", out var idv) ? idv.GetInt32() : 0;
                        int cnt = c.TryGetProperty("count", out var cv) ? cv.GetInt32() : 1;
                        if (id > 0 && cnt > 0) deck.Cards.Add((id, cnt));
                    }
                }
                _store.SaveDeck(deck);
                Refresh();
            }
            catch
            {
                // 解析失败就什么都不做：静默失败比塞进一副坏牌组好
            }
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();

        AddChild(dlg);
        dlg.PopupCentered();
    }

    private void ConfirmDelete(ConstructedDeck deck)
    {
        var dlg = new ConfirmationDialog
        {
            Title = "删除牌组",
            DialogText = $"确定删除《{deck.Name}》？此操作不可撤销。",
        };
        AddChild(dlg);
        dlg.Confirmed += () =>
        {
            _store.DeleteDeck(deck.DeckId);
            Refresh();
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        dlg.PopupCentered();
    }
}
```

### `src/Ui/Decks/DeckManagementRoot.cs`

```csharp
using System;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui.Decks;

/// 卡组管理根控制器：管理三大界面的切换。
public partial class DeckManagementRoot : Control
{
    private GameSessionStore _store;
    private Control _current;

    public override void _Ready()
    {
        SetAnchorsPreset(LayoutPreset.FullRect);

        // 189 号文档 问题 3：全游戏 Label 自动渐变。
        // 不必去 55 个 UI 文件里逐个改 new Label。
        SvWbTheme.InstallGlobalLabelGradientHook(GetTree());

        // 星象圣殿背景（替代单调色块）：渐变 + 星轨同心圆 + 斜向圣光带。
        var bg = new AstralBackgroundCanvas();
        AddChild(bg);

        _store = new GameSessionStore();
        try
        {
            _store.Initialize();
        }
        catch (Exception ex)
        {
            ShowFatal(ex.Message);
            return;
        }

        ShowMainMenu();
    }

    /// 主界面 · Astral Sanctum。
    private void ShowMainMenu()
    {
        var menu = new MainMenuView();
        Swap(menu);
        menu.Boot(_store);

        menu.OnStartBattle    += () => ShowBattleSelect();
        menu.OnLanBattle      += ShowLanLobby;
        // 本机双开第二实例：直接开大厅并自动 127.0.0.1 加入，绕开 VPN fake-ip 广播。
        menu.OnAutoJoinLocal  += poolId =>
        {
            var lobby = OpenLanLobby();
            lobby.AutoJoinLocal(poolId);
        };
        menu.OnDeckManagement += ShowDeckList;
        menu.OnDiyWorkshop    += ShowDiyWorkshop;
        menu.OnPackManager    += ShowPackManager;
        menu.OnCardGallery    += ShowCardGallery;
        menu.OnQuit           += () => GetTree().Quit();
    }

    /// 局域网 / Radmin 联机大厅：建房或加入房间，成功后进独立房间场景。
    private void ShowLanLobby() => OpenLanLobby();

    /// 创建并接线大厅；返回大厅实例，供 --join-local 自动加入复用。
    private Net.LanLobbyModal OpenLanLobby()
    {
        var lobby = new Net.LanLobbyModal();
        AddChild(lobby);
        lobby.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        lobby.Boot(_store);

        lobby.OnCancelled += () => lobby.QueueFree();

        // 加入成功 = 客机已连入房间，绝不在这里建对局/Attach。
        lobby.OnJoinRoom += info =>
        {
            // 加入动作已完成，大厅是覆盖层（不在 _current 里），必须显式关掉，
            // 否则它会盖在房间界面上。_ExitTree 会再停一次发现服务，幂等。
            lobby.QueueFree();
            var deck = lobby.PendingJoinDeck
                       ?? _store.SavedDecks.FirstOrDefault(d => d.PoolId == info.PoolId);
            if (deck == null) return;

            var client = new Net.RemoteBattleClient();
            _remoteClient = client;
            client.MyDeck = deck;
            // 握手带上卡池指纹与我方牌组，供权威端校验（铁律一）。
            client.PoolHash = ShadowverseFan.KernelV3.Net.PoolIntegrityHasher
                .ComputePoolHash(_store.GetPoolView(deck.PoolId));

            var room = new Net.LanRoomView();
            Swap(room);
            room.BootGuestRoom(_store, info.PoolId, deck, client);
            room.OnLeaveRoom += LeaveLanRoom;
            room.OnStartMatchRequested += first => StartNetworkBattle(first, isHost: false);
            // 连接发起后服务端回 ACK + 首包 ROOM，房间界面据此刷新。
            _ = client.ConnectAsync(info.Ip, info.Port, 1);
        };

        // 建房成功 = 房主起监听并**立刻**进入房间界面，大厅生命周期结束，广播由房间接管（176 号文档 二.3）。
        lobby.OnHostRoom += (poolId, deck) =>
        {
            lobby.QueueFree();
            _hostingPoolId = poolId;
            _hostingDeck = deck;

            var host = new ShadowverseFan.KernelV3.Net.AuthoritativeMatchHost();
            _authoritativeHost = host;
            var poolView = _store.GetPoolView(poolId);
            host.BeginHosting(poolView, deck);

            var room = new Net.LanRoomView();
            Swap(room);
            room.BootHostRoom(_store, poolId, deck, host);
            room.OnLeaveRoom += LeaveLanRoom;
            room.OnStartMatchRequested += first => StartNetworkBattle(first, isHost: true);
        };
        return lobby;
    }

    private Net.RemoteBattleClient _remoteClient;
    private ShadowverseFan.KernelV3.Net.AuthoritativeMatchHost _authoritativeHost;
    private string _hostingPoolId;
    private ShadowverseFan.KernelV3.Packs.ConstructedDeck _hostingDeck;

    /// 只有 START 到达才建对局。房主用 BeginHosting 期间登记的最新牌组，
    private void StartNetworkBattle(int firstPlayer, bool isHost)
    {
        var view = new Battle.BattleScreenRoot();
        Swap(view);
        view.OnExitToDecks += () =>
        {
            _authoritativeHost?.Dispose();
            _authoritativeHost = null;
            _remoteClient?.Dispose();
            _remoteClient = null;
            ShowMainMenu();
        };

        if (isHost)
        {
            var hostDeck = _authoritativeHost?.HostDeck ?? _hostingDeck;
            var clientDeck = _authoritativeHost?.ClientDeck;
            // 房主即权威端 player0，firstPlayer 直接用服务端编号；
            // BootHost 结束后才 Attach(state, runner) 推首份快照。
            view.BootHost(_store, hostDeck, clientDeck ?? hostDeck, _authoritativeHost, firstPlayer);
        }
        else
        {
            var deck = _remoteClient?.MyDeck ?? _hostingDeck;
            // 客机本地 UI 以 0=我方 / 1=敌方：服务端 1（客机先手）= 本地 0，
            // 服务端 0（房主先手）= 本地 1。换算后后手补偿才落在正确一侧。
            int localFirst = firstPlayer == 1 ? 0 : 1;
            view.BootRemote(_store, deck, deck, _remoteClient, localFirst);
        }
    }

    /// 离开房间：关掉连接/监听，回主菜单。
    private void LeaveLanRoom()
    {
        _authoritativeHost?.Dispose();
        _authoritativeHost = null;
        _remoteClient?.Dispose();
        _remoteClient = null;
        _hostingDeck = null;
        ShowMainMenu();
    }

    /// 卡片一览 / 图鉴：浏览全量卡池并切换原画⇄异画。
    private void ShowCardGallery()
    {
        var view = new Decks.CardGalleryView();
        Swap(view);
        view.Boot(_store);
        view.OnBack += ShowMainMenu;
    }

    /// 对战选择窗：先卡池、再双方牌组，然后直接开局。
    private void ShowBattleSelect(ConstructedDeck presetMine = null)
    {
        var dlg = new BattleSelectDialog();
        AddChild(dlg);
        dlg.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        dlg.Boot(_store, presetMine);

        dlg.OnCancelled += () => dlg.QueueFree();
        dlg.OnStart += (my, foe, firstPlayer) =>
        {
            dlg.QueueFree();
            StartBattle(my, foe, firstPlayer);
        };
    }

    private void StartBattle(ConstructedDeck my, ConstructedDeck foe, int firstPlayer = 0)
    {
        var view = new Battle.BattleScreenRoot();
        Swap(view);
        view.Boot(_store, my, foe, firstPlayer);
        view.OnExitToDecks += ShowMainMenu;
    }

    private void Swap(Control next)
    {
        if (_current != null)
        {
            _current.QueueFree();
            _current = null;
        }
        _current = next;
        AddChild(next);

        // 必须显式铺满父容器。
        // 必须用 AndOffsets 版本才会真正铺满。
        next.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
    }

    private void ShowDeckList()
    {
        var view = new DeckListView(_store);
        view.OnExitToMainMenu += ShowMainMenu;
        view.OnCreateDeck += ShowWizard;
        view.OnEditDeck += d => ShowBuilder(d);
        view.OnBattleDeck += d => ShowBattle(d);
        view.OnOpenDiyWorkshop += ShowDiyWorkshop;
        view.OnOpenPackManager += ShowPackManager;
        Swap(view);
    }

    private void ShowBattle(ConstructedDeck deck)
    {
        // 从牌组列表「直接开打」也走同一个选择窗：先后手是开局必须能选的，
        // 不能因为入口不同就写死我方先手。这里预选好这副牌组，只需补对手与先后手。
        ShowBattleSelect(deck);
    }

    private void ShowDiyWorkshop()
    {
        if (_store == null) return;
        var view = new ShadowverseFan.Ui.Diy.DiyWorkshopView();
        view.OnBackToDecks += ShowDeckList;
        Swap(view);
        view.Boot(_store);
    }

    private void ShowPackManager()
    {
        if (_store == null) return;
        var view = new ShadowverseFan.Ui.Diy.PackAndPoolManagerView();
        view.OnBackToDecks += ShowDeckList;
        // 「编辑此卡」直接跳进 DIY 工坊并装载该卡。
        view.OnEditCardInWorkshop += (def, packId) =>
        {
            var ws = new ShadowverseFan.Ui.Diy.DiyWorkshopView();
            Swap(ws);
            ws.BootForCard(_store, def);
        };
        Swap(view);
        view.Boot(_store);
    }

    private void ShowWizard()
    {
        var modal = new CreateDeckWizardModal(_store);
        modal.OnCreated += deck =>
        {
            _store.SaveDeck(deck);
            ShowBuilder(deck);
        };
        modal.OnCancelled += () => { };
        AddChild(modal);

        // 模态层必须自己铺满：Control 的子节点 AddChild 后默认 0x0，
        // 父级是 0x0 时遮罩与居中面板全部不可见。
        modal.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
    }

    private void ShowBuilder(ConstructedDeck deck)
    {
        var view = new DeckBuilderView(_store, deck);
        view.OnSaveAndBack += _ => ShowDeckList();
        Swap(view);
    }

    /// 开发期入口：稀有度对照页（截图用）。
    public void OpenRaritySheetForShot() => ShowRaritySheet();

    /// 稀有度对照：铜/银/金/虹 各抽两张并排，用来肉眼校验卡框配色。
    private void ShowRaritySheet()
    {
        var view = new Control();
        Swap(view);

        var bg = new Widgets.AstralBackgroundCanvas();
        view.AddChild(bg);

        var title = new Label { Text = "稀有度卡框对照 · 铜 / 银 / 金 / 虹" };
        view.AddChild(title);
        title.SetAnchorsPreset(LayoutPreset.TopLeft);
        title.Position = new Vector2(40, 24);
        title.AddThemeFontSizeOverride("font_size", 24);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));

        var pool = _store.GetPoolView("official");
        string[] names = { "青铜", "白银", "黄金", "虹彩" };
        Color[] hues = { new("B07A4A"), new("C8D0DC"), new("E6B23C"), new("C77DFF") };

        const float CW = 122f, CH = 152f, GAP = 18f;

        for (int r = 1; r <= 4; r++)
        {
            float y = 62 + (r - 1) * (CH + 16f);

            var lbl = new Label { Text = names[r - 1] };
            view.AddChild(lbl);
            lbl.SetAnchorsPreset(LayoutPreset.TopLeft);
            lbl.Position = new Vector2(36, y + CH * 0.5f - 14);
            lbl.Size = new Vector2(56, 0);
            lbl.AddThemeFontSizeOverride("font_size", 17);
            lbl.AddThemeColorOverride("font_color", hues[r - 1]);

            var picks = pool.EnumerateCollectibleCards()
                .Where(c => c.Rarity == r).OrderBy(c => c.CardId).Take(4).ToList();

            for (int i = 0; i < picks.Count; i++)
            {
                var def = picks[i];
                var w = new Widgets.CardVisualWidget();
                view.AddChild(w);
                w.SetCardSize(CW, CH);
                w.Position = new Vector2(110 + i * (CW + GAP), y);
                w.Setup(def, _store.CardPrinter, 1, 3);
            }
        }
    }

    /// 开发期入口：牌组一览（截图用）。
    public void OpenDeckListForShot() => ShowDeckList();

    /// 开发期入口：主界面（截图用）。
    public void OpenMainMenuForShot() => ShowMainMenu();

    /// 开发期入口：对战选择窗（截图用）。
    public void OpenBattleSelectForShot()
    {
        ShowMainMenu();
        ShowBattleSelect();
    }

    /// 开发期入口：直接打开第一副牌组的构筑台（截图用）。
    public void OpenFirstDeckForShot()
    {
        if (_store == null) return;
        // 挑一副有卡的，没有就现造一副
        var deck = _store.SavedDecks.OrderByDescending(d => d.Cards.Count).FirstOrDefault()
                   ?? _store.CreateDeck("standard", "皇家护卫", "截图牌组");
        ShowBuilder(deck);
    }

    /// 开发期入口：直接弹创建向导（截图用）。
    public void OpenWizardForShot()
    {
        if (_store == null) return;
        ShowDeckList();
        ShowWizard();
    }

    /// 开发期入口：进构筑台并让浮窗显示第一张卡的效果（截图用）。
    public void OpenHoverForShot()
    {
        if (_store == null) return;
        var deck = _store.SavedDecks.OrderByDescending(d => d.Cards.Count).FirstOrDefault()
                   ?? _store.CreateDeck("standard", "皇家护卫", "截图牌组");
        var view = new DeckBuilderView(_store, deck);
        view.OnSaveAndBack += _ => ShowDeckList();
        Swap(view);
        CallDeferred(nameof(ForceHover));
    }

    private void ForceHover()
    {
        if (_current is DeckBuilderView bv) bv.ShowFirstTooltipForShot();
    }

    /// 开发期入口：直接进战斗桌面（截图用）。
    public void OpenBattleForShot(bool expanded, bool badges = false, bool mulligan = false, bool board = false)
    {
        if (_store == null) return;
        var deck = _store.SavedDecks.OrderByDescending(d => d.Cards.Count).FirstOrDefault()
                   ?? _store.CreateDeck("all-clans", "精灵", "截图牌组");

        var view = new Battle.BattleScreenRoot();
        Swap(view);
        view.Boot(_store, deck, deck);

        // 截图分流：--mulligan 停在换牌画面，
        // board 模式也必须跳过换牌：否则截图里只有换牌遮罩，
        // 战场上的随从全被压在后面看不见。
        if (!mulligan)
        {
            if (view.Controller != null && view.Controller.IsInMulligan)
            {
                view.Controller.ConfirmPlayerMulligan(Array.Empty<RuntimeEntity>());
                view.Rebuild();
            }
        }

        if (expanded) view.SetHandExpanded(true);
        if (badges) view.SpawnBadgeDemo();

        // board 模式：确认换牌之后再放随从。
        // 而那时仍是 Mulligan 阶段，换牌遮罩被重新建出来盖住战场。
        if (board)
        {
            GD.Print("[board] before confirm: mulligan=" + (view.Controller?.IsInMulligan));
            if (view.Controller != null && view.Controller.IsInMulligan)
                view.Controller.ConfirmPlayerMulligan(Array.Empty<RuntimeEntity>());
            GD.Print("[board] after confirm: mulligan=" + (view.Controller?.IsInMulligan)
                     + " phase=" + view.Controller?.Runner.Phase);
            view.SpawnBoardDemo();
        }
    }

    /// 开发期入口：在战斗界面制造一次伤害（截图用）。
    public void PlayDamageDemoForShot()
    {
        if (_current is Battle.BattleScreenRoot b) b.PlayDamageDemo();
    }

    /// 开发期入口：直接打开 DIY 造卡工坊（截图用）。
    public void OpenDiyForShot() => ShowDiyWorkshop();

    /// 开发期入口：直接打开卡包/卡池管理（截图用）。
    public void OpenPackMgrForShot() => ShowPackManager();

    private void ShowFatal(string msg)
    {
        var lbl = new Label
        {
            Text = "加载失败：" + msg,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        lbl.AddThemeColorOverride("font_color", SvWbTheme.StatusDanger);
        lbl.SetAnchorsPreset(LayoutPreset.Center);
        AddChild(lbl);
    }
}
```

### `src/Ui/DevShot.cs`

```csharp
using Godot;

namespace ShadowverseFan.Ui;

/// 开发期截图辅助：延迟若干帧后把当前视口存成 PNG 并退出。
/// 而「UI 到底长什么样」必须眼见为实，不能只靠编译通过。
public partial class DevShot : Node
{
    private string _path;
    private int _frames;
    private bool _openBuilder;
    private bool _openWizard;
    private bool _openHover;
    private bool _openBattle;
    private bool _battleExpanded;
    private bool _battleBadges;
    private bool _battleMulligan;
    private bool _openDiy;
    private bool _openPackMgr;
    private bool _openMenu;
    private bool _openBattleSelect;
    private bool _openDeckList;
    private bool _openRarity;
    private bool _battleBoard;
    private Vector2I _resize;
    private bool _demoDamage;

    public override void _Ready()
    {
        foreach (var a in OS.GetCmdlineUserArgs())
        {
            if (a.StartsWith("--shot=")) _path = a.Substring(7);
            if (a.StartsWith("--frames=")) int.TryParse(a.Substring(9), out _frames);
            if (a == "--builder") _openBuilder = true;
            if (a == "--wizard") _openWizard = true;
            if (a == "--hover") _openHover = true;
            if (a == "--battle") _openBattle = true;
            if (a == "--battle-expanded") { _openBattle = true; _battleExpanded = true; }
            if (a == "--battle-badges") { _openBattle = true; _battleBadges = true; }
            if (a == "--mulligan") { _openBattle = true; _battleMulligan = true; }
            if (a == "--diy") _openDiy = true;
            if (a == "--packmgr") _openPackMgr = true;
            if (a == "--menu") _openMenu = true;
            if (a == "--battle-select") _openBattleSelect = true;
            if (a == "--decklist") _openDeckList = true;
            if (a == "--rarity") _openRarity = true;
            if (a == "--board") { _openBattle = true; _battleBoard = true; }
            if (a == "--demo-damage") _demoDamage = true;
            if (a.StartsWith("--resize="))
            {
                var parts = a.Substring(9).Split('x');
                if (parts.Length == 2) _resize = new Vector2I(
                    int.TryParse(parts[0], out var rw) ? rw : 1280,
                    int.TryParse(parts[1], out var rh) ? rh : 720);
            }
        }

        // 必须在解析完 --resize= 之后再应用窗口尺寸。
        // 早先这段写在参数解析之前，_resize 还是零值 —— --resize 永远不生效。
        if (_resize.X > 0 && _resize.Y > 0)
        {
            // stretch 模式是 canvas_items + expand，
            // 视口会自动跟着窗口走，布局的 Resized 回调随即触发。
            GetWindow().Size = _resize;
        }
        if (_frames <= 0) _frames = 30;
        SetProcess(true);

        if (_openBuilder)
            CallDeferred(nameof(OpenBuilder));
        else if (_openWizard)
            CallDeferred(nameof(OpenWizard));
        else if (_openHover)
            CallDeferred(nameof(OpenHover));
        else if (_openBattle)
            CallDeferred(nameof(OpenBattle));
        else if (_openDiy)
            CallDeferred(nameof(OpenDiy));
        else if (_openPackMgr)
            CallDeferred(nameof(OpenPackMgr));
        else if (_openMenu)
            CallDeferred(nameof(OpenMenu));
        else if (_openBattleSelect)
            CallDeferred(nameof(OpenBattleSelect));
        else if (_openDeckList)
            CallDeferred(nameof(OpenDeckList));
        else if (_openRarity)
            CallDeferred(nameof(OpenRarity));
    }

    private void OpenMenu()
    {
        var root = FindRoot();
        root?.OpenMainMenuForShot();
    }

    private void OpenRarity()
    {
        var root = FindRoot();
        root?.OpenRaritySheetForShot();
    }

    private void OpenDeckList()
    {
        var root = FindRoot();
        root?.OpenDeckListForShot();
    }

    private void OpenBattleSelect()
    {
        var root = FindRoot();
        root?.OpenBattleSelectForShot();
    }

    private void OpenDiy()
    {
        var root = FindRoot();
        root?.OpenDiyForShot();
    }

    private void OpenPackMgr()
    {
        var root = FindRoot();
        root?.OpenPackMgrForShot();
    }

    private void OpenBattle()
    {
        var root = FindRoot();
        GD.Print("[art] root=" + ShadowverseFan.Ui.ContentPaths.Root);
        GD.Print("[art] path(10001110)=" + ShadowverseFan.Ui.ContentPaths.CardArtPath(10001110)
                 + " exists=" + System.IO.File.Exists(ShadowverseFan.Ui.ContentPaths.CardArtPath(10001110)));
        root?.OpenBattleForShot(_battleExpanded, _battleBadges, _battleMulligan, _battleBoard);
        if (_demoDamage) root?.PlayDamageDemoForShot();
    }

    private void OpenWizard()
    {
        var root = FindRoot();
        root?.OpenWizardForShot();
    }

    private void OpenHover()
    {
        var root = FindRoot();
        root?.OpenHoverForShot();
    }

    /// 找 DeckManagementRoot。两种场景结构都要兼容：
    private Decks.DeckManagementRoot FindRoot()
    {
        var p = GetParent();
        if (p is Decks.DeckManagementRoot direct) return direct;
        return p?.GetNodeOrNull<Decks.DeckManagementRoot>("DeckManagementRoot")
               ?? GetTree().Root.FindChild("DeckManagementRoot", true, false) as Decks.DeckManagementRoot;
    }

    private void OpenBuilder()
    {
        var root = FindRoot();
        root?.OpenFirstDeckForShot();
    }

    public override void _Process(double delta)
    {
        if (string.IsNullOrEmpty(_path)) return;
        if (_frames-- > 0) return;

        // 打印节点树尺寸：截图只能看到「结果」，布局塌了要看是哪个节点没撑开。
        DumpTree(GetTree().Root, 0);

        var img = GetViewport().GetTexture().GetImage();
        img.SavePng(_path);
        GD.Print("[DevShot] saved: " + _path);
        GetTree().Quit();
    }

    private static void DumpTree(Node n, int depth)
    {
        if (depth > 6) return;
        string size = n is Control c ? $"{c.Size.X}x{c.Size.Y} min={c.CustomMinimumSize.X}x{c.CustomMinimumSize.Y} pos={c.Position.X},{c.Position.Y}" : "";
        GD.Print(new string(' ', depth * 2) + n.Name + " [" + n.GetType().Name + "] " + size);
        foreach (var child in n.GetChildren()) DumpTree(child, depth + 1);
    }
}
```

### `src/Ui/Diy/AadAssistantPanel.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Diy;

// ============================================================================
// AAD（AI 辅助 DIY）面板 —— 185 号文档 专题二。
// ============================================================================

public sealed partial class AadAssistantPanel : VBoxContainer
{
    private AadSessionController _sess;
    private DiyWorkshopController _ctrl;
    private string _writableRoot;

    private VBoxContainer _timeline;
    private TextEdit _preview;
    private Label _status;
    /// 请求进行中的旋转指示（文档要求「异步等待期间显示 Spinner」）。
    private TextureRect _spinner;
    private double _spinT;
    private Button _sendBtn;
    private OptionButton _assetPicker;
    private bool _busy;

    public void Setup(DiyWorkshopController ctrl, AadSessionController sess, string writableRoot)
    {
        _ctrl = ctrl;
        _sess = sess;
        _writableRoot = writableRoot;

        // 卡池卡表：**每次发请求时**现取当前池（用户在 DIY 里可以随时切池）。
        // 不能在这里一次性拍快照 —— 切池后名单就过期了，
        // LLM 会按旧池的卡号造卡，召唤出来的是当前池里不存在的卡。
        _sess.CardRosterSource = () =>
        {
            var rt = _ctrl?.Store?.GetPoolRuntime(_ctrl.ActivePoolId);
            if (rt == null) return Array.Empty<(int, string)>();
            return rt.AllCards.Values
                     .Where(c => c != null && c.CardId > 0)
                     .OrderBy(c => c.CardId)
                     .Select(c => (c.CardId,
                                   string.IsNullOrWhiteSpace(c.NameChs) ? (c.Name ?? "") : c.NameChs))
                     .ToArray();
        };

        AddThemeConstantOverride("separation", 8);
        SizeFlagsHorizontal = SizeFlags.ExpandFill;
        SizeFlagsVertical = SizeFlags.ExpandFill;

        BuildTopBar();

        var scroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        SvWbTheme.StyleScroll(scroll);
        AddChild(scroll);

        _timeline = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _timeline.AddThemeConstantOverride("separation", 6);
        scroll.AddChild(_timeline);

        BuildBottomBar();
        RebuildTimeline();
    }

    // ---------------------------------------------------------------- 顶部

    private void BuildTopBar()
    {
        var bar = new HFlowContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        bar.AddThemeConstantOverride("h_separation", 8);
        bar.AddThemeConstantOverride("v_separation", 6);
        AddChild(bar);

        var cfgBtn = new Button { Text = "⚙ API 设置", CustomMinimumSize = new Vector2(110, 30) };
        SvWbTheme.StyleButton(cfgBtn);
        cfgBtn.AddThemeFontSizeOverride("font_size", 11);
        cfgBtn.Pressed += OpenConfigDialog;
        bar.AddChild(cfgBtn);

        _assetPicker = new OptionButton { CustomMinimumSize = new Vector2(170, 30) };
        SvWbTheme.StyleButton(_assetPicker);
        SvWbTheme.StyleOptionPopup(_assetPicker);
        _assetPicker.AddThemeFontSizeOverride("font_size", 11);
        bar.AddChild(_assetPicker);

        var injectBtn = new Button { Text = "➕ 插入到上下文", CustomMinimumSize = new Vector2(130, 30) };
        SvWbTheme.StyleButton(injectBtn, customAccent: SvWbTheme.AccentCyan);
        injectBtn.AddThemeFontSizeOverride("font_size", 11);
        injectBtn.Pressed += () =>
        {
            int i = _assetPicker.Selected;
            if (i < 0 || i >= _sess.PromptAssets.Count) { SetStatus("先选一个提示词资产"); return; }
            _sess.InjectPromptAsset(_sess.PromptAssets[i]);
            RebuildTimeline();
            SetStatus("已插入提示词：" + _sess.PromptAssets[i].Name);
        };
        bar.AddChild(injectBtn);

        // 186 号文档 缺陷 5：资产与会话此前只能靠手改磁盘文件。
        var newAssetBtn = new Button { Text = "📝 新建资产", CustomMinimumSize = new Vector2(100, 30) };
        SvWbTheme.StyleButton(newAssetBtn);
        newAssetBtn.AddThemeFontSizeOverride("font_size", 11);
        newAssetBtn.Pressed += OpenNewAssetDialog;
        bar.AddChild(newAssetBtn);

        var openDirBtn = new Button { Text = "📂 资产目录", CustomMinimumSize = new Vector2(100, 30) };
        SvWbTheme.StyleButton(openDirBtn);
        openDirBtn.AddThemeFontSizeOverride("font_size", 11);
        openDirBtn.Pressed += () =>
        {
            string dir = System.IO.Path.Combine(_sess.AadRoot(_writableRoot), "prompts");
            System.IO.Directory.CreateDirectory(dir);
            OS.ShellOpen(dir);
        };
        bar.AddChild(openDirBtn);

        var saveSessBtn = new Button { Text = "💾 保存会话", CustomMinimumSize = new Vector2(100, 30) };
        SvWbTheme.StyleButton(saveSessBtn);
        saveSessBtn.AddThemeFontSizeOverride("font_size", 11);
        saveSessBtn.Pressed += OpenSaveSessionDialog;
        bar.AddChild(saveSessBtn);

        var loadSessBtn = new Button { Text = "📂 加载会话", CustomMinimumSize = new Vector2(100, 30) };
        SvWbTheme.StyleButton(loadSessBtn);
        loadSessBtn.AddThemeFontSizeOverride("font_size", 11);
        loadSessBtn.Pressed += OpenLoadSessionDialog;
        bar.AddChild(loadSessBtn);

        var clearBtn = new Button { Text = "🗑 清空上下文", CustomMinimumSize = new Vector2(110, 30) };
        SvWbTheme.StyleButton(clearBtn, customAccent: SvWbTheme.StatusDanger);
        clearBtn.AddThemeFontSizeOverride("font_size", 11);
        clearBtn.Pressed += () => { _sess.ClearMessages(); RebuildTimeline(); SetStatus("上下文已清空"); };
        bar.AddChild(clearBtn);

        var addSys = new Button { Text = "+ System", CustomMinimumSize = new Vector2(90, 30) };
        SvWbTheme.StyleButton(addSys);
        addSys.AddThemeFontSizeOverride("font_size", 11);
        addSys.Pressed += () => { _sess.AddMessage("system"); RebuildTimeline(); };
        bar.AddChild(addSys);

        var addUser = new Button { Text = "+ User", CustomMinimumSize = new Vector2(80, 30) };
        SvWbTheme.StyleButton(addUser);
        addUser.AddThemeFontSizeOverride("font_size", 11);
        addUser.Pressed += () => { _sess.AddMessage("user"); RebuildTimeline(); };
        bar.AddChild(addUser);

        var addAsst = new Button { Text = "+ Assistant", CustomMinimumSize = new Vector2(100, 30) };
        SvWbTheme.StyleButton(addAsst);
        addAsst.AddThemeFontSizeOverride("font_size", 11);
        addAsst.Pressed += () => { _sess.AddMessage("assistant"); RebuildTimeline(); };
        bar.AddChild(addAsst);

        RefreshAssetPicker();
    }

    private void RefreshAssetPicker()
    {
        if (_assetPicker == null || !IsInstanceValid(_assetPicker)) return;
        _assetPicker.Clear();
        _sess.LoadPromptAssets(_writableRoot, out _);
        if (_sess.PromptAssets.Count == 0)
        {
            _assetPicker.AddItem("（无提示词资产）");
            _assetPicker.Disabled = true;
            return;
        }
        _assetPicker.Disabled = false;
        foreach (var a in _sess.PromptAssets) _assetPicker.AddItem(a.Name);
        _assetPicker.Selected = 0;
    }

    // ---------------------------------------------------------------- 底部

    private void BuildBottomBar()
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 8);
        AddChild(row);

        _sendBtn = new Button { Text = "🚀 发送请求生成 PyAST", CustomMinimumSize = new Vector2(200, 34) };
        SvWbTheme.StyleButton(_sendBtn, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        _sendBtn.AddThemeFontSizeOverride("font_size", 12);
        _sendBtn.Pressed += OnSendPressed;
        row.AddChild(_sendBtn);

        var applyFull = new Button { Text = "⚡ 编译整卡（含 card 头）", CustomMinimumSize = new Vector2(190, 34) };
        SvWbTheme.StyleButton(applyFull);
        applyFull.AddThemeFontSizeOverride("font_size", 11);
        applyFull.Pressed += () =>
        {
            string code = _preview?.Text ?? "";
            if (string.IsNullOrWhiteSpace(code)) { SetStatus("预览为空"); return; }
            bool ok = _ctrl.CompileFromScript(code);
            SetStatus(ok ? "✔ 整卡编译成功" : "✘ 编译失败：" + _ctrl.LastStatusMessage);
        };
        row.AddChild(applyFull);

        var applyBody = new Button { Text = "⚡ 仅应用效果块", CustomMinimumSize = new Vector2(160, 34) };
        SvWbTheme.StyleButton(applyBody);
        applyBody.AddThemeFontSizeOverride("font_size", 11);
        applyBody.Pressed += () =>
        {
            string code = _preview?.Text ?? "";
            if (string.IsNullOrWhiteSpace(code)) { SetStatus("预览为空"); return; }
            bool ok = _ctrl.CompileFromCanonicalAst(code);
            SetStatus(ok ? "✔ 效果块已应用" : "✘ 编译失败：" + _ctrl.LastStatusMessage);
        };
        row.AddChild(applyBody);

        _spinner = new TextureRect
        {
            CustomMinimumSize = new Vector2(18, 18),
            StretchMode = TextureRect.StretchModeEnum.KeepAspectCentered,
            Visible = false,
            Texture = MakeSpinnerTexture(),
        };
        row.AddChild(_spinner);

        _status = new Label { Text = "就绪", SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _status.AddThemeFontSizeOverride("font_size", 11);
        _status.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        row.AddChild(_status);

        _preview = new TextEdit
        {
            CustomMinimumSize = new Vector2(0, 120),
            PlaceholderText = "提取出的 PyAST 会显示在这里，可直接编辑后回填",
            WrapMode = TextEdit.LineWrappingMode.None,
        };
        _preview.AddThemeFontSizeOverride("font_size", 12);
        AddChild(_preview);
    }

    // ---------------------------------------------------------------- 时间线

    private void RebuildTimeline()
    {
        if (_timeline == null || !IsInstanceValid(_timeline)) return;
        foreach (var c in _timeline.GetChildren()) { _timeline.RemoveChild(c); c.QueueFree(); }

        if (_sess.ContextMessages.Count == 0)
        {
            var hint = new Label
            {
                Text = "上下文为空。点上方 [+ System] 加规则，再点 [+ User] 写需求；"
                       + "或点 [⚙ API 设置] 配好模型后直接用内置提示词。",
                AutowrapMode = TextServer.AutowrapMode.WordSmart,
            };
            hint.AddThemeFontSizeOverride("font_size", 12);
            hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _timeline.AddChild(hint);
            return;
        }

        for (int i = 0; i < _sess.ContextMessages.Count; i++)
            _timeline.AddChild(BuildMessageRow(_sess.ContextMessages[i], i));
    }

    private Control BuildMessageRow(AadChatMessage msg, int index)
    {
        var box = new PanelContainer();
        box.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.BorderSubtle, 6, 1, 6));

        var v = new VBoxContainer();
        v.AddThemeConstantOverride("separation", 4);
        box.AddChild(v);

        var head = new HBoxContainer();
        head.AddThemeConstantOverride("separation", 6);
        v.AddChild(head);

        var chk = new CheckBox { ButtonPressed = msg.Enabled, TooltipText = "启用 / 停用这条上下文" };
        chk.Toggled += on => { msg.Enabled = on; };
        head.AddChild(chk);

        var role = new OptionButton { CustomMinimumSize = new Vector2(110, 26) };
        SvWbTheme.StyleButton(role);
        SvWbTheme.StyleOptionPopup(role);
        role.AddItem("system");
        role.AddItem("user");
        role.AddItem("assistant");
        role.Selected = msg.Role == "system" ? 0 : msg.Role == "assistant" ? 2 : 1;
        role.ItemSelected += idx =>
        {
            msg.Role = (int)idx == 0 ? "system" : (int)idx == 2 ? "assistant" : "user";
        };
        role.AddThemeFontSizeOverride("font_size", 11);
        head.AddChild(role);

        var idxLabel = new Label { Text = "#" + index, SizeFlagsHorizontal = SizeFlags.ExpandFill };
        idxLabel.AddThemeFontSizeOverride("font_size", 10);
        idxLabel.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        head.AddChild(idxLabel);

        var up = new Button { Text = "▲", CustomMinimumSize = new Vector2(30, 26) };
        SvWbTheme.StyleButton(up);
        up.Pressed += () => { _sess.MoveMessage(index, -1); RebuildTimeline(); };
        head.AddChild(up);

        var down = new Button { Text = "▼", CustomMinimumSize = new Vector2(30, 26) };
        SvWbTheme.StyleButton(down);
        down.Pressed += () => { _sess.MoveMessage(index, 1); RebuildTimeline(); };
        head.AddChild(down);

        var del = new Button { Text = "🗑", CustomMinimumSize = new Vector2(34, 26) };
        SvWbTheme.StyleButton(del, customAccent: SvWbTheme.StatusDanger);
        del.Pressed += () => { _sess.RemoveMessage(index); RebuildTimeline(); };
        head.AddChild(del);

        var editor = new TextEdit
        {
            Text = msg.Content ?? "",
            CustomMinimumSize = new Vector2(0, 56),
            WrapMode = TextEdit.LineWrappingMode.Boundary,
        };
        editor.AddThemeFontSizeOverride("font_size", 12);
        editor.TextChanged += () => { msg.Content = editor.Text; };
        v.AddChild(editor);

        return box;
    }

    // ---------------------------------------------------------------- 发送

    private async void OnSendPressed()
    {
        if (_busy) return;
        _busy = true;
        _sendBtn.Disabled = true;
        SetStatus("请求中…");
        if (_spinner != null && IsInstanceValid(_spinner)) _spinner.Visible = true;

        var (ok, raw, py, err) = await _sess.SendAsync(CancellationToken.None);

        _busy = false;
        if (IsInstanceValid(_sendBtn)) _sendBtn.Disabled = false;

        if (_spinner != null && IsInstanceValid(_spinner)) _spinner.Visible = false;
        if (!ok) { SetStatus("✘ " + err); return; }

        _sess.AddMessage("assistant", raw);
        RebuildTimeline();
        if (_preview != null && IsInstanceValid(_preview)) _preview.Text = py;
        SetStatus(string.IsNullOrWhiteSpace(py) ? "⚠ 未从回复里提取到代码" : "✔ 已生成，可编辑后回填");
    }

    /// 画一个 18x18 的圆环贴图，配 _Process 旋转即成 Spinner。
    private static Texture2D MakeSpinnerTexture()
    {
        const int n = 18;
        var img = Image.CreateEmpty(n, n, false, Image.Format.Rgba8);
        img.Fill(new Color(0, 0, 0, 0));
        float cx = (n - 1) / 2f, cy = (n - 1) / 2f, r = n / 2f - 1.5f;
        for (int y = 0; y < n; y++)
            for (int x = 0; x < n; x++)
            {
                float dx = x - cx, dy = y - cy;
                float d = Mathf.Sqrt(dx * dx + dy * dy);
                if (d > r - 1.4f && d < r + 0.4f)
                {
                    // 沿圆周做透明度渐隐，旋转时才有「转」的观感。
                    float ang = (Mathf.Atan2(dy, dx) + Mathf.Pi) / (2f * Mathf.Pi);
                    float a = 0.15f + 0.85f * ang;
                    img.SetPixel(x, y, new Color(0.22f, 0.74f, 0.97f, a));
                }
            }
        return ImageTexture.CreateFromImage(img);
    }

    public override void _Process(double delta)
    {
        if (_spinner == null || !IsInstanceValid(_spinner) || !_spinner.Visible) return;
        _spinT += delta * 6.0;
        _spinner.PivotOffset = _spinner.Size / 2f;
        _spinner.Rotation = (float)_spinT;
    }

    private void SetStatus(string s)
    {
        if (_status != null && IsInstanceValid(_status)) _status.Text = s;
    }

    // ---------------------------------------------------------------- 配置弹窗

    /// 新建 / 覆盖提示词资产（写入 aad/prompts/&lt;名称&gt;.md）。
    private void OpenNewAssetDialog()
    {
        var dlg = new AcceptDialog { Title = "新建 / 覆盖提示词资产", Size = new Vector2I(600, 460) };
        dlg.MaxSize = new Vector2I(640, 640);

        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 8);

        int sel = _assetPicker != null ? _assetPicker.Selected : -1;
        var curAsset = (sel >= 0 && sel < _sess.PromptAssets.Count) ? _sess.PromptAssets[sel] : null;

        var nameEdit = new LineEdit
        {
            Text = curAsset?.Name ?? "",
            PlaceholderText = "资产名称（如 01_我的PyAST语法文档）",
        };
        box.AddChild(new Label { Text = "文件名（保存在 aad/prompts/<名称>.md）：" });
        box.AddChild(nameEdit);

        var contentEdit = new TextEdit
        {
            Text = curAsset?.Content ?? "",
            CustomMinimumSize = new Vector2(560, 300),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            WrapMode = TextEdit.LineWrappingMode.Boundary,
            PlaceholderText = "在此粘贴 PyAST 语法文档、规则说明或 Few-Shot 范例…",
        };
        contentEdit.AddThemeFontSizeOverride("font_size", 12);
        box.AddChild(new Label { Text = "提示词内容：" });
        box.AddChild(contentEdit);

        dlg.AddChild(box);
        dlg.Confirmed += () =>
        {
            string rawName = (nameEdit.Text ?? "").Trim();
            if (string.IsNullOrEmpty(rawName)) { SetStatus("✘ 资产名称不能为空"); return; }
            string safe = string.Join("_", rawName.Split(System.IO.Path.GetInvalidFileNameChars()));
            string dir = System.IO.Path.Combine(_sess.AadRoot(_writableRoot), "prompts");
            try
            {
                System.IO.Directory.CreateDirectory(dir);
                System.IO.File.WriteAllText(System.IO.Path.Combine(dir, safe + ".md"),
                    contentEdit.Text ?? "", new System.Text.UTF8Encoding(false));
                RefreshAssetPicker();
                SetStatus("✔ 已保存提示词资产：" + safe);
            }
            catch (Exception ex) { SetStatus("✘ 保存失败：" + ex.Message); }
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    /// 把当前上下文时间线存成命名会话。
    private void OpenSaveSessionDialog()
    {
        var dlg = new AcceptDialog { Title = "保存当前上下文会话", Size = new Vector2I(420, 170) };
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 8);
        box.AddChild(new Label { Text = "会话名称（保存在 aad/sessions/<名称>.json）：" });
        var edit = new LineEdit { Text = "default", PlaceholderText = "输入会话名称…" };
        box.AddChild(edit);
        dlg.AddChild(box);
        dlg.Confirmed += () =>
        {
            _sess.SaveSession(_writableRoot, edit.Text?.Trim(), out string msg);
            SetStatus(msg);
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    /// 从 aad/sessions/*.json 里挑一个会话载入时间线。
    private void OpenLoadSessionDialog()
    {
        string dir = System.IO.Path.Combine(_sess.AadRoot(_writableRoot), "sessions");
        System.IO.Directory.CreateDirectory(dir);
        var files = System.IO.Directory.GetFiles(dir, "*.json")
                    .Select(System.IO.Path.GetFileNameWithoutExtension)
                    .OrderBy(x => x, StringComparer.Ordinal).ToList();

        if (files.Count == 0) { SetStatus("暂无已保存的会话"); return; }

        var dlg = new AcceptDialog { Title = "加载上下文会话", Size = new Vector2I(420, 190) };
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 8);
        box.AddChild(new Label { Text = "选择要载入的会话（会覆盖当前时间线）：" });
        var picker = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        SvWbTheme.StyleButton(picker);
        SvWbTheme.StyleOptionPopup(picker);
        foreach (var f in files) picker.AddItem(f);
        picker.Selected = 0;
        box.AddChild(picker);
        dlg.AddChild(box);
        dlg.Confirmed += () =>
        {
            string chosen = files[Math.Clamp(picker.Selected, 0, files.Count - 1)];
            if (_sess.LoadSession(_writableRoot, chosen, out string msg)) RebuildTimeline();
            SetStatus(msg);
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    private void OpenConfigDialog()
    {
        var dlg = new AcceptDialog { Title = "AAD · API 设置", Size = new Vector2I(560, 340) };
        dlg.MaxSize = new Vector2I(640, 640);
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 8);

        LineEdit Field(string label, string initial, string placeholder = "")
        {
            var row = new HBoxContainer();
            var lb = new Label { Text = label, CustomMinimumSize = new Vector2(90, 0) };
            lb.AddThemeFontSizeOverride("font_size", 12);
            row.AddChild(lb);
            var ed = new LineEdit
            {
                Text = initial ?? "",
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
                PlaceholderText = placeholder,
            };
            row.AddChild(ed);
            box.AddChild(row);
            return ed;
        }

        var urlEdit = Field("BaseUrl", _sess.Config.BaseUrl, "https://api.openai.com/v1");
        var keyEdit = Field("ApiKey", _sess.Config.ApiKey, "sk-…（本地模型可留空）");
        keyEdit.Secret = true;

        // Model 行：手动输入 + 在线拉取（GET /models，OpenAI 兼容）+ 下拉快选。
        var modelRow = new HBoxContainer();
        modelRow.AddThemeConstantOverride("separation", 6);
        var modelLb = new Label { Text = "Model", CustomMinimumSize = new Vector2(90, 0) };
        modelLb.AddThemeFontSizeOverride("font_size", 12);
        modelRow.AddChild(modelLb);
        var modelEdit = new LineEdit
        {
            Text = _sess.Config.Model,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            PlaceholderText = "gpt-4o-mini / deepseek-chat …",
        };
        modelRow.AddChild(modelEdit);
        var fetchBtn = new Button { Text = "⤓ 拉取", CustomMinimumSize = new Vector2(72, 30) };
        SvWbTheme.StyleButton(fetchBtn, customAccent: SvWbTheme.AccentCyan);
        fetchBtn.AddThemeFontSizeOverride("font_size", 11);
        modelRow.AddChild(fetchBtn);
        var modelPick = new OptionButton { CustomMinimumSize = new Vector2(150, 30) };
        SvWbTheme.StyleButton(modelPick);
        SvWbTheme.StyleOptionPopup(modelPick);
        modelPick.AddItem("(模型列表)", -1);
        modelPick.Disabled = true;
        modelRow.AddChild(modelPick);
        modelPick.ItemSelected += idx =>
        {
            int k = (int)idx;
            if (k >= 0 && k < modelPick.ItemCount && modelPick.GetItemText(k) != "(模型列表)")
                modelEdit.Text = modelPick.GetItemText(k);
        };
        box.AddChild(modelRow);

        // 拉取模型：OpenAI 兼容 GET /v1/models。
        fetchBtn.Pressed += async () =>
        {
            // 先把当前输入的 URL/Key 应用到 Config，拉取才用得上。
            _sess.Config.BaseUrl = urlEdit.Text?.Trim() ?? "";
            _sess.Config.ApiKey = keyEdit.Text?.Trim() ?? "";
            fetchBtn.Disabled = true;
            fetchBtn.Text = "…";
            var (ok, models, err) = await _sess.FetchModelsAsync();
            if (!IsInstanceValid(dlg)) return;
            fetchBtn.Disabled = false;
            fetchBtn.Text = "⤓ 拉取";
            if (!ok) { SetStatus("✘ 拉取失败：" + err); return; }
            modelPick.Clear();
            modelPick.Disabled = models.Count == 0;
            if (models.Count == 0) modelPick.AddItem("(空)", -1);
            foreach (var m in models) modelPick.AddItem(m);
            modelPick.Selected = 0;
            SetStatus("✔ 拉取到 " + models.Count + " 个模型");
        };
        dlg.RegisterTextEnter(urlEdit);
        dlg.RegisterTextEnter(modelEdit);

        var tempRow = new HBoxContainer();
        var tempLb = new Label { Text = "Temperature", CustomMinimumSize = new Vector2(90, 0) };
        tempLb.AddThemeFontSizeOverride("font_size", 12);
        tempRow.AddChild(tempLb);
        var tempSpin = new SpinBox { MinValue = 0, MaxValue = 2, Step = 0.1, Value = _sess.Config.Temperature };
        tempSpin.CustomMinimumSize = new Vector2(100, 30);
        tempRow.AddChild(tempSpin);
        box.AddChild(tempRow);

        var useDefault = new Button { Text = "插入内置语法提示词为 System", CustomMinimumSize = new Vector2(0, 30) };
        SvWbTheme.StyleButton(useDefault, customAccent: SvWbTheme.AccentCyan);
        useDefault.AddThemeFontSizeOverride("font_size", 11);
        useDefault.Pressed += () =>
        {
            _sess.InsertAt(0, "system", AadSessionController.DefaultSystemPrompt());
            RebuildTimeline();
            dlg.QueueFree();
            SetStatus("已插入内置语法提示词");
        };
        box.AddChild(useDefault);

        var hint = new Label
        {
            Text = "兼容 OpenAI 格式：DeepSeek / 各类转发 / 本地 Ollama 都可用。"
                   + "配置写入 aad/llm_config.json。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 10);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        box.AddChild(hint);

        dlg.AddChild(box);
        dlg.Confirmed += () =>
        {
            _sess.Config.BaseUrl = urlEdit.Text?.Trim() ?? "";
            _sess.Config.ApiKey = keyEdit.Text?.Trim() ?? "";
            _sess.Config.Model = modelEdit.Text?.Trim() ?? "";
            _sess.Config.Temperature = (float)tempSpin.Value;
            _sess.SaveConfig(_writableRoot, out string msg);
            SetStatus(msg);
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }
}
```

### `src/Ui/Diy/AstCodeEdit.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using Godot;

namespace ShadowverseFan.Ui.Diy;

/// DIY 工坊的 PyAST / 英文 CNL 代码编辑器。
public partial class AstCodeEdit : CodeEdit
{
    /// 候选卡来源：(卡号, 中文名, 英文名, 是否衍生)。
    public Func<IEnumerable<(int Id, string Zh, string En, bool IsToken)>> CardSource { get; set; }

    private PopupPanel _cardPopup;
    private ItemList _cardList;
    private readonly List<(int Id, string Zh, string En, bool IsToken)> _matched = new();
    private int _hashStartCol = -1;

    /// 替换 #搜索词 期间抑制 TextChanged 回调。
    private bool _suppressPopup;

    /// 一次性接好全部 IDE 特性。构造后必须显式调用。
    public void SetupIdeFeatures()
    {
        GuttersDrawLineNumbers = true;
        IndentAutomatic = true;
        AutoBraceCompletionEnabled = true;

        // 语法高亮
        // 无法做「浅主色 -> 主色」的词内渐变（187 号文档 专题三）。
        SyntaxHighlighter = new GradientAstHighlighter();

        // 原生关键字与符号补全（180 号文档 D5）。
        // Godot CodeEdit 自带补全框，开启后敲 $ 或 : 会自动弹出候选。
        CodeCompletionEnabled = true;

        // # 搜卡浮动候选栏
        _cardPopup = new PopupPanel { Unfocusable = true, Size = new Vector2I(340, 190) };
        _cardList = new ItemList { CustomMinimumSize = new Vector2(320, 170) };
        _cardList.ItemActivated += idx => ApplySelectedCard((int)idx);
        _cardPopup.AddChild(_cardList);
        AddChild(_cardPopup);

        TextChanged += OnEditorTextChanged;

        // 打开界面时文本是先构造好再挂上编辑器的（Text = ...），
        // 等一帧让 CardSource / 文本都稳定后补一次。
        Callable.From(AnnotateCardNames).CallDeferred();

        // 代码直接赋值 Text（编译回填、外部灌入）**不会**触发 TextChanged，
        // 每帧只在解析出的「未标注卡号集合」与上次不同时才真正重写文本。
        Draw += () =>
        {
            if (!GodotObject.IsInstanceValid(this)) return;
            if (_autoAnnotating || _suppressPopup || !AutoAnnotateCardNames) return;
            string cur = Text;
            // 快速路径：文本没变过就直接跳过，避免每帧跑正则。
            if (ReferenceEquals(cur, _annotateLastSeen) || cur == _annotateLastSeen) return;
            _annotateLastSeen = cur;
            if (string.IsNullOrEmpty(cur) || cur.IndexOf((char)35) < 0) return;
            AnnotateCardNames();
        };
    }

    // ========================================================================
    // 卡号 -> 卡名 的实时显示增强
    // ========================================================================
    private bool _autoAnnotating;
    /// 上次扫描过的文本快照：Draw 每帧都跑，靠它做快速短路。
    private string _annotateLastSeen;

    /// 是否启用「卡号后面自动补《卡名》」。默认开启。
    public bool AutoAnnotateCardNames { get; set; } = true;

    /// 扫描全文，把没有卡名注释的 #数字 补成 #数字 《卡名》。
    private void AnnotateCardNames()
    {
        if (_autoAnnotating || !AutoAnnotateCardNames || CardSource == null) return;
        string text = Text;
        if (string.IsNullOrEmpty(text) || text.IndexOf((char)35) < 0) return;

        var map = new System.Collections.Generic.Dictionary<int, string>();
        foreach (var c in CardSource())
            if (c.Id > 0 && !string.IsNullOrWhiteSpace(c.Zh)) map[c.Id] = c.Zh;
        if (map.Count == 0) return;

        // 只匹配「#数字」且后面**没有**紧跟《…》的位置。
        var rx = new Regex(@"#(\d+)(?!\s*《)");
        var sb = new System.Text.StringBuilder(text.Length + 64);
        int last = 0;
        bool changed = false;

        foreach (Match m in rx.Matches(text))
        {
            if (!int.TryParse(m.Groups[1].Value, out int id)) continue;
            if (!map.TryGetValue(id, out var zh)) continue;

            sb.Append(text, last, m.Index - last);
            sb.Append(m.Value).Append(" 《").Append(zh).Append("》");
            last = m.Index + m.Length;
            changed = true;
        }
        if (!changed) return;
        sb.Append(text, last, text.Length - last);

        // 保持在光标附近的阅读位置：记下行列，写回后还原。
        int caretLine = GetCaretLine();
        int caretCol = GetCaretColumn();

        _autoAnnotating = true;
        _suppressPopup = true;
        try
        {
            Text = sb.ToString();
            int line = Mathf.Clamp(caretLine, 0, GetLineCount() - 1);
            SetCaretLine(line);
            SetCaretColumn(Mathf.Min(caretCol, GetLine(line).Length));
        }
        finally
        {
            _annotateLastSeen = Text;
            _suppressPopup = false;
            _autoAnnotating = false;
        }
    }

    private void OnEditorTextChanged()
    {
        if (_suppressPopup) return;

        // 先补卡名：让玩家敲完 #123 立刻看到是哪张卡。
        // 内部自带重入抑制，补完不会再次触发本回调。
        AnnotateCardNames();

        int line = GetCaretLine();
        string cur = GetLine(line);
        int col = Math.Min(GetCaretColumn(), cur.Length);
        string prefix = cur.Substring(0, col);

        // 形如光标前是 "...#妖" / "...#Fairy" / "...#900" 时进入搜卡态。
        var m = Regex.Match(prefix, @"#([^\s\n:(),]*)$");
        if (m.Success && CardSource != null)
        {
            _hashStartCol = m.Index;
            string kw = m.Groups[1].Value.Trim();
            _matched.Clear();
            foreach (var c in CardSource())
            {
                bool hit = kw.Length == 0
                    || c.Id.ToString().Contains(kw, StringComparison.Ordinal)
                    || (!string.IsNullOrEmpty(c.Zh) && c.Zh.Contains(kw, StringComparison.OrdinalIgnoreCase))
                    || (!string.IsNullOrEmpty(c.En) && c.En.Contains(kw, StringComparison.OrdinalIgnoreCase));
                if (!hit) continue;
                _matched.Add(c);
                if (_matched.Count >= 30) break;
            }

            if (_matched.Count > 0)
            {
                _cardList.Clear();
                foreach (var c in _matched)
                {
                    string zh = string.IsNullOrWhiteSpace(c.Zh) ? c.En : c.Zh;
                    _cardList.AddItem("#" + c.Id + " 《" + zh + "》" + (c.IsToken ? " [衍生]" : ""));
                }
                _cardList.Select(0);

                Vector2 caret = GetGlobalTransformWithCanvas().Origin + GetCaretDrawPos();
                _cardPopup.Position = new Vector2I((int)caret.X, (int)caret.Y + 22);
                if (!_cardPopup.Visible) _cardPopup.Popup();
                return;
            }
        }
        if (_cardPopup != null && _cardPopup.Visible) _cardPopup.Hide();

        // 原生关键字补全（180 号文档 D5）：
        // 输入字母 / $ / : 时把 PyAST 指令、槽位与计数器前缀推给 CodeEdit。
        TriggerKeywordCompletion(prefix);
    }

    /// 上一次推入补全队列的「词 + 行」指纹，用于幂等去重。
    private string _lastCompletionKey;

    /// 把 PyAST 关键字推给 CodeEdit 的原生补全框。
    private void TriggerKeywordCompletion(string prefix)
    {
        if (prefix.Length == 0) { _lastCompletionKey = null; return; }

        char last = prefix[prefix.Length - 1];
        bool trigger = char.IsLetter(last) || last == (char)36 || last == (char)58;
        if (!trigger) { _lastCompletionKey = null; return; }

        // 取光标前最后一个「词」（连续字母 / $ / : / 下划线）。
        int ws = prefix.Length;
        while (ws > 0)
        {
            char ch = prefix[ws - 1];
            if (char.IsLetterOrDigit(ch) || ch == (char)36 || ch == (char)58 || ch == (char)95) ws--;
            else break;
        }
        string stem = prefix.Substring(ws);
        if (stem.Length == 0) { _lastCompletionKey = null; return; }

        // 幂等：同一行、同一词干只入队一次。
        string key = GetCaretLine() + "|" + stem;
        if (key == _lastCompletionKey) return;
        _lastCompletionKey = key;

        int added = 0;
        foreach (var kw in IdeKeywords)
        {
            // 前缀过滤：敲 "fa" 只提示 fanfare:，不是把 40 条全推上去。
            if (kw.IndexOf(stem, StringComparison.OrdinalIgnoreCase) < 0) continue;
            AddCodeCompletionOption(CodeCompletionKind.PlainText, kw, kw);
            added++;
        }
        if (added > 0) UpdateCodeCompletionOptions(false);
    }

    /// 原生补全候选：触发头、动作动词、槽位与计数器前缀。
    private static readonly string[] IdeKeywords =
    {
        "fanfare:", "last_words:", "evolve:", "super_evolve:", "strike:", "clash:",
        "engage:", "aura:", "turn_start:", "turn_end:", "on_enter", "on_leave",
        "on_destroy", "on_summon", "on_draw", "on_discard", "on_damaged",
        "deal", "draw", "restore", "summon", "add_to_hand", "destroy", "banish",
        "discard", "buff", "set_stats", "grant_keyword", "counter", "select",
        "transform", "move", "where", "modes", "option", "if", "else",
        "$self", "$selected", "$created", "$trigger", "$opposing", "$choose1",
        "ctr:", "prop:", "sum:", "split:", "trait:",
    };

    private void ApplySelectedCard(int idx)
    {
        if (idx < 0 || idx >= _matched.Count) return;
        // 整个替换过程必须抑制 TextChanged，否则写回卡号的瞬间
        // 正则又命中、候选窗立刻重开（180 号文档 D4）。
        _suppressPopup = true;
        try
        {
            if (_cardPopup != null) _cardPopup.Hide();
            int line = GetCaretLine();
            int col = GetCaretColumn();
            // 选中整段 "#搜索词"，再原位替换成 "#卡号 "。
            // 光标必须落在**插入内容之后**，而不是整行末尾：
            // "#妖" 后面可能还有别的代码，跳到行尾会把光标甩到无关位置。
            Select(line, _hashStartCol, line, col);
            string inserted = "#" + _matched[idx].Id + " ";
            InsertTextAtCaret(inserted);
            SetCaretLine(line);
            SetCaretColumn(_hashStartCol + inserted.Length);
        }
        finally
        {
            _suppressPopup = false;
        }
    }

    public override void _GuiInput(InputEvent @event)
    {
        // 候选栏打开时劫持方向键 / 回车 / Tab / Esc
        if (_cardPopup != null && _cardPopup.Visible
            && @event is InputEventKey k && k.Pressed)
        {
            int cur = _cardList.GetSelectedItems().Length > 0
                ? _cardList.GetSelectedItems()[0] : 0;
            switch (k.Keycode)
            {
                case Key.Down:
                    _cardList.Select(Math.Min(_matched.Count - 1, cur + 1));
                    AcceptEvent();
                    return;
                case Key.Up:
                    _cardList.Select(Math.Max(0, cur - 1));
                    AcceptEvent();
                    return;
                case Key.Enter:
                case Key.KpEnter:
                case Key.Tab:
                    ApplySelectedCard(cur);
                    AcceptEvent();
                    return;
                case Key.Escape:
                    _cardPopup.Hide();
                    AcceptEvent();
                    return;
            }
        }
        base._GuiInput(@event);
    }

    private static CodeHighlighter BuildPyAstHighlighter()
    {
        var hl = new CodeHighlighter
        {
            NumberColor = new Color("4ADE80"),
            SymbolColor = new Color("94A3B8"),
            FunctionColor = new Color("38BDF8"),
            MemberVariableColor = new Color("FBBF24"),
        };

        // 触发头
        foreach (var trig in new[]
        {
            "fanfare", "last_words", "evolve", "super_evolve", "strike", "clash",
            "engage", "aura", "turn_start", "turn_end", "crest", "faith",
            "accelerate", "crystallize", "on_enter", "on_leave", "on_destroy",
            "on_summon", "on_draw", "on_discard", "on_damaged", "on_healed",
            "on_banish", "on_fuse", "on_spellboost", "on_earth_rite",
            "on_select_mode", "on_deck_out", "on_countdown_expire", "on_counter_change",
        })
            hl.AddKeywordColor(trig, new Color("FDE047"));

        // 动作动词
        foreach (var act in new[]
        {
            "deal", "draw", "restore", "summon", "add_to_hand", "destroy", "banish",
            "discard", "bounce", "buff", "set_stats", "grant_keyword", "discover",
            "reanimate", "gain_crest", "if", "elif", "else", "repeat", "for_each",
            "modes", "option", "pay", "where", "counter", "select", "transform",
            "evolve", "invoke_ability", "grant_ability", "move",
        })
            hl.AddKeywordColor(act, new Color("C084FC"));

        // 字符串
        hl.AddColorRegion("\"", "\"", new Color("86EFAC"), false);
        return hl;
    }

/// 支持「浅主色 -> 主色」词内线性渐变的全语法高亮器（187 号文档 专题三）。
public sealed partial class GradientAstHighlighter : SyntaxHighlighter
{
    // 七大语法色系（浅主色 -> 主色）
    // 浅色取「同色相、明度 ~0.97、饱和度压到主色约 62%」，避免起点泛白。
    private static readonly (Color Light, Color Main) PalTrigger = (new Color("F7C165"), new Color("F59E0B"));
    private static readonly (Color Light, Color Main) PalAction  = (new Color("D3AEF7"), new Color("C084FC"));
    private static readonly (Color Light, Color Main) PalTarget  = (new Color("62E2F7"), new Color("06B6D4"));
    private static readonly (Color Light, Color Main) PalSlot    = (new Color("F7A3AF"), new Color("FB7185"));
    private static readonly (Color Light, Color Main) PalKeyword = (new Color("6AF5C7"), new Color("10B981"));
    private static readonly (Color Light, Color Main) PalNumber  = (new Color("F7D363"), new Color("EAB308"));
    private static readonly (Color Light, Color Main) PalDefault = (new Color("F7DEA1"), new Color("E3BD63"));
    private static readonly (Color Light, Color Main) PalComment = (new Color("94A3B8"), new Color("475569"));

    /// 一次扫描匹配全部语法家族。命名组顺序即优先级：
    private static readonly Regex TokenRegex = new(
        @"(?<comment>//.*$)" +
        @"|(?<str>""[^""]*""|【[^】]+】|《[^》]+》)" +
        @"|(?<card>#\d+\b)" +
        @"|(?<slot>\$[a-zA-Z0-9_]+|\b(?:ctr|prop|sum|split|trait|clan):[a-zA-Z0-9_\u4e00-\u9fa5]+)" +
        @"|(?<trig>\b(?:fanfare|last_words|evolve|super_evolve|strike|clash|engage|aura|turn_start|turn_end|crest|faith|accelerate|crystallize|on_\w+|Fanfare|Last\s+Words|Evolve|Super-Evolve|Strike|Clash|Engage|Activate|Countdown|Necromancy|Earth\s+Rite|Combo|Rally|Overflow|Wrath|Spellboost|Skybound\s+Art|Super\s+Skybound\s+Art|Enhance|Fuse|Reanimate|Invoke)\b:?)" +
        @"|(?<act>\b(?:card|deck_mod|keywords|deal|draw|restore|summon|add_to_hand|destroy|banish|discard|bounce|buff|set_stats|grant_keyword|remove_keyword|discover|reanimate|gain_crest|if|elif|else|repeat|for_each|modes|option|pay|where|counter|select|transform|invoke_ability|grant_ability|move|give|gain|damage|life|leader|followers?|amulets?|spells?|cards?)\b)" +
        @"|(?<kw>\b(?:ward|rush|storm|bane|drain|ambush|intimidate|barrier|ignores_ward|free_evolve|free_super_evolve|immune_\w+|cannot_\w+|Ward|Rush|Storm|Bane|Drain|Ambush|Aura|Intimidate|Barrier)\b)" +
        @"|(?<tgt>\b(?:self|opponent|any|board|hand|deck|cemetery|banished|crest_area|ex_area|All|Choose|Random|First|Last|Distinct|Follower|Spell|Amulet|Crest|Faith|Leader|ThisTurn|Permanent|UntilEndOfOpponentTurn)\b)" +
        @"|(?<num>[+-]?\d+(?:/[+-]?\d+)?)",
        RegexOptions.Compiled | RegexOptions.Multiline);

    public override Godot.Collections.Dictionary _GetLineSyntaxHighlighting(int line)
    {
        var dict = new Godot.Collections.Dictionary();
        var te = GetTextEdit();
        if (te == null || line < 0 || line >= te.GetLineCount()) return dict;
        string text = te.GetLine(line);
        if (string.IsNullOrEmpty(text)) return dict;

        // 先铺整行默认渐变，保证普通单词也有质感；再按 Token 覆盖专属色系。
        PaintSpan(dict, 0, text.Length, PalDefault.Light, PalDefault.Main, text);

        foreach (Match m in TokenRegex.Matches(text))
        {
            if (!m.Success || m.Length == 0) continue;
            var pal = m.Groups["comment"].Success ? PalComment
                    : m.Groups["str"].Success     ? PalKeyword
                    : m.Groups["card"].Success    ? PalNumber
                    : m.Groups["slot"].Success    ? PalSlot
                    : m.Groups["trig"].Success    ? PalTrigger
                    : m.Groups["act"].Success     ? PalAction
                    : m.Groups["kw"].Success      ? PalKeyword
                    : m.Groups["tgt"].Success     ? PalTarget
                    : m.Groups["num"].Success     ? PalNumber
                    : PalDefault;
            PaintSpan(dict, m.Index, m.Length, pal.Light, pal.Main, text);
        }
        return dict;
    }

    /// 给 [start, start+len) 的每一列写入插值色，形成词内渐变。
    /// 整行文本，用于跳过空白字符。
    private static void PaintSpan(Godot.Collections.Dictionary dict, int start, int len,
                                  Color light, Color main, string text = null)
    {
        for (int i = 0; i < len; i++)
        {
            int col = start + i;
            // 188 号文档 缺陷四 末段：
            // 空白列一律跳过，交由默认色渲染。
            if (text != null && col < text.Length && (text[col] == (char)32 || text[col] == (char)9))
                continue;

            float t = len <= 1 ? 0f : (float)i / (len - 1);
            dict[col] = new Godot.Collections.Dictionary
            {
                ["color"] = light.Lerp(main, t),
            };
        }
    }
}
}
```

### `src/Ui/Diy/BlockTreeEditorWidget.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Diy;
using ShadowverseFan.KernelV3.Lang;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Diy;

/// Scratch 五彩几何积木树的可视化编辑器（三栏工作台）。
public partial class BlockTreeEditorWidget : VBoxContainer
{
    private static Color ShapeColor(BlockShape s) => s switch
    {
        BlockShape.Hat   => new Color("D97706"),
        BlockShape.C     => new Color("DB2777"),
        BlockShape.Stack => new Color("2563EB"),
        BlockShape.Pill  => new Color("059669"),
        BlockShape.Hex   => new Color("7C3AED"),
        _                => new Color("475569"),
    };

    private bool _editable;
    private DiyWorkshopController _ctrl;
    private ChineseCardPrinter _printer;
    private CardBlockWorkspace _ws;

    private int _scopeTab;
    private List<Block> _insertList;
    private Block _selected;

    private VBoxContainer _canvasCol;
    private VBoxContainer _inspectorCol;

    public void Build(CardBlockWorkspace ws, ChineseCardPrinter printer,
                      bool editable = false,
                      Action<Block> onAddAction = null,
                      Action<Block> onRemoveAction = null,
                      Action<Block, int> onMoveAction = null)
    {
        _ws = ws;
        _printer = printer;
        // 注入静态翻译钩子，让 BuildLabel / NumText 这些 static 文案
        // 也能把自定义计数器渲染成中文（181 号文档 5）。
        _counterPrinter = printer;
        _editable = editable;

        ClearSelf();
        AddThemeConstantOverride("separation", 6);
        if (ws == null) return;

        if (!_editable)
        {
            AddTitle();
            BuildReadOnly(ws);
            return;
        }

        EnsureInsertList();
        Refresh();
    }

    public void BindController(DiyWorkshopController ctrl) => _ctrl = ctrl;

    private void ClearSelf()
    {
        foreach (var c in GetChildren())
        {
            RemoveChild(c);
            c.QueueFree();
        }
    }

    private void AddTitle()
    {
        var head = new Label { Text = "卡牌积木树：" + (_ws?.Name ?? "") };
        head.AddThemeFontSizeOverride("font_size", 14);
        head.AddThemeColorOverride("font_color", new Color("FEF08A"));
        AddChild(head);
    }

    private void Refresh()
    {
        ClearSelf();
        SizeFlagsVertical = SizeFlags.ExpandFill;
        SizeFlagsHorizontal = SizeFlags.ExpandFill;
        AddThemeConstantOverride("separation", 6);
        AddTitle();
        AddChild(BuildScopeTabs());

        var wb = new HBoxContainer
        {
            SizeFlagsVertical = SizeFlags.ExpandFill,
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        wb.AddThemeConstantOverride("separation", 8);
        AddChild(wb);

        // ① 左栏：调色盘（独立纵向滚动）
        wb.AddChild(BuildPaletteColumn());

        // ② 中栏：积木画布（独立纵向滚动，禁横向）
        var canvasScroll = new ScrollContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsVertical = SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        SvWbTheme.StyleScroll(canvasScroll);
        wb.AddChild(canvasScroll);

        _canvasCol = new VBoxContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            ClipContents = true,
        };
        _canvasCol.AddThemeConstantOverride("separation", 4);
        canvasScroll.AddChild(_canvasCol);

        // ③ 右栏：属性检视器 —— 钉死在视口右侧，绝不随中间画布滚走。
        // 属性面板停在画布顶部（Y=0）早已滚出视野，逼玩家再拉回顶部。
        var inspectorPanel = new PanelContainer
        {
            CustomMinimumSize = new Vector2(265, 0),
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        inspectorPanel.AddThemeStyleboxOverride("panel",
            SvWbTheme.MakePanelBox(SvWbTheme.BgSurface, new Color(1, 1, 1, 0.10f), 8, 1, 6));
        wb.AddChild(inspectorPanel);

        var inspScroll = new ScrollContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsVertical = SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        SvWbTheme.StyleScroll(inspScroll);
        inspectorPanel.AddChild(inspScroll);

        _inspectorCol = new VBoxContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            // 必须纵向填满：外层 ScrollContainer 按最小尺寸定高，
            // 不给 ExpandFill 的话内容会被压扁到看不见。
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        _inspectorCol.AddThemeConstantOverride("separation", 4);
        inspScroll.AddChild(_inspectorCol);

        RedrawCanvas();
        RedrawInspector();
    }

    /// 确认插入点指向**当前这棵树**上的列表。
    /// 不能只在 null 时兜底：CompileFromBlocks 会整棵重建 BlockModel，
    private void EnsureInsertList()
    {
        var root = _ctrl?.RootListOf(_scopeTab) ?? ScopeRootFallback();
        if (root == null) return;

        // 插入点还在当前树上、且不是域根（域根只收事件帽）-> 保持不动。
        // 必须先判 ReferenceEquals(_insertList, root)：BelongsToTree 对旧树引用
        // 插入点（比如 if-else 的否则分支）重置回 Hats 根。
        if (_insertList != null && !ReferenceEquals(_insertList, root) && BelongsToTree(_insertList))
            return;

        if (_scopeTab == 5)
        {
            // 构筑域本来就是平铺列表，直接用根。
            _insertList = root;
        }
        else if (root.Count > 0 && (root[^1].Opcode ?? "").StartsWith("hat_"))
        {
            // 动作积木绝不能落进 Hats 根列表 —— 那里只收事件帽，
            // 塞进去编译会报「不是事件帽积木」。
            root[^1].Stacks ??= new List<Block>();
            _insertList = root[^1].Stacks;
        }
        else
        {
            _insertList = root;
        }
        _ctrl?.SetActiveInsertList(_insertList);
    }


    /// 这个列表还是当前树的一部分吗（防止重编译后的野指针）。
    private bool BelongsToTree(List<Block> list)
    {
        if (list == null || _ws == null) return false;
        return ContainsList(_ws, list);
    }

    private static bool ContainsList(CardBlockWorkspace ws, List<Block> target)
    {
        if (ws == null || target == null) return false;
        bool hit = false;
        void Walk(List<Block> lst)
        {
            if (hit || lst == null) return;
            if (ReferenceEquals(lst, target)) { hit = true; return; }
            foreach (var b in lst) WalkBlock(b);
        }
        void WalkBlock(Block b)
        {
            if (hit || b == null) return;
            Walk(b.Stacks);
            Walk(b.ElseStacks);
            if (b.Branches != null) foreach (var br in b.Branches) Walk(br);
        }
        Walk(ws.Hats); Walk(ws.CrestHats); Walk(ws.FaithHats);
        Walk(ws.AccelerateHats); Walk(ws.CrystallizeHats); Walk(ws.DeckModBlocks);
        return hit;
    }

    private List<Block> ScopeRootFallback() => _scopeTab switch
    {
        1 => _ws?.CrestHats,
        2 => _ws?.FaithHats,
        3 => _ws?.AccelerateHats,
        4 => _ws?.CrystallizeHats,
        5 => _ws?.DeckModBlocks,
        _ => _ws?.Hats,
    };

    private Control BuildScopeTabs()
    {
        // HFlowContainer：6 个能力域页签在窄屏下自动折行，绝不横向撑爆右半屏。
        var row = new HFlowContainer();
        row.AddThemeConstantOverride("h_separation", 6);
        row.AddThemeConstantOverride("v_separation", 4);
        var labels = new[]
        {
            "本体能力 (" + (_ws?.Hats?.Count ?? 0) + ")",
            "关联纹章 (" + (_ws?.CrestHats?.Count ?? 0) + ")",
            "关联信仰 (" + (_ws?.FaithHats?.Count ?? 0) + ")",
            "激奏" + ((_ws?.AccelerateCost ?? -1) >= 0 ? " (" + _ws.AccelerateCost + "费)" : ""),
            "结晶" + ((_ws?.CrystallizeCost ?? -1) >= 0 ? " (" + _ws.CrystallizeCost + "费)" : ""),
            "构筑与词条",
        };
        for (int i = 0; i < labels.Length; i++)
        {
            int tab = i;
            var b = new Button { Text = labels[i], CustomMinimumSize = new Vector2(0, 32) };
            SvWbTheme.StyleButton(b, isPrimary: _scopeTab == tab);
            b.Pressed += () =>
            {
                _scopeTab = tab;
                _insertList = null;
                _selected = null;
                EnsureInsertList();
                Refresh();
            };
            row.AddChild(b);
        }
        return row;
    }

    private static readonly (string Title, (string Op, string Label)[] Items)[] Palette =
    {
        ("事件帽", new[]
        {
            ("hat_self_event", "自身时机帽"),
            ("hat_watch_event", "旁观监听帽"),
            ("hat_passive", "常驻光环帽"),
        }),
        ("控制流", new[]
        {
            ("c_if_else", "如果…否则…"),
            ("c_repeat", "重复 N 次"),
            ("c_repeat_until", "重复直到…"),
            ("c_for_each", "遍历每个目标"),
            ("c_mode", "模式抉择 / 随机"),
        }),
        ("伤害 / 回复", new[]
        {
            ("act_damage", "造成伤害"),
            ("act_split_damage", "分配伤害"),
            ("act_restore", "回复生命"),
            ("act_full_restore", "完全回复"),
            ("act_damage_aura", "减伤 / 上限光环"),
        }),
        ("抽牌 / 召唤", new[]
        {
            ("act_draw", "抽取卡牌"),
            ("act_summon", "召唤到战场"),
            ("act_add_hand", "生成加入手牌"),
            ("act_copy", "复制目标卡牌"),
            ("act_discover", "从卡池发现"),
            ("act_reanimate", "亡者召还"),
            ("act_gain_crest", "获得纹章"),
            ("act_reveal", "公开手牌"),
            ("act_replace_deck", "替换整副牌组"),
            ("act_mark_victory", "设为胜利卡"),
        }),
        ("解场 / 移区", new[]
        {
            ("act_select", "显式选择目标"),
            ("act_destroy", "破坏目标"),
            ("act_banish", "消失目标"),
            ("act_discard", "舍弃手牌"),
            ("act_bounce", "返回手牌"),
            ("act_return_deck", "洗回牌组"),
            ("act_transform", "使目标变身"),
            ("act_move_to_board", "移动到战场"),
        }),
        ("身材 / 费用 / 词条", new[]
        {
            ("act_buff", "攻防增减"),
            ("act_set_stats", "设定攻防"),
            ("act_swap_stats", "交换攻防"),
            ("act_mod_cost", "修改费用"),
            ("act_grant_kw", "给予关键词"),
            ("act_remove_kw", "移除关键词"),
            ("act_silence", "沉默目标"),
        }),
        ("进化 / 计数 / 赋能力", new[]
        {
            ("act_evolve", "使目标进化"),
            ("act_super_evolve", "使目标超进化"),
            ("act_mod_counter", "修改计数器"),
            ("act_grant_entity_ability", "赋予子能力"),
            ("act_grant_ability", "赋予常驻能力"),
            ("act_invoke", "复刻时机能力"),
            ("act_deck_mod", "构筑规则修正"),
        }),
    };


    /// 激奏 / 结晶费用设置。原来页签只显示「激奏」两个字，

    /// 【关联纹章】页签的引导栏：说明纹章机制并提供一键初始化。
    private void BuildCrestHelperBanner()
    {
        var box = new PanelContainer();
        box.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgSurface, SvWbTheme.AccentCyan, 8, 1, 2));
        var col = new VBoxContainer();
        col.AddThemeConstantOverride("separation", 6);
        box.AddChild(col);

        var hint = new Label
        {
            Text = "💡【关联纹章说明】：此处定义的事件帽属于本卡关联的【纹章】能力。" +
                   "别忘了在「本体能力」里加一块「获得纹章」积木来授予它！",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", new Color("7DD3FC"));
        col.AddChild(hint);

        var quickBtn = new Button
        {
            Text = "⚡ 一键初始化：本体加「入场曲：获得此纹章」+ 此处创建纹章能力帽",
            CustomMinimumSize = new Vector2(0, 28),
        };
        SvWbTheme.StyleButton(quickBtn, isPrimary: true, customAccent: SvWbTheme.AccentCyan);
        quickBtn.AddThemeFontSizeOverride("font_size", 11);
        quickBtn.Pressed += () =>
        {
            if (_ws == null || _ctrl == null) return;
            string crestName = !string.IsNullOrWhiteSpace(_ws.Name) ? _ws.Name : "DIY Crest";

            // 1. 本体：没有事件帽就补一顶，然后追加「获得纹章」积木。
            _ws.Hats ??= new List<Block>();
            if (_ws.Hats.Count == 0)
                _ws.Hats.Add(DiyBlockTree.CreateDefaultBlock("hat_self_event"));
            _ws.Hats[0].Stacks ??= new List<Block>();
            _ws.Hats[0].Stacks.Add(new Block { Opcode = "act_gain_crest", Text = crestName, EnumA = "Self" });

            // 2. 纹章域：空的话补一顶常驻帽与一顶回合末帽。
            _ws.CrestHats ??= new List<Block>();
            if (_ws.CrestHats.Count == 0)
            {
                _ws.CrestHats.Add(new Block
                {
                    Opcode = "hat_passive", Text = "PassiveAura",
                    Costs = new List<(string, int)> { ("countdown", 3) },
                });
                var turnEndHat = new Block { Opcode = "hat_self_event", Text = "TurnEnd", DuringTurn = "Self" };
                turnEndHat.Stacks ??= new List<Block>();
                turnEndHat.Stacks.Add(DiyBlockTree.CreateDefaultBlock("act_draw"));
                _ws.CrestHats.Add(turnEndHat);
            }

            _insertList = _ws.CrestHats[^1].Stacks;
            _ctrl.SetActiveInsertList(_insertList);
            Apply();
            Refresh();
        };
        col.AddChild(quickBtn);

        _canvasCol.AddChild(box);
    }

    /// 【关联信仰】页签的引导栏：说明信仰机制并给涨点模板。
    private void BuildFaithHelperBanner()
    {
        var box = new PanelContainer();
        box.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgSurface, SvWbTheme.AccentGold, 8, 1, 2));
        var col = new VBoxContainer();
        col.AddThemeConstantOverride("separation", 6);
        box.AddChild(col);

        var hint = new Label
        {
            Text = "💡【关联信仰说明】：只要此页签非空，开局时就会自动在我方纹章区生成本卡的【信仰】" +
                   "（初始值 0）。此页签配置的是「信仰怎么涨点」。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", new Color("FEF08A"));
        col.AddChild(hint);

        var quickBtn = new Button
        {
            Text = "⚡ 一键生成信仰模板（初始值 0 + 每当友方随从进化时信仰 +1）",
            CustomMinimumSize = new Vector2(0, 28),
        };
        SvWbTheme.StyleButton(quickBtn, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        quickBtn.AddThemeFontSizeOverride("font_size", 11);
        quickBtn.Pressed += () =>
        {
            if (_ws == null || _ctrl == null) return;
            _ws.FaithHats ??= new List<Block>();
            _ws.FaithHats.Clear();

            // 1. 初始信仰值 = 0
            var initHat = new Block { Opcode = "hat_passive", Text = "PassiveAura" };
            initHat.Stacks ??= new List<Block>();
            initHat.Stacks.Add(new Block
            {
                Opcode = "act_mod_counter", Text = "faith", EnumA = "Set",
                Number = new Block { Opcode = "num_const", IntA = 0 },
            });
            _ws.FaithHats.Add(initHat);

            // 2. 每当友方随从进化时，信仰 +1
            var watchHat = DiyBlockTree.CreateDefaultBlock("hat_watch_event");
            watchHat.Text = "OnEvolve";
            watchHat.Stacks ??= new List<Block>();
            watchHat.Stacks.Add(new Block
            {
                Opcode = "act_mod_counter", Text = "faith", EnumA = "Add",
                Number = new Block { Opcode = "num_const", IntA = 1 },
            });
            _ws.FaithHats.Add(watchHat);

            _insertList = watchHat.Stacks;
            _ctrl.SetActiveInsertList(_insertList);
            Apply();
            Refresh();
        };
        col.AddChild(quickBtn);

        _canvasCol.AddChild(box);
    }
    private void BuildAcceleratePanel()
    {
        var col = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        col.AddThemeConstantOverride("separation", 6);

        var title = new Label { Text = "激奏 / 结晶费用" };
        title.AddThemeFontSizeOverride("font_size", 13);
        title.AddThemeColorOverride("font_color", new Color("FDE68A"));
        col.AddChild(title);

        var hint = new Label
        {
            Text = "设为 -1 表示不启用。启用后可在页签里往对应能力域添加积木。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        col.AddChild(hint);

        col.AddChild(BuildCostSpin("激奏费用",
            _ws?.AccelerateCost ?? -1,
            v =>
            {
                if (_ws == null || _ctrl == null) return;
                _ws.AccelerateCost = v;
                _ctrl.CompileFromBlocks(_ws);
                _ws = _ctrl.BlockModel ?? _ws;
                Refresh();
            }));

        col.AddChild(BuildCostSpin("结晶费用",
            _ws?.CrystallizeCost ?? -1,
            v =>
            {
                if (_ws == null || _ctrl == null) return;
                _ws.CrystallizeCost = v;
                _ctrl.CompileFromBlocks(_ws);
                _ws = _ctrl.BlockModel ?? _ws;
                Refresh();
            }));

        _canvasCol.AddChild(col);
    }

    private static Control BuildCostSpin(string label, int cur, Action<int> setter)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 8);

        var lbl = new Label { Text = label, CustomMinimumSize = new Vector2(88, 0), VerticalAlignment = VerticalAlignment.Center };
        lbl.AddThemeFontSizeOverride("font_size", 12);
        row.AddChild(lbl);

        var spin = new SpinBox
        {
            MinValue = -1, MaxValue = 20, Step = 1, Value = cur,
            CustomMinimumSize = new Vector2(120, 0),
        };
        spin.ValueChanged += v => setter((int)v);
        row.AddChild(spin);
        return row;
    }

    /// 构筑与词条：关键词勾选 + 费用/攻防基础值。
    private void BuildKeywordsPanel()
    {
        var col = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        col.AddThemeConstantOverride("separation", 6);

        var title = new Label { Text = "常驻关键词（构筑期生效）" };
        title.AddThemeFontSizeOverride("font_size", 13);
        title.AddThemeColorOverride("font_color", new Color("FDE68A"));
        col.AddChild(title);

        // 167 §3.5：融合配置。HasFuse 是编译器认的字段，
        // 但积木端从来不给入口 —— 一张融合卡在积木端等于做不出来。
        {
            var fuseBox = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
            fuseBox.AddThemeConstantOverride("separation", 4);
            var fuseTitle = new Label { Text = "融合（Fuse）" };
            fuseTitle.AddThemeFontSizeOverride("font_size", 13);
            fuseTitle.AddThemeColorOverride("font_color", new Color("FDE68A"));
            fuseBox.AddChild(fuseTitle);

            BuildBoolCheck(fuseBox, "启用【融合】", _ws?.HasFuse == true, v =>
            {
                if (_ws == null || _ctrl == null) return;
                _ws.HasFuse = v;
                _ctrl.CompileFromBlocks(_ws);
                _ws = _ctrl.BlockModel ?? _ws;
                Refresh();
            });
            if (_ws?.HasFuse == true)
                BuildTargetSlotEditor(fuseBox, "融合材料条件", _ws.FuseFilter, v =>
                {
                    if (_ws == null || _ctrl == null) return;
                    _ws.FuseFilter = v;
                    _ctrl.CompileFromBlocks(_ws);
                    _ws = _ctrl.BlockModel ?? _ws;
                });
            col.AddChild(fuseBox);
        }

        foreach (var (key, zh) in DiyZh.Keywords)
        {
            bool isParam = IsParameterizedKw(key);
            string matched = _ws?.Keywords?.FirstOrDefault(x => x == key || x.StartsWith(key + "("));
            int initN = 2;
            if (matched != null && matched.Contains('('))
            {
                string inner = matched.Substring(matched.IndexOf('(') + 1).TrimEnd(')');
                if (int.TryParse(inner, out int parsedN)) initN = parsedN;
            }

            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 6);

            var cb = new CheckBox { Text = zh, ButtonPressed = matched != null };
            row.AddChild(cb);

            // 带参关键词要露出次数输入框：写死 (2) 的话玩家改不了「攻击 3 次」。
            SpinBox spin = null;
            if (isParam)
            {
                spin = new SpinBox
                {
                    MinValue = 1, MaxValue = 99, Value = initN,
                    Visible = matched != null,
                    CustomMinimumSize = new Vector2(64, 0),
                };
                row.AddChild(spin);
            }

            string captured = key;
            void UpdateKw()
            {
                if (_ws == null || _ctrl == null) return;
                _ws.Keywords ??= new List<string>();
                _ws.Keywords.RemoveAll(x => x == captured || x.StartsWith(captured + "("));
                if (cb.ButtonPressed)
                {
                    int n = spin != null ? (int)spin.Value : 2;
                    _ws.Keywords.Add(isParam ? captured + "(" + n + ")" : captured);
                }
                if (spin != null) spin.Visible = cb.ButtonPressed;

                _ctrl.CompileFromBlocks(_ws);
                _ws = _ctrl.BlockModel ?? _ws;
            }

            cb.Toggled += _ => UpdateKw();
            if (spin != null) spin.ValueChanged += _ => { if (cb.ButtonPressed) UpdateKw(); };

            col.AddChild(row);
        }

        _canvasCol.AddChild(col);
    }
    private Control BuildPaletteColumn()
    {
        // 167 §1.1：调色盘收窄到 165px，把空间让给中间画布。
        // 嵌套两层 if/else 后文字全变成「▸ 对【敌方...」。
        var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(165, 0), SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        SvWbTheme.StyleScroll(scroll);
        var col = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        col.AddThemeConstantOverride("separation", 3);
        scroll.AddChild(col);

        // 构筑规则域只收 act_deck_mod：编译端对 DeckModBlocks 里其他 opcode
        // 直接 continue 静默忽略，摆一片能力积木进去等于白点。
        if (_scopeTab == 5)
        {
            var only = new Label { Text = "构筑规则（仅此类积木生效）" };
            only.AddThemeFontSizeOverride("font_size", 12);
            only.AddThemeColorOverride("font_color", new Color("FDE68A"));
            col.AddChild(only);

            var bd = new Button
            {
                Text = "+ 构筑规则修正",
                CustomMinimumSize = new Vector2(0, 26),
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
            };
            SvWbTheme.StyleButton(bd, customAccent: ShapeColor(BlockShape.Pill));
            bd.Pressed += () => InsertBlock("act_deck_mod");
            col.AddChild(bd);
            return scroll;
        }

        foreach (var (title, items) in Palette)
        {
            var h = new Label { Text = title };
            h.AddThemeFontSizeOverride("font_size", 12);
            h.AddThemeColorOverride("font_color", new Color("FDE68A"));
            col.AddChild(h);
            foreach (var (op, label) in items)
            {
                var b = new Button
                {
                    Text = "+ " + label,
                    CustomMinimumSize = new Vector2(0, 26),
                    SizeFlagsHorizontal = SizeFlags.ExpandFill,
                };
                string captured = op;
                SvWbTheme.StyleButton(b, customAccent: ShapeColor(DiyBlockModel.ShapeOf(captured)));
                b.Pressed += () => InsertBlock(captured);
                col.AddChild(b);
            }
        }
        return scroll;
    }

    private void InsertBlock(string opcode)
    {
        if (_ctrl == null) return;
        EnsureInsertList();
        // 把当前选中传下去：动作积木会插在它同级正下方，连续点击就能一路往下搭。
        if (!_ctrl.InsertBlock(opcode, _scopeTab, _selected)) return;
        _ws = _ctrl.BlockModel;

        // 167 §2.1：选中推进到新插入的那颗积木。
        // LastInsertedBlock 是 InsertBlock 内部插完才赋的引用，直接用它。
        if (_ctrl.LastInsertedBlock != null) _selected = _ctrl.LastInsertedBlock;

        Refresh();
    }

    private void RedrawCanvas()
    {
        if (_canvasCol == null) return;
        foreach (var c in _canvasCol.GetChildren())
        {
            _canvasCol.RemoveChild(c);
            c.QueueFree();
        }

        var root = _ctrl?.RootListOf(_scopeTab) ?? ScopeRootFallback() ?? new List<Block>();

        var bar = new HBoxContainer();
        var focusLbl = new Label
        {
            Text = _insertList == null ? "插入点：未指定" : "插入点：动作序列（" + _insertList.Count + " 项）",
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        focusLbl.AddThemeFontSizeOverride("font_size", 11);
        focusLbl.AddThemeColorOverride("font_color", new Color("7DD3FC"));
        bar.AddChild(focusLbl);

        var toRoot = new Button { Text = "设为域根", CustomMinimumSize = new Vector2(0, 26) };
        SvWbTheme.StyleButton(toRoot);
        toRoot.Pressed += () =>
        {
            _insertList = root;
            _ctrl?.SetActiveInsertList(root);
            RedrawCanvas();
        };
        bar.AddChild(toRoot);
        _canvasCol.AddChild(bar);

        // 这两个面板必须在「域为空」的提前返回**之前**渲染：
        // 激奏/结晶费用框正是用来把空域开启的 —— 藏在空域提示后面就等于永远看不见。
        if (_scopeTab == 5) BuildKeywordsPanel();
        if (_scopeTab == 1) BuildCrestHelperBanner();
        if (_scopeTab == 2) BuildFaithHelperBanner();
        if (_scopeTab == 3 || _scopeTab == 4) BuildAcceleratePanel();

        if (root.Count == 0)
        {
            var hint = new Label { Text = "（此能力域为空：从左侧调色盘点「事件帽」开始）", AutowrapMode = TextServer.AutowrapMode.WordSmart };
            hint.AddThemeFontSizeOverride("font_size", 11);
            hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _canvasCol.AddChild(hint);
            return;
        }

        foreach (var b in root.ToList()) _canvasCol.AddChild(RenderBlock(b, 0));
    }

    private Control RenderBlock(Block blk, int depth)
    {
        if (blk == null) return new Control();
        bool isSelected = ReferenceEquals(_selected, blk);
        bool isHat = (blk.Opcode ?? "").StartsWith("hat_");
        bool isCBlock = blk.Shape == BlockShape.C
                        || blk.Opcode is "act_grant_entity_ability" or "act_grant_ability";

        var wrap = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        wrap.AddThemeConstantOverride("separation", 0);

        // ── 积木头部横条：固定 36px 高，绝不随父容器纵向拉成柱子 ──
        var headerPanel = new PanelContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            CustomMinimumSize = new Vector2(0, 36),
            MouseFilter = Control.MouseFilterEnum.Stop,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
        };
        Color baseCol = ShapeColor(blk.Shape);
        headerPanel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            isSelected ? baseCol.Lightened(0.18f) : baseCol,
            isSelected ? new Color("FDE047") : new Color(1, 1, 1, 0.32f),
            isHat ? 10 : 6, isSelected ? 3 : 1, isSelected ? 8 : 2));

        headerPanel.GuiInput += e =>
        {
            if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
            {
                _selected = blk;
                RedrawCanvas();
                RedrawInspector();
                headerPanel.AcceptEvent();
            }
        };

        var row = new HBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        row.AddThemeConstantOverride("separation", 6);
        headerPanel.AddChild(row);

        var icon = new Label
        {
            Text = isHat ? "🎩" : isCBlock ? "🔀" : "▸",
            VerticalAlignment = VerticalAlignment.Center,
        };
        icon.AddThemeFontSizeOverride("font_size", 13);
        row.AddChild(icon);

        var lbl = new Label
        {
            Text = BuildLabel(blk),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            VerticalAlignment = VerticalAlignment.Center,
            ClipText = true,
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
        };
        lbl.AddThemeFontSizeOverride("font_size", 13);
        lbl.AddThemeColorOverride("font_color", Colors.White);
        row.AddChild(lbl);

        if (_editable && _ctrl != null)
        {
            AddMiniBtn(row, "▲", "上移", () => { _ctrl.MoveBlockInTree(blk, -1); _ws = _ctrl.BlockModel; Refresh(); });
            AddMiniBtn(row, "▼", "下移", () => { _ctrl.MoveBlockInTree(blk, 1); _ws = _ctrl.BlockModel; Refresh(); });
            AddMiniBtn(row, "⧉", "复制", () => { _ctrl.DuplicateBlockInTree(blk); _ws = _ctrl.BlockModel; Refresh(); });
            AddMiniBtn(row, "✕", "删除", () =>
            {
                _ctrl.RemoveBlockFromTree(blk);
                if (ReferenceEquals(_selected, blk)) _selected = null;
                _ws = _ctrl.BlockModel;
                Refresh();
            }, SvWbTheme.StatusDanger);
        }

        wrap.AddChild(headerPanel);

        // ── 只有事件帽与控制流块才展开子槽；普通动作块绝不显示 Then 流 ──
        if (isHat)
        {
            blk.Stacks ??= new List<Block>();
            wrap.AddChild(RenderBracketSlot("⚡ 触发后依次执行", blk.Stacks, baseCol, depth));
        }
        else if (blk.Opcode == "c_if_else")
        {
            blk.Stacks ??= new List<Block>();
            blk.ElseStacks ??= new List<Block>();
            wrap.AddChild(RenderBracketSlot("┣ 【那么 (满足条件时)】", blk.Stacks, baseCol, depth));
            wrap.AddChild(RenderBracketSlot("┗ 【否则 (不满足时)】", blk.ElseStacks, baseCol.Darkened(0.2f), depth));
        }
        else if (blk.Opcode is "c_repeat" or "c_repeat_until" or "c_for_each"
                 or "act_grant_entity_ability" or "act_grant_ability")
        {
            blk.Stacks ??= new List<Block>();
            wrap.AddChild(RenderBracketSlot("🔁 内部执行的动作", blk.Stacks, baseCol, depth));
        }
        else if (blk.Opcode == "c_mode" && blk.Branches != null)
        {
            for (int i = 0; i < blk.Branches.Count; i++)
            {
                int idx = i;
                var br = blk.Branches[i];
                wrap.AddChild(RenderBracketSlot($"❖ 模式选项 ({idx + 1})", br, baseCol, depth,
                    onRemoveBranch: blk.Branches.Count > 1 ? () =>
                    {
                        blk.Branches.RemoveAt(idx);
                        Apply();
                    } : null));
            }
        }

        return wrap;
    }

    /// 渲染 C 型夹子凹槽：左侧贯穿色带 + 缩进子积木 + 设为插入点。
    private Control RenderBracketSlot(string slotTitle, List<Block> list, Color spineCol, int depth,
                                      Action onRemoveBranch = null)
    {
        bool isFocus = ReferenceEquals(_insertList, list);
        var hbox = new HBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        hbox.AddThemeConstantOverride("separation", 0);

        var spine = new ColorRect
        {
            Color = isFocus ? new Color("FDE047") : spineCol,
            CustomMinimumSize = new Vector2(8, 0),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
        };
        hbox.AddChild(spine);

        var innerMargin = new MarginContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        innerMargin.AddThemeConstantOverride("margin_left", 10);
        innerMargin.AddThemeConstantOverride("margin_top", 4);
        innerMargin.AddThemeConstantOverride("margin_bottom", 6);
        hbox.AddChild(innerMargin);

        var col = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        col.AddThemeConstantOverride("separation", 4);
        innerMargin.AddChild(col);

        var bar = new HBoxContainer();
        bar.AddThemeConstantOverride("separation", 6);
        var titleLbl = new Label
        {
            Text = slotTitle + $"（{list?.Count ?? 0} 步）",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        titleLbl.AddThemeFontSizeOverride("font_size", 11);
        titleLbl.AddThemeColorOverride("font_color", isFocus ? new Color("FEF08A") : SvWbTheme.TextSecondary);
        bar.AddChild(titleLbl);

        var focusBtn = new Button
        {
            Text = isFocus ? "● 当前插入点" : "⊕ 设为插入点",
            CustomMinimumSize = new Vector2(0, 24),
        };
        SvWbTheme.StyleButton(focusBtn, isPrimary: isFocus,
                              customAccent: isFocus ? SvWbTheme.AccentGold : (Color?)null);
        focusBtn.AddThemeFontSizeOverride("font_size", 11);
        focusBtn.Pressed += () =>
        {
            _insertList = list;
            _ctrl?.SetActiveInsertList(list);
            RedrawCanvas();
        };
        bar.AddChild(focusBtn);

        if (onRemoveBranch != null)
        {
            var rmBtn = new Button { Text = "🗑 删分支", CustomMinimumSize = new Vector2(0, 24) };
            SvWbTheme.StyleButton(rmBtn, customAccent: SvWbTheme.StatusDanger);
            rmBtn.AddThemeFontSizeOverride("font_size", 11);
            rmBtn.Pressed += onRemoveBranch;
            bar.AddChild(rmBtn);
        }
        col.AddChild(bar);

        if (list != null && list.Count > 0)
        {
            foreach (var child in list.ToList()) col.AddChild(RenderBlock(child, depth + 1));
        }
        else
        {
            var emptyHint = new Label { Text = "    （空槽位：点「⊕ 设为插入点」后从左侧点选动作积木）" };
            emptyHint.AddThemeFontSizeOverride("font_size", 11);
            emptyHint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            col.AddChild(emptyHint);
        }

        return hbox;
    }

    /// 28×28 的迷你操作钮。必须 ShrinkCenter —— 否则会随父容器纵向拉成高柱。
    private static void AddMiniBtn(HBoxContainer row, string txt, string tip, Action onClick, Color? accent = null)
    {
        var b = new Button
        {
            Text = txt,
            TooltipText = tip,
            CustomMinimumSize = new Vector2(28, 28),
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        b.AddThemeFontSizeOverride("font_size", 12);
        SvWbTheme.StyleButton(b, customAccent: accent);
        b.Pressed += onClick;
        row.AddChild(b);
    }


    /// 事件帽的发动代价增删器（爆能强化 / 唤灵 / 连击 / 吟唱）。
    private void BuildHatCostPanel(VBoxContainer col, Block b)
    {
        var head = new Label { Text = "发动代价" };
        head.AddThemeFontSizeOverride("font_size", 11);
        head.AddThemeColorOverride("font_color", new Color("FCA5A5"));
        col.AddChild(head);

        b.Costs ??= new List<(string kind, int amount)>();

        var zhMap = new (string Key, string Zh)[]
        {
            ("enhance", "爆能强化"),
            ("necromancy", "唤灵"),
            ("combo", "连击"),
            ("rally", "协作"),
            ("countdown", "吟唱"),
            ("earth_rite", "土之秘术"),
        };

        for (int i = 0; i < b.Costs.Count; i++)
        {
            int idx = i;
            var (kind, amount) = b.Costs[i];
            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 4);

            var opt = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };

            // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。

            SvWbTheme.StyleOptionPopup(opt);
            for (int k = 0; k < zhMap.Length; k++) opt.AddItem(zhMap[k].Zh, k);
            int sel = DiyZh.IndexOf(zhMap, kind);
            if (sel >= 0) opt.Selected = sel;
            opt.ItemSelected += s0 =>
            {
                int k = (int)s0;
                if (k < 0 || k >= zhMap.Length || idx >= b.Costs.Count) return;
                b.Costs[idx] = (zhMap[k].Key, b.Costs[idx].amount);
                Apply();
            };
            row.AddChild(opt);

            var spin = new SpinBox { MinValue = 0, MaxValue = 99, Step = 1, Value = amount, CustomMinimumSize = new Vector2(90, 0) };
            spin.ValueChanged += v =>
            {
                if (idx >= b.Costs.Count) return;
                b.Costs[idx] = (b.Costs[idx].kind, (int)v);
                Apply();
            };
            row.AddChild(spin);

            var del = new Button { Text = "x", CustomMinimumSize = new Vector2(26, 26) };
            SvWbTheme.StyleButton(del, customAccent: SvWbTheme.StatusDanger);
            del.Pressed += () =>
            {
                if (idx < b.Costs.Count) b.Costs.RemoveAt(idx);
                Apply();
                Refresh();
            };
            row.AddChild(del);

            col.AddChild(row);
        }

        var add = new Button { Text = "+ 添加发动代价", CustomMinimumSize = new Vector2(0, 26) };
        SvWbTheme.StyleButton(add);
        add.Pressed += () =>
        {
            b.Costs.Add(("enhance", 4));
            Apply();
            Refresh();
        };
        col.AddChild(add);
    }
    private void RedrawInspector()
    {
        if (_inspectorCol == null) return;
        foreach (var c in _inspectorCol.GetChildren())
        {
            _inspectorCol.RemoveChild(c);
            c.QueueFree();
        }

        var title = new Label
        {
            Text = _selected == null ? "选中积木 · 属性" : "当前选中：" + BuildLabel(_selected),
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        title.AddThemeFontSizeOverride("font_size", 12);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        _inspectorCol.AddChild(title);

        if (_selected == null)
        {
            var hint = new Label { Text = "（点击画布上任意一颗积木开始编辑）", AutowrapMode = TextServer.AutowrapMode.WordSmart };
            hint.AddThemeFontSizeOverride("font_size", 11);
            hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _inspectorCol.AddChild(hint);
            return;
        }

        // 不要再套一层 ScrollContainer！
        // 玩家只看到一行标题，什么都改不了。
        var col = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        col.AddThemeConstantOverride("separation", 5);
        _inspectorCol.AddChild(col);

        // 按 opcode 定制：每种积木只渲染它自己真正拥有的孔位。
        // 玩家想把入场曲改成谢幕曲得自己猜着敲 OnDestroy —— 那不是 Scratch。
        BuildScriptSpecificInspector(col, _selected);
    }

    /// 按积木语义定制的中文表单。

    /// 可选计数器：内置词表 + 当前工作区 Schema 里注册的自定义计数器。
    private (string Key, string Zh)[] AvailableCounters()
    {
        var list = new List<(string, string)>(DiyZh.Counters);
        var seen = new HashSet<string>(DiyZh.Counters.Select(x => x.Key), StringComparer.OrdinalIgnoreCase);
        try
        {
            var schema = _ctrl?.Workspace?.Schema;
            if (schema != null)
            {
                foreach (var c in schema.Counters.All)
                {
                    if (string.IsNullOrWhiteSpace(c.Name) || seen.Contains(c.Name)) continue;
                    var gl = _ctrl.Workspace.Glossary;
                    string zh = gl != null ? gl.ToChinese(c.Name) : c.Name;
                    list.Add((c.Name, zh));
                    seen.Add(c.Name);
                }
            }
        }
        catch (Exception) { }
        return list.ToArray();
    }


    /// 编辑 Block 上的 int 字段（IntA / IntB 这类，不是积木槽位）。

    /// 布尔勾选项：直接写 Block 上的 bool 字段（FlagA / FlagB 这类）。

    /// 可选兵种：从当前工作区 Schema 读（含卡池自定义）。
    private (string Key, string Zh)[] AvailableTraits()
    {
        var list = new List<(string, string)>();
        try
        {
            var schema = _ctrl?.Workspace?.Schema;
            if (schema != null)
                foreach (var t in schema.Traits.All)
                    if (!string.IsNullOrWhiteSpace(t.Name)) list.Add((t.Name, t.Name));
        }
        catch (Exception) { }
        return list.ToArray();
    }

    /// 可选职业：从当前工作区 Schema 读（含卡池自定义）。
    private (string Key, string Zh)[] AvailableClans()
    {
        var list = new List<(string, string)>();
        try
        {
            var schema = _ctrl?.Workspace?.Schema;
            if (schema != null)
                foreach (var c in schema.Clans.All)
                    if (!string.IsNullOrWhiteSpace(c.Name)) list.Add((c.Name, c.Name));
        }
        catch (Exception) { }
        return list.ToArray();
    }

    private void BuildBoolCheck(VBoxContainer col, string label, bool value, Action<bool> setter)
    {
        var cb = new CheckBox { Text = label, ButtonPressed = value };
        cb.AddThemeFontSizeOverride("font_size", 11);
        cb.Toggled += on => setter(on);
        col.AddChild(cb);
    }

    private void BuildIntSpin(VBoxContainer col, string label, int value, Action<int> setter)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 6);
        var lbl = new Label { Text = label, CustomMinimumSize = new Vector2(120, 0) };
        lbl.AddThemeFontSizeOverride("font_size", 11);
        row.AddChild(lbl);
        // 上限必须能装下卡号：游戏里卡号是 6~8 位数（妖精 90011110），
        // 写 99 会让卡号一打开就被截断成 99，而且大于 99 的根本敲不进去。
        var spin = new SpinBox { MinValue = 0, MaxValue = 999999999, Value = value, CustomMinimumSize = new Vector2(130, 0) };
        spin.ValueChanged += v => setter((int)v);
        row.AddChild(spin);
        col.AddChild(row);
    }

    /// 构筑修正的规则种类。键必须与 DiyBlockModel 的 DeckModifier 编译分支一致。
    static (string Key, string Zh)[] DeckModKinds() => new[]
    {
        ("size", "牌组张数上下限增减"),
        ("leader_life", "主战者初始生命增减"),
        ("hand", "起手抽牌数增减"),
        ("ep", "初始进化点 (EP) 增减"),
        ("sep", "初始超进化点 (SEP) 增减"),
        ("self_copy", "本卡投入张数上限覆盖"),
        ("allow_clan_fixed", "允许混组指定职业"),
        ("allow_clan_choose", "允许任选 N 个额外职业"),
    };

    private void BuildScriptSpecificInspector(VBoxContainer col, Block b)
    {
        switch (b.Opcode)
        {
            case "hat_self_event":
            case "hat_watch_event":
            case "hat_passive":
                BuildEnumCombo(col, "触发时机", DiyZh.Events, b.Text,
                               v => { b.Text = v; Apply(); });
                BuildEnumCombo(col, "生效区域", DiyZh.Zones, BlockZone(b),
                               v => { SetBlockZone(b, v); Apply(); });
                if (b.Opcode == "hat_watch_event")
                    BuildTargetSlotEditor(col, "监听的随从", b.Target,
                                          v => { b.Target = v; Apply(); });

                // 167 §3.2：补齐事件帽的 5 个隐藏属性。
                // 关键语义只能靠手改脚本，积木端等于做不到。

                // 1) 触发前置条件
                BuildConditionSlotEditor(col, "触发前置条件", b.Condition,
                                         v => { b.Condition = v; Apply(); });

                // 2) 回合限制
                BuildEnumCombo(col, "回合限制",
                    new[] { ("Any", "任意回合"), ("Self", "仅我方回合"), ("Opponent", "仅敌方回合") },
                    b.DuringTurn ?? "Any", v => { b.DuringTurn = v; Apply(); });

                // 3) 每回合触发上限（0 = 不限）
                BuildIntSpin(col, "每回合限次(0=不限)", b.IntA,
                             v => { b.IntA = v; Apply(); });

                // 4) 进化 / 入场曲细分
                if (b.Text == "OnEvolve" || b.Text == "OnSuperEvolve")
                {
                    BuildBoolCheck(col, "仅限手动消耗 EP/SEP 进化触发", b.FlagA,
                                   v => { b.FlagA = v; Apply(); });
                }
                else if (b.Text == "OnPlay")
                {
                    BuildBoolCheck(col, "属于【入场曲】（受入场曲封印影响）", b.FlagB,
                                   v => { b.FlagB = v; Apply(); });
                }

                // 5) 并列触发事件（如「入场曲或融合时」）
                BuildEnumCombo(col, "并列事件",
                    new[] { ("", "无"), ("OnFuse", "融合时"), ("OnDestroy", "谢幕曲"), ("OnAttack", "攻击时") },
                    b.EnumB ?? "", v => { b.EnumB = string.IsNullOrEmpty(v) ? null : v; Apply(); });
                BuildHatCostPanel(col, b);
                break;

            case "c_if_else":
                BuildConditionSlotEditor(col, "成立条件", b.Condition,
                                         v => { b.Condition = v; Apply(); });
                break;
            case "c_repeat_until":
                BuildConditionSlotEditor(col, "停止条件（直到…）", b.Condition,
                    v => { b.Condition = v; Apply(); });
                break;
            case "c_repeat":
                BuildNumberSlotEditor(col, "重复次数", b.Number, v => { b.Number = v; Apply(); });
                break;
            case "c_for_each":
                BuildTargetSlotEditor(col, "遍历集合", b.Target, v => { b.Target = v; Apply(); });
                break;
            case "c_mode":
                BuildEnumCombo(col, "抉择方式", DiyZh.ModeKinds, b.EnumA,
                               v => { b.EnumA = v; Apply(); });
                BuildNumberSlotEditor(col, "选取个数", b.Number, v => { b.Number = v; Apply(); });
                var addBranch = new Button { Text = "+ 新增模式分支", CustomMinimumSize = new Vector2(0, 26) };
                SvWbTheme.StyleButton(addBranch);
                addBranch.Pressed += () =>
                {
                    b.Branches ??= new List<List<Block>>();
                    b.Branches.Add(new List<Block>());
                    Apply();
                    Refresh();
                };
                col.AddChild(addBranch);
                break;

            case "act_damage":
            case "act_split_damage":
                BuildTargetSlotEditor(col, "对谁造成伤害", b.Target, v => { b.Target = v; Apply(); });
                BuildNumberSlotEditor(col, "伤害值", b.Number, v => { b.Number = v; Apply(); });
                break;

            case "act_restore":
                BuildTargetSlotEditor(col, "回复谁", b.Target, v => { b.Target = v; Apply(); });
                BuildNumberSlotEditor(col, "回复量", b.Number, v => { b.Number = v; Apply(); });
                break;

            case "act_draw":
                BuildNumberSlotEditor(col, "抽几张", b.Number, v => { b.Number = v; Apply(); });
                break;

            case "act_buff":
            case "act_set_stats":
                BuildTargetSlotEditor(col, "对谁", b.Target, v => { b.Target = v; Apply(); });
                BuildEnumCombo(col, "方式", DiyZh.StatOps, b.EnumA, v => { b.EnumA = v; Apply(); });
                BuildNumberSlotEditor(col, "攻击力", b.Number, v => { b.Number = v; Apply(); });
                BuildNumberSlotEditor(col, "生命值", b.Number2, v => { b.Number2 = v; Apply(); });
                break;

            // 修改计数器（167 §3.1）：原来落进 default 分支，
            // 效果永远只能是「pp +1」。这里补齐全部孔位。
            case "act_mod_counter":
            {
                BuildEnumCombo(col, "计数器", AvailableCounters(), b.Text ?? "pp",
                               v => { b.Text = v; Apply(); });

                var counterOps = new (string Key, string Zh)[]
                {
                    ("Add", "增减变化 (+ / -)"),
                    ("Set", "直接设为 (=)"),
                    ("Fill", "回满上限 (Fill)"),
                };
                BuildEnumCombo(col, "操作方式", counterOps, b.EnumA ?? "Add",
                               v => { b.EnumA = v; Apply(rebuildInspector: true); });

                if ((b.EnumA ?? "Add") == "Add")
                {
                    var signOps = new (string Key, string Zh)[] { ("0", "增加 (+)"), ("1", "减少 (-)") };
                    BuildEnumCombo(col, "增减方向", signOps, b.FlagA ? "1" : "0",
                                   v => { b.FlagA = (v == "1"); Apply(); });
                }

                BuildNumberSlotEditor(col, "数值", b.Number, v => { b.Number = v; Apply(); });

                // 留空 = 我方主战者；指定目标 = 该实体的计数器（手牌魔力增幅 / 护符倒计数）
                BuildTargetSlotEditor(col, "作用实体（留空=我方主战者）", b.Target,
                                      v => { b.Target = v; Apply(); });
                break;
            }
            case "act_grant_kw":
            case "act_remove_kw":
                BuildEnumCombo(col, "关键词", DiyZh.Keywords, b.Text, v =>
                {
                    b.Text = v;
                    // 带参关键词（1回合可攻击N次 / 受到伤害上限N）默认补一个数值，
                    // 否则玩家只能填到关键词、填不到 N，实战退化成默认次数。
                    if (IsParameterizedKw(v) && b.Number == null)
                        b.Number = new Block { Opcode = "num_const", IntA = 2 };
                    Apply();
                });
                BuildTargetSlotEditor(col, "给予谁", b.Target, v => { b.Target = v; Apply(); });
                if (IsParameterizedKw(b.Text))
                    BuildNumberSlotEditor(col, "参数数值 (N)", b.Number, v => { b.Number = v; Apply(); });
                break;

            case "act_mod_cost":
                BuildTargetSlotEditor(col, "对谁", b.Target, v => { b.Target = v; Apply(); });
                BuildEnumCombo(col, "方式", DiyZh.CostOps, b.EnumA, v => { b.EnumA = v; Apply(); });
                BuildNumberSlotEditor(col, "费用变化", b.Number, v => { b.Number = v; Apply(); });
                break;

            // ---- 167 §3.3：补齐落进 default 黑洞的 10 个动作积木 ----

            // 复制卡牌：复制源 + 是否完整复制 + 去向 + 份数
            case "act_copy":
                BuildTargetSlotEditor(col, "复制源", b.Target, v => { b.Target = v; Apply(); });
                BuildEnumCombo(col, "复制方式",
                    new[] { ("0", "初始白板复制"), ("1", "完整复制 (exact copy)") },
                    b.FlagA ? "1" : "0", v => { b.FlagA = (v == "1"); Apply(); });
                BuildEnumCombo(col, "去向",
                    new[] { ("Board", "战场"), ("Hand", "手牌") },
                    b.EnumA ?? "Board", v => { b.EnumA = v; Apply(); });
                BuildNumberSlotEditor(col, "份数", b.Number, v => { b.Number = v; Apply(); });
                break;

            // 从卡池发现：筛选条件 + 候选展示数 + 选取张数 + 去向
            case "act_discover":
                BuildTargetSlotEditor(col, "筛选条件", b.Target, v => { b.Target = v; Apply(); });
                // IntA / IntB 是 int 字段，不是积木槽位，用 SpinBox 直接编辑。
                BuildIntSpin(col, "候选展示数", b.IntB > 0 ? b.IntB : 3,
                             v => { b.IntB = v; Apply(); });
                BuildIntSpin(col, "选取张数", b.IntA > 0 ? b.IntA : 1,
                             v => { b.IntA = v; Apply(); });
                BuildEnumCombo(col, "去向",
                    new[] { ("hand", "手牌"), ("board", "战场"), ("deck", "牌组") },
                    b.EnumA ?? "hand", v => { b.EnumA = v; Apply(); });
                break;

            // 亡者召还：只需费用上限 N（原实现还给了无意义的卡名框）
            case "act_reanimate":
                BuildNumberSlotEditor(col, "费用上限", b.Number, v => { b.Number = v; Apply(); });
                break;

            // 使目标变身：变谁 + 变成哪张卡
            case "act_transform":
                BuildTargetSlotEditor(col, "使谁变身", b.Target, v => { b.Target = v; Apply(); });
                // 卡牌一律按**卡 ID**指定，不认卡名 —— 卡名是可变显示文本，
                // 玩家改了名或换了语言，按名查就查不到，效果静默失效。
                BuildCardIdPicker(col, "变成", b.IntB, (id, nm) => { b.IntB = id; if (!string.IsNullOrEmpty(nm)) b.Text = nm; Apply(); });
                break;

            // 获得纹章：纹章名 + 授予对象
            case "act_gain_crest":
                // 纹章是独立实体：卡 ID 非 0 时按 ID 建，否则按 Text 找。
                // 优先 ID，卡名只作显示。
                BuildCardIdPicker(col, "纹章", b.IntB, (id, nm) => { b.IntB = id; if (!string.IsNullOrEmpty(nm)) b.Text = nm; Apply(); });
                BuildTextEditor(col, "纹章名（显示用）", b.Text, v => { b.Text = v; Apply(); });
                BuildEnumCombo(col, "授予对象",
                    new[] { ("Self", "我方"), ("Opponent", "敌方"), ("Any", "双方") },
                    b.EnumA ?? "Self", v => { b.EnumA = v; Apply(); });
                break;

            // 赋予目标子能力：赋予谁 + 持续时间（子能力本身在画布凹槽里编辑）
            case "act_grant_entity_ability":
                BuildTargetSlotEditor(col, "赋予谁", b.Target, v => { b.Target = v; Apply(); });
                BuildEnumCombo(col, "持续时间", DiyZh.Durations, b.EnumB ?? "Permanent",
                               v => { b.EnumB = v; Apply(); });
                break;

            // 赋予计数器常驻能力：选计数器，子能力在画布凹槽里编辑
            case "act_grant_ability":
                BuildEnumCombo(col, "计数器", AvailableCounters(), b.Text ?? "faith",
                               v => { b.Text = v; Apply(); });
                break;

            // 复刻时机能力：复刻谁 + 复刻哪个时机
            case "act_invoke":
                BuildTargetSlotEditor(col, "复刻谁", b.Target, v => { b.Target = v; Apply(); });
                BuildEnumCombo(col, "复刻时机",
                    new[] { ("OnPlay", "入场曲"), ("OnDestroy", "谢幕曲"), ("OnEvolve", "进化时"),
                            ("OnAttack", "攻击时"), ("OnClash", "交战时"), ("OnSuperEvolve", "超进化时") },
                    b.Text ?? "OnPlay", v => { b.Text = v; Apply(); });
                break;

            // 替换牌组：选当前卡池定义的具名牌组
            case "act_replace_deck":
                BuildTextEditor(col, "牌组名", b.Text, v => { b.Text = v; Apply(); });
                break;

            // 180 号文档 D9：胜利卡没有参数，但必须显式吃掉这个 case，
            // 否则会掉进 default 显示一个毫无意义的卡牌选择器。
            case "act_mark_victory":
                break;

            // 弃牌：弃谁 + 张数
            case "act_discard":
                BuildTargetSlotEditor(col, "弃谁的牌", b.Target, v => { b.Target = v; Apply(); });
                BuildNumberSlotEditor(col, "张数", b.Number, v => { b.Number = v; Apply(); });
                break;

            case "act_summon":
            case "act_add_hand":
                BuildCardIdPicker(col, "卡牌", b.IntB, (id, nm) => { b.IntB = id; if (!string.IsNullOrEmpty(nm)) b.Text = nm; Apply(); });
                BuildNumberSlotEditor(col, "数量", b.Number, v => { b.Number = v; Apply(); });
                break;

            case "act_destroy":
            case "act_banish":
            case "act_bounce":
            case "act_return_deck":
            case "act_silence":
            case "act_select":
            case "act_reveal":
            case "act_evolve":
            case "act_super_evolve":
            case "act_swap_stats":
            case "act_full_restore":
            case "act_move_to_board":
                BuildTargetSlotEditor(col, "目标", b.Target, v => { b.Target = v; Apply(); });
                break;

            case "act_damage_aura":
                BuildTargetSlotEditor(col, "作用对象", b.Target, v => { b.Target = v; Apply(); });
                BuildEnumCombo(col, "光环类型", DiyZh.DamageAuraKinds, b.EnumA,
                               v => { b.EnumA = v; Apply(); });
                BuildEnumCombo(col, "伤害来源", DiyZh.SourceMasks, b.EnumB,
                               v => { b.EnumB = v; Apply(); });
                BuildNumberSlotEditor(col, "数值", b.Number, v => { b.Number = v; Apply(); });
                break;

            case "act_deck_mod":
            {
                // 构筑修正支持 8 种规则，还要能配职业参数 / 叠加 / 互斥组。
                // 这些内码，等于做不到。
                BuildEnumCombo(col, "规则种类", DeckModKinds(), b.Text ?? "size",
                               v => { b.Text = v; Apply(rebuildInspector: true); });

                BuildIntEditor(col, "修正数值", b.IntA, v => { b.IntA = v; Apply(); });

                if ((b.Text ?? "") == "allow_clan_fixed")
                    BuildEnumCombo(col, "指定混组职业", AvailableClans(), b.CardNameA ?? "",
                                   v => { b.CardNameA = v; Apply(); });

                BuildBoolCheck(col, "按投入张数成倍叠加", b.FlagA, v => { b.FlagA = v; Apply(); });
                BuildInlineText(col, "互斥组标识（留空=无）", b.Text2 ?? "",
                                v => { b.Text2 = v; Apply(); });
                break;
            }

            default:
                // 兜底：确实需要手填的少数积木。卡牌一律用卡 ID，不认卡名。
                BuildCardIdPicker(col, "卡牌", b.IntB, (id, nm) => { b.IntB = id; if (!string.IsNullOrEmpty(nm)) b.Text = nm; Apply(); });
                BuildNumberSlotEditor(col, "数值", b.Number, v => { b.Number = v; Apply(); });
                break;
        }
    }

    /// 卡号的画布显示名：《中文名》，退回卡名，再退回 #卡号。
    static string FormatCardTitle(int cardId, string text)
    {
        if (cardId > 0)
        {
            // 先查权威卡库（官方卡）；自制卡不在里面，落到下面的 text 兜底 ——
            // 编译期已按卡号把卡名写进了 CardName，反编译回来就是 blk.Text。
            string zh = ShadowverseFan.KernelV3.Packs.AuthoritativeNames.ChineseOf(cardId);
            if (!string.IsNullOrEmpty(zh)) return "《" + zh + "》";
        }
        if (!string.IsNullOrEmpty(text)) return "《" + text + "》";
        return cardId > 0 ? "#" + cardId : "#?";
    }

    // 生效区域必须读写 Block.ActiveZone，**不能**借用 EnumA。
    // 编译回 AST 时 ActiveZone 仍是 null → 落到 Board，改成牌组完全无效。
    private static string BlockZone(Block b)
        => string.IsNullOrEmpty(b.ActiveZone) ? "Board" : b.ActiveZone;

    private static void SetBlockZone(Block b, string zone)
    {
        // "Board" 是默认值：存 null 与反编译器保持一致，避免往返产生差异。
        b.ActiveZone = string.Equals(zone, "Board", StringComparison.Ordinal) ? null : zone;
    }

    /// 中文下拉框：选项来自词表，回写内部值。
    private void BuildEnumCombo(VBoxContainer col, string label,
                                (string Key, string Zh)[] table, string cur, Action<string> setter)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 6);

        var lbl = new Label { Text = label, CustomMinimumSize = new Vector2(88, 0), VerticalAlignment = VerticalAlignment.Center };
        lbl.AddThemeFontSizeOverride("font_size", 11);
        row.AddChild(lbl);

        var opt = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };

        // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。

        SvWbTheme.StyleOptionPopup(opt);
        for (int i = 0; i < table.Length; i++) opt.AddItem(table[i].Zh, i);

        int idx = DiyZh.IndexOf(table, cur);
        if (idx >= 0) opt.Selected = idx;

        opt.ItemSelected += sel =>
        {
            int i = (int)sel;
            if (i < 0 || i >= table.Length) return;
            setter(table[i].Key);
        };
        row.AddChild(opt);
        col.AddChild(row);
    }
    /// 把当前积木模型重新编译一遍，并刷新画布。
    /// 普通数值/文本改动绝不能重画检视器：那会在 SpinBox.ValueChanged 回调里
    private void Apply(bool rebuildInspector = false)
    {
        if (_ctrl == null || _ws == null) return;

        // CompileFromBlocks 会**整棵重建** BlockModel ——
        // 界面上什么都不会发生。所以先记下路径，编译后按路径找回同一颗。
        var path = PathOf(_selected);

        _ctrl.CompileFromBlocks(_ws);
        var fresh = _ctrl.BlockModel;
        if (fresh == null) return;
        _ws = fresh;

        _selected = path == null ? null : ResolvePath(fresh, path);

        EnsureInsertList();
        RedrawCanvas();
        // 画布上的 Label 靠 RedrawCanvas 更新；检视器只在结构变化时重建。
        if (rebuildInspector) RedrawInspector();
    }

    /// 路径的一步：进入某个容器，再取该容器里的第几个。
    private readonly struct Step
    {
        public Step(int owner, int kind, int index) { Owner = owner; Kind = kind; Index = index; }
        public int Owner { get; }
        public int Kind { get; }
        public int Index { get; }
    }

    private List<Step> PathOf(Block target)
    {
        if (target == null || _ctrl == null) return null;
        var root = _ctrl.RootListOf(_scopeTab);
        if (root == null) return null;
        var path = new List<Step>();
        return Walk(root, target, path) ? path : null;
    }

    private static bool Walk(List<Block> list, Block target, List<Step> path)
    {
        if (list == null) return false;
        for (int i = 0; i < list.Count; i++)
        {
            var b = list[i];
            if (b == null) continue;
            if (ReferenceEquals(b, target)) { path.Add(new Step(i, 0, i)); return true; }
            if (b.Stacks != null && b.Stacks.Count > 0)
            {
                path.Add(new Step(i, 1, 0));
                if (Walk(b.Stacks, target, path)) return true;
                path.RemoveAt(path.Count - 1);
            }
            if (b.ElseStacks != null && b.ElseStacks.Count > 0)
            {
                path.Add(new Step(i, 2, 0));
                if (Walk(b.ElseStacks, target, path)) return true;
                path.RemoveAt(path.Count - 1);
            }
            if (b.Branches != null)
            {
                for (int k = 0; k < b.Branches.Count; k++)
                {
                    var br = b.Branches[k];
                    if (br == null || br.Count == 0) continue;
                    path.Add(new Step(i, 3, k));
                    if (Walk(br, target, path)) return true;
                    path.RemoveAt(path.Count - 1);
                }
            }
        }
        return false;
    }

    private Block ResolvePath(CardBlockWorkspace ws, List<Step> path)
    {
        var cur = _ctrl?.RootListOf(_scopeTab);
        if (cur == null || path == null || path.Count == 0) return null;
        Block chosen = null;
        foreach (var st in path)
        {
            if (st.Kind == 0)
            {
                if (cur == null || st.Index < 0 || st.Index >= cur.Count) return null;
                chosen = cur[st.Index];
                continue;
            }
            if (cur == null || st.Owner < 0 || st.Owner >= cur.Count) return null;
            var owner = cur[st.Owner];
            if (owner == null) return null;
            if (st.Kind == 1) cur = owner.Stacks;
            else if (st.Kind == 2) cur = owner.ElseStacks;
            else
            {
                if (owner.Branches == null || st.Index < 0 || st.Index >= owner.Branches.Count) return null;
                cur = owner.Branches[st.Index];
            }
        }
        return chosen;
    }

    private static void BuildIntEditor(VBoxContainer col, string label, int cur, Action<int> setter)
    {
        var row = new HBoxContainer();
        var lbl = new Label { Text = label, CustomMinimumSize = new Vector2(92, 0) };
        lbl.AddThemeFontSizeOverride("font_size", 11);
        row.AddChild(lbl);
        var spin = new SpinBox
        {
            MinValue = -999, MaxValue = 999, Step = 1, Value = cur,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        spin.ValueChanged += v => setter((int)v);
        row.AddChild(spin);
        col.AddChild(row);
    }

    private static void BuildTextEditor(VBoxContainer col, string label, string cur, Action<string> setter)
    {
        var row = new HBoxContainer();
        var lbl = new Label { Text = label, CustomMinimumSize = new Vector2(92, 0) };
        lbl.AddThemeFontSizeOverride("font_size", 11);
        row.AddChild(lbl);
        var edit = new LineEdit { Text = cur ?? "", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        edit.TextSubmitted += v => setter(v);
        edit.FocusExited += () => setter(edit.Text);
        row.AddChild(edit);
        col.AddChild(row);
    }



    /// 智能卡牌 ID 选择器（168 验收要求）：
    private void BuildCardIdPicker(VBoxContainer col, string label, int currentId, Action<int, string> onPicked)
    {
        var box = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        box.AddThemeConstantOverride("separation", 4);

        var all = GetSearchableCards();
        var hit0 = all.FirstOrDefault(c => c.Id == currentId);
        string title = currentId > 0
            ? (hit0.Id > 0 ? "#" + hit0.Id + " 《" + hit0.Zh + "》" : "#" + currentId)
            : "（未指定卡 ID）";

        var head = new Label { Text = label + "：" + title, AutowrapMode = TextServer.AutowrapMode.WordSmart };
        head.AddThemeFontSizeOverride("font_size", 11);
        head.AddThemeColorOverride("font_color", currentId > 0 ? new Color("6EE7B7") : SvWbTheme.StatusWarn);
        box.AddChild(head);

        // 直接填卡号
        var idSpin = new SpinBox
        {
            MinValue = 0, MaxValue = 999999999, Value = currentId,
            CustomMinimumSize = new Vector2(140, 0),
        };
        idSpin.ValueChanged += v =>
        {
            int id = (int)v;
            var hit = all.FirstOrDefault(c => c.Id == id);
            head.Text = label + "：" + (id > 0 ? (hit.Id > 0 ? "#" + hit.Id + " 《" + hit.Zh + "》" : "#" + id) : "（未指定卡 ID）");
            // 同时回传卡名：act_gain_crest 在编译器里靠 Text 匹配纹章名，
            // 只给卡号会让纹章变成空名实体。
            onPicked(id, hit.Zh ?? hit.En ?? "");
        };
        box.AddChild(idSpin);

        // 按卡号 / 中英名检索
        var search = new LineEdit
        {
            PlaceholderText = "🔍 输入卡号或中/英卡名检索…",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        search.AddThemeFontSizeOverride("font_size", 11);
        box.AddChild(search);

        var list = new ItemList
        {
            CustomMinimumSize = new Vector2(0, 110),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        list.AddThemeFontSizeOverride("font_size", 11);
        box.AddChild(list);

        var filtered = new List<(int Id, string Zh, string En, bool IsToken)>();

        void Populate(string q)
        {
            list.Clear();
            filtered.Clear();
            string key = (q ?? "").Trim();
            IEnumerable<(int Id, string Zh, string En, bool IsToken)> src = all;
            if (key.Length > 0)
                src = src.Where(c =>
                    c.Id.ToString().Contains(key, StringComparison.Ordinal) ||
                    (!string.IsNullOrEmpty(c.Zh) && c.Zh.Contains(key, StringComparison.OrdinalIgnoreCase)) ||
                    (!string.IsNullOrEmpty(c.En) && c.En.Contains(key, StringComparison.OrdinalIgnoreCase)));
            foreach (var it in src.Take(40))
            {
                filtered.Add(it);
                string tag = it.IsToken ? " [衍生]" : "";
                string disp = (!string.IsNullOrEmpty(it.En) && it.Zh != it.En)
                    ? "#" + it.Id + " " + it.Zh + " (" + it.En + ")" + tag
                    : "#" + it.Id + " " + it.Zh + tag;
                int idx = list.AddItem(disp);
                if (it.Id == currentId) list.Select(idx);
            }
        }

        Populate("");
        search.TextChanged += Populate;

        // 回车：纯数字直接当卡号，否则取第一条匹配
        search.TextSubmitted += q =>
        {
            string t = (q ?? "").Trim().TrimStart('#');
            if (int.TryParse(t, out int raw) && raw > 0)
            {
                idSpin.Value = raw;
            }
            else if (filtered.Count > 0)
            {
                idSpin.Value = filtered[0].Id;
            }
        };

        list.ItemSelected += idx =>
        {
            int i = (int)idx;
            if (i < 0 || i >= filtered.Count) return;
            var pick = filtered[i];
            head.Text = label + "：#" + pick.Id + " 《" + pick.Zh + "》";
            head.AddThemeColorOverride("font_color", new Color("6EE7B7"));
            idSpin.Value = pick.Id;   // 触发 ValueChanged，统一走一条写入路径
        };

        col.AddChild(box);
    }

    /// 可检索卡池：当前卡池 + 全局总表 + 内置衍生 Token，按卡号去重。
    private List<(int Id, string Zh, string En, bool IsToken)> GetSearchableCards()
    {
        var map = new Dictionary<int, (int Id, string Zh, string En, bool IsToken)>();

        try
        {
            // 衍生卡与普通卡同源：直接遍历卡池的卡表，is_token 标记的就是衍生物。
            var store = _ctrl?.Store;
            var all = store?.Catalog?.AllCards?.Values;
            if (all != null)
                foreach (var cd in all)
                {
                    if (cd == null || cd.CardId <= 0 || !cd.IsToken) continue;
                    string tzh = !string.IsNullOrWhiteSpace(cd.NameChs) ? cd.NameChs : (cd.Name ?? "");
                    map[cd.CardId] = (cd.CardId, tzh, cd.Name ?? "", true);
                }
        }
        catch (Exception) { }

        try
        {
            var cards = _ctrl?.Store?.Catalog?.AllCards?.Values;
            if (cards != null)
                foreach (var c in cards)
                {
                    if (c == null || c.CardId <= 0) continue;
                    string zh = !string.IsNullOrWhiteSpace(c.NameChs) ? c.NameChs : (c.Name ?? "");
                    map[c.CardId] = (c.CardId, zh, c.Name ?? "", c.IsToken);
                }
        }
        catch (Exception) { }

        return map.Values.OrderBy(x => x.IsToken ? 0 : 1).ThenBy(x => x.Id).ToList();
    }

    private static void BuildInlineText(VBoxContainer col, string label, string cur, Action<string> setter)
    {
        var row = new HBoxContainer();
        var lbl = new Label { Text = label, CustomMinimumSize = new Vector2(76, 0) };
        lbl.AddThemeFontSizeOverride("font_size", 10);
        row.AddChild(lbl);
        var edit = new LineEdit { Text = cur ?? "", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        edit.TextSubmitted += v => setter(v);
        edit.FocusExited += () => setter(edit.Text);
        row.AddChild(edit);
        col.AddChild(row);
    }

    private static void BuildInlineInt(VBoxContainer col, string label, int cur, Action<int> setter)
    {
        var row = new HBoxContainer();
        var lbl = new Label { Text = label, CustomMinimumSize = new Vector2(76, 0) };
        lbl.AddThemeFontSizeOverride("font_size", 10);
        row.AddChild(lbl);
        var spin = new SpinBox
        {
            MinValue = -99, MaxValue = 99, Step = 1, Value = cur,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        spin.ValueChanged += v => setter((int)v);
        row.AddChild(spin);
        col.AddChild(row);
    }

    private static readonly string[] TargetOps = { "tgt_slot", "tgt_leader", "tgt_query" };

    private void BuildTargetSlotEditor(VBoxContainer col, string label, Block cur, Action<Block> setter)
    {
        // 槽位类型下拉框会改变子控件结构（固定数值 → 计数器 / 区域筛选 → 槽位…）。
        // Apply 现在默认不重绘检视器（防 SpinBox 丢焦点），所以槽位设值后必须
        // 显式重绘一次，否则下方的子控件还停留在旧的形态，玩家以为点了没反应。
        var structuralSetter = new Action<Block>(v => { setter(v); RedrawInspector(); });
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 3);
        var head = new Label { Text = label };
        head.AddThemeFontSizeOverride("font_size", 11);
        head.AddThemeColorOverride("font_color", new Color("6EE7B7"));
        box.AddChild(head);

        var opts = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };

        // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。

        SvWbTheme.StyleOptionPopup(opts);
        opts.AddItem("（无）");
        foreach (var o in DiyZh.TargetOps) opts.AddItem(o.Zh);
        opts.Selected = cur == null ? 0 : Math.Max(0, DiyZh.IndexOf(DiyZh.TargetOps, cur.Opcode) + 1);
        opts.ItemSelected += idx =>
        {
            if (idx <= 0) { structuralSetter(null); return; }
            var op = DiyZh.TargetOps[(int)idx - 1].Key;
            if (cur != null && cur.Opcode == op) return;
            var made = new Block { Opcode = op };
            if (op == "tgt_slot") made.Text = TargetSpec.SlotSelf;
            else if (op == "tgt_leader") made.EnumA = "Self";
            else
            {
                made.IntA = 0; made.IntB = 1; made.Text = "Follower"; made.EnumA = "Choose";
                made.Number = new Block { Opcode = "num_const", IntA = 1 };
            }
            structuralSetter(made);
        };
        box.AddChild(opts);

        if (cur != null)
        {
            if (cur.Opcode == "tgt_slot")
                BuildEnumCombo(box, "引用槽位", DiyZh.Slots, cur.Text ?? "$self", v => { cur.Text = v; setter(cur); });
            else if (cur.Opcode == "tgt_leader")
                BuildEnumCombo(box, "主战者归属", DiyZh.Owners, cur.EnumA ?? "Self", v => { cur.EnumA = v; setter(cur); });
            else if (cur.Opcode == "tgt_query")
            {
                // tgt_query 的 IntA 是区域码、IntB 是归属码。
                // 早先是「手填数字」的输入框，玩家得记住 0=战场 1=手牌… 现在换中文下拉。
                var zoneOpt = new OptionButton { SizeFlagsHorizontal = SizeFlags.ExpandFill };
                // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。
                SvWbTheme.StyleOptionPopup(zoneOpt);
                for (int zi = 0; zi < DiyZh.Zones.Length; zi++) zoneOpt.AddItem(DiyZh.Zones[zi].Zh, zi);
                zoneOpt.Selected = Mathf.Clamp(cur.IntA, 0, DiyZh.Zones.Length - 1);
                zoneOpt.ItemSelected += s2 =>
                {
                    cur.IntA = Mathf.Clamp((int)s2, 0, DiyZh.Zones.Length - 1);
                    setter(cur);
                };
                box.AddChild(zoneOpt);

                var ownerOpt = new OptionButton { SizeFlagsHorizontal = SizeFlags.ExpandFill };

                // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。

                SvWbTheme.StyleOptionPopup(ownerOpt);
                for (int oi = 0; oi < DiyZh.Owners.Length; oi++) ownerOpt.AddItem(DiyZh.Owners[oi].Zh, oi);
                ownerOpt.Selected = Mathf.Clamp(cur.IntB, 0, DiyZh.Owners.Length - 1);
                ownerOpt.ItemSelected += s3 =>
                {
                    cur.IntB = Mathf.Clamp((int)s3, 0, DiyZh.Owners.Length - 1);
                    setter(cur);
                };
                box.AddChild(ownerOpt);

                var kindOpt = new OptionButton { SizeFlagsHorizontal = SizeFlags.ExpandFill };
                SvWbTheme.StyleOptionPopup(kindOpt);
                // 增加“不限卡种”选项（178 号文档 5.2）
                kindOpt.AddItem("（不限卡种）", 0);
                for (int ki = 0; ki < DiyZh.Kinds.Length; ki++) kindOpt.AddItem(DiyZh.Kinds[ki].Zh, ki + 1);

                int kIdx = DiyZh.IndexOf(DiyZh.Kinds, cur.Text);
                kindOpt.Selected = kIdx >= 0 ? kIdx + 1 : 0;
                kindOpt.ItemSelected += s4 =>
                {
                    int ki = (int)s4 - 1;
                    cur.Text = (ki >= 0 && ki < DiyZh.Kinds.Length) ? DiyZh.Kinds[ki].Key : null;
                    setter(cur);
                };
                box.AddChild(kindOpt);

                var modeOpt = new OptionButton { SizeFlagsHorizontal = SizeFlags.ExpandFill };

                // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。

                SvWbTheme.StyleOptionPopup(modeOpt);
                for (int mi = 0; mi < DiyZh.SelectModes.Length; mi++) modeOpt.AddItem(DiyZh.SelectModes[mi].Zh, mi);
                int mIdx = DiyZh.IndexOf(DiyZh.SelectModes, cur.EnumA);
                if (mIdx >= 0) modeOpt.Selected = mIdx;
                modeOpt.ItemSelected += s5 =>
                {
                    int mi = (int)s5;
                    if (mi < 0 || mi >= DiyZh.SelectModes.Length) return;
                    cur.EnumA = DiyZh.SelectModes[mi].Key;
                    setter(cur);
                };
                box.AddChild(modeOpt);
                var nb = new VBoxContainer();
                box.AddChild(nb);
                BuildNumberSlotEditor(nb, "选取数量", cur.Number, v => { cur.Number = v; setter(cur); });
                // 167 §3.4：暴露 tgt_query 的隐藏筛选能力。
                // 玩家做不出「攻击力 ≤ 3 的敌方随从」这种最基本的筛选。

                // 筛选条件（Where）
                BuildConditionSlotEditor(nb, "筛选条件 (Where)", cur.Condition,
                                         v => { cur.Condition = v; setter(cur); });

                // 常用修饰
                BuildBoolCheck(nb, "排除本卡/触发源自身", cur.FlagA, v => { cur.FlagA = v; setter(cur); });
                BuildBoolCheck(nb, "同时包含主战者", cur.FlagB, v => { cur.FlagB = v; setter(cur); });
                BuildBoolCheck(nb, "不同名卡牌 (distinct)", cur.FlagE, v => { cur.FlagE = v; setter(cur); });
                BuildBoolCheck(nb, "仅限重复卡牌", cur.FlagC, v => { cur.FlagC = v; setter(cur); });

                // 历史池
                BuildEnumCombo(nb, "取牌范围",
                    new[] { ("", "当前区域实时"), ("DestroyedThisMatch", "本局已破坏"),
                            ("DestroyedThisTurn", "本回合已破坏"), ("EnteredThisMatch", "本局已进场") },
                    cur.EnumB ?? "", v => { cur.EnumB = string.IsNullOrEmpty(v) ? null : v; setter(cur); });

                // 排序与截断
                BuildEnumCombo(nb, "排序属性",
                    new[] { ("", "不排序"), ("Attack", "攻击力"), ("Life", "生命值"),
                            ("Cost", "费用"), ("BaseCost", "基础费用") },
                    cur.EnumC ?? "", v => { cur.EnumC = string.IsNullOrEmpty(v) ? null : v; setter(cur); });
                BuildBoolCheck(nb, "从高到低排序", cur.FlagD, v => { cur.FlagD = v; setter(cur); });
                BuildIntSpin(nb, "取前 N 项(0=全部)", cur.IntC, v => { cur.IntC = v; setter(cur); });
            }
        }
        col.AddChild(box);
    }

    private static readonly string[] NumOps =
        { "num_const", "num_rand", "num_counter", "num_prop", "num_count", "num_arith" };

    private void BuildNumberSlotEditor(VBoxContainer col, string label, Block cur, Action<Block> setter)
    {
        // 槽位类型下拉框会改变子控件结构（固定数值 → 计数器 / 区域筛选 → 槽位…）。
        // Apply 现在默认不重绘检视器（防 SpinBox 丢焦点），所以槽位设值后必须
        // 显式重绘一次，否则下方的子控件还停留在旧的形态，玩家以为点了没反应。
        var structuralSetter = new Action<Block>(v => { setter(v); RedrawInspector(); });
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 3);
        var head = new Label { Text = label };
        head.AddThemeFontSizeOverride("font_size", 11);
        head.AddThemeColorOverride("font_color", new Color("6EE7B7"));
        box.AddChild(head);

        var opts = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };

        // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。

        SvWbTheme.StyleOptionPopup(opts);
        opts.AddItem("（无）");
        foreach (var o in DiyZh.NumOps) opts.AddItem(o.Zh);
        opts.Selected = cur == null ? 0 : Math.Max(0, DiyZh.IndexOf(DiyZh.NumOps, cur.Opcode) + 1);
        opts.ItemSelected += idx =>
        {
            if (idx <= 0) { structuralSetter(null); return; }
            var op = DiyZh.NumOps[(int)idx - 1].Key;
            if (cur != null && cur.Opcode == op) return;
            var made = new Block { Opcode = op };
            if (op == "num_const") made.IntA = cur?.IntA ?? 1;
            else if (op == "num_rand") { made.IntA = 2; made.IntB = 10; made.IntC = 0; }
            else if (op == "num_counter") made.Text = "pp";
            else if (op == "num_prop") made.EnumA = "Attack";
            else if (op == "num_arith")
            {
                made.EnumA = "Add";
                made.Number = new Block { Opcode = "num_const", IntA = 1 };
                made.Number2 = new Block { Opcode = "num_const", IntA = 1 };
            }
            // 179 号文档 C1：新增四种数值孔位的创建默认值。
            else if (op == "num_sum")
            {
                made.EnumA = "Attack";
                made.Target = null;
            }
            else if (op == "num_distinct") made.Target = null;
            else if (op == "num_cond")
            {
                made.Condition = new Block { Opcode = "bool_true" };
                made.Number = new Block { Opcode = "num_const", IntA = 1 };
                made.Number2 = new Block { Opcode = "num_const", IntA = 0 };
            }
            else if (op == "num_extreme")
            {
                made.EnumA = "Max";
                made.Number = new Block { Opcode = "num_const", IntA = 1 };
                made.Number2 = new Block { Opcode = "num_const", IntA = 1 };
            }
            structuralSetter(made);
        };
        box.AddChild(opts);

        if (cur != null)
        {
            if (cur.Opcode == "num_const")
                BuildInlineInt(box, "常量", cur.IntA, v => { cur.IntA = v; setter(cur); });
            else if (cur.Opcode == "num_rand")
            {
                BuildInlineInt(box, "下界", cur.IntA, v => { cur.IntA = v; setter(cur); });
                BuildInlineInt(box, "上界", cur.IntB, v => { cur.IntB = v; setter(cur); });
                BuildInlineInt(box, "变量槽", cur.IntC, v => { cur.IntC = v; setter(cur); });
            }
            else if (cur.Opcode == "num_counter")
                // 必须用 AvailableCounters()：只列 DiyZh.Counters 的话，
                // 能做「使电能+1」，却写不出「若电能 >= 5」。
                BuildEnumCombo(box, "计数器", AvailableCounters(), cur.Text ?? "pp", v => { cur.Text = v; setter(cur); });
            else if (cur.Opcode == "num_prop")
            {
                BuildEnumCombo(box, "读取属性", DiyZh.Stats, cur.EnumA ?? "Attack", v => { cur.EnumA = v; setter(cur); });
                // 167 §3.5：必须指定「读谁的属性」。
                // 玩家写「攻击力最高的随从」时永远拿到的不是他以为的那一个。
                BuildTargetSlotEditor(box, "读取谁的属性", cur.Target, v => { cur.Target = v; setter(cur); });
            }
            else if (cur.Opcode == "num_count")
            {
                // 统计目标数量同样必须指定集合。
                BuildTargetSlotEditor(box, "统计哪个集合", cur.Target, v => { cur.Target = v; setter(cur); });
            }
            else if (cur.Opcode == "num_sum")
            {
                BuildEnumCombo(box, "统计属性", DiyZh.Stats, cur.EnumA ?? "Attack", v => { cur.EnumA = v; setter(cur); });
                BuildTargetSlotEditor(box, "统计哪个集合", cur.Target, v => { cur.Target = v; setter(cur); });
            }
            else if (cur.Opcode == "num_distinct")
                BuildTargetSlotEditor(box, "统计哪个集合（按卡名去重）", cur.Target, v => { cur.Target = v; setter(cur); });
            else if (cur.Opcode == "num_cond")
            {
                var cbx = new VBoxContainer(); box.AddChild(cbx);
                BuildConditionSlotEditor(cbx, "条件", cur.Condition, v => { cur.Condition = v; setter(cur); });
                var tbx = new VBoxContainer(); box.AddChild(tbx);
                BuildNumberSlotEditor(tbx, "满足时取", cur.Number, v => { cur.Number = v; setter(cur); });
                var fbx = new VBoxContainer(); box.AddChild(fbx);
                BuildNumberSlotEditor(fbx, "否则取", cur.Number2, v => { cur.Number2 = v; setter(cur); });
            }
            else if (cur.Opcode == "num_extreme")
            {
                var exOpt = new OptionButton { SizeFlagsHorizontal = SizeFlags.ExpandFill };
                SvWbTheme.StyleOptionPopup(exOpt);
                exOpt.AddItem("取最大值", 0);
                exOpt.AddItem("取最小值", 1);
                exOpt.Selected = (cur.EnumA ?? "Max") == "Min" ? 1 : 0;
                exOpt.ItemSelected += s7 =>
                {
                    cur.EnumA = (int)s7 == 1 ? "Min" : "Max";
                    setter(cur);
                };
                box.AddChild(exOpt);
                var a1 = new VBoxContainer(); box.AddChild(a1);
                BuildNumberSlotEditor(a1, "值 A", cur.Number, v => { cur.Number = v; setter(cur); });
                var a2 = new VBoxContainer(); box.AddChild(a2);
                BuildNumberSlotEditor(a2, "值 B", cur.Number2, v => { cur.Number2 = v; setter(cur); });
            }
            else if (cur.Opcode == "num_arith")
            {
                BuildEnumCombo(box, "运算符", DiyZh.ArithOps, cur.EnumA ?? "Add", v => { cur.EnumA = v; setter(cur); });
                var n1 = new VBoxContainer(); box.AddChild(n1);
                BuildNumberSlotEditor(n1, "左值", cur.Number, v => { cur.Number = v; setter(cur); });
                var n2 = new VBoxContainer(); box.AddChild(n2);
                BuildNumberSlotEditor(n2, "右值", cur.Number2, v => { cur.Number2 = v; setter(cur); });
            }
        }
        col.AddChild(box);
    }

    private static readonly string[] CondOps =
        { "bool_compare", "bool_exists", "bool_has_kw", "bool_has_trait",
          "bool_has_clan", "bool_has_state", "bool_and", "bool_or", "bool_not" };

    private void BuildConditionSlotEditor(VBoxContainer col, string label, Block cur, Action<Block> setter)
    {
        // 槽位类型下拉框会改变子控件结构（固定数值 → 计数器 / 区域筛选 → 槽位…）。
        // Apply 现在默认不重绘检视器（防 SpinBox 丢焦点），所以槽位设值后必须
        // 显式重绘一次，否则下方的子控件还停留在旧的形态，玩家以为点了没反应。
        var structuralSetter = new Action<Block>(v => { setter(v); RedrawInspector(); });
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 3);
        var head = new Label { Text = label };
        head.AddThemeFontSizeOverride("font_size", 11);
        head.AddThemeColorOverride("font_color", new Color("C4B5FD"));
        box.AddChild(head);

        var opts = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };

        // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。

        SvWbTheme.StyleOptionPopup(opts);
        opts.AddItem("（无条件）");
        foreach (var o in DiyZh.CondOps) opts.AddItem(o.Zh);
        opts.Selected = cur == null ? 0 : Math.Max(0, DiyZh.IndexOf(DiyZh.CondOps, cur.Opcode) + 1);
        opts.ItemSelected += idx =>
        {
            if (idx <= 0) { structuralSetter(null); return; }
            var op = DiyZh.CondOps[(int)idx - 1].Key;
            if (cur != null && cur.Opcode == op) return;
            var made = new Block { Opcode = op };
            if (op == "bool_compare")
            {
                made.EnumA = "Ge";
                made.Number = new Block { Opcode = "num_const", IntA = 1 };
                made.Number2 = new Block { Opcode = "num_const", IntA = 1 };
            }
            else if (op == "bool_has_kw") made.Text = "ward";
            else if (op == "bool_has_trait")
            {
                // 兵种数据全是中文，写死 "Fairy" 会让下拉框空白、卡面印英文、
                // 而且实战永远匹配不到兵种为「妖精」的随从。
                var ts = AvailableTraits();
                made.Text = ts.Length > 0 ? ts[0].Key : "妖精";
            }
            else if (op == "bool_has_clan")
            {
                // 同 bool_has_trait：职业名也来自卡池数据，写死会让自定义职业池选不到。
                var cs = AvailableClans();
                made.Text = cs.Length > 0 ? cs[0].Key : "中立";
            }
            // 编译器读的是 EnumA（DiyBlockCompiler.CompileCond），不是 Text。
            // 早先写进 Text 会让积木端拼出的条件全落进默认的 Damaged。
            else if (op == "bool_has_state") made.EnumA = "Evolved";
            else if (op == "bool_and" || op == "bool_or") made.Stacks = new List<Block>();
            else if (op == "bool_not") made.Condition = new Block { Opcode = "bool_true" };
            structuralSetter(made);
        };
        box.AddChild(opts);

        if (cur != null)
        {
            if (cur.Opcode == "bool_compare")
            {
                // 比较符也是手填英文 Ge/Le 的重灾区，换中文下拉。
                var cmpOpt = new OptionButton { SizeFlagsHorizontal = SizeFlags.ExpandFill };
                // OptionButton 默认 FitToLongestItem=true，长条目会把整栏撑破屏幕右缘。
                SvWbTheme.StyleOptionPopup(cmpOpt);
                for (int ci = 0; ci < DiyZh.Compares.Length; ci++) cmpOpt.AddItem(DiyZh.Compares[ci].Zh, ci);
                int cIdx = DiyZh.IndexOf(DiyZh.Compares, cur.EnumA);
                if (cIdx >= 0) cmpOpt.Selected = cIdx;
                cmpOpt.ItemSelected += s6 =>
                {
                    int ci = (int)s6;
                    if (ci < 0 || ci >= DiyZh.Compares.Length) return;
                    cur.EnumA = DiyZh.Compares[ci].Key;
                    setter(cur);
                };
                box.AddChild(cmpOpt);
                var n1 = new VBoxContainer(); box.AddChild(n1);
                BuildNumberSlotEditor(n1, "左值", cur.Number, v => { cur.Number = v; setter(cur); });
                var n2 = new VBoxContainer(); box.AddChild(n2);
                BuildNumberSlotEditor(n2, "右值", cur.Number2, v => { cur.Number2 = v; setter(cur); });
            }
            // 四种「拥有 X」条件字段位置各不相同，不能共用一个手填框：
            //   bool_has_state 读 **EnumA**（写 Text 会静默落进默认 Damaged）。
            else if (cur.Opcode == "bool_has_kw")
                BuildEnumCombo(box, "关键词", DiyZh.Keywords, cur.Text ?? "ward", v => { cur.Text = v; setter(cur); });
            else if (cur.Opcode == "bool_has_state")
                BuildEnumCombo(box, "状态", DiyZh.States, cur.EnumA ?? "Evolved", v => { cur.EnumA = v; setter(cur); });
            else if (cur.Opcode == "bool_has_trait")
                // 兵种走下拉，不让玩家手敲：写错一个字母就是「永远不成立」，
                // 而界面上看不出任何异常。
                BuildEnumCombo(box, "兵种", AvailableTraits(), cur.Text ?? "", v => { cur.Text = v; setter(cur); });
            else if (cur.Opcode == "bool_has_clan")
                BuildEnumCombo(box, "职业", AvailableClans(), cur.Text ?? "", v => { cur.Text = v; setter(cur); });
            // 179 号文档 C1：这两项在 DiyZh.CondOps 里已加了下拉入口，
            // 但检视器缺 UI —— 玩家选中后下方一片空白，等于点了没反应。
            else if (cur.Opcode == "bool_has_card_name")
            {
                BuildCardIdPicker(box, "匹配卡牌（卡号）", cur.IntA,
                    (id, nm) => { cur.IntA = id; cur.Text = nm; setter(cur); });
                var cb2 = new VBoxContainer(); box.AddChild(cb2);
                BuildTargetSlotEditor(cb2, "或是与谁同名", cur.Target,
                    v => { cur.Target = v; setter(cur); });
            }
            else if (cur.Opcode == "bool_has_pack")
                BuildInlineText(box, "卡包 ID（多个用 | 分隔）", cur.Text ?? "",
                    v => { cur.Text = v; setter(cur); });
            else if (cur.Opcode == "bool_not")
            {
                var nb = new VBoxContainer(); box.AddChild(nb);
                BuildConditionSlotEditor(nb, "内层条件", cur.Condition, v => { cur.Condition = v; setter(cur); });
            }
            else if (cur.Opcode == "bool_and" || cur.Opcode == "bool_or")
            {
                // 已加的子条件必须渲染出来，否则点了「+ 添加子条件」列表是个黑盒 ——
                // 玩家看不到自己加了什么，也删不掉。
                cur.Stacks ??= new List<Block>();
                for (int si = 0; si < cur.Stacks.Count; si++)
                {
                    var rowBox = new HBoxContainer();
                    rowBox.AddThemeConstantOverride("separation", 4);
                    var inner = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
                    rowBox.AddChild(inner);
                    // C# 的 for 索引变量在所有迭代间共享同一个位置，
                    // idx < Count 恒为 false —— 子条件怎么改都会弹回原样。
                    int siLocal = si;
                    BuildConditionSlotEditor(inner, "子条件 " + (siLocal + 1), cur.Stacks[siLocal],
                                             v => { if (siLocal < cur.Stacks.Count) { cur.Stacks[siLocal] = v; structuralSetter(cur); } });
                    int idx = siLocal;
                    var del = new Button { Text = "✕", CustomMinimumSize = new Vector2(26, 26) };
                    SvWbTheme.StyleButton(del, customAccent: SvWbTheme.StatusDanger);
                    del.Pressed += () =>
                    {
                        if (idx < cur.Stacks.Count) cur.Stacks.RemoveAt(idx);
                        // 删掉一条子条件改变了列表结构，必须重绘才看得到。
                        structuralSetter(cur);
                    };
                    rowBox.AddChild(del);
                    box.AddChild(rowBox);
                }

                var add = new Button { Text = "+ 添加子条件", CustomMinimumSize = new Vector2(0, 24) };
                SvWbTheme.StyleButton(add);
                add.Pressed += () =>
                {
                    cur.Stacks ??= new List<Block>();
                    cur.Stacks.Add(new Block { Opcode = "bool_true" });
                    // 新增一条子条件同样改变结构。
                    structuralSetter(cur);
                };
                box.AddChild(add);
            }
            else if (cur.Opcode == "bool_exists")
            {
                // 167 §3.5：bool_exists 原本一个孔位都没有，
                // 「至少存在 N 个 X」根本做不出来。
                BuildTargetSlotEditor(box, "存在的目标集合", cur.Target, v => { cur.Target = v; setter(cur); });
                var nb = new VBoxContainer(); box.AddChild(nb);
                BuildNumberSlotEditor(nb, "至少有几个", cur.Number, v => { cur.Number = v; setter(cur); });
            }
        }
        col.AddChild(box);
    }

    private void BuildReadOnly(CardBlockWorkspace ws)
    {
        if (ws.DeckModBlocks != null)
            foreach (var b in ws.DeckModBlocks) AddChild(BlockLeaf(b, 0));
        if (ws.Keywords != null && ws.Keywords.Count > 0)
            AddChild(BlockBox(BlockShape.Pill, "关键词：" + string.Join("、", ws.Keywords), null));
        if (ws.Hats != null)
            foreach (var h in ws.Hats) AddChild(BlockLeaf(h, 0));
    }

    private Control BlockLeaf(Block blk, int depth)
    {
        if (blk == null) return new Control();
        var wrap = new VBoxContainer();
        wrap.AddThemeConstantOverride("separation", 4);
        wrap.AddChild(BlockBox(blk.Shape, BuildLabel(blk), null, depth));
        foreach (var inner in blk.Stacks ?? new List<Block>()) wrap.AddChild(BlockLeaf(inner, depth + 1));
        foreach (var inner in blk.ElseStacks ?? new List<Block>()) wrap.AddChild(BlockLeaf(inner, depth + 1));
        if (blk.Branches != null)
            foreach (var inner in blk.Branches)
                if (inner != null)
                    foreach (var b in inner) wrap.AddChild(BlockLeaf(b, depth + 1));
        return wrap;
    }

    /// 目标的中文速写：让画布上每颗积木都能看清「打谁」。
    private static string DescribeTargetShort(Block t)
    {
        if (t == null) return "（未指定）";
        switch (t.Opcode)
        {
            case "tgt_slot":
                return t.Text switch
                {
                    "$self" => "本卡",
                    "$selected" => "已选目标",
                    "$created" => "刚生成的",
                    "$trigger" => "触发者",
                    "$opposing" => "对阵者",
                    _ => t.Text ?? "槽位",
                };
            case "tgt_leader":
                return t.EnumA == "Opponent" ? "敌方主战者"
                     : t.EnumA == "Any" ? "双方主战者" : "我方主战者";
            case "tgt_query":
            {
                // 编译器里 IntA = ZoneCode(区域)、IntB = OwnerCode(归属)，
                // 早先这里写反了：「敌方战场」在标签上会显示成「我方手牌」。
                string zone = t.IntA switch
                {
                    0 => "战场", 1 => "手牌", 2 => "牌组", 3 => "墓场",
                    // 序号必须与 DiyBlockModel.ZoneCode 一致：
                    // 早先 5/7 写反，选「主战者」画布显示「额外区」，反之亦然。
                    4 => "放逐区", 5 => "主战者", 6 => "纹章区", 7 => "额外区",
                    8 => "当前卡池", 9 => "全部卡池",
                    _ => "区域",
                };
                string owner = t.IntB switch
                {
                    0 => "我方", 1 => "敌方", 2 => "双方", _ => "",
                };
                string mode = t.EnumA switch
                {
                    "Choose" => "手选", "Random" => "随机",
                    "First" => "第一个", "All" => "全部", _ => "全部",
                };
                string kind = string.IsNullOrEmpty(t.Text) ? ""
                    : t.Text == "Follower" ? "随从"
                    : t.Text == "Spell" ? "法术"
                    : t.Text == "Amulet" ? "护符" : t.Text;
                return owner + zone + "·" + mode + (kind.Length > 0 ? "·" + kind : "");
            }
            default:
                return "目标";
        }
    }

    /// 计数器中文名的静态翻译钩子。
    private static ChineseCardPrinter _counterPrinter;

    /// 计数器中文名：先查静态表，再查 Glossary，都不认识就原样返回内码。
    private static string CounterZhOf(string raw)
    {
        string key = string.IsNullOrWhiteSpace(raw) ? "pp" : raw;
        foreach (var (k, zh) in DiyZh.Counters)
            if (string.Equals(k, key, StringComparison.Ordinal)) return zh;
        return _counterPrinter != null ? _counterPrinter.CounterZh(key) : key;
    }

    private static string NumText(Block numBlk, int fallback = 1)
    {
        if (numBlk == null) return fallback.ToString();
        return numBlk.Opcode switch
        {
            "num_const" => numBlk.IntA.ToString(),
            // 自定义计数器（sword_intent）的中文名只在 Glossary 里，
            // 静态表查不到 —— 必须落到印刷器（181 号文档 5）。
            "num_counter" => "【" + CounterZhOf(numBlk.Text) + "】",
            "num_count" => "统计数量",
            "num_prop" => (numBlk.EnumA ?? "属性"),
            "num_rand" => "随机" + numBlk.IntA + "~" + numBlk.IntB,
            "num_arith" => "(" + (numBlk.EnumA ?? "+") + ")",
            // 180 号文档 D8：这四种数值块的画布文案，缺了会在积木上显示英文 opcode。
            "num_sum" => "属性总和(" + (numBlk.EnumA ?? "Attack") + ")",
            "num_distinct" => "不同名数量",
            "num_cond" => "条件取值",
            "num_extreme" => (numBlk.EnumA == "Min" ? "最小值" : "最大值"),
            _ => string.IsNullOrEmpty(numBlk.Opcode) ? fallback.ToString() : numBlk.Opcode,
        };
    }

    private static string BuildLabel(Block blk)
    {
        if (blk == null) return "";
        string op = blk.Opcode ?? "";
        switch (op)
        {
            case "hat_self_event": return "当本卡" + DiyZh.Zh(DiyZh.Events, blk.Text) + "";
            case "hat_watch_event": return "每当【" + DescribeTargetShort(blk.Target) + "】" + DiyZh.Zh(DiyZh.Events, blk.Text) + "";
            case "hat_passive": return "常驻光环";
            case "c_if_else": return "如果满足条件，则…否则…";
            case "c_repeat": return "重复 " + NumText(blk.Number, 2) + " 次";
            case "c_repeat_until": return "重复直到条件成立";
            case "act_mark_victory": return "将牌组底设为【胜利卡】";
            case "c_for_each": return "对每个目标";
            case "c_mode": return "模式抉择（选 " + NumText(blk.Number, blk.IntA) + " 个）";
            case "act_damage": return "对【" + DescribeTargetShort(blk.Target) + "】造成【" + NumText(blk.Number, 2) + "】点伤害";
            case "act_split_damage": return "向【" + DescribeTargetShort(blk.Target) + "】分配【" + NumText(blk.Number, 2) + "】点伤害";
            case "act_restore": return "为【" + DescribeTargetShort(blk.Target) + "】回复【" + NumText(blk.Number, 2) + "】点生命";
            case "act_full_restore": return "完全回复生命";
            case "act_draw": return "抽取 " + NumText(blk.Number, 1) + " 张牌";
            case "act_summon": return "召唤 " + FormatCardTitle(blk.IntB, blk.Text);
            case "act_add_hand": return "生成 " + FormatCardTitle(blk.IntB, blk.Text) + " 加入手牌";
            case "act_destroy": return "破坏【" + DescribeTargetShort(blk.Target) + "】";
            case "act_banish": return "使【" + DescribeTargetShort(blk.Target) + "】消失";
            case "act_bounce": return "将【" + DescribeTargetShort(blk.Target) + "】返回手牌";
            case "act_return_deck": return "将目标洗回牌组";
            case "act_discard": return "舍弃手牌";
            case "act_silence": return "沉默目标";
            case "act_buff": return "使【" + DescribeTargetShort(blk.Target) + "】获得【" + NumText(blk.Number, 1) + "/" + NumText(blk.Number2, 1) + "】";
            case "act_set_stats": return "设定攻防为 " + NumText(blk.Number, 1) + "/" + NumText(blk.Number2, 1);
            case "act_swap_stats": return "交换攻防";
            case "act_mod_cost": return "使【" + DescribeTargetShort(blk.Target) + "】的费用【增减】【" + NumText(blk.Number, 1) + "】";
            case "act_grant_kw": return "给予【" + DescribeTargetShort(blk.Target) + "】【" + DiyZh.Zh(DiyZh.Keywords, blk.Text) + "】";
            case "act_remove_kw": return "移除【" + DescribeTargetShort(blk.Target) + "】的【" + DiyZh.Zh(DiyZh.Keywords, blk.Text) + "】";
            case "act_evolve": return "使目标进化";
            case "act_super_evolve": return "使目标超进化";
            case "act_reveal": return "公开手牌";
            case "act_mod_counter":
            {
                // 完整摘要：作用对象 + 计数器 + 操作 + 数值。
                // 只写「修改计数器【pp】」的话，玩家在画布上看不出这是加还是减、加几点。
                string who = blk.Target != null ? DescribeTargetShort(blk.Target) : "我方主战者";
                // 先查静态表，再查印刷器（= Glossary）：自定义计数器
                // 【sword_intent】增加1」（181 号文档 5）。
                string ctrZh = CounterZhOf(blk.Text);
                string ctrOp = blk.EnumA == "Set" ? "设为" : blk.EnumA == "Fill" ? "回满" : (blk.FlagA ? "减少" : "增加");
                string ctrNum = blk.EnumA == "Fill" ? "" : NumText(blk.Number, 1);
                return "使【" + who + "】的【" + ctrZh + "】" + ctrOp + ctrNum;
            }
            case "act_gain_crest":
                // 纹章是独立合成实体，编译时 CardId 恒为 0（靠卡名存），
                // 只看 IntB 会永远显示 #?。
                return "获得纹章【" + (!string.IsNullOrEmpty(blk.Text) ? blk.Text
                       : (blk.IntB == 0 ? "本卡纹章" : "#" + blk.IntB)) + "】";
            case "act_copy": return "复制目标";
            case "act_discover": return "从卡池发现";
            case "act_reanimate": return "亡者召还";
            case "act_transform": return "使目标变身为 " + FormatCardTitle(blk.IntB, blk.Text);
            case "act_replace_deck": return "替换整副牌组";
            case "act_damage_aura": return "护盾光环：使【" + DescribeTargetShort(blk.Target) + "】" + DiyZh.Zh(DiyZh.DamageAuraKinds, blk.EnumA) + "【" + NumText(blk.Number, 3) + "】";
            case "act_grant_entity_ability": return "赋予目标一段能力";
            case "act_grant_ability": return "赋予常驻能力";
            case "act_invoke": return "复刻发动时机能力";
            case "act_deck_mod":
            {
                // 画出具体规则，而不是干瘪的一行「构筑规则修正」——
                // 玩家在一屏里分不清三张同名的构筑修正积木各改了什么。
                string sign = blk.IntA >= 0 ? "+" : "";
                string detail = (blk.Text ?? "size") switch
                {
                    "size" => "牌组容量 " + sign + blk.IntA,
                    "leader_life" => "主战者生命 " + sign + blk.IntA,
                    "hand" => "起手牌数 " + sign + blk.IntA,
                    "ep" => "初始EP " + sign + blk.IntA,
                    "sep" => "初始SEP " + sign + blk.IntA,
                    "self_copy" => "本卡上限设为 " + blk.IntA + " 张",
                    "allow_clan_fixed" => "允许投入【" + (blk.CardNameA ?? "?") + "】职业卡",
                    "allow_clan_choose" => "允许任选 " + blk.IntA + " 个额外职业",
                    _ => "构筑规则修正",
                };
                return "★ 构筑修正：" + detail + (blk.FlagA ? "（按张数叠加）" : "");
            }
            case "act_move_to_board": return "移动到战场";
            case "act_select": return "显式选择目标";
            default: return string.IsNullOrEmpty(op) ? "(空积木)" : op;
        }
    }

    private static Control BlockBox(BlockShape shape, string text, string pill, int depth = 0)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 6);

        var margin = new MarginContainer();
        margin.AddThemeConstantOverride("margin_left", 8 + depth * 12);
        margin.AddThemeConstantOverride("margin_right", 8);
        margin.AddThemeConstantOverride("margin_top", shape == BlockShape.Pill ? 3 : 6);
        margin.AddThemeConstantOverride("margin_bottom", shape == BlockShape.Pill ? 3 : 6);

        var box = new PanelContainer();
        box.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            ShapeColor(shape), new Color(1, 1, 1, 0.28f), 6, 1, 4));
        margin.AddChild(box);

        var lbl = new Label { Text = text, AutowrapMode = TextServer.AutowrapMode.WordSmart };
        lbl.AddThemeFontSizeOverride("font_size", shape == BlockShape.Pill ? 11 : 12);
        lbl.AddThemeColorOverride("font_color", Colors.White);
        box.AddChild(lbl);

        if (!string.IsNullOrEmpty(pill))
        {
            var p = new Label { Text = pill };
            p.AddThemeFontSizeOverride("font_size", 10);
            p.AddThemeColorOverride("font_color", new Color("FEF08A"));
            box.AddChild(p);
        }

        row.AddChild(margin);
        return row;
    }

    /// 该关键词是否带数值参数。
    /// 带参的（1回合可攻击N次 / 受到伤害上限N / 受到伤害+N）必须露出数值孔位，
    private static bool IsParameterizedKw(string kw)
        => kw is "max_attacks_per_turn" or "damage_cap" or "damage_taken_bonus";
}
```

### `src/Ui/Diy/DefineEntryDialog.cs`

```csharp
using System;
using Godot;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Diy;

/// 注册自定义词条的小窗（兵种 / 计数器 / 职业）。
public partial class DefineEntryDialog : Control
{
    public event Action<string, string, string, int, int> OnDefined;
    // kind, nameEng, nameChs, min, max

    private OptionButton _kindPicker;
    private LineEdit _engEdit;
    private LineEdit _chsEdit;
    private SpinBox _minSpin;
    private SpinBox _maxSpin;
    private Label _status;

    public void Setup()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;
        ZIndex = 95;

        var dim = new ColorRect { Color = new Color(0, 0, 0, 0.72f) };
        dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(dim);

        var panel = new PanelContainer();
        AddChild(panel);
        panel.SetAnchorsPreset(LayoutPreset.TopLeft);
        SvWbTheme.KeepCentered(this, panel, new Vector2(520, 380));
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, new Color("D4AF37"), 12, 2, 16));

        var v = new VBoxContainer();
        v.AddThemeConstantOverride("separation", 10);
        panel.AddChild(v);

        var title = new Label { Text = "➕ 注册自定义词条" };
        title.AddThemeFontSizeOverride("font_size", 20);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        v.AddChild(title);

        var hint = new Label
        {
            Text = "兵种 / 计数器 / 职业 都由 GameSchema 统一发号，注册后立即可在所有端使用。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        v.AddChild(hint);

        _kindPicker = new OptionButton { CustomMinimumSize = new Vector2(200, 34) };
        _kindPicker.AddItem("兵种 Trait", 0);
        _kindPicker.AddItem("计数器 Counter", 1);
        _kindPicker.AddItem("职业 Clan", 2);
        SvWbTheme.StyleButton(_kindPicker);
        SvWbTheme.StyleOptionPopup(_kindPicker);
        v.AddChild(Field("类别", _kindPicker));

        // 恢复「英文内部 ID + 中文显示名」双输入框（180 号文档 D11）。
        // 中文名只用于卡面与界面渲染（如 剑意）。
        _engEdit = new LineEdit { CustomMinimumSize = new Vector2(260, 34),
                                  PlaceholderText = "英文 ID，如 sword_intent（可留空）" };
        v.AddChild(Field("英文 ID", _engEdit));

        _chsEdit = new LineEdit { CustomMinimumSize = new Vector2(260, 34),
                                  PlaceholderText = "显示名，如 剑意" };
        v.AddChild(Field("显示名", _chsEdit));

        _minSpin = new SpinBox { MinValue = 0, MaxValue = 999, Value = 0,
                                 CustomMinimumSize = new Vector2(120, 34) };
        v.AddChild(Field("最小值（仅计数器）", _minSpin));

        _maxSpin = new SpinBox { MinValue = 0, MaxValue = 999, Value = 10,
                                 CustomMinimumSize = new Vector2(120, 34) };
        v.AddChild(Field("最大值（仅计数器）", _maxSpin));

        _status = new Label { Text = "" };
        _status.AddThemeFontSizeOverride("font_size", 11);
        _status.AddThemeColorOverride("font_color", SvWbTheme.StatusDanger);
        v.AddChild(_status);

        var btnRow = new HBoxContainer();
        btnRow.AddThemeConstantOverride("separation", 12);
        v.AddChild(btnRow);

        var ok = new Button { Text = "✔ 注册", CustomMinimumSize = new Vector2(160, 40) };
        SvWbTheme.StyleButton(ok, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        ok.Pressed += OnConfirm;
        btnRow.AddChild(ok);

        var cancel = new Button { Text = "取消", CustomMinimumSize = new Vector2(120, 40) };
        SvWbTheme.StyleButton(cancel);
        cancel.Pressed += QueueFree;
        btnRow.AddChild(cancel);
    }

    private static Control Field(string label, Control editor)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);

        var a = new Label { Text = label, CustomMinimumSize = new Vector2(150, 0) };
        a.AddThemeFontSizeOverride("font_size", 12);
        a.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        row.AddChild(a);

        row.AddChild(editor);
        return row;
    }

    private void OnConfirm()
    {
        string eng = (_engEdit?.Text ?? "").Trim();
        string chs = (_chsEdit?.Text ?? "").Trim();

        // 英文 ID 留空时退回显示名 —— 中文标识符 PyAST 词法器也支持，
        // 只是脚本里写起来不方便，所以不强制。
        if (string.IsNullOrEmpty(eng)) eng = chs;
        if (string.IsNullOrEmpty(chs)) chs = eng;

        if (string.IsNullOrEmpty(eng)) { _status.Text = "名称不能为空"; return; }

        string kind = _kindPicker?.Selected switch
        {
            1 => "counter",
            2 => "clan",
            _ => "trait",
        };

        int min = _minSpin != null ? (int)_minSpin.Value : 0;
        int max = _maxSpin != null ? (int)_maxSpin.Value : 10;

        OnDefined?.Invoke(kind, eng, chs, min, max);
        QueueFree();
    }
}
```

### `src/Ui/Diy/DiyWorkshopView.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Diy;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui.Diy;

/// DIY 四端造卡工坊主界面。
public partial class DiyWorkshopView : Control
{
    public event Action OnBackToDecks;

    private GameSessionStore _store;
    private DiyWorkshopController _ctrl;

    private DiyEndpointKind _active = DiyEndpointKind.Script;
    private CardVisualWidget _cardPreview;
    private RichTextLabel _chinesePreview;
    private RichTextLabel _astLabel;
    private Label _statusLabel;
    private VBoxContainer _endpointHost;
    /// AAD 会话（跨页签切换保留上下文）。
    private ShadowverseFan.Ui.Bridge.AadSessionController _aadSession;
    /// 当前 AAD 面板实例（用于避免 OnCardUpdated 把它销毁重建）。
    private AadAssistantPanel _aadPanel;
    private bool _aadInitialized;
    /// 积木工作台实例。复用而非每次重建：它内部保存着当前能力域与选中积木。
    private BlockTreeEditorWidget _blockEditor;
    private AstCodeEdit _astJsonEdit;
    private OptionButton _packPicker;
    private OptionButton _loadPicker;
    private List<ShadowverseFan.KernelV3.Ast.CardDef> _activePoolCardList = new();
    private Control _hover;

    // 表单端可编辑控件（每次切到表单页签重建）
    private LineEdit _formNameEdit;
    private LineEdit _formNameEngEdit;
    private SpinBox _formCostSpin;
    private SpinBox _formAtkSpin;
    private SpinBox _formLifeSpin;
    private CheckBox _formTokenCheck;
    private OptionButton _formKindPicker;
    private OptionButton _formClanPicker;
    private LineEdit _formTraitsEdit;
    private LineEdit _formKeywordsEdit;

    // 英文端可编辑控件
    private LineEdit _engNameEdit;
    private LineEdit _engTraitsEdit;
    private AstCodeEdit _engTextEdit;

    public void Boot(GameSessionStore store)
    {
        _store = store;
        _ctrl = new DiyWorkshopController(store);
        _ctrl.OnCardUpdated += RefreshAll;
        BuildUi();
        RefreshAll();
    }

    /// 直接打开某张卡进行编辑（供「卡包 / 卡池管理」跳转过来）。
    public void BootForCard(GameSessionStore store, ShadowverseFan.KernelV3.Ast.CardDef card)
    {
        Boot(store);
        if (card == null) return;
        _ctrl.LoadExistingCard(card);
        RefreshAll();
    }

    private void BuildUi()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);

        var root = new VBoxContainer();
        root.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        root.AddThemeConstantOverride("separation", 0);
        AddChild(root);

        root.AddChild(BuildTopBar());

        var body = new HBoxContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        body.AddThemeConstantOverride("separation", 8);
        root.AddChild(body);

        body.AddChild(BuildLeftPane());
        body.AddChild(BuildRightPane());
    }

    private Control BuildTopBar()
    {
        var bar = new PanelContainer { CustomMinimumSize = new Vector2(0, 52) };
        bar.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.BorderSubtle, 0, 0, 4));

        // 外层 MarginContainer 保证最右侧按钮离窗口右缘始终有 16px 安全距离，
        // 否则「保存进卡包」会被前面几个控件的固有宽度顶出屏幕。
        var margin = new MarginContainer();
        margin.AddThemeConstantOverride("margin_left", 16);
        margin.AddThemeConstantOverride("margin_right", 16);
        margin.AddThemeConstantOverride("margin_top", 4);
        margin.AddThemeConstantOverride("margin_bottom", 4);
        bar.AddChild(margin);

        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 8);
        margin.AddChild(row);

        var back = new Button { Text = "← 返回牌组一览" };
        SvWbTheme.StyleButton(back);
        back.Pressed += () => OnBackToDecks?.Invoke();
        row.AddChild(back);

        var title = new Label { Text = "🛠 DIY 造卡工坊", VerticalAlignment = VerticalAlignment.Center };
        title.AddThemeFontSizeOverride("font_size", 18);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        row.AddChild(title);

        // 当前卡池选择器（165 专题二断链 D）。
        // 卡名对照都必须在造卡时拿得到，否则造出的卡在自己的池子里编译不过。
        // 没有这个下拉框，BindPool 会永远停在默认卡池。
        var poolPicker = new OptionButton { CustomMinimumSize = new Vector2(150, 32) };
        SvWbTheme.StyleButton(poolPicker);
        SvWbTheme.StyleOptionPopup(poolPicker);
        var poolIds = _store.PoolConfigs.Keys.OrderBy(x => x, StringComparer.Ordinal).ToList();
        for (int pi = 0; pi < poolIds.Count; pi++)
        {
            var pcfg = _store.PoolConfigs[poolIds[pi]];
            poolPicker.AddItem("卡池: " + (string.IsNullOrWhiteSpace(pcfg.Name) ? poolIds[pi] : pcfg.Name), pi);
        }
        int activeIdx = poolIds.IndexOf(_ctrl.ActivePoolId);
        if (activeIdx >= 0) poolPicker.Select(activeIdx);
        poolPicker.ItemSelected += idx =>
        {
            int k = (int)idx;
            if (k < 0 || k >= poolIds.Count) return;
            _ctrl.BindPool(poolIds[k]);
            // 卡池换了，目标卡包与可加载卡牌都必须跟着换 ——
            // 断链 4：切换卡池后积木端必须重建。
            // 但换卡池时那棵旧树的词条是旧卡池的，必须主动弃掉。
            if (_blockEditor != null && IsInstanceValid(_blockEditor))
            {
                _blockEditor.QueueFree();
                _blockEditor = null;
            }
            FillPackPicker();
            FillLoadPicker();
            RefreshAll();
        };
        row.AddChild(poolPicker);

        // 从当前卡池导入一张真卡，看它的四端投影。
        // 提升为成员：切换卡池后要能重填，否则列表还停在旧池子的卡上。
        _loadPicker = new OptionButton { CustomMinimumSize = new Vector2(180, 32) };
        SvWbTheme.StyleButton(_loadPicker);
        SvWbTheme.StyleOptionPopup(_loadPicker);
        FillLoadPicker();
        _loadPicker.ItemSelected += idx =>
        {
            int k = (int)idx;
            if (k <= 0 || k - 1 >= _activePoolCardList.Count) return;
            _ctrl.LoadExistingCard(_activePoolCardList[k - 1]);
            // 换了一张卡：工作台必须按新模型重建。
            // RefreshEndpoint 现在会复用实例（保住选中态），所以这里先主动弃掉它。
            if (_blockEditor != null && IsInstanceValid(_blockEditor))
            {
                _blockEditor.QueueFree();
                _blockEditor = null;
            }
            RefreshAll();
            if (_statusLabel != null) _statusLabel.Text = _ctrl.LastStatusMessage;
        };
        row.AddChild(_loadPicker);

        var defineBtn = new Button { Text = "➕ 注册词条", CustomMinimumSize = new Vector2(120, 32) };
        SvWbTheme.StyleButton(defineBtn, isPrimary: true, customAccent: SvWbTheme.AccentPurple);
        defineBtn.Pressed += ShowDefineDialog;
        row.AddChild(defineBtn);

        row.AddChild(new Control { SizeFlagsHorizontal = SizeFlags.ExpandFill });

        var packLbl = new Label { Text = "目标卡包:" };
        packLbl.AddThemeFontSizeOverride("font_size", 12);
        packLbl.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        row.AddChild(packLbl);

        _packPicker = new OptionButton { CustomMinimumSize = new Vector2(130, 32) };
        SvWbTheme.StyleButton(_packPicker);
        SvWbTheme.StyleOptionPopup(_packPicker);
        FillPackPicker();
        row.AddChild(_packPicker);

        var saveBtn = new Button { Text = "💾 保存进卡包", CustomMinimumSize = new Vector2(130, 32) };
        SvWbTheme.StyleButton(saveBtn, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        saveBtn.Pressed += OnSave;
        row.AddChild(saveBtn);

        return bar;
    }


    // ---------------------------------------------------------------- 立绘上传（126 专题三）

    /// 立绘上传按钮组：进化前 / 进化后 / 异画 I / 异画 I 进化后。
    private Control BuildArtUploadBar()
    {
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 4);

        var head = new Label { Text = "卡面立绘" };
        head.AddThemeFontSizeOverride("font_size", 12);
        head.AddThemeColorOverride("font_color", new Color("FDE68A"));
        box.AddChild(head);

        var flow = new HFlowContainer();
        flow.AddThemeConstantOverride("h_separation", 6);
        flow.AddThemeConstantOverride("v_separation", 4);
        AddArtUploadBtn(flow, "🖼 上传进化前", "");
        AddArtUploadBtn(flow, "🔥 上传进化后", "_e");
        AddArtUploadBtn(flow, "🎨 上传异画", "_3");
        AddArtUploadBtn(flow, "✨ 上传异画进化", "_4");
        box.AddChild(flow);

        return box;
    }

    private void AddArtUploadBtn(Control host, string label, string suffix)
    {
        var btn = new Button { Text = label, CustomMinimumSize = new Vector2(0, 28) };
        SvWbTheme.StyleButton(btn);
        btn.Pressed += () => OpenImageFileDialog(suffix);
        host.AddChild(btn);
    }

    private void OpenImageFileDialog(string suffix)
    {
        if (_ctrl?.CurrentDef == null)
        {
            if (_statusLabel != null) _statusLabel.Text = "✘ 请先加载或新建一张卡";
            return;
        }

        var dlg = new FileDialog
        {
            FileMode = FileDialog.FileModeEnum.OpenFile,
            Access = FileDialog.AccessEnum.Filesystem,
            Filters = new[] { "*.png, *.jpg, *.jpeg, *.webp ; 图片文件" },
            Title = "选择卡牌立绘图片",
            Size = new Vector2I(760, 480),
        };
        dlg.FileSelected += srcPath =>
        {
            try
            {
                var img = Image.LoadFromFile(srcPath);
                if (img == null || img.IsEmpty())
                {
                    if (_statusLabel != null) _statusLabel.Text = "✘ 图片加载失败";
                    dlg.QueueFree();
                    return;
                }

                string packId = (_packPicker != null && _packPicker.ItemCount > 0)
                    ? _packPicker.GetItemText(_packPicker.Selected) : "testset-v2";

                // 用 ArtCardId（源素材原始卡号）命名，跨创作者撞号时各读各的目录。
                int cid = _ctrl.CurrentDef.ArtCardId > 0
                    ? _ctrl.CurrentDef.ArtCardId : _ctrl.CurrentDef.CardId;

                string packCardsDir = System.IO.Path.Combine(
                    ShadowverseFan.Ui.ContentPaths.Root, "data", "packs", packId, "cards");
                System.IO.Directory.CreateDirectory(packCardsDir);
                string dstPath = System.IO.Path.Combine(packCardsDir, cid + suffix + ".png");
                img.SavePng(dstPath);

                // 清缓存让新图立刻生效；异画顺带把该卡偏好切到这一版。
                ShadowverseFan.Ui.CardArtLoader.ClearCache();
                if (suffix == "_3") ShadowverseFan.Ui.CardArtLoader.SetPreferredVariant(cid, 3);
                if (suffix == "_4") ShadowverseFan.Ui.CardArtLoader.SetPreferredVariant(cid, 3);

                RefreshAll();
                if (_statusLabel != null) _statusLabel.Text = "✔ 已保存立绘至 " + dstPath;
            }
            catch (Exception ex)
            {
                if (_statusLabel != null) _statusLabel.Text = "✘ 保存立绘出错：" + ex.Message;
            }
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    private Control BuildLeftPane()
    {
        // pane 允许在窗口矮时收缩（ClipContents 防溢出绘制）：
        // 的最小总高在非全屏下超过窗口，把底部按钮顶出屏幕。
        var pane = new VBoxContainer
        {
            CustomMinimumSize = new Vector2(350, 0),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            ClipContents = true,
        };
        pane.AddThemeConstantOverride("separation", 6);

        var holder = new CenterContainer { CustomMinimumSize = new Vector2(0, 280) };
        pane.AddChild(holder);

        _cardPreview = new CardVisualWidget();
        holder.AddChild(_cardPreview);

        var zhTitle = new Label { Text = "官方级简中卡面预览" };
        zhTitle.AddThemeFontSizeOverride("font_size", 13);
        zhTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        pane.AddChild(zhTitle);

        _chinesePreview = new RichTextLabel
        {
            BbcodeEnabled = true,
            CustomMinimumSize = new Vector2(0, 120),
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        _chinesePreview.AddThemeFontSizeOverride("normal_font_size", 12);
        pane.AddChild(_chinesePreview);

        // 立绘上传（126 专题三）：落盘到目标卡包自己的 cards/ 目录。
        pane.AddChild(BuildArtUploadBar());

        var astTitle = new Label { Text = "AST 规范形" };
        astTitle.AddThemeFontSizeOverride("font_size", 13);
        astTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentPurple);
        pane.AddChild(astTitle);

        // RichTextLabel 才能把 #卡号 渲染成高亮卡名胶囊（179 号文档 C3）。
        // 裸 Label 只会原样打印 #90011110，玩家完全看不出那是什么卡。
        _astLabel = new RichTextLabel
        {
            BbcodeEnabled = true,
            // 必须开滚动：带纹章 / 模式分支的卡，AST 有 15~25 行，
            // FitContent=true 会把整个左栏顶出 720p 屏幕下沿（180 号文档 D10）。
            FitContent = false,
            ScrollActive = true,
            CustomMinimumSize = new Vector2(0, 110),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
        };
        _astLabel.AddThemeFontSizeOverride("normal_font_size", 11);
        _astLabel.AddThemeColorOverride("default_color", SvWbTheme.TextMuted);
        pane.AddChild(_astLabel);

        return pane;
    }

    private Control BuildRightPane()
    {
        var pane = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        pane.AddThemeConstantOverride("separation", 6);

        var tabs = new HBoxContainer();
        tabs.AddThemeConstantOverride("separation", 6);
        pane.AddChild(tabs);

        AddEndpointTab(tabs, "① 表单向导端", DiyEndpointKind.Form);
        AddEndpointTab(tabs, "② Scratch 积木", DiyEndpointKind.Block);
        // ③ 端在 204/206 号文档落地后换成了 PyAST DSL（规范 AST 语法），
        // 与卡包 source_format: "py_ast" 共用同一份打印器与解析器。
        AddEndpointTab(tabs, "③ AST 规范语法", DiyEndpointKind.Script);
        AddEndpointTab(tabs, "④ 官方英文", DiyEndpointKind.EnglishCnl);
        // ⑤ AAD（AI 辅助 DIY）—— 185 号文档 专题二。
        // 生成结果仍走 CompileFromCanonicalAst / CompileFromScript 回填。
        AddEndpointTab(tabs, "🤖 AI 辅助 (AAD)", DiyEndpointKind.AiAssistant);

        // 不再给 _endpointHost 套外层 ScrollContainer：
        // 右栏必须钉死在视口右侧。再套一层总滚动，画布滚到底部时
        // 属性面板会跟着滚出视野，玩家改属性还得拉回顶部。
        var hostBox = new VBoxContainer
        {
            SizeFlagsVertical = SizeFlags.ExpandFill,
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        pane.AddChild(hostBox);

        _endpointHost = new VBoxContainer
        {
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsVertical = SizeFlags.ExpandFill,
        };
        _endpointHost.AddThemeConstantOverride("separation", 6);
        hostBox.AddChild(_endpointHost);

        var bar = new PanelContainer { CustomMinimumSize = new Vector2(0, 46) };
        bar.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgSurface, SvWbTheme.BorderSubtle, 6, 1, 0));
        // 窗口矮时收缩优先级最低：内容区(hostBox)先收缩，bar 保持 46。
        bar.SizeFlagsVertical = Control.SizeFlags.ShrinkEnd;
        pane.AddChild(bar);

        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);
        bar.AddChild(row);

        var compileBtn = new Button { Text = "🔄 立即编译并同步四端" };
        SvWbTheme.StyleButton(compileBtn, isPrimary: true);
        compileBtn.Pressed += OnCompileCurrent;
        row.AddChild(compileBtn);

        var isoBtn = new Button { Text = "🧪 四端同构自检" };
        SvWbTheme.StyleButton(isoBtn, customAccent: SvWbTheme.AccentPurple);
        isoBtn.Pressed += OnVerify;
        row.AddChild(isoBtn);

        _statusLabel = new Label { Text = "就绪" };
        _statusLabel.AddThemeFontSizeOverride("font_size", 12);
        _statusLabel.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        row.AddChild(_statusLabel);

        return pane;
    }

    /// 四端页签按钮。切换时必须刷新全部按钮的高亮，
    /// 否则会出现「点在积木端、亮着的却是 AST 端」的错位。
    private readonly List<(Button Btn, DiyEndpointKind Kind)> _endpointTabBtns = new();

    private void AddEndpointTab(HBoxContainer host, string caption, DiyEndpointKind kind)
    {
        var b = new Button { Text = caption };
        SvWbTheme.StyleButton(b, isPrimary: _active == kind);
        b.Pressed += () =>
        {
            _active = kind;
            foreach (var (btn, k) in _endpointTabBtns)
                if (IsInstanceValid(btn)) SvWbTheme.StyleButton(btn, isPrimary: _active == k);
            RefreshEndpoint();
        };
        host.AddChild(b);
        _endpointTabBtns.Add((b, kind));
    }

    // ---------------------------------------------------------------- 刷新

    /// 当前卡池可见的卡。
    private List<ShadowverseFan.KernelV3.Ast.CardDef> CurrentPoolCards()
    {
        try
        {
            var rt = _store.GetPoolRuntime(_ctrl.ActivePoolId);
            if (rt != null)
                return rt.AllCards.Values.OrderBy(c => c.CardId).ToList();
        }
        catch (Exception) { }
        return _store.Catalog.AllCards.Values.OrderBy(c => c.CardId).ToList();
    }


    /// 重填「目标卡包」下拉框，只列当前卡池启用的卡包。

    /// 重填「加载现有卡牌」下拉框，只列当前卡池的卡。
    private void FillLoadPicker()
    {
        if (_loadPicker == null || !IsInstanceValid(_loadPicker)) return;
        _loadPicker.Clear();
        _loadPicker.AddItem("📂 加载现有卡牌…", 0);

        _activePoolCardList = CurrentPoolCards();
        for (int ci = 0; ci < _activePoolCardList.Count; ci++)
        {
            var cd = _activePoolCardList[ci];
            string nm = string.IsNullOrWhiteSpace(cd.NameChs) ? (cd.Name ?? "") : cd.NameChs;
            _loadPicker.AddItem(cd.CardId + " " + nm, ci + 1);
        }
    }

    private void FillPackPicker()
    {
        if (_packPicker == null || !IsInstanceValid(_packPicker)) return;
        _packPicker.Clear();
        _packPicker.AddItem("（选择卡包）", 0);

        var ids = new List<string>();
        try
        {
            var rt = _store.GetPoolRuntime(_ctrl.ActivePoolId);
            if (rt != null) ids.AddRange(rt.EnabledPackIds);
        }
        catch (Exception) { }
        if (ids.Count == 0) ids.AddRange(_store.Catalog.Packs.Keys);

        int i = 1;
        foreach (var pid in ids.Where(x => !string.IsNullOrWhiteSpace(x))
                               .Distinct(StringComparer.OrdinalIgnoreCase)
                               .OrderBy(x => x, StringComparer.Ordinal))
            _packPicker.AddItem(pid, i++);
    }

    private void RefreshAll()
    {
        if (_ctrl?.CurrentDef == null) return;

        var def = _ctrl.CurrentDef;
        _cardPreview.Setup(def, _store.CardPrinter, 0, 3, showCopyPips: false);
        _cardPreview.SetCardSize(192, 254);

        _chinesePreview.Text = SvWbTheme.FormatRichCardText(_ctrl.GetChineseCardText());
        // 走显示层转换：数据仍是 #卡号，只有渲染成卡名。
        var cardLookup = new Func<int, ShadowverseFan.KernelV3.Ast.CardDef>(cid =>
        {
            try { return _store?.Catalog?.TryGetCard(cid); }
            catch { return null; }
        });
        _astLabel.Text = SvWbTheme.FormatAstWithCardNames(
            _ctrl.GetCanonicalAstText(), cardLookup);
        _statusLabel.Text = _ctrl.LastStatusMessage;

        RefreshEndpoint();
    }

    private void RefreshEndpoint()
    {
        // 若正停在积木端且工作台还在树里，绝不销毁重建 ——
        // 而镶嵌器每改一个孔位都会触发 OnCardUpdated -> RefreshAll -> 这里。
        if (_active == DiyEndpointKind.Block
            && _blockEditor != null && IsInstanceValid(_blockEditor)
            && _blockEditor.GetParent() == _endpointHost)
        {
            return;
        }

        // AAD 面板同样不能重建（186 号文档 缺陷 6）：
        // → RefreshAll → RefreshEndpoint，会把面板连同预览框里的代码一起清空。
        if (_active == DiyEndpointKind.AiAssistant
            && _aadPanel != null && IsInstanceValid(_aadPanel)
            && _aadPanel.GetParent() == _endpointHost)
        {
            return;
        }

        foreach (var c in _endpointHost.GetChildren()) c.QueueFree();
        _blockEditor = null;
        _aadPanel = null;

        switch (_active)
        {
            case DiyEndpointKind.Script: BuildScriptEndpoint(); break;
            case DiyEndpointKind.Form: BuildFormEndpoint(); break;
            case DiyEndpointKind.AiAssistant: BuildAadEndpoint(); break;
            case DiyEndpointKind.Block: BuildBlockEndpoint(); break;
            case DiyEndpointKind.EnglishCnl: BuildEnglishEndpoint(); break;
        }
    }

    /// ③ AST 规范语法端：直接编写 PyAST DSL 的**效果块**（纯能力列表，无卡头）。
    private void BuildScriptEndpoint()
    {
        var hint = new Label
        {
            Text = "直接编写卡片的规范 AST 效果块（Python 风格缩进，游戏术语）。" +
                   "卡名/费用/身材沿用上方卡头，这里只写能力。点下方模板可一键插入：",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        _endpointHost.AddChild(hint);

        var tplBar = new HFlowContainer();
        tplBar.AddThemeConstantOverride("h_separation", 6);
        tplBar.AddThemeConstantOverride("v_separation", 4);
        _endpointHost.AddChild(tplBar);

        AddAstSnippetBtn(tplBar, "入场曲",
            "fanfare:\n    deal 3 damage to opponent:board Choose(1) where is Follower\n");

        AddAstSnippetBtn(tplBar, "谢幕曲",
            "last_words:\n    draw 1\n");

        AddAstSnippetBtn(tplBar, "进化",
            "evolve:\n    buff $self +2/+2\n");

        AddAstSnippetBtn(tplBar, "超进化",
            "super_evolve:\n    destroy opponent:board All where is Follower\n");

        AddAstSnippetBtn(tplBar, "常驻光环",
            "aura:\n    grant_keyword ward to $self\n");

        AddAstSnippetBtn(tplBar, "抽牌",
            "draw 2");

        AddAstSnippetBtn(tplBar, "加身材",
            "buff $self +2/+2");

        AddAstSnippetBtn(tplBar, "授予关键词",
            "grant_keyword ward to $self");

        AddAstSnippetBtn(tplBar, "选择目标",
            "select opponent:board Choose(1) where is Follower");

        AddAstSnippetBtn(tplBar, "条件分支",
            "if ctr:pp_at_play >= 7:\n    draw 2\nelse:\n    draw 1");

        AddAstSnippetBtn(tplBar, "模式选择",
            "modes Choose(pick=1):\n    option 1:\n        restore 4 life to self:leader All\n    option 2:\n        draw 2");

        AddAstSnippetBtn(tplBar, "召唤",
            "summon 1 \"Fairy\"");

        AddAstSnippetBtn(tplBar, "授予子能力",
            "grant_ability to $self:\n    last_words:\n        draw 1");

        // 升级为 CodeEdit：行号 + 语法高亮 + # 搜卡候选栏（179 号文档 C4）。
        _astJsonEdit = new AstCodeEdit
        {
            Text = _ctrl.AstJsonText,
            CustomMinimumSize = new Vector2(0, 360),
            SizeFlagsVertical = SizeFlags.ExpandFill,
            WrapMode = TextEdit.LineWrappingMode.None,
            CardSource = BuildCardSourceForIde(),
        };
        _astJsonEdit.AddThemeFontSizeOverride("font_size", 13);
        _astJsonEdit.SetupIdeFeatures();
        _endpointHost.AddChild(_astJsonEdit);
    }

    /// # 搜卡候选栏的数据源：当前激活卡池的全部卡（含衍生），
    private Func<IEnumerable<(int Id, string Zh, string En, bool IsToken)>> BuildCardSourceForIde()
    {
        return () =>
        {
            try
            {
                return CurrentPoolCards().Select(c => (
                    c.CardId,
                    !string.IsNullOrWhiteSpace(c.NameChs) ? c.NameChs : (c.Name ?? ""),
                    c.Name ?? "",
                    c.IsToken));
            }
            catch { return Enumerable.Empty<(int, string, string, bool)>(); }
        };
    }

    private void AddAstSnippetBtn(Control host, string label, string snippet)
    {
        var b = new Button { Text = "+ " + label, CustomMinimumSize = new Vector2(0, 28) };
        SvWbTheme.StyleButton(b);
        b.Pressed += () =>
        {
            if (_astJsonEdit == null || !IsInstanceValid(_astJsonEdit)) return;
            _astJsonEdit.InsertTextAtCaret(snippet);
        };
        host.AddChild(b);
    }
    /// ⑤ AAD（AI 辅助 DIY）端。
    /// 上下文时间线必须原样保留，否则刚写好的需求全丢。
    private void BuildAadEndpoint()
    {
        _aadSession ??= new AadSessionController();
        string writableRoot = _store?.DeckRoot ?? ContentPaths.Root ?? ".";

        // 首次进入时把配置与内置提示词准备好。
        if (!_aadInitialized)
        {
            _aadInitialized = true;
            _aadSession.LoadConfig(writableRoot, out _);
            _aadSession.LoadPromptAssets(writableRoot, out _);
            if (_aadSession.ContextMessages.Count == 0)
                _aadSession.AddMessage("system", AadSessionController.DefaultSystemPrompt());
        }

        var panel = new AadAssistantPanel();
        panel.Setup(_ctrl, _aadSession, writableRoot);
        _endpointHost.AddChild(panel);
        _aadPanel = panel;
    }

    private void BuildFormEndpoint()
    {
        var def = _ctrl.CurrentDef;
        if (def == null) return;

        if (_ctrl.FormIsReadOnly)
        {
            var warn = new PanelContainer();
            warn.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
                new Color(0.20f, 0.12f, 0.04f, 0.9f), SvWbTheme.StatusWarn, 8, 1, 2));
            var wl = new Label
            {
                Text = "⚠ 本卡有超出表单表达能力的效果（下列基础属性仍可改，" +
                       "但效果只能在脚本端/积木端编辑）：\n" + _ctrl.FormReadOnlyReason,
                AutowrapMode = TextServer.AutowrapMode.WordSmart,
            };
            wl.AddThemeFontSizeOverride("font_size", 12);
            wl.AddThemeColorOverride("font_color", new Color("FDE68A"));
            warn.AddChild(wl);
            _endpointHost.AddChild(warn);
        }

        var fm = _ctrl.FormModel;
        if (fm == null) { _endpointHost.AddChild(new Label { Text = "（表单模型为空）" }); return; }

        // 可编辑：这些是表单端真正能改的字段
        // 玩家改了一个另一个还是旧的，卡面上到底显示哪个全看谁最后写。
        _formNameEdit = new LineEdit { Text = fm.NameChs ?? fm.NameEng ?? "", CustomMinimumSize = new Vector2(260, 32) };
        _endpointHost.AddChild(EditRow("卡牌名称", _formNameEdit));

        _formCostSpin = MakeSpin(fm.Cost, 0, 30);
        _endpointHost.AddChild(EditRow("基础费用", _formCostSpin));

        _formAtkSpin = MakeSpin(fm.Attack, 0, 99);
        _endpointHost.AddChild(EditRow("攻击力", _formAtkSpin));

        _formLifeSpin = MakeSpin(fm.Life, 0, 99);
        _endpointHost.AddChild(EditRow("生命值", _formLifeSpin));

        _formKindPicker = new OptionButton { CustomMinimumSize = new Vector2(160, 32) };
        _formKindPicker.AddItem("随从", 0);
        _formKindPicker.AddItem("法术", 1);
        _formKindPicker.AddItem("护符", 2);
        _formKindPicker.Selected = fm.Kind == "Spell" ? 1 : fm.Kind == "Amulet" ? 2 : 0;
        SvWbTheme.StyleButton(_formKindPicker);
        SvWbTheme.StyleOptionPopup(_formKindPicker);
        _endpointHost.AddChild(EditRow("卡种", _formKindPicker));

        _formClanPicker = new OptionButton { CustomMinimumSize = new Vector2(160, 32) };
        // 职业列表从当前卡池的 Schema 读，不写死：
        // 职业名在卡包里已本地化（就是「皇家」这种显示名），直接显示即可。
        var clans = new List<string>();
        foreach (var cl in _ctrl.Workspace.Schema.Clans.All.OrderBy(x => x.Name, StringComparer.Ordinal))
            if (!string.IsNullOrWhiteSpace(cl.Name)) clans.Add(cl.Name);
        if (clans.Count == 0) clans.Add("中立");
        for (int i = 0; i < clans.Count; i++) _formClanPicker.AddItem(clans[i], i);
        int ci = clans.IndexOf(fm.Clan);
        _formClanPicker.Selected = ci >= 0 ? ci : 0;
        SvWbTheme.StyleButton(_formClanPicker);
        SvWbTheme.StyleOptionPopup(_formClanPicker);
        _endpointHost.AddChild(EditRow("职业", _formClanPicker));

        // 兵种 / 关键词：文本编辑，逗号分隔
        _formTraitsEdit = new LineEdit
        {
            Text = string.Join(", ", fm.Traits ?? new List<string>()),
            CustomMinimumSize = new Vector2(260, 32),
            PlaceholderText = "逗号分隔，如 士兵, 指挥官",
        };
        _endpointHost.AddChild(EditRow("兵种", _formTraitsEdit));

        _formKeywordsEdit = new LineEdit
        {
            Text = string.Join(", ", fm.Keywords ?? new List<string>()),
            CustomMinimumSize = new Vector2(260, 32),
            PlaceholderText = "逗号分隔，如 ward, storm",
        };
        _endpointHost.AddChild(EditRow("关键词", _formKeywordsEdit));

        // Token 标记：决定这张卡能否进构筑。
        // Token 只能由效果召唤 / 生成，不能直接放进牌组。
        _formTokenCheck = new CheckBox { Text = "Token（衍生卡，不能进构筑）", ButtonPressed = fm.IsToken };
        _formTokenCheck.AddThemeFontSizeOverride("font_size", 12);
        _endpointHost.AddChild(EditRow("卡牌属性", _formTokenCheck));

        _endpointHost.AddChild(new Label
        {
            Text = "构筑修正 " + (def.DeckModifiers?.Count ?? 0) + " 条 / 能力 "
                   + (def.Abilities?.Count ?? 0) + " 条（这两类请在脚本端编辑）",
        });
    }

    private static SpinBox MakeSpin(int value, int min, int max)
    {
        var s = new SpinBox { MinValue = min, MaxValue = max, Value = value,
                             CustomMinimumSize = new Vector2(120, 32) };
        return s;
    }

    private static Control EditRow(string label, Control editor)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);

        var a = new Label { Text = label, CustomMinimumSize = new Vector2(120, 0) };
        a.AddThemeFontSizeOverride("font_size", 12);
        a.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        row.AddChild(a);

        row.AddChild(editor);
        return row;
    }

    /// 把表单端的编辑结果写回 FormModel，再交给控制器编译。
    private bool ApplyFormEdits()
    {
        var fm = _ctrl.FormModel;
        if (fm == null) return false;

        // 一个名字写进两个字段：NameChs 是显示名，NameEng 是同值（旧字段，卡名查询用）。
        string nm = _formNameEdit?.Text ?? fm.NameChs;
        fm.NameChs = nm;
        fm.NameEng = nm;
        fm.Cost = _formCostSpin != null ? (int)_formCostSpin.Value : fm.Cost;
        fm.Attack = _formAtkSpin != null ? (int)_formAtkSpin.Value : fm.Attack;
        fm.Life = _formLifeSpin != null ? (int)_formLifeSpin.Value : fm.Life;
        fm.Kind = _formKindPicker?.Selected switch { 1 => "Spell", 2 => "Amulet", _ => "Follower" };
        if (_formClanPicker != null && _formClanPicker.ItemCount > 0)
            fm.Clan = _formClanPicker.GetItemText(_formClanPicker.Selected);

        fm.Traits = SplitList(_formTraitsEdit?.Text);
        fm.Keywords = SplitList(_formKeywordsEdit?.Text);
        if (_formTokenCheck != null) fm.IsToken = _formTokenCheck.ButtonPressed;

        return _ctrl.CompileFromForm(fm);
    }

    private static List<string> SplitList(string s)
    {
        if (string.IsNullOrWhiteSpace(s)) return new List<string>();
        return s.Split(new[] { ',', '，', ';', ' ' }, StringSplitOptions.RemoveEmptyEntries)
                .Select(x => x.Trim()).Where(x => x.Length > 0).ToList();
    }
    private void BuildBlockEndpoint()
    {
        if (_ctrl.BlockModel == null)
        {
            _endpointHost.AddChild(new Label { Text = "（积木模型为空）" });
            return;
        }

        var hint = new Label
        {
            Text = "五彩积木树。事件帽下可增删动作块 —— 改完点下方【立即编译并同步四端】。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        _endpointHost.AddChild(hint);

        var tree = new BlockTreeEditorWidget();
        // 先绑控制器再 Build：三栏工作台的调色盘、全树增删改、
        // 孔位镶嵌器全部要经控制器落盘并重编译。
        tree.BindController(_ctrl);
        tree.Build(_ctrl.BlockModel, _store.CardPrinter, editable: true);
        _blockEditor = tree;
        _endpointHost.AddChild(tree);
    }


    private bool TryLocate(Block blk, out int hatIndex, out int slotIndex)
    {
        hatIndex = -1; slotIndex = -1;
        var hats = _ctrl.BlockModel?.Hats;
        if (hats == null || blk == null) return false;

        for (int h = 0; h < hats.Count; h++)
        {
            int si = hats[h].Stacks?.IndexOf(blk) ?? -1;
            if (si >= 0) { hatIndex = h; slotIndex = si; return true; }
        }
        return false;
    }
    private void BuildEnglishEndpoint()
    {
        var spec = _ctrl.CnlSpec;
        if (spec == null) { _endpointHost.AddChild(new Label { Text = "（英文规格为空）" }); return; }

        var hint = new Label
        {
            Text = "官方英文卡面。可编辑后点【立即编译并同步四端】；也可点下方模板按钮插入常用句式。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        _endpointHost.AddChild(hint);

        // 模板插入按钮：让玩家不用背英文语法
        var tplRow = new HBoxContainer();
        tplRow.AddThemeConstantOverride("separation", 6);
        _endpointHost.AddChild(tplRow);

        AddTemplateButton(tplRow, "Fanfare: draw a card.");
        AddTemplateButton(tplRow, "Fanfare: deal 2 damage to an enemy follower.");
        AddTemplateButton(tplRow, "Ward");
        AddTemplateButton(tplRow, "Last Words: draw a card.");

        _engNameEdit = new LineEdit { Text = spec.Name ?? "", CustomMinimumSize = new Vector2(300, 32) };
        _endpointHost.AddChild(EditRow("Cardsheet Name", _engNameEdit));

        _engTraitsEdit = new LineEdit
        {
            Text = string.Join(", ", spec.Traits ?? new List<string>()),
            CustomMinimumSize = new Vector2(300, 32),
            PlaceholderText = "逗号分隔，如 士兵, 指挥官",
        };
        _endpointHost.AddChild(EditRow("Traits", _engTraitsEdit));

        var txtTitle = new Label { Text = "Official English Text" };
        txtTitle.AddThemeFontSizeOverride("font_size", 13);
        txtTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        _endpointHost.AddChild(txtTitle);

        // 英文端同样是 CodeEdit：英文 CNL 里也写 #卡号，同样需要搜卡栏（179 号文档 C4）。
        _engTextEdit = new AstCodeEdit
        {
            Text = spec.EngText ?? "",
            CustomMinimumSize = new Vector2(0, 240),
            SizeFlagsVertical = SizeFlags.ExpandFill,
            CardSource = BuildCardSourceForIde(),
        };
        _engTextEdit.AddThemeFontSizeOverride("font_size", 13);
        _engTextEdit.SetupIdeFeatures();
        _endpointHost.AddChild(_engTextEdit);
    }

    private void AddTemplateButton(HBoxContainer host, string snippet)
    {
        var b = new Button { Text = snippet.Length > 26 ? snippet.Substring(0, 24) + "…" : snippet };
        b.TooltipText = snippet;
        SvWbTheme.StyleButton(b);
        b.Pressed += () =>
        {
            if (_engTextEdit == null) return;
            string cur = _engTextEdit.Text ?? "";
            _engTextEdit.Text = string.IsNullOrWhiteSpace(cur) ? snippet : cur.TrimEnd() + "\n" + snippet;
        };
        host.AddChild(b);
    }

    /// 把英文端的编辑结果写回 CnlSpec 再交给控制器编译。
    private bool ApplyEnglishEdits()
    {
        var spec = _ctrl.CnlSpec;
        if (spec == null) return false;

        var rebuilt = new ShadowverseFan.KernelV3.Diy.DiyWorkspace.CnlCardSpec
        {
            CardId = spec.CardId,
            Name = _engNameEdit?.Text ?? spec.Name,
            NameChs = spec.NameChs,
            Kind = spec.Kind,
            Cost = spec.Cost,
            Attack = spec.Attack,
            Life = spec.Life,
            Clan = spec.Clan,
            Traits = SplitList(_engTraitsEdit?.Text),
            EngText = _engTextEdit?.Text ?? spec.EngText,
        };

        return _ctrl.CompileFromEnglishCnl(rebuilt);
    }
    private static Control Row(string label, string value)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);

        var a = new Label { Text = label, CustomMinimumSize = new Vector2(140, 0) };
        a.AddThemeFontSizeOverride("font_size", 12);
        a.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        row.AddChild(a);

        var b = new Label { Text = value };
        b.AddThemeFontSizeOverride("font_size", 12);
        b.AddThemeColorOverride("font_color", SvWbTheme.TextPrimary);
        row.AddChild(b);
        return row;
    }

    // ---------------------------------------------------------------- 操作

    private void OnCompileCurrent()
    {
        bool ok = false;
        switch (_active)
        {
            case DiyEndpointKind.Script:
                // ③ 端吃 PyAST DSL 的效果块（纯能力列表，无卡头）
                if (_astJsonEdit != null) ok = _ctrl.CompileFromCanonicalAst(_astJsonEdit.Text);
                break;
            case DiyEndpointKind.Form:
                ok = ApplyFormEdits();
                break;
            case DiyEndpointKind.EnglishCnl:
                ok = ApplyEnglishEdits();
                break;
            case DiyEndpointKind.Block:
                // 积木端是可编辑的（增删移动作块），必须真的重新编译。
                // 少了这一支，点底部编译按钮只会提示「只读投影」。
                ok = _ctrl.CompileFromBlocks(_ctrl.BlockModel);
                break;
            default:
                RefreshAll();
                _statusLabel.Text = "当前端为只读投影，已从 AST 重投影";
                return;
        }

        if (!ok)
        {
            _statusLabel.Text = "✘ " + string.Join("；", _ctrl.LastErrors.Take(3));
            _statusLabel.AddThemeColorOverride("font_color", SvWbTheme.StatusDanger);
        }
        else
        {
            _statusLabel.AddThemeColorOverride("font_color", SvWbTheme.StatusValid);
            RefreshAll();
        }
    }

    private void OnVerify()
    {
        bool ok = _ctrl.VerifyRoundTripIsomorphism(out string diff);
        if (ok)
        {
            _statusLabel.Text = "✔ 四端同构校验 PASS";
            _statusLabel.AddThemeColorOverride("font_color", SvWbTheme.StatusValid);
        }
        else
        {
            _statusLabel.Text = "✘ 同构校验失败：" + diff;
            _statusLabel.AddThemeColorOverride("font_color", SvWbTheme.StatusDanger);
        }
    }

    /// 弹出词条注册窗，注册完立刻可用于所有端。
    private void ShowDefineDialog()
    {
        var dlg = new DefineEntryDialog();
        AddChild(dlg);
        dlg.Setup();
        dlg.OnDefined += (kind, eng, chs, min, max) =>
        {
            switch (kind)
            {
                // 英文 ID 供 AST/脚本引用，中文名只做渲染（180 号文档 D11）。
                case "counter": _ctrl.DefineCustomCounter(eng, chs, min, max); break;
                case "clan":    _ctrl.DefineCustomClan(chs); break;
                default:        _ctrl.DefineCustomTrait(chs, min, max); break;
            }
            _statusLabel.Text = _ctrl.LastStatusMessage;
            _statusLabel.AddThemeColorOverride("font_color", SvWbTheme.StatusValid);
            RefreshAll();
        };
    }

    private void OnSave()
    {
        // 第 0 项是占位「（选择卡包）」——把它当目录名会写出一个叫
        // data/packs/（选择卡包）/ 的垃圾包，而玩家以为存进了目标卡包。
        string packId = _packPicker != null && _packPicker.Selected > 0
            ? _packPicker.GetItemText(_packPicker.Selected)
            : _ctrl.LoadedOriginPackId;

        // 从已有卡改出来的，必须问清楚是**改原卡**还是**另存新卡** ——
        // 不问就默认覆盖，玩家想留个原版时会直接把官方卡改没了。
        if (_ctrl.IsEditingExistingCard)
        {
            var dlg = new AcceptDialog
            {
                Title = "选择保存方式",
                DialogText = "当前卡牌源自已有卡《" + DeckEditorViewModel.DisplayName(_ctrl.CurrentDef)
                             + "》(#" + _ctrl.LoadedOriginCardId + ")。\n"
                             + "请选择直接修改这张卡本身，还是另存为一张全新的卡牌：",
                OkButtonText = "📝 修改原卡本身",
            };
            dlg.AddButton("✨ 另存为新卡（分配新 ID）", true, "save_new");

            dlg.Confirmed += () =>
            {
                _ctrl.SaveCurrentCardToPackAny(packId, overwriteExisting: true, out string m);
                FinishSave(m);
                dlg.QueueFree();
            };
            dlg.CustomAction += act =>
            {
                if (act == "save_new")
                {
                    _ctrl.SaveCurrentCardToPackAny(packId, overwriteExisting: false, out string m);
                    FinishSave(m);
                    dlg.Hide();
                    dlg.QueueFree();
                }
            };
            dlg.Canceled += () => dlg.QueueFree();
            AddChild(dlg);
            dlg.PopupCentered();
            return;
        }

        _ctrl.SaveCurrentCardToPackAny(packId, overwriteExisting: true, out string msg);
        FinishSave(msg);
    }

    private void FinishSave(string msg)
    {
        FillLoadPicker();
        _statusLabel.Text = msg;
        _statusLabel.AddThemeColorOverride("font_color", SvWbTheme.StatusValid);
    }

    public DiyWorkshopController Controller => _ctrl;
}
```

### `src/Ui/Diy/DiyZh.cs`

```csharp
using System;
using System.Collections.Generic;

namespace ShadowverseFan.Ui.Diy;

/// 积木编辑器用的中文词汇表。
public static class DiyZh
{
    /// 事件（触发时机）词表。
    /// 同一个人在积木里选的词和最后印到卡面上的词必须是同一个，
    public static readonly (string Key, string Zh)[] Events =
    {
        ("OnPlay", "【入场曲】"),
        ("OnEnterField", "【进入战场时】"),
        ("OnDestroy", "【谢幕曲】"),
        ("OnLeaveField", "【离场时】"),
        ("OnBanish", "【消失时】"),
        ("OnSummon", "【召唤时】"),
        ("OnDraw", "【抽牌时】"),
        ("OnDiscard", "【被舍弃时】"),
        ("OnReturnToHand", "【返回手牌时】"),
        ("OnAddToHand", "【加入手牌时】"),
        ("OnAttack", "【攻击时】"),
        ("OnClash", "【交战时】"),
        ("OnDamaged", "【受到伤害时】"),
        ("OnHealed", "【回复时】"),
        ("OnEvolve", "【进化时】"),
        ("OnSuperEvolve", "【超进化时】"),
        ("OnTransform", "【变身时】"),
        ("OnEngage", "【启动】"),
        ("OnFuse", "【融合时】"),
        ("OnSpellboost", "【魔力增幅时】"),
        ("OnCountdownExpire", "【吟唱归零时】"),
        ("OnSelectMode", "【选择模式时】"),
        ("OnEarthRite", "【土之秘术时】"),
        ("OnCounterChange", "【计数器变化时】"),
        ("OnDeckOut", "【牌组抽空时】"),
        ("TurnStart", "【回合开始时】"),
        ("TurnEnd", "【回合结束时】"),
        ("BattleStart", "【对战开始时】"),
        ("PassiveAura", "【常驻光环】"),
        ("OnWatchEvent", "【旁观监听】"),
    };

    /// 目标槽位（tgt_slot 的 Text 字段）。
    public static readonly (string Key, string Zh)[] Slots =
    {
        ("$self", "本卡牌"),
        ("$selected", "刚选中的目标"),
        ("$created", "刚生成的卡牌"),
        ("$trigger", "触发源卡牌"),
        ("$opposing", "交战敌方随从"),
    };

    /// 区域词表。**顺序必须与 ZoneCode 完全一致**。
    public static readonly (string Key, string Zh)[] Zones =
    {
        ("Board", "战场"),
        ("Hand", "手牌"),
        ("Deck", "牌组"),
        ("Cemetery", "墓场"),
        ("Banished", "消失区"),
        ("Leader", "主战者"),
        ("CrestArea", "纹章区"),
        ("ExArea", "额外区"),
        ("CardPool", "当前卡池"),
        ("GlobalPool", "全部卡池"),
    };

    public static readonly (string Key, string Zh)[] Owners =
    {
        ("Self", "我方"),
        ("Opponent", "敌方"),
        ("Any", "双方"),
    };

    public static readonly (string Key, string Zh)[] SelectModes =
    {
        ("All", "全部"),
        ("Choose", "手动选择"),
        ("Random", "随机"),
        ("First", "第一个"),
    };

    public static readonly (string Key, string Zh)[] Kinds =
    {
        ("Follower", "随从"),
        ("Spell", "法术"),
        ("Amulet", "护符"),
        ("Crest", "纹章"),
        ("Faith", "信仰"),
    };

    public static readonly (string Key, string Zh)[] Keywords =
    {
        ("ward", "守护"),
        ("bane", "毁灭"),
        ("drain", "虹吸"),
        ("rush", "突进"),
        ("storm", "疾驰"),
        ("ambush", "潜行"),
        ("barrier", "屏障"),
        ("immune_effects", "不受能力影响"),
        ("immune_effects_except_stats", "不受能力影响（攻防变化除外）"),
        ("free_evolve", "无需进化点即可进化"),
        ("free_super_evolve", "无需超进化点即可超进化"),
        // 引擎侧的规范名是 max_attacks_per_turn（见 GameSchema.BuiltinKeywords
        // 卡面显示「多次攻击」但实战仍然只能攻击 1 次。
        ("max_attacks_per_turn", "1回合可攻击"),
        ("damage_cap", "受到伤害上限"),
        ("damage_taken_bonus", "受到伤害增加"),
        ("intimidate", "威慑"),
    };

    /// 内置计数器词表。
    public static readonly (string Key, string Zh)[] Counters =
    {
        ("pp", "能量点"),
        ("pp_at_play", "打出时能量点"),
        ("max_pp", "最大能量点"),
        ("ep", "进化点"),
        ("sep", "超进化点"),
        ("combo", "连击"),
        ("rally", "协作"),
        ("shadow", "墓场"),
        ("evolve_count", "进化次数"),
        ("faith", "信仰"),
        ("earth_sigil", "土之印"),
        ("clues", "证据"),
        ("wrath", "狂乱"),
        ("crest", "纹章"),
        ("countdown", "吟唱"),
        ("spellboost", "魔力增幅"),
        ("skybound_gauge", "奥义值"),
        ("mode_count", "可选模式数"),
        ("cards_returned_to_hand", "本回合返回手牌数"),
        ("fuse_kinds", "融合材料种类数"),
    };

    /// 可读属性。顺序与 StatKey 的重要程度对齐；
    /// 编译器用 Enum.TryParse 覆盖全部 StatKey，这里缺项就等于玩家选不到。
    public static readonly (string Key, string Zh)[] Stats =
    {
        ("Attack", "攻击力"),
        ("Life", "生命值"),
        ("Cost", "费用"),
        ("BaseAttack", "基础攻击力"),
        ("BaseLife", "基础生命值"),
        ("BaseCost", "基础费用"),
        ("MaxLife", "生命值上限"),
        ("Countdown", "吟唱计数"),
    };

    public static readonly (string Key, string Zh)[] Compares =
    {
        ("Ge", "≥ 大于等于"),
        ("Gt", "＞ 大于"),
        ("Le", "≤ 小于等于"),
        ("Lt", "＜ 小于"),
        ("Eq", "= 等于"),
        ("Ne", "≠ 不等于"),
    };

    public static readonly (string Key, string Zh)[] StatOps =
    {
        ("Add", "增减"),
        ("Set", "设为"),
    };

    public static readonly (string Key, string Zh)[] CostOps =
    {
        ("Add", "增减"),
        ("Set", "设为"),
        ("Halve", "减半"),
    };

    public static readonly (string Key, string Zh)[] KeywordOps =
    {
        ("Grant", "给予"),
        ("Remove", "移除"),
    };

    /// 持续时间。键必须与 DurationKind 枚举逐字一致 ——
    public static readonly (string Key, string Zh)[] Durations =
    {
        ("Permanent", "永久"),
        ("ThisTurn", "本回合"),
        ("UntilEndOfOpponentTurn", "直到敌方回合结束"),
        ("ThisMatch", "本局对战"),
    };

    public static readonly (string Key, string Zh)[] DamageAuraKinds =
    {
        ("TakenDelta", "受到的伤害增减"),
        ("TakenCap", "受到的伤害不能超过"),
        ("DealtDelta", "造成的伤害增减"),
    };

    public static readonly (string Key, string Zh)[] SourceMasks =
    {
        ("All", "全部伤害"),
        ("Combat", "仅战斗伤害"),
        ("Ability", "仅能力伤害"),
    };

    public static readonly (string Key, string Zh)[] ModeKinds =
    {
        ("Choose", "玩家抉择"),
        ("Random", "随机选"),
        ("Sequence", "依次执行"),
        ("RandomUnused", "随机未使用"),
        ("SequenceUnused", "依次未使用"),
    };

    public static readonly (string Key, string Zh)[] ArithOps =
    {
        ("Add", "＋ 加"),
        ("Sub", "－ 减"),
        ("Mul", "× 乘"),
        ("Div", "÷ 除"),
        ("Mod", "％ 取余"),
    };

    public static readonly (string Key, string Zh)[] LoopKinds =
    {
        ("Times", "重复 N 次"),
        ("ForEach", "对每个目标"),
        ("RepeatUntil", "重复直到"),
    };

    /// 可选状态。必须与 DiyBlockCompiler 的 bool_has_state 分支一一对应，
    /// 漏一项就意味着那个状态在积木端永远选不到（编译器支持 6 种，这里也必须是 6 种）。
    public static readonly (string Key, string Zh)[] States =
    {
        ("Evolved", "已进化"),
        ("SuperEvolved", "已超进化"),
        ("Damaged", "已受伤"),
        ("HasFuse", "带有融合"),
        ("HasLastWords", "带有谢幕曲"),
        ("HasOnSpellboost", "带有魔力增幅"),
    };


    /// 目标孔位的三种来源。
    public static readonly (string Key, string Zh)[] TargetOps =
    {
        ("tgt_slot", "从槽位取（本卡 / 已选 / 生成物）"),
        ("tgt_leader", "主战者"),
        ("tgt_query", "从区域筛选（战场 / 手牌 / 牌组…）"),
    };

    /// 数值孔位的六种形态。
    public static readonly (string Key, string Zh)[] NumOps =
    {
        ("num_const", "固定数值"),
        ("num_rand", "锁定随机数"),
        ("num_counter", "计数器 / 能量点"),
        ("num_prop", "属性读取（攻击力 / 生命值 / 费用）"),
        ("num_count", "统计目标数量"),
        ("num_arith", "四则运算"),
        // 179 号文档 C1：这四项 DiyBlockModel 早已支持编译与反编译，
        // 但调色盘与数值孔位没挂，玩家根本选不到。
        ("num_sum", "统计目标属性之和"),
        ("num_distinct", "统计不同卡名的种类数"),
        ("num_cond", "条件取值（满足取 A，否则取 B）"),
        ("num_extreme", "两值中的最大 / 最小"),
    };

    /// 条件孔位的九种形态。
    public static readonly (string Key, string Zh)[] CondOps =
    {
        ("bool_compare", "数值比较（≥ ≤ = …）"),
        ("bool_exists", "存在满足条件的单位"),
        ("bool_has_kw", "拥有某关键词"),
        ("bool_has_trait", "拥有某兵种"),
        ("bool_has_clan", "属于某职业"),
        ("bool_has_state", "处于某状态（已进化…）"),
        ("bool_has_card_name", "卡名为指定名称/同名"),
        ("bool_has_pack", "属于指定卡包"),
        ("bool_and", "同时满足全部"),
        ("bool_or", "满足任意一个"),
        ("bool_not", "不满足"),
    };
    /// 把内部值翻成中文标签；没登记的返回原值，不印空白。
    public static string Zh((string Key, string Zh)[] table, string key)
    {
        if (table == null || key == null) return key ?? "";
        foreach (var (k, z) in table)
            if (string.Equals(k, key, StringComparison.OrdinalIgnoreCase)) return z;
        return key;
    }

    /// 反查：中文标签 → 内部值（下拉框回写用）。
    public static int IndexOf((string Key, string Zh)[] table, string key)
    {
        if (table == null || key == null) return -1;
        for (int i = 0; i < table.Length; i++)
            if (string.Equals(table[i].Key, key, StringComparison.OrdinalIgnoreCase)) return i;
        return -1;
    }
}
```

### `src/Ui/Diy/PackAndPoolManagerView.cs`

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Diy;

/// 卡包浏览器 & 赛制卡池规则配置器。
public partial class PackAndPoolManagerView : Control
{
    public event Action OnBackToDecks;

    /// 请求在 DIY 工坊里编辑这张卡（形如「在本包中造新卡 / 编辑已有卡」）。
    public event Action<ShadowverseFan.KernelV3.Ast.CardDef, string> OnEditCardInWorkshop;

    private GameSessionStore _store;
    /// 左栏卡池列表容器。
    private VBoxContainer _poolListBox;
    private VBoxContainer _packList;
    private string _selectedPackId;
    private readonly Dictionary<string, CheckBox> _enabledPackChecks = new();
    private VBoxContainer _cardList;
    /// 右栏当前页签：0=赛制规则 1=具名牌组 2=卡池计数器 3=卡包归属。
    private int _activeRightTab = 0;
    /// 页签内容宿主；切换页签时只重填它，不重建整页。
    private VBoxContainer _tabContentHost;
    private Button[] _tabButtons;
    /// 各区域的页签包装容器（用于显示 / 隐藏）。
    private readonly List<Control> _tabPages = new();
    private VBoxContainer _ruleList;
    private VBoxContainer _namedDeckList;
    private HFlowContainer _poolClanList;
    private VBoxContainer _poolCounterList;
    private Label _header;
    private readonly Dictionary<string, Control> _ruleEdits = new();
    private Button _saveRulesBtn;
    private Label _ruleStatus;
    private string _selectedPoolId;
    private OptionButton rowPools;

    public void Boot(GameSessionStore store)
    {
        _store = store;
        if (!_store.PoolConfigs.Any()) _store.Initialize();
        BuildUi();
        RefreshPacks();
        RefreshRules();
        RefreshNamedDecks();
        RefreshPoolClans();
        RefreshPoolCounters();
    }

    private void BuildUi()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);

        var root = new VBoxContainer();
        root.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        root.AddThemeConstantOverride("separation", 0);
        AddChild(root);

        var bar = new PanelContainer { CustomMinimumSize = new Vector2(0, 58) };
        bar.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.BorderSubtle, 0, 0, 4));
        root.AddChild(bar);

        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 12);
        bar.AddChild(row);

        var back = new Button { Text = "← 返回牌组一览" };
        SvWbTheme.StyleButton(back);
        back.Pressed += () => OnBackToDecks?.Invoke();
        row.AddChild(back);

        _header = new Label { Text = "卡包 / 卡池管理" };
        _header.AddThemeFontSizeOverride("font_size", 22);
        _header.AddThemeColorOverride("font_color", new Color("FEF08A"));
        // 通道 B 示范点：页面大标题走「奶白 -> 鎏金」渐变（187 号文档 专题二）。
        SvWbTheme.ApplyGradientText(_header, SvWbTheme.AccentGold);
        row.AddChild(_header);

        // 外包一层左右 16 的边距：不加的话右栏紧贴屏幕右缘，
        // 最右侧的删除按钮会被窗口边缘切掉一半。
        var bodyMargin = new MarginContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        bodyMargin.AddThemeConstantOverride("margin_left", 16);
        bodyMargin.AddThemeConstantOverride("margin_right", 16);
        bodyMargin.AddThemeConstantOverride("margin_top", 4);
        bodyMargin.AddThemeConstantOverride("margin_bottom", 4);
        root.AddChild(bodyMargin);

        var body = new HBoxContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        body.AddThemeConstantOverride("separation", 10);
        bodyMargin.AddChild(body);

        // ── 左栏：赛制卡池列表（185 号文档 专题一 三栏主从）──
        // 现在卡池独立成左栏，卡包归属移进中栏每个卡包行的即时开关。
        var poolCol = new VBoxContainer
        {
            CustomMinimumSize = new Vector2(240, 0),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = 0.7f,
        };
        poolCol.AddThemeConstantOverride("separation", 6);
        body.AddChild(poolCol);

        var poolTitle = new Label { Text = "赛制卡池", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        poolTitle.AddThemeFontSizeOverride("font_size", 14);
        poolTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentGold);
        poolCol.AddChild(poolTitle);

        var poolBar = new HFlowContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        poolBar.AddThemeConstantOverride("h_separation", 4);
        poolBar.AddThemeConstantOverride("v_separation", 4);
        poolCol.AddChild(poolBar);

        var newPoolBtn2 = new Button { Text = "➕新建", CustomMinimumSize = new Vector2(70, 26) };
        SvWbTheme.StyleButton(newPoolBtn2, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        newPoolBtn2.AddThemeFontSizeOverride("font_size", 11);
        newPoolBtn2.Pressed += OpenNewPoolDialog;
        poolBar.AddChild(newPoolBtn2);

        var delPoolBtn2 = new Button { Text = "🗑删除", CustomMinimumSize = new Vector2(70, 26) };
        SvWbTheme.StyleButton(delPoolBtn2, customAccent: SvWbTheme.StatusDanger);
        delPoolBtn2.AddThemeFontSizeOverride("font_size", 11);
        delPoolBtn2.Pressed += () =>
        {
            if (string.IsNullOrEmpty(_selectedPoolId)) { _header.Text = "请先选中一个卡池"; return; }
            _store.DeletePool(_selectedPoolId, out string m);
            _header.Text = "卡包 / 卡池管理 —— " + m;
            // 删掉后当前池已不存在，必须走全量刷新：
            // 还停在刚被删掉的那个池上（186 号文档复核 遗留项 1）。
            _selectedPoolId = null;
            SelectPoolAndRefreshAll(null);
        };
        poolBar.AddChild(delPoolBtn2);

        var poolScroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        SvWbTheme.StyleScroll(poolScroll);
        poolCol.AddChild(poolScroll);

        _poolListBox = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        _poolListBox.AddThemeConstantOverride("separation", 4);
        poolScroll.AddChild(_poolListBox);

        // 左：卡包 + 卡
        // 左栏不能写死 560：加上右栏的固定宽度按钮，总最小宽会顶到 1360+，
        // 改为按比例伸缩，窗口窄时两栏一起收。
        var left = new VBoxContainer
        {
            CustomMinimumSize = new Vector2(360, 0),
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = 0.9f,
        };
        left.AddThemeConstantOverride("separation", 6);
        body.AddChild(left);

        var packBar = new HBoxContainer();
        packBar.AddThemeConstantOverride("separation", 6);
        var packTitle = new Label { Text = "物理卡包", SizeFlagsHorizontal = SizeFlags.ExpandFill };
        packTitle.AddThemeFontSizeOverride("font_size", 14);
        packTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        packBar.AddChild(packTitle);

        var newPackBtn = new Button { Text = "➕ 新建", CustomMinimumSize = new Vector2(72, 26) };
        SvWbTheme.StyleButton(newPackBtn, isPrimary: true, customAccent: SvWbTheme.AccentCyan);
        newPackBtn.Pressed += () => OpenPackMetaDialog(null);
        packBar.AddChild(newPackBtn);

        var editPackBtn = new Button { Text = "✏ 修改", CustomMinimumSize = new Vector2(72, 26) };
        SvWbTheme.StyleButton(editPackBtn);
        editPackBtn.Pressed += () =>
        {
            if (string.IsNullOrEmpty(_selectedPackId)) { _header.Text = "请先选中一个卡包"; return; }
            OpenPackMetaDialog(_selectedPackId);
        };
        packBar.AddChild(editPackBtn);

        var delPackBtn = new Button { Text = "🗑 删除", CustomMinimumSize = new Vector2(72, 26) };
        SvWbTheme.StyleButton(delPackBtn, customAccent: SvWbTheme.StatusDanger);
        delPackBtn.Pressed += () =>
        {
            if (string.IsNullOrEmpty(_selectedPackId)) { _header.Text = "请先选中一个卡包"; return; }
            _store.DeletePack(_selectedPackId, out string msg);
            _header.Text = "卡包 / 卡池管理 —— " + msg;
            _selectedPackId = null;
            RefreshPacks();
        };
        packBar.AddChild(delPackBtn);

        left.AddChild(packBar);

        var packScroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 110) };
        left.AddChild(packScroll);
        SvWbTheme.StyleScroll(packScroll);
        _packList = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        packScroll.AddChild(_packList);

        var cardTitle = new Label { Text = "包内卡牌" };
        cardTitle.AddThemeFontSizeOverride("font_size", 14);
        cardTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        left.AddChild(cardTitle);

        var cardScroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        left.AddChild(cardScroll);
        SvWbTheme.StyleScroll(cardScroll);
        _cardList = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        cardScroll.AddChild(_cardList);

        // 右：卡池规则
        var right = new VBoxContainer
        {
            CustomMinimumSize = new Vector2(420, 0),
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = 1.3f,
        };
        right.AddThemeConstantOverride("separation", 6);
        body.AddChild(right);

        // ── 右栏页签化（185 号文档 专题一）──
        // 形同「钥匙孔看世界」。改成页签后每块独占全高。
        var tabBar = new HBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        tabBar.AddThemeConstantOverride("separation", 6);
        string[] tabNames = { "⚙ 赛制规则", "📚 具名牌组", "🔢 卡池计数器", "📦 卡包归属" };
        _tabButtons = new Button[tabNames.Length];
        for (int ti = 0; ti < tabNames.Length; ti++)
        {
            int idx = ti;
            var tb = new Button
            {
                Text = tabNames[ti],
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
                CustomMinimumSize = new Vector2(0, 32),
            };
            SvWbTheme.StyleButton(tb, isPrimary: _activeRightTab == idx);
            tb.AddThemeFontSizeOverride("font_size", 11);
            tb.Pressed += () => { _activeRightTab = idx; ApplyRightTabVisibility(); };
            _tabButtons[ti] = tb;
            tabBar.AddChild(tb);
        }
        right.AddChild(tabBar);

        // 用 HFlowContainer 而不是 HBoxContainer：标题 + 卡池下拉 + 三个按钮 +
        // HFlow 会自动折到第二行。
        var ruleBar = new HFlowContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        ruleBar.AddThemeConstantOverride("h_separation", 8);
        ruleBar.AddThemeConstantOverride("v_separation", 6);
        // ── 页签 0：赛制规则（独占全高）──
        var page0 = new VBoxContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
        };
        page0.AddThemeConstantOverride("separation", 6);
        right.AddChild(page0);
        _tabPages.Add(page0);
        page0.AddChild(ruleBar);

        var ruleTitle = new Label { Text = "赛制卡池规则（MatchRules 全字段）" };
        ruleTitle.AddThemeFontSizeOverride("font_size", 14);
        ruleTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentPurple);
        ruleBar.AddChild(ruleTitle);

        // 卡池下拉框已删除：切池统一由左栏卡池列表负责
        //  而且它漏调 RefreshPacks，切池后中栏勾选态不跟着变）。

        // 167 专项二：卡池整合包导出 / 导入。分享自制赛制时，
        // 只发 .pool.json 对方会因缺卡包直接建池失败。
        var exportBtn = new Button { Text = "📦 导出整合包", CustomMinimumSize = new Vector2(112, 32) };
        SvWbTheme.StyleButton(exportBtn);
        exportBtn.AddThemeFontSizeOverride("font_size", 11);
        exportBtn.Pressed += () =>
        {
            if (string.IsNullOrEmpty(_selectedPoolId)) { _ruleStatus.Text = "请先选择一个卡池"; return; }
            // 必须让玩家自己选路径：写死到 UserDataDir 的隐藏文件，
            // 他既不知道文件在哪，也没法直接发给别人。
            var dlg = new FileDialog
            {
                FileMode = FileDialog.FileModeEnum.SaveFile,
                Access = FileDialog.AccessEnum.Filesystem,
                Title = "导出卡池整合包",
                CurrentFile = _selectedPoolId + ".poolbundle.json",
            };
            dlg.AddFilter("*.json", "卡池整合包 JSON");
            dlg.FileSelected += path =>
            {
                bool ok = _store.ExportPoolBundleToFile(_selectedPoolId, path, out string m);
                _ruleStatus.Text = (ok ? "✔ " : "✘ ") + m + (ok ? " -> " + path : "");
                dlg.QueueFree();
            };
            dlg.Canceled += () => dlg.QueueFree();
            AddChild(dlg);
            dlg.PopupCentered(new Vector2I(760, 520));
        };
        ruleBar.AddChild(exportBtn);

        var importBtn = new Button { Text = "📥 导入整合包", CustomMinimumSize = new Vector2(112, 32) };
        SvWbTheme.StyleButton(importBtn);
        importBtn.AddThemeFontSizeOverride("font_size", 11);
        importBtn.Pressed += () =>
        {
            var dlg = new FileDialog
            {
                FileMode = FileDialog.FileModeEnum.OpenFile,
                Access = FileDialog.AccessEnum.Filesystem,
                Title = "导入卡池整合包",
            };
            dlg.AddFilter("*.json", "卡池整合包 JSON");
            dlg.FileSelected += path =>
            {
                bool ok = _store.ImportPoolBundleFromFile(path, out string m);
                _ruleStatus.Text = (ok ? "✔ " : "✘ ") + m;
                if (ok)
                {
                    RefreshPacks(); RefreshRules(); RefreshNamedDecks();
                    RefreshPoolClans(); RefreshPoolCounters();
                }
                dlg.QueueFree();
            };
            dlg.Canceled += () => dlg.QueueFree();
            AddChild(dlg);
            dlg.PopupCentered(new Vector2I(760, 520));
        };
        ruleBar.AddChild(importBtn);

        // 新建 / 删除卡池按钮已移至左栏卡池列表顶部。


        _saveRulesBtn = new Button { Text = "💾 保存卡池规则", CustomMinimumSize = new Vector2(150, 32) };
        SvWbTheme.StyleButton(_saveRulesBtn, isPrimary: true, customAccent: SvWbTheme.AccentGold);
        _saveRulesBtn.Pressed += OnSaveRules;
        ruleBar.AddChild(_saveRulesBtn);

        // 状态标签会写「✔ 已保存：xxx」这类长句，不裁剪就会把整行撑宽，
        // HFlowContainer 折行后仍然溢出。
        _ruleStatus = new Label
        {
            Text = "",
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            ClipText = true,
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
        };
        _ruleStatus.AddThemeFontSizeOverride("font_size", 11);
        _ruleStatus.AddThemeColorOverride("font_color", SvWbTheme.StatusValid);
        ruleBar.AddChild(_ruleStatus);

        var ruleScroll = new ScrollContainer { SizeFlagsVertical = SizeFlags.ExpandFill };
        page0.AddChild(ruleScroll);
        SvWbTheme.StyleScroll(ruleScroll);
        _ruleList = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _ruleList.AddThemeConstantOverride("separation", 3);
        ruleScroll.AddChild(_ruleList);

        // ── 具名牌组（归属卡池）───────────────────────────────────────
        // 130 号文档把 NamedDecks 从卡包迁到了卡池，卡池配置器必须能看到它，
        // 否则一个卡池声明了哪些「整副替换牌库」无从查起。
        var ndBar = new HBoxContainer();
        ndBar.AddThemeConstantOverride("separation", 6);
        var ndTitle = new Label { Text = "具名牌组（本卡池）", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        ndTitle.AddThemeFontSizeOverride("font_size", 13);
        ndTitle.AddThemeColorOverride("font_color", new Color("7DD3FC"));
        ndBar.AddChild(ndTitle);

        var addNdBtn = new Button { Text = "➕ 新增", CustomMinimumSize = new Vector2(76, 26) };
        SvWbTheme.StyleButton(addNdBtn, isPrimary: true, customAccent: SvWbTheme.AccentCyan);
        addNdBtn.AddThemeFontSizeOverride("font_size", 11);
        addNdBtn.Pressed += () =>
        {
            if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var cfg0))
            { _ruleStatus.Text = "请先选择一个卡池"; return; }

            // NamedDecks 是 init-only：只能整表重建后写回，不能就地 Add。
            var list0 = new List<ShadowverseFan.KernelV3.Packs.NamedDeckRawDef>(
                cfg0.NamedDecks ?? new List<ShadowverseFan.KernelV3.Packs.NamedDeckRawDef>());
            list0.Add(new ShadowverseFan.KernelV3.Packs.NamedDeckRawDef
            {
                DeckName = "新牌组",
                DeckNameChs = "新牌组",
                Entries = new List<ShadowverseFan.KernelV3.Packs.NamedDeckEntryRaw>(),
            });
            cfg0 = new ShadowverseFan.KernelV3.Packs.CardPoolConfig
            {
                PoolId = cfg0.PoolId, Name = cfg0.Name, Rules = cfg0.Rules,
                EnabledPackIds = cfg0.EnabledPackIds, NamedDecks = list0,
                // 职业与主战者计数器必须一起带上：
                // 把当前卡池的职业与计数器全部抹空，而且没有任何提示。
                PoolClans = cfg0.PoolClans,
                LeaderCounters = cfg0.LeaderCounters,
            };
            _store.PoolConfigs[cfg0.PoolId] = cfg0;
            _store.SavePoolConfigFull(cfg0.PoolId, cfg0.Name, cfg0.EnabledPackIds,
                                      cfg0.Rules, cfg0.NamedDecks, out string msg,
                                      cfg0.PoolClans, cfg0.LeaderCounters);
            _ruleStatus.Text = msg;
            RefreshNamedDecks();
        };
        ndBar.AddChild(addNdBtn);
        // ── 页签 1：具名牌组 ──
        var page1 = new VBoxContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
        };
        page1.AddThemeConstantOverride("separation", 6);
        right.AddChild(page1);
        _tabPages.Add(page1);
        page1.AddChild(ndBar);

        _namedDeckList = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _namedDeckList.AddThemeConstantOverride("separation", 2);
        // SizeFlagsVertical 必填：只给 CustomMinimumSize 的话，
        // 页签切过来时列表只有 110px 高，下面一大片全空着（186 号文档 缺陷 3）。
        var ndScroll = new ScrollContainer
        {
            CustomMinimumSize = new Vector2(0, 110),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        SvWbTheme.StyleScroll(ndScroll);
        ndScroll.AddChild(_namedDeckList);
        page1.AddChild(ndScroll);

        // ---- 本卡池职业（164 专题二） ----
        // ── 页签 2：卡池职业 + 计数器 ──
        var page2 = new VBoxContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
        };
        page2.AddThemeConstantOverride("separation", 6);
        right.AddChild(page2);
        _tabPages.Add(page2);

        var clanBar = new HBoxContainer();
        clanBar.AddThemeConstantOverride("separation", 6);
        var clanTitle = new Label { Text = "本卡池职业", SizeFlagsHorizontal = SizeFlags.ExpandFill };
        clanTitle.AddThemeFontSizeOverride("font_size", 13);
        clanTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentPurple);
        clanBar.AddChild(clanTitle);
        var addClanBtn = new Button { Text = "+ 新增职业", CustomMinimumSize = new Vector2(88, 26) };
        SvWbTheme.StyleButton(addClanBtn, isPrimary: true, customAccent: SvWbTheme.AccentPurple);
        addClanBtn.AddThemeFontSizeOverride("font_size", 11);
        addClanBtn.Pressed += OpenAddPoolClanDialog;
        clanBar.AddChild(addClanBtn);
        page2.AddChild(clanBar);

        _poolClanList = new HFlowContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _poolClanList.AddThemeConstantOverride("h_separation", 8);
        _poolClanList.AddThemeConstantOverride("v_separation", 4);
        page2.AddChild(_poolClanList);

        // ---- 主战者计数器（164 专题二） ----
        // 赛制级资源，跨卡包共享。内置的那批由引擎维护，UI 只读锁死。
        var ctrBar = new HBoxContainer();
        ctrBar.AddThemeConstantOverride("separation", 6);
        var ctrTitle = new Label { Text = "主战者计数器", SizeFlagsHorizontal = SizeFlags.ExpandFill };
        ctrTitle.AddThemeFontSizeOverride("font_size", 13);
        ctrTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentPurple);
        ctrBar.AddChild(ctrTitle);
        var addCtrBtn = new Button { Text = "+ 新增计数器", CustomMinimumSize = new Vector2(96, 26) };
        SvWbTheme.StyleButton(addCtrBtn, isPrimary: true, customAccent: SvWbTheme.AccentPurple);
        addCtrBtn.AddThemeFontSizeOverride("font_size", 11);
        addCtrBtn.Pressed += () => OpenAddPoolCounterDialog();
        ctrBar.AddChild(addCtrBtn);
        page2.AddChild(ctrBar);

        _poolCounterList = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _poolCounterList.AddThemeConstantOverride("separation", 2);
        // 同 ndScroll：必须占满全高。
        var ctrScroll = new ScrollContainer
        {
            CustomMinimumSize = new Vector2(0, 90),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        SvWbTheme.StyleScroll(ctrScroll);
        ctrScroll.AddChild(_poolCounterList);
        page2.AddChild(ctrScroll);

        // ── 页签 3：卡包归属 ──
        var page3 = new VBoxContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
        };
        page3.AddThemeConstantOverride("separation", 6);
        right.AddChild(page3);
        _tabPages.Add(page3);
        _tabContentHost = page3;

        ApplyRightTabVisibility();
    }


    /// 新增卡池职业：填英文内部 ID 与显示名，注册进 Schema 与本卡池配置。
    private void OpenAddPoolClanDialog()
    {
        if (string.IsNullOrEmpty(_selectedPoolId)) { _ruleStatus.Text = "请先选择一个卡池"; return; }
        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId, out var cfg)) return;

        var dlg = new AcceptDialog { Title = "新增卡池职业" };
        dlg.OkButtonText = "创建";

        var box = new VBoxContainer { CustomMinimumSize = new Vector2(320, 0) };
        box.AddThemeConstantOverride("separation", 6);

        // 只填一个名字。职业名就是玩家写的那一个 ——
        // 而卡包的 clan 字段本来存的也是同一个字符串。
        var nameEdit = new LineEdit { PlaceholderText = "职业名（如 机甲）" };
        box.AddChild(new Label { Text = "职业名" });
        box.AddChild(nameEdit);
        WrapDialogContent(dlg, box);

        dlg.Confirmed += () =>
        {
            string cname = nameEdit.Text?.Trim();
            if (string.IsNullOrEmpty(cname)) { _ruleStatus.Text = "职业名不能为空"; return; }

            // 注册进 Schema：不注册的话效果里写 clan=机甲 会拿到 Invalid。
            _store.Catalog.Schema.Clan(cname, cfg.PoolId);
            _store.Catalog.Lexicon.AddClan(cname);

            var clans = new List<string>(cfg.PoolClans ?? new List<string>());
            if (!clans.Contains(cname, StringComparer.OrdinalIgnoreCase)) clans.Add(cname);
            _store.SavePoolConfigFull(cfg.PoolId, cfg.Name, cfg.EnabledPackIds, cfg.Rules, cfg.NamedDecks,
                                     out string msg, clans, cfg.LeaderCounters);
            _ruleStatus.Text = msg;
            RefreshPoolClans();
        };
        AddChild(dlg);
        dlg.Canceled += () => dlg.QueueFree();
        dlg.PopupCentered();
    }

    /// 新增 / 编辑卡池主战者计数器。
    /// 当前卡池的全部卡（供计数器规则的 # 搜卡候选栏使用）。
    private List<KernelV3.Ast.CardDef> CurrentPoolCardsForCounter()
    {
        try
        {
            if (!string.IsNullOrEmpty(_selectedPoolId))
            {
                var rt = _store.GetPoolRuntime(_selectedPoolId);
                if (rt != null) return rt.AllCards.Values.OrderBy(c => c.CardId).ToList();
            }
            return _store.Catalog.AllCards.Values.OrderBy(c => c.CardId).ToList();
        }
        catch { return new List<KernelV3.Ast.CardDef>(); }
    }

    private void OpenAddPoolCounterDialog(KernelV3.Packs.PoolCounterDef existing = null)
    {
        if (string.IsNullOrEmpty(_selectedPoolId)) { _ruleStatus.Text = "请先选择一个卡池"; return; }
        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId, out var cfg)) return;

        bool editing = existing != null;
        var dlg = new AcceptDialog { Title = editing ? "编辑主战者计数器" : "新增主战者计数器" };
        dlg.OkButtonText = editing ? "保存" : "创建";

        var box = new VBoxContainer { CustomMinimumSize = new Vector2(320, 0) };
        box.AddThemeConstantOverride("separation", 6);

        // 恢复「英文内部 ID + 中文显示名」双输入框（179 号文档 C6 环节 3）。
        // 合成一个框的话，玩家用中文当 ID 会让英文端与 PyAST 端的脚本全部无法引用。
        var nameEdit = new LineEdit { PlaceholderText = "英文内部 ID（如 sword_intent）" };
        var zhNameEdit = new LineEdit { PlaceholderText = "中文显示名（如 剑意）" };
        var minEdit = new SpinBox { MinValue = -999, MaxValue = 999, Value = 0 };
        var maxEdit = new SpinBox { MinValue = -999, MaxValue = 999, Value = 99 };
        var initEdit = new SpinBox { MinValue = -999, MaxValue = 999, Value = 0 };
        var lifePick = new OptionButton();
        var lifecycles = Enum.GetValues<KernelV3.Packs.CounterLifecycle>();
        // 下拉显示中文说明 + 内码：只显示内码玩家不知道该选哪个。
        for (int li = 0; li < lifecycles.Length; li++)
            lifePick.AddItem(LifecycleZh(lifecycles[li]) + " (" + lifecycles[li] + ")", li);

        // 编辑模式回填。
        // 编辑时 ID 不可改：改了等于换一个新计数器，旧的那个引用它的效果全部失效。
        if (editing)
        {
            nameEdit.Editable = false;
            nameEdit.Text = existing.Name ?? "";
            zhNameEdit.Text = existing.NameChs ?? "";
            minEdit.Value = existing.Min;
            maxEdit.Value = existing.Max;
            initEdit.Value = existing.Initial;
            lifePick.Select((int)existing.Lifecycle);
        }

        box.AddChild(new Label { Text = "英文内部 ID（供 AST 与脚本引用）" });
        box.AddChild(nameEdit);
        box.AddChild(new Label { Text = "中文显示名（供卡面与界面渲染）" });
        box.AddChild(zhNameEdit);
        box.AddChild(new Label { Text = "最小值" });
        box.AddChild(minEdit);
        box.AddChild(new Label { Text = "最大值" });
        box.AddChild(maxEdit);
        box.AddChild(new Label { Text = "初始值" });
        box.AddChild(initEdit);
        box.AddChild(new Label { Text = "回合生命周期" });
        box.AddChild(lifePick);

        // ── 计数器的事件驱动规则（179 号文档 C6 环节 4）──
        // 玩家写的 PyAST 与积木端 / 表单端编译出的东西完全同构。
        var ruleHeader = new HBoxContainer();
        ruleHeader.AddThemeConstantOverride("separation", 4);
        var ruleTitle = new Label
        {
            Text = "⚡ 触发变化规则（PyAST）",
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        ruleTitle.AddThemeFontSizeOverride("font_size", 12);
        ruleTitle.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        ruleHeader.AddChild(ruleTitle);

        var tplEnterBtn = new Button { Text = "+ 兵种进场 +1" };
        SvWbTheme.StyleButton(tplEnterBtn, customAccent: SvWbTheme.AccentPurple);
        ruleHeader.AddChild(tplEnterBtn);

        var tplStrikeBtn = new Button { Text = "+ 随从攻击 +1" };
        SvWbTheme.StyleButton(tplStrikeBtn, customAccent: SvWbTheme.AccentPurple);
        ruleHeader.AddChild(tplStrikeBtn);

        var tplTurnBtn = new Button { Text = "+ 回合开始 +1" };
        SvWbTheme.StyleButton(tplTurnBtn, customAccent: SvWbTheme.AccentPurple);
        ruleHeader.AddChild(tplTurnBtn);
        box.AddChild(ruleHeader);

        var ruleEdit = new AstCodeEdit
        {
            CustomMinimumSize = new Vector2(520, 150),
            Text = editing ? (existing.RulesScript ?? "") : "",
            PlaceholderText =
                "# 当友方【剑仙】随从进入战场时，使该计数器 +1\n" +
                "on_enter on(self:board<Follower> where has trait 剑仙):\n" +
                "    counter sword_intent by 1",
            CardSource = () =>
            {
                try
                {
                    return CurrentPoolCardsForCounter().Select(c => (
                        c.CardId,
                        string.IsNullOrWhiteSpace(c.NameChs) ? (c.Name ?? "") : c.NameChs,
                        c.Name ?? "",
                        c.IsToken));
                }
                catch { return Enumerable.Empty<(int, string, string, bool)>(); }
            },
        };
        ruleEdit.SetupIdeFeatures();
        box.AddChild(ruleEdit);

        // 模板：把当前填的 ID 直接嵌进脚本，玩家点一下就有一条能跑的规则。
        void AppendRule(string snippet)
        {
            string cid = string.IsNullOrWhiteSpace(nameEdit.Text)
                ? "sword_intent" : nameEdit.Text.Trim();
            string body = snippet.Replace("__CTR__", cid);
            string cur2 = ruleEdit.Text ?? "";
            ruleEdit.Text = string.IsNullOrWhiteSpace(cur2)
                ? body : cur2.TrimEnd() + "\n\n" + body;
        }
        tplEnterBtn.Pressed += () => AppendRule(
            "on_enter on(self:board<Follower> where has trait 剑仙):\n    counter __CTR__ by 1");
        tplStrikeBtn.Pressed += () => AppendRule(
            "strike on(self:board<Follower>):\n    counter __CTR__ by 1");
        tplTurnBtn.Pressed += () => AppendRule(
            "turn_start:\n    counter __CTR__ by 1");

        WrapDialogContent(dlg, box);

        dlg.Confirmed += () =>
        {
            string id = nameEdit.Text?.Trim();
            if (string.IsNullOrEmpty(id)) { _ruleStatus.Text = "计数器名称不能为空"; return; }

            string zhName = zhNameEdit.Text?.Trim();
            if (string.IsNullOrEmpty(zhName)) zhName = id;

            var def = new KernelV3.Packs.PoolCounterDef
            {
                // 英文内部 ID + 中文显示名分离（179 号文档 C6 环节 3）：
                // 内部 ID 要能被 AST / 脚本引用，中文名只做渲染。
                Name = id, NameChs = zhName,
                Min = (int)minEdit.Value, Max = (int)maxEdit.Value, Initial = (int)initEdit.Value,
                Lifecycle = (KernelV3.Packs.CounterLifecycle)lifePick.Selected,
                IsBuiltin = false,
                // 规则脚本必须一起存下来，重载后由 CardPoolBuilder 重新编译
                RulesScript = (ruleEdit.Text ?? "").Trim(),
            };

            // 注册进 Schema：不注册的话效果里写 ctr:my_charge 会拿到 Invalid。
            _store.Catalog.Schema.Counter(id, cfg.PoolId);
            _store.Catalog.Schema.CounterLimits[id] = (def.Min, def.Max);
            // 中文名进术语表：卡面上 ctr:sword_intent 才能渲染成【剑意】
            _store.Catalog.Glossary.Add(id, zhName);

            var ctrs = new List<KernelV3.Packs.PoolCounterDef>(cfg.LeaderCounters ?? new List<KernelV3.Packs.PoolCounterDef>());
            ctrs.RemoveAll(x => x != null && string.Equals(x.Name, id, StringComparison.OrdinalIgnoreCase));
            ctrs.Add(def);
            _store.SavePoolConfigFull(cfg.PoolId, cfg.Name, cfg.EnabledPackIds, cfg.Rules, cfg.NamedDecks,
                                     out string msg, cfg.PoolClans, ctrs);
            _ruleStatus.Text = msg;
            RefreshPoolCounters();
        };
        AddChild(dlg);
        dlg.Canceled += () => dlg.QueueFree();
        dlg.PopupCentered();
    }

    /// 刷新「本卡池职业」勾选区（随卡池下拉切换）。
    private void RefreshPoolClans()
    {
        if (_poolClanList == null) return;
        foreach (var c in _poolClanList.GetChildren()) { _poolClanList.RemoveChild(c); c.QueueFree(); }

        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var cfg)) return;
        var enabled = new HashSet<string>(cfg.PoolClans ?? new List<string>(), StringComparer.OrdinalIgnoreCase);

        // 来源合并：全局 Schema 里注册过的 + 本卡池自己配的。
        // 只读 PoolClans 则会把卡包声明但本池尚未勾选的标准职业藏起来。
        var allClanNames = _store.Catalog.Schema.Clans.All.Select(x => x.Name)
            .Concat(cfg.PoolClans ?? new List<string>())
            .Where(x => !string.IsNullOrWhiteSpace(x))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderBy(x => x, StringComparer.Ordinal);

        foreach (var cname in allClanNames)
        {
            // 167 专项一：每个职业一行 —— [勾选] [名称] [✏ 改名] [🗑 删除]。
            // 只给一个 CheckBox 的话，玩家既改不了显示名也删不掉职业。
            var rowBox = new HBoxContainer();
            rowBox.AddThemeConstantOverride("separation", 6);

            var cb = new CheckBox { Text = SvWbTheme.ClanDisplayZh(cname), ButtonPressed = enabled.Contains(cname) };
            cb.AddThemeFontSizeOverride("font_size", 11);
            cb.SizeFlagsHorizontal = SizeFlags.ExpandFill;
            string captured = cname;

            cb.Toggled += on =>
            {
                // 关闭勾选 = 从卡池移除该职业，必须先做依赖检查。
                if (!on) { TryRemoveClan(captured, cb); return; }

                // 必须读**最新**配置：闭包里的 cfg 是建控件那一刻的快照，
                // 连续勾两个职业时第二个会拿旧快照覆盖第一个，前者当场消失。
                if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var latest)) return;
                var cur = new HashSet<string>(latest.PoolClans ?? new List<string>(), StringComparer.OrdinalIgnoreCase);
                cur.Add(captured);
                _store.SavePoolConfigFull(latest.PoolId, latest.Name, latest.EnabledPackIds, latest.Rules,
                                         latest.NamedDecks, out string m, cur.ToList(), latest.LeaderCounters);
                _ruleStatus.Text = m;
            };
            rowBox.AddChild(cb);

            var rename = new Button { Text = "✏", CustomMinimumSize = new Vector2(26, 24) };
            SvWbTheme.StyleButton(rename);
            rename.Pressed += () => OpenRenameClanDialog(captured);
            rowBox.AddChild(rename);

            var del = new Button { Text = "🗑", CustomMinimumSize = new Vector2(26, 24) };
            SvWbTheme.StyleButton(del, customAccent: SvWbTheme.StatusDanger);
            del.Pressed += () => { cb.ButtonPressed = false; TryRemoveClan(captured, cb); };
            rowBox.AddChild(del);

            _poolClanList.AddChild(rowBox);
        }
    }


    /// 计数器生命周期 → 中文说明。枚举名直接显示玩家看不懂。
    private static string LifecycleZh(KernelV3.Packs.CounterLifecycle lc) => lc switch
    {
        KernelV3.Packs.CounterLifecycle.ResetToMinOnTurnStart => "回合初清零",
        KernelV3.Packs.CounterLifecycle.ResetToMinOnTurnEnd => "回合末清零",
        KernelV3.Packs.CounterLifecycle.IncrementOnTurnStart => "回合初+1",
        _ => "整局保留",
    };


    /// 尝试从卡池移除职业。先做依赖扫描，有卡依赖就拦下并恢复勾选。
    private void TryRemoveClan(string clanName, CheckBox restoreTo)
    {
        if (string.IsNullOrWhiteSpace(clanName)) return;
        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var latest)) return;

        var deps = ClanDependencyScanner.FindCardsDependingOnClan(_store.GetPoolRuntime(_selectedPoolId), clanName);
        if (deps.Count > 0)
        {
            if (restoreTo != null) restoreTo.ButtonPressed = true;
            _ruleStatus.Text = "✘ 无法删除职业【" + SvWbTheme.ClanDisplayZh(clanName) + "】：卡池内有 "
                               + deps.Count + " 张卡依赖此职业（" + string.Join("、", deps.Take(3)) + "）";
            return;
        }

        var cur = new HashSet<string>(latest.PoolClans ?? new List<string>(), StringComparer.OrdinalIgnoreCase);
        cur.Remove(clanName);
        _store.SavePoolConfigFull(latest.PoolId, latest.Name, latest.EnabledPackIds, latest.Rules,
                                 latest.NamedDecks, out string m, cur.ToList(), latest.LeaderCounters);
        _ruleStatus.Text = m;
        RefreshPoolClans();
    }

    /// 修改职业的显示名。只改 Glossary 里的译名，内部 ID 不动。
    private void OpenRenameClanDialog(string clanName)
    {
        if (string.IsNullOrWhiteSpace(clanName)) return;
        var dlg = new AcceptDialog { Title = "重命名职业" };
        dlg.OkButtonText = "保存";

        var box = new VBoxContainer { CustomMinimumSize = new Vector2(320, 0) };
        box.AddThemeConstantOverride("separation", 6);
        box.AddChild(new Label { Text = "当前职业名：" + clanName });
        var edit = new LineEdit { Text = clanName };
        box.AddChild(new Label { Text = "新职业名" });
        box.AddChild(edit);
        WrapDialogContent(dlg, box);

        dlg.Confirmed += () =>
        {
            string zh = edit.Text?.Trim();
            if (string.IsNullOrEmpty(zh)) return;

            // 改名 = 直接改 pool_clans 里的那个字符串。
            // 分两处存的话迟早对不上。
            if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var latest)) return;
            if (string.Equals(zh, clanName, StringComparison.Ordinal)) return;

            // 改名等于换一个职业符号：已有卡绑在旧名上，改完它们的 Clan 就失效了。
            // 界面上变成「旧名（未勾选）+ 新名（已勾选）」两个职业并存。
            var deps = ClanDependencyScanner.FindCardsDependingOnClan(
                _store.GetPoolRuntime(_selectedPoolId), clanName);
            if (deps.Count > 0)
            {
                _ruleStatus.Text = "✘ 无法重命名【" + clanName + "】：卡池内有 " + deps.Count
                                   + " 张卡绑定此职业（" + string.Join("、", deps.Take(3))
                                   + "）。请先改掉这些卡的职业，或新建一个职业。";
                return;
            }

            var clans = new List<string>(latest.PoolClans ?? new List<string>());
            int at = clans.FindIndex(x => string.Equals(x, clanName, StringComparison.OrdinalIgnoreCase));
            if (at >= 0) clans[at] = zh; else clans.Add(zh);
            _store.SavePoolConfigFull(latest.PoolId, latest.Name, latest.EnabledPackIds, latest.Rules,
                                     latest.NamedDecks, out string m, clans, latest.LeaderCounters);
            // 卡包的 clans 声明与卡片 clan= 里还写着旧名，不同步替换的话，
            // （179 号文档 C5c）。
            _store.RenameClanInPacks(clanName, zh, latest.EnabledPackIds, out string pm);
            _store.Catalog.Schema.Clan(zh, latest.PoolId);
            _store.Catalog.Lexicon.AddClan(zh);
            if (!string.IsNullOrEmpty(pm)) m = m + "；" + pm;
            _ruleStatus.Text = "已把职业「" + clanName + "」改名为「" + zh + "」" + (string.IsNullOrEmpty(m) ? "" : "（" + m + "）");
            RefreshPoolClans();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    /// 刷新「主战者计数器」列表：内置的锁死只读，自定义的可删。
    private void RefreshPoolCounters()
    {
        if (_poolCounterList == null) return;
        foreach (var c in _poolCounterList.GetChildren()) { _poolCounterList.RemoveChild(c); c.QueueFree(); }

        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var cfg)) return;

        // 先展示**内置**计数器（165 专题二断链 C）。
        // （179 号文档 C6 环节 3）。
        var visibleBuiltin = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "pp", "max_pp", "ep", "sep", "combo", "rally", "shadow", "wrath",
            "evolve_count", "faith", "earth_sigil", "clues", "crest",
        };
        foreach (var (bName, bMin, bMax) in KernelV3.Core.GameSchema.BuiltinCounterDefs)
        {
            if (!visibleBuiltin.Contains(bName)) continue;
            var brow = new HBoxContainer();
            brow.AddThemeConstantOverride("separation", 6);
            // 内置计数器也要显示中文名：「pp」这种内码玩家认不出是什么。
            string bZh = _store.CardPrinter != null ? _store.CardPrinter.CounterZh(bName) : bName;
            var bname = new Label
            {
                Text = "🔒 " + bZh + " (" + bName + ")  范围[" + bMin + ".." + bMax + "]  · 内置不可编辑",
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
                ClipText = true,
            };
            bname.AddThemeFontSizeOverride("font_size", 11);
            bname.AddThemeColorOverride("font_color", SvWbTheme.BorderSubtle);
            brow.AddChild(bname);
            _poolCounterList.AddChild(brow);
        }

        foreach (var def in cfg.LeaderCounters ?? new List<KernelV3.Packs.PoolCounterDef>())
        {
            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 6);
            // 一行写全：中文名 (英文名) [范围, 初值] · 变化方式。
            // 只显示中文名与内码 Lifecycle，玩家看不出范围与初值是多少。
            string zhName = string.IsNullOrWhiteSpace(def.NameChs) ? def.Name : def.NameChs;
            // 有规则脚本的计数器给一个 ⚡ 标记，玩家一眼看出它是事件驱动的，
            // 而不是只能靠卡面效果手动加减（179 号文档 C6）。
            bool hasRule = !string.IsNullOrWhiteSpace(def.RulesScript);
            string ruleTag = hasRule ? "  ⚡规则" + (def.RulesAbilities?.Count ?? 0) + "条" : "";
            var name = new Label
            {
                Text = (zhName == def.Name ? def.Name : zhName + " (" + def.Name + ")") + "  [" + def.Min + ".." + def.Max
                       + ", 初值:" + def.Initial + "] · " + LifecycleZh(def.Lifecycle) + ruleTag,
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
                ClipText = true,
            };
            name.AddThemeFontSizeOverride("font_size", 11);
            row.AddChild(name);

            if (def.IsBuiltin)
            {
                // 内置计数器由引擎维护（pp / ep / sep …），改它会直接打断对局。
                var lockLbl = new Label { Text = "🔒" };
                lockLbl.AddThemeFontSizeOverride("font_size", 11);
                row.AddChild(lockLbl);
            }
            else
            {
                // 编辑：打开同一个弹窗，把已有值回填进去。
                // 没有编辑入口时，改一个数值只能删掉重建，中间那段配置就丢了。
                var edit = new Button { Text = "✏", CustomMinimumSize = new Vector2(28, 24) };
                SvWbTheme.StyleButton(edit);
                var ed = def;
                edit.Pressed += () => OpenAddPoolCounterDialog(ed);
                row.AddChild(edit);

                var del = new Button { Text = "🗑", CustomMinimumSize = new Vector2(28, 24) };
                SvWbTheme.StyleButton(del, customAccent: SvWbTheme.StatusDanger);
                var d = def;
                del.Pressed += () =>
                {
                    // 与具名牌组删除同源：cfg 是旧快照，必须现取最新配置。
                    if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var latestCtr)) return;
                    var rest = (latestCtr.LeaderCounters ?? new List<KernelV3.Packs.PoolCounterDef>())
                        .Where(x => !ReferenceEquals(x, d) && x.Name != d.Name).ToList();
                    bool okCtr = _store.SavePoolConfigFull(latestCtr.PoolId, latestCtr.Name,
                                             latestCtr.EnabledPackIds, latestCtr.Rules,
                                             latestCtr.NamedDecks, out string m,
                                             latestCtr.PoolClans, rest);
                    _ruleStatus.Text = m;
                    if (okCtr) RefreshPoolCounters();
                };
                row.AddChild(del);
            }
            _poolCounterList.AddChild(row);
        }
    }

    /// 刷新具名牌组列表（随卡池下拉切换）。
    private void RefreshNamedDecks()
    {
        if (_namedDeckList == null) return;
        foreach (var c in _namedDeckList.GetChildren()) { _namedDeckList.RemoveChild(c); c.QueueFree(); }

        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var cfg)
            || cfg.NamedDecks == null || cfg.NamedDecks.Count == 0)
        {
            var empty = new Label { Text = "（本卡池未定义具名牌组）" };
            empty.AddThemeFontSizeOverride("font_size", 11);
            empty.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _namedDeckList.AddChild(empty);
            return;
        }

        foreach (var nd in cfg.NamedDecks)
        {
            int total = 0;
            foreach (var e in nd.Entries ?? new List<ShadowverseFan.KernelV3.Packs.NamedDeckEntryRaw>()) total += e.Copies;

            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 6);

            var lbl = new Label
            {
                Text = "《" + (string.IsNullOrEmpty(nd.DeckNameChs) ? nd.DeckName : nd.DeckNameChs)
                       + "》 " + (nd.Entries?.Count ?? 0) + " 种 / " + total + " 张",
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
                AutowrapMode = TextServer.AutowrapMode.WordSmart,
            };
            lbl.AddThemeFontSizeOverride("font_size", 11);
            row.AddChild(lbl);

            var editNdBtn = new Button { Text = "✏ 编辑成员", CustomMinimumSize = new Vector2(88, 24) };
            SvWbTheme.StyleButton(editNdBtn);
            editNdBtn.AddThemeFontSizeOverride("font_size", 11);
            var capturedForEdit = nd;
            editNdBtn.Pressed += () => OpenNamedDeckEditor(cfg, capturedForEdit);
            row.AddChild(editNdBtn);

            var delBtn = new Button { Text = "🗑", CustomMinimumSize = new Vector2(32, 24) };
            SvWbTheme.StyleButton(delBtn, customAccent: SvWbTheme.StatusDanger);
            delBtn.AddThemeFontSizeOverride("font_size", 11);
            var capturedNd = nd;
            delBtn.Pressed += () =>
            {
                // 必须现取最新配置：cfg 是外部闭包捕获的旧快照，
                // 玩家自定义的开放职业与主战者计数器整段清空。
                if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var latestNd)) return;

                var rest = new List<ShadowverseFan.KernelV3.Packs.NamedDeckRawDef>();
                foreach (var x in latestNd.NamedDecks ?? new List<ShadowverseFan.KernelV3.Packs.NamedDeckRawDef>())
                    if (!ReferenceEquals(x, capturedNd)) rest.Add(x);

                bool okDel = _store.SavePoolConfigFull(latestNd.PoolId, latestNd.Name,
                                          latestNd.EnabledPackIds, latestNd.Rules, rest,
                                          out string msg,
                                          latestNd.PoolClans, latestNd.LeaderCounters);
                _ruleStatus.Text = msg;
                if (okDel) RefreshNamedDecks();
            };
            row.AddChild(delBtn);

            _namedDeckList.AddChild(row);
        }
    }






    /// 具名牌组编辑弹窗：改名字 + 增删成员 + 调张数。
    private void OpenNamedDeckEditor(ShadowverseFan.KernelV3.Packs.CardPoolConfig cfg,
                                     ShadowverseFan.KernelV3.Packs.NamedDeckRawDef target)
    {
        if (cfg == null || target == null) return;

        // 工作副本：所有改动先落在这里，点保存才写回。
        var working = new List<ShadowverseFan.KernelV3.Packs.NamedDeckEntryRaw>();
        foreach (var e in target.Entries ?? new List<ShadowverseFan.KernelV3.Packs.NamedDeckEntryRaw>())
            working.Add(new ShadowverseFan.KernelV3.Packs.NamedDeckEntryRaw
                        { CardId = e.CardId, CardName = e.CardName, Copies = e.Copies });

        var dlg = new AcceptDialog { Title = "编辑具名牌组", Size = new Vector2I(620, 520) };
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 6);
        WrapDialogContent(dlg, box);

        // 牌组名只有一个。分「英文标识名 + 中文显示名」两套的话，
        // replace_deck 引用的是英文名、卡面显示的是中文名，改名要同步两处。
        var nameRow = new HBoxContainer();
        var nameLb = new Label { Text = "牌组名", CustomMinimumSize = new Vector2(70, 0) };
        nameLb.AddThemeFontSizeOverride("font_size", 12);
        nameRow.AddChild(nameLb);
        var nameEdit = new LineEdit
        {
            Text = string.IsNullOrEmpty(target.DeckNameChs) ? (target.DeckName ?? "") : target.DeckNameChs,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            TooltipText = "牌组名称，供 replace_deck 引用（如 启示录牌组）",
        };
        nameRow.AddChild(nameEdit);
        box.AddChild(nameRow);

        var listScroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        SvWbTheme.StyleScroll(listScroll);
        var listCol = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        listCol.AddThemeConstantOverride("separation", 3);
        listScroll.AddChild(listCol);
        box.AddChild(listScroll);

        void RebuildList()
        {
            foreach (var c in listCol.GetChildren()) { listCol.RemoveChild(c); c.QueueFree(); }
            for (int i = 0; i < working.Count; i++)
            {
                var e = working[i];
                var row = new HBoxContainer();
                row.AddThemeConstantOverride("separation", 6);

                var nm = _store.Catalog.AllCards.Values.FirstOrDefault(x => x.CardId == e.CardId);
                var lb = new Label
                {
                    Text = $"{(nm == null ? e.CardName : nm.NameChs)}（{e.CardId}）",
                    SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
                    ClipText = true,
                };
                lb.AddThemeFontSizeOverride("font_size", 11);
                row.AddChild(lb);

                var spin = new SpinBox { MinValue = 1, MaxValue = 40, Value = e.Copies,
                                         CustomMinimumSize = new Vector2(72, 0) };
                var captured = e;
                spin.ValueChanged += v =>
                {
                    // NamedDeckEntryRaw.Copies 是 init-only：重建整条替换。
                    int idx = working.IndexOf(captured);
                    if (idx < 0) return;
                    working[idx] = new ShadowverseFan.KernelV3.Packs.NamedDeckEntryRaw
                    { CardId = captured.CardId, CardName = captured.CardName, Copies = (int)v };
                };
                row.AddChild(spin);

                var rm = new Button { Text = "✕", CustomMinimumSize = new Vector2(28, 24) };
                SvWbTheme.StyleButton(rm, customAccent: SvWbTheme.StatusDanger);
                rm.AddThemeFontSizeOverride("font_size", 11);
                rm.Pressed += () => { working.Remove(captured); RebuildList(); };
                row.AddChild(rm);

                listCol.AddChild(row);
            }
            if (working.Count == 0)
            {
                var empty = new Label { Text = "（暂无成员，从下方添加）" };
                empty.AddThemeFontSizeOverride("font_size", 11);
                empty.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
                listCol.AddChild(empty);
            }
        }
        RebuildList();

        // 添加栏：卡池全卡下拉（含衍生 Token —— 启示录牌组装的就是 Token）。
        var addRow = new HBoxContainer();
        addRow.AddThemeConstantOverride("separation", 6);
        var picker = new OptionButton { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        SvWbTheme.StyleOptionPopup(picker);
        var poolCards = _store.Catalog.AllCards.Values.OrderBy(x => x.CardId).ToList();
        for (int i = 0; i < poolCards.Count; i++)
            picker.AddItem($"{poolCards[i].NameChs}（{poolCards[i].CardId}）" + (poolCards[i].IsToken ? " [Token]" : ""), i);
        addRow.AddChild(picker);

        var addSpin = new SpinBox { MinValue = 1, MaxValue = 40, Value = 1, CustomMinimumSize = new Vector2(72, 0) };
        addRow.AddChild(addSpin);

        var addBtn = new Button { Text = "➕ 加入", CustomMinimumSize = new Vector2(80, 28) };
        SvWbTheme.StyleButton(addBtn, isPrimary: true, customAccent: SvWbTheme.AccentCyan);
        addBtn.Pressed += () =>
        {
            int idx = (int)picker.Selected;
            if (idx < 0 || idx >= poolCards.Count) return;
            var cd = poolCards[idx];
            working.Add(new ShadowverseFan.KernelV3.Packs.NamedDeckEntryRaw
            { CardId = cd.CardId, CardName = cd.Name ?? "", Copies = (int)addSpin.Value });
            RebuildList();
        };
        addRow.AddChild(addBtn);
        box.AddChild(addRow);

        dlg.Confirmed += () =>
        {
            var newNd = new ShadowverseFan.KernelV3.Packs.NamedDeckRawDef
            {
                DeckName = nameEdit.Text?.Trim() ?? target.DeckName,
                DeckNameChs = nameEdit.Text?.Trim() ?? target.DeckNameChs,
                Entries = working,
            };

            // 同 delBtn：cfg 是旧快照，必须现取最新配置；
            // 自定义职业与主战者计数器一并清空。
            if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var latestEd)) { dlg.QueueFree(); return; }

            var list = new List<ShadowverseFan.KernelV3.Packs.NamedDeckRawDef>();
            foreach (var x in latestEd.NamedDecks ?? new List<ShadowverseFan.KernelV3.Packs.NamedDeckRawDef>())
                list.Add(ReferenceEquals(x, target) ? newNd : x);

            bool okEd = _store.SavePoolConfigFull(latestEd.PoolId, latestEd.Name,
                                      latestEd.EnabledPackIds, latestEd.Rules, list,
                                      out string msg,
                                      latestEd.PoolClans, latestEd.LeaderCounters);
            _ruleStatus.Text = msg;
            if (okEd) RefreshNamedDecks();
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    /// 「本卡池启用的物理卡包」勾选区。原生包锁死勾选。
    /// 凡是依赖 _selectedPoolId 的区域，都必须在这里一次性刷完。
    private void SelectPoolAndRefreshAll(string poolId)
    {
        _selectedPoolId = poolId;
        RefreshPacks();
        RefreshRules();
        RefreshNamedDecks();
        RefreshPoolClans();
        RefreshPoolCounters();
    }

    /// 把某个卡包在当前卡池中的启用状态设为 enable，并落盘。
    private void TogglePackInSelectedPool(string packId, bool enable)
    {
        if (string.IsNullOrEmpty(packId)) return;
        if (string.IsNullOrEmpty(_selectedPoolId))
        {
            _ruleStatus.Text = "请先选中一个卡池";
            return;
        }
        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId, out var latestCfg)) return;

        var chosen = new HashSet<string>(latestCfg.EnabledPackIds ?? new List<string>(),
                                         StringComparer.OrdinalIgnoreCase);
        if (enable) chosen.Add(packId);
        else chosen.Remove(packId);

        // 原生绑定包永远保留，否则卡池会失去自己的底座。
        foreach (var kv in _store.Catalog.Packs)
            if (kv.Value != null && curIsNative(kv.Value, latestCfg))
                chosen.Add(kv.Key);

        if (chosen.Count == 0)
        {
            _ruleStatus.Text = "✘ 至少要启用一个卡包";
            RefreshPacks();
            BuildEnabledPacksSection();
            return;
        }

        bool ok = _store.SavePoolConfigFull(
            latestCfg.PoolId, latestCfg.Name, chosen.ToList(),
            latestCfg.Rules, latestCfg.NamedDecks, out string msg,
            latestCfg.PoolClans, latestCfg.LeaderCounters);

        _ruleStatus.Text = msg;
        if (ok) SelectPoolAndRefreshAll(latestCfg.PoolId);
        else { RefreshPacks(); BuildEnabledPacksSection(); }

        static bool curIsNative(ShadowverseFan.KernelV3.Packs.CardPackDef pack,
                                ShadowverseFan.KernelV3.Packs.CardPoolConfig cfg)
            => string.Equals(pack.NativePoolId, cfg.PoolId, StringComparison.OrdinalIgnoreCase);
    }

    /// 重填左栏卡池列表。点选即切换当前编辑目标（三栏主从的「主」）。
    private void RefreshPoolList()
    {
        if (_poolListBox == null || !IsInstanceValid(_poolListBox)) return;
        foreach (var c in _poolListBox.GetChildren()) { _poolListBox.RemoveChild(c); c.QueueFree(); }

        string cur = _selectedPoolId;
        foreach (var poolId in _store.PoolConfigs.Keys.OrderBy(x => x, StringComparer.Ordinal))
        {
            var cfg = _store.PoolConfigs[poolId];
            bool selected = string.Equals(poolId, cur, StringComparison.OrdinalIgnoreCase);

            var btn = new Button
            {
                Text = (cfg?.Name ?? poolId) + "  [" + poolId + "]",
                CustomMinimumSize = new Vector2(0, 32),
                Alignment = HorizontalAlignment.Left,
                TooltipText = "启用卡包：" + string.Join(", ", cfg?.EnabledPackIds ?? new List<string>()),
            };
            string pid = poolId;
            btn.Pressed += () => SelectPoolAndRefreshAll(pid);
            SvWbTheme.StyleButton(btn, isPrimary: selected, customAccent: SvWbTheme.AccentGold);
            btn.AddThemeFontSizeOverride("font_size", 12);
            _poolListBox.AddChild(btn);
        }
    }

    private void ApplyRightTabVisibility()
    {
        for (int i = 0; i < _tabPages.Count; i++)
            if (_tabPages[i] != null && IsInstanceValid(_tabPages[i]))
                _tabPages[i].Visible = i == _activeRightTab;

        if (_tabButtons != null)
            for (int i = 0; i < _tabButtons.Length; i++)
                if (_tabButtons[i] != null && IsInstanceValid(_tabButtons[i]))
                    SvWbTheme.StyleButton(_tabButtons[i], isPrimary: i == _activeRightTab);
    }

    /// 页签 3：卡包归属。
    private void BuildEnabledPacksSection()
    {
        if (_tabContentHost == null || !IsInstanceValid(_tabContentHost)) return;
        foreach (var c in _tabContentHost.GetChildren()) { _tabContentHost.RemoveChild(c); c.QueueFree(); }

        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var cfg))
        {
            _tabContentHost.AddChild(new Label { Text = "（未选中卡池）" });
            return;
        }

        var head = new Label { Text = "本卡池启用的物理卡包（勾选即时生效）" };
        head.AddThemeFontSizeOverride("font_size", 13);
        head.AddThemeColorOverride("font_color", new Color("7DD3FC"));
        _tabContentHost.AddChild(head);

        var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        SvWbTheme.StyleScroll(scroll);
        _tabContentHost.AddChild(scroll);

        var list = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        list.AddThemeConstantOverride("separation", 4);
        scroll.AddChild(list);

        _enabledPackChecks.Clear();
        foreach (var kv in _store.Catalog.Packs.OrderBy(x => x.Key, StringComparer.Ordinal))
        {
            string pid = kv.Key;
            bool isNative = string.Equals(kv.Value.NativePoolId, cfg.PoolId, StringComparison.OrdinalIgnoreCase);
            bool on = cfg.EnabledPackIds.Contains(pid, StringComparer.OrdinalIgnoreCase) || isNative;

            var cb = new CheckBox
            {
                Text = kv.Value.Name + "  [" + pid + "]  " + kv.Value.Cards.Count + " 张"
                       + (isNative ? "  🔒原生绑定" : ""),
                ButtonPressed = on,
                Disabled = isNative,
                TooltipText = isNative ? "原生绑定卡包，不可从本卡池移除" : "勾选即把此卡包纳入当前卡池",
            };
            cb.AddThemeFontSizeOverride("font_size", 12);

            // 勾选即时存盘，不再需要「应用」按钮。
            // 与中栏共用同一套逻辑（186 号文档 缺陷 2）。
            cb.Toggled += pressed => { if (!isNative) TogglePackInSelectedPool(pid, pressed); };

            _enabledPackChecks[pid] = cb;
            list.AddChild(cb);
        }
    }


    /// 新建卡池弹窗：填 ID 与显示名，其余用标准规则与 official-sv 起步。
    private static ScrollContainer WrapDialogContent(AcceptDialog dlg, Control content,
                                                     int maxW = 560, int maxH = 260)
    {
        // 186 号文档 缺陷 4：
        // 同时留足按钮空间。scroll 必须 ExpandFill，否则会被内容顶开。
        dlg.Size = new Vector2I(maxW, Math.Min(maxH + 90, 620));
        dlg.MaxSize = new Vector2I(maxW, 640);
        var scroll = new ScrollContainer
        {
            CustomMinimumSize = new Vector2(maxW - 32, Math.Min(maxH, 260)),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        SvWbTheme.StyleScroll(scroll);
        if (content != null)
        {
            content.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            scroll.AddChild(content);
        }
        dlg.AddChild(scroll);
        return scroll;
    }

    private void OpenNewPoolDialog()
    {
        var dlg = new AcceptDialog { Title = "新建卡池", Size = new Vector2I(440, 240) };
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 8);
        WrapDialogContent(dlg, box);

        LineEdit Field(string label, string initial)
        {
            var row = new HBoxContainer();
            var lb = new Label { Text = label, CustomMinimumSize = new Vector2(96, 0) };
            lb.AddThemeFontSizeOverride("font_size", 12);
            row.AddChild(lb);
            var ed = new LineEdit { Text = initial ?? "", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
            row.AddChild(ed);
            box.AddChild(row);
            return ed;
        }

        var idEdit = Field("卡池 ID", "my-pool");
        var nameEdit = Field("显示名称", "我的卡池");

        var hint = new Label
        {
            Text = "新卡池默认启用 official-sv，规则用标准赛制。建好后可在右侧勾选更多卡包。",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        box.AddChild(hint);

        dlg.Confirmed += () =>
        {
            string pid = idEdit.Text?.Trim();
            if (string.IsNullOrEmpty(pid)) { _ruleStatus.Text = "卡池 ID 不能为空"; dlg.QueueFree(); return; }
            bool ok = _store.SavePoolConfigFull(pid, nameEdit.Text?.Trim(),
                new List<string> { "official-sv" }, ShadowverseFan.KernelV3.Core.MatchRules.CreateStandard(),
                new List<ShadowverseFan.KernelV3.Packs.NamedDeckRawDef>(), out string msg);
            _ruleStatus.Text = msg;
            if (ok)
            {
                // 统一走 SelectPoolAndRefreshAll：新建卡池后所有依赖 _selectedPoolId
                // 的区域（卡包归属、具名牌组、职业、计数器）必须一起刷新。
                SelectPoolAndRefreshAll(pid);
            }
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    /// 新建 / 修改卡包元信息的弹窗。
    private void OpenPackMetaDialog(string existingPackId)
    {
        var existing = existingPackId != null && _store.Catalog.Packs.TryGetValue(existingPackId, out var pk)
            ? pk : null;

        var dlg = new AcceptDialog
        {
            Title = existing == null ? "新建卡包" : "修改卡包信息",
            Size = new Vector2I(460, 300),
        };

        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 8);
        WrapDialogContent(dlg, box);

        LineEdit Field(string label, string initial)
        {
            var row = new HBoxContainer();
            var lb = new Label { Text = label, CustomMinimumSize = new Vector2(110, 0) };
            lb.AddThemeFontSizeOverride("font_size", 12);
            row.AddChild(lb);
            var ed = new LineEdit { Text = initial ?? "", SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
            row.AddChild(ed);
            box.AddChild(row);
            return ed;
        }

        var idEdit = Field("卡包 ID", existing?.PackId);
        if (existing != null) idEdit.Editable = false;   // ID 是目录名，改了等于换包
        var nameEdit = Field("卡包名称", existing?.Name);
        var authorEdit = Field("作者", existing?.Author);
        // 所属卡池必须是**下拉选择**、没有默认值：
        // 卡包不能脱离卡池存在，随便填一个不存在的 ID 会让那座池当场构建失败。
        var nativePick = new OptionButton { CustomMinimumSize = new Vector2(260, 32) };
        var poolIds = _store.PoolConfigs.Keys.OrderBy(x => x, StringComparer.Ordinal).ToList();
        for (int i = 0; i < poolIds.Count; i++) nativePick.AddItem(poolIds[i], i);
        int curPoolIdx = existing != null ? poolIds.IndexOf(existing.NativePoolId) : poolIds.IndexOf(_selectedPoolId ?? "");
        nativePick.Selected = curPoolIdx >= 0 ? curPoolIdx : 0;
        SvWbTheme.StyleButton(nativePick);
        SvWbTheme.StyleOptionPopup(nativePick);
        var nativeRow = new HBoxContainer();
        nativeRow.AddThemeConstantOverride("separation", 8);
        var nativeLbl = new Label { Text = "所属卡池", CustomMinimumSize = new Vector2(80, 0) };
        nativeLbl.AddThemeFontSizeOverride("font_size", 12);
        nativeRow.AddChild(nativeLbl);
        nativeRow.AddChild(nativePick);
        box.AddChild(nativeRow);

        dlg.Confirmed += () =>
        {
            bool ok = _store.CreateOrUpdatePack(
                idEdit.Text?.Trim(), nameEdit.Text?.Trim(), authorEdit.Text?.Trim(),
                nativePick.Selected >= 0 && nativePick.Selected < poolIds.Count
                    ? poolIds[nativePick.Selected] : "", out string msg);
            _header.Text = "卡包 / 卡池管理 —— " + msg;
            // 新建卡包会改卡池的 enabled_packs，右栏勾选区必须跟着刷，
            // 否则新包已经进了卡池，玩家在界面上却看不到它被勾上。
            if (ok)
            {
                _selectedPackId = idEdit.Text?.Trim();
                RefreshPacks();
                RefreshRules();
                RefreshPoolClans();
                RefreshPoolCounters();
            }
            dlg.QueueFree();
        };
        dlg.Canceled += () => dlg.QueueFree();
        AddChild(dlg);
        dlg.PopupCentered();
    }

    private void RefreshPacks()
    {
        foreach (var c in _packList.GetChildren()) c.QueueFree();

        // 首次构建时 _selectedPoolId 还是 null（RefreshRules 尚未跑），
        // 这里补一次兜底，否则卡包行的归属勾选框会全部处于 Disabled 状态。
        if (string.IsNullOrEmpty(_selectedPoolId) && _store.PoolConfigs.Count > 0)
            _selectedPoolId = _store.PoolConfigs.Keys.OrderBy(x => x, StringComparer.Ordinal).First();

        _store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var curPool);

        foreach (var kv in _store.Catalog.Packs.OrderBy(k => k.Key, StringComparer.Ordinal))
        {
            var pack = kv.Value;
            string pid = kv.Key;

            // 卡包行 = 归属开关 + 包名。开关**勾选即存盘**（185 号文档 专题一）。
            // 现在直接长在卡包行上，三栏主从的心智模型才对得上。
            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 6);

            bool isNative = curPool != null
                && string.Equals(pack.NativePoolId, curPool.PoolId, StringComparison.OrdinalIgnoreCase);
            bool on = curPool != null
                && (curPool.EnabledPackIds.Contains(pid, StringComparer.OrdinalIgnoreCase) || isNative);

            var toggle = new CheckBox
            {
                ButtonPressed = on,
                Disabled = curPool == null || isNative,
                TooltipText = curPool == null
                    ? "未选中卡池"
                    : (isNative ? "原生绑定卡包，不可从本卡池移除" : "勾选以将此卡包纳入当前卡池（即时生效）"),
            };
            // 统一走 TogglePackInSelectedPool：
            // 并显式带上 PoolClans / LeaderCounters（否则会抹空职业与计数器）。
            toggle.Toggled += pressed => { if (!isNative) TogglePackInSelectedPool(pid, pressed); };
            row.AddChild(toggle);

            var btn = new Button
            {
                Text = (pack.Name ?? pid) + "  [" + pid + "]   " + (pack.Cards?.Count ?? 0) + " 张"
                       + (isNative ? "  🔒" : ""),
                Alignment = HorizontalAlignment.Left,
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            };
            SvWbTheme.StyleButton(btn, isPrimary: _selectedPackId == pid);
            btn.AddThemeFontSizeOverride("font_size", 12);
            btn.Pressed += () => { _selectedPackId = pid; ShowPackCards(pid); RefreshPacks(); };
            row.AddChild(btn);

            _packList.AddChild(row);
        }
    }

    private void ShowPackCards(string packId)
    {
        foreach (var c in _cardList.GetChildren()) c.QueueFree();
        if (!_store.Catalog.Packs.TryGetValue(packId, out var pack)) return;

        _header.Text = "卡包 / 卡池管理 —— " + packId;

        foreach (var c in pack.Cards.OrderBy(x => x.CardId))
        {
            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 10);

            var idLbl = new Label { Text = c.CardId.ToString(), CustomMinimumSize = new Vector2(84, 0) };
            idLbl.AddThemeFontSizeOverride("font_size", 11);
            idLbl.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            row.AddChild(idLbl);

            var nameLbl = new Label
            {
                Text = string.IsNullOrWhiteSpace(c.NameChs) ? (c.NameEng ?? "") : c.NameChs,
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
                ClipText = true,
            };
            nameLbl.AddThemeFontSizeOverride("font_size", 12);
            nameLbl.AddThemeColorOverride("font_color", SvWbTheme.TextPrimary);
            row.AddChild(nameLbl);

            var clanLbl = new Label { Text = c.Clan ?? "中立", CustomMinimumSize = new Vector2(96, 0) };
            clanLbl.AddThemeFontSizeOverride("font_size", 11);
            clanLbl.AddThemeColorOverride("font_color", SvWbTheme.ClanColor(c.Clan));
            row.AddChild(clanLbl);

            var costLbl = new Label { Text = c.Cost + " 费", CustomMinimumSize = new Vector2(52, 0) };
            costLbl.AddThemeFontSizeOverride("font_size", 11);
            costLbl.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
            row.AddChild(costLbl);

            int capId = c.CardId;
            var editBtn = new Button { Text = "✏", CustomMinimumSize = new Vector2(32, 24) };
            SvWbTheme.StyleButton(editBtn);
            editBtn.AddThemeFontSizeOverride("font_size", 11);
            editBtn.TooltipText = "在 DIY 工坊中编辑这张卡";
            var capRaw = c;
            editBtn.Pressed += () =>
            {
                // 转成运行时 CardDef 再交给工坊：Raw 条目里没有编译好的 Abilities。
                // 同时兼容被自动改号后原号存进 ArtCardId 的情况（180 号文档 D12）。
                var def = _store.Catalog.AllCards.Values.FirstOrDefault(x =>
                              string.Equals(x.PackId, packId, StringComparison.OrdinalIgnoreCase)
                              && (x.CardId == capId || x.ArtCardId == capId))
                          ?? _store.Catalog.AllCards.Values.FirstOrDefault(x => x.CardId == capId);
                if (def == null)
                {
                    _header.Text = "卡包 / 卡池管理 —— 该卡尚未成功编译，无法编辑";
                    return;
                }
                OnEditCardInWorkshop?.Invoke(def, packId);
            };
            row.AddChild(editBtn);

            var delBtn = new Button { Text = "🗑", CustomMinimumSize = new Vector2(32, 24) };
            SvWbTheme.StyleButton(delBtn, customAccent: SvWbTheme.StatusDanger);
            delBtn.AddThemeFontSizeOverride("font_size", 11);
            delBtn.Pressed += () =>
            {
                _store.DeleteCardFromPack(packId, capId, out string msg);
                _header.Text = "卡包 / 卡池管理 —— " + msg;
                ShowPackCards(packId);
            };
            row.AddChild(delBtn);

            _cardList.AddChild(row);
        }
    }

    /// 列出 MatchRules 全部字段并**允许编辑**。
    private void RefreshRules()
    {
        foreach (var c in _ruleList.GetChildren()) c.QueueFree();
        _ruleEdits.Clear();

        // 左栏卡池列表（三栏主从的「主」）。
        RefreshPoolList();

        // 卡包归属页签跟随卡池切换重建（勾选状态按当前池重算）。
        BuildEnabledPacksSection();


        if (string.IsNullOrEmpty(_selectedPoolId)
            || !_store.PoolConfigs.ContainsKey(_selectedPoolId))
            _selectedPoolId = _store.PoolConfigs.Keys.OrderBy(x => x, StringComparer.Ordinal).FirstOrDefault();

        // 只渲染当前选中的那个卡池（下拉框切换）。
        // 导致玩家根本没法编辑 standard 或 custom-high-mana。
        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId ?? "", out var curCfg))
            return;

        {
            var head = new Label { Text = "【" + (curCfg.Name ?? _selectedPoolId) + "】" };
            head.AddThemeFontSizeOverride("font_size", 13);
            head.AddThemeColorOverride("font_color", new Color("FEF08A"));
            _ruleList.AddChild(head);

            var headHint = new Label { Text = "（当前编辑中的卡池）" };
            headHint.AddThemeFontSizeOverride("font_size", 10);
            headHint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _ruleList.AddChild(headHint);

            var rules = curCfg.Rules;
            if (rules == null) return;

            int count = 0;
            foreach (var prop in typeof(MatchRules).GetProperties())
            {
                if (!prop.CanRead) continue;
                if (prop.GetIndexParameters().Length > 0) continue;

                object val;
                try { val = prop.GetValue(rules); }
                catch { continue; }
                if (val == null) continue;

                var row = new HBoxContainer();
                row.AddThemeConstantOverride("separation", 10);

                // 字段名显示简中；未登记时回落到英文原名而不是空白 ——
                // 留空会让人以为「这行没有规则」。
                var a = new Label
                {
                    Text = MatchRulesLabels.Of(prop.Name),
                    CustomMinimumSize = new Vector2(230, 0),
                    TooltipText = prop.Name,
                };
                a.AddThemeFontSizeOverride("font_size", 11);
                a.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
                row.AddChild(a);

                if (val is bool bv)
                {
                    var chk = new CheckBox { ButtonPressed = bv };
                    _ruleEdits[prop.Name] = chk;
                    row.AddChild(chk);
                }
                else if (val is int iv)
                {
                    var sp = new SpinBox { MinValue = 0, MaxValue = 999, Value = iv,
                                          CustomMinimumSize = new Vector2(110, 26) };
                    _ruleEdits[prop.Name] = sp;
                    row.AddChild(sp);
                }
                else
                {
                    var lbl = new Label { Text = val.ToString() };
                    lbl.AddThemeFontSizeOverride("font_size", 11);
                    lbl.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
                    row.AddChild(lbl);
                }

                _ruleList.AddChild(row);
                count++;
            }

            var foot = new Label { Text = "—— 共 " + count + " 项规则（可编辑；鼠标悬停看英文字段名） ——" };
            foot.AddThemeFontSizeOverride("font_size", 10);
            foot.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _ruleList.AddChild(foot);
        }

    }

    /// 把规则面板上的编辑结果写回 data/pools/<id>.pool.json 并热重载。
    private void OnSaveRules()
    {
        if (string.IsNullOrEmpty(_selectedPoolId)) return;
        if (!_store.PoolConfigs.TryGetValue(_selectedPoolId, out var cfg)) return;

        var src = cfg.Rules ?? MatchRules.CreateStandard();

        // MatchRules 是 init-only 的 record-like class，只能重建一份
        var clone = new MatchRules();
        int applied = 0;

        foreach (var prop in typeof(MatchRules).GetProperties())
        {
            if (!prop.CanWrite) continue;
            if (prop.GetIndexParameters().Length > 0) continue;

            object cur;
            try { cur = prop.GetValue(src); }
            catch { continue; }

            object newVal = cur;
            if (_ruleEdits.TryGetValue(prop.Name, out var ctl))
            {
                if (ctl is CheckBox cb) newVal = cb.ButtonPressed;
                else if (ctl is SpinBox sp) newVal = (int)sp.Value;
            }

            try
            {
                if (newVal != null && prop.PropertyType.IsInstanceOfType(newVal))
                {
                    prop.SetValue(clone, newVal);
                    applied++;
                }
            }
            catch { }
        }

        bool ok = _store.SavePoolRules(_selectedPoolId, clone, out string msg);
        if (_ruleStatus != null)
        {
            _ruleStatus.Text = (ok ? "✔ " : "✘ ") + msg;
            _ruleStatus.AddThemeColorOverride("font_color",
                ok ? SvWbTheme.StatusValid : SvWbTheme.StatusDanger);
        }

        RefreshRules();
        RefreshNamedDecks();
        RefreshPoolClans();
        RefreshPoolCounters();
    }
}
```

### `src/Ui/MainMenuView.cs`

```csharp
using System;
using Godot;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui;

/// 主界面 · Astral Sanctum。
public partial class MainMenuView : Control
{
    public event Action OnStartBattle;
    public event Action OnLanBattle;
    public event Action OnDeckManagement;
    public event Action OnDiyWorkshop;
    public event Action OnPackManager;
    public event Action OnCardGallery;
    public event Action OnQuit;

    /// 启动参数 --join-local=&lt;卡池&gt;：第二实例自动以 127.0.0.1 进入加入态。
    public event Action<string> OnAutoJoinLocal;

    private GameSessionStore _store;
    private string _autoJoinPoolId;

    public void Boot(GameSessionStore store)
    {
        _store = store;
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);

        BuildTitle();
        BuildButtons();
        BuildFooter();

        // 「本机双开」的第二实例带 --join-local=<卡池>。
        // 解析结果延迟一帧发出：上层先订阅事件，再把大厅切出来。
        foreach (var arg in OS.GetCmdlineArgs())
        {
            if (!arg.StartsWith("--join-local=", StringComparison.Ordinal)) continue;
            _autoJoinPoolId = Uri.UnescapeDataString(arg.Substring("--join-local=".Length));
            CallDeferred(MethodName.EmitAutoJoinLocal);
            break;
        }
    }

    private void EmitAutoJoinLocal() => OnAutoJoinLocal?.Invoke(_autoJoinPoolId);

    private void BuildTitle()
    {
        var box = new VBoxContainer();
        AddChild(box);
        box.SetAnchorsPreset(LayoutPreset.TopLeft);
        box.Position = new Vector2(0, 96);
        // 标题栏宽度跟随视口：写死 1280 会让全屏下大标题偏在左半屏。
        void LayoutTitle()
        {
            if (!IsInstanceValid(box)) return;
            var vp = Size.X > 0 ? Size : GetViewportRect().Size;
            box.Position = new Vector2(0, Mathf.Max(40f, vp.Y * 0.12f));
            box.Size = new Vector2(vp.X, 0);
        }
        Resized += LayoutTitle;
        LayoutTitle();
        box.AddThemeConstantOverride("separation", 6);
        box.MouseFilter = MouseFilterEnum.Ignore;

        var title = new Label
        {
            Text = "RESHADOW",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        title.AddThemeFontSizeOverride("font_size", 64);
        title.AddThemeColorOverride("font_color", new Color("FDE68A"));
        // 金色描边让标题在星轨背景上也立得住
        title.AddThemeConstantOverride("outline_size", 8);
        title.AddThemeColorOverride("font_outline_color", new Color(0.15f, 0.10f, 0.02f, 0.85f));
        title.MouseFilter = MouseFilterEnum.Ignore;
        box.AddChild(title);


        var rule = new ColorRect
        {
            Color = new Color(SvWbTheme.AccentGold, 0.55f),
            CustomMinimumSize = new Vector2(320, 2),
            SizeFlagsHorizontal = SizeFlags.ShrinkCenter,
            MouseFilter = MouseFilterEnum.Ignore,
        };
        box.AddChild(rule);
    }

    private void BuildButtons()
    {
        var col = new VBoxContainer();
        AddChild(col);
        col.SetAnchorsPreset(LayoutPreset.TopLeft);
        col.Size = new Vector2(320, 0);

        col.AddThemeConstantOverride("separation", 10);

        // 不再写死 (480,300)：那个坐标是按 1280x720 算的。
        // 现在按钮压到 44px、间距 10px，并把起点钳在「底部留 42px 底栏」之上。
        void CenterButtons()
        {
            if (!IsInstanceValid(col)) return;
            var vp = Size;
            if (vp.X <= 0 || vp.Y <= 0) vp = GetViewportRect().Size;
            float totalH = col.GetCombinedMinimumSize().Y;
            float y = Mathf.Clamp((vp.Y - totalH) * 0.60f,
                                  200f,
                                  Mathf.Max(200f, vp.Y - totalH - 42f));
            col.Position = new Vector2(Mathf.Max(12f, (vp.X - 320f) * 0.5f), y);
        }
        Resized += CenterButtons;
        // 首次布局时子控件还没排完，GetCombinedMinimumSize 可能为 0，需延迟再算一次。
        CallDeferred(MethodName.CenterButtonsDeferred);

        col.AddChild(MakeButton("⚔  开 始 对 战", true, SvWbTheme.AccentGold, () => OnStartBattle?.Invoke()));
        col.AddChild(MakeButton("🌐  局 域 网 联 机", false, SvWbTheme.AccentCyan, () => OnLanBattle?.Invoke()));
        col.AddChild(MakeButton("🃏  牌 组 管 理", false, null, () => OnDeckManagement?.Invoke()));
        col.AddChild(MakeButton("🛠  DIY 造卡工坊", false, SvWbTheme.AccentPurple, () => OnDiyWorkshop?.Invoke()));
        col.AddChild(MakeButton("⚙  卡包 / 卡池管理", false, null, () => OnPackManager?.Invoke()));
        col.AddChild(MakeButton("📚  卡 片 一 览", false, null, () => OnCardGallery?.Invoke()));

        var gap = new Control { CustomMinimumSize = new Vector2(0, 6) };
        col.AddChild(gap);

        col.AddChild(MakeButton("✕  退 出 游 戏", false, SvWbTheme.StatusDanger, () => OnQuit?.Invoke()));
    }

    /// 延迟重算按钮列位置（首帧子控件还没排完，高度会算成 0）。
    private void CenterButtonsDeferred() => EmitSignal(SignalName.Resized);

    private static Button MakeButton(string text, bool primary, Color? accent, Action onPressed)
    {
        var b = new Button
        {
            Text = text,
            CustomMinimumSize = new Vector2(320, 44),
        };
        b.AddThemeFontSizeOverride("font_size", 18);
        SvWbTheme.StyleButton(b, primary, accent);
        b.Pressed += onPressed;
        return b;
    }

    private void BuildFooter()
    {
        int cards = 0, decks = 0;
        try
        {
            cards = _store?.Catalog?.AllCards?.Count ?? 0;
            decks = _store?.SavedDecks?.Count ?? 0;
        }
        catch { }

        var stat = new Label { Text = cards + " 张卡 · " + decks + " 副牌组" };
        AddChild(stat);
        stat.SetAnchorsPreset(LayoutPreset.BottomLeft);
        stat.AddThemeFontSizeOverride("font_size", 12);
        stat.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        stat.MouseFilter = MouseFilterEnum.Ignore;

        var ver = new Label { Text = "v1.0", HorizontalAlignment = HorizontalAlignment.Right };
        AddChild(ver);
        ver.SetAnchorsPreset(LayoutPreset.BottomRight);
        ver.AddThemeFontSizeOverride("font_size", 12);
        ver.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        ver.MouseFilter = MouseFilterEnum.Ignore;

        // 底栏跟随视口底部：写死 690 在全屏下会悬在屏幕半腰。
        void LayoutFooter()
        {
            if (!IsInstanceValid(stat) || !IsInstanceValid(ver)) return;
            var vp = Size.X > 0 ? Size : GetViewportRect().Size;
            stat.Position = new Vector2(28f, vp.Y - 32f);
            ver.Position = new Vector2(vp.X - 100f, vp.Y - 32f);
        }
        Resized += LayoutFooter;
        LayoutFooter();
        ver.Size = new Vector2(72, 0);
        ver.AddThemeFontSizeOverride("font_size", 12);
        ver.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        ver.MouseFilter = MouseFilterEnum.Ignore;
    }
}
```

### `src/Ui/Net/LanLobbyModal.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Net;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Net;

/// 局域网 / Radmin VPN 联机大厅。
public partial class LanLobbyModal : Control
{
    public event Action OnCancelled;
    public event Action<LanRoomInfo> OnJoinRoom;
    public event Action<string, ConstructedDeck> OnHostRoom;

    private GameSessionStore _store;
    private LanDiscoveryService _discovery;

    private OptionButton _poolPicker;
    private OptionButton _deckPicker;
    private VBoxContainer _roomList;
    private VBoxContainer _ipList;
    private LineEdit _manualIp;
    private Label _status;

    /// 本实例是否已经建房（「本机双开」据此决定是否先建房）。
    private bool _hostCreated;
    /// --join-local 自动加入时使用的卡池（延迟到主线程执行）。
    private string _autoJoinPoolId;

    public void Boot(GameSessionStore store)
    {
        _store = store;
        _discovery = new LanDiscoveryService();
        _discovery.RoomsChanged += RefreshRooms;

        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;
        ZIndex = 92;

        var dim = new ColorRect { Color = new Color(0, 0, 0, 0.78f) };
        dim.SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        AddChild(dim);

        var panel = new PanelContainer();
        AddChild(panel);
        panel.SetAnchorsPreset(LayoutPreset.TopLeft);
        SvWbTheme.KeepCentered(this, panel, new Vector2(940, 600));
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.AccentGold, 14, 2, 20));

        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", 10);
        panel.AddChild(root);

        var title = new Label { Text = "🌐 局域网 / Radmin VPN 联机对战" };
        title.AddThemeFontSizeOverride("font_size", 20);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        root.AddChild(title);

        root.AddChild(BuildHostSection());

        var sep = new HSeparator();
        root.AddChild(sep);

        root.AddChild(BuildJoinSection());

        _status = new Label { Text = "就绪" };
        _status.AddThemeFontSizeOverride("font_size", 12);
        _status.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        root.AddChild(_status);

        var close = new Button { Text = "关闭" };
        SvWbTheme.StyleButton(close);
        close.Pressed += () => { Shutdown(); OnCancelled?.Invoke(); };
        root.AddChild(close);

        RefreshIpList();
        RefreshDecks();
    }

    // ---------------------------------------------------------------- 建房

    private Control BuildHostSection()
    {
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 6);

        var head = new Label { Text = "创建房间（作为房主）" };
        head.AddThemeFontSizeOverride("font_size", 14);
        head.AddThemeColorOverride("font_color", new Color("FDE68A"));
        box.AddChild(head);

        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 8);

        _poolPicker = new OptionButton { CustomMinimumSize = new Vector2(220, 32) };
        _poolPicker.ItemSelected += idx => RefreshDecks((int)idx);
        SvWbTheme.StyleButton(_poolPicker);
        SvWbTheme.StyleOptionPopup(_poolPicker);
        row.AddChild(_poolPicker);

        _deckPicker = new OptionButton { CustomMinimumSize = new Vector2(220, 32) };
        SvWbTheme.StyleButton(_deckPicker);
        SvWbTheme.StyleOptionPopup(_deckPicker);
        row.AddChild(_deckPicker);

        var hostBtn = new Button { Text = "🏠 创建并开始广播", CustomMinimumSize = new Vector2(180, 32) };
        SvWbTheme.StyleButton(hostBtn, isPrimary: true);
        hostBtn.Pressed += DoHost;
        row.AddChild(hostBtn);

        var doubleBtn = new Button { Text = "🖥 本机双开", CustomMinimumSize = new Vector2(130, 32) };
        SvWbTheme.StyleButton(doubleBtn);
        // 一键双开：本实例先建房（若还没建），再用同一个 exe 起第二实例自动连 127.0.0.1。
        doubleBtn.Pressed += DoLocalDoubleLaunch;
        row.AddChild(doubleBtn);
        box.AddChild(row);

        _ipList = new VBoxContainer();
        _ipList.AddThemeConstantOverride("separation", 3);
        box.AddChild(_ipList);

        return box;
    }

    private void RefreshIpList()
    {
        if (_ipList == null) return;
        foreach (var c in _ipList.GetChildren()) { _ipList.RemoveChild(c); c.QueueFree(); }

        var hint = new Label { Text = "本机地址（把 Radmin 那条发给好友即可远程直连）：" };
        hint.AddThemeFontSizeOverride("font_size", 11);
        hint.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        _ipList.AddChild(hint);

        var addrs = LanNetworkHelper.GetLocalIpv4Addresses();
        if (addrs.Count == 0)
        {
            var none = new Label { Text = "（未检测到可用网卡）" };
            none.AddThemeFontSizeOverride("font_size", 11);
            _ipList.AddChild(none);
            return;
        }

        foreach (var (ip, tag) in addrs)
        {
            var r = new HBoxContainer();
            r.AddThemeConstantOverride("separation", 8);

            var lbl = new Label { Text = ip + "   [" + tag + "]", SizeFlagsHorizontal = SizeFlags.ExpandFill };
            lbl.AddThemeFontSizeOverride("font_size", 12);
            r.AddChild(lbl);

            var cp = new Button { Text = "📋 复制 IP", CustomMinimumSize = new Vector2(100, 26) };
            SvWbTheme.StyleButton(cp);
            string captured = ip;
            cp.Pressed += () =>
            {
                DisplayServer.ClipboardSet(captured);
                if (_status != null) _status.Text = "已复制 " + captured;
            };
            r.AddChild(cp);

            _ipList.AddChild(r);
        }
    }

    /// 与下拉框下标对应的牌组缓存（RefreshDecks 填充）。
    private readonly List<ShadowverseFan.KernelV3.Packs.ConstructedDeck> _filteredDecks = new();

    private void RefreshDecks()
    {
        if (_poolPicker == null || _deckPicker == null) return;
        _poolPicker.Clear();
        _poolPicker.AddItem("① 先选卡池…", 0);

        var pools = _store.PoolConfigs.Keys.OrderBy(x => x, StringComparer.Ordinal).ToList();
        for (int i = 0; i < pools.Count; i++) _poolPicker.AddItem(pools[i], i + 1);

        RefreshDecks(-1);
    }

    /// 严格先选卡池：牌组下拉只列出**属于该卡池且校验合法**的牌组。
    private void RefreshDecks(long poolIdx)
    {
        if (_deckPicker == null) return;
        _deckPicker.Clear();
        _filteredDecks.Clear();
        _deckPicker.AddItem("② 选择该卡池下的出战牌组…", 0);

        if (poolIdx <= 0) return;
        string poolId = _poolPicker.GetItemText((int)poolIdx);
        var poolView = _store.GetPoolView(poolId);
        if (poolView == null) return;

        foreach (var d in _store.SavedDecks.Where(
                     x => string.Equals(x.PoolId, poolId, StringComparison.OrdinalIgnoreCase)))
        {
            try
            {
                // 不合法的牌组（张数不足/同名超限/职业不符）直接不列。
                ShadowverseFan.KernelV3.Packs.DeckRuleResolver.ResolveAndValidate(d, poolView);
            }
            catch { continue; }

            _filteredDecks.Add(d);
            _deckPicker.AddItem(d.Name, _filteredDecks.Count);
        }
    }

    private void DoHost()
    {
        if (_poolPicker.Selected <= 0)
        {
            if (_status != null) _status.Text = "✘ 请先选择赛制卡池";
            return;
        }
        if (_deckPicker.Selected <= 0)
        {
            if (_status != null) _status.Text = "✘ 请选择该卡池下的出战牌组";
            return;
        }
        var deck = _filteredDecks[_deckPicker.Selected - 1];
        string poolId = _poolPicker.GetItemText(_poolPicker.Selected);

        _hostCreated = true;
        OnHostRoom?.Invoke(poolId, deck);
    }

    // ---------------------------------------------------------------- 本机双开

    /// 一键本机双开：用当前 exe 再起一个进程，带上 --join-local=&lt;卡池&gt;。
    private void DoLocalDoubleLaunch()
    {
        if (_poolPicker.Selected <= 0)
        {
            if (_status != null) _status.Text = "✘ 请先选择赛制卡池，再点「本机双开」";
            return;
        }
        if (_deckPicker.Selected <= 0)
        {
            if (_status != null) _status.Text = "✘ 请选择该卡池下的出战牌组，再点「本机双开」";
            return;
        }
        string poolId = _poolPicker.GetItemText(_poolPicker.Selected);

        // exe 路径取不到就明确阻塞，绝不伪造一个「看起来能跑」的启动。
        string exe = ResolveCurrentExe();
        if (exe == null)
        {
            if (_status != null)
                _status.Text = "✘ 本机双开阻塞：无法可靠取得当前可执行文件路径（OS.GetExecutablePath / Environment.ProcessPath 均不可用）";
            return;
        }

        // 先建房：BeginHosting 是同步的，监听就绪后再起第二实例，避免连接竞态。
        // 大厅随即被隐藏并 Swap 到房间界面，但本方法仍在同一个调用栈里继续执行。
        if (!_hostCreated) DoHost();

        try
        {
            var psi = new ProcessStartInfo { FileName = exe, UseShellExecute = false };
            foreach (var a in BuildLocalLaunchArgs(poolId)) psi.ArgumentList.Add(a);
            Process.Start(psi);
            if (_status != null)
                _status.Text = "✔ 已启动本机第二实例（127.0.0.1 · " + poolId + "），将自动加入房间";
        }
        catch (Exception ex)
        {
            if (_status != null) _status.Text = "✘ 本机双开失败：" + ex.Message;
        }
    }

    /// 取当前进程的可执行文件；两条可靠来源都拿不到就返回 null。
    private static string ResolveCurrentExe()
    {
        string exe = null;
        try { exe = OS.GetExecutablePath(); } catch { }
        if (!IsUsableExe(exe))
        {
            try { exe = System.Environment.ProcessPath; } catch { exe = null; }
        }
        return IsUsableExe(exe) ? exe : null;
    }

    private static bool IsUsableExe(string path)
        => !string.IsNullOrWhiteSpace(path) && File.Exists(path);

    /// 第二实例参数：编辑器里运行时须带 --path 指向本项目；
    private static List<string> BuildLocalLaunchArgs(string poolId)
    {
        var args = new List<string>();
        if (OS.HasFeature("editor"))
        {
            args.Add("--path");
            args.Add(ProjectSettings.GlobalizePath("res://"));
        }
        args.Add("--");
        args.Add("--join-local=" + Uri.EscapeDataString(poolId ?? ""));
        return args;
    }

    /// 第二实例入口：自动选同卡池 + 该卡池第一副合法牌组，直连 127.0.0.1。
    public void AutoJoinLocal(string poolId)
    {
        _autoJoinPoolId = poolId ?? "";
        CallDeferred(MethodName.DoAutoJoinLocal);
    }

    private void DoAutoJoinLocal()
    {
        int poolIdx = -1;
        for (int i = 1; i < _poolPicker.ItemCount; i++)
        {
            if (string.Equals(_poolPicker.GetItemText(i), _autoJoinPoolId,
                              StringComparison.OrdinalIgnoreCase))
            {
                poolIdx = i;
                break;
            }
        }
        if (poolIdx < 0)
        {
            if (_status != null) _status.Text = "✘ 本机双开：本机找不到卡池 [" + _autoJoinPoolId + "]";
            return;
        }

        _poolPicker.Select(poolIdx);
        RefreshDecks(poolIdx);
        if (_filteredDecks.Count == 0)
        {
            if (_status != null) _status.Text = "✘ 本机双开：卡池 [" + _autoJoinPoolId + "] 下没有合法牌组";
            return;
        }

        _deckPicker.Select(1);
        if (_manualIp != null) _manualIp.Text = "127.0.0.1";
        DoJoinManual();
    }

    // ---------------------------------------------------------------- 加入

    private Control BuildJoinSection()
    {
        var box = new VBoxContainer();
        box.AddThemeConstantOverride("separation", 6);

        var head = new Label { Text = "加入房间（作为客机）" };
        head.AddThemeFontSizeOverride("font_size", 14);
        head.AddThemeColorOverride("font_color", new Color("FDE68A"));
        box.AddChild(head);

        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 8);

        _manualIp = new LineEdit
        {
            PlaceholderText = "粘贴好友 IP（如 26.12.34.56）",
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        row.AddChild(_manualIp);

        var joinBtn = new Button { Text = "🔗 直连加入", CustomMinimumSize = new Vector2(130, 32) };
        SvWbTheme.StyleButton(joinBtn, isPrimary: true);
        joinBtn.Pressed += DoJoinManual;
        row.AddChild(joinBtn);

        var scanBtn = new Button { Text = "📡 扫描局域网", CustomMinimumSize = new Vector2(130, 32) };
        SvWbTheme.StyleButton(scanBtn);
        scanBtn.Pressed += () =>
        {
            _discovery.StartListening();
            if (_status != null) _status.Text = "正在扫描局域网房间…";
        };
        row.AddChild(scanBtn);
        box.AddChild(row);

        var scroll = new ScrollContainer { CustomMinimumSize = new Vector2(0, 160) };
        SvWbTheme.StyleScroll(scroll);
        _roomList = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        _roomList.AddThemeConstantOverride("separation", 4);
        scroll.AddChild(_roomList);
        box.AddChild(scroll);

        return box;
    }

    private void RefreshRooms()
    {
        if (_roomList == null) return;
        foreach (var c in _roomList.GetChildren()) { _roomList.RemoveChild(c); c.QueueFree(); }

        if (_discovery.Rooms.Count == 0)
        {
            var none = new Label { Text = "（暂未发现房间，点「扫描局域网」或直接粘贴 IP）" };
            none.AddThemeFontSizeOverride("font_size", 11);
            none.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
            _roomList.AddChild(none);
            return;
        }

        foreach (var kv in _discovery.Rooms.OrderBy(x => x.Key))
        {
            var info = kv.Value;
            var row = new HBoxContainer();
            row.AddThemeConstantOverride("separation", 8);

            var lbl = new Label
            {
                Text = info.HostName + "  " + info.Ip + ":" + info.Port + "   [" + info.PoolId + "]",
                SizeFlagsHorizontal = SizeFlags.ExpandFill,
            };
            lbl.AddThemeFontSizeOverride("font_size", 12);
            row.AddChild(lbl);

            var join = new Button { Text = "加入", CustomMinimumSize = new Vector2(80, 26) };
            SvWbTheme.StyleButton(join);
            var captured = info;
            // 走统一的 TryJoinRoom：它会先校验卡池一致性再发起连接。
            join.Pressed += () => TryJoinRoom(captured);
            row.AddChild(join);

            _roomList.AddChild(row);
        }
    }

    private void DoJoinManual()
    {
        string ip = (_manualIp?.Text ?? "").Trim();
        if (ip.Length == 0)
        {
            if (_status != null) _status.Text = "请先填写对方 IP";
            return;
        }

        // 加入前先把「卡池 + 牌组」两道校验做掉：
        // 卡池没选/牌组没选根本不该发起连接；选了之后本地指纹一致才准进。
        if (_poolPicker.Selected <= 0)
        {
            if (_status != null) _status.Text = "✘ 请先选择与房间相同的赛制卡池";
            return;
        }
        if (_deckPicker.Selected <= 0)
        {
            if (_status != null) _status.Text = "✘ 请选择该卡池下的出战牌组";
            return;
        }

        string poolId = _poolPicker.GetItemText(_poolPicker.Selected);
        var myDeck = _filteredDecks[_deckPicker.Selected - 1];
        var info = new LanRoomInfo
        {
            Ip = ip,
            Port = LanDiscoveryService.MatchPort,
            HostName = ip,
            PoolId = poolId,
        };
        PendingJoinDeck = myDeck;
        Shutdown();
        OnJoinRoom?.Invoke(info);
    }

    /// 本次加入使用的牌组（DeckManagementRoot 取走后清空）。
    public ShadowverseFan.KernelV3.Packs.ConstructedDeck PendingJoinDeck { get; private set; }


    /// 统一的加入入口：先校验「卡池相同 + 指纹一致 + 已选牌组」，再发起连接。
    private void TryJoinRoom(LanRoomInfo info)
    {
        if (info == null) return;

        if (_poolPicker.Selected <= 0 || _deckPicker.Selected <= 0)
        {
            if (_status != null) _status.Text = "✘ 请先在上方选择与房间一致的赛制卡池与出战牌组";
            return;
        }

        string myPoolId = _poolPicker.GetItemText(_poolPicker.Selected);

        // 广播包里的卡池与我们选的不一致 -> 直接拒绝，别让玩家进去才发现打不了。
        if (!string.IsNullOrEmpty(info.PoolId)
            && !string.Equals(myPoolId, info.PoolId, StringComparison.OrdinalIgnoreCase))
        {
            if (_status != null)
                _status.Text = "✘ 卡池不匹配：房间为 [" + info.PoolId + "]，你选的是 [" + myPoolId + "]";
            return;
        }

        // 指纹比对：把「改过卡包」的玩家挡在门外。
        if (!string.IsNullOrEmpty(info.PoolHashPrefix))
        {
            string localHash = ShadowverseFan.KernelV3.Net.PoolIntegrityHasher
                .ComputePoolHash(_store.GetPoolView(myPoolId));
            if (!string.Equals(localHash, info.PoolHashPrefix, StringComparison.OrdinalIgnoreCase))
            {
                if (_status != null)
                    _status.Text = "✘ 防作弊拦截：本地卡池 [" + myPoolId + "] 与房主不一致，拒绝加入";
                return;
            }
        }

        PendingJoinDeck = _filteredDecks[_deckPicker.Selected - 1];
        info.PoolId = myPoolId;
        Shutdown();
        OnJoinRoom?.Invoke(info);
    }

    private void Shutdown()
    {
        _discovery?.Stop();
    }

    public override void _ExitTree() => Shutdown();
}
```

### `src/Ui/Net/LanRoomView.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Net;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.Ui.Bridge;
using ShadowverseFan.Ui.Theme;
using ShadowverseFan.Ui.Widgets;

namespace ShadowverseFan.Ui.Net;

/// 独立「房间场景」：建房 / 加入成功后，房主与客机都停在这里。
public partial class LanRoomView : Control
{
    /// 房主发出 START 或客机收到 START：参数 = resolvedFirstPlayer。
    public event Action<int> OnStartMatchRequested;
    /// 点「离开房间」：由上层清理连接并回主菜单。
    public event Action OnLeaveRoom;

    private GameSessionStore _store;
    private AuthoritativeMatchHost _host;
    private RemoteBattleClient _client;
    private string _poolId = "";
    private string _poolHash = "";
    private ConstructedDeck _initialDeck;
    private bool _swappedToBattle;
    private int _startFirstPlayer;
    private LanDiscoveryService _discovery;

    /// 下拉框下标对应的合法牌组缓存；下标 0 是占位提示。
    private readonly List<ConstructedDeck> _decks = new();
    /// 本地准备按钮的目标状态。
    private bool _localReady;
    /// 网络线程只写这份快照，主线程通过 CallDeferred 消费。
    private NetRoomStateDto _latestRoom;

    private Label _poolLabel;
    private OptionButton _deckPicker;
    private Label _opponentDeckLabel;
    private Label _readyLabel;
    private Label _firstPlayerLabel;
    private Button _hostFirstBtn;
    private Button _hostSecondBtn;
    private Button _randomBtn;
    private Button _readyBtn;
    private Button _startBtn;
    private Label _status;

    /// 房主模式：host 非空；客机模式：client 非空，两者互斥。
    public void BootHostRoom(GameSessionStore store, string poolId, ConstructedDeck initialDeck,
                             AuthoritativeMatchHost host)
    {
        _store = store;
        _poolId = poolId;
        _initialDeck = initialDeck;
        _host = host;
        BuildUi(isHost: true);

        // 房主本地也要刷新：SetHostDeck / SetHostReady 等都会重新 PublishRoom。
        // 房主在房间等待期间直接广播，无需将大厅隐藏挂在后台（176 号文档 二.3）
        var poolView = _store.GetPoolView(_poolId);
        _poolHash = poolView != null ? PoolIntegrityHasher.ComputePoolHash(poolView) : "";
        _discovery = new LanDiscoveryService();
        _discovery.StartBroadcast(System.Environment.MachineName, LanDiscoveryService.MatchPort, _poolId, _poolHash);

        _host.RoomStateChanged += OnRoomState;
        _host.StartMatchRequested += OnStartMatch;
        RefreshFromRoom(_host.RoomState);
    }

    /// 客机模式：连接已发起，首包 ROOM 到达后房间信息才完整。
    public void BootGuestRoom(GameSessionStore store, string poolId, ConstructedDeck initialDeck,
                              RemoteBattleClient client)
    {
        _store = store;
        _poolId = poolId;
        _initialDeck = initialDeck;
        _client = client;
        BuildUi(isHost: false);

        _client.RoomStateReceived += OnRoomState;
        _client.StartMatchReceived += OnStartMatch;
        _client.Failed += OnClientFailed;

        // 客机连接态锁死：首包 ROOM 到达前禁用准备与牌组选择（176 号文档 二.3）
        if (_readyBtn != null) _readyBtn.Disabled = true;
        if (_deckPicker != null) _deckPicker.Disabled = true;
        if (_status != null)
        {
            _status.Text = "⏳ 正在连接房主并校验卡池指纹…";
            _status.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        }

        RefreshFromRoom(_client.LatestRoomState);
    }

    // ---------------------------------------------------------------- 界面

    private void BuildUi(bool isHost)
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;

        var bg = new AstralBackgroundCanvas();
        AddChild(bg);

        var panel = new PanelContainer();
        AddChild(panel);
        SvWbTheme.KeepCentered(this, panel, new Vector2(860, 600));
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.AccentGold, 14, 2, 20));

        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", 10);
        panel.AddChild(root);

        var title = new Label { Text = isHost ? "🏠 联机房间（房主）" : "🔗 联机房间（客机）" };
        title.AddThemeFontSizeOverride("font_size", 22);
        title.AddThemeColorOverride("font_color", new Color("FEF08A"));
        root.AddChild(title);

        _poolLabel = new Label { Text = "赛制卡池：" + _poolId };
        _poolLabel.AddThemeFontSizeOverride("font_size", 14);
        _poolLabel.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        root.AddChild(_poolLabel);

        if (isHost)
        {
            var ips = LanNetworkHelper.GetLocalIpv4Addresses();
            if (ips.Count > 0)
            {
                var ipRow = new HBoxContainer();
                ipRow.AddThemeConstantOverride("separation", 8);
                var ipHint = new Label { Text = "本机直连 IP：", CustomMinimumSize = new Vector2(100, 28) };
                ipHint.AddThemeFontSizeOverride("font_size", 13);
                ipHint.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
                ipRow.AddChild(ipHint);

                var ipFlow = new HFlowContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
                ipFlow.AddThemeConstantOverride("h_separation", 6);
                ipFlow.AddThemeConstantOverride("v_separation", 4);
                foreach (var item in ips)
                {
                    string targetIp = item.Ip;
                    var btn = new Button { Text = $"📋 {targetIp} ({item.Tag})" };
                    SvWbTheme.StyleButton(btn);
                    btn.Pressed += () =>
                    {
                        DisplayServer.ClipboardSet(targetIp);
                        if (_status != null) _status.Text = $"✔ 已复制 {targetIp} 到剪贴板";
                    };
                    ipFlow.AddChild(btn);
                }
                ipRow.AddChild(ipFlow);
                root.AddChild(ipRow);
            }
        }

        root.AddChild(new HSeparator());

        // ① 我方牌组：只列本卡池下校验合法的牌组，切换即时上报。
        var deckRow = new HBoxContainer();
        deckRow.AddThemeConstantOverride("separation", 8);
        var deckHint = new Label { Text = "我方出战牌组：", CustomMinimumSize = new Vector2(120, 32) };
        deckHint.AddThemeFontSizeOverride("font_size", 14);
        deckRow.AddChild(deckHint);

        _deckPicker = new OptionButton { CustomMinimumSize = new Vector2(360, 32) };
        SvWbTheme.StyleButton(_deckPicker);
        SvWbTheme.StyleOptionPopup(_deckPicker);
        _deckPicker.ItemSelected += OnDeckSelected;
        deckRow.AddChild(_deckPicker);
        root.AddChild(deckRow);
        RefreshDeckPicker();

        _opponentDeckLabel = new Label { Text = "对手牌组：等待对手…" };
        _opponentDeckLabel.AddThemeFontSizeOverride("font_size", 14);
        _opponentDeckLabel.AddThemeColorOverride("font_color", SvWbTheme.TextSecondary);
        root.AddChild(_opponentDeckLabel);

        _readyLabel = new Label { Text = "房主：○ 未准备    客机：○ 未准备" };
        _readyLabel.AddThemeFontSizeOverride("font_size", 14);
        root.AddChild(_readyLabel);

        root.AddChild(new HSeparator());

        // ② 先后手模式：只有房主可点；客机三个按钮只读，另有一行换算后的结论。
        var modeRow = new HBoxContainer();
        modeRow.AddThemeConstantOverride("separation", 8);
        var modeHint = new Label { Text = "先手模式：", CustomMinimumSize = new Vector2(120, 32) };
        modeHint.AddThemeFontSizeOverride("font_size", 14);
        modeRow.AddChild(modeHint);

        _hostFirstBtn = MakeModeButton("房主先手", FirstPlayerMode.HostFirst, isHost);
        _hostSecondBtn = MakeModeButton("客机先手", FirstPlayerMode.HostSecond, isHost);
        _randomBtn = MakeModeButton("随机", FirstPlayerMode.Random, isHost);
        modeRow.AddChild(_hostFirstBtn);
        modeRow.AddChild(_hostSecondBtn);
        modeRow.AddChild(_randomBtn);
        root.AddChild(modeRow);

        _firstPlayerLabel = new Label { Text = "我方先手" };
        _firstPlayerLabel.AddThemeFontSizeOverride("font_size", 15);
        _firstPlayerLabel.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        root.AddChild(_firstPlayerLabel);

        root.AddChild(new HSeparator());

        // ③ 准备 / 开始 / 离开。
        var actionRow = new HBoxContainer();
        actionRow.AddThemeConstantOverride("separation", 10);

        _readyBtn = new Button { Text = "✔ 准备", CustomMinimumSize = new Vector2(160, 38) };
        SvWbTheme.StyleButton(_readyBtn, isPrimary: true);
        _readyBtn.Pressed += OnReadyPressed;
        actionRow.AddChild(_readyBtn);

        _startBtn = new Button { Text = "⚔ 开始对战", CustomMinimumSize = new Vector2(180, 38) };
        SvWbTheme.StyleButton(_startBtn, isPrimary: true, SvWbTheme.AccentGold);
        _startBtn.Pressed += OnStartPressed;
        _startBtn.Visible = isHost;
        actionRow.AddChild(_startBtn);

        var leave = new Button { Text = "← 离开房间", CustomMinimumSize = new Vector2(160, 38) };
        SvWbTheme.StyleButton(leave);
        leave.Pressed += () =>
        {
            _discovery?.Stop();
            OnLeaveRoom?.Invoke();
        };
        actionRow.AddChild(leave);
        root.AddChild(actionRow);

        _status = new Label { Text = "房间已就绪" };
        _status.AddThemeFontSizeOverride("font_size", 12);
        _status.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        _status.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        root.AddChild(_status);
    }

    private Button MakeModeButton(string text, FirstPlayerMode mode, bool isHost)
    {
        var b = new Button
        {
            Text = text,
            CustomMinimumSize = new Vector2(150, 32),
            ToggleMode = true,
            Disabled = !isHost,
        };
        SvWbTheme.StyleButton(b);
        // 客机没有 SetFirstPlayerMode 上行消息：三个按钮只读，仅反映房主设置。
        if (isHost) b.Pressed += () => _host?.SetFirstPlayerMode(mode);
        return b;
    }

    /// 与大厅同一套严格校验：只列本卡池且 ResolveAndValidate 通过的牌组。
    private void RefreshDeckPicker()
    {
        if (_deckPicker == null || _store == null) return;
        _deckPicker.Clear();
        _decks.Clear();
        _deckPicker.AddItem("选择本卡池下的出战牌组…", 0);

        var poolView = _store.GetPoolView(_poolId);
        if (poolView == null) return;

        foreach (var d in _store.SavedDecks.Where(
                     x => string.Equals(x.PoolId, _poolId, StringComparison.OrdinalIgnoreCase)))
        {
            try
            {
                var profile = DeckRuleResolver.ResolveAndValidate(d, poolView);
                if (profile == null || !profile.IsValid) continue;
            }
            catch { continue; }

            _decks.Add(d);
            _deckPicker.AddItem(d.Name, _decks.Count);
        }

        int idx = _decks.FindIndex(x => string.Equals(x.DeckId, _initialDeck?.DeckId, StringComparison.Ordinal));
        if (idx >= 0) _deckPicker.Select(idx + 1);
    }

    /// 切换牌组立刻上报，不等点开始；房主/客机各自走各自的上行。
    private void OnDeckSelected(long idx)
    {
        int i = (int)idx - 1;
        if (i < 0 || i >= _decks.Count) return;
        var deck = _decks[i];

        _localReady = false;
        if (_host != null) _host.SetHostDeck(deck);
        else _client?.SubmitDeck(deck);
        // 换牌组后服务端会强制取消该方准备，本地按钮同步回「准备」。
        UpdateReadyButton();
    }

    private void OnReadyPressed()
    {
        _localReady = !_localReady;
        if (_host != null) _host.SetHostReady(_localReady);
        else _client?.SetReady(_localReady);
        UpdateReadyButton();
    }

    private void UpdateReadyButton()
    {
        if (_readyBtn == null) return;
        _readyBtn.Text = _localReady ? "↩ 取消准备" : "✔ 准备";
    }

    private void OnStartPressed()
    {
        if (_host == null || !_host.CanStartMatch) return;
        _host.StartMatch();
    }

    // ---------------------------------------------------------------- 网络事件

    /// 网络线程回调：只暂存快照，Godot 场景树的改动必须切回主线程。
    private void OnRoomState(NetRoomStateDto room)
    {
        _latestRoom = room;
        CallDeferred(MethodName.ApplyRoomStateOnMainThread);
    }

    private void ApplyRoomStateOnMainThread()
    {
        var room = _latestRoom;
        if (room == null || _swappedToBattle) return;
        RefreshFromRoom(room);
    }

    /// START 到达：只记下 firstPlayer 并切主线程，绝不在此建对局。
    private void OnStartMatch(int firstPlayer)
    {
        _startFirstPlayer = firstPlayer;
        CallDeferred(MethodName.EmitStartOnMainThread);
    }

    private void EmitStartOnMainThread()
    {
        if (_swappedToBattle) return;
        _swappedToBattle = true;
        _discovery?.Stop();
        OnStartMatchRequested?.Invoke(_startFirstPlayer);
    }

    private void OnClientFailed(string message)
    {
        _failedMessage = message;
        CallDeferred(MethodName.ApplyFailureOnMainThread);
    }

    private string _failedMessage;

    private void ApplyFailureOnMainThread()
    {
        if (_status != null)
        {
            _status.Text = "✘ " + (_failedMessage ?? "连接中断或卡池指纹校验失败");
            _status.AddThemeColorOverride("font_color", new Color("DC2626"));
        }
        if (_readyBtn != null) _readyBtn.Disabled = true;
        if (_deckPicker != null) _deckPicker.Disabled = true;
    }

    /// 按房间快照刷新全部只读信息与按钮可用性。
    private void RefreshFromRoom(NetRoomStateDto room)
    {
        if (room == null || _swappedToBattle) return;
        _latestRoom = room;
        if (_poolLabel != null && !string.IsNullOrEmpty(room.PoolId))
            _poolLabel.Text = "赛制卡池：" + room.PoolId;

        bool isHost = _host != null;
        string mine = isHost ? room.HostDeckName : room.GuestDeckName;
        string foe = isHost ? room.GuestDeckName : room.HostDeckName;
        if (_opponentDeckLabel != null)
            _opponentDeckLabel.Text = "对手牌组：" + (string.IsNullOrEmpty(foe) ? "等待对手…" : foe)
                                     + "    我方牌组：" + (string.IsNullOrEmpty(mine) ? "未选择" : mine);

        if (_readyLabel != null)
            _readyLabel.Text = "房主：" + ReadyText(room.HostReady)
                             + "    客机：" + ReadyText(room.GuestReady);

        _localReady = isHost ? room.HostReady : room.GuestReady;
        UpdateReadyButton();

        // 客机握手并收到有效房间数据后解锁
        if (!isHost && !string.IsNullOrEmpty(room.PoolId) && string.IsNullOrEmpty(_failedMessage))
        {
            if (_readyBtn != null) _readyBtn.Disabled = false;
            if (_deckPicker != null) _deckPicker.Disabled = false;
        }

        if (isHost && _discovery != null)
        {
            if (room.GuestJoined) _discovery.Stop();
            else if (!_discovery.IsBroadcasting)
            {
                _discovery.StartBroadcast(System.Environment.MachineName, LanDiscoveryService.MatchPort, _poolId, _poolHash);
            }
        }

        // 客机换算成自己的视角：房主先手=我方后手，客机先手=我方先手，随机按解析结果。
        if (_firstPlayerLabel != null)
            _firstPlayerLabel.Text = DescribeFirstPlayer(room, isHost);

        if (_hostFirstBtn != null)
        {
            _hostFirstBtn.ButtonPressed = room.FirstMode == FirstPlayerMode.HostFirst;
            _hostSecondBtn.ButtonPressed = room.FirstMode == FirstPlayerMode.HostSecond;
            _randomBtn.ButtonPressed = room.FirstMode == FirstPlayerMode.Random;
        }

        if (_startBtn != null)
            _startBtn.Disabled = !(_host?.CanStartMatch ?? false);

        if (_status != null) _status.Text = room.Status ?? "";
    }

    private static string ReadyText(bool ready) => ready ? "✔ 已准备" : "○ 未准备";

    private static string DescribeFirstPlayer(NetRoomStateDto room, bool isHost)
    {
        if (room.FirstMode == FirstPlayerMode.Random)
        {
            // Random 由权威端用确定性种子解析，双方拿到同一个 ResolvedFirstPlayer。
            bool iGoFirst = isHost
                ? room.ResolvedFirstPlayer == 0
                : room.ResolvedFirstPlayer == 1;
            return "随机（本局解析：我方" + (iGoFirst ? "先手" : "后手") + "）";
        }
        bool first = isHost
            ? room.FirstMode == FirstPlayerMode.HostFirst
            : room.FirstMode == FirstPlayerMode.HostSecond;
        return first ? "我方先手" : "我方后手";
    }

    public override void _ExitTree()
    {
        _discovery?.Stop();
        _discovery?.Dispose();
        _discovery = null;
        if (_host != null)
        {
            _host.RoomStateChanged -= OnRoomState;
            _host.StartMatchRequested -= OnStartMatch;
        }
        if (_client != null)
        {
            _client.RoomStateReceived -= OnRoomState;
            _client.StartMatchReceived -= OnStartMatch;
            _client.Failed -= OnClientFailed;
        }
    }
}
```

### `src/Ui/Net/RemoteBattleClient.cs`

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Net;

namespace ShadowverseFan.Ui.Net;

/// 客机端：把权威端下发的裁剪快照映射成本地只读镜像，驱动战斗界面演出。
public sealed class RemoteBattleClient : IDisposable
{
    private TcpClient _client;
    private NetworkStream _stream;
    private readonly StringBuilder _buf = new();
    private bool _running;

    public int MyPlayerId { get; private set; } = -1;

    /// 我方牌组（握手时上送以供权威端校验）。
    public ShadowverseFan.KernelV3.Packs.ConstructedDeck MyDeck { get; set; }

    /// 我方卡池指纹（握手时上送，权威端比对）。
    public string PoolHash { get; set; } = "";
    public bool Connected => _client?.Connected == true;

    /// 最近一次收到的快照。
    public NetStateSnapshot Latest { get; private set; }

    /// 收到新快照（UI 层据此刷新棋盘）。
    public event Action<NetStateSnapshot> SnapshotReceived;

    /// 房间状态更新（房主广播，客机只读）。
    public event Action<NetRoomStateDto> RoomStateReceived;

    /// 房主发出 START；参数 = ResolvedFirstPlayer（0=房主先手，1=客机先手）。
    public event Action<int> StartMatchReceived;

    /// 握手完成：拿到座位号，随后紧跟一包 ROOM。
    public event Action<int> HandshakeCompleted;

    /// 最近一次房间状态（引用赋值是原子的，网络线程写、UI 线程读）。
    public NetRoomStateDto RoomState { get; private set; } = new();
    /// 最近一次房间状态（UI 侧只读别名）。
    public NetRoomStateDto LatestRoomState => RoomState;

    /// 被服务端拒绝或断线。
    public event Action<string> Failed;

    public async Task<bool> ConnectAsync(string ip, int port, int seat)
    {
        try
        {
            _client = new TcpClient();
            await _client.ConnectAsync(ip, port);
            _stream = _client.GetStream();
            _running = true;

            // 握手要带上卡池指纹与我方牌组：权威端据此比对卡包是否被改过、
            // 牌组是否符合本卡池构筑规则。缺了这两项就等于放弃了铁律一。
            string deckJson = MyDeck != null ? JsonSerializer.Serialize(MyDeck) : "";
            await SendLine("HELLO|" + seat + "|" + (PoolHash ?? "") + "|" + deckJson);
            _ = Task.Run(ReceiveLoop);
            return true;
        }
        catch (Exception ex)
        {
            Failed?.Invoke("连接失败：" + ex.Message);
            return false;
        }
    }

    private async Task ReceiveLoop()
    {
        var raw = new byte[16384];
        try
        {
            while (_running && _client != null && _client.Connected)
            {
                int n = await _stream.ReadAsync(raw, 0, raw.Length);
                if (n <= 0) break;
                _buf.Append(Encoding.UTF8.GetString(raw, 0, n));

                while (true)
                {
                    string all = _buf.ToString();
                    int nl = all.IndexOf('\n');
                    if (nl < 0) break;
                    string line = all.Substring(0, nl);
                    _buf.Clear().Append(all.Substring(nl + 1));
                    if (line.Length == 0) continue;
                    HandleLine(line);
                }
            }
        }
        catch { }
        finally
        {
            _running = false;
            Failed?.Invoke("与服务端断开");
        }
    }

    private void HandleLine(string line)
    {
        if (line.StartsWith("ACK|"))
        {
            if (int.TryParse(line.Substring(4), out int pid))
            {
                MyPlayerId = pid;
                HandshakeCompleted?.Invoke(pid);
            }
            return;
        }
        if (line.StartsWith("ERR|"))
        {
            Failed?.Invoke(line.Substring(4));
            return;
        }
        if (line.StartsWith("ROOM|"))
        {
            try
            {
                var room = JsonSerializer.Deserialize<NetRoomStateDto>(line.Substring(5));
                if (room == null) return;
                RoomState = room;
                RoomStateReceived?.Invoke(room);
            }
            catch (Exception ex)
            {
                Failed?.Invoke("房间状态解析失败：" + ex.Message);
            }
            return;
        }
        if (line.StartsWith("START|"))
        {
            int first = int.TryParse(line.Substring(6).Trim(), out var f) ? f : 0;
            StartMatchReceived?.Invoke(first);
            return;
        }
        if (line.StartsWith("SNAP|"))
        {
            try
            {
                var snap = JsonSerializer.Deserialize<NetStateSnapshot>(line.Substring(5));
                if (snap == null) return;
                Latest = snap;
                SnapshotReceived?.Invoke(snap);
            }
            catch (Exception ex)
            {
                Failed?.Invoke("快照解析失败：" + ex.Message);
            }
        }
    }

    // ---------------------------------------------------------------- 房间阶段上行

    /// 切换我方牌组：交给房主即时校验，随后房主广播新的 ROOM。
    public void SubmitDeck(ShadowverseFan.KernelV3.Packs.ConstructedDeck deck)
    {
        MyDeck = deck;
        // 行协议按竖线分帧：把 JSON 里的竖线换成等价转义，线路上不出现分隔符。
        _ = SendLine("DECK|" + JsonSerializer.Serialize(deck).Replace("|", "\\u007C"));
    }

    /// 切换准备状态；先手模式只有房主能改，客机无此上行消息。
    public void SetReady(bool ready) => _ = SendLine(ready ? "READY|1" : "READY|0");

    // ---------------------------------------------------------------- 上行意图

    public Task SendAction(NetActionPacket a) => SendLine("ACTION|" + JsonSerializer.Serialize(a));

    public Task PlayCard(int entityId)
        => SendAction(new NetActionPacket { Kind = NetActionKind.PlayCard, EntityId = entityId });

    public Task Attack(int attackerId, int targetId)
        => SendAction(new NetActionPacket { Kind = NetActionKind.Attack, EntityId = attackerId, TargetId = targetId });

    public Task Evolve(int entityId, bool super)
        => SendAction(new NetActionPacket { Kind = NetActionKind.Evolve, EntityId = entityId, Flag = super });

    public Task EngageAmulet(int entityId)
        => SendAction(new NetActionPacket { Kind = NetActionKind.EngageAmulet, EntityId = entityId });

    public Task EndTurn()
        => SendAction(new NetActionPacket { Kind = NetActionKind.EndTurn });

    public Task UseExtraPp()
        => SendAction(new NetActionPacket { Kind = NetActionKind.UseExtraPp });

    public Task CancelPending()
        => SendAction(new NetActionPacket { Kind = NetActionKind.CancelPending });

    public Task SubmitChoice(int choiceId, params int[] selected)
        => SendAction(new NetActionPacket { Kind = NetActionKind.SubmitChoice, ChoiceId = choiceId, Selected = selected });

    public Task Fuse(int baseEntityId, IEnumerable<int> materialIds)
        => SendAction(new NetActionPacket { Kind = NetActionKind.FuseCards, EntityId = baseEntityId, Selected = materialIds?.ToArray() ?? Array.Empty<int>() });

    private async Task SendLine(string line)
    {
        if (_stream == null) return;
        try
        {
            byte[] b = Encoding.UTF8.GetBytes(line + "\n");
            await _stream.WriteAsync(b, 0, b.Length);
        }
        catch { }
    }

    public void Dispose()
    {
        _running = false;
        try { _client?.Close(); } catch { }
        _client = null;
        _stream = null;
    }
}
```

### `src/Ui/Theme/SvWbTheme.cs`

```csharp
using System;
using System.Text.RegularExpressions;
using Godot;

namespace ShadowverseFan.Ui.Theme;

/// 《影之诗：超凡世界》暗黑玻璃风（SV:WB Dark Glass）全局样式工厂。
public static class SvWbTheme
{
    // ---- 核心背景与面板色 ----
    public static readonly Color BgAbyss      = new("090D16");
    public static readonly Color BgPanel      = new(0.07f, 0.09f, 0.15f, 0.94f);
    public static readonly Color BgSurface    = new("1A2234");
    public static readonly Color BgHover      = new("243048");
    public static readonly Color BgPressed    = new("0F172A");

    // ---- 边框与强调色 ----
    public static readonly Color BorderSubtle = new("2A3652");
    public static readonly Color AccentCyan   = new("00E5FF");
    public static readonly Color AccentGold   = new("F59E0B");
    public static readonly Color AccentPurple = new("C084FC");

    // ---- 语义状态色 ----
    public static readonly Color StatusValid  = new("10B981");
    public static readonly Color StatusWarn   = new("F59E0B");
    public static readonly Color StatusDanger = new("EF4444");

    // ---- 文本色 ----
    public static readonly Color TextPrimary  = new("F8FAFC");
    public static readonly Color TextSecondary= new("CBD5E1");
    public static readonly Color TextMuted    = new("64748B");

    /// 获取八大职业的代表主题色。
    public static Color ClanColor(string clanName)
    {
        string k = (clanName ?? "").Trim();
        return k switch
        {
            "精灵" => new Color("10B981"),
            "皇家护卫" => new Color("EAB308"),
            "巫师" => new Color("6366F1"),
            "龙族" => new Color("EF4444"),
            "梦魇" => new Color("A855F7"),
            "主教" => new Color("FDE047"),
            "超越者" => new Color("06B6D4"),
            "中立" => new Color("94A3B8"),
            _ => HashColor(k),
        };
    }

    /// 自定义职业：按名字哈希稳定取色（同名永远同色，不同名尽量不同）。
    private static Color HashColor(string name)
    {
        if (string.IsNullOrEmpty(name)) return new Color("94A3B8");
        unchecked
        {
            int h = 17;
            foreach (char c in name) h = h * 31 + c;
            float hue = (h & 0x7FFFFFFF) % 360;
            return Color.FromHsv(hue, 0.55f, 0.85f);
        }
    }

    /// 职业名的显示形式。
    public static string ClanDisplayZh(string clanName) => clanName ?? "";

    /// 创建标准磨砂暗色面板 StyleBox。
    public static StyleBoxFlat MakePanelBox(
        Color? bg = null, Color? border = null,
        int radius = 8, int borderWidth = 1, int shadowSize = 6)
    {
        return new StyleBoxFlat
        {
            BgColor = bg ?? BgPanel,
            BorderColor = border ?? BorderSubtle,
            CornerRadiusTopLeft = radius,
            CornerRadiusTopRight = radius,
            CornerRadiusBottomLeft = radius,
            CornerRadiusBottomRight = radius,
            BorderWidthLeft = borderWidth,
            BorderWidthRight = borderWidth,
            BorderWidthTop = borderWidth,
            BorderWidthBottom = borderWidth,
            ShadowColor = new Color(0, 0, 0, 0.45f),
            ShadowSize = shadowSize,
            ContentMarginLeft = 12,
            ContentMarginRight = 12,
            ContentMarginTop = 8,
            ContentMarginBottom = 8,
        };
    }

    /// 为 Button 挂载超凡世界风格的完整状态集。
    ///   1. 填充色不能按 accent 的分通道乘系数（旧写法 accent.R*0.22 等），
    ///   2. 必须覆盖 focus —— Godot 默认主题会给获得焦点的按钮画一圈
    ///   3. 按下态不能只加深，还要把描边换成金色，给一个明确的点击反馈。
    public static void StyleButton(Button btn, bool isPrimary = false, Color? customAccent = null)
    {
        Color accent = customAccent ?? (isPrimary ? AccentGold : BorderSubtle);
        bool lit = isPrimary || customAccent.HasValue;

        // 深海军蓝底：比 BgSurface 更沉，让描边与文字浮起来
        Color fill       = new("141C2E");
        Color fillHover  = new("1E2A42");
        Color fillPress  = new("0B1120");
        Color fillDis    = new("0F1420");

        Color border     = lit ? accent : new Color("2A3652");
        Color borderHov  = lit ? Brighten(accent, 1.35f) : AccentCyan;
        Color borderPrs  = AccentGold;

        btn.AddThemeStyleboxOverride("normal",
            ButtonBox(fill, border, lit ? 2 : 1, lit ? 6 : 0, lit ? accent : null));
        btn.AddThemeStyleboxOverride("hover",
            ButtonBox(fillHover, borderHov, 2, 12, borderHov));
        btn.AddThemeStyleboxOverride("pressed",
            ButtonBox(fillPress, borderPrs, 2, 2, null));
        btn.AddThemeStyleboxOverride("disabled",
            ButtonBox(fillDis, new Color("1B2436"), 1, 0, null));
        // 关键：不覆盖会露出 Godot 默认的焦点蓝框
        btn.AddThemeStyleboxOverride("focus",
            ButtonBox(fillHover, borderHov, 2, 10, borderHov));

        btn.AddThemeColorOverride("font_color", lit ? Brighten(accent, 1.9f) : TextPrimary);
        btn.AddThemeColorOverride("font_hover_color", Colors.White);
        btn.AddThemeColorOverride("font_pressed_color", new Color("FDE68A"));
        btn.AddThemeColorOverride("font_focus_color", Colors.White);
        btn.AddThemeColorOverride("font_disabled_color", TextMuted);
        btn.MouseDefaultCursorShape = Control.CursorShape.PointingHand;
    }

    /// 把颜色朝白色提亮（factor &gt; 1 变亮，&lt; 1 变暗）。
    public static Color Brighten(Color c, float factor)
        => new(Math.Min(1f, c.R * factor), Math.Min(1f, c.G * factor), Math.Min(1f, c.B * factor), c.A);

    /// 按钮专用的圆角盒。
    public static StyleBoxFlat ButtonBox(Color bg, Color border, int borderWidth,
                                        int glow, Color? glowColor)
    {
        return new StyleBoxFlat
        {
            BgColor = bg,
            BorderColor = border,
            CornerRadiusTopLeft = 10,
            CornerRadiusTopRight = 10,
            CornerRadiusBottomLeft = 10,
            CornerRadiusBottomRight = 10,
            BorderWidthLeft = borderWidth,
            BorderWidthRight = borderWidth,
            BorderWidthTop = borderWidth,
            BorderWidthBottom = borderWidth,

            // 顶部一道更亮的描边，模拟光源从上方打下来
            AntiAliasing = true,

            ShadowColor = glowColor.HasValue
                ? new Color(glowColor.Value.R, glowColor.Value.G, glowColor.Value.B, 0.38f)
                : new Color(0, 0, 0, 0.40f),
            ShadowSize = glow,
            ShadowOffset = new Vector2(0, 1),

            ContentMarginLeft = 18,
            ContentMarginRight = 18,
            ContentMarginTop = 10,
            ContentMarginBottom = 10,
        };
    }

    /// OptionButton / 任意按钮的**弹出菜单**换肤。
    public static void StyleOptionPopup(OptionButton picker)
    {
        if (picker == null) return;

        // OptionButton.FitToLongestItem 默认为 true：一旦把几百张卡塞进去，
        // 整行被顶出屏幕右边界。这里全局锁死，过长文字用省略号。
        picker.FitToLongestItem = false;
        picker.ClipText = true;
        picker.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;

        var popup = picker.GetPopup();
        if (popup == null) return;

        var panel = new StyleBoxFlat
        {
            BgColor = new Color("131A29"),
            BorderColor = new Color("2E3B57"),
            CornerRadiusTopLeft = 8,
            CornerRadiusTopRight = 8,
            CornerRadiusBottomLeft = 8,
            CornerRadiusBottomRight = 8,
            BorderWidthLeft = 1, BorderWidthRight = 1,
            BorderWidthTop = 1, BorderWidthBottom = 1,
            ShadowColor = new Color(0, 0, 0, 0.55f),
            ShadowSize = 12,
            ContentMarginLeft = 6,
            ContentMarginRight = 6,
            ContentMarginTop = 6,
            ContentMarginBottom = 6,
        };
        var hover = new StyleBoxFlat
        {
            BgColor = new Color("243048"),
            CornerRadiusTopLeft = 6,
            CornerRadiusTopRight = 6,
            CornerRadiusBottomLeft = 6,
            CornerRadiusBottomRight = 6,
        };
        var separator = new StyleBoxLine { Color = new Color("2E3B57"), Thickness = 1 };

        popup.AddThemeStyleboxOverride("panel", panel);
        popup.AddThemeStyleboxOverride("hover", hover);
        popup.AddThemeStyleboxOverride("separator", separator);
        popup.AddThemeColorOverride("font_color", TextSecondary);
        popup.AddThemeColorOverride("font_hover_color", Colors.White);
        popup.AddThemeColorOverride("font_disabled_color", TextMuted);
        popup.AddThemeFontSizeOverride("font_size", 13);
    }

    /// 给滚动容器换上暗色细滚动条。
    public static void StyleScroll(ScrollContainer scroll)
    {
        if (scroll == null) return;

        scroll.AddThemeStyleboxOverride("panel", new StyleBoxEmpty());

        // 滚动条是容器内部的 VScrollBar / HScrollBar 子节点，
        // 主题覆盖必须打到子节点上才生效。
        ApplyScrollBar(scroll.GetNodeOrNull<VScrollBar>("VScrollBar"));
        ApplyScrollBar(scroll.GetNodeOrNull<HScrollBar>("HScrollBar"));
    }

    private static void ApplyScrollBar(ScrollBar bar)
    {
        if (bar == null) return;

        bar.AddThemeStyleboxOverride("scroll", new StyleBoxEmpty());
        bar.AddThemeStyleboxOverride("grabber", ScrollGrabber("2E3B57"));
        bar.AddThemeStyleboxOverride("grabber_highlight", ScrollGrabber("4A5C82"));
        bar.AddThemeStyleboxOverride("grabber_pressed", ScrollGrabber(AccentGold.ToHtml(false)));
    }

    private static StyleBoxFlat ScrollGrabber(string hex) => new()
    {
        BgColor = new Color(hex),
        CornerRadiusTopLeft = 4,
        CornerRadiusTopRight = 4,
        CornerRadiusBottomLeft = 4,
        CornerRadiusBottomRight = 4,
    };

    /// 把 ChineseCardPrinter 输出的纯文本转成带高亮的 BBCode。
    /// 顺序有讲究：【构筑规则】必须先替换 —— 否则它会被通用的
    public static string FormatFullCardText(
        KernelV3.Ast.CardDef def, KernelV3.Lang.ChineseCardPrinter printer)
    {
        if (def == null || printer == null) return "";
        var sb = new System.Text.StringBuilder(FormatRichCardText(printer.PrintCard(def)));

        void AppendSub(string tag, KernelV3.Ast.CardDef sub, bool showCost)
        {
            if (sub?.Abilities == null || sub.Abilities.Count == 0) return;
            string head = showCost
                ? "【" + tag + " (" + sub.BaseCost + "费)】"
                : "【" + tag + "：" + (sub.NameChs ?? sub.Name) + "】";
            sb.Append("\n[color=#38BDF8][b]").Append(head).Append("[/b][/color]\n")
              .Append(FormatRichCardText(printer.PrintCard(sub)));
        }
        AppendSub("激奏", def.AccelerateDef, true);
        AppendSub("结晶", def.CrystallizeDef, true);
        AppendSub("关联纹章", def.CrestDef, false);
        AppendSub("关联信仰", def.FaithDef, false);
        return sb.ToString();
    }

    /// 纯显示层：把 AST 规范文本 / 对局日志里的 #卡牌ID 换成高亮卡名。
    /// ⚠ 必须与 AstCodeEdit.GradientAstHighlighter.TokenRegex **逐字一致**。
    private static readonly Regex AstPreviewTokenRegex = new(
        @"(?<comment>//.*$)" +
        @"|(?<str>""[^""]*""|【[^】]+】|《[^》]+》)" +
        @"|(?<card>#\d+\b)" +
        @"|(?<slot>\$[a-zA-Z0-9_]+|\b(?:ctr|prop|sum|split|trait|clan):[a-zA-Z0-9_\u4e00-\u9fa5]+)" +
        @"|(?<trig>\b(?:fanfare|last_words|evolve|super_evolve|strike|clash|engage|aura|turn_start|turn_end|crest|faith|accelerate|crystallize|on_\w+|Fanfare|Last\s+Words|Evolve|Super-Evolve|Strike|Clash|Engage|Activate|Countdown|Necromancy|Earth\s+Rite|Combo|Rally|Overflow|Wrath|Spellboost|Skybound\s+Art|Super\s+Skybound\s+Art|Enhance|Fuse|Reanimate|Invoke)\b:?)" +
        @"|(?<act>\b(?:card|deck_mod|keywords|deal|draw|restore|summon|add_to_hand|destroy|banish|discard|bounce|buff|set_stats|grant_keyword|remove_keyword|discover|reanimate|gain_crest|if|elif|else|repeat|for_each|modes|option|pay|where|counter|select|transform|invoke_ability|grant_ability|move|give|gain|damage|life|leader|followers?|amulets?|spells?|cards?)\b)" +
        @"|(?<kw>\b(?:ward|rush|storm|bane|drain|ambush|intimidate|barrier|ignores_ward|free_evolve|free_super_evolve|immune_\w+|cannot_\w+|Ward|Rush|Storm|Bane|Drain|Ambush|Aura|Intimidate|Barrier)\b)" +
        @"|(?<tgt>\b(?:self|opponent|any|board|hand|deck|cemetery|banished|crest_area|ex_area|All|Choose|Random|First|Last|Distinct|Follower|Spell|Amulet|Crest|Faith|Leader|ThisTurn|Permanent|UntilEndOfOpponentTurn)\b)" +
        @"|(?<num>[+-]?\d+(?:/[+-]?\d+)?)",
        RegexOptions.Compiled | RegexOptions.Multiline);

    /// AST 规范形预览 -> BBCode。
    public static string FormatAstWithCardNames(
        string rawAstText, Func<int, KernelV3.Ast.CardDef> cardLookup = null)
    {
        if (string.IsNullOrEmpty(rawAstText)) return "";

        var sb = new System.Text.StringBuilder(rawAstText.Length * 8);
        int lastIdx = 0;

        // 普通片段：整句奶白 -> 鎏金渐变（浅淡，不抢 token 的视觉）。
        void FlushPlain(string plain)
        {
            if (string.IsNullOrEmpty(plain)) return;
            sb.Append(WrapSentenceGradient(plain.Replace("[", "[lb]"), GradGold.Light, GradGold.Main));
        }

        foreach (Match m in AstPreviewTokenRegex.Matches(rawAstText))
        {
            if (!m.Success || m.Length == 0) continue;
            if (m.Index > lastIdx) FlushPlain(rawAstText.Substring(lastIdx, m.Index - lastIdx));

            if (m.Groups["card"].Success && int.TryParse(m.Value.AsSpan(1), out int cid))
            {
                var def = cardLookup?.Invoke(cid);
                string name = def != null
                    ? (!string.IsNullOrWhiteSpace(def.NameChs) ? def.NameChs : def.Name)
                    : KernelV3.Packs.AuthoritativeNames.ChineseOf(cid);

                if (string.IsNullOrWhiteSpace(name))
                    sb.Append(WrapSentenceGradient(m.Value, new Color("FEF08A"), new Color("EAB308")));
                else
                    sb.Append("[bgcolor=#1E293B]")
                      .Append(WrapSentenceGradient("《" + name + "》", GradCyan.Light, new Color("38BDF8"), bold: true))
                      .Append("[color=#64748B](#").Append(cid).Append(")[/color][/bgcolor]");
            }
            else if (m.Groups["comment"].Success)
            {
                sb.Append(WrapSentenceGradient(m.Value.Replace("[", "[lb]"),
                    new Color("94A3B8"), new Color("475569")));
            }
            else
            {
                var (light, main, bold) = m.Groups["trig"].Success ? (new Color("FFF9DB"), new Color("F59E0B"), true)
                                        : m.Groups["act"].Success  ? (GradPurple.Light, GradPurple.Main, true)
                                        : m.Groups["slot"].Success ? (GradCrimson.Light, new Color("FB7185"), false)
                                        : (m.Groups["kw"].Success || m.Groups["str"].Success)
                                              ? (GradGreen.Light, new Color("10B981"), true)
                                        : m.Groups["tgt"].Success  ? (GradCyan.Light, new Color("06B6D4"), false)
                                        : (new Color("FEF08A"), new Color("EAB308"), false);
                sb.Append(WrapSentenceGradient(m.Value.Replace("[", "[lb]"), light, main, bold));
            }
            lastIdx = m.Index + m.Length;
        }

        if (lastIdx < rawAstText.Length) FlushPlain(rawAstText.Substring(lastIdx));
        return sb.ToString();
    }
    // ========================================================================
    // 整句渐变渲染管线（187 号文档 专题二）
    // ========================================================================

    /// 预设渐变色对（浅主色 -> 主色）。
    public static readonly (Color Light, Color Main) GradGold    = (new Color("F7DEA1"), new Color("E3BD63"));
    public static readonly (Color Light, Color Main) GradCyan    = (new Color("5EE8F7"), new Color("00E5FF"));
    public static readonly (Color Light, Color Main) GradPurple  = (new Color("D3AEF7"), new Color("C084FC"));
    public static readonly (Color Light, Color Main) GradGreen   = (new Color("84F7CD"), new Color("34D399"));
    public static readonly (Color Light, Color Main) GradCrimson = (new Color("F78699"), new Color("F43F5E"));

    /// 按主色推导「浅主色 -> 主色」。
    public static (Color Light, Color Main) DeriveGradientPair(Color mainColor)
    {
        if (mainColor.S < 0.12f && mainColor.V > 0.85f) return GradGold;

        // 早先用「向奶白 #FFF8E7 插值 62%」，同样会把起点冲成近白。
        // 改为保持主色色相，只提明度、压饱和度。
        mainColor.ToHsv(out float h, out float s, out float v);
        float lightV = Mathf.Min(0.97f, Mathf.Max(0.90f, v + (1f - v) * 0.85f));
        float lightS = s * 0.62f;
        return (Color.FromHsv(h, lightS, lightV), mainColor);
    }

    /// 通道 A：把整句包装成逐字渐变 BBCode（供 RichTextLabel 使用）。
    public static string WrapSentenceGradient(string sentence, Color lightCol, Color mainCol,
                                              bool bold = false)
    {
        if (string.IsNullOrEmpty(sentence)) return "";
        var sb = new System.Text.StringBuilder(sentence.Length * 24);
        if (bold) sb.Append("[b]");
        int len = sentence.Length;
        for (int i = 0; i < len; i++)
        {
            char ch = sentence[i];
            if (ch is (char)13 or (char)10 or (char)32) { sb.Append(ch); continue; }
            float t = len <= 1 ? 0f : (float)i / (len - 1);
            string hex = lightCol.Lerp(mainCol, t).ToHtml(false);
            sb.Append("[color=#").Append(hex).Append((char)93).Append(ch).Append("[/color]");
        }
        if (bold) sb.Append("[/b]");
        return sb.ToString();
    }

    // ---- 通道 B：Label / Button 的 94° 线性渐变材质 ----
    private static Shader _textGradShader;

    /// 通道 B：给普通 Label / Button 挂上「浅主色 -> 主色」渐变材质。
    /// 显式指定渐变跨度；传 0 表示按文字实际宽度自动计算。
    public static void ApplyGradientText(CanvasItem ctrl, Color? mainColor = null, float spanWidth = 0f)
    {
        if (ctrl is not Label lbl) return;
        var pair = mainColor.HasValue ? DeriveGradientPair(mainColor.Value) : GradGold;

        // 187 号文档原稿用 UV.x 算渐变比例 —— 那是**错的**：
        // 必须再加 start_x，从文字真正的起始像素开始算。
        _textGradShader ??= new Shader
        {
            Code = @"shader_type canvas_item;
uniform vec4 col_light : source_color = vec4(1.0, 0.953, 0.812, 1.0);
uniform vec4 col_main  : source_color = vec4(0.890, 0.741, 0.388, 1.0);
uniform float start_x = 0.0;
uniform float span_w = 240.0;
varying float v_x;
void vertex() {
    v_x = VERTEX.x;
}
void fragment() {
    vec4 tex = texture(TEXTURE, UV);
    float t = clamp((v_x - start_x) / max(1.0, span_w), 0.0, 1.0);
    vec3 grad = mix(col_light.rgb, col_main.rgb, t);
    // 描边与阴影亮度低，保留原色，避免整块糊掉
    float lum = dot(COLOR.rgb, vec3(0.299, 0.587, 0.114));
    vec3 final_rgb = lum < 0.20 ? COLOR.rgb : grad;
    COLOR = vec4(final_rgb, tex.a * COLOR.a);
}
"
        };

        // 量出文字真实宽度与容器宽度，据此推 start_x / span_w。
        var font = lbl.GetThemeDefaultFont() ?? ThemeDB.FallbackFont;
        int fs = lbl.HasThemeFontSizeOverride("font_size") ? lbl.GetThemeFontSize("font_size") : 14;
        float textW = (font != null && !string.IsNullOrEmpty(lbl.Text))
            ? font.GetStringSize(lbl.Text, HorizontalAlignment.Left, -1, fs).X
            : 180f;
        float boxW = lbl.Size.X > 1f ? lbl.Size.X : textW;
        float actualSpan = spanWidth > 1f ? spanWidth : Mathf.Max(24f, Mathf.Min(textW, boxW));

        float startX = lbl.HorizontalAlignment switch
        {
            HorizontalAlignment.Center => Mathf.Max(0f, (boxW - actualSpan) * 0.5f),
            HorizontalAlignment.Right  => Mathf.Max(0f, boxW - actualSpan),
            _                          => 0f,
        };

        // 复用已有材质：Resized 会频繁触发（窗口拖动、文本变化），
        // 每次都 new ShaderMaterial 会持续泄漏 RID。只覆盖参数即可。
        var mat = lbl.Material as ShaderMaterial;
        if (mat == null || mat.Shader != _textGradShader)
        {
            mat = new ShaderMaterial { Shader = _textGradShader };
            lbl.Material = mat;
        }
        mat.SetShaderParameter("col_light", pair.Light);
        mat.SetShaderParameter("col_main", pair.Main);
        mat.SetShaderParameter("start_x", startX);
        mat.SetShaderParameter("span_w", actualSpan);
    }

    // ---- 189 号文档 问题 3：全局自动渐变挂载器 ----
    // 任何 Label 进树时自动补材质，覆盖全游戏，包括以后新增的界面。
    private static bool _autoHookInstalled;

    /// 安装全局 Label 自动渐变钩子（幂等，可重复调用）。
    public static void InstallGlobalLabelGradientHook(SceneTree tree)
    {
        if (tree == null) return;
        if (!_autoHookInstalled)
        {
            _autoHookInstalled = true;
            tree.NodeAdded += OnNodeAddedToTree;
        }
        // 已在树里的 Label 也刷一遍，避免钩子装晚了漏掉首屏。
        ApplyGradientRecursively(tree.Root);
    }

    private static void ApplyGradientRecursively(Node root)
    {
        if (root == null) return;
        if (root is Label lbl) BindAutoGradient(lbl);
        foreach (var child in root.GetChildren())
            ApplyGradientRecursively(child);
    }

    private static void OnNodeAddedToTree(Node node)
    {
        if (node is Label lbl)
            Callable.From(() => BindAutoGradient(lbl)).CallDeferred();
    }


    /// 给单个 Label 绑渐变。
    private static void BindAutoGradient(Label lbl)
    {
        if (lbl == null || !GodotObject.IsInstanceValid(lbl)) return;
        // 只在外层防一次重复绑定。
        if (lbl.Material is ShaderMaterial) return;

        // 190 号文档 问题 2 的两个致命点：
        // ① 原色必须在覆盖成 White **之前**锁进闭包。
        // ② RefreshMat 内部**绝不能**再判 `lbl.Material is ShaderMaterial`。
        //    start_x 永远停在 0 —— 居中标题的渐变起点依然是错的。
        Color? originalMainCol = lbl.HasThemeColorOverride("font_color")
            ? lbl.GetThemeColor("font_color")
            : null;

        // 基础顶点色必须是纯白，否则 COLOR 乘算会把浅主色压暗；
        // 描边仍由 font_outline_color 控制，不受影响。
        lbl.AddThemeColorOverride("font_color", Colors.White);

        // 缓存上次渲染用的文本：Label 没有 TextChanged 信号，
        // 只有靠 Draw 钩子在每次重绘前比对文本，才能保证渐变始终贴合当前内容。
        string lastText = null;

        void RefreshMat()
        {
            if (!GodotObject.IsInstanceValid(lbl)) return;
            // 每次 Resized / 文本变化都重算 start_x 与 span_w，不得短路。
            lastText = lbl.Text;
            ApplyGradientText(lbl, originalMainCol);
        }

        // Label 每帧重绘前检查文本变化；只在真的变了才重算，开销可忽略。
        lbl.Draw += () =>
        {
            if (!GodotObject.IsInstanceValid(lbl)) return;
            if (!string.Equals(lbl.Text, lastText, StringComparison.Ordinal)) RefreshMat();
        };

        RefreshMat();
        lbl.Resized += RefreshMat;
    }

    /// 标题 / 弹窗头 / 主菜单标题的统一入口。
    public static Label StyleLabel(string text, int fontSize, Color? mainColor = null,
                                   float spanWidth = 240f, bool bold = false)
    {
        var lbl = new Label { Text = text };
        lbl.AddThemeFontSizeOverride("font_size", fontSize);
        ApplyGradientText(lbl, mainColor, spanWidth);
        return lbl;
    }

    /// 通道 C：_Draw() 里的整句渐变绘制，替代裸 DrawString。
    public static void DrawGradientString(
        CanvasItem canvas, Font font, Vector2 pos, string text,
        int fontSize, Color lightCol, Color mainCol, Color? outlineCol = null)
    {
        if (canvas == null || font == null || string.IsNullOrEmpty(text)) return;
        Color dark = outlineCol ?? new Color(0.05f, 0.03f, 0.01f, 0.90f);
        float totalW = Mathf.Max(1f, font.GetStringSize(text, HorizontalAlignment.Left, -1, fontSize).X);
        float curX = 0f;

        for (int i = 0; i < text.Length; i++)
        {
            // 193 号文档 问题 1：必须把 UTF-16 代理对整体取出。
            // 传给 Godot 后任何字体都判为非法码元，画出来就是两个「」。
            string ch;
            if (char.IsHighSurrogate(text[i]) && i + 1 < text.Length
                && char.IsLowSurrogate(text[i + 1]))
            {
                ch = text.Substring(i, 2);
                i++;
            }
            else
            {
                ch = text[i].ToString();
            }

            float cw = font.GetStringSize(ch, HorizontalAlignment.Left, -1, fontSize).X;
            float t = Mathf.Clamp((curX + cw * 0.5f) / totalW, 0f, 1f);
            Color col = lightCol.Lerp(mainCol, t);
            Vector2 pp = pos + new Vector2(curX, 0f);
            canvas.DrawString(font, pp + new Vector2(1.2f, 1.5f), ch, HorizontalAlignment.Left, -1, fontSize, dark);
            canvas.DrawString(font, pp, ch, HorizontalAlignment.Left, -1, fontSize, col);
            curX += cw;
        }
    }

    /// 卡面文本 -> 富文本 BBCode，**每一段都做整句渐变**（187 号文档 专题二）。
    public static string FormatRichCardText(string plainZh)
    {
        if (string.IsNullOrEmpty(plainZh))
            return WrapSentenceGradient("（白板无效果）", new Color("CBD5E1"), new Color("64748B"));

        var lightKeyword = new Color("FFFBEB");
        var mainKeyword  = new Color("F59E0B");
        var lightCard    = new Color("E0F7FA");
        var mainCard     = new Color("38BDF8");

        var lines = plainZh.Split((char)10);
        var outLines = new System.Collections.Generic.List<string>(lines.Length);

        foreach (var line in lines)
        {
            // 切出 【…】、《…》 与普通句子片段，每段独立做浅主色->主色渐变。
            var tokens = Regex.Split(line, @"(【[^】]+】|《[^》]+》)");
            var sb = new System.Text.StringBuilder();
            foreach (var tk in tokens)
            {
                if (string.IsNullOrEmpty(tk)) continue;
                if (tk == "【构筑规则】")
                    sb.Append(WrapSentenceGradient(tk, GradPurple.Light, GradPurple.Main, bold: true));
                else if (tk.StartsWith("【") && tk.EndsWith("】"))
                    // 190 用户反馈：关键词不再加粗 —— 粗体在小字号下糊成一团看不清，
                    // 颜色差（亮金白->琥珀金）已足够区分关键词与普通描述。
                    sb.Append(WrapSentenceGradient(tk, lightKeyword, mainKeyword, bold: false));
                else if (tk.StartsWith("《") && tk.EndsWith("》"))
                    sb.Append(WrapSentenceGradient(tk, lightCard, mainCard, bold: true));
                else
                    sb.Append(WrapSentenceGradient(tk, GradGold.Light, GradGold.Main));
            }
            outLines.Add(sb.ToString());
        }
        return string.Join(((char)10).ToString(), outLines);
    }

    /// 让固定尺寸的弹窗面板在任意窗口尺寸 / 全屏切换下始终保持屏幕中央。
    public static void KeepCentered(Control host, Control panel, Vector2 panelSize, Vector2 offset = default)
    {
        if (host == null || panel == null) return;
        panel.SetAnchorsPreset(Control.LayoutPreset.TopLeft);
        panel.Size = panelSize;
        panel.CustomMinimumSize = panelSize;

        void UpdatePos()
        {
            if (!GodotObject.IsInstanceValid(host) || !GodotObject.IsInstanceValid(panel)) return;
            var vp = host.Size;
            if (vp.X <= 0 || vp.Y <= 0) vp = host.GetViewportRect().Size;
            panel.Position = new Vector2(
                Mathf.Max(12f, (vp.X - panelSize.X) * 0.5f + offset.X),
                Mathf.Max(12f, (vp.Y - panelSize.Y) * 0.5f + offset.Y));
        }

        host.Resized += UpdatePos;
        UpdatePos();
    }
}
```

### `src/Ui/Widgets/AstralBackgroundCanvas.cs`

```csharp
using Godot;

namespace ShadowverseFan.Ui.Widgets;

/// 《影之诗：超凡世界》星象圣殿背景画布。
public partial class AstralBackgroundCanvas : Control
{
    public override void _Ready()
    {
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;
    }

    public override void _Draw()
    {
        Vector2 sz = Size;
        if (sz.X <= 0 || sz.Y <= 0) return;

        // 1. 垂直渐变（深皇家紫 → 近黑 → 幽蓝）
        var top = new Color("0B0A1F");
        var mid = new Color("120F2A");
        var bot = new Color("070A14");
        int bands = 40;
        for (int i = 0; i < bands; i++)
        {
            float f = i / (float)(bands - 1);
            Color c = f < 0.5f ? top.Lerp(mid, f * 2f) : mid.Lerp(bot, (f - 0.5f) * 2f);
            DrawRect(new Rect2(0, f * sz.Y, sz.X, sz.Y / bands + 1f), c);
        }

        // 2. 星轨同心圆（以屏幕上方偏中为圆心，营造穹顶感）
        Vector2 dome = new(sz.X * 0.5f, sz.Y * 0.12f);
        var ringGold = new Color(0.83f, 0.68f, 0.35f, 0.10f);
        var ringCyan = new Color(0.35f, 0.85f, 1.0f, 0.07f);
        for (int i = 1; i <= 7; i++)
        {
            float r = sz.Y * (0.35f + i * 0.16f);
            DrawArc(dome, r, Mathf.Pi * 0.08f, Mathf.Pi * 0.92f, 64,
                    i % 2 == 0 ? ringGold : ringCyan, i % 3 == 0 ? 1.6f : 1.0f);
        }

        // 3. 斜向圣光带（右上 → 左下）
        for (int i = 0; i < 3; i++)
        {
            float off = i * 260f;
            var a = new Vector2(sz.X * 0.72f - off, 0);
            var b = new Vector2(sz.X * 0.18f - off, sz.Y);
            DrawLine(a, b, new Color(0.72f, 0.80f, 1.0f, 0.035f), 90f);
        }

        // 4. 散落星点
        var rng = new RandomNumberGenerator();
        rng.Seed = 20240501;
        for (int i = 0; i < 120; i++)
        {
            float x = rng.Randf() * sz.X;
            float y = rng.Randf() * sz.Y;
            float r = rng.Randf() * 1.4f + 0.4f;
            float alpha = 0.10f + rng.Randf() * 0.35f;
            DrawCircle(new Vector2(x, y), r, new Color(1f, 1f, 1f, alpha));
        }

        // 5. 底部暗角，压住画面下沿
        DrawRect(new Rect2(0, sz.Y * 0.82f, sz.X, sz.Y * 0.18f),
                 new Color(0.02f, 0.03f, 0.06f, 0.45f));
    }
}
```

### `src/Ui/Widgets/CardHoverTooltip.cs`

```csharp
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Lang;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Widgets;

/// 鼠标悬停在卡牌或牌组条上时跟随显示的镶金效果浮窗。
public partial class CardHoverTooltip : PanelContainer
{
    private Label _titleLbl;
    private Label _metaLbl;
    private RichTextLabel _bodyRich;

    public override void _Ready()
    {
        Visible = false;
        MouseFilter = MouseFilterEnum.Ignore;
        ZIndex = 90;
        CustomMinimumSize = new Vector2(290, 0);

        AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            new Color(0.08f, 0.10f, 0.18f, 0.96f),
            new Color("E2C07D"), 10, 2, 14));

        var vbox = new VBoxContainer { MouseFilter = MouseFilterEnum.Ignore };
        vbox.AddThemeConstantOverride("separation", 6);
        AddChild(vbox);

        _titleLbl = new Label { MouseFilter = MouseFilterEnum.Ignore };
        _titleLbl.AddThemeFontSizeOverride("font_size", 16);
        _titleLbl.AddThemeColorOverride("font_color", new Color("FEF08A"));
        vbox.AddChild(_titleLbl);

        _metaLbl = new Label { MouseFilter = MouseFilterEnum.Ignore };
        _metaLbl.AddThemeFontSizeOverride("font_size", 12);
        _metaLbl.AddThemeColorOverride("font_color", SvWbTheme.AccentCyan);
        vbox.AddChild(_metaLbl);

        vbox.AddChild(new ColorRect
        {
            CustomMinimumSize = new Vector2(0, 1),
            Color = new Color(0.89f, 0.75f, 0.49f, 0.4f),
            MouseFilter = MouseFilterEnum.Ignore,
        });

        _bodyRich = new RichTextLabel
        {
            BbcodeEnabled = true,
            FitContent = true,
            ScrollActive = false,
            CustomMinimumSize = new Vector2(266, 0),
            MouseFilter = MouseFilterEnum.Ignore,
        };
        _bodyRich.AddThemeFontSizeOverride("normal_font_size", 13);
        _bodyRich.AddThemeFontSizeOverride("bold_font_size", 13);
        vbox.AddChild(_bodyRich);
    }

    public void ShowForCard(CardDef def, ChineseCardPrinter printer, Control anchorControl)
    {
        if (def == null) { Visible = false; return; }

        string name = !string.IsNullOrWhiteSpace(def.NameChs)
            ? $"{def.NameChs} ({def.Name})" : def.Name;
        _titleLbl.Text = name;

        string statPart = def.Kind == CardKind.Follower
            ? $"费用 {def.BaseCost}  |  ⚔ 攻击 {def.BaseAttack}  |  🛡 生命 {def.BaseLife}"
            : $"费用 {def.BaseCost}  |  {(def.Kind == CardKind.Spell ? "法术" : "护符")}";
        // 兵种：卡面印刷的全部兵种（多兵种的随从如「士兵·亡者」必须都列出来）。
        string traitPart = "";
        try
        {
            var traits = def.Traits;
            if (traits != null && traits.Count > 0)
            {
                var names = new System.Collections.Generic.List<string>();
                foreach (var t in traits)
                {
                    if (!t.IsValid || string.IsNullOrWhiteSpace(t.Name)) continue;
                    string zh;
                    try { zh = printer?.TraitZh(t.Name) ?? t.Name; }
                    catch { zh = t.Name; }
                    if (string.IsNullOrEmpty(zh)) continue;
                    if (!names.Contains(zh)) names.Add(zh);   // 去重：同一兵种只列一次
                }
                if (names.Count > 0) traitPart = "·" + string.Join("·", names);
            }
        }
        catch { }

        _metaLbl.Text = $"【{SvWbTheme.ClanDisplayZh(def.Clan.IsValid ? def.Clan.Name : null)}{traitPart}】 {statPart}";

        // 悬浮窗同样要带子卡，否则构筑 / 换牌时完全看不到纹章与激奏（179 号文档 D4）。
        _bodyRich.Text = SvWbTheme.FormatFullCardText(def, printer);
        Visible = true;

        // 智能定位：默认贴右，靠右边缘时翻到左侧
        Rect2 vp = GetViewportRect();
        Rect2 tr = anchorControl.GetGlobalRect();
        float x = tr.End.X + 12f;
        if (x + Size.X > vp.Size.X - 12f) x = tr.Position.X - Size.X - 12f;
        if (x < 12f) x = 12f;
        float y = Mathf.Clamp(tr.Position.Y, 12f, Mathf.Max(12f, vp.Size.Y - Size.Y - 12f));
        GlobalPosition = new Vector2(x, y);
    }

    public void HideTooltip() => Visible = false;
}
```

### `src/Ui/Widgets/CardInspectorModal.cs`

```csharp
using System;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Lang;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Widgets;

/// 右键卡牌检视窗。
public partial class CardInspectorModal : Control
{
    public event Action OnClosed;

    public static CardInspectorModal Create(
        CardDef def, ChineseCardPrinter printer, string packLabel = null)
    {
        var modal = new CardInspectorModal();
        modal.Build(def, printer, packLabel);
        return modal;
    }

    private void Build(CardDef def, ChineseCardPrinter printer, string packLabel)
    {
        SetAnchorsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Stop;

        // 全屏暗化遮罩：点击空白处关闭
        var dim = new ColorRect { Color = new Color(0, 0, 0, 0.72f) };
        dim.SetAnchorsPreset(LayoutPreset.FullRect);
        dim.MouseFilter = MouseFilterEnum.Stop;
        dim.GuiInput += (InputEvent e) =>
        {
            if (e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
                Close();
        };
        AddChild(dim);

        var panel = new PanelContainer();
        panel.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgPanel, SvWbTheme.AccentCyan, 12, 2, 18));
        panel.SetAnchorsPreset(LayoutPreset.Center);
        SvWbTheme.KeepCentered(this, panel, new Vector2(880, 540));
        panel.Position = new Vector2(
            (GetViewportRect().Size.X - 880) / 2,
            (GetViewportRect().Size.Y - 540) / 2);
        AddChild(panel);

        var outer = new VBoxContainer();
        outer.AddThemeConstantOverride("separation", 10);
        panel.AddChild(outer);

        // ---- 顶部标题栏 ----
        var titleRow = new HBoxContainer();
        outer.AddChild(titleRow);

        var title = new Label
        {
            Text = (string.IsNullOrWhiteSpace(def.NameChs) ? def.Name : def.NameChs),
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
        };
        title.AddThemeFontSizeOverride("font_size", 22);
        title.AddThemeColorOverride("font_color", SvWbTheme.TextPrimary);
        titleRow.AddChild(title);

        var closeBtn = new Button { Text = "✕" };
        SvWbTheme.StyleButton(closeBtn);
        closeBtn.Pressed += Close;
        titleRow.AddChild(closeBtn);

        // ---- 主体：左卡面 / 右详情 ----
        var body = new HBoxContainer();
        body.AddThemeConstantOverride("separation", 16);
        body.SizeFlagsVertical = SizeFlags.ExpandFill;
        outer.AddChild(body);

        // 左栏
        var leftCol = new VBoxContainer { CustomMinimumSize = new Vector2(280, 0) };
        leftCol.AddThemeConstantOverride("separation", 8);
        body.AddChild(leftCol);

        var cardWidget = new CardVisualWidget();
        cardWidget.Setup(def, printer);
        cardWidget.CustomMinimumSize = new Vector2(258, 364);
        leftCol.AddChild(cardWidget);

        var meta = new Label
        {
            Text = $"来自卡包: [{packLabel ?? (string.IsNullOrEmpty(def.PackId) ? "内置" : def.PackId)}]\n"
                 + $"CardId: {def.CardId}" + (def.IsToken ? "\n类型: 衍生卡(不可收藏)" : ""),
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        meta.AddThemeFontSizeOverride("font_size", 11);
        meta.AddThemeColorOverride("font_color", SvWbTheme.TextMuted);
        leftCol.AddChild(meta);

        // 右栏
        var rightCol = new VBoxContainer { SizeFlagsHorizontal = SizeFlags.ExpandFill };
        rightCol.AddThemeConstantOverride("separation", 10);
        body.AddChild(rightCol);

        // ⚠ PrintCard 自带【关联纹章/信仰/激奏/结晶】段，而下面 AddSubCard
        // 修复：主卡段只保留本体，四类子卡统一交给分栏输出。
        rightCol.AddChild(Section("卡面效果", printer.PrintCardBody(def), SvWbTheme.TextPrimary, 13));

        // 四类子卡分栏
        AddSubCard(rightCol, "激奏", def.AccelerateDef, printer);
        AddSubCard(rightCol, "结晶", def.CrystallizeDef, printer);
        AddSubCard(rightCol, "关联纹章", def.CrestDef, printer);
        AddSubCard(rightCol, "关联信仰", def.FaithDef, printer);

        if (def.HasFuse) 
            rightCol.AddChild(Section("融合", "本卡可作为融合主体，消耗指定材料。",
                                       SvWbTheme.AccentPurple, 11));
    }

    private void AddSubCard(VBoxContainer col, string label, CardDef sub, ChineseCardPrinter printer)
    {
        if (sub == null) return;
        string text = sub.Abilities == null || sub.Abilities.Count == 0
            ? $"（{label}：无效果）"
            : printer.PrintCard(sub);
        col.AddChild(Section(label, text, SvWbTheme.AccentGold, 12));
    }

    private static PanelContainer Section(string label, string text, Color color, int fontSize)
    {
        var box = new PanelContainer();
        box.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgSurface, SvWbTheme.BorderSubtle, 8, 1, 0));

        var v = new VBoxContainer();
        v.AddThemeConstantOverride("separation", 4);
        box.AddChild(v);

        var head = new Label { Text = label };
        head.AddThemeFontSizeOverride("font_size", fontSize);
        head.AddThemeColorOverride("font_color", color);
        v.AddChild(head);

        var body = new RichTextLabel
        {
            BbcodeEnabled = true,
            Text = SvWbTheme.FormatRichCardText(text),
            FitContent = true,
            ScrollActive = false,
            MouseFilter = MouseFilterEnum.Ignore,
        };
        body.AddThemeFontSizeOverride("normal_font_size", 12);
        body.AddThemeFontSizeOverride("bold_font_size", 12);
        v.AddChild(body);
        return box;
    }

    private void Close()
    {
        OnClosed?.Invoke();
        QueueFree();
    }
}
```

### `src/Ui/Widgets/CardVisualWidget.cs`

```csharp
using System;
using System.Linq;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Lang;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Widgets;

/// 《影之诗：超凡世界》原版级卡牌视觉组件（基准尺寸 192×268）。
public partial class CardVisualWidget : Control
{
    public CardDef Card { get; private set; }
    public event Action<CardDef> OnLeftClick;
    public event Action<CardDef> OnRightClick;
    public event Action<CardDef, Control> OnHoverEntered;
    public event Action<CardDef> OnHoverExited;

    private int _inDeckCount;
    private int _maxCopyLimit = 3;
    private bool _locked;
    private bool _hovered;

    private bool _isCandidate;
    private bool _isPicked;
    private float _candPulse;

    /// 「可选目标」候选态。
    /// 效果要求从手牌里选牌时，手牌也必须参与候选高亮 ——
    public void SetCandidate(bool isCandidate, bool isPicked = false)
    {
        if (_isCandidate == isCandidate && _isPicked == isPicked) return;
        _isCandidate = isCandidate;
        _isPicked = isPicked;
        QueueRedraw();
    }

    // ---- 手牌呈现状态（专题二）：由 BattleScreenRoot 按 PP 实时刷新 ----
    private ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode _playMode =
        ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Unplayable;
    private int? _overrideDisplayCost;
    private float _glowPulse;

    /// 设置手牌可打出形态与显示费用（决定光圈颜色与费用球）。
    public void SetHandPlayState(ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode mode, int displayCost)
    {
        if (_playMode == mode && _overrideDisplayCost == displayCost) return;
        _playMode = mode;
        _overrideDisplayCost = displayCost;
        QueueRedraw();
    }

    public override void _Process(double delta)
    {
        // 光圈呼吸动画只在可打出时走，不可打出时绝不空转重绘。
        if (_playMode != ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Unplayable)
        {
            _glowPulse += (float)delta * 3.8f;
            QueueRedraw();
        }
    }
    private Texture2D _artTexture;
    private bool _showCopyPips = true;

    public bool IsLocked => _locked;

    /// 运行时实体（手牌卡才有）。用于显示实时费用/身材与公开标记。
    private ShadowverseFan.KernelV3.Vm.RuntimeEntity _runtimeEntity;

    /// 绑定运行时实体：手牌被减费、被 Buff 后要显示实时值而非印刷值。
    public void BindRuntimeEntity(ShadowverseFan.KernelV3.Vm.RuntimeEntity rt)
    {
        _runtimeEntity = rt;
        QueueRedraw();
    }

    /// 清空外部订阅。控件复用时先清再接，避免回调叠加。
    public void ClearClickHandlers()
    {
        OnLeftClick = null;
        OnRightClick = null;
        OnHoverEntered = null;
        OnHoverExited = null;
    }

    public override void _Ready()
    {
        MouseEntered += () => { _hovered = true; QueueRedraw(); OnHoverEntered?.Invoke(Card, this); };
        MouseExited += () => { _hovered = false; QueueRedraw(); OnHoverExited?.Invoke(Card); };
    }

    /// 复用同一个实例换绑另一张卡：只换数据，不重建节点。
    /// 卡面文本打印器（留存用于兵种等中文映射）。
    private ChineseCardPrinter _cardPrinter;

    /// 把一个兵种英文名转成卡面显示用的中文名。
    private string TraitDisplayName(string en)
    {
        if (string.IsNullOrEmpty(en)) return "";
        try { return _cardPrinter?.TraitZh(en) ?? en; }
        catch { return en; }
    }

    public void Rebind(CardDef def, ShadowverseFan.KernelV3.Vm.RuntimeEntity rt, ChineseCardPrinter printer)
    {
        if (def == null) return;
        Setup(def, printer, _inDeckCount, _maxCopyLimit, _showCopyPips);
        BindRuntimeEntity(rt);
    }

    public void Setup(
        CardDef def, ChineseCardPrinter printer,
        int inDeckCount = 0, int maxCopyLimit = 3, bool showCopyPips = true)
    {
        Card = def;
        _cardPrinter = printer ?? throw new ArgumentNullException(nameof(def));
        _inDeckCount = inDeckCount;
        _maxCopyLimit = Math.Max(1, maxCopyLimit);
        _showCopyPips = showCopyPips;

        // 基准尺寸只是默认值。要缩略显示必须调 SetCardSize ——
        // 手牌叠放的计算就全错了（右侧溢出屏幕就是这么来的）。
        CustomMinimumSize = new Vector2(192, showCopyPips ? 276 : 254);
        MouseFilter = MouseFilterEnum.Stop;
        MouseDefaultCursorShape = CursorShape.PointingHand;

        foreach (var child in GetChildren()) child.QueueFree();

        // 立绘是热加载内容：从 exe 旁边的 assets/cards/ 读松散 png。
        // 玩家换一张图、重启即生效，不需要重新导出。
        _artTexture = CardArtLoader.Load(def.CardId);

        // 悬停订阅放在 _Ready 里只做一次。
        // 写在这里会让每次调用多叠一层订阅，悬停回调指数增长。

        QueueRedraw();
    }

    /// 显式设定显示尺寸（缩略手牌、牌组托盘都用它）。
    /// 必须同时改 CustomMinimumSize 与 Size，否则容器会把控件撑回基准尺寸。
    public void SetCardSize(float w, float h)
    {
        // Control 进普通父节点时，Size 会被父级布局覆盖。
        // 必须先把锚点钉死在左上角、清掉 offset 拉伸，再写 Size ——
        // 否则改完 CustomMinimumSize 后 Size 仍停在基准值 192x254。
        SetAnchorsPreset(LayoutPreset.TopLeft);
        CustomMinimumSize = new Vector2(w, h);
        Size = new Vector2(w, h);
        OffsetRight = w;
        OffsetBottom = h;
        QueueRedraw();
    }

    public void UpdateDeckCopyState(int inDeckCount, int maxCopyLimit)
    {
        _inDeckCount = inDeckCount;
        _maxCopyLimit = Math.Max(1, maxCopyLimit);
        QueueRedraw();
    }

    public void SetLocked(bool locked)
    {
        _locked = locked;
        QueueRedraw();
    }

    public override void _Draw()
    {
        if (Card == null) return;

        // 全部绘制都在 192 x (254+pips) 的基准空间里完成，
        // 因为它们是按基准尺寸写死的像素坐标。
        const float BaseW = 192f;
        const float BaseH = 254f;
        float pipsH0 = _showCopyPips ? 22f : 0f;
        float baseTotalH = BaseH + pipsH0;
        if (Size.X < 20 || Size.Y < 20) return;

        float scale = Mathf.Min(Size.X / BaseW, Size.Y / baseTotalH);
        Vector2 offset = new((Size.X - BaseW * scale) * 0.5f,
                             (Size.Y - baseTotalH * scale) * 0.5f);
        DrawSetTransform(offset, 0f, new Vector2(scale, scale));

        float w = BaseW;
        float h = BaseH;
        float pipsH = pipsH0;

        var font = ThemeDB.FallbackFont;
        Color clanCol = SvWbTheme.ClanColor(Card.Clan.IsValid ? Card.Clan.Name : null);

        float frameL = 14f;
        float frameR = w - 14f;
        float frameT = 12f;
        float frameB = h - 14f;
        float frameW = frameR - frameL;
        float frameH = frameB - frameT;

        DrawCardShadowAndGlow(frameL, frameT, frameW, frameH, clanCol);
        DrawOrnateOuterFrame(frameL, frameT, frameW, frameH, clanCol);

        Rect2 artRect = new(frameL + 7f, frameT + 18f, frameW - 14f, frameH - 30f);
        DrawFullBleedArtwork(artRect, clanCol, font);

        DrawTopNameBanner(frameL, frameT, frameW, font);
        DrawBottomOrnamentAndGem(frameL, frameB, frameW, clanCol);
        // 实时费用：爆能/激奏/结晶时显示对应档位费，其余按实时身材。
        int shownCost = _overrideDisplayCost ?? _runtimeEntity?.Cost ?? Card.BaseCost;
        Color costColor = _playMode == ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Enhance ? new Color("FDE047")
                        : (_playMode == ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Accelerate
                           || _playMode == ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Crystallize) ? new Color("7DD3FC")
                        : shownCost < Card.BaseCost ? new Color("4ADE80")
                        : shownCost > Card.BaseCost ? new Color("F87171") : Colors.White;
        DrawEmeraldCostOrb(new Vector2(frameL + 14f, frameT + 24f), 21f, shownCost, font, costColor);

        if (Card.Kind == CardKind.Follower)
        {
            // 实时攻防：被 Buff/减益后手牌也要跟着变，否则玩家看到的还是印刷值。
            int shownAtk = _runtimeEntity?.Attack ?? Card.BaseAttack;
            int shownLife = _runtimeEntity?.Life ?? Card.BaseLife;
            Color atkCol = shownAtk > Card.BaseAttack ? new Color("4ADE80")
                         : shownAtk < Card.BaseAttack ? new Color("F87171") : Colors.White;
            Color lifeCol = shownLife > Card.BaseLife ? new Color("4ADE80")
                          : shownLife < Card.BaseLife ? new Color("F87171") : Colors.White;
            DrawBlueSwordAttackBadge(new Vector2(frameL + 12f, frameB - 14f), shownAtk, font, atkCol);
            DrawRedShieldLifeBadge(new Vector2(frameR - 12f, frameB - 14f), shownLife, font, lifeCol);

            // 已公开标记：「时空掌握者」抽到时公开，手牌上要能看出来。
            if (_runtimeEntity?.IsRevealed == true)
            {
                Rect2 revPill = new(frameR - 54f, frameT + 14f, 48f, 18f);
                DrawRect(revPill, new Color(0.08f, 0.12f, 0.22f, 0.92f));
                DrawRect(revPill, new Color("FDE047"), false, 1.2f);
                DrawString(font, new Vector2(revPill.Position.X + 6f, revPill.Position.Y + 13f),
                           "公开", HorizontalAlignment.Left, -1, 10, new Color("FEF08A"));
            }
        }
        else
        {
            DrawNonFollowerKindBadge(new Vector2(w * 0.5f, frameB - 20f), font);
        }

        DrawMechanicBadges(frameR, frameT, font);

        if (_locked)
            DrawRect(new Rect2(frameL, frameT, frameW, frameH), new Color(0.03f, 0.04f, 0.08f, 0.62f));

        if (_showCopyPips)
            DrawCopyPipsBar(new Rect2(frameL + 16f, h + 2f, frameW - 32f, pipsH - 4f), font);
    }

    private void DrawCardShadowAndGlow(float l, float t, float w, float h, Color clanCol)
    {
        DrawRect(new Rect2(l + 4f, t + 6f, w, h), new Color(0, 0, 0, 0.55f));

        // 四态呼吸光圈：绿=可按本体出，金=爆能强化，蓝=激奏/结晶。
        if (_playMode != ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Unplayable)
        {
            Color glowCol = _playMode switch
            {
                ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Normal => new Color("22C55E"),
                ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Enhance => new Color("FACC15"),
                ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Accelerate => new Color("38BDF8"),
                ShadowverseFan.KernelV3.Battle.TurnRunner.HandPlayMode.Crystallize => new Color("38BDF8"),
                _ => Colors.Transparent,
            };
            float pulse = 0.60f + 0.35f * Mathf.Sin(_glowPulse);
            // 外层发散光晕 + 内层高亮流光框。
            DrawRect(new Rect2(l - 7f, t - 7f, w + 14f, h + 14f), glowCol with { A = pulse * 0.28f });
            DrawRect(new Rect2(l - 4f, t - 4f, w + 8f, h + 8f), glowCol with { A = pulse * 0.65f }, false, 3.2f);
            DrawRect(new Rect2(l - 1.5f, t - 1.5f, w + 3f, h + 3f), Colors.White with { A = pulse * 0.85f }, false, 1.5f);
        }

        if (_hovered)
            DrawRect(new Rect2(l - 3f, t - 3f, w + 6f, h + 6f), new Color(1.0f, 0.84f, 0.35f, 0.45f));

        // 候选态：金色呼吸外框 + 顶部箭头标牌；已选改为翡翠绿对勾。
        // 效果要求从手牌里选牌时，手牌也必须参与候选高亮 ——
        // 早先只高亮了战场与主战者，玩家不知道该点手牌。
        if (_isCandidate)
        {
            _candPulse += 0.06f;
            float p = 0.55f + 0.45f * Mathf.Sin(_candPulse);
            var col = _isPicked
                ? new Color(0.20f, 0.83f, 0.60f, p)
                : new Color(0.98f, 0.85f, 0.28f, p);
            DrawRect(new Rect2(l - 4f, t - 4f, w + 8f, h + 8f), col, false, 3f);
            string tag = _isPicked ? "✔ 已选" : "▼ 可选目标";
            var fs = ThemeDB.FallbackFont;
            var sz = fs.GetStringSize(tag, HorizontalAlignment.Left, -1, 11);
            var bp = new Vector2(l + (w - sz.X) * 0.5f - 4f, t - 20f);
            DrawRect(new Rect2(bp, new Vector2(sz.X + 8f, 17f)), new Color(0.05f, 0.05f, 0.08f, 0.92f));
            DrawString(fs, bp + new Vector2(4f, 12.5f), tag, HorizontalAlignment.Left, -1, 11, col);
        }
    }

    /// 稀有度配色：1=青铜 2=白银 3=黄金 4=虹彩，0=未标注按青铜处理。
    private static (Color rim, Color metal, Color gem) RarityPalette(int rarity) => rarity switch
    {
        // 青铜：暖棕金，压得比白银暗一档，避免和黄金混淆
        1 => (new Color("B07A4A"), new Color("8A5F38"), new Color("D9A066")),
        // 白银：冷灰白，四档里明度居中
        2 => (new Color("C8D0DC"), new Color("8E99AB"), new Color("E8EEF7")),
        // 黄金：明亮金黄，最扎眼的一档
        3 => (new Color("E6B23C"), new Color("B8862A"), new Color("FFE79A")),
        // 虹彩：紫粉为底，另加一圈彩虹色描边（下方 DrawRainbowEdge）
        4 => (new Color("C77DFF"), new Color("7D4BA8"), new Color("FFD1FA")),
        _ => (new Color("B07A4A"), new Color("8A5F38"), new Color("D9A066")),
    };

    private void DrawOrnateOuterFrame(float l, float t, float w, float h, Color clanCol)
    {
        Vector2[] outerPoly = BuildArchedFramePolygon(l, t, w, h, 0f);
        Vector2[] midPoly   = BuildArchedFramePolygon(l, t, w, h, 2.5f);
        Vector2[] innerPoly = BuildArchedFramePolygon(l, t, w, h, 6.5f);

        var (rim, metal, gem) = RarityPalette(Card.Rarity);
        int rarity = Card.Rarity;

        Color rimColor = _hovered ? rim.Lerp(Colors.White, 0.45f) : rim;
        DrawColoredPolygon(outerPoly, rimColor);

        // 金属带仍混一点职业色：稀有度决定「贵气」，职业决定「是谁」
        float clanMix = rarity >= 4 ? 0.18f : 0.30f;
        Color frameMetal = metal.Lerp(clanCol, clanMix);
        DrawColoredPolygon(midPoly, frameMetal);
        DrawColoredPolygon(innerPoly, new Color("141020"));

        float cx = l + w * 0.5f;
        float crownY = t + 7f;
        Vector2[] crownDiamond =
        {
            new(cx, crownY - 5f),
            new(cx + 7f, crownY),
            new(cx, crownY + 5f),
            new(cx - 7f, crownY),
        };
        DrawColoredPolygon(crownDiamond, gem);
        Color wingCol = gem.Lerp(Colors.White, 0.35f);
        DrawLine(new Vector2(cx - 32f, crownY), new Vector2(cx - 9f, crownY), wingCol, 1.5f);
        DrawLine(new Vector2(cx + 9f, crownY), new Vector2(cx + 32f, crownY), wingCol, 1.5f);

        // 虹彩专属：外圈一道流动彩色描边，四档里唯一带渐变的一档
        if (rarity >= 4)
        {
            DrawRainbowEdge(outerPoly);
        }
        else
        {
            DrawPolyline(ClosePoly(outerPoly), _hovered ? SvWbTheme.AccentGold : rim.Lerp(Colors.White, 0.55f), 1.5f);
        }
    }

    /// 虹彩卡的彩色描边：沿外框多边形逐段换色，凑成一圈渐变。
    private void DrawRainbowEdge(Vector2[] poly)
    {
        Color[] spectrum =
        {
            new("FF6B9D"), new("C77DFF"), new("7B9EFF"),
            new("4ADE80"), new("FDE047"), new("FB923C"),
        };
        int seg = poly.Length;
        for (int i = 0; i < seg; i++)
        {
            Color c = spectrum[i % spectrum.Length];
            DrawLine(poly[i], poly[(i + 1) % seg], c, 1.8f);
        }
    }

    private static Vector2[] BuildArchedFramePolygon(float l, float t, float w, float h, float inset)
    {
        float il = l + inset;
        float ir = l + w - inset;
        float it = t + inset;
        float ib = t + h - inset;
        float cx = l + w * 0.5f;
        float archRise = 10f;

        return new Vector2[]
        {
            new(il, it + archRise),
            new(il + w * 0.18f, it + archRise * 0.35f),
            new(cx, it - 2f),
            new(ir - w * 0.18f, it + archRise * 0.35f),
            new(ir, it + archRise),
            new(ir, ib - 6f),
            new(ir - 6f, ib),
            new(il + 6f, ib),
            new(il, ib - 6f),
        };
    }

    private void DrawFullBleedArtwork(Rect2 r, Color clanCol, Font font)
    {
        if (_artTexture != null)
        {
            // 等比居中裁切（188 号文档 缺陷三 ①）：
            // 按「填满盒子」取最大等比子矩形，纵向偏移 0.35 让头部多留一点。
            Vector2 ts = _artTexture.GetSize();
            float boxAspect = r.Size.X / Mathf.Max(1f, r.Size.Y);
            float texAspect = ts.X / Mathf.Max(1f, ts.Y);
            Rect2 src = texAspect > boxAspect
                ? new Rect2((ts.X - ts.Y * boxAspect) * 0.5f, 0f, ts.Y * boxAspect, ts.Y)
                : new Rect2(0f, (ts.Y - ts.X / boxAspect) * 0.35f, ts.X, ts.X / boxAspect);
            DrawTextureRectRegion(_artTexture, r, src);
        }
        else
        {
            // 立绘区整体压暗：原版卡面是深色插画，不是亮白底。
            Color bgTop = clanCol.Darkened(0.78f).Lerp(new Color("0B0A1F"), 0.55f);
            Color bgMid = clanCol.Darkened(0.62f).Lerp(new Color("141020"), 0.50f);
            Color bgBot = clanCol.Darkened(0.72f).Lerp(new Color("070A14"), 0.60f);

            DrawRect(r, bgMid);
            DrawRect(new Rect2(r.Position.X, r.Position.Y, r.Size.X, r.Size.Y * 0.45f), bgTop);
            DrawRect(new Rect2(r.Position.X, r.Position.Y + r.Size.Y * 0.65f, r.Size.X, r.Size.Y * 0.35f),
                     new Color(bgBot.R, bgBot.G, bgBot.B, 0.55f));

            Vector2 mc = new(r.Position.X + r.Size.X * 0.5f, r.Position.Y + r.Size.Y * 0.48f);
            Color ringCol = new(0.92f, 0.96f, 1.0f, 0.13f);
            Color glowCol = clanCol.Lightened(0.45f);
            glowCol.A = 0.08f;

            DrawCircle(mc, r.Size.X * 0.42f, glowCol);
            DrawArc(mc, r.Size.X * 0.43f, 0, Mathf.Tau, 48, ringCol, 1.5f);
            DrawArc(mc, r.Size.X * 0.36f, 0, Mathf.Tau, 48, ringCol, 1.0f);
            DrawArc(mc, r.Size.X * 0.22f, 0, Mathf.Tau, 36, ringCol, 1.0f);

            float rad = r.Size.X * 0.35f;
            for (int i = 0; i < 6; i++)
            {
                float a1 = i * Mathf.Tau / 6f - Mathf.Pi * 0.5f;
                float a2 = ((i + 2) % 6) * Mathf.Tau / 6f - Mathf.Pi * 0.5f;
                Vector2 p1 = mc + new Vector2(Mathf.Cos(a1), Mathf.Sin(a1)) * rad;
                Vector2 p2 = mc + new Vector2(Mathf.Cos(a2), Mathf.Sin(a2)) * rad;
                DrawLine(p1, p2, ringCol, 1.0f);
            }

            string emblem = Card.Kind switch
            {
                CardKind.Follower => "⚔",
                CardKind.Spell    => "✦",
                CardKind.Amulet   => "⛩",
                _                 => "❖",
            };
            Vector2 embSize = font.GetStringSize(emblem, HorizontalAlignment.Left, -1, 44);
            DrawString(font, new Vector2(mc.X - embSize.X * 0.5f, mc.Y + 14f),
                       emblem, HorizontalAlignment.Left, -1, 44, new Color(1f, 1f, 1f, 0.26f));

            if (Card.Traits != null && Card.Traits.Count > 0)
            {
                // 必须显示**全部**兵种：被亡者召还的随从同时拥有原兵种与「亡者」，
                // 只取 [0] 会让玩家完全看不到「亡者」这个兵种。
                string trName = string.Join("·",
                    Card.Traits.Select(t => TraitDisplayName(t.Name))
                              .Where(x => !string.IsNullOrEmpty(x))
                              .Distinct());
                string badgeText = $"— {SvWbTheme.ClanDisplayZh(Card.Clan.IsValid ? Card.Clan.Name : null)} · {trName} —";
                int fs = 11;
                float tw = font.GetStringSize(badgeText, HorizontalAlignment.Left, -1, fs).X;
                // 放在立绘区偏下（约 82% 高度处）：
                // 贴 r.End.Y 会被下方卡框边缘切掉，而露不全的标签比没有更难看。
                float badgeY = r.Position.Y + r.Size.Y * 0.82f;
                DrawString(font, new Vector2(mc.X - tw * 0.5f, badgeY),
                           badgeText, HorizontalAlignment.Left, -1, fs, new Color(0.92f, 0.94f, 1f, 0.62f));
            }
        }

        DrawRect(r, new Color("8E86A8") { A = 0.35f }, filled: false, width: 1.2f);
    }

    private void DrawTopNameBanner(float frameL, float frameT, float frameW, Font font)
    {
        float bannerL = frameL + 18f;
        float bannerR = frameL + frameW - 6f;
        float bannerT = frameT + 11f;
        float bannerB = bannerT + 26f;
        float bannerMidY = (bannerT + bannerB) * 0.5f;

        Vector2[] plaque =
        {
            new(bannerL, bannerT),
            new(bannerR - 6f, bannerT),
            new(bannerR, bannerMidY),
            new(bannerR - 6f, bannerB),
            new(bannerL, bannerB),
        };

        DrawColoredPolygon(plaque, new Color("4C1D28"));
        Vector2[] topSheen =
        {
            new(bannerL, bannerT),
            new(bannerR - 6f, bannerT),
            new(bannerR - 3f, bannerMidY),
            new(bannerL, bannerMidY),
        };
        DrawColoredPolygon(topSheen, new Color(1f, 0.85f, 0.88f, 0.08f));
        DrawPolyline(ClosePoly(plaque), new Color("D8C8E8"), 1.8f);

        string displayName = !string.IsNullOrWhiteSpace(Card.NameChs) ? Card.NameChs : Card.Name;
        float availW = (bannerR - 10f) - (bannerL + 22f);
        int fontSize = 13;
        while (fontSize > 9 && font.GetStringSize(displayName, HorizontalAlignment.Left, -1, fontSize).X > availW)
            fontSize--;

        Vector2 textSize = font.GetStringSize(displayName, HorizontalAlignment.Left, -1, fontSize);
        float textX = bannerL + 20f + Math.Max(0f, (availW - textSize.X) * 0.5f);
        float textY = bannerMidY + fontSize * 0.36f;

        // 卡名整句渐变（奶白 #FFF3CF -> 鎏金 #E3BD63）。
        // DrawGradientString 内部已做深色描边，衬在酒红铭牌上依然清晰。
        SvWbTheme.DrawGradientString(this, font, new Vector2(textX, textY), displayName,
            fontSize, SvWbTheme.GradGold.Light, SvWbTheme.GradGold.Main);
    }

    private void DrawEmeraldCostOrb(Vector2 center, float radius, int cost, Font font, Color numCol)
    {
        DrawCircle(center + new Vector2(1.5f, 2.5f), radius + 2f, new Color(0, 0, 0, 0.6f));
        DrawCircle(center, radius + 2.5f, new Color("92400E"));
        DrawCircle(center, radius + 1.0f, new Color("FBBF24"));
        DrawArc(center, radius + 1.5f, Mathf.Pi * 1.1f, Mathf.Pi * 1.9f, 24, new Color("FEF08A"), 2.0f);

        DrawCircle(center, radius - 2.0f, new Color("14532D"));
        DrawCircle(center + new Vector2(-1f, -1f), radius - 4.0f, new Color("15803D"));
        DrawCircle(center + new Vector2(-3f, -4f), radius * 0.55f, new Color("22C55E"));
        DrawCircle(center + new Vector2(-6f, -7f), radius * 0.22f, new Color(0.85f, 1.0f, 0.9f, 0.65f));

        string txt = cost.ToString();
        int fs = 22;
        Vector2 sz = font.GetStringSize(txt, HorizontalAlignment.Left, -1, fs);
        Vector2 pos = new(center.X - sz.X * 0.5f, center.Y + fs * 0.36f);
        DrawOutlinedNumber(font, pos, txt, fs, numCol, new Color("052E16"));
    }

    private void DrawBlueSwordAttackBadge(Vector2 center, int attack, Font font, Color numCol)
    {
        float cx = center.X;
        float cy = center.Y;
        Vector2[] swordOuter =
        {
            new(cx,        cy - 30f),
            new(cx + 19f,  cy + 3f),
            new(cx + 10f,  cy + 9f),
            new(cx + 15f,  cy + 16f),
            new(cx + 6f,   cy + 24f),
            new(cx - 6f,   cy + 24f),
            new(cx - 15f,  cy + 16f),
            new(cx - 10f,  cy + 9f),
            new(cx - 19f,  cy + 3f),
        };

        Vector2[] swordInner = ScalePolygon(swordOuter, center, 0.84f);
        DrawColoredPolygon(swordOuter, new Color("D97706"));
        DrawColoredPolygon(swordInner, new Color("1D4ED8"));

        Vector2[] leftFacet =
        {
            new(cx,       cy - 25f),
            new(cx,       cy + 20f),
            new(cx - 5f,  cy + 20f),
            new(cx - 12f, cy + 14f),
            new(cx - 8f,  cy + 8f),
            new(cx - 16f, cy + 3f),
        };
        DrawColoredPolygon(leftFacet, new Color("0284C7"));
        DrawPolyline(ClosePoly(swordOuter), new Color("FDE047"), 2.0f);

        string txt = attack.ToString();
        int fs = 22;
        Vector2 sz = font.GetStringSize(txt, HorizontalAlignment.Left, -1, fs);
        Vector2 pos = new(cx - sz.X * 0.5f, cy + 10f);
        DrawOutlinedNumber(font, pos, txt, fs, numCol, new Color("0F172A"));
    }

    private void DrawRedShieldLifeBadge(Vector2 center, int life, Font font, Color numCol)
    {
        float cx = center.X;
        float cy = center.Y;
        Vector2[] shieldOuter =
        {
            new(cx,        cy - 24f),
            new(cx + 20f,  cy - 19f),
            new(cx + 19f,  cy + 1f),
            new(cx + 12f,  cy + 14f),
            new(cx,        cy + 24f),
            new(cx - 12f,  cy + 14f),
            new(cx - 19f,  cy + 1f),
            new(cx - 20f,  cy - 19f),
        };

        Vector2[] shieldInner = ScalePolygon(shieldOuter, center, 0.84f);
        DrawColoredPolygon(shieldOuter, new Color("D97706"));
        DrawColoredPolygon(shieldInner, new Color("991B1B"));

        Vector2[] leftFacet =
        {
            new(cx,       cy - 20f),
            new(cx,       cy + 20f),
            new(cx - 10f, cy + 12f),
            new(cx - 16f, cy + 1f),
            new(cx - 16f, cy - 16f),
        };
        DrawColoredPolygon(leftFacet, new Color("DC2626"));
        DrawPolyline(ClosePoly(shieldOuter), new Color("FDE047"), 2.0f);

        string txt = life.ToString();
        int fs = 22;
        Vector2 sz = font.GetStringSize(txt, HorizontalAlignment.Left, -1, fs);
        Vector2 pos = new(cx - sz.X * 0.5f, cy + 8f);
        DrawOutlinedNumber(font, pos, txt, fs, numCol, new Color("450A0A"));
    }

    private void DrawBottomOrnamentAndGem(float frameL, float frameB, float frameW, Color clanCol)
    {
        float cx = frameL + frameW * 0.5f;
        float cy = frameB - 7f;

        Vector2[] bar =
        {
            new(cx - 42f, frameB),
            new(cx - 28f, cy - 5f),
            new(cx + 28f, cy - 5f),
            new(cx + 42f, frameB),
        };
        DrawColoredPolygon(bar, new Color("CBD5E1").Lerp(clanCol, 0.25f));
        DrawPolyline(ClosePoly(bar), new Color("F8FAFC"), 1.2f);

        Vector2[] gemSetting =
        {
            new(cx, cy - 9f),
            new(cx + 9f, cy),
            new(cx, cy + 9f),
            new(cx - 9f, cy),
        };
        Vector2[] gemCore =
        {
            new(cx, cy - 6.5f),
            new(cx + 6.5f, cy),
            new(cx, cy + 6.5f),
            new(cx - 6.5f, cy),
        };
        DrawColoredPolygon(gemSetting, new Color("FBBF24"));
        DrawColoredPolygon(gemCore, new Color("E11D48").Lerp(clanCol, 0.35f));
    }

    private void DrawNonFollowerKindBadge(Vector2 center, Font font)
    {
        string label = Card.Kind == CardKind.Spell ? "✦ 法 术 ✦" : "⛩ 护 符 ⛩";
        int fs = 11;
        Vector2 sz = font.GetStringSize(label, HorizontalAlignment.Left, -1, fs);
        Rect2 pill = new(center.X - sz.X * 0.5f - 10f, center.Y - 10f, sz.X + 20f, 18f);
        DrawRect(pill, new Color(0.08f, 0.10f, 0.18f, 0.88f));
        DrawRect(pill, new Color("FDE68A"), filled: false, width: 1.2f);
        // 卡种铭牌同样走整句渐变（188 号文档 缺陷二 ③）。
        SvWbTheme.DrawGradientString(this, font,
            new Vector2(center.X - sz.X * 0.5f, center.Y + 3f), label, fs,
            new Color("FEF9C3"), new Color("FBBF24"));
    }

    private void DrawMechanicBadges(float frameR, float frameT, Font font)
    {
        bool hasMod = Card.DeckModifiers != null && Card.DeckModifiers.Count > 0;
        if (!hasMod && !Card.HasFuse && Card.AccelerateDef == null && Card.CrystallizeDef == null)
            return;

        string tag = hasMod ? "★构筑规则"
                   : Card.HasFuse ? "◆融合"
                   : Card.AccelerateDef != null ? "⚡激奏" : "❖结晶";
        Color tagBg = hasMod ? new Color("7E22CE") : new Color("0369A1");

        int fs = 10;
        Vector2 sz = font.GetStringSize(tag, HorizontalAlignment.Left, -1, fs);
        Rect2 r = new(frameR - sz.X - 18f, frameT + 42f, sz.X + 10f, 16f);
        DrawRect(r, tagBg);
        DrawRect(r, new Color("FDE047"), filled: false, width: 1f);
        DrawString(font, new Vector2(r.Position.X + 5f, r.Position.Y + 12f),
                   tag, HorizontalAlignment.Left, -1, fs, Colors.White);
    }

    private void DrawCopyPipsBar(Rect2 rect, Font font)
    {
        DrawRect(rect, new Color(0.07f, 0.09f, 0.16f, 0.90f));
        DrawRect(rect, new Color("475569"), filled: false, width: 1f);

        int cap = Math.Max(1, _maxCopyLimit);
        float cy = rect.Position.Y + rect.Size.Y * 0.5f;
        float cx = rect.Position.X + rect.Size.X * 0.5f;

        if (cap <= 5)
        {
            float spacing = 14f;
            float startX = cx - (cap - 1) * spacing * 0.5f;
            for (int i = 0; i < cap; i++)
            {
                Vector2 p = new(startX + i * spacing, cy);
                bool filled = i < _inDeckCount;
                DrawCircle(p, 4.5f, filled ? new Color("FBBF24") : new Color("1E293B"));
                DrawArc(p, 4.5f, 0, Mathf.Tau, 16, filled ? new Color("FEF08A") : new Color("64748B"), 1.2f);
            }
        }
        else
        {
            string txt = $"{_inDeckCount} / {cap}";
            Vector2 sz = font.GetStringSize(txt, HorizontalAlignment.Left, -1, 11);
            DrawString(font, new Vector2(cx - sz.X * 0.5f, cy + 4f),
                       txt, HorizontalAlignment.Left, -1, 11,
                       _inDeckCount >= cap ? SvWbTheme.AccentGold : SvWbTheme.AccentCyan);
        }
    }

    private void DrawOutlinedNumber(Font font, Vector2 pos, string text, int fontSize, Color fg, Color outline)
    {
        Vector2[] offsets = { new(-1.5f, 0), new(1.5f, 0), new(0, -1.5f), new(0, 1.5f), new(1.5f, 1.5f) };
        foreach (var off in offsets)
            DrawString(font, pos + off, text, HorizontalAlignment.Left, -1, fontSize, outline);
        DrawString(font, pos, text, HorizontalAlignment.Left, -1, fontSize, fg);
    }

    private static Vector2[] ScalePolygon(Vector2[] poly, Vector2 pivot, float scale)
    {
        var res = new Vector2[poly.Length];
        for (int i = 0; i < poly.Length; i++)
            res[i] = pivot + (poly[i] - pivot) * scale;
        return res;
    }

    private static Vector2[] ClosePoly(Vector2[] poly)
    {
        var res = new Vector2[poly.Length + 1];
        Array.Copy(poly, res, poly.Length);
        res[^1] = poly[0];
        return res;
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is not InputEventMouseButton mb || !mb.Pressed) return;
        if (mb.ButtonIndex == MouseButton.Left)
        {
            OnLeftClick?.Invoke(Card);
            AcceptEvent();
        }
        else if (mb.ButtonIndex == MouseButton.Right)
        {
            OnRightClick?.Invoke(Card);
            AcceptEvent();
        }
    }
}
```

### `src/Ui/Widgets/CostCurveWidget.cs`

```csharp
using System;
using System.Linq;
using Godot;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Widgets;

/// 1~8+ 费用曲线柱状图。
public partial class CostCurveWidget : Control
{
    private int[] _bins = new int[8];
    
    public void SetData(int[] bins)
    {
        _bins = bins ?? new int[8];
        QueueRedraw();
    }

    public override void _Draw()
    {
        var size = Size;
        if (size.X <= 0 || size.Y <= 0) return;

        int max = _bins.Length == 0 ? 0 : _bins.Max();
        if (max <= 0) max = 1;

        int n = 8;
        float gap = 4f;
        float barW = (size.X - gap * (n - 1)) / n;
        float labelH = 14f;
        float baseY = size.Y - labelH;

        var font = ThemeDB.FallbackFont;
        int fs = 10;

        for (int i = 0; i < n; i++)
        {
            float x = i * (barW + gap);
            int v = i < _bins.Length ? _bins[i] : 0;
            float h = baseY * (v / (float)max);
            if (v > 0 && h < 3) h = 3;

            // 柱体：青蓝渐变（用两段矩形近似）
            if (h > 0)
            {
                var top = new Color("00E5FF");
                var bot = new Color(0.02f, 0.30f, 0.55f, 0.95f);
                DrawRect(new Rect2(x, baseY - h, barW, h), bot);
                DrawRect(new Rect2(x, baseY - h, barW, h * 0.45f), top);
            }
            else
            {
                DrawRect(new Rect2(x, baseY - 2, barW, 2), new Color("2A3652"));
            }

            // 柱顶数字
            if (v > 0)
            {
                string t = v.ToString();
                float tw = font.GetStringSize(t, HorizontalAlignment.Left, -1, fs).X;
                DrawString(font, new Vector2(x + (barW - tw) / 2, baseY - h - 2),
                           t, HorizontalAlignment.Left, -1, fs, new Color("F8FAFC"));
            }

            // 底部费用标签
            string lbl = i < 7 ? (i + 1).ToString() : "8+";
            float lw = font.GetStringSize(lbl, HorizontalAlignment.Left, -1, fs).X;
            DrawString(font, new Vector2(x + (barW - lw) / 2, size.Y - 2),
                       lbl, HorizontalAlignment.Left, -1, fs, new Color("94A3B8"));
        }
    }
}
```

### `src/Ui/Widgets/DeckStripWidget.cs`

```csharp
using System;
using Godot;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.Ui.Theme;

namespace ShadowverseFan.Ui.Widgets;

/// 构筑台右侧的条状缩略卡（一行 38px）。左键减 1，右键开检视窗。
public partial class DeckStripWidget : PanelContainer
{
    public CardDef Card { get; private set; }
    public event Action<CardDef> OnLeftClick;
    public event Action<CardDef> OnRightClick;
    public event Action<CardDef, Control> OnHoverEntered;
    public event Action<CardDef> OnHoverExited;

    private Label _countLabel;

    public void Setup(CardDef def, int count, int limit)
    {
        Card = def ?? throw new ArgumentNullException(nameof(def));
        CustomMinimumSize = new Vector2(0, 38);
        MouseFilter = MouseFilterEnum.Stop;
        MouseDefaultCursorShape = CursorShape.PointingHand;

        // 牌组条也要能弹效果浮窗 —— 卡面本体不印效果文字，
        // 玩家在右侧清单里看到一条卡名时，必须能悬停读到它到底做什么。
        MouseEntered += () => OnHoverEntered?.Invoke(Card, this);
        MouseExited  += () => OnHoverExited?.Invoke(Card);

        Color clanCol = SvWbTheme.ClanColor(def.Clan.IsValid ? def.Clan.Name : null);
        AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            SvWbTheme.BgSurface, SvWbTheme.BorderSubtle, 6, 1, 0));

        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 8);
        AddChild(row);

        // 费用块
        var costBox = new PanelContainer { CustomMinimumSize = new Vector2(32, 0) };
        costBox.AddThemeStyleboxOverride("panel", SvWbTheme.MakePanelBox(
            new Color("0284C7"), SvWbTheme.AccentCyan, 5, 1, 0));
        var costLbl = new Label
        {
            Text = def.BaseCost.ToString(),
            HorizontalAlignment = HorizontalAlignment.Center,
            VerticalAlignment = VerticalAlignment.Center,
        };
        costLbl.AddThemeFontSizeOverride("font_size", 13);
        costLbl.AddThemeColorOverride("font_color", Colors.White);
        costBox.AddChild(costLbl);
        row.AddChild(costBox);

        // 卡名（带职业色微光）
        bool hasMod = def.DeckModifiers != null && def.DeckModifiers.Count > 0;
        var nameLbl = new Label
        {
            Text = (!string.IsNullOrWhiteSpace(def.NameChs) ? def.NameChs : def.Name)
                   + (hasMod ? "  ★规则" : ""),
            SizeFlagsHorizontal = SizeFlags.ExpandFill,
            VerticalAlignment = VerticalAlignment.Center,
            ClipText = true,
        };
        nameLbl.AddThemeFontSizeOverride("font_size", 12);
        nameLbl.AddThemeColorOverride("font_color",
            hasMod ? SvWbTheme.AccentPurple : clanCol.Lerp(Colors.White, 0.5f));
        row.AddChild(nameLbl);

        // 张数徽章
        _countLabel = new Label { VerticalAlignment = VerticalAlignment.Center };
        _countLabel.AddThemeFontSizeOverride("font_size", 12);
        row.AddChild(_countLabel);
        UpdateCount(count, limit);
    }

    public void UpdateCount(int count, int limit)
    {
        if (_countLabel == null) return;
        // 上限被 OverrideSelfCopyLimit 改过时显示 ×N/M，否则只显示 ×N。
        _countLabel.Text = limit != 3 ? $"×{count}/{limit}" : $"×{count}";
        _countLabel.AddThemeColorOverride("font_color",
            count >= limit ? SvWbTheme.AccentGold : SvWbTheme.TextSecondary);
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is not InputEventMouseButton mb || !mb.Pressed) return;
        if (mb.ButtonIndex == MouseButton.Left) { OnLeftClick?.Invoke(Card); AcceptEvent(); }
        else if (mb.ButtonIndex == MouseButton.Right) { OnRightClick?.Invoke(Card); AcceptEvent(); }
    }
}
```

