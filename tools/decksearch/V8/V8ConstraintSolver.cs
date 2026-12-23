using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Backward-Forward Partial-Order Synthesizer & Constraint Solver
// (Sections 3.2, 3.3, 3.4 of V8 Architecture)
//
// 1. Offline Parameterized Fragment Cache (keyed by RulesHash + DeckSignature):
//    - Starts from both sides' terminal conditions (Winner()).
//    - Structural fair-share round-robin across terminal modes, dependency
//      depths, and rule branches (short direct-attack lines cannot starve
//      multi-step combo/resource/token/fusion lines).
//    - Most-Constrained-Variable (MCV) backward regression + cycle unrolling
//      (1x/2x/3x with symbolic inequalities like `a*k + b >= H`).
//    - Equivalence-safe memoization (never assumes "more cards dominates fewer").
//
// 2. Online Binding & Real-Engine Counterexample Refinement:
//    - Forward-binds cached fragments from actor info-set I, keeping multiple
//      non-substitutable candidates (distinct win mode / resource profile).
//    - Replays concrete candidate prefixes in cloned MatchRunner to verify
//      legality and extract concrete counterexample constraints.
//
// 3. Cold-Start Conditional Practice Generator (Section 3.4):
//    - When no natural prefix matches a fragment, synthesizes a legal starting
//      hand/event world adhering to deck copy counts, hand cap, and turn order,
//      strictly tagged ConditionalPractice (isolated from Selector training).
// ============================================================================

public sealed record V8Goal(
    V8WinMode WinMode,
    V8EffectChannel TargetChannel,
    string RequiredResourceKey,
    int TargetMagnitude,
    int Depth);

public sealed class V8FragmentCache
{
    public string RulesHash { get; init; } = "";
    public string DeckSignature { get; init; } = "";
    public List<V8PolicyGraph> Fragments { get; init; } = new();
    public Dictionary<V8WinMode, int> CountByMode { get; init; } = new();
    public Dictionary<int, int> CountByDepth { get; init; } = new();
}

public sealed record V8BindingResult(
    V8PolicyGraph Plan,
    bool IsVerifiedExecutable,
    bool IsConditionalPractice,
    List<string> FeasibleProviderIds,
    List<string> ConflictReasons);

public sealed partial class V8ConstraintSolver
{
    private readonly V8RuleIndex _index;
    private readonly int _maxDepth;
    private readonly int _maxFragmentsPerMode;

    public V8ConstraintSolver(V8RuleIndex index, int maxDepth = 4, int maxFragmentsPerMode = 12)
    {
        _index = index ?? throw new ArgumentNullException(nameof(index));
        _maxDepth = Math.Clamp(maxDepth, 1, 6);
        _maxFragmentsPerMode = Math.Clamp(maxFragmentsPerMode, 2, 64);
    }

