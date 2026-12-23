using System.Globalization;
using System.Text.Json;

namespace ShadowverseFan.DeckSearch;

internal static class Program
{
    private static int Main(string[] args)
    {
        try
        {
            if (args is ["--named-deck-regression"]) return NamedDeckShuffleRegression.Run(Stage1SelfTest.FindGameRoot());
            if (args.Length > 0 && args[0] == "--web") return Dashboard.Start(args[1..]);
            if (args.Length > 0 && args[0].StartsWith("--v8-", StringComparison.Ordinal))
                return V8.V8Cli.Run(args);
            if (args is ["--omega-contract-test"])
                return Omega.OmegaContractChecks.Run();
            if (args is ["--omega-verify-replay", var actionReplay])
                return Omega.OmegaReplayTrace.Run(actionReplay);
            if (args is ["--omega-reanalyze", var teacher, var roster, var prefixes, var targets,
                var limit, var budget, var reanalyzeSeed, var reanalyzeWorkers, .. var reanalyzeOptions])
            {
                var (temperature, cudaAst, cudaModel) = reanalyzeOptions switch
                {
                    [] => (1f, (string)null, (string)null),
                    ["--temperature", var sampling] => (float.Parse(sampling, CultureInfo.InvariantCulture), null, null),
                    ["--temperature", var sampling, "--cuda", var ast, var checkpoint]
                        => (float.Parse(sampling, CultureInfo.InvariantCulture), ast, checkpoint),
                    _ => throw new ArgumentException("Expected --temperature TEMP [--cuda AST_BANK CHECKPOINT]."),
                };
                string root = Stage1SelfTest.FindGameRoot();
                var pool = Omega.OmegaTrainingPipeline.CreateStandardSubsetSettings(root).LoadPool(root);
                return Omega.OmegaSearchReanalysis.Collect(pool, teacher, roster, prefixes, targets,
                    int.Parse(limit), int.Parse(budget), int.Parse(reanalyzeSeed), int.Parse(reanalyzeWorkers),
                    temperature, cudaAst, cudaModel);
            }
            if (args is ["--omega-challenge-study", var challengeCfg])
            {
                string root = Stage1SelfTest.FindGameRoot();
                var pool = Omega.OmegaTrainingPipeline.CreateStandardSubsetSettings(root).LoadPool(root);
                return Omega.OmegaChallengeStudy.RunFromConfigFile(pool, challengeCfg);
            }
            if (args is ["--omega-route-study", var routeCfg])
            {
                string root = Stage1SelfTest.FindGameRoot();
                var pool = Omega.OmegaTrainingPipeline.CreateStandardSubsetSettings(root).LoadPool(root);
                return Omega.OmegaRouteAnalysis.RunFromRequestFile(pool, routeCfg);
            }
            if (args.Length >= 8 && args[0] == "--omega-collect-gumbel")
            {
                string root = Stage1SelfTest.FindGameRoot();
                int workers = args.Length >= 9 ? int.Parse(args[8]) : 16;
                string ancCkpt = args.Length >= 10 && args[9] != "none" ? args[9] : null;
                string ancRnet = args.Length >= 11 && args[10] != "none" ? args[10] : null;
                return Omega.OmegaTrainingPipeline.CollectGumbelDistillStandalone(
                    root, args[1], args[2], args[3], args[4], args[5], int.Parse(args[6]), int.Parse(args[7]), workers, ancCkpt, ancRnet);
            }
            if (args.Length >= 5 && args[0] == "--omega-collect-onpolicy")
            {
                string root = Stage1SelfTest.FindGameRoot();
                var pool = Omega.OmegaTrainingPipeline.CreateStandardSubsetSettings(root).LoadPool(root);
                float temp = args.Length >= 6 ? float.Parse(args[5], System.Globalization.CultureInfo.InvariantCulture) : 1.0f;
                int sims = args.Length >= 7 ? int.Parse(args[6]) : 0;
                int workers = args.Length >= 8 ? int.Parse(args[7]) : 0;
                string oppRnet = args.Length >= 9 ? args[8] : null;
                float closeFrac = args.Length >= 10 ? float.Parse(args[9], System.Globalization.CultureInfo.InvariantCulture) : 0.35f;
                string rostersPath = args.Length >= 11 ? args[10] : null;
                string cudaAst = null, cudaCheckpoint = null, matchupPath = null, closePoolPath = null;
                for (int i = 11; i < args.Length; i++)
                {
                    if (args[i] == "--cuda" && cudaAst == null && i + 2 < args.Length)
                    {
                        cudaAst = args[++i];
                        cudaCheckpoint = args[++i];
                    }
                    else if (args[i] == "--matchup-weights" && matchupPath == null && i + 1 < args.Length)
                        matchupPath = args[++i];
                    else if (args[i] == "--close-pool" && closePoolPath == null && i + 1 < args.Length)
                        closePoolPath = args[++i];
                    else throw new ArgumentException("Expected --cuda AST_BANK CHECKPOINT, --matchup-weights PATH or --close-pool PATH.");
                }
                return Omega.OnPolicyTrajectorySerializer.CollectRealSelfPlay(
                    pool, args[1], args[2], int.Parse(args[3]), int.Parse(args[4]), temp, sims, workers, oppRnet, closeFrac, rostersPath,
                    cudaAst, cudaCheckpoint, matchupPath, closePoolPath);
            }
            if (args.Length >= 3 && args[0] == "--omega-loss-diagnosis")
            {
                string root = Stage1SelfTest.FindGameRoot();
                var pool = Omega.OmegaTrainingPipeline.CreateStandardSubsetSettings(root).LoadPool(root);
                int games = args.Length >= 4 ? int.Parse(args[3]) : 24;
                int seed = args.Length >= 5 ? int.Parse(args[4]) : 20261203;
                int sims = args.Length >= 6 ? int.Parse(args[5]) : 8;
                int workers = args.Length >= 7 ? int.Parse(args[6]) : 0;
                return Omega.OmegaLossDiagnosis.Run(pool, args[1], args[2], games, seed, sims, workers);
            }
            if (args is ["--omega-matrix-work", var matrixWeights, var matrixOutput, var matrixGames, var matrixWorkers, var matrixSeed])
                return Omega.OmegaMatrixWork.Run(matrixWeights, matrixOutput, int.Parse(matrixGames), int.Parse(matrixWorkers), int.Parse(matrixSeed));
            if (args is ["--omega-collect-selfplay", var sourceRun, var currentModel, var anchorModel,
                var workOutput, var workGames, var firstEpisode, var workWorkers, var workSeed])
                return Omega.OmegaSelfPlayWork.Run(sourceRun, currentModel, anchorModel, workOutput,
                    int.Parse(workGames), int.Parse(firstEpisode), int.Parse(workWorkers), int.Parse(workSeed));
            if (args is ["--omega-resource-study", var resourceWorlds, var resourceWorkers, var resourceSeed])
                return Omega.OmegaResourceStudy.Run(int.Parse(resourceWorlds), int.Parse(resourceWorkers), int.Parse(resourceSeed));
            if (args is ["--omega-collect-drills", var drillCount, var drillWorkers])
                return Omega.OmegaTrainingPipeline.CollectDrillFixture(int.Parse(drillCount), int.Parse(drillWorkers));
            if (args is ["--omega-prepare-study", var studyDirectory, var studyBlocks, var studyWorkers, var studySeed])
                return Omega.OmegaStudyPlan.Prepare(studyDirectory, int.Parse(studyBlocks), int.Parse(studyWorkers), int.Parse(studySeed));
            if (args is ["--omega-allocation-study", var allocationWeights, var allocationPairs, var allocationWorkers, var allocationSeed])
                return Omega.OmegaAllocationStudy.Run(allocationWeights, int.Parse(allocationPairs), int.Parse(allocationWorkers), int.Parse(allocationSeed));
            if (args is ["--omega-audit-report", var auditReport])
                return Omega.OmegaEvaluationProtocol.AuditReport(auditReport);
            if (args is ["--omega-collect-replay", var replayGames, var replayWorkers, var replaySeed])
                return Omega.OmegaTrainingPipeline.CollectReplayFixture(
                    int.Parse(replayGames), int.Parse(replayWorkers), int.Parse(replaySeed));
            if (args is ["--omega-promote", var candidateManifest, var evaluationReport])
                return Omega.OmegaModelRegistry.Promote(candidateManifest, evaluationReport);
            if (args.Length is >= 1 and <= 7 && args[0] == "--omega-baseline")
                return Omega.OmegaResearchRun.Run(args.ElementAtOrDefault(1) ?? "all",
                    args.Length > 2 ? int.Parse(args[2]) : 32, args.Length > 3 ? int.Parse(args[3]) : 0,
                    args.Length > 4 ? int.Parse(args[4]) : Math.Clamp(Environment.ProcessorCount, 1, 12),
                    args.Length > 5 ? int.Parse(args[5]) : 20261128, args.ElementAtOrDefault(6));
            if (args is ["--omega-transfer", var transferPanel, var candidateWeights, var referenceWeights])
                return Omega.OmegaTransferStudy.Run(transferPanel, candidateWeights, referenceWeights);
            if (args.Length is 7 or 8 && args[0] == "--omega-population")
                return Omega.OmegaPopulationStudy.Run(Path.GetFullPath(args[1]), int.Parse(args[2]), int.Parse(args[3]),
                    int.Parse(args[4]), int.Parse(args[5]), int.Parse(args[6]), args.Length == 8 ? int.Parse(args[7]) : 25);
            if (args is ["--verify-phase0-rules"])
                return Phase0RuleVerifier.Run();
            if (args is ["--self-test"])
            {
                SelfTest.Run();
                return 0;
            }
            if (args is ["--puzzle-test"])
            {
                TacticalBenchmarkSuite.RunAndRequireAll(verbose: true);
                return 0;
            }
            if (args.Length >= 1 && args[0] == "--puzzle-omega")
            {
                string gameRoot = Stage1SelfTest.FindGameRoot();
                var pool = Omega.OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot).LoadPool(gameRoot);
                var enc = new Omega.OmegaEncoder(pool);
                string workDir = Path.Combine(gameRoot, ".omega-work");
                Directory.CreateDirectory(workDir);
                string astBank = Path.Combine(workDir, "sv2_01_ast_bank.json");
                enc.SaveAstBankJson(astBank);
                Omega.IOmegaInferencer inf;
                if (args.Length > 3 || args.Length == 3 && args[2] != "--require-all")
                    throw new ArgumentException("Use --puzzle-omega [weights.rnet [--require-all]].");
                if (args.Length >= 2)
                {
                    if (!File.Exists(args[1])) throw new FileNotFoundException("Puzzle model weights not found.", args[1]);
                    inf = new Omega.NativeSimdInferencer(args[1]);
                }
                else
                {
                    var (checkpoint, weightsPath) = Omega.OmegaModelRegistry.Resolve(gameRoot);
                    inf = Omega.ManagedCudaInferencer.CreateBestAvailable(
                        Directory.GetParent(gameRoot)!.FullName, astBank,
                        checkpoint, weightsPath,
                        enc.NumCards, preferCuda: true, encoder: enc);
                }
                using (inf)
                {
                    var res = TacticalBenchmarkSuite.EvaluateAll(pool,
                        (rt, d) => new Omega.GumbelSearchPilot(rt, enc, inf, d, simulationBudget: 16, enableExactLethalVerifier: true),
                        verbose: true);
                    Console.WriteLine($"[Omega Puzzle Result] {res.Count(x => x.Passed)}/{res.Count}");
                    var review = TacticalBenchmarkSuite.Review(res, Omega.OmegaResearchRun.HashFile(astBank));
                    Omega.OmegaResearchRun.WriteJson(Path.Combine(workDir, "tactical-review.json"), review);
                    var gate = args.Length == 3
                        ? Omega.OmegaEvaluationProtocol.TacticsGate(res.Count(x => x.Passed), res.Count)
                        : Omega.OmegaEvaluationProtocol.TacticsGate(review);
                    Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(gate, SearchSettings.JsonOptions));
                    return gate.Passed ? 0 : 1;
                }
            }
            if (args is ["--verify-phase0-rules"]) return Phase0RuleVerifier.Run();
            if (args is ["--verify-phase1-gates"]) return Phase1GateVerifier.Run();
            if (args.Length > 0 && args[0].StartsWith("--v10-", StringComparison.Ordinal)) return V10.V10Live.Run(args);
            if (args is ["--v9-solver-selftest"]) return V9.V9SolverSelfTest.Run();
            if (args is ["--v9-contract-test"]) return V9.V9ContractTest.Run();
            if (args.Length >= 1 && args[0] == "--v9-export-rules") return V9.V9WaveServer.RunExportRules(args);
            if (args.Length >= 1 && args[0] == "--v9-wave") return V9.V9WaveServer.RunWave(args);
            if (args is ["--omega-specialty-acceptance", var specialtyModel, var specialtyBank, var specialtyReport, var specialtyBudget])
                return OmegaSpecialtyAcceptance.Run(specialtyModel, specialtyBank, specialtyReport, int.Parse(specialtyBudget));
            if (args is ["--omega-specialty-acceptance", var terminalModel, var terminalBank, var terminalReport, var terminalBudget, "--terminal-search"])
                return OmegaSpecialtyAcceptance.Run(terminalModel, terminalBank, terminalReport, int.Parse(terminalBudget), terminalSearch: true);
            if (args is ["--omega-specialty-acceptance", var historyModel, var historyBank, var historyReport, var historyBudget, "--history-search"])
                return OmegaSpecialtyAcceptance.Run(historyModel, historyBank, historyReport, int.Parse(historyBudget), terminalSearch: true, historySearch: true);
            if (args.Length == 2 && args[0] == "--rnet-load-probe") return RnetLoadProbe.Run(args[1]);
            if (args is ["--stage3-test"])
            {
                Stage3SelfTest.Run(verbose: true);
                return 0;
            }
            if (args.Length >= 3 && args[0] == "--omega-import-replays")
            {
                string gameRoot = Stage1SelfTest.FindGameRoot();
                bool winnerOnly = args.Length < 4 || args[3] != "0";
                return Omega.OmegaReplayImporter.ImportDirectory(gameRoot, args[1], args[2], winnerOnly);
            }
            if (args.Length >= 3 && args[0] == "--omega-duel")
            {
                string rnetA = args[1];
                string rnetB = args[2];
                int blocks = args.Length >= 4 && int.TryParse(args[3], out int b) ? b : 32;
                int sims = args.Length >= 5 && int.TryParse(args[4], out int s) ? s : 0;
                int workers = args.Length >= 6 && int.TryParse(args[5], out int w) ? w : 16;
                return Omega.OmegaTrainingPipeline.RunQuickHeadToHeadEval(rnetA, rnetB, blocks, sims, workers);
            }
            if (args.Length >= 2 && args[0] == "--omega-quick-eval")
            {
                string rnetPath = args[1];
                int blocks = args.Length >= 3 && int.TryParse(args[2], out int b) ? b : 32;
                int workers = args.Length >= 4 && int.TryParse(args[3], out int w) ? w : 6;
                string outJson = args.Length >= 5 ? args[4] : null;
                return Omega.OmegaTrainingPipeline.RunQuickVsLegacyEval(rnetPath, blocks, workers, outJson);
            }
            if (args.Length >= 3 && args[0] == "--omega-bo10")
            {
                string rnetA = args[1];
                string rnetB = args[2];
                int sims = args.Length >= 4 && int.TryParse(args[3], out int s) ? s : 0;
                int workers = args.Length >= 5 && int.TryParse(args[4], out int w) ? w : 4;
                string outJson = args.Length >= 6 ? args[5] : null;
                return Omega.OmegaTrainingPipeline.RunBo10Benchmarks(rnetA, rnetB, sims, workers, outJson);
            }
            if (args.Length >= 5 && args[0] == "--omega-matchup-audit")
            {
                string rnetA = args[1];
                string rnetB = args[2];
                string deckA = args[3];
                string deckB = args[4];
                int games = args.Length >= 6 && int.TryParse(args[5], out int g) ? g : 20;
                int sims = args.Length >= 7 && int.TryParse(args[6], out int s) ? s : 0;
                int workers = args.Length >= 8 && int.TryParse(args[7], out int w) ? w : 8;
                string outJson = args.Length >= 9 ? args[8] : null;
                return Omega.OmegaTrainingPipeline.RunMatchupAudit(rnetA, rnetB, deckA, deckB, games, sims, workers, outJson);
            }
            if (args.Length >= 2 && args[0] == "--omega-dummy-bench")
            {
                string rnet = args[1];
                int gamesPerPair = args.Length >= 3 && int.TryParse(args[2], out int g) ? g : 8;
                int sims = args.Length >= 4 && int.TryParse(args[3], out int s) ? s : 0;
                int workers = args.Length >= 5 && int.TryParse(args[4], out int w) ? w : 8;
                string outJson = args.Length >= 6 ? args[5] : null;
                return Omega.ArchetypeDummyEngine.RunDummyBench(rnet, gamesPerPair, sims, workers, outJson);
            }
            if (args.Length >= 2 && args[0] == "--omega-branching-probe")
            {
                string rnet = args[1];
                int maxTurns = args.Length >= 3 && int.TryParse(args[2], out int mt) ? mt : 8;
                int nodeCap = args.Length >= 4 && int.TryParse(args[3], out int nc) ? nc : 5000;
                string outJson = args.Length >= 5 ? args[4] : null;
                return Omega.BranchingFactorProbe.Run(rnet, maxTurns, nodeCap, outJson);
            }
            if (args.Length >= 2 && args[0] == "--go-explore-diag")
            {
                string rnet = args[1];
                int gamesPerMatchup = args.Length >= 3 && int.TryParse(args[2], out int gm) ? gm : 32;
                int workers = args.Length >= 4 && int.TryParse(args[3], out int w) ? w : 8;
                string outJson = args.Length >= 5 ? args[4] : null;
                return Omega.GoExploreMidgameDiag.Run(rnet, gamesPerMatchup, workers, outJson);
            }
            if (args.Length >= 2 && args[0] == "--v7-stitch-exp")
            {
                string rnet = args[1];
                int trainGames = args.Length >= 3 && int.TryParse(args[2], out int tg) ? tg : 120;
                int evalRoots = args.Length >= 4 && int.TryParse(args[3], out int er) ? er : 48;
                int workers = args.Length >= 5 && int.TryParse(args[4], out int w) ? w : 10;
                string outJson = args.Length >= 6 ? args[5] : null;
                return Omega.V7GoalStitchExperiment.Run(rnet, trainGames, evalRoots, workers, outJson);
            }
            if (args.Length >= 2 && args[0] == "--mine-worldlines")
            {
                string rnet = args[1];
                int numRoots = args.Length >= 3 && int.TryParse(args[2], out int nr) ? nr : 64;
                int beamWidth = args.Length >= 4 && int.TryParse(args[3], out int bw) ? bw : 8;
                int horizonTurns = args.Length >= 5 && int.TryParse(args[4], out int ht) ? ht : 10;
                string outOtraj = args.Length >= 6 ? args[5] : null;
                int workers = args.Length >= 7 && int.TryParse(args[6], out int mw) ? mw : 8;
                int seedOffset = args.Length >= 8 && int.TryParse(args[7], out int so) ? so : 0;
                int oppBeam = args.Length >= 9 && int.TryParse(args[8], out int ob) ? ob : 3;
                return Omega.WorldlineMiner.Run(rnet, numRoots, beamWidth, horizonTurns, outOtraj, workers, seedOffset, oppBeam);
            }
            if (args.Length >= 2 && args[0] == "--omega-deck-bench")
            {
                string rnetChallenger = args[1];
                string defenderSpec = args.Length >= 3 ? args[2] : "legacy";
                string benchDeckPath = args.Length >= 4 ? args[3] : null;
                int gamesPerDeck = args.Length >= 5 && int.TryParse(args[4], out int g) ? g : 32;
                int sims = args.Length >= 6 && int.TryParse(args[5], out int s) ? s : 0;
                int workers = args.Length >= 7 && int.TryParse(args[6], out int w) ? w : 8;
                string outJson = args.Length >= 8 ? args[7] : null;
                return Omega.OmegaTrainingPipeline.RunDeckBenchmarkCli(
                    rnetChallenger, defenderSpec, benchDeckPath, gamesPerDeck, sims, workers, outJson);
            }
            if (args.Length >= 3 && args[0] == "--omega-adapt-all-pools")
            {
                string ckptPath = Path.GetFullPath(args[1]);
                string outDir = Path.GetFullPath(args[2]);
                Directory.CreateDirectory(outDir);
                string gameRoot = Stage1SelfTest.FindGameRoot();
                string repoRoot = Directory.GetParent(gameRoot)!.FullName;
                string dataRoot = Path.Combine(gameRoot, "data");
                string baseRnet = Path.ChangeExtension(ckptPath, ".rnet");
                var catalog = ShadowverseFan.KernelV3.Packs.GlobalCatalog.LoadAll(dataRoot);
                foreach (var (cfg, _) in ShadowverseFan.KernelV3.Packs.PoolConfigLoader.LoadAllPoolsWithPaths(dataRoot))
                {
                    var built = ShadowverseFan.KernelV3.Packs.CardPoolBuilder.Build(cfg, catalog.Packs);
                    if (!built.Ok) continue;
                    var enc = new Omega.OmegaEncoder(built.Pool);
                    string sig = Omega.ManagedCudaInferencer.ComputePoolSignature(enc, null, enc.NumCards);
                    string astPath = Path.Combine(outDir, $"adapted_{sig}_ast.json");
                    enc.SaveAstBankJson(astPath);
                    string outCkpt = Path.Combine(outDir, $"adapted_{sig}.pt");
                    string outRnet = Path.Combine(outDir, $"adapted_{sig}.rnet");
                    Console.WriteLine($"[AdaptAll] Pool={cfg.PoolId} cards={enc.NumCards} sig={sig} -> {outRnet}");
                    Stage3SelfTest.RunPython([
                        Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py"),
                        "--mode", "adapt",
                        "--ast-bank", astPath,
                        "--ckpt", ckptPath,
                        "--out-ckpt", outCkpt,
                        "--rnet", outRnet
                    ]);
                }
                return 0;
            }
            if (args.Length >= 1 && args[0] == "--omega-league")
            {
                string gameRoot = Stage1SelfTest.FindGameRoot();
                string repoRoot = Directory.GetParent(gameRoot)!.FullName;
                string modelsDir = Path.Combine(repoRoot, "tools", "decksearch", "models");
                int gamesPerPair = args.Length >= 2 && int.TryParse(args[1], out int gp) ? gp : 50;
                int sims = args.Length >= 3 && int.TryParse(args[2], out int s) ? s : 32;
                int depth = args.Length >= 4 && int.TryParse(args[3], out int d) ? d : 32;
                int workers = args.Length >= 5 && int.TryParse(args[4], out int w) ? w : 16;
                string outDir = args.Length >= 6 ? args[5] : Path.Combine(gameRoot, "build", "replays", "league");
                return Omega.OmegaLadderLeague.Run(
                    gameRoot,
                    Path.Combine(modelsDir, "sv2_01_omega.pt"),
                    Path.Combine(modelsDir, "sv2_01_omega.rnet"),
                    Path.Combine(modelsDir, "sv2_01_ast_bank.json"),
                    outDir, gamesPerPair, sims, depth, workers);
            }
            if (args is ["--train-omega"])
            {
                Omega.OmegaTrainingPipeline.RunFullCurriculum(verbose: true);
                return 0;
            }
            if (args.Length is 1 or 2 && args[0] == "--refine-v6")
            {
                Omega.OmegaTrainingPipeline.RunCleanStage5Refinement(args.ElementAtOrDefault(1), verbose: true);
                return 0;
            }
            if (args.Length >= 1 && args[0] == "--verify-and-meta")
            {
                int gens = args.Length >= 2 && int.TryParse(args[1], out int g) ? g : 6;
                Omega.OmegaTrainingPipeline.VerifySavedModelAndRunMeta(gens);
                return 0;
            }
            if (args.Length >= 1 && args[0] == "--run-sv2-01-meta")
            {
                int gens = args.Length >= 2 && int.TryParse(args[1], out int g) ? g : 6;
                Omega.OmegaEcologyLab.RunLegendsRiseTabulaRasa(metaGenerations: gens, verbose: true);
                return 0;
            }
            if (args.Length is < 1 or > 2 || args[0] is "-h" or "--help")
            {
                Console.Error.WriteLine("用法：DeckSearch <配置.json> [结果.json]");
                Console.Error.WriteLine("自测：DeckSearch --self-test | --stage3-test | --puzzle-test | --puzzle-omega");
                Console.Error.WriteLine("训练：DeckSearch --train-omega | --refine-v6 | --verify-and-meta [代数]");
                Console.Error.WriteLine("研究：DeckSearch --omega-baseline [条件|all] [区块数] [首区块] [workers] [种子] [RNET]");
                Console.Error.WriteLine("泛化：DeckSearch --omega-transfer <面板.json> <候选.rnet> <参照.rnet>");
                Console.Error.WriteLine("种群：DeckSearch --omega-population <RNET> <轮数> <重复数> <workers> <种子> <每格对子数> [人数]");
                Console.Error.WriteLine("演化：DeckSearch --run-sv2-01-meta [代数]");
                Console.Error.WriteLine("实验台：DeckSearch --web [端口]");
                return args.Length == 1 ? 0 : 2;
            }
            string configPath = Path.GetFullPath(args[0]);
            string folder = Path.GetDirectoryName(configPath)!;
            var settings = JsonSerializer.Deserialize<SearchSettings>(File.ReadAllText(configPath), SearchSettings.JsonOptions)
                ?? throw new ArgumentException("配置不能为空。");
            settings.Validate();
            string output = args.Length == 2 ? Path.GetFullPath(args[1])
                : Path.Combine(folder, Path.GetFileNameWithoutExtension(configPath) + ".result.json");
            if (string.Equals(configPath, output, OperatingSystem.IsWindows()
                    ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal))
                throw new ArgumentException("结果文件应与配置文件使用不同路径。");

