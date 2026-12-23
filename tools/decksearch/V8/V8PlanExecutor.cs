using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Information-Set-Safe Plan Executor & Persistent Cursor
// (Sections 2, 4, 5 of V8 Architecture)
//
// Executes a Conditional Policy Graph P via a persistent V8PlanCursor over
// MatchRunner + Arena.LegalActions without ever inspecting hidden opponent
// hand/deck state. Supports:
//   - All engine actions (PlayCard, Attack, FuseCards multi-material sets,
//     Evolve, SuperEvolve, EngageAmulet, UseExtraPp, EndTurn)
//   - All PendingChoice prompts (Mulligan, SelectTarget, SelectMode,
//     DiscoverCard, PlayVariant)
//   - Equivalence-class detection for L_exec (-log sum_{a in equiv} pi(a|I,P))
//   - Clean abort & fallback to frozen controller when guards break.
// ============================================================================

public sealed record V8ExecutionStepTrace(
    int StepIndex,
    int PlayerId,
    int TurnNumber,
    string PlanId,
    int CursorNodeId,
    int NodeExecCount,
    string ObsBranchTaken,
    string GuardSummary,
    bool UsedFallback,
    string FallbackReason,
    int ChosenLegalIndex,
    int LegalCount,
    int[] EquivActionIndices,
    string ChosenActionKey,
    List<string> ObservedEvents,
    V8PlanCursor CursorBefore = null,
    V8PlanCursor CursorAfter = null,
    V8ActorStateSnapshot StateBefore = null,
    List<V8LegalActionFeat> LegalBefore = null,
    bool EngineAccepted = false,
    bool IsPrompt = false,
    bool? GoalReachedAtBoundary = null);

public sealed record V8RolloutSummary(
    float? Outcome,
    string Status,
    bool FirstStepLegal,
    bool PlanPrefixCompleted,
    bool FullPlanCompleted,
    bool UsedFallback,
    string FallbackReason,
    List<V8ExecutionStepTrace> Trace);

public interface IV8FallbackController
{
    int ChooseActionIndex(MatchRunner runner, List<PlayerAction> legal, Random rng);
    int[] ChoosePendingChoice(MatchRunner runner, PendingChoice prompt, Random rng);
}

/// <summary>
/// Zero-heuristic deterministic/seeded neutral controller used for cold-start
/// frozen rollouts and Gate-1/Gate-2 blind tests. Zero card-name or deck rules.
/// </summary>
public sealed class V8NeutralController : IV8FallbackController
{
    public int ChooseActionIndex(MatchRunner runner, List<PlayerAction> legal, Random rng)
    {
        if (legal.Count <= 1) return 0;
        // Do not encode "spend before passing" as a self-play heuristic.
        return rng.Next(legal.Count);
    }

    public int[] ChoosePendingChoice(MatchRunner runner, PendingChoice prompt, Random rng)
    {
        var menu = V8PromptMenu.Create(prompt, runner.State);
        return menu.Choices[rng.Next(menu.Choices.Count)];
    }
}

public sealed class V8PlanExecutor
{
    private readonly IV8FallbackController _fallback;
    private readonly IV8FallbackController _opponentController;

    public V8PlanExecutor(IV8FallbackController fallback = null, IV8FallbackController opponentController = null)
    {
        _fallback = fallback ?? new V8NeutralController();
        _opponentController = opponentController ?? _fallback;
    }

    public IV8FallbackController FallbackController => _fallback;
    public IV8FallbackController OpponentController => _opponentController;

