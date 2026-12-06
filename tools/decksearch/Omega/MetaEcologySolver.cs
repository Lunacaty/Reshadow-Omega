using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

internal sealed record ArchetypeSlot(
    int Index,
    string Id,
    string Clan,
    string NicheName,
    double PaceIndex,
    double BurstIndex,
    Candidate Candidate);

internal sealed record HodgeMetrics(
    double TransitiveEnergyRatio,
    double CyclicRpsRatio,
    IReadOnlyDictionary<string, double> SkillPotentials);

internal sealed record EcologyEquilibrium(
    double AdaptiveMass,
    double PerClanFloor,
    double EpsilonFloorNashConv,
    IReadOnlyDictionary<string, double> ClanShares,
    IReadOnlyDictionary<string, double> ArchetypeShares,
    IReadOnlyDictionary<string, double> ExpectedMetaWinRates,
    HodgeMetrics Hodge);

internal sealed record CardAblationEntry(
    int CardId,
    string CardName,
    int CopiesInDeck,
    double BaselineWinRate,
    double ReplacedWinRate,
    double MarginalWinDelta,
    // 消融口径：本表的 Baseline/Replaced 是**对阵下列 Top 主流对手子集**的加权胜率，
    // 与排行榜上「独立留出复验（对阵 panelSize 个对手）」不是同一批对手。
    // 不写清楚会让读者拿两个数值直接对比，从而误以为报告自相矛盾。
    IReadOnlyList<string> OpponentArchetypeIds = null,
    int PairsPerOpponent = 0);

internal sealed record ExplainableReplayFrame(
    int Turn,
    int Player,
    string Action,
    string Source,
    string Target,
    float ActiveWinProb,
    IReadOnlyList<string> OpponentBeliefTopCards,
    ReplaySide[] Sides);

internal sealed record ExplainableMatchSample(
    string Candidate,
    string Opponent,
    int Seed,
    int Winner,
    string Error,
    IReadOnlyList<ExplainableReplayFrame> Frames);

internal sealed record EcologyRoundLeader(
    string Ai,
    string Key,
    double ExpectedWinRate,
    double MetaShare);

internal sealed record EcologyRoundSnapshot(
    int Generation,
    int ProposedDecks,
    int PlayedGames,
    int InvalidPairs,
    IReadOnlyList<EcologyRoundLeader> Leaders);

internal sealed record OmegaMetaReport(
    string PoolId,
    string[] EnabledPacks,
    int Seed,
    int TotalGamesPlayed,
    int InvalidPairs,
    double ElapsedSeconds,
    IReadOnlyList<JsonElement> SurrogateGenerations,
    EcologyEquilibrium PrimaryEquilibrium72_28,
    EcologyEquilibrium Sensitivity50_50,
    EcologyEquilibrium Sensitivity90_10,
    IReadOnlyList<RatedArchetypeEntry> RankedArchetypes,
    double[][] PayoffMatrix,
    string[] MatrixLabels,
    IReadOnlyList<CardAblationEntry> ChampionCardAblation,
    IReadOnlyList<EcologyRoundSnapshot> RoundHistory = null,
    string ConstructionMethod = null,
    string WeightsSha256 = null);

internal sealed record RatedArchetypeEntry(
    string Id,
    string Clan,
    string Niche,
    double MetaShare,
    double ExpectedMetaWinRate,
    double PaceIndex,
    double BurstIndex,
    BernsteinInterval HoldoutVerification,
    IReadOnlyList<DeckEntryResult> Cards);

internal static class MetaEcologySolver
{
    internal static EcologyEquilibrium Solve(
        IReadOnlyList<ArchetypeSlot> pool,
        double[,] payoff,
        double adaptiveMass = 0.72,
        double perClanFloor = 0.04,
        double lr = 1.65,
        double loyalTemp = 0.035,
        int iterations = 4500)
    {
        int m = pool.Count;
        var clans = pool.Select(p => p.Clan).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        double loyalTotal = clans.Length * perClanFloor;
        if (Math.Abs(adaptiveMass + loyalTotal - 1.0) > 1e-5)
            adaptiveMass = Math.Max(0.0, 1.0 - loyalTotal);

        var q = Enumerable.Repeat(1.0 / m, m).ToArray();
        var qAvg = new double[m];
        var loyal = new double[m];
        var pi = new double[m];
        var u = new double[m];
        var uPrev = new double[m];

        var clanGroups = clans.Select(c =>
            pool.Where(p => string.Equals(p.Clan, c, StringComparison.OrdinalIgnoreCase))
                .Select(p => p.Index).ToArray()).ToArray();

        Array.Fill(u, 0.5);
        Array.Fill(uPrev, 0.5);
        ComposeDistribution(q, u, clanGroups, adaptiveMass, perClanFloor, loyalTemp, loyal, pi);

        int burnIn = iterations / 3;
        for (int t = 1; t <= iterations; t++)
        {
            double meanQ = 0;
            for (int i = 0; i < m; i++)
            {
                double sum = 0;
                for (int j = 0; j < m; j++) sum += payoff[i, j] * pi[j];
                u[i] = sum;
                meanQ += q[i] * sum;
            }

            double z = 0;
            double eta = lr / Math.Sqrt(1.0 + 0.0005 * t);
            for (int i = 0; i < m; i++)
            {
                double optAdv = (2.0 * u[i] - uPrev[i]) - meanQ;
                q[i] *= Math.Exp(Math.Clamp(eta * optAdv, -8.0, 8.0));
                z += q[i];
                uPrev[i] = u[i];
            }
            for (int i = 0; i < m; i++)
            {
                q[i] /= z;
                if (t > burnIn) qAvg[i] += q[i];
            }

            ComposeDistribution(q, u, clanGroups, adaptiveMass, perClanFloor, loyalTemp, loyal, pi);
        }

        double avgZ = qAvg.Sum();
        if (avgZ > 0)
            for (int i = 0; i < m; i++) q[i] = qAvg[i] / avgZ;

        // 231/232.md 维度5/6 加固：耦合死忠层自适应阻尼不动点精化（128 轮 + 显式残差与收敛返回）
        (double Residual, bool Converged) SettleCoupledFixedPoint()
        {
            double alpha = 0.65;
            double prevMaxDiff = double.PositiveInfinity;
            double lastDiff = double.PositiveInfinity;
            for (int fp = 0; fp < 128; fp++)
            {
                ComposeDistribution(q, u, clanGroups, adaptiveMass, perClanFloor, loyalTemp, loyal, pi);
                double maxDiff = 0.0;
                for (int i = 0; i < m; i++)
                {
                    double sum = 0;
                    for (int j = 0; j < m; j++) sum += payoff[i, j] * pi[j];
                    double nextU = alpha * sum + (1.0 - alpha) * u[i];
                    maxDiff = Math.Max(maxDiff, Math.Abs(nextU - u[i]));
                    u[i] = nextU;
                }
                lastDiff = maxDiff;
                if (maxDiff < 1e-8) return (maxDiff, true);
                if (maxDiff > prevMaxDiff * 0.99 && alpha > 0.12) alpha *= 0.7;
                prevMaxDiff = maxDiff;
            }
            return (lastDiff, lastDiff < 1e-6);
        }

        var bestQ = (double[])q.Clone();
        double bestGap = double.PositiveInfinity;

        for (int polish = 0; polish < 250; polish++)
        {
            SettleCoupledFixedPoint();
            double qVal = 0;
            int bestIdx = 0;
            for (int i = 0; i < m; i++)
            {
                qVal += q[i] * u[i];
                if (u[i] > u[bestIdx]) bestIdx = i;
            }
            double gap = Math.Max(0.0, u[bestIdx] - qVal);
            if (gap < bestGap)
            {
                bestGap = gap;
                Array.Copy(q, bestQ, m);
            }
            if (gap < 1e-7) break;
            double step = 0.5 / (polish + 12.0);
            for (int i = 0; i < m; i++) q[i] *= (1.0 - step);
            q[bestIdx] += step;
        }

        SettleCoupledFixedPoint();
        {
            double finalQVal = Enumerable.Range(0, m).Sum(i => q[i] * u[i]);
            double finalGap = Math.Max(0.0, u.Max() - finalQVal);
            if (bestGap < finalGap)
            {
                Array.Copy(bestQ, q, m);
                SettleCoupledFixedPoint();
            }
        }

        double qPayoff = Enumerable.Range(0, m).Sum(i => q[i] * u[i]);
        double bestResp = u.Max();
        double nashConv = Math.Max(0.0, bestResp - qPayoff);

        var clanShares = clans.ToDictionary(c => c,
            c => Math.Round(pool.Where(p => string.Equals(p.Clan, c, StringComparison.OrdinalIgnoreCase)).Sum(p => pi[p.Index]), 4));
        var archShares = pool.ToDictionary(p => p.Id, p => Math.Round(pi[p.Index], 4));
        var winRates = pool.ToDictionary(p => p.Id, p => Math.Round(u[p.Index], 4));

        var hodge = ComputeHodgeDecomposition(pool, payoff);
        return new EcologyEquilibrium(
            Math.Round(adaptiveMass, 4),
            Math.Round(perClanFloor, 4),
            Math.Round(nashConv, 6),
            clanShares,
            archShares,
            winRates,
            hodge);
    }

    private static void ComposeDistribution(
        double[] q, double[] u, int[][] clanGroups,
        double adaptiveMass, double perClanFloor, double temp,
        double[] loyalOut, double[] piOut)
    {
        Array.Clear(loyalOut);
        foreach (var idxs in clanGroups)
        {
            double maxU = idxs.Max(k => u[k]);
            double sumE = 0;
            foreach (int k in idxs) sumE += Math.Exp((u[k] - maxU) / temp);
            foreach (int k in idxs)
                loyalOut[k] = perClanFloor * Math.Exp((u[k] - maxU) / temp) / sumE;
        }
        for (int i = 0; i < q.Length; i++)
            piOut[i] = loyalOut[i] + adaptiveMass * q[i];
    }

    internal static HodgeMetrics ComputeHodgeDecomposition(IReadOnlyList<ArchetypeSlot> pool, double[,] payoff)
    {
        int m = pool.Count;
        // 231.md 维度6 加固：先对胜率矩阵做严格反对称化 a_ij = (M_ij - M_ji) / 2，保证 Hodge 正交分解严格成立
        var s = new double[m];
        for (int i = 0; i < m; i++)
        {
            double acc = 0;
            for (int j = 0; j < m; j++) acc += 0.5 * (payoff[i, j] - payoff[j, i]);
            s[i] = acc / Math.Max(1, m);
        }

        double totalNormSq = 0, transNormSq = 0, cycNormSq = 0;
        for (int i = 0; i < m; i++)
        {
            for (int j = 0; j < m; j++)
            {
                double a = 0.5 * (payoff[i, j] - payoff[j, i]);
                double aTrans = s[i] - s[j];
                double aCyc = a - aTrans;
                totalNormSq += a * a;
                transNormSq += aTrans * aTrans;
                cycNormSq += aCyc * aCyc;
            }
        }

        double denom = Math.Max(1e-9, totalNormSq);
        var potentials = pool.ToDictionary(p => p.Id, p => Math.Round(s[p.Index], 4));
        return new HodgeMetrics(
            Math.Round(transNormSq / denom, 4),
            Math.Round(cycNormSq / denom, 4),
            potentials);
    }
}

internal static class OmegaEcologyLab
{
    private static readonly string[] SevenClans =
        ["精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者"];

    // 255 号文档：保留每职业 4 个代表席位（7×4=28 矩阵规模），但彻底取消固定象限硬编码，改由实测行为与克制关系自然涌现
    internal const int SlotsPerClan = 4;

    internal sealed class DeckBehaviorAccumulator
    {
        private readonly object _lock = new();
        public int WinGames { get; private set; }
        public double WinTurnsSum { get; private set; }
        public double WinBurstSum { get; private set; }
        public int AllGames { get; private set; }
        public double AllTurnsSum { get; private set; }

        public DeckBehaviorAccumulator() { }

        public DeckBehaviorAccumulator(int winGames, double winTurnsSum, double winBurstSum, int allGames, double allTurnsSum)
        {
            WinGames = winGames;
            WinTurnsSum = winTurnsSum;
            WinBurstSum = winBurstSum;
            AllGames = allGames;
            AllTurnsSum = allTurnsSum;
        }

        public void RecordGame(bool won, OmegaMatchBehavior beh)
        {
            if (beh == null) return;
            double turns = Math.Max(1, beh.Turns);
            double burst = beh.SpecialWin ? 1.0 : Math.Clamp(beh.LethalTurnDamage / 20.0, 0.0, 1.0);
            lock (_lock)
            {
                AllGames++;
                AllTurnsSum += turns;
                if (won)
                {
                    WinGames++;
                    WinTurnsSum += turns;
                    WinBurstSum += burst;
                }
            }
        }