            using var cancellation = new CancellationTokenSource();
            Console.CancelKeyPress += (_, ev) => { ev.Cancel = true; cancellation.Cancel(); };
            var started = System.Diagnostics.Stopwatch.StartNew();
            string destination = Path.GetDirectoryName(output)!;
            Directory.CreateDirectory(destination);
            string pending = Path.Combine(destination, $".tmp-decksearch-{Guid.NewGuid():N}");
            string rootDir = Stage1SelfTest.FindGameRoot();

            if (settings.ShouldUseOmega(rootDir))
            {
                Omega.OmegaMetaReport omegaReport;
                try
                {
                    var (omega, compat) = Omega.OmegaEcologyLab.RunFromCli(
                        rootDir, folder, settings, Console.Error.WriteLine, cancellation.Token);
                    omegaReport = omega;
                    using (var resultFile = File.Open(pending, FileMode.CreateNew, FileAccess.Write))
                        JsonSerializer.Serialize(resultFile, compat, SearchSettings.JsonOptions);
                    File.Move(pending, output, overwrite: true);
                }
                finally { File.Delete(pending); }

                Console.WriteLine($"[Reshadow-Omega] 对局 {omegaReport.TotalGamesPlayed} 局，耗时 {started.Elapsed.TotalSeconds:F1} 秒。报告 {output}");
                foreach (var profile in settings.Ais)
                {
                    var best = omegaReport.RankedArchetypes.FirstOrDefault(x =>
                            x.Id.StartsWith(profile.Id + "·", StringComparison.OrdinalIgnoreCase)
                            || string.Equals(x.Id, profile.Id, StringComparison.OrdinalIgnoreCase))
                        ?? omegaReport.RankedArchetypes.FirstOrDefault(x =>
                            string.Equals(x.Clan, profile.LeaderClan, StringComparison.OrdinalIgnoreCase));
                    Console.WriteLine(best == null
                        ? $"{profile.Id} 没有入围构筑"
                        : $"{profile.Id} 代表流派 {best.Id} 环境胜率 {best.ExpectedMetaWinRate:P1}，稳态占比 {best.MetaShare:P1}");
                }
                return omegaReport.InvalidPairs == 0 ? 0 : 1;
            }