    /// <summary>
    /// Checks whether a guard holds using STRICTLY actor-observable facts.
    /// Never reads opponent hand/deck identities.
    /// </summary>
    public static bool EvaluateObservableGuard(BattleState state, int actor, V8InfoGuard guard)
    {
        if (guard == null || guard.Op == V8GuardOp.Always) return true;
        int owner = guard.Scope == ZoneScope.Opponent ? 1 - actor : actor;
        var p = state.Players[owner];

        return guard.Op switch
        {
            V8GuardOp.CounterGe => ReadObservableCounter(state, owner, guard.CounterName) >= guard.Threshold,
            V8GuardOp.CounterLe => ReadObservableCounter(state, owner, guard.CounterName) <= guard.Threshold,
            V8GuardOp.ZoneCountGe => CountZone(p, guard.Zone) >= guard.Threshold,
            V8GuardOp.ZoneCountLe => CountZone(p, guard.Zone) <= guard.Threshold,
            V8GuardOp.LeaderLifeLe => (p.Leader?.Life ?? 0) <= guard.Threshold,
            V8GuardOp.LeaderLifeGe => (p.Leader?.Life ?? 0) >= guard.Threshold,
            V8GuardOp.TurnGe => state.PlayerTurnNumber(actor) >= guard.Threshold,
            V8GuardOp.NotBlockedByWard => !state.Players[1 - actor].Board.Any(e =>
                state.HasEffectiveKeyword(e, state.Schema.Keyword("ward"))
                && !state.HasEffectiveKeyword(e, state.Schema.Keyword("ambush"))
                && !state.HasEffectiveKeyword(e, state.Schema.Keyword("intimidate"))),
            _ => false, // unsupported conditions must not silently become Always
        };
    }

    private static int ReadObservableCounter(BattleState state, int playerId, string counterName)
    {
        if (string.IsNullOrEmpty(counterName)) return 0;
        if (counterName == "pp")
            return state.ReadCounter(playerId, state.Schema.Counter("pp")) + state.Players[playerId].BonusPp;
        return state.ReadCounter(playerId, state.Schema.Counter(counterName));
    }

    private static int CountZone(PlayerState p, ZoneRef zone) => zone switch
    {
        ZoneRef.Board => p.Board.Count,
        ZoneRef.Hand => p.Hand.Count,
        ZoneRef.Deck => p.Deck.Count,
        ZoneRef.Cemetery => p.Cemetery.Count,
        ZoneRef.Banished => p.Banished.Count,
        ZoneRef.ExArea => p.ExArea.Count,
        ZoneRef.CrestArea => p.CrestArea.Count,
        _ => 0,
    };

    /// <summary>
    /// Selects the next legal action for `actor` following `plan` at `cursor`,
    /// genuinely navigating `ObsBranches`, respecting `LoopCount`, supporting
    /// explicit Wait/EndTurn steps, and returning an EMPTY equivalence class
    /// whenever fallback is triggered (never treating fallback as a verified label).
    /// </summary>
    public (int ChosenIndex, int[] EquivIndices, bool UsedFallback, string FallbackReason, string ObsBranchTaken, string GuardSummary, int NodeExecCount) SelectAction(
        MatchRunner runner,
        int actor,
        V8PolicyGraph plan,
        V8PlanCursor cursor,
        List<PlayerAction> legal,
        Random rng)
        => SelectActionWithFallback(runner, actor, plan, cursor, legal, rng, _fallback);

