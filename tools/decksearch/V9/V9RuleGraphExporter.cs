using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — Compiled Rule Expression Graph Exporter (Section 3.1 & 4.2)
//
// Exports EffectNode + NumExpr + BoolExpr + Read/Write/Consume edges into a
// compact, zero-CardId typed graph JSON consumable by Python RuleEncoder.
// Aligned strictly by RulesDigest between C# solver and Python network.
// ============================================================================

public sealed class V9RuleGraphIndex
{
    public string RulesDigest { get; init; } = "";
    public Dictionary<string, int> OperatorIdToRuleIdx { get; } = new(StringComparer.Ordinal);
    public Dictionary<int, int> CardIdToPlayRuleIdx { get; } = new();
    public Dictionary<int, int> CardIdToAltPlayRuleIdx { get; } = new();
    public Dictionary<(int OwnerCardId, CardKind Kind, int BaseCost), int> AltFormPlayRuleIdx { get; } = new();
    public Dictionary<int, int> CardIdToCrestRuleIdx { get; } = new();
    public Dictionary<int, int> CardIdToFaithRuleIdx { get; } = new();
    public Dictionary<int, int> CardIdToFuseRuleIdx { get; } = new();
    public Dictionary<int, int> CardIdToEngageRuleIdx { get; } = new();
    private readonly Dictionary<(TriggerSpec,IReadOnlyList<EffectNode>),int> _grantRules=new();
    private readonly Dictionary<CardDef,int> _alts=new(ReferenceEqualityComparer.Instance);
    private readonly Dictionary<CardDef,int> _altEngage=new(ReferenceEqualityComparer.Instance);
    internal void BindRuntime(V9RuleOperator op,int index)
    {
        if(op.GrantTemplate is { } template)
            _grantRules.TryAdd((template.Trigger,template.Body),index);
        if(op.AlternateTemplate is { } def)
            (op.ActionKind==PlayerActionKind.EngageAmulet ? _altEngage : _alts)[def]=index;
    }
    // NewGrantedInstance and CloneIsolatingMutableState retain the same AST objects.
    // Match the exact template, not the card name or just "last words".
    internal int GetGrantRule(AbilityDef a)=>a==null?-1:_grantRules.GetValueOrDefault((a.Trigger,a.Body),-1);
    internal int Alternate(CardDef face)=>face==null?-1:_alts.GetValueOrDefault(face,-1);
    internal int Engage(CardDef face,AbilityDef grant=null)
    {
        if(grant!=null) return GetGrantRule(grant);
        if(face==null) return -1;
        return _alts.ContainsKey(face)?_altEngage.GetValueOrDefault(face,-1):GetEngageRule(face.CardId);
    }
    public int RuleCount { get; init; }

    public int GetPlayRule(int cardId) => CardIdToPlayRuleIdx.TryGetValue(cardId, out int idx) ? idx : -1;
    public int GetAltPlayRule(int ownerCardId, CardKind kind, int baseCost, int altCardId = -1)
    {
        if (AltFormPlayRuleIdx.TryGetValue((ownerCardId, kind, baseCost), out int byTuple)) return byTuple;
        if (altCardId > 0 && altCardId != ownerCardId && CardIdToAltPlayRuleIdx.TryGetValue(altCardId, out int idx)) return idx;
        return -1; // a missing/ambiguous alternate must never masquerade as the base play
    }
    public int GetCrestRule(int cardId, int artCardId = -1)
    {
        if (cardId > 0 && CardIdToCrestRuleIdx.TryGetValue(cardId, out int idx)) return idx;
        if (artCardId > 0 && CardIdToCrestRuleIdx.TryGetValue(artCardId, out int aidx)) return aidx;
        return -1;
    }
    public int GetFaithRule(int cardId, int artCardId = -1)
    {
        if (cardId > 0 && CardIdToFaithRuleIdx.TryGetValue(cardId, out int idx)) return idx;
        if (artCardId > 0 && CardIdToFaithRuleIdx.TryGetValue(artCardId, out int aidx)) return aidx;
        return -1;
    }
    public int GetFuseRule(int cardId) => CardIdToFuseRuleIdx.TryGetValue(cardId, out int idx) ? idx : -1;
    public int GetEngageRule(int cardId) => CardIdToEngageRuleIdx.TryGetValue(cardId, out int idx) ? idx : -1;
    public int GetOperatorRule(string opId) => OperatorIdToRuleIdx.TryGetValue(opId ?? "", out int idx) ? idx : -1;
}

