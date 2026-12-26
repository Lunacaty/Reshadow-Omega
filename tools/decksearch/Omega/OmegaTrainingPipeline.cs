using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

public sealed record BernsteinInterval(int Pairs, double Mean, double Variance, double Low95, double High95);

public static class EmpiricalBernstein
{
    public static BernsteinInterval Compute(IReadOnlyList<double> pairScores, double delta = 0.05)
    {
        int n = pairScores.Count;
        if (n == 0) return new(0, 0.5, 0.0, 0.0, 1.0);
        double mean = pairScores.Average();
        if (n < 2) return new(n, mean, 0.0, 0.0, 1.0);

        double varSum = 0;
        for (int i = 0; i < n; i++)
        {
            double d = pairScores[i] - mean;
            varSum += d * d;
        }
        double sampleVar = varSum / (n - 1);

        // Split the error budget before intersecting two fixed-look confidence intervals.
        // Maurer–Pontil empirical Bernstein (union over both tails), plus Hoeffding.
        double logEb = Math.Log(8.0 / delta);
        double ebRadius = Math.Sqrt(2.0 * sampleVar * logEb / n) + 7.0 * logEb / (3.0 * (n - 1));
        double hoeffdingRadius = Math.Sqrt(Math.Log(4.0 / delta) / (2.0 * n));
        double radius = Math.Min(ebRadius, hoeffdingRadius);

        return new BernsteinInterval(
            n,
            Math.Round(mean, 4),
            Math.Round(sampleVar, 4),
            Math.Round(Math.Max(0.0, mean - radius), 4),
            Math.Round(Math.Min(1.0, mean + radius), 4));
    }
}

public sealed record AblationMatchupSummary(
    string Challenger,
    string Defender,
    int Games,
    int Wins,
    int Draws,
    int Losses,
    BernsteinInterval Interval,
    int RequestedGames = 0,
    int InvalidGames = 0,
    IReadOnlyList<OmegaDuelBlock> Blocks = null,
    IReadOnlyList<OmegaStratum> Strata = null,
    bool? CompleteCoverage = null,
    string ConfidenceMethod = null);

public sealed record OmegaMatchBehavior(int Turns, int LethalTurnDamage, bool SpecialWin = false);

public sealed record OmegaDuelBlock(int Index, int Seed, string DeckA, string DeckB,
    string ClanA, string ClanB, int[] Winners, double WallSeconds, OmegaReplayReference[] Replays = null,
    OmegaMatchBehavior[] Behaviors = null);

public sealed record OmegaTrainingReport(
    string PoolId,
    string[] EnabledPacks,
    int CardCount,
    int[] HeldOutZeroShotCardIds,
    JsonElement Stage4BootstrapMetrics,
    IReadOnlyList<JsonElement> Stage5RnadMetrics,
    AblationMatchupSummary PureNetVsLegacyGreedy,
    AblationMatchupSummary ReshadowZeroVsLegacyGreedy,
    AblationMatchupSummary ReshadowZeroVsPureNet,
    AblationMatchupSummary ReshadowZeroVsShallowTeacher,
    AblationMatchupSummary ZeroShotAstMaskedVsFullNet,
    int TacticalPuzzlesPassed,
    int TacticalPuzzlesTotal,
    string ExportedRnetPath,
    double TotalElapsedSeconds,
    IReadOnlyList<GateOutcome> Gates = null,
    string ProtocolVersion = null,
    AblationMatchupSummary Stage4PureNetVsLegacy = null,
    TacticalReview TacticalEvidence = null);

public sealed record GateOutcome(string Gate, string Requirement, double? Measured, bool Passed, string Status = null);

internal sealed record TrainingExclusions(int[] CardIds, int[][] CoreCombinations);