    /// <summary>
    /// Builds the offline parameterized fragment cache via structural fair-share
    /// round-robin across terminal modes and dependency depths.
    /// </summary>
    public V8FragmentCache BuildOfflineFragmentCache(string deckSignature = "full_pool")
    {
        var terminalModes = new (V8WinMode Mode, V8EffectChannel Channel, int Magnitude)[]
        {
            (V8WinMode.ComboBurstLethal, V8EffectChannel.EnemyLeaderDamage, _index.InitialLeaderLife),
            (V8WinMode.DirectAbilityLethal, V8EffectChannel.EnemyLeaderDamage, _index.InitialLeaderLife),
            (V8WinMode.CombatLethal, V8EffectChannel.BoardPresenceAttack, _index.InitialLeaderLife),
            (V8WinMode.DeckOutOpponent, V8EffectChannel.ForceOpponentDraw, 1),
            (V8WinMode.VictoryCardDraw, V8EffectChannel.VictoryCardMark, 1),
            (V8WinMode.EffectWinMatch, V8EffectChannel.DirectWinMatch, 1),
            (V8WinMode.SurvivalDefense, V8EffectChannel.OwnLeaderHeal, 6),
            (V8WinMode.ResourceSetup, V8EffectChannel.FuseTransform, 1),
        };

        // Round-robin queues per mode so short lines cannot starve deeper combo/resource lines.
        var fragments = new List<V8PolicyGraph>();
        var seenStructuralHashes = new HashSet<string>(StringComparer.Ordinal);
        var countByMode = new Dictionary<V8WinMode, int>();
        var countByDepth = new Dictionary<int, int>();

        var modeGenerators = new Dictionary<V8WinMode, IEnumerator<V8PolicyGraph>>();
        foreach (var (mode, ch, mag) in terminalModes)
        {
            countByMode[mode] = 0;
            modeGenerators[mode] = EnumerateModeFragments(mode, ch, mag).GetEnumerator();
        }

        bool anyProgress = true;
        while (anyProgress)
        {
            anyProgress = false;
            foreach (var (mode, _, _) in terminalModes)
            {
                if (countByMode[mode] >= _maxFragmentsPerMode) continue;
                var gen = modeGenerators[mode];
                while (gen.MoveNext())
                {
                    var candidate = gen.Current;
                    string sh = candidate.ComputeStructuralHash();
                    if (!seenStructuralHashes.Add(sh)) continue;

                    candidate.PlanId = $"frag_{mode.ToString().ToLowerInvariant()}_d{candidate.DependencyDepth}_{sh[..8]}";
                    fragments.Add(candidate);
                    countByMode[mode]++;
                    countByDepth[candidate.DependencyDepth] = countByDepth.GetValueOrDefault(candidate.DependencyDepth) + 1;
                    anyProgress = true;
                    break; // Fair-share: 1 fragment per mode per round-robin pass.
                }
            }
        }

        foreach (var g in modeGenerators.Values) g.Dispose();

        return new V8FragmentCache
        {
            RulesHash = _index.RulesHash,
            DeckSignature = deckSignature,
            Fragments = fragments,
            CountByMode = countByMode,
            CountByDepth = countByDepth,
        };
    }

    private IEnumerable<V8PolicyGraph> EnumerateModeFragments(V8WinMode mode, V8EffectChannel primaryChannel, int targetMag)
    {
        var providers = _index.ProvidersFor(primaryChannel);
        if (providers.Count == 0 && mode == V8WinMode.SurvivalDefense)
            providers = _index.ProvidersFor(V8EffectChannel.DamageShieldOrWard);
        if (providers.Count == 0 && mode == V8WinMode.ResourceSetup)
            providers = _index.ProvidersFor(V8EffectChannel.SpawnTokenOrCopy);
        if (providers.Count == 0) yield break;

        // Sort deterministically by AST properties (ID-permutation invariant!).
        var ordered = providers
            .OrderByDescending(op => mode == V8WinMode.ComboBurstLethal ? (op.HasScalingExpr || op.IsLoopable ? 1 : 0) : 0)
            .ThenByDescending(op => op.StaticNumericMagnitude)
            .ThenBy(op => op.BaseCost)
            .ThenBy(op => op.AstSignature, StringComparer.Ordinal)
            .ToList();

        foreach (var primary in ordered)
        {
            // Skip pure core attack in ComboBurstLethal unless paired with scaling/loop enablers.
            if (mode == V8WinMode.ComboBurstLethal && primary.IsCoreAction) continue;
            if (mode == V8WinMode.DirectAbilityLethal && primary.IsCoreAction) continue;

            // Depth 1: direct terminal operator fragment (with cycle unrolling 1x..3x if loopable).
            int maxLoops = primary.IsLoopable && targetMag > Math.Max(1, primary.StaticNumericMagnitude) ? 3 : 1;
            for (int loopK = 1; loopK <= maxLoops; loopK++)
            {
                if (loopK > 1 && mode != V8WinMode.ComboBurstLethal && !primary.HasScalingExpr) continue;
                var basePlan = BuildSingleOrLoopedFragment(mode, primary, loopK, targetMag);
                if (basePlan != null)
                    yield return basePlan;
            }

            // Regress actual read/write links (not a fixed list of two/three-step recipes).
            // Interleave depths to leave room for other terminal providers.
            foreach (var route in RegressRoutes(mode, primary, targetMag))
                yield return route;
        }
    }