    public (int ChosenIndex, int[] EquivIndices, bool UsedFallback, string FallbackReason, string ObsBranchTaken, string GuardSummary, int NodeExecCount) SelectActionWithFallback(
        MatchRunner runner,
        int actor,
        V8PolicyGraph plan,
        V8PlanCursor cursor,
        List<PlayerAction> legal,
        Random rng,
        IV8FallbackController fallbackCtrl)
    {
        var activeFb = fallbackCtrl ?? _fallback;
        if (legal.Count == 0)
            return (-1, Array.Empty<int>(), true, "empty_legal_set", "", "", 0);

        string obsBranchTaken = "";
        string guardSummary = "";

        if (plan != null && cursor != null && !cursor.Aborted)
        {
            cursor.StartActorTurn ??= runner.State.PlayerTurnNumber(actor);
            var nextNode = ResolveNextExecutableNode(runner.State, actor, plan, cursor, out obsBranchTaken, legal);
            if (nextNode != null && !cursor.Aborted)
            {
                var guardResults = new List<string>(nextNode.Guards.Count);
                bool guardsOk = true;
                foreach (var g in nextNode.Guards)
                {
                    bool ok = EvaluateObservableGuard(runner.State, actor, g);
                    guardResults.Add($"{g.Op}({g.CounterName}>={g.Threshold})={ok}");
                    if (!ok) guardsOk = false;
                }
                guardSummary = string.Join(";", guardResults);

                if (guardsOk)
                {
                    var matchingIndices = FindAllMatchingActionIndices(nextNode, legal);
                    if (matchingIndices.Count > 0)
                    {
                        // Unbound same-kind actions are not necessarily equivalent. Bind
                        // only the exact action that will be replayed (targets/materials too).
                        var exact = FormatActionKey(legal[matchingIndices[0]]);
                        matchingIndices.RemoveAll(i => FormatActionKey(legal[i]) != exact);
                        cursor.CurrentNodeId = nextNode.NodeId;
                        int prevCount = cursor.NodeExecCounts.TryGetValue(nextNode.NodeId, out int c) ? c : 0;
                        int newCount = prevCount + 1;
                        cursor.NodeExecCounts[nextNode.NodeId] = newCount;
                        int requiredCount = nextNode.Kind == V8NodeKind.LoopUnroll ? Math.Max(1, nextNode.LoopCount) : 1;
                        if (newCount >= requiredCount)
                        {
                            cursor.ExecutedNodeIds.Add(nextNode.NodeId);
                            if (cursor.ActiveBranchNodeId == nextNode.NodeId)
                                cursor.ActiveBranchNodeId = -1;
                        }
                        cursor.CompletedSteps++;

                        // Never evaluate post-trigger observations against the PRE-action state.
                        // A failed Execute is discarded by the rollout transaction below.
                        if (newCount >= requiredCount && plan.ObsBranches.Any(b => b.FromNodeId == nextNode.NodeId))
                            cursor.AwaitingObservationFrom = nextNode.NodeId;

                        return (matchingIndices[0], matchingIndices.ToArray(), false, "", obsBranchTaken, guardSummary, newCount);
                    }
                    else
                    {
                        cursor.Aborted = true;
                        cursor.AbortReason = "no_matching_legal_action";
                    }
                }
                else
                {
                    cursor.Aborted = true;
                    cursor.AbortReason = "guard_failed";
                }
            }
            else if (!cursor.Aborted)
            {
                // Plan has no remaining executable nodes (plan completed).
                int fbDoneIdx = activeFb.ChooseActionIndex(runner, legal, rng);
                return (fbDoneIdx, Array.Empty<int>(), true, "plan_completed", obsBranchTaken, guardSummary, 0);
            }
        }

        string fbReason = cursor?.Aborted == true
            ? (string.IsNullOrEmpty(cursor.AbortReason) ? "plan_aborted" : cursor.AbortReason)
            : "no_plan";
        int fbIdx = activeFb.ChooseActionIndex(runner, legal, rng);
        // CRITICAL (P0-03): Fallback NEVER produces a verified equivalence class!
        return (fbIdx, Array.Empty<int>(), true, fbReason, obsBranchTaken, guardSummary, 0);
    }

    private static bool IsTakenPathCompleted(
        BattleState state,
        int actor,
        V8PolicyGraph plan,
        V8PlanCursor cursor,
        bool anyActorPlanStep)
    {
        if (plan == null || cursor == null || cursor.Aborted || !anyActorPlanStep)
            return false;
        var probe = cursor.Clone();
        var next = ResolveNextExecutableNode(state, actor, plan, probe, out _);
        return next == null && !probe.Aborted;
    }

    public int[] AnswerPendingChoice(MatchRunner runner, PendingChoice prompt, Random rng)
        => (runner.ActivePlayer == prompt.PlayerId ? _fallback : _opponentController).ChoosePendingChoice(runner, prompt, rng);