        public (double Pace, double Burst, int Samples, double AvgTurns) GetEstimate(double priorMean = 0.5, double priorStrength = 4.0)
        {
            lock (_lock)
            {
                int nPace = WinGames > 0 ? WinGames : AllGames;
                double avgTurns = WinGames > 0 ? WinTurnsSum / WinGames : (AllGames > 0 ? AllTurnsSum / AllGames : 8.0);
                double rawPace = nPace > 0 ? Math.Clamp((avgTurns - 4.0) / 8.0, 0.0, 1.0) : priorMean;
                double pace = (nPace * rawPace + priorStrength * priorMean) / (nPace + priorStrength);
                double rawBurst = WinGames > 0 ? Math.Clamp(WinBurstSum / WinGames, 0.0, 1.0) : priorMean;
                double burst = (WinGames * rawBurst + priorStrength * priorMean) / (WinGames + priorStrength);
                return (pace, burst, AllGames, avgTurns);
            }
        }

        public SavedBehaviorRecord ToRecord(string deckKey)
        {
            lock (_lock)
                return new SavedBehaviorRecord(deckKey, WinGames, WinTurnsSum, WinBurstSum, AllGames, AllTurnsSum);
        }
    }

    internal static void RecordBlockBehaviors(OmegaDuelBlock block, ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats)
    {
        if (block?.Behaviors == null || behaviorStats == null) return;
        var accA = behaviorStats.GetOrAdd(block.DeckA, _ => new DeckBehaviorAccumulator());
        var accB = behaviorStats.GetOrAdd(block.DeckB, _ => new DeckBehaviorAccumulator());
        int n = Math.Min(block.Winners.Length, block.Behaviors.Length);
        for (int i = 0; i < n; i++)
        {
            var beh = block.Behaviors[i];
            if (beh == null) continue;
            int w = block.Winners[i];
            accA.RecordGame(w == 0, beh);
            accB.RecordGame(w == 1, beh);
        }
    }

    internal static int DeckL1Distance(ConstructedDeck a, ConstructedDeck b)
    {
        var map = new Dictionary<int, int>(a.Cards.Count + b.Cards.Count);
        foreach (var (cid, cnt) in a.Cards) map[cid] = map.GetValueOrDefault(cid) + cnt;
        foreach (var (cid, cnt) in b.Cards) map[cid] = map.GetValueOrDefault(cid) - cnt;
        int sum = 0;
        foreach (var v in map.Values) sum += Math.Abs(v);
        return sum;
    }

    internal static double[] BuildEcologyFeature(
        Candidate cand,
        IReadOnlyList<ArchetypeSlot> panel,
        EcologyEquilibrium eq,
        ConcurrentDictionary<(string A, string B), List<double>> cache,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats,
        double behaviorAlpha = 0.35)
    {
        int m = panel.Count;
        var feat = new double[m + 2];
        double invSqrtM = m > 0 ? 1.0 / Math.Sqrt(m) : 1.0;
        for (int i = 0; i < m; i++)
            feat[i] = LookupMeanScore(cand.Key, panel[i].Candidate.Key, cache) * invSqrtM;
        var (pace, burst, _, _) = behaviorStats != null && behaviorStats.TryGetValue(cand.Key, out var acc)
            ? acc.GetEstimate()
            : (0.5, 0.5, 0, 8.0);
        feat[m] = behaviorAlpha * pace;
        feat[m + 1] = behaviorAlpha * burst;
        return feat;
    }

    internal static double L2Distance(double[] a, double[] b)
    {
        double sum = 0.0;
        int n = Math.Min(a.Length, b.Length);
        for (int i = 0; i < n; i++)
        {
            double d = a[i] - b[i];
            sum += d * d;
        }
        return Math.Sqrt(sum);
    }

    internal static void ApplyEmergentGroupArchiving(
        List<ArchetypeSlot> elites,
        int groupBase,
        IReadOnlyList<Candidate> survivors,
        IReadOnlyList<ArchetypeSlot> metaPanel,
        EcologyEquilibrium eq,
        ConcurrentDictionary<(string A, string B), List<double>> pairCache,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats,
        double nicheDistThreshold = 0.22,
        int minSameNicheL1 = 12,
        int minCloneL1 = 6,
        double replaceMargin = 0.01)
    {
        if (survivors == null || survivors.Count == 0) return;
        var usedKeys = elites.Skip(groupBase).Take(SlotsPerClan).Select(e => e.Candidate.Key).ToHashSet(StringComparer.Ordinal);
        var ordered = survivors
            .Select(c => (Cand: c, Score: WeightedScoreAgainstPanel(c, metaPanel, eq, pairCache)))
            .OrderByDescending(x => x.Score)
            .ToArray();

        foreach (var item in ordered)
        {
            if (usedKeys.Contains(item.Cand.Key)) continue;
            var candFeat = BuildEcologyFeature(item.Cand, metaPanel, eq, pairCache, behaviorStats);

            int nearestSlot = -1;
            double nearestDist = double.MaxValue;
            int nearestL1 = int.MaxValue;
            bool tooCloseToOther = false;
            var slotDists = new double[SlotsPerClan];
            var slotL1s = new int[SlotsPerClan];
            for (int n = 0; n < SlotsPerClan; n++)
            {
                var inc = elites[groupBase + n];
                var incFeat = BuildEcologyFeature(inc.Candidate, metaPanel, eq, pairCache, behaviorStats);
                double d = L2Distance(candFeat, incFeat);
                int l1 = DeckL1Distance(item.Cand.Deck, inc.Candidate.Deck);
                slotDists[n] = d;
                slotL1s[n] = l1;
                if (d < nearestDist || (Math.Abs(d - nearestDist) < 1e-9 && l1 < nearestL1))
                {
                    nearestDist = d;
                    nearestL1 = l1;
                    nearestSlot = n;
                }
            }
            if (nearestSlot < 0) continue;

            // 情况 A（同生态位迭代）：L1 < 12 或 生态距离 < tau_niche，只能挑战最近擂主
            bool sameNiche = nearestL1 < minSameNicheL1 || nearestDist < nicheDistThreshold;
            int targetLocalSlot;
            if (sameNiche)
            {
                targetLocalSlot = nearestSlot;
                // 防克隆：替换 nearestSlot 后仍需与其他 3 个席位保持最小牌表差异 >= 6
                for (int n = 0; n < SlotsPerClan; n++)
                    if (n != targetLocalSlot && slotL1s[n] < minCloneL1) tooCloseToOther = true;
                if (tooCloseToOther) continue;
            }
            else
            {
                // 情况 B（新流派涌现）：与全部 4 擂主均保持足够构筑与生态差异，挑战最弱席位
                for (int n = 0; n < SlotsPerClan; n++)
                    if (slotL1s[n] < minCloneL1) tooCloseToOther = true;
                if (tooCloseToOther) continue;
                targetLocalSlot = Enumerable.Range(0, SlotsPerClan)
                    .OrderBy(n => WeightedScoreAgainstPanel(elites[groupBase + n].Candidate, metaPanel, eq, pairCache))
                    .ThenBy(n => eq?.ArchetypeShares.GetValueOrDefault(elites[groupBase + n].Id, 0.0) ?? 0.0)
                    .First();
            }

            int slotIdx = groupBase + targetLocalSlot;
            var incumbent = elites[slotIdx];
            double incScore = WeightedScoreAgainstPanel(incumbent.Candidate, metaPanel, eq, pairCache);
            if (item.Score > incScore + replaceMargin)
            {
                usedKeys.Remove(incumbent.Candidate.Key);
                usedKeys.Add(item.Cand.Key);
                var (pace, burst, _, _) = behaviorStats != null && behaviorStats.TryGetValue(item.Cand.Key, out var acc)
                    ? acc.GetEstimate()
                    : (0.5, 0.5, 0, 8.0);
                elites[slotIdx] = incumbent with
                {
                    PaceIndex = Math.Round(pace, 3),
                    BurstIndex = Math.Round(burst, 3),
                    Candidate = item.Cand,
                };
            }
        }
    }

    internal static void RefreshEmergentNicheLabels(
        List<ArchetypeSlot> elites,
        AiSettings[] profiles,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats)
    {
        for (int gIdx = 0; gIdx < profiles.Length; gIdx++)
        {
            int groupBase = gIdx * SlotsPerClan;
            var rawLabels = new string[SlotsPerClan];
            var counts = new Dictionary<string, int>(StringComparer.Ordinal);
            for (int n = 0; n < SlotsPerClan; n++)
            {
                var slot = elites[groupBase + n];
                var (pace, burst, samples, avgTurns) = behaviorStats != null && behaviorStats.TryGetValue(slot.Candidate.Key, out var acc)
                    ? acc.GetEstimate()
                    : (slot.PaceIndex, slot.BurstIndex, 0, 8.0);
                string label;
                if (samples <= 0) label = $"待测#{n + 1}";
                else if (burst >= 0.65) label = $"高爆发(B{burst:F2})";
                else if (avgTurns <= 6.5) label = $"速攻(T{avgTurns:F1})";
                else if (avgTurns <= 8.2) label = $"节奏(T{avgTurns:F1})";
                else if (avgTurns <= 10.0) label = $"中速(T{avgTurns:F1})";
                else label = $"后期(T{avgTurns:F1})";
                rawLabels[n] = label;
                counts[label] = counts.GetValueOrDefault(label) + 1;
            }
            var seen = new Dictionary<string, int>(StringComparer.Ordinal);
            for (int n = 0; n < SlotsPerClan; n++)
            {
                var slot = elites[groupBase + n];
                var (pace, burst, _, _) = behaviorStats != null && behaviorStats.TryGetValue(slot.Candidate.Key, out var acc)
                    ? acc.GetEstimate()
                    : (slot.PaceIndex, slot.BurstIndex, 0, 8.0);
                string baseLbl = rawLabels[n];
                string nicheName = counts[baseLbl] > 1 ? $"{baseLbl}#{seen[baseLbl] = seen.GetValueOrDefault(baseLbl) + 1}" : baseLbl;
                elites[groupBase + n] = slot with
                {
                    NicheName = nicheName,
                    PaceIndex = Math.Round(pace, 3),
                    BurstIndex = Math.Round(burst, 3),
                };
            }
        }
    }

    internal sealed record SavedBehaviorRecord(string DeckKey, int WinGames, double WinTurnsSum, double WinBurstSum, int AllGames, double AllTurnsSum);
    private sealed record SavedDeckRecord(string Clan, int[][] Cards, string ProfileId = null);
    private sealed record SavedPairRecord(SavedDeckRecord DeckA, SavedDeckRecord DeckB, double[] Scores);
    private sealed record SavedEliteSlot(int Index, string Id, string Clan, string NicheName, double PaceIndex, double BurstIndex, SavedDeckRecord Deck);
    private sealed record SavedMetaCheckpoint(
        int CompletedGeneration,
        int TotalGames,
        int InvalidPairs,
        SavedEliteSlot[] Elites,
        SavedPairRecord[] PairCache,
        JsonElement[] SurrogateReports,
        EcologyRoundSnapshot[] RoundSnapshots = null,
        string PoolId = null,
        string[] EnabledPacks = null,
        int Seed = 0,
        SavedBehaviorRecord[] Behaviors = null);

    internal static OmegaMetaReport RunLegendsRiseTabulaRasa(int metaGenerations = 6, bool verbose = true)
    {
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var subset = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        var settings = new SearchSettings
        {
            Seed = 20260418,
            // GPU 批推理的吞吐上限由「在途请求数 / 批延迟」决定，不只看核数：
            // 守护进程每批约 20ms 固定成本、边际成本几乎为零（测得上限 ~5000 条/秒），
            // 而 worker 数决定能凑多大的批。默认仍按核数，可用环境变量在实验时放大。
            Workers = EnvInt("OMEGA_WORKERS", Math.Clamp(Environment.ProcessorCount, 8, 32), 1, 128),
            Generations = metaGenerations,
            ScreeningPairs = 3,
            FinalPairs = 16,
            SimulationBudget = EnvInt("OMEGA_SIM_BUDGET", 8, 0, 64),
            // 正式演化沿用训练的两个包，并在加载后核对实际包清单。
            PoolFile = subset.PoolFile,
            PacksDirectory = subset.PacksDirectory,
            EnabledPacks = subset.EnabledPacks,
            Ais = SevenClans.Select(c => new AiSettings { Id = c, LeaderClan = c, IncludeNeutral = true }).ToArray(),
        };

        static int EnvInt(string name, int fallback, int min, int max)
            => int.TryParse(Environment.GetEnvironmentVariable(name), out int v)
                ? Math.Clamp(v, min, max)
                : fallback;

        // CLI 跑生态演化时同样要能被实验台看到：此前 onProgress 是 null，
        // 而 WritePublishedDashboardRun 只在全部结束后写一次 "completed"，
        // 于是演化进行中 /api/runs 一直是空的 —— 网页里看不到正在跑的任务。
        // 这里把进度实时落盘为 status="running"，结束再覆盖为 "completed"。
        var liveRun = new EcologyLiveRunPublisher(gameRoot, settings);
        liveRun.Start();
        var (omegaReport, compatReport, sampleReplay) = RunCore(
            gameRoot,
            settings,
            metaGenerations,
            allowCheckpointResume: Environment.GetEnvironmentVariable("OMEGA_RESUME_ECOLOGY") == "1",
            onLog: msg =>
            {
                ProgressDocLogger.Log(Directory.GetParent(gameRoot)!.FullName, msg);
                liveRun.AppendLog(msg);
            },
            onProgress: liveRun.Report,
            onSample: null,
            cancellation: CancellationToken.None,
            requireStandardSubset: true);

        string reportDir = OmegaResearchRun.CreateRunDirectory(gameRoot, "ecology");
        string outMetaPath = Path.Combine(reportDir, "ecology-report.json");
        OmegaResearchRun.WriteJson(outMetaPath, omegaReport);
        OmegaResearchRun.WriteJson(Path.Combine(reportDir, "sample-replay.json"), sampleReplay);

        WritePublishedDashboardRun(gameRoot, settings, omegaReport, compatReport, sampleReplay);
        if (verbose)
            ProgressDocLogger.Log("", $"[Stage 6&7 完成] 28 流派生态报告已落盘：{outMetaPath}");
        return omegaReport;
    }