    private List<(V8ResourceTag Need, List<V8RuleOp> Providers)> SelectMostConstrainedNeeds(V8RuleOp op)
    {
        var needs = new List<(V8ResourceTag, List<V8RuleOp>)>();
        var allNeeds = op.Reads.Concat(op.Consumes).Distinct().ToList();
        foreach (var tag in allNeeds)
        {
            if (tag.Key is "hand_card" or "board_slot" or "follower_attack_quota" or "turn_boundary_reset")
                continue;
            string rk = $"{tag.Kind}:{tag.Key}:{tag.Scope}";
            var providers = _index.ProvidersForResource(rk)
                .Where(p => p.OpId != op.OpId || op.IsLoopable)
                .OrderBy(p => p.BaseCost)
                .ThenBy(p => p.AstSignature, StringComparer.Ordinal)
                .ToList();
            if (providers.Count > 0)
                needs.Add((tag, providers));
        }

        // Most-Constrained-Variable (MCV): fewest providers first!
        needs.Sort((a, b) =>
        {
            int cmp = a.Item2.Count.CompareTo(b.Item2.Count);
            if (cmp != 0) return cmp;
            return StringComparer.Ordinal.Compare(a.Item1.Key, b.Item1.Key);
        });
        return needs;
    }

    internal IEnumerable<V8PolicyGraph> BacktrackTemplates()
    {
        // Include every legal subject in the deck closure, not just the first
        // few terminal fragments admitted to the per-mode shortlist.
        foreach (var op in _index.Operators.Where(x => x.ActionKind == PlayerActionKind.PlayCard))
        {
            var g = BuildSingleOrLoopedFragment(V8WinMode.ResourceSetup, op, 1, 1);
            g.PlanId = "entry_" + g.ComputeStructuralHash();
            yield return g;
        }
    }

    private V8PolicyGraph BuildSingleOrLoopedFragment(V8WinMode mode, V8RuleOp primary, int loopK, int targetMag)
    {
        int totalPp = primary.BaseCost * loopK;
        // A printed price is not proof of impossibility (discounts, refresh, variants).
        if (loopK > 1 && primary.ActionKind == PlayerActionKind.EndTurn) return null;

        int unitGain = Math.Max(1, primary.StaticNumericMagnitude);
        string symIneq = primary.HasScalingExpr
            ? $"sum_{primary.ScalingCounterKey}(k={loopK}) + {unitGain * loopK} >= {targetMag}"
            : $"{unitGain}*{loopK} >= {targetMag}";

        var plan = new V8PolicyGraph
        {
            RulesHash = _index.RulesHash,
            WinMode = mode,
            DependencyDepth = loopK > 1 ? 2 : 1,
            RequiredTurns = 1,
            RequiredPpTotal = totalPp,
            SymbolicInequality = symIneq,
            FallbackMode = V8FallbackMode.FrozenPolicy,
        };

        var root = new V8PolicyNode
        {
            NodeId = 0,
            Kind = V8NodeKind.Root,
            OperatorId = "root",
            OperatorAstSignature = "ROOT",
        };
        var step = new V8PolicyNode
        {
            NodeId = 1,
            Kind = loopK > 1 ? V8NodeKind.LoopUnroll : V8NodeKind.ActionStep,
            OperatorId = primary.OpId,
            OperatorAstSignature = primary.AstSignature,
            ActionKind = primary.ActionKind,
            TargetCardId = primary.CardId,
            LoopCount = loopK,
            EstimatedPpCost = totalPp,
            EstimatedBoardDelta = primary.CardKind == KernelV3.Ast.CardKind.Follower ? 1 : 0,
            EstimatedProgress = unitGain * loopK,
            TurnOffset = 0,
            SymbolicExpr = symIneq,
            Guards = BuildObservableGuardsFor(primary, primary.BaseCost),
        };
        var goal = new V8PolicyNode
        {
            NodeId = 2,
            Kind = V8NodeKind.TerminalGoal,
            OperatorId = $"goal:{mode}",
            OperatorAstSignature = $"GOAL:{mode}",
        };

        plan.Nodes.Add(root);
        plan.Nodes.Add(step);
        plan.Nodes.Add(goal);
        plan.OrderEdges.Add(new V8PartialOrderEdge { FromNodeId = 0, ToNodeId = 1, Kind = V8OrderKind.MustPrecede });
        plan.OrderEdges.Add(new V8PartialOrderEdge { FromNodeId = 1, ToNodeId = 2, Kind = V8OrderKind.MustPrecede });

        // Observation branch for failure/replan
        plan.ObsBranches.Add(new V8ObsBranch
        {
            FromNodeId = 1,
            ToNodeId = 2,
            ObservationKind = "post_action_state",
            Condition = new V8InfoGuard { Op = V8GuardOp.Always },
            IsFallbackBranch = false,
        });

        return plan;
    }

