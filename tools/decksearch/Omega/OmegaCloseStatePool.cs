using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// AlphaDefect（222 §3.2）中后期焦灼局断点重采样池：
/// 在自博弈推进到 T5~T9、非等待抉择（!runner.IsWaitingForInput）且胜率处于 [0.20, 0.80] 时，
/// 抓取合法对局快照并按可学习度权重 [p(1-p)]^3 供 30%~50% 工作协程以新抽牌种子从中盘续打，
/// 将中后期胜负手训练密度提升 3~5 倍。
/// </summary>
internal sealed class OmegaCloseStatePool
{
    public sealed record CloseStateSnapshot(
        BattleState SnapshotState,
        int Viewer,
        int TurnNumber,
        float WinScore,
        float LearnabilityWeight,
        int CaptureSeed,
        PublicHandTracker Tracker0 = null,
        PublicHandTracker Tracker1 = null,
        string DeckSignature = "",
        long TrainingLineage = 0,
        Lazy<CloseStateSnapshot> LazyRestore = null)
    {
        internal int SampledCount { get; set; }
    }

    private readonly int _capacity;
    private readonly int _minTurn;
    private readonly int _maxTurn;
    private readonly float _minWinScore;
    private readonly float _maxWinScore;
    private readonly object _lock = new();
    private readonly List<CloseStateSnapshot> _ring = new();
    private readonly Dictionary<string, int> _deckFreq = new(StringComparer.Ordinal);
    private readonly Random _reservoirRandom;
    private readonly PriorityQueue<int, double> _reservoirKeys = new();
    private long _capturedCount;
    private long _sampledCount;

    public OmegaCloseStatePool(
        int capacity = 2048,
        int minTurn = 3,
        int maxTurn = 11,
        float minWinScore = 0.20f,
        float maxWinScore = 0.80f,
        int reservoirSeed = 410254)
    {
        _capacity = Math.Max(16, capacity);
        _minTurn = minTurn;
        _maxTurn = maxTurn;
        _minWinScore = minWinScore;
        _maxWinScore = maxWinScore;
        _reservoirRandom = new Random(reservoirSeed);
    }

    public int Capacity => _capacity;

    public int Count { get { lock (_lock) return _ring.Count; } }
    public long CapturedCount => Volatile.Read(ref _capturedCount);
    public long SampledCount => Volatile.Read(ref _sampledCount);

    public static float ComputeLearnability(float winScore)
    {
        float p = Math.Clamp(winScore, 0.01f, 0.99f);
        float v = p * (1f - p);
        return v * v;
    }

    /// <summary>尝试在当前合法主阶段决策点记录一个中后期焦灼快照（含双方公开手牌追踪历史，不重洗已在手的手牌）。</summary>
    public bool TryCapture(MatchRunner runner, int viewer, float winScore, int captureSeed, PublicHandTracker tracker0 = null, PublicHandTracker tracker1 = null)
    {
        var snapshot = CreateSnapshot(runner, viewer, winScore, captureSeed, tracker0, tracker1, null);
        if (snapshot == null) return false;
        Store(snapshot);
        return true;
    }

    internal CloseStateSnapshot CreateSnapshot(MatchRunner runner, int viewer, float winScore,
        int captureSeed, PublicHandTracker tracker0, PublicHandTracker tracker1, string deckSignature, long trainingLineage = 0)
    {
        if (runner == null || runner.IsWaitingForInput || runner.PendingChoice != null || runner.Phase == MatchPhase.Finished)
            return null;
        int turn = runner.State.TurnNumber;
        if (turn < _minTurn || turn > _maxTurn)
            return null;
        if (winScore < _minWinScore || winScore > _maxWinScore)
            return null;

        // 231.md 维度4 修复：使用 CloneFastExact 完整保留双方手牌与 PublicHandTracker 一致性，不在抓拍时重洗暗手
        var cloned = runner.State.CloneFastExact(captureSeed);
        string clan0 = cloned.Players[0].Leader?.Def?.Clan.Name ?? "N";
        string clan1 = cloned.Players[1].Leader?.Def?.Clan.Name ?? "N";
        deckSignature ??= string.CompareOrdinal(clan0, clan1) <= 0 ? $"{clan0}|{clan1}" : $"{clan1}|{clan0}";
        return new CloseStateSnapshot(
            cloned, viewer, turn, winScore, ComputeLearnability(winScore), captureSeed,
            tracker0?.CloneForRollout(), tracker1?.CloneForRollout(), deckSignature, trainingLineage);
    }