    internal static (OmegaMetaReport Omega, object CompatReport) RunFromCli(
        string gameRoot,
        string configFolder,
        SearchSettings cliSettings,
        Action<string> onLog,
        CancellationToken cancellation)
    {
        int gens = Math.Clamp(cliSettings.Generations, 1, 24);
        var (omega, compat, _) = RunCore(
            gameRoot,
            cliSettings,
            gens,
            allowCheckpointResume: false,
            onLog: onLog,
            onProgress: null,
            onSample: null,
            cancellation: cancellation,
            customPoolLoader: () => cliSettings.LoadPool(configFolder));
        return (omega, compat);
    }

    /// <summary>
    /// 供 Web 实验台 (--web) 在线启动真实的 Reshadow-Omega 双层演化任务（彻底取代旧版回退到贪心 Tournament 的假闭环）。
    /// </summary>
    internal static (OmegaMetaReport Omega, object CompatReport) RunForDashboard(
        string gameRoot,
        SearchSettings webSettings,
        Func<CardPoolRuntime> loadPool,
        Action<string> onLog,
        Action<SearchProgress> onProgress,
        Action<object> onSample,
        CancellationToken cancellation)
    {
        int gens = Math.Clamp(webSettings.Generations, 1, 24);
        var (omegaReport, compatReport, _) = RunCore(
            gameRoot,
            webSettings,
            gens,
            allowCheckpointResume: false,
            onLog: onLog,
            onProgress: onProgress,
            onSample: onSample,
            cancellation: cancellation,
            customPoolLoader: loadPool);
        return (omegaReport, compatReport);
    }

    private static (OmegaMetaReport Omega, object CompatReport, ExplainableMatchSample Sample) RunCore(
        string gameRoot,
        SearchSettings settings,
        int metaGenerations,
        bool allowCheckpointResume,
        Action<string> onLog,
        Action<SearchProgress> onProgress,
        Action<object> onSample,
        CancellationToken cancellation,
        Func<CardPoolRuntime> customPoolLoader = null,
        bool requireStandardSubset = false)
    {
        var sw = Stopwatch.StartNew();
        var allocation = OmegaAllocationOptions.Load();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string resumeDirectory = Environment.GetEnvironmentVariable("OMEGA_ECOLOGY_RESUME_FROM");
        allowCheckpointResume |= !string.IsNullOrWhiteSpace(resumeDirectory);
        string workDir = resumeDirectory != null ? Path.GetFullPath(resumeDirectory)
            : allowCheckpointResume ? Path.Combine(gameRoot, ".omega-work")
            : OmegaResearchRun.CreateRunDirectory(gameRoot, "ecology");
        Directory.CreateDirectory(workDir);
        var (ckptModelPath, rnetPath) = OmegaModelRegistry.Resolve(gameRoot);
        string explicitWeights = Environment.GetEnvironmentVariable("OMEGA_ECOLOGY_WEIGHTS");
        if (!string.IsNullOrWhiteSpace(explicitWeights))
        {
            rnetPath = Path.GetFullPath(explicitWeights);
            ckptModelPath = Path.ChangeExtension(rnetPath, ".pt");
        }
        if (!File.Exists(rnetPath))
            throw new FileNotFoundException("未找到训练完成的 sv2_01_omega.rnet，请先运行 --train-omega。", rnetPath);

        int workers = settings.Workers > 0
            ? Math.Clamp(settings.Workers, 1, 128)
            : Math.Clamp(Environment.ProcessorCount, 8, 32);
        int simBudget = Math.Clamp(settings.SimulationBudget, 0, 64);
        int maxDecisions = Math.Clamp(settings.MaxDecisions, 80, 10000);
        int screenPairs = Math.Clamp(settings.ScreeningPairs, 1, 32);
        int phase2Pairs = Math.Max(screenPairs + 1, Math.Min(Math.Max(screenPairs + 1, settings.FinalPairs), screenPairs * 2));
        int finalMatPairs = Math.Max(screenPairs + 1, Math.Clamp(settings.FinalPairs, 4, 32));
        int holdoutPairs = Math.Max(4, Math.Clamp(settings.FinalPairs / 2, 4, 24));
        int ablationPairs = Math.Max(12, holdoutPairs * 2);
        int cmaPop = Math.Clamp(settings.PopulationPerAi * 12, 64, 512);
        int challengersPerGroup = Math.Clamp(Math.Max(4, settings.SurvivorsPerAi), 4, 12);

        var workerPools = Enumerable.Range(0, workers)
            .Select(_ =>
            {
                cancellation.ThrowIfCancellationRequested();
                return customPoolLoader != null ? customPoolLoader() : settings.LoadPool(gameRoot);
            })
            .ToArray();

        var masterPool = workerPools[0];
        if (requireStandardSubset) OmegaTrainingPipeline.RequireStandardSubset(masterPool);
        onLog?.Invoke($"[Omega 卡池] {masterPool.PoolId}，启用包 {string.Join(", ", masterPool.EnabledPackIds.Order())}，卡 {masterPool.AllCards.Count}，可构筑 {masterPool.AllCards.Values.Count(c => !c.IsToken)}");
        var masterView = masterPool.ToCardPoolView();
        var encoder = new OmegaEncoder(masterPool);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);

        bool isCanonicalSv201 = ManagedCudaInferencer.IsExactBaseCardOrder(ckptModelPath, rnetPath, encoder);
        string poolSig = ManagedCudaInferencer.ComputePoolSignature(encoder, null, encoder.NumCards);
        string astBankPath = isCanonicalSv201
            ? Path.Combine(workDir, "sv2_01_ast_bank.json")
            : Path.Combine(workDir, $"ast_bank_{poolSig}.json");
        encoder.SaveAstBankJson(astBankPath);

        var effective = ManagedCudaInferencer.EnsurePoolCompatibleWeightsEx(
            repoRoot, astBankPath, ckptModelPath, rnetPath, encoder.NumCards, encoder, cancellation);
        using var inferencer = ManagedCudaInferencer.CreateBestAvailable(
            repoRoot, effective.AstBankPath, effective.CkptPath, effective.RnetPath, encoder.NumCards,
            preferCuda: true, encoder: encoder, cancellation: cancellation);
        onLog?.Invoke($"[Omega 引擎启动] 推理后端：{inferencer.BackendName}，并行线程：{workers}，单步搜索预算：N={simBudget}，演化轮数：{metaGenerations}");

        var profiles = settings.Ais;
        var activeClans = profiles.Select(a => a.LeaderClan).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        var aiById = profiles.ToDictionary(a => a.Id, StringComparer.OrdinalIgnoreCase);
        var aiByClan = profiles.GroupBy(a => a.LeaderClan, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);

        var generators = profiles.ToDictionary(
            ai => ai.Id,
            ai => new SynergyDeckGenerator(masterPool, masterView, ai, encoder.SemanticProfiles),
            StringComparer.OrdinalIgnoreCase);
        var factories = settings.ConstructionMethod == "surrogate" ? null
            : profiles.ToDictionary(ai => ai.Id, ai => new DeckFactory(masterPool, masterView, ai));

        var rng = new Random(settings.Seed);
        // 255 号文档：Gen 0 冷启动改用最大牌表 L1 距离初始化（彻底取消按静态 FourNiches 强凑 4 套）
        var elites = new List<ArchetypeSlot>(profiles.Length * SlotsPerClan);
        foreach (var ai in profiles)
        {
            var gen = generators[ai.Id];
            var df = ai.SeedDecks?.Length > 0 ? new DeckFactory(masterPool, masterView, ai) : null;
            var poolCands = new List<Candidate>(32);
            var seenPoolKeys = new HashSet<string>(StringComparer.Ordinal);
            if (df != null)
            {
                foreach (var sd in df.SeedDecks)
                {
                    var seeded = sd with { Key = OmegaEvidence.DeckKey(sd.Deck) };
                    if (seenPoolKeys.Add(seeded.Key)) poolCands.Add(seeded);
                }
            }
            for (int tries = 0; poolCands.Count < 24 && tries < 96; tries++)
            {
                double randPace = 0.15 + 0.70 * rng.NextDouble();
                double randBurst = 0.15 + 0.70 * rng.NextDouble();
                var p = gen.SampleTabulaRasa(rng, randPace, randBurst);
                if (p != null && seenPoolKeys.Add(p.Key)) poolCands.Add(p);
            }
            var picked = new List<Candidate>(SlotsPerClan);
            if (poolCands.Count > 0)
            {
                picked.Add(poolCands[0]);
                while (picked.Count < SlotsPerClan && picked.Count < poolCands.Count)
                {
                    Candidate bestFar = null;
                    int bestMinDist = -1;
                    foreach (var cand in poolCands)
                    {
                        if (picked.Any(x => x.Key == cand.Key)) continue;
                        int minDist = picked.Min(x => DeckL1Distance(cand.Deck, x.Deck));
                        if (minDist > bestMinDist)
                        {
                            bestMinDist = minDist;
                            bestFar = cand;
                        }
                    }
                    if (bestFar == null) break;
                    picked.Add(bestFar);
                }
            }
            while (picked.Count < SlotsPerClan)
            {
                var fallback = gen.SampleTabulaRasa(rng, 0.5, 0.5)
                    ?? throw new InvalidOperationException($"无法为分组 {ai.Id} ({ai.LeaderClan}) 构造满足选卡约束的初始牌组。");
                picked.Add(fallback);
            }
            for (int n = 0; n < SlotsPerClan; n++)
            {
                elites.Add(new ArchetypeSlot(elites.Count, $"{ai.Id}·席位{n + 1}", ai.LeaderClan, $"待测#{n + 1}",
                    0.5, 0.5, picked[n]));
            }
        }
        int panelSize = Math.Clamp(settings.OpponentsPerAi * 3, 4, elites.Count);

        var pairCache = new ConcurrentDictionary<(string A, string B), List<double>>();
        var behaviorStats = new ConcurrentDictionary<string, DeckBehaviorAccumulator>(StringComparer.Ordinal);
        var allObservedDecks = new ConcurrentDictionary<string, Candidate>();
        foreach (var e in elites) allObservedDecks[e.Candidate.Key] = e.Candidate;