    private static List<V8InfoGuard> BuildObservableGuardsFor(V8RuleOp op, int ppCost)
    {
        var guards = new List<V8InfoGuard>();
        if (ppCost > 0)
        {
            guards.Add(new V8InfoGuard
            {
                Op = V8GuardOp.CounterGe,
                Scope = ZoneScope.Self,
                CounterName = "pp",
                Threshold = ppCost,
            });
        }
        if (op.ActionKind == PlayerActionKind.Attack && op.WriteChannels.Contains(V8EffectChannel.EnemyLeaderDamage))
        {
            guards.Add(new V8InfoGuard
            {
                Op = V8GuardOp.NotBlockedByWard,
                Scope = ZoneScope.Opponent,
                Zone = ZoneRef.Board,
            });
        }
        return guards;
    }

    /// <summary>
    /// Online binding & real-engine counterexample refinement (Section 3.3):
    /// Given actor info-set I (observable hand/board/counters/legal actions),
    /// binds cached fragments into concrete non-substitutable candidate plans
    /// and verifies their first step against a cloned MatchRunner.
    /// </summary>
    public List<V8BindingResult> BindCandidatesOnline(
        MatchRunner runner,
        int actor,
        V8FragmentCache cache,
        int maxCandidates = 4,
        bool replayFirstAction = true)
    {
        var state = runner.State;
        var own = state.Players[actor];
        var legal = Arena.LegalActions(runner);
        int availPp = state.ReadCounter(actor, state.Schema.Counter("pp")) + own.BonusPp;

        var results = new List<V8BindingResult>();
        var chosenModes = new HashSet<string>(StringComparer.Ordinal);

        // Score and bind fragments using strictly actor-observable hand/board entities.
        var proposals = cache.Fragments.Count > 1
            ? RegressVisibleSources(state, actor).Concat(cache.Fragments)
            : cache.Fragments;
        foreach (var frag in proposals)
        {
            if (results.Count >= Math.Max(8, maxCandidates * 4)) break;
            var actionNodes = frag.Nodes.Where(n => n.Kind is V8NodeKind.ActionStep or V8NodeKind.LoopUnroll).ToList();
            if (actionNodes.Count == 0) continue;

            var firstNode = actionNodes[0];
            var matchedAction = FindMatchingLegalAction(firstNode, legal);
            if (matchedAction == null) continue;

            // Keep non-substitutable diversity across WinMode + first-action operator.
            string diversityKey = $"{frag.ComputeStructuralHash()}:{V8PlanExecutor.FormatActionKey(matchedAction)}";
            if (!chosenModes.Add(diversityKey)) continue;

            var boundPlan = frag.CloneWithNewBindings($"{frag.PlanId}_b{results.Count}");
            var conflicts = new List<string>();
            var feasibleProviders = new List<string>();

            // Bind concrete EntityId + EntrySerial from actor's observable zones.
            for (int i = 0; i < boundPlan.Nodes.Count; i++)
            {
                var node = boundPlan.Nodes[i];
                if (node.NodeId == firstNode.NodeId)
                {
                    if (matchedAction.Subject != null)
                    {
                        node.Bindings.Add(new V8EntityBinding
                        {
                            Slot = "subject",
                            EntityId = matchedAction.Subject.EntityId,
                            EntrySerial = matchedAction.Subject.EntrySerial,
                            CardId = matchedAction.Subject.Def?.CardId ?? -1,
                            Zone = matchedAction.Subject.Zone,
                            EffectiveCost = state.EffectiveCost(matchedAction.Subject),
                        });
                    }
                    if (matchedAction.Target != null)
                    {
                        node.Bindings.Add(new V8EntityBinding
                        {
                            Slot = "target",
                            EntityId = matchedAction.Target.EntityId,
                            EntrySerial = matchedAction.Target.EntrySerial,
                            CardId = matchedAction.Target.Def?.CardId ?? -1,
                            Zone = matchedAction.Target.Zone,
                            EffectiveCost = 0,
                        });
                    }
                    if (matchedAction.Materials != null)
                    {
                        foreach (var mat in matchedAction.Materials)
                        {
                            node.Bindings.Add(new V8EntityBinding
                            {
                                Slot = "material",
                                EntityId = mat.EntityId,
                                EntrySerial = mat.EntrySerial,
                                CardId = mat.Def?.CardId ?? -1,
                                Zone = mat.Zone,
                                EffectiveCost = state.EffectiveCost(mat),
                            });
                        }
                    }
                    // Use the engine's actual effective cost, not stale printed mana.
                    if (matchedAction.Kind == PlayerActionKind.PlayCard)
                        node.Guards.RemoveAll(g => g.CounterName == "pp");
                    feasibleProviders.Add(node.OperatorId);
                }
            }

            if (!BindRemainingVisible(boundPlan, matchedAction, state, actor)) continue;
            // Real-engine check verifies a legal first step, never the whole plan.
            bool verified = replayFirstAction && VerifyStepInClonedEngine(runner, matchedAction, availPp, conflicts);
            if (conflicts.Count > 0)
                boundPlan.CounterexampleConstraints.AddRange(conflicts);

            results.Add(new V8BindingResult(
                Plan: boundPlan,
                IsVerifiedExecutable: verified,
                IsConditionalPractice: false,
                FeasibleProviderIds: feasibleProviders,
                ConflictReasons: conflicts));
        }

        // Retain independent forward plans even if the reverse pool is saturated.
        var forward = BuildObservableAlternatives(legal, state, actor, maxCandidates);
        var pool = new List<V8BindingResult>();
        foreach (var f in forward)
        {
            bool verified = replayFirstAction && VerifyStepInClonedEngine(runner, f.Action, availPp, f.Conflicts);
            pool.Add(new(f.Plan, verified, false, new() { f.Plan.Nodes[1].OperatorId }, f.Conflicts));
        }
        var verifiedReverse = results.Where(x => !replayFirstAction || x.IsVerifiedExecutable).ToList();
        var verifiedForward = pool.Where(x => !replayFirstAction || x.IsVerifiedExecutable).ToList();
        var ordered = new List<V8BindingResult>();
        // Round-robin by distinct exact openings, then by origin; never four passes.
        string Key(V8BindingResult x) => OpeningKey(x.Plan, legal);
        foreach (var f in verifiedForward)
            if (!ordered.Any(x => Key(x) == Key(f))) ordered.Add(f);
        var reverse = verifiedReverse.OrderByDescending(x => x.Plan.PlanId.StartsWith("ast_visible_", StringComparison.Ordinal))
            .ThenByDescending(x => x.Plan.DependencyDepth > 1)
            .ThenByDescending(x => x.Plan.DependencyDepth).ToList();
        var chosen = new List<V8BindingResult>();
        if (reverse.Count > 0 && maxCandidates > 2) chosen.Add(reverse[0]);
        foreach (var x in ordered.Concat(reverse))
            if (!chosen.Any(y => Key(y) == Key(x))) chosen.Add(x);
        foreach (var x in ordered.Concat(reverse))
            if (!chosen.Contains(x)) chosen.Add(x);
        // A caller supplying a single requested fragment is the conditional binder.
        if (cache.Fragments.Count == 1 && reverse.Count > 0)
            chosen = reverse.Concat(chosen).Distinct().ToList();
        return chosen.Take(maxCandidates).ToList();
    }