            SearchReport report;
            try
            {
                using (var resultFile = File.Open(pending, FileMode.CreateNew, FileAccess.Write))
                {
                    var search = new Tournament(settings, () => settings.LoadPool(folder));
                    report = search.Run(Console.Error.WriteLine, cancellation.Token);
                    JsonSerializer.Serialize(resultFile, report, SearchSettings.JsonOptions);
                }
                File.Move(pending, output, overwrite: true);
            }
            finally { File.Delete(pending); }
            Console.WriteLine($"对局 {report.GamesPlayed} 局，耗时 {started.Elapsed.TotalSeconds:F1} 秒。报告 {output}");
            foreach (var profile in settings.Ais)
            {
                var best = report.Finalists.FirstOrDefault(x => x.Ai == profile.Id && x.Result.InvalidPairs == 0);
                Console.WriteLine(best == null
                    ? $"{profile.Id} 没有通过完整复验的构筑"
                    : $"{profile.Id} 最佳复验得分 {best.Result.Score:P1}，{best.Result.ValidPairs * 2} 局");
            }
            return settings.Ais.All(ai => report.Finalists.Any(x => x.Ai == ai.Id && x.Result.InvalidPairs == 0)) ? 0 : 1;
        }
        catch (OperationCanceledException)
        {
            Console.Error.WriteLine("已取消搜索。");
            return 130;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine(Environment.GetEnvironmentVariable("OMEGA_DEBUG_STACKS") == "1" ? ex.ToString() : ex.Message);
            return 2;
        }
    }
}