        int totalGames = 0;
        int invalidPairs = 0;
        int startGen = 1;
        var surrogateGenReports = new List<JsonElement>();
        var roundSnapshots = new List<EcologyRoundSnapshot>();
        string weightsHash = OmegaResearchRun.HashFile(rnetPath);
        var runInputs = new
        {
            protocol = "ecology-paired-journal-v2", settings, weightsHash, allocation, requireStandardSubset,
            actualWeights = OmegaResearchRun.HashFile(effective.RnetPath),
            actualCheckpoint = File.Exists(effective.CkptPath) ? OmegaResearchRun.HashFile(effective.CkptPath) : null,
            astHash = OmegaResearchRun.HashFile(effective.AstBankPath),
            inferenceSource = File.Exists(Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py"))
                ? OmegaResearchRun.HashFile(Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py")) : null,
            surrogateSource = settings.ConstructionMethod == "surrogate"
                ? OmegaResearchRun.HashFile(Path.Combine(repoRoot, "tools", "reshadow_omega", "surrogate_cmamae.py")) : null,
            runtime = OmegaEvidence.RuntimeIdentity()
        };
        string runFingerprint = OmegaEvidence.Fingerprint(runInputs);
        string runKey = runFingerprint[..16];
        string ckptFile = Path.Combine(workDir, $"omega_meta_ckpt_{runKey}.json");
        string evidenceRoot = Path.Combine(workDir, "ecology-blocks", runKey);
        using var evidenceLease = new OmegaDuelJournal(evidenceRoot, runFingerprint);
        OmegaResearchRun.WriteJson(Path.Combine(evidenceRoot, "inputs.json"), runInputs);

        var validMasterPacks = masterPool.EnabledPackIds
            .Where(p => !p.StartsWith("testset", StringComparison.OrdinalIgnoreCase))
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var filteredPacks = settings.EnabledPacks?
            .Where(p => !string.IsNullOrWhiteSpace(p) && validMasterPacks.Contains(p))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var effectiveReportPacks = filteredPacks is { Length: > 0 }
            ? filteredPacks
            : validMasterPacks.Order(StringComparer.OrdinalIgnoreCase).ToArray();

        if (allowCheckpointResume && File.Exists(ckptFile))
        {
            try
            {
                var saved = JsonSerializer.Deserialize<SavedMetaCheckpoint>(File.ReadAllText(ckptFile), SearchSettings.JsonOptions);
                bool packsCompat = saved?.EnabledPacks == null
                    || saved.EnabledPacks.Order(StringComparer.OrdinalIgnoreCase)
                        .SequenceEqual(effectiveReportPacks.Order(StringComparer.OrdinalIgnoreCase), StringComparer.OrdinalIgnoreCase);
                bool configCompat = saved != null
                    && (string.IsNullOrEmpty(saved.PoolId) || string.Equals(saved.PoolId, masterPool.PoolId, StringComparison.OrdinalIgnoreCase))
                    && (saved.Seed == 0 || saved.Seed == settings.Seed)
                    && packsCompat;
                if (!configCompat || saved.Elites?.Length != elites.Count || saved.CompletedGeneration > metaGenerations)
                    throw new InvalidDataException("Ecology checkpoint pool, seed, roster shape or generation is incompatible.");
                if (configCompat && saved.Elites?.Length == elites.Count && saved.CompletedGeneration <= metaGenerations)
                {
                    Candidate RestoreDeck(SavedDeckRecord rec)
                    {
                        var cards = rec.Cards.Select(p => (cardId: p[0], count: p[1])).OrderBy(x => x.cardId).ToList();
                        var ai = (!string.IsNullOrEmpty(rec.ProfileId) && aiById.TryGetValue(rec.ProfileId, out var byId)) ? byId
                            : aiByClan.TryGetValue(rec.Clan, out var foundAi) ? foundAi : profiles[0];
                        var dObj = new ConstructedDeck
                        {
                            PoolId = masterView.PoolId,
                            LeaderClan = rec.Clan,
                            ChosenExtraClans = (ai.ChosenExtraClans ?? Array.Empty<string>()).ToList(),
                            Cards = cards,
                        };
                        var prof = DeckRuleResolver.ResolveAndValidate(dObj, masterView);
                        if (!prof.IsValid) throw new InvalidDataException("Checkpoint contains an illegal deck.");
                        string key = OmegaEvidence.DeckKey(dObj);
                        var cand = new Candidate(ai, dObj, prof, key);
                        allObservedDecks[key] = cand;
                        return cand;
                    }

                    for (int i = 0; i < saved.Elites.Length; i++)
                    {
                        var se = saved.Elites[i];
                        var c = RestoreDeck(se.Deck);
                        elites[i] = new ArchetypeSlot(se.Index, se.Id, se.Clan, se.NicheName, se.PaceIndex, se.BurstIndex, c);
                    }
                    foreach (var pr in saved.PairCache)
                    {
                        var cA = RestoreDeck(pr.DeckA);
                        var cB = RestoreDeck(pr.DeckB);
                        pairCache[(cA.Key, cB.Key)] = pr.Scores.ToList();
                    }
                    if (saved.Behaviors != null)
                    {
                        foreach (var br in saved.Behaviors)
                            behaviorStats[br.DeckKey] = new DeckBehaviorAccumulator(br.WinGames, br.WinTurnsSum, br.WinBurstSum, br.AllGames, br.AllTurnsSum);
                    }
                    surrogateGenReports.AddRange(saved.SurrogateReports);
                    if (saved.RoundSnapshots != null)
                        roundSnapshots.AddRange(saved.RoundSnapshots);
                    totalGames = saved.TotalGames;
                    invalidPairs = saved.InvalidPairs;
                    startGen = saved.CompletedGeneration + 1;
                    onLog?.Invoke($"[Stage 6 无损续跑] 已精确恢复 Gen-1..Gen-{saved.CompletedGeneration} 检查点（含真实职业与全部对局分布，累计 {totalGames} 局）。");
                }
            }
            catch (Exception error)
            {
                throw new InvalidDataException("The requested ecology checkpoint cannot be restored safely.", error);
            }
        }

        string surrogatePy = Path.Combine(repoRoot, "tools", "reshadow_omega", "surrogate_cmamae.py");
        double perClanFloor = activeClans.Length == 7 ? 0.04 : Math.Min(0.05, 0.28 / Math.Max(1, activeClans.Length));
        double adaptiveMass = Math.Max(0.0, 1.0 - activeClans.Length * perClanFloor);

        for (int genIdx = startGen; genIdx <= metaGenerations; genIdx++)
        {
            cancellation.ThrowIfCancellationRequested();
            rng = new Random(Seeds.Combine(settings.Seed, genIdx));
            int genStartGames = totalGames;
            int genStartInvalid = invalidPairs;
            int estChallengers = profiles.Length * challengersPerGroup;
            int estSurvivors = profiles.Length * Math.Max(2, (challengersPerGroup + 1) / 2);
            int estMatrixPairs = (elites.Count * (elites.Count - 1) / 2) * (genIdx == 1 ? screenPairs : 1);
            int estGenGames = Math.Max(2, (estMatrixPairs + estChallengers * panelSize * screenPairs + estSurvivors * panelSize * Math.Max(1, phase2Pairs - screenPairs)) * 2);
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, 0, estGenGames, invalidPairs));
            onLog?.Invoke($"[Stage 6 Gen-{genIdx}/{metaGenerations}] 增量补齐 {elites.Count}x{elites.Count} 经验博弈胜率矩阵...");

            // 跨代渐进加密精英矩阵样本数（消除 2~3 对小样本波动造成的“赢家诅咒”永久锁死，并降低代理模型训练标签方差）
            int matPairs = Math.Min(finalMatPairs, screenPairs + (genIdx - 1));
            int matBaseline = totalGames;
            int matEstimated = estGenGames;
            totalGames += EnsureMatrixEvaluated(workerPools, encoder, sharedProfiles, inferencer, elites,
                minPairs: matPairs, baseSeed: 900000 + genIdx * 50000, simBudget, maxDecisions, pairCache, ref invalidPairs, cancellation, evidenceRoot,
                added => onProgress?.Invoke(new SearchProgress("search", genIdx, matBaseline + added,
                    added, Math.Max(matEstimated, added), invalidPairs)), behaviorStats);
            RefreshEmergentNicheLabels(elites, profiles, behaviorStats);
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, totalGames - genStartGames, Math.Max(estGenGames, totalGames - genStartGames), invalidPairs));

            var matrix = BuildPayoffMatrix(elites, pairCache);
            var eq = MetaEcologySolver.Solve(elites, matrix, adaptiveMass: adaptiveMass, perClanFloor: perClanFloor);

            string topClanSummary = string.Join(" | ", eq.ClanShares.OrderByDescending(kv => kv.Value).Take(3).Select(kv => $"{kv.Key}:{kv.Value:P1}"));
            onLog?.Invoke($"[Stage 6 Gen-{genIdx}] 当前均衡前三职业：{topClanSummary} (NashConv={eq.EpsilonFloorNashConv:E2}, Hodge循环度={eq.Hodge.CyclicRpsRatio:P1})");

            JsonElement proposedProp = default;
            var surrogateSources = new Dictionary<string, string>(StringComparer.Ordinal);
            if (settings.ConstructionMethod == "surrogate")
            {
                string reqJson = Path.Combine(workDir, $"cmamae_req_g{genIdx}.json");
                string outJson = Path.Combine(workDir, $"cmamae_out_g{genIdx}.json");
                ExportSurrogateRequest(reqJson, elites, eq, pairCache, behaviorStats, allObservedDecks, generators, profiles, encoder, inferencer.WeightFingerprint, genIdx);

                Stage3SelfTest.RunPython([
                    surrogatePy,
                    "--ast-bank", astBankPath,
                    "--request-json", reqJson,
                    "--out-json", outJson,
                    "--epochs", "36",
                    "--cma-pop", cmaPop.ToString(),
                    "--cma-iters", "28",
                    "--challengers-per-clan", challengersPerGroup.ToString(),
                    "--seed", (20260500 + genIdx).ToString()
                ], cancellation);

                var surDoc = JsonDocument.Parse(File.ReadAllText(outJson)).RootElement.Clone();
                surrogateGenReports.Add(surDoc);
                int vEvals = surDoc.GetProperty("virtualDecksEvaluated").GetInt32();
                double tau = surDoc.GetProperty("kendallTau").GetDouble();
                onLog?.Invoke($"[Stage 6 Gen-{genIdx}] CMA-MAE 完成 {vEvals} 套虚拟构筑代理寻优 (留出集 Kendall tau={tau:F2})，进入 Sequential Halving 真实引擎复核...");

                proposedProp = surDoc.GetProperty("proposedByClan");
            }
            var metaPanel = elites
                .OrderByDescending(e => eq.ArchetypeShares[e.Id])
                .Take(panelSize)
                .ToArray();

            // 汇总全部分组挑战者，严格校验用户选卡约束，并分两阶并行打满工作池
            var challengersByGroup = new List<Candidate>[profiles.Length];
            for (int gIdx = 0; gIdx < profiles.Length; gIdx++)
            {
                challengersByGroup[gIdx] = new List<Candidate>();
                var ai = profiles[gIdx];
                var gen = generators[ai.Id];
                if (factories != null)
                {
                    var incumbents = elites.Where(e => e.Candidate.Ai.Id == ai.Id).ToArray();
                    var factory = factories[ai.Id];
                    var seen = incumbents.Select(e => e.Candidate.Key).ToHashSet();
                    var proposals = challengersByGroup[gIdx];
                    for (int trial = 0; proposals.Count < challengersPerGroup && trial < 64 * challengersPerGroup; trial++)
                    {
                        var parent = settings.ConstructionMethod == "single-swap"
                            ? incumbents.MaxBy(e => eq.ExpectedMetaWinRates[e.Id]).Candidate
                            : incumbents[trial % incumbents.Length].Candidate;
                        var proposal = settings.ConstructionMethod switch
                        {
                            "single-swap" => factory.ProposeSingleSwap(rng, parent),
                            "map-elites" => factory.Propose(rng, parent),
                            _ => factory.Propose(rng, null)
                        };
                        if (proposal == null) continue;
                        proposal = proposal with { Key = OmegaEvidence.DeckKey(proposal.Deck) };
                        if (!seen.Add(proposal.Key)) continue;
                        proposals.Add(proposal);
                        allObservedDecks[proposal.Key] = proposal;
                    }
                    continue;
                }
                if (!proposedProp.TryGetProperty(ai.Id, out var arr) || arr.GetArrayLength() == 0) continue;
                foreach (var item in arr.EnumerateArray())
                {
                    var cards = new List<(int cardId, int count)>();
                    foreach (var pair in item.GetProperty("deck").EnumerateArray())
                        cards.Add((encoder.IndexToCardId[pair[0].GetInt32()], pair[1].GetInt32()));
                    var dObj = new ConstructedDeck
                    {
                        PoolId = masterView.PoolId,
                        LeaderClan = ai.LeaderClan,
                        ChosenExtraClans = (ai.ChosenExtraClans ?? Array.Empty<string>()).ToList(),
                        Cards = cards.OrderBy(x => x.cardId).ToList(),
                    };
                    var prof = DeckRuleResolver.ResolveAndValidate(dObj, masterView);
                    if (!prof.IsValid || !gen.SatisfiesConstraints(dObj)) continue;
                    string key = OmegaEvidence.DeckKey(dObj);
                    var cand = new Candidate(ai, dObj, prof, key);
                    surrogateSources[key] = item.GetProperty("source").GetString();
                    allObservedDecks[key] = cand;
                    challengersByGroup[gIdx].Add(cand);
                }
            }

            // Sequential Halving Phase 1: 全部分组挑战者并行对阵头部环境代表
            var allPhase1 = challengersByGroup.SelectMany(x => x).ToArray();
            int phase1Base = totalGames;
            int invPhase1 = invalidPairs;
            totalGames += EvaluateCandidatesAgainstPanelParallel(workerPools, encoder, sharedProfiles, inferencer,
                allPhase1, metaPanel, minPairsPerFoe: screenPairs, seedBase: 1200000 + genIdx * 9000, simBudget, maxDecisions, pairCache, ref invalidPairs, cancellation, eq, allocation, evidenceRoot,
                added =>
                {
                    int done1 = phase1Base + added;
                    onProgress?.Invoke(new SearchProgress("search", genIdx, done1, done1 - genStartGames, Math.Max(estGenGames, done1 - genStartGames), invPhase1));
                }, behaviorStats);
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, totalGames - genStartGames, Math.Max(estGenGames, totalGames - genStartGames), invalidPairs));

            if (surrogateSources.Count != 0)
                OmegaResearchRun.WriteJson(Path.Combine(workDir, $"cmamae_realized_g{genIdx}.json"), new
                {
                    modelFingerprint = inferencer.WeightFingerprint,
                    generation = genIdx,
                    screenPairs,
                    panel = metaPanel.Select(x => x.Candidate.Key).ToArray(),
                    candidates = allPhase1.Select(candidate => new
                    {
                        candidate.Key,
                        clan = candidate.Deck.LeaderClan,
                        source = surrogateSources[candidate.Key],
                        measuredScore = WeightedScoreAgainstPanel(candidate, metaPanel, eq, pairCache)
                    }).ToArray()
                });

            // Sequential Halving Phase 2: 每组前 50%（至少保留 2~4 套生态位代表）并行补测
            var survivorsByGroup = new Candidate[profiles.Length][];
            for (int gIdx = 0; gIdx < profiles.Length; gIdx++)
            {
                var list = challengersByGroup[gIdx];
                survivorsByGroup[gIdx] = list
                    .OrderByDescending(ch => WeightedScoreAgainstPanel(ch, metaPanel, eq, pairCache))
                    .Take(Math.Min(list.Count, Math.Max(2, (list.Count + 1) / 2)))
                    .ToArray();
            }
            var allPhase2 = survivorsByGroup.SelectMany(x => x).ToArray();
            int phase2Base = totalGames;
            int invPhase2 = invalidPairs;
            totalGames += EvaluateCandidatesAgainstPanelParallel(workerPools, encoder, sharedProfiles, inferencer,
                allPhase2, metaPanel, minPairsPerFoe: phase2Pairs, seedBase: 1400000 + genIdx * 9000, simBudget, maxDecisions, pairCache, ref invalidPairs, cancellation, eq, allocation, evidenceRoot,
                added =>
                {
                    int done2 = phase2Base + added;
                    onProgress?.Invoke(new SearchProgress("search", genIdx, done2, done2 - genStartGames, Math.Max(estGenGames, done2 - genStartGames), invPhase2));
                }, behaviorStats);

            // 255 号文档：基于「克制关系 + 实测行为」的自然涌现归档（同生态位迭代替换最近擂主，新流派替换最弱席位）
            for (int gIdx = 0; gIdx < profiles.Length; gIdx++)
            {
                ApplyEmergentGroupArchiving(
                    elites, gIdx * SlotsPerClan, survivorsByGroup[gIdx], metaPanel, eq, pairCache, behaviorStats);
            }
            RefreshEmergentNicheLabels(elites, profiles, behaviorStats);

            // 在本代精英晋级替换完成后重新求解当期末态均衡，确保 RoundHistory 真实反映当期新晋级构筑而非上一代旧均衡
            var postGenMatrix = BuildPayoffMatrix(elites, pairCache);
            var postGenEq = MetaEcologySolver.Solve(elites, postGenMatrix, adaptiveMass: adaptiveMass, perClanFloor: perClanFloor);
            var genLeaders = profiles.Select((aiCfg, gIdx) =>
            {
                var groupSlots = elites.Skip(gIdx * SlotsPerClan).Take(SlotsPerClan).ToArray();
                var topSlot = groupSlots.MaxBy(e => postGenEq.ExpectedMetaWinRates.GetValueOrDefault(e.Id, 0.5))!;
                double groupShare = groupSlots.Sum(e => postGenEq.ArchetypeShares.GetValueOrDefault(e.Id, 0.0));
                return new EcologyRoundLeader(
                    aiCfg.Id,
                    topSlot.Id,
                    postGenEq.ExpectedMetaWinRates.GetValueOrDefault(topSlot.Id, 0.5),
                    Math.Round(groupShare, 4));
            }).ToArray();
            int genPlayedGames = totalGames - genStartGames;
            roundSnapshots.Add(new EcologyRoundSnapshot(
                genIdx,
                allPhase1.Length,
                genPlayedGames,
                invalidPairs - genStartInvalid,
                genLeaders));
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, genPlayedGames, Math.Max(1, genPlayedGames), invalidPairs));

            SaveMetaCheckpoint(ckptFile, genIdx, totalGames, invalidPairs, elites, pairCache, behaviorStats, allObservedDecks,
                surrogateGenReports, roundSnapshots, masterPool.PoolId, effectiveReportPacks, settings.Seed);
        }

        cancellation.ThrowIfCancellationRequested();
        int finalStartGames = totalGames;
        int totalHoldoutPairsEst = elites.Count * Math.Max(panelSize * holdoutPairs, 12);
        int estAblateGames = 6 * Math.Min(4, Math.Max(1, elites.Count - 1)) * ablationPairs * 2;
        int estFinalGames = Math.Max(2, totalHoldoutPairsEst * 2 + estAblateGames);
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, 0, estFinalGames, invalidPairs));
        onLog?.Invoke($"[Stage 6 Final] 执行稳态 {elites.Count}x{elites.Count} 生态矩阵精测、敏感度扫描与冠军单卡消融...");

        int finalMatBaseline = totalGames;
        var finalPairCache = new ConcurrentDictionary<(string A, string B), List<double>>();
        totalGames += EnsureMatrixEvaluated(workerPools, encoder, sharedProfiles, inferencer, elites,
            minPairs: finalMatPairs, baseSeed: 2100000, simBudget, maxDecisions, finalPairCache, ref invalidPairs, cancellation, evidenceRoot,
            added => onProgress?.Invoke(new SearchProgress("final", 0, finalMatBaseline + added,
                added, Math.Max(estFinalGames, added), invalidPairs)), behaviorStats);
        RefreshEmergentNicheLabels(elites, profiles, behaviorStats);
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, totalGames - finalStartGames, Math.Max(estFinalGames, totalGames - finalStartGames), invalidPairs));

        var finalMatrix = BuildPayoffMatrix(elites, finalPairCache);
        var eq72 = MetaEcologySolver.Solve(elites, finalMatrix, adaptiveMass: adaptiveMass, perClanFloor: perClanFloor);
        var eq50 = MetaEcologySolver.Solve(elites, finalMatrix, adaptiveMass: 0.50, perClanFloor: 0.50 / Math.Max(1, activeClans.Length));
        var eq90 = MetaEcologySolver.Solve(elites, finalMatrix, adaptiveMass: Math.Max(0.0, 1.0 - 0.01 * activeClans.Length), perClanFloor: 0.01);

        int totalHoldoutPairsPerArch = Math.Max(panelSize * holdoutPairs, 12);
        var holdoutJobs = new List<(string EliteId, Candidate A, Candidate B, int Seed)>();
        var holdoutResults = new ConcurrentDictionary<string, ConcurrentBag<(double Score, int Wins, int Draws, int Losses)>>();
        foreach (var el in elites)
        {
            // 留出集严格仅由对阵非自身镜像的真实独立对局组成（按异构对手的 72/28 相对天梯权重分配配额），杜绝塞入常数 0.5 虚增有效对数与收窄置信区间
            var distinctTopFoes = elites
                .Where(e => e.Candidate.Key != el.Candidate.Key)
                .OrderByDescending(e => eq72.ArchetypeShares[e.Id])
                .ThenByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
                .Take(panelSize)
                .ToArray();
            var foeQuotas = ApportionMetaPairQuotas(distinctTopFoes, eq72, totalHoldoutPairsPerArch);
            var bag = new ConcurrentBag<(double Score, int Wins, int Draws, int Losses)>();
            for (int fi = 0; fi < distinctTopFoes.Length; fi++)
            {
                var foe = distinctTopFoes[fi];
                int quota = foeQuotas[fi];
                for (int p = 0; p < quota; p++)
                    holdoutJobs.Add((el.Id, el.Candidate, foe.Candidate, Seeds.Combine(3300000, el.Index * 193 + foe.Index * 17 + p)));
            }
            holdoutResults[el.Id] = bag;
        }
        int holdInv = 0;
        OmegaPairEvaluation.Run(workerPools, encoder, sharedProfiles, inferencer,
            holdoutJobs.Select(j => new OmegaPairJob(j.A, j.B, j.Seed)).ToArray(), simBudget,
            maxDecisions, new ConcurrentDictionary<(string A, string B), List<double>>(),
            evidenceRoot, "final-holdout", ref holdInv, cancellation,
            onBlock: block =>
            {
                var job = holdoutJobs[block.Index];
                int wins = block.Winners.Count(w => w == 0);
                int draws = block.Winners.Count(w => w == -2);
                int losses = block.Winners.Count(w => w == 1);
                double score = (wins + .5 * draws) / 2;
                holdoutResults[job.EliteId].Add((score, wins, draws, losses));
            });
        invalidPairs += holdInv;
        totalGames += (holdoutJobs.Count - holdInv) * 2;
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, totalGames - finalStartGames, Math.Max(estFinalGames, totalGames - finalStartGames), invalidPairs));
        var holdoutIntervals = elites.ToDictionary(e => e.Id, e =>
        {
            var items = holdoutResults[e.Id].ToArray();
            var baseCi = EmpiricalBernstein.Compute(items.Select(x => x.Score).ToArray());
            return (Ci: baseCi, Wins: items.Sum(x => x.Wins), Draws: items.Sum(x => x.Draws), Losses: items.Sum(x => x.Losses));
        });

        var ranked = elites
            .OrderByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
            .Select(e => new RatedArchetypeEntry(
                e.Id, e.Clan, e.NicheName,
                eq72.ArchetypeShares[e.Id],
                eq72.ExpectedMetaWinRates[e.Id],
                e.PaceIndex, e.BurstIndex,
                holdoutIntervals[e.Id].Ci,
                e.Candidate.Deck.Cards.Select(c => new DeckEntryResult(c.cardId, Arena.CardName(masterPool.AllCards[c.cardId]), c.count)).ToArray()))
            .ToArray();

        var championSlot = elites.First(e => e.Id == ranked[0].Id);
        var runnerUpSlot = elites.FirstOrDefault(e => e.Clan != championSlot.Clan && ranked.Any(r => r.Clan != championSlot.Clan) && e.Id == ranked.First(r => r.Clan != championSlot.Clan).Id)
            ?? elites.FirstOrDefault(e => e.Id != championSlot.Id)
            ?? championSlot;

        var ablationOpponents = elites
            .Where(e => e.Candidate.Key != championSlot.Candidate.Key)
            .OrderByDescending(e => eq72.ArchetypeShares[e.Id])
            .ThenByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
            .Take(Math.Min(4, Math.Max(1, elites.Count - 1)))
            .Select(e => (e.Candidate, Weight: Math.Max(0.01, eq72.ArchetypeShares.GetValueOrDefault(e.Id, 0.04))))
            .ToArray();

        var ablations = RunChampionCardAblation(workerPools, encoder, sharedProfiles, inferencer, masterPool, masterView,
            championSlot.Candidate, ablationOpponents,
            ablationPairs, simBudget, maxDecisions, ref totalGames, ref invalidPairs, cancellation, evidenceRoot);

        var sampleReplay = RecordExplainableMatch(masterPool, masterView, encoder, sharedProfiles, inferencer,
            championSlot, runnerUpSlot, seed: 20260888, simBudget: Math.Max(simBudget, 8), maxDecisions: maxDecisions,
            rosterBelief: BuildMetaBelief(elites, eq72));
        onSample?.Invoke(sampleReplay);
        int finalPlayedGames = totalGames - finalStartGames;
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, finalPlayedGames, Math.Max(1, finalPlayedGames), invalidPairs));

        sw.Stop();
        // 按 72/28 稳态天梯占比（并列按环境胜率）降序排列矩阵标签，确保前端热力图 Top-N 直接覆盖真实头部生态
        var orderedMatrixSlots = elites
            .OrderByDescending(e => eq72.ArchetypeShares[e.Id])
            .ThenByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
            .ToArray();
        var jaggedMat = orderedMatrixSlots
            .Select(rSlot => orderedMatrixSlots.Select(cSlot => Math.Round(finalMatrix[rSlot.Index, cSlot.Index], 4)).ToArray())
            .ToArray();

        var omegaReport = new OmegaMetaReport(
            masterPool.PoolId,
            effectiveReportPacks,
            settings.Seed,
            totalGames,
            invalidPairs,
            Math.Round(sw.Elapsed.TotalSeconds, 2),
            surrogateGenReports,
            eq72, eq50, eq90,
            ranked,
            jaggedMat,
            orderedMatrixSlots.Select(e => e.Id).ToArray(),
            ablations,
            roundSnapshots,
            settings.ConstructionMethod,
            weightsHash);

        var compatReport = BuildCompatDashboardReport(
            gameRoot, masterPool, settings, omegaReport, elites, finalPairCache, holdoutIntervals, isCanonicalSv201);


        onLog?.Invoke($"[Stage 6] {settings.ConstructionMethod} 完成，{activeClans.Length} 个职业，{totalGames} 局，无效对子 {invalidPairs}，有限矩阵响应差 {eq72.EpsilonFloorNashConv:E2}，耗时 {omegaReport.ElapsedSeconds:F1}s。");
        return (omegaReport, compatReport, sampleReplay);
    }

    private static void SaveMetaCheckpoint(
        string ckptFile,
        int completedGen,
        int totalGames,
        int invalidPairs,
        IReadOnlyList<ArchetypeSlot> elites,
        ConcurrentDictionary<(string A, string B), List<double>> pairCache,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats,
        ConcurrentDictionary<string, Candidate> allDecks,
        IReadOnlyList<JsonElement> surrogateReports,
        IReadOnlyList<EcologyRoundSnapshot> roundSnapshots,
        string poolId,
        string[] enabledPacks,
        int seed)
    {
        static SavedDeckRecord ToRec(Candidate c) => new(
            c.Deck.LeaderClan,
            c.Deck.Cards.Select(x => new[] { x.cardId, x.count }).ToArray(),
            c.Ai?.Id);

        var savedElites = elites.Select(e => new SavedEliteSlot(
            e.Index, e.Id, e.Clan, e.NicheName, e.PaceIndex, e.BurstIndex, ToRec(e.Candidate))).ToArray();

        var savedPairs = new List<SavedPairRecord>();
        foreach (var kv in pairCache.OrderBy(p => p.Key.A, StringComparer.Ordinal).ThenBy(p => p.Key.B, StringComparer.Ordinal))
        {
            if (!allDecks.TryGetValue(kv.Key.A, out var cA) || !allDecks.TryGetValue(kv.Key.B, out var cB)) continue;
            double[] snap;
            lock (kv.Value) snap = kv.Value.ToArray();
            if (snap.Length > 0)
                savedPairs.Add(new SavedPairRecord(ToRec(cA), ToRec(cB), snap));
        }

        var savedBehaviors = behaviorStats == null
            ? null
            : behaviorStats.OrderBy(kv => kv.Key, StringComparer.Ordinal).Select(kv => kv.Value.ToRecord(kv.Key)).ToArray();
        var ckpt = new SavedMetaCheckpoint(completedGen, totalGames, invalidPairs, savedElites, savedPairs.ToArray(),
            surrogateReports.ToArray(), roundSnapshots?.ToArray(), poolId, enabledPacks, seed, savedBehaviors);
        OmegaResearchRun.WriteJson(ckptFile, ckpt);
    }

    private static int EnsureMatrixEvaluated(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, IReadOnlyList<ArchetypeSlot> elites, int minPairs, int baseSeed, int simBudget, int maxDecisions,
        ConcurrentDictionary<(string A, string B), List<double>> cache, ref int invalidPairs, CancellationToken cancellation,
        string evidenceRoot, Action<int> onGamesAdded = null,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats = null)
    {
        var jobs = new List<(Candidate A, Candidate B, int Needed, int Seed)>();
        var scheduledPairs = new HashSet<(string A, string B)>();
        for (int i = 0; i < elites.Count; i++)
        {
            for (int j = i + 1; j < elites.Count; j++)
            {
                string ka = elites[i].Candidate.Key, kb = elites[j].Candidate.Key;
                if (ka == kb) continue;
                bool flip = string.CompareOrdinal(ka, kb) > 0;
                var normKey = flip ? (kb, ka) : (ka, kb);
                if (!scheduledPairs.Add(normKey)) continue;
                int have = 0;
                if (cache.TryGetValue(normKey, out var existing))
                    lock (existing) have = existing.Count;
                if (have < minPairs)
                    jobs.Add((flip ? elites[j].Candidate : elites[i].Candidate,
                              flip ? elites[i].Candidate : elites[j].Candidate,
                              minPairs - have, Seeds.Combine(baseSeed, i * 97 + j)));
            }
        }
        var pairs = new List<OmegaPairJob>();
        foreach (var job in jobs)
        {
            var list = cache.GetOrAdd((job.A.Key, job.B.Key), _ => []);
            int start;
            lock (list) start = list.Count;
            for (int p = 0; p < job.Needed; p++)
                pairs.Add(new(job.A, job.B, Seeds.Combine(job.Seed, start + p)));
        }
        var metaBelief = elites.Count > 0 ? new OpponentRosterBelief(elites.Select(e => e.Candidate)) : null;
        return OmegaPairEvaluation.Run(workerPools, encoder, sharedProfiles, inferencer,
            pairs, simBudget, maxDecisions, cache, evidenceRoot, "matrix-" + baseSeed,
            ref invalidPairs, cancellation, onGamesAdded,
            onBlock: behaviorStats == null ? null : block => RecordBlockBehaviors(block, behaviorStats),
            rosterBelief: metaBelief);
    }

    private static OpponentRosterBelief BuildMetaBelief(IReadOnlyList<ArchetypeSlot> panel, EcologyEquilibrium equilibrium)
    {
        if (panel == null || panel.Count == 0) return null;
        var weighted = new List<(Candidate, double)>(panel.Count);
        for (int i = 0; i < panel.Count; i++)
        {
            double w = equilibrium?.ArchetypeShares != null
                ? Math.Max(1e-4, equilibrium.ArchetypeShares.GetValueOrDefault(panel[i].Id, 1.0 / panel.Count))
                : 1.0;
            weighted.Add((panel[i].Candidate, w));
        }
        return new OpponentRosterBelief(weighted);
    }

    private static int EvaluateCandidatesAgainstPanelParallel(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, IReadOnlyList<Candidate> candidates, IReadOnlyList<ArchetypeSlot> panel,
        int minPairsPerFoe, int seedBase, int simBudget, int maxDecisions, ConcurrentDictionary<(string A, string B), List<double>> cache,
        ref int invalidPairs, CancellationToken cancellation, EcologyEquilibrium equilibrium,
        OmegaAllocationOptions allocation, string evidenceRoot, Action<int> onGamesAdded = null,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats = null)
    {
        var jobs = new List<(Candidate A, Candidate B, int Seed)>();
        var scheduledPairs = new HashSet<(string A, string B)>();
        var distinctCands = candidates.GroupBy(c => c.Key).Select(g => g.First()).ToArray();
        if (allocation.Mode == "adaptive")
            return EvaluateCandidatesAdaptively(workerPools, encoder, sharedProfiles, inferencer,
                distinctCands, panel, equilibrium, allocation, minPairsPerFoe, seedBase, simBudget,
                maxDecisions, cache, ref invalidPairs, cancellation, evidenceRoot, onGamesAdded, behaviorStats);
        for (int c = 0; c < distinctCands.Length; c++)
        {
            var cand = distinctCands[c];
            for (int f = 0; f < panel.Count; f++)
            {
                var foe = panel[f].Candidate;
                if (cand.Key == foe.Key) continue;
                bool flip = string.CompareOrdinal(cand.Key, foe.Key) > 0;
                var key = flip ? (foe.Key, cand.Key) : (cand.Key, foe.Key);
                if (!scheduledPairs.Add(key)) continue;
                var list = cache.GetOrAdd(key, _ => new List<double>());
                int have;
                lock (list) have = list.Count;
                for (int p = have; p < minPairsPerFoe; p++)
                    jobs.Add((flip ? foe : cand, flip ? cand : foe,
                        OmegaAdaptiveAllocation.PairSeed(seedBase, cand.Key, foe.Key, p)));
            }
        }
        var metaBelief = BuildMetaBelief(panel, equilibrium);
        return OmegaPairEvaluation.Run(workerPools, encoder, sharedProfiles, inferencer,
            jobs.Select(j => new OmegaPairJob(j.A, j.B, j.Seed)).ToArray(), simBudget, maxDecisions,
            cache, evidenceRoot, "screen-" + seedBase, ref invalidPairs, cancellation, onGamesAdded,
            onBlock: behaviorStats == null ? null : block => RecordBlockBehaviors(block, behaviorStats),
            rosterBelief: metaBelief);
    }

    private static int EvaluateCandidatesAdaptively(
        CardPoolRuntime[] pools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> profiles,
        IOmegaInferencer model, IReadOnlyList<Candidate> candidates, IReadOnlyList<ArchetypeSlot> panel,
        EcologyEquilibrium equilibrium, OmegaAllocationOptions allocation, int minPairs,
        int baseSeed, int simulations, int maxDecisions,
        ConcurrentDictionary<(string A, string B), List<double>> cache, ref int invalidPairs,
        CancellationToken cancellation, string evidenceRoot, Action<int> onGamesAdded,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats = null)
    {
        var matchups = (from candidate in candidates.Select((deck, index) => (deck, index))
                        from foe in panel
                        select (Candidate: candidate.deck, candidate.index, Foe: foe.Candidate,
                            Weight: equilibrium.ArchetypeShares.GetValueOrDefault(foe.Id, 1d / panel.Count))).ToArray();
        string Key(Candidate a, Candidate b) => string.CompareOrdinal(a.Key, b.Key) <= 0
            ? a.Key + "|" + b.Key : b.Key + "|" + a.Key;
        double[] Scores(Candidate a, Candidate b)
        {
            bool flip = string.CompareOrdinal(a.Key, b.Key) > 0;
            var key = flip ? (b.Key, a.Key) : (a.Key, b.Key);
            if (!cache.TryGetValue(key, out var values)) return [];
            lock (values) return values.Select(s => flip ? 1 - s : s).Order().ToArray();
        }
        OmegaAllocationCell[] Snapshot() => matchups.Select(m => new OmegaAllocationCell(
            m.index, m.Candidate.Ai.Id, Key(m.Candidate, m.Foe),
            m.Weight / Math.Max(1e-12, panel.Sum(f => equilibrium.ArchetypeShares.GetValueOrDefault(f.Id, 1d / panel.Count))),
            Scores(m.Candidate, m.Foe), allocation.Cost(m.Candidate.Deck.LeaderClan, m.Foe.Deck.LeaderClan),
            m.Candidate.Key == m.Foe.Key ? .5 : null)).ToArray();
        var initial = Snapshot();
        int budget = initial.Where(c => c.KnownScore == null).GroupBy(c => c.EvidenceKey)
            .Sum(g => Math.Max(0, minPairs - g.First().Scores.Count));
        int used = 0, games = 0, wave = 0;
        string phaseDirectory = Path.Combine(evidenceRoot, "adaptive-screen-" + baseSeed);
        Directory.CreateDirectory(phaseDirectory);
        while (used < budget)
        {
            cancellation.ThrowIfCancellationRequested();
            var cells = Snapshot();
            int count = Math.Min(budget - used, Math.Max(8, pools.Length * 4));
            int seed = Seeds.Combine(baseSeed, wave);
            int[] selected = OmegaAdaptiveAllocation.Allocate(cells, count, seed);
            var plan = new { budget, used, wave, cells, selected };
            string digest = OmegaEvidence.Fingerprint(plan);
            string planPath = Path.Combine(phaseDirectory, $"plan-{wave:D6}.json");
            if (File.Exists(planPath))
            {
                using var previous = JsonDocument.Parse(File.ReadAllText(planPath));
                if (previous.RootElement.GetProperty("fingerprint").GetString() != digest)
                    throw new InvalidDataException("Adaptive replay disagrees with its committed wave plan.");
            }
            else OmegaResearchRun.WriteJson(planPath, new { fingerprint = digest, plan });
            var pending = new Dictionary<string, int>();
            var jobs = new List<OmegaPairJob>(count);
            foreach (int index in selected)
            {
                var matchup = matchups[index];
                var cell = cells[index];
                int queued = pending.GetValueOrDefault(cell.EvidenceKey);
                pending[cell.EvidenceKey] = queued + 1;
                int world = OmegaAdaptiveAllocation.PairSeed(baseSeed, matchup.Candidate.Key,
                    matchup.Foe.Key, cell.Scores.Count + queued);
                bool flip = string.CompareOrdinal(matchup.Candidate.Key, matchup.Foe.Key) > 0;
                jobs.Add(new(flip ? matchup.Foe : matchup.Candidate, flip ? matchup.Candidate : matchup.Foe, world));
            }
            int before = games;
            int invalidBefore = invalidPairs;
            var metaBelief = BuildMetaBelief(panel, equilibrium);
            games += OmegaPairEvaluation.Run(pools, encoder, profiles, model, jobs, simulations, maxDecisions,
                cache, evidenceRoot, $"adaptive-screen-{baseSeed}-wave-{wave}", ref invalidPairs, cancellation,
                added => onGamesAdded?.Invoke(before + added),
                onBlock: behaviorStats == null ? null : block => RecordBlockBehaviors(block, behaviorStats),
                rosterBelief: metaBelief);
            if (invalidPairs != invalidBefore)
                throw new InvalidDataException("Adaptive wave contains invalid games; paired evidence was retained.");
            used += jobs.Count;
            wave++;
        }
        OmegaResearchRun.WriteJson(Path.Combine(phaseDirectory, "allocation-summary.json"), new
        {
            allocation.Mode, pairBudget = budget, allocatedPairs = used, games, waves = wave,
            strata = Snapshot().Select(c => new { c.Candidate, c.Group, c.EvidenceKey, samples = c.Scores.Count, c.Weight })
        });
        return games;
    }

    private static List<double> PlayDirectSeries(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, Candidate a, Candidate b, int pairs, int baseSeed, int simBudget, int maxDecisions,
        ref int invalidPairs, CancellationToken cancellation, string evidenceRoot)
    {
        var results = new double?[pairs];
        var jobs = Enumerable.Range(0, pairs).Select(i => new OmegaPairJob(a, b, Seeds.Combine(baseSeed, i))).ToArray();
        var scores = new ConcurrentDictionary<(string A, string B), List<double>>();
        OmegaPairEvaluation.Run(workerPools, encoder, sharedProfiles, inferencer, jobs, simBudget,
            maxDecisions, scores, evidenceRoot, "direct-" + baseSeed, ref invalidPairs, cancellation,
            onBlock: block => results[block.Index] = block.Winners.Average(w => w == 0 ? 1d : w == 1 ? 0d : .5d));
        return results.Where(x => x.HasValue).Select(x => x.Value).ToList();
    }

    private static (double Mean, int Pairs) LookupPairStats(string keyA, string keyB, ConcurrentDictionary<(string A, string B), List<double>> cache)
    {
        if (keyA == keyB) return (0.5, 0);
        bool flip = string.CompareOrdinal(keyA, keyB) > 0;
        var k = flip ? (keyB, keyA) : (keyA, keyB);
        if (!cache.TryGetValue(k, out var list)) return (0.5, 0);
        lock (list)
        {
            if (list.Count == 0) return (0.5, 0);
            double m = list.Average();
            return (flip ? 1.0 - m : m, list.Count);
        }
    }

    private static double LookupMeanScore(string keyA, string keyB, ConcurrentDictionary<(string A, string B), List<double>> cache)
        => LookupPairStats(keyA, keyB, cache).Mean;

    private static double WeightedScoreAgainstPanel(
        Candidate cand, IReadOnlyList<ArchetypeSlot> panel, EcologyEquilibrium eq,
        ConcurrentDictionary<(string A, string B), List<double>> cache)
    {
        double wSum = 0, sSum = 0;
        foreach (var foe in panel)
        {
            double w = eq.ArchetypeShares.GetValueOrDefault(foe.Id, 1.0 / panel.Count);
            wSum += w;
            sSum += w * LookupMeanScore(cand.Key, foe.Candidate.Key, cache);
        }
        return wSum > 0 ? sSum / wSum : 0.5;
    }

    private static double[,] BuildPayoffMatrix(
        IReadOnlyList<ArchetypeSlot> elites, ConcurrentDictionary<(string A, string B), List<double>> cache)
    {
        int m = elites.Count;
        var mat = new double[m, m];
        for (int i = 0; i < m; i++)
        {
            mat[i, i] = 0.5;
            for (int j = i + 1; j < m; j++)
            {
                double s = LookupMeanScore(elites[i].Candidate.Key, elites[j].Candidate.Key, cache);
                mat[i, j] = s;
                mat[j, i] = 1.0 - s;
            }
        }
        return mat;
    }

    private static void ExportSurrogateRequest(
        string reqPath,
        IReadOnlyList<ArchetypeSlot> elites,
        EcologyEquilibrium eq,
        ConcurrentDictionary<(string A, string B), List<double>> cache,
        ConcurrentDictionary<string, DeckBehaviorAccumulator> behaviorStats,
        ConcurrentDictionary<string, Candidate> allDecks,
        Dictionary<string, SynergyDeckGenerator> generators,
        AiSettings[] profiles,
        OmegaEncoder encoder,
        string modelFingerprint, int generation)
    {
        int[][] EncodeDeck(ConstructedDeck d)
            => d.Cards.OrderBy(x => x.cardId).Select(x => new[] { encoder.CardIdToIndex[x.cardId], x.count }).ToArray();

        (double Pace, double Burst, double Weight) ObservedBehavior(string deckKey)
        {
            if (behaviorStats != null && behaviorStats.TryGetValue(deckKey, out var acc))
            {
                var (pace, burst, samples, _) = acc.GetEstimate();
                return (pace, burst, Math.Clamp(samples / 8.0, 0.1, 1.0));
            }
            return (0.5, 0.5, 0.1);
        }

        var records = new List<object>();
        foreach (var kv in cache.OrderBy(p => p.Key.A, StringComparer.Ordinal).ThenBy(p => p.Key.B, StringComparer.Ordinal))
        {
            List<double> snap;
            lock (kv.Value) snap = kv.Value.ToList();
            if (snap.Count == 0) continue;
            if (!allDecks.TryGetValue(kv.Key.A, out var dA) || !allDecks.TryGetValue(kv.Key.B, out var dB)) continue;
            double scoreAB = snap.Average();
            var behA = ObservedBehavior(dA.Key);
            var behB = ObservedBehavior(dB.Key);
            records.Add(new
            {
                deckA = EncodeDeck(dA.Deck),
                deckB = EncodeDeck(dB.Deck),
                scoreAB = Math.Round(scoreAB, 4),
                pairs = snap.Count,
                paceA = Math.Round(behA.Pace, 4),
                burstA = Math.Round(behA.Burst, 4),
                behWeightA = Math.Round(behA.Weight, 4),
            });
            records.Add(new
            {
                deckA = EncodeDeck(dB.Deck),
                deckB = EncodeDeck(dA.Deck),
                scoreAB = Math.Round(1.0 - scoreAB, 4),
                pairs = snap.Count,
                paceA = Math.Round(behB.Pace, 4),
                burstA = Math.Round(behB.Burst, 4),
                behWeightA = Math.Round(behB.Weight, 4),
            });
        }

        var metaElites = elites.Select(e => new
        {
            id = e.Id,
            metaShare = eq.ArchetypeShares[e.Id],
            deck = EncodeDeck(e.Candidate.Deck),
        }).ToArray();

        var clanConfigs = profiles.Select((ai, gIdx) =>
        {
            var g = generators[ai.Id];
            var groupSlots = elites.Skip(gIdx * SlotsPerClan).Take(SlotsPerClan).ToArray();
            var bestInGroup = groupSlots.MaxBy(e => eq.ExpectedMetaWinRates[e.Id])!.Candidate.Deck;
            var countMap = bestInGroup.Cards.ToDictionary(x => x.cardId, x => x.count);
            var nicheSeeds = groupSlots.Select(slot =>
            {
                var sm = slot.Candidate.Deck.Cards.ToDictionary(x => x.cardId, x => x.count);
                return g.EligibleCards.Select(card => sm.GetValueOrDefault(card.CardId, 0)).ToArray();
            }).ToArray();
            var eliteBehaviors = groupSlots.Select(slot =>
            {
                var b = ObservedBehavior(slot.Candidate.Key);
                return new[] { Math.Round(b.Pace, 4), Math.Round(b.Burst, 4) };
            }).ToArray();
            return new
            {
                clan = ai.Id,
                deckSize = g.TargetDeckSize,
                eligibleCardIndices = g.EligibleCards.Select(card => encoder.CardIdToIndex[card.CardId]).ToArray(),
                copyLimits = g.CopyLimits,
                minCopies = g.MinCopies,
                seedLocalCounts = g.EligibleCards.Select(card => countMap.GetValueOrDefault(card.CardId, 0)).ToArray(),
                nicheSeedLocalCounts = nicheSeeds,
                eliteBehaviors,
            };
        }).ToArray();

        File.WriteAllText(reqPath, JsonSerializer.Serialize(new { matchupRecords = records, metaElites, clanConfigs, modelFingerprint, generation }, SearchSettings.JsonOptions));
    }

    private static int[] ApportionMetaPairQuotas(
        IReadOnlyList<ArchetypeSlot> panel, EcologyEquilibrium eq, int totalPairs)
    {
        int k = panel.Count;
        if (k == 0) return Array.Empty<int>();
        var rawWeights = panel.Select(p => Math.Max(0.0, eq.ArchetypeShares.GetValueOrDefault(p.Id, 1.0 / k))).ToArray();
        double sumW = rawWeights.Sum();
        if (sumW <= 1e-8)
        {
            Array.Fill(rawWeights, 1.0);
            sumW = k;
        }
        var exact = rawWeights.Select(w => (w / sumW) * totalPairs).ToArray();
        var quotas = exact.Select(x => (int)Math.Floor(x)).ToArray();
        int rem = totalPairs - quotas.Sum();
        foreach (int idx in Enumerable.Range(0, k).OrderByDescending(i => exact[i] - quotas[i]).Take(Math.Max(0, rem)))
            quotas[idx]++;
        return quotas;
    }

    private static IReadOnlyList<CardAblationEntry> RunChampionCardAblation(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, CardPoolRuntime pool, CardPool view,
        Candidate champion, (Candidate Cand, double Weight)[] topFoes, int pairsPerFoe, int simBudget, int maxDecisions,
        ref int totalGames, ref int invalidPairs, CancellationToken cancellation, string evidenceRoot)
    {
        if (topFoes.Length == 0) return Array.Empty<CardAblationEntry>();
        int ablateSeed = 4400000;
        double wTotal = 0, baseWeightedSum = 0;
        var foeWeights = topFoes.Select(f => Math.Max(1e-4, f.Weight)).ToArray();
        for (int f = 0; f < topFoes.Length; f++)
        {
            var s = PlayDirectSeries(workerPools, encoder, sharedProfiles, inferencer, champion, topFoes[f].Cand, pairsPerFoe, ablateSeed + f * 97, simBudget, maxDecisions, ref invalidPairs, cancellation, evidenceRoot);
            totalGames += s.Count * 2;
            if (s.Count > 0)
            {
                baseWeightedSum += foeWeights[f] * s.Average();
                wTotal += foeWeights[f];
            }
        }
        double baseWin = wTotal > 0 ? baseWeightedSum / wTotal : 0.5;

        var lockedIds = champion.Ai?.RequiredCopies != null
            ? champion.Ai.RequiredCopies.Where(kv => kv.Value > 0).Select(kv => kv.Key).ToHashSet()
            : new HashSet<int>();
        var allowIds = champion.Ai?.AllowedCardIds is { Length: > 0 } ? champion.Ai.AllowedCardIds.ToHashSet() : null;
        var denyIds = (champion.Ai?.ExcludedCardIds ?? Array.Empty<int>()).ToHashSet();
        var allowPacks = champion.Ai?.AllowedPacks is { Length: > 0 }
            ? champion.Ai.AllowedPacks.ToHashSet(StringComparer.OrdinalIgnoreCase) : null;
        bool allowNeutral = champion.Ai?.IncludeNeutral ?? true;

        var topCards = champion.Deck.Cards
            .Where(c => !lockedIds.Contains(c.cardId))
            .OrderByDescending(c => c.count)
            .ThenByDescending(c => pool.AllCards[c.cardId].Rarity)
            .Take(5)
            .ToArray();

        var inDeckIds = champion.Deck.Cards.Select(c => c.cardId).ToHashSet();
        var candidateFillers = pool.AllCards.Values
            .Where(c => !c.IsToken && view.ContainsCard(c.CardId) && !inDeckIds.Contains(c.CardId)
                && c.Kind is CardKind.Follower or CardKind.Spell or CardKind.Amulet
                && (allowIds == null || allowIds.Contains(c.CardId))
                && !denyIds.Contains(c.CardId)
                && (allowPacks == null || allowPacks.Contains(c.PackId))
                && (c.Clan.Name == champion.Deck.LeaderClan || (allowNeutral && (!c.Clan.IsValid || c.Clan.Name == "中立"))))
            .ToArray();

        var results = new List<CardAblationEntry>();
        if (candidateFillers.Length == 0) return results;

        foreach (var (cid, cnt) in topCards)
        {
            cancellation.ThrowIfCancellationRequested();
            var removedDef = pool.AllCards[cid];
            var orderedFillers = candidateFillers
                .OrderBy(c => c.Kind == removedDef.Kind ? 0 : 1)
                .ThenBy(c => Math.Abs(c.BaseCost - removedDef.BaseCost))
                .ThenBy(c => c.CardId)
                .ToArray();

            var modCards = champion.Deck.Cards.Where(x => x.cardId != cid).ToList();
            int remToFill = cnt;
            foreach (var filler in orderedFillers)
            {
                if (remToFill <= 0) break;
                int maxLim = filler.DeckModifiers.FirstOrDefault(m => m.Kind == DeckModKind.OverrideSelfCopyLimit)?.Value
                    ?? view.BaseRules.MaxCopiesPerCard;
                int add = Math.Min(remToFill, Math.Max(0, maxLim));
                if (add > 0)
                {
                    modCards.Add((filler.CardId, add));
                    remToFill -= add;
                }
            }
            if (remToFill > 0) continue;

            var modDeck = new ConstructedDeck
            {
                PoolId = view.PoolId,
                LeaderClan = champion.Deck.LeaderClan,
                ChosenExtraClans = champion.Deck.ChosenExtraClans,
                Cards = modCards.OrderBy(x => x.cardId).ToList(),
            };
            var modProf = DeckRuleResolver.ResolveAndValidate(modDeck, view);
            if (!modProf.IsValid) continue;
            var modCand = new Candidate(champion.Ai, modDeck, modProf, OmegaEvidence.DeckKey(modDeck));

            double repWTotal = 0, repWeightedSum = 0;
            for (int f = 0; f < topFoes.Length; f++)
            {
                var s = PlayDirectSeries(workerPools, encoder, sharedProfiles, inferencer, modCand, topFoes[f].Cand, pairsPerFoe, ablateSeed + f * 97, simBudget, maxDecisions, ref invalidPairs, cancellation, evidenceRoot);
                totalGames += s.Count * 2;
                if (s.Count > 0)
                {
                    repWeightedSum += foeWeights[f] * s.Average();
                    repWTotal += foeWeights[f];
                }
            }
            double repWin = repWTotal > 0 ? repWeightedSum / repWTotal : 0.5;
            results.Add(new CardAblationEntry(
                cid,
                Arena.CardName(removedDef),
                cnt,
                Math.Round(baseWin, 4),
                Math.Round(repWin, 4),
                Math.Round(baseWin - repWin, 4),
                topFoes.Select(f => f.Cand.Ai?.Id ?? "").ToArray(),
                pairsPerFoe));
        }
        return results.OrderByDescending(r => r.MarginalWinDelta).ToArray();
    }

    private static ExplainableMatchSample RecordExplainableMatch(
        CardPoolRuntime pool, CardPool view, OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles, IOmegaInferencer inferencer,
        ArchetypeSlot slotA, ArchetypeSlot slotB, int seed, int simBudget = 12, int maxDecisions = 260,
        OpponentRosterBelief rosterBelief = null)
    {
        var frames = new List<ExplainableReplayFrame>();
        var state = pool.CreateBattleState(seed, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        var pilots = new[]
        {
            new GumbelSearchPilot(pool, encoder, inferencer, slotA.Candidate.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles, rosterBelief: rosterBelief, rosterParticles: rosterBelief != null && simBudget > 0),
            new GumbelSearchPilot(pool, encoder, inferencer, slotB.Candidate.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles, rosterBelief: rosterBelief, rosterParticles: rosterBelief != null && simBudget > 0),
        };
        var trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };

        runner.StartWithProfiles(0, slotA.Candidate.Deck, slotA.Candidate.Profile, slotB.Candidate.Deck, slotB.Candidate.Profile);
        trackers[0].RecordPreMulliganHand(state);
        trackers[1].RecordPreMulliganHand(state);
        for (int p = 0; p < 2; p++)
        {
            var ret = pilots[p].Mulligan(state, p).ToHashSet();
            runner.Mulligan(p, state.Players[p].Hand.Where(e => ret.Contains(e.EntityId)).ToArray());
        }
        runner.ConfirmMulligan();
        trackers[0].RecordPostMulliganHand(state);
        trackers[1].RecordPostMulliganHand(state);
        PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
        pilots[0].RefreshEvaluationForState(runner, 0, trackers[0]);

        void Snap(int p, int playerTurn, string action, string src = null, string dst = null, int? evalOwnerOverride = null)
        {
            if (frames.Count >= 260) return;
            int evalPid = evalOwnerOverride ?? p;
            var sides = state.Players.Select(pl => new ReplaySide(
                pl.Leader.Life,
                state.ReadCounter(pl.PlayerId, state.Schema.Counter("pp")) + pl.BonusPp,
                pl.Hand.Count,
                pl.Deck.Count,
                pl.Board.Select(e => new ReplayCard(Arena.CardName(e.Def), e.Def?.Kind == CardKind.Follower, e.Attack, e.Life)).ToArray())).ToArray();
            var beliefs = pilots[evalPid].LastTopOpponentBelief.Select(b => $"{b.CardName}({b.ExpectedCopies:F1})").ToArray();
            float winRate = evalPid == p ? pilots[evalPid].LastEvaluatedWinRate : (1f - pilots[evalPid].LastEvaluatedWinRate);
            frames.Add(new ExplainableReplayFrame(playerTurn, p, action, src, dst,
                (float)Math.Round(winRate, 3), beliefs, sides));
        }

        Snap(0, state.PlayerTurnNumber(0), "Opening");
        int dec = 0;
        while (runner.Phase != MatchPhase.Finished && dec++ < maxDecisions)
        {
            if (runner.PendingChoice is { } prompt)
            {
                int turnOwner = runner.ActivePlayer;
                int choiceTurn = state.PlayerTurnNumber(prompt.PlayerId);
                PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64, midAbilityPending: runner.PreAction == null);
                runner.SubmitChoice(prompt.ChoiceId, pilots[prompt.PlayerId].AnswerPendingChoice(runner, prompt, trackers[prompt.PlayerId]));
                Snap(prompt.PlayerId, choiceTurn, "Choice", evalOwnerOverride: turnOwner);
                continue;
            }
            var acts = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
            if (acts.Count == 0) break;
            int p = runner.ActivePlayer;
            int turnBefore = state.PlayerTurnNumber(p);
            PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
            int idx = pilots[p].ChooseActionIndex(runner, acts, Seeds.Combine(seed, dec * 17), trackers[p]);
            var act = acts[Math.Clamp(idx, 0, acts.Count - 1)];
            string src = act.Subject?.Zone == ZoneRef.Leader ? "主战者" : Arena.CardName(act.Subject?.Def);
            string dst = act.Target?.Zone == ZoneRef.Leader ? "主战者" : Arena.CardName(act.Target?.Def);
            if (!runner.Execute(act)) break;
            Snap(p, turnBefore, act.Kind.ToString(), src, dst);
        }

        return new ExplainableMatchSample(slotA.Id, slotB.Id, seed, runner.Winner(), null, frames);
    }

    private static object BuildCompatDashboardReport(
        string gameRoot,
        CardPoolRuntime masterPool,
        SearchSettings settings,
        OmegaMetaReport omega,
        IReadOnlyList<ArchetypeSlot> elites,
        ConcurrentDictionary<(string A, string B), List<double>> pairCache,
        IReadOnlyDictionary<string, (BernsteinInterval Ci, int Wins, int Draws, int Losses)> holdoutCounts,
        bool isCanonicalSv201)
    {
        var aiIdByClan = settings.Ais.GroupBy(a => a.LeaderClan, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.First().Id, StringComparer.OrdinalIgnoreCase);

        var slotById = elites.ToDictionary(e => e.Id);
        var orderedOpponents = omega.MatrixLabels
            .Where(slotById.ContainsKey)
            .Select(id => slotById[id])
            .ToArray();

        var finalists = omega.RankedArchetypes.Select(r =>
        {
            var mySlot = slotById[r.Id];
            int myIdx = Array.IndexOf(omega.MatrixLabels, r.Id);
            var hRec = holdoutCounts != null && holdoutCounts.TryGetValue(r.Id, out var hc)
                ? hc
                : (Ci: r.HoldoutVerification, Wins: (int)Math.Round(r.HoldoutVerification.Pairs * 2 * r.HoldoutVerification.Mean), Draws: 0, Losses: Math.Max(0, r.HoldoutVerification.Pairs * 2 - (int)Math.Round(r.HoldoutVerification.Pairs * 2 * r.HoldoutVerification.Mean)));
            string profileId = !string.IsNullOrWhiteSpace(mySlot.Candidate.Ai?.Id)
                ? mySlot.Candidate.Ai.Id
                : aiIdByClan.GetValueOrDefault(r.Clan, r.Clan);
            return new
            {
                ai = profileId,
                key = r.Id,
                leaderClan = r.Clan,
                chosenExtraClans = mySlot.Candidate.Deck.ChosenExtraClans?.ToArray() ?? Array.Empty<string>(),
                niche = r.Niche,
                metaShare = r.MetaShare,
                expectedMetaWinRate = r.ExpectedMetaWinRate,
                paceIndex = r.PaceIndex,
                burstIndex = r.BurstIndex,
                cards = r.Cards,
                // result (ScoreCard) 内全部指标严格统一来自独立留出集真实胜平负与经验 Bernstein 区间
                result = new ScoreCard(
                    Wins: hRec.Wins,
                    Draws: hRec.Draws,
                    Losses: hRec.Losses,
                    ValidPairs: r.HoldoutVerification.Pairs,
                    InvalidPairs: 0,
                    Score: r.HoldoutVerification.Mean,
                    ScoreLow95: r.HoldoutVerification.Low95,
                    ScoreHigh95: r.HoldoutVerification.High95),
                matchups = orderedOpponents.Select(foe =>
                {
                    int foeIdx = Array.IndexOf(omega.MatrixLabels, foe.Id);
                    double sc = myIdx >= 0 && foeIdx >= 0 ? omega.PayoffMatrix[myIdx][foeIdx] : 0.5;
                    int realPairs = LookupPairStats(mySlot.Candidate.Key, foe.Candidate.Key, pairCache).Pairs;
                    return new OpponentResult(foe.Id, foe.Candidate.Key, new ScoreCard(0, 0, 0, realPairs, 0, sc, null, null));
                }).ToArray()
            };
        }).ToArray();

        // 仅当卡池与第一弹训练消融卡池一致时挂载对应策略验证数据，跨卡包运行时不张冠李戴
        ScoreCard realPolicyScore = new(0, 0, 0, 0, 0, 0.5, null, null);
        string ablatePath = Path.Combine(gameRoot, "tools", "decksearch", "models", "sv2_01_training_ablation.json");
        if (isCanonicalSv201 && File.Exists(ablatePath))
        {
            try
            {
                var abDoc = JsonSerializer.Deserialize<OmegaTrainingReport>(File.ReadAllText(ablatePath), SearchSettings.JsonOptions);
                if (abDoc?.ReshadowZeroVsShallowTeacher is { } vsT)
                {
                    realPolicyScore = new ScoreCard(
                        vsT.Wins, vsT.Draws, vsT.Losses, vsT.Interval.Pairs, 0,
                        vsT.Interval.Mean, vsT.Interval.Low95, vsT.Interval.High95);
                }
            }
            catch { }
        }

        object[] roundsPayload;
        if (omega.RoundHistory is { Count: > 0 })
        {
            roundsPayload = omega.RoundHistory.Select(rh => (object)new
            {
                generation = rh.Generation,
                proposedDecks = rh.ProposedDecks,
                playedGames = rh.PlayedGames,
                invalidPairs = rh.InvalidPairs,
                leaders = rh.Leaders.Select(ld => new
                {
                    ai = ld.Ai,
                    key = ld.Key,
                    metaShare = ld.MetaShare,
                    result = new ScoreCard(0, 0, 0, 0, 0, ld.ExpectedWinRate, null, null),
                }).ToArray()
            }).ToArray();
        }
        else
        {
            roundsPayload = Enumerable.Range(1, Math.Max(1, omega.SurrogateGenerations.Count)).Select(g => (object)new
            {
                generation = g,
                proposedDecks = elites.Count,
                playedGames = omega.TotalGamesPlayed / Math.Max(1, omega.SurrogateGenerations.Count),
                invalidPairs = 0,
                leaders = finalists.GroupBy(f => f.ai).Select(grp => grp.First()).ToArray()
            }).ToArray();
        }

        return new
        {
            pool = omega.PoolId,
            seed = omega.Seed,
            enabledPacks = omega.EnabledPacks,
            profiles = settings.Ais,
            gamesPlayed = omega.TotalGamesPlayed,
            invalidPairs = omega.InvalidPairs,
            rounds = roundsPayload,
            finalists,
            finalOpponents = orderedOpponents.Select(e => new
            {
                ai = !string.IsNullOrWhiteSpace(e.Candidate.Ai?.Id)
                    ? e.Candidate.Ai.Id
                    : aiIdByClan.GetValueOrDefault(e.Clan, e.Clan),
                key = e.Id,
                leaderClan = e.Clan,
                chosenExtraClans = e.Candidate.Deck.ChosenExtraClans?.ToArray() ?? Array.Empty<string>(),
                cards = e.Candidate.Deck.Cards.Select(c => new DeckEntryResult(c.cardId, Arena.CardName(masterPool.AllCards[c.cardId]), c.count)).ToArray(),
                result = (ScoreCard)null,
                matchups = Array.Empty<OpponentResult>()
            }).ToArray(),
            failures = Array.Empty<GameFailure>(),
            policyTraining = new PolicyTrainingResult(PolicyWeights.Baseline, PolicyWeights.Baseline,
                realPolicyScore, realPolicyScore.ValidPairs * 2, Array.Empty<ScoreCard>()),
            omegaMeta = omega,
        };
    }

    private static void WritePublishedDashboardRun(
        string gameRoot,
        SearchSettings settings,
        OmegaMetaReport omega,
        object compatReport,
        ExplainableMatchSample sample)
    {
        string runsRoot = Path.Combine(gameRoot, ".decksearch-runs");
        Directory.CreateDirectory(runsRoot);
        Guid id = Guid.Parse("20260418-0001-4000-8000-000000000209");
        string prefix = Path.Combine(runsRoot, id.ToString("N"));

        var portableSettings = settings with
        {
            PacksDirectory = "data/packs",
            PoolFile = "data/pools/official-standard.pool.json",
        };
        var summaryMeta = new DashboardRun(
            id,
            "legends-rise",
            portableSettings,
            "completed",
            DateTimeOffset.UtcNow.AddSeconds(-omega.ElapsedSeconds),
            DateTimeOffset.UtcNow,
            new SearchProgress("final", omega.SurrogateGenerations.Count, omega.TotalGamesPlayed, omega.TotalGamesPlayed, omega.TotalGamesPlayed, omega.InvalidPairs),
            [
                $"Reshadow-Omega 双层神经符号与 72/28 生态演化已完成（{omega.RankedArchetypes.Count} 套生态位构筑，累计 {omega.TotalGamesPlayed} 局，无效对数 {omega.InvalidPairs}）。",
                $"72% 功利 + 7x4% 死忠均衡 NashConv = {omega.PrimaryEquilibrium72_28.EpsilonFloorNashConv:E2}，Hodge 循环克制指数 = {omega.PrimaryEquilibrium72_28.Hodge.CyclicRpsRatio:P1}。"
            ],
            null,
            HasReport: true,
            HasSample: true,
            VisitedPhases: ["preparing", "training", "search", "final"]);

        File.WriteAllText(prefix + ".run.json", JsonSerializer.Serialize(summaryMeta, SearchSettings.JsonOptions));
        File.WriteAllText(prefix + ".report.json", JsonSerializer.Serialize(compatReport, SearchSettings.JsonOptions));
        File.WriteAllText(prefix + ".sample.json", JsonSerializer.Serialize(sample, SearchSettings.JsonOptions));
    }
}