    /// <summary>
    /// Cold-start conditional practice generator (Section 3.4):
    /// Synthesizes a legal starting hand consistent with deck copy limits and hand cap
    /// that satisfies a fragment's initial card requirement. Always tagged
    /// IsConditionalPractice = true so Selector training strictly excludes it.
    /// </summary>
    public bool TrySynthesizeConditionalStart(
        V8PolicyGraph fragment,
        ConstructedDeck ownDeck,
        Random rng,
        out List<int> synthesizedHandCardIds)
    {
        synthesizedHandCardIds = new List<int>();
        var deckCopies = ownDeck.Cards.ToDictionary(c => c.cardId, c => c.count);

        foreach (var node in fragment.Nodes.Where(n => n.TargetCardId > 0 && n.ActionKind == PlayerActionKind.PlayCard))
        {
            int copies = Math.Max(1, node.LoopCount);
            if (!deckCopies.TryGetValue(node.TargetCardId, out int rem) ||
                rem < copies || synthesizedHandCardIds.Count + copies > 4) return false;
            synthesizedHandCardIds.AddRange(Enumerable.Repeat(node.TargetCardId, copies));
            deckCopies[node.TargetCardId] -= copies;
        }
        if (synthesizedHandCardIds.Count == 0) return false;

        // Fill remaining opening hand slots (up to 4) uniformly from remaining legal deck copies.
        var remainingPool = new List<int>();
        foreach (var (cid, cnt) in deckCopies)
            for (int i = 0; i < cnt; i++)
                remainingPool.Add(cid);

        while (synthesizedHandCardIds.Count < 4 && remainingPool.Count > 0)
        {
            int pick = rng.Next(remainingPool.Count);
            synthesizedHandCardIds.Add(remainingPool[pick]);
            remainingPool.RemoveAt(pick);
        }
        return true;
    }

