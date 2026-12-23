using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Isolated CLI Entrypoint (`--v8-*`)
//
// Commands:
//   --v8-self-test [--out DIR] [--roots N] [--seed S]
//   --v8-compile-rules <out_rule_index.json> [--permute-seed N]
//   --v8-synthesize <out_dir> [--max-depth D] [--max-per-mode M]
//   --v8-collect-paired <out_dir> [--roots N] [--screen-w W1] [--final-w W2]
//                       [--seed S] [--decks-per-clan D] [--disable-backward-synth]
//                       [--student-ckpt PATH] [--opponent-ckpt PATH] [--rule-bank PATH]
//   --v8-probe-student <ckptA> <ckptB> --rule-bank <rule_index.json> [--seed S]
// ============================================================================

public static class V8Cli
{
    public static int Run(string[] args)
    {
        if (args.Length == 0) return PrintUsage();
        string cmd = args[0];
        string gameRoot = Stage1SelfTest.FindGameRoot();

        switch (cmd)
        {
            case "--v8-wave": return V8Wave.Run(gameRoot,args);
            case "--v8-audit-turns": return V8TurnAudit.Run(gameRoot, args);
            case "--v8-open-matches": return V8OpenLeague.Run(gameRoot, args);
            case "--v8-revisit": return V8Intervention.Run(gameRoot, args);
            case "--v8-replay-probe": return V8ContractProbe.Replay(gameRoot, GetOpt(args, "--out", null));
            case "--v8-contract-probe":
                return V8ContractProbe.Run(gameRoot, int.Parse(GetOpt(args, "--seed", "20261212")),
                    GetOpt(args, "--student-ckpt", null), GetOpt(args, "--opponent-ckpt", null),
                    GetOpt(args, "--rule-bank", null), args.Contains("--emit-transitions"));
            case "--v8-self-test":
            {
                string outDir = GetOpt(args, "--out", null);
                int roots = int.Parse(GetOpt(args, "--roots", "4"));
                int seed = int.Parse(GetOpt(args, "--seed", "20261212"));
                var report = V8BlindBenchHarness.RunSelfTestAndGates(gameRoot, roots, 2, 4, seed, outDir);
                Console.WriteLine(JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
                bool pass = report.Gate1IdPermutationInvariant
                    && report.Gate1RulePerturbationResponsive
                    && report.Gate1UnrelatedFragmentsPreserved
                    && report.Gate2ZeroDeltaSelfControl
                    && report.Gate2InfoSetInvariance
                    && report.Gate2ObsBranchAndLoopVerified
                    && report.Gate2EquivRejectionVerified
                    && report.Gate2FirstDivergenceVerified
                    && report.Gate2ConditionalRealStateVerified
                    && report.Gate2HiddenMetaIsolated
                    && report.Gate3VerifiedSamples > 0;
                return pass ? 0 : 1;
            }

            case "--v8-compile-rules":
            {
                if (args.Length < 2) return PrintUsage();
                string outPath = args[1];
                int permSeed = int.Parse(GetOpt(args, "--permute-seed", "0"));
                var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
                var idx = V8RuleCompiler.Compile(pool, null, permSeed);
                Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outPath))!);
                File.WriteAllText(outPath, JsonSerializer.Serialize(idx, V8SampleSerializer.JsonlOptions));
                Console.WriteLine($"[V8] Compiled {idx.Operators.Count} operators (rules_hash={idx.RulesHash}, permute_seed={permSeed}) -> {outPath}");
                return 0;
            }

            case "--v8-synthesize":
            {
                if (args.Length < 2) return PrintUsage();
                string outDir = args[1];
                int maxDepth = int.Parse(GetOpt(args, "--max-depth", "4"));
                int maxPerMode = int.Parse(GetOpt(args, "--max-per-mode", "12"));
                var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
                var idx = V8RuleCompiler.Compile(pool);
                var solver = new V8ConstraintSolver(idx, maxDepth, maxPerMode);
                var cache = solver.BuildOfflineFragmentCache("full_pool");
                Directory.CreateDirectory(outDir);
                File.WriteAllText(Path.Combine(outDir, "rule_index.json"),
                    JsonSerializer.Serialize(idx, V8SampleSerializer.JsonlOptions));
                File.WriteAllText(Path.Combine(outDir, "fragment_cache.json"),
                    JsonSerializer.Serialize(cache, new JsonSerializerOptions { WriteIndented = true }));
                Console.WriteLine($"[V8] Synthesized {cache.Fragments.Count} parameterized fragments (rules_hash={cache.RulesHash}) -> {outDir}");
                return 0;
            }