public static class V9RuleGraphExporter
{
    public const int RuleNodeDim = 32;
    public const int RuleEdgeDim = 12;

    // Node kind one-hot [0..9]
    private const int NkOperator = 0;
    private const int NkAbility = 1;
    private const int NkEffectDamage = 2;
    private const int NkEffectHealOrStat = 3;
    private const int NkEffectCostOrCounter = 4;
    private const int NkEffectSpawnOrTransform = 5;
    private const int NkEffectMoveOrDeck = 6;
    private const int NkEffectControlOrChoice = 7;
    private const int NkNumExpr = 8;
    private const int NkStateVar = 9;

    // Edge kind one-hot [0..7]
    private const int EkOpToAbility = 0;
    private const int EkAbilityToEffect = 1;
    private const int EkEffectSequence = 2;
    private const int EkEffectToExpr = 3;
    private const int EkExprArg = 4;
    private const int EkReadVar = 5;
    private const int EkWriteVar = 6;
    private const int EkConsumeVar = 7;

    public static V9RuleGraphIndex BuildIndexAndExportJson(V9RuleGraph graph, string outputJsonPath)
    {
        ArgumentNullException.ThrowIfNull(graph);
        var (index, payload) = BuildGraphPayload(graph);
        if (!string.IsNullOrWhiteSpace(outputJsonPath))
        {
            string dir = Path.GetDirectoryName(Path.GetFullPath(outputJsonPath));
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            File.WriteAllText(outputJsonPath, JsonSerializer.Serialize(payload));
        }
        return index;
    }

    public static V9RuleGraphIndex BuildIndexOnly(V9RuleGraph graph)
    {
        var (index, _) = BuildGraphPayload(graph);
        return index;
    }

