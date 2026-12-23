using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

/// <summary>
/// Card-agnostic AST symbolic teacher combining:
///   1) V9BackwardSolver (exact same-turn verified lethal with maxTurnSpan=0, evo, ward, extraPP, fuse, replace)
///   2) Multi-strike + Evolve/Super-Evolve + Board EngageReturn + ExtraPP + Ward-clear combo lethal planner/executor
///   3) Guarded 0-cost generator unlock + Bounce-farm loop (bounce Makes>0 card on board to farm extra 0-costs!)
///   4) Smart scarce-resource shield (never nuked by fullHand/crisis unless card actually defends/heals)
///      + AST-aware tactical scorer (prioritizes recurring draw amulets, draw, board clear, heal, Rush trades for self-discount)
///      or BootstrapBeamTeacher on filtered safe actions.
/// Zero card_id or card-name hardcoding; strictly public/actor-observable state.
/// </summary>
internal sealed class V10SymbolicTeacher
{
    internal sealed class AstKnowledge
    {
        internal readonly V9RuleGraph Graph;
        internal readonly V9AxisCatalog Catalog;
        internal readonly HashSet<int> SelfDiscountCards = new();
        internal readonly HashSet<int> FollowerDamageOnPlay = new();
        internal readonly HashSet<int> RemovalOnPlay = new();
        internal readonly HashSet<int> HardWardClearOnPlay = new();
        internal readonly HashSet<int> DrawCards = new();
        internal readonly HashSet<int> RecurringDrawAmulets = new();
        internal readonly HashSet<int> HealCards = new();
        internal readonly HashSet<int> CheapTokenGenerators = new();
        internal readonly HashSet<int> WardCards = new();
        internal readonly HashSet<int> EngageBuffAmulets = new();
        internal readonly Dictionary<int, int> SuperEvoPpRecovery = new();
        internal readonly Dictionary<int, int> EvoPpRecovery = new();
        internal readonly Dictionary<int, int> OnPlayPpRecovery = new();
        internal readonly Dictionary<int, int> BoardSummonValue = new();
        internal readonly Dictionary<int, int> EvolveEffectValue = new();
        internal readonly Dictionary<int, int> SuperEvolveEffectValue = new();
        internal readonly HashSet<int> SpellboostPayoffs = new();
        internal readonly HashSet<int> SpellboostProducers = new();
        internal readonly HashSet<int> CrestOnPlayCards = new();

        public AstKnowledge(V9RuleGraph graph, V9AxisCatalog catalog)
        {
            Graph = graph;
            Catalog = catalog;
            foreach (var (cid, def) in graph.CompiledCards)
            {
                if (def == null) continue;
                if (def.InnateKeywords?.Any(k => k.Name.Equals("ward", StringComparison.OrdinalIgnoreCase)) == true)
                    WardCards.Add(cid);
                if (def.Abilities == null) continue;

                bool hasAnyDraw = false;
                bool hasRecurringDraw = false;
                if (def.Kind == CardKind.Spell) SpellboostProducers.Add(cid);
                int boardSummonVal = 0;
                int evoVal = 0;
                int sevoVal = 0;
                foreach (var ab in def.Abilities)
                {
                    if (ab?.Body == null) continue;
                    var ev = ab.Trigger?.Event;
                    if (ev == CoreEvent.OnSpellboost) SpellboostPayoffs.Add(cid);
                    bool isOnPlay = ev == CoreEvent.OnPlay;
                    bool isOnEvo = ev == CoreEvent.OnEvolve;
                    bool isOnSevo = ev == CoreEvent.OnSuperEvolve;
                    var oppBoardSlots = new HashSet<string>(StringComparer.Ordinal);
                    foreach (var node in WalkEffects(ab.Body))
                    {
                        if (node is ModifyCostNode mc && IsSelfCostReduction(mc))
                            SelfDiscountCards.Add(cid);

                        if (node is MacroNode mac && mac.Macro.Name != null &&
                            mac.Macro.Name.IndexOf("spellboost", StringComparison.OrdinalIgnoreCase) >= 0)
                        {
                            SpellboostProducers.Add(cid);
                            if (isOnEvo) evoVal += 35;
                            if (isOnSevo) sevoVal += 40;
                        }

                        if (node is SpawnCardNode spc && spc.IsCrest)
                        {
                            if (isOnPlay) CrestOnPlayCards.Add(cid);
                            else if (isOnEvo) evoVal += 95;
                            else if (isOnSevo) sevoVal += 105;
                        }

                        if (node is SpawnCardNode spb && !spb.IsCrest && spb.ToOwner == ZoneScope.Self && spb.ToZone == ZoneRef.Board)
                        {
                            int cnt = spb.Count is { Op: NumOp.Const, Value: > 0 } cv ? Math.Min(4, cv.Value) : 1;
                            int unitVal = 6;
                            if (spb.CardId > 0 && graph.CompiledCards.TryGetValue(spb.CardId, out var tok))
                            {
                                unitVal = Math.Max(2, tok.BaseAttack + tok.BaseLife);
                                if (tok.InnateKeywords != null)
                                {
                                    foreach (var kw in tok.InnateKeywords)
                                    {
                                        string kn = kw.Name ?? "";
                                        if (kn.Equals("ward", StringComparison.OrdinalIgnoreCase)) unitVal += 5;
                                        else if (kn.Equals("rush", StringComparison.OrdinalIgnoreCase) || kn.Equals("storm", StringComparison.OrdinalIgnoreCase)) unitVal += 4;
                                        else if (kn.Equals("drain", StringComparison.OrdinalIgnoreCase) || kn.Equals("bane", StringComparison.OrdinalIgnoreCase)) unitVal += 3;
                                    }
                                }
                            }
                            int totalVal = unitVal * cnt;
                            if (isOnPlay) boardSummonVal += totalVal;
                            else if (isOnEvo) evoVal += Math.Min(90, totalVal * 4);
                            else if (isOnSevo) sevoVal += Math.Min(110, totalVal * 4);
                        }

                        if ((isOnEvo || isOnSevo) && node is SelectTargetNode estn && !string.IsNullOrEmpty(estn.OutSlot) &&
                            estn.Target?.Owner == ZoneScope.Opponent && estn.Target.Zone == ZoneRef.Board)
                            oppBoardSlots.Add(estn.OutSlot);

                        if ((isOnEvo || isOnSevo) &&
                            ((node is DealDamageNode edd && edd.Target != null &&
                              ((edd.Target.Owner == ZoneScope.Opponent && edd.Target.Zone == ZoneRef.Board) ||
                               (edd.Target.SourceKind == TargetSourceKind.Slot && oppBoardSlots.Contains(edd.Target.Slot ?? "")))) ||
                             (node is MoveZoneNode erm && erm.ToZone is ZoneRef.Cemetery or ZoneRef.Banished && erm.Target != null &&
                              ((erm.Target.Owner == ZoneScope.Opponent && erm.Target.Zone == ZoneRef.Board) ||
                               (erm.Target.SourceKind == TargetSourceKind.Slot && oppBoardSlots.Contains(erm.Target.Slot ?? ""))))))
                        {
                            if (isOnEvo) evoVal += 70;
                            if (isOnSevo) sevoVal += 85;
                        }

                        if ((isOnEvo || isOnSevo) && node is RestoreLifeNode)
                        {
                            if (isOnEvo) evoVal += 30;
                            if (isOnSevo) sevoVal += 35;
                        }

                        if ((isOnEvo || isOnSevo) && node is MoveZoneNode emz && emz.ToZone == ZoneRef.Hand &&
                            emz.Target != null && emz.Target.Owner == ZoneScope.Self && emz.Target.Zone == ZoneRef.Deck)
                        {
                            if (isOnEvo) evoVal += 45;
                            if (isOnSevo) sevoVal += 50;
                        }

                        if (node is ModifyCounterNode mcn && mcn.Op == CounterOp.Add &&
                            string.Equals(mcn.Counter.Name, "pp", StringComparison.OrdinalIgnoreCase) &&
                            mcn.Delta is { Op: NumOp.Const, Value: > 0 } ppDelta)
                        {
                            if (ev == CoreEvent.OnSuperEvolve)
                                SuperEvoPpRecovery[cid] = Math.Max(SuperEvoPpRecovery.GetValueOrDefault(cid), ppDelta.Value);
                            else if (ev == CoreEvent.OnEvolve)
                                EvoPpRecovery[cid] = Math.Max(EvoPpRecovery.GetValueOrDefault(cid), ppDelta.Value);
                            else if (ev == CoreEvent.OnPlay)
                                OnPlayPpRecovery[cid] = Math.Max(OnPlayPpRecovery.GetValueOrDefault(cid), ppDelta.Value);
                        }

                        if (node is MoveZoneNode mz && mz.ToZone == ZoneRef.Hand &&
                            mz.Target != null && mz.Target.Owner == ZoneScope.Self && mz.Target.Zone == ZoneRef.Deck)
                        {
                            hasAnyDraw = true;
                            if (def.Kind == CardKind.Amulet && ev != CoreEvent.OnPlay)
                                hasRecurringDraw = true;
                        }

                        if (node is RestoreLifeNode rl && (rl.Target == null || rl.Target.Owner == ZoneScope.Self && (rl.Target.Zone == ZoneRef.Leader || rl.Target.IncludeLeader)))
                            HealCards.Add(cid);

                        if (isOnPlay && node is SpawnCardNode sp && sp.ToOwner == ZoneScope.Self && sp.ToZone == ZoneRef.Hand &&
                            sp.CardId > 0 && graph.CompiledCards.TryGetValue(sp.CardId, out var spawned) && spawned.BaseCost <= 1)
                            CheapTokenGenerators.Add(cid);

                        if (isOnPlay && node is SelectTargetNode stn && !string.IsNullOrEmpty(stn.OutSlot) &&
                            stn.Target?.Owner == ZoneScope.Opponent && stn.Target.Zone == ZoneRef.Board)
                            oppBoardSlots.Add(stn.OutSlot);

                        if (isOnPlay && node is DealDamageNode dd && dd.Target != null &&
                            ((dd.Target.Owner == ZoneScope.Opponent && dd.Target.Zone == ZoneRef.Board) ||
                             (dd.Target.SourceKind == TargetSourceKind.Slot && oppBoardSlots.Contains(dd.Target.Slot ?? ""))))
                        {
                            FollowerDamageOnPlay.Add(cid);
                            RemovalOnPlay.Add(cid);
                        }

                        if (isOnPlay && node is MoveZoneNode rm && rm.ToZone is ZoneRef.Cemetery or ZoneRef.Banished && rm.Target != null &&
                            ((rm.Target.Owner == ZoneScope.Opponent && rm.Target.Zone == ZoneRef.Board) ||
                             (rm.Target.SourceKind == TargetSourceKind.Slot && oppBoardSlots.Contains(rm.Target.Slot ?? ""))))
                        {
                            RemovalOnPlay.Add(cid);
                            HardWardClearOnPlay.Add(cid);
                        }

                        if (isOnPlay && node is TransformNode tn && tn.Target != null &&
                            ((tn.Target.Owner == ZoneScope.Opponent && tn.Target.Zone == ZoneRef.Board) ||
                             (tn.Target.SourceKind == TargetSourceKind.Slot && oppBoardSlots.Contains(tn.Target.Slot ?? ""))))
                        {
                            RemovalOnPlay.Add(cid);
                            HardWardClearOnPlay.Add(cid);
                        }

                        if (ev == CoreEvent.OnEngage && def.Kind == CardKind.Amulet &&
                            node is ModifyStatsNode ems && ems.Op == StatModOp.Add &&
                            ems.Attack is { Op: NumOp.Const, Value: > 0 })
                            EngageBuffAmulets.Add(cid);

                        if (isOnPlay && node is ModifyStatsNode ms && ms.Op == StatModOp.Set && ms.Target != null &&
                            ((ms.Target.Owner == ZoneScope.Opponent && ms.Target.Zone == ZoneRef.Board) ||
                             (ms.Target.SourceKind == TargetSourceKind.Slot && oppBoardSlots.Contains(ms.Target.Slot ?? ""))))
                        {
                            RemovalOnPlay.Add(cid);
                            HardWardClearOnPlay.Add(cid);
                        }
                    }
                }
                if (hasAnyDraw) DrawCards.Add(cid);
                if (hasRecurringDraw) RecurringDrawAmulets.Add(cid);
                if (boardSummonVal > 0) BoardSummonValue[cid] = boardSummonVal;
                if (evoVal > 0) EvolveEffectValue[cid] = evoVal;
                if (sevoVal > 0) SuperEvolveEffectValue[cid] = sevoVal;
            }
            // Also include rule-graph draw edges & TurnEnd/TurnStart amulets (e.g. Staff of Sacred Tree!)
            foreach (var (cid, ops) in graph.OperatorsByCardId)
            {
                bool hasDrawEdge = ops.Any(o => o.Edges.Any(e => e.FieldPath == "self.draw" && e.Kind == V9DependencyEdgeKind.Write));
                if (hasDrawEdge) DrawCards.Add(cid);
                if (graph.CompiledCards.TryGetValue(cid, out var d) && d.Kind == CardKind.Amulet)
                {
                    bool hasTurnEndTrigger = d.Abilities?.Any(a => a?.Trigger?.Event is CoreEvent.TurnEnd or CoreEvent.TurnStart) == true;
                    if (hasDrawEdge || (hasTurnEndTrigger && (DrawCards.Contains(cid) || catalog.Scale.EngageReturns.Contains(cid))))
                        RecurringDrawAmulets.Add(cid);
                }
            }
        }

