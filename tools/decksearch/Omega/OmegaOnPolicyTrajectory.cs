using System;
using System.Collections.Generic;
using System.Buffers.Binary;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// V2.1 纯在线策略轨迹步记录（OTRAJ005）：
///   - 严格记录真实采样动作 chosen_local、行为策略 old_logp、旧价值 old_v、是否真实在线策略行；
///   - 新增 AuxValidMask（逐维有效位）、StepIndex、DecisionId、PageIndex、PageCount，支持跨页（>64 动作）与任意温度精确回放；
///   - 保留 OwnLifeNorm / FoeLifeNorm 供终局后按真实对局生命变化与真实终局回合回填 KataGo 4 维辅助标签。
/// </summary>
internal sealed record OnPolicyStepRecord(
    long EpisodeId,
    byte Player,
    short TurnNumber,
    byte PhaseFlag,
    bool IsOnline,
    bool OutcomeValid,
    byte WdlLabel,
    short ChosenLocal,
    float OldLogp,
    float OldV,
    float TerminalReward,
    float[] AuxTargets,              // [4]
    EncodedObservation Obs,
    byte[] TrueOpponentHiddenBag,    // [NumCards]
    byte AuxValidMask = 0b1111,
    int StepIndex = 0,
    long DecisionId = 0,
    short PageIndex = 0,
    short PageCount = 1,
    float OwnLifeNorm = 1f,
    float FoeLifeNorm = 1f,
    byte[] SelectionOrder = null,
    short MinSelections = 0,
    short MaxSelections = 0,
    short[] TrueHiddenSlotCards = null,
    float[] OldActionLogp = null);

internal static class OnPolicyTrajectorySerializer
{
    public const string Magic = "OTRAJ009";

    public static void WriteFile(
        string path,
        int numCards,
        IReadOnlyList<OnPolicyStepRecord> steps,
        string fingerprint = "",
        float samplingTemperature = 1.0f,
        long runId = 1)
    {
        string fullPath = Path.GetFullPath(path);
        Directory.CreateDirectory(Path.GetDirectoryName(fullPath)!);
        string tmpPath = fullPath + ".tmp";
        using (var fs = File.Create(tmpPath))
        using (var bs = new BufferedStream(fs, 1 << 20))
        using (var bw = new BinaryWriter(bs, Encoding.UTF8, leaveOpen: false))
        {

        bool hasActionLogp = steps.Any(step => step.OldActionLogp != null);
        bool hasSlots = hasActionLogp || steps.Any(step => step.TrueHiddenSlotCards != null);
        bw.Write(hasActionLogp ? "OTRAJ009"u8 : hasSlots ? "OTRAJ007"u8 : "OTRAJ006"u8);
        bw.Write(numCards);
        bw.Write(OmegaEncoder.EntityFeatureDim);
        bw.Write(OmegaEncoder.ActionFeatureDim);
        bw.Write(steps.Count);

        var fpBuf = new byte[64];
        if (!string.IsNullOrEmpty(fingerprint))
        {
            var raw = Encoding.UTF8.GetBytes(fingerprint);
            Array.Copy(raw, fpBuf, Math.Min(raw.Length, 64));
        }
        bw.Write(fpBuf);
        bw.Write(samplingTemperature);
        bw.Write(runId);

        int maxTok = OmegaEncoder.MaxEntityTokens;
        int maxAct = OmegaEncoder.MaxActions;
        var padBytes = new byte[maxTok];
        var legalBytes = new byte[maxAct];
        var emptySelection = new byte[maxAct];

        foreach (var s in steps)
        {
            var o = s.Obs;
            bw.Write(s.EpisodeId);
            bw.Write(s.Player);
            bw.Write(s.TurnNumber);
            bw.Write(s.PhaseFlag);
            bw.Write(s.IsOnline ? (byte)1 : (byte)0);
            bw.Write(s.OutcomeValid ? (byte)1 : (byte)0);
            bw.Write(s.WdlLabel);
            bw.Write(o.OpponentClanIdx);
            bw.Write((short)o.ActionCount);
            bw.Write(s.ChosenLocal);
            bw.Write(s.OldLogp);
            bw.Write(s.OldV);
            bw.Write(s.TerminalReward);

            for (int i = 0; i < 4; i++)
                bw.Write(s.AuxTargets != null && i < s.AuxTargets.Length ? s.AuxTargets[i] : 0f);

            bw.Write(MemoryMarshal.AsBytes(o.CardIndices.AsSpan(0, maxTok)));
            for (int t = 0; t < maxTok; t++) padBytes[t] = o.PadMask[t] ? (byte)1 : (byte)0;
            bw.Write(padBytes);
            bw.Write(MemoryMarshal.AsBytes(o.EntityFeatures.AsSpan(0, maxTok * OmegaEncoder.EntityFeatureDim)));
            bw.Write(o.OwnDeckBag, 0, numCards);
            bw.Write(o.ObservedOppBag, 0, numCards);
            bw.Write(o.ActionKinds, 0, maxAct);
            bw.Write(o.ActionSrcTokens, 0, maxAct);
            bw.Write(o.ActionDstTokens, 0, maxAct);
            bw.Write(MemoryMarshal.AsBytes(o.ActionFeatures.AsSpan(0, maxAct * OmegaEncoder.ActionFeatureDim)));
            for (int a = 0; a < maxAct; a++) legalBytes[a] = o.LegalActionMask[a] ? (byte)1 : (byte)0;
            bw.Write(legalBytes);

            if (s.TrueOpponentHiddenBag != null && s.TrueOpponentHiddenBag.Length >= numCards)
                bw.Write(s.TrueOpponentHiddenBag, 0, numCards);
            else
                bw.Write(new byte[numCards]);

            // OTRAJ005 扩展元数据（17 bytes）
            bw.Write(s.AuxValidMask);
            bw.Write(s.StepIndex);
            bw.Write(s.DecisionId);
            bw.Write(s.PageIndex);
            bw.Write(s.PageCount);
            bw.Write(s.SelectionOrder ?? emptySelection);
            bw.Write(s.MinSelections);
            bw.Write(s.MaxSelections);
            if (hasSlots)
            {
                if (s.TrueHiddenSlotCards is { } slots && slots.Length == maxTok)
                    bw.Write(MemoryMarshal.AsBytes(slots.AsSpan()));
                else
                    for (int t = 0; t < maxTok; t++) bw.Write((short)-1);
            }
            if (hasActionLogp)
            {
                if (s.OldActionLogp is { } logp && logp.Length == maxAct)
                    bw.Write(MemoryMarshal.AsBytes(logp.AsSpan()));
                else
                    for (int a = 0; a < maxAct; a++) bw.Write(0f);
            }
        }
        }
        File.Move(tmpPath, fullPath, overwrite: true);
    }

