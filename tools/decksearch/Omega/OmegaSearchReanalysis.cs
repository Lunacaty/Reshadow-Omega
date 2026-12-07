using System.Diagnostics;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.Omega;

internal static class OmegaSearchReanalysis
{
    private sealed record TeacherRow(long Episode, long Lineage, float Value, TrajectoryStepRecord Step);

    public static int Collect(CardPoolRuntime pool, string rnet, string roster, string prefixPool, string output,
        int limit, int simulations, int seed, int workers, float temperature = 1f,
        string cudaAst = null, string cudaCheckpoint = null)
    {
        if (limit is < 1 or > OmegaClosePrefixes.Capacity || simulations is < 4 or > 256 || workers < 1 || workers > (cudaAst != null ? 128 : 64))
            throw new ArgumentOutOfRangeException(nameof(limit), "Reanalysis requires valid root, simulation and worker budgets.");
        if (!float.IsFinite(temperature) || temperature <= 0f)
            throw new ArgumentOutOfRangeException(nameof(temperature));
        var (decks, heldOut) = OnPolicyTrajectorySerializer.LoadTrainDecksFromRoster(roster, pool);
        var view = pool.ToCardPoolView();
        var encoder = new OmegaEncoder(pool);
        string engineHash = OmegaResearchRun.HashFile(typeof(OmegaSearchReanalysis).Assembly.Location);
        string rosterHash = OmegaEvidence.Fingerprint(decks.Select(OmegaEvidence.DeckKey).ToArray());
        string prefixHash = OmegaResearchRun.HashFile(prefixPool);
        var prefixes = OmegaClosePrefixes.Load(prefixPool, engineHash, rosterHash)
            .DistinctBy(prefix => (prefix.Lineage, prefix.StateHash)).ToArray();
        new Random(seed).Shuffle(prefixes.AsSpan());
        var selected = prefixes.GroupBy(prefix => prefix.Lineage)
            .SelectMany(group => group.Select((prefix, i) => (Prefix: prefix, WithinLineage: i)))
            .OrderBy(item => item.WithinLineage).Take(limit).Select(item => item.Prefix).ToArray();

        int[] heldOutIndices = heldOut.Select(id => encoder.CardIdToIndex[id]).Order().ToArray();
        using IOmegaInferencer inferencer = (cudaAst != null || cudaCheckpoint != null)
            ? ManagedCudaInferencer.CreateOnPolicy(Stage1SelfTest.FindGameRoot(), cudaAst, cudaCheckpoint, rnet, heldOutIndices)
            : new NativeSimdInferencer(rnet, heldOutIndices);
        var results = new TeacherRow[selected.Length];
        var resolvedDecks = decks.Select(d => DeckRuleResolver.ResolveAndValidate(d, view)).ToArray();
        var rosterBelief = decks.Length > 0
            ? new OpponentRosterBelief(decks.Select((d, idx) => new Candidate(null, d, null, $"train-{idx}")))
            : null;
        object createStateLock = new();
        int skippedBadPrefixes = 0;
        var watch = Stopwatch.StartNew();
        // 262.md P1-4 & P2-4 + 265.md §3.2.6：按 (Lineage, MatchSeed, FirstPlayer) 单局三元组隔离粒子滤波器，防止同块 4 局串局污染信念
        var lineageGroups = selected
            .Select((prefix, idx) => (Prefix: prefix, Index: idx))
            .GroupBy(item => (item.Prefix.Lineage, item.Prefix.MatchSeed, item.Prefix.FirstPlayer))
            .Select(group => group.OrderBy(item => item.Prefix.Events?.Length ?? 0).ToArray())
            .ToArray();
        Parallel.ForEachAsync(lineageGroups,
            new ParallelOptions { MaxDegreeOfParallelism = workers }, async (group, _) =>
        {
            var pilotsByActor = new OmegaHistoryPilot[2];
            MatchRunner sharedRunner = null;
            PublicHandTracker[] sharedTrackers = null;
            ClosePrefix lastPrefix = null;
            for (int gi = 0; gi < group.Length; gi++)
            {
                var (prefix, i) = group[gi];
                MatchRunner runner;
                PublicHandTracker[] trackers;
                // 267.md P1-2：优先在同一 (Lineage, MatchSeed, FirstPlayer) 分组内增量推进已有 runner/trackers，真正激活增量粒子过滤
                if (sharedRunner != null && OmegaClosePrefixes.TryAdvance(sharedRunner, sharedTrackers, lastPrefix, prefix))
                {
                    runner = sharedRunner;
                    trackers = sharedTrackers;
                    lastPrefix = prefix;
                }
                else
                {
                    try
                    {
                        (runner, trackers) = OmegaClosePrefixes.Restore(pool, view, decks, prefix, createStateLock, resolvedDecks);
                        sharedRunner = runner;
                        sharedTrackers = trackers;
                        lastPrefix = prefix;
                    }
                    catch (Exception)
                    {
                        sharedRunner = null;
                        sharedTrackers = null;
                        lastPrefix = null;
                        Interlocked.Increment(ref skippedBadPrefixes);
                        continue;
                    }
                }
                if (runner.State.TurnNumber is < 3 or > 12 || OmegaTrainingPipeline.CaptureContainsExcludedCard(runner.State, heldOut))
                    continue;
                var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                if (actions.Count < 2)
                    continue;
                int actor = runner.ActivePlayer;
                pilotsByActor[actor] ??= new OmegaHistoryPilot(encoder, inferencer, simulationBudget: simulations,
                    leafBatchSize: 8, maxSearchDepth: 8, useGumbelNoise: true, maxSearchTurns: 1,
                    opponentRoster: rosterBelief, particleNullFallbackProb: 0.0,
                    maskedZeroShotCardIds: heldOut, pool: pool, exactLethalNodeLimit: 128);
                var pilot = pilotsByActor[actor];
                await pilot.ChooseActionIndexAsync(runner, actions, Seeds.Combine(seed, i + 1), trackers[actor]).ConfigureAwait(false);
                if (pilot.LastSimulationsSucceeded < Math.Min(simulations, 2))
                    continue;
                var obs = OmegaActionAudit.MergeActionPages(pilot.LastRootPages);
                var target = OmegaHistoryPilot.SoftmaxLogits(pilot.LastRootSearchLogits, actions.Count, temperature);
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(runner.State, actor, encoder, obs);
                var wdl = pilot.LastSearchWdl;
                var step = new TrajectoryStepRecord(actor, runner.State.TurnNumber, runner.State.Players[actor].Leader.Life / 20f,
                    runner.State.Players[1 - actor].Leader.Life / 20f, 0, obs, target, bag, slots,
                    Source: LabelSource.Search, RootBudget: simulations, SearchWdl: wdl);
                results[i] = new((long)i + 1, prefix.Lineage, wdl.Win + .5f * wdl.Draw, step);
            }
        }).GetAwaiter().GetResult();

        watch.Stop();
        var completed = results.Where(row => row != null).ToArray();
        double elapsedSec = Math.Max(1e-6, watch.Elapsed.TotalSeconds);
        double effectiveSimulationsPerSec = (completed.Length * (double)simulations) / elapsedSec;
        Console.WriteLine($"[reanalyze] valid={completed.Length}/{selected.Length} budget={simulations} effSimsPerSec={effectiveSimulationsPerSec:F1} teacher={inferencer.WeightFingerprint}");
        if (completed.Length == 0)
            return 3;
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(output))!);
        string temporary = output + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            using (var rawStream = File.Create(temporary))
            using (var stream = new BufferedStream(rawStream, 1 << 20))
            using (var writer = new BinaryWriter(stream))
                foreach (var row in completed)
                    TrajectorySerializer.AppendMatchSteps(writer, [row.Step], winner: -1, encoder.NumCards,
                        episodeId: row.Episode, allowTruncated: true);
            File.Move(temporary, output, overwrite: true);
        }
        finally
        {
            if (File.Exists(temporary)) File.Delete(temporary);
        }
        OmegaResearchRun.WriteJson(output + ".reanalyze.json", new
        {
            protocol = "omega-search-reanalysis-v2", trajectorySha256 = OmegaResearchRun.HashFile(output),
            teacherFingerprint = OmegaResearchRun.HashFile(rnet), backend = inferencer.BackendName,
            prefixHash, engineHash, rosterHash, seed, simulations, samplingTemperature = temperature,
            selected = selected.Length,
            elapsedSeconds = Math.Round(elapsedSec, 4),
            effectiveSimulationsPerSec = Math.Round(effectiveSimulationsPerSec, 2),
            roots = completed.Select(row => new { row.Episode, row.Lineage, row.Value }),
        });
        return 0;
    }
}