internal static class OmegaTrainingPipeline
{
    private static void RunLearner(List<string> arguments)
    {
        int output = arguments.IndexOf("--out-ckpt");
        string columns = Environment.GetEnvironmentVariable("OMEGA_TRAIN_COLUMN_CACHE");
        if (columns != "0")
            arguments.AddRange(["--columnar-cache", string.IsNullOrWhiteSpace(columns)
                ? Path.Combine(Path.GetDirectoryName(arguments[output + 1])!, "column-cache") : columns]);
        if (Environment.GetEnvironmentVariable("OMEGA_TRAIN_PRELOAD") == "1") arguments.Add("--preload-training");
        else if (Environment.GetEnvironmentVariable("OMEGA_TRAIN_PREFETCH") != "0") arguments.Add("--auto-prefetch-training");
        arguments.AddRange(["--use-muon", "--ema-decay", "0.995"]);
        if (Environment.GetEnvironmentVariable("OMEGA_EARLY_STOP_PATIENCE") != "0")
            arguments.AddRange(["--early-stop-patience",
                string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("OMEGA_EARLY_STOP_PATIENCE"))
                    ? "3" : Environment.GetEnvironmentVariable("OMEGA_EARLY_STOP_PATIENCE")!]);
        // 264.md P0-3：删除硬编码 192d/6h/4L，默认继承 omega_core.py V5 (256d/8h/6L)，仅在显式配置环境变量时覆盖
        if (!arguments.Contains("--init-ckpt"))
        {
            string dm = Environment.GetEnvironmentVariable("OMEGA_D_MODEL");
            string nh = Environment.GetEnvironmentVariable("OMEGA_N_HEADS");
            string nl = Environment.GetEnvironmentVariable("OMEGA_N_LAYERS");
            if (!string.IsNullOrWhiteSpace(dm)) arguments.AddRange(["--d-model", dm]);
            if (!string.IsNullOrWhiteSpace(nh)) arguments.AddRange(["--n-heads", nh]);
            if (!string.IsNullOrWhiteSpace(nl)) arguments.AddRange(["--n-layers", nl]);
        }
        string resumeDirectory = Environment.GetEnvironmentVariable("OMEGA_RESUME_TRAINING_FROM");
        if (!string.IsNullOrWhiteSpace(resumeDirectory))
        {
            if (!Directory.Exists(resumeDirectory))
                throw new DirectoryNotFoundException("OMEGA_RESUME_TRAINING_FROM does not exist.");
            string state = Path.Combine(resumeDirectory, Path.GetFileName(arguments[output + 1]) + ".training-state.pt");
            if (File.Exists(state)) arguments.AddRange(["--resume-training-state", state]);
        }
        Stage3SelfTest.RunPython(arguments);
    }
    private static readonly List<GateOutcome> _gates = new();

    internal static OmegaTrajectoryShards CaptureShards(string path, OmegaEncoder encoder, IReadOnlyList<Candidate> decks,
        string kind, int games, int seed, IReadOnlySet<int> excluded, string[] weights = null, string previous = null,
        object semantics = null, int[][] excludedCores = null)
    {
        string plan = Environment.GetEnvironmentVariable("OMEGA_EXCLUSION_PLAN");
        if (excludedCores == null && !string.IsNullOrWhiteSpace(plan))
            excludedCores = JsonSerializer.Deserialize<TrainingExclusions>(File.ReadAllText(plan), SearchSettings.JsonOptions)?.CoreCombinations;
        string resume = Environment.GetEnvironmentVariable("OMEGA_RESUME_TRAJECTORIES_FROM");
        if (previous == null && !string.IsNullOrWhiteSpace(resume))
        {
            if (!Directory.Exists(resume)) throw new DirectoryNotFoundException("OMEGA_RESUME_TRAJECTORIES_FROM does not exist.");
            string candidate = Path.Combine(resume, Path.GetFileName(path));
            if (Directory.Exists(candidate + ".episodes")) previous = candidate;
        }
        var inputs = new { kind, games, seed, weights, semantics, excludedCores,
            bank = encoder.BuildAstBank(), decks = decks.Select(OmegaEvidence.DescribeDeck).ToArray(),
            excluded = excluded?.Order().ToArray(), runtime = OmegaEvidence.RuntimeIdentity() };
        OmegaResearchRun.WriteJson(path + ".capture.json", inputs);
        int[][] indices = (excludedCores ?? []).Select(core => core.Select(id => encoder.CardIdToIndex[id]).ToArray()).ToArray();
        indices = indices.Concat((excluded ?? new HashSet<int>()).Select(id => new[] { encoder.CardIdToIndex[id] })).ToArray();
        return new(path, encoder.NumCards, inputs, previous, indices);
    }

    private static void RecordGate(string repoRoot, GateOutcome outcome)
    {
        lock (_gates) _gates.Add(outcome);
        ProgressDocLogger.Log(repoRoot,
            $"[GATE {outcome.Status}] {outcome.Gate}: {outcome.Measured:0.####} ({outcome.Requirement})");
    }

    private static readonly string[] SevenClans =
        ["精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者"];

    internal static int CollectReplayFixture(int games, int workers, int seed)
    {
        if (games < 2 || workers is < 1 or > 128)
            throw new ArgumentException("Replay capture needs at least two games and 1–128 workers.");
        string root = Stage1SelfTest.FindGameRoot();
        string repo = Directory.GetParent(root)!.FullName;
        string run = OmegaResearchRun.CreateRunDirectory(root, "replay");
        var settings = CreateStandardSubsetSettings(root);
        var pools = Enumerable.Range(0, workers).Select(_ => settings.LoadPool(root)).ToArray();
        var pool = pools[0];
        var encoder = new OmegaEncoder(pool);
        var heldOut = SelectHeldOutZeroShotCardIds(pool);
        var (decks, _) = BuildDisjointTrainAndHoldoutDecks(pool, pool.ToCardPoolView(), settings, encoder, heldOut);
        var profiles = encoder.SemanticProfiles.ToDictionary();
        string modelPath = Path.Combine(root, "tools", "decksearch", "models", "sv2_01_omega.rnet");
        string bc = Path.Combine(run, "bc.otraj");
        string dagger = Path.Combine(run, "dagger.otraj");
        encoder.SaveAstBankJson(Path.Combine(run, "ast-bank.json"));
        ProgressDocLogger.Log("", $"Omega replay fixture {run}");
        using var model = new NativeSimdInferencer(modelPath);
        int bcRows = CollectTeacherTrajectoriesStreaming(repo, pools, encoder, profiles, decks,
            games, Seeds.Combine(seed, 101), bc, heldOut);
        int daggerRows = CollectDaggerInteractiveTrajectories(repo, pools, encoder, profiles, model, decks,
            games, Seeds.Combine(seed, 102), dagger, heldOut);
        OmegaResearchRun.WriteJson(Path.Combine(run, "manifest.json"), new
        {
            gamesPerSource = games, seed, workers, bcRows, daggerRows,
            bcSha256 = OmegaResearchRun.HashFile(bc), daggerSha256 = OmegaResearchRun.HashFile(dagger),
            modelSha256 = OmegaResearchRun.HashFile(modelPath),
            executableSha256 = OmegaResearchRun.HashFile(typeof(OmegaTrainingPipeline).Assembly.Location),
            zeroShotIndices = heldOut.Order().Select(id => encoder.CardIdToIndex[id]).ToArray()
        });
        ProgressDocLogger.Log("", $"Omega replay fixture committed BC={bcRows} DAgger={daggerRows}");
        return 0;
    }

    internal static int CollectDrillFixture(int count, int workers)
    {
        if (count < 1 || workers is < 1 or > 128) throw new ArgumentException("Invalid drill budget.");
        string root = Stage1SelfTest.FindGameRoot();
        string output = OmegaResearchRun.CreateRunDirectory(root, "drill-fixture");
        var settings = CreateStandardSubsetSettings(root);
        var pools = Enumerable.Range(0, workers).Select(_ => settings.LoadPool(root)).ToArray();
        var encoder = new OmegaEncoder(pools[0]);
        var heldOut = SelectHeldOutZeroShotCardIds(pools[0]);
        var (decks, _) = BuildDisjointTrainAndHoldoutDecks(pools[0], pools[0].ToCardPoolView(), settings, encoder, heldOut);
        encoder.SaveAstBankJson(Path.Combine(output, "ast-bank.json"));
        using var telemetry = new OmegaTiming();
        using var process = Process.GetCurrentProcess();
        var cpuStart = process.TotalProcessorTime;
        long allocations = GC.GetTotalAllocatedBytes();
        var pauseStart = GC.GetTotalPauseDuration();
        var collections = Enumerable.Range(0, 3).Select(GC.CollectionCount).ToArray();
        var watch = Stopwatch.StartNew();
        int rows = CollectGenericTacticalDrills(pools, pools[0].ToCardPoolView(), encoder,
            encoder.SemanticProfiles.ToDictionary(), decks, Path.Combine(output, "drills.otraj"), count, heldOut);
        OmegaResearchRun.WriteJson(Path.Combine(output, "result.json"), new { count, workers, rows,
            seconds = watch.Elapsed.TotalSeconds, cpuSeconds = (process.TotalProcessorTime - cpuStart).TotalSeconds,
            allocatedBytes = GC.GetTotalAllocatedBytes() - allocations, availableProcessors = Environment.ProcessorCount,
            serverGc = System.Runtime.GCSettings.IsServerGC, gcPauseSeconds = (GC.GetTotalPauseDuration() - pauseStart).TotalSeconds,
            collections = Enumerable.Range(0, 3).Select(g => GC.CollectionCount(g) - collections[g]).ToArray(),
            profile = telemetry.Snapshot(), sha256 = OmegaResearchRun.HashFile(Path.Combine(output, "drills.otraj")) });
        ProgressDocLogger.Log("", "Drill fixture " + output);
        return 0;
    }

    private static CardPoolRuntime[] LoadPoolsParallel(Func<CardPoolRuntime> loadPool, int count)
    {
        var pools = new CardPoolRuntime[count];
        Parallel.For(0, count, i => pools[i] = loadPool());
        return pools;
    }

    public static OmegaTrainingReport RunCleanStage5Refinement(string inputRun = null, bool verbose = true)
    {
        lock (_gates) _gates.Clear();
        var totalSw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        inputRun = Path.GetFullPath(inputRun ?? Path.Combine(gameRoot, ".omega-work"));
        string workDir = OmegaResearchRun.CreateRunDirectory(gameRoot, "refine");
        ProgressDocLogger.Log("", $"Omega refinement run {workDir}");
        string astBankPath = Path.Combine(workDir, "sv2_01_ast_bank.json");

        var settings = CreateStandardSubsetSettings(gameRoot);
        int workers = Math.Clamp(Environment.ProcessorCount, 4, 16);
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), workers);
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();
        Dictionary<string, int> inputVocab = null;
        string inputAstBankPath = Path.Combine(inputRun, "sv2_01_ast_bank.json");
        if (File.Exists(inputAstBankPath))
        {
            using var bankDoc = JsonDocument.Parse(File.ReadAllText(inputAstBankPath));
            if (bankDoc.RootElement.TryGetProperty("tokenVocab", out var vocabEl) && vocabEl.ValueKind == JsonValueKind.Object)
            {
                inputVocab = new Dictionary<string, int>(StringComparer.Ordinal);
                foreach (var prop in vocabEl.EnumerateObject())
                    inputVocab[prop.Name] = prop.Value.GetInt32();
            }
        }
        var encoder = new OmegaEncoder(masterPool, inputVocab);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);
        encoder.SaveAstBankJson(astBankPath);

        var heldOutCardIds = SelectHeldOutZeroShotCardIds(masterPool);
        int[][] excludedCores = [];
        string originalRosterPath = Path.Combine(inputRun, "rosters.json");
        if (File.Exists(originalRosterPath))
        {
            using var original = JsonDocument.Parse(File.ReadAllText(originalRosterPath));
            if (original.RootElement.TryGetProperty("heldOutCardIds", out var reserved))
                heldOutCardIds = reserved.EnumerateArray().Select(x => x.GetInt32()).ToHashSet();
            if (original.RootElement.TryGetProperty("heldOutCoreCombinations", out var combos))
                excludedCores = combos.Deserialize<int[][]>(SearchSettings.JsonOptions) ?? [];
        }
        var (trainDecks, heldOutDecks) = BuildDisjointTrainAndHoldoutDecks(masterPool, masterView, settings, encoder,
            heldOutCardIds, excludedCores);
        OmegaResearchRun.WriteJson(Path.Combine(workDir, "rosters.json"), new
        {
            train = trainDecks.Select(d => new { d.Key, d.Deck }),
            holdout = heldOutDecks.Select(d => new { d.Key, d.Deck }),
            heldOutCardIds = heldOutCardIds.Order(),
            heldOutCoreCombinations = excludedCores
        });
        var zeroShotIndices = heldOutCardIds
            .Where(cid => encoder.CardIdToIndex.ContainsKey(cid))
            .Select(cid => encoder.CardIdToIndex[cid].ToString())
            .ToArray();

        string bootTrajPath = Path.Combine(inputRun, "stage4_bootstrap.otraj");
        string drillTrajPath = Path.Combine(workDir, "stage4_tactical_drills.otraj");
        string daggerTrajPath = Path.Combine(inputRun, "stage4_dagger.otraj");
        string stage4Ckpt = Path.Combine(inputRun, "stage4_bootstrap.pt");
        string stage4Rnet = Path.Combine(inputRun, "stage4_bootstrap.rnet");
        string stage4MetricsPath = Path.Combine(inputRun, "stage4_metrics.json");
        string trainPy = Path.Combine(repoRoot, "tools", "reshadow_omega", "train_omega.py");

        string[] requiredIntermediates = [bootTrajPath, daggerTrajPath, stage4Ckpt, stage4Rnet, stage4MetricsPath];
        var missingFiles = requiredIntermediates.Where(f => !File.Exists(f)).Select(Path.GetFileName).ToArray();
        if (missingFiles.Length > 0)
            throw new InvalidOperationException(
                $"缺少 Stage 4 中间缓存文件（{string.Join(", ", missingFiles)}），无法直接运行增量精调 --refine-v6；请使用 --train-omega 执行完整课程训练。");

        // 重新导出含最新 EndTurn 保留特征且严格排除零样本留出卡的通用战术演练集 (900 步，耗时 <2s)
        CollectGenericTacticalDrills(workerPools, masterView, encoder, sharedProfiles, trainDecks, drillTrajPath, count: 900,
            zeroShotExcludedIds: heldOutCardIds, excludedCores: excludedCores);

        var stage4Json = JsonDocument.Parse(File.ReadAllText(stage4MetricsPath)).RootElement.Clone();
        RecordGate(repoRoot, OmegaEvaluationProtocol.BeliefGate(stage4Json));

        // Step A: 对阵强集束教师 (w=5, d=4) 的高强度 DAgger 在线实战纠偏 (260 局)，专门提升对阵深度搜索对手的防守与交换质量！
        string strongDaggerPath = Path.Combine(workDir, "stage5_strong_dagger.otraj");
        var swPhase = Stopwatch.StartNew();
        using (var baseSimd = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, stage4Ckpt, stage4Rnet,
            encoder.NumCards, preferCuda: true, encoder: encoder))
        {
            ProgressDocLogger.Log(repoRoot, "[Refine-A] 启动 260 局对阵强集束教师(w=5,d=4)的高阶 DAgger 在线纠偏采样...");
            int sdSteps = CollectStrongTeacherDagger(repoRoot, workerPools, encoder, sharedProfiles, baseSimd, trainDecks, 260, 520000, strongDaggerPath,
                zeroShotExcludedIds: heldOutCardIds);
            ProgressDocLogger.Log(repoRoot, $"[Refine-A] 产出 {sdSteps} 个高阶纠偏状态步 ({swPhase.Elapsed.TotalSeconds:F1}s)，执行 CUDA 聚合更新...");
        }

        string midCkpt = Path.Combine(workDir, "stage5_clean_mid.pt");
        string midRnet = Path.Combine(workDir, "stage5_clean_mid.rnet");
        string midMetrics = Path.Combine(workDir, "stage5_clean_mid_metrics.json");
        var midArgs = new List<string>
        {
            trainPy, "--ast-bank", astBankPath,
            "--traj-files", bootTrajPath, drillTrajPath, daggerTrajPath, strongDaggerPath,
            "--init-ckpt", stage4Ckpt,
            "--rnad-anchor", stage4Ckpt,
            "--rnad-kl", "0.03",
            "--out-ckpt", midCkpt,
            "--out-rnet", midRnet,
            "--out-metrics", midMetrics,
            "--epochs", "12",
            "--batch-size", "256",
            "--lr", "0.0011",
            "--seed", "20260425",
            "--zero-shot-indices"
        };
        midArgs.AddRange(zeroShotIndices);
        RunLearner(midArgs);

        // Step B: 使用修复了 CRN 同随机种子对比与对称神经对手推演的 GumbelSearchPilot 运行 220 局纯净联赛自对弈！
        swPhase.Restart();
        string cleanGumbelPath = Path.Combine(workDir, "stage5_clean_gumbel.otraj");
        using (var midInferencer = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, midCkpt, midRnet, encoder.NumCards, preferCuda: true, encoder: encoder))
        using (var anchorSimd = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, stage4Ckpt, stage4Rnet,
            encoder.NumCards, preferCuda: true, encoder: encoder))
        {
            ProgressDocLogger.Log(repoRoot, $"[Refine-B] 使用 {midInferencer.BackendName} 运行 220 局修复版 CRN-Gumbel 信念采样联赛自对弈...");
            int cgSteps = CollectGumbelSelfPlayStreaming(repoRoot, workerPools, encoder, sharedProfiles, midInferencer,
                anchorSimd, trainDecks, 220, 620000, cleanGumbelPath, heldOutCardIds, excludedCores);
            ProgressDocLogger.Log(repoRoot, $"[Refine-B] 产出 {cgSteps} 个纯净 Gumbel 改进步 ({swPhase.Elapsed.TotalSeconds:F1}s)，执行最终 R-NaD 更新...");
        }

        string finalCkpt = Path.Combine(workDir, "stage5_clean_final.pt");
        string finalRnet = Path.Combine(workDir, "stage5_clean_final.rnet");
        string finalMetrics = Path.Combine(workDir, "stage5_clean_final_metrics.json");
        var finArgs = new List<string>
        {
            trainPy, "--ast-bank", astBankPath,
            "--traj-files", drillTrajPath, daggerTrajPath, strongDaggerPath, cleanGumbelPath,
            "--replay-bc-file", bootTrajPath,
            "--replay-bc-fraction", "0.15",
            "--init-ckpt", midCkpt,
            "--rnad-anchor", midCkpt,
            "--rnad-kl", "0.05",
            "--out-ckpt", finalCkpt,
            "--out-rnet", finalRnet,
            "--out-metrics", finalMetrics,
            "--epochs", "10",
            "--batch-size", "256",
            "--lr", "0.0007",
            "--seed", "20260426",
            "--zero-shot-indices"
        };
        finArgs.AddRange(zeroShotIndices);
        RunLearner(finArgs);

        string finalProdRnet = finalRnet;
        string finalProdCkpt = finalCkpt;

        var rnadMetricsList = new List<JsonElement>
        {
            JsonDocument.Parse(File.ReadAllText(midMetrics)).RootElement.Clone(),
            JsonDocument.Parse(File.ReadAllText(finalMetrics)).RootElement.Clone(),
        };

        using var finalInferencer = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, finalProdCkpt, finalProdRnet, encoder.NumCards, preferCuda: true, encoder: encoder);

        var pureNetVsLegacy = EvaluatePairedDuel(
            "Pure ReshadowNet (0-Search)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 315000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 0, enableExactLethalVerifier: false),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
            evidenceDirectory: Path.Combine(workDir, "duels", "pureNetVsLegacy"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.FinalPolicy, pureNetVsLegacy));

        var zeroVsLegacy = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 365000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsLegacy"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);

        var zeroVsPureNet = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Pure ReshadowNet (0-Search)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 395000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 0, enableExactLethalVerifier: false),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsPureNet"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);

        var zeroVsTeacher = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Gen-0 Symbolic Beam Teacher (w=5,d=4)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 710000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new BootstrapBeamTeacher(rt, d.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsTeacher"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Teacher, zeroVsTeacher));

        var puzzleRes = TacticalBenchmarkSuite.EvaluateAll(masterPool,
            (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d, simulationBudget: 16, enableExactLethalVerifier: true), verbose: verbose);
        int puzzlesPassed = puzzleRes.Count(p => p.Passed);
        RecordGate(repoRoot, OmegaEvaluationProtocol.TacticsGate(TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath))));

        var zeroShotVsFull = EvaluateSeenIdAblation(
            repoRoot, workDir, astBankPath, finalProdCkpt, finalProdRnet,
            workerPools, masterPool, masterView, settings, encoder, heldOutCardIds, heldOutDecks);
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Mask, zeroShotVsFull));

        totalSw.Stop();
        GateOutcome[] gateSnapshot;
        lock (_gates) gateSnapshot = _gates.ToArray();
        int gatesPassed = gateSnapshot.Count(g => g.Passed);

        var report = new OmegaTrainingReport(
            masterPool.PoolId, settings.EnabledPacks, encoder.NumCards, heldOutCardIds.OrderBy(x => x).ToArray(),
            stage4Json, rnadMetricsList, pureNetVsLegacy, zeroVsLegacy, zeroVsPureNet, zeroVsTeacher, zeroShotVsFull,
            puzzlesPassed, puzzleRes.Count, finalProdRnet, Math.Round(totalSw.Elapsed.TotalSeconds, 2),
            gateSnapshot, OmegaEvaluationProtocol.Version, TacticalEvidence: TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath)));

        string reportPath = Path.Combine(workDir, "refinement-report.json");
        File.WriteAllText(reportPath, JsonSerializer.Serialize(report, SearchSettings.JsonOptions));
        ProgressDocLogger.Log(repoRoot,
            $"[Refine 考核汇总 {gatesPassed}/{gateSnapshot.Length}] PureNet={pureNetVsLegacy.Interval.Mean:P1} | ZeroVsLegacy={zeroVsLegacy.Interval.Mean:P1} | ZeroVsTeacher={zeroVsTeacher.Interval.Mean:P1} | Puzzles={puzzlesPassed}/12 | ZeroShot={zeroShotVsFull.Interval.Mean:P1}");
        return report;
    }

    private static int CollectStrongTeacherDagger(
        string repoRoot, CardPoolRuntime[] workerPools, OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles, IOmegaInferencer studentNet,
        IReadOnlyList<Candidate> decks, int games, int baseSeed, string outPath,
        IReadOnlySet<int> zeroShotExcludedIds = null)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var zsMask = zeroShotExcludedIds != null ? new HashSet<int>(zeroShotExcludedIds) : null;
        int totalSteps = 0, completedGames = 0;
        var writeLock = new object();
        var shards = CaptureShards(outPath, encoder, decks, "strong-dagger", games, baseSeed, zeroShotExcludedIds, [studentNet.WeightFingerprint]);

        int nextGame = -1;
        Parallel.ForEachAsync(Enumerable.Range(0, workerPools.Length), new ParallelOptions { MaxDegreeOfParallelism = workerPools.Length }, async (w, token) =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int g; (g = Interlocked.Increment(ref nextGame)) < games;)
            {
                int seed = Seeds.Combine(baseSeed, g);
                var d0 = decks[(g * 5 + 2) % decks.Count];
                int restored = shards.Restore(g, seed);
                if (restored > 0)
                {
                    System.Threading.Interlocked.Add(ref totalSteps, restored);
                    System.Threading.Interlocked.Increment(ref completedGames);
                    continue;
                }
                var d1 = decks[(g * 3 + 1) % decks.Count];
                var steps = new List<TrajectoryStepRecord>(48);
                var dagger = new DaggerInteractiveAgent(rt, encoder, studentNet, d0.Deck, sharedProfiles, steps, studentActionProb: 0.55, expertBeamWidth: 5, expertMaxDepth: 4, maskedZeroShotCardIds: zsMask);
                ITacticalAgent foe = (g % 2 == 0)
                    ? new BootstrapBeamTeacher(rt, d1.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1)
                    : new LegacyPilotAdapter(new Pilot(d1.Ai, Seeds.Combine(seed, 55)));

                var (_, winner) = await PlayAndRecordMatchAsync(rt, vw, encoder, d0, d1, dagger, foe, seed, g & 1, false, false, steps,
                    maskedZeroShotCardIds: zsMask, cancellation: token).ConfigureAwait(false);
                if (steps.Count > 0 && winner is 0 or 1 or -2)
                {
                    if (!shards.Commit(g, seed, steps, winner)) continue;
                    lock (writeLock)
                    {
                        totalSteps += steps.Count;
                        int done = ++completedGames;
                        if (done % 65 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Refine-A 高阶 DAgger 进度：{done}/{games} 局 ({totalSteps} 步)");
                    }
                }
            }
        }).GetAwaiter().GetResult();
        RequireHealthyInference(studentNet);
        shards.Assemble(games, baseSeed);
        return totalSteps;
    }

    /// <summary>
    /// 独立轻量考核入口（纯 CPU NativeSIMD，零 GPU 占用）：
    /// 让指定 .rnet 纯裸网络 (0-Search) 与旧贪心 AI 在 14 套真实天梯构筑上打 blocks*4 局并输出 JSON。
    /// </summary>
    public static int RunQuickHeadToHeadEval(string rnetA, string rnetB, int blocks = 32, int sims = 0, int workers = 16)
    {
        if (!File.Exists(rnetA) || !File.Exists(rnetB))
        {
            Console.Error.WriteLine($"[HeadToHead] 找不到模型文件：{rnetA} 或 {rnetB}");
            return 1;
        }
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = CreateStandardSubsetSettings(gameRoot);
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), Math.Clamp(workers, 1, 24));
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();

        string dir = Path.GetDirectoryName(Path.GetFullPath(rnetA)) ?? "";
        string astBank = Path.Combine(dir, "sv2_01_ast_bank.json");
        Dictionary<string, int> vocab = null;
        if (File.Exists(astBank))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(astBank));
            if (doc.RootElement.TryGetProperty("tokenVocab", out var tv))
            {
                vocab = new Dictionary<string, int>(StringComparer.Ordinal);
                foreach (var prop in tv.EnumerateObject()) vocab[prop.Name] = prop.Value.GetInt32();
            }
        }
        var encoder = vocab != null ? new OmegaEncoder(masterPool, vocab) : new OmegaEncoder(masterPool);
        var ladder = LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);
        using var infA = new NativeSimdInferencer(rnetA);
        using var infB = new NativeSimdInferencer(rnetB);
        string nameA = Path.GetFileNameWithoutExtension(rnetA);
        string nameB = Path.GetFileNameWithoutExtension(rnetB);
        var summary = EvaluatePairedDuel(
            $"{nameA} (N={sims})",
            $"{nameB} (N={sims})",
            workerPools,
            ladder,
            pairCount: Math.Max(1, blocks),
            baseSeed: 360000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, infA, d.Deck,
                simulationBudget: sims, enableExactLethalVerifier: sims > 0),
            makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, infB, d.Deck,
                simulationBudget: sims, enableExactLethalVerifier: sims > 0));
        Console.WriteLine($"[HeadToHead] {nameA} vs {nameB} (N={sims}, {blocks * 4} 局): {summary.Interval.Mean:P1} [{summary.Interval.Low95:P1}, {summary.Interval.High95:P1}] ({sw.Elapsed.TotalSeconds:F1}s)");
        return 0;
    }

    public static int RunQuickVsLegacyEval(string rnetPath, int blocks = 32, int workers = 6, string outJson = null)
    {
        if (!File.Exists(rnetPath))
        {
            Console.Error.WriteLine($"[QuickEval] 找不到模型文件：{rnetPath}");
            return 1;
        }
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = CreateStandardSubsetSettings(gameRoot);
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), Math.Clamp(workers, 1, 16));
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();

        string dir = Path.GetDirectoryName(Path.GetFullPath(rnetPath)) ?? "";
        string astBank = Path.Combine(dir, "sv2_01_ast_bank.json");
        Dictionary<string, int> vocab = null;
        if (File.Exists(astBank))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(astBank));
            if (doc.RootElement.TryGetProperty("tokenVocab", out var tv))
            {
                vocab = new Dictionary<string, int>(StringComparer.Ordinal);
                foreach (var prop in tv.EnumerateObject()) vocab[prop.Name] = prop.Value.GetInt32();
            }
        }
        var encoder = vocab != null ? new OmegaEncoder(masterPool, vocab) : new OmegaEncoder(masterPool);
        var ladder = LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);
        if (ladder.Count < 2)
        {
            Console.Error.WriteLine("[QuickEval] 真实天梯构筑不足 2 套。");
            return 1;
        }
        using var inf = new NativeSimdInferencer(rnetPath);
        string label = Path.GetFileNameWithoutExtension(rnetPath);
        var summary = EvaluatePairedDuel(
            $"{label} PureNet (0-Search)",
            "Legacy Greedy Pilot",
            workerPools,
            ladder,
            pairCount: Math.Max(1, blocks),
            baseSeed: 350000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, inf, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));
        double elapsed = sw.Elapsed.TotalSeconds;
        Console.WriteLine($"[QuickEval] {label} vs Legacy ({blocks * 4} 局): {summary.Interval.Mean:P1} [{summary.Interval.Low95:P1}, {summary.Interval.High95:P1}] ({elapsed:F1}s)");
        if (!string.IsNullOrWhiteSpace(outJson))
        {
            OmegaResearchRun.WriteJson(outJson, new
            {
                label,
                rnet = Path.GetFileName(rnetPath),
                games = blocks * 4,
                winRate = Math.Round(summary.Interval.Mean, 4),
                low95 = Math.Round(summary.Interval.Low95, 4),
                high95 = Math.Round(summary.Interval.High95, 4),
                elapsedSec = Math.Round(elapsed, 1),
                updatedAt = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
            });
        }
        return 0;
    }

    public static int RunBo10Benchmarks(string rnetChallenger, string rnetDefender, int sims = 0, int workers = 4, string outJson = null)
    {
        if (!File.Exists(rnetChallenger) || !File.Exists(rnetDefender))
        {
            Console.Error.WriteLine($"[Bo10] 找不到模型文件：{rnetChallenger} 或 {rnetDefender}");
            return 1;
        }
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = CreateStandardSubsetSettings(gameRoot);
        int wCount = Math.Clamp(workers, 1, 8);
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), wCount);
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var masterPool = workerPools[0];
        var masterView = views[0];

        string dir = Path.GetDirectoryName(Path.GetFullPath(rnetChallenger)) ?? "";
        string astBank = Path.Combine(dir, "sv2_01_ast_bank.json");
        Dictionary<string, int> vocab = null;
        if (File.Exists(astBank))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(astBank));
            if (doc.RootElement.TryGetProperty("tokenVocab", out var tv))
            {
                vocab = new Dictionary<string, int>(StringComparer.Ordinal);
                foreach (var prop in tv.EnumerateObject()) vocab[prop.Name] = prop.Value.GetInt32();
            }
        }
        var encoder = vocab != null ? new OmegaEncoder(masterPool, vocab) : new OmegaEncoder(masterPool);
        var ladder = LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);

        // 按文件名映射真实中文名（与 OmegaLadderLeague 一致）
        string ladderDir = Path.Combine(gameRoot, "decks", "ladder-sv2-01");
        var byName = new Dictionary<string, Candidate>(StringComparer.Ordinal);
        if (Directory.Exists(ladderDir))
        {
            var dfiles = Directory.GetFiles(ladderDir, "*.deck.json")
                .Where(f => !Path.GetFileName(f).StartsWith("official", StringComparison.OrdinalIgnoreCase))
                .OrderBy(f => f, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            for (int k = 0; k < Math.Min(ladder.Count, dfiles.Length); k++)
            {
                try
                {
                    using var dj = JsonDocument.Parse(File.ReadAllText(dfiles[k]));
                    if (dj.RootElement.TryGetProperty("name", out var np))
                    {
                        string nm = np.GetString() ?? "";
                        if (!string.IsNullOrWhiteSpace(nm)) byName[nm] = ladder[k];
                    }
                }
                catch { }
            }
        }
        foreach (var c in ladder)
            if (!string.IsNullOrWhiteSpace(c.Deck.Name)) byName.TryAdd(c.Deck.Name, c);

        var specs = new (string Key, string DeckA, string DeckB)[]
        {
            ("roach_vs_sword", "虫妖", "中速皇"),
            ("artifact_vs_sword", "造物鱼", "中速皇"),
            ("roach_vs_rune", "虫妖", "混土增幅法"),
        };

        using var infA = new NativeSimdInferencer(rnetChallenger);
        using var infB = new NativeSimdInferencer(rnetDefender);

        const int gamesPerMatchup = 10; // BO10: 5先5后
        var jobs = new List<(int SpecIdx, int GameIdx, Candidate A, Candidate B, int Seed, int First)>();
        for (int s = 0; s < specs.Length; s++)
        {
            if (!byName.TryGetValue(specs[s].DeckA, out var dA) || !byName.TryGetValue(specs[s].DeckB, out var dB))
            {
                Console.Error.WriteLine($"[Bo10] 找不到卡组：{specs[s].DeckA} 或 {specs[s].DeckB}");
                return 1;
            }
            for (int g = 0; g < gamesPerMatchup; g++)
                jobs.Add((s, g, dA, dB, 910000 + s * 100 + g, g % 2));
        }

        var wins = new int[specs.Length];
        var losses = new int[specs.Length];
        var draws = new int[specs.Length];
        int cursor = -1;

        bool dumpWins = Environment.GetEnvironmentVariable("OMEGA_BO10_DUMP_WINS") == "1";
        object dumpLock = new();
        Parallel.For(0, wCount, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int idx;
            while ((idx = Interlocked.Increment(ref cursor)) < jobs.Count)
            {
                var job = jobs[idx];
                var pA = new GumbelSearchPilot(rt, encoder, infA, job.A.Deck,
                    simulationBudget: sims, enableExactLethalVerifier: sims > 0);
                var pB = new GumbelSearchPilot(rt, encoder, infB, job.B.Deck,
                    simulationBudget: sims, enableExactLethalVerifier: sims > 0);
                var trace = (dumpWins && job.SpecIdx == 2) ? new OmegaReplayTrace() : null;
                var (_, winner) = PlayAndRecordMatch(rt, vw, null, job.A, job.B, pA, pB, job.Seed, firstPlayer: job.First, replayTrace: trace);
                if (winner == 0) Interlocked.Increment(ref wins[job.SpecIdx]);
                else if (winner == 1) Interlocked.Increment(ref losses[job.SpecIdx]);
                else Interlocked.Increment(ref draws[job.SpecIdx]);
                if (trace != null && winner == 0)
                {
                    lock (dumpLock)
                    {
                        Console.WriteLine($"=== [WIN] 虫妖 vs 混土法 Game #{job.GameIdx + 1} (first={job.First}, seed={job.Seed}) ===");
                        int turn = 1;
                        int combo = 0;
                        foreach (var ev in trace.Events)
                        {
                            if (ev.Kind != "action") continue;
                            string ak = ev.Action?.ToString() ?? "";
                            if (ev.Player == 0)
                            {
                                string cname = (ev.PlayedCardId.HasValue && masterPool.AllCards.TryGetValue(ev.PlayedCardId.Value, out var def)) ? def.Name : "";
                                bool isPlay = ev.PlayedCardId.HasValue;
                                if (isPlay && cname.Contains("破魔虫"))
                                    Console.WriteLine($"  [T{turn}] ★ 破魔虫！(前置连击={combo}) {ak}");
                                else if (isPlay || ak.Contains("Evolve") || ak.Contains("Engage") || ak.Contains("EndTurn") || ak.Contains("Attack"))
                                    Console.WriteLine($"  [T{turn}] {ak} {cname}");
                                if (isPlay) combo++;
                                if (ak.Contains("EndTurn")) { turn++; combo = 0; }
                            }
                        }
                    }
                }
            }
        });

        string label = Path.GetFileNameWithoutExtension(rnetChallenger);
        string defender = Path.GetFileNameWithoutExtension(rnetDefender);
        double elapsed = sw.Elapsed.TotalSeconds;

        object Pack(int i) => new
        {
            wins = wins[i],
            losses = losses[i],
            draws = draws[i],
            games = gamesPerMatchup,
            winRate = Math.Round((wins[i] + 0.5 * draws[i]) / gamesPerMatchup, 3)
        };

        Console.WriteLine($"[Bo10] {label} vs {defender} (N={sims}, {elapsed:F1}s): 虫vs皇={wins[0]}-{losses[0]} | 鱼vs皇={wins[1]}-{losses[1]} | 虫vs法={wins[2]}-{losses[2]}");
        if (!string.IsNullOrWhiteSpace(outJson))
        {
            OmegaResearchRun.WriteJson(outJson, new
            {
                label,
                defender,
                sims,
                roach_vs_sword = Pack(0),
                artifact_vs_sword = Pack(1),
                roach_vs_rune = Pack(2),
                elapsedSec = Math.Round(elapsed, 1),
                updatedAt = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
            });
        }
        return 0;
    }

    public static int RunMatchupAudit(
        string rnetA, string rnetB, string deckAName, string deckBName,
        int games = 20, int sims = 0, int workers = 8, string outJson = null)
    {
        if (!File.Exists(rnetA) || !File.Exists(rnetB))
        {
            Console.Error.WriteLine($"[MatchupAudit] 找不到模型文件：{rnetA} 或 {rnetB}");
            return 1;
        }
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = CreateStandardSubsetSettings(gameRoot);
        int wCount = Math.Clamp(workers, 1, 12);
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), wCount);
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var masterPool = workerPools[0];
        var masterView = views[0];

        string dir = Path.GetDirectoryName(Path.GetFullPath(rnetA)) ?? "";
        string astBank = Path.Combine(dir, "sv2_01_ast_bank.json");
        Dictionary<string, int> vocab = null;
        if (File.Exists(astBank))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(astBank));
            if (doc.RootElement.TryGetProperty("tokenVocab", out var tv))
            {
                vocab = new Dictionary<string, int>(StringComparer.Ordinal);
                foreach (var prop in tv.EnumerateObject()) vocab[prop.Name] = prop.Value.GetInt32();
            }
        }
        var encoder = vocab != null ? new OmegaEncoder(masterPool, vocab) : new OmegaEncoder(masterPool);
        var ladder = LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);

        string ladderDir = Path.Combine(gameRoot, "decks", "ladder-sv2-01");
        var byName = new Dictionary<string, Candidate>(StringComparer.Ordinal);
        if (Directory.Exists(ladderDir))
        {
            var dfiles = Directory.GetFiles(ladderDir, "*.deck.json")
                .Where(f => !Path.GetFileName(f).StartsWith("official", StringComparison.OrdinalIgnoreCase))
                .OrderBy(f => f, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            for (int k = 0; k < Math.Min(ladder.Count, dfiles.Length); k++)
            {
                try
                {
                    using var dj = JsonDocument.Parse(File.ReadAllText(dfiles[k]));
                    if (dj.RootElement.TryGetProperty("name", out var np))
                    {
                        string nm = np.GetString() ?? "";
                        if (!string.IsNullOrWhiteSpace(nm)) byName[nm] = ladder[k];
                    }
                }
                catch { }
            }
        }
        foreach (var c in ladder)
            if (!string.IsNullOrWhiteSpace(c.Deck.Name)) byName.TryAdd(c.Deck.Name, c);

        if (!byName.TryGetValue(deckAName, out var dA) || !byName.TryGetValue(deckBName, out var dB))
        {
            Console.Error.WriteLine($"[MatchupAudit] 找不到卡组：{deckAName} 或 {deckBName}，可用：{string.Join(", ", byName.Keys)}");
            return 1;
        }

        using var infA = new NativeSimdInferencer(rnetA);
        using var infB = new NativeSimdInferencer(rnetB);

        var gameRecords = new object[games];
        int wins = 0, losses = 0, draws = 0;
        int firstWins = 0, firstGames = 0, secondWins = 0, secondGames = 0;
        int cursor = -1;

        Parallel.For(0, wCount, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int g;
            while ((g = Interlocked.Increment(ref cursor)) < games)
            {
                int seed = 920000 + g;
                int first = g % 2;
                var pA = new GumbelSearchPilot(rt, encoder, infA, dA.Deck,
                    simulationBudget: sims, enableExactLethalVerifier: sims > 0);
                var pB = new GumbelSearchPilot(rt, encoder, infB, dB.Deck,
                    simulationBudget: sims, enableExactLethalVerifier: sims > 0);
                var trace = new OmegaReplayTrace();
                OmegaMatchBehavior beh = null;
                int lastHpA = 20, lastHpB = 20;
                var (_, winner) = PlayAndRecordMatch(rt, vw, null, dA, dB, pA, pB, seed, firstPlayer: first,
                    replayTrace: trace,
                    onBehavior: b => beh = b,
                    onDecision: (runner, _, _, _) =>
                    {
                        lastHpA = runner.State.Players[0].Leader.Life;
                        lastHpB = runner.State.Players[1].Leader.Life;
                    });

                if (winner == 0) Interlocked.Increment(ref wins);
                else if (winner == 1) Interlocked.Increment(ref losses);
                else Interlocked.Increment(ref draws);

                if (first == 0)
                {
                    Interlocked.Increment(ref firstGames);
                    if (winner == 0) Interlocked.Increment(ref firstWins);
                }
                else
                {
                    Interlocked.Increment(ref secondGames);
                    if (winner == 0) Interlocked.Increment(ref secondWins);
                }

                // 统计 P0 (deckA) 风格指标
                int p0Turn = 1;
                int combo = 0;
                int maxComboInTurn = 0;
                int cardsPlayed = 0;
                int roachPlayed = 0;
                int roachFirstTurn = -1;
                int roachMaxCombo = 0;
                int roachSumCombo = 0;
                int roachThisTurn = 0;
                int multiRoachTurns = 0;
                int earlyRoachPlays = 0;
                int attackLeader = 0;
                int attackFollower = 0;
                int evolveCount = 0;
                int firstEvolveTurn = -1;
                int engageCount = 0;
                int superEvolveCount = 0;
                var cardCounts = new Dictionary<string, int>(StringComparer.Ordinal);
                var turnSummary = new List<string>();
                var curTurnActs = new List<string>();

                foreach (var ev in trace.Events)
                {
                    if (ev.Kind != "action" || ev.Player != 0) continue;
                    string ak = ev.Action?.ToString() ?? "";
                    bool isPlay = ev.PlayedCardId.HasValue;
                    string cname = (isPlay && masterPool.AllCards.TryGetValue(ev.PlayedCardId.Value, out var def)) ? def.Name : "";

                    if (isPlay)
                    {
                        cardsPlayed++;
                        if (!string.IsNullOrEmpty(cname))
                        {
                            cardCounts.TryGetValue(cname, out int cc);
                            cardCounts[cname] = cc + 1;
                        }
                        if (cname.Contains("破魔虫"))
                        {
                            roachPlayed++;
                            roachThisTurn++;
                            if (roachFirstTurn < 0) roachFirstTurn = p0Turn;
                            if (combo > roachMaxCombo) roachMaxCombo = combo;
                            roachSumCombo += combo;
                            if (p0Turn <= 5) earlyRoachPlays++;
                            curTurnActs.Add($"★破魔虫(连击{combo})");
                        }
                        else if (!string.IsNullOrEmpty(cname))
                        {
                            curTurnActs.Add(cname);
                        }
                        combo++;
                        if (combo > maxComboInTurn) maxComboInTurn = combo;
                    }
                    else if (ak.Contains("AttackLeader"))
                    {
                        attackLeader++;
                        curTurnActs.Add("打脸");
                    }
                    else if (ak.Contains("AttackFollower"))
                    {
                        attackFollower++;
                        curTurnActs.Add("解场");
                    }
                    else if (ak.Contains("SuperEvolve"))
                    {
                        evolveCount++;
                        superEvolveCount++;
                        if (firstEvolveTurn < 0) firstEvolveTurn = p0Turn;
                        curTurnActs.Add("超进化");
                    }
                    else if (ak.Contains("Evolve"))
                    {
                        evolveCount++;
                        if (firstEvolveTurn < 0) firstEvolveTurn = p0Turn;
                        curTurnActs.Add("进化");
                    }
                    else if (ak.Contains("Engage"))
                    {
                        engageCount++;
                        curTurnActs.Add("启动护符");
                    }
                    else if (ak.Contains("EndTurn"))
                    {
                        if (roachThisTurn >= 2) multiRoachTurns++;
                        if (curTurnActs.Count > 0) turnSummary.Add($"T{p0Turn}: {string.Join(" → ", curTurnActs)}");
                        curTurnActs.Clear();
                        p0Turn++;
                        combo = 0;
                        roachThisTurn = 0;
                    }
                }
                if (roachThisTurn >= 2) multiRoachTurns++;
                if (curTurnActs.Count > 0) turnSummary.Add($"T{p0Turn}: {string.Join(" → ", curTurnActs)}");

                gameRecords[g] = new
                {
                    game = g + 1,
                    seed,
                    first,
                    winner,
                    turns = beh?.Turns ?? p0Turn,
                    p0Turns = p0Turn,
                    lethalTurnDamage = beh?.LethalTurnDamage ?? 0,
                    lastHpA,
                    lastHpB,
                    cardsPlayed,
                    roachPlayed,
                    roachFirstTurn,
                    roachMaxCombo,
                    roachSumCombo,
                    multiRoachTurns,
                    earlyRoachPlays,
                    maxComboInTurn,
                    attackLeader,
                    attackFollower,
                    evolveCount,
                    superEvolveCount,
                    firstEvolveTurn,
                    engageCount,
                    cardCounts,
                    turnSummary = g < 6 ? turnSummary : null
                };
            }
        });

        string labelA = Path.GetFileNameWithoutExtension(rnetA);
        string labelB = Path.GetFileNameWithoutExtension(rnetB);
        double wr = (wins + 0.5 * draws) / Math.Max(1, games);
        Console.WriteLine($"[MatchupAudit] {labelA}({deckAName}) vs {labelB}({deckBName}) N={sims} G={games} ({sw.Elapsed.TotalSeconds:F1}s): " +
            $"{wins}W-{losses}L-{draws}D ({wr * 100:F1}%) | 先手 {firstWins}/{firstGames} | 后手 {secondWins}/{secondGames}");

        if (!string.IsNullOrWhiteSpace(outJson))
        {
            OmegaResearchRun.WriteJson(outJson, new
            {
                modelA = labelA,
                modelB = labelB,
                deckA = deckAName,
                deckB = deckBName,
                sims,
                games,
                wins,
                losses,
                draws,
                winRate = Math.Round(wr, 4),
                firstWins,
                firstGames,
                secondWins,
                secondGames,
                elapsedSec = Math.Round(sw.Elapsed.TotalSeconds, 1),
                records = gameRecords
            });
        }
        return 0;
    }

    public static void VerifySavedModelAndRunMeta(int metaGenerations = 6)
    {
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string workDir = Path.Combine(gameRoot, ".omega-work");
        string modelsDir = Path.Combine(gameRoot, "tools", "decksearch", "models");
        string astBankPath = Path.Combine(workDir, "sv2_01_ast_bank.json");
        string finalProdCkpt = Path.Combine(modelsDir, "sv2_01_omega.pt");
        string finalProdRnet = Path.Combine(modelsDir, "sv2_01_omega.rnet");

        var settings = CreateStandardSubsetSettings(gameRoot);
        int workers = Math.Clamp(Environment.ProcessorCount, 4, 16);
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), workers);
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();
        var encoder = new OmegaEncoder(masterPool);
        encoder.SaveAstBankJson(astBankPath);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);

        var heldOutCardIds = SelectHeldOutZeroShotCardIds(masterPool);
        var (_, heldOutDecks) = BuildDisjointTrainAndHoldoutDecks(masterPool, masterView, settings, encoder, heldOutCardIds);

        using var finalInferencer = ManagedCudaInferencer.CreateBestAvailable(
            repoRoot, astBankPath, finalProdCkpt, finalProdRnet, encoder.NumCards, preferCuda: true, encoder: encoder);

        ProgressDocLogger.Log(repoRoot, $"[Stage 5 独立复验] 使用推理后端 {finalInferencer.BackendName} 运行全量硬门禁考核...");

        var pureVsLegacy = EvaluatePairedDuel(
            "Pure ReshadowNet (0-Search)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 310000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
            evidenceDirectory: Path.Combine(workDir, "duels", "pureVsLegacy"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);

        var zeroVsLegacy = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 48, baseSeed: 360000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsLegacy"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);

        var zeroVsPure = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16)",
            "Pure ReshadowNet (0-Search)",
            workerPools, heldOutDecks, pairCount: 48, baseSeed: 390000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsPure"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);

        var zeroVsTeacher = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16)",
            "Gen-0 Symbolic Beam Teacher (w=5,d=4)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 710000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new BootstrapBeamTeacher(rt, d.Deck, sharedProfiles,
                beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsTeacher"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);

        var puzzleRes = TacticalBenchmarkSuite.EvaluateAll(masterPool,
            (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d,
                simulationBudget: 16, enableExactLethalVerifier: true), verbose: true);
        int puzzlesPassed = puzzleRes.Count(p => p.Passed);
        if (!OmegaEvaluationProtocol.TacticsGate(TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath))).Passed)
        {
            string failedP = string.Join(", ", puzzleRes.Where(x => !x.Passed).Select(x => $"{x.Id}({x.Detail})"));
            throw new InvalidOperationException($"Stage 5 终局结果门禁失败；历史动作匹配 {puzzlesPassed}/{puzzleRes.Count}：{failedP}");
        }

        var zeroShotVsFull = EvaluateSeenIdAblation(
            repoRoot, workDir, astBankPath, finalProdCkpt, finalProdRnet,
            workerPools, masterPool, masterView, settings, encoder, heldOutCardIds, heldOutDecks);

        lock (_gates) _gates.Clear();
        string ablateOut = Path.Combine(modelsDir, "sv2_01_training_ablation.json");
        OmegaTrainingReport prevReport = null;
        if (File.Exists(ablateOut))
        {
            try { prevReport = JsonSerializer.Deserialize<OmegaTrainingReport>(File.ReadAllText(ablateOut), SearchSettings.JsonOptions); }
            catch { }
        }

        string s4Path = Path.Combine(workDir, "stage4_metrics.json");
        JsonElement s4Elem = File.Exists(s4Path)
            ? JsonDocument.Parse(File.ReadAllText(s4Path)).RootElement.Clone()
            : (prevReport is { Stage4BootstrapMetrics.ValueKind: JsonValueKind.Object } ? prevReport.Stage4BootstrapMetrics : default);
        var rnadList = new List<JsonElement>();
        foreach (var mf in new[] { "stage5_gen1_metrics.json", "stage5_gen2_metrics.json", "stage5_gen3_metrics.json", "stage5_clean_mid_metrics.json", "stage5_clean_final_metrics.json" })
        {
            string mp = Path.Combine(workDir, mf);
            if (File.Exists(mp)) rnadList.Add(JsonDocument.Parse(File.ReadAllText(mp)).RootElement.Clone());
        }
        if (rnadList.Count == 0 && prevReport?.Stage5RnadMetrics is { Count: > 0 } prevRnad)
            rnadList.AddRange(prevRnad);
        RecordGate(repoRoot, OmegaEvaluationProtocol.BeliefGate(s4Elem));
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.FinalPolicy, pureVsLegacy));
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Teacher, zeroVsTeacher));
        RecordGate(repoRoot, OmegaEvaluationProtocol.TacticsGate(TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath))));
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Mask, zeroShotVsFull));

        GateOutcome[] gSnap;
        lock (_gates) gSnap = _gates.ToArray();
        var updatedAblate = new OmegaTrainingReport(
            masterPool.PoolId, settings.EnabledPacks, encoder.NumCards, heldOutCardIds.OrderBy(x => x).ToArray(),
            s4Elem, rnadList, pureVsLegacy, zeroVsLegacy, zeroVsPure, zeroVsTeacher, zeroShotVsFull,
            puzzlesPassed, puzzleRes.Count, finalProdRnet, Math.Round(sw.Elapsed.TotalSeconds, 2), gSnap, OmegaEvaluationProtocol.Version, TacticalEvidence: TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath)));
        string verifyDir = OmegaResearchRun.CreateRunDirectory(gameRoot, "verify");
        OmegaResearchRun.WriteJson(Path.Combine(verifyDir, "training-report.json"), updatedAblate);
        ProgressDocLogger.Log("", $"Omega verification run {verifyDir}");

        ProgressDocLogger.Log(repoRoot,
            $"[Stage 5 复验结果] PureNet vs Legacy={pureVsLegacy.Interval.Mean:P1} | Zero vs Legacy={zeroVsLegacy.Interval.Mean:P1} | Zero vs PureNet={zeroVsPure.Interval.Mean:P1} | Zero vs Teacher={zeroVsTeacher.Interval.Mean:P1} | 残局={puzzlesPassed}/12 | ZeroShot={zeroShotVsFull.Interval.Mean:P1} ({sw.Elapsed.TotalSeconds:F1}s)");

        if (metaGenerations > 0)
        {
            if (!OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Teacher, zeroVsTeacher).Passed ||
                !OmegaEvaluationProtocol.TacticsGate(TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath))).Passed)
                throw new InvalidOperationException("The fairness evaluation is saved. Ecology requires passing teacher and tactical gates.");
            OmegaEcologyLab.RunLegendsRiseTabulaRasa(metaGenerations: metaGenerations, verbose: true);
        }
    }

    public static OmegaTrainingReport RunFullCurriculum(bool verbose = true)
    {
        lock (_gates) _gates.Clear();
        using var telemetry = new OmegaTiming();
        var totalSw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string customRunDir = Environment.GetEnvironmentVariable("OMEGA_RUN_DIR");
        string workDir = !string.IsNullOrWhiteSpace(customRunDir)
            ? Path.GetFullPath(customRunDir)
            : OmegaResearchRun.CreateRunDirectory(gameRoot, "train");
        Directory.CreateDirectory(workDir);
        string trainBatchSize = Setting("OMEGA_TRAIN_BATCH_SIZE", 256, 16, 1024).ToString();
        ProgressDocLogger.Log("", $"Omega training run {workDir}");

        var settings = CreateStandardSubsetSettings(gameRoot);
        int workers = Setting("OMEGA_WORKERS", Math.Clamp(Environment.ProcessorCount * 2, 8, 64), 1, 128);
        int trainingSeed = Setting("OMEGA_TRAIN_SEED", 20260417, 1, int.MaxValue);
        bool fastBootstrap = Environment.GetEnvironmentVariable("OMEGA_FAST_BOOTSTRAP") == "1";
        int evaluationBlocks = Setting("OMEGA_EVAL_BLOCKS", fastBootstrap ? 16 : 56, 1, 10000);
        int Seed(int original) => Seeds.Combine(trainingSeed, original);
        string Epochs(int defaultValue) => Setting("OMEGA_EPOCHS", defaultValue, 1, 1000).ToString();
        string semantics = Environment.GetEnvironmentVariable("OMEGA_SEMANTICS") ?? "ordered";
        if (semantics is not ("legacy" or "ordered" or "text" or "id")) throw new ArgumentException("Unknown OMEGA_SEMANTICS.");
        double anchorKl = double.Parse(Environment.GetEnvironmentVariable("OMEGA_ANCHOR_KL") ?? "0.06",
            System.Globalization.CultureInfo.InvariantCulture);
        if (!double.IsFinite(anchorKl) || anchorKl < 0 || anchorKl > 1)
            throw new ArgumentException("OMEGA_ANCHOR_KL must be between 0 and 1.");
        string replaySetting = Environment.GetEnvironmentVariable("OMEGA_REPLAY_BC_FRACTION");
        double replayBcFraction = double.Parse(replaySetting ?? "0.15", System.Globalization.CultureInfo.InvariantCulture);
        if (!double.IsFinite(replayBcFraction) || replayBcFraction < 0 || replayBcFraction >= 1)
            throw new ArgumentException("OMEGA_REPLAY_BC_FRACTION must be in [0, 1).");
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), workers);
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();
        // 从头课程训练（--train-omega）必须基于当前代码与当前卡池重新生成干净紧凑的词表：
        // 若沿用 new OmegaEncoder(pool) 的默认行为，会自动读取磁盘上历史版本的
        // sv2_01_base_vocab.json，把旧扫描器遗留的「死词」一起带进新词表（占用嵌入槽位
        // 却永不出现，等于永久浪费模型容量并让 Token ID 分布偏离真实 AST）。
        // 递增微调与推理加载仍走默认路径（读配套 {stem}_base_vocab.json）。
        var freshSeed = new Dictionary<string, int>(StringComparer.Ordinal) { ["PAD"] = 0, ["UNK"] = 1 };
        var encoder = new OmegaEncoder(masterPool, freshSeed);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);

        string astBankPath = Path.Combine(workDir, "sv2_01_ast_bank.json");
        encoder.SaveAstBankJson(astBankPath);

        var exclusions = ReadTrainingExclusions(masterPool);
        var curatedLadderDecks = LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);
        HashSet<int> heldOutCardIds;
        int[][] excludedCores;
        if (curatedLadderDecks.Count > 0)
        {
            var usedInLadder = curatedLadderDecks
                .SelectMany(d => d.Deck.Cards.Select(x => x.cardId))
                .ToHashSet();
            heldOutCardIds = masterPool.AllCards.Values
                .Where(c => !c.IsToken && c.PackId is ("sv2-01" or "传说揭幕") && c.Rarity >= 3 && !usedInLadder.Contains(c.CardId))
                .OrderBy(c => c.CardId)
                .Take(10)
                .Select(c => c.CardId)
                .ToHashSet();
            excludedCores = [];
            ProgressDocLogger.Log(repoRoot, $"[Roster] 已载入 {curatedLadderDecks.Count} 套真实天梯构筑（每职业2套真实+2套自由生成），零样本留出卡 {heldOutCardIds.Count} 张（与真实构筑零重叠）。");
        }
        else
        {
            heldOutCardIds = exclusions.CardIds.ToHashSet();
            excludedCores = exclusions.CoreCombinations;
        }
        var (trainDecks, heldOutDecks) = BuildDisjointTrainAndHoldoutDecks(masterPool, masterView, settings, encoder,
            heldOutCardIds, excludedCores, curatedLadderDecks);
        if (Environment.GetEnvironmentVariable("OMEGA_ONLY_LADDER_DECKS") == "1" && curatedLadderDecks.Count > 0)
        {
            trainDecks = curatedLadderDecks.ToList();
            ProgressDocLogger.Log(repoRoot, $"[Roster] 已启用纯真实构筑模式（OMEGA_ONLY_LADDER_DECKS=1）：训练集 100% 仅使用 {trainDecks.Count} 套真实天梯构筑，剔除全部自动生成简单卡组。");
        }
        OmegaResearchRun.WriteJson(Path.Combine(workDir, "rosters.json"), new
        {
            train = trainDecks.Select(d => new { d.Key, d.Deck }),
            holdout = heldOutDecks.Select(d => new { d.Key, d.Deck }),
            heldOutCardIds = heldOutCardIds.Order(),
            heldOutCoreCombinations = excludedCores
        });
        var zeroShotIndices = heldOutCardIds
            .Where(cid => encoder.CardIdToIndex.ContainsKey(cid))
            .Select(cid => encoder.CardIdToIndex[cid].ToString())
            .ToArray();

        // =========================================================================
        // Stage 4: 多步符号引导教师轨迹 + 通用战术演练场 + DAgger (Ross et al. 2011) 协变量偏移校准
        // =========================================================================
        string bootTrajPath = Path.Combine(workDir, "stage4_bootstrap.otraj");
        string drillTrajPath = Path.Combine(workDir, "stage4_tactical_drills.otraj");
        string daggerTrajPath = Path.Combine(workDir, "stage4_dagger.otraj");
        var swStage = Stopwatch.StartNew();

        int bootGames = Setting("OMEGA_STAGE4_GAMES", 720, 1, 1000000);
        var bcInputs = new
        {
            version = 1,
            games = bootGames,
            seed = Seed(110000),
            astBank = OmegaResearchRun.HashFile(astBankPath),
            roster = OmegaResearchRun.HashFile(Path.Combine(workDir, "rosters.json")),
            engine = OmegaResearchRun.HashFile(typeof(OmegaTrainingPipeline).Assembly.Location),
            pool = OmegaResearchRun.HashFile(settings.PoolFile),
            packs = settings.EnabledPacks.Select(p =>
                OmegaResearchRun.HashFile(Path.Combine(
                    p is "基本卡" or "传说揭幕" ? Path.Combine(settings.PacksDirectory, "二代") : settings.PacksDirectory,
                    p, "pack.json"))).ToArray()
        };
        string bcInputPath = Path.Combine(workDir, "bc-inputs.json");
        string expectedRoster = Environment.GetEnvironmentVariable("OMEGA_EXPECT_TRAINING_ROSTER");
        if (!string.IsNullOrWhiteSpace(expectedRoster) && OmegaResearchRun.HashFile(expectedRoster) !=
            OmegaResearchRun.HashFile(Path.Combine(workDir, "rosters.json")))
            throw new InvalidDataException("Training roster differs from the frozen study plan.");
        OmegaResearchRun.WriteJson(bcInputPath, bcInputs);
        string resumeBc = Environment.GetEnvironmentVariable("OMEGA_RESUME_BC_FROM");
        if (!string.IsNullOrWhiteSpace(resumeBc) &&
            OmegaResearchRun.HashFile(Path.Combine(resumeBc, "bc-inputs.json")) != OmegaResearchRun.HashFile(bcInputPath))
            throw new InvalidDataException("The previous Stage 4 BC capture has different inputs.");
        int bootSteps = 0;
        int counterfactualGames = Setting("OMEGA_CF_GAMES", 0, 0, 1000000);
        string cfPath = Path.Combine(workDir, "counterfactual.otraj");
        void AddCounterfactualArguments(List<string> arguments)
        {
            if (counterfactualGames > 0 && File.Exists(cfPath))
                arguments.AddRange(["--counterfactual-file", cfPath, "--counterfactual-weight", "0.30"]);
        }

        int drillCount = Setting("OMEGA_DRILLS", 640, 0, 100000);
        int drillSteps = 0;

        string trainPy = Path.Combine(repoRoot, "tools", "reshadow_omega", "train_omega.py");
        string stage4BcCkpt = Path.Combine(workDir, "stage4_bc.pt");
        string stage4BcRnet = Path.Combine(workDir, "stage4_bc.rnet");
        string stage4Ckpt = Path.Combine(workDir, "stage4_bootstrap.pt");
        string stage4Rnet = Path.Combine(workDir, "stage4_bootstrap.rnet");
        string stage4MetricsPath = Path.Combine(workDir, "stage4_metrics.json");

        if (File.Exists(stage4BcCkpt) && File.Exists(stage4BcRnet) && File.Exists(bootTrajPath))
        {
            drillSteps = (drillCount > 0 && File.Exists(drillTrajPath)) ? 1 : 0;
            ProgressDocLogger.Log(repoRoot, $"[Stage 4-BC] 检测到已完成断点 ({stage4BcCkpt})，跳过采样与预训练直接复用。");
        }
        else
        {
            ProgressDocLogger.Log(repoRoot, $"[Stage 4-BC] 启动 {bootGames} 局集束教师全阶段轨迹高速采样 (workers={workers})...");
            bootSteps = OmegaTeacherCorpus.TryImport(Path.GetFileName(bootTrajPath), "bc", trainingSeed, bootGames,
                Seed(110000), astBankPath, Path.Combine(workDir, "rosters.json"), bootTrajPath, out int importedBootSteps)
                ? importedBootSteps : CollectTeacherTrajectoriesStreaming(
                repoRoot, workerPools, encoder, sharedProfiles, trainDecks, games: bootGames, baseSeed: Seed(110000), bootTrajPath,
                zeroShotExcludedIds: heldOutCardIds,
                previousOutput: string.IsNullOrWhiteSpace(resumeBc) ? null : Path.Combine(resumeBc, Path.GetFileName(bootTrajPath)));
            if (counterfactualGames > 0)
            {
                int rows = OmegaCounterfactual.Collect(workerPools, encoder, trainDecks, counterfactualGames,
                    Seed(150000), cfPath, heldOutCardIds);
                ProgressDocLogger.Log(repoRoot, $"[Counterfactual] {rows} public transition labels in {counterfactualGames} source games.");
            }
            drillSteps = drillCount == 0 ? 0 : OmegaTeacherCorpus.TryImport(Path.GetFileName(drillTrajPath), "tactical-drills",
                trainingSeed, drillCount, 66000, astBankPath, Path.Combine(workDir, "rosters.json"), drillTrajPath, out int importedDrillSteps)
                ? importedDrillSteps : CollectGenericTacticalDrills(workerPools, masterView, encoder, sharedProfiles,
                    trainDecks, drillTrajPath, count: drillCount, zeroShotExcludedIds: heldOutCardIds, excludedCores: exclusions.CoreCombinations);
            ProgressDocLogger.Log(repoRoot, $"[Stage 4-BC] 采样完成：实战 {bootSteps} 步 + 战术演练 {drillSteps} 步 ({swStage.Elapsed.TotalSeconds:F1}s)，启动第 1 轮 CUDA 预训练...");

            var bcSourcesInit = new List<string> { bootTrajPath };
            if (drillSteps > 0) bcSourcesInit.Add(drillTrajPath);
            var s4BcArgs = new List<string>
            {
                trainPy,
                "--ast-bank", astBankPath,
                "--semantics", semantics,
                "--traj-files",
                "--out-ckpt", stage4BcCkpt,
                "--out-rnet", stage4BcRnet,
                "--out-metrics", Path.Combine(workDir, "bc-metrics.json"),
                "--seed", trainingSeed.ToString(),
                "--epochs", Epochs(16),
                "--batch-size", trainBatchSize,
                "--lr", "0.0020",
                "--rnad-kl", "0.0",
                "--zero-shot-indices"
            };
            s4BcArgs.InsertRange(s4BcArgs.IndexOf("--traj-files") + 1, bcSourcesInit);
            s4BcArgs.AddRange(zeroShotIndices);
            AddCounterfactualArguments(s4BcArgs);
            using (OmegaTiming.Begin("bc-learner-process")) RunLearner(s4BcArgs);
        }

        var bcSources = new List<string> { bootTrajPath };
        if (drillSteps > 0) bcSources.Add(drillTrajPath);

        // Stage 4-DAgger: 在训练牌组上令 0-搜索裸网络与对手实战交互，对实际踏入的分布外状态由集束教师在线标注纠正，根除模仿学习协变量偏移！
        swStage.Restart();
        int daggerGames = Setting("OMEGA_DAGGER_GAMES", 420, 1, 1000000);
        if (File.Exists(stage4Ckpt) && File.Exists(stage4Rnet) && File.Exists(stage4MetricsPath) && File.Exists(daggerTrajPath))
        {
            ProgressDocLogger.Log(repoRoot, $"[Stage 4-DAgger] 检测到已完成断点 ({stage4Ckpt})，跳过采样与微调直接复用。");
        }
        else
        {
            using (var bcSimd = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, stage4BcCkpt, stage4BcRnet,
                encoder.NumCards, preferCuda: true, encoder: encoder))
            {
                ProgressDocLogger.Log(repoRoot, $"[Stage 4-DAgger] 启动 {daggerGames} 局在线专家纠偏聚合采样 (Ross et al., AISTATS 2011)...");
                int dagSteps = CollectDaggerInteractiveTrajectories(
                    repoRoot, workerPools, encoder, sharedProfiles, bcSimd, trainDecks, games: daggerGames, baseSeed: Seed(220000), daggerTrajPath,
                    zeroShotExcludedIds: heldOutCardIds);
                ProgressDocLogger.Log(repoRoot, $"[Stage 4-DAgger] 产出 {dagSteps} 个在线纠偏状态步 ({swStage.Elapsed.TotalSeconds:F1}s)，执行 DAgger 聚合微调...");
            }

            var s4Args = new List<string>
            {
                trainPy,
                "--ast-bank", astBankPath,
                "--semantics", semantics,
                "--traj-files",
                "--init-ckpt", stage4BcCkpt,
                "--out-ckpt", stage4Ckpt,
                "--out-rnet", stage4Rnet,
                "--out-metrics", stage4MetricsPath,
                "--seed", (Seed(1) & int.MaxValue).ToString(),
                "--epochs", Epochs(12),
                "--batch-size", trainBatchSize,
                "--lr", "0.0010",
                "--rnad-kl", "0.0",
                "--zero-shot-indices"
            };
            s4Args.InsertRange(s4Args.IndexOf("--traj-files") + 1, bcSources.Append(daggerTrajPath));
            s4Args.AddRange(zeroShotIndices);
            AddCounterfactualArguments(s4Args);
            using (OmegaTiming.Begin("dagger-learner-process")) RunLearner(s4Args);
        }

        var stage4Json = JsonDocument.Parse(File.ReadAllText(stage4MetricsPath)).RootElement.Clone();
        RecordGate(repoRoot, OmegaEvaluationProtocol.BeliefGate(stage4Json));

        AblationMatchupSummary s4PureVsLegacy;
        using (var stage4Inferencer = ManagedCudaInferencer.CreateBestAvailable(
                   repoRoot, astBankPath, stage4Ckpt, stage4Rnet, encoder.NumCards, preferCuda: true, encoder: encoder))
        {
            s4PureVsLegacy = EvaluatePairedDuel(
                "Stage4 Pure ReshadowNet (0-Search)",
                "Legacy Greedy Pilot",
                workerPools,
                heldOutDecks,
                pairCount: evaluationBlocks,
                baseSeed: 310000,
                makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, stage4Inferencer, d.Deck,
                    simulationBudget: 0, enableExactLethalVerifier: false),
                makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
            evidenceDirectory: Path.Combine(workDir, "duels", "s4PureVsLegacy"),
            evidenceFiles: [astBankPath, stage4Ckpt, stage4Rnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);

            ProgressDocLogger.Log(repoRoot, $"[Stage 4 Gate-4B] 纯裸网络(0搜索) vs 旧贪心AI 留出集胜率：{s4PureVsLegacy.Interval.Mean:P1} [{s4PureVsLegacy.Interval.Low95:P1}, {s4PureVsLegacy.Interval.High95:P1}]");
            RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Stage4Policy, s4PureVsLegacy));
        }

        // =========================================================================
        // Stage 5: CUDA 批推理加速 Gumbel Sequential-Halving 信念采样联赛自对弈 + R-NaD 训练
        // =========================================================================
        var rnadMetricsList = new List<JsonElement>();
        string currentCkpt = stage4Ckpt;
        string currentRnet = stage4Rnet;
        var leagueRnets = new List<string> { stage4Rnet };
        var gumbelTrajs = new List<string>();

        int rnadGens = Setting("OMEGA_STAGE5_GENS", 3, 0, 1000);
        int selfPlayGames = Setting("OMEGA_STAGE5_GAMES", 280, 1, 1000000);
        string stage5Epochs = Setting("OMEGA_STAGE5_EPOCHS", int.Parse(Epochs(6)), 1, 100).ToString();
        string stage5Lr = Environment.GetEnvironmentVariable("OMEGA_STAGE5_LR") ?? "0.0008";
        bool disableAnneal = Environment.GetEnvironmentVariable("OMEGA_DISABLE_STAGE5_ANNEAL") == "1";
        var pfspDeckWeights = new Dictionary<string, double>(StringComparer.Ordinal);
        bool dynamicPeakMode = Environment.GetEnvironmentVariable("OMEGA_DYNAMIC_PEAK") == "1";
        string benchDeckPathEnv = Environment.GetEnvironmentVariable("OMEGA_BENCH_DECK");
        if (string.IsNullOrWhiteSpace(benchDeckPathEnv))
            benchDeckPathEnv = Path.Combine(gameRoot, "decks", "benchmarks", "benchmark_royal.deck.json");
        Candidate benchDeckCandidate = dynamicPeakMode && File.Exists(benchDeckPathEnv)
            ? LoadSingleDeckCandidate(benchDeckPathEnv, masterPool, masterView, settings) : null;
        string benchDefenderSpec = Environment.GetEnvironmentVariable("OMEGA_BENCH_DEFENDER");
        if (string.IsNullOrWhiteSpace(benchDefenderSpec))
        {
            string gkPath = Path.Combine(workDir, "goalkeeper_stage4_bc.rnet");
            benchDefenderSpec = File.Exists(gkPath) ? gkPath : "legacy";
        }
        int benchGamesPerDeck = Setting("OMEGA_BENCH_GAMES_PER_DECK", 32, 4, 400);
        double departKlThresh = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_PEAK_DEPART_KL"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double dkVal)
            ? Math.Clamp(dkVal, 0.005, 1.0) : 0.02;
        double convergeStepKlThresh = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_STEP_CONVERGE_KL"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double ckVal)
            ? Math.Clamp(ckVal, 0.003, 0.20) : 0.025;
        int maxExploreGen = Setting("OMEGA_MAX_EXPLORE_GEN", 4, 1, 20);
        double earlyStopLockedRatio = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_EARLY_STOP_LOCKED_RATIO"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double lrVal)
            ? Math.Clamp(lrVal, 0.5, 1.0) : 0.85;
        double lockedSampleWeight = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_LOCKED_SAMPLE_WEIGHT"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double lswVal)
            ? Math.Clamp(lswVal, 0.05, 1.0) : 0.15;

        string dynStatePath = Path.Combine(workDir, "dynamic_peak_state.json");
        var deckStates = new Dictionary<string, string>(StringComparer.Ordinal);      // EXPLORE | CONVERGE | LOCKED
        var deckStableStreak = new Dictionary<string, int>(StringComparer.Ordinal);
        var deckBaselineWr = new Dictionary<string, double>(StringComparer.Ordinal);
        var deckLastBenchWr = new Dictionary<string, double>(StringComparer.Ordinal);
        var genLadderWr = new Dictionary<string, double>(StringComparer.Ordinal);
        double ladderPassThresh = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_REPEL_AUTO_BELOW_WR"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double lptVal)
            ? Math.Clamp(lptVal, 0.1, 0.95) : 0.52;
        double benchMinWr = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_BENCH_MIN_WR"),
            System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double bmwVal)
            ? Math.Clamp(bmwVal, 0.1, 0.95) : 0.65;

        if (dynamicPeakMode)
        {
            if (File.Exists(dynStatePath))
            {
                try
                {
                    using var dsDoc = JsonDocument.Parse(File.ReadAllText(dynStatePath));
                    if (dsDoc.RootElement.TryGetProperty("states", out var stEl))
                        foreach (var p in stEl.EnumerateObject()) deckStates[p.Name] = p.Value.GetString() ?? "EXPLORE";
                    if (dsDoc.RootElement.TryGetProperty("stableStreak", out var ssEl))
                        foreach (var p in ssEl.EnumerateObject()) deckStableStreak[p.Name] = p.Value.GetInt32();
                    if (dsDoc.RootElement.TryGetProperty("baselineWr", out var bwEl))
                        foreach (var p in bwEl.EnumerateObject()) deckBaselineWr[p.Name] = p.Value.GetDouble();
                    ProgressDocLogger.Log(repoRoot, $"[DynamicPeak] 已从断点恢复 {deckStates.Count} 套卡组状态。");
                }
                catch { }
            }
            if (deckStates.Count == 0 && benchDeckCandidate != null)
            {
                try
                {
                    using var initInf = new NativeSimdInferencer(currentRnet);
                    using var defInf = File.Exists(benchDefenderSpec) ? new NativeSimdInferencer(benchDefenderSpec) : null;
                    var baseRes = EvaluateDecksVsBenchmark(
                        workerPools, encoder, initInf, defInf, trainDecks, benchDeckCandidate,
                        gamesPerDeck: benchGamesPerDeck, sims: 0, baseSeed: 700000);
                    foreach (var d in trainDecks)
                    {
                        string dn = d.Deck.Name;
                        if (string.IsNullOrWhiteSpace(dn) || !baseRes.TryGetValue(dn, out var br)) continue;
                        deckBaselineWr[dn] = br.WinRate;
                        // 开局尚无本轮天梯互殴胜率，先以《基准》< 65% 标为 EXPLORE，Gen-1 结束后立即启用双门槛（天梯>=52% 且 基准>=65%）
                        deckStates[dn] = br.WinRate < benchMinWr ? "EXPLORE" : "CONVERGE";
                        deckStableStreak[dn] = 0;
                    }
                    if (!deckStates.Values.Any(v => v == "EXPLORE") && deckBaselineWr.Count > 0)
                    {
                        int half = Math.Max(1, deckBaselineWr.Count / 2);
                        foreach (var kv in deckBaselineWr.OrderBy(x => x.Value).Take(half))
                            deckStates[kv.Key] = "EXPLORE";
                    }
                    OmegaResearchRun.WriteJson(dynStatePath, new { gen = 0, states = deckStates, stableStreak = deckStableStreak, baselineWr = deckBaselineWr });
                    ProgressDocLogger.Log(repoRoot, $"[DynamicPeak 基线] 对《{benchDeckCandidate.Deck.Name}》({Path.GetFileName(benchDefenderSpec)}) {benchGamesPerDeck}局/套 (门槛: 天梯>={ladderPassThresh:P0} 且 基准>={benchMinWr:P0})：" +
                        string.Join("、", deckBaselineWr.OrderBy(x => x.Value).Select(x => $"{x.Key}={x.Value:P0}[{deckStates[x.Key][0]}]")));
                }
                catch (Exception ex)
                {
                    ProgressDocLogger.Log(repoRoot, $"[DynamicPeak] 基线初始化失败（回退默认）：{ex.Message}");
                }
            }
        }

        for (int gen = 1; gen <= rnadGens; gen++)
        {
            swStage.Restart();
            string genTraj = Path.Combine(workDir, $"stage5_gumbel_gen{gen}.otraj");
            string nextCkpt = Path.Combine(workDir, $"stage5_gen{gen}.pt");
            string nextRnet = Path.Combine(workDir, $"stage5_gen{gen}.rnet");
            string nextMetrics = Path.Combine(workDir, $"stage5_gen{gen}_metrics.json");

            if (File.Exists(nextCkpt) && File.Exists(nextRnet) && File.Exists(genTraj) && File.Exists(nextMetrics))
            {
                ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen}/{rnadGens}] 检测到已完成断点 ({nextCkpt})，跳过直接复用。");
                gumbelTrajs.Add(genTraj);
                rnadMetricsList.Add(JsonDocument.Parse(File.ReadAllText(nextMetrics)).RootElement.Clone());
                currentCkpt = nextCkpt;
                currentRnet = nextRnet;
                leagueRnets.Add(nextRnet);
                continue;
            }

            if (dynamicPeakMode && deckStates.Count > 0)
            {
                // 算力转移：LOCKED 卡组将自对弈采样权重压至 lockedSampleWeight (默认 0.15x)，把 ~85% 算力让给 EXPLORE / CONVERGE 卡组
                foreach (var d in trainDecks)
                {
                    string dn = d.Deck.Name ?? "";
                    string st = deckStates.GetValueOrDefault(dn, "EXPLORE");
                    pfspDeckWeights[d.Key] = st == "LOCKED" ? lockedSampleWeight : (st == "EXPLORE" ? 1.45 : 1.00);
                }
            }

            // Phase 0：单线持续进化 + 多快照历史对手池（轻量 PSRO，最多载入最近 6 个历史快照）
            var histPaths = leagueRnets
                .Where(p => !string.Equals(p, currentRnet, StringComparison.OrdinalIgnoreCase) && File.Exists(p))
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .TakeLast(6)
                .ToList();
            using (var curModel = ManagedCudaInferencer.CreateBestAvailable(
                       repoRoot, astBankPath, currentCkpt, currentRnet, encoder.NumCards, preferCuda: true, encoder: encoder))
            {
                var histModels = new List<IOmegaInferencer>(histPaths.Count);
                try
                {
                    foreach (var hp in histPaths)
                    {
                        histModels.Add(ManagedCudaInferencer.CreateBestAvailable(
                            repoRoot, astBankPath, Path.ChangeExtension(hp, ".pt"), hp, encoder.NumCards, preferCuda: true, encoder: encoder));
                    }
                    var fallbackHist = histModels.Count > 0 ? histModels[^1] : curModel;
                    ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen}/{rnadGens}] 使用 {curModel.BackendName} 运行 {selfPlayGames} 局单线多对手联赛自对弈（历史快照池={histModels.Count}）...");
                    int gSteps = CollectGumbelSelfPlayStreaming(
                        repoRoot, workerPools, encoder, sharedProfiles, curModel, fallbackHist, trainDecks,
                        games: selfPlayGames, baseSeed: Seed(400000 + gen * 10000), genTraj, heldOutCardIds,
                        exclusions.CoreCombinations, deckSamplingWeights: pfspDeckWeights, historicalPool: histModels);
                    ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen}/{rnadGens}] 产出 {gSteps} 个自对弈样本 ({swStage.Elapsed.TotalSeconds:F1}s)，执行单线持续更新...");
                }
                finally
                {
                    foreach (var hm in histModels) hm.Dispose();
                }
            }
            // 记录本代真实 14 套天梯自对弈胜率（用于双门槛判定：天梯 >= 52% 且 基准 >= 65%）
            genLadderWr.Clear();
            foreach (var d in trainDecks)
            {
                if (!string.IsNullOrWhiteSpace(d.Deck.Name) && pfspDeckWeights.TryGetValue(d.Key, out double pw))
                    genLadderWr[d.Deck.Name] = Math.Clamp(1.50 - pw, 0.0, 1.0);
            }
            gumbelTrajs.Add(genTraj);

            // Phase 0：纯单线自博弈，默认禁用旧教师 BC 回放与 R-NaD 锚点锁死
            double genReplayBc = Environment.GetEnvironmentVariable("OMEGA_ENABLE_LEGACY_BC_REPLAY") == "1"
                ? (disableAnneal ? replayBcFraction : (gen == 1 ? replayBcFraction : gen == 2 ? replayBcFraction * 0.35 : 0.0))
                : 0.0;
            double genAnchorKl = disableAnneal ? anchorKl
                : (gen == 1 ? anchorKl : gen == 2 ? anchorKl * 0.65 : Math.Max(0.015, anchorKl * 0.35));

            var activeTrajs = new List<string>();
            if (drillSteps > 0) activeTrajs.Add(drillTrajPath);
            // 231.md 维度4 修复：滑动窗口硬上限保留最近 4 代搜索轨迹
            activeTrajs.AddRange(gumbelTrajs.TakeLast(4));

            var pyArgs = new List<string> { trainPy, "--ast-bank", astBankPath, "--semantics", semantics, "--traj-files" };
            pyArgs.AddRange(activeTrajs);
            if (genReplayBc > 1e-6)
                pyArgs.AddRange(["--replay-bc-file", daggerTrajPath, "--replay-bc-fraction",
                    genReplayBc.ToString(System.Globalization.CultureInfo.InvariantCulture)]);
            pyArgs.AddRange([
                "--init-ckpt", currentCkpt,
                "--out-ckpt", nextCkpt,
                "--out-rnet", nextRnet,
                "--out-metrics", nextMetrics,
                "--epochs", stage5Epochs,
                "--batch-size", trainBatchSize,
                "--lr", stage5Lr,
                "--seed", (Seed(gen) & int.MaxValue).ToString(),
                "--zero-shot-indices"
            ]);
            pyArgs.AddRange(zeroShotIndices);
            if (Environment.GetEnvironmentVariable("OMEGA_ENABLE_LEGACY_RNAD_ANCHOR") == "1" && genAnchorKl > 1e-6)
            {
                pyArgs.AddRange(["--rnad-anchor", currentCkpt, "--rnad-kl",
                    genAnchorKl.ToString(System.Globalization.CultureInfo.InvariantCulture)]);
            }
            string repelCkptsEnv = Environment.GetEnvironmentVariable("OMEGA_REPEL_CKPTS");
            double repelKl = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_REPEL_KL"),
                System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double rkl)
                ? Math.Clamp(rkl, 0.0, 0.5) : 0.0;
            int repelMaxGen = Setting("OMEGA_REPEL_MAX_GEN", 999, 0, 999);
            var rList = string.IsNullOrWhiteSpace(repelCkptsEnv) ? Array.Empty<string>()
                : repelCkptsEnv.Split([';', ','], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                    .Where(File.Exists).ToArray();
            if (dynamicPeakMode && deckStates.Count > 0)
            {
                // 动态模式：只要存在历史峰就传 --repel-ckpts（便于 Python 输出分卡组 peakKl）；仅对 EXPLORE 卡组施加排斥，对 LOCKED 卡组 2x R-NaD 锚定
                var exploreDecks = deckStates.Where(kv => kv.Value == "EXPLORE").Select(kv => kv.Key).OrderBy(x => x, StringComparer.Ordinal).ToArray();
                var lockedDecks = deckStates.Where(kv => kv.Value == "LOCKED").Select(kv => kv.Key).OrderBy(x => x, StringComparer.Ordinal).ToArray();
                if (rList.Length > 0)
                {
                    pyArgs.Add("--repel-ckpts");
                    pyArgs.AddRange(rList);
                    if (exploreDecks.Length > 0 && repelKl > 1e-6)
                    {
                        string repelCap = Environment.GetEnvironmentVariable("OMEGA_REPEL_KL_CAP") ?? "0.80";
                        string repelStr = string.Join(",", exploreDecks.Select(dn =>
                        {
                            double wr = deckLastBenchWr.TryGetValue(dn, out double lw) ? lw
                                : deckBaselineWr.GetValueOrDefault(dn, 0.50);
                            double mult = Math.Clamp(0.6 + 3.5 * (benchMinWr - wr), 0.6, 2.5);
                            return $"{dn}:{mult:F2}";
                        }));
                        pyArgs.Add("--repel-kl");
                        pyArgs.Add(repelKl.ToString(System.Globalization.CultureInfo.InvariantCulture));
                        pyArgs.Add("--repel-kl-cap");
                        pyArgs.Add(repelCap);
                        pyArgs.Add("--repel-decks");
                        pyArgs.Add(repelStr);
                        ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen} DynamicRepel] EXPLORE({exploreDecks.Length}) -> {repelStr}");
                    }
                    else
                    {
                        pyArgs.Add("--repel-kl");
                        pyArgs.Add("0");
                    }
                }
                if (lockedDecks.Length > 0)
                {
                    string lockedStr = string.Join(",", lockedDecks);
                    pyArgs.Add("--locked-decks");
                    pyArgs.Add(lockedStr);
                    pyArgs.Add("--locked-rnad-mult");
                    pyArgs.Add(Environment.GetEnvironmentVariable("OMEGA_LOCKED_RNAD_MULT") ?? "2.0");
                    ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen} DynamicLock] LOCKED({lockedDecks.Length}, 2x锚定+让出算力) -> {lockedStr}");
                }
            }
            else if (rList.Length > 0 && repelKl > 1e-6 && gen <= repelMaxGen)
            {
                string repelCap = Environment.GetEnvironmentVariable("OMEGA_REPEL_KL_CAP") ?? "0.80";
                pyArgs.Add("--repel-kl");
                pyArgs.Add(repelKl.ToString(System.Globalization.CultureInfo.InvariantCulture));
                pyArgs.Add("--repel-kl-cap");
                pyArgs.Add(repelCap);
                string repelDecks = Environment.GetEnvironmentVariable("OMEGA_REPEL_DECKS");
                if (string.IsNullOrWhiteSpace(repelDecks)
                    && double.TryParse(Environment.GetEnvironmentVariable("OMEGA_REPEL_AUTO_BELOW_WR"),
                        System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double wrThresh)
                    && wrThresh > 0.0 && wrThresh < 1.0 && pfspDeckWeights.Count > 0)
                {
                    var autoWeak = new List<string>();
                    var diag = new List<string>();
                    foreach (var d in trainDecks)
                    {
                        if (!pfspDeckWeights.TryGetValue(d.Key, out double pw)) continue;
                        double wr = Math.Clamp(1.50 - pw, 0.0, 1.0);
                        if (wr < wrThresh && !string.IsNullOrWhiteSpace(d.Deck.Name))
                        {
                            autoWeak.Add(d.Deck.Name);
                            diag.Add($"{d.Deck.Name}({wr:P0})");
                        }
                    }
                    if (autoWeak.Count > 0)
                    {
                        repelDecks = string.Join(",", autoWeak.Distinct(StringComparer.Ordinal));
                        ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen} 自动排斥] 本代胜率 < {wrThresh:P0} 的卡组自动探新峰：{string.Join("、", diag)}");
                    }
                }
                if (!string.IsNullOrWhiteSpace(repelDecks))
                {
                    pyArgs.Add("--repel-decks");
                    pyArgs.Add(repelDecks);
                    ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen} Repel] --repel-decks -> {repelDecks}");
                }
                pyArgs.Add("--repel-ckpts");
                pyArgs.AddRange(rList);
            }
            AddCounterfactualArguments(pyArgs);
            using (OmegaTiming.Begin("self-play-learner-process")) RunLearner(pyArgs);

            rnadMetricsList.Add(JsonDocument.Parse(File.ReadAllText(nextMetrics)).RootElement.Clone());
            currentCkpt = nextCkpt;
            currentRnet = nextRnet;
            leagueRnets.Add(nextRnet);

            // 每代轻量进度考核：16 块 (64 局，约 6 秒) 纯裸网络 vs 旧贪心 AI，实时观察强化学习提升曲线
            try
            {
                using var genInf = new NativeSimdInferencer(nextRnet);
                var genVsLegacy = EvaluatePairedDuel(
                    $"Stage5 Gen-{gen} PureNet (0-Search)",
                    "Legacy Greedy Pilot",
                    workerPools,
                    heldOutDecks,
                    pairCount: Math.Min(evaluationBlocks, 16),
                    baseSeed: 320000 + gen * 1000,
                    makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, genInf, d.Deck,
                        simulationBudget: 0, enableExactLethalVerifier: false),
                    makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));
                ProgressDocLogger.Log(repoRoot,
                    $"[Stage 5 Gen-{gen}/{rnadGens} 实时考核] 纯裸网络(0搜索) vs 旧贪心AI 胜率：{genVsLegacy.Interval.Mean:P1} [{genVsLegacy.Interval.Low95:P1}, {genVsLegacy.Interval.High95:P1}]");
                OmegaResearchRun.WriteJson(Path.Combine(workDir, $"gen_eval_stage5_gen{gen}.json"), new
                {
                    label = $"stage5_gen{gen}",
                    rnet = Path.GetFileName(nextRnet),
                    games = Math.Min(evaluationBlocks, 16) * 4,
                    winRate = Math.Round(genVsLegacy.Interval.Mean, 4),
                    low95 = Math.Round(genVsLegacy.Interval.Low95, 4),
                    high95 = Math.Round(genVsLegacy.Interval.High95, 4),
                    updatedAt = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
                });
            }
            catch (Exception ex)
            {
                ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen} 实时考核] 跳过（{ex.Message}）");
            }

            // 动态 Peak 状态机：读取本代 deckStats (peakKl/stepKl/entropy) + 对《基准》快评，逐卡组状态流转并在全员锁定时提前收工
            if (dynamicPeakMode && benchDeckCandidate != null && deckStates.Count > 0)
            {
                try
                {
                    var deckStatsMap = new Dictionary<string, (double PeakKl, double StepKl, double Entropy)>(StringComparer.Ordinal);
                    using (var mDoc = JsonDocument.Parse(File.ReadAllText(nextMetrics)))
                    {
                        if (mDoc.RootElement.TryGetProperty("deckStats", out var dsObj) && dsObj.ValueKind == JsonValueKind.Object)
                        {
                            foreach (var prop in dsObj.EnumerateObject())
                            {
                                double pk = prop.Value.TryGetProperty("peakKl", out var e1) ? e1.GetDouble() : 0.0;
                                double sk = prop.Value.TryGetProperty("stepKl", out var e2) ? e2.GetDouble() : 0.0;
                                double en = prop.Value.TryGetProperty("entropy", out var e3) ? e3.GetDouble() : 0.0;
                                deckStatsMap[prop.Name] = (pk, sk, en);
                            }
                        }
                    }

                    using var genInfBench = new NativeSimdInferencer(nextRnet);
                    using var defInfBench = File.Exists(benchDefenderSpec) ? new NativeSimdInferencer(benchDefenderSpec) : null;
                    var benchRes = EvaluateDecksVsBenchmark(
                        workerPools, encoder, genInfBench, defInfBench, trainDecks, benchDeckCandidate,
                        gamesPerDeck: benchGamesPerDeck, sims: 0, baseSeed: 710000 + gen * 1000);

                    var transitions = new List<string>();
                    foreach (var d in trainDecks)
                    {
                        string dn = d.Deck.Name ?? "";
                        if (string.IsNullOrWhiteSpace(dn) || !deckStates.TryGetValue(dn, out string st)) continue;
                        double baseWr = deckBaselineWr.GetValueOrDefault(dn, 0.50);
                        double ladderWr = genLadderWr.GetValueOrDefault(dn, 0.50);
                        double benchWr = benchRes.TryGetValue(dn, out var br) ? br.WinRate : baseWr;
                        deckLastBenchWr[dn] = benchWr;
                        bool passLadder = ladderWr >= ladderPassThresh;
                        bool passBench = benchWr >= benchMinWr;
                        bool passBoth = passLadder && passBench;
                        var ds = deckStatsMap.TryGetValue(dn, out var dsVal) ? dsVal : (PeakKl: 0.0, StepKl: 0.05, Entropy: 0.0);
                        string nextSt = st;

                        if (st == "EXPLORE")
                        {
                            // 严格双门槛对称：提前结束探索必须同时过天梯与基准门槛，避免 E<->C 乒乓球；或达到最多探索代(maxExploreGen)
                            if (passBoth || gen >= maxExploreGen)
                            {
                                nextSt = "CONVERGE";
                                deckStableStreak[dn] = 0;
                            }
                        }
                        else if (st == "CONVERGE")
                        {
                            // 双门槛质检：天梯 < 52% 或 基准 < 65% 均算不及格，若仍在探索窗口内则打回 EXPLORE
                            if (!passBoth && gen < maxExploreGen + 2)
                            {
                                nextSt = "EXPLORE";
                                deckStableStreak[dn] = 0;
                            }
                            else
                            {
                                int streak = (ds.StepKl <= convergeStepKlThresh && passBoth) ? deckStableStreak.GetValueOrDefault(dn, 0) + 1 : 0;
                                deckStableStreak[dn] = streak;
                                int needStreak = (passBoth && benchWr >= Math.Max(benchMinWr + 0.05, baseWr + 0.06)) ? 1 : 2;
                                if (streak >= needStreak) nextSt = "LOCKED";
                            }
                        }
                        else if (st == "LOCKED")
                        {
                            // 防止已锁定卡组在共享网络中被带偏跌破双门槛
                            if ((ladderWr < ladderPassThresh - 0.04 || benchWr < benchMinWr - 0.05) && gen < maxExploreGen + 2)
                            {
                                nextSt = "EXPLORE";
                                deckStableStreak[dn] = 0;
                            }
                        }
                        if (nextSt != st)
                        {
                            deckStates[dn] = nextSt;
                            transitions.Add($"{dn}:{st[0]}->{nextSt[0]}(lad={ladderWr:P0},ben={benchWr:P0},pk={ds.PeakKl:F2},sk={ds.StepKl:F3},H={ds.Entropy:F2})");
                        }
                    }

                    int nExp = deckStates.Values.Count(v => v == "EXPLORE");
                    int nConv = deckStates.Values.Count(v => v == "CONVERGE");
                    int nLock = deckStates.Values.Count(v => v == "LOCKED");
                    double avgBenchWr = benchRes.Count > 0 ? benchRes.Values.Average(x => x.WinRate) : 0.0;
                    OmegaResearchRun.WriteJson(Path.Combine(workDir, $"gen_deck_bench_stage5_gen{gen}.json"), new
                    {
                        label = $"stage5_gen{gen}",
                        benchmarkDeck = benchDeckCandidate.Deck.Name,
                        defender = Path.GetFileName(benchDefenderSpec),
                        gamesPerDeck = benchGamesPerDeck,
                        avgWinRate = Math.Round(avgBenchWr, 4),
                        counts = new { explore = nExp, converge = nConv, locked = nLock },
                        decks = benchRes.ToDictionary(
                            kv => kv.Key,
                            kv => new
                            {
                                wins = kv.Value.Wins,
                                losses = kv.Value.Losses,
                                draws = kv.Value.Draws,
                                winRate = Math.Round(kv.Value.WinRate, 4),
                                state = deckStates.GetValueOrDefault(kv.Key, "EXPLORE"),
                                peakKl = Math.Round(deckStatsMap.GetValueOrDefault(kv.Key).PeakKl, 4),
                                stepKl = Math.Round(deckStatsMap.GetValueOrDefault(kv.Key).StepKl, 4),
                                entropy = Math.Round(deckStatsMap.GetValueOrDefault(kv.Key).Entropy, 4),
                            }),
                        updatedAt = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
                    });
                    OmegaResearchRun.WriteJson(dynStatePath, new { gen, states = deckStates, stableStreak = deckStableStreak, baselineWr = deckBaselineWr });
                    ProgressDocLogger.Log(repoRoot,
                        $"[DynamicPeak Gen-{gen}] 对《{benchDeckCandidate.Deck.Name}》均胜 {avgBenchWr:P1} | 状态 E={nExp} C={nConv} L={nLock}" +
                        (transitions.Count > 0 ? $" | 切换: {string.Join(", ", transitions)}" : ""));

                    if (gen >= 3 && (double)nLock / Math.Max(1, deckStates.Count) >= earlyStopLockedRatio)
                    {
                        ProgressDocLogger.Log(repoRoot, $"[DynamicPeak 早停] 第 {gen} 代已有 {nLock}/{deckStates.Count} 套卡组收敛锁定（>= {earlyStopLockedRatio:P0}），提前封存本轮 Peak！");
                        OmegaResearchRun.WriteJson(Path.Combine(workDir, "stage5_peak_done.json"), new
                        {
                            earlyStopped = true,
                            finalGen = gen,
                            finalCkpt = nextCkpt,
                            finalRnet = nextRnet,
                            avgBenchWr = Math.Round(avgBenchWr, 4),
                            locked = nLock,
                            total = deckStates.Count,
                            updatedAt = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
                        });
                        break;
                    }
                }
                catch (Exception ex)
                {
                    ProgressDocLogger.Log(repoRoot, $"[DynamicPeak Gen-{gen}] 状态更新跳过（{ex.Message}）");
                }
            }
        }

        if (dynamicPeakMode && !File.Exists(Path.Combine(workDir, "stage5_peak_done.json")))
        {
            OmegaResearchRun.WriteJson(Path.Combine(workDir, "stage5_peak_done.json"), new
            {
                earlyStopped = false,
                finalGen = rnadGens,
                finalCkpt = currentCkpt,
                finalRnet = currentRnet,
                updatedAt = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
            });
        }

        string finalProdRnet = currentRnet;
        string finalProdCkpt = currentCkpt;

        // =========================================================================
        // Stage 5 全矩阵消融与三重学术硬门禁考核（零人工教师外挂干预！）
        // =========================================================================
        using var finalInferencer = ManagedCudaInferencer.CreateBestAvailable(
            repoRoot, astBankPath, finalProdCkpt, finalProdRnet, encoder.NumCards, preferCuda: true, encoder: encoder);

        // 消融 1 (Gate 4B 终审): 纯裸网络 (0 搜索) vs 旧贪心 AI (>= 75.0%)
        var pureNetVsLegacy = EvaluatePairedDuel(
            "Pure ReshadowNet (0-Search)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: evaluationBlocks, baseSeed: 315000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
            evidenceDirectory: Path.Combine(workDir, "duels", "pureNetVsLegacy"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);
        ProgressDocLogger.Log(repoRoot, $"[Ablation 1] Pure ReshadowNet (0-Search) vs Legacy Greedy: {pureNetVsLegacy.Interval.Mean:P1} [{pureNetVsLegacy.Interval.Low95:P1}, {pureNetVsLegacy.Interval.High95:P1}]");
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.FinalPolicy, pureNetVsLegacy));

        if (fastBootstrap)
        {
            var fastGates = _gates.ToArray();
            var fastReport = new OmegaTrainingReport(
                masterPool.PoolId, settings.EnabledPacks, encoder.NumCards,
                heldOutCardIds.OrderBy(x => x).ToArray(), stage4Json, rnadMetricsList,
                pureNetVsLegacy, null, null, null, null, 0, 0, finalProdRnet,
                Math.Round(totalSw.Elapsed.TotalSeconds, 2), fastGates, OmegaEvaluationProtocol.Version, s4PureVsLegacy, null);
            string fastReportPath = Path.Combine(workDir, "training-report.json");
            OmegaResearchRun.WriteJson(fastReportPath, fastReport);
            OmegaResearchRun.WriteJson(Path.Combine(workDir, "candidate.json"), new
            {
                status = "fast-bootstrap-ready",
                rnet = finalProdRnet, checkpoint = finalProdCkpt,
                weightsSha256 = OmegaResearchRun.HashFile(finalProdRnet),
                checkpointSha256 = OmegaResearchRun.HashFile(finalProdCkpt),
                astBankSha256 = OmegaResearchRun.HashFile(astBankPath),
                trainingRosterSha256 = OmegaResearchRun.HashFile(Path.Combine(workDir, "rosters.json")),
                reportSha256 = OmegaResearchRun.HashFile(fastReportPath),
            });
            ProgressDocLogger.Log(repoRoot, $"[OMEGA_FAST_BOOTSTRAP=1] 已跳过 1120+ 局重型消融评估，冷启动权重就绪：{finalProdCkpt} ({totalSw.Elapsed.TotalSeconds:F1}s)");
            return fastReport;
        }

        // 消融 2: 完整 ReshadowZero (V5 多步双向 PUCT 树搜索 N=32, 覆盖完整己方回合 + 敌方反打) vs 旧贪心 AI
        var zeroVsLegacy = EvaluatePairedDuel(
            "ReshadowZero V5 (HistoryTree N=32, 1-Turn)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: evaluationBlocks, baseSeed: 365000,
            makeChallenger: (rt, _) => new OmegaHistoryPilot(encoder, finalInferencer,
                simulationBudget: 32, leafBatchSize: 8, maxSearchDepth: 16, maxSearchTurns: 1, enableEnemyResponse: true,
                useAutoregressiveChoice: false, pool: rt, exactLethalNodeLimit: 128),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsLegacy"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);
        ProgressDocLogger.Log(repoRoot, $"[Ablation 2] ReshadowZero V5 (HistoryTree N=32) vs Legacy Greedy: {zeroVsLegacy.Interval.Mean:P1} [{zeroVsLegacy.Interval.Low95:P1}, {zeroVsLegacy.Interval.High95:P1}]");

        // 消融 3: 完整 ReshadowZero V5 (HistoryTree N=32) vs 纯裸网络 (0 搜索)
        var zeroVsPureNet = EvaluatePairedDuel(
            "ReshadowZero V5 (HistoryTree N=32, 1-Turn)",
            "Pure ReshadowNet (0-Search)",
            workerPools, heldOutDecks, pairCount: evaluationBlocks, baseSeed: 395000,
            makeChallenger: (rt, _) => new OmegaHistoryPilot(encoder, finalInferencer,
                simulationBudget: 32, leafBatchSize: 8, maxSearchDepth: 16, maxSearchTurns: 1, enableEnemyResponse: true,
                useAutoregressiveChoice: false, pool: rt, exactLethalNodeLimit: 128),
            makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsPureNet"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);
        ProgressDocLogger.Log(repoRoot, $"[Ablation 3] ReshadowZero V5 (HistoryTree N=32) vs Pure ReshadowNet (0-Search): {zeroVsPureNet.Interval.Mean:P1} [{zeroVsPureNet.Interval.Low95:P1}, {zeroVsPureNet.Interval.High95:P1}]");

        // Gate 5A: 完整 ReshadowZero V5 (HistoryTree N=32) vs 多步符号集束教师 (w=5, d=4) (> 58.0%)
        var zeroVsTeacher = EvaluatePairedDuel(
            "ReshadowZero V5 (HistoryTree N=32, 1-Turn)",
            "Gen-0 Symbolic Beam Teacher (w=5,d=4)",
            workerPools, heldOutDecks, pairCount: evaluationBlocks, baseSeed: 710000,
            makeChallenger: (rt, _) => new OmegaHistoryPilot(encoder, finalInferencer,
                simulationBudget: 32, leafBatchSize: 8, maxSearchDepth: 16, maxSearchTurns: 1, enableEnemyResponse: true,
                useAutoregressiveChoice: false, pool: rt, exactLethalNodeLimit: 128),
            makeDefender: (rt, d) => new BootstrapBeamTeacher(rt, d.Deck, sharedProfiles,
                beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1),
            evidenceDirectory: Path.Combine(workDir, "duels", "zeroVsTeacher"),
            evidenceFiles: [astBankPath, finalProdCkpt, finalProdRnet, Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);
        ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gate-5A] ReshadowZero V5 vs Gen-0 Beam Teacher(w=5,d=4) 胜率：{zeroVsTeacher.Interval.Mean:P1} [{zeroVsTeacher.Interval.Low95:P1}, {zeroVsTeacher.Interval.High95:P1}]");
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Teacher, zeroVsTeacher));

        // Gate 5B: 战术残局 100% 通过
        var puzzleRes = TacticalBenchmarkSuite.EvaluateAll(masterPool,
            (rt, _) => new OmegaHistoryPilot(encoder, finalInferencer,
                simulationBudget: 32, leafBatchSize: 8, maxSearchDepth: 16, maxSearchTurns: 1, enableEnemyResponse: true,
                useAutoregressiveChoice: false, pool: rt, exactLethalNodeLimit: 128), verbose: verbose);
        int puzzlesPassed = puzzleRes.Count(p => p.Passed);
        string failedP = puzzlesPassed < puzzleRes.Count
            ? " 未过: " + string.Join(", ", puzzleRes.Where(x => !x.Passed).Select(x => $"{x.Id}({x.Detail})"))
            : "";
        ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gate-5B] 6 题终局战术残局通过率：{puzzlesPassed}/{puzzleRes.Count}{failedP}");
        RecordGate(repoRoot, OmegaEvaluationProtocol.TacticsGate(TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath))));

        // Gate 5C measures dependence on ID residuals for previously seen cards.
        var zeroShotVsFull = EvaluateSeenIdAblation(
            repoRoot, workDir, astBankPath, finalProdCkpt, finalProdRnet,
            workerPools, masterPool, masterView, settings, encoder, heldOutCardIds, heldOutDecks, evaluationBlocks);

        ProgressDocLogger.Log(repoRoot,
            $"[Stage 5 Gate-5C] Seen-card ID ablation: {zeroShotVsFull.Interval.Mean:P1} " +
            $"[{zeroShotVsFull.Interval.Low95:P1}, {zeroShotVsFull.Interval.High95:P1}]");
        RecordGate(repoRoot, OmegaEvaluationProtocol.DuelGate(OmegaEvaluationProtocol.Mask, zeroShotVsFull));

        totalSw.Stop();
        GateOutcome[] gateSnapshot;
        lock (_gates) gateSnapshot = _gates.ToArray();
        int gatesPassed = gateSnapshot.Count(g => g.Passed);

        var report = new OmegaTrainingReport(
            masterPool.PoolId,
            settings.EnabledPacks,
            encoder.NumCards,
            heldOutCardIds.OrderBy(x => x).ToArray(),
            stage4Json,
            rnadMetricsList,
            pureNetVsLegacy,
            zeroVsLegacy,
            zeroVsPureNet,
            zeroVsTeacher,
            zeroShotVsFull,
            puzzlesPassed,
            puzzleRes.Count,
            finalProdRnet,
            Math.Round(totalSw.Elapsed.TotalSeconds, 2),
            gateSnapshot, OmegaEvaluationProtocol.Version, s4PureVsLegacy, TacticalBenchmarkSuite.Review(puzzleRes, OmegaResearchRun.HashFile(astBankPath)));

        string reportPath = Path.Combine(workDir, "training-report.json");
        OmegaResearchRun.WriteJson(reportPath, report);
        OmegaResearchRun.WriteJson(Path.Combine(workDir, "timing.json"), telemetry.Snapshot());
        OmegaResearchRun.WriteJson(Path.Combine(workDir, "candidate.json"), new
        {
            status = "awaiting-sealed-evaluation",
            rnet = finalProdRnet, checkpoint = finalProdCkpt,
            weightsSha256 = OmegaResearchRun.HashFile(finalProdRnet),
            checkpointSha256 = OmegaResearchRun.HashFile(finalProdCkpt),
            astBankSha256 = OmegaResearchRun.HashFile(astBankPath),
            trainingRosterSha256 = OmegaResearchRun.HashFile(Path.Combine(workDir, "rosters.json")),
            reportSha256 = OmegaResearchRun.HashFile(reportPath),
            trainingSeed, semantics, anchorKl, replayBcFraction, workers, bootGames, daggerGames, drillCount, counterfactualGames,
            rnadGens, selfPlayGames, evaluationBlocks,
            teacherCorpusProvenanceSha256 = File.Exists(Path.Combine(workDir, "teacher-corpus-provenance.json"))
                ? OmegaResearchRun.HashFile(Path.Combine(workDir, "teacher-corpus-provenance.json")) : null,
            trajectoryHashes = Directory.EnumerateFiles(workDir, "*.otraj").OrderBy(x => x, StringComparer.Ordinal)
                .ToDictionary(Path.GetFileName, OmegaResearchRun.HashFile)
        });
        ProgressDocLogger.Log(repoRoot,
            $"[Stage 5 考核汇总 {gatesPassed}/{gateSnapshot.Length}] PureNet={pureNetVsLegacy.Interval.Mean:P1} | ZeroVsTeacher={zeroVsTeacher.Interval.Mean:P1} | Puzzles={puzzlesPassed}/12 | ZeroShot={zeroShotVsFull.Interval.Mean:P1} (总耗时 {report.TotalElapsedSeconds:F1}s)");
        return report;
    }

    private static int Setting(string name, int fallback, int min, int max)
    {
        string value = Environment.GetEnvironmentVariable(name);
        if (value == null) return fallback;
        if (!int.TryParse(value, out int n) || n < min || n > max)
            throw new ArgumentException($"{name} must be between {min} and {max}.");
        return n;
    }

    private static TrainingExclusions ReadTrainingExclusions(CardPoolRuntime pool)
    {
        string path = Environment.GetEnvironmentVariable("OMEGA_EXCLUSION_PLAN");
        if (string.IsNullOrWhiteSpace(path)) return new(SelectHeldOutZeroShotCardIds(pool).Order().ToArray(), []);
        var plan = JsonSerializer.Deserialize<TrainingExclusions>(File.ReadAllText(path), SearchSettings.JsonOptions)
            ?? throw new InvalidDataException("Empty training exclusion plan.");
        int[] cards = plan.CardIds ?? [];
        int[][] combinations = plan.CoreCombinations ?? [];
        if (combinations.Any(c => c == null || c.Distinct().Count() < 2)
            || cards.Concat(combinations.SelectMany(c => c)).Any(id => !pool.AllCards.TryGetValue(id, out var card) || card.IsToken))
            throw new InvalidDataException("Training exclusions require registered collectible cards and combinations of at least two cards.");
        return new(cards.Distinct().Order().ToArray(), combinations);
    }

    private static bool ContainsExcludedCore(Candidate deck, int[][] excluded)
        => excluded?.Any(core => core.All(id => deck.Deck.Cards.Any(x => x.cardId == id))) == true;

    internal static void RequireStandardSubset(CardPoolRuntime pool)
    {
        var packs = pool.EnabledPackIds.Select(p => p switch
        {
            "sv2-basic" => "基本卡", "sv2-01" => "传说揭幕", _ => p
        }).ToHashSet(StringComparer.Ordinal);
        if (!packs.SetEquals(["基本卡", "传说揭幕"]))
            throw new InvalidOperationException("正式演化要求基本卡和传说揭幕。实际启用包为 " + string.Join(", ", packs.Order()));
    }

    internal static SearchSettings CreateStandardSubsetSettings(string gameRoot)
    {
        string data = Path.Combine(gameRoot, "data");
        string oldPool = Path.Combine(data, "pools", "official-standard.pool.json");
        bool historicalLayout = File.Exists(oldPool);
        return new()
        {
            PoolFile = historicalLayout ? oldPool : Path.Combine(data, "二代", "二代.pool.json"),
            PacksDirectory = historicalLayout ? Path.Combine(data, "packs") : data,
            EnabledPacks = historicalLayout ? ["sv2-basic", "sv2-01"] : ["基本卡", "传说揭幕"],
            Ais = SevenClans.Select(c => new AiSettings { Id = c, LeaderClan = c, IncludeNeutral = true }).ToArray(),
        };
    }

    internal static HashSet<int> SelectHeldOutZeroShotCardIds(CardPoolRuntime masterPool)
        => masterPool.AllCards.Values
            .Where(c => !c.IsToken && c.PackId is ("sv2-01" or "传说揭幕") && c.Rarity >= 3)
            .OrderBy(c => c.CardId)
            .Where((_, i) => i % 4 == 0)
            .Take(10)
            .Select(c => c.CardId)
            .ToHashSet();

    /// <summary>
    /// 232.md 维度6 P1 修复：仅屏蔽 10 张已学出非零 ID 残差的高稀有度核心卡，
    /// 不再混入本就没有 id_residual 的物理留出卡（避免 50% 恒等镜像稀释真实 ID 消融退化）。
    /// </summary>
    private static HashSet<int> BuildZeroShotEvalMaskIds(CardPoolRuntime masterPool, HashSet<int> heldOutCardIds)
    {
        var mask = new HashSet<int>();
        foreach (var cid in masterPool.AllCards.Values
            .Where(c => !c.IsToken && c.PackId is ("sv2-01" or "传说揭幕") && c.Rarity >= 3 && !heldOutCardIds.Contains(c.CardId))
            .OrderBy(c => c.CardId)
            .Where((_, i) => i % 3 == 0)
            .Take(10)
            .Select(c => c.CardId))
        {
            mask.Add(cid);
        }
        return mask;
    }

    private static AblationMatchupSummary EvaluateSeenIdAblation(
        string repoRoot,
        string workDir,
        string astBankPath,
        string fullCkptPath,
        string fullRnetPath,
        CardPoolRuntime[] workerPools,
        CardPoolRuntime masterPool,
        CardPool masterView,
        SearchSettings settings,
        OmegaEncoder encoder,
        HashSet<int> heldOutCardIds,
        IReadOnlyList<Candidate> heldOutDecks,
        int blocks = 48)
    {
        blocks = Setting("OMEGA_ID_ABLATION_BLOCKS", blocks, 1, 10000);
        var zeroShotEvalMaskIds = BuildZeroShotEvalMaskIds(masterPool, heldOutCardIds);
        var zeroShotDecks = BuildZeroShotTestDecks(masterPool, masterView, settings, zeroShotEvalMaskIds, heldOutDecks);
        string zsRnetPath = Path.Combine(workDir, "zs_eval_masked.rnet");
        string zsCheckpointPath = Path.Combine(workDir, "zs_eval_masked.pt");
        string omegaCorePy = Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py");

        var args = new List<string>
        {
            omegaCorePy,
            "--mode", "adapt",
            "--ast-bank", astBankPath,
            "--ckpt", fullCkptPath,
            "--rnet", zsRnetPath,
            "--out-ckpt", zsCheckpointPath,
            "--zero-shot-indices"
        };
        foreach (int cid in zeroShotEvalMaskIds.OrderBy(x => x))
            if (encoder.CardIdToIndex.TryGetValue(cid, out int idx))
                args.Add(idx.ToString());

        Stage3SelfTest.RunPython(args);
        encoder.SaveBaseVocabJson(Path.Combine(workDir, "zs_eval_masked_base_vocab.json"));
        using var zsSimd = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, zsCheckpointPath, zsRnetPath,
            encoder.NumCards, preferCuda: true, encoder: encoder);
        using var fullSimd = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, fullCkptPath, fullRnetPath,
            encoder.NumCards, preferCuda: true, encoder: encoder);
        var report = EvaluatePairedDuel(
                "ReshadowZero (Seen High-Rarity AST-Only)",
                "ReshadowZero (Full ID + AST)",
                workerPools,
                zeroShotDecks,
                pairCount: blocks,
                baseSeed: 820000,
                makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, zsSimd, d.Deck,
                    simulationBudget: 8, enableExactLethalVerifier: true),
                makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, fullSimd, d.Deck,
                    simulationBudget: 8, enableExactLethalVerifier: true),
            evidenceDirectory: Path.Combine(workDir, "duels", "zero-shot-ast"),
            evidenceFiles: [astBankPath, zsRnetPath, fullRnetPath, zsCheckpointPath, fullCkptPath,
                Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")]);
        RequireHealthyInference(zsSimd);
        RequireHealthyInference(fullSimd);
        return report;
    }

    private static void RequireHealthyInference(IOmegaInferencer model)
    {
        if (Environment.GetEnvironmentVariable("OMEGA_USE_CUDA") == "1" && model is NativeSimdInferencer)
            throw new InvalidOperationException("CUDA was required but a native CPU predictor was supplied.");
        if (model is ManagedCudaInferencer managed &&
            (managed.Counters.CudaFaults != 0 || managed.Counters.SimdItems != 0))
            throw new InvalidOperationException("CUDA training or evaluation recorded a fault or SIMD fallback.");
    }

    internal static Candidate LoadSingleDeckCandidate(
        string filePath, CardPoolRuntime masterPool, CardPool masterView, SearchSettings settings)
    {
        if (string.IsNullOrWhiteSpace(filePath) || !File.Exists(filePath)) return null;
        var aiByClan = settings.Ais.ToDictionary(a => a.LeaderClan, StringComparer.OrdinalIgnoreCase);
        using var doc = JsonDocument.Parse(File.ReadAllText(filePath));
        var root = doc.RootElement;
        string clan = root.TryGetProperty("leader_clan", out var lc) ? lc.GetString() :
                      root.TryGetProperty("leaderClan", out var lc2) ? lc2.GetString() : null;
        if (string.IsNullOrWhiteSpace(clan) || !aiByClan.TryGetValue(clan, out var ai)) return null;
        string fname = Path.GetFileName(filePath);
        string name = root.TryGetProperty("name", out var nm) ? nm.GetString() : Path.GetFileNameWithoutExtension(fname);
        string deckId = root.TryGetProperty("deck_id", out var did) ? did.GetString() : Path.GetFileNameWithoutExtension(fname);
        if (!root.TryGetProperty("cards", out var cardsEl) || cardsEl.ValueKind != JsonValueKind.Array) return null;

        var cards = new List<(int cardId, int count)>();
        foreach (var item in cardsEl.EnumerateArray())
        {
            int cid = item.TryGetProperty("card_id", out var ci) ? ci.GetInt32() : item.GetProperty("cardId").GetInt32();
            int cnt = item.GetProperty("count").GetInt32();
            if (!masterPool.AllCards.ContainsKey(cid)) return null;
            cards.Add((cid, cnt));
        }
        if (cards.Sum(x => x.count) < masterView.BaseRules.MinDeckSize) return null;

        var deck = new ConstructedDeck
        {
            DeckId = deckId ?? fname,
            Name = name ?? fname,
            PoolId = masterPool.PoolId,
            LeaderClan = clan,
            Cards = cards,
        };
        var frozenBase = OmegaEvidence.FrozenDeck(deck);
        var frozen = new ConstructedDeck
        {
            DeckId = frozenBase.DeckId,
            Name = deck.Name,
            PoolId = frozenBase.PoolId,
            LeaderClan = frozenBase.LeaderClan,
            Cards = frozenBase.Cards,
        };
        var profile = DeckRuleResolver.ResolveAndValidate(frozen, masterView);
        string key = $"{clan}|bench|{deckId}|{string.Join(",", cards.OrderBy(x => x.cardId).Select(x => $"{x.cardId}x{x.count}"))}";
        return new Candidate(ai, frozen, profile, key);
    }

    internal static Dictionary<string, (int Wins, int Losses, int Draws, double WinRate)> EvaluateDecksVsBenchmark(
        CardPoolRuntime[] workerPools,
        OmegaEncoder encoder,
        IOmegaInferencer challengerInf,
        IOmegaInferencer defenderInfOrNullForLegacy,
        IReadOnlyList<Candidate> decks,
        Candidate benchmarkDeck,
        int gamesPerDeck = 32,
        int sims = 0,
        int baseSeed = 710000)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var validDecks = decks.Where(d => !string.IsNullOrWhiteSpace(d.Deck.Name)).ToArray();
        var wins = new int[validDecks.Length];
        var losses = new int[validDecks.Length];
        var draws = new int[validDecks.Length];
        var jobs = new List<(int DeckIdx, Candidate Deck, int Seed, int First)>(validDecks.Length * gamesPerDeck);
        for (int i = 0; i < validDecks.Length; i++)
        {
            for (int g = 0; g < gamesPerDeck; g++)
                jobs.Add((i, validDecks[i], baseSeed + i * 500 + (g / 2), g % 2));
        }
        int cursor = -1;
        Parallel.For(0, workerPools.Length, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int idx;
            while ((idx = Interlocked.Increment(ref cursor)) < jobs.Count)
            {
                var job = jobs[idx];
                ITacticalAgent pA = new GumbelSearchPilot(rt, encoder, challengerInf, job.Deck.Deck,
                    simulationBudget: sims, enableExactLethalVerifier: sims > 0);
                ITacticalAgent pB = defenderInfOrNullForLegacy != null
                    ? new GumbelSearchPilot(rt, encoder, defenderInfOrNullForLegacy, benchmarkDeck.Deck,
                        simulationBudget: sims, enableExactLethalVerifier: sims > 0)
                    : new LegacyPilotAdapter(new Pilot(benchmarkDeck.Ai, 77));
                var (_, winner) = PlayAndRecordMatch(rt, vw, null, job.Deck, benchmarkDeck, pA, pB, job.Seed, firstPlayer: job.First);
                if (winner == 0) Interlocked.Increment(ref wins[job.DeckIdx]);
                else if (winner == 1) Interlocked.Increment(ref losses[job.DeckIdx]);
                else Interlocked.Increment(ref draws[job.DeckIdx]);
            }
        });
        var result = new Dictionary<string, (int, int, int, double)>(StringComparer.Ordinal);
        for (int i = 0; i < validDecks.Length; i++)
        {
            int tot = Math.Max(1, wins[i] + losses[i] + draws[i]);
            double wr = (wins[i] + 0.5 * draws[i]) / tot;
            result[validDecks[i].Deck.Name] = (wins[i], losses[i], draws[i], wr);
        }
        return result;
    }

    public static int RunDeckBenchmarkCli(
        string rnetChallenger,
        string defenderSpec = "legacy",
        string benchDeckPath = null,
        int gamesPerDeck = 32,
        int sims = 0,
        int workers = 8,
        string outJson = null)
    {
        if (!File.Exists(rnetChallenger))
        {
            Console.Error.WriteLine($"[DeckBench] 找不到模型文件：{rnetChallenger}");
            return 1;
        }
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = CreateStandardSubsetSettings(gameRoot);
        int wCount = Math.Clamp(workers, 1, 32);
        var workerPools = LoadPoolsParallel(() => settings.LoadPool(gameRoot), wCount);
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();

        string dir = Path.GetDirectoryName(Path.GetFullPath(rnetChallenger)) ?? "";
        string astBank = Path.Combine(dir, "sv2_01_ast_bank.json");
        Dictionary<string, int> vocab = null;
        if (File.Exists(astBank))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(astBank));
            if (doc.RootElement.TryGetProperty("tokenVocab", out var tv))
            {
                vocab = new Dictionary<string, int>(StringComparer.Ordinal);
                foreach (var prop in tv.EnumerateObject()) vocab[prop.Name] = prop.Value.GetInt32();
            }
        }
        var encoder = vocab != null ? new OmegaEncoder(masterPool, vocab) : new OmegaEncoder(masterPool);
        var ladder = LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);
        if (string.IsNullOrWhiteSpace(benchDeckPath))
            benchDeckPath = Path.Combine(gameRoot, "decks", "benchmarks", "benchmark_royal.deck.json");
        var benchDeck = LoadSingleDeckCandidate(benchDeckPath, masterPool, masterView, settings);
        if (benchDeck == null)
        {
            Console.Error.WriteLine($"[DeckBench] 无法加载基准卡组：{benchDeckPath}");
            return 1;
        }

        bool useCudaBench = (Environment.GetEnvironmentVariable("OMEGA_USE_CUDA") == "1" && sims > 0)
            || Environment.GetEnvironmentVariable("OMEGA_BENCH_CUDA") == "1";
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string envAst = Environment.GetEnvironmentVariable("OMEGA_AST_BANK");
        string effectiveAst = !string.IsNullOrWhiteSpace(envAst) && File.Exists(envAst)
            ? envAst
            : File.Exists(astBank)
                ? astBank
                : Path.Combine(repoRoot, "tools", "decksearch", "models", "adapted_43d39ed55785_ast.json");
        string ckptA = Path.ChangeExtension(rnetChallenger, ".pt");
        string ckptB = (!string.Equals(defenderSpec, "legacy", StringComparison.OrdinalIgnoreCase) && File.Exists(defenderSpec))
            ? Path.ChangeExtension(defenderSpec, ".pt") : null;
        bool sharedCuda = useCudaBench && File.Exists(ckptA) && File.Exists(effectiveAst);
        bool cudaB = sharedCuda && ckptB != null && File.Exists(ckptB);
        ManagedCudaInferencer managedCuda = sharedCuda
            ? ManagedCudaInferencer.CreateOnPolicy(gameRoot, effectiveAst, ckptA, rnetChallenger, Array.Empty<int>(), cudaB ? new[] { ckptB } : null)
            : null;
        using IOmegaInferencer infA = managedCuda ?? (IOmegaInferencer)new NativeSimdInferencer(rnetChallenger);
        IOmegaInferencer infB = (!string.Equals(defenderSpec, "legacy", StringComparison.OrdinalIgnoreCase) && File.Exists(defenderSpec))
            ? (cudaB ? managedCuda!.UseOpponent(1, defenderSpec) : new NativeSimdInferencer(defenderSpec))
            : null;
        using IDisposable infBDispose = cudaB ? null : infB;
        Console.WriteLine($"[DeckBench] backend infA={infA.GetType().Name} infB={(infB != null ? infB.GetType().Name : "Legacy")} ast={Path.GetFileName(effectiveAst)}");
        var res = EvaluateDecksVsBenchmark(workerPools, encoder, infA, infB, ladder, benchDeck,
            gamesPerDeck: Math.Clamp(gamesPerDeck, 2, 400), sims: Math.Max(0, sims), baseSeed: 720000);
        double avgWr = res.Count > 0 ? res.Values.Average(v => v.WinRate) : 0.0;
        double elapsed = sw.Elapsed.TotalSeconds;
        Console.WriteLine($"[DeckBench] {Path.GetFileNameWithoutExtension(rnetChallenger)} vs {(infB != null ? Path.GetFileNameWithoutExtension(defenderSpec) : "Legacy")}({benchDeck.Deck.Name}) {gamesPerDeck}局/套 均胜={avgWr:P1} ({elapsed:F1}s)");
        foreach (var kv in res.OrderBy(x => x.Value.WinRate))
            Console.WriteLine($"  {kv.Key,-10} {kv.Value.Wins,3}W-{kv.Value.Losses,3}L-{kv.Value.Draws,2}D ({kv.Value.WinRate:P1})");
        if (!string.IsNullOrWhiteSpace(outJson))
        {
            OmegaResearchRun.WriteJson(outJson, new
            {
                label = Path.GetFileNameWithoutExtension(rnetChallenger),
                defender = infB != null ? Path.GetFileNameWithoutExtension(defenderSpec) : "legacy",
                benchmarkDeck = benchDeck.Deck.Name,
                gamesPerDeck,
                sims,
                avgWinRate = Math.Round(avgWr, 4),
                elapsedSec = Math.Round(elapsed, 2),
                decks = res.ToDictionary(kv => kv.Key, kv => new { wins = kv.Value.Wins, losses = kv.Value.Losses, draws = kv.Value.Draws, winRate = Math.Round(kv.Value.WinRate, 4) }),
                updatedAt = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")
            });
        }
        return 0;
    }

    internal static List<Candidate> LoadCuratedLadderDecks(
        string gameRoot, CardPoolRuntime masterPool, CardPool masterView, SearchSettings settings)
    {
        var result = new List<Candidate>();
        string dir = Environment.GetEnvironmentVariable("OMEGA_LADDER_DECKS_DIR");
        if (string.IsNullOrWhiteSpace(dir))
            dir = Path.Combine(gameRoot, "decks", "ladder-sv2-01");
        if (!Directory.Exists(dir)) return result;

        var aiByClan = settings.Ais.ToDictionary(a => a.LeaderClan, StringComparer.OrdinalIgnoreCase);
        foreach (var file in Directory.GetFiles(dir, "*.deck.json").OrderBy(x => x, StringComparer.OrdinalIgnoreCase))
        {
            string fname = Path.GetFileName(file);
            if (fname.StartsWith("official", StringComparison.OrdinalIgnoreCase)) continue;
            using var doc = JsonDocument.Parse(File.ReadAllText(file));
            var root = doc.RootElement;
            string clan = root.TryGetProperty("leader_clan", out var lc) ? lc.GetString() :
                          root.TryGetProperty("leaderClan", out var lc2) ? lc2.GetString() : null;
            if (string.IsNullOrWhiteSpace(clan) || !aiByClan.TryGetValue(clan, out var ai)) continue;
            string name = root.TryGetProperty("name", out var nm) ? nm.GetString() : Path.GetFileNameWithoutExtension(fname);
            string deckId = root.TryGetProperty("deck_id", out var did) ? did.GetString() : Path.GetFileNameWithoutExtension(fname);
            if (!root.TryGetProperty("cards", out var cardsEl) || cardsEl.ValueKind != JsonValueKind.Array) continue;

            var cards = new List<(int cardId, int count)>();
            bool allKnown = true;
            foreach (var item in cardsEl.EnumerateArray())
            {
                int cid = item.TryGetProperty("card_id", out var ci) ? ci.GetInt32() : item.GetProperty("cardId").GetInt32();
                int cnt = item.GetProperty("count").GetInt32();
                if (!masterPool.AllCards.ContainsKey(cid)) { allKnown = false; break; }
                cards.Add((cid, cnt));
            }
            if (!allKnown || cards.Sum(x => x.count) < masterView.BaseRules.MinDeckSize) continue;

            var deck = new ConstructedDeck
            {
                DeckId = deckId ?? fname,
                Name = name ?? fname,
                PoolId = masterPool.PoolId,
                LeaderClan = clan,
                Cards = cards,
            };
            var frozenBase = OmegaEvidence.FrozenDeck(deck);
            var frozen = new ConstructedDeck
            {
                DeckId = frozenBase.DeckId,
                Name = deck.Name,
                PoolId = frozenBase.PoolId,
                LeaderClan = frozenBase.LeaderClan,
                Cards = frozenBase.Cards,
            };
            var profile = DeckRuleResolver.ResolveAndValidate(frozen, masterView);
            string key = $"{clan}|ladder|{deckId}|{string.Join(",", cards.OrderBy(x => x.cardId).Select(x => $"{x.cardId}x{x.count}"))}";
            result.Add(new Candidate(ai, frozen, profile, key));
        }
        return result;
    }

    internal static (List<Candidate> TrainDecks, List<Candidate> HeldOutDecks) BuildDisjointTrainAndHoldoutDecks(
        CardPoolRuntime masterPool, CardPool masterView, SearchSettings settings, OmegaEncoder encoder,
        IReadOnlySet<int> zeroShotExcludedIds = null, int[][] excludedCores = null,
        IReadOnlyList<Candidate> curatedTrainDecks = null)
    {
        var trainGenerators = settings.Ais
            .Select(ai => new SynergyDeckGenerator(masterPool, masterView, ai, encoder.SemanticProfiles, extraExcludedCardIds: zeroShotExcludedIds))
            .ToArray();
        var holdoutGenerators = settings.Ais
            .Select(ai => new SynergyDeckGenerator(masterPool, masterView, ai, encoder.SemanticProfiles))
            .ToArray();

        var trainRng = new Random(41001);
        var heldOutRng = new Random(92001);
        var trainDecks = new List<Candidate>(84);
        var heldOutDecks = new List<Candidate>(21);
        var trainKeys = new HashSet<string>();

        (double Pace, double Burst)[] defaultAnchors =
        [
            (0.12, 0.15), (0.28, 0.30), (0.45, 0.42),
            (0.62, 0.55), (0.76, 0.78), (0.88, 0.92),
        ];
        (double Pace, double Burst)[] supplementAnchors =
        [
            (0.25, 0.25), (0.75, 0.75),
        ];
        (double Pace, double Burst)[] holdoutAnchors =
        [
            (0.22, 0.24), (0.52, 0.48), (0.80, 0.86),
        ];
        bool useCurated = curatedTrainDecks is { Count: > 0 };
        for (int gIdx = 0; gIdx < settings.Ais.Length; gIdx++)
        {
            var tGen = trainGenerators[gIdx];
            var hGen = holdoutGenerators[gIdx];
            if (useCurated)
            {
                string clan = settings.Ais[gIdx].LeaderClan;
                var clanCurated = curatedTrainDecks
                    .Where(c => string.Equals(c.Ai.LeaderClan, clan, StringComparison.OrdinalIgnoreCase))
                    .ToList();
                foreach (var c in clanCurated)
                {
                    if (trainKeys.Add(c.Key)) trainDecks.Add(c);
                }
                // 默认每个职业 2 套真实天梯构筑 + 1 套自由生成补位（可用 OMEGA_SUPPLEMENT_DECKS_PER_CLAN 覆盖）
                int supplementCap = Setting("OMEGA_SUPPLEMENT_DECKS_PER_CLAN", 1, 0, 4);
                int need = Math.Max(0, supplementCap);
                for (int s = 0; s < need; s++)
                {
                    var (pace, burst) = supplementAnchors[s % supplementAnchors.Length];
                    for (int tries = 0; tries < 32; tries++)
                    {
                        var d = tGen.SampleTabulaRasa(trainRng, pace, burst);
                        if (d != null && !ContainsExcludedCore(d, excludedCores) && trainKeys.Add(d.Key))
                        { trainDecks.Add(d); break; }
                    }
                }
            }
            else
            {
                foreach (var (pace, burst) in defaultAnchors)
                {
                    for (int rep = 0; rep < 2; rep++)
                    {
                        for (int tries = 0; tries < 32; tries++)
                        {
                            var d = tGen.SampleTabulaRasa(trainRng, pace, burst);
                            if (d != null && !ContainsExcludedCore(d, excludedCores) && trainKeys.Add(d.Key))
                            { trainDecks.Add(d); break; }
                        }
                    }
                }
            }
            foreach (var (pace, burst) in holdoutAnchors)
            {
                for (int tries = 0; tries < 64; tries++)
                {
                    var d = hGen.SampleTabulaRasa(heldOutRng, pace, burst);
                    if (d != null && !trainKeys.Contains(d.Key)) { heldOutDecks.Add(d); break; }
                }
            }
        }
        if (trainDecks.Count == 0 || heldOutDecks.Count == 0)
            throw new InvalidOperationException("The training split requires nonempty train and held-out rosters.");
        Candidate Freeze(Candidate candidate)
        {
            var deck = OmegaEvidence.FrozenDeck(candidate.Deck);
            return candidate with { Deck = deck, Profile = DeckRuleResolver.ResolveAndValidate(deck, masterView) };
        }
        return (trainDecks.Select(Freeze).ToList(), heldOutDecks.Select(Freeze).ToList());
    }

    private static List<Candidate> BuildZeroShotTestDecks(
        CardPoolRuntime pool, CardPool view, SearchSettings settings,
        HashSet<int> zeroShotIds, IReadOnlyList<Candidate> fallbackDecks)
    {
        var list = new List<Candidate>();
        foreach (var cid in zeroShotIds.OrderBy(x => x))
        {
            if (!pool.AllCards.TryGetValue(cid, out var def)) continue;
            string clan = def.Clan.IsValid && !string.IsNullOrEmpty(def.Clan.Name) && def.Clan.Name != "中立"
                ? def.Clan.Name : "皇家护卫";
            var baseCand = fallbackDecks.FirstOrDefault(d => d.Deck.LeaderClan == clan) ?? fallbackDecks[0];
            var cards = baseCand.Deck.Cards.ToDictionary(x => x.cardId, x => x.count);
            if (!cards.ContainsKey(cid))
            {
                int rem = 3;
                foreach (var k in cards.Keys.OrderByDescending(k => cards[k]).ToArray())
                {
                    if (rem <= 0) break;
                    int drop = Math.Min(rem, cards[k]);
                    cards[k] -= drop;
                    if (cards[k] <= 0) cards.Remove(k);
                    rem -= drop;
                }
                cards[cid] = 3 - rem;
            }
            var modDeck = new ConstructedDeck
            {
                PoolId = view.PoolId,
                LeaderClan = baseCand.Deck.LeaderClan,
                Cards = cards.Select(kv => (kv.Key, kv.Value)).OrderBy(x => x.Key).ToList(),
            };
            var prof = DeckRuleResolver.ResolveAndValidate(modDeck, view);
            if (prof.IsValid)
                list.Add(new Candidate(baseCand.Ai, modDeck, prof, "zs-" + cid));
        }
        return list.Count >= 4 ? list : fallbackDecks.ToList();
    }

    private static int CollectTeacherTrajectoriesStreaming(
        string repoRoot,
        CardPoolRuntime[] workerPools,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IReadOnlyList<Candidate> decks,
        int games,
        int baseSeed,
        string outPath,
        IReadOnlySet<int> zeroShotExcludedIds = null,
        string previousOutput = null)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        // 构筑牌表剔除只能挡住「主动携带」，挡不住对局中经卡池随机生成 / 发现刷出的留出卡；
        // 这些样本必须以零样本 AST 通道编码，故全程带上掩码。
        var zsMask = zeroShotExcludedIds != null ? new HashSet<int>(zeroShotExcludedIds) : null;
        int totalSteps = 0, completedGames = 0;
        var writeLock = new object();
        var shards = CaptureShards(outPath, encoder, decks, "bc", games, baseSeed, zeroShotExcludedIds, previous: previousOutput);

        int nextGame = -1;
        int cpuWorkers = Math.Clamp(Environment.ProcessorCount, 1, workerPools.Length);
        Parallel.For(0, cpuWorkers, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int g; (g = Interlocked.Increment(ref nextGame)) < games;)
            {
                int seed = Seeds.Combine(baseSeed, g);
                int recovered = shards.Restore(g, seed);
                if (recovered > 0)
                {
                    lock (writeLock)
                    {
                        totalSteps += recovered;
                        completedGames++;
                    }
                    continue;
                }
                var d0 = decks[g % decks.Count];
                var d1 = decks[(g * 5 + 3) % decks.Count];

                // 262.md P1-3：Stage 4-BC 提升强教师内战比例至 60%（保留 40% 对阵旧贪心覆盖斩杀/优势局）
                bool vsLegacy = (g % 5 < 2);
                ITacticalAgent t0 = new BootstrapBeamTeacher(rt, d0.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1);
                ITacticalAgent t1 = vsLegacy
                    ? new LegacyPilotAdapter(new Pilot(d1.Ai, Seeds.Combine(seed, 77)))
                    : new BootstrapBeamTeacher(rt, d1.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1);

                var (steps, winner) = PlayAndRecordMatch(
                    rt, vw, encoder, d0, d1, t0, t1, seed, g & 1,
                    recordFromTeacherP0: true, recordFromTeacherP1: !vsLegacy,
                    maskedZeroShotCardIds: zsMask);

                if (steps is { Count: > 0 } && winner is 0 or 1 or -2)
                {
                    if (!shards.Commit(g, seed, steps, winner)) continue;
                    lock (writeLock)
                    {
                        totalSteps += steps.Count;
                        int done = ++completedGames;
                        if (done % 120 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Stage 4-BC 教师采样进度：{done}/{games} 局已落盘 ({totalSteps} 步)");
                    }
                }
            }
        });
        GC.Collect(1, GCCollectionMode.Optimized);
        shards.Assemble(games, baseSeed);
        return totalSteps;
    }

    private static int CollectDaggerInteractiveTrajectories(
        string repoRoot,
        CardPoolRuntime[] workerPools,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer studentNet,
        IReadOnlyList<Candidate> decks,
        int games,
        int baseSeed,
        string outPath,
        IReadOnlySet<int> zeroShotExcludedIds = null)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var zsMask = zeroShotExcludedIds != null ? new HashSet<int>(zeroShotExcludedIds) : null;
        int totalSteps = 0, completedGames = 0;
        var writeLock = new object();
        var shards = CaptureShards(outPath, encoder, decks, "dagger", games, baseSeed, zeroShotExcludedIds, [studentNet.WeightFingerprint]);

        int nextGame = -1;
        Parallel.ForEachAsync(Enumerable.Range(0, workerPools.Length), new ParallelOptions { MaxDegreeOfParallelism = workerPools.Length }, async (w, token) =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int g; (g = Interlocked.Increment(ref nextGame)) < games;)
            {
                int seed = Seeds.Combine(baseSeed, g);
                var d0 = decks[(g * 3 + 1) % decks.Count];
                int restored = shards.Restore(g, seed);
                if (restored > 0)
                {
                    System.Threading.Interlocked.Add(ref totalSteps, restored);
                    System.Threading.Interlocked.Increment(ref completedGames);
                    continue;
                }
                var d1 = decks[(g * 7 + 4) % decks.Count];
                var steps = new List<TrajectoryStepRecord>(44);

                var daggerAgent = new DaggerInteractiveAgent(rt, encoder, studentNet, d0.Deck, sharedProfiles, steps, studentActionProb: 0.65,
                    expertBeamWidth: 5, expertMaxDepth: 4, maskedZeroShotCardIds: zsMask);
                ITacticalAgent foeAgent = (g % 2 == 0)
                    ? new LegacyPilotAdapter(new Pilot(d1.Ai, Seeds.Combine(seed, 91)))
                    : new BootstrapBeamTeacher(rt, d1.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1);

                var (_, winner) = await PlayAndRecordMatchAsync(
                    rt, vw, encoder, d0, d1, daggerAgent, foeAgent, seed, g & 1,
                    recordFromTeacherP0: false, recordFromTeacherP1: false, externalSink: steps,
                    maskedZeroShotCardIds: zsMask, cancellation: token).ConfigureAwait(false);

                if (steps.Count > 0 && winner is 0 or 1 or -2)
                {
                    if (!shards.Commit(g, seed, steps, winner)) continue;
                    lock (writeLock)
                    {
                        totalSteps += steps.Count;
                        int done = ++completedGames;
                        if (done % 100 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Stage 4-DAgger 在线纠偏进度：{done}/{games} 局已落盘 ({totalSteps} 步)");
                    }
                }
            }
        }).GetAwaiter().GetResult();
        GC.Collect(1, GCCollectionMode.Optimized);
        RequireHealthyInference(studentNet);
        shards.Assemble(games, baseSeed);
        return totalSteps;
    }

    /// <summary>把策略 logits 转成归一化概率分布（数值稳定版，供先验标签使用）。</summary>
    private static float[] SoftmaxFromLogits(float[] logits)
    {
        if (logits == null || logits.Length == 0) return Array.Empty<float>();
        float max = logits.Max();
        var probs = new float[logits.Length];
        double sum = 0;
        for (int i = 0; i < logits.Length; i++)
        {
            float e = MathF.Exp(logits[i] - max);
            probs[i] = e;
            sum += e;
        }
        float inv = sum > 0 ? (float)(1.0 / sum) : 0f;
        for (int i = 0; i < probs.Length; i++) probs[i] *= inv;
        return probs;
    }

    // internal 而非 private：让 --self-test 能对它做「标签与实际执行是否一致」的断言。
    // 仅调整可见性，不改变任何运行时行为。
    internal sealed class DaggerInteractiveAgent(
        CardPoolRuntime rt,
        OmegaEncoder encoder,
        IOmegaInferencer studentInferencer,
        ConstructedDeck ownDeck,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        List<TrajectoryStepRecord> sink,
        double studentActionProb,
        int expertBeamWidth = 5,
        int expertMaxDepth = 4,
        HashSet<int> maskedZeroShotCardIds = null) : IAsyncTacticalAgent
    {
        // 学生网络在 DAgger 里既要作答也要落盘样本：零样本留出卡掩码必须与实战/自对弈训练路径
        // 完全一致，否则同一张留出卡在这里会走「已见卡正下标」编码，而训练期又把它的 id_residual
        // 清零 —— 同一局面在两条路径下得到不同表征，样本直接污染。
        private readonly GumbelSearchPilot _student = new(rt, encoder, studentInferencer, ownDeck,
            simulationBudget: 0, enableExactLethalVerifier: false, maskedZeroShotCardIds: maskedZeroShotCardIds);
        private readonly BootstrapBeamTeacher _expert = new(rt, ownDeck, sharedProfiles, beamWidth: expertBeamWidth, maxDepth: expertMaxDepth, bridgeTopK: 0, determinizations: 1);
        // 同一实例的类型化只读别名：AnswerPendingChoice 需要问它「这一步到底有没有排好的答案」。
        // 用属性而非字段初始化，避免「字段初始值设定项不能引用其他实例字段」的限制。
        private BootstrapBeamTeacher bootstrapExpert => _expert;

        /// <summary>
        /// 上一次 ChooseActionIndex 是否把主导权交给了学生。
        ///
        /// 抉择阶段的执行方必须与根动作保持同一套混合比例：早先根动作按 studentActionProb
        /// 混合，抉择阶段却无条件执行学生答案、把刚算出的专家答案 expAns 直接丢掉 ——
        /// 于是「专家主导的那一步」里，专家精心选定的目标被未训好的学生静默改写，
        /// 而写进轨迹的标签仍是专家的，执行与标签的意图不一致。
        /// 默认 true（学生主导）：即使没有前置根动作（回合初触发等），行为与改造前一致。
        /// </summary>
        private bool _studentInControl = true;

        /// <summary>本步是否由学生主导（供回归断言观测；只读，不参与决策）。</summary>
        internal bool StudentInControl => _studentInControl;

        public int[] Mulligan(BattleState state, int player)
            => MulliganAsync(state, player).GetAwaiter().GetResult();

        public async Task<int[]> MulliganAsync(BattleState state, int player)
        {
            var expRet = _expert.Mulligan(state, player).ToHashSet();
            if (state.Players[player].Hand.Count > 0)
            {
                var obs = encoder.EncodeMulligan(state, player, maskedZeroShotCardIds);
                var pol = BuildMulliganTargetPolicy(state, player, expRet, obs.ActionCount);
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, player, encoder, obs);
                sink.Add(new TrajectoryStepRecord(player, 1, 1f, 1f, 1, obs, pol, bag, slots, Source: LabelSource.Dagger));
            }
            return await _student.MulliganAsync(state, player).ConfigureAwait(false);
        }

        public int ChooseActionIndex(MatchRunner runner, IReadOnlyList<PlayerAction> legalActions, int stepSeed, PublicHandTracker handTracker = null)
            => ChooseActionIndexAsync(runner, legalActions, stepSeed, handTracker).GetAwaiter().GetResult();

        public async Task<int> ChooseActionIndexAsync(MatchRunner runner, IReadOnlyList<PlayerAction> legalActions, int stepSeed, PublicHandTracker handTracker = null)
        {
            if (legalActions.Count <= 1)
            {
                // 唯一合法动作是强制的，没有「谁主导」这回事，专家也不会为它排计划。
                // 必须把主导权复位成学生：否则会沿用上一步的旧值，让随后的抉择
                // 去消费一条早已过期的专家计划队列（跨动作串槽）。
                _studentInControl = true;
                return 0;
            }
            int me = runner.ActivePlayer;
            int expIdx = Math.Clamp(_expert.ChooseActionIndex(runner, legalActions, stepSeed, handTracker), 0, legalActions.Count - 1);

            var obs = encoder.EncodeFullMainPhase(runner, legalActions, me, handTracker, maskedZeroShotCardIds);
            // 231.md 维度4 修复：若专家动作越出单页 64 槽，跳过落盘而非 clamp 污染第 63 号动作
            if (expIdx >= 0 && expIdx < obs.ActionCount)
            {
                var targetPol = new float[obs.ActionCount];
                float smooth = 0.04f / Math.Max(1, obs.ActionCount - 1);
                for (int i = 0; i < obs.ActionCount; i++)
                    targetPol[i] = i == expIdx ? 0.96f : smooth;
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(runner.State, me, encoder, obs);
                sink.Add(new TrajectoryStepRecord(me, runner.State.TurnNumber,
                    runner.State.Players[me].Leader.Life / 20f, runner.State.Players[1 - me].Leader.Life / 20f,
                    0, obs, targetPol, bag, slots, Source: LabelSource.Dagger));
            }

            var rng = new Random(stepSeed);
            bool takeStudent = rng.NextDouble() < studentActionProb;
            int stuIdx = takeStudent
                ? Math.Clamp(await _student.ChooseActionIndexAsync(runner, legalActions, stepSeed, handTracker).ConfigureAwait(false), 0, legalActions.Count - 1)
                : expIdx;
            // 只有**真正改道**（学生选中了与专家不同的动作）时，专家先前为该动作排好的抉择答案才作废。
            // 若 stuIdx == expIdx，实际执行的就是专家那个动作，它的抉择答案依然对得上，清掉反而丢信息。
            if (takeStudent && stuIdx != expIdx) _expert.ClearPlannedChoices();
            // 记下本步由谁主导：AnswerPendingChoice 要用同一个标志决定执行谁的答案。
            _studentInControl = takeStudent;
            return takeStudent ? stuIdx : expIdx;
        }

        public int[] AnswerPendingChoice(MatchRunner runner, PendingChoice prompt, PublicHandTracker handTracker = null)
            => AnswerPendingChoiceAsync(runner, prompt, handTracker).GetAwaiter().GetResult();

        public async Task<int[]> AnswerPendingChoiceAsync(MatchRunner runner, PendingChoice prompt, PublicHandTracker handTracker = null)
        {
            // 先问专家这一步有没有束搜索支撑（而不是按 Kind 或 PreAction 猜）。
            bool expertHasPlan = bootstrapExpert != null && bootstrapExpert.HasPlannedChoiceFor(prompt);
            if (!expertHasPlan)
            {
                // 队列未命中：专家只能给出无克隆启发式兜底。这条样本**不落盘**，
                // 但仍要用专家（而非未训练学生）的答案推进对局，避免自对弈被早期网络带偏。
                //
                // 不能退回学生作答：上一版那样做等于同时犯两个错 ——
                // 既污染了对局走向，又把学生裸先验当监督目标自蒸馏。
                _expert.ClearPlannedChoices();
                return _expert.AnswerPendingChoice(runner, prompt, handTracker);
            }

            var expAns = _expert.AnswerPendingChoice(runner, prompt, handTracker);
            var distinct = prompt.Candidates.Distinct().ToArray();
            // 标签永远来自专家 —— 这是 DAgger 的定义：专家为学生实际踏入的状态标注。
            // 且只在这里（已确认队列命中、确有束搜索支撑）落盘高置信度标签。
            if (distinct.Length > 1)
            {
                var obs = encoder.EncodePendingChoice(runner, prompt, distinct, maskedZeroShotCardIds, handTracker, fullActionSet: true);
                var pol = new float[obs.ActionCount];
                var pickedIndices = expAns
                    .Select(id => Array.IndexOf(distinct, id))
                    .Where(idx => idx >= 0 && idx < obs.ActionCount)
                    .Distinct()
                    .ToArray();
                bool completeTarget = pickedIndices.Length > 0 && pickedIndices.Length == expAns.Length;
                if (completeTarget)
                {
                    int alternatives = obs.ActionCount - pickedIndices.Length;
                    float mainMass = (alternatives > 0 ? 0.96f : 1f) / pickedIndices.Length;
                    float smooth = alternatives > 0 ? 0.04f / alternatives : 0f;
                    var pickedSet = pickedIndices.ToHashSet();
                    for (int i = 0; i < obs.ActionCount; i++)
                        pol[i] = pickedSet.Contains(i) ? mainMass : smooth;
                }
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(runner.State, prompt.PlayerId, encoder, obs);
                sink.Add(new TrajectoryStepRecord(prompt.PlayerId, runner.State.TurnNumber,
                    runner.State.Players[prompt.PlayerId].Leader.Life / 20f, runner.State.Players[1 - prompt.PlayerId].Leader.Life / 20f,
                    2, obs, pol, bag, slots, Source: LabelSource.Dagger, PolicyTargetValid: completeTarget));
            }

            // 执行方必须与根动作的混合比例一致。
            //
            // 改造前这里无条件 return _student.AnswerPendingChoice(...)，等于：
            //   · 专家主导的回合里，专家选好的目标被学生静默改写 ——
            //     而那条 0.96 的专家标签已经落盘，训练集里「状态→动作」与实际发生的事不符；
            //   · expAns 每次都白算一遍（AnswerPendingChoice 会走 RankChoiceOptions 的完整打分）。
            // 现在按 _studentInControl 分派：学生主导时用学生答案（探索），
            // 专家主导时用专家答案（与写进轨迹的标签严格一致）。
            //
            // 注意：专家主导时必须消费掉自己的计划队列（上面 expAns 已经 Dequeue 过），
            // 所以这里直接返回 expAns 不会再触发一次队列读取。
            return _studentInControl
                ? await _student.AnswerPendingChoiceAsync(runner, prompt, handTracker).ConfigureAwait(false)
                : expAns;
        }
    }

    /// <summary>
    /// 使用卡池通用语义角色自动合成中后期关键战术演练状态（换牌留核、抉择分支、0费保留、AOE克制、防叫杀架墙），
    /// 由深度搜索教师给出示范标签，弥补随机开局中稀有高阶机制样本密度不足的问题。
    /// </summary>
    private static int CollectGenericTacticalDrills(
        CardPoolRuntime[] pools, CardPool view, OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles, IReadOnlyList<Candidate> trainDecks,
        string outPath, int count, IReadOnlySet<int> zeroShotExcludedIds = null, int[][] excludedCores = null)
    {
        var shards = CaptureShards(outPath, encoder, trainDecks, "tactical-drills", count, 66000, zeroShotExcludedIds,
            excludedCores: excludedCores);
        int total = 0;
        int nextDrill = -1;
        Parallel.For(0, pools.Length, worker =>
        {
            int rows = CollectGenericTacticalDrillsWorker(pools[worker], pools[worker].ToCardPoolView(), encoder,
                sharedProfiles, trainDecks, count, zeroShotExcludedIds, () => Interlocked.Increment(ref nextDrill), shards, excludedCores);
            System.Threading.Interlocked.Add(ref total, rows);
        });
        shards.Assemble(count, 66000);
        return total;
    }

    private static int CollectGenericTacticalDrillsWorker(
        CardPoolRuntime pool,
        CardPool view,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IReadOnlyList<Candidate> trainDecks,
        int count,
        IReadOnlySet<int> zeroShotExcludedIds, Func<int> nextIndex, OmegaTrajectoryShards shards, int[][] excludedCores)
    {
        var zsMask = zeroShotExcludedIds != null ? new HashSet<int>(zeroShotExcludedIds) : null;
        var allConstructible = pool.AllCards.Values
            .Where(c => !c.IsToken && view.ContainsCard(c.CardId) && (zeroShotExcludedIds == null || !zeroShotExcludedIds.Contains(c.CardId)))
            .ToArray();
        static bool LegalClan(CardDef card, string clan) => !card.Clan.IsValid || card.Clan.Name is "中立" || card.Clan.Name == clan;
        var spellboostPayoffs = allConstructible.Where(c => LegalClan(c, "巫师") && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.SpellboostPayoff)).ToArray();
        var bosses = allConstructible.Where(c => LegalClan(c, "巫师") && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.TerminalBoss)).ToArray();
        var cheapSpells = allConstructible.Where(c => LegalClan(c, "巫师") && c.Kind == CardKind.Spell && c.BaseCost <= 2).ToArray();
        var cheapFollowers = allConstructible.Where(c => (!c.Clan.IsValid || c.Clan.Name == "中立") && c.Kind == CardKind.Follower && c.BaseCost == 2).ToArray();
        var wards = allConstructible.Where(c => LegalClan(c, "主教") && c.Kind == CardKind.Follower && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.HasWard) && c.BaseCost <= 6).ToArray();
        var aoes = allConstructible.Where(c => LegalClan(c, "巫师") && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.BoardAoeClear) && c.BaseCost >= 5).ToArray();
        var comboStorms = allConstructible.Where(c => LegalClan(c, "精灵") && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.ComboScaling) && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.HasStorm)).ToArray();
        var zeroCostCards = allConstructible.Where(c => LegalClan(c, "精灵") && c.BaseCost == 0).ToArray();
        var modeCards = allConstructible.Where(c => LegalClan(c, "巫师") && c.Abilities.Any(ab => ab.Body.OfType<BranchModeNode>().Any())).ToArray();

        int recorded = 0;

        int i;
        while ((i = nextIndex()) < count)
        {
            int recovered = shards.Restore(i, Seeds.Combine(66000, i));
            if (recovered > 0) { recorded += recovered; continue; }
            var rng = new Random(Seeds.Combine(55001, i));
            using var capture = shards.Capture(i, Seeds.Combine(66000, i));
            var bw = capture.Writer;
            int kind = i % 5;
            using var templateTiming = OmegaTiming.Begin("drill-template-" + kind);
            if (kind == 1 && (zeroCostCards.Length == 0 || comboStorms.Length == 0) ||
                kind == 2 && wards.Length == 0 || kind == 3 && aoes.Length == 0) kind = 4;
            string clan = kind == 1 ? "精灵" : kind == 2 ? "主教" : "巫师";
            var ownCandidates = trainDecks.Where(d => d.Deck.LeaderClan == clan).ToArray();
            if (ownCandidates.Length == 0) throw new InvalidDataException("Tactical template lacks a legal clan roster.");
            var baseCand = ownCandidates[i % ownCandidates.Length];
            var foeCand = trainDecks[(i * 3 + 2) % trainDecks.Count];
            var state = pool.CreateBattleState(Seeds.Combine(66000, i), view, loadInstalledContent: false, captureBattleLogs: false);
            var runner = new MatchRunner(state);
            runner.StartWithProfiles(0, baseCand.Deck, baseCand.Profile, foeCand.Deck, foeCand.Profile);
            // 演练样本必须与实战/DAgger 样本共享同一套公开观测口径：对手手牌槽位（持有回合数、
            // 起手留牌、增幅/融合次数）来自 PublicHandTracker。此前 drills 全程传 null，
            // feats[24..27] 恒为 0，等于让模型在演练集上学到一个「对手永远没有暗牌历史」的伪分布。
            var drillTracker = new PublicHandTracker(0);
            drillTracker.RecordPreMulliganHand(state);

            var foeFollowerIds = foeCand.Deck.Cards
                .Select(x => x.cardId)
                .Where(cid => pool.AllCards.TryGetValue(cid, out var d) && d.Kind == CardKind.Follower)
                .ToArray();
            int PickFoeFollowerId() => foeFollowerIds.Length > 0
                ? foeFollowerIds[rng.Next(foeFollowerIds.Length)]
                : cheapFollowers[rng.Next(cheapFollowers.Length)].CardId;

            ConstructedDeck scenarioOwnDeck = null, scenarioFoeDeck = foeCand.Deck;
            bool PopulateLegalDeck(int pid, ConstructedDeck baseDeck, params int[] priorityIds)
                => PopulateLegalDeckCore(pid, baseDeck, allowCemeteryOverflow: true, priorityIds);
            bool PopulateLegalDeckCore(int pid, ConstructedDeck baseDeck, bool allowCemeteryOverflow, params int[] priorityIds)
            {
                state.Players[pid].Deck.Clear();
                // 同名 3 张上限是**整副牌组**的约束：演练会在调用本方法之前先往手牌塞入核心卡，
                // 若计数从 0 开始，同一张卡就会以「手牌 n 张 + 牌库 3 张」的形式突破上限，
                // 生成的样本在真实赛制里根本不可能出现（非法状态），价值头会被这类样本带偏。
                int maxCopies = Math.Clamp(state.Rules?.MaxCopiesPerCard ?? 3, 1, 3);
                var counts = new Dictionary<int, int>();
                foreach (var h in state.Players[pid].Hand)
                    if (h?.Def != null && !h.Def.IsToken)
                        counts[h.Def.CardId] = counts.GetValueOrDefault(h.Def.CardId) + 1;

                foreach (int cid in priorityIds)
                {
                    if (cid <= 0) continue;
                    counts[cid] = maxCopies;
                }
                var generator = new SynergyDeckGenerator(pool, view, new AiSettings
                {
                    Id = "drill-" + i + "-" + pid, LeaderClan = baseDeck.LeaderClan, IncludeNeutral = true,
                    RequiredCopies = counts
                }, sharedProfiles, zeroShotExcludedIds);
                var scenarioRng = new Random(Seeds.Combine(55011, i * 2 + pid));
                Candidate complete = null;
                for (int attempt = 0; attempt < 256; attempt++)
                {
                    var proposed = generator.SampleTabulaRasa(scenarioRng, .5, .5);
                    if (proposed != null && !ContainsExcludedCore(proposed, excludedCores)) { complete = proposed; break; }
                }
                if (complete == null)
                {
                    OmegaTiming.Count("drill-template-excluded-core", 1);
                    return false;
                }
                if (pid == 0) scenarioOwnDeck = complete.Deck;
                else scenarioFoeDeck = complete.Deck;
                var inHand = state.Players[pid].Hand.GroupBy(e => e.Def.CardId).ToDictionary(g => g.Key, g => g.Count());
                state.Players[pid].Cemetery.Clear();
                foreach (var (cid, cnt) in complete.Deck.Cards)
                    for (int k = inHand.GetValueOrDefault(cid); k < cnt; k++)
                        state.CreateEntity(cid, (!allowCemeteryOverflow || state.Players[pid].Deck.Count < 30) ? ZoneRef.Deck : ZoneRef.Cemetery, pid);
                if (!DeckRuleResolver.ResolveAndValidate(complete.Deck, view).IsValid)
                    throw new InvalidDataException("Tactical template generated an illegal original roster.");
                return true;
            }

            RuntimeEntity SpawnFoe(int cardId, int attack, int health)
            {
                var entity = state.Players[1].Hand.Concat(state.Players[1].Deck).Concat(state.Players[1].Cemetery)
                    .FirstOrDefault(e => e.Def.CardId == cardId);
                if (entity == null) throw new InvalidDataException("Tactical board exceeds the legal original copy count.");
                state.MoveEntity(entity, ZoneRef.Board, 1);
                entity.Attack = attack; entity.Life = entity.MaxLife = health; entity.EnteredTurn = 0;
                return entity;
                }

            if (kind == 0 && spellboostPayoffs.Length > 0 && bosses.Length > 0 && cheapSpells.Length > 0)
            {
                var runeCand = trainDecks.FirstOrDefault(d => d.Deck.LeaderClan == "巫师") ?? baseCand;
                runner = new MatchRunner(state = pool.CreateBattleState(Seeds.Combine(66000, i), view, loadInstalledContent: false, captureBattleLogs: false));
                runner.StartWithProfiles(0, runeCand.Deck, runeCand.Profile, foeCand.Deck, foeCand.Profile);
                state.Players[0].Hand.Clear();
                var sb = spellboostPayoffs[rng.Next(spellboostPayoffs.Length)];
                var boss = bosses[rng.Next(bosses.Length)];
                var sp = cheapSpells[rng.Next(cheapSpells.Length)];
                var two = cheapFollowers[rng.Next(cheapFollowers.Length)];
                state.CreateEntity(sb.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(boss.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(sp.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(rng.NextDouble() < 0.5 ? two.CardId : boss.CardId, ZoneRef.Hand, 0);
                if (!PopulateLegalDeckCore(0, runeCand.Deck, allowCemeteryOverflow: false, sb.CardId, boss.CardId, sp.CardId)) continue;

                var deckHint = scenarioOwnDeck;
                SettleForFixture(runner);
                var teacher = new BootstrapBeamTeacher(pool, deckHint, sharedProfiles, beamWidth: 10, maxDepth: 6);
                var ret = teacher.Mulligan(state, 0).ToHashSet();
                drillTracker.Sync(state, midAbilityPending: false);
                var obs = encoder.EncodeMulligan(state, 0, zsMask);
                var tPol = BuildMulliganTargetPolicy(state, 0, ret, obs.ActionCount);
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, 0, encoder, obs);
                runner.Mulligan(0, state.Players[0].Hand.Where(e => ret.Contains(e.EntityId)).ToArray());
                runner.ConfirmMulligan();
                var (trueWin, finalTurn, nextOwn, nextFoe) = RolloutTrueOutcome(pool, runner, deckHint, scenarioFoeDeck, sharedProfiles, Seeds.Combine(91000, i));
                var rec = new TrajectoryStepRecord(0, 1, 1f, 1f, 1, obs, tPol, bag, slots, Source: LabelSource.TacticalDrill);
                var tailDummy = new TrajectoryStepRecord(0, Math.Max(2, finalTurn), nextOwn, nextFoe, 0, obs, tPol, bag, slots, Source: LabelSource.TacticalDrill);
                TrajectorySerializer.AppendMatchSteps(bw, [rec], winner: trueWin, encoder.NumCards, overrideMaxTurn: Math.Max(2, finalTurn), nextTurnLives: (nextOwn, nextFoe), allowTruncated: true);
                _ = tailDummy;
                recorded++;
                continue;
            }

            runner.ConfirmMulligan();
            drillTracker.RecordPostMulliganHand(state);
            state.Players[0].Hand.Clear();
            state.Players[0].Board.Clear();
            state.Players[1].Board.Clear();
            state.ActivePlayer = 0;
            runner.Vm.CurrentTurnOwner = 0;

            if (kind == 1 && zeroCostCards.Length > 0 && comboStorms.Length > 0 && cheapFollowers.Length > 0)
            {
                int pp = rng.Next(3, 6);
                state.TurnNumber = pp;
                state.WriteCounter(0, state.Schema.Counter("pp"), pp);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), pp);
                state.Players[0].Leader.Life = 20;
                state.Players[1].Leader.Life = rng.Next(15, 21);
                var zc = zeroCostCards[rng.Next(zeroCostCards.Length)];
                var cs = comboStorms[rng.Next(comboStorms.Length)];
                var cf = cheapFollowers[rng.Next(cheapFollowers.Length)];
                state.CreateEntity(zc.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(cs.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(cf.CardId, ZoneRef.Hand, 0);
                if (!PopulateLegalDeck(0, baseCand.Deck, cs.CardId, zc.CardId, cf.CardId)) continue;

                var dHint = scenarioOwnDeck;
                RecordSingleTeacherMainStep(bw, pool, runner, dHint, scenarioFoeDeck, encoder, sharedProfiles, i, ref recorded, drillTracker, zsMask);
            }
            else if (kind == 2 && wards.Length > 0 && cheapFollowers.Length > 0)
            {
                state.TurnNumber = 6;
                state.WriteCounter(0, state.Schema.Counter("pp"), 6);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), 6);
                state.Players[0].Leader.Life = rng.Next(5, 8);
                state.Players[1].Leader.Life = rng.Next(12, 19);
                var wd = wards[rng.Next(wards.Length)];
                var cf = cheapFollowers[rng.Next(cheapFollowers.Length)];
                state.CreateEntity(wd.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(cf.CardId, ZoneRef.Hand, 0);
                if (!PopulateLegalDeck(0, baseCand.Deck, wd.CardId, cf.CardId)) continue;
                int foeFid = PickFoeFollowerId();
                if (!PopulateLegalDeck(1, foeCand.Deck, foeFid)) continue;
                for (int f = 0; f < 2; f++)
                {
                    var fe = SpawnFoe(foeFid, 5, 3);
                    fe.EnteredTurn = 0;
                }
                var dHint = scenarioOwnDeck;
                RecordSingleTeacherMainStep(bw, pool, runner, dHint, scenarioFoeDeck, encoder, sharedProfiles, i, ref recorded, drillTracker, zsMask);
            }
            else if (kind == 3 && aoes.Length > 0 && cheapFollowers.Length > 0)
            {
                state.TurnNumber = 6;
                state.WriteCounter(0, state.Schema.Counter("pp"), 6);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), 6);
                state.Players[0].Leader.Life = 20;
                state.Players[1].Leader.Life = 20;
                var aoe = aoes[rng.Next(aoes.Length)];
                var cf = cheapFollowers[rng.Next(cheapFollowers.Length)];
                var aEnt = state.CreateEntity(aoe.CardId, ZoneRef.Hand, 0);
                aEnt.Counters[state.Schema.Counter("spellboost")] = 5;
                aEnt.Counters[state.Schema.Counter("x")] = 5;
                state.CreateEntity(cf.CardId, ZoneRef.Hand, 0);
                if (!PopulateLegalDeck(0, baseCand.Deck, aoe.CardId, cf.CardId)) continue;
                int foeFid = PickFoeFollowerId();
                if (!PopulateLegalDeck(1, foeCand.Deck, foeFid)) continue;
                var lone = SpawnFoe(foeFid, 1, 1);
                lone.EnteredTurn = 0;
                var dHint = scenarioOwnDeck;
                RecordSingleTeacherMainStep(bw, pool, runner, dHint, scenarioFoeDeck, encoder, sharedProfiles, i, ref recorded, drillTracker, zsMask);
            }
            else if (modeCards.Length > 0 && cheapFollowers.Length > 0)
            {
                var mc = modeCards[rng.Next(modeCards.Length)];
                int pp = Math.Max(4, mc.BaseCost);
                state.TurnNumber = pp;
                state.WriteCounter(0, state.Schema.Counter("pp"), pp);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), pp);
                state.Players[0].Leader.Life = 5;
                state.Players[1].Leader.Life = 18;
                var sig = state.CreateEntity(BattleState.MagicSedimentCardId, ZoneRef.Board, 0);
                sig.Counters[state.Schema.Counter("earth_sigil")] = 3;
                state.WriteCounter(0, state.Schema.Counter("earth_sigil"), 3);
                runner.Vm.StepUntilBlocked();
                state.CreateEntity(mc.CardId, ZoneRef.Hand, 0);
                if (!PopulateLegalDeck(0, baseCand.Deck, mc.CardId)) continue;
                int foeFid = PickFoeFollowerId();
                if (!PopulateLegalDeck(1, foeCand.Deck, foeFid)) continue;
                for (int f = 0; f < 3; f++)
                {
                    var fe = SpawnFoe(foeFid, 3, 3);
                    fe.EnteredTurn = 0;
                }
                var dHint = scenarioOwnDeck;
                SettleForFixture(runner);
                var teacher = new BootstrapBeamTeacher(pool, dHint, sharedProfiles, beamWidth: 14, maxDepth: 8);
                // 只认真正打出这张模式卡并挂起抉择的那一步：
                // 教师可能因节奏/AOE 保留信号而选了别的动作（如先打廉价随从），
                // 或该模式卡的条件分支未满足导致根本不产生 PendingChoice。
                // 旧实现把这两种情况一起静默丢弃 —— 演练名额被白白消耗，recorded 偏少，
                // 而分支卡样本正是最稀缺的那类。这里改为显式挑出这张卡的出牌动作。
                var acts = Arena.SmartLegalActions(runner);
                int idx = Array.FindIndex(acts.ToArray(), a =>
                    a.Kind == PlayerActionKind.PlayCard
                    && a.Subject != null
                    && a.Subject.Def != null
                    && a.Subject.Def.CardId == mc.CardId);
                if (idx < 0)
                    idx = teacher.ChooseActionIndex(runner, acts, Seeds.Combine(77000, i));
                if (idx >= 0 && idx < acts.Count && runner.Execute(acts[idx]) && runner.PendingChoice is { } prompt)
                {
                    var distinct = prompt.Candidates.Distinct().ToArray();
                    if (distinct.Length > 1)
                    {
                        drillTracker.Sync(runner.State, midAbilityPending: runner.PreAction == null);
                        var obs = encoder.EncodePendingChoice(runner, prompt, distinct, zsMask, drillTracker, fullActionSet: true);
                        // 模式抉择必须走真实的克隆评估。教师在这里的队列是空的
                        // （上面是我们自己挑出的出牌动作，没有经过 ChooseActionIndex 的束搜索），
                        // 若退回 AnswerPendingChoice 的旧行为就会恒选第 0 项 ——
                        // 在「5 血面对 3 个 3/3 场攻」的危局里，那正好等于选一个等死的模式。
                        var ans = teacher.SearchImmediateChoice(runner, prompt, Seeds.Combine(77000, i));
                        if (ans.Length == 0 || !ans.All(id => prompt.Candidates.Contains(id)))
                            ans = prompt.Candidates.Take(prompt.MinSelect).ToArray();
                        var tPol = new float[obs.ActionCount];
                        // 与 PlayAndRecordMatch 对齐：把 0.94 均分给所有被选中的候选，
                        // 而不是只取 ans[0] 标单点 —— 多选模式卡（MinSelect>1）否则会把
                        // 其余正确选项标成 0.06 的负样本。
                        var pickedIdx = ans
                            .Select(id => Array.IndexOf(distinct, id))
                            .Where(k => k >= 0 && k < obs.ActionCount)
                            .Distinct()
                            .ToArray();
                        if (pickedIdx.Length == 0) pickedIdx = [0];
                        float mainMass = 0.94f / pickedIdx.Length;
                        float tailMass = obs.ActionCount > pickedIdx.Length
                            ? 0.06f / (obs.ActionCount - pickedIdx.Length) : 0f;
                        var pickedSet = pickedIdx.ToHashSet();
                        for (int k = 0; k < obs.ActionCount; k++)
                            tPol[k] = pickedSet.Contains(k) ? mainMass : tailMass;
                        var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, 0, encoder, obs);
                        runner.SubmitChoice(prompt.ChoiceId, ans);
                        var (trueWin, finalTurn, nextOwn, nextFoe) = RolloutTrueOutcome(pool, runner, dHint, scenarioFoeDeck, sharedProfiles, Seeds.Combine(92000, i));
                                var rec = new TrajectoryStepRecord(0, pp, 0.25f, 0.9f, 2, obs, tPol, bag, slots, Source: LabelSource.TacticalDrill);
                        TrajectorySerializer.AppendMatchSteps(bw, [rec], winner: trueWin, encoder.NumCards, overrideMaxTurn: Math.Max(pp + 1, finalTurn), nextTurnLives: (nextOwn, nextFoe), allowTruncated: true);
                        recorded++;
                    }
                }
            }
        }
        return recorded;

        static void SettleForFixture(MatchRunner runner)
        {
            runner.Vm.StepUntilBlocked();
            int guard = 0;
            while (runner.PendingChoice is { } pending && guard++ < 100)
            {
                if (!runner.SubmitChoice(pending.ChoiceId, pending.Candidates.Take(pending.MinSelect).ToArray()))
                    throw new InvalidDataException("Tactical fixture setup could not resolve a legal pending choice.");
                runner.Vm.StepUntilBlocked();
            }
            if (runner.PendingChoice != null || runner.Vm.Status == VmStatus.Faulted)
                throw new InvalidDataException("Tactical fixture setup did not reach a stable engine boundary.");
        }

        static (int Winner, int FinalTurn, float NextOwnLife, float NextFoeLife) RolloutTrueOutcome(
            CardPoolRuntime pool, MatchRunner realRunner, ConstructedDeck d0, ConstructedDeck d1,
            Dictionary<int, CardSemanticProfile> sharedProfiles, int seed)
        {
            SettleForFixture(realRunner);
            var simState = realRunner.State.CloneFastExact(seed);
            var simRunner = MatchRunner.AttachPlaying(simState, realRunner);
            var p0 = new BootstrapBeamTeacher(pool, d0, sharedProfiles, beamWidth: 4, maxDepth: 3, bridgeTopK: 0, determinizations: 1);
            var p1 = new BootstrapBeamTeacher(pool, d1, sharedProfiles, beamWidth: 4, maxDepth: 3, bridgeTopK: 0, determinizations: 1);
            int startTurn = simState.TurnNumber;
            float? nextOwn = null, nextFoe = null;
            int guard = 0;
            while (simRunner.Phase != MatchPhase.Finished && guard++ < 120)
            {
                if (simRunner.PendingChoice is { } pr)
                {
                    var ans = (pr.PlayerId == 0 ? p0 : p1).AnswerPendingChoice(simRunner, pr);
                    if (!simRunner.SubmitChoice(pr.ChoiceId, ans)) break;
                    continue;
                }
                if (nextOwn == null && simRunner.ActivePlayer == 0 && simState.TurnNumber > startTurn)
                {
                    nextOwn = simState.Players[0].Leader.Life / 20f;
                    nextFoe = simState.Players[1].Leader.Life / 20f;
                }
                var acts = Arena.SmartLegalActions(simRunner);
                if (acts.Count == 0) break;
                int ap = simRunner.ActivePlayer;
                int idx = (ap == 0 ? p0 : p1).ChooseActionIndex(simRunner, acts, Seeds.Combine(seed, guard));
                if (!simRunner.Execute(acts[Math.Clamp(idx, 0, acts.Count - 1)])) break;
            }
            int w = simRunner.Winner();
            if (w is not (0 or 1 or -2))
            {
                // No terminal outcome exists. Keep truncation out of supervised WDL data.
                OmegaTiming.Count("drill-truncated-outcomes", 1);
                w = -1;
            }
            return (w, Math.Max(startTurn + 1, simState.TurnNumber),
                nextOwn ?? (simState.Players[0].Leader.Life / 20f),
                nextFoe ?? (simState.Players[1].Leader.Life / 20f));
        }

        static void RecordSingleTeacherMainStep(
            BinaryWriter bw, CardPoolRuntime pool, MatchRunner runner, ConstructedDeck dHint, ConstructedDeck foeDeck,
            OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles, int seedIdx, ref int recorded,
            PublicHandTracker tracker, HashSet<int> zeroShotMask)
        {
            SettleForFixture(runner);
            var acts = Arena.SmartLegalActions(runner);
            if (acts.Count <= 1) return;
            var teacher = new BootstrapBeamTeacher(pool, dHint, sharedProfiles, beamWidth: 14, maxDepth: 8);
            int chosen = Math.Clamp(teacher.ChooseActionIndex(runner, acts, Seeds.Combine(88000, seedIdx)), 0, acts.Count - 1);
            // 先同步公开事件与槽位，再编码：编码器会消费 tracker 的 SnapshotHandViews。
            tracker?.Sync(runner.State, midAbilityPending: false);
            var obs = encoder.EncodeFullMainPhase(runner, acts, 0, tracker, zeroShotMask);
            bool policyValid = chosen >= 0 && chosen < obs.ActionCount;
            var tPol = new float[obs.ActionCount];
            if (policyValid)
            {
                for (int k = 0; k < obs.ActionCount; k++)
                    tPol[k] = k == chosen ? 0.94f : 0.06f / Math.Max(1, obs.ActionCount - 1);
            }
            var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(runner.State, 0, encoder, obs);
            float curOwn = runner.State.Players[0].Leader.Life / 20f;
            float curFoe = runner.State.Players[1].Leader.Life / 20f;
            int curTurn = runner.State.TurnNumber;
            runner.Execute(acts[chosen]);
            var (trueWin, finalTurn, nextOwn, nextFoe) = RolloutTrueOutcome(pool, runner, dHint, foeDeck, sharedProfiles, Seeds.Combine(95000, seedIdx));
            var rec = new TrajectoryStepRecord(0, curTurn, curOwn, curFoe, 0, obs, tPol, bag, slots,
                PolicyTargetValid: policyValid, Source: LabelSource.TacticalDrill);
            TrajectorySerializer.AppendMatchSteps(bw, [rec], winner: trueWin, encoder.NumCards, overrideMaxTurn: Math.Max(curTurn + 1, finalTurn), nextTurnLives: (nextOwn, nextFoe), allowTruncated: true);
            recorded++;
        }
    }

    internal static int CollectGumbelSelfPlayStreaming(
        string repoRoot,
        CardPoolRuntime[] workerPools,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer currentModel,
        IOmegaInferencer historicalAnchorModel,
        IReadOnlyList<Candidate> decks,
        int games,
        int baseSeed,
        string outPath,
        IReadOnlySet<int> zeroShotExcludedIds = null, int[][] excludedCores = null, int episodeOffset = 0,
        Dictionary<string, double> deckSamplingWeights = null,
        IReadOnlyList<IOmegaInferencer> historicalPool = null)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var mutGenerators = workerPools.Select((rt, idx) =>
            SevenClans.ToDictionary(
                c => c,
                c => new SynergyDeckGenerator(rt, views[idx], new AiSettings { Id = c, LeaderClan = c, IncludeNeutral = true }, sharedProfiles, zeroShotExcludedIds),
                StringComparer.OrdinalIgnoreCase)).ToArray();
        int totalSteps = 0, completedGames = 0, failedGames = 0;
        int maxAllowedFailures = Math.Max(2, games / 50);
        var writeLock = new object();
        var genDeckWins = new Dictionary<string, double>(StringComparer.Ordinal);
        var genDeckGames = new Dictionary<string, int>(StringComparer.Ordinal);
        var frozenWeights = deckSamplingWeights is { Count: > 0 }
            ? new Dictionary<string, double>(deckSamplingWeights, StringComparer.Ordinal)
            : null;
        int stage5Sims = Setting("OMEGA_STAGE5_SIMS", 24, 0, 64);
        int lethalNodes = Setting("OMEGA_STAGE5_LETHAL_NODES", 128, 1, 950);
        int pcrFastSims = Setting("OMEGA_PCR_FAST_SIMS", 0, 0, 64);
        int pcrFullSims = Setting("OMEGA_PCR_FULL_SIMS", 0, 0, 128);
        double pcrFullProb = double.TryParse(
            Environment.GetEnvironmentVariable("OMEGA_PCR_FULL_PROB"),
            System.Globalization.NumberStyles.Float,
            System.Globalization.CultureInfo.InvariantCulture,
            out double parsedPcrProb)
            ? Math.Clamp(parsedPcrProb, 0.0, 1.0)
            : 0.0;
        bool pcrEnabled = pcrFullSims > 0 && pcrFullProb > 0.0;
        int selfPlayBaseSims = pcrEnabled ? (pcrFastSims > 0 ? pcrFastSims : Math.Max(4, stage5Sims)) : stage5Sims;
        int selfPlayFullSims = pcrEnabled ? Math.Max(selfPlayBaseSims, pcrFullSims) : 0;
        double selfPlayFullProb = pcrEnabled ? pcrFullProb : 0.0;
        int dummyRatioPct = Setting("OMEGA_DUMMY_RATIO_PCT", 0, 0, 100);
        int maxSearchTurns = Setting("OMEGA_MAX_SEARCH_TURNS", 1, 1, 3);
        bool recordChoicePolicy = Environment.GetEnvironmentVariable("OMEGA_LEARN_CHOICE_POLICY") == "1";
        object collectionSemantics = (pcrEnabled || dummyRatioPct > 0 || maxSearchTurns != 1)
            ? new { episodeOffset, stage5Sims, lethalNodes, recordChoicePolicy, selfPlayBaseSims, selfPlayFullSims, selfPlayFullProb, dummyRatioPct, maxSearchTurns }
            : (recordChoicePolicy
                ? (object)new { episodeOffset, stage5Sims, lethalNodes, recordChoicePolicy }
                : new { episodeOffset, stage5Sims, lethalNodes });
        var shards = CaptureShards(outPath, encoder, decks, "gumbel-selfplay", games, baseSeed, zeroShotExcludedIds,
            [currentModel.WeightFingerprint, historicalAnchorModel.WeightFingerprint], excludedCores: excludedCores,
            semantics: collectionSemantics);

        int nextSelfPlayGame = -1;
        Parallel.ForEachAsync(Enumerable.Range(0, workerPools.Length), new ParallelOptions { MaxDegreeOfParallelism = workerPools.Length }, async (w, workerCancellation) =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            var gensByClan = mutGenerators[w];
            int g;
            while ((g = Interlocked.Increment(ref nextSelfPlayGame)) < games)
            {
                int episode = checked(episodeOffset + g);
                int seed = Seeds.Combine(baseSeed, episode);
                var mutRng = new Random(Seeds.Combine(seed, 313));
                int restored = shards.Restore(episode, seed);
                if (restored > 0)
                {
                    System.Threading.Interlocked.Add(ref totalSteps, restored);
                    System.Threading.Interlocked.Increment(ref completedGames);
                    continue;
                }
                // 若训练集包含真实天梯构筑（Key 含 "|ladder|"），按 OMEGA_LADDER_DECK_WEIGHT（默认 85%）优先抽取真实天梯构筑
                var ladderDecks = decks.Where(d => d.Key.Contains("|ladder|", StringComparison.OrdinalIgnoreCase)).ToList();
                int ladderWeightPct = Setting("OMEGA_LADDER_DECK_WEIGHT_PCT", 85, 0, 100);
                int mutPct = Setting("OMEGA_DECK_MUTATION_PCT", 20, 0, 100);
                // 纯 RL 专项加练开关（OMEGA_FOCUS_DECKS="虫妖,造物鱼"，OMEGA_FOCUS_WEIGHT_PCT=75）：
                // 保证指定比例对局中至少一席使用指定真实天梯构筑（且不对其做随机微变异，保护组合技闭环），对手仍从全天梯池抽取。
                string focusEnv = Environment.GetEnvironmentVariable("OMEGA_FOCUS_DECKS");
                List<Candidate> focusDecks = null;
                int focusWeightPct = Setting("OMEGA_FOCUS_WEIGHT_PCT", 75, 0, 100);
                if (!string.IsNullOrWhiteSpace(focusEnv) && ladderDecks.Count > 0)
                {
                    var wanted = focusEnv.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                        .ToHashSet(StringComparer.OrdinalIgnoreCase);
                    focusDecks = ladderDecks.Where(d =>
                        wanted.Contains(d.Deck.Name ?? "") || wanted.Any(w => d.Key.Contains(w, StringComparison.OrdinalIgnoreCase))).ToList();
                }
                Candidate PickDeck(int salt)
                {
                    var poolList = (ladderDecks.Count > 0 && mutRng.Next(100) < ladderWeightPct)
                        ? (IReadOnlyList<Candidate>)ladderDecks
                        : decks;
                    if (frozenWeights is { Count: > 0 } && poolList.Count > 1)
                    {
                        double sumW = 0.0;
                        for (int k = 0; k < poolList.Count; k++)
                            sumW += frozenWeights.TryGetValue(poolList[k].Key, out double wk) ? wk : 1.0;
                        if (sumW > 1e-6)
                        {
                            double pick = mutRng.NextDouble() * sumW;
                            double acc = 0.0;
                            for (int k = 0; k < poolList.Count; k++)
                            {
                                acc += frozenWeights.TryGetValue(poolList[k].Key, out double wk) ? wk : 1.0;
                                if (pick <= acc) return poolList[k];
                            }
                        }
                    }
                    return poolList[(episode + salt) % poolList.Count];
                }
                var baseD0 = PickDeck(0);
                int offset = 1 + episode / Math.Max(1, ladderDecks.Count > 0 ? ladderDecks.Count : decks.Count) % Math.Max(1, (ladderDecks.Count > 0 ? ladderDecks.Count : decks.Count) - 1);
                var baseD1 = PickDeck(offset);
                bool d0Focused = false, d1Focused = false;
                if (focusDecks is { Count: > 0 } && mutRng.Next(100) < focusWeightPct)
                {
                    var pickedFocus = focusDecks[mutRng.Next(focusDecks.Count)];
                    if ((episode & 1) == 0) { baseD0 = pickedFocus; d0Focused = true; }
                    else { baseD1 = pickedFocus; d1Focused = true; }
                }
                var d0 = baseD0;
                var d1 = baseD1;
                // 降低在线微变异概率（默认 20%，可用 OMEGA_DECK_MUTATION_PCT 调整），避免破坏真实天梯构筑的致胜闭环
                if (!d0Focused && mutRng.Next(100) < mutPct && gensByClan.TryGetValue(d0.Deck.LeaderClan, out var g0))
                    d0 = AcceptMutation(d0, g0);
                if (!d1Focused && mutRng.Next(100) < mutPct && gensByClan.TryGetValue(d1.Deck.LeaderClan, out var g1))
                    d1 = AcceptMutation(d1, g1);

                Candidate AcceptMutation(Candidate original, SynergyDeckGenerator generator)
                {
                    var proposed = generator.SampleTabulaRasa(mutRng, 0.5, 0.5, parent: original);
                    return proposed != null && !ContainsExcludedCore(proposed, excludedCores) ? proposed : original;
                }
                var steps = new List<TrajectoryStepRecord>(48);

                // Phase 0 轻量 PSRO 多对手联赛自博弈（0% BootstrapBeamTeacher）：
                // 60% 最新权重镜像自对弈 + 40% 多快照历史对手池轮换（不向策略网络暴露对手模型身份）。
                // 必须把零样本留出卡掩码一起传下去：构筑牌表虽已剔除这 10 张卡，但对局中通过卡池随机生成 / 发现
                // （EnumerateDiscoverPool）仍可能刷出它们；不掩码就会按「已见卡正下标」编码，并污染 loss_bel_slot。
                var zsMask = zeroShotExcludedIds != null ? new HashSet<int>(zeroShotExcludedIds) : null;
                int anchorSims = stage5Sims == 0 ? 0 : Math.Max(4, stage5Sims * 3 / 5);
                // Phase 1.4 整局一致探索：每局对局开始时随机抽取 1 个策略头（0..K-1），从起手换牌到终局全程固定使用该头
                int polHeads = Math.Max(1, currentModel.PolicyHeadCount);
                byte head0 = (byte)mutRng.Next(polHeads);
                byte head1 = (byte)mutRng.Next(polHeads);
                IOmegaInferencer scopedCur0 = polHeads > 1 ? new HeadScopedInferencer(currentModel, head0) : currentModel;
                IOmegaInferencer scopedCur1 = polHeads > 1 ? new HeadScopedInferencer(currentModel, head1) : currentModel;

                // Phase 1.1：启用全阶段自回归控制（useAutoregressiveChoice: true），消除多选/弃牌/模式选择的静默硬编码截断
                ITacticalAgent a0 = new OmegaHistoryPilot(encoder, scopedCur0,
                    simulationBudget: selfPlayBaseSims, leafBatchSize: 4, maxSearchDepth: 16, maxSearchTurns: maxSearchTurns,
                    enableEnemyResponse: true, useGumbelNoise: true, useAutoregressiveChoice: true,
                    maskedZeroShotCardIds: zsMask, pool: rt, exactLethalNodeLimit: lethalNodes, trajectorySink: steps,
                    recordChoicePolicy: recordChoicePolicy,
                    playoutCapFullBudget: selfPlayFullSims, playoutCapFullProb: selfPlayFullProb);

                int mode = episode % 20;
                IOmegaInferencer histOpponent = (historicalPool != null && historicalPool.Count > 0)
                    ? historicalPool[(episode / 20 + episode) % historicalPool.Count]
                    : historicalAnchorModel;
                ITacticalAgent a1 = mode < 12
                    ? new OmegaHistoryPilot(encoder, scopedCur1,
                        simulationBudget: selfPlayBaseSims, leafBatchSize: 4, maxSearchDepth: 16, maxSearchTurns: maxSearchTurns,
                        enableEnemyResponse: true, useGumbelNoise: true, useAutoregressiveChoice: true,
                        maskedZeroShotCardIds: zsMask, pool: rt, exactLethalNodeLimit: lethalNodes, trajectorySink: steps,
                        recordChoicePolicy: recordChoicePolicy,
                        playoutCapFullBudget: selfPlayFullSims, playoutCapFullProb: selfPlayFullProb)
                    : new OmegaHistoryPilot(encoder, histOpponent,
                        simulationBudget: anchorSims, leafBatchSize: 4, maxSearchDepth: 16, maxSearchTurns: 1,
                        enableEnemyResponse: true, useGumbelNoise: false, useAutoregressiveChoice: true,
                        maskedZeroShotCardIds: zsMask, pool: rt, exactLethalNodeLimit: lethalNodes);

                int winner;
                if (dummyRatioPct > 0 && mutRng.Next(100) < dummyRatioPct)
                {
                    var dummyArch = ArchetypeDummyEngine.AllArchetypes[episode % ArchetypeDummyEngine.AllArchetypes.Length];
                    (winner, _) = await ArchetypeDummyEngine.PlayDummyMatchAsync(
                        rt, vw, d0, a0, dummyArch, seed, episode & 1, externalSink: steps, headIdxP0: head0);
                }
                else
                {
                    (_, winner) = Environment.GetEnvironmentVariable("OMEGA_SYNCHRONOUS_MATCHES") == "1"
                        ? PlayAndRecordMatch(rt, vw, encoder, d0, d1, a0, a1, seed, episode & 1,
                            recordFromTeacherP0: false, recordFromTeacherP1: false, externalSink: steps, maskedZeroShotCardIds: zsMask,
                            headIdxP0: head0, headIdxP1: head1)
                        : await PlayAndRecordMatchAsync(rt, vw, encoder, d0, d1, a0, a1, seed, episode & 1,
                            recordFromTeacherP0: false, recordFromTeacherP1: false, externalSink: steps, maskedZeroShotCardIds: zsMask,
                            headIdxP0: head0, headIdxP1: head1);
                }

                if (winner is not (0 or 1 or -2))
                {
                    int fails = System.Threading.Interlocked.Increment(ref failedGames);
                    Console.Error.WriteLine($"[Omega] Self-play episode {episode} has no engine terminal outcome (winner={winner}, failures={fails}/{maxAllowedFailures}); skipping.");
                    if (fails > maxAllowedFailures)
                        throw new InvalidDataException($"Self-play batch failure rate exceeded threshold ({fails}/{games} episodes without terminal outcome).");
                    continue;
                }
                OmegaTiming.Count("selfplay-valid-games", 1);

                if (steps.Count > 0 && winner is 0 or 1 or -2)
                {
                    if (!shards.Commit(episode, seed, steps, winner)) continue;
                    lock (writeLock)
                    {
                        totalSteps += steps.Count;
                        double w0 = winner == 0 ? 1.0 : (winner == 1 ? 0.0 : 0.5);
                        genDeckGames[baseD0.Key] = genDeckGames.GetValueOrDefault(baseD0.Key) + 1;
                        genDeckWins[baseD0.Key] = genDeckWins.GetValueOrDefault(baseD0.Key) + w0;
                        genDeckGames[baseD1.Key] = genDeckGames.GetValueOrDefault(baseD1.Key) + 1;
                        genDeckWins[baseD1.Key] = genDeckWins.GetValueOrDefault(baseD1.Key) + (1.0 - w0);
                        int done = ++completedGames;
                        if (done % 40 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Stage 5 Gumbel 联赛自对弈进度：{done}/{games} 局已落盘 ({totalSteps} 步)");
                    }
                }
            }
        }).GetAwaiter().GetResult();
        if (deckSamplingWeights != null && genDeckGames.Count > 0)
        {
            foreach (var kv in genDeckGames)
            {
                if (kv.Value < 4) continue; // 样本太少不剧烈调权，防噪声
                double wr = genDeckWins.GetValueOrDefault(kv.Key) / kv.Value;
                // PFSP 劣势卡组自适应加权：胜率越低权重越高，钳在 [0.60, 2.00] 防止任何卡组饿死或垄断
                deckSamplingWeights[kv.Key] = Math.Clamp(1.50 - wr, 0.60, 2.00);
            }
        }
        GC.Collect(1, GCCollectionMode.Optimized);
        RequireHealthyInference(currentModel);
        if (historicalAnchorModel is not NativeSimdInferencer)
            RequireHealthyInference(historicalAnchorModel);
        shards.Assemble(games, baseSeed, episodeOffset);
        return totalSteps;
    }

    /// <summary>
    /// 独立 Gumbel 搜索蒸馏自对弈采集入口（复用 Stage 5 零样本隔离、40% 牌组协同变异、CUDA Graphs 守护进程与 OTRAJ003 格式）。
    /// 通过环境变量 OMEGA_STAGE5_SIMS（如 16）控制每步模拟预算。
    /// </summary>
    public static int CollectGumbelDistillStandalone(
        string repoRoot,
        string ckptPath,
        string rnetPath,
        string rostersPath,
        string astBankPath,
        string outTrajPath,
        int games,
        int baseSeed,
        int workers = 16,
        string anchorCkptPath = null,
        string anchorRnetPath = null)
    {
        var settings = CreateStandardSubsetSettings(repoRoot);
        var basePool = settings.LoadPool(repoRoot);
        var baseView = basePool.ToCardPoolView();
        var encoder = new OmegaEncoder(basePool);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);

        int workerCount = Math.Clamp(workers, 1, 64);
        var workerPools = Enumerable.Range(0, workerCount).Select(_ => settings.LoadPool(repoRoot)).ToArray();

        var heldOutIds = new HashSet<int>();
        var heldOutCores = new List<int[]>();
        Candidate[] trainCandidates;
        if (string.Equals(rostersPath, "ladder", StringComparison.OrdinalIgnoreCase))
        {
            trainCandidates = LoadCuratedLadderDecks(repoRoot, basePool, baseView, settings).ToArray();
            if (trainCandidates.Length == 0)
                throw new InvalidDataException($"No curated ladder decks found under {repoRoot}.");
        }
        else
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(rostersPath, System.Text.Encoding.UTF8));
            var root = doc.RootElement;
            if (root.TryGetProperty("heldOutCardIds", out var hoEl))
                foreach (var x in hoEl.EnumerateArray()) heldOutIds.Add(x.GetInt32());
            if (root.TryGetProperty("heldOutCoreCombinations", out var hcEl))
                foreach (var c in hcEl.EnumerateArray()) heldOutCores.Add(c.EnumerateArray().Select(x => x.GetInt32()).ToArray());

            var (trainConstructed, _) = OnPolicyTrajectorySerializer.LoadTrainDecksFromRoster(rostersPath, basePool);
            trainCandidates = trainConstructed.Select(d => new Candidate(
                new AiSettings { Id = d.LeaderClan, LeaderClan = d.LeaderClan, IncludeNeutral = true },
                d, DeckRuleResolver.ResolveAndValidate(d, baseView), d.DeckId)).ToArray();
        }

        bool preferCuda = Environment.GetEnvironmentVariable("OMEGA_PREFER_SIMD") != "1";
        string cudaRepoRoot = Directory.Exists(Path.Combine(repoRoot, "tools", "reshadow_omega"))
            ? repoRoot
            : (Directory.GetParent(repoRoot)?.FullName ?? repoRoot);
        using var curInf = ManagedCudaInferencer.CreateBestAvailable(
            cudaRepoRoot, astBankPath, ckptPath, rnetPath, encoder.NumCards, preferCuda: preferCuda, encoder: encoder);
        var histPool = new List<IOmegaInferencer>();
        try
        {
            bool histPreferCuda = preferCuda && Environment.GetEnvironmentVariable("OMEGA_HIST_PREFER_CUDA") == "1";
            if (!string.IsNullOrWhiteSpace(anchorRnetPath) && !string.Equals(anchorRnetPath, "none", StringComparison.OrdinalIgnoreCase))
            {
                foreach (var hp in anchorRnetPath.Split([';', ','], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
                {
                    if (!File.Exists(hp) || string.Equals(Path.GetFullPath(hp), Path.GetFullPath(rnetPath), StringComparison.OrdinalIgnoreCase))
                        continue;
                    string hCkpt = Path.ChangeExtension(hp, ".pt");
                    histPool.Add(ManagedCudaInferencer.CreateBestAvailable(
                        cudaRepoRoot, astBankPath, File.Exists(hCkpt) ? hCkpt : (anchorCkptPath ?? hCkpt), hp,
                        encoder.NumCards, preferCuda: histPreferCuda, encoder: encoder));
                }
            }
            var fallbackAnc = histPool.Count > 0 ? histPool[^1] : curInf;
            int steps = CollectGumbelSelfPlayStreaming(
                repoRoot, workerPools, encoder, sharedProfiles, curInf, fallbackAnc,
                trainCandidates, games, baseSeed, outTrajPath, heldOutIds, heldOutCores.ToArray(),
                historicalPool: histPool);
            string pcrTag = Setting("OMEGA_PCR_FULL_SIMS", 0, 0, 128) > 0
                ? $" pcr={Setting("OMEGA_PCR_FAST_SIMS", 0, 0, 64)}/{Setting("OMEGA_PCR_FULL_SIMS", 0, 0, 128)}@{Environment.GetEnvironmentVariable("OMEGA_PCR_FULL_PROB") ?? "0"}"
                : "";
            Console.WriteLine($"[collect-gumbel] games={games} steps={steps} decks={trainCandidates.Length} histPool={histPool.Count} sims={Setting("OMEGA_STAGE5_SIMS", 24, 0, 64)}{pcrTag} backend={curInf.BackendName} -> {outTrajPath}");
            return steps > 0 ? 0 : 1;
        }
        finally
        {
            foreach (var hi in histPool) hi.Dispose();
        }
    }

    private static float[] BuildMulliganTargetPolicy(BattleState state, int p, HashSet<int> returnedIds, int actCount)
    {
        var hand = state.Players[p].Hand;
        var pol = new float[actCount];
        float mass = 1f / Math.Max(1, hand.Count);
        for (int k = 0; k < hand.Count && 2 * k + 1 < actCount; k++)
        {
            bool toss = returnedIds.Contains(hand[k].EntityId);
            pol[2 * k] = toss ? 0.02f * mass : 0.98f * mass;
            pol[2 * k + 1] = toss ? 0.98f * mass : 0.02f * mass;
        }
        return pol;
    }

    internal static (List<TrajectoryStepRecord> Steps, int Winner) PlayAndRecordMatch(
        CardPoolRuntime rt, CardPool vw, OmegaEncoder encoder,
        Candidate d0, Candidate d1, ITacticalAgent a0, ITacticalAgent a1,
        int seed, int firstPlayer,
        bool recordFromTeacherP0 = false,
        bool recordFromTeacherP1 = false,
        List<TrajectoryStepRecord> externalSink = null,
        int maxDecisions = 900,
        HashSet<int> maskedZeroShotCardIds = null,
        Action<MatchRunner, IReadOnlyList<PlayerAction>, int, PublicHandTracker> onDecision = null,
        Action<MatchRunner, IReadOnlyList<PlayerAction>, int, int, PublicHandTracker> onDecisionResult = null,
        OmegaReplayTrace replayTrace = null,
        bool wideActionCatalog = true,
        Action<OmegaMatchBehavior> onBehavior = null,
        byte headIdxP0 = 0,
        byte headIdxP1 = 0)
        => PlayAndRecordMatchAsync(rt, vw, encoder, d0, d1, a0, a1, seed, firstPlayer, recordFromTeacherP0, recordFromTeacherP1, externalSink, maxDecisions, maskedZeroShotCardIds, onDecision, onDecisionResult, replayTrace: replayTrace, wideActionCatalog: wideActionCatalog, onBehavior: onBehavior, headIdxP0: headIdxP0, headIdxP1: headIdxP1).GetAwaiter().GetResult();

    internal static async Task<(List<TrajectoryStepRecord> Steps, int Winner)> PlayAndRecordMatchAsync(
        CardPoolRuntime rt, CardPool vw, OmegaEncoder encoder,
        Candidate d0, Candidate d1, ITacticalAgent a0, ITacticalAgent a1,
        int seed, int firstPlayer,
        bool recordFromTeacherP0 = false,
        bool recordFromTeacherP1 = false,
        List<TrajectoryStepRecord> externalSink = null,
        int maxDecisions = 900,
        HashSet<int> maskedZeroShotCardIds = null,
        Action<MatchRunner, IReadOnlyList<PlayerAction>, int, PublicHandTracker> onDecision = null,
        Action<MatchRunner, IReadOnlyList<PlayerAction>, int, int, PublicHandTracker> onDecisionResult = null,
        CancellationToken cancellation = default,
        OmegaReplayTrace replayTrace = null,
        bool wideActionCatalog = true,
        Action<OmegaMatchBehavior> onBehavior = null,
        byte headIdxP0 = 0,
        byte headIdxP1 = 0)
    {
        bool anyTeacherRecord = recordFromTeacherP0 || recordFromTeacherP1;
        using var matchTiming = OmegaTiming.Begin("match");
        var steps = externalSink ?? (anyTeacherRecord ? new List<TrajectoryStepRecord>(48) : null);
        bool[] recPlayer = [recordFromTeacherP0, recordFromTeacherP1];

        var state = rt.CreateBattleState(seed, vw, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        var agents = new[] { a0, a1 };
        if (replayTrace != null) replayTrace.WideActionCatalog = wideActionCatalog;
        for (int seat = 0; seat < agents.Length; seat++)
            if (agents[seat] is OmegaHistoryPilot history)
                history.InitializeMatchSampling(Seeds.Combine(seed, seat + 5671));
        var trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };

        runner.StartWithProfiles(firstPlayer, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        int openGuard = 0;
        while (runner.PendingChoice is { } openP && openGuard++ < 32)
        {
            // Phase 1.1：开局 PendingChoice 统一走策略网络决策，禁止静默 Take(MinSelect) 硬编码
            var answer = agents[openP.PlayerId] switch
            {
                IOmegaOpeningReplay replay => replay.AnswerOpeningChoice(openP),
                IAsyncTacticalAgent asyncAgent => await asyncAgent.AnswerPendingChoiceAsync(runner, openP, trackers[openP.PlayerId]).ConfigureAwait(false),
                _ => agents[openP.PlayerId].AnswerPendingChoice(runner, openP, trackers[openP.PlayerId])
            };
            replayTrace?.Choice(openP, answer, opening: true);
            if (!runner.SubmitChoice(openP.ChoiceId, answer)) break;
        }

        trackers[0].RecordPreMulliganHand(state);
        trackers[1].RecordPreMulliganHand(state);
        for (int p = 0; p < 2; p++)
        {
            var returned = agents[p] is IAsyncTacticalAgent pilot
                ? await pilot.MulliganAsync(state, p).ConfigureAwait(false) : agents[p].Mulligan(state, p);
            var ret = returned.ToHashSet();
            replayTrace?.Mulligan(state, p, returned);
            if (recPlayer[p] && encoder != null && state.Players[p].Hand.Count > 0)
            {
                var mObs = encoder.EncodeMulligan(state, p, maskedZeroShotCardIds);
                var mPol = BuildMulliganTargetPolicy(state, p, ret, mObs.ActionCount);
                var (bag, slotCards) = TrajectorySerializer.CaptureGroundTruthForBelief(state, p, encoder, mObs);
                steps!.Add(new TrajectoryStepRecord(p, 1, 1f, 1f, 1, mObs, mPol, bag, slotCards, Source: LabelSource.Teacher));
            }
            runner.Mulligan(p, state.Players[p].Hand.Where(e => ret.Contains(e.EntityId)).ToArray());
        }
        runner.ConfirmMulligan();
        trackers[0].RecordPostMulliganHand(state);
        trackers[1].RecordPostMulliganHand(state);

        var turnBoundaries = steps == null ? null : new List<(int Turn, int Active, float Life0, float Life1)>();
        int lastTurnTrack = -1, lastActiveTrack = -1;
        int lastTurnStartLife0 = state.Players[0].Leader.Life, lastTurnStartLife1 = state.Players[1].Leader.Life;
        int dec = 0;
        while (runner.Phase != MatchPhase.Finished && dec++ < maxDecisions)
        {
            cancellation.ThrowIfCancellationRequested();
            if (lastTurnTrack != state.TurnNumber || lastActiveTrack != runner.ActivePlayer)
            {
                lastTurnTrack = state.TurnNumber;
                lastActiveTrack = runner.ActivePlayer;
                lastTurnStartLife0 = state.Players[0].Leader.Life;
                lastTurnStartLife1 = state.Players[1].Leader.Life;
            }
            if (turnBoundaries != null && (turnBoundaries.Count == 0
                || turnBoundaries[^1].Turn != state.TurnNumber || turnBoundaries[^1].Active != runner.ActivePlayer))
                turnBoundaries.Add((state.TurnNumber, runner.ActivePlayer,
                    state.Players[0].Leader.Life / 20f, state.Players[1].Leader.Life / 20f));
            if (runner.Vm.Status == VmStatus.Faulted) return (null, -1);
            if (runner.PendingChoice is { } prompt)
            {
                int cp = prompt.PlayerId;
                PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64, midAbilityPending: runner.PreAction == null);
                using var choiceTiming = OmegaTiming.Begin("pending-choice");
                if (prompt.Candidates.Count > OmegaEncoder.MaxActions)
                    OmegaTiming.Count("choice-candidates-over-one-page", prompt.Candidates.Count - OmegaEncoder.MaxActions);
                var ans = agents[cp] is IAsyncTacticalAgent pilot
                    ? await pilot.AnswerPendingChoiceAsync(runner, prompt, trackers[cp]).ConfigureAwait(false)
                    : agents[cp].AnswerPendingChoice(runner, prompt, trackers[cp]);
                if (recPlayer[cp] && encoder != null)
                {
                    var distinct = prompt.Candidates.Distinct().ToArray();
                    // 落盘判据必须问教师本人「这一步是不是束搜索得出的」，而不是由外部猜测。
                    //
                    // 上一版写的是「PreAction 为 null 就算可靠」，理由误以为 SearchImmediateChoice
                    // 会现场克隆评估。实际上那个方法在挂起态只能做无克隆启发式打分，
                    // 当时更因为一句恒真的 IsWaitingForInput 早退而 100% 返回 distinct[0] ——
                    // 于是 DiscoverCard / 结算期 SelectMode 被标成 0.94 one-hot 毒标签。
                    //
                    // LastChoiceWasSearched 由教师内部在「命中根部束搜索计划」或
                    // 「SelectTarget 按公开场面排序」时置 true，其余（启发式兜底）置 false。
                    bool expertReliable = agents[cp] is not BootstrapBeamTeacher bt || bt.LastChoiceWasSearched;
                    if (distinct.Length > 1 && expertReliable)
                    {
                        var cObs = encoder.EncodePendingChoice(runner, prompt, distinct, maskedZeroShotCardIds, trackers[cp], fullActionSet: true);
                        var cPol = new float[cObs.ActionCount];
                        var pickedIndices = ans
                            .Select(id => Array.IndexOf(distinct, id))
                            .Where(idx => idx >= 0 && idx < cObs.ActionCount)
                            .Distinct()
                            .ToArray();
                        bool completeTarget = pickedIndices.Length > 0 && pickedIndices.Length == ans.Length;
                        if (completeTarget)
                        {
                            int other = cObs.ActionCount - pickedIndices.Length;
                            float mainMass = (other > 0 ? 0.94f : 1f) / pickedIndices.Length;
                            float smooth = other > 0 ? 0.06f / other : 0f;
                            var pickedSet = pickedIndices.ToHashSet();
                            for (int i = 0; i < cObs.ActionCount; i++)
                                cPol[i] = pickedSet.Contains(i) ? mainMass : smooth;
                        }
                        var (bag, slotCards) = TrajectorySerializer.CaptureGroundTruthForBelief(state, cp, encoder, cObs);
                        steps!.Add(new TrajectoryStepRecord(cp, state.TurnNumber,
                            state.Players[cp].Leader.Life / 20f, state.Players[1 - cp].Leader.Life / 20f,
                            2, cObs, cPol, bag, slotCards, Source: LabelSource.Teacher, PolicyTargetValid: completeTarget));
                    }
                }
                replayTrace?.Choice(prompt, ans);
                if (!runner.SubmitChoice(prompt.ChoiceId, ans) && runner.Phase != MatchPhase.Finished)
                    return (null, -1);
                continue;
            }

            var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: !wideActionCatalog);
            if (actions.Count == 0) return (null, -1);
            int p = runner.ActivePlayer;
            PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
            onDecision?.Invoke(runner, actions, p, trackers[p]);

            int preStepCount = steps?.Count ?? 0;
            // Phase 1.3 方案 A：记录动作执行前的合法公开状态快照（同视角标量 + 手牌实体 ID/CardId）
            int beforePp = 0, beforeCombo = 0, beforeOwnHp = 0, beforeFoeHp = 0;
            int beforeHandCnt = 0, beforeOwnBoardCnt = 0, beforeOwnBoardAtk = 0, beforeFoeBoardAtk = 0;
            int[] beforeHandIds = null;
            int[] beforeHandCardIds = null;
            if (steps != null && encoder != null)
            {
                var ownP = state.Players[p];
                var foeP = state.Players[1 - p];
                beforePp = state.ReadCounter(p, state.Schema.Counter("pp")) + ownP.BonusPp;
                beforeCombo = state.ReadCounter(p, state.Schema.Counter("combo"));
                beforeOwnHp = ownP.Leader.Life;
                beforeFoeHp = foeP.Leader.Life;
                beforeHandCnt = ownP.Hand.Count;
                beforeOwnBoardCnt = ownP.Board.Count;
                for (int bi = 0; bi < ownP.Board.Count; bi++) beforeOwnBoardAtk += Math.Max(0, ownP.Board[bi].Attack);
                for (int bi = 0; bi < foeP.Board.Count; bi++) beforeFoeBoardAtk += Math.Max(0, foeP.Board[bi].Attack);
                int hCap = Math.Min(9, ownP.Hand.Count);
                beforeHandIds = new int[hCap];
                beforeHandCardIds = new int[hCap];
                for (int hi = 0; hi < hCap; hi++)
                {
                    beforeHandIds[hi] = ownP.Hand[hi].EntityId;
                    beforeHandCardIds[hi] = ownP.Hand[hi].Def?.CardId ?? 0;
                }
            }

            int chosenIdx;
            using (OmegaTiming.Begin("main-phase-decision"))
                {
                int choice = agents[p] is IAsyncTacticalAgent pilot
                    ? await pilot.ChooseActionIndexAsync(runner, actions, Seeds.Combine(seed, dec * 19), trackers[p]).ConfigureAwait(false)
                    : agents[p].ChooseActionIndex(runner, actions, Seeds.Combine(seed, dec * 19), trackers[p]);
                chosenIdx = Math.Clamp(choice, 0, actions.Count - 1);
            }
            onDecisionResult?.Invoke(runner, actions, p, chosenIdx, trackers[p]);

            if (recPlayer[p] && encoder != null && actions.Count > 1)
            {
                var obs = encoder.EncodeFullMainPhase(runner, actions, p, trackers[p], maskedZeroShotCardIds);
                // 231.md 维度4 修复：越出单页 64 槽时不静默 clamp 污染第 63 号动作
                if (chosenIdx >= 0 && chosenIdx < obs.ActionCount)
                {
                    var targetPol = new float[obs.ActionCount];
                    float smooth = 0.06f / Math.Max(1, obs.ActionCount - 1);
                    for (int i = 0; i < obs.ActionCount; i++)
                        targetPol[i] = i == chosenIdx ? (obs.ActionCount == 1 ? 1f : 0.94f) : smooth;
                    var (bag, slotCards) = TrajectorySerializer.CaptureGroundTruthForBelief(state, p, encoder, obs);
                    steps!.Add(new TrajectoryStepRecord(p, state.TurnNumber,
                        state.Players[p].Leader.Life / 20f, state.Players[1 - p].Leader.Life / 20f,
                        0, obs, targetPol, bag, slotCards, Source: LabelSource.Teacher));
                }
            }

            var observerPilot = agents[1 - p] as GumbelSearchPilot;
            var evidence = observerPilot == null ? null : await observerPilot.StageRosterActionEvidenceAsync(
                runner, 1 - p, actions[chosenIdx], Seeds.Combine(seed, dec * 23), trackers[1 - p]).ConfigureAwait(false);
            bool accepted;
            replayTrace?.Action(p, actions, chosenIdx);
            using (OmegaTiming.Begin("execute-live-action"))
                accepted = runner.Execute(actions[chosenIdx]);
            if (!accepted && runner.Phase != MatchPhase.Finished) return (null, -1);
            if (accepted) evidence?.Invoke();

            // Phase 1.3 / 1.4：将动作后果差值、手牌变形标签与整局一致策略头索引回填到本步产生的轨迹记录
            if (steps != null && steps.Count > preStepCount)
            {
                byte activeHead = p == 0 ? headIdxP0 : headIdxP1;
                bool dynOk = accepted && encoder != null && beforeHandIds != null
                    && runner.PendingChoice == null && state.ActivePlayer == p
                    && chosenIdx >= 0 && chosenIdx < OmegaEncoder.MaxActions;
                float[] dynScalars = null;
                short[] dynHand = null;
                if (dynOk)
                {
                    var ownP = state.Players[p];
                    var foeP = state.Players[1 - p];
                    int afterPp = state.ReadCounter(p, state.Schema.Counter("pp")) + ownP.BonusPp;
                    int afterCombo = state.ReadCounter(p, state.Schema.Counter("combo"));
                    int afterOwnBoardAtk = 0, afterFoeBoardAtk = 0;
                    for (int bi = 0; bi < ownP.Board.Count; bi++) afterOwnBoardAtk += Math.Max(0, ownP.Board[bi].Attack);
                    for (int bi = 0; bi < foeP.Board.Count; bi++) afterFoeBoardAtk += Math.Max(0, foeP.Board[bi].Attack);
                    dynScalars =
                    [
                        Math.Clamp((afterPp - beforePp) / 10f, -2f, 2f),
                        Math.Clamp((afterCombo - beforeCombo) / 10f, -2f, 2f),
                        Math.Clamp((ownP.Leader.Life - beforeOwnHp) / 20f, -2f, 2f),
                        Math.Clamp((foeP.Leader.Life - beforeFoeHp) / 20f, -2f, 2f),
                        Math.Clamp((ownP.Hand.Count - beforeHandCnt) / 9f, -2f, 2f),
                        Math.Clamp((ownP.Board.Count - beforeOwnBoardCnt) / 5f, -2f, 2f),
                        Math.Clamp((afterOwnBoardAtk - beforeOwnBoardAtk) / 20f, -2f, 2f),
                        Math.Clamp((afterFoeBoardAtk - beforeFoeBoardAtk) / 20f, -2f, 2f),
                    ];
                    dynHand = new short[9];
                    Array.Fill(dynHand, (short)-100);
                    for (int hi = 0; hi < beforeHandIds.Length; hi++)
                    {
                        int eid = beforeHandIds[hi];
                        RuntimeEntity afterCard = null;
                        for (int ai = 0; ai < ownP.Hand.Count; ai++)
                            if (ownP.Hand[ai].EntityId == eid) { afterCard = ownP.Hand[ai]; break; }
                        if (afterCard == null)
                        {
                            dynHand[hi] = -100;
                        }
                        else
                        {
                            int afterCid = afterCard.Def?.CardId ?? 0;
                            if (afterCid == beforeHandCardIds[hi])
                                dynHand[hi] = 0;
                            else
                            {
                                int mapped = encoder.CardIdToIndex.TryGetValue(afterCid, out int cIdx) ? cIdx : -1;
                                dynHand[hi] = mapped >= 0 ? (short)(mapped + 1) : (short)-100;
                            }
                        }
                    }
                }
                for (int si = preStepCount; si < steps.Count; si++)
                {
                    var rec = steps[si];
                    byte recHead = rec.Player == 0 ? headIdxP0 : headIdxP1;
                    bool attachDyn = dynOk && rec.PhaseFlag == 0 && rec.Player == p && chosenIdx < rec.Obs.ActionCount;
                    steps[si] = rec with
                    {
                        PolicyHeadIdx = recHead,
                        DynamicsValid = attachDyn ? (byte)1 : (byte)0,
                        ChosenActionIdx = attachDyn ? (short)chosenIdx : (short)-1,
                        DynamicsScalars = attachDyn ? dynScalars : null,
                        DynamicsHandTransform = attachDyn ? dynHand : null,
                    };
                }
            }
        }

        if (runner.Vm.Status == VmStatus.Faulted || state.UnresolvedSpawnCount != 0)
            return (null, -1);
        if (steps != null && maskedZeroShotCardIds is { Count: > 0 } && CaptureContainsExcludedCard(state, maskedZeroShotCardIds))
        {
            // Offline data selection can inspect complete truth after a game; it never reaches a pilot.
            // A generated held-out card must not turn physical zero-shot isolation into a mere ID mask.
            steps.Clear();
            OmegaTiming.Count("episodes-excluded-unseen-card-exposure", 1);
        }
        if (runner.Phase != MatchPhase.Finished)
            return (null, -1);
        int winner = runner.Winner();
        if (onBehavior != null)
        {
            int turns = Math.Max(1, state.TurnNumber);
            if (winner is 0 or 1)
            {
                int loser = 1 - winner;
                int startLife = loser == 0 ? lastTurnStartLife0 : lastTurnStartLife1;
                int endLife = Math.Max(0, state.Players[loser].Leader.Life);
                bool specialWin = endLife > 0;
                int lethalDmg = specialWin ? 20 : Math.Max(0, startLife - endLife);
                onBehavior(new OmegaMatchBehavior(turns, lethalDmg, specialWin));
            }
            else
            {
                onBehavior(new OmegaMatchBehavior(turns, 0, false));
            }
        }
        if (steps != null)
        {
            float life0 = Math.Max(0, state.Players[0].Leader.Life) / 20f;
            float life1 = Math.Max(0, state.Players[1].Leader.Life) / 20f;
            for (int i = 0; i < steps.Count; i++)
            {
                var row = steps[i];
                int next = turnBoundaries.FindIndex(turn => turn.Active == row.Player && turn.Turn > row.TurnNumber);
                var lives = next >= 0 ? (turnBoundaries[next].Life0, turnBoundaries[next].Life1) : (life0, life1);
                var (ours, theirs) = row.Player == 0 ? lives : (lives.Item2, lives.Item1);
                steps[i] = row with { PublicTransition =
                [
                    winner == row.Player && row.Player == state.ActivePlayer && row.TurnNumber == state.TurnNumber && row.PhaseFlag != 1 ? 1f : 0f,
                    Math.Clamp((ours - row.OwnLifeNorm) * 2f, -1.5f, 1.5f),
                    Math.Clamp((row.FoeLifeNorm - theirs) * 2f, -1.5f, 1.5f),
                    Math.Clamp((state.TurnNumber - row.TurnNumber) / 10f, 0f, 1.5f)
                ] };
            }
        }
        return (steps, winner);
    }

    internal static bool CaptureContainsExcludedCard(BattleState state, IReadOnlySet<int> excluded)
        => state.Players.Any(player => player.Hand.Concat(player.Deck).Concat(player.Board).Concat(player.Cemetery)
            .Concat(player.Banished).Concat(player.ExArea).Concat(player.FuseMaterial).Any(entity =>
                excluded.Contains(entity.Def?.CardId ?? 0) || excluded.Contains(entity.OriginalDef?.CardId ?? 0)) ||
            player.PlayedSnapshotsThisMatch.Any(card => excluded.Contains(card.CardId) || excluded.Contains(card.BaseCardId)));

    internal static AblationMatchupSummary EvaluatePairedDuel(
        string challengerName,
        string defenderName,
        CardPoolRuntime[] workerPools,
        IReadOnlyList<Candidate> decks,
        int pairCount,
        int baseSeed,
        Func<CardPoolRuntime, Candidate, ITacticalAgent> makeChallenger,
        Func<CardPoolRuntime, Candidate, ITacticalAgent> makeDefender,
        int firstBlock = 0,
        OmegaDuelJournal journal = null,
        string evidenceDirectory = null,
        IReadOnlyList<string> evidenceFiles = null,
        bool wideActionCatalog = true)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        if (decks.Count == 0 || pairCount <= 0) throw new ArgumentException("A duel requires decks and blocks.");
        var blocks = new OmegaDuelBlock[pairCount];
        var schedule = OmegaEvaluationProtocol.BuildSchedule(decks, pairCount, firstBlock, baseSeed);
        using var ownedJournal = evidenceDirectory == null ? null : OmegaEvidence.OpenDuel(
            evidenceDirectory, challengerName, defenderName, schedule, evidenceFiles, decks);
        if (journal != null && ownedJournal != null) throw new ArgumentException("Multiple duel journals supplied.");
        journal ??= ownedJournal;
        string replayRules = journal == null ? null : OmegaReplayTrace.Rules(workerPools[0]);
        var byKey = decks.ToDictionary(d => d.Key, StringComparer.Ordinal);
        int clans = decks.Select(d => d.Deck.LeaderClan).Distinct().Count();

        // 评估是整条流水线里最容易「看起来卡死」的一段：它在 CPU 上跑满核，
        // 但在此之前只有结束时才打印一行，中间几十分钟没有任何输出。
        // 这里按完成块数定期上报，让「还在跑」与「已经挂了」可区分。
        // 每个块固定 4 局（双方向各两局），所以 block 数就是可观测的进度单位。
        int completedBlocks = 0;
        var progressWatch = Stopwatch.StartNew();
        string repoRootForLog = Directory.GetParent(Stage1SelfTest.FindGameRoot())?.FullName;

        int nextDuelBlock = -1;
        Parallel.ForEachAsync(Enumerable.Range(0, workerPools.Length),
            new ParallelOptions { MaxDegreeOfParallelism = workerPools.Length }, async (w, cancellation) =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int i;
            while ((i = Interlocked.Increment(ref nextDuelBlock)) < pairCount)
            {
                var fixture = schedule[i];
                var restored = journal?.Restore(fixture);
                if (restored != null)
                {
                    blocks[i] = restored;
                    Interlocked.Increment(ref completedBlocks);
                    OmegaTiming.Count("duel-restored-blocks", 1);
                    continue;
                }
                int index = fixture.Index, seed = fixture.Seed;
                var dA = byKey[fixture.DeckA];
                var dB = byKey[fixture.DeckB];
                var timer = Stopwatch.StartNew();
                var results = new int[4];
                var replays = journal == null ? null : new OmegaReplayReference[4];
                for (int game = 0; game < results.Length; game++)
                {
                    bool challengerAtA = game < 2;
                    var a = challengerAtA ? makeChallenger(rt, dA) : makeDefender(rt, dA);
                    var b = challengerAtA ? makeDefender(rt, dB) : makeChallenger(rt, dB);
                    var trace = journal == null ? null : new OmegaReplayTrace { WideActionCatalog = wideActionCatalog };
                    var (_, winner) = Environment.GetEnvironmentVariable("OMEGA_SYNCHRONOUS_MATCHES") == "1"
                        ? PlayAndRecordMatch(rt, vw, null, dA, dB, a, b, seed, firstPlayer: game % 2,
                            replayTrace: trace, wideActionCatalog: wideActionCatalog)
                        : await PlayAndRecordMatchAsync(rt, vw, null, dA, dB, a, b, seed, firstPlayer: game % 2,
                            replayTrace: trace, wideActionCatalog: wideActionCatalog);
                    if (replays != null) replays[game] = trace.Save(journal.EvidenceDirectory, $"{index:D8}-{game}",
                        replayRules, dA, dB, seed, game % 2, 900, winner, challengerAtA ? 0 : 1);
                    results[game] = !challengerAtA && winner is 0 or 1 ? 1 - winner : winner;
                }
                blocks[i] = new(index, seed, dA.Key, dB.Key, dA.Deck.LeaderClan, dB.Deck.LeaderClan,
                    results, timer.Elapsed.TotalSeconds, replays);
                journal?.Commit(blocks[i]);

                // 每完成若干块报一次进度（含已用时长与预估剩余），约每 1/8 触发一次。
                int done = Interlocked.Increment(ref completedBlocks);
                int step = Math.Max(1, pairCount / 8);
                if (done % step == 0 || done == pairCount)
                {
                    double elapsed = progressWatch.Elapsed.TotalSeconds;
                    int newlyCompleted = done - (journal?.RestoredBlocks ?? 0);
                    double eta = newlyCompleted > 0 ? elapsed / newlyCompleted * (pairCount - done) : 0;
                    ProgressDocLogger.Log(repoRootForLog ?? "",
                        $"[Eval] {challengerName} vs {defenderName}：{done}/{pairCount} 块（{done * 4}/{pairCount * 4} 局），已用 {elapsed:F0}s，预计还需 {eta:F0}s");
                }
            }
        }).GetAwaiter().GetResult();

        int wins = 0, draws = 0, losses = 0, invalid = 0;
        int validBlocks = 0;
        foreach (var block in blocks)
        {
            invalid += block.Winners.Count(w => w is not (0 or 1 or -2));
            if (block.Winners.Any(w => w is not (0 or 1 or -2))) continue;
            validBlocks++;
            foreach (int winner in block.Winners)
                ScorePlayer0(winner, ref wins, ref draws, ref losses);
        }

        var (interval, strata, complete) = OmegaEvaluationProtocol.Summarize(blocks, clans * (clans + 1) / 2);
        return new AblationMatchupSummary(challengerName, defenderName, validBlocks * 4, wins, draws, losses,
            interval, pairCount * 4, invalid, blocks, strata, complete, OmegaEvaluationProtocol.ConfidenceMethod);

        static double ScorePlayer0(int winner, ref int w, ref int d, ref int l)
        {
            if (winner == 0) { w++; return 1.0; }
            if (winner == 1) { l++; return 0.0; }
            d++; return 0.5;
        }
    }
}