    /// <summary>
    /// Runs a match from its current state until Finished or maxDecisions,
    /// returning a structured V8RolloutSummary separating legal first step,
    /// plan prefix completion, full plan completion, fallback usage, and outcome.
    /// </summary>
    public V8RolloutSummary RolloutToEnd(
        MatchRunner runner,
        int actor,
        V8PolicyGraph actorPlan,
        V8PlanCursor actorCursor,
        Random rng,
        int maxDecisions = 400,
        PlayerAction forcedFirstAction = null,
        IV8FallbackController overrideActorFallback = null,
        IV8FallbackController overrideOpponentController = null,
        bool stopWhenPlanExhausted = false,
        bool stopAtTurnBoundary = false)
    {
        var activeFallback = overrideActorFallback ?? _fallback;
        var activeOpp = overrideOpponentController ?? _opponentController;
        var trace = new List<V8ExecutionStepTrace>();
        bool appliedForcedFirst = false;
        bool firstStepLegal = false;
        bool anyActorPlanStep = false;
        bool anyActorFallbackBeforeComplete = false;
        string firstFallbackReason = "";

        bool actorDecided = false;
        bool pathDone = false;
        int rootTurn = runner.State.PlayerTurnNumber(actor);
        for (int step = 0; step < maxDecisions && runner.Phase != MatchPhase.Finished; step++)
        {
            if (stopAtTurnBoundary && (runner.ActivePlayer != actor || runner.State.PlayerTurnNumber(actor) != rootTurn))
                break;
            if (runner.PendingChoice is { } prompt)
            {
                var ctrl = prompt.PlayerId == actor ? activeFallback : activeOpp;
                var menu = V8PromptMenu.Create(prompt, runner.State);
                var before = prompt.PlayerId == actor ? V8SampleSerializer.CaptureActorObservableState(runner.State, actor) : null;
                int[] pick = ctrl.ChoosePendingChoice(runner, prompt, rng);
                int slot = menu.Find(pick);
                if (slot < 0 || !V8PromptMenu.Submit(runner, prompt, pick))
                    return new V8RolloutSummary(null, "unknown", firstStepLegal, anyActorPlanStep, false,
                        true, "pending_choice_rejected", trace);
                if (before != null)
                    trace.Add(new V8ExecutionStepTrace(step, actor, before.TurnNumber, actorPlan?.PlanId ?? "fallback",
                        actorCursor?.CurrentNodeId ?? -1, 0, "prompt", "", true, "frozen_prompt_policy", slot,
                        menu.Features.Count, Array.Empty<int>(), prompt.Kind.ToString(), new() { $"prompt={prompt.Kind}" },
                        actorCursor?.Clone(), actorCursor?.Clone(), before, menu.Features, true, true));
                continue;
            }

            int active = runner.ActivePlayer;
            if (stopWhenPlanExhausted && actorCursor?.Aborted == true) break;
            if (!pathDone && active == actor && IsTakenPathCompleted(runner.State, actor, actorPlan, actorCursor, anyActorPlanStep))
            {
                pathDone = true;
                if (stopWhenPlanExhausted) break;
            }
            var legal = Arena.LegalActions(runner);
            var beforeCursor = active == actor ? actorCursor?.Clone() : null;
            var pendingCursor = beforeCursor?.Clone();
            if (legal.Count == 0)
            {
                bool doneEarly = IsTakenPathCompleted(runner.State, actor, actorPlan, actorCursor, anyActorPlanStep);
                return new V8RolloutSummary(
                    null, "unknown", firstStepLegal, anyActorPlanStep, doneEarly,
                    anyActorFallbackBeforeComplete, "empty_legal_set", trace);
            }

            int chosenIdx;
            int[] equiv;
            bool usedFallback;
            string fbReason = "";
            string obsTaken = "";
            string guardSum = "";
            int nodeExecCnt = 0;

            if (active == actor && forcedFirstAction != null && !appliedForcedFirst)
            {
                chosenIdx = FindExactActionIndex(legal, forcedFirstAction);
                if (chosenIdx < 0)
                {
                    return new V8RolloutSummary(
                        null, "failed", false, false, false, true, "forced_action_illegal", trace);
                }
                equiv = new[] { chosenIdx };
                usedFallback = false;
                firstStepLegal = true;
                appliedForcedFirst = true;
            }
            else if (active == actor)
            {
                (chosenIdx, equiv, usedFallback, fbReason, obsTaken, guardSum, nodeExecCnt) =
                    SelectActionWithFallback(runner, actor, actorPlan, pendingCursor, legal, rng, activeFallback);
                if (!actorDecided)
                    firstStepLegal = !usedFallback;
                if (!usedFallback)
                    anyActorPlanStep = true;
                else if (actorPlan != null && fbReason != "plan_completed")
                {
                    anyActorFallbackBeforeComplete = true;
                    if (string.IsNullOrEmpty(firstFallbackReason))
                        firstFallbackReason = fbReason;
                }
            }
            else
            {
                chosenIdx = activeOpp.ChooseActionIndex(runner, legal, rng);
                equiv = Array.Empty<int>();
                usedFallback = true;
                fbReason = "opponent_turn";
            }

            if ((uint)chosenIdx >= (uint)legal.Count)
                return new(null, "failed", firstStepLegal, false, false, true, "bad_action_index", trace);
            var chosen = legal[chosenIdx];
            bool supervised = active == actor && !usedFallback && actorPlan != null &&
                !(forcedFirstAction != null && !actorDecided);
            var snap = supervised ? V8SampleSerializer.CaptureActorObservableState(runner.State, actor) : null;
            var menuBefore = supervised ? V8SampleSerializer.CaptureLegalActions(runner.State, legal) : null;
            string chosenKey = FormatActionKey(chosen);
            int turn = runner.State.PlayerTurnNumber(active);
            // A forced or graph-controlled decision still contributes ONE real observation to GRU.
            if (active == actor && !usedFallback && activeFallback is V8ScopedStudentController neural)
                neural.ObserveDecision(runner, legal, beforeCursor);
            // The forced prefix is external to the suffix; its action is
            // observed but cannot be counted as a completed suffix step.
            bool accepted = runner.Execute(chosen);
            if ((active == actor ? activeFallback : activeOpp) is V8ZeroSearchStudent zero && usedFallback)
                zero.Confirm(accepted);
            if (!accepted)
                return new(null, "failed", firstStepLegal, false, false, true, "execute_rejected", trace);
            if (active == actor)
            {
                actorDecided = true;
                if (pendingCursor != null) actorCursor.CopyFrom(pendingCursor);
                var events = new List<string> { $"turn={turn}", $"act={chosen.Kind}" };
                if (snap != null)
                {
                    var post = V8SampleSerializer.CaptureActorObservableState(runner.State, actor);
                    events.Add($"hp={snap.OwnLeaderLife}:{post.OwnLeaderLife},foe={snap.EnemyLeaderLife}:{post.EnemyLeaderLife}");
                    events.Add($"pp={snap.OwnPp}+{snap.OwnBonusPp}:{post.OwnPp}+{post.OwnBonusPp}");
                }
                trace.Add(new V8ExecutionStepTrace(step, active, turn, actorPlan?.PlanId ?? "fallback",
                    actorCursor?.CurrentNodeId ?? -1, nodeExecCnt, obsTaken, guardSum, usedFallback, fbReason,
                    chosenIdx, legal.Count, equiv, chosenKey, events,
                    supervised ? beforeCursor : null, supervised ? actorCursor.Clone() : null,
                    snap, menuBefore, true, false, supervised && runner.Phase == MatchPhase.Finished
                        ? runner.Winner() == actor : null));
            }
        }

        // Branch-aware completion (P0-02): plan is completed along the ACTUALLY TAKEN ObsBranch path
        // iff at least one plan step executed, cursor did not abort, and no further executable node
        // remains reachable from the taken branch path (mutually exclusive branches are never required).
        bool fullCompleted = !anyActorFallbackBeforeComplete && (pathDone ||
            (runner.PendingChoice == null && IsTakenPathCompleted(runner.State, actor, actorPlan, actorCursor, anyActorPlanStep)));

        int winner = runner.Winner();
        if (winner == -1)
        {
            return new V8RolloutSummary(
                null, "unknown", firstStepLegal, anyActorPlanStep, fullCompleted,
                anyActorFallbackBeforeComplete, string.IsNullOrEmpty(firstFallbackReason) ? (stopWhenPlanExhausted && pathDone ? "probe_boundary" : "budget_truncated") : firstFallbackReason, trace);
        }

        float outcome = winner == -2 ? 0.5f : (winner == actor ? 1.0f : 0.0f);
        return new V8RolloutSummary(
            outcome, "verified", firstStepLegal, anyActorPlanStep, fullCompleted,
            anyActorFallbackBeforeComplete, firstFallbackReason, trace);
    }