        private static bool IsSelfCostReduction(ModifyCostNode mc)
        {
            if (mc.Target != null && mc.Target.SourceKind == TargetSourceKind.Slot && mc.Target.Slot != TargetSpec.SlotSelf)
                return false;
            return mc.Op switch
            {
                CostModOp.Add => mc.Value is { Op: NumOp.Const, Value: < 0 },
                CostModOp.Set => mc.Value is { Op: NumOp.Const, Value: <= 1 },
                CostModOp.Halve => true,
                _ => false,
            };
        }

        private static IEnumerable<EffectNode> WalkEffects(IReadOnlyList<EffectNode> body)
        {
            if (body == null) yield break;
            foreach (var n in body)
            {
                if (n == null) continue;
                yield return n;
                IEnumerable<EffectNode> children = n switch
                {
                    ConditionalNode c => (c.Then ?? (IEnumerable<EffectNode>)Array.Empty<EffectNode>())
                        .Concat(c.Else ?? (IEnumerable<EffectNode>)Array.Empty<EffectNode>()),
                    LoopNode l => l.Body ?? (IEnumerable<EffectNode>)Array.Empty<EffectNode>(),
                    BranchModeNode b => b.Options?.SelectMany(o => o) ?? Array.Empty<EffectNode>(),
                    _ => Array.Empty<EffectNode>()
                };
                foreach (var sub in WalkEffects(children.ToArray()))
                    yield return sub;
            }
        }
    }

    private readonly AstKnowledge _kb;
    private readonly int _seat;
    private readonly V9Guide _proofGuide; // maxTurnSpan=0 so proofOnly ACTUALLY runs V9BackwardSolver!
    private readonly V9RouteProgram _nonComboRoute; // Handles Forge (Fuse/Copy) & Refresh (Spellboost/Replace) for all other decks!
    private readonly V9Assembly _assembly;
    private readonly BootstrapBeamTeacher _beam;
    private readonly int _seed;

    private int _lethalCommitTurn = -1;
    private int _committedPpRecoverCid = 0;
    private int _setupBurstTurn = -1;
    private int _setupBurstStrikesDone = 0;
    private int _queuedTargetId = -1;
    private int _queuedTargetTurn = -1;
    private int _stepCounter;

    internal int ProofHits { get; private set; }
    public bool IsLethalCommitted(int turn) => _lethalCommitTurn == turn;
    internal int LethalCommitHits { get; private set; }
    internal int SetupBurstHits { get; private set; }
    internal int UnlockHits { get; private set; }
    internal int FarmBounceHits { get; private set; }
    internal int ShieldHits { get; private set; }

    public V10SymbolicTeacher(
        AstKnowledge kb,
        int seat,
        int seed,
        BootstrapBeamTeacher beam = null,
        int solverBudget = 420)
    {
        _kb = kb;
        _seat = seat;
        _seed = seed;
        _beam = beam;
        _proofGuide = new V9Guide(kb.Graph, seat, seed + 17, solverBudget: solverBudget, maxTurnSpan: 0);
        _nonComboRoute = new V9RouteProgram(kb.Catalog, retain: true, all: true);
        _assembly = new V9Assembly(kb.Catalog, arm: 9);
    }

    private V9Debt.Atlas Scale => _kb.Catalog.Scale;
    private bool IsComboStriker(RuntimeEntity e) =>
        e?.Def != null && Scale.Faces.TryGetValue(e.Def.CardId, out var f) && f.Strike >= 0;
    private bool IsBounceCard(RuntimeEntity e) =>
        e?.Def != null && Scale.Faces.TryGetValue(e.Def.CardId, out var f) && f.Recycle;
    private bool IsZeroMaker(RuntimeEntity e, out int needAt)
    {
        needAt = 0;
        if (e?.Def == null || !Scale.Faces.TryGetValue(e.Def.CardId, out var f) || f.Makes <= 0) return false;
        needAt = f.At;
        return true;
    }
    private bool IsSelfDiscount(RuntimeEntity e) =>
        e?.Def != null && _kb.SelfDiscountCards.Contains(e.Def.CardId);

    private bool HasLiveComboAxis(V9MatchWorld world)
    {
        var me = world.State.Players[_seat];
        if (me.Hand.Any(IsComboStriker) || me.Board.Any(IsComboStriker)) return true;
        foreach (var entry in world.OwnVisibleLedger())
            if (entry.Known && entry.Remaining > 0 && Scale.Faces.TryGetValue(entry.Card, out var f) && f.Strike >= 0)
                return true;
        return false;
    }

    /// <summary>
    /// Pure-AST distinction between a true PP-recovery OTK combo deck (has a SuperEvo PP-recovery bounce
    /// like Carbuncle in deck/hand/board) vs a tempo-finisher deck that runs combo strikers without PP-recovery loops.
    /// </summary>
    private bool IsPureOtkComboDeck(V9MatchWorld world)
    {
        if (!HasLiveComboAxis(world)) return false;
        var me = world.State.Players[_seat];
        bool IsPpBounce(int cid) => _kb.SuperEvoPpRecovery.ContainsKey(cid) &&
            Scale.Faces.TryGetValue(cid, out var f) && f.Recycle;
        if (me.Hand.Any(h => h.Def != null && IsPpBounce(h.Def.CardId)) ||
            me.Board.Any(b => b.Def != null && IsPpBounce(b.Def.CardId)))
            return true;
        foreach (var entry in world.OwnVisibleLedger())
            if (entry.Known && entry.Remaining > 0 && IsPpBounce(entry.Card))
                return true;
        return false;
    }

    internal int EstimateTurnPotential(V9MatchWorld world)
    {
        var p = ComputeBestComboPlan(world, allowExtraPp: true, out int openFace);
        return p.TotalDamage + p.EvoDamageBonus + openFace;
    }


    /// <summary>
    /// Strict deterministic same-turn lethal check ONLY (zero non-lethal overrides, zero deck peeking).
    /// Returns native action index >= 0 ONLY when an exact lethal line is active; otherwise -1.
    /// </summary>
    public int TryExactLethalOnly(V9MatchWorld world, out string tag)
    {
        tag = "";
        if (world.Stopped || world.CurrentActor != _seat || world.CurrentIsMulligan) return -1;
        var st = world.State;
        int turn = st.PlayerTurnNumber(_seat);

        if (world.CurrentPrompt != null)
        {
            int pProof = _proofGuide.SuggestAction(world, -1, proofOnly: true);
            if (pProof >= 0 && pProof < world.ActionCount)
            {
                tag = "proof-choice";
                return pProof;
            }
            if (_queuedTargetId >= 0 && _queuedTargetTurn == turn && world.CurrentPrompt.Kind == ChoiceKind.SelectTarget)
            {
                int targetId = _queuedTargetId;
                _queuedTargetId = -1;
                int idx = V9MatchWorld.FindChoice(world.CurrentPromptMenu, new[] { targetId });
                if (idx >= 0)
                {
                    tag = "queued-rebind";
                    return idx;
                }
            }
            // If we committed a combo lethal this turn and hit an auxiliary prompt, let teacher prompt picker finish it cleanly
            if (_lethalCommitTurn == turn)
            {
                return ChoosePendingChoice(world, turn, out tag);
            }
            return -1;
        }

        var legal = world.CurrentLegal;
        if (legal == null || legal.Count <= 1 || world.Runner.ActivePlayer != _seat) return -1;

        // 1. Exact V9BackwardSolver same-turn verified lethal (all 14 decks, zero card IDs)
        if (turn >= 4)
        {
            int proof = _proofGuide.SuggestAction(world, -1, proofOnly: true);
            if (proof >= 0 && proof < legal.Count)
            {
                ProofHits++;
                tag = "proof";
                return proof;
            }
        }

        // 2. Immediate lethal face attacks already on board
        var foe = st.Players[1 - _seat];
        bool hasWard = foe.Board.Any(e => st.HasEffectiveKeyword(e, st.Schema.Keyword("ward")));
        if (!hasWard && !st.HasEffectiveKeyword(foe.Leader, st.Schema.Keyword("immune_damage")))
        {
            var faceAttacks = Enumerable.Range(0, legal.Count)
                .Where(i => legal[i].Kind == PlayerActionKind.Attack &&
                            (legal[i].Target == null || legal[i].Target.Zone == ZoneRef.Leader))
                .ToList();
            if (faceAttacks.Count > 0)
            {
                int sumFace = faceAttacks.GroupBy(i => legal[i].Subject).Sum(g => Math.Max(0, g.Key?.Attack ?? 0));
                if (sumFace >= foe.Leader.Life)
                {
                    tag = "board-lethal";
                    return faceAttacks.OrderByDescending(i => legal[i].Subject?.Attack ?? 0).First();
                }
            }
        }

        // 3. Pure-AST combo lethal (skip when RESHADOW_V10_LETHAL_PROOF_ONLY=1)
        if (!string.Equals(Environment.GetEnvironmentVariable("RESHADOW_V10_LETHAL_PROOF_ONLY"), "1", StringComparison.Ordinal)
            && HasLiveComboAxis(world))
        {
            int lethalAct = TryComboLethalStep(world, turn, out string lethalTag);
            if (lethalAct >= 0)
            {
                LethalCommitHits++;
                tag = lethalTag;
                return lethalAct;
            }
        }
        return -1;
    }

    public int ChooseAction(V9MatchWorld world, out string tag)
    {
        _stepCounter++;
        tag = "base";
        var st = world.State;
        int turn = world.CurrentIsMulligan ? 0 : st.PlayerTurnNumber(_seat);

        if (world.CurrentIsMulligan)
            return ChooseMulligan(world, out tag);

        if (world.CurrentPrompt != null)
            return ChoosePendingChoice(world, turn, out tag);

        var legal = world.CurrentLegal;
        if (legal == null || legal.Count <= 1) return 0;

        // 1. Exact V9BackwardSolver same-turn verified lethal (works for ALL 14 decks!)
        if (turn >= 4 && world.Runner.ActivePlayer == _seat)
        {
            int proof = _proofGuide.SuggestAction(world, -1, proofOnly: true);
            if (proof >= 0 && proof < legal.Count)
            {
                ProofHits++;
                tag = "proof";
                _beam?.ClearPlannedChoices();
                return proof;
            }
        }

        // 2. Immediate lethal face attacks already on board
        var foe = st.Players[1 - _seat];
        bool hasWard = foe.Board.Any(e => st.HasEffectiveKeyword(e, st.Schema.Keyword("ward")));
        if (!hasWard && !st.HasEffectiveKeyword(foe.Leader, st.Schema.Keyword("immune_damage")))
        {
            var faceAttacks = Enumerable.Range(0, legal.Count)
                .Where(i => legal[i].Kind == PlayerActionKind.Attack &&
                            (legal[i].Target == null || legal[i].Target.Zone == ZoneRef.Leader))
                .ToList();
            if (faceAttacks.Count > 0)
            {
                int sumFace = faceAttacks.GroupBy(i => legal[i].Subject).Sum(g => Math.Max(0, g.Key?.Attack ?? 0));
                if (sumFace >= foe.Leader.Life)
                {
                    tag = "board-lethal";
                    return faceAttacks.OrderByDescending(i => legal[i].Subject?.Attack ?? 0).First();
                }
            }
        }

        bool comboAxis = HasLiveComboAxis(world);
        if (comboAxis && world.Runner.ActivePlayer == _seat)
        {
            // 3. Multi-strike + Evolve/Super-Evolve + Board EngageReturn + ExtraPP + Ward-clear lethal engine
            int lethalAct = TryComboLethalStep(world, turn, out string lethalTag);
            if (lethalAct >= 0)
            {
                LethalCommitHits++;
                tag = lethalTag;
                _beam?.ClearPlannedChoices();
                return lethalAct;
            }

            // 3b. Two-Turn Setup Burst: when we hold spare strikers/bounces on T7+ and opponent has no Ward,
            //     chunk opponent for 9-15 dmg AND bounce striker safely back to hand (or keep spare striker)
            //     so opponent is forced into lethal range next turn instead of sitting at 20 HP until T14!
            int setupAct = TryTwoTurnSetupStep(world, turn, out string setupTag);
            if (setupAct >= 0)
            {
                SetupBurstHits++;
                tag = setupTag;
                _beam?.ClearPlannedChoices();
                return setupAct;
            }

            // 4. Guarded 0-cost generator unlock (e.g. combo>=3 -> spawn 0-cost without spending scarce pieces)
            int unlockAct = TryUnlockZeroMaker(world, out string unlockTag);
            if (unlockAct >= 0)
            {
                UnlockHits++;
                tag = unlockTag;
                _beam?.ClearPlannedChoices();
                return unlockAct;
            }

            // 5. Bounce-farm loop: bounce an already-on-board Makes>0 amulet (e.g. Carbuncle/Cairn) using
            //    board EngageReturn (Staff) or spare hand bounce to farm a 2nd/3rd 0-cost spell!
            int farmAct = TryBounceFarmZeroMaker(world, turn, out string farmTag);
            if (farmAct >= 0)
            {
                FarmBounceHits++;
                tag = farmTag;
                _beam?.ClearPlannedChoices();
                return farmAct;
            }

            // 6. Scarce-resource shield over strong tactical base (Beam or AST-aware scorer)
            int shieldedAct = ChooseWithScarceShield(world, out string shieldTag);
            if (shieldedAct >= 0)
            {
                tag = shieldTag;
                return shieldedAct;
            }
        }
        else if (world.Runner.ActivePlayer == _seat)
        {
            // Non-combo decks (Forge/Fuse/Copy, Spellboost/Replace/Refresh, Ramp, Midrange, Control, Aggro):
            // Base AST tactical scorer + V9RouteProgram (Forge & Refresh) + V9Assembly!
            int basePick = PickBase(world, legal, comboAxis: false);
            int rp = _nonComboRoute.Suggest(world, basePick, -1);
            if (rp >= 0 && rp < legal.Count && (rp != basePick || _nonComboRoute.Justified != null))
            {
                tag = "route:" + (_nonComboRoute.Justified ?? "plan");
                _beam?.ClearPlannedChoices();
                return rp;
            }
            int asm = _assembly.Suggest(world, basePick, out string asmWhy);
            if (asm >= 0 && asm < legal.Count && asm != basePick)
            {
                tag = "asm:" + (asmWhy ?? "fuse");
                _beam?.ClearPlannedChoices();
                return asm;
            }
            return basePick;
        }

        return PickBase(world, legal, comboAxis);
    }