    private static (V9RuleGraphIndex Index, Dictionary<string, object> Payload) BuildGraphPayload(V9RuleGraph graph)
    {
        var nodes = new List<float[]>();
        var edgeSrc = new List<int>();
        var edgeDst = new List<int>();
        var edgeFeats = new List<float[]>();
        var ruleToNode = new List<int>();
        var varNodeCache = new Dictionary<string, int>(StringComparer.Ordinal);
        var deferredTargetCardLinks = new List<(int EffectNodeId, int OwnerOpNodeId, int TargetCardId)>();
        int currentOwnerOpNodeId = -1;

        int AddNode(float[] feat)
        {
            int id = nodes.Count;
            nodes.Add(feat);
            return id;
        }

        void AddEdge(int src, int dst, int kind, int argOrder = 0, bool isWrite = false, bool isRead = false, bool isConsume = false)
        {
            if (src < 0 || dst < 0 || src >= nodes.Count || dst >= nodes.Count) return;
            var ef = new float[RuleEdgeDim];
            if (kind is >= 0 and < 8) ef[kind] = 1f;
            ef[8] = Math.Clamp(argOrder / 8f, 0f, 2f);
            ef[9] = isWrite ? 1f : 0f;
            ef[10] = isRead ? 1f : 0f;
            ef[11] = isConsume ? 1f : 0f;
            edgeSrc.Add(src);
            edgeDst.Add(dst);
            edgeFeats.Add(ef);
        }

        int GetOrCreateVarNode(V9StateVar v)
        {
            string key = V9RuleGraph.VarLookupKey(v);
            if (varNodeCache.TryGetValue(key, out int existing)) return existing;
            var f = new float[RuleNodeDim];
            f[NkStateVar] = 1f;
            // Scope one-hot [12..16]
            int scopeIdx = v.Scope switch
            {
                ZoneScope.Self => 0,
                ZoneScope.Opponent => 1,
                _ => 2,
            };
            f[12 + scopeIdx] = 1f;
            f[15] = v.IsEntityScoped ? 1f : 0f;
            // Reset boundary one-hot [17..20]
            int rbIdx = Math.Clamp((int)v.ResetBoundary, 0, 3);
            f[17 + rbIdx] = 1f;
            // Semantic domain hash buckets (deterministic, card-agnostic)
            f[10] = DomainToScalar(v.Domain);
            f[11] = VarKeyToScalar(v.Key);
            int id = AddNode(f);
            varNodeCache[key] = id;
            return id;
        }

        int EncodeNumExpr(NumExpr expr, int depth = 0)
        {
            if (expr == null || depth > 7) return -1;
            var f = new float[RuleNodeDim];
            f[NkNumExpr] = 1f;
            f[10] = ((int)expr.Op) / 16f;
            f[11] = Math.Clamp(expr.Value / 10f, -2f, 2f);
            f[27] = ((int)expr.Arith) / 6f;
            f[28] = ((int)expr.Stat) / 12f;
            f[29] = expr.Op == NumOp.Counter ? VarKeyToScalar(expr.Counter.Name ?? "") : 0f;
            f[21] = expr.Op is NumOp.RandomRange or NumOp.SplitOf ? 1f : 0f;
            f[24] = expr.TakeMax ? 1f : 0f;
            f[25] = expr.RollId != 0 ? Math.Clamp(Math.Abs(expr.RollId % 16) / 16f, 0.05f, 1f) : 0f;
            f[26] = expr.Cond != null ? 1f : 0f;
            int id = AddNode(f);

            if (expr.Args != null)
            {
                int limit = Math.Min(expr.Args.Count, 6);
                for (int i = 0; i < limit; i++)
                {
                    int child = EncodeNumExpr(expr.Args[i], depth + 1);
                    if (child >= 0) AddEdge(child, id, EkExprArg, argOrder: i, isRead: true);
                }
            }
            if (expr.Then != null)
            {
                int t = EncodeNumExpr(expr.Then, depth + 1);
                if (t >= 0) AddEdge(t, id, EkExprArg, argOrder: 1, isRead: true);
            }
            if (expr.Else != null)
            {
                int e = EncodeNumExpr(expr.Else, depth + 1);
                if (e >= 0) AddEdge(e, id, EkExprArg, argOrder: 2, isRead: true);
            }
            return id;
        }

        int EncodeEffectNode(EffectNode node, int depth = 0)
        {
            if (node == null || depth > 6) return -1;
            var f = new float[RuleNodeDim];
            int nk = node switch
            {
                DealDamageNode => NkEffectDamage,
                RestoreLifeNode or AdjustLifeNode or ModifyStatsNode or ResetAttackNode or EvolveNode => NkEffectHealOrStat,
                ModifyCostNode or ModifyCounterNode or ModifyKeywordNode or DamageModifierNode => NkEffectCostOrCounter,
                SpawnCardNode or TransformNode or MergeBoardNode or DuplicateHandAdditionsNode => NkEffectSpawnOrTransform,
                MoveZoneNode or ReplaceDeckNode or RevealCardNode or MarkVictoryCardNode or WinMatchNode or GrantExtraTurnNode => NkEffectMoveOrDeck,
                _ => NkEffectControlOrChoice,
            };
            f[nk] = 1f;
            f[10] = EffectKindCode(node) / 36f;
            f[22] = node is SelectTargetNode { Target.Mode: SelectMode.Choose } or BranchModeNode { Kind: ModeDispatchKind.Choose } or BurialRiteNode ? 1f : 0f;
            f[21] = node is ReplaceDeckNode or SelectTargetNode { Target.Mode: SelectMode.Random } or BranchModeNode { Kind: ModeDispatchKind.Random or ModeDispatchKind.RandomUnused } ? 1f : 0f;
            f[23] = node is WinMatchNode or MarkVictoryCardNode or DealDamageNode ? 1f : 0f;
            f[30] = node.If != null ? 1f : 0f;
            int id = AddNode(f);

            // Attach child NumExpr, AST op parameters, target-card links, and nested body edges
            // Also mirror constant scalar value directly onto f[11] so even shallow hops see immediate magnitude!
            switch (node)
            {
                case DealDamageNode d:
                    if (d.Amount != null && d.Amount.Op == NumOp.Const) f[11] = Math.Clamp(d.Amount.Value / 10f, -2f, 2f);
                    ConnectExpr(EncodeNumExpr(d.Amount, depth + 1), id, 0);
                    break;
                case RestoreLifeNode r:
                    if (r.Amount != null && r.Amount.Op == NumOp.Const) f[11] = Math.Clamp(r.Amount.Value / 10f, -2f, 2f);
                    ConnectExpr(EncodeNumExpr(r.Amount, depth + 1), id, 0);
                    break;
                case AdjustLifeNode al:
                    if (al.Value != null && al.Value.Op == NumOp.Const) f[11] = Math.Clamp(al.Value.Value / 10f, -2f, 2f);
                    ConnectExpr(EncodeNumExpr(al.Value, depth + 1), id, 0);
                    break;
                case ModifyStatsNode ms:
                    if (ms.Attack != null && ms.Attack.Op == NumOp.Const) f[11] = Math.Clamp(ms.Attack.Value / 10f, -2f, 2f);
                    if (ms.Life != null && ms.Life.Op == NumOp.Const) f[26] = Math.Clamp(ms.Life.Value / 10f, -2f, 2f);
                    ConnectExpr(EncodeNumExpr(ms.Attack, depth + 1), id, 0);
                    ConnectExpr(EncodeNumExpr(ms.Life, depth + 1), id, 1);
                    break;
                case ModifyCostNode mc:
                    if (mc.Value != null && mc.Value.Op == NumOp.Const) f[11] = Math.Clamp(mc.Value.Value / 10f, -2f, 2f);
                    ConnectExpr(EncodeNumExpr(mc.Value, depth + 1), id, 0);
                    f[27] = ((int)mc.Op) / 4f;
                    f[28] = ((int)mc.Duration) / 4f;
                    break;
                case ModifyCounterNode mct:
                    if (mct.Delta != null && mct.Delta.Op == NumOp.Const) f[11] = Math.Clamp(mct.Delta.Value / 10f, -2f, 2f);
                    ConnectExpr(EncodeNumExpr(mct.Delta, depth + 1), id, 0);
                    f[27] = ((int)mct.Op) / 4f;
                    f[28] = VarKeyToScalar(mct.Counter.Name ?? "");
                    break;
                case ModifyKeywordNode mk:
                    f[27] = mk.Op == KeywordOp.Grant ? 1f : (mk.Op == KeywordOp.Remove ? -1f : -0.5f);
                    f[28] = KeywordToScalar(mk.Keyword.Name ?? "");
                    break;
                case SpawnCardNode sp:
                    ConnectExpr(EncodeNumExpr(sp.Count, depth + 1), id, 0);
                    f[27] = sp.SourceKind == CardSourceKind.CopyOfTarget ? 1f : 0f;
                    f[28] = sp.IsExactCopy ? 1f : 0f;
                    if (sp.CardId > 0) deferredTargetCardLinks.Add((id, currentOwnerOpNodeId, sp.CardId));
                    break;
                case TransformNode tr:
                    f[27] = 1f;
                    if (tr.IntoCardId > 0) deferredTargetCardLinks.Add((id, currentOwnerOpNodeId, tr.IntoCardId));
                    break;
                case MergeBoardNode mb:
                    f[27] = 1f;
                    if (mb.ResultCardId > 0) deferredTargetCardLinks.Add((id, currentOwnerOpNodeId, mb.ResultCardId));
                    break;
                case MoveZoneNode mv:
                    ConnectExpr(EncodeNumExpr(mv.Target?.Count, depth + 1), id, 0);
                    f[27] = mv.IsDestroy ? 1f : 0f;
                    f[28] = mv.ToZone == ZoneRef.Hand ? 1f : 0f;
                    f[29] = mv.ToZone == ZoneRef.Deck ? 1f : 0f;
                    break;
                case BranchModeNode bm:
                    f[27] = ((int)bm.Kind) / 4f;
                    f[28] = Math.Clamp((bm.Options?.Count ?? 0) / 4f, 0f, 2f);
                    if (bm.Options != null)
                    {
                        for (int oi = 0; oi < Math.Min(bm.Options.Count, 4); oi++)
                        {
                            int prev = id;
                            foreach (var sub in (bm.Options[oi] ?? Array.Empty<EffectNode>()).Take(4))
                            {
                                int sid = EncodeEffectNode(sub, depth + 1);
                                if (sid >= 0)
                                {
                                    AddEdge(sid, id, EkAbilityToEffect, argOrder: oi);
                                    if (prev != id) AddEdge(prev, sid, EkEffectSequence, argOrder: oi);
                                    prev = sid;
                                }
                            }
                        }
                    }
                    break;
                case ConditionalNode cn:
                {
                    int prev = id;
                    foreach (var sub in (cn.Then ?? Array.Empty<EffectNode>()).Take(6))
                    {
                        int sid = EncodeEffectNode(sub, depth + 1);
                        if (sid >= 0)
                        {
                            AddEdge(sid, id, EkAbilityToEffect, argOrder: 0);
                            if (prev != id) AddEdge(prev, sid, EkEffectSequence, argOrder: 0);
                            prev = sid;
                        }
                    }
                    prev = id;
                    foreach (var sub in (cn.Else ?? Array.Empty<EffectNode>()).Take(6))
                    {
                        int sid = EncodeEffectNode(sub, depth + 1);
                        if (sid >= 0)
                        {
                            AddEdge(sid, id, EkAbilityToEffect, argOrder: 1);
                            if (prev != id) AddEdge(prev, sid, EkEffectSequence, argOrder: 1);
                            prev = sid;
                        }
                    }
                    break;
                }
                case LoopNode lp:
                {
                    ConnectExpr(EncodeNumExpr(lp.Count, depth + 1), id, 0);
                    int prev = id;
                    foreach (var sub in (lp.Body ?? Array.Empty<EffectNode>()).Take(6))
                    {
                        int sid = EncodeEffectNode(sub, depth + 1);
                        if (sid >= 0)
                        {
                            AddEdge(sid, id, EkAbilityToEffect, argOrder: 0);
                            if (prev != id) AddEdge(prev, sid, EkEffectSequence, argOrder: 0);
                            prev = sid;
                        }
                    }
                    break;
                }
            }
            return id;

            void ConnectExpr(int exprId, int effId, int order)
            {
                if (exprId >= 0) AddEdge(exprId, effId, EkEffectToExpr, argOrder: order, isRead: true);
            }
        }

        // Canonical operator order (independent of CardId numeric values!)
        var orderedOps = graph.Operators
            .OrderBy(o => o.IsCoreEngineRule ? 0 : 1)
            .ThenBy(o => o.CanonicalAstSignature, StringComparer.Ordinal)
            .ThenBy(o => o.ActionKind)
            .ThenBy(o => o.IsAlternateForm ? 1 : 0)
            .ToList();

        var index = new V9RuleGraphIndex
        {
            RulesDigest = graph.RulesDigest,
            RuleCount = orderedOps.Count,
        };

        for (int rIdx = 0; rIdx < orderedOps.Count; rIdx++)
        {
            var op = orderedOps[rIdx];
            var f = new float[RuleNodeDim];
            f[NkOperator] = 1f;
            f[10] = op.GrantTemplate!=null ? -2f : op.CardKind is CardKind.Crest or CardKind.Faith ? -1f : ((int)op.ActionKind) / 8f;
            f[11] = ((int)op.CardKind) / 4f;
            f[21] = (op.Uncertainty.IsHiddenDraw || op.Uncertainty.IsDeckReplaceShuffle || op.Uncertainty.IsRandomTarget) ? 1f : 0f;
            f[22] = op.Uncertainty.RequiresChoice ? 1f : 0f;
            f[23] = op.TerminalModes.Count > 0 ? 1f : 0f;
            f[24] = Math.Clamp(op.BaseCost / 10f, 0f, 2f);
            f[25] = Math.Clamp(op.BaseAttack / 10f, 0f, 2f);
            f[26] = Math.Clamp(op.BaseLife / 10f, 0f, 2f);
            f[27] = op.HasFuse ? 1f : 0f;
            f[28] = op.EnhanceTiers.Count > 0 ? 1f : 0f;
            f[29] = op.InnateKeywords.Any(k => k.Equals("storm", StringComparison.OrdinalIgnoreCase)) ? 1f : 0f;
            f[30] = op.InnateKeywords.Any(k => k.Equals("ward", StringComparison.OrdinalIgnoreCase)) ? 1f : 0f;
            f[31] = op.InnateKeywords.Any(k => k.Equals("rush", StringComparison.OrdinalIgnoreCase)) ? 1f : 0f;

            int opNodeId = AddNode(f);
            currentOwnerOpNodeId = opNodeId;
            int subtreeStart = nodes.Count;
            var directAbilityNodes = new HashSet<int>();
            ruleToNode.Add(opNodeId);
            index.OperatorIdToRuleIdx[op.OperatorId] = rIdx;
            index.BindRuntime(op,rIdx);

            if (!op.IsCoreEngineRule && op.CardId > 0)
            {
                if (op.CardKind == CardKind.Crest)
                {
                    index.CardIdToCrestRuleIdx.TryAdd(op.CardId, rIdx);
                    if (graph.CompiledCards.TryGetValue(op.CardId, out var ownerDef) && ownerDef.CrestDef?.CardId > 0)
                        index.CardIdToCrestRuleIdx.TryAdd(ownerDef.CrestDef.CardId, rIdx);
                }
                else if (op.CardKind == CardKind.Faith)
                {
                    index.CardIdToFaithRuleIdx.TryAdd(op.CardId, rIdx);
                    if (graph.CompiledCards.TryGetValue(op.CardId, out var ownerDef) && ownerDef.FaithDef?.CardId > 0)
                        index.CardIdToFaithRuleIdx.TryAdd(ownerDef.FaithDef.CardId, rIdx);
                }
                else if (op.ActionKind == PlayerActionKind.PlayCard && !op.IsAlternateForm && !index.CardIdToPlayRuleIdx.ContainsKey(op.CardId))
                    index.CardIdToPlayRuleIdx[op.CardId] = rIdx;
                else if (op.ActionKind == PlayerActionKind.PlayCard && op.IsAlternateForm)
                {
                    var key = (op.CardId, op.CardKind, op.BaseCost);
                    if (!index.AltFormPlayRuleIdx.TryAdd(key, rIdx))
                        index.AltFormPlayRuleIdx[key] = -1;
                    if (op.PlayVariantCardId > 0 && !index.CardIdToAltPlayRuleIdx.TryAdd(op.PlayVariantCardId, rIdx))
                        index.CardIdToAltPlayRuleIdx[op.PlayVariantCardId] = -1;
                }
                else if (op.ActionKind == PlayerActionKind.FuseCards && !index.CardIdToFuseRuleIdx.ContainsKey(op.CardId))
                    index.CardIdToFuseRuleIdx[op.CardId] = rIdx;
                else if (op.ActionKind == PlayerActionKind.EngageAmulet && !op.IsAlternateForm && !index.CardIdToEngageRuleIdx.ContainsKey(op.CardId))
                    index.CardIdToEngageRuleIdx[op.CardId] = rIdx;
            }

            // Attach expanded abilities & atomic effect nodes (flow: expr -> effect -> ability -> operator)
            int abIdx = 0;
            foreach (var ab in (op.ExpandedAbilities ?? Array.Empty<AbilityDef>()).Take(8))
            {
                if (ab == null) continue;
                var af = new float[RuleNodeDim];
                af[NkAbility] = 1f;
                af[10] = ab.Trigger != null ? ((int)ab.Trigger.Event) / 24f : 0f;
                af[11] = ab.Trigger != null ? ((int)ab.Trigger.ActiveZone) / 6f : 0f;
                af[27] = ab.Trigger?.IsFanfare == true ? 1f : 0f;
                af[28] = ab.Trigger?.ManualEvolveOnly == true ? 1f : 0f;
                af[29] = Math.Clamp((ab.Trigger?.MaxTriggersPerTurn ?? 0) / 3f, 0f, 2f);
                int abNodeId = AddNode(af);
                directAbilityNodes.Add(abNodeId);
                AddEdge(abNodeId, opNodeId, EkOpToAbility, argOrder: abIdx++);

                int prevEff = abNodeId;
                int eIdx = 0;
                foreach (var en in (ab.Body ?? Array.Empty<EffectNode>()).Take(12))
                {
                    int enId = EncodeEffectNode(en, 0);
                    if (enId >= 0)
                    {
                        AddEdge(enId, abNodeId, EkAbilityToEffect, argOrder: eIdx);
                        if (prevEff != abNodeId) AddEdge(prevEff, enId, EkEffectSequence, argOrder: eIdx);
                        prevEff = enId;
                        eIdx++;
                    }
                }
            }

            // Virtual-root subtree readout: connect every deeper AST descendant in this operator's subtree
            // directly to opNodeId (tagged via EkOpToAbility + isRead=true) so arbitrarily deep nested
            // effects, conditions, loops, and NumExprs are always readable by opNodeId without hop truncation.
            int subtreeEnd = nodes.Count;
            for (int nid = subtreeStart; nid < subtreeEnd; nid++)
            {
                if (!directAbilityNodes.Contains(nid))
                    AddEdge(nid, opNodeId, EkOpToAbility, argOrder: 7, isRead: true);
            }
            currentOwnerOpNodeId = -1;

            // Attach Read/Write/Consume edges to shared StateVar nodes (include readback into opNodeId!)
            foreach (var dep in (op.Edges ?? Array.Empty<V9DependencyEdge>()).Take(32))
            {
                int vNode = GetOrCreateVarNode(dep.Variable);
                if (dep.Kind == V9DependencyEdgeKind.Read)
                {
                    AddEdge(vNode, opNodeId, EkReadVar, isRead: true);
                }
                else if (dep.Kind == V9DependencyEdgeKind.Write)
                {
                    AddEdge(opNodeId, vNode, EkWriteVar, isWrite: true);
                    AddEdge(vNode, opNodeId, EkWriteVar, argOrder: 1, isWrite: true);
                }
                else if (dep.Kind == V9DependencyEdgeKind.Consume)
                {
                    AddEdge(opNodeId, vNode, EkConsumeVar, isConsume: true);
                    AddEdge(vNode, opNodeId, EkConsumeVar, argOrder: 1, isConsume: true);
                }
            }
        }

        // Second pass: link SpawnCardNode / TransformNode / MergeBoardNode to target card's Play operator node
        // (both to the spawning EffectNode and via direct virtual readout to the owning Operator node)
        foreach (var (effNodeId, ownerOpNodeId, targetCardId) in deferredTargetCardLinks)
        {
            int targetRuleIdx = index.GetPlayRule(targetCardId);
            if (targetRuleIdx >= 0 && targetRuleIdx < ruleToNode.Count)
            {
                int targetOpNode = ruleToNode[targetRuleIdx];
                AddEdge(targetOpNode, effNodeId, EkEffectToExpr, argOrder: 3, isRead: true);
                if (ownerOpNodeId >= 0 && ownerOpNodeId != targetOpNode)
                    AddEdge(targetOpNode, ownerOpNodeId, EkEffectToExpr, argOrder: 4, isRead: true);
            }
        }

        // Zero-CardId payload: omit raw OperatorId strings from exported JSON (kept only in C# V9RuleGraphIndex)
        var payload = new Dictionary<string, object>
        {
            ["rules_digest"] = graph.RulesDigest,
            ["node_features"] = nodes,
            ["edge_index"] = new[] { edgeSrc, edgeDst },
            ["edge_features"] = edgeFeats,
            ["rule_to_node"] = ruleToNode,
        };
        return (index, payload);
    }