internal sealed class LegacyPilotAdapter(Pilot pilot) : ITacticalAgent
{
    public int[] Mulligan(BattleState state, int player)
        => pilot.Mulligan(state.Players[player].Hand.Select(e => PilotObservations.VisibleCard(state, e, player)).ToArray()).ToArray();

    public int ChooseActionIndex(MatchRunner runner, IReadOnlyList<PlayerAction> legalActions, int stepSeed, PublicHandTracker handTracker = null)
    {
        var state = runner.State;
        int p = runner.ActivePlayer;
        var own = state.Players[p];
        var foe = state.Players[1 - p];
        bool has(RuntimeEntity e, string kw) => state.HasEffectiveKeyword(e, state.Schema.Keyword(kw));
        var pos = new PositionView(p, state.PlayerTurnNumber(p), own.Leader.Life, foe.Leader.Life,
            state.ReadCounter(p, state.Schema.Counter("pp")) + own.BonusPp,
            state.Rules.MaxBoardSize - own.Board.Count, has(foe.Leader, "barrier"), false,
            foe.Board.Where(e => has(e, "ward") && !has(e, "ambush")).Select(e => e.EntityId).ToArray(),
            own.Board.Sum(e => PilotObservations.VisibleCard(state, e, p)?.BoardValue ?? 0),
            foe.Board.Sum(e => PilotObservations.VisibleCard(state, e, p)?.BoardValue ?? 0),
            own.Hand.Count);

        var views = legalActions.Select(a =>
        {
            int? cost = a.Kind == PlayerActionKind.PlayCard
                ? runner.EvaluateHandCardPresentation(p, a.Subject, isMyActiveTurn: true).DisplayCost : null;
            return new ActionView(a.Kind, PilotObservations.VisibleCard(state, a.Subject, p, cost),
                PilotObservations.VisibleCard(state, a.Target, p),
                a.Materials?.Select(m => PilotObservations.VisibleCard(state, m, p)).ToArray() ?? Array.Empty<CardView>());
        }).ToArray();

        return pilot.ChooseAction(pos, views);
    }

    public int[] AnswerPendingChoice(MatchRunner runner, PendingChoice prompt, PublicHandTracker handTracker = null)
        => prompt.Candidates.Take(prompt.MinSelect).ToArray();
}