    private int ChooseMulligan(V9MatchWorld world, out string tag)
    {
        var st = world.State;
        var hand = st.Players[_seat].Hand;
        var menu = world.CurrentPromptMenu.Choices;
        if (HasLiveComboAxis(world) && IsPureOtkComboDeck(world))
        {
            var keepIds = new HashSet<int>();
            var keptCids = new HashSet<int>();
            // Priority 1: early 1-cost curve / token generators / cheap removal (prevents getting run over T1-T3 by aggro/midrange!)
            int earlyKept = 0;
            foreach (var h in hand.OrderBy(x => x.Cost))
            {
                if (h.Def == null || earlyKept >= 2 || keptCids.Contains(h.Def.CardId)) continue;
                if (h.Cost <= 1 && !IsComboStriker(h) && !IsBounceCard(h))
                { keepIds.Add(h.EntityId); keptCids.Add(h.Def.CardId); earlyKept++; }
            }
            // Priority 2: 1 recurring draw amulet (e.g. Staff of Sacred Tree)
            foreach (var h in hand.OrderBy(x => x.Cost))
            {
                if (h.Def == null || keepIds.Contains(h.EntityId) || keptCids.Contains(h.Def.CardId)) continue;
                if (_kb.RecurringDrawAmulets.Contains(h.Def.CardId) || Scale.EngageReturns.Contains(h.Def.CardId))
                { keepIds.Add(h.EntityId); keptCids.Add(h.Def.CardId); break; }
            }
            // Priority 3: 1 zero-maker (Makes>0, cost<=2) OR 1 self-discount card (only keep both if we already have an early 1-drop!)
            if (keepIds.Count < 3)
            {
                foreach (var h in hand.OrderBy(x => x.Cost))
                {
                    if (h.Def == null || keepIds.Contains(h.EntityId) || keptCids.Contains(h.Def.CardId)) continue;
                    if (IsZeroMaker(h, out _) && h.Cost <= 2)
                    { keepIds.Add(h.EntityId); keptCids.Add(h.Def.CardId); break; }
                }
            }
            if (keepIds.Count < 3 && (earlyKept >= 1 || keepIds.Count < 2))
            {
                var disc = hand.FirstOrDefault(h => h.Def != null && IsSelfDiscount(h) && !keepIds.Contains(h.EntityId) && !keptCids.Contains(h.Def.CardId));
                if (disc != null) { keepIds.Add(disc.EntityId); keptCids.Add(disc.Def.CardId); }
            }
            // Priority 4: 2-cost non-bounce early body / removal if we still have < 2 early plays
            if (earlyKept == 0 && keepIds.Count < 3)
            {
                foreach (var h in hand.OrderBy(x => x.Cost))
                {
                    if (h.Def == null || keepIds.Contains(h.EntityId) || keptCids.Contains(h.Def.CardId)) continue;
                    if (h.Cost <= 2 && !IsComboStriker(h) && !IsBounceCard(h))
                    { keepIds.Add(h.EntityId); keptCids.Add(h.Def.CardId); break; }
                }
            }
            int bestIdx = Enumerable.Range(0, menu.Count)
                .OrderBy(i => hand.Count(h => menu[i].Contains(h.EntityId) == keepIds.Contains(h.EntityId)))
                .First();
            tag = "ast-mulligan";
            return bestIdx;
        }
        // Pure-AST Spellboost/Refresh Mulligan (e.g. Spellboost Rune):
        // Keep 1-2 cheap draw/removal spells (cost<=3), 1 midgame board-swing follower (cost<=5 with BoardSummon or OnEvolve, e.g. Anne&Grea!),
        // and at most 1 Spellboost payoff so it starts charging from Turn 1; toss expensive non-payoff bricks!
        bool hasSpellboostAxis = world.OwnVisibleLedger().Any(x => x.Known && x.Remaining > 0 && _kb.SpellboostPayoffs.Contains(x.Card)) ||
                                 hand.Any(h => h.Def != null && _kb.SpellboostPayoffs.Contains(h.Def.CardId));
        if (hasSpellboostAxis)
        {
            var keepIds = new HashSet<int>();
            var keptCids = new HashSet<int>();
            int cheapKept = 0;
            // Priority 1: up to 2 cheap early spells/draw/removal (cost <= 3, not pure high-cost payoff)
            foreach (var h in hand.OrderBy(x => x.Cost))
            {
                if (h.Def == null || cheapKept >= 2) continue;
                int cid = h.Def.CardId;
                if (h.Cost <= 3 && (_kb.DrawCards.Contains(cid) || _kb.RemovalOnPlay.Contains(cid) || _kb.SpellboostProducers.Contains(cid) || h.Cost <= 2))
                {
                    keepIds.Add(h.EntityId);
                    keptCids.Add(cid);
                    cheapKept++;
                }
            }
            // Priority 2: 1 midgame board-swing follower (cost <= 5 with strong BoardSummonValue or EvolveEffectValue!)
            var swing = hand.FirstOrDefault(h => h.Def != null && !keepIds.Contains(h.EntityId) && h.Cost <= 5 &&
                (_kb.BoardSummonValue.GetValueOrDefault(h.Def.CardId) >= 8 || _kb.EvolveEffectValue.GetValueOrDefault(h.Def.CardId) >= 40));
            if (swing != null)
            {
                keepIds.Add(swing.EntityId);
                keptCids.Add(swing.Def.CardId);
            }
            // Priority 3: at most 1 Spellboost payoff (e.g. cost >= 7) to start discounting from Turn 1
            if (keepIds.Count < 3)
            {
                var payoff = hand.Where(h => h.Def != null && !keepIds.Contains(h.EntityId) && _kb.SpellboostPayoffs.Contains(h.Def.CardId) && h.Cost >= 5)
                    .OrderBy(h => _kb.Catalog.Refresh.Contains(h.Def.CardId) ? 0 : 1)
                    .ThenBy(h => h.Cost)
                    .FirstOrDefault();
                if (payoff != null)
                    keepIds.Add(payoff.EntityId);
            }
            int bestIdx = Enumerable.Range(0, menu.Count)
                .OrderBy(i => hand.Count(h => menu[i].Contains(h.EntityId) == keepIds.Contains(h.EntityId)))
                .First();
            tag = "ast-sb-mulligan";
            return bestIdx;
        }
        tag = "base-mull";
        if (_beam != null)
        {
            var toss = _beam.Mulligan(st, _seat);
            int idx = V9MatchWorld.FindChoice(world.CurrentPromptMenu, toss);
            if (idx >= 0) return idx;
        }
        return V9Guide.SelectPublicPendingChoiceIndex(world.CurrentPrompt, world.CurrentPromptMenu, st, _seat, world.Runner);
    }

    private int ChoosePendingChoice(V9MatchWorld world, int turn, out string tag)
    {
        return ChoosePendingChoiceCore(world, world.CurrentPromptMenu, turn, out tag);
    }

    internal int ChoosePendingChoiceWithMenu(V9MatchWorld world, V8.V8PromptMenu menu, int turn)
    {
        return ChoosePendingChoiceCore(world, menu, turn, out _);
    }

    private int ChoosePendingChoiceCore(V9MatchWorld world, V8.V8PromptMenu menu, int turn, out string tag)
    {
        var prompt = world.CurrentPrompt;
        // 1. Bound proof choice from V9BackwardSolver
        int proof = _proofGuide.SuggestAction(world, -1, proofOnly: true);
        if (proof >= 0 && proof < world.ActionCount)
        {
            tag = "proof-choice";
            return proof;
        }
        // 2. Queued target (bounce striker in lethal, or bounce zero-maker in farm)
        if (_queuedTargetId >= 0 && _queuedTargetTurn == turn && prompt.Kind == ChoiceKind.SelectTarget)
        {
            int targetId = _queuedTargetId;
            _queuedTargetId = -1;
            int idx = V9MatchWorld.FindChoice(menu, new[] { targetId });
            if (idx >= 0)
            {
                tag = "queued-rebind";
                return idx;
            }
        }
        _queuedTargetId = -1;

        // 2b. Non-combo Forge/Copy prompt target rebinding from V9RouteProgram
        int routePrompt = _nonComboRoute.Suggest(world, -1, -1);
        if (routePrompt >= 0 && routePrompt < world.ActionCount)
        {
            tag = "route-choice";
            return routePrompt;
        }

        // 3. Smart target selection for SelectTarget:
        //    - If selecting own board target (e.g. bounce): prefer Makes>0 amulet or wounded high-value OnPlay follower (never bounce a Ward/big attacker unless needed)
        //    - If selecting enemy board target (e.g. damage/removal): prefer enemy Ward or highest-attack killable threat!
        if (prompt.Kind == ChoiceKind.SelectTarget && menu.Choices.Count > 1)
        {
            var st = world.State;
            var me = st.Players[_seat];
            var foe = st.Players[1 - _seat];
            var wardKw = st.Schema.Keyword("ward");
            int bestChoice = -1;
            int bestScore = int.MinValue;
            for (int i = 0; i < menu.Choices.Count; i++)
            {
                var ids = menu.Choices[i];
                if (ids.Length == 0) continue;
                int sc = 0;
                foreach (int eid in ids)
                {
                    var foeEnt = foe.Board.FirstOrDefault(x => x.EntityId == eid);
                    if (foeEnt != null)
                    {
                        sc += (st.HasEffectiveKeyword(foeEnt, wardKw) ? 120 : 0) + foeEnt.Attack * 12 + foeEnt.Life * 3;
                        continue;
                    }
                    var ownEnt = me.Board.FirstOrDefault(x => x.EntityId == eid);
                    if (ownEnt != null)
                    {
                        // Bouncing own entity: NEVER bounce an expensive SelfDiscount card (resets cost back to 8!)
                        // and NEVER bounce a RecurringDrawAmulet (e.g. Staff of Sacred Tree has no OnPlay effect!)
                        if (IsSelfDiscount(ownEnt) && (ownEnt.Def?.BaseCost ?? 0) >= 5) sc -= 500;
                        else if (ownEnt.Def != null && _kb.RecurringDrawAmulets.Contains(ownEnt.Def.CardId)) sc -= 400;
                        else if (IsComboStriker(ownEnt) && ownEnt.AttacksThisTurn > 0) sc += 250;
                        else if (IsZeroMaker(ownEnt, out _)) sc += 200;
                        else if (ownEnt.Def != null && _kb.DrawCards.Contains(ownEnt.Def.CardId)) sc += 80;
                        else if (ownEnt.Def != null && _kb.CheapTokenGenerators.Contains(ownEnt.Def.CardId)) sc += 60;
                        else sc += Math.Max(0, 30 - ownEnt.Attack * 5);
                    }
                }
                if (sc > bestScore) { bestScore = sc; bestChoice = i; }
            }
            if (bestChoice >= 0 && _beam == null)
            {
                tag = "ast-target";
                return bestChoice;
            }
        }

        tag = "base-choice";
        if (_beam != null)
        {
            var ans = _beam.AnswerPendingChoice(world.Runner, prompt);
            int idx = V9MatchWorld.FindChoice(menu, ans);
            if (idx >= 0) return idx;
        }
        return V9Guide.SelectPublicPendingChoiceIndex(prompt, menu, world.State, _seat, world.Runner);
    }