    private static V8ObsBranch SelectObsBranch(BattleState state, int actor, List<V8ObsBranch> branches)
    {
        foreach (var b in branches.Where(x => !x.IsFallbackBranch))
        {
            if (EvaluateObservableGuard(state, actor, b.Condition))
                return b;
        }
        return branches.FirstOrDefault(x => x.IsFallbackBranch);
    }

    private static V8PolicyNode ResolveNextExecutableNode(
        BattleState state,
        int actor,
        V8PolicyGraph plan,
        V8PlanCursor cursor,
        out string obsBranchTaken,
        List<PlayerAction> legal = null)
    {
        obsBranchTaken = "";
        if (cursor.PathExhausted) return null;
        int guardHops = 0;
        // Action-origin observation edges are deferred until Execute and its prompts have settled.
        if (cursor.AwaitingObservationFrom >= 0)
        {
            int from = cursor.AwaitingObservationFrom;
            var branch = SelectObsBranch(state, actor, plan.ObsBranches.Where(b => b.FromNodeId == from).ToList());
            cursor.AwaitingObservationFrom = -1;
            if (branch == null)
            {
                cursor.Aborted = true;
                cursor.AbortReason = "obs_branch_unmatched";
                return null;
            }
            obsBranchTaken = $"{from}->{branch.ToNodeId}:{branch.ObservationKind}";
            cursor.ActiveBranchNodeId = branch.ToNodeId;
        }
        while (guardHops++ <= plan.Nodes.Count)
        {
            V8PolicyNode candidate = null;
            if (cursor.ActiveBranchNodeId >= 0)
            {
                candidate = plan.Nodes.FirstOrDefault(n => n.NodeId == cursor.ActiveBranchNodeId);
                if (candidate == null || cursor.ExecutedNodeIds.Contains(candidate.NodeId))
                {
                    cursor.Aborted = true;
                    cursor.AbortReason = "broken_or_cyclic_branch";
                    return null;
                }
            }

            candidate ??= FindNextReadyNode(plan, cursor);
            if (candidate == null)
            {
                // No-ready-node is NOT complete if the graph is blocked (cycle / missing prerequisite).
                bool blocked = plan.Nodes.Any(n => n.Kind is V8NodeKind.ActionStep or V8NodeKind.LoopUnroll
                    && !cursor.ExecutedNodeIds.Contains(n.NodeId)
                    && !plan.ObsBranches.Any(b => b.ToNodeId == n.NodeId));
                if (blocked) { cursor.Aborted = true; cursor.AbortReason = "unresolved_predecessor"; }
                else cursor.PathExhausted = true;
                return null;
            }
            if (candidate.Kind is V8NodeKind.ActionStep or V8NodeKind.LoopUnroll or V8NodeKind.ObservationBranch)
            {
                int expected = candidate.TurnOffset;
                if (candidate.ActionKind == PlayerActionKind.EndTurn && candidate.Kind == V8NodeKind.LoopUnroll)
                    expected += cursor.NodeExecCounts.GetValueOrDefault(candidate.NodeId);
                if (cursor.StartActorTurn + expected != state.PlayerTurnNumber(actor))
                {
                    cursor.Aborted = true;
                    cursor.AbortReason = "turn_offset_mismatch";
                    return null;
                }
            }

            if (candidate.Kind == V8NodeKind.ObservationBranch)
            {
                cursor.ExecutedNodeIds.Add(candidate.NodeId);
                var outBranches = plan.ObsBranches.Where(b => b.FromNodeId == candidate.NodeId).ToList();
                // Check the guard AND the observed legal menu. A fallback edge is an
                // explicit abort, never an invented success after an unaffordable action.
                var chosen = SelectObsBranch(state, actor, outBranches.Where(b =>
                {
                    var dest = plan.Nodes.FirstOrDefault(n => n.NodeId == b.ToNodeId);
                    return legal == null || dest?.ActionKind == null || FindAllMatchingActionIndices(dest, legal).Count != 0;
                }).ToList());
                if (chosen == null)
                {
                    cursor.Aborted = true;
                    cursor.AbortReason = "obs_branch_unmatched";
                    return null;
                }
                obsBranchTaken = $"{chosen.FromNodeId}->{chosen.ToNodeId}:{chosen.ObservationKind}";
                cursor.ActiveBranchNodeId = chosen.ToNodeId;
                continue;
            }

            if (candidate.Kind == V8NodeKind.AbortFallback)
            {
                cursor.Aborted = true;
                cursor.AbortReason = "obs_branch_abort_fallback";
                return null;
            }

            if (candidate.Kind == V8NodeKind.TerminalGoal)
            {
                cursor.ExecutedNodeIds.Add(candidate.NodeId);
                cursor.ActiveBranchNodeId = -1;
                cursor.PathExhausted = true;
                return null;
            }

            return candidate;
        }
        cursor.Aborted = true;
        cursor.AbortReason = "branch_cycle";
        return null;
    }