            case "--v8-collect-paired":
            {
                if (args.Length < 2) return PrintUsage();
                string outDir = args[1];
                int roots = int.Parse(GetOpt(args, "--roots", "16"));
                int screenW = int.Parse(GetOpt(args, "--screen-w", "4"));
                int finalW = int.Parse(GetOpt(args, "--final-w", "16"));
                int seed = int.Parse(GetOpt(args, "--seed", "20261212"));
                int rosterSeed = int.Parse(GetOpt(args, "--roster-seed", "20261212"));
                int decksPerClan = int.Parse(GetOpt(args, "--decks-per-clan", "2"));
                bool disableSynth = args.Contains("--disable-backward-synth");
                string studentCkpt = GetOpt(args, "--student-ckpt", null);
                string opponentCkpt = GetOpt(args, "--opponent-ckpt", null);
                string ruleBankPath = GetOpt(args, "--rule-bank", null);

                Directory.CreateDirectory(outDir);
                var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
                var roster = V8BlindBenchHarness.BuildCleanRoster(pool, decksPerClan: decksPerClan, seed: rosterSeed);
                var fullIdx = V8RuleCompiler.Compile(pool);
                var protocol = new {
                    rules = fullIdx.RulesHash, roster_hash = V8RouteArchive.Roster(roster.Select(x => x.Deck)),
                    deck_count = roster.Count, start = V8ExperimentRoster.Offset(), count = roots, seed, rosterSeed,
                    source = string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("V8_ROSTER_DIR")) ? "generator" : "constructed",
                    screenW, finalW, disableSynth,
                    prefix_budget = int.Parse(GetOpt(args, "--prefix-limit", "48"))
                };
                V8RouteArchive.Save(Path.Combine(outDir,"experiment.json"), protocol);
                string writtenRuleIndexPath = Path.Combine(outDir, "rule_index.json");
                File.WriteAllText(writtenRuleIndexPath,
                    JsonSerializer.Serialize(fullIdx, V8SampleSerializer.JsonlOptions));

                string activeRuleBank = string.IsNullOrWhiteSpace(ruleBankPath) ? writtenRuleIndexPath : ruleBankPath;

                string repoRoot = Path.Exists(Path.Combine(gameRoot, "tools", "reshadow_v8"))
                    ? gameRoot
                    : (Directory.GetParent(gameRoot)?.FullName ?? Directory.GetCurrentDirectory());