    private sealed record ComboPlan(
        int TotalDamage,
        int UsedPp,
        bool NeedsExtraPp,
        int FirstHandPos,
        int PrimaryStrikerHandPos,
        bool UsesBounce,
        int Strikes,
        int EvoDamageBonus,
        int PpRecoverCardId, // >0 if SuperEvolve/Evolve should be spent on this PP-recovery follower (e.g. Carbuncle +3 PP!) instead of striker
        int PreferredHandBouncePos);

    private ComboPlan ComputeBestComboPlan(V9MatchWorld world, bool allowExtraPp, out int openFaceDmg, int reservedPpForWard = 0)
    {
        var st = world.State;
        var me = st.Players[_seat];
        var legal = world.CurrentLegal;

        int pp = Math.Max(0, st.ReadCounter(_seat, st.Schema.Counter("pp")) + me.BonusPp - reservedPpForWard);
        bool canExtra = allowExtraPp && legal.Any(a => a.Kind == PlayerActionKind.UseExtraPp);
        int baseMaxPp = pp + (canExtra ? 1 : 0);
        // Count free EngageBuffAmulets on board (e.g. 磷光辉岩: engage(0) destroys self for +1/+1 AND frees 1 board slot!)
        int boardBuffAmulets = me.Board.Count(b => b.Def != null && _kb.EngageBuffAmulets.Contains(b.Def.CardId) &&
            world.Runner.Turns.CanEngageAmulet(_seat, b, out int ec) && ec == 0);
        var foe = st.Players[1 - _seat];
        // Count non-striker board followers that can suicide-attack into an enemy follower (frees slot + triggers ally-leave cost reductions!)
        int suicideAttackers = me.Board.Count(b =>
            b.Def?.Kind == CardKind.Follower && !IsComboStriker(b) &&
            legal.Any(a => a.Kind == PlayerActionKind.Attack && ReferenceEquals(a.Subject, b) &&
                           a.Target != null && a.Target.Zone == ZoneRef.Board && a.Target.Attack >= b.Life));
        int room = Math.Min(st.Rules.MaxBoardSize, (st.Rules.MaxBoardSize - me.Board.Count) + boardBuffAmulets + suicideAttackers);
        int startCombo = st.ReadCounter(_seat, st.Schema.Counter("combo"));

        bool canSuper = world.Runner.Turns.CanSuperEvolve(_seat);
        bool canEvo = world.Runner.Turns.CanEvolve(_seat);
        int strikerEvoDmg = canSuper ? 3 : canEvo ? 2 : 0;
        // SuperEvolve knockback (+1 face damage in KernelV3 when a SuperEvolved follower destroys an enemy follower on attack)
        int chipBoardAtk = legal
            .Where(a => a.Kind == PlayerActionKind.Attack && a.Target?.Zone == ZoneRef.Board && a.Subject != null && !IsComboStriker(a.Subject))
            .GroupBy(a => a.Subject)
            .Sum(g => Math.Max(0, g.Key.Attack));
        bool canSuperKnockbackPing = foe.Board.Any(eb => eb.Def?.Kind == CardKind.Follower && eb.Life <= 5 + chipBoardAtk);

        openFaceDmg = legal
            .Where(a => a.Kind == PlayerActionKind.Attack &&
                        (a.Target == null || a.Target.Zone == ZoneRef.Leader) &&
                        a.Subject != null)
            .GroupBy(a => a.Subject)
            .Sum(g => Math.Max(0, g.Key.Attack));

        var boardBounces = new List<(RuntimeEntity Amulet, int Cost)>();
        foreach (var b in me.Board)
        {
            if (b.Def != null && Scale.EngageReturns.Contains(b.Def.CardId) &&
                world.Runner.Turns.CanEngageAmulet(_seat, b, out int engCost))
                boardBounces.Add((b, engCost));
        }

        // Check if an un-evolved PP-recovery follower is ALREADY on board (e.g. Carbuncle just played!)
        int boardSuperEvoPp = 0, boardSuperEvoCid = 0;
        if (canSuper)
        {
            foreach (var b in me.Board)
            {
                if (b.Def != null && _kb.SuperEvoPpRecovery.TryGetValue(b.Def.CardId, out int rec) &&
                    rec > boardSuperEvoPp && world.Runner.Turns.CanSuperEvolve(_seat, b))
                {
                    boardSuperEvoPp = rec;
                    boardSuperEvoCid = b.Def.CardId;
                }
            }
        }

        var handUnits = new List<(V9Debt.Face F, int Price, int Pos, int SuperEvoPp, int OnPlayPp)>();
        for (int i = 0; i < me.Hand.Count; i++)
        {
            var h = me.Hand[i];
            if (h.Def == null) continue;
            if (Scale.Faces.TryGetValue(h.Def.CardId, out var f))
            {
                int sePp = canSuper ? _kb.SuperEvoPpRecovery.GetValueOrDefault(h.Def.CardId) : 0;
                int opPp = _kb.OnPlayPpRecovery.GetValueOrDefault(h.Def.CardId);
                handUnits.Add((f, Math.Max(0, st.EffectiveCost(h)), i, sePp, opPp));
            }
        }

        var strikers = handUnits.Where(u => u.F.Strike >= 0).ToList();
        var handBounces = handUnits.Where(u => u.F.Recycle).ToList();
        // Include combo strikers ALREADY on board (whether they already attacked OR are about to attack right now!)
        var boardStrikers = me.Board.Where(IsComboStriker).ToList();

        ComboPlan best = new(0, 0, false, -1, -1, false, 0, 0, 0, -1);

        void EvalSequence(
            (V9Debt.Face F, int Price, int Pos, int SuperEvoPp, int OnPlayPp)? s1,
            (V9Debt.Face F, int Price, int Pos, int SuperEvoPp, int OnPlayPp)? s2,
            (V9Debt.Face F, int Price, int Pos, int SuperEvoPp, int OnPlayPp)? b1,
            (V9Debt.Face F, int Price, int Pos, int SuperEvoPp, int OnPlayPp)? b2,
            int boardBounceCount,
            int boardBounceCost,
            bool reuseBoardStriker,
            V9Debt.Face boardStrikerFace)
        {
            int totalBounces = (b1.HasValue ? 1 : 0) + (b2.HasValue ? 1 : 0) + boardBounceCount;
            if (totalBounces > 2) return;

            int baseCost = boardBounceCost
                + (s1?.Price ?? 0)
                + (s2?.Price ?? 0)
                + (b1?.Price ?? 0)
                + (b2?.Price ?? 0);

            int replayStrikerCost = reuseBoardStriker
                ? boardStrikerFace.Cost
                : (s1.HasValue ? s1.Value.F.Cost : 0);

            baseCost += totalBounces * replayStrikerCost;
            int slots = (s1?.F.Size ?? 0) + (s2?.F.Size ?? 0) + (b1?.F.Size ?? 0) + (b2?.F.Size ?? 0);
            if (!reuseBoardStriker && slots > room) return;
            if (reuseBoardStriker && totalBounces == 0) return;

            // Check if a PP-recovery follower is available for SuperEvolve (+3 PP on Carbuncle!)
            // It may be: (a) already on board, (b) used as striker bounce b1/b2, OR (c) played as a net-positive PP-recovery filler bouncing any non-striker on board!
            int ppRecBonus = 0, ppRecCid = 0;
            bool ppRecIsExtraFiller = false;
            int ppRecFillerPos = -1, ppRecFillerPrice = 0;
            if (boardSuperEvoPp > 0) { ppRecBonus = boardSuperEvoPp; ppRecCid = boardSuperEvoCid; }
            if (b1.HasValue && b1.Value.SuperEvoPp > ppRecBonus) { ppRecBonus = b1.Value.SuperEvoPp; ppRecCid = b1.Value.F.Id; }
            if (b2.HasValue && b2.Value.SuperEvoPp > ppRecBonus) { ppRecBonus = b2.Value.SuperEvoPp; ppRecCid = b2.Value.F.Id; }
            if (ppRecBonus == 0 && canSuper)
            {
                foreach (var u in handUnits)
                {
                    if (u.SuperEvoPp <= u.Price) continue;
                    if ((s1.HasValue && u.Pos == s1.Value.Pos) || (s2.HasValue && u.Pos == s2.Value.Pos) ||
                        (b1.HasValue && u.Pos == b1.Value.Pos) || (b2.HasValue && u.Pos == b2.Value.Pos)) continue;
                    // Needs at least 1 bounceable board entity (already on board or coming from fillers) and enough PP to play before SEvo
                    if (u.Price <= baseMaxPp && u.SuperEvoPp > ppRecBonus)
                    {
                        ppRecBonus = u.SuperEvoPp;
                        ppRecCid = u.F.Id;
                        ppRecIsExtraFiller = true;
                        ppRecFillerPos = u.Pos;
                        ppRecFillerPrice = u.Price;
                    }
                }
            }

            // Evaluate BOTH evo allocations:
            //   mode 0: spend Evolve/SuperEvolve on the Storm striker (+2/+3 direct dmg)
            //   mode 1: spend SuperEvolve on the PP-recovery follower (e.g. Carbuncle +3 PP!) for extra PP/fillers/replays!
            int maxMode = ppRecBonus > 0 ? 1 : 0;
            for (int evoMode = 0; evoMode <= maxMode; evoMode++)
            {
                int bonusPp = evoMode == 1 ? ppRecBonus : 0;
                int extraFillerCost = (evoMode == 1 && ppRecIsExtraFiller) ? ppRecFillerPrice : 0;
                int extraFillerCombo = (evoMode == 1 && ppRecIsExtraFiller) ? 1 : 0;
                int curEvoDmg = evoMode == 1 ? (canSuperKnockbackPing ? 1 : 0) : strikerEvoDmg;
                int maxPp = baseMaxPp + bonusPp;
                // Note: must still be able to afford initial play+bounce before recovery triggers
                int preRecoveryCost = ppRecIsExtraFiller ? ppRecFillerPrice : ((s1?.Price ?? 0) + (b1?.Price ?? 0));
                if (evoMode == 1 && preRecoveryCost > baseMaxPp) continue;
                int totalBaseCost = baseCost + extraFillerCost;
                if (totalBaseCost > maxPp) continue;

                int remPp = maxPp - totalBaseCost;
                int remSlots = room - slots;
                int cheapRushCount = handUnits.Count(u =>
                    (!s1.HasValue || u.Pos != s1.Value.Pos) &&
                    (!s2.HasValue || u.Pos != s2.Value.Pos) &&
                    (!b1.HasValue || u.Pos != b1.Value.Pos) &&
                    (!b2.HasValue || u.Pos != b2.Value.Pos) &&
                    (evoMode != 1 || !ppRecIsExtraFiller || u.Pos != ppRecFillerPos) &&
                    u.Price <= 1 && u.Pos < me.Hand.Count &&
                    me.Hand[u.Pos].Def?.InnateKeywords?.Any(kw => kw.Name.Equals("rush", StringComparison.OrdinalIgnoreCase)) == true);
                int inTurnLeaveBudget = suicideAttackers + (foe.Board.Any(eb => eb.Def?.Kind == CardKind.Follower) ? Math.Min(2, cheapRushCount) : 0);

                // Effective cost accounting for in-turn self-discounting followers (only when actual trades are available!)
                int EffFillerPrice((V9Debt.Face F, int Price, int Pos, int SuperEvoPp, int OnPlayPp) u)
                {
                    if (u.Price > 0 && u.Price <= inTurnLeaveBudget && u.Pos < me.Hand.Count && IsSelfDiscount(me.Hand[u.Pos]))
                        return 0;
                    return u.Price;
                }

                var fillers = handUnits.Where(u =>
                    (!s1.HasValue || u.Pos != s1.Value.Pos) &&
                    (!s2.HasValue || u.Pos != s2.Value.Pos) &&
                    (!b1.HasValue || u.Pos != b1.Value.Pos) &&
                    (!b2.HasValue || u.Pos != b2.Value.Pos) &&
                    (evoMode != 1 || !ppRecIsExtraFiller || u.Pos != ppRecFillerPos) &&
                    EffFillerPrice(u) <= remPp)
                    .OrderBy(u => EffFillerPrice(u))
                    .ThenBy(u => u.Price)
                    .ThenBy(u => (evoMode == 1 && ppRecIsExtraFiller && _kb.RemovalOnPlay.Contains(u.F.Id)) ? 1 : 0)
                    .ThenByDescending(u => u.F.Makes > 0 ? 1 : 0)
                    .ThenBy(u => u.F.Size).ThenBy(u => u.Pos)
                    .ToList();

                int k = extraFillerCombo;
                int firstPos = s1?.Pos ?? -1;
                bool pickedFirst = false;
                int usedPp = totalBaseCost;
                int estHand = me.Hand.Count;
                foreach (var fl in fillers)
                {
                    int fp = EffFillerPrice(fl);
                    if (fp + usedPp > maxPp) continue;
                    // Pure-AST: a <=1-PP Rush follower can crash into an enemy follower of Attack >= Life, taking 0 net board slots!
                    bool selfFreeingRush = fl.F.Size == 1 && fl.Price <= 1 && fl.Pos < me.Hand.Count &&
                        me.Hand[fl.Pos].Def?.InnateKeywords?.Any(kw => kw.Name.Equals("rush", StringComparison.OrdinalIgnoreCase)) == true &&
                        foe.Board.Any(eb => eb.Def?.Kind == CardKind.Follower && eb.Attack >= Math.Max(1, me.Hand[fl.Pos].Life));
                    int netSlot = selfFreeingRush ? 0 : fl.F.Size;
                    if (netSlot > remSlots) continue;
                    // CRITICAL: Never pick an un-discounted SelfDiscount card as the FIRST play before its cost drops!
                    // Also, when using SuperEvolve knockback (+1 dmg via ppRecIsExtraFiller), defer non-ward RemovalOnPlay
                    // until AFTER playing+SuperEvolving the PP-recovery follower so an enemy target remains on board!
                    bool deferRemovalForKnockback = evoMode == 1 && ppRecIsExtraFiller && canSuperKnockbackPing &&
                        _kb.RemovalOnPlay.Contains(fl.F.Id) && ppRecFillerPrice <= pp && me.Board.Count > 0;
                    if (!pickedFirst && fl.Price <= pp && fl.Price == fp && !deferRemovalForKnockback)
                    {
                        firstPos = fl.Pos;
                        pickedFirst = true;
                    }
                    k++;
                    usedPp += fp;
                    remSlots -= netSlot;
                    estHand = Math.Max(0, estHand - 1);
                    // Pure-AST in-turn ZeroMaker spawning (e.g., playing a Makes>0 amulet/card when combo>=At yields a 0-cost card THIS turn!)
                    if (fl.F.Makes > 0 && (startCombo + k) >= fl.F.At && estHand < st.Rules.MaxHandSize)
                    {
                        int spawned = Math.Min(fl.F.Makes, st.Rules.MaxHandSize - estHand);
                        k += spawned;
                    }
                }
                if (!pickedFirst && evoMode == 1 && ppRecIsExtraFiller && ppRecFillerPrice <= pp && me.Board.Count > 0)
                    firstPos = ppRecFillerPos;

                int c = startCombo + k;
                int dmg = 0;
                int strikes = 0;
                if (s1.HasValue)
                {
                    c++;
                    dmg += s1.Value.F.Strike + c;
                    strikes++;
                }
                int handB = (b1.HasValue ? 1 : 0) + (b2.HasValue ? 1 : 0);
                int brdB = boardBounceCount;
                int strikeBase = reuseBoardStriker ? boardStrikerFace.Strike : (s1?.F.Strike ?? 0);
                for (int r = 0; r < handB; r++)
                {
                    c++;
                    c++;
                    dmg += strikeBase + c;
                    strikes++;
                }
                for (int r = 0; r < brdB; r++)
                {
                    c++;
                    dmg += strikeBase + c;
                    strikes++;
                }
                if (s2.HasValue)
                {
                    c++;
                    dmg += s2.Value.F.Strike + c;
                    strikes++;
                }

                if (strikes == 0) continue;
                int totalWithEvo = dmg + curEvoDmg + boardBuffAmulets;
                int bestTotal = best.TotalDamage + best.EvoDamageBonus;
                if (totalWithEvo > bestTotal || (totalWithEvo == bestTotal && usedPp < best.UsedPp))
                {
                    int prefBounce = (evoMode == 1 && b1.HasValue && b1.Value.SuperEvoPp > 0) ? b1.Value.Pos
                        : (evoMode == 1 && b2.HasValue && b2.Value.SuperEvoPp > 0) ? b2.Value.Pos
                        : (b1?.Pos ?? -1);
                    best = new ComboPlan(
                        dmg + boardBuffAmulets, usedPp, usedPp > pp + bonusPp, firstPos,
                        s1?.Pos ?? -1, totalBounces > 0, strikes,
                        curEvoDmg, evoMode == 1 ? ppRecCid : 0, prefBounce);
                }
            }
        }

        if (boardStrikers.Count > 0)
        {
            var bsFace = Scale.Faces[boardStrikers[0].Def.CardId];
            foreach (var hb in handBounces)
            {
                EvalSequence(null, null, hb, null, 0, 0, true, bsFace);
                if (boardBounces.Count >= 1)
                    EvalSequence(null, null, hb, null, 1, boardBounces[0].Cost, true, bsFace);
            }
            if (boardBounces.Count >= 1)
                EvalSequence(null, null, null, null, 1, boardBounces[0].Cost, true, bsFace);
            if (boardBounces.Count >= 2)
                EvalSequence(null, null, null, null, 2, boardBounces[0].Cost + boardBounces[1].Cost, true, bsFace);
        }

        for (int i = 0; i < strikers.Count; i++)
        {
            var s1 = strikers[i];
            EvalSequence(s1, null, null, null, 0, 0, false, null);
            if (boardBounces.Count >= 1)
                EvalSequence(s1, null, null, null, 1, boardBounces[0].Cost, false, null);
            if (boardBounces.Count >= 2)
                EvalSequence(s1, null, null, null, 2, boardBounces[0].Cost + boardBounces[1].Cost, false, null);
            for (int bi = 0; bi < handBounces.Count; bi++)
            {
                var hb1 = handBounces[bi];
                if (hb1.Pos == s1.Pos) continue;
                EvalSequence(s1, null, hb1, null, 0, 0, false, null);
                if (boardBounces.Count >= 1)
                    EvalSequence(s1, null, hb1, null, 1, boardBounces[0].Cost, false, null);
                for (int bj = bi + 1; bj < handBounces.Count; bj++)
                {
                    var hb2 = handBounces[bj];
                    if (hb2.Pos == s1.Pos) continue;
                    EvalSequence(s1, null, hb1, hb2, 0, 0, false, null);
                }
            }
            for (int j = i + 1; j < strikers.Count; j++)
            {
                var s2 = strikers[j];
                EvalSequence(s1, s2, null, null, 0, 0, false, null);
                if (boardBounces.Count >= 1)
                    EvalSequence(s1, s2, null, null, 1, boardBounces[0].Cost, false, null);
                foreach (var hb in handBounces)
                {
                    if (hb.Pos == s1.Pos || hb.Pos == s2.Pos) continue;
                    EvalSequence(s1, s2, hb, null, 0, 0, false, null);
                }
            }
        }

        return best;
    }

