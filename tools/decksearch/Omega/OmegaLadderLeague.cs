using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// 14 套真实天梯卡组全循环联赛：
/// 使用 Omega V5 模型（双 32 配置：N=32 模拟 + depthLimit=32）跑完两两对阵，
/// 每局自动落盘标准 .replay.json 回放文件（支持游戏内直接播放/单步/接管），
/// 并输出 14×14 胜率矩阵与总胜率排行榜。
/// </summary>
internal static class OmegaLadderLeague
{
    public static int Run(
        string gameRoot,
        string ckptPath,
        string rnetPath,
        string astBankPath,
        string outDir,
        int gamesPerPair = 50,
        int sims = 32,
        int depth = 32,
        int workers = 16,
        int baseSeed = 20261207)
    {
        var sw = Stopwatch.StartNew();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        var masterPool = settings.LoadPool(gameRoot);
        var masterView = masterPool.ToCardPoolView();
        var encoder = new OmegaEncoder(masterPool);

        var decks = OmegaTrainingPipeline.LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);
        if (decks.Count < 2)
            throw new InvalidOperationException($"在 decks/ladder-sv2-01 中仅找到 {decks.Count} 套卡组，无法开赛。");

        int n = decks.Count;
        int totalPairs = n * (n - 1) / 2;
        int totalGames = totalPairs * gamesPerPair;
        int effectiveWorkers = Math.Clamp(workers, 1, 32);

        Directory.CreateDirectory(outDir);
        string replayDir = Path.Combine(outDir, "replays");
        Directory.CreateDirectory(replayDir);

        Console.WriteLine($"[League] 载入 {n} 套真实天梯构筑，共 {totalPairs} 组对阵 × {gamesPerPair} 局/组 = {totalGames} 局");
        Console.WriteLine($"[League] 配置：sims={sims}, depthLimit={depth}, workers={effectiveWorkers}, outDir={outDir}");

        // 并发加载每线程独立 CardPoolRuntime
        var workerPools = new CardPoolRuntime[effectiveWorkers];
        Parallel.For(0, effectiveWorkers, i => workerPools[i] = settings.LoadPool(gameRoot));

        using var inferencer = ManagedCudaInferencer.CreateBestAvailable(
            repoRoot, astBankPath, ckptPath, rnetPath, encoder.NumCards, preferCuda: true, encoder: encoder);
        Console.WriteLine($"[League] 推理后端：{inferencer.BackendName}");

        // 读取真实卡组名（用于优先排期，不改动既有回放文件名以 100% 兼容断点续跑）
        string ladderDir = Path.Combine(gameRoot, "decks", "ladder-sv2-01");
        var realNames = new string[n];
        if (Directory.Exists(ladderDir))
        {
            var dfiles = Directory.GetFiles(ladderDir, "*.deck.json")
                .Where(f => !Path.GetFileName(f).StartsWith("official", StringComparison.OrdinalIgnoreCase))
                .OrderBy(f => f, StringComparer.OrdinalIgnoreCase)
                .ToArray();
            for (int k = 0; k < Math.Min(n, dfiles.Length); k++)
            {
                try
                {
                    using var dj = JsonDocument.Parse(File.ReadAllText(dfiles[k]));
                    realNames[k] = dj.RootElement.TryGetProperty("name", out var nm) ? nm.GetString() ?? decks[k].Deck.Name : decks[k].Deck.Name;
                }
                catch { realNames[k] = decks[k].Deck.Name; }
            }
        }
        // 按指定顺序逐一打完四大主流的全部对局：
        // 0=虫妖全对局 → 1=混土增幅法剩余全对局 → 2=造物鱼剩余全对局 → 3=中速皇剩余全对局 → 4=其余对阵
        string[] priorityOrder = ["虫妖", "混土增幅法", "造物鱼", "中速皇"];
        int PriorityOf(string name)
        {
            for (int p = 0; p < priorityOrder.Length; p++)
                if (string.Equals(name, priorityOrder[p], StringComparison.OrdinalIgnoreCase)) return p;
            return priorityOrder.Length;
        }

