using System;
using System.Collections.Generic;
using System.Linq;
using System.Runtime.CompilerServices;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.DeckSearch.V11;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

internal enum V10ActionStep { Main, Target, Material, Mode, Mulligan, Stop, NativeAlternative, Cancel }

internal readonly record struct V10ActionOption(
    V10ActionStep Step,
    int Value,
    int ActionKind,
    int NativeIndex = -1,
    int EntityIndex = -1,
    int ModeId = -1,
    int SourceRule = -1,
    int TargetRule = -1,
    int ProductRule = -1,
    int OperatorRule = -1,
    bool IsChosen = false,
    int Multiplicity = 1,
    float Opt0 = 0f,
    float Opt1 = 0f,
    float Opt2 = 0f,
    float Opt3 = 0f,
    float Opt4 = 0f,
    float Opt5 = 0f,
    float Opt6 = 0f,
    float Opt7 = 0f,
    float Opt8 = 0f,
    float Opt9 = 0f,
    float Opt10 = 0f,
    float Opt11 = 0f,
    float Opt12 = 0f,
    float Opt13 = 0f,
    float Opt14 = 0f,
    float Opt15 = 0f)
{
    public bool IsAction => !IsChosen;
}

internal sealed class V10ActionAdapter
{
    private readonly V9EncodedObservation _obs;
    private readonly bool _mergeSymmetry;
    private sealed class Node
    {
        public readonly Dictionary<V10ActionOption, Node> Children = new();
        public readonly List<int> Leaves = new();
        public readonly List<int> Descendants = new();
    }

    private Node _node = new();
    private int[][] _nativeRows = Array.Empty<int[]>();
    private V10ActionOption[] _options = Array.Empty<V10ActionOption>();
    private Node[] _next = Array.Empty<Node>();
    private bool _finished;
    private readonly List<V10ActionOption> _prefix = new();

    // Incremental PendingChoice state (avoids FullMenu combinatorial/permutation explosion)
    private V9MatchWorld _world;
    private bool _incChoiceMode;
    private bool _incChoiceOrdered;
    private int _incChoiceMin;
    private int _incChoiceMax;
    private int _incChoiceKind;
    private int _incChoiceEmptyMenuIdx = -1;
    private int[] _incChoiceIds = Array.Empty<int>();
    private V10ActionOption[] _incChoiceTemplates = Array.Empty<V10ActionOption>();
    private readonly List<int> _pickedChoiceIndices = new();
    private readonly List<int> _pickedChoiceIds = new();

    // Incremental FuseCards state (avoids 2^8=255 material powerset enumeration)
    private sealed class FuseHostGroup
    {
        public required RuntimeEntity Host;
        public required V10ActionOption RootOption;
        public required int[] NativeIndices;
        public required RuntimeEntity[] Materials;
        public required int[] MaterialNativeIndices;
        public required V10ActionOption[] MaterialOptions;
    }

    private Dictionary<V10ActionOption, FuseHostGroup> _fuseGroups;
    private FuseHostGroup _activeFuse;
    private readonly List<int> _pickedMatIndices = new();
    private readonly List<RuntimeEntity> _pickedMats = new();

    public IReadOnlyList<V10ActionOption> Prefix => _prefix;
    public int PickedCount => _prefix.Count;
    public IReadOnlyList<V10ActionOption> Options => _options;
    public PlayerAction CommittedFuse { get; private set; }
    public int[] CommittedChoice { get; private set; }

    private readonly bool _allowCancel;
    public bool CommittedCancel { get; private set; }

    public V10ActionAdapter(V9MatchWorld world, bool enableCancel = false, bool forbidExtraPp = false)
    {
        ArgumentNullException.ThrowIfNull(world);
        if (world.CurrentObs == null) throw new InvalidOperationException("Prepare the V9 decision first.");
        _world = world;
        _allowCancel = enableCancel && world.CurrentPrompt?.CanCancel == true && world.Runner.PreAction != null;
        _obs = world.CurrentObs;
        // Do not quotient physical actions without transition-equivalence proof.
        _mergeSymmetry = false;
        if (world.CurrentIncrementalAr && world.CurrentPrompt != null)
        {
            InitIncrementalChoice(world);
            AppendCancel();
            return;
        }
        bool skipExtraPp = forbidExtraPp && world.CurrentPrompt == null &&
            world.CurrentLegal != null && world.CurrentLegal.Any(a => a.Kind != PlayerActionKind.UseExtraPp);
        if (world.CurrentIncrementalAr && world.CurrentPrompt == null &&
            world.CurrentLegal != null && world.CurrentLegal.Any(a => a.Kind == PlayerActionKind.FuseCards))
        {
            InitIncrementalFuseAndTrie(world, skipExtraPp);
            return;
        }
        BuildTrie(Paths(world, skipExtraPp), mergeSymmetry: false);
        AppendCancel();
    }

    internal V10ActionAdapter(IEnumerable<(int NativeIndex, V10ActionOption[] Path)> paths, V9EncodedObservation obs = null)
    {
        _obs = obs;
        _mergeSymmetry = false;
        BuildTrie(paths, mergeSymmetry: false);
    }

    private void BuildTrie(IEnumerable<(int NativeIndex, V10ActionOption[] Path)> paths, bool mergeSymmetry)
    {
        var indices = new HashSet<int>();
        foreach (var (index, path) in paths)
        {
            if (index < 0 || !indices.Add(index))
                throw new InvalidOperationException("Native indices must be nonnegative and unique.");
            var node = _node;
            foreach (var step in path)
            {
                if (!node.Children.TryGetValue(step, out var child))
                    node.Children.Add(step, child = new Node());

                child.Descendants.Add(index);
                node = child;
            }
            node.Leaves.Add(index);
        }
        Refresh(mergeSymmetry);
    }