    private int TryComboLethalStep(V9MatchWorld world, int turn, out string tag)
    {
        tag = null;
        var st = world.State;
        var me = st.Players[_seat];
        var foe = st.Players[1 - _seat];
        var legal = world.CurrentLegal;
        if (st.HasEffectiveKeyword(foe.Leader, st.Schema.Keyword("immune_damage"))) return -1;

        int goal = foe.Leader.Life;
        var wards = foe.Board.Where(e => st.HasEffectiveKeyword(e, st.Schema.Keyword("ward"))).ToList();
        bool alreadyCommitted = _lethalCommitTurn == turn;

        var plan = ComputeBestComboPlan(world, allowExtraPp: true, out int openFace);
        int potential = plan.TotalDamage + plan.EvoDamageBonus + (wards.Count == 0 ? openFace : 0);

        if (!alreadyCommitted)
        {
            if (wards.Count > 0)
            {
                if (!CanClearWardsForLethal(world, wards, goal))
                    return -1;
            }
            else if (potential < goal)
            {
                return -1;
            }
            _lethalCommitTurn = turn;
            _committedPpRecoverCid = plan.PpRecoverCardId;
        }
        int activePpRecCid = plan.PpRecoverCardId > 0 ? plan.PpRecoverCardId : _committedPpRecoverCid;

        // Step 0: If our lethal plan relies on Super-Evolving a PP-recovery follower ALREADY on board (e.g. Carbuncle +3 PP!), do it RIGHT NOW!
        if (activePpRecCid > 0)
        {
            int sevoPpIdx = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.SuperEvolve && a.Subject?.Def?.CardId == activePpRecCid);
            if (sevoPpIdx >= 0) { tag = "lethal-sevo-pp"; _committedPpRecoverCid = 0; return sevoPpIdx; }
        }

        // Step 0b: If we have a SuperEvolved non-striker follower on board that can attack and DESTROY an enemy follower
        // (yielding +1 knockback leader damage in KernelV3!), or a cheap board follower that chips an enemy follower into
        // SuperEvolved kill range / frees board space / triggers SelfDiscount cost reductions, execute it!
        int sevoKillIdx = legal.FindIndex(a =>
            a.Kind == PlayerActionKind.Attack && a.Subject != null && a.Target != null &&
            a.Target.Zone == ZoneRef.Board && !IsComboStriker(a.Subject) &&
            a.Subject.IsSuperEvolved && a.Subject.Attack >= a.Target.Life);
        if (sevoKillIdx >= 0) { tag = "lethal-sevo-knockback"; return sevoKillIdx; }