                // Strictly fail loudly when a required checkpoint is missing, invalid, or rule-incompatible.
                V8StudentBridge studentBridge = null;
                V8StudentBridge opponentBridge = null;
                try
                {
                    if (!string.IsNullOrWhiteSpace(studentCkpt))
                        studentBridge = new V8StudentBridge(studentCkpt, activeRuleBank, modelId: Path.GetFileNameWithoutExtension(studentCkpt), repoRoot: repoRoot);
                    if (!string.IsNullOrWhiteSpace(opponentCkpt))
                        opponentBridge = new V8StudentBridge(opponentCkpt, activeRuleBank, modelId: Path.GetFileNameWithoutExtension(opponentCkpt), repoRoot: repoRoot);

                    var (samples, hidden, accounting, _, _, firstDivRes, condRealOk) =
                        V8BlindBenchHarness.CollectPairedDatasetInternal(
                            pool,
                            roster,
                            fullIdx.RulesHash,
                            roots,
                            screenW,
                            finalW,
                            seed,
                            disableBackwardSynth: disableSynth,
                            studentBridge: studentBridge,
                            opponentBridge: opponentBridge,
                            runDiagnosticChecks: false, archiveDir: Path.Combine(outDir, "frontier"),
                            priorArchive: GetOpt(args, "--prior-archive", null), rosterSeed: rosterSeed,
                            decksPerClan: decksPerClan, prefixLimit: int.Parse(GetOpt(args, "--prefix-limit", "48")));

                    V8SampleSerializer.WritePairedDatasets(outDir, samples, hidden);
                    File.WriteAllText(
                        Path.Combine(outDir, "collection_accounting.json"),
                        JsonSerializer.Serialize(accounting, new JsonSerializerOptions { WriteIndented = true }));
                    V8BlindBenchHarness.WriteSplitManifest(outDir, samples);

                    Console.WriteLine(
                        $"[V8] Collected {samples.Count} samples ({samples.Count(s => s.Status == "verified")} verified, " +
                        $"exec_trainable={accounting.TrainableExecSamples}, select_trainable={accounting.TrainableSelectSamples}, " +
                        $"first_div={firstDivRes != null}, cond_ok={condRealOk}, " +
                        $"student_calls={accounting.StudentCalls}, student_sha={accounting.StudentCkptSha256}, " +
                        $"grid={accounting.GridCellsCovered}/{accounting.GridCellsTotal}, disable_synth={disableSynth}) -> {outDir}");
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine($"[V8-ERROR] --v8-collect-paired failed: {ex.Message}");
                    return 2;
                }
                finally
                {
                    studentBridge?.Dispose();
                    opponentBridge?.Dispose();
                }
            }

            case "--v8-probe-student":
            {
                if (args.Length < 3) return PrintUsage();
                string ckptA = args[1];
                string ckptB = args[2];
                string ruleBankPath = GetOpt(args, "--rule-bank", null);
                int seed = int.Parse(GetOpt(args, "--seed", "20261212"));
                if (string.IsNullOrWhiteSpace(ruleBankPath))
                {
                    Console.Error.WriteLine("[V8-ERROR] --v8-probe-student requires --rule-bank <rule_index.json>");
                    return 2;
                }

                string repoRoot = Path.Exists(Path.Combine(gameRoot, "tools", "reshadow_v8"))
                    ? gameRoot
                    : (Directory.GetParent(gameRoot)?.FullName ?? Directory.GetCurrentDirectory());

                V8StudentBridge bridgeA = null;
                V8StudentBridge bridgeB = null;
                try
                {
                    bridgeA = new V8StudentBridge(ckptA, ruleBankPath, modelId: "probe_A", repoRoot: repoRoot);
                    bridgeB = new V8StudentBridge(ckptB, ruleBankPath, modelId: "probe_B", repoRoot: repoRoot);

                    var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
                    var view = pool.ToCardPoolView();
                    var roster = V8BlindBenchHarness.BuildCleanRoster(pool, decksPerClan: 1, seed: seed);
                    var st = pool.CreateBattleState(seed, view, loadInstalledContent: false, captureBattleLogs: false);
                    var runner = new MatchRunner(st);
                    runner.StartWithProfiles(0, roster[0].Deck, roster[0].Profile, roster[1].Deck, roster[1].Profile);
                    var fallback = new V8NeutralController();
                    var rng = new Random(seed ^ 0x51A7);
                    while (runner.PendingChoice is { } p0)
                        runner.SubmitChoice(p0.ChoiceId, fallback.ChoosePendingChoice(runner, p0, rng));
                    runner.Mulligan(0, Array.Empty<KernelV3.Vm.RuntimeEntity>());
                    runner.Mulligan(1, Array.Empty<KernelV3.Vm.RuntimeEntity>());
                    runner.ConfirmMulligan();

                    List<PlayerAction> legal = null;
                    for (int guard = 0; guard < 180 && runner.Phase != MatchPhase.Finished; guard++)
                    {
                        if (runner.PendingChoice is { } p)
                        {
                            runner.SubmitChoice(p.ChoiceId, fallback.ChoosePendingChoice(runner, p, rng));
                            continue;
                        }
                        legal = Arena.LegalActions(runner);
                        if (legal.Count >= 2 && runner.State.TurnNumber >= 6 && runner.ActivePlayer == 1)
                            break;
                        if (legal.Count == 0) break;
                        int idx = fallback.ChooseActionIndex(runner, legal, rng);
                        runner.Execute(legal[idx]);
                    }

                    if (legal == null || legal.Count < 2)
                        throw new InvalidOperationException("Could not reach a state with >= 2 legal actions for student probe.");

                    int actor = runner.ActivePlayer;
                    var stateSnap = V8SampleSerializer.CaptureActorObservableState(runner.State, actor);
                    var legalFeats = V8SampleSerializer.CaptureLegalActions(runner.State, legal);

                    var respA = bridgeA.QueryAct(stateSnap, null, null, legalFeats, sessionId: "probe", resetMemory: true);
                    var respB = bridgeB.QueryAct(stateSnap, null, null, legalFeats, sessionId: "probe", resetMemory: true);

                    // P0-06 Session isolation self-control + missing-source loud failure + cross-seat A/A & A/B vs B/A order swap!
                    bool missingSrcRejected = false;
                    try
                    {
                        bridgeA.CloneSession("nonexistent_session_xyz", "should_fail", requireSrc: true);
                    }
                    catch (InvalidOperationException)
                    {
                        missingSrcRejected = true;
                    }

                    bridgeA.CloneSession("probe", "probe_arm_A", requireSrc: true);
                    bridgeA.CloneSession("probe", "probe_arm_B", requireSrc: true);
                    var isoA = bridgeA.QueryAct(stateSnap, null, null, legalFeats, sessionId: "probe_arm_A", resetMemory: false);
                    var isoA2 = bridgeA.QueryAct(stateSnap, null, null, legalFeats, sessionId: "probe_arm_A", resetMemory: false);
                    var isoB = bridgeA.QueryAct(stateSnap, null, null, legalFeats, sessionId: "probe_arm_B", resetMemory: false);
                    bridgeA.DropSession("probe_arm_A");
                    bridgeA.DropSession("probe_arm_B");

                    // Cross-seat neural A/A and A/B vs B/A order-swap check with non-empty prefix on BOTH seats (seat 0 on bridgeA, seat 1 on bridgeB)!
                    var execProbe = new V8PlanExecutor(bridgeA, bridgeB);
                    var evalProbe = new V8PairedEvaluator(execProbe, maxRolloutDecisions: 240, studentBridge: bridgeA, opponentBridge: bridgeB);
                    var p0Ses = "xseat_p0";
                    var p1Ses = "xseat_p1";
                    bridgeA.QueryAct(stateSnap, null, null, legalFeats, sessionId: p0Ses, resetMemory: true);
                    bridgeB.QueryAct(stateSnap, null, null, legalFeats, sessionId: p1Ses, resetMemory: true);
                    var plan0 = new V8PolicyGraph
                    {
                        PlanId = "probe_plan_0",
                        Nodes = new List<V8PolicyNode>
                        {
                            new() { NodeId = 0, Kind = V8NodeKind.Root },
                            new() { NodeId = 1, Kind = V8NodeKind.ActionStep, ActionKind = legal[0].Kind },
                        },
                        OrderEdges = new List<V8PartialOrderEdge> { new() { FromNodeId = 0, ToNodeId = 1, Kind = V8OrderKind.MustPrecede } },
                    };
                    var plan1 = new V8PolicyGraph
                    {
                        PlanId = "probe_plan_1",
                        Nodes = new List<V8PolicyNode>
                        {
                            new() { NodeId = 0, Kind = V8NodeKind.Root },
                            new() { NodeId = 1, Kind = V8NodeKind.ActionStep, ActionKind = legal[legal.Count - 1].Kind },
                        },
                        OrderEdges = new List<V8PartialOrderEdge> { new() { FromNodeId = 0, ToNodeId = 1, Kind = V8OrderKind.MustPrecede } },
                    };
                    string actSes = actor == 0 ? p0Ses : p1Ses;
                    string oppSes = actor == 0 ? p1Ses : p0Ses;
                    var (aaRes, _) = evalProbe.ComparePlansPaired(runner, actor, plan0, plan0, 1, seed + 17, "xseat", "xseat_aa", actSes, oppSes, actorHasHistory: true, oppHasHistory: true);
                    var (abRes, _) = evalProbe.ComparePlansPaired(runner, actor, plan0, plan1, 1, seed + 19, "xseat", "xseat_ab", actSes, oppSes, actorHasHistory: true, oppHasHistory: true);
                    var (baRes, _) = evalProbe.ComparePlansPaired(runner, actor, plan1, plan0, 1, seed + 19, "xseat", "xseat_ba", actSes, oppSes, actorHasHistory: true, oppHasHistory: true);
                    bool neuralAaZero = aaRes.Status == "verified" && aaRes.DeltaAminusB.HasValue && MathF.Abs(aaRes.DeltaAminusB.Value) < 1e-6f;
                    bool neuralOrderSwapExact = abRes.Status == "verified" && baRes.Status == "verified"
                        && abRes.DeltaAminusB.HasValue && baRes.DeltaAminusB.HasValue
                        && MathF.Abs(abRes.DeltaAminusB.Value + baRes.DeltaAminusB.Value) < 1e-6f;

                    bridgeA.DropSession(p0Ses);
                    bridgeB.DropSession(p1Ses);
                    bridgeA.DropSession("probe");
                    bridgeB.DropSession("probe");

                    float isoDrift = 0f;
                    for (int i = 0; i < Math.Min(isoA.Logits.Length, isoB.Logits.Length); i++)
                        isoDrift = Math.Max(isoDrift, Math.Abs(isoA.Logits[i] - isoB.Logits[i]));

                    float maxDiff = 0f;
                    int len = Math.Min(respA.Logits.Length, respB.Logits.Length);
                    for (int i = 0; i < len; i++)
                        maxDiff = Math.Max(maxDiff, Math.Abs(respA.Logits[i] - respB.Logits[i]));

                    var probeOut = new
                    {
                        ckpt_a_sha256 = respA.CkptSha256,
                        ckpt_b_sha256 = respB.CkptSha256,
                        actor_seat = actor,
                        legal_count = legalFeats.Count,
                        action_a = respA.ActionIndex,
                        action_b = respB.ActionIndex,
                        actions_differ = respA.ActionIndex != respB.ActionIndex,
                        logits_a = respA.Logits,
                        logits_b = respB.Logits,
                        max_logit_diff = maxDiff,
                        logits_differ = maxDiff > 1e-6f,
                        session_isolation_max_drift = isoDrift,
                        session_isolation_exact_zero = isoDrift == 0f,
                        missing_source_rejected = missingSrcRejected,
                        neural_aa_zero_delta = neuralAaZero,
                        neural_ab_delta = abRes.DeltaAminusB,
                        neural_ba_delta = baRes.DeltaAminusB,
                        neural_order_swap_exact = neuralOrderSwapExact,
                        calls_a = bridgeA.CallCount,
                        calls_b = bridgeB.CallCount,
                    };
                    Console.WriteLine(JsonSerializer.Serialize(probeOut, new JsonSerializerOptions { WriteIndented = true }));
                    return (maxDiff > 1e-6f && isoDrift == 0f && missingSrcRejected && neuralAaZero && neuralOrderSwapExact) ? 0 : 1;
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine($"[V8-ERROR] --v8-probe-student failed: {ex.Message}");
                    return 2;
                }
                finally
                {
                    bridgeA?.Dispose();
                    bridgeB?.Dispose();
                }
            }

            default:
                return PrintUsage();
        }
    }

    private static string GetOpt(string[] args, string flag, string defaultValue)
    {
        for (int i = 0; i < args.Length - 1; i++)
            if (args[i] == flag)
                return args[i + 1];
        return defaultValue;
    }

    private static int PrintUsage()
    {
        Console.Error.WriteLine("Reshadow V8 CLI:");
        Console.Error.WriteLine("  --v8-contract-probe [--seed S] [--emit-transitions] [--student-ckpt A --opponent-ckpt B --rule-bank INDEX]");
        Console.Error.WriteLine("  --v8-self-test [--out DIR] [--roots N] [--seed S]");
        Console.Error.WriteLine("  --v8-compile-rules <out_rule_index.json> [--permute-seed N]");
        Console.Error.WriteLine("  --v8-synthesize <out_dir> [--max-depth D] [--max-per-mode M]");
        Console.Error.WriteLine("  --v8-collect-paired <out_dir> [--roots N] [--screen-w W1] [--final-w W2] [--seed S] [--decks-per-clan D] [--disable-backward-synth] [--student-ckpt PATH] [--opponent-ckpt PATH] [--rule-bank PATH]");
        Console.Error.WriteLine("  --v8-probe-student <ckptA> <ckptB> --rule-bank <rule_index.json> [--seed S]");
        return 2;
    }
}