    /// <summary>
    /// Materializes a REAL legal synthetic MatchRunner state (P0-05) from a base natural state
    /// by pulling required cards from the actor's OWN remaining deck into the actor's hand
    /// (preserving deck copy limits and hand-size cap <= 9, never duplicating cards).
    /// Returns false with explicit `failReason` if a legal synthetic state cannot be constructed.
    /// </summary>
    public bool TryMaterializeConditionalState(
        MatchRunner baseRunner,
        int actor,
        V8PolicyGraph fragment,
        ConstructedDeck ownDeck,
        Random rng,
        out MatchRunner synthRunner,
        out List<int> materializedHandIds,
        out string failReason)
    {
        synthRunner = null;
        materializedHandIds = new List<int>();
        failReason = "";

        if (baseRunner == null || baseRunner.Phase != MatchPhase.Playing || baseRunner.IsWaitingForInput)
        {
            failReason = "base_runner_not_idle_playing";
            return false;
        }

        if (!TrySynthesizeConditionalStart(fragment, ownDeck, rng, out var targetHandIds))
        {
            failReason = "fragment_cards_not_in_deck";
            return false;
        }

        var clonedState = baseRunner.State.CloneFastExact(rng.Next(1, int.MaxValue));
        var own = clonedState.Players[actor];
        // Combine actor's own hand + deck (strictly preserving exact owned card instances & copy counts!).
        var ownedPool = new List<RuntimeEntity>(own.Hand.Count + own.Deck.Count);
        ownedPool.AddRange(own.Hand);
        ownedPool.AddRange(own.Deck);

        var newHand = new List<RuntimeEntity>();
        var used = new HashSet<int>();

        foreach (int cid in targetHandIds)
        {
            if (newHand.Count >= 9)
            {
                failReason = "required_cards_exceed_hand_cap_9";
                return false;
            }
            var match = ownedPool.FirstOrDefault(e => !used.Contains(e.EntityId) && e.Def?.CardId == cid);
            if (match == null)
            {
                // Strict premise enforcement (P0-05): never silently skip missing required cards!
                failReason = $"required_card_missing_from_hand_or_deck:{cid}";
                return false;
            }
            used.Add(match.EntityId);
            match.Zone = ZoneRef.Hand;
            newHand.Add(match);
        }

        if (newHand.Count == 0)
        {
            failReason = "no_required_cards_available_in_hand_or_deck";
            return false;
        }

        // Preserve remaining unused cards in deck (respecting exact copy count invariant).
        own.Hand.Clear();
        own.Hand.AddRange(newHand);
        own.Deck.Clear();
        foreach (var e in ownedPool)
        {
            if (!used.Contains(e.EntityId))
            {
                e.Zone = ZoneRef.Deck;
                own.Deck.Add(e);
            }
        }

        var candidateRunner = MatchRunner.AttachPlaying(clonedState, baseRunner);
        var legal = Arena.LegalActions(candidateRunner);
        if (legal.Count == 0)
        {
            failReason = "synthetic_state_no_legal_actions";
            return false;
        }

        synthRunner = candidateRunner;
        materializedHandIds = own.Hand.Select(e => e.Def?.CardId ?? -1).ToList();
        return true;
    }