    private static void InspectBranchNodes(
        IReadOnlyList<EffectNode> nodes,
        BattleState state,
        V9RuleGraph graph,
        V9RuleGraphIndex ruleIndex,
        ref int targetRule,
        ref CardDef spawnDef,
        ref bool hasDmgOrRemove,
        ref bool hasHealOrBuff,
        ref bool hasDraw,
        ref bool hasSummonOrTransform,
        ref bool hasResource,
        int depth = 0)
    {
        if (nodes == null || depth > 5) return;
        for (int i = 0; i < nodes.Count; i++)
        {
            var n = nodes[i];
            if (n == null) continue;
            switch (n)
            {
                case DealDamageNode:
                    hasDmgOrRemove = true;
                    break;
                case MoveZoneNode mv:
                    if (mv.IsDestroy || mv.ToZone is ZoneRef.Banished or ZoneRef.Hand)
                        hasDmgOrRemove = true;
                    if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Deck)
                        hasDraw = true;
                    break;
                case RestoreLifeNode or AdjustLifeNode or ModifyStatsNode or EvolveNode:
                    hasHealOrBuff = true;
                    break;
                case SpawnCardNode sp:
                    hasSummonOrTransform = true;
                    if (sp.CardId > 0)
                    {
                        if (targetRule < 0 && ruleIndex != null)
                            targetRule = ruleIndex.GetPlayRule(sp.CardId);
                        spawnDef ??= state?.CardDefOf(sp.CardId) ?? graph?.CompiledCards.GetValueOrDefault(sp.CardId);
                    }
                    break;
                case TransformNode tr:
                    hasSummonOrTransform = true;
                    if (tr.IntoCardId > 0)
                    {
                        if (targetRule < 0 && ruleIndex != null)
                            targetRule = ruleIndex.GetPlayRule(tr.IntoCardId);
                        spawnDef ??= state?.CardDefOf(tr.IntoCardId) ?? graph?.CompiledCards.GetValueOrDefault(tr.IntoCardId);
                    }
                    break;
                case MergeBoardNode mb:
                    hasSummonOrTransform = true;
                    if (mb.ResultCardId > 0)
                    {
                        if (targetRule < 0 && ruleIndex != null)
                            targetRule = ruleIndex.GetPlayRule(mb.ResultCardId);
                        spawnDef ??= state?.CardDefOf(mb.ResultCardId) ?? graph?.CompiledCards.GetValueOrDefault(mb.ResultCardId);
                    }
                    break;
                case GrantAbilityNode ga when ga.Granted != null:
                    if (targetRule < 0 && ruleIndex != null)
                        targetRule = ruleIndex.GetGrantRule(ga.Granted);
                    break;
                case ModifyCostNode or ModifyCounterNode:
                    hasResource = true;
                    break;
                case ConditionalNode cn:
                    InspectBranchNodes(cn.Then, state, graph, ruleIndex, ref targetRule, ref spawnDef,
                        ref hasDmgOrRemove, ref hasHealOrBuff, ref hasDraw, ref hasSummonOrTransform, ref hasResource, depth + 1);
                    InspectBranchNodes(cn.Else, state, graph, ruleIndex, ref targetRule, ref spawnDef,
                        ref hasDmgOrRemove, ref hasHealOrBuff, ref hasDraw, ref hasSummonOrTransform, ref hasResource, depth + 1);
                    break;
                case LoopNode lp:
                    InspectBranchNodes(lp.Body, state, graph, ruleIndex, ref targetRule, ref spawnDef,
                        ref hasDmgOrRemove, ref hasHealOrBuff, ref hasDraw, ref hasSummonOrTransform, ref hasResource, depth + 1);
                    break;
            }
        }
    }

    private void InitIncrementalChoice(V9MatchWorld world)
    {
        _incChoiceMode = true;
        var prompt = world.CurrentPrompt;
        var obs = world.CurrentObs;
        _incChoiceKind = (int)prompt.Kind;
        var step = world.CurrentIsMulligan ? V10ActionStep.Mulligan
            : prompt.Kind is ChoiceKind.SelectMode or ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant ? V10ActionStep.Mode
            : V10ActionStep.Target;
        _incChoiceOrdered = V9MatchWorld.Ordered(prompt, world.Runner);
        _incChoiceIds = prompt.Candidates.Distinct().ToArray();
        _incChoiceMin = Math.Max(0, prompt.MinSelect);
        _incChoiceMax = Math.Min(prompt.MaxSelect, _incChoiceIds.Length);
        if (_incChoiceMin > _incChoiceMax)
            throw new InvalidOperationException("V10 incremental choice has MinSelect > MaxSelect.");

        var pSrc = world.Runner != null ? V9PublicState.PromptSource.Of(world.Runner) : default;
        float optKind = Math.Clamp((_incChoiceKind + 1f) / 8f, 0f, 1f);
        float optOrdered = _incChoiceOrdered ? 1f : 0f;
        float optSrcAct = pSrc.Action.HasValue ? Math.Clamp(((int)pSrc.Action.Value + 1f) / 9f, 0f, 1f) : 0f;
        float optSrcTrig = pSrc.Trigger.HasValue ? ((int)pSrc.Trigger.Value + 1f) / 64f : 0f;

        int fallbackSrcRule = -1;
        if (prompt.Kind != ChoiceKind.Mulligan && world.RuleIndex != null)
        {
            if (pSrc.Face != null)
                fallbackSrcRule = V9PublicState.PlayRule(world.RuleIndex, pSrc.Face);
            if (fallbackSrcRule < 0)
                fallbackSrcRule = pSrc.Operator(world.RuleIndex);
        }

        BranchModeNode branchMode = null;
        if (prompt.Kind == ChoiceKind.SelectMode && world.Runner != null)
            branchMode = V9Guide.PendingProgram(world.Runner, ChoiceKind.SelectMode).OfType<BranchModeNode>().FirstOrDefault();

        int candEntryCount = _incChoiceMax > 0 ? _incChoiceIds.Length : 0;
        _incChoiceEmptyMenuIdx = _incChoiceMin == 0 ? candEntryCount : -1;
        _incChoiceTemplates = new V10ActionOption[candEntryCount];
        for (int i = 0; i < candEntryCount; i++)
        {
            int id = _incChoiceIds[i];
            int entRow = obs.TargetIdx[i];
            if (entRow < 0 && obs.MaterialPtr[i + 1] - obs.MaterialPtr[i] == 1)
                entRow = obs.MaterialIdx[obs.MaterialPtr[i]];
            int subjRow = obs.SubjectIdx[i];
            int srcRule = RowRule(obs, subjRow);
            if (srcRule < 0 && prompt.Kind != ChoiceKind.Mulligan)
                srcRule = fallbackSrcRule;

            int targRule = step == V10ActionStep.Mode ? -1 : RowRule(obs, entRow);
            int prodRule = obs.ProductRules[i];
            int opRule = obs.ActionRules[i];
            if (opRule < 0 && prompt.Kind != ChoiceKind.Mulligan && world.RuleIndex != null)
                opRule = pSrc.Operator(world.RuleIndex);

            float hasCard = 0f, baseCost = 0f, baseAtk = 0f, baseLife = 0f;
            float opt11 = 0f, opt12 = 0f, opt13 = 0f, opt14 = 0f, opt15 = 0f;

            if (prompt.Kind is ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant)
            {
                if (prodRule < 0 && world.RuleIndex != null)
                    prodRule = world.RuleIndex.GetPlayRule(id);
                var def = world.State?.CardDefOf(id) ?? world.Graph?.CompiledCards.GetValueOrDefault(id);
                if (def != null)
                {
                    hasCard = 1f;
                    baseCost = Math.Clamp(def.BaseCost / 10f, 0f, 2f);
                    baseAtk = Math.Clamp(def.BaseAttack / 10f, 0f, 2f);
                    baseLife = Math.Clamp(def.BaseLife / 10f, 0f, 2f);
                    opt15 = ((int)def.Kind + 1f) / 10f;
                }
            }
            else if (prompt.Kind == ChoiceKind.SelectMode)
            {
                CardDef spawnDef = null;
                bool hasDmgOrRemove = false, hasHealOrBuff = false, hasDraw = false, hasSummonOrTransform = false, hasResource = false;
                if (branchMode?.Options != null && id >= 0 && id < branchMode.Options.Count)
                {
                    InspectBranchNodes(
                        branchMode.Options[id],
                        world.State,
                        world.Graph,
                        world.RuleIndex,
                        ref targRule,
                        ref spawnDef,
                        ref hasDmgOrRemove,
                        ref hasHealOrBuff,
                        ref hasDraw,
                        ref hasSummonOrTransform,
                        ref hasResource);
                }
                if (spawnDef != null)
                {
                    hasCard = 1f;
                    baseCost = Math.Clamp(spawnDef.BaseCost / 10f, 0f, 2f);
                    baseAtk = Math.Clamp(spawnDef.BaseAttack / 10f, 0f, 2f);
                    baseLife = Math.Clamp(spawnDef.BaseLife / 10f, 0f, 2f);
                }
                opt11 = hasDmgOrRemove ? 1f : 0f;
                opt12 = hasHealOrBuff ? 1f : 0f;
                opt13 = hasDraw ? 1f : 0f;
                opt14 = hasSummonOrTransform ? 1f : 0f;
                opt15 = Math.Clamp((id + 1f) / 6f, 0f, 2f) + (hasResource ? 0.5f : 0f);
            }

            _incChoiceTemplates[i] = new V10ActionOption(
                step,
                id,
                _incChoiceKind,
                NativeIndex: -1,
                EntityIndex: entRow,
                ModeId: step == V10ActionStep.Mode ? id : -1,
                SourceRule: srcRule,
                TargetRule: targRule,
                ProductRule: prodRule,
                OperatorRule: opRule,
                Opt0: optKind,
                Opt1: optOrdered,
                Opt2: optSrcAct,
                Opt3: optSrcTrig,
                Opt7: hasCard,
                Opt8: baseCost,
                Opt9: baseAtk,
                Opt10: baseLife,
                Opt11: opt11,
                Opt12: opt12,
                Opt13: opt13,
                Opt14: opt14,
                Opt15: opt15);
        }
        RefreshIncrementalChoice();
    }

    private void RefreshIncrementalChoice()
    {
        var options = new List<V10ActionOption>();
        var rows = new List<int[]>();
        int stopSrcRule = _obs != null && _obs.SubjectIdx.Length > 0 ? RowRule(_obs, _obs.SubjectIdx[0]) : -1;
        int stopProdRule = _obs != null && _obs.ProductRules.Length > 0 ? _obs.ProductRules[0] : -1;
        int stopOpRule = _obs != null && _obs.ActionRules.Length > 0 ? _obs.ActionRules[0] : -1;
        if (stopSrcRule < 0 && _incChoiceTemplates.Length > 0)
            stopSrcRule = _incChoiceTemplates[0].SourceRule;
        if (stopOpRule < 0 && _incChoiceTemplates.Length > 0)
            stopOpRule = _incChoiceTemplates[0].OperatorRule;

        float optKind = _incChoiceTemplates.Length > 0
            ? _incChoiceTemplates[0].Opt0
            : Math.Clamp((_incChoiceKind + 1f) / 8f, 0f, 1f);
        float optOrdered = _incChoiceOrdered ? 1f : 0f;
        float optSrcAct = _incChoiceTemplates.Length > 0 ? _incChoiceTemplates[0].Opt2 : 0f;
        float optSrcTrig = _incChoiceTemplates.Length > 0 ? _incChoiceTemplates[0].Opt3 : 0f;

        if (_pickedChoiceIds.Count >= _incChoiceMin && (_pickedChoiceIds.Count < _incChoiceMax || _incChoiceMax == 0))
        {
            options.Add(new V10ActionOption(
                V10ActionStep.Stop,
                -1,
                _incChoiceKind,
                NativeIndex: -1,
                EntityIndex: -1,
                SourceRule: stopSrcRule,
                TargetRule: -1,
                ProductRule: stopProdRule,
                OperatorRule: stopOpRule,
                Opt0: optKind,
                Opt1: optOrdered,
                Opt2: optSrcAct,
                Opt3: optSrcTrig,
                Opt4: Math.Clamp(_pickedChoiceIds.Count / 4f, 0f, 2f)));
            rows.Add(Array.Empty<int>());
        }

        if (_pickedChoiceIds.Count < _incChoiceMax)
        {
            var rawOpts = new List<V10ActionOption>(_incChoiceIds.Length);
            var rawRows = new List<int[]>(_incChoiceIds.Length);
            for (int i = 0; i < _incChoiceIds.Length; i++)
            {
                if (_pickedChoiceIndices.Contains(i)) continue;
                rawOpts.Add(_incChoiceTemplates[i] with { NativeIndex = -1, Multiplicity = 1 });
                rawRows.Add(Array.Empty<int>());
            }
            if (_mergeSymmetry)
                MergeSymmetricOptions(rawOpts, rawRows, null, options, rows, null);
            else
            {
                options.AddRange(rawOpts);
                rows.AddRange(rawRows);
            }
        }

        if (options.Count == 0)
            throw new InvalidOperationException("V10 incremental choice decision has no valid option.");
        _options = options.ToArray();
        _next = new Node[_options.Length];
        _nativeRows = rows.ToArray();
    }

    private (int ProductRule, int MatCount, int CostSum, int KindCount, bool HasProd, float ProdCost, float ProdAtk, float ProdLife) ComputeFusePreview(
        RuntimeEntity host, IReadOnlyList<RuntimeEntity> mats)
    {
        int costSum = 0;
        var distinctIds = new HashSet<int>();
        var matDefs = new List<CardDef>(mats.Count);
        for (int i = 0; i < mats.Count; i++)
        {
            var m = mats[i];
            if (m == null) continue;
            costSum += m.Cost;
            if (m.Def != null)
            {
                if (m.Def.CardId > 0) distinctIds.Add(m.Def.CardId);
                matDefs.Add(m.Def);
            }
        }
        int prodRule = -1;
        bool hasProd = false;
        float pCost = 0f, pAtk = 0f, pLife = 0f;
        if (_world?.Graph != null && _world?.RuleIndex != null && host?.Def != null && mats.Count > 0)
        {
            var sc = _world.State.Schema;
            int exCnt = host.Counters.GetValueOrDefault(sc.Counter("fuse_count"));
            int exCost = host.Counters.GetValueOrDefault(sc.Counter("fuse_cost"));
            int predCid = _world.Graph.PredictFuseProductCardId(host.Def, exCnt, exCost, host.FusedKinds, matDefs, costSum);
            if (predCid > 0 && _world.Graph.CompiledCards.TryGetValue(predCid, out var prodDef))
            {
                prodRule = _world.RuleIndex.GetPlayRule(predCid);
                hasProd = true;
                pCost = Math.Clamp(prodDef.BaseCost / 10f, 0f, 2f);
                pAtk = Math.Clamp(prodDef.BaseAttack / 10f, 0f, 2f);
                pLife = Math.Clamp(prodDef.BaseLife / 10f, 0f, 2f);
            }
        }
        return (prodRule, mats.Count, costSum, distinctIds.Count, hasProd, pCost, pAtk, pLife);
    }

    private static (int Dealt, bool ConsumedBarrier) PreviewCombatDamage(
        BattleState state, RuntimeEntity attacker, RuntimeEntity target)
    {
        if (state == null || attacker == null || target == null) return (0, false);
        var sc = state.Schema;
        bool HasKw(RuntimeEntity e, string kw) => state.HasEffectiveKeyword(e, sc.Keyword(kw));
        int raw = HasKw(attacker, "combat_damage_by_life") ? attacker.Life : attacker.Attack;
        if (raw < 0) return (0, false);

        if (target.Zone == ZoneRef.Leader && HasKw(target, "redirect_damage_to_enemy_leader"))
            target = state.Players[1 - target.PlayerId].Leader ?? target;

        if (HasKw(target, "barrier"))
            return (0, true);

        if (raw == 0) return (0, false);
        if (target.IsSuperEvolved && state.ActivePlayer == target.PlayerId) return (0, false);
        if (HasKw(target, "immune_damage") || HasKw(target, "immune_combat_damage")) return (0, false);

        int amount = raw;
        amount = state.ApplyDealtDelta(attacker.PlayerId, attacker, amount, DamageSourceMask.Combat);
        amount = state.ApplyTakenDelta(target, amount, DamageSourceMask.Combat);
        if (target.KeywordValues.TryGetValue(sc.Keyword("damage_taken_bonus"), out int bonus))
            amount += bonus;
        if (amount <= 0) return (0, false);

        amount = state.ApplyDealtCap(attacker.PlayerId, attacker, amount, DamageSourceMask.Combat);
        amount = state.ApplyTakenCap(target, amount, DamageSourceMask.Combat);
        if (target.KeywordValues.TryGetValue(sc.Keyword("damage_cap"), out int cap))
            amount = Math.Min(amount, cap);
        if (amount <= 0) return (0, false);

        return (amount, false);
    }

    private static (float KillsTarget, float AttackerSurvives, float BreaksWard, float IsLethalLeader) ComputeAttackOutcome(
        BattleState state, RuntimeEntity attacker, RuntimeEntity target)
    {
        if (state == null || attacker == null || target == null)
            return (0f, 0f, 0f, 0f);
        var sc = state.Schema;
        bool HasKw(RuntimeEntity e, string kw) => state.HasEffectiveKeyword(e, sc.Keyword(kw));

        if (target.Zone == ZoneRef.Leader)
        {
            var effTarget = HasKw(target, "redirect_damage_to_enemy_leader")
                ? (state.Players[1 - target.PlayerId].Leader ?? target)
                : target;
            var (dealt, _) = PreviewCombatDamage(state, attacker, target);
            bool lethal = effTarget.PlayerId == target.PlayerId && dealt >= effTarget.Life;
            return (0f, 1f, 0f, lethal ? 1f : 0f);
        }

        if (target.Zone == ZoneRef.Board)
        {
            var (dealtToDef, defBarrier) = PreviewCombatDamage(state, attacker, target);
            var (dealtToAtk, _) = PreviewCombatDamage(state, target, attacker);
            bool defDies = (target.Life - dealtToDef <= 0)
                || (HasKw(attacker, "bane") && !HasKw(target, "cannot_destroy")
                    && !(target.IsSuperEvolved && state.ActivePlayer == target.PlayerId));
            bool atkDies = (attacker.Life - dealtToAtk <= 0)
                || (HasKw(target, "bane") && !HasKw(attacker, "cannot_destroy")
                    && !(attacker.IsSuperEvolved && state.ActivePlayer == attacker.PlayerId));
            bool breaksWard = HasKw(target, "ward") && (defDies || defBarrier);
            return (defDies ? 1f : 0f, atkDies ? 0f : 1f, breaksWard ? 1f : 0f, 0f);
        }

        return (0f, 1f, 0f, 0f);
    }

    private void InitIncrementalFuseAndTrie(V9MatchWorld world, bool skipExtraPp = false)
    {
        var encoded = world.CurrentObs;
        var visibleRows = new Dictionary<int, int>();
        for (int i = 0; i < world.CurrentLegal.Count; i++)
        {
            var action = world.CurrentLegal[i];
            if (action.Subject != null && encoded.SubjectIdx[i] >= 0)
                visibleRows[action.Subject.EntityId] = encoded.SubjectIdx[i];
            if (action.Target != null && encoded.TargetIdx[i] >= 0)
                visibleRows[action.Target.EntityId] = encoded.TargetIdx[i];
            int first = encoded.MaterialPtr[i];
            if (action.Materials == null || encoded.MaterialPtr[i + 1] - first != action.Materials.Count)
                continue;
            int j = 0;
            foreach (var material in action.Materials)
                visibleRows[material.EntityId] = encoded.MaterialIdx[first + j++];
        }

        var mainFacts = MainFacts(world);
        var nonFusePaths = new List<(int NativeIndex, V10ActionOption[] Path)>();
        var fuseOrder = new List<RuntimeEntity>();
        var fuseEntries = new Dictionary<int, (RuntimeEntity Host, int FirstNativeIdx, List<int> NativeIndices, List<(RuntimeEntity Mat, int NativeIdx)> Mats)>();

        for (int i = 0; i < world.CurrentLegal.Count; i++)
        {
            var a = world.CurrentLegal[i];
            if (skipExtraPp && a.Kind == PlayerActionKind.UseExtraPp) continue;
            int k = (int)a.Kind;
            if (a.Kind == PlayerActionKind.FuseCards && a.Subject != null && a.Materials != null && a.Materials.Count > 0)
            {
                int hostId = a.Subject.EntityId;
                if (!fuseEntries.TryGetValue(hostId, out var entry))
                {
                    entry = (a.Subject, i, new List<int>(), new List<(RuntimeEntity, int)>());
                    fuseEntries.Add(hostId, entry);
                    fuseOrder.Add(a.Subject);
                }
                entry.NativeIndices.Add(i);
                foreach (var m in a.Materials)
                {
                    if (m != null && !entry.Mats.Any(x => x.Mat.EntityId == m.EntityId))
                        entry.Mats.Add((m, i));
                }
                continue;
            }

            var path = new List<V10ActionOption>
            {
                MainOption(a, encoded, i, mainFacts, world)
            };
            if (a.Target != null)
            {
                var (kills, surv, bward, lethal) = a.Kind == PlayerActionKind.Attack
                    ? ComputeAttackOutcome(world.State, a.Subject, a.Target)
                    : (0f, 0f, 0f, 0f);
                path.Add(new(
                    V10ActionStep.Target,
                    a.Target.EntityId,
                    k,
                    EntityIndex: encoded.TargetIdx[i],
                    SourceRule: RowRule(encoded, encoded.SubjectIdx[i]),
                    TargetRule: RowRule(encoded, encoded.TargetIdx[i]),
                    Opt11: kills,
                    Opt12: surv,
                    Opt13: bward,
                    Opt14: lethal));
            }
            if (a.Materials != null)
                foreach (var m in a.Materials)
                    path.Add(new(V10ActionStep.Material, m.EntityId, k, EntityIndex: visibleRows.GetValueOrDefault(m.EntityId, -1), SourceRule: RowRule(encoded, encoded.SubjectIdx[i])));
            nonFusePaths.Add((i, path.ToArray()));
        }

        if (nonFusePaths.Count > 0)
            BuildTrie(nonFusePaths, mergeSymmetry: _mergeSymmetry);

        _fuseGroups = new Dictionary<V10ActionOption, FuseHostGroup>(fuseOrder.Count);
        var options = new List<V10ActionOption>(_options);
        var next = new List<Node>(_next);
        var rows = new List<int[]>(_nativeRows);

        var rawFuseOpts = new List<V10ActionOption>(fuseOrder.Count);
        var rawFuseGroups = new List<FuseHostGroup>(fuseOrder.Count);

        foreach (var host in fuseOrder)
        {
            var entry = fuseEntries[host.EntityId];
            int firstIdx = entry.FirstNativeIdx;
            int subjRow = encoded.SubjectIdx[firstIdx];
            int srcRule = RowRule(encoded, subjRow);
            int opRule = encoded.ActionRules[firstIdx];
            var rootOpt = new V10ActionOption(
                V10ActionStep.Main,
                host.EntityId,
                (int)PlayerActionKind.FuseCards,
                NativeIndex: -1,
                EntityIndex: subjRow,
                SourceRule: srcRule,
                ProductRule: -1,
                OperatorRule: opRule);

            var mats = new RuntimeEntity[entry.Mats.Count];
            var matNat = new int[entry.Mats.Count];
            var matOpts = new V10ActionOption[entry.Mats.Count];
            for (int m = 0; m < entry.Mats.Count; m++)
            {
                var (matEnt, natIdx) = entry.Mats[m];
                mats[m] = matEnt;
                matNat[m] = natIdx;
                matOpts[m] = new V10ActionOption(
                    V10ActionStep.Material,
                    matEnt.EntityId,
                    (int)PlayerActionKind.FuseCards,
                    NativeIndex: -1,
                    EntityIndex: visibleRows.GetValueOrDefault(matEnt.EntityId, -1),
                    SourceRule: srcRule,
                    ProductRule: -1,
                    OperatorRule: encoded.ActionRules[natIdx]);
            }

            var group = new FuseHostGroup
            {
                Host = host,
                RootOption = rootOpt,
                NativeIndices = entry.NativeIndices.ToArray(),
                Materials = mats,
                MaterialNativeIndices = matNat,
                MaterialOptions = matOpts,
            };
            rawFuseOpts.Add(rootOpt);
            rawFuseGroups.Add(group);
        }

        if (_mergeSymmetry && rawFuseOpts.Count > 0)
        {
            var mergedFuseOpts = new List<V10ActionOption>(rawFuseOpts.Count);
            var mergedFuseRows = new List<int[]>(rawFuseOpts.Count);
            var dummyNodes = rawFuseOpts.Select(_ => (Node)null).ToList();
            var mergedNodes = new List<Node>(rawFuseOpts.Count);
            MergeSymmetricOptions(
                rawFuseOpts,
                rawFuseOpts.Select(_ => Array.Empty<int>()).ToList(),
                dummyNodes,
                mergedFuseOpts,
                mergedFuseRows,
                mergedNodes);
            for (int idx = 0; idx < mergedFuseOpts.Count; idx++)
            {
                var mOpt = mergedFuseOpts[idx];
                var grp = rawFuseGroups.First(g => g.Host.EntityId == mOpt.Value);
                _fuseGroups.Add(mOpt, grp);
                options.Add(mOpt);
                next.Add(null);
                rows.Add(Array.Empty<int>());
            }
        }
        else
        {
            for (int idx = 0; idx < rawFuseOpts.Count; idx++)
            {
                var rootOpt = rawFuseOpts[idx];
                _fuseGroups.Add(rootOpt, rawFuseGroups[idx]);
                options.Add(rootOpt);
                next.Add(null);
                rows.Add(Array.Empty<int>());
            }
        }

        if (options.Count == 0)
            throw new InvalidOperationException("V10 decision has no native action.");
        _options = options.ToArray();
        _next = next.ToArray();
        _nativeRows = rows.ToArray();
    }

    private void RefreshIncrementalFuse()
    {
        var grp = _activeFuse;
        var options = new List<V10ActionOption>();
        var rows = new List<int[]>();

        var validNext = new List<int>();
        var probe = new List<RuntimeEntity>(_pickedMats.Count + 1);
        probe.AddRange(_pickedMats);
        for (int j = 0; j < grp.Materials.Length; j++)
        {
            if (_pickedMatIndices.Contains(j)) continue;
            probe.Add(grp.Materials[j]);
            if (_world.Runner.Turns.CanFuseCards(_world.CurrentActor, grp.Host, probe, out _))
                validNext.Add(j);
            probe.RemoveAt(probe.Count - 1);
        }

        if (_pickedMats.Count >= 1 && validNext.Count > 0)
        {
            var (stopProdRule, stopCnt, stopCost, stopKinds, stopHasProd, stopPCost, stopPAtk, stopPLife) =
                ComputeFusePreview(grp.Host, _pickedMats);
            options.Add(new V10ActionOption(
                V10ActionStep.Stop,
                -1,
                (int)PlayerActionKind.FuseCards,
                NativeIndex: -1,
                EntityIndex: grp.RootOption.EntityIndex,
                SourceRule: grp.RootOption.SourceRule,
                ProductRule: stopProdRule,
                OperatorRule: grp.RootOption.OperatorRule,
                Opt4: Math.Clamp(stopCnt / 5f, 0f, 2f),
                Opt5: Math.Clamp(stopCost / 10f, 0f, 2f),
                Opt6: Math.Clamp(stopKinds / 4f, 0f, 2f),
                Opt7: stopHasProd ? 1f : 0f,
                Opt8: stopPCost,
                Opt9: stopPAtk,
                Opt10: stopPLife));
            rows.Add(Array.Empty<int>());
        }

        var rawMatOpts = new List<V10ActionOption>(validNext.Count);
        var rawMatRows = new List<int[]>(validNext.Count);
        for (int idx = 0; idx < validNext.Count; idx++)
        {
            int j = validNext[idx];
            probe.Add(grp.Materials[j]);
            var (candProdRule, candCnt, candCost, candKinds, candHasProd, candPCost, candPAtk, candPLife) =
                ComputeFusePreview(grp.Host, probe);
            probe.RemoveAt(probe.Count - 1);

            rawMatOpts.Add(grp.MaterialOptions[j] with
            {
                NativeIndex = -1,
                Multiplicity = 1,
                ProductRule = candProdRule,
                Opt4 = Math.Clamp(candCnt / 5f, 0f, 2f),
                Opt5 = Math.Clamp(candCost / 10f, 0f, 2f),
                Opt6 = Math.Clamp(candKinds / 4f, 0f, 2f),
                Opt7 = candHasProd ? 1f : 0f,
                Opt8 = candPCost,
                Opt9 = candPAtk,
                Opt10 = candPLife,
            });
            rawMatRows.Add(Array.Empty<int>());
        }

        if (_mergeSymmetry)
            MergeSymmetricOptions(rawMatOpts, rawMatRows, null, options, rows, null);
        else
        {
            options.AddRange(rawMatOpts);
            rows.AddRange(rawMatRows);
        }

        if (options.Count == 0)
            throw new InvalidOperationException("V10 incremental fuse has no valid material option.");
        _options = options.ToArray();
        _next = new Node[_options.Length];
        _nativeRows = rows.ToArray();
    }

    internal static IEnumerable<(int NativeIndex, V10ActionOption[] Path)> Paths(V9MatchWorld world, bool skipExtraPp = false)
    {
        ArgumentNullException.ThrowIfNull(world);
        if (world.CurrentObs == null) throw new InvalidOperationException("Prepare the V9 decision first.");
        if (world.CurrentPrompt != null)
        {
            var choices = world.CurrentPromptMenu.Choices;
            int kind = (int)world.CurrentPrompt.Kind;
            var step = world.CurrentIsMulligan ? V10ActionStep.Mulligan
                : world.CurrentPrompt.Kind.ToString() is "SelectMode" or "DiscoverCard" or "PlayVariant" ? V10ActionStep.Mode
                : V10ActionStep.Target;
            var obs = world.CurrentObs;
            var rows = new Dictionary<int, int>();
            for (int i = 0; i < choices.Count; i++)
            {
                var ids = choices[i];
                if (ids.Length > 0 && obs.TargetIdx[i] >= 0) rows[ids[0]] = obs.TargetIdx[i];
                int first = obs.MaterialPtr[i];
                if (obs.MaterialPtr[i + 1] - first != ids.Length) continue;
                for (int j = 0; j < ids.Length; j++) rows[ids[j]] = obs.MaterialIdx[first + j];
            }
            for (int i = 0; i < choices.Count; i++)
                yield return (i, choices[i].Select(id => new V10ActionOption(step, id, kind,
                    EntityIndex: rows.GetValueOrDefault(id, -1), ModeId: step == V10ActionStep.Mode ? id : -1, SourceRule: RowRule(obs, obs.SubjectIdx[i]), TargetRule: step == V10ActionStep.Mode ? -1 : RowRule(obs, rows.GetValueOrDefault(id, -1)))).ToArray());
            yield break;
        }

        var visibleRows = new Dictionary<int, int>();
        var encoded = world.CurrentObs;
        var mainFacts = MainFacts(world);
        for (int i = 0; i < world.CurrentLegal.Count; i++)
        {
            var action = world.CurrentLegal[i];
            if (action.Subject != null && encoded.SubjectIdx[i] >= 0)
                visibleRows[action.Subject.EntityId] = encoded.SubjectIdx[i];
            if (action.Target != null && encoded.TargetIdx[i] >= 0)
                visibleRows[action.Target.EntityId] = encoded.TargetIdx[i];
            int first = encoded.MaterialPtr[i];
            if (action.Materials == null || encoded.MaterialPtr[i + 1] - first != action.Materials.Count)
                continue;
            int j = 0;
            foreach (var material in action.Materials) visibleRows[material.EntityId] = encoded.MaterialIdx[first + j++];
        }
        for (int i = 0; i < world.CurrentLegal.Count; i++)
        {
            var a = world.CurrentLegal[i];
            if (skipExtraPp && a.Kind == PlayerActionKind.UseExtraPp) continue;
            int k = (int)a.Kind;
            var path = new List<V10ActionOption> { MainOption(a, encoded, i, mainFacts, world) };
            if (a.Target != null)
            {
                var (kills, surv, bward, lethal) = a.Kind == PlayerActionKind.Attack
                    ? ComputeAttackOutcome(world.State, a.Subject, a.Target)
                    : (0f, 0f, 0f, 0f);
                path.Add(new(
                    V10ActionStep.Target,
                    a.Target.EntityId,
                    k,
                    EntityIndex: encoded.TargetIdx[i],
                    SourceRule: RowRule(encoded, encoded.SubjectIdx[i]),
                    TargetRule: RowRule(encoded, encoded.TargetIdx[i]),
                    Opt11: kills,
                    Opt12: surv,
                    Opt13: bward,
                    Opt14: lethal));
            }
            if (a.Materials != null)
                foreach (var m in a.Materials)
                    path.Add(new(V10ActionStep.Material, m.EntityId, k,
                        EntityIndex: visibleRows.GetValueOrDefault(m.EntityId, -1), SourceRule: RowRule(encoded, encoded.SubjectIdx[i])));
            yield return (i, path.ToArray());
        }
    }

    // Only transmit facts common to every native action rooted at the same
    // physical source and action kind. No target, product or material is bound.
    private static Dictionary<(int Kind, int Source), (int Rule, float Cost, float Enhance, float Tier, float Left)>
        MainFacts(V9MatchWorld world)
    {
        var obs = world.CurrentObs;
        var result = new Dictionary<(int, int), (int, float, float, float, float)>();
        for (int i = 0; i < world.CurrentLegal.Count; i++)
        {
            var a = world.CurrentLegal[i];
            var key = ((int)a.Kind, a.Subject?.EntityId ?? -1);
            int off = i * V9ObservationEncoder.LegalDim;
            var v = (obs.ActionRules[i], obs.LegalFeats[off + 10], obs.LegalFeats[off + 11],
                obs.LegalFeats[off + 12], obs.LegalFeats[off + 13]);
            if (!result.TryGetValue(key, out var old)) result.Add(key, v);
            else result[key] = (old.Item1 == v.Item1 ? old.Item1 : -1,
                old.Item2 == v.Item2 ? old.Item2 : -1f, old.Item3 == v.Item3 ? old.Item3 : -1f,
                old.Item4 == v.Item4 ? old.Item4 : -1f, old.Item5 == v.Item5 ? old.Item5 : -2f);
        }
        return result;
    }

    private static readonly ConditionalWeakTable<V9RuleGraph, V11AstAnalyzer> AstCache = new();
    private static V11AstAnalyzer GetAst(V9MatchWorld world)
    {
        if (world?.Graph == null) return null;
        return AstCache.GetValue(world.Graph, static g => new V11AstAnalyzer(g));
    }

    private static readonly bool EnableAstOverflowOpts =
        string.Equals(Environment.GetEnvironmentVariable("RESHADOW_V10_AST_OVERFLOW_OPTS"), "1", StringComparison.Ordinal);

    private static V10ActionOption MainOption(PlayerAction a, V9EncodedObservation obs, int i,
        Dictionary<(int Kind, int Source), (int Rule, float Cost, float Enhance, float Tier, float Left)> facts,
        V9MatchWorld world = null)
    {
        var key = ((int)a.Kind, a.Subject?.EntityId ?? -1);
        var v = facts[key];
        int row = obs.SubjectIdx[i];
        float ovfNorm = 0f, burnNorm = 0f, wastedFlag = 0f;
        if (EnableAstOverflowOpts && world?.State != null && a.Kind == PlayerActionKind.PlayCard && a.Subject?.Def != null)
        {
            var ast = GetAst(world);
            if (ast != null)
            {
                var (ovf, burn, _) = ast.InspectAction(world.State, world.CurrentActor, a);
                ovfNorm = Math.Clamp(ovf / 5f, 0f, 1f);
                burnNorm = Math.Clamp(burn / 5f, 0f, 1f);
                var prof = ast.GetProfile(a.Subject.Def);
                if (ovf > 0 && ovf >= prof.PredictedBoardSlots && !prof.HasNonSummonUtility)
                    wastedFlag = 1f;
            }
        }
        return new(V10ActionStep.Main, key.Item2, key.Item1, EntityIndex: row, SourceRule: RowRule(obs, row),
            OperatorRule: v.Rule, Opt0: v.Cost, Opt1: v.Enhance, Opt2: v.Tier, Opt3: v.Left,
            Opt4: ovfNorm, Opt5: burnNorm, Opt6: wastedFlag);
    }
    private static int RowRule(V9EncodedObservation o, int row) =>
        (uint)row < (uint)o.EntityRules.Length ? o.EntityRules[row] : -1;

    private V10ActionOption BindLeaf(V10ActionOption option, int leaf)
    {
        if (leaf < 0 || _obs == null) return option with { NativeIndex = leaf };
        float opt11 = option.Opt11, opt12 = option.Opt12, opt13 = option.Opt13, opt14 = option.Opt14;
        if (_world != null && _world.CurrentPrompt == null && _world.CurrentLegal != null && (uint)leaf < (uint)_world.CurrentLegal.Count)
        {
            var act = _world.CurrentLegal[leaf];
            if (act.Kind == PlayerActionKind.Attack)
                (opt11, opt12, opt13, opt14) = ComputeAttackOutcome(_world.State, act.Subject, act.Target);
        }
        return option with
        {
            NativeIndex = leaf,
            SourceRule = RowRule(_obs, _obs.SubjectIdx[leaf]),
            TargetRule = option.Step is V10ActionStep.Target or V10ActionStep.Mulligan
                ? option.TargetRule : RowRule(_obs, _obs.TargetIdx[leaf]),
            ProductRule = _obs.ProductRules[leaf],
            OperatorRule = _obs.ActionRules[leaf],
            Opt11 = opt11,
            Opt12 = opt12,
            Opt13 = opt13,
            Opt14 = opt14,
        };
    }

        internal readonly struct EquivalenceKey : IEquatable<EquivalenceKey>
        {
            private readonly int _step, _actionKind, _modeId, _sourceRule, _targetRule, _productRule, _operatorRule;
            private readonly int _entityRule, _cardId, _heldTurns, _optHash, _featHash;
            private readonly string _attachedAndFused;

            public EquivalenceKey(V10ActionOption opt, int entityRule, int featHash, int cardId, int heldTurns, string attachedAndFused)
            {
                _step = (int)opt.Step;
                _actionKind = opt.ActionKind;
                _modeId = opt.ModeId;
                _sourceRule = opt.SourceRule;
                _targetRule = opt.TargetRule;
                _productRule = opt.ProductRule;
                _operatorRule = opt.OperatorRule;
                _entityRule = entityRule;
                _cardId = cardId;
                _heldTurns = heldTurns;
                _featHash = featHash;
                _attachedAndFused = attachedAndFused;

                var h = new HashCode();
                h.Add(_step); h.Add(_actionKind); h.Add(_modeId);
                h.Add(_sourceRule); h.Add(_targetRule); h.Add(_productRule); h.Add(_operatorRule);
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt0));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt1));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt2));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt3));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt4));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt5));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt6));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt7));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt8));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt9));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt10));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt11));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt12));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt13));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt14));
                h.Add(BitConverter.SingleToInt32Bits(opt.Opt15));
                h.Add(_entityRule); h.Add(_featHash); h.Add(_cardId); h.Add(_heldTurns);
                h.Add(_attachedAndFused);
                _optHash = h.ToHashCode();
            }

            public bool Equals(EquivalenceKey other) =>
                _optHash == other._optHash &&
                _step == other._step && _actionKind == other._actionKind && _modeId == other._modeId &&
                _sourceRule == other._sourceRule && _targetRule == other._targetRule &&
                _productRule == other._productRule && _operatorRule == other._operatorRule &&
                _entityRule == other._entityRule && _featHash == other._featHash &&
                _cardId == other._cardId && _heldTurns == other._heldTurns &&
                string.Equals(_attachedAndFused, other._attachedAndFused, StringComparison.Ordinal);

            public override bool Equals(object obj) => obj is EquivalenceKey other && Equals(other);
            public override int GetHashCode() => _optHash;
        }

        private EquivalenceKey VisibleEquivalenceKey(V10ActionOption opt)
        {
            int entityRule = -1;
            int featHash = 0;
            int cardId = -1;
            int heldTurns = int.MinValue;
            string attachedAndFused = null;

            int row = opt.EntityIndex;
            if (_obs != null && row >= 0 && row < _obs.EntityCount)
            {
                entityRule = _obs.EntityRules[row];
                int off = row * V9ObservationEncoder.EntityDim;
                float localRef = _obs.EntityFeats[off + 15];
                var fh = new HashCode();
                for (int f = 0; f < V9ObservationEncoder.EntityDim; f++)
                {
                    if (f == 15) continue;
                    fh.Add(BitConverter.SingleToInt32Bits(_obs.EntityFeats[off + f]));
                }
                featHash = fh.ToHashCode();

                List<string> attachedSigs = null;
                if (localRef > 0f)
                {
                    for (int ar = 0; ar < _obs.EntityCount; ar++)
                    {
                        if (ar == row) continue;
                        int aOff = ar * V9ObservationEncoder.EntityDim;
                        if (_obs.EntityFeats[aOff + 15] != localRef) continue;
                        if (_obs.EntityFeats[aOff + 115] <= 0.5f && _obs.EntityFeats[aOff + 116] <= 0.5f && _obs.EntityFeats[aOff + 117] <= 0.5f)
                            continue;
                        attachedSigs ??= new List<string>();
                        var ah = new HashCode();
                        ah.Add(_obs.EntityRules[ar]);
                        for (int f = 0; f < V9ObservationEncoder.EntityDim; f++)
                        {
                            if (f == 15) continue;
                            ah.Add(BitConverter.SingleToInt32Bits(_obs.EntityFeats[aOff + f]));
                        }
                        attachedSigs.Add($"{_obs.EntityRules[ar]}:{ah.ToHashCode()}");
                    }
                }
                string fkStr = null;
                if (_world?.State != null && opt.Value >= 0)
                {
                    RuntimeEntity live = FindVisibleEntity(_world.State, _world.CurrentActor, opt.Value);
                    if (live != null)
                    {
                        cardId = live.Def?.CardId ?? -1;
                        if (live.Zone == ZoneRef.Hand && live.PlayerId == _world.CurrentActor)
                            heldTurns = _world.State.PlayerTurnNumber(_world.CurrentActor) - live.EnteredTurn;
                        if (live.FusedKinds != null && live.FusedKinds.Count > 0)
                            fkStr = string.Join(",", live.FusedKinds.Order());
                    }
                }
                if (attachedSigs != null || fkStr != null)
                {
                    attachedSigs?.Sort(StringComparer.Ordinal);
                    attachedAndFused = $"{(attachedSigs != null ? string.Join(";", attachedSigs) : "")}|FK:{fkStr ?? ""}";
                }
            }
            else if (opt.Step != V10ActionStep.Mode && opt.Step != V10ActionStep.Stop)
            {
                cardId = opt.Value;
            }
            return new EquivalenceKey(opt, entityRule, featHash, cardId, heldTurns, attachedAndFused);
        }

    private static RuntimeEntity FindVisibleEntity(BattleState state, int actor, int entityId)
    {
        for (int p = 0; p < 2; p++)
        {
            var side = state.Players[p];
            if (side.Leader?.EntityId == entityId) return side.Leader;
            foreach (var e in side.Board) if (e.EntityId == entityId) return e;
            foreach (var e in side.CrestArea) if (e.EntityId == entityId) return e;
            foreach (var e in side.Hand) if (e.EntityId == entityId && (p == actor || e.IsRevealed)) return e;
            foreach (var e in side.ExArea) if (e.EntityId == entityId && (p == actor || e.IsRevealed)) return e;
            if (p == actor)
            {
                foreach (var e in side.Cemetery) if (e.EntityId == entityId) return e;
                foreach (var e in side.Banished) if (e.EntityId == entityId) return e;
            }
        }
        return null;
    }

    private void MergeSymmetricOptions(
        List<V10ActionOption> srcOpts,
        List<int[]> srcRows,
        List<Node> srcNext,
        List<V10ActionOption> dstOpts,
        List<int[]> dstRows,
        List<Node> dstNext)
    {
        var keyToDstIdx = new Dictionary<EquivalenceKey, int>(srcOpts.Count);
        for (int i = 0; i < srcOpts.Count; i++)
        {
            var opt = srcOpts[i];
            if (opt.Step == V10ActionStep.Stop)
            {
                dstOpts.Add(opt);
                dstRows.Add(srcRows[i]);
                dstNext?.Add(srcNext[i]);
                continue;
            }
            var key = VisibleEquivalenceKey(opt);
            if (keyToDstIdx.TryGetValue(key, out int existingIdx))
            {
                var prev = dstOpts[existingIdx];
                dstOpts[existingIdx] = prev with { Multiplicity = prev.Multiplicity + Math.Max(1, opt.Multiplicity) };
            }
            else
            {
                keyToDstIdx.Add(key, dstOpts.Count);
                dstOpts.Add(opt with { Multiplicity = Math.Max(1, opt.Multiplicity) });
                dstRows.Add(srcRows[i]);
                dstNext?.Add(srcNext[i]);
            }
        }
    }

    private void Refresh(bool mergeSymmetry = false)
    {
        var rawOpts = new List<V10ActionOption>();
        var rawNext = new List<Node>();
        var rawRows = new List<int[]>();
        foreach (var i in _node.Leaves)
        {
            var step = _node.Leaves.Count == 1 ? V10ActionStep.Stop : V10ActionStep.NativeAlternative;
            rawOpts.Add(BindLeaf(new(step, -1, -1), i));
            rawNext.Add(null);
            rawRows.Add(new[] { i });
        }
        foreach (var (key, child) in _node.Children)
        {
            var terminal = child.Children.Count == 0 && child.Leaves.Count == 1 ? child.Leaves[0] : -1;
            rawOpts.Add(BindLeaf(key, terminal));
            rawNext.Add(child);
            rawRows.Add(child.Descendants.ToArray());
        }
        if (rawOpts.Count == 0) throw new InvalidOperationException("V10 decision has no native action.");
        if (mergeSymmetry)
        {
            var options = new List<V10ActionOption>(rawOpts.Count);
            var next = new List<Node>(rawNext.Count);
            var rows = new List<int[]>(rawRows.Count);
            MergeSymmetricOptions(rawOpts, rawRows, rawNext, options, rows, next);
            _options = options.ToArray();
            _next = next.ToArray();
            _nativeRows = rows.ToArray();
        }
        else
        {
            _options = rawOpts.ToArray();
            _next = rawNext.ToArray();
            _nativeRows = rawRows.ToArray();
        }
    }

    // Row indices are internal scoring/routing metadata, never actor-wire features.
    public ReadOnlySpan<int> NativeIndicesAt(int slot)
    {
        if (_finished || (uint)slot >= (uint)_nativeRows.Length)
            throw new ArgumentOutOfRangeException(nameof(slot));
        return _nativeRows[slot];
    }

    public int PathToNative(int nativeIndex)
    {
        if (!_finished)
            for (int slot = 0; slot < _nativeRows.Length; slot++)
                if (Array.IndexOf(_nativeRows[slot], nativeIndex) >= 0) return slot;
        throw new ArgumentOutOfRangeException(nameof(nativeIndex), "Native row is not in the current prefix.");
    }

    // Only this pick can commit a leaf. Reaching a prefix never chooses among
    // multiple leaves; a shorter legal choice remains a distinct STOP action.
    private void AppendCancel()
    {
        if (!_allowCancel || _finished || _options.Any(o => o.Step == V10ActionStep.Cancel)) return;
        _options = _options.Append(new V10ActionOption(V10ActionStep.Cancel, -1, -1)).ToArray();
        _nativeRows = _nativeRows.Append(Array.Empty<int>()).ToArray();
    }

    public int? Pick(int slot)
    {
        if (!_finished && (uint)slot < (uint)_options.Length && _options[slot].Step == V10ActionStep.Cancel)
        {
            CommittedCancel = true;
            _finished = true;
            _options = Array.Empty<V10ActionOption>();
            return null;
        }
        int? result = PickCore(slot);
        AppendCancel();
        return result;
    }

    private int? PickCore(int slot)
    {
        if (_finished || (uint)slot >= (uint)_options.Length)
            throw new ArgumentOutOfRangeException(nameof(slot));
        var option = _options[slot];

        if (_incChoiceMode)
        {
            int CommitChoiceMenuIndex() =>
                _pickedChoiceIndices.Count == 0
                    ? (_incChoiceEmptyMenuIdx >= 0 ? _incChoiceEmptyMenuIdx : 0)
                    : _pickedChoiceIndices[0];

            if (option.Step == V10ActionStep.Stop)
            {
                CommittedChoice = _pickedChoiceIds.ToArray();
                _finished = true;
                _options = Array.Empty<V10ActionOption>();
                return CommitChoiceMenuIndex();
            }
            int candIdx = Array.IndexOf(_incChoiceIds, option.Value);
            if (candIdx < 0)
                throw new InvalidOperationException("Invalid incremental choice candidate.");
            _pickedChoiceIndices.Add(candIdx);
            _pickedChoiceIds.Add(option.Value);

            int remainingUnpicked = _incChoiceIds.Length - _pickedChoiceIndices.Count;
            bool isLast = _pickedChoiceIds.Count == _incChoiceMax || remainingUnpicked == 0;
            if (isLast)
            {
                CommittedChoice = _pickedChoiceIds.ToArray();
                _finished = true;
                _options = Array.Empty<V10ActionOption>();
                return CommitChoiceMenuIndex();
            }
            _prefix.Add(option with { IsChosen = true });
            RefreshIncrementalChoice();
            return null;
        }

        if (_activeFuse != null)
        {
            if (option.Step == V10ActionStep.Stop)
            {
                CommittedFuse = new PlayerAction
                {
                    Kind = PlayerActionKind.FuseCards,
                    Subject = _activeFuse.Host,
                    Materials = _pickedMats.ToArray(),
                };
                _finished = true;
                _options = Array.Empty<V10ActionOption>();
                return _activeFuse.NativeIndices[0];
            }
            int matIdx = Array.FindIndex(_activeFuse.Materials, m => m.EntityId == option.Value);
            if (matIdx < 0)
                throw new InvalidOperationException("Invalid incremental fuse material.");
            _pickedMatIndices.Add(matIdx);
            _pickedMats.Add(_activeFuse.Materials[matIdx]);

            bool hasContinuation = false;
            var probe = new List<RuntimeEntity>(_pickedMats.Count + 1);
            probe.AddRange(_pickedMats);
            for (int nextJ = 0; nextJ < _activeFuse.Materials.Length; nextJ++)
            {
                if (_pickedMatIndices.Contains(nextJ)) continue;
                probe.Add(_activeFuse.Materials[nextJ]);
                if (_world.Runner.Turns.CanFuseCards(_world.CurrentActor, _activeFuse.Host, probe, out _))
                {
                    hasContinuation = true;
                    probe.RemoveAt(probe.Count - 1);
                    break;
                }
                probe.RemoveAt(probe.Count - 1);
            }
            if (!hasContinuation)
            {
                CommittedFuse = new PlayerAction
                {
                    Kind = PlayerActionKind.FuseCards,
                    Subject = _activeFuse.Host,
                    Materials = _pickedMats.ToArray(),
                };
                _finished = true;
                _options = Array.Empty<V10ActionOption>();
                return _activeFuse.MaterialNativeIndices[matIdx];
            }
            _prefix.Add(option with { IsChosen = true });
            RefreshIncrementalFuse();
            return null;
        }

        if (_fuseGroups != null && _fuseGroups.TryGetValue(option, out var fuseGroup))
        {
            _activeFuse = fuseGroup;
            _prefix.Add(option with { IsChosen = true });
            RefreshIncrementalFuse();
            return null;
        }

        if (option.NativeIndex >= 0)
        {
            _finished = true;
            _options = Array.Empty<V10ActionOption>();
            return option.NativeIndex;
        }
        _node = _next[slot];
        _prefix.Add(option with { IsChosen = true });
        Refresh(_mergeSymmetry);
        return null;
    }

    /// <summary>
    /// Maps a teacher's native action (or choice ID list for incremental prompts) onto the exact
    /// current V10ActionAdapter option index (never selects Cancel). Returns -1 if unmappable.
    /// </summary>
    internal int FindOptionForTeacher(int nativeMainIdx, int[] targetChoiceIds, V9MatchWorld world)
    {
        if (_finished || _options.Length == 0) return -1;
        if (_options.Length == 1) return _options[0].Step == V10ActionStep.Cancel ? -1 : 0;

        if (_incChoiceMode)
        {
            targetChoiceIds ??= Array.Empty<int>();
            foreach (int wantId in targetChoiceIds)
            {
                if (_pickedChoiceIds.Contains(wantId)) continue;
                for (int i = 0; i < _options.Length; i++)
                {
                    var o = _options[i];
                    if (o.Step is V10ActionStep.Mulligan or V10ActionStep.Target or V10ActionStep.Mode && o.Value == wantId)
                        return i;
                }
            }
            for (int i = 0; i < _options.Length; i++)
                if (_options[i].Step == V10ActionStep.Stop) return i;
            for (int i = 0; i < _options.Length; i++)
                if (_options[i].Step != V10ActionStep.Cancel) return i;
            return -1;
        }

        if (_activeFuse != null)
        {
            var act = world.CurrentLegal != null && (uint)nativeMainIdx < (uint)world.CurrentLegal.Count
                ? world.CurrentLegal[nativeMainIdx] : null;
            var mats = act?.Materials;
            if (mats != null)
            {
                foreach (var m in mats)
                {
                    if (_pickedMats.Contains(m)) continue;
                    for (int i = 0; i < _options.Length; i++)
                        if (_options[i].Step == V10ActionStep.Material && _options[i].Value == m.EntityId)
                            return i;
                }
            }
            for (int i = 0; i < _options.Length; i++)
                if (_options[i].Step == V10ActionStep.Stop) return i;
            for (int i = 0; i < _options.Length; i++)
                if (_options[i].Step != V10ActionStep.Cancel) return i;
            return -1;
        }

        // Main decision or non-incremental prompt
        if (_fuseGroups != null && world.CurrentPrompt == null &&
            world.CurrentLegal != null && (uint)nativeMainIdx < (uint)world.CurrentLegal.Count &&
            world.CurrentLegal[nativeMainIdx].Kind == PlayerActionKind.FuseCards)
        {
            var host = world.CurrentLegal[nativeMainIdx].Subject;
            for (int i = 0; i < _options.Length; i++)
                if (_fuseGroups.TryGetValue(_options[i], out var grp) && ReferenceEquals(grp.Host, host))
                    return i;
        }

        for (int i = 0; i < _options.Length; i++)
            if (_options[i].NativeIndex == nativeMainIdx && _options[i].Step != V10ActionStep.Cancel)
                return i;

        for (int i = 0; i < _options.Length; i++)
        {
            if (_options[i].Step == V10ActionStep.Cancel) continue;
            var members = NativeIndicesAt(i);
            for (int k = 0; k < members.Length; k++)
                if (members[k] == nativeMainIdx) return i;
        }
        return -1;
    }
}