        var jobs = new List<(int Tier, int I, int J, int GameIdx, int Seed, int FirstPlayer, string ReplayPath)>(totalGames);
        for (int i = 0; i < n; i++)
        {
            for (int j = i + 1; j < n; j++)
            {
                string safeI = Sanitize(decks[i].Deck.Name);
                string safeJ = Sanitize(decks[j].Deck.Name);
                int tier = Math.Min(PriorityOf(realNames[i] ?? ""), PriorityOf(realNames[j] ?? ""));
                for (int g = 0; g < gamesPerPair; g++)
                {
                    int first = g % 2; // 严格交替先后手
                    int seed = Seeds.Combine(baseSeed, i * 100000 + j * 1000 + g);
                    string rpath = Path.Combine(replayDir, $"L_{i:D2}_{safeI}_vs_{j:D2}_{safeJ}_g{g + 1:D2}.replay.json");
                    jobs.Add((tier, i, j, g, seed, first, rpath));
                }
            }
        }
        jobs.Sort((a, b) =>
        {
            int c = a.Tier.CompareTo(b.Tier);
            if (c != 0) return c;
            c = a.I.CompareTo(b.I);
            if (c != 0) return c;
            c = a.J.CompareTo(b.J);
            return c != 0 ? c : a.GameIdx.CompareTo(b.GameIdx);
        });

        // 统计矩阵：wins[i, j] 表示 i 对阵 j 的胜场（平局各计 0.5），played[i, j] 为总场数
        var wins = new double[n, n];
        var played = new int[n, n];
        object statLock = new();
        int completed = 0;
        int resumed = 0;

        var queue = new ConcurrentQueue<(int Tier, int I, int J, int GameIdx, int Seed, int FirstPlayer, string ReplayPath)>(jobs);
        var tasks = new Task[effectiveWorkers];

        for (int w = 0; w < effectiveWorkers; w++)
        {
            int workerId = w;
            tasks[w] = Task.Run(() =>
            {
                var pool = workerPools[workerId];
                var p0Agent = new OmegaHistoryPilot(encoder, inferencer,
                    simulationBudget: sims, leafBatchSize: 8, maxSearchDepth: depth, maxSearchTurns: 1,
                    enableEnemyResponse: true, useAutoregressiveChoice: false, pool: pool, exactLethalNodeLimit: 128);
                var p1Agent = new OmegaHistoryPilot(encoder, inferencer,
                    simulationBudget: sims, leafBatchSize: 8, maxSearchDepth: depth, maxSearchTurns: 1,
                    enableEnemyResponse: true, useAutoregressiveChoice: false, pool: pool, exactLethalNodeLimit: 128);

                while (queue.TryDequeue(out var job))
                {
                    int winner;
                    if (File.Exists(job.ReplayPath))
                    {
                        try
                        {
                            var existing = BattleReplayFile.Load(job.ReplayPath);
                            winner = existing.Winner;
                            Interlocked.Increment(ref resumed);
                        }
                        catch
                        {
                            winner = PlayAndSaveMatch(pool, decks[job.I].Deck, decks[job.J].Deck,
                                p0Agent, p1Agent, job.Seed, job.FirstPlayer, job.ReplayPath);
                        }
                    }
                    else
                    {
                        winner = PlayAndSaveMatch(pool, decks[job.I].Deck, decks[job.J].Deck,
                            p0Agent, p1Agent, job.Seed, job.FirstPlayer, job.ReplayPath);
                    }

                    lock (statLock)
                    {
                        played[job.I, job.J]++;
                        played[job.J, job.I]++;
                        if (winner == 0) wins[job.I, job.J] += 1.0;
                        else if (winner == 1) wins[job.J, job.I] += 1.0;
                        else { wins[job.I, job.J] += 0.5; wins[job.J, job.I] += 0.5; }
                    }

                    int done = Interlocked.Increment(ref completed);
                    if (done % 50 == 0 || done == totalGames)
                    {
                        double sec = Math.Max(0.1, sw.Elapsed.TotalSeconds);
                        int newlyPlayed = Math.Max(1, done - resumed);
                        double rate = newlyPlayed / sec;
                        double eta = (totalGames - done) / Math.Max(0.01, rate);
                        Console.WriteLine($"[League] 进度 {done}/{totalGames} ({100.0 * done / totalGames:F1}%) | 速率 {rate:F2} 局/秒 | 已用 {sec / 60:F1}m | 预计剩余 {eta / 60:F1}m");
                    }
                }
            });
        }

        Task.WaitAll(tasks);