        var readySevoNonStriker = me.Board.FirstOrDefault(b =>
            b.IsSuperEvolved && !IsComboStriker(b) &&
            legal.Any(a => a.Kind == PlayerActionKind.Attack && ReferenceEquals(a.Subject, b) && a.Target?.Zone == ZoneRef.Board));
        if (readySevoNonStriker != null)
        {
            int chipForSevo = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.Attack && a.Subject != null && a.Target != null &&
                a.Target.Zone == ZoneRef.Board && !IsComboStriker(a.Subject) && !ReferenceEquals(a.Subject, readySevoNonStriker) &&
                a.Target.Life > readySevoNonStriker.Attack &&
                a.Target.Life - a.Subject.Attack <= readySevoNonStriker.Attack);
            if (chipForSevo >= 0) { tag = "lethal-chip-for-sevo"; return chipForSevo; }
        }

        // Step 0c: If we have a SelfDiscount card in hand costing 1..2 OR board is almost full (<=1 slot),
        // let a non-striker 1/1 suicide-attack into an enemy follower to drop cost to 0 and free a board slot!
        bool needSlotOrDiscount = me.Board.Count >= st.Rules.MaxBoardSize - 1 ||
            me.Hand.Any(h => IsSelfDiscount(h) && st.EffectiveCost(h) is >= 1 and <= 2);
        if (needSlotOrDiscount && wards.Count == 0)
        {
            int suicideIdx = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.Attack && a.Subject != null && a.Target != null &&
                a.Target.Zone == ZoneRef.Board && !IsComboStriker(a.Subject) && !a.Subject.IsSuperEvolved &&
                a.Subject.Attack <= 2 && a.Target.Attack >= a.Subject.Life);
            if (suicideIdx >= 0) { tag = "lethal-suicide-slot"; return suicideIdx; }
        }

        // Step 1: Activate Extra PP if needed
        if (plan.NeedsExtraPp)
        {
            int extraIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.UseExtraPp);
            if (extraIdx >= 0) { tag = "lethal-extrapp"; return extraIdx; }
        }

        // Step 2: Clear enemy Ward if present
        if (wards.Count > 0)
        {
            // 2a. Cheap removal / follower-damage card (0-cost Bayle first, then <=2 cost removal!)
            int cheapRem = -1;
            int bestRemCost = int.MaxValue;
            for (int i = 0; i < legal.Count; i++)
            {
                var a = legal[i];
                if (a.Kind != PlayerActionKind.PlayCard || a.Subject?.Def == null || IsComboStriker(a.Subject)) continue;
                int c = Math.Max(0, st.EffectiveCost(a.Subject));
                if (c <= 2 && _kb.RemovalOnPlay.Contains(a.Subject.Def.CardId) && c < bestRemCost)
                { cheapRem = i; bestRemCost = c; }
            }
            if (cheapRem >= 0) { tag = "lethal-ward-rem"; return cheapRem; }

            // 2b. Attack ward with non-striker board follower (exact kill first)
            int killWard = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.Attack && a.Target != null &&
                wards.Contains(a.Target) && !IsComboStriker(a.Subject) &&
                a.Subject.Attack >= a.Target.Life);
            if (killWard >= 0) { tag = "lethal-ward-kill"; return killWard; }

            int chipWard = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.Attack && a.Target != null &&
                wards.Contains(a.Target) && !IsComboStriker(a.Subject));
            if (chipWard >= 0) { tag = "lethal-ward-chip"; return chipWard; }

            // 2c. Play a cheap Rush follower (cost <= 1) to crash into ward (also adds +1 combo!)
            var rushKw = st.Schema.Keyword("rush");
            int rushPlay = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.PlayCard && a.Subject?.Def != null && !IsComboStriker(a.Subject) &&
                st.EffectiveCost(a.Subject) <= 1 &&
                a.Subject.Def.InnateKeywords?.Any(k => k.Name.Equals("rush", StringComparison.OrdinalIgnoreCase)) == true);
            if (rushPlay >= 0) { tag = "lethal-ward-rush"; return rushPlay; }
        }

        // Step 3: Engage free buff amulets (e.g. 磷光辉岩 +1/+1) onto ready striker, then Evolve/Super-Evolve striker, then attack face!
        int strikerFaceIdx = legal.FindIndex(a =>
            a.Kind == PlayerActionKind.Attack &&
            (a.Target == null || a.Target.Zone == ZoneRef.Leader) &&
            IsComboStriker(a.Subject));
        if (strikerFaceIdx >= 0)
        {
            var striker = legal[strikerFaceIdx].Subject;
            int buffEng = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.EngageAmulet && a.Subject?.Def != null &&
                _kb.EngageBuffAmulets.Contains(a.Subject.Def.CardId) &&
                world.Runner.Turns.CanEngageAmulet(_seat, a.Subject, out int ec) && ec == 0);
            if (buffEng >= 0)
            {
                _queuedTargetId = striker.EntityId;
                _queuedTargetTurn = turn;
                tag = "lethal-engage-buff";
                return buffEng;
            }
            if (activePpRecCid == 0)
            {
                int sevo = legal.FindIndex(a => a.Subject == striker && a.Kind == PlayerActionKind.SuperEvolve);
                if (sevo >= 0) { tag = "lethal-sevo"; return sevo; }
                int evo = legal.FindIndex(a => a.Subject == striker && a.Kind == PlayerActionKind.Evolve);
                if (evo >= 0) { tag = "lethal-evo"; return evo; }
            }
            tag = "lethal-strike";
            return strikerFaceIdx;
        }

        // Step 4: Bounce striker that already attacked on board if we can replay it (accounting for PP-recovery like Carbuncle +3 PP!)
        int pp = st.ReadCounter(_seat, st.Schema.Counter("pp")) + me.BonusPp;
        bool canSuperNow = world.Runner.Turns.CanSuperEvolve(_seat);
        foreach (var bs in me.Board.Where(x => IsComboStriker(x) && x.AttacksThisTurn > 0))
        {
            int replayCost = Scale.Faces[bs.Def.CardId].Cost;
            if (me.Hand.Count >= st.Rules.MaxHandSize) continue;
            int bestBounce = -1;
            int bestPriority = int.MaxValue;
            for (int k = 0; k < legal.Count; k++)
            {
                var a = legal[k];
                if (a.Subject == null || a.Subject == bs) continue;
                if (a.Kind == PlayerActionKind.PlayCard && IsBounceCard(a.Subject))
                {
                    int c = Math.Max(0, st.EffectiveCost(a.Subject));
                    int recPp = canSuperNow ? _kb.SuperEvoPpRecovery.GetValueOrDefault(a.Subject.Def?.CardId ?? -1) : 0;
                    if (c <= pp && c + replayCost <= pp + recPp)
                    {
                        // If plan specifically wants this PP-recovery bounce (Carbuncle), give it top priority (-100)!
                        int prio = (activePpRecCid > 0 && a.Subject.Def?.CardId == activePpRecCid) ? -100 : c;
                        if (prio < bestPriority) { bestBounce = k; bestPriority = prio; }
                    }
                }
                else if (a.Kind == PlayerActionKind.EngageAmulet &&
                         Scale.EngageReturns.Contains(a.Subject.Def?.CardId ?? -1) &&
                         world.Runner.Turns.CanEngageAmulet(_seat, a.Subject, out int ec))
                {
                    if (ec + replayCost <= pp && ec + 10 < bestPriority) { bestBounce = k; bestPriority = ec + 10; }
                }
            }
            if (bestBounce >= 0)
            {
                _queuedTargetId = bs.EntityId;
                _queuedTargetTurn = turn;
                tag = "lethal-bounce";
                return bestBounce;
            }
        }

        // Step 5: Play next fuel or striker from the computed plan.
        // CRITICAL: if plan relies on Super-Evolving a PP-recovery bounce (e.g. Carbuncle +3 PP!),
        // never spend paid fillers that drop PP below (strikerCost + bounceCost) before playing striker+bounce!
        if (plan.Strikes > 0 && plan.FirstHandPos >= 0 && plan.FirstHandPos < me.Hand.Count)
        {
            var card = me.Hand[plan.FirstHandPos];
            int cardCost = Math.Max(0, st.EffectiveCost(card));
            bool wouldStarvePpBounce = plan.PpRecoverCardId > 0 && cardCost > 0 && !IsComboStriker(card) &&
                plan.PrimaryStrikerHandPos >= 0 && plan.PreferredHandBouncePos >= 0 &&
                plan.PrimaryStrikerHandPos < me.Hand.Count && plan.PreferredHandBouncePos < me.Hand.Count &&
                pp - cardCost < Math.Max(0, st.EffectiveCost(me.Hand[plan.PrimaryStrikerHandPos])) +
                                Math.Max(0, st.EffectiveCost(me.Hand[plan.PreferredHandBouncePos]));
            if (!wouldStarvePpBounce)
            {
                int playIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.PlayCard && ReferenceEquals(a.Subject, card));
                if (playIdx >= 0)
                {
                    tag = IsComboStriker(card) ? "lethal-play-striker" : "lethal-play-fuel";
                    return playIdx;
                }
            }
        }
        // If board is full and we have a 0-PP EngageBuffAmulet, pop it to free a board slot for Roach!
        if (me.Board.Count >= st.Rules.MaxBoardSize)
        {
            int popSlot = legal.FindIndex(a =>
                a.Kind == PlayerActionKind.EngageAmulet && a.Subject?.Def != null &&
                _kb.EngageBuffAmulets.Contains(a.Subject.Def.CardId) &&
                world.Runner.Turns.CanEngageAmulet(_seat, a.Subject, out int ec) && ec == 0);
            if (popSlot >= 0) { tag = "lethal-free-slot"; return popSlot; }
        }
        if (plan.Strikes > 0 && plan.PrimaryStrikerHandPos >= 0 && plan.PrimaryStrikerHandPos < me.Hand.Count)
        {
            var card = me.Hand[plan.PrimaryStrikerHandPos];
            int playIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.PlayCard && ReferenceEquals(a.Subject, card));
            if (playIdx >= 0) { tag = "lethal-play-striker"; return playIdx; }
        }

        int anyFace = legal.FindIndex(a =>
            a.Kind == PlayerActionKind.Attack &&
            (a.Target == null || a.Target.Zone == ZoneRef.Leader));
        if (anyFace >= 0) { tag = "lethal-finish-face"; return anyFace; }

        return -1;
    }

    private int TryTwoTurnSetupStep(V9MatchWorld world, int turn, out string tag)
    {
        tag = null;
        var st = world.State;
        var me = st.Players[_seat];
        var foe = st.Players[1 - _seat];
        var legal = world.CurrentLegal;
        if (turn < 7 || st.HasEffectiveKeyword(foe.Leader, st.Schema.Keyword("immune_damage"))) return -1;
        if (foe.Board.Any(e => st.HasEffectiveKeyword(e, st.Schema.Keyword("ward")))) return -1;

        long pressure = foe.Board.Sum(x => (long)Math.Max(0, x.Attack));
        int pp = st.ReadCounter(_seat, st.Schema.Counter("pp")) + me.BonusPp;
        bool alreadyActive = _setupBurstTurn == turn;

        var handStrikers = me.Hand.Where(IsComboStriker).ToList();
        var handBounces = me.Hand.Where(IsBounceCard).ToList();
        var boardBounces = me.Board.Where(b => b.Def != null && Scale.EngageReturns.Contains(b.Def.CardId) &&
            world.Runner.Turns.CanEngageAmulet(_seat, b, out _)).ToList();

        if (!alreadyActive)
        {
            if (foe.Leader.Life < 10 || pressure + 4 >= me.Leader.Life) return -1;
            // Require spare combo resources so we STILL hold a striker for next-turn kill:
            // either >= 2 strikers in hand, or >= 1 striker + >= 1 bounce (and enough PP to play+bounce it!)
            bool canSafeBounce = handStrikers.Count >= 1 && (handBounces.Count >= 1 || boardBounces.Count >= 1);
            bool hasSpareStriker = handStrikers.Count >= 2;
            if (!canSafeBounce && !hasSpareStriker) return -1;

            // Estimate non-0-cost setup burst (1 striker + non-0-cost cheap fillers + optional bounce)
            int strikerCost = Math.Max(0, st.EffectiveCost(handStrikers[0]));
            int bounceReserve = hasSpareStriker ? 0 :
                (boardBounces.Count > 0 ? 0 : handBounces.Min(b => Math.Max(0, st.EffectiveCost(b))));
            if (strikerCost + bounceReserve > pp) return -1;
            int remPp = pp - strikerCost - bounceReserve;
            int fillerCount = me.Hand.Count(h =>
                !IsComboStriker(h) && !IsBounceCard(h) && st.EffectiveCost(h) == 1 && !IsSelfDiscount(h));
            int playableFillers = Math.Min(fillerCount, remPp);
            int estHit = st.ReadCounter(_seat, st.Schema.Counter("combo")) + playableFillers + 1;
            int openFace = legal
                .Where(a => a.Kind == PlayerActionKind.Attack && (a.Target == null || a.Target.Zone == ZoneRef.Leader))
                .GroupBy(a => a.Subject).Sum(g => Math.Max(0, g.Key?.Attack ?? 0));
            if (estHit + openFace < 6) return -1;
            _setupBurstTurn = turn;
            _setupBurstStrikesDone = 0;
        }

        // Step 1: Attack face with any combo striker already on board
        int strikerFace = legal.FindIndex(a =>
            a.Kind == PlayerActionKind.Attack &&
            (a.Target == null || a.Target.Zone == ZoneRef.Leader) &&
            IsComboStriker(a.Subject));
        if (strikerFace >= 0)
        {
            _setupBurstStrikesDone++;
            tag = "setup-strike";
            return strikerFace;
        }

        // Step 2: Bounce striker that just attacked safely back to hand (prefer board Staff bounce first!)
        foreach (var bs in me.Board.Where(x => IsComboStriker(x) && x.AttacksThisTurn > 0))
        {
            if (me.Hand.Count >= st.Rules.MaxHandSize) break;
            int staffIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.EngageAmulet &&
                a.Subject?.Def != null && Scale.EngageReturns.Contains(a.Subject.Def.CardId));
            if (staffIdx >= 0)
            {
                _queuedTargetId = bs.EntityId;
                _queuedTargetTurn = turn;
                tag = "setup-bounce-staff";
                return staffIdx;
            }
            if (handStrikers.Count == 0 && handBounces.Count > 0)
            {
                int hbIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.PlayCard && IsBounceCard(a.Subject));
                if (hbIdx >= 0)
                {
                    _queuedTargetId = bs.EntityId;
                    _queuedTargetTurn = turn;
                    tag = "setup-bounce-hand";
                    return hbIdx;
                }
            }
        }

        // Only play 1 striker during a setup burst turn (preserve remaining combo resources for next-turn kill!)
        if (_setupBurstStrikesDone >= 1) return -1;

        // Play non-0-cost 1-PP fillers first while keeping PP for striker (+ bounce if only 1 striker)
        if (handStrikers.Count > 0)
        {
            int sCost = Math.Max(0, st.EffectiveCost(handStrikers[0]));
            int bNeed = handStrikers.Count >= 2 || boardBounces.Count > 0 ? 0 :
                (handBounces.Count > 0 ? handBounces.Min(b => Math.Max(0, st.EffectiveCost(b))) : 0);
            if (pp - sCost - bNeed >= 1)
            {
                int fillerIdx = legal.FindIndex(a =>
                    a.Kind == PlayerActionKind.PlayCard && a.Subject != null &&
                    st.EffectiveCost(a.Subject) == 1 &&
                    !IsComboStriker(a.Subject) && !IsBounceCard(a.Subject) && !IsSelfDiscount(a.Subject) &&
                    !IsZeroMaker(a.Subject, out _));
                if (fillerIdx >= 0) { tag = "setup-filler"; return fillerIdx; }
            }
            int sIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.PlayCard && ReferenceEquals(a.Subject, handStrikers[0]));
            if (sIdx >= 0 && pp >= sCost + bNeed) { tag = "setup-play-striker"; return sIdx; }
        }
        return -1;
    }

    private bool CanClearWardsForLethal(V9MatchWorld world, List<RuntimeEntity> wards, int goal)
    {
        if (wards.Count > 2) return false;
        var st = world.State;
        var me = st.Players[_seat];
        var legal = world.CurrentLegal;

        int wardHp = wards.Sum(w => Math.Max(0, w.Life));
        int nonStrikerBoardAtk = legal
            .Where(a => a.Kind == PlayerActionKind.Attack && a.Target != null && wards.Contains(a.Target) && !IsComboStriker(a.Subject))
            .GroupBy(a => a.Subject)
            .Sum(g => Math.Max(0, g.Key?.Attack ?? 0));

        int estClear = nonStrikerBoardAtk;
        int extraPpForRem = 0;
        // Super-Evolving a PP-recovery bounce follower (e.g. Carbuncle 2/2 -> 5/5 Rush +3 PP!) clears up to 5 HP of Ward FOR FREE!
        if (world.Runner.Turns.CanSuperEvolve(_seat))
        {
            foreach (var h in me.Hand)
                if (h.Def != null && _kb.SuperEvoPpRecovery.ContainsKey(h.Def.CardId))
                { estClear += Math.Max(0, h.Def.BaseAttack) + 3; break; }
        }
        foreach (var h in me.Hand)
        {
            if (estClear >= wardHp) break;
            if (h.Def == null || IsComboStriker(h)) continue;
            int c = Math.Max(0, st.EffectiveCost(h));
            if (_kb.HardWardClearOnPlay.Contains(h.Def.CardId) && c <= 3)
            {
                estClear += 99;
                extraPpForRem += c;
            }
            else if (c == 0 && _kb.RemovalOnPlay.Contains(h.Def.CardId))
            {
                estClear += 4;
            }
            else if (c <= 2 && _kb.RemovalOnPlay.Contains(h.Def.CardId))
            {
                estClear += 3;
                extraPpForRem += c;
            }
            else if (c <= 1 && h.Def.InnateKeywords?.Any(k => k.Name.Equals("rush", StringComparison.OrdinalIgnoreCase)) == true)
            {
                estClear += Math.Max(1, h.Def.BaseAttack);
                extraPpForRem += c;
            }
        }
        if (estClear < wardHp) return false;
        var postPlan = ComputeBestComboPlan(world, allowExtraPp: true, out _, reservedPpForWard: extraPpForRem);
        return postPlan.TotalDamage + postPlan.EvoDamageBonus >= goal;
    }

    private int TryUnlockZeroMaker(V9MatchWorld world, out string tag)
    {
        tag = null;
        var st = world.State;
        var me = st.Players[_seat];
        var foe = st.Players[1 - _seat];
        var legal = world.CurrentLegal;
        int pp = st.ReadCounter(_seat, st.Schema.Counter("pp")) + me.BonusPp;
        int combo = st.ReadCounter(_seat, st.Schema.Counter("combo"));
        int room = st.Rules.MaxBoardSize - me.Board.Count;
        int freeHand = st.Rules.MaxHandSize - me.Hand.Count;
        long pressure = foe.Board.Sum(x => (long)Math.Max(0, x.Attack));
        if (pressure >= me.Leader.Life || pressure * 2 >= me.Leader.Life || freeHand <= 0 || room <= 0) return -1;

        foreach (var h in me.Hand)
        {
            if (!IsZeroMaker(h, out int needAt) || needAt < 1) continue;
            int makerCost = Math.Max(0, st.EffectiveCost(h));
            if (makerCost > pp) continue;
            int makerIdx = legal.FindIndex(a => a.Kind == PlayerActionKind.PlayCard && ReferenceEquals(a.Subject, h));
            if (makerIdx < 0) continue;

            int needBefore = Math.Max(0, needAt - 1 - combo);
            if (needBefore == 0)
            {
                tag = "unlock-maker-now";
                return makerIdx;
            }

            var cheapFillers = new List<(int LegalIdx, int Cost, int Size)>();
            for (int i = 0; i < legal.Count; i++)
            {
                var a = legal[i];
                if (a.Kind != PlayerActionKind.PlayCard || a.Subject == null || ReferenceEquals(a.Subject, h)) continue;
                int c = Math.Max(0, st.EffectiveCost(a.Subject));
                if (c == 0) continue;
                if (IsComboStriker(a.Subject) || IsBounceCard(a.Subject) || IsZeroMaker(a.Subject, out _) || IsSelfDiscount(a.Subject)) continue;
                int sz = a.Subject.Def?.Kind == CardKind.Spell ? 0 : 1;
                cheapFillers.Add((i, c, sz));
            }
            cheapFillers.Sort((x, y) => x.Cost != y.Cost ? x.Cost.CompareTo(y.Cost) : x.Size.CompareTo(y.Size));
            if (cheapFillers.Count < needBefore) continue;

            int totalCost = makerCost;
            int totalSlots = h.Def?.Kind == CardKind.Spell ? 0 : 1;
            int taken = 0;
            int firstIdx = -1;
            foreach (var fl in cheapFillers)
            {
                if (totalCost + fl.Cost > pp || totalSlots + fl.Size > room) continue;
                if (firstIdx < 0) firstIdx = fl.LegalIdx;
                totalCost += fl.Cost;
                totalSlots += fl.Size;
                if (++taken == needBefore) break;
            }
            if (taken == needBefore && firstIdx >= 0)
            {
                tag = "unlock-maker-prep";
                return firstIdx;
            }
        }
        return -1;
    }

    private int TryBounceFarmZeroMaker(V9MatchWorld world, int turn, out string tag)
    {
        tag = null;
        var st = world.State;
        var me = st.Players[_seat];
        var foe = st.Players[1 - _seat];
        var legal = world.CurrentLegal;
        long pressure = foe.Board.Sum(x => (long)Math.Max(0, x.Attack));
        if (pressure >= me.Leader.Life || pressure * 2 >= me.Leader.Life || me.Hand.Count >= st.Rules.MaxHandSize - 1) return -1;

        // Is there already a Makes>0 amulet/card sitting on our board that we can bounce back to hand?
        var boardMaker = me.Board.FirstOrDefault(x => IsZeroMaker(x, out _));
        if (boardMaker == null) return -1;

        // Option A: NEVER destroy a recurring-draw amulet (e.g. Staff of Sacred Tree) just to farm!
        // Only engage a non-recurring EngageReturn amulet, OR engage Staff if we already hold a 2nd copy in hand.
        for (int i = 0; i < legal.Count; i++)
        {
            var a = legal[i];
            if (a.Kind == PlayerActionKind.EngageAmulet && a.Subject?.Def != null &&
                Scale.EngageReturns.Contains(a.Subject.Def.CardId) &&
                !ReferenceEquals(a.Subject, boardMaker))
            {
                bool isRecurringDraw = _kb.RecurringDrawAmulets.Contains(a.Subject.Def.CardId);
                bool hasSpareCopy = me.Hand.Any(h => h.Def?.CardId == a.Subject.Def.CardId);
                if (isRecurringDraw && !hasSpareCopy) continue;
                _queuedTargetId = boardMaker.EntityId;
                _queuedTargetTurn = turn;
                tag = "farm-engage-bounce";
                return i;
            }
        }

        // Option B: If we have >= 2 hand bounces (keeping at least 1 for OTK!) and enough PP, use a spare bounce to farm!
        int bouncesInHand = me.Hand.Count(IsBounceCard);
        if (bouncesInHand >= 2 && turn <= 7)
        {
            int idx = legal.FindIndex(a => a.Kind == PlayerActionKind.PlayCard && IsBounceCard(a.Subject));
            if (idx >= 0)
            {
                _queuedTargetId = boardMaker.EntityId;
                _queuedTargetTurn = turn;
                tag = "farm-hand-bounce";
                return idx;
            }
        }
        return -1;
    }

    private int ChooseWithScarceShield(V9MatchWorld world, out string tag)
    {
        var st = world.State;
        var me = st.Players[_seat];
        var foe = st.Players[1 - _seat];
        var legal = world.CurrentLegal;
        int combo = st.ReadCounter(_seat, st.Schema.Counter("combo"));
        long pressure = foe.Board.Sum(x => (long)Math.Max(0, x.Attack));
        int myLife = me.Leader.Life;
        bool isPureOtk = IsPureOtkComboDeck(world);
        bool dying = pressure >= myLife || myLife <= 6;
        bool realBoardThreat = foe.Board.Count > 0 &&
            (pressure >= 4 || foe.Board.Count >= 2 || foe.Board.Any(e => e.Attack >= 3) || myLife <= 14);
        bool underPressure = dying
            || (pressure >= 4 && pressure * 2 >= myLife)
            || (foe.Board.Count >= 2 && pressure >= 5)
            || (myLife <= 14 && pressure >= 3)
            || (!isPureOtk && foe.Board.Count > 0 && pressure >= 3);
        bool fullHand = me.Hand.Count >= st.Rules.MaxHandSize;

        int bouncesInHand = me.Hand.Count(IsBounceCard);
        int zeroCardsInHand = me.Hand.Count(h => st.EffectiveCost(h) == 0);
        int epTotal = st.ReadCounter(_seat, st.Schema.Counter("ep")) + st.ReadCounter(_seat, st.Schema.Counter("sep"));
        int sepLeft = st.ReadCounter(_seat, st.Schema.Counter("sep"));
        bool hasSuperEvoPpBounce = me.Hand.Any(h => h.Def != null && _kb.SuperEvoPpRecovery.ContainsKey(h.Def.CardId) && IsBounceCard(h));
        int turn = st.PlayerTurnNumber(_seat);
        bool hasStrikerInHand = me.Hand.Any(IsComboStriker);
        int oneCostFuelInHand = me.Hand.Count(h => st.EffectiveCost(h) == 1 && !IsComboStriker(h) && !IsBounceCard(h));
        bool lowBoardThreat = foe.Board.Count == 0 || pressure <= 2;
        int ppNow = st.ReadCounter(_seat, st.Schema.Counter("pp")) + me.BonusPp;

        bool IsShieldedAction(PlayerAction a, bool strict)
        {
            // Tempo-finisher decks (non-pure-OTK, e.g. Tempo Forest) must NOT be handcuffed on board control/evolves/bounces;
            // only shield combo striker on early turns before combo fuel is online.
            if (!isPureOtk)
            {
                if (a.Kind != PlayerActionKind.PlayCard || a.Subject == null) return false;
                if (IsComboStriker(a.Subject) && (turn <= 4 || (combo < 1 && !dying))) return true;
                if (strict && st.EffectiveCost(a.Subject) == 0 && !_kb.RemovalOnPlay.Contains(a.Subject.Def?.CardId ?? -1) && turn <= 4) return true;
                return false;
            }

            // Protect last SuperEvolve when holding a SuperEvo PP-recovery bounce (Carbuncle +3 PP!) ONLY when board is calm
            if (strict && a.Kind == PlayerActionKind.SuperEvolve &&
                hasSuperEvoPpBounce && sepLeft <= 1 && !realBoardThreat)
                return true;

            // Protect last evolve/super-evolve on T6+ ONLY when board is calm (never die to enemy threats holding unused EP!)
            if (strict && a.Kind is PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve &&
                epTotal <= 1 && turn >= 6 && !realBoardThreat)
                return true;

            // Save Extra PP for T7/T8 OTK turn when board is calm
            if (strict && a.Kind == PlayerActionKind.UseExtraPp && turn <= 7 && !underPressure)
                return true;

            // Don't randomly engage board bounce amulet (Staff) unless farm-bounce or lethal triggered above
            if (strict && a.Kind == PlayerActionKind.EngageAmulet && a.Subject?.Def != null &&
                Scale.EngageReturns.Contains(a.Subject.Def.CardId))
                return true;

            // Don't destroy a Makes>0 board amulet via EngageAmulet when we have bounce/Staff to farm it and aren't threatened
            if (strict && a.Kind == PlayerActionKind.EngageAmulet && a.Subject != null &&
                IsZeroMaker(a.Subject, out _) && !underPressure &&
                (bouncesInHand >= 1 || me.Board.Any(b => b.Def != null && Scale.EngageReturns.Contains(b.Def.CardId))))
                return true;

            if (a.Kind != PlayerActionKind.PlayCard || a.Subject == null) return false;
            var card = a.Subject;
            int cid = card.Def?.CardId ?? -1;
            int effCost = Math.Max(0, st.EffectiveCost(card));

            // Allow tactical removal (e.g. 0-cost Bayle 4/4 deal 4, Guidance bounce+deal 2) when facing real board threats,
            // while NEVER unshielding pure non-removal 0-cost combo fuel (like 0-cost restore 1 life)!
            bool isRemoval = _kb.RemovalOnPlay.Contains(cid);
            bool removesThreat = foe.Board.Count > 0 && isRemoval &&
                (underPressure || (realBoardThreat && (effCost > 0 || zeroCardsInHand >= 2 || pressure >= 5)));
            bool helpsSurvive = dying && (removesThreat || _kb.WardCards.Contains(cid) || (effCost > 0 && _kb.HealCards.Contains(cid)));

            // 1. Always shield non-removal 0-cost combo fuel; allow 0-cost board-clearing removal under real threat!
            if (effCost == 0 && !removesThreat) return true;

            // 2. Shield combo-scaling Storm finishers (破魔虫) outside lethal/setup
            if (IsComboStriker(card)) return true;

            // 3. Shield bounce cards while we have <= 1 copy (or <= 2 when board is calm); allow removal-bounce under board threat!
            if (strict && IsBounceCard(card) && !removesThreat && bouncesInHand <= (realBoardThreat ? 1 : 2)) return true;

            // 4. Shield 0-cost generators (磷光辉岩) if combo requirement isn't met yet (unless dying)
            if (strict && IsZeroMaker(card, out int needAt) && combo + 1 < needAt && !dying) return true;

            // 5. Shield self-discount cards (贝鲁) while still expensive (cost >= 3)!
            if (IsSelfDiscount(card) && effCost >= 3 && !helpsSurvive) return true;

            // 6. On T6+ when we already hold Roach and enemy board is quiet, keep up to 3 one-cost fuel cards for OTK!
            if (strict && turn >= 6 && hasStrikerInHand && lowBoardThreat && !fullHand &&
                effCost == 1 && oneCostFuelInHand <= 3 &&
                !_kb.DrawCards.Contains(cid) && !_kb.RecurringDrawAmulets.Contains(cid) && !_kb.CheapTokenGenerators.Contains(cid))
                return true;

            return false;
        }

        // First try strict shield; if fullHand and NO non-EndTurn play survives strict shield, relax to core shield!
        var safeIndices = new List<int>(legal.Count);
        var safeActions = new List<PlayerAction>(legal.Count);
        for (int i = 0; i < legal.Count; i++)
        {
            if (!IsShieldedAction(legal[i], strict: true))
            {
                safeIndices.Add(i);
                safeActions.Add(legal[i]);
            }
        }

        bool hasPlayableNonEnd = safeActions.Any(a => a.Kind != PlayerActionKind.EndTurn);
        if ((fullHand || (turn >= 7 && ppNow >= 5)) && !hasPlayableNonEnd)
        {
            safeIndices.Clear();
            safeActions.Clear();
            for (int i = 0; i < legal.Count; i++)
            {
                if (!IsShieldedAction(legal[i], strict: false))
                {
                    safeIndices.Add(i);
                    safeActions.Add(legal[i]);
                }
            }
        }

        if (safeActions.Count == 0)
        {
            tag = "base";
            return PickBase(world, legal, comboAxis: true);
        }

        int pickInSafe = PickBase(world, safeActions, comboAxis: true);
        int chosen = safeIndices[Math.Clamp(pickInSafe, 0, safeIndices.Count - 1)];
        if (safeActions.Count < legal.Count)
        {
            ShieldHits++;
            tag = "shielded-base";
        }
        else
        {
            tag = "base";
        }
        return chosen;
    }

    private int PickBase(V9MatchWorld world, List<PlayerAction> actions, bool comboAxis)
    {
        if (actions.Count <= 1) return 0;
        if (_beam != null)
            return _beam.ChooseActionIndex(world.Runner, actions, _seed + _stepCounter * 31);
        return PickAstTacticalAction(world, actions, comboAxis);
    }

    /// <summary>
    /// Fast, card-agnostic AST tactical scorer replacing naive `90 + effCost*10` greedy.
    /// Prioritizes recurring draw engines, card draw, board clearing/Rush trades (which also discount Bayle!),
    /// healing/ward under pressure, and token generation.
    /// </summary>
    private int PickAstTacticalAction(V9MatchWorld world, List<PlayerAction> legal, bool comboAxis)
    {
        var st = world.State;
        var me = st.Players[_seat];
        var foe = st.Players[1 - _seat];
        int foeLife = foe.Leader?.Life ?? 20;
        int myLife = me.Leader?.Life ?? 20;
        long enemyAtk = foe.Board.Sum(x => (long)Math.Max(0, x.Attack));
        bool needDraw = me.Hand.Count <= 6 || (comboAxis && !me.Hand.Any(IsComboStriker));
        bool hasSelfDiscountInHand = me.Hand.Any(h => IsSelfDiscount(h) && st.EffectiveCost(h) > 0);
        int sbPayoffsInHand = me.Hand.Count(h => h.Def != null && _kb.SpellboostPayoffs.Contains(h.Def.CardId));
        bool canEvoNow = world.Runner.Turns.CanEvolve(_seat);
        bool canSevoNow = world.Runner.Turns.CanSuperEvolve(_seat);
        var wardKw = st.Schema.Keyword("ward");

        bool isPureOtkMode = comboAxis && IsPureOtkComboDeck(world);
        int bestIdx = legal.Count - 1;
        int bestScore = int.MinValue;
        for (int i = 0; i < legal.Count; i++)
        {
            var a = legal[i];
            int sc = 0;
            switch (a.Kind)
            {
                case PlayerActionKind.Attack when a.Target == null || a.Target.Zone == ZoneRef.Leader:
                    // In pure OTK combo decks, prefer clearing dangerous enemy threats over chipping 1 dmg into Control Haven!
                    int atk = a.Subject?.Attack ?? 0;
                    if (atk >= foeLife) sc = 900;
                    else sc = (isPureOtkMode && enemyAtk >= 4 ? 70 : 112) + atk * 11;
                    break;

                case PlayerActionKind.Attack:
                    int myAtk = a.Subject?.Attack ?? 0;
                    int myHp = a.Subject?.Life ?? 0;
                    int tAtk = a.Target?.Attack ?? 0;
                    int tHp = a.Target?.Life ?? 99;
                    bool kills = myAtk >= tHp;
                    bool survives = myHp > tAtk;
                    bool isWard = a.Target != null && st.HasEffectiveKeyword(a.Target, wardKw);
                    sc = 95
                        + (isWard ? 35 : 0)
                        + (kills && survives ? 75 : kills ? 45 : 0)
                        + tAtk * 12
                        + (enemyAtk >= myLife / 2 ? 40 : 0)
                        // Trading off a 1/1 token when holding a self-discount card (like Bayle!) actively discounts it!
                        + (hasSelfDiscountInHand && myAtk <= 2 && !survives ? 35 : 0)
                        - (!survives ? myAtk * 4 : 0);
                    break;

                case PlayerActionKind.PlayCard:
                    var c = a.Subject;
                    int cid = c?.Def?.CardId ?? -1;
                    int eff = c != null ? Math.Max(0, st.EffectiveCost(c)) : 0;
                    int baseCost = c?.Def?.BaseCost ?? eff;
                    int curPpPlay = st.ReadCounter(_seat, st.Schema.Counter("pp")) + me.BonusPp;
                    int maxPpPlay = st.ReadCounter(_seat, st.Schema.Counter("max_pp"));
                    sc = 80 + eff * 6;
                    // Reward heavily discounted cards (e.g. 0-cost Flame Destroyer 8/6, 0-cost Kuon/Onion/Bayle!)
                    // instead of penalizing them for eff==0! (Refresh follows PP-refresh discipline below.)
                    if (!isPureOtkMode && !_kb.Catalog.Refresh.Contains(cid) && baseCost > eff)
                        sc += Math.Min(160, (baseCost - eff) * 18);
                    // Pure AST PP-Refresh discipline (e.g. Dimension Climb / 超越次元):
                    // Never play a PP-refresh card while still near full PP if other cards can be spent first!
                    // Once PP is spent down (or right after ReplaceDeck), play Refresh at top priority!
                    if (_kb.Catalog.Refresh.Contains(cid))
                    {
                        bool hasOtherPlay = legal.Any(x => x.Kind == PlayerActionKind.PlayCard && x.Subject != null &&
                            !_kb.Catalog.Refresh.Contains(x.Subject.Def?.CardId ?? -1) &&
                            st.EffectiveCost(x.Subject) <= curPpPlay - eff);
                        if (me.ReplacedDeckEpoch > 0) sc += 260;
                        else if (curPpPlay - eff >= 3 && hasOtherPlay) sc -= 280;
                        else if (eff <= 2 && curPpPlay <= Math.Max(3, maxPpPlay / 2)) sc += 220;
                    }
                    // Pure AST Deck-Replace discipline (e.g. Satan): play when we can chain Refresh right after or late game
                    if (_kb.Catalog.Replace.Contains(cid))
                    {
                        bool hasAffordableRefresh = me.Hand.Any(h => h.Def != null && _kb.Catalog.Refresh.Contains(h.Def.CardId) &&
                            st.EffectiveCost(h) + eff <= curPpPlay);
                        if (hasAffordableRefresh) sc += 300;
                        else if (enemyAtk >= myLife / 2) sc -= 140; // Don't commit 10-PP Replace while dying on board!
                    }
                    if (_kb.RecurringDrawAmulets.Contains(cid) || Scale.EngageReturns.Contains(cid))
                        sc += (me.Board.Count < 4 && me.Hand.Count <= 7 && !me.Board.Any(b => b.Def?.CardId == cid)) ? 165 : 20;
                    if (_kb.DrawCards.Contains(cid) && me.Hand.Count <= 7)
                        sc += (needDraw ? 115 : 45) + (sbPayoffsInHand > 0 ? 40 : 0);
                    if (_kb.BoardSummonValue.TryGetValue(cid, out int bsv) && me.Board.Count < st.Rules.MaxBoardSize)
                        sc += Math.Min(140, bsv * 6) + (enemyAtk >= 4 ? 35 : 0);
                    if (_kb.CrestOnPlayCards.Contains(cid))
                        sc += 125;
                    if (canSevoNow && _kb.SuperEvolveEffectValue.TryGetValue(cid, out int sevPlay))
                        sc += Math.Min(120, sevPlay);
                    else if (canEvoNow && _kb.EvolveEffectValue.TryGetValue(cid, out int evPlay))
                        sc += Math.Min(110, evPlay);
                    if (sbPayoffsInHand > 0 && _kb.SpellboostProducers.Contains(cid) && !_kb.Catalog.Refresh.Contains(cid))
                    {
                        // Boost spells/spellboost-fanfare followers; sequence cheap draw first, don't waste pure removal on empty board!
                        if (_kb.RemovalOnPlay.Contains(cid) && foe.Board.Count == 0 && !_kb.DrawCards.Contains(cid) && bsv == 0)
                            sc -= 70;
                        else
                            sc += Math.Min(55, sbPayoffsInHand * 16);
                    }
                    if (_kb.RemovalOnPlay.Contains(cid) && foe.Board.Count > 0)
                        sc += 95 + (int)Math.Min(75, enemyAtk * 8);
                    if (_kb.HealCards.Contains(cid) && myLife <= 15)
                        sc += (20 - myLife) * 9;
                    if (_kb.WardCards.Contains(cid) && enemyAtk >= 4)
                        sc += 55 + (myLife <= 10 ? 45 : 0);
                    if (_kb.CheapTokenGenerators.Contains(cid) && me.Hand.Count <= 7)
                        sc += 65;
                    // Prefer playing 1/1 Rush tokens when enemy has followers to trade & discount Bayle!
                    if (c?.Def?.InnateKeywords?.Any(k => k.Name.Equals("rush", StringComparison.OrdinalIgnoreCase)) == true && foe.Board.Count > 0)
                        sc += 55 + (hasSelfDiscountInHand ? 35 : 0);
                    break;

                case PlayerActionKind.SuperEvolve:
                    int seCid = a.Subject?.Def?.CardId ?? -1;
                    int seBonus = !comboAxis
                        ? _kb.SuperEvolveEffectValue.GetValueOrDefault(seCid) + (_kb.SuperEvoPpRecovery.GetValueOrDefault(seCid) * 25)
                        : (_kb.SuperEvoPpRecovery.ContainsKey(seCid) ? -40 : _kb.SuperEvolveEffectValue.GetValueOrDefault(seCid));
                    sc = 115 + seBonus + (foe.Board.Count > 0 ? 45 : 0) + (a.Subject?.Attack ?? 0) * 3;
                    break;
                case PlayerActionKind.Evolve:
                    int evCid = a.Subject?.Def?.CardId ?? -1;
                    int evBonus = !comboAxis
                        ? _kb.EvolveEffectValue.GetValueOrDefault(evCid) + (_kb.EvoPpRecovery.GetValueOrDefault(evCid) * 25)
                        : _kb.EvolveEffectValue.GetValueOrDefault(evCid);
                    sc = 110 + evBonus + (foe.Board.Count > 0 ? 40 : 0) + (a.Subject?.Attack ?? 0) * 3;
                    break;
                case PlayerActionKind.EngageAmulet:
                    sc = 75;
                    break;
                case PlayerActionKind.FuseCards:
                    sc = me.Hand.Count >= 4 ? 60 + (a.Materials?.Count ?? 0) * 2 : 15;
                    break;
                case PlayerActionKind.UseExtraPp:
                    // Spend Extra PP early when it unlocks a high-impact board-swing / evolve / removal card
                    // (e.g. going 2nd T4 ExtraPP -> 5-cost Anne&Grea, or T6 ExtraPP -> 7-cost Kuon!)
                    int curPp = st.ReadCounter(_seat, st.Schema.Counter("pp")) + me.BonusPp;
                    var unlockedCards = me.Hand.Where(h => st.EffectiveCost(h) == curPp + 1 && !IsComboStriker(h) && !IsSelfDiscount(h) &&
                        (h.Def == null || !_kb.Catalog.Refresh.Contains(h.Def.CardId))).ToList();
                    bool unlocksBigSwing = !isPureOtkMode && unlockedCards.Any(h => h.Def != null &&
                        (_kb.BoardSummonValue.GetValueOrDefault(h.Def.CardId) >= 8 ||
                         (canEvoNow && _kb.EvolveEffectValue.GetValueOrDefault(h.Def.CardId) >= 40) ||
                         (canSevoNow && _kb.SuperEvolveEffectValue.GetValueOrDefault(h.Def.CardId) >= 40) ||
                         (foe.Board.Count >= 2 && _kb.RemovalOnPlay.Contains(h.Def.CardId) && h.Def.BaseCost >= 4)));
                    sc = unlocksBigSwing ? 310 : (unlockedCards.Count > 0 && curPp <= 3 ? 45 : -5);
                    break;
                case PlayerActionKind.EndTurn:
                    sc = 0;
                    break;
                default:
                    sc = 10;
                    break;
            }
            if (sc > bestScore) { bestScore = sc; bestIdx = i; }
        }
        return bestIdx;
    }
}