    private static float DomainToScalar(string domain) => (domain ?? "") switch
    {
        "counter" => 0.08f,
        "leader" => 0.16f,
        "zone" => 0.24f,
        "entity" => 0.32f,
        "cost" => 0.40f,
        "keyword" => 0.48f,
        "deck" => 0.56f,
        "terminal" or "win" => 0.64f,
        "turn" => 0.72f,
        "guard" => 0.80f,
        "quota" => 0.86f,
        "flag" => 0.92f,
        "stat" => 0.96f,
        _ => 1.0f,
    };

    private static float VarKeyToScalar(string key) => (key ?? "") switch
    {
        "pp" => 0.04f,
        "max_pp" => 0.08f,
        "combo" => 0.12f,
        "rally" => 0.16f,
        "shadow" => 0.20f,
        "ep" => 0.24f,
        "sep" => 0.28f,
        "spellboost" => 0.32f,
        "fuse_count" => 0.36f,
        "fuse_cost" => 0.40f,
        "fuse_kinds" => 0.44f,
        "countdown" => 0.48f,
        "earth_sigil" or "earth_rite" => 0.52f,
        "life" => 0.56f,
        "hand" => 0.60f,
        "board" or "board_follower" => 0.64f,
        "board_ready_follower" => 0.68f,
        "ward_blocker" => 0.72f,
        "deck" or "deck_count" => 0.76f,
        "replaced_deck" => 0.80f,
        "victory_card" => 0.84f,
        "win_match" => 0.88f,
        "extra_turn" => 0.92f,
        "extra_pp" => 0.96f,
        _ => 0.50f,
    };

