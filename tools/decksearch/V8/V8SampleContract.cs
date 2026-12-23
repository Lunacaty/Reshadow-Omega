using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Serialization;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Strict Sample Contract & Isolated Hidden Metadata Store
// (Sections 6 & 7 of V8 Architecture)
//
// Model-visible training records (`samples.jsonl`) strictly contain ONLY
// actor-observable facts and verified training targets:
//   root_id, parent_game, rules_hash, evidence_kind, observation_history,
//   actor_state, plan_graph, competing_plan_graph, bindings, cursor,
//   legal_set, equiv_action_indices, chosen, observed_events,
//   opponent_version, pair_id, outcome, delta, status, build_targets.
//
// Hidden world / verification / counterexample metadata is stored in a
// completely separate table (`hidden_meta.jsonl`) and NEVER embedded in
// model-visible samples.
// ============================================================================

public sealed record V8VisibleEntityFeat(
    int EntityId,
    int EntrySerial,
    int CardId,
    string Zone,
    bool IsSelf,
    int Cost,
    int Attack,
    int Life,
    int MaxLife,
    bool IsEvolved,
    bool IsSuperEvolved,
    bool CanAttack,
    bool HasWard,
    bool HasStorm,
    bool HasRush,
    bool HasBarrier);

public sealed record V8ActorStateSnapshot(
    int Actor,
    int TurnNumber,
    int OwnLeaderLife,
    int EnemyLeaderLife,
    int OwnPp,
    int OwnMaxPp,
    int OwnBonusPp,
    int OwnEp,
    int OwnSep,
    int OwnCombo,
    int OwnShadow,
    int OwnHandCount,
    int OwnDeckCount,
    int EnemyHandCount,
    int EnemyDeckCount,
    int EnemyCemeteryCount,
    List<V8VisibleEntityFeat> VisibleEntities);

public sealed record V8LegalActionFeat(
    int Index,
    string Kind,
    int SubjectEntityId,
    int SubjectCardId,
    int TargetEntityId,
    int TargetCardId,
    int MaterialCount,
    int EffectiveCost,
    List<int> MaterialEntityIds = null);

public sealed record V8BuildTargets(
    List<string> FeasibleProviderIds,
    List<string> ConflictReasons);

/// <summary>
/// Model-visible sample record (Section 7 contract).
/// Strictly free of hidden opponent hand/deck identities or world seeds.
/// </summary>
public sealed record V8SampleRecord
{
    public string TrialScope { get; init; } = V8PairedEvaluator.TrialScope;
    public string ContractVersion { get; init; } = "v8.1-before-action";
    public V8PlanCursor SourceCursorBefore { get; init; }
    public List<V8ActorStateSnapshot> PrefixStates { get; init; } = new();
    public string DeckPairHash { get; init; } = "";

    [JsonPropertyName("sample_id")]
    public string SampleId { get; init; } = "";

    [JsonPropertyName("root_id")]
    public string RootId { get; init; } = "";

    [JsonPropertyName("parent_game")]
    public string ParentGame { get; init; } = "";

    [JsonPropertyName("rules_hash")]
    public string RulesHash { get; init; } = "";

    [JsonPropertyName("parent_rules_hash")]
    public string ParentRulesHash { get; init; } = "";

    [JsonPropertyName("rule_namespace")]
    public string RuleNamespace { get; init; } = "kernel_v3";

    [JsonPropertyName("student_model_id")]
    public string StudentModelId { get; init; } = "v8_neutral_0";

    [JsonPropertyName("student_ckpt_sha256")]
    public string StudentCkptSha256 { get; init; } = "";

    [JsonPropertyName("opponent_ckpt_sha256")]
    public string OpponentCkptSha256 { get; init; } = "";

    [JsonPropertyName("control_mode")]
    public string ControlMode { get; init; } = "neutral";

    [JsonPropertyName("first_step_legal")]
    public bool FirstStepLegal { get; init; } = true;

    [JsonPropertyName("plan_prefix_completed")]
    public bool PlanPrefixCompleted { get; init; }

    [JsonPropertyName("full_plan_completed")]
    public bool FullPlanCompleted { get; init; }

    [JsonPropertyName("used_fallback")]
    public bool UsedFallback { get; init; }

    [JsonPropertyName("fallback_reason")]
    public string FallbackReason { get; init; } = "";