    /// <summary>
    /// True Trajectory-Only Candidate Proposal Ablation (P1-01):
    /// Runs seeded short rollouts from cloned root states, records the ACTUAL observed
    /// multi-step action sequences (with rollout ID and step numbers), and builds
    /// multi-step candidate V8PolicyGraphs directly from those observed trajectories
    /// without invoking backward rule synthesis.
    /// </summary>
    public List<V8BindingResult> ProposeCandidatesFromTrajectoriesOnly(
        MatchRunner rootRunner,
        int actor,
        V8PlanExecutor executor,
        Random rng,
        int maxCandidates = 4)
    {
        var results = new List<V8BindingResult>();
        var legal = Arena.LegalActions(rootRunner);
        if (legal.Count == 0) return results;

        var seenSeqKeys = new HashSet<string>(StringComparer.Ordinal);
        int probes = Math.Max(maxCandidates * 2, Math.Min(legal.Count, 8));
        var fallbackCtrl = new V8NeutralController();

        for (int p = 0; p < probes && results.Count < maxCandidates; p++)
        {
            int rolloutSeed = rng.Next(1, int.MaxValue);
            var rollRng = new Random(rolloutSeed);
            // The trajectory control only materializes the visible first action.
            // Later actions are converted to symbolic kinds, never future identities.
            var (mr, _, _) = V8PairedEvaluator.SampleUnseenFutureWorld(rootRunner, actor, rolloutSeed);
            var st = mr.State;

            var observedSteps = new List<(int StepIdx, PlayerAction Act, int EffCost, int Turn, V8PolicyNode First)>();
            int t0 = st.PlayerTurnNumber(actor);
            for (int step = 0; step < 12 && mr.Phase == MatchPhase.Playing && observedSteps.Count < 3; step++)
            {
                int safety = 0;
                while (mr.PendingChoice is { } prompt && ++safety < 32)
                    if (!V8PromptMenu.Submit(mr, prompt, fallbackCtrl.ChoosePendingChoice(mr, prompt, rollRng))) break;
                if (mr.PendingChoice != null) break;
                if (mr.Phase != MatchPhase.Playing) break;

                var mrLegal = Arena.LegalActions(mr);
                if (mrLegal.Count == 0) break;

                int pick;
                if (mr.ActivePlayer == actor && observedSteps.Count == 0)
                    pick = p < mrLegal.Count ? p : rollRng.Next(mrLegal.Count);
                else
                    pick = fallbackCtrl.ChooseActionIndex(mr, mrLegal, rollRng);

                var act = mrLegal[pick];
                if (mr.ActivePlayer == actor)
                {
                    int effCost = act.Kind == PlayerActionKind.PlayCard && act.Subject != null
                        ? mr.State.EffectiveCost(act.Subject)
                        : 0;
                    var first = observedSteps.Count == 0 ? BoundAction(act, mr.State, 1, 0) : null;
                    observedSteps.Add((step, act, effCost, mr.State.PlayerTurnNumber(actor) - t0, first));
                }
                if (!mr.Execute(act)) break;
            }

            if (observedSteps.Count < 2) continue;
            string seqKey = string.Join(" -> ", observedSteps.Select(s => V8PlanExecutor.FormatActionKey(s.Act)));
            if (!seenSeqKeys.Add(seqKey)) continue;

            var nodes = new List<V8PolicyNode>
            {
                new() { NodeId = 0, Kind = V8NodeKind.Root, OperatorId = "root", OperatorAstSignature = "ROOT" },
            };
            var edges = new List<V8PartialOrderEdge>();
            int totalPp = 0;
            for (int i = 0; i < observedSteps.Count; i++)
            {
                var (stepIdx, act, effCost, turn, first) = observedSteps[i];
                totalPp += i == 0 ? effCost : 0;
                int nid = i + 1;
                nodes.Add(first ?? new V8PolicyNode
                {
                    NodeId = nid, Kind = V8NodeKind.ActionStep,
                    OperatorId = $"legal:{act.Kind}", OperatorAstSignature = $"TRAJ:{act.Kind}",
                    ActionKind = act.Kind, TurnOffset = turn,
                });
                edges.Add(new V8PartialOrderEdge
                {
                    FromNodeId = nid - 1,
                    ToNodeId = nid,
                    Kind = i == 0 ? V8OrderKind.MustPrecede : turn > observedSteps[i - 1].Turn
                        ? V8OrderKind.CrossTurnPreserve : V8OrderKind.SameTurn,
                });
            }

            var trajPlan = new V8PolicyGraph
            {
                PlanId = $"traj_rollout_{p}_steps_{observedSteps.Count}",
                RulesHash = _index.RulesHash,
                WinMode = V8WinMode.ResourceSetup,
                DependencyDepth = observedSteps.Count,
                RequiredTurns = observedSteps[^1].Turn + 1,
                RequiredPpTotal = totalPp,
                Nodes = nodes,
                OrderEdges = edges,
            };

            var conflicts = new List<string>();
            int availPp = rootRunner.State.ReadCounter(actor, rootRunner.State.Schema.Counter("pp")) + rootRunner.State.Players[actor].BonusPp;
            int opening = V8PlanExecutor.FindAllMatchingActionIndices(nodes[1], legal).FirstOrDefault(-1);
            bool verified = opening >= 0 && VerifyStepInClonedEngine(rootRunner, legal[opening], availPp, conflicts);
            results.Add(new V8BindingResult(
                Plan: trajPlan,
                IsVerifiedExecutable: verified,
                IsConditionalPractice: false,
                FeasibleProviderIds: nodes.Skip(1).Select(n => n.OperatorId).Distinct().ToList(),
                ConflictReasons: conflicts));
        }
        return results;
    }