    private static float KeywordToScalar(string kw) => (kw ?? "").ToLowerInvariant() switch
    {
        "storm" => 0.10f,
        "rush" => 0.20f,
        "ward" => 0.30f,
        "bane" => 0.40f,
        "drain" => 0.50f,
        "ambush" => 0.60f,
        "intimidate" => 0.70f,
        "aura" => 0.80f,
        "barrier" => 0.90f,
        _ => 0.05f,
    };

    private static int EffectKindCode(EffectNode n) => n switch
    {
        SelectTargetNode => 1,
        DealDamageNode => 2,
        RestoreLifeNode => 3,
        AdjustLifeNode => 4,
        ResetAttackNode => 5,
        ModifyStatsNode => 6,
        ModifyCostNode => 7,
        ModifyKeywordNode => 8,
        GrantAbilityNode => 9,
        GrantCounterAbilityNode => 10,
        SpawnCardNode => 11,
        MoveZoneNode => 12,
        TransformNode => 13,
        MergeBoardNode => 14,
        BurialRiteNode => 15,
        MountPilotNode => 16,
        ChangeAffiliationNode => 17,
        CopyTriggeredAbilitiesNode => 18,
        DuplicateHandAdditionsNode => 19,
        MarkVictoryCardNode => 20,
        GrantExtraTurnNode => 21,
        WinMatchNode => 22,
        LoseThisAbilityNode => 23,
        EvolveNode => 24,
        ModifyCounterNode => 25,
        InvokeAbilityNode => 26,
        ConditionalNode => 27,
        LoopNode => 28,
        BranchModeNode => 29,
        DamageModifierNode => 30,
        RevealCardNode => 31,
        ReplaceDeckNode => 32,
        MacroNode => 33,
        _ => 0,
    };
}