    [JsonPropertyName("outcome_comparable")]
    public bool OutcomeComparable { get; init; }

    [JsonPropertyName("exec_label_valid")]
    public bool ExecLabelValid { get; init; }

    [JsonPropertyName("split")]
    public string Split { get; init; } = "train";

    [JsonPropertyName("exec_trace")]
    public List<V8ExecutionStepTrace> ExecTrace { get; init; } = new();

    /// <summary>
    /// Strictly separates the 3 evidence types (Section 3.4):
    ///   - "natural_paired"       : natural prefix + independent paired futures (may train L_select, L_exec, L_build)
    ///   - "full_trajectory"      : full natural trajectory (L_exec, L_build)
    ///   - "conditional_practice" : synthesized conditional start (NEVER updates Selector head!)
    /// </summary>
    [JsonPropertyName("evidence_kind")]
    public string EvidenceKind { get; init; } = "natural_paired";

    [JsonPropertyName("comparison_kind")]
    public string ComparisonKind { get; init; } = "whole_plan"; // "whole_plan" | "first_divergence"

    [JsonPropertyName("observation_history")]
    public List<string> ObservationHistory { get; init; } = new();

    [JsonPropertyName("actor_state")]
    public V8ActorStateSnapshot ActorState { get; init; }

    [JsonPropertyName("plan_graph")]
    public V8PolicyGraph PlanGraph { get; init; }

    [JsonPropertyName("competing_plan_graph")]
    public V8PolicyGraph CompetingPlanGraph { get; init; }

    [JsonPropertyName("bindings")]
    public List<V8EntityBinding> Bindings { get; init; } = new();

    [JsonPropertyName("cursor")]
    public V8PlanCursor Cursor { get; init; }

    [JsonPropertyName("legal_set")]
    public List<V8LegalActionFeat> LegalSet { get; init; } = new();

    [JsonPropertyName("equiv_action_indices")]
    public List<int> EquivActionIndices { get; init; } = new();

    [JsonPropertyName("chosen")]
    public int Chosen { get; init; }

    [JsonPropertyName("observed_events")]
    public List<string> ObservedEvents { get; init; } = new();

    [JsonPropertyName("opponent_version")]
    public string OpponentVersion { get; init; } = "v8_neutral_0";

    [JsonPropertyName("pair_id")]
    public string PairId { get; init; } = "";

    /// <summary>Win=1.0, Draw=0.5, Loss=0.0, Truncated/Unknown=null.</summary>
    [JsonPropertyName("outcome")]
    public float? Outcome { get; init; }

    /// <summary>Paired counterfactual delta: mean_w[Z(P,w) - Z(Q,w)] in [-1, 1].</summary>
    [JsonPropertyName("delta")]
    public float? Delta { get; init; }

    /// <summary>"verified" | "failed" | "unknown".</summary>
    [JsonPropertyName("status")]
    public string Status { get; init; } = "unknown";

    [JsonPropertyName("build_targets")]
    public V8BuildTargets BuildTargets { get; init; }
}

/// <summary>
/// Strictly isolated hidden-world & verification metadata table (never fed to neural models).
/// </summary>
public sealed record V8ArmReceipt(
    string Policy, string Status, float? Score, bool PathComplete,
    bool GoalConfirmedAtPlanBoundary, bool UnplannedFallback,
    string Reason, int Branches, int Prompts, int PlanActions, int TotalActorDecisions)
{
    public static V8ArmReceipt From(string policy, V8RolloutSummary res) => new(
        policy, res.Status, res.Outcome, res.FullPlanCompleted,
        res.Trace.Any(x => x.GoalReachedAtBoundary == true),
        res.UsedFallback, res.FallbackReason,
        res.Trace.Count(x => x.ObsBranchTaken.Length > 0 && !x.IsPrompt),
        res.Trace.Count(x => x.IsPrompt),
        res.Trace.Count(x => x.EngineAccepted && !x.UsedFallback), res.Trace.Count);
}

public sealed record V8HiddenMetaRecord
{
    public string Stage { get; init; } = "prefix";
    public int EngineSeed { get; init; }
    public V8ArmReceipt ArmA { get; init; }
    public V8ArmReceipt ArmB { get; init; }
    [JsonPropertyName("sample_id")]
    public string SampleId { get; init; } = "";

    [JsonPropertyName("root_id")]
    public string RootId { get; init; } = "";