    internal void Store(CloseStateSnapshot snap)
    {
        lock (_lock)
        {
            _capturedCount++;
            // Uniform reservoir eviction in Store(); apply [p(1-p)]^3 / sqrt(1 + freq) weighting once in TrySampleResumedRunner.
            double key = _reservoirRandom.NextDouble();
            int slot;
            if (_ring.Count < _capacity)
            {
                slot = _ring.Count;
                _ring.Add(snap);
            }
            else
            {
                _reservoirKeys.TryPeek(out slot, out double minimum);
                if (key <= minimum) return;
                _reservoirKeys.Dequeue();
                RemoveDeckFrequencyLocked(_ring[slot].DeckSignature);
                _ring[slot] = snap;
            }
            _reservoirKeys.Enqueue(slot, key);
            if (!string.IsNullOrEmpty(snap.DeckSignature))
                _deckFreq[snap.DeckSignature] = _deckFreq.GetValueOrDefault(snap.DeckSignature) + 1;
            _weightsDirty = true;
        }
    }

    private void RemoveDeckFrequencyLocked(string signature)
    {
        if (string.IsNullOrEmpty(signature) || !_deckFreq.TryGetValue(signature, out int count)) return;
        if (count == 1) _deckFreq.Remove(signature);
        else _deckFreq[signature] = count - 1;
    }

    private void RemoveSlotLocked(int slot)
    {
        RemoveDeckFrequencyLocked(_ring[slot].DeckSignature);
        _reservoirKeys.Remove(slot, out _, out _);
        int tail = _ring.Count - 1;
        if (slot != tail)
        {
            _ring[slot] = _ring[tail];
            _reservoirKeys.Remove(tail, out _, out double key);
            _reservoirKeys.Enqueue(slot, key);
        }
        _ring.RemoveAt(tail);
        _weightsDirty = true;
    }

    private double[] _slotWeights = Array.Empty<double>();
    private double[] _fenwick = Array.Empty<double>();
    private double _totalWeight;
    private bool _weightsDirty = true;

    private double ComputeSlotWeightLocked(int i)
    {
        var snapshot = _ring[i];
        int freq = string.IsNullOrEmpty(snapshot.DeckSignature) ? 1 : _deckFreq.GetValueOrDefault(snapshot.DeckSignature, 1);
        double reusePenalty = 1.0 + 0.5 * snapshot.SampledCount;
        return Math.Max(1e-6, snapshot.LearnabilityWeight) / (Math.Sqrt(1.0 + freq) * reusePenalty);
    }

    private void FenwickAddLocked(int index0, double delta)
    {
        int n = _ring.Count;
        for (int idx = index0 + 1; idx <= n; idx += idx & -idx)
            _fenwick[idx] += delta;
        _totalWeight += delta;
    }

    private void UpdateSlotWeightLocked(int slot)
    {
        if (_weightsDirty || slot < 0 || slot >= _ring.Count || _fenwick.Length <= _ring.Count)
        {
            _weightsDirty = true;
            return;
        }
        double nextW = ComputeSlotWeightLocked(slot);
        double delta = nextW - _slotWeights[slot];
        _slotWeights[slot] = nextW;
        FenwickAddLocked(slot, delta);
    }

    private void RebuildPrefixWeightsLocked()
    {
        int n = _ring.Count;
        if (_slotWeights.Length < n) _slotWeights = new double[Math.Max(n, _capacity)];
        if (_fenwick.Length < n + 1) _fenwick = new double[Math.Max(n, _capacity) + 1];
        Array.Clear(_fenwick, 0, n + 1);
        double acc = 0.0;
        for (int i = 0; i < n; i++)
        {
            double w = ComputeSlotWeightLocked(i);
            _slotWeights[i] = w;
            acc += w;
            int idx = i + 1;
            _fenwick[idx] += w;
            int parent = idx + (idx & -idx);
            if (parent <= n) _fenwick[parent] += _fenwick[idx];
        }
        _totalWeight = acc;
        _weightsDirty = false;
    }