        // 生成排行榜与 14×14 胜率矩阵
        WriteReports(outDir, decks, wins, played, gamesPerPair, sims, depth, sw.Elapsed.TotalSeconds);
        Console.WriteLine($"[League] 全部 {totalGames} 局完成！总耗时 {sw.Elapsed.TotalMinutes:F1} 分钟。报告已写入：{Path.Combine(outDir, "league_matrix.md")}");
        return 0;
    }

    private static int PlayAndSaveMatch(
        CardPoolRuntime pool,
        ConstructedDeck deck0,
        ConstructedDeck deck1,
        ITacticalAgent agent0,
        ITacticalAgent agent1,
        int seed,
        int firstPlayer,
        string replayPath)
    {
        var state = pool.CreateBattleState(seed);
        var runner = new MatchRunner(state, state.Schema) { AutoChoicePolicy = null };
        runner.StartWithConstructedDecks(pool, firstPlayer, deck0, deck1);

        var recorder = new BattleReplayRecorder();
        var tracker0 = new PublicHandTracker(0);
        var tracker1 = new PublicHandTracker(1);
        tracker0.RecordPreMulliganHand(state);
        tracker1.RecordPreMulliganHand(state);

        // 开局挂起选择（如有）
        DrainPending(runner, state, agent0, agent1, tracker0, tracker1, recorder);

        // 双方换牌
        if (runner.Phase == MatchPhase.Mulligan)
        {
            DoMulligan(runner, state, 0, agent0, recorder);
            DoMulligan(runner, state, 1, agent1, recorder);
            runner.ConfirmMulligan();
            recorder.RecordConfirmMulligan();
            tracker0.RecordPostMulliganHand(state);
            tracker1.RecordPostMulliganHand(state);
            DrainPending(runner, state, agent0, agent1, tracker0, tracker1, recorder);
        }

        int stepCounter = 0;
        const int maxSteps = 500;
        while (runner.Phase == MatchPhase.Playing && stepCounter < maxSteps)
        {
            DrainPending(runner, state, agent0, agent1, tracker0, tracker1, recorder);
            if (runner.Phase != MatchPhase.Playing) break;

            int active = state.ActivePlayer;
            int turn = state.PlayerTurnNumber(active);
            var tracker = active == 0 ? tracker0 : tracker1;
            var agent = active == 0 ? agent0 : agent1;
            tracker.Sync(state);

            var allLegal = runner.GetLegalActions();
            if (allLegal.Count == 0)
            {
                runner.EndTurn();
                recorder.RecordAction(active, turn, new PlayerAction { Kind = PlayerActionKind.EndTurn });
                stepCounter++;
                continue;
            }

            var smart = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
            var poolActions = smart.Count > 0 ? smart : allLegal;
            int stepSeed = Seeds.Combine(seed, ++stepCounter);
            int idx = agent.ChooseActionIndex(runner, poolActions, stepSeed, tracker);
            if (idx < 0 || idx >= poolActions.Count) idx = 0;

            var chosen = poolActions[idx];
            runner.Execute(chosen);
            recorder.RecordAction(active, turn, chosen, idx);
        }

        DrainPending(runner, state, agent0, agent1, tracker0, tracker1, recorder);

        int winner = runner.Winner();
        int turnCount = Math.Max(state.PlayerTurnNumber(0), state.PlayerTurnNumber(1));
        var file = recorder.Build(
            Path.GetFileNameWithoutExtension(replayPath),
            "league",
            pool.PoolId,
            seed,
            firstPlayer,
            deck0,
            deck1,
            deck0.Name,
            deck1.Name,
            winner,
            turnCount);
        BattleReplayFile.Save(replayPath, file);
        return winner;
    }

    private static void DoMulligan(MatchRunner runner, BattleState state, int p, ITacticalAgent agent, BattleReplayRecorder recorder)
    {
        var hand = state.Players[p].Hand;
        int[] idxs = agent.Mulligan(state, p) ?? Array.Empty<int>();
        var ret = idxs.Where(i => i >= 0 && i < hand.Count).Distinct().Select(i => hand[i]).ToList();
        if (ret.Count > 0) runner.Mulligan(p, ret);
        recorder.RecordMulligan(p, 0, ret.Select(e => e.EntityId));
    }

    private static void DrainPending(
        MatchRunner runner, BattleState state,
        ITacticalAgent agent0, ITacticalAgent agent1,
        PublicHandTracker tracker0, PublicHandTracker tracker1,
        BattleReplayRecorder recorder)
    {
        int guard = 0;
        while (runner.IsWaitingForInput && runner.PendingChoice != null && ++guard <= 200)
        {
            var pc = runner.PendingChoice;
            int p = pc.PlayerId;
            var agent = p == 0 ? agent0 : agent1;
            var tracker = p == 0 ? tracker0 : tracker1;
            tracker.Sync(state, midAbilityPending: true);

            int[] chosen = agent.AnswerPendingChoice(runner, pc, tracker);
            if (chosen == null || chosen.Length == 0)
            {
                var fb = FirstLegalChoicePolicy.Instance.Select(state, pc);
                chosen = fb is int[] arr ? arr : fb.ToArray();
            }
            int turn = state.PlayerTurnNumber(p);
            runner.SubmitChoice(pc.ChoiceId, chosen);
            recorder.RecordChoice(p, turn, chosen);
        }
    }

    private static void WriteReports(
        string outDir,
        List<Candidate> decks,
        double[,] wins,
        int[,] played,
        int gamesPerPair,
        int sims,
        int depth,
        double elapsedSec)
    {
        int n = decks.Count;
        var totals = new List<(int Idx, string Name, string Clan, double Wins, int Games, double Rate)>();
        for (int i = 0; i < n; i++)
        {
            double w = 0;
            int g = 0;
            for (int j = 0; j < n; j++)
            {
                if (i == j) continue;
                w += wins[i, j];
                g += played[i, j];
            }
            totals.Add((i, decks[i].Deck.Name, decks[i].Deck.LeaderClan, w, g, g > 0 ? w / g : 0.0));
        }
        var ranked = totals.OrderByDescending(x => x.Rate).ToList();

        var sb = new StringBuilder();
        sb.AppendLine("# 14 套真实天梯构筑 Omega V5 全循环联赛战报");
        sb.AppendLine();
        sb.AppendLine($"- **配置**：`Gumbel/HistoryTree N={sims}, depthLimit={depth}`，每组对阵 `{gamesPerPair}` 局（严格交替先后手），总耗时 `{elapsedSec / 60:F1}` 分钟。");
        sb.AppendLine();
        sb.AppendLine("## 一、总胜率排行榜");
        sb.AppendLine();
        sb.AppendLine("| 排名 | 卡组 | 职业 | 胜场 / 总场 | 总胜率 |");
        sb.AppendLine("| :---: | :--- | :---: | :---: | :---: |");
        for (int r = 0; r < ranked.Count; r++)
        {
            var x = ranked[r];
            sb.AppendLine($"| {r + 1} | {x.Name} | {x.Clan} | {x.Wins:F1} / {x.Games} | **{x.Rate:P1}** |");
        }

        sb.AppendLine();
        sb.AppendLine("## 二、14 × 14 对阵胜率矩阵（行卡组对阵列卡组的胜率）");
        sb.AppendLine();
        sb.Append("| 卡组 |");
        foreach (var col in ranked) sb.Append($" {col.Name} |");
        sb.AppendLine();
        sb.Append("| :--- |");
        foreach (var _ in ranked) sb.Append(" :---: |");
        sb.AppendLine();
        foreach (var row in ranked)
        {
            sb.Append($"| **{row.Name}** |");
            foreach (var col in ranked)
            {
                if (row.Idx == col.Idx) sb.Append(" — |");
                else
                {
                    int g = played[row.Idx, col.Idx];
                    double wr = g > 0 ? wins[row.Idx, col.Idx] / g : 0;
                    sb.Append($" {wr:P0} |");
                }
            }
            sb.AppendLine();
        }

        File.WriteAllText(Path.Combine(outDir, "league_matrix.md"), sb.ToString(), Encoding.UTF8);

        var summaryObj = new
        {
            gamesPerPair,
            sims,
            depth,
            elapsedSeconds = Math.Round(elapsedSec, 1),
            ranking = ranked.Select((x, idx) => new { rank = idx + 1, id = $"deck_{x.Idx:D2}", x.Name, x.Clan, x.Wins, x.Games, winRate = Math.Round(x.Rate, 4) }),
            matrix = ranked.ToDictionary(
                row => $"{row.Idx:D2}_{row.Name}",
                row => ranked.ToDictionary(
                    col => $"{col.Idx:D2}_{col.Name}",
                    col => row.Idx == col.Idx ? (double?)null : Math.Round(wins[row.Idx, col.Idx] / Math.Max(1, played[row.Idx, col.Idx]), 4)))
        };
        File.WriteAllText(Path.Combine(outDir, "league_summary.json"),
            JsonSerializer.Serialize(summaryObj, new JsonSerializerOptions { WriteIndented = true }), Encoding.UTF8);
    }

    private static string Sanitize(string s)
    {
        if (string.IsNullOrWhiteSpace(s)) return "deck";
        foreach (char c in Path.GetInvalidFileNameChars()) s = s.Replace(c, '_');
        return s.Replace(' ', '_');
    }
}