    internal static (ConstructedDeck[] Decks, HashSet<int> HeldOutCards) LoadTrainDecksFromRoster(
        string rostersPath,
        CardPoolRuntime pool)
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(rostersPath, Encoding.UTF8));
        var root = doc.RootElement;
        var heldOut = new HashSet<int>();
        if (root.TryGetProperty("heldOutCardIds", out var hoEl) && hoEl.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in hoEl.EnumerateArray())
                heldOut.Add(item.GetInt32());
        }
        var heldOutCombos = new List<int[]>();
        if (root.TryGetProperty("heldOutCoreCombinations", out var hcEl) && hcEl.ValueKind == JsonValueKind.Array)
        {
            foreach (var combo in hcEl.EnumerateArray())
                heldOutCombos.Add(combo.EnumerateArray().Select(x => x.GetInt32()).ToArray());
        }

        var decks = new List<ConstructedDeck>();
        if (root.TryGetProperty("train", out var trEl) && trEl.ValueKind == JsonValueKind.Array)
        {
            foreach (var entry in trEl.EnumerateArray())
            {
                var d = entry.GetProperty("deck");
                var cards = new List<(int cardId, int count)>();
                var cardSet = new HashSet<int>();
                foreach (var c in d.GetProperty("cards").EnumerateArray())
                {
                    int cid = c.TryGetProperty("card_id", out var cid1) ? cid1.GetInt32() : c.GetProperty("cardId").GetInt32();
                    int cnt = c.GetProperty("count").GetInt32();
                    if (heldOut.Contains(cid))
                        throw new InvalidOperationException($"Train roster deck {d.GetProperty("deckId").GetString()} contains held-out card {cid}.");
                    cards.Add((cid, cnt));
                    cardSet.Add(cid);
                }
                foreach (var combo in heldOutCombos)
                {
                    if (combo.Length > 0 && combo.All(cardSet.Contains))
                        throw new InvalidOperationException($"Train roster deck {d.GetProperty("deckId").GetString()} contains held-out combo.");
                }
                decks.Add(new ConstructedDeck
                {
                    DeckId = d.GetProperty("deckId").GetString() ?? $"train-{decks.Count}",
                    Name = d.GetProperty("name").GetString() ?? $"train-{decks.Count}",
                    PoolId = pool.PoolId,
                    LeaderClan = d.GetProperty("leaderClan").GetString() ?? "精灵",
                    Cards = cards,
                });
            }
        }
        if (decks.Count < 2)
            throw new InvalidOperationException($"Roster file {rostersPath} yielded fewer than 2 train decks.");
        return (decks.ToArray(), heldOut);
    }

    /// <summary>
    /// 并行化真实自博弈 OTRAJ005 采集器（229.md 全量加固）：
    ///   - 强制 simulations == 0（搜索改进策略归搜索蒸馏路线，不混入裸网 PPO 比率）；
    ///   - 支持从课程 rosters.json 加载 84 副零样本隔离训练牌组并校验留出卡/组合零暴露；
    ///   - 独立安排主模型席位与先手（mainSeat = g % 2, firstPlayer = (g / 2) % 2），新开局先后手严格 50/50 平衡；
    ///   - 按真实对局生命变化与真实终局回合回填 4 维 KataGo 辅助标签及逐维 AuxValidMask。
    /// </summary>
    private sealed record MatchEvidence(long Episode, long Lineage, int OpponentSlot, int LearnerSeat,
        int FirstSeat, string LearnerClan, string OpponentClan, string DeckPair, bool Resumed, int? Winner,
        bool Excluded = false, int? ResumeSeed = null, int? CaptureSeed = null);

    private static (int First, int Second)[] ScheduleMatchups(ConstructedDeck[] decks, int games, int seed, string path, int opponentCount, bool[] isSelfSlot = null)
    {
        using var weightsDoc = JsonDocument.Parse(File.ReadAllText(path));
        var weights = new Dictionary<(string, string), double>();
        var directed = new Dictionary<(int Slot, string Learner, string Opponent, bool First), double>();
        foreach (var entry in weightsDoc.RootElement.EnumerateArray())
        {
            string a = entry.GetProperty("clanA").GetString();
            string b = entry.GetProperty("clanB").GetString();
            double weight = entry.GetProperty("weight").GetDouble();
            if (!double.IsFinite(weight) || weight is < .1 or > 2)
                throw new InvalidDataException("Matchup weights must be between 0.1 and 2.");
            if (entry.TryGetProperty("opponentSlot", out var slot))
                directed.Add((slot.GetInt32(), a, b, entry.GetProperty("first").GetBoolean()), weight);
            else
                weights.Add(string.CompareOrdinal(a, b) <= 0 ? (a, b) : (b, a), weight);
        }
        var clans = Enumerable.Range(0, decks.Length).GroupBy(i => decks[i].LeaderClan, StringComparer.Ordinal)
            .OrderBy(group => group.Key, StringComparer.Ordinal)
            .Select(group => (group.Key, Decks: group.ToArray())).ToArray();
        var cells = (from a in Enumerable.Range(0, clans.Length)
                     from b in Enumerable.Range(a, clans.Length - a)
                     where a != b || clans[a].Decks.Length > 1
                     select (A: clans[a].Decks, B: clans[b].Decks, Same: a == b,
                         Weight: weights.GetValueOrDefault((clans[a].Key, clans[b].Key), 1.0))).ToArray();
        var rng = new Random(Seeds.Combine(seed, 449));
        rng.Shuffle(cells.AsSpan());
        double weightSum = cells.Sum(cell => cell.Weight);
        var result = new (int First, int Second)[games];
        for (int i = 0; i < (games + 3) / 4; i++)
        {
            var selected = cells[(i / 2) % cells.Length];
            if (i % 2 != 0)
            {
                double draw = rng.NextDouble() * weightSum;
                foreach (var cell in cells)
                {
                    selected = cell;
                    draw -= cell.Weight;
                    if (draw < 0) break;
                }
            }
            int first = rng.Next(selected.A.Length);
            int second = selected.Same
                ? (first + 1 + rng.Next(selected.B.Length - 1)) % selected.B.Length
                : rng.Next(selected.B.Length);
            int slot = i % opponentCount;
            bool useDirected = directed.Count > 0 && !(isSelfSlot != null ? isSelfSlot[slot] : slot == 0) && (i / opponentCount) % 2 != 0;
            (int Own, int Foe) dirFirst = default, dirSecond = default;
            if (useDirected)
            {
                (int, int) PickDirected(bool learnerFirst)
                {
                    var directedCells = from own in clans
                                        from foe in clans
                                        where own.Key != foe.Key || own.Decks.Length > 1
                                        select (Own: own, Foe: foe, Weight: directed.GetValueOrDefault(
                                            (slot, own.Key, foe.Key, learnerFirst), 1.0));
                    var options = directedCells.ToArray();
                    double point = rng.NextDouble() * options.Sum(cell => cell.Weight);
                    var picked = options[^1];
                    foreach (var cell in options)
                        if ((point -= cell.Weight) < 0) { picked = cell; break; }
                    int learner = rng.Next(picked.Own.Decks.Length);
                    int opponent = picked.Own.Key == picked.Foe.Key
                        ? (learner + 1 + rng.Next(picked.Foe.Decks.Length - 1)) % picked.Foe.Decks.Length
                        : rng.Next(picked.Foe.Decks.Length);
                    return (picked.Own.Decks[learner], picked.Foe.Decks[opponent]);
                }
                dirFirst = PickDirected(true);
                dirSecond = PickDirected(false);
            }
            for (int g = i * 4; g < Math.Min(i * 4 + 4, games); g++)
            {
                if (!useDirected)
                {
                    result[g] = (selected.A[first], selected.B[second]);
                    continue;
                }
                int seat = g % 2;
                bool learnerFirst = seat == (g / 2) % 2;
                var (ownDeck, foeDeck) = learnerFirst ? dirFirst : dirSecond;
                result[g] = seat == 0 ? (ownDeck, foeDeck) : (foeDeck, ownDeck);
            }
        }
        return result;
    }

    public static int CollectRealSelfPlay(
        CardPoolRuntime pool,
        string rnetPath,
        string outOtrajPath,
        int games,
        int seed,
        float temperature = 1.0f,
        int simulations = 0,
        int workers = 0,
        string opponentRnetPath = null,
        float closeStateFraction = 0.35f,
        string rostersPath = null,
        string cudaAstBank = null,
        string cudaCheckpoint = null,
        string matchupPath = null,
        string closePoolPath = null)
    {
        if (!File.Exists(rnetPath))
            throw new FileNotFoundException($"Model weights not found: {rnetPath}");
        if (simulations != 0)
            throw new ArgumentException($"On-policy PPO collection requires simulations=0 (got {simulations}); route search-improved policies to distillation.");
        if (!float.IsFinite(temperature) || temperature <= 0f)
            throw new ArgumentOutOfRangeException(nameof(temperature), $"Sampling temperature must be positive finite, got {temperature}");
        if (games < 1 || !float.IsFinite(closeStateFraction) || closeStateFraction is < 0 or > 1)
            throw new ArgumentException("Collection requires a positive game count and a close-state fraction in [0,1].");
        temperature = Math.Max(1e-3f, temperature);

        bool useCuda = cudaAstBank != null || cudaCheckpoint != null;
        int parWorkers = workers > 0 ? Math.Clamp(workers, 1, useCuda ? 128 : 32)
            : useCuda ? 64 : Math.Clamp(Environment.ProcessorCount / 2, 4, 16);
        var encoder = new OmegaEncoder(pool);

        ConstructedDeck[] decks;
        var heldOutIndices = new List<int>();
        var excludedCardIds = new HashSet<int>();
        if (!string.IsNullOrWhiteSpace(rostersPath))
        {
            var (loadedDecks, heldOutCards) = LoadTrainDecksFromRoster(rostersPath, pool);
            decks = loadedDecks;
            foreach (int cid in heldOutCards)
            {
                if (!encoder.CardIdToIndex.TryGetValue(cid, out int cIdx))
                    throw new InvalidOperationException($"Held-out cardId {cid} from {rostersPath} is not in OmegaEncoder vocabulary.");
                heldOutIndices.Add(cIdx);
                excludedCardIds.Add(cid);
            }
        }
        else
        {
            decks = OmegaChallengeStudy.BuildDefaultChallengeDecks(pool);
        }
        if (decks.Length < 2) throw new InvalidDataException("Self-play requires at least two training decks.");

        string mainFull = Path.GetFullPath(rnetPath);
        var opponentSpecs = string.IsNullOrWhiteSpace(opponentRnetPath) || string.Equals(opponentRnetPath, "none", StringComparison.OrdinalIgnoreCase)
            ? [] : opponentRnetPath.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var cudaOpponents = new Dictionary<string, byte>(StringComparer.OrdinalIgnoreCase);
        var opponentCheckpoints = new List<string>();
        foreach (string spec in opponentSpecs.Where(spec => !string.Equals(spec, "self", StringComparison.OrdinalIgnoreCase)))
        {
            string full = Path.GetFullPath(spec);
            if (!File.Exists(full)) throw new FileNotFoundException("PFSP opponent snapshot not found.", full);
            if (!useCuda || string.Equals(full, mainFull, StringComparison.OrdinalIgnoreCase) || cudaOpponents.ContainsKey(full))
                continue;
            string checkpoint = Path.ChangeExtension(full, ".pt");
            if (File.Exists(checkpoint) && opponentCheckpoints.Count < 7)
            {
                opponentCheckpoints.Add(checkpoint);
                cudaOpponents.Add(full, (byte)opponentCheckpoints.Count);
            }
        }

        // 与 Python zero_shot_mask 共享完全一致的留出候选屏蔽集合，避免留出卡经暗手信念反传梯度
        using IOmegaInferencer mainInf = useCuda
            ? ManagedCudaInferencer.CreateOnPolicy(Stage1SelfTest.FindGameRoot(), cudaAstBank, cudaCheckpoint, rnetPath,
                heldOutIndices, opponentCheckpoints)
            : new NativeSimdInferencer(rnetPath, heldOutIndices.Count > 0 ? heldOutIndices : null);
        string behaviorFingerprint = OmegaResearchRun.HashFile(rnetPath);
        // 支持逗号分隔的 PFSP 多对手路径列表（每局轮换混排 latest / ema / historical，防止单轮过拟合单一历史对手）
        var ownedOppInfs = new List<IOmegaInferencer>();
        var oppPool = new List<IOmegaInferencer>();
        if (opponentSpecs.Length > 0)
        {
            var pathCache = new Dictionary<string, IOmegaInferencer>(StringComparer.OrdinalIgnoreCase)
            {
                [mainFull] = mainInf,
            };
            foreach (string rawPart in opponentSpecs)
            {
                if (string.Equals(rawPart, "self", StringComparison.OrdinalIgnoreCase))
                {
                    oppPool.Add(mainInf);
                    continue;
                }
                if (!File.Exists(rawPart)) throw new FileNotFoundException("PFSP opponent snapshot not found.", rawPart);
                string full = Path.GetFullPath(rawPart);
                if (!pathCache.TryGetValue(full, out var inf))
                {
                    if (cudaOpponents.TryGetValue(full, out byte model))
                    {
                        inf = ((ManagedCudaInferencer)mainInf).UseOpponent(model, full);
                    }
                    else
                    {
                        if (useCuda)
                            Console.Error.WriteLine($"[Omega] WARNING: PFSP opponent {Path.GetFileName(full)} fell back to CPU SIMD (missing .pt or >7 CUDA opponents).");
                        inf = new NativeSimdInferencer(full, heldOutIndices.Count > 0 ? heldOutIndices : null);
                    }
                    pathCache[full] = inf;
                    ownedOppInfs.Add(inf);
                }
                oppPool.Add(inf);
            }
        }
        if (oppPool.Count == 0)
            oppPool.Add(mainInf);

        try
        {

        var vw = pool.ToCardPoolView();
        var closePool = new OmegaCloseStatePool(capacity: closePoolPath == null ? 512 : OmegaClosePrefixes.Capacity,
            minTurn: 5, maxTurn: 9, minWinScore: 0.20f, maxWinScore: 0.80f, reservoirSeed: seed);
        var perGameSteps = new List<OnPolicyStepRecord>[games];
        var deckKeys = decks.Select(OmegaEvidence.DeckKey).ToArray();
        string engineHash = OmegaResearchRun.HashFile(typeof(OnPolicyTrajectorySerializer).Assembly.Location);
        string rosterHash = OmegaEvidence.Fingerprint(deckKeys);
        string closePoolInput = closeStateFraction > 0f && closePoolPath != null && File.Exists(closePoolPath)
            ? OmegaResearchRun.HashFile(closePoolPath) : null;
        bool[] isSelfSlot = oppPool.Select(inf => ReferenceEquals(inf, mainInf)).ToArray();
        var matchups = matchupPath == null ? null : ScheduleMatchups(decks, games, seed, matchupPath, oppPool.Count, isSelfSlot);
        var carriedPrefixes = new List<ClosePrefix>();
        var failedPrefixSeeds = new System.Collections.Concurrent.ConcurrentDictionary<int, byte>();
        var resolvedDecks = decks.Select(d => DeckRuleResolver.ResolveAndValidate(d, vw)).ToArray();
        // 249.md 6.2 修复：统一使用同一个 poolLock 保护新开局与残局懒重放的 pool.CreateBattleState
        object poolLock = new();
        if (closePoolInput != null)
        {
            ClosePrefix[] loadedPrefixes;
            try
            {
                loadedPrefixes = OmegaClosePrefixes.Load(closePoolPath, engineHash, rosterHash);
            }
            catch (Exception ex) when (ex is InvalidDataException or JsonException)
            {
                Console.Error.WriteLine($"Skipping incompatible close-state pool: {ex.Message}");
                loadedPrefixes = [];
            }
            // Cap carried prefixes to 40% of pool capacity (most recent) and restore lazily on demand
            // to eliminate startup replay stall and prevent stale generations from crowding out fresh captures.
            int maxCarry = Math.Max(64, closePool.Capacity * 2 / 5);
            int startIdx = Math.Max(0, loadedPrefixes.Length - maxCarry);
            var carriedLazies = new List<Lazy<OmegaCloseStatePool.CloseStateSnapshot>>(loadedPrefixes.Length - startIdx);
            for (int i = startIdx; i < loadedPrefixes.Length; i++)
            {
                var prefix = loadedPrefixes[i];
                var lazyRestore = new Lazy<OmegaCloseStatePool.CloseStateSnapshot>(() =>
                {
                    try
                    {
                        var (runner, trackers) = OmegaClosePrefixes.Restore(pool, vw, decks, prefix, poolLock, resolvedDecks);
                        return closePool.CreateSnapshot(runner, prefix.Viewer, prefix.WinScore, prefix.CaptureSeed,
                            trackers[0], trackers[1], prefix.DeckPair, prefix.Lineage);
                    }
                    catch (InvalidDataException ex)
                    {
                        failedPrefixSeeds[prefix.CaptureSeed] = 1;
                        Console.Error.WriteLine($"Skipping close-state prefix {prefix.CaptureSeed}: {ex.Message}");
                        return null;
                    }
                });
                carriedPrefixes.Add(prefix);
                carriedLazies.Add(lazyRestore);
            }
            // 264.md §3.1.5 & 266.md P1-4：先限并发预热还原，仅将有效快照写入 closePool，避免失败死槽位污染采样权重
            if (carriedLazies.Count > 0)
            {
                var warmed = new OmegaCloseStatePool.CloseStateSnapshot[carriedLazies.Count];
                Parallel.For(0, carriedLazies.Count, new ParallelOptions { MaxDegreeOfParallelism = Math.Clamp(Environment.ProcessorCount, 2, 16) },
                    idx => { warmed[idx] = carriedLazies[idx].Value; });
                for (int idx = 0; idx < warmed.Length; idx++)
                {
                    if (warmed[idx] != null)
                        closePool.Store(warmed[idx]);
                }
            }
        }
        int restoredPrefixes = carriedPrefixes.Count;
        var newPrefixes = new List<ClosePrefix>[games];
        int validGames = 0;
        int mainWins = 0, mainDraws = 0, resumedFromClose = 0, resumedValidGames = 0;
        int freshGames = 0, freshFirstGames = 0, freshSecondGames = 0, freshWins = 0, freshDraws = 0;
        int resumedWins = 0, resumedDraws = 0;
        var perOppGames = new int[oppPool.Count];
        var perOppWins = new int[oppPool.Count];
        var perOppDraws = new int[oppPool.Count];
        var matches = new MatchEvidence[games];
        var perOppFreshGames = new int[oppPool.Count];
        var perOppFreshWins = new int[oppPool.Count];
        var perOppFreshDraws = new int[oppPool.Count];
        var identity = JsonSerializer.SerializeToUtf8Bytes(new
        {
            format = Magic, seed, games, temperature, closeStateFraction, deckKeys, heldOutIndices, matchups,
            weights = mainInf.WeightFingerprint,
            opponents = oppPool.Select(inf => inf.WeightFingerprint).ToArray(),
            engine = engineHash, closePoolInput,
        });
        long runId = BinaryPrimitives.ReadInt64LittleEndian(SHA256.HashData(identity));

        const int fullResumeCapacity = 64;
        var parallel = new ParallelOptions { MaxDegreeOfParallelism = parWorkers };

        OmegaCloseStatePool.CloseStateSnapshot ChooseResume(int g, bool mirror)
        {
            if (closeStateFraction == 0f) return null;
            double chance = closeStateFraction * Math.Clamp((closePool.Count - 8d) / (fullResumeCapacity - 8), 0d, 1d);
            var rng = new Random(Seeds.Combine(seed, g / 4 * 991 + 83));
            int resumeSeed = Seeds.Combine(seed, (mirror ? g : g / 2) * 31 + 773);
            return chance > 0d && rng.NextDouble() < chance && closePool.TrySampleSnapshot(resumeSeed, out var snapshot)
                ? snapshot : null;
        }

        IOmegaInferencer Opponent(int g) => oppPool[(g / 4) % oppPool.Count];

        async Task RunGame(int g, OmegaCloseStatePool.CloseStateSnapshot snapshot)
        {
            var captures = new List<OmegaCloseStatePool.CloseStateSnapshot>();
            await PlayAsync(g, captures, snapshot).ConfigureAwait(false);
            foreach (var capture in captures)
                closePool.Store(capture);
        }

        if (closeStateFraction > 0f && oppPool.Any(opp => !ReferenceEquals(opp, mainInf)))
        {
            // 261.md 5.2 + 262.md P2-4：打平配对对局进单一并发队列，配对 (2k, 2k+1) 均消费后立刻 TryRemove 释放快照内存
            var pairSnapshots = new System.Collections.Concurrent.ConcurrentDictionary<int, Lazy<OmegaCloseStatePool.CloseStateSnapshot>>();
            var pairRemaining = new System.Collections.Concurrent.ConcurrentDictionary<int, int>();
            Parallel.ForEachAsync(Enumerable.Range(0, games), parallel, async (g, ct) =>
            {
                bool mirror = ReferenceEquals(Opponent(g), mainInf);
                int pairKey = g / 2;
                var snapshot = mirror
                    ? ChooseResume(g, true)
                    : pairSnapshots.GetOrAdd(pairKey, pair => new Lazy<OmegaCloseStatePool.CloseStateSnapshot>(() => ChooseResume(pair * 2, false))).Value;
                try
                {
                    await RunGame(g, snapshot).ConfigureAwait(false);
                }
                finally
                {
                    if (!mirror)
                    {
                        int pairSize = (pairKey * 2 + 1 < games && !ReferenceEquals(Opponent(pairKey * 2 + 1), mainInf)) ? 2 : 1;
                        if (pairRemaining.AddOrUpdate(pairKey, 1, (_, c) => c + 1) >= pairSize)
                        {
                            pairSnapshots.TryRemove(pairKey, out _);
                            pairRemaining.TryRemove(pairKey, out _);
                        }
                    }
                }
            }).GetAwaiter().GetResult();
        }
        else
        {
            Parallel.ForEachAsync(Enumerable.Range(0, games), parallel, (g, _) =>
                new ValueTask(RunGame(g, ChooseResume(g, ReferenceEquals(Opponent(g), mainInf))))).GetAwaiter().GetResult();
        }

        async Task PlayAsync(int g, List<OmegaCloseStatePool.CloseStateSnapshot> captures,
            OmegaCloseStatePool.CloseStateSnapshot resSnap)
        {
            // 236.md 5.2a 修复：与四局块 g / 4 对齐，确保同一四局块内 4 局 (席位0/1 × 先/后手) 使用同一副牌表对
            int pairIdx = g / 4;
            int deckRng = Seeds.Combine(seed, pairIdx * 7919 + 101);
            int idxA = matchups?[g].First ?? (int)((uint)deckRng % (uint)decks.Length);
            int idxB = matchups?[g].Second
                ?? (idxA + 1 + (int)((uint)Seeds.Combine(deckRng, 37) % (uint)(decks.Length - 1))) % decks.Length;
            var d0 = decks[idxA];
            var d1 = decks[idxB];
            string deckPair = string.CompareOrdinal(deckKeys[idxA], deckKeys[idxB]) <= 0
                ? $"{deckKeys[idxA]}|{deckKeys[idxB]}" : $"{deckKeys[idxB]}|{deckKeys[idxA]}";
            int matchSeed = Seeds.Combine(seed, g * 31 + 17);
            int resumeSeed = Seeds.Combine(seed, (g / 2) * 31 + 773);
            long epId = ((long)seed << 32) | (uint)g;
            var epLog = new List<OnPolicyStepRecord>(64);
            // 229.md P1-5：独立解耦 mainSeat 与 firstPlayer，保证每 4 局严格 (先手/后手 × 席位0/1) 精确平衡
            long lineage = ((long)seed << 32) | (uint)(g / 4);
            int mainSeat = g % 2;
            int firstPlayer = (g / 2) % 2;

            int oppSlot = (g / 4) % oppPool.Count;
            var gameOppInf = Opponent(g);
            bool mirrorSelfPlay = ReferenceEquals(gameOppInf, mainInf);

            var p0 = new OmegaHistoryPilot(
                encoder, mainSeat == 0 || mirrorSelfPlay ? mainInf : gameOppInf, simulationBudget: 0,
                sampleFromVisitDistribution: true, temperature: temperature,
                onPolicyLog: (mainSeat == 0 || mirrorSelfPlay) ? epLog : null, episodeId: epId);
            var p1 = new OmegaHistoryPilot(
                encoder, mainSeat == 1 || mirrorSelfPlay ? mainInf : gameOppInf, simulationBudget: 0,
                sampleFromVisitDistribution: true, temperature: temperature,
                onPolicyLog: (mainSeat == 1 || mirrorSelfPlay) ? epLog : null, episodeId: epId);

            ShadowverseFan.KernelV3.Battle.MatchRunner runner = null;
            ShadowverseFan.KernelV3.Battle.BattleState state = null;
            PublicHandTracker[] trackers = null;
            if (mirrorSelfPlay)
                resumeSeed = Seeds.Combine(seed, g * 31 + 773);
            bool isResumed = false;
            int? captureSeed = null;
            OmegaReplayTrace prefixTrace = null;

            if (resSnap != null)
            {
                // Seat-swapped non-mirror continuations share CRN; mirror self-play uses distinct rollout seeds to avoid 2x duplicate trajectories.
                matchSeed = resumeSeed;
                runner = OmegaCloseStatePool.ResumeSnapshot(resSnap, resumeSeed);
                state = runner.State;
                isResumed = true;
                captureSeed = resSnap.CaptureSeed;
                deckPair = resSnap.DeckSignature;
                lineage = resSnap.TrainingLineage;
                if (resSnap.Tracker0 != null && resSnap.Tracker1 != null)
                {
                    trackers = new[] { resSnap.Tracker0.CloneForRollout(), resSnap.Tracker1.CloneForRollout() };
                }
                else
                {
                    trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };
                    trackers[0].RecordPostMulliganHand(state);
                    trackers[1].RecordPostMulliganHand(state);
                }
                System.Threading.Interlocked.Increment(ref resumedFromClose);
            }
            else
            {
                if (closePoolPath != null && closeStateFraction > 0f)
                    prefixTrace = new OmegaReplayTrace();
                lock (poolLock)
                {
                    state = pool.CreateBattleState(matchSeed, vw, loadInstalledContent: false, captureBattleLogs: false);
                }
                runner = new ShadowverseFan.KernelV3.Battle.MatchRunner(state);
                runner.StartWithProfiles(firstPlayer, d0, resolvedDecks[idxA], d1, resolvedDecks[idxB]);

                int openGuard = 0;
                while (runner.PendingChoice is { } openP && openGuard++ < 32)
                {
                    var agent = openP.PlayerId == 0 ? p0 : p1;
                    var answer = await agent.ChoosePendingAsync(runner, openP, null,
                        Seeds.Combine(matchSeed, 8800 + openGuard)).ConfigureAwait(false);
                    prefixTrace?.Choice(openP, answer, opening: true);
                    if (!runner.SubmitChoice(openP.ChoiceId, answer)) break;
                }
                // 换牌前先创建并记录初始手牌槽位，确保 ConfirmMulligan 后 KeptInMulligan 特征严格真实
                trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };
                trackers[0].RecordPreMulliganHand(state);
                trackers[1].RecordPreMulliganHand(state);

                List<OnPolicyStepRecord> mulligan0 = mainSeat == 0 || mirrorSelfPlay ? new(1) : null;
                List<OnPolicyStepRecord> mulligan1 = mainSeat == 1 || mirrorSelfPlay ? new(1) : null;
                var picks = await Task.WhenAll(
                    p0.SampleMulliganAsync(state, 0, Seeds.Combine(matchSeed, 501), trackers[0], mulligan0),
                    p1.SampleMulliganAsync(state, 1, Seeds.Combine(matchSeed, 503), trackers[1], mulligan1))
                    .ConfigureAwait(false);
                if (mulligan0 != null) epLog.AddRange(mulligan0);
                if (mulligan1 != null) epLog.AddRange(mulligan1);
                var m0 = picks[0].ToHashSet();
                var m1 = picks[1].ToHashSet();
                prefixTrace?.Mulligan(state, 0, m0.Order().ToArray());
                runner.Mulligan(0, state.Players[0].Hand.Where(e => m0.Contains(e.EntityId)).ToArray());
                prefixTrace?.Mulligan(state, 1, m1.Order().ToArray());
                runner.Mulligan(1, state.Players[1].Hand.Where(e => m1.Contains(e.EntityId)).ToArray());
                runner.ConfirmMulligan();
                trackers[0].RecordPostMulliganHand(state);
                trackers[1].RecordPostMulliganHand(state);
            }

            int guard = 0;
            // 262.md P0-7：用单调递增的 turnSegmentId 区分额外回合与双方回合边界，修复 wonThisTurn 与敌方回合抉择偏移
            var turnBoundaries = new List<(int SegmentId, int PlayerTurn, int Active, float Life0, float Life1)>();
            var stepSegments = new List<int>(64);
            for (int mi = 0; mi < epLog.Count; mi++) stepSegments.Add(0);
            int curSegmentId = 0;
            var lastCapturedTurn = new[] { -1, -1 };
            while (runner.Phase != ShadowverseFan.KernelV3.Battle.MatchPhase.Finished && guard++ < 600)
            {
                int activePlayerTurn = state.PlayerTurnNumber(runner.ActivePlayer);
                if (turnBoundaries.Count == 0
                    || turnBoundaries[^1].PlayerTurn != activePlayerTurn
                    || turnBoundaries[^1].Active != runner.ActivePlayer)
                {
                    curSegmentId++;
                    turnBoundaries.Add((curSegmentId, activePlayerTurn, runner.ActivePlayer,
                        state.Players[0].Leader.Life / 20f, state.Players[1].Leader.Life / 20f));
                }
                if (runner.IsWaitingForInput && runner.PendingChoice != null)
                {
                    var pr = runner.PendingChoice;
                    var ag = pr.PlayerId == 0 ? p0 : p1;
                    PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64,
                        midAbilityPending: runner.PreAction == null);
                    int beforeChoiceLog = epLog.Count;
                    var answer = await ag.ChoosePendingAsync(runner, pr, trackers[pr.PlayerId], Seeds.Combine(matchSeed, guard * 19))
                        .ConfigureAwait(false);
                    for (int li = beforeChoiceLog; li < epLog.Count; li++) stepSegments.Add(curSegmentId);
                    prefixTrace?.Choice(pr, answer);
                    if (!runner.SubmitChoice(pr.ChoiceId, answer)) break;
                    continue;
                }
                int active = runner.ActivePlayer;
                var acts = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                if (acts.Count == 0) break;
                PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
                var ag2 = active == 0 ? p0 : p1;
                int beforeLog = epLog.Count;
                int idx = await ag2.ChooseActionIndexAsync(runner, acts, Seeds.Combine(matchSeed, guard * 19), trackers[active])
                    .ConfigureAwait(false);
                for (int li = beforeLog; li < epLog.Count; li++) stepSegments.Add(curSegmentId);
                // 231.md 维度4 + 242.md 维度4 修复：严禁续局游戏二次抓拍入残局池（消除残局套残局漂移），每回合每玩家至多抓拍 1 次
                int activeOwnTurn = state.Players[active].OwnTurnsStarted;
                if (!isResumed && closeStateFraction > 0f && epLog.Count > beforeLog && state.TurnNumber is >= 5 and <= 9 && lastCapturedTurn[active] != activeOwnTurn)
                {
                    for (int li = epLog.Count - 1; li >= beforeLog; li--)
                    {
                        if (epLog[li].IsOnline)
                        {
                            var snapshot = closePool.CreateSnapshot(runner, active, epLog[li].OldV,
                                Seeds.Combine(matchSeed, guard * 29), trackers[0], trackers[1], deckPair, lineage);
                            if (snapshot != null)
                            {
                                // 265.md §3.3.11 & 266.md P0-5：仅当未触发留出卡暴露时写入 closePool 与前缀；污染快照直接丢弃
                                if (excludedCardIds.Count == 0 || !OmegaTrainingPipeline.CaptureContainsExcludedCard(state, excludedCardIds))
                                {
                                    closePool.Store(snapshot);
                                    if (prefixTrace != null)
                                    {
                                        newPrefixes[g] ??= [];
                                        newPrefixes[g].Add(new(seed, matchSeed, firstPlayer, idxA, idxB, active,
                                            snapshot.CaptureSeed, snapshot.WinScore, lineage, deckPair, OmegaClosePrefixes.StateHash(state),
                                            prefixTrace.Events.ToArray()));
                                    }
                                }
                                lastCapturedTurn[active] = activeOwnTurn;
                            }
                            break;
                        }
                    }
                }
                idx = Math.Clamp(idx, 0, acts.Count - 1);
                prefixTrace?.Action(active, acts, idx);
                if (!runner.Execute(acts[idx])) break;
            }

            bool finished = runner.Phase == ShadowverseFan.KernelV3.Battle.MatchPhase.Finished;
            int winner = finished ? state.Winner() : -1;
            bool outcomeValid = finished && (winner is 0 or 1 or -2);
            bool excluded = excludedCardIds.Count > 0 &&
                (OmegaTrainingPipeline.CaptureContainsExcludedCard(state, excludedCardIds) ||
                 epLog.Any(step => heldOutIndices.Any(index => step.Obs.CardIndices.Contains((short)index) ||
                     step.Obs.CardIndices.Contains((short)(-2 - index)) ||
                     step.Obs.OwnDeckBag[index] != 0 || step.Obs.ObservedOppBag[index] != 0 ||
                     step.TrueOpponentHiddenBag[index] != 0 || step.TrueHiddenSlotCards.Contains((short)index))));
            matches[g] = new(epId, lineage, oppSlot, mainSeat, isResumed ? -1 : firstPlayer,
                state.Players[mainSeat].Leader?.Def?.Clan.Name, state.Players[1 - mainSeat].Leader?.Def?.Clan.Name,
                deckPair, isResumed, outcomeValid && !excluded ? winner : null, excluded,
                isResumed ? resumeSeed : null, captureSeed);
            if (excluded)
            {
                captures.Clear();
                newPrefixes[g] = null;
                OmegaTiming.Count("online-episodes-excluded-unseen-card-exposure", 1);
                return;
            }
            if (outcomeValid)
            {
                System.Threading.Interlocked.Increment(ref validGames);
                if (winner == mainSeat) System.Threading.Interlocked.Increment(ref mainWins);
                else if (winner == -2) System.Threading.Interlocked.Increment(ref mainDraws);
                System.Threading.Interlocked.Increment(ref perOppGames[oppSlot]);
                if (winner == mainSeat) System.Threading.Interlocked.Increment(ref perOppWins[oppSlot]);
                else if (winner == -2) System.Threading.Interlocked.Increment(ref perOppDraws[oppSlot]);

                if (isResumed)
                {
                    System.Threading.Interlocked.Increment(ref resumedValidGames);
                    if (winner == mainSeat) System.Threading.Interlocked.Increment(ref resumedWins);
                    else if (winner == -2) System.Threading.Interlocked.Increment(ref resumedDraws);
                }
                else
                {
                    System.Threading.Interlocked.Increment(ref freshGames);
                    System.Threading.Interlocked.Increment(ref perOppFreshGames[oppSlot]);
                    if (mainSeat == firstPlayer) System.Threading.Interlocked.Increment(ref freshFirstGames);
                    else System.Threading.Interlocked.Increment(ref freshSecondGames);
                    if (winner == mainSeat)
                    {
                        System.Threading.Interlocked.Increment(ref freshWins);
                        System.Threading.Interlocked.Increment(ref perOppFreshWins[oppSlot]);
                    }
                    else if (winner == -2)
                    {
                        System.Threading.Interlocked.Increment(ref freshDraws);
                        System.Threading.Interlocked.Increment(ref perOppFreshDraws[oppSlot]);
                    }
                }
            }

            if (!outcomeValid)
                return;

            // 229.md P1-3 + 262.md P0-7：使用单调 turnSegmentId 精确计算额外回合与敌方回合抉择的 4 维 KataGo 辅助标签
            int finalTurn = Math.Max(state.TurnNumber, epLog.Count > 0 ? epLog.Max(s => (int)s.TurnNumber) : 1);
            int finalSegmentId = curSegmentId;
            float finalLife0 = Math.Max(0, state.Players[0].Leader.Life) / 20f;
            float finalLife1 = Math.Max(0, state.Players[1].Leader.Life) / 20f;

            var doneList = new List<OnPolicyStepRecord>(epLog.Count);
            for (int i = 0; i < epLog.Count; i++)
            {
                var st = epLog[i];
                int stSeg = i < stepSegments.Count ? stepSegments[i] : 0;
                byte wdl = winner == -2 ? (byte)1 : (winner == st.Player ? (byte)2 : (byte)0);
                float rew = winner == -2 ? 0.5f : (winner == st.Player ? 1f : 0f);

                int next = turnBoundaries.FindIndex(turn => turn.Active == st.Player && turn.SegmentId > stSeg);
                var lives = next >= 0 ? (turnBoundaries[next].Life0, turnBoundaries[next].Life1) : (finalLife0, finalLife1);
                var (nextOwnLife, nextFoeLife) = st.Player == 0 ? lives : (lives.Item2, lives.Item1);
                float wonThisTurn = winner == st.Player && stSeg == finalSegmentId && st.PhaseFlag != 1 ? 1f : 0f;
                float ownLifeDelta = Math.Clamp((nextOwnLife - st.OwnLifeNorm) * 2f, -1.5f, 1.5f);
                float foeLifeLoss = Math.Clamp((st.FoeLifeNorm - nextFoeLife) * 2f, -1.5f, 1.5f);
                float remTurnsNorm = Math.Clamp((finalTurn - st.TurnNumber) / 10f, 0f, 1.5f);
                var aux = new[] { wonThisTurn, ownLifeDelta, foeLifeLoss, remTurnsNorm };
                // Mulligan steps sit at Turn 0 before Turn 1 (20/20 HP); mask trivial life-delta bits 1 & 2.
                byte auxValidMask = st.PhaseFlag == 1 ? (byte)0b1001 : (byte)0b1111;

                doneList.Add(st with
                {
                    OutcomeValid = true,
                    WdlLabel = wdl,
                    TerminalReward = rew,
                    AuxTargets = aux,
                    AuxValidMask = auxValidMask,
                });
            }
            perGameSteps[g] = doneList;
        }

        var allSteps = new List<OnPolicyStepRecord>();
        for (int g = 0; g < games; g++)
            if (perGameSteps[g] != null) allSteps.AddRange(perGameSteps[g]);

        var cuda = mainInf as ManagedCudaInferencer;
        if (cuda != null && cuda.Counters.CudaItems == 0)
            throw new InvalidOperationException("The CUDA collector did not evaluate any actor decisions on CUDA.");
        WriteFile(outOtrajPath, encoder.NumCards, allSteps, fingerprint: behaviorFingerprint, samplingTemperature: temperature, runId: runId);
        OmegaResearchRun.WriteJson(outOtrajPath + ".matches.json", new
        {
            protocol = "omega-onpolicy-match-evidence-v1",
            trajectorySha256 = OmegaResearchRun.HashFile(outOtrajPath),
            learner = behaviorFingerprint,
            backend = mainInf.BackendName,
            backendIdentity = mainInf.WeightFingerprint,
            inference = cuda == null ? null : cuda.Counters,
            opponents = oppPool.Select(inf => inf.WeightFingerprint).ToArray(),
            opponentBackends = oppPool.Select(inf => inf.BackendName).ToArray(),
            matchupSchedule = matchups?.Select(pair => new { first = deckKeys[pair.First], second = deckKeys[pair.Second] }),
            restoredPrefixes,
            matches
        });
        if (closePoolPath != null && closeStateFraction > 0f && validGames > 0 && allSteps.Count > 0)
        {
            if (!failedPrefixSeeds.IsEmpty)
                carriedPrefixes.RemoveAll(prefix => failedPrefixSeeds.ContainsKey(prefix.CaptureSeed));
            carriedPrefixes.AddRange(newPrefixes.Where(prefixes => prefixes != null).SelectMany(prefixes => prefixes));
            var shuffle = new Random(Seeds.Combine(seed, 58713));
            var collections = carriedPrefixes.GroupBy(prefix => prefix.CollectionSeed).TakeLast(3);
            var prefixes = collections.SelectMany(collection =>
            {
                var entries = collection.ToArray();
                shuffle.Shuffle(entries.AsSpan());
                return entries;
            }).TakeLast(OmegaClosePrefixes.Capacity).ToArray();
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(closePoolPath))!);
            OmegaResearchRun.WriteJson(closePoolPath, new ClosePrefixPool("omega-close-prefix-v1", engineHash, rosterHash, prefixes));
        }
        double mainScore = validGames > 0 ? (mainWins + 0.5 * mainDraws) / validGames : 0.5;
        double freshScore = freshGames > 0 ? (freshWins + 0.5 * freshDraws) / freshGames : 0.5;
        double resumedScore = resumedValidGames > 0 ? (resumedWins + 0.5 * resumedDraws) / resumedValidGames : 0.5;
        string oppScoresStr = string.Join(",", Enumerable.Range(0, oppPool.Count).Select(oi =>
        {
            double os = perOppGames[oi] > 0 ? (perOppWins[oi] + 0.5 * perOppDraws[oi]) / perOppGames[oi] : 0.5;
            return $"{oi}:{os:F4}/{perOppGames[oi]}";
        }));
        string oppFreshScores = string.Join(",", Enumerable.Range(0, oppPool.Count).Select(oi =>
            $"{oi}:{perOppFreshWins[oi]}/{perOppFreshDraws[oi]}/{perOppFreshGames[oi]}"));
        Console.WriteLine(
            $"[collect-onpolicy] format={Magic} games={validGames}/{games} steps={allSteps.Count} mainScore={mainScore:F4} " +
            $"fresh={freshGames}(1st={freshFirstGames},2nd={freshSecondGames},score={freshScore:F4}) " +
            $"excluded={matches.Count(match => match.Excluded)} closeResumed={resumedFromClose}(score={resumedScore:F4}) temp={temperature:F3} decks={decks.Length} " +
            $"oppPool={oppPool.Count} oppScores={oppScoresStr} oppFreshCounts={oppFreshScores} fp={behaviorFingerprint[..12]} -> {outOtrajPath}");
        return validGames > 0 && allSteps.Count > 0 ? 0 : 1;
        }
        finally
        {
            foreach (var oi in ownedOppInfs) oi.Dispose();
        }
    }
}