    private int FenwickSampleLocked(double target)
    {
        int n = _ring.Count;
        int pos = 0;
        int bit = 1;
        while ((bit << 1) <= n) bit <<= 1;
        double rem = target;
        for (; bit > 0; bit >>= 1)
        {
            int next = pos + bit;
            if (next <= n && _fenwick[next] < rem)
            {
                rem -= _fenwick[next];
                pos = next;
            }
        }
        return Math.Min(pos, n - 1);
    }

    /// <summary>按可学习度 [p(1-p)]^2 × Rare-Deck 逆频权重抽样焦灼断点（263.md 6.3：Fenwick Tree O(log N) 即时更新与抽样）。</summary>
    public bool TrySampleResumedRunner(int resampleSeed, out MatchRunner resumedRunner, out CloseStateSnapshot chosen)
    {
        resumedRunner = null;
        if (!TrySampleSnapshot(resampleSeed, out chosen)) return false;
        resumedRunner = ResumeSnapshot(chosen, resampleSeed);
        return true;
    }

    internal bool TrySampleSnapshot(int resampleSeed, out CloseStateSnapshot chosen)
    {
        chosen = null;
        CloseStateSnapshot picked = null;
        int pickedSlot = -1;
        var rng = new Random(resampleSeed);
        for (int attempt = 0; attempt < 4; attempt++)
        {
            int slot;
            lock (_lock)
            {
                if (_ring.Count == 0) return false;
                if (_weightsDirty) RebuildPrefixWeightsLocked();
                double r = rng.NextDouble() * _totalWeight;
                slot = FenwickSampleLocked(r);
                picked = _ring[slot];
                pickedSlot = slot;
            }
            if (picked.SnapshotState != null) break;

            var materialized = picked.LazyRestore?.Value;
            lock (_lock)
            {
                if (slot >= _ring.Count || !ReferenceEquals(_ring[slot], picked))
                    slot = _ring.FindIndex(snapshot => ReferenceEquals(snapshot, picked));
                if (slot >= 0)
                {
                    if (materialized?.SnapshotState != null) { _ring[slot] = materialized; pickedSlot = slot; }
                    else RemoveSlotLocked(slot);
                }
            }
            picked = materialized;
            if (picked?.SnapshotState != null) break;
        }
        if (picked?.SnapshotState == null) return false;
        lock (_lock)
        {
            picked.SampledCount++;
            if (pickedSlot >= 0 && pickedSlot < _ring.Count && ReferenceEquals(_ring[pickedSlot], picked))
                UpdateSlotWeightLocked(pickedSlot);
            else
                _weightsDirty = true;
        }
        chosen = picked;
        Interlocked.Increment(ref _sampledCount);
        return true;
    }

    internal static MatchRunner ResumeSnapshot(CloseStateSnapshot picked, int resampleSeed)
    {
        // 231.md 维度4 修复：精确克隆后仅重洗双方牌库（Deck）顺序，保持已在手的实体与 PublicHandTracker 严格一致
        var freshState = picked.SnapshotState.CloneFastExact(resampleSeed);
        var shufRng = new Random(Seeds.Combine(resampleSeed, 5113));
        for (int p = 0; p < 2; p++)
        {
            var deck = freshState.Players[p].Deck;
            for (int i = deck.Count - 1; i > 0; i--)
            {
                int j = shufRng.Next(i + 1);
                (deck[i], deck[j]) = (deck[j], deck[i]);
            }
        }
        return MatchRunner.AttachPlaying(freshState);
    }

    public object ExportStats() => new
    {
        capacity = _capacity,
        stored = Count,
        captured = CapturedCount,
        sampled = SampledCount,
        turnWindow = new[] { _minTurn, _maxTurn },
        winScoreWindow = new[] { _minWinScore, _maxWinScore },
    };
}