    [JsonPropertyName("pair_id")]
    public string PairId { get; init; } = "";

    [JsonPropertyName("world_seed")]
    public int WorldSeed { get; init; }

    [JsonPropertyName("hidden_opponent_hand_ids")]
    public List<int> HiddenOpponentHandIds { get; init; } = new();

    [JsonPropertyName("hidden_deck_order_hash")]
    public string HiddenDeckOrderHash { get; init; } = "";

    [JsonPropertyName("paired_world_count")]
    public int PairedWorldCount { get; init; }

    [JsonPropertyName("verification_notes")]
    public List<string> VerificationNotes { get; init; } = new();
}

public static class V8SampleSerializer
{
    public static readonly JsonSerializerOptions JsonlOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        WriteIndented = false,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.SnakeCaseLower) },
    };

    /// <summary>
    /// Captures STRICTLY actor-observable state snapshot (never exposes opponent hidden hand or deck).
    /// </summary>
    public static V8ActorStateSnapshot CaptureActorObservableState(BattleState state, int actor)
    {
        var own = state.Players[actor];
        var foe = state.Players[1 - actor];
        var entities = new List<V8VisibleEntityFeat>();

        void AddEntity(RuntimeEntity e, string zoneName, bool isSelf)
        {
            if (e == null) return;
            entities.Add(new V8VisibleEntityFeat(
                EntityId: e.EntityId,
                EntrySerial: e.EntrySerial,
                CardId: e.Def?.CardId ?? -1,
                Zone: zoneName,
                IsSelf: isSelf,
                Cost: state.EffectiveCost(e),
                Attack: e.Attack,
                Life: e.Life,
                MaxLife: e.MaxLife,
                IsEvolved: e.IsEvolved,
                IsSuperEvolved: e.IsSuperEvolved,
                CanAttack: isSelf && zoneName == "board" && e.Def?.Kind == KernelV3.Ast.CardKind.Follower
                    && e.EnteredTurn < state.PlayerTurnNumber(actor),
                HasWard: state.HasEffectiveKeyword(e, state.Schema.Keyword("ward")),
                HasStorm: state.HasEffectiveKeyword(e, state.Schema.Keyword("storm")),
                HasRush: state.HasEffectiveKeyword(e, state.Schema.Keyword("rush")),
                HasBarrier: state.HasEffectiveKeyword(e, state.Schema.Keyword("barrier"))));
        }

        // Actor's own hand, board, crest area, ex area (all observable to actor).
        foreach (var e in own.Hand) AddEntity(e, "hand", true);
        foreach (var e in own.Board) AddEntity(e, "board", true);
        foreach (var e in own.CrestArea) AddEntity(e, "crest", true);
        foreach (var e in own.ExArea) AddEntity(e, "ex", true);

        // Opponent's ONLY publicly visible zones (board, crest, revealed ex, revealed hand).
        foreach (var e in foe.Board) AddEntity(e, "board", false);
        foreach (var e in foe.CrestArea) AddEntity(e, "crest", false);
        foreach (var e in foe.ExArea.Where(x => x.IsRevealed)) AddEntity(e, "ex", false);
        foreach (var e in foe.Hand.Where(x => x.IsRevealed)) AddEntity(e, "hand_revealed", false);

        return new V8ActorStateSnapshot(
            Actor: actor,
            TurnNumber: state.PlayerTurnNumber(actor),
            OwnLeaderLife: own.Leader?.Life ?? 0,
            EnemyLeaderLife: foe.Leader?.Life ?? 0,
            OwnPp: state.ReadCounter(actor, state.Schema.Counter("pp")),
            OwnMaxPp: state.ReadCounter(actor, state.Schema.Counter("max_pp")),
            OwnBonusPp: own.BonusPp,
            OwnEp: state.ReadCounter(actor, state.Schema.Counter("ep")),
            OwnSep: state.ReadCounter(actor, state.Schema.Counter("sep")),
            OwnCombo: state.ReadCounter(actor, state.Schema.Counter("combo")),
            OwnShadow: state.ReadCounter(actor, state.Schema.Counter("shadow")),
            OwnHandCount: own.Hand.Count,
            OwnDeckCount: own.Deck.Count,
            EnemyHandCount: foe.Hand.Count,
            EnemyDeckCount: foe.Deck.Count,
            EnemyCemeteryCount: foe.Cemetery.Count,
            VisibleEntities: entities);
    }

    public static List<V8LegalActionFeat> CaptureLegalActions(BattleState state, List<PlayerAction> legal)
    {
        var list = new List<V8LegalActionFeat>(legal.Count);
        for (int i = 0; i < legal.Count; i++)
        {
            var a = legal[i];
            list.Add(new V8LegalActionFeat(
                Index: i,
                Kind: a.Kind.ToString().ToLowerInvariant(),
                SubjectEntityId: a.Subject?.EntityId ?? -1,
                SubjectCardId: a.Subject?.Def?.CardId ?? -1,
                TargetEntityId: a.Target?.EntityId ?? -1,
                TargetCardId: a.Target?.Def?.CardId ?? -1,
                MaterialCount: a.Materials?.Count ?? 0,
                EffectiveCost: a.Subject != null ? state.EffectiveCost(a.Subject) : 0,
                MaterialEntityIds: a.Materials?.Select(m => m.EntityId).OrderBy(x => x).ToList()));
        }
        return list;
    }

    public static void WritePairedDatasets(
        string outputDir,
        IEnumerable<V8SampleRecord> samples,
        IEnumerable<V8HiddenMetaRecord> hiddenMeta)
    {
        Directory.CreateDirectory(outputDir);
        string samplesPath = Path.Combine(outputDir, "samples.jsonl");
        string hiddenPath = Path.Combine(outputDir, "hidden_meta.jsonl");

        using (var sw = new StreamWriter(samplesPath, append: false))
        {
            foreach (var rec in samples)
                sw.WriteLine(JsonSerializer.Serialize(rec, JsonlOptions));
        }
        var ledger = hiddenMeta.ToList();
        using (var hw = new StreamWriter(hiddenPath, append: false))
        {
            foreach (var meta in ledger)
                hw.WriteLine(JsonSerializer.Serialize(meta, JsonlOptions));
        }
        // Intent-to-treat controller accounting. Never exclude a loss just
        // because its plan was interrupted. Keep these statistics OFF the model.
        var final = ledger.Where(x => x.Stage == "final").ToArray();
        var known = final.Where(x => x.ArmA.Score.HasValue && x.ArmB.Score.HasValue).ToArray();
        static object Arm(IEnumerable<V8ArmReceipt> observations)
        {
            var a = observations.ToArray();
            return new { attempts = a.Length, terminal = a.Count(x => x.Score.HasValue),
                unknown = a.Count(x => !x.Score.HasValue), score = a.Select(x => x.Score).Average(),
                complete = a.Count(x => x.PathComplete), unplanned_fallback = a.Count(x => x.UnplannedFallback),
                observed_branches = a.Sum(x => x.Branches), prompts = a.Sum(x => x.Prompts),
                terminal_wins_at_boundary = a.Count(x => x.GoalConfirmedAtPlanBoundary) };
        }
        var stats = new
        {
            scope = V8PairedEvaluator.TrialScope,
            estimator = "ordered finalists, plan + frozen continuation; descriptive, not student strength",
            attempted_parents = ledger.Count(x => x.Stage == "prefix"),
            screened_parents = ledger.Where(x => x.Stage == "screen").Select(x => x.RootId).Distinct().Count(),
            final_parents = final.Select(x => x.RootId).Distinct().Count(),
            scheduled_worlds = final.Length, both_terminal = known.Length, unresolved = final.Length - known.Length,
            both_complete = known.Count(x => x.ArmA.PathComplete && x.ArmB.PathComplete &&
                !x.ArmA.UnplannedFallback && !x.ArmB.UnplannedFallback),
            controller_delta = known.Select(x => x.ArmA.Score - x.ArmB.Score).Average(),
            arm_a = Arm(final.Select(x => x.ArmA)), arm_b = Arm(final.Select(x => x.ArmB)),
            roots = final.GroupBy(x => x.RootId).Select(g => new
            {
                root_id = g.Key, worlds = g.Count(),
                delta = g.Select(x => x.ArmA.Score - x.ArmB.Score).Average(),
                unknown = g.Count(x => !x.ArmA.Score.HasValue || !x.ArmB.Score.HasValue),
            }),
        };
        File.WriteAllText(Path.Combine(outputDir, "controller_accounting.json"), JsonSerializer.Serialize(stats, JsonlOptions));
    }
}