    private static V8PolicyNode FindNextReadyNode(V8PolicyGraph plan, V8PlanCursor cursor)
    {
        foreach (var node in plan.Nodes)
        {
            if (node.Kind is not (V8NodeKind.ActionStep or V8NodeKind.LoopUnroll or V8NodeKind.ObservationBranch))
                continue;
            if (cursor.ExecutedNodeIds.Contains(node.NodeId)) continue;

            // If this node is an exclusive target of an ObsBranch, only enter it via ActiveBranchNodeId!
            bool isBranchTarget = plan.ObsBranches.Any(b => b.ToNodeId == node.NodeId);
            if (isBranchTarget && cursor.ActiveBranchNodeId != node.NodeId)
                continue;

            bool predsDone = true;
            foreach (var edge in plan.OrderEdges)
            {
                if (edge.ToNodeId != node.NodeId) continue;
                var pred = plan.Nodes.FirstOrDefault(n => n.NodeId == edge.FromNodeId);
                if (pred != null && pred.Kind is V8NodeKind.ActionStep or V8NodeKind.LoopUnroll or V8NodeKind.ObservationBranch
                    && !cursor.ExecutedNodeIds.Contains(pred.NodeId))
                {
                    predsDone = false;
                    break;
                }
            }
            if (predsDone) return node;
        }
        return null;
    }