    internal V8BindingResult BindPrepared(MatchRunner runner, V8PolicyGraph graph, PlayerAction first, bool verify)
    {
        int seat = runner.ActivePlayer;
        var s = runner.State;
        if (graph.RulesHash != _index.RulesHash || !BindRemainingVisible(graph, first, s, seat)) return null;
        var conflicts = new List<string>();
        if (verify && !VerifyStepInClonedEngine(runner, first,
            s.ReadCounter(seat, s.Schema.Counter("pp")) + s.Players[seat].BonusPp, conflicts)) return null;
        return new(graph, verify, false, new() { graph.Nodes[1].OperatorId }, conflicts);
    }

    internal static PlayerAction FindMatchingLegalAction(V8PolicyNode node, List<PlayerAction> legal)
    {
        if (node.ActionKind == null) return null;
        foreach (var act in legal)
        {
            if (act.Kind != node.ActionKind.Value) continue;
            if (node.TargetCardId > 0 && act.Subject?.Def?.CardId != node.TargetCardId) continue;
            if (node.Kind == V8NodeKind.ActionStep && node.OperatorId == "core:attack_leader"
                && act.Target?.Zone != ZoneRef.Leader)
                continue;
            if (node.Kind == V8NodeKind.ActionStep && node.OperatorId == "core:attack_follower"
                && act.Target?.Zone != ZoneRef.Board)
                continue;
            return act;
        }
        return null;
    }

    private static bool VerifyStepInClonedEngine(
        MatchRunner runner,
        PlayerAction action,
        int availPp,
        List<string> conflicts)
    {
        if (runner.IsWaitingForInput || runner.Phase != MatchPhase.Playing)
        {
            conflicts.Add("runner_not_idle_playing");
            return false;
        }
        try
        {
            if (action.Kind == PlayerActionKind.PlayCard && action.Subject != null)
            {
                int effCost = runner.State.EffectiveCost(action.Subject);
                if (effCost > availPp)
                {
                    conflicts.Add($"pp_overflow:need={effCost},avail={availPp}");
                    return false;
                }
            }
            var clonedState = runner.State.CloneDeterminized(runner.ActivePlayer, 10007,
                Array.Empty<(ShadowverseFan.KernelV3.Ast.CardDef, double)>());
            var clonedRunner = MatchRunner.AttachPlaying(clonedState, runner);
            var clonedLegal = Arena.LegalActions(clonedRunner);
            var expectedMats = action.Materials == null || action.Materials.Count == 0
                ? Array.Empty<int>()
                : action.Materials.Select(m => m.EntityId).OrderBy(x => x).ToArray();
            var clonedAct = clonedLegal.FirstOrDefault(a =>
            {
                if (a.Kind != action.Kind) return false;
                if ((a.Subject?.EntityId ?? -1) != (action.Subject?.EntityId ?? -1)) return false;
                if ((a.Target?.EntityId ?? -1) != (action.Target?.EntityId ?? -1)) return false;
                if ((a.Materials?.Count ?? 0) != expectedMats.Length) return false;
                if (expectedMats.Length == 0) return true;
                var actualMats = a.Materials.Select(m => m.EntityId).OrderBy(x => x).ToArray();
                return actualMats.SequenceEqual(expectedMats);
            });
            if (clonedAct == null)
            {
                conflicts.Add("action_not_found_in_clone");
                return false;
            }
            bool ok = clonedRunner.Execute(clonedAct);
            if (!ok) conflicts.Add("engine_execute_rejected");
            return ok;
        }
        catch (Exception ex)
        {
            conflicts.Add($"engine_exception:{ex.GetType().Name}");
            return false;
        }
    }
}