    /// <summary>
    /// Strict equivalence-class matching (P0-03):
    ///   - When subject/target/material bindings exist, ALL specified bindings must match
    ///     (same subject + different target, or same material count + different material entities
    ///     are strictly rejected!).
    /// </summary>
    public static List<int> FindAllMatchingActionIndices(V8PolicyNode node, List<PlayerAction> legal)
    {
        var indices = new List<int>();
        if (node.ActionKind == null) return indices;

        var subjBinding = node.Bindings.FirstOrDefault(b => b.Slot == "subject" && b.EntityId > 0);
        var targBinding = node.Bindings.FirstOrDefault(b => b.Slot == "target" && b.EntityId > 0);
        var matBindings = node.Bindings.Where(b => b.Slot == "material" && b.EntityId > 0).ToList();

        if (subjBinding != null || targBinding != null || matBindings.Count > 0)
        {
            var expectedMatIds = matBindings.Select(m => m.EntityId).OrderBy(x => x).ToArray();
            for (int i = 0; i < legal.Count; i++)
            {
                var act = legal[i];
                if (act.Kind != node.ActionKind.Value) continue;
                if (subjBinding != null)
                {
                    if (act.Subject == null
                        || act.Subject.EntityId != subjBinding.EntityId
                        || (subjBinding.EntrySerial > 0 && act.Subject.EntrySerial != subjBinding.EntrySerial)
                        || (subjBinding.CardId > 0 && act.Subject.Def?.CardId != subjBinding.CardId))
                        continue;
                }
                if (targBinding != null)
                {
                    if (act.Target == null
                        || act.Target.EntityId != targBinding.EntityId
                        || (targBinding.EntrySerial > 0 && act.Target.EntrySerial != targBinding.EntrySerial))
                        continue;
                }
                if (expectedMatIds.Length > 0)
                {
                    var actMatIds = act.Materials == null
                        ? Array.Empty<int>()
                        : act.Materials.Select(m => m.EntityId).Order().ToArray();
                    if (!actMatIds.SequenceEqual(expectedMatIds)
                        || matBindings.Any(m => m.EntrySerial > 0 && !act.Materials.Any(a =>
                            a.EntityId == m.EntityId && a.EntrySerial == m.EntrySerial)))
                        continue;
                }
                indices.Add(i);
            }
            // Strict binding specified: NEVER widen to unbound matches if bound entities differ!
            return indices;
        }

        // Unbound symbolic node: match by action kind + operator semantics.
        for (int i = 0; i < legal.Count; i++)
        {
            var act = legal[i];
            if (act.Kind != node.ActionKind.Value) continue;
            if (node.TargetCardId > 0 && act.Subject?.Def?.CardId != node.TargetCardId) continue;
            if (node.OperatorId == "core:attack_leader" && act.Target?.Zone != ZoneRef.Leader) continue;
            if (node.OperatorId == "core:attack_follower" && act.Target?.Zone != ZoneRef.Board) continue;
            indices.Add(i);
        }
        return indices;
    }

    internal static int FindExactActionIndex(List<PlayerAction> legal, PlayerAction target)
    {
        var targetMats = target.Materials == null
            ? Array.Empty<int>()
            : target.Materials.Select(m => m.EntityId).OrderBy(x => x).ToArray();
        for (int i = 0; i < legal.Count; i++)
        {
            var a = legal[i];
            if (a.Kind != target.Kind) continue;
            if ((a.Subject?.EntityId ?? -1) != (target.Subject?.EntityId ?? -1)) continue;
            if ((a.Target?.EntityId ?? -1) != (target.Target?.EntityId ?? -1)) continue;
            var aMats = a.Materials == null
                ? Array.Empty<int>()
                : a.Materials.Select(m => m.EntityId).OrderBy(x => x).ToArray();
            if (!aMats.SequenceEqual(targetMats)) continue;
            return i;
        }
        return -1;
    }

    internal static string FormatActionKey(PlayerAction a)
    {
        string mats = a.Materials == null || a.Materials.Count == 0
            ? "[]"
            : "[" + string.Join(",", a.Materials.Select(m => m.EntityId).OrderBy(x => x)) + "]";
        return $"{a.Kind}:s={a.Subject?.EntityId ?? -1}(c={a.Subject?.Def?.CardId ?? -1}):t={a.Target?.EntityId ?? -1}:m={mats}";
    }
}
