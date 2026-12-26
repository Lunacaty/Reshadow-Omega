using System;
using System.Buffers;
using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Runtime.Intrinsics;
using System.Runtime.Intrinsics.X86;
using System.Threading;
using System.Threading.Channels;
using System.Threading.Tasks;

namespace ShadowverseFan.DeckSearch.Omega;

internal sealed record OmegaPrediction(
    float[] PolicyLogits,              // [ActionCount]
    float LossProb,
    float DrawProb,
    float WinProb,
    float WinScore,                    // WinProb + 0.5 * DrawProb in [0, 1]
    float[] OpponentDeckPosterior,     // [NumCards] expected remaining copies in [0, 3]
    float[] HiddenSlotTopCardScores,   // [MaxEntityTokens] optional belief confidence
    short[] HiddenSlotTopCardIdx);     // [MaxEntityTokens] predicted cardIdx per opp hand slot

internal enum OmegaOutput { Full = 0, Value = 1, Policy = 2, PolicyValue = 3 }

internal interface IOmegaInferencer : IDisposable
{
    int NumCards { get; }
    int PolicyHeadCount => 1;
    string BackendName { get; }
    string WeightFingerprint => throw new NotSupportedException("This predictor has no frozen weight identity.");
    OmegaPrediction Evaluate(in EncodedObservation obs);
    OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch);
    Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs) => Task.FromResult(Evaluate(obs));
    Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch) => Task.FromResult(EvaluateBatch(batch));
    Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs, OmegaOutput output) => EvaluateAsync(obs);
    Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output) => EvaluateBatchAsync(batch);
    OmegaPrediction EvaluateWithHead(in EncodedObservation obs, OmegaOutput output, int headIdx) => Evaluate(obs);
    Task<OmegaPrediction> EvaluateWithHeadAsync(EncodedObservation obs, OmegaOutput output, int headIdx)
        => Task.FromResult(EvaluateWithHead(obs, output, headIdx));
    Task<OmegaPrediction[]> EvaluateBatchWithHeadAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output, int headIdx)
    {
        var res = new OmegaPrediction[batch.Count];
        for (int i = 0; i < batch.Count; i++) res[i] = EvaluateWithHead(batch[i], output, headIdx);
        return Task.FromResult(res);
    }
}

/// <summary>
/// Phase 1.4 整局一致探索头包装器：将底层推理器固定到指定策略头（headIdx ∈ 0..K-1，或 -1 表示多头均值），
/// 从起手换牌到终局全程使用同一策略头；Dispose 不释放底层共享推理器。
/// </summary>
internal sealed class HeadScopedInferencer(IOmegaInferencer inner, int headIdx) : IOmegaInferencer
{
    public int HeadIdx { get; } = headIdx;
    public int NumCards => inner.NumCards;
    public int PolicyHeadCount => inner.PolicyHeadCount;
    public string BackendName => $"{inner.BackendName}[h={HeadIdx}]";
    public string WeightFingerprint => inner.WeightFingerprint;
    public OmegaPrediction Evaluate(in EncodedObservation obs) => inner.EvaluateWithHead(obs, OmegaOutput.Full, HeadIdx);
    public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
    {
        var res = new OmegaPrediction[batch.Count];
        res = inner.EvaluateBatchWithHeadAsync(batch, OmegaOutput.Full, HeadIdx).GetAwaiter().GetResult();
        return res;
    }
    public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs) => inner.EvaluateWithHeadAsync(obs, OmegaOutput.Full, HeadIdx);
    public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs, OmegaOutput output) => inner.EvaluateWithHeadAsync(obs, output, HeadIdx);
    public Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch) => inner.EvaluateBatchWithHeadAsync(batch, OmegaOutput.Full, HeadIdx);
    public Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output) => inner.EvaluateBatchWithHeadAsync(batch, output, HeadIdx);
    public OmegaPrediction EvaluateWithHead(in EncodedObservation obs, OmegaOutput output, int h) => inner.EvaluateWithHead(obs, output, h);
    public Task<OmegaPrediction> EvaluateWithHeadAsync(EncodedObservation obs, OmegaOutput output, int h) => inner.EvaluateWithHeadAsync(obs, output, h);
    public Task<OmegaPrediction[]> EvaluateBatchWithHeadAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output, int h) => inner.EvaluateBatchWithHeadAsync(batch, output, h);
    public void Dispose() { }
}

internal sealed record OmegaInferenceCounters(long CudaItems, long SimdItems, long CudaFaults,
    int InFlightLimit = 0, int PeakInFlight = 0, long ReservedPayloadByteLimit = 0,
    long WideActionSimdItems = 0);

/// <summary>
/// 纯 C# 零外部依赖原生 SIMD 推理引擎（System.Numerics.Vector 硬件加速 + 线程本地零分配缓冲）。
/// 直接读取 PyTorch 导出的 RNETv210 权重文件，与 PyTorch FP32 逐算子误差 &lt; 1e-4。
/// </summary>
internal sealed class NativeSimdInferencer : IOmegaInferencer
{
    public int NumCards { get; }
    public int ModelDim { get; }
    public int NumHeads { get; }
    public int NumLayers { get; }
    public bool IsV2 { get; }
    public int FfnDim { get; }
    public int ActionHeads { get; }
    public int DeckQueries { get; }
    public int PolicyHeadCount { get; }
    public string BackendName => $"NativeSIMD(v5,d={ModelDim},L={NumLayers},K={PolicyHeadCount})";
    public string WeightFingerprint { get; }

    private sealed class ActionBlockWeights
    {
        public float[] NormGamma;
        public float[] Wqkv, Bqkv;
        public float[] QNorm, KNorm;
        public float[] Wo, Bo;
        public float Gate;
        public float[] FfnNorm;
        public float[] FfnGateW, FfnGateB;
        public float[] FfnUpW, FfnUpB;
        public float[] FfnDownW, FfnDownB;
        public float FfnScale;
        public float[] ActionRelBias; // [5 * ActionHeads]
    }

    private readonly float[] _astOnlyCardEmb;
    private readonly float[] _pureAstFullNormCardEmb;
    private readonly float[] _fullCardEmb;
    private readonly float[] _featProjW;   // [D * EntityFeatureDim]
    private readonly float[] _featProjB;   // [D]
    private readonly float[] _clanEmb;     // [8 * D]
    private readonly int[][] _constructibleByClan;

    private sealed class TransformerBlockWeights
    {
        public float[] Ln1Gamma;
        public float[] Wqkv, Bqkv;         // [3D * D], [3D]
        public float[] QNormGamma, KNormGamma; // QK-Norm [headDim]
        public float[] Wo, Bo;             // [D * D], [D]
        public float[] Ln2Gamma;
        public float[] FfnGateW, FfnGateB; // SwiGLU [FfnDim * D]
        public float[] FfnUpW, FfnUpB;     // SwiGLU [FfnDim * D]
        public float[] FfnDownW, FfnDownB; // SwiGLU [D * FfnDim]
        public float[] AdaW, AdaB;         // AdaLN Conditioned RMSNorm [2D * D], [2D]
    }

    private readonly TransformerBlockWeights[] _layers;
    private readonly float[] _finalLnGamma;

    // Pointer + Tactical Edge Policy Head
    private readonly float[] _srcProjW, _srcProjB;         // [D * D], [D]
    private readonly float[] _dstProjW, _dstProjB;         // [D * D], [D]
    private readonly float[] _ctxProjW, _ctxProjB;         // [D * D], [D]
    private readonly float[] _actFeatProjW, _actFeatProjB; // [D * ActionFeatureDim], [D]
    private readonly float[] _kindEmb;                     // [16 * D]
    private readonly float[] _polHidW, _polHidB;           // [(D/2) * D], [D/2]
    private readonly float[] _polOutW;                     // [PolicyHeadCount * (D/2)]
    private readonly float[] _polOutB;                     // [PolicyHeadCount]

    // WDL Value Head
    private readonly float[] _wdlHidW, _wdlHidB;           // [D * 2D], [D]
    private readonly float[] _wdlOutW, _wdlOutB;           // [3 * D], [3]

    // Opponent Belief Net
    private readonly float[] _belObsW, _belObsWT, _belObsB; // [D * NumCards], pre-transposed [NumCards * D], [D]
    private readonly float[] _belHidW, _belHidB;           // [D * 2D], [D]
    private readonly float[] _belDeckW, _belDeckB;         // [NumCards * D], [NumCards]
    private readonly float[] _belSlotFeatW, _belSlotFeatB; // [D * SlotFeatDim], [D]
    private readonly float[] _belSlotQueryW, _belSlotQueryB; // [D * D], [D]
    private readonly int _relLayers;

    // V2 Extensions: SemanticBeliefV2 + DeckAttentionPool + ActionSetAttention
    private readonly float[] _belSemProjW, _belSemProjB;
    private readonly float[] _belCtxProjW, _belCtxProjB;
    private readonly float[] _belHistoryW, _belHistoryB;
    private readonly float[] _deckQueries;                 // [DeckQueries * D]
    private readonly float[] _deckOutProjW, _deckOutProjB; // [D * (DeckQueries * D)]
    private readonly float[] _nullSrc, _nullDst, _actInNormGamma;
    private readonly ActionBlockWeights[] _actionBlocks;
    // V5: AdaLN + Bilinear + zone_emb + 2-layer ActionSetBlock + per-layer entity relations
    public bool HasAdaLn { get; }
    public bool HasBilinear { get; }
    public bool HasZoneEmb { get; }
    public bool HasActionSetBlock { get; }
    public bool HasSlotCapacity { get; }
    public bool IsOmegaV4 { get; }
    public bool IsOmegaV5 { get; }
    private readonly bool _clanDeckContext;
    private readonly int _beliefPrototypes;
    private readonly float[] _deckQueryCondition;
    private readonly float[] _prototypeGateW, _prototypeGateB, _prototypeW, _slotRiskW, _slotRiskB;
    private readonly float[] _belCtxOutW, _belCtxOutB;
    private readonly float[] _cardThreat, _entityRelations;
    private readonly float[] _condProjW, _condProjB;         // [D * EntityFeatureDim], [D]
    private readonly float[] _biScale;                       // [D]
    private readonly float[] _zoneEmb;                       // [16 * D]

    private readonly bool[] _cardIsToken;   // [NumCards]
    private readonly bool[] _zeroShotMasked; // [NumCards] 可选零样本留出候选屏蔽（与 Python zero_shot_mask 严格一致）
    private readonly byte[] _cardClan;      // [NumCards] 0..7，0 = 中立
    internal static int SlotFeatDim => OmegaEncoder.LegacyEntityFeatureDim - OmegaEncoder.SlotFeatStart;

    private sealed class ThreadScratch(int numCards, int d, int maxTok, int ffnDim, int deckQueries)
    {
        public readonly float[] ObsFloat = new float[numCards];
        public readonly float[] ObsSem = new float[d];
        public readonly float[] BelObs = new float[d];
        public readonly float[] BelExtra = new float[d];
        public readonly float[] BelIn = new float[2 * d];
        public readonly float[] BelHid = new float[d];
        public readonly float[] DeckPostLogits = new float[numCards];
        public readonly float[] MyDeckVec = new float[d];
        public readonly float[] DeckPooled = new float[Math.Max(1, deckQueries) * d];
        public readonly float[] DeckScores = new float[numCards];
        public readonly float[] Slot4 = new float[SlotFeatDim];
        public readonly float[] SlotQuery = new float[d];
        public readonly float[] SlotLogits = new float[numCards];
        public float[] SlotRows = [];
        public float[] SlotMass = [];
        public float[] SlotProjected = [];
        public float[] SlotProposal = [];
        public float[] SlotRemaining = [];
        public readonly float[] DeckPosterior = new float[numCards];
        public readonly short[] SlotTopIdx = new short[maxTok];
        public readonly float[] SlotTopScore = new float[maxTok];
        public readonly float[] X = new float[maxTok * d];
        public readonly float[] NormBuf = new float[maxTok * d];
        public readonly float[] Qkv = new float[maxTok * 3 * d];
        public readonly float[] AttnOut = new float[maxTok * d];
        public readonly float[] ProjOut = new float[d];
        public readonly float[] FfnMid = new float[maxTok * Math.Max(2 * d, ffnDim)];
        public readonly float[] FfnUp = new float[maxTok * Math.Max(2 * d, ffnDim)];
        public float[] Scores = new float[Math.Max(maxTok, OmegaEncoder.MaxActions)];
        public readonly float[] StateSummary = new float[3 * d];
        public readonly float[] WdlHid = new float[d];
        public readonly float[] WdlLogits = new float[3];
        public readonly float[] SrcCache = new float[maxTok * d];
        public readonly float[] DstCache = new float[maxTok * d];
        public readonly float[] CtxVec = new float[d];
        public readonly float[] ActVec = new float[d];
        public readonly float[] SumVec = new float[d];
        public float[] JointActs = new float[OmegaEncoder.MaxActions * d];
        public float[] ActNorm = new float[OmegaEncoder.MaxActions * d];
        public float[] ActQkv = new float[OmegaEncoder.MaxActions * 3 * d];
        public float[] ActAttnOut = new float[OmegaEncoder.MaxActions * d];
        public byte[] ActRelKeys = new byte[OmegaEncoder.MaxActions * OmegaEncoder.MaxActions];
        public readonly float[] PolHid = new float[d / 2];
        public readonly float[] CondVec = new float[d];
        public readonly float[] AdaBuf = new float[2 * d];
        public readonly float[] EffGamma1 = new float[d];
        public readonly float[] EffGamma2 = new float[d];

        public void EnsureActionCapacity(int actN, int dim)
        {
            if (actN > Scores.Length) Scores = new float[actN];
            if (actN * dim > JointActs.Length)
            {
                JointActs = new float[actN * dim];
                ActNorm = new float[actN * dim];
                ActQkv = new float[actN * 3 * dim];
                ActAttnOut = new float[actN * dim];
            }
            if (actN * actN > ActRelKeys.Length)
                ActRelKeys = new byte[actN * actN];
        }
    }

    private readonly ThreadLocal<ThreadScratch> _scratch;

    public NativeSimdInferencer(string rnetFilePath, IReadOnlyCollection<int> maskedZeroShotIndices = null)
    {
        WeightFingerprint = OmegaResearchRun.HashFile(rnetFilePath);
        using var fs = File.OpenRead(rnetFilePath);
        using var br = new BinaryReader(fs);
        string magic = new string(br.ReadChars(8));
        if (magic != "RNETv220" && magic != "RNETv221")
            throw new InvalidDataException(
                $"仅支持 Omega V5 权重头 RNETv220 / RNETv221（收到：{magic}）。旧版 V1-V4 权重已移除，请使用 V5 重新导出。");
        bool isV221 = magic == "RNETv221";
        IsV2 = true;
        HasAdaLn = true;
        HasBilinear = true;
        HasZoneEmb = true;
        HasSlotCapacity = true;
        HasActionSetBlock = true;
        IsOmegaV4 = true;
        IsOmegaV5 = true;
        _clanDeckContext = true;
        _beliefPrototypes = 32;

        NumCards = br.ReadInt32();
        ModelDim = br.ReadInt32();
        NumHeads = br.ReadInt32();
        NumLayers = br.ReadInt32();
        int fDim = br.ReadInt32();
        int aDim = br.ReadInt32();
        int slotFeatDim = br.ReadInt32();
        int d = ModelDim;
        FfnDim = br.ReadInt32();
        ActionHeads = br.ReadInt32();
        DeckQueries = br.ReadInt32();
        int numActBlocks = br.ReadInt32();
        PolicyHeadCount = isV221 ? br.ReadInt32() : 1;
        if (PolicyHeadCount < 1 || PolicyHeadCount > 16)
            throw new InvalidDataException($"RNETv221 PolicyHeadCount 非法：{PolicyHeadCount}");

        if (fDim != OmegaEncoder.EntityFeatureDim || aDim != OmegaEncoder.ActionFeatureDim || slotFeatDim != SlotFeatDim)
            throw new InvalidDataException(
                $"RNETv220 维度不匹配：fDim={fDim}/{OmegaEncoder.EntityFeatureDim}, aDim={aDim}/{OmegaEncoder.ActionFeatureDim}, slot={slotFeatDim}/{SlotFeatDim}");

        var metaBytes = new byte[NumCards];
        if (br.Read(metaBytes, 0, NumCards) != NumCards)
            throw new InvalidDataException("RNET 卡牌元数据区意外提前结束。");
        _cardIsToken = new bool[NumCards];
        _cardClan = new byte[NumCards];
        for (int i = 0; i < NumCards; i++)
        {
            _cardClan[i] = (byte)(metaBytes[i] & 0x0F);
            _cardIsToken[i] = (metaBytes[i] & 0x80) != 0;
        }
        if (maskedZeroShotIndices != null && maskedZeroShotIndices.Count > 0)
        {
            _zeroShotMasked = new bool[NumCards];
            foreach (int zi in maskedZeroShotIndices)
                if (zi >= 0 && zi < NumCards) _zeroShotMasked[zi] = true;
        }
        // 262.md P2-4：按对手职业预索引合法构筑卡，信念层矩阵乘跳过 ~80% 衍生与异职业卡
        _constructibleByClan = new int[8][];
        for (int cl = 0; cl < 8; cl++)
        {
            var list = new List<int>(NumCards / 4);
            for (int c = 0; c < NumCards; c++)
            {
                if (_cardIsToken[c] || (_zeroShotMasked != null && _zeroShotMasked[c])) continue;
                if (cl != 0 && _cardClan[c] != 0 && _cardClan[c] != cl) continue;
                list.Add(c);
            }
            _constructibleByClan[cl] = list.ToArray();
        }

        float[] ReadVec(int len)
        {
            var arr = new float[len];
            var bytes = br.ReadBytes(len * sizeof(float));
            if (bytes.Length != len * sizeof(float))
                throw new InvalidDataException(
                    $"RNET 文件意外结束：期望读取 {len * sizeof(float)} 字节，实际只读到 {bytes.Length} 字节。");
            Buffer.BlockCopy(bytes, 0, arr, 0, bytes.Length);
            return arr;
        }

        _astOnlyCardEmb = ReadVec(NumCards * d);
        _fullCardEmb = ReadVec(NumCards * d);
        _featProjW = ReadVec(d * fDim);
        _featProjB = ReadVec(d);
        _clanEmb = ReadVec(8 * d);
        _zoneEmb = ReadVec(16 * d);

        int headDim = d / NumHeads;
        _layers = new TransformerBlockWeights[NumLayers];
        for (int i = 0; i < NumLayers; i++)
        {
            _layers[i] = new TransformerBlockWeights
            {
                Ln1Gamma = ReadVec(d),
                Wqkv = ReadVec(3 * d * d), Bqkv = ReadVec(3 * d),
                QNormGamma = ReadVec(headDim), KNormGamma = ReadVec(headDim),
                Wo = ReadVec(d * d), Bo = ReadVec(d),
                Ln2Gamma = ReadVec(d),
                FfnGateW = ReadVec(FfnDim * d), FfnGateB = ReadVec(FfnDim),
                FfnUpW = ReadVec(FfnDim * d), FfnUpB = ReadVec(FfnDim),
                FfnDownW = ReadVec(d * FfnDim), FfnDownB = ReadVec(d),
                AdaW = ReadVec(2 * d * d), AdaB = ReadVec(2 * d),
            };
        }
        _finalLnGamma = ReadVec(d);
        _condProjW = ReadVec(d * fDim); _condProjB = ReadVec(d);
        _relLayers = Math.Min(2, NumLayers);
        _entityRelations = ReadVec(16 * _relLayers * NumHeads);

        _srcProjW = ReadVec(d * d); _srcProjB = ReadVec(d);
        _dstProjW = ReadVec(d * d); _dstProjB = ReadVec(d);
        _ctxProjW = ReadVec(d * 3 * d); _ctxProjB = ReadVec(d);
        _actFeatProjW = ReadVec(d * aDim); _actFeatProjB = ReadVec(d);
        _kindEmb = ReadVec(16 * d);
        _biScale = ReadVec(d);
        _actInNormGamma = ReadVec(d);
        _nullSrc = ReadVec(d); _nullDst = ReadVec(d);
        int actHeadDim = d / ActionHeads;
        _actionBlocks = new ActionBlockWeights[numActBlocks];
        for (int b = 0; b < numActBlocks; b++)
        {
            _actionBlocks[b] = new ActionBlockWeights
            {
                NormGamma = ReadVec(d),
                Wqkv = ReadVec(3 * d * d), Bqkv = ReadVec(3 * d),
                QNorm = ReadVec(actHeadDim), KNorm = ReadVec(actHeadDim),
                Wo = ReadVec(d * d), Bo = ReadVec(d),
                Gate = ReadVec(1)[0],
                FfnNorm = ReadVec(d),
                FfnGateW = ReadVec(d * d), FfnGateB = ReadVec(d),
                FfnUpW = ReadVec(d * d), FfnUpB = ReadVec(d),
                FfnDownW = ReadVec(d * d), FfnDownB = ReadVec(d),
                FfnScale = ReadVec(1)[0],
                ActionRelBias = ReadVec(5 * ActionHeads),
            };
        }
        _polHidW = ReadVec((d / 2) * d); _polHidB = ReadVec(d / 2);
        _polOutW = ReadVec(PolicyHeadCount * (d / 2));
        _polOutB = ReadVec(PolicyHeadCount);

        _wdlHidW = ReadVec(d * 3 * d); _wdlHidB = ReadVec(d);
        _wdlOutW = ReadVec(3 * d); _wdlOutB = ReadVec(3);

        _belObsW = ReadVec(d * NumCards); _belObsB = ReadVec(d);
        _belObsWT = new float[NumCards * d];
        for (int r = 0; r < d; r++)
            for (int c = 0; c < NumCards; c++)
                _belObsWT[c * d + r] = _belObsW[r * NumCards + c];
        _belHidW = ReadVec(d * 2 * d); _belHidB = ReadVec(d);
        _belDeckW = ReadVec(NumCards * d); _belDeckB = ReadVec(NumCards);
        _belSlotFeatW = ReadVec(d * slotFeatDim); _belSlotFeatB = ReadVec(d);
        _belSlotQueryW = ReadVec(d * d); _belSlotQueryB = ReadVec(d);
        _pureAstFullNormCardEmb = ReadVec(NumCards * d);
        _belSemProjW = ReadVec(d * d); _belSemProjB = ReadVec(d);
        _belCtxProjW = ReadVec(d * fDim); _belCtxProjB = ReadVec(d);
        _belHistoryW = ReadVec(d * d); _belHistoryB = new float[d];
        _belCtxOutW = ReadVec(d * d); _belCtxOutB = new float[d];
        _prototypeGateW = ReadVec(_beliefPrototypes * d); _prototypeGateB = ReadVec(_beliefPrototypes);
        _prototypeW = ReadVec(NumCards * _beliefPrototypes);
        _slotRiskW = ReadVec(d * 3); _slotRiskB = ReadVec(d);
        _cardThreat = ReadVec(NumCards);
        _deckQueries = ReadVec(DeckQueries * d);
        _deckQueryCondition = ReadVec(DeckQueries * d * fDim);
        _deckOutProjW = ReadVec(d * DeckQueries * d); _deckOutProjB = ReadVec(d);

        if (fs.Position != fs.Length)
            throw new InvalidDataException(
                $"RNETv220 文件尾部存在 {fs.Length - fs.Position} 个未消费字节，格式与当前读取端不匹配。");

        _scratch = new ThreadLocal<ThreadScratch>(() => new ThreadScratch(NumCards, d, OmegaEncoder.MaxEntityTokens, FfnDim, DeckQueries));
    }

    private NativeSimdInferencer(
        NativeSimdInferencer src,
        int newNumCards,
        byte[] newCardClan,
        bool[] newCardIsToken,
        float[] newAstOnly,
        float[] newPureAstFullNorm,
        float[] newFullEmb,
        int[] oldIdxForNewCard,
        float defaultBelBias,
        float[] newCardThreat,
        string weightFingerprint)
    {
        NumCards = newNumCards;
        ModelDim = src.ModelDim;
        NumHeads = src.NumHeads;
        NumLayers = src.NumLayers;
        IsV2 = src.IsV2;
        FfnDim = src.FfnDim;
        ActionHeads = src.ActionHeads;
        DeckQueries = src.DeckQueries;
        HasAdaLn = src.HasAdaLn;
        HasBilinear = src.HasBilinear;
        HasZoneEmb = src.HasZoneEmb;
        HasActionSetBlock = src.HasActionSetBlock;
        HasSlotCapacity = src.HasSlotCapacity;
        IsOmegaV4 = src.IsOmegaV4;
        IsOmegaV5 = src.IsOmegaV5;
        _clanDeckContext = src._clanDeckContext;
        _beliefPrototypes = src._beliefPrototypes;
        WeightFingerprint = weightFingerprint;

        _cardClan = newCardClan;
        _cardIsToken = newCardIsToken;
        _zeroShotMasked = null;
        _constructibleByClan = new int[8][];
        for (int cl = 0; cl < 8; cl++)
        {
            var list = new List<int>(newNumCards / 4);
            for (int c = 0; c < newNumCards; c++)
            {
                if (_cardIsToken[c]) continue;
                if (cl != 0 && _cardClan[c] != 0 && _cardClan[c] != cl) continue;
                list.Add(c);
            }
            _constructibleByClan[cl] = list.ToArray();
        }
        _astOnlyCardEmb = newAstOnly;
        _pureAstFullNormCardEmb = newPureAstFullNorm;
        _fullCardEmb = newFullEmb;

        // Share immutable backbone / head weights directly with base model
        _featProjW = src._featProjW; _featProjB = src._featProjB;
        _clanEmb = src._clanEmb;
        _layers = src._layers;
        _finalLnGamma = src._finalLnGamma;
        _srcProjW = src._srcProjW; _srcProjB = src._srcProjB;
        _dstProjW = src._dstProjW; _dstProjB = src._dstProjB;
        _ctxProjW = src._ctxProjW; _ctxProjB = src._ctxProjB;
        _actFeatProjW = src._actFeatProjW; _actFeatProjB = src._actFeatProjB;
        _kindEmb = src._kindEmb;
        _polHidW = src._polHidW; _polHidB = src._polHidB;
        _polOutW = src._polOutW; _polOutB = src._polOutB;
        _wdlHidW = src._wdlHidW; _wdlHidB = src._wdlHidB;
        _wdlOutW = src._wdlOutW; _wdlOutB = src._wdlOutB;
        _belObsB = src._belObsB;
        _belHidW = src._belHidW; _belHidB = src._belHidB;
        _belSlotFeatW = src._belSlotFeatW; _belSlotFeatB = src._belSlotFeatB;
        _belSlotQueryW = src._belSlotQueryW; _belSlotQueryB = src._belSlotQueryB;
        _relLayers = src._relLayers;
        _belSemProjW = src._belSemProjW; _belSemProjB = src._belSemProjB;
        _belCtxProjW = src._belCtxProjW; _belCtxProjB = src._belCtxProjB;
        _belHistoryW = src._belHistoryW; _belHistoryB = src._belHistoryB;
        _deckQueries = src._deckQueries;
        _deckOutProjW = src._deckOutProjW; _deckOutProjB = src._deckOutProjB;
        _nullSrc = src._nullSrc; _nullDst = src._nullDst; _actInNormGamma = src._actInNormGamma;
        _actionBlocks = src._actionBlocks;
        _deckQueryCondition = src._deckQueryCondition;
        _prototypeGateW = src._prototypeGateW; _prototypeGateB = src._prototypeGateB;
        _slotRiskW = src._slotRiskW; _slotRiskB = src._slotRiskB;
        _belCtxOutW = src._belCtxOutW; _belCtxOutB = src._belCtxOutB;
        _entityRelations = src._entityRelations;
        _condProjW = src._condProjW; _condProjB = src._condProjB;
        _biScale = src._biScale;
        _zoneEmb = src._zoneEmb;

        // Remap card-count-dependent belief matrices by CardId (matching load_compatible_state_dict)
        int d = ModelDim;
        int oldN = src.NumCards;
        _belObsW = new float[d * newNumCards];
        _belObsWT = new float[newNumCards * d];
        _belDeckW = new float[newNumCards * d];
        _belDeckB = new float[newNumCards];
        Array.Fill(_belDeckB, defaultBelBias);
        if (src._prototypeW != null)
            _prototypeW = new float[newNumCards * _beliefPrototypes];
        _cardThreat = newCardThreat;

        for (int newI = 0; newI < newNumCards; newI++)
        {
            int oldI = oldIdxForNewCard[newI];
            if (oldI < 0 || oldI >= oldN) continue;
            for (int r = 0; r < d; r++)
            {
                float v = src._belObsW[r * oldN + oldI];
                _belObsW[r * newNumCards + newI] = v;
                _belObsWT[newI * d + r] = v;
            }
            Array.Copy(src._belDeckW, oldI * d, _belDeckW, newI * d, d);
            _belDeckB[newI] = src._belDeckB[oldI];
            if (_prototypeW != null && src._prototypeW != null)
                Array.Copy(src._prototypeW, oldI * _beliefPrototypes, _prototypeW, newI * _beliefPrototypes, _beliefPrototypes);
        }

        _scratch = new ThreadLocal<ThreadScratch>(() => new ThreadScratch(NumCards, d, OmegaEncoder.MaxEntityTokens, FfnDim, DeckQueries));
    }

    internal NativeSimdInferencer CreateAdaptedForPool(
        int newNumCards,
        byte[] newCardClan,
        bool[] newCardIsToken,
        float[] newAstOnly,
        float[] newPureAstFullNorm,
        float[] newFullEmb,
        int[] oldIdxForNewCard,
        float defaultBelBias,
        float[] newCardThreat,
        string weightFingerprint)
        => new NativeSimdInferencer(
            this, newNumCards, newCardClan, newCardIsToken,
            newAstOnly, newPureAstFullNorm, newFullEmb,
            oldIdxForNewCard, defaultBelBias, newCardThreat, weightFingerprint);

    public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
    {
        var res = new OmegaPrediction[batch.Count];
        if (batch.Count >= 16)
            Parallel.For(0, batch.Count, i => res[i] = Evaluate(batch[i]));
        else
            for (int i = 0; i < batch.Count; i++)
                res[i] = Evaluate(batch[i]);
        return res;
    }

    public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs, OmegaOutput output)
        => Task.FromResult(Evaluate(obs, output));

    public Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output)
    {
        var res = new OmegaPrediction[batch.Count];
        if (batch.Count >= 2)
            Parallel.For(0, batch.Count, i => res[i] = Evaluate(batch[i], output));
        else if (batch.Count == 1)
            res[0] = Evaluate(batch[0], output);
        return Task.FromResult(res);
    }

    public OmegaPrediction Evaluate(in EncodedObservation obs) => Evaluate(obs, OmegaOutput.Full, -1);

    public OmegaPrediction Evaluate(in EncodedObservation obs, OmegaOutput output) => Evaluate(obs, output, -1);

    public OmegaPrediction EvaluateWithHead(in EncodedObservation obs, OmegaOutput output, int headIdx)
        => Evaluate(obs, output, headIdx);

    public Task<OmegaPrediction> EvaluateWithHeadAsync(EncodedObservation obs, OmegaOutput output, int headIdx)
        => Task.FromResult(Evaluate(obs, output, headIdx));

    public OmegaPrediction Evaluate(in EncodedObservation obs, OmegaOutput output, int headIdx)
    {
        using var timing = OmegaTiming.Begin("simd-inference");
        var sc = _scratch.Value!;
        int d = ModelDim;
        int maxTok = OmegaEncoder.MaxEntityTokens;
        int fDim = OmegaEncoder.EntityFeatureDim;
        int aDim = OmegaEncoder.ActionFeatureDim;
        Span<float> global = stackalloc float[fDim];
        obs.EntityFeatures.AsSpan(0, fDim).CopyTo(global);
        global[OmegaEncoder.CemeteryFeatureStart..].Clear();

        // 1. OpponentBeliefNet (+ V2 AST semantic pooling & global context)
        // 231/232.md 维度5/7 优化：ObservedOppBag 稀疏度 >95%，按预转置 _belObsWT 连续 SIMD 累加
        Array.Copy(_belObsB, 0, sc.BelObs, 0, d);
        var belObsSpan = sc.BelObs.AsSpan(0, d);
        float obsCnt = 0f;
        if (IsV2) Array.Clear(sc.ObsSem, 0, d);
        for (int c = 0; c < NumCards; c++)
        {
            int cnt = obs.ObservedOppBag[c];
            if (cnt <= 0) continue;
            SimdOps.AddScaled(belObsSpan, _belObsWT.AsSpan(c * d, d), cnt / 3f);
            if (IsV2)
            {
                obsCnt += cnt;
                SimdOps.AddScaled(sc.ObsSem.AsSpan(0, d), _astOnlyCardEmb.AsSpan(c * d, d), cnt);
            }
        }
        if (IsV2)
        {
            if (obsCnt > 0f)
            {
                SimdOps.ScaleInPlace(sc.ObsSem.AsSpan(0, d), 1f / obsCnt);
            }
            Linear(_belSemProjW, _belSemProjB, sc.ObsSem, sc.BelExtra, d, d);
            SimdOps.Add(sc.BelObs, sc.BelExtra, sc.BelObs);
            LinearSpan(_belCtxProjW, _belCtxProjB, global, sc.BelExtra, d, fDim);
            SimdOps.Add(sc.BelObs, sc.BelExtra, sc.BelObs);
            if (_belHistoryW != null)
            {
                Array.Clear(sc.ObsSem);
                float totalWeight = 0f;
                for (int t = 0; t < maxTok; t++)
                {
                    int card = obs.CardIndices[t];
                    if (obs.PadMask[t] || card == -1) continue;
                    int offset = t * fDim;
                    float zone = obs.EntityFeatures[offset];
                    if (zone != 7f && zone != 12f) continue;
                    int index = Math.Clamp(card < 0 ? -2 - card : card, 0, NumCards - 1);
                    float weight = zone == 12f ? MathF.Max(0f, 1.25f - obs.EntityFeatures[offset + 9] + 0.25f * obs.EntityFeatures[offset + 10]) : 1f;
                    SimdOps.AddScaled(sc.ObsSem, _astOnlyCardEmb.AsSpan(index * d, d), weight);
                    totalWeight += weight;
                }
                SimdOps.ScaleInPlace(sc.ObsSem, 1f / Math.Max(1f, totalWeight));
                Linear(_belHistoryW, _belHistoryB, sc.ObsSem, sc.BelExtra, d, d);
                SimdOps.Add(sc.BelObs, sc.BelExtra, sc.BelObs);
            }
        }

        int clanOff = Math.Clamp((int)obs.OpponentClanIdx, 0, 7) * d;
        Array.Copy(_clanEmb, clanOff, sc.BelIn, 0, d);
        Array.Copy(sc.BelObs, 0, sc.BelIn, d, d);

        LinearSiLU(_belHidW, _belHidB, sc.BelIn, sc.BelHid, d, 2 * d);
        int oppClan = Math.Clamp((int)obs.OpponentClanIdx, 0, 7);
        int[] validCards = _constructibleByClan[oppClan];
        var overridePosterior = obs.OverrideDeckPosterior is { Length: > 0 } ov && ov.Length == NumCards ? ov : null;
        var deckPosterior = output == OmegaOutput.Full ? new float[NumCards] : sc.DeckPosterior;
        if (output != OmegaOutput.Full) Array.Clear(deckPosterior, 0, NumCards);
        if (overridePosterior == null)
        {
            Span<float> mixture = stackalloc float[IsOmegaV4 ? (_clanDeckContext ? 4 : _beliefPrototypes) : 0];
            int first = _clanDeckContext ? oppClan * mixture.Length : 0;
            if (IsOmegaV4)
            {
                for (int i = 0; i < mixture.Length; i++)
                    mixture[i] = SimdOps.Dot(_prototypeGateW.AsSpan((first + i) * d, d), sc.BelHid) + _prototypeGateB[first + i];
                float max = -float.MaxValue;
                foreach (float value in mixture) max = Math.Max(max, value);
                float total = 0f;
                for (int i = 0; i < mixture.Length; i++)
                    total += mixture[i] = MathF.Exp(mixture[i] - max);
                SimdOps.ScaleInPlace(mixture, 1f / total);
            }
            for (int vi = 0; vi < validCards.Length; vi++)
            {
                int c = validCards[vi];
                float logit = SimdOps.Dot(_belDeckW.AsSpan(c * d, d), sc.BelHid) + _belDeckB[c];
                if (IsOmegaV4)
                    logit += SimdOps.Dot(mixture, _prototypeW.AsSpan(c * _beliefPrototypes + first, mixture.Length));
                sc.DeckPostLogits[c] = logit;
                float maxRem = Math.Max(0f, 3f - obs.ObservedOppBag[c]);
                deckPosterior[c] = (1f / (1f + MathF.Exp(-logit))) * maxRem;
            }
        }
        else
        {
            for (int vi = 0; vi < validCards.Length; vi++)
            {
                int c = validCards[vi];
                float maxRem = Math.Max(0f, 3f - obs.ObservedOppBag[c]);
                deckPosterior[c] = Math.Clamp(overridePosterior[c], 0f, maxRem);
            }
        }

        // 2. Active Entity Tokens
        int activeLen = 3;
        for (int t = maxTok - 1; t >= 3; t--)
            if (!obs.PadMask[t]) { activeLen = t + 1; break; }

        Array.Clear(sc.X, 0, activeLen * d);
        var slotTopIdx = output == OmegaOutput.Full ? new short[maxTok] : sc.SlotTopIdx;
        Array.Fill(slotTopIdx, (short)-1);
        var slotTopScore = output == OmegaOutput.Full ? new float[maxTok] : sc.SlotTopScore;
        if (output != OmegaOutput.Full) Array.Clear(slotTopScore, 0, maxTok);

        Array.Clear(sc.MyDeckVec, 0, d);
        if (IsV2)
        {
            Span<int> present = NumCards <= 4096 ? stackalloc int[NumCards] : new int[NumCards];
            int presentCount = 0;
            for (int c = 0; c < NumCards; c++)
                if (obs.OwnDeckBag[c] > 0) present[presentCount++] = c;
            present = present[..presentCount];
            if (presentCount > 0)
            {
                float invSqrtD = 1f / MathF.Sqrt(d);
                Span<float> conditioned = stackalloc float[DeckQueries * d];
                if (_clanDeckContext)
                    for (int i = 0; i < conditioned.Length; i++)
                        conditioned[i] = _deckQueries[i] + SimdOps.Dot(_deckQueryCondition.AsSpan(i * fDim, fDim), global);
                for (int q = 0; q < DeckQueries; q++)
                {
                    ReadOnlySpan<float> qVec = _clanDeckContext ? conditioned.Slice(q * d, d) : _deckQueries.AsSpan(q * d, d);
                    float maxS = -1e9f;
                    foreach (int c in present)
                    {
                        int cnt = obs.OwnDeckBag[c];
                        float s = SimdOps.Dot(qVec, _fullCardEmb.AsSpan(c * d, d)) * invSqrtD + MathF.Log(1f + cnt);
                        sc.DeckScores[c] = s;
                        if (s > maxS) maxS = s;
                    }
                    float sumW = 0f;
                    foreach (int c in present)
                    {
                        float w = MathF.Exp(sc.DeckScores[c] - maxS);
                        sc.DeckScores[c] = w;
                        sumW += w;
                    }
                    float invW = sumW > 0f ? 1f / sumW : 0f;
                    var pDst = sc.DeckPooled.AsSpan(q * d, d);
                    pDst.Clear();
                    foreach (int c in present)
                    {
                        float w = sc.DeckScores[c] * invW;
                        if (w <= 0f) continue;
                        var cSpan = _fullCardEmb.AsSpan(c * d, d);
                        SimdOps.AddScaled(pDst, cSpan, w);
                    }
                }
                Linear(_deckOutProjW, _deckOutProjB, sc.DeckPooled, sc.MyDeckVec, d, DeckQueries * d);
            }
        }
        else
        {
            int deckTotal = 0;
            for (int c = 0; c < NumCards; c++)
            {
                int cnt = obs.OwnDeckBag[c];
                if (cnt <= 0) continue;
                deckTotal += cnt;
                var cardSpan = _fullCardEmb.AsSpan(c * d, d);
                SimdOps.AddScaled(sc.MyDeckVec.AsSpan(0, d), cardSpan, cnt);
            }
            if (deckTotal > 0)
            {
                SimdOps.ScaleInPlace(sc.MyDeckVec.AsSpan(0, d), 1f / deckTotal);
            }
        }

        Span<float> fBuf = stackalloc float[fDim];
        Span<int> projectedSlots = stackalloc int[OmegaEncoder.MaxEntityTokens];
        int projectedCount = 0;
        // Precompute log(deckPosterior[c] + 1e-4f) and active candidate indices once per eval (up to 9x savings).
        Span<float> priorLog = NumCards <= 2048 ? stackalloc float[NumCards] : new float[NumCards];
        Span<int> activeCandidates = NumCards <= 2048 ? stackalloc int[NumCards] : new int[NumCards];
        int activeCandidateCount = 0;
        bool priorLogReady = false;
        for (int t = 0; t < activeLen; t++)
        {
            if (obs.PadMask[t]) continue;
            var dst = sc.X.AsSpan(t * d, d);
            ReadOnlySpan<float> fSpan = t == 0 ? global : obs.EntityFeatures.AsSpan(t * fDim, fDim);
            if (HasZoneEmb)
            {
                int zId = Math.Clamp((int)MathF.Round(fSpan[0]), 0, 15);
                fSpan.CopyTo(fBuf);
                fBuf[0] = 0f;
                LinearSpan(_featProjW, _featProjB, fBuf, dst, d, fDim);
                SimdOps.Add(dst, _zoneEmb.AsSpan(zId * d, d), dst);
            }
            else
            {
                LinearSpan(_featProjW, _featProjB, fSpan, dst, d, fDim);
            }

            if (IsOmegaV4 && t is 1 or 2)
            {
                int start = OmegaEncoder.CemeteryFeatureStart + (t == 1 ? 2 : 0);
                for (int i = start; i < start + 2; i++)
                {
                    int card = (int)obs.EntityFeatures[i] - 1;
                    if (card >= 0 && card < NumCards)
                        SimdOps.AddScaled(dst, _astOnlyCardEmb.AsSpan(card * d, d), .5f);
                }
                if (t == 1 && _belCtxOutW != null)
                {
                    LinearSpan(_belCtxOutW, _belCtxOutB, sc.BelHid, sc.BelExtra, d, d);
                    SimdOps.Add(dst, sc.BelExtra, dst);
                }
            }
            if (t == 2)
            {
                SimdOps.Add(dst, sc.MyDeckVec, dst);
                continue;
            }

            short cIdx = obs.CardIndices[t];
            if (cIdx >= 0 && cIdx < NumCards)
            {
                SimdOps.Add(dst, _fullCardEmb.AsSpan(cIdx * d, d), dst);
            }
            else if (cIdx <= -2)
            {
                int rawIdx = -2 - cIdx;
                if (rawIdx >= 0 && rawIdx < NumCards)
                    SimdOps.Add(dst, _pureAstFullNormCardEmb.AsSpan(rawIdx * d, d), dst);
            }
            else if (MathF.Abs(fSpan[0] - 5f) < 0.1f)
            {
                if (!priorLogReady)
                {
                    for (int c = 0; c < NumCards; c++)
                    {
                        if (deckPosterior[c] <= 0f) continue;
                        // 265.md §3.1.3：与 Python omega_core.py 同步，平滑加性 1e-3 替代硬 Max(..., 1e-3f)
                        priorLog[c] = MathF.Log(deckPosterior[c] + 1e-3f);
                        activeCandidates[activeCandidateCount++] = c;
                    }
                    priorLogReady = true;
                }
                for (int k = 0; k < SlotFeatDim; k++) sc.Slot4[k] = fSpan[OmegaEncoder.SlotFeatStart + k];
                LinearSiLU(_belSlotFeatW, _belSlotFeatB, sc.Slot4, sc.BelExtra, d, SlotFeatDim);
                SimdOps.Add(sc.BelExtra, sc.BelHid, sc.BelExtra);
                LinearSpan(_belSlotQueryW, _belSlotQueryB, sc.BelExtra, sc.SlotQuery, d, d);

                float maxLogit = -1e9f;
                int bestCard = 0;
                float invSqrtD = 1f / MathF.Sqrt(d);
                Array.Clear(sc.SlotLogits, 0, NumCards);
                for (int ci = 0; ci < activeCandidateCount; ci++)
                {
                    int c = activeCandidates[ci];
                    float dot = Math.Clamp(SimdOps.Dot(sc.SlotQuery, _astOnlyCardEmb.AsSpan(c * d, d)) * invSqrtD
                                + priorLog[c], -30f, 30f);
                    sc.SlotLogits[c] = dot;
                    if (dot > maxLogit) { maxLogit = dot; bestCard = c; }
                }
                float sumExp = 0f;
                for (int ci = 0; ci < activeCandidateCount; ci++)
                {
                    int c = activeCandidates[ci];
                    float p = MathF.Exp(sc.SlotLogits[c] - maxLogit);
                    sc.SlotLogits[c] = p;
                    sumExp += p;
                }
                if (sumExp > 0f)
                {
                    float invZ = 1f / sumExp;
                    if (HasSlotCapacity)
                    {
                        if (sc.SlotRows.Length == 0)
                        {
                            sc.SlotRows = new float[maxTok * NumCards];
                            sc.SlotMass = new float[NumCards];
                        }
                        projectedSlots[projectedCount++] = t;
                        var row = sc.SlotRows.AsSpan(t * NumCards, NumCards);
                        sc.SlotLogits.AsSpan().CopyTo(row);
                        SimdOps.ScaleInPlace(row, invZ);
                        continue;
                    }
                    slotTopIdx[t] = (short)bestCard;
                    slotTopScore[t] = sc.SlotLogits[bestCard] * invZ;
                    for (int c = 0; c < NumCards; c++)
                    {
                        float prob = sc.SlotLogits[c] * invZ;
                        if (prob <= 0f) continue;
                        var cVec = _fullCardEmb.AsSpan(c * d, d);
                        SimdOps.AddScaled(dst, cVec, prob);
                    }
                }
                else if (IsOmegaV4)
                    SimdOps.Add(dst, _slotRiskB, dst);
            }
        }
        if (projectedCount > 0)
            ApplySlotCapacity(sc, projectedSlots[..projectedCount], activeCandidates[..activeCandidateCount],
                deckPosterior, slotTopScore, slotTopIdx);
        Span<byte> relationKeys = IsOmegaV4 ? stackalloc byte[activeLen * activeLen] : default;
        if (IsOmegaV4)
            EncodeEntityRelations(obs.EntityFeatures, activeLen, relationKeys);

        // 3. Pre-LN Multi-Head Transformer Backbone (+ V3 AdaLN Conditioned RMSNorm)
        int headDim = d / NumHeads;
        float scale = 1f / MathF.Sqrt(headDim);
        if (HasAdaLn)
        {
            LinearSpan(_condProjW, _condProjB, global, sc.CondVec, d, fDim);
            int cOff = Math.Clamp((int)obs.OpponentClanIdx, 0, 7) * d;
            for (int i = 0; i < d; i++)
                sc.CondVec[i] = Silu(sc.CondVec[i] + _clanEmb[cOff + i]);
        }

        for (int l = 0; l < NumLayers; l++)
        {
            var lw = _layers[l];
            float[] ln1G = lw.Ln1Gamma;
            float[] ln2G = lw.Ln2Gamma;
            if (HasAdaLn)
            {
                LinearSpan(lw.AdaW, lw.AdaB, sc.CondVec, sc.AdaBuf, 2 * d, d);
                for (int i = 0; i < d; i++)
                {
                    sc.EffGamma1[i] = lw.Ln1Gamma[i] * (1f + sc.AdaBuf[i]);
                    sc.EffGamma2[i] = lw.Ln2Gamma[i] * (1f + sc.AdaBuf[d + i]);
                }
                ln1G = sc.EffGamma1;
                ln2G = sc.EffGamma2;
            }
            for (int t = 0; t < activeLen; t++)
            {
                if (obs.PadMask[t]) continue;
                RmsNorm(sc.X.AsSpan(t * d, d), ln1G, sc.NormBuf.AsSpan(t * d, d));
            }

            LinearTokens(lw.Wqkv, lw.Bqkv, sc.NormBuf, sc.Qkv, activeLen, 3 * d, d, obs.PadMask);
            for (int t = 0; t < activeLen; t++)
            {
                if (obs.PadMask[t]) continue;
                for (int h = 0; h < NumHeads; h++)
                {
                    int hOff = h * headDim;
                    var qS = sc.Qkv.AsSpan(t * 3 * d + hOff, headDim);
                    var kS = sc.Qkv.AsSpan(t * 3 * d + d + hOff, headDim);
                    RmsNorm(qS, lw.QNormGamma, qS);
                    RmsNorm(kS, lw.KNormGamma, kS);
                }
            }

            Array.Clear(sc.AttnOut, 0, activeLen * d);
            for (int h = 0; h < NumHeads; h++)
            {
                int hOff = h * headDim;
                for (int qi = 0; qi < activeLen; qi++)
                {
                    if (obs.PadMask[qi]) continue;
                    var qSpan = sc.Qkv.AsSpan(qi * 3 * d + hOff, headDim);
                    float maxS = -1e9f;
                    for (int ki = 0; ki < activeLen; ki++)
                    {
                        if (obs.PadMask[ki]) { sc.Scores[ki] = -1e9f; continue; }
                        float s = SimdOps.Dot(qSpan, sc.Qkv.AsSpan(ki * 3 * d + d + hOff, headDim)) * scale;
                        if (IsOmegaV4 && l < _relLayers)
                        {
                            byte relKey = relationKeys[qi * activeLen + ki];
                            if (relKey < 16) s += _entityRelations[(relKey * _relLayers + l) * NumHeads + h];
                        }
                        sc.Scores[ki] = s;
                        if (s > maxS) maxS = s;
                    }
                    for (int ki = 0; ki < activeLen; ki++)
                        sc.Scores[ki] = obs.PadMask[ki] ? -100f : sc.Scores[ki] - maxS;
                    float sumS = SimdOps.ExpNonPositiveInPlace(sc.Scores.AsSpan(0, activeLen));
                    float invS = sumS > 0 ? 1f / sumS : 0f;
                    var outSpan = sc.AttnOut.AsSpan(qi * d + hOff, headDim);
                    for (int ki = 0; ki < activeLen; ki++)
                    {
                        float w = sc.Scores[ki] * invS;
                        if (w < 1e-6f) continue;
                        var vSpan = sc.Qkv.AsSpan(ki * 3 * d + 2 * d + hOff, headDim);
                        SimdOps.AddScaled(outSpan, vSpan, w);
                    }
                }
            }

            LinearTokens(lw.Wo, lw.Bo, sc.AttnOut, sc.Qkv, activeLen, d, d, obs.PadMask);
            for (int t = 0; t < activeLen; t++)
            {
                if (obs.PadMask[t]) continue;
                var xSpan = sc.X.AsSpan(t * d, d);
                SimdOps.Add(xSpan, sc.Qkv.AsSpan(t * d, d), xSpan);
                RmsNorm(xSpan, ln2G, sc.NormBuf.AsSpan(t * d, d));
            }

            LinearTokens(lw.FfnGateW, lw.FfnGateB, sc.NormBuf, sc.FfnMid, activeLen, FfnDim, d, obs.PadMask);
            SimdOps.SiluInPlace(sc.FfnMid.AsSpan(0, activeLen * FfnDim));
            LinearTokens(lw.FfnUpW, lw.FfnUpB, sc.NormBuf, sc.FfnUp, activeLen, FfnDim, d, obs.PadMask);
            SimdOps.MulInPlace(sc.FfnMid.AsSpan(0, activeLen * FfnDim), sc.FfnUp.AsSpan(0, activeLen * FfnDim));
            LinearTokens(lw.FfnDownW, lw.FfnDownB, sc.FfnMid, sc.Qkv, activeLen, d, FfnDim, obs.PadMask);
            for (int t = 0; t < activeLen; t++)
            {
                if (obs.PadMask[t]) continue;
                var xSpan = sc.X.AsSpan(t * d, d);
                SimdOps.Add(xSpan, sc.Qkv.AsSpan(t * d, d), xSpan);
            }
        }

        for (int t = 0; t < activeLen; t++)
        {
            if (obs.PadMask[t]) continue;
            RmsNorm(sc.X.AsSpan(t * d, d), _finalLnGamma, sc.X.AsSpan(t * d, d));
        }

        // 4. WDL Value Head (V5: 读出 [x[0], x[1], x[2]] = 3*D)
        Array.Copy(sc.X, 0, sc.StateSummary, 0, 3 * d);
        float lossP = float.NaN, drawP = float.NaN, winP = float.NaN, winScore = float.NaN;
        if (output != OmegaOutput.Policy)
        {
            LinearSiLU(_wdlHidW, _wdlHidB, sc.StateSummary, sc.WdlHid, d, 3 * d);
            Linear(_wdlOutW, _wdlOutB, sc.WdlHid, sc.WdlLogits, 3, d);
            float maxW = Math.Max(sc.WdlLogits[0], Math.Max(sc.WdlLogits[1], sc.WdlLogits[2]));
            float e0 = MathF.Exp(sc.WdlLogits[0] - maxW);
            float e1 = MathF.Exp(sc.WdlLogits[1] - maxW);
            float e2 = MathF.Exp(sc.WdlLogits[2] - maxW);
            float wSum = e0 + e1 + e2;
            lossP = e0 / wSum; drawP = e1 / wSum; winP = e2 / wSum;
            winScore = winP + 0.5f * drawP;

            if (output == OmegaOutput.Value)
                return new OmegaPrediction(Array.Empty<float>(), lossP, drawP, winP, winScore, Array.Empty<float>(), Array.Empty<float>(), Array.Empty<short>());
        }

        // 5. Pointer + Tactical Edge Policy Head (V5: 3*D ctx + actInNorm + 2-layer ActionSetBlock + 30*tanh)
        int actN = obs.ActionCount;
        var polLogits = new float[actN];
        LinearTokens(_srcProjW, _srcProjB, sc.X, sc.SrcCache, activeLen, d, d, obs.PadMask);
        LinearTokens(_dstProjW, _dstProjB, sc.X, sc.DstCache, activeLen, d, d, obs.PadMask);
        LinearSpan(_ctxProjW, _ctxProjB, sc.StateSummary, sc.CtxVec, d, 3 * d);

        int halfD = d / 2;
        Span<float> actionFeatures = stackalloc float[aDim];
        var materialMean = sc.ProjOut.AsSpan(0, d);
        if (actN > 0)
        {
            sc.EnsureActionCapacity(actN, d);
            for (int a = 0; a < actN; a++)
            {
                if (!obs.LegalActionMask[a]) continue;
                int sIdx = Math.Clamp((int)obs.ActionSrcTokens[a], 0, activeLen - 1);
                int dIdx = Math.Clamp((int)obs.ActionDstTokens[a], 0, activeLen - 1);
                int kIdx = Math.Clamp((int)obs.ActionKinds[a], 0, 15);
                var features = obs.ActionFeatures.AsSpan(a * aDim, aDim);
                var sSpan = sc.SrcCache.AsSpan(sIdx * d, d);
                var dSpan = sc.DstCache.AsSpan(dIdx * d, d);
                var kSpan = _kindEmb.AsSpan(kIdx * d, d);
                var jDst = sc.JointActs.AsSpan(a * d, d);
                bool missingSource = obs.ActionSrcTokens[a] == 0;
                bool missingDestination = obs.ActionDstTokens[a] == 0 && features[OmegaEncoder.ExplicitDestinationFeature] < 0.5f;
                features.CopyTo(actionFeatures);
                if (kIdx < OmegaEncoder.KindSelectTarget)
                {
                    actionFeatures[5] = 0f;
                    actionFeatures[6] = kIdx == (int)ShadowverseFan.KernelV3.Battle.PlayerActionKind.PlayCard
                        ? actionFeatures[21] : 0f;
                }
                if (kIdx is OmegaEncoder.KindSelectTarget or OmegaEncoder.KindSelectModeOrCard)
                    actionFeatures[7] = 0f;
                if (kIdx == OmegaEncoder.KindSelectModeOrCard && actionFeatures[27] > .5f)
                    actionFeatures[..2].Clear();
                int count = 0;
                materialMean.Clear();
                for (int fragment = 0; fragment < 3; fragment++)
                {
                    int offset = OmegaEncoder.MaterialMaskStart + fragment;
                    uint bits = (uint)actionFeatures[offset];
                    actionFeatures[offset] = 0f;
                    while (bits != 0)
                    {
                        int token = fragment * 22 + BitOperations.TrailingZeroCount(bits);
                        bits &= bits - 1;
                        if (token >= activeLen) continue;
                        SimdOps.Add(materialMean, sc.DstCache.AsSpan(token * d, d), materialMean);
                        count++;
                    }
                }
                if (count > 0)
                {
                    SimdOps.ScaleInPlace(materialMean, 1f / count);
                    dSpan = materialMean;
                    missingDestination = false;
                }
                LinearSpan(_actFeatProjW, _actFeatProjB, actionFeatures, sc.ActVec, d, aDim);
                if (missingSource || missingDestination)
                {
                    for (int i = 0; i < d; i++)
                    {
                        float src = missingSource ? _nullSrc[i] : sSpan[i];
                        float dst = missingDestination ? _nullDst[i] : dSpan[i];
                        jDst[i] = src + dst + kSpan[i] + sc.ActVec[i] + sc.CtxVec[i];
                    }
                }
                else
                {
                    for (int i = 0; i < d; i++)
                        jDst[i] = sSpan[i] + dSpan[i] + sSpan[i] * dSpan[i] * _biScale[i] + kSpan[i] + sc.ActVec[i] + sc.CtxVec[i];
                }
                RmsNorm(jDst, _actInNormGamma, jDst);
            }

            // V5 2-layer ActionSetBlock (5-bit bidirectional relation bias + width-D SwiGLU FFN)
            // 266.md P1-4：在 2 层 × 4 头循环外预计算 5-bit 动作关系键，消除 8× 重复分支与内存加载
            int actHeadDim = d / ActionHeads;
            float actScale = 1f / MathF.Sqrt(actHeadDim);
            var actDstPos = actN <= 64 ? stackalloc bool[actN] : new bool[actN];
            for (int a = 0; a < actN; a++)
                actDstPos[a] = obs.ActionDstTokens[a] > 0 || obs.ActionFeatures[a * aDim + OmegaEncoder.ExplicitDestinationFeature] > 0.5f;
            // 268.md P1-4：复用 ThreadScratch.ActRelKeys 消除每次推理堆分配与宽动作 LOH GC
            var actRelKeys = sc.ActRelKeys;
            for (int qi = 0; qi < actN; qi++)
            {
                if (!obs.LegalActionMask[qi]) continue;
                int qiSrc = obs.ActionSrcTokens[qi];
                int qiDst = obs.ActionDstTokens[qi];
                bool qiDstP = actDstPos[qi];
                int qiKind = obs.ActionKinds[qi];
                int rowOff = qi * actN;
                for (int ki = 0; ki < actN; ki++)
                {
                    if (!obs.LegalActionMask[ki]) continue;
                    int kiSrc = obs.ActionSrcTokens[ki];
                    int kiDst = obs.ActionDstTokens[ki];
                    bool kiDstP = actDstPos[ki];
                    byte bits = 0;
                    if (qiSrc > 0 && kiSrc > 0 && qiSrc == kiSrc) bits |= 1;
                    if (qiDstP && kiDstP && qiDst == kiDst) bits |= 2;
                    if (qiKind == obs.ActionKinds[ki]) bits |= 4;
                    if (qiSrc > 0 && kiDstP && qiSrc == kiDst) bits |= 8;
                    if (qiDstP && kiSrc > 0 && qiDst == kiSrc) bits |= 16;
                    actRelKeys[rowOff + ki] = bits;
                }
            }
            Span<float> relLut = stackalloc float[32];
            for (int ab = 0; ab < _actionBlocks.Length; ab++)
            {
                var blk = _actionBlocks[ab];
                for (int a = 0; a < actN; a++)
                {
                    if (!obs.LegalActionMask[a]) continue;
                    RmsNorm(sc.JointActs.AsSpan(a * d, d), blk.NormGamma, sc.ActNorm.AsSpan(a * d, d));
                }
                LinearTokens(blk.Wqkv, blk.Bqkv, sc.ActNorm, sc.ActQkv, actN, 3 * d, d, obs.LegalActionMask, skipValue: false);
                for (int a = 0; a < actN; a++)
                {
                    if (!obs.LegalActionMask[a]) continue;
                    for (int h = 0; h < ActionHeads; h++)
                    {
                        int hOff = h * actHeadDim;
                        var qS = sc.ActQkv.AsSpan(a * 3 * d + hOff, actHeadDim);
                        var kS = sc.ActQkv.AsSpan(a * 3 * d + d + hOff, actHeadDim);
                        RmsNorm(qS, blk.QNorm, qS);
                        RmsNorm(kS, blk.KNorm, kS);
                    }
                }
                Array.Clear(sc.ActAttnOut, 0, actN * d);
                var relBias = blk.ActionRelBias;
                for (int h = 0; h < ActionHeads; h++)
                {
                    int hOff = h * actHeadDim;
                    float rb0 = relBias[h], rb1 = relBias[ActionHeads + h], rb2 = relBias[2 * ActionHeads + h],
                          rb3 = relBias[3 * ActionHeads + h], rb4 = relBias[4 * ActionHeads + h];
                    for (int m = 0; m < 32; m++)
                        relLut[m] = ((m & 1) != 0 ? rb0 : 0f) + ((m & 2) != 0 ? rb1 : 0f) + ((m & 4) != 0 ? rb2 : 0f)
                                  + ((m & 8) != 0 ? rb3 : 0f) + ((m & 16) != 0 ? rb4 : 0f);
                    for (int qi = 0; qi < actN; qi++)
                    {
                        if (!obs.LegalActionMask[qi]) continue;
                        var qSpan = sc.ActQkv.AsSpan(qi * 3 * d + hOff, actHeadDim);
                        float maxS = -1e9f;
                        int rowOff = qi * actN;
                        for (int ki = 0; ki < actN; ki++)
                        {
                            if (!obs.LegalActionMask[ki]) { sc.Scores[ki] = -1e9f; continue; }
                            float s = SimdOps.Dot(qSpan, sc.ActQkv.AsSpan(ki * 3 * d + d + hOff, actHeadDim)) * actScale
                                + relLut[actRelKeys[rowOff + ki]];
                            sc.Scores[ki] = s;
                            if (s > maxS) maxS = s;
                        }
                        for (int ki = 0; ki < actN; ki++)
                            sc.Scores[ki] = obs.LegalActionMask[ki] ? sc.Scores[ki] - maxS : -100f;
                        float sumS = SimdOps.ExpNonPositiveInPlace(sc.Scores.AsSpan(0, actN));
                        float invS = sumS > 0 ? 1f / sumS : 0f;
                        var outSpan = sc.ActAttnOut.AsSpan(qi * d + hOff, actHeadDim);
                        for (int ki = 0; ki < actN; ki++)
                        {
                            float w = sc.Scores[ki] * invS;
                            if (w < 1e-6f) continue;
                            var vSpan = sc.ActQkv.AsSpan(ki * 3 * d + 2 * d + hOff, actHeadDim);
                            SimdOps.AddScaled(outSpan, vSpan, w);
                        }
                    }
                }
                LinearTokens(blk.Wo, blk.Bo, sc.ActAttnOut, sc.ActNorm, actN, d, d, obs.LegalActionMask, skipValue: false);
                for (int a = 0; a < actN; a++)
                {
                    if (!obs.LegalActionMask[a]) continue;
                    var jSpan = sc.JointActs.AsSpan(a * d, d);
                    var pSpan = sc.ActNorm.AsSpan(a * d, d);
                    SimdOps.AddScaled(jSpan, pSpan, blk.Gate);
                    RmsNorm(jSpan, blk.FfnNorm, pSpan);
                }
                LinearTokens(blk.FfnGateW, blk.FfnGateB, sc.ActNorm, sc.ActAttnOut, actN, d, d, obs.LegalActionMask, skipValue: false);
                var mid = sc.ActAttnOut.AsSpan(0, actN * d);
                SimdOps.SiluInPlace(mid);
                LinearTokens(blk.FfnUpW, blk.FfnUpB, sc.ActNorm, sc.ActQkv, actN, d, d, obs.LegalActionMask, skipValue: false);
                SimdOps.MulInPlace(mid, sc.ActQkv.AsSpan(0, actN * d));
                LinearTokens(blk.FfnDownW, blk.FfnDownB, sc.ActAttnOut, sc.ActNorm, actN, d, d, obs.LegalActionMask, skipValue: false);
                for (int a = 0; a < actN; a++)
                {
                    if (!obs.LegalActionMask[a]) continue;
                    SimdOps.AddScaled(sc.JointActs.AsSpan(a * d, d), sc.ActNorm.AsSpan(a * d, d), blk.FfnScale);
                }
            }
            for (int a = 0; a < actN; a++)
            {
                if (!obs.LegalActionMask[a]) { polLogits[a] = -1e9f; continue; }
                var jSpan = sc.JointActs.AsSpan(a * d, d);
                LinearSiLU(_polHidW, _polHidB, jSpan, sc.PolHid, halfD, d);
                if (headIdx >= 0 && headIdx < PolicyHeadCount)
                {
                    float rawLogit = SimdOps.Dot(sc.PolHid, _polOutW.AsSpan(headIdx * halfD, halfD)) + _polOutB[headIdx];
                    polLogits[a] = 30f * MathF.Tanh(rawLogit / 30f);
                }
                else if (PolicyHeadCount == 1)
                {
                    float rawLogit = SimdOps.Dot(sc.PolHid, _polOutW) + _polOutB[0];
                    polLogits[a] = 30f * MathF.Tanh(rawLogit / 30f);
                }
                else
                {
                    float sumLogit = 0f;
                    for (int k = 0; k < PolicyHeadCount; k++)
                    {
                        float rawLogit = SimdOps.Dot(sc.PolHid, _polOutW.AsSpan(k * halfD, halfD)) + _polOutB[k];
                        sumLogit += 30f * MathF.Tanh(rawLogit / 30f);
                    }
                    polLogits[a] = sumLogit / PolicyHeadCount;
                }
            }
        }

        if (output == OmegaOutput.Policy)
            return new OmegaPrediction(polLogits, float.NaN, float.NaN, float.NaN, float.NaN, [], [], []);
        if (output == OmegaOutput.PolicyValue)
            return new OmegaPrediction(polLogits, lossP, drawP, winP, winScore, [], [], []);
        return new OmegaPrediction(polLogits, lossP, drawP, winP, winScore, deckPosterior, slotTopScore, slotTopIdx);
    }

    private void ApplySlotCapacity(ThreadScratch sc, ReadOnlySpan<int> slots, ReadOnlySpan<int> candidates, ReadOnlySpan<float> posterior,
        float[] topScore, short[] topIndex)
    {
        int d = ModelDim;
        if (IsOmegaV4)
            RedistributeSlotCapacity(sc, slots, candidates, posterior);
        else
            foreach (int card in candidates)
                sc.SlotMass[card] = Math.Min(1f, posterior[card] / Math.Max(1e-20f, sc.SlotMass[card]));
        Span<float> riskFeatures = stackalloc float[3];
        foreach (int slot in slots)
        {
            var row = (IsOmegaV4 ? sc.SlotProjected : sc.SlotRows).AsSpan(slot * NumCards, NumCards);
            if (!IsOmegaV4) SimdOps.MulInPlace(row, sc.SlotMass);
            var embedding = sc.X.AsSpan(slot * d, d);
            var expected = IsOmegaV4 ? sc.SlotQuery.AsSpan() : embedding;
            if (IsOmegaV4) expected.Clear();
            float entropy = 0f, threat = 0f, total = 0f;
            foreach (int card in candidates)
            {
                float probability = row[card];
                if (probability <= 0f) continue;
                SimdOps.AddScaled(expected, _fullCardEmb.AsSpan(card * d, d), probability);
                if (IsOmegaV4)
                {
                    total += probability;
                    entropy -= probability * MathF.Log(Math.Max(1e-7f, probability));
                    threat += probability * _cardThreat[card];
                }
                if (probability <= topScore[slot]) continue;
                topScore[slot] = probability;
                topIndex[slot] = (short)card;
            }
            if (IsOmegaV4)
            {
                float unknown = Math.Max(0f, 1f - total);
                entropy -= unknown * MathF.Log(Math.Max(1e-7f, unknown));
                float mix = .5f * topScore[slot];
                SimdOps.AddScaled(embedding, expected, 1f - mix);
                if (topIndex[slot] >= 0)
                    SimdOps.AddScaled(embedding, _fullCardEmb.AsSpan(topIndex[slot] * d, d), mix);
                riskFeatures[0] = entropy / MathF.Log(NumCards + 1f);
                riskFeatures[1] = topScore[slot];
                riskFeatures[2] = threat;
                LinearSpan(_slotRiskW, _slotRiskB, riskFeatures, sc.BelExtra, d, 3);
                SimdOps.Add(embedding, sc.BelExtra, embedding);
            }
        }
    }

    private void RedistributeSlotCapacity(ThreadScratch sc, ReadOnlySpan<int> slots, ReadOnlySpan<int> candidates,
        ReadOnlySpan<float> posterior)
    {
        if (sc.SlotProjected.Length == 0)
        {
            sc.SlotProjected = new float[sc.SlotRows.Length];
            sc.SlotProposal = new float[sc.SlotRows.Length];
            sc.SlotRemaining = new float[NumCards];
        }
        foreach (int slot in slots)
            sc.SlotProjected.AsSpan(slot * NumCards, NumCards).Clear();
        foreach (int card in candidates)
            sc.SlotRemaining[card] = posterior[card];
        for (int iteration = 0; iteration < 3; iteration++)
        {
            foreach (int card in candidates)
                sc.SlotMass[card] = 0f;
            foreach (int slot in slots)
            {
                int offset = slot * NumCards;
                var prior = sc.SlotRows.AsSpan(offset, NumCards);
                var proposed = sc.SlotProposal.AsSpan(offset, NumCards);
                var allocated = sc.SlotProjected.AsSpan(offset, NumCards);
                if (iteration == 0)
                {
                    foreach (int card in candidates)
                    {
                        float p = prior[card];
                        proposed[card] = p;
                        sc.SlotMass[card] += p;
                    }
                }
                else
                {
                    float allocSum = 0f, propSum = 0f;
                    foreach (int card in candidates)
                    {
                        allocSum += allocated[card];
                        float p = sc.SlotRemaining[card] > 1e-6f ? prior[card] : 0f;
                        proposed[card] = p;
                        propSum += p;
                    }
                    float scaleProp = Math.Max(0f, 1f - allocSum) / Math.Max(1e-6f, propSum);
                    foreach (int card in candidates)
                    {
                        float v = proposed[card] * scaleProp;
                        proposed[card] = v;
                        sc.SlotMass[card] += v;
                    }
                }
            }
            foreach (int card in candidates)
            {
                float rem = sc.SlotRemaining[card];
                float cap = iteration == 0 || rem > 1e-6f ? Math.Max(0f, rem) : 0f;
                float mass = sc.SlotMass[card];
                float scale = mass > cap ? cap / mass : 1f;
                sc.SlotRemaining[card] = Math.Max(0f, rem - mass * scale);
                sc.SlotMass[card] = scale;
            }
            foreach (int slot in slots)
            {
                int offset = slot * NumCards;
                var proposed = sc.SlotProposal.AsSpan(offset, NumCards);
                var allocated = sc.SlotProjected.AsSpan(offset, NumCards);
                foreach (int card in candidates)
                    allocated[card] += proposed[card] * sc.SlotMass[card];
            }
        }
    }

    private static void EncodeEntityRelations(float[] features, int length, Span<byte> relations)
    {
        const int width = OmegaEncoder.EntityFeatureDim;
        // 263.md 6.3：仅收集场上随从槽位 (<=12)，将 O(64^2) 降为 O(10^2)
        relations.Fill(byte.MaxValue);
        Span<int> boardIdx = stackalloc int[Math.Min(length, 16)];
        int boardCount = 0;
        for (int i = 0; i < length; i++)
        {
            float z = features[i * width];
            if ((z == 6f || z == 7f) && features[i * width + 7] > .5f && boardCount < boardIdx.Length)
                boardIdx[boardCount++] = i;
        }
        if (boardCount == 0) return;
        Span<float> damageCaps = stackalloc float[boardCount];
        for (int bi = 0; bi < boardCount; bi++)
        {
            float cf = features[boardIdx[bi] * width + 54];
            damageCaps[bi] = cf > 1e-6f ? MathF.Max(0f, MathF.Exp(cf * 3.5f) - 2f) / 10f : float.PositiveInfinity;
        }
        // 261.md 1.2 修复：与 omega_core.py 逐位对齐，按当前行动方 (viewerActive) 判断超进化回合战斗免伤
        bool viewerActive = length > 1 && features[width + 31] > 0.5f;
        for (int fi = 0; fi < boardCount; fi++)
        {
            int from = boardIdx[fi];
            ReadOnlySpan<float> source = features.AsSpan(from * width, width);
            float sourceDamage = source[32] > .5f ? source[5] : source[4];
            bool sourceBane = source[15] > .5f;
            bool isActiveOwner = viewerActive ? source[1] > 0f : source[1] < 0f;
            bool sourceProtected = source[16] > .5f || source[31] > .5f || (source[11] > .5f && isActiveOwner);
            float sourceCap = damageCaps[fi];
            int rowBase = from * length;
            for (int ti = 0; ti < boardCount; ti++)
            {
                int to = boardIdx[ti];
                ReadOnlySpan<float> target = features.AsSpan(to * width, width);
                bool ward = target[12] > .5f && target[18] <= .5f;
                if (source[1] == target[1])
                {
                    relations[rowBase + to] = (byte)(from == to ? 1 : ward ? 5 : 3);
                    continue;
                }
                float targetDamage = target[32] > .5f ? target[5] : target[4];
                float effSrcDmg = MathF.Min(sourceDamage, damageCaps[ti]);
                float effTgtDmg = MathF.Min(targetDamage, sourceCap);
                bool targetProtected = target[16] > .5f || target[31] > .5f;
                bool sourceBaneLethal = sourceBane && effSrcDmg > 1e-6f && target[46] <= .5f;
                bool targetBaneLethal = target[15] > .5f && effTgtDmg > 1e-6f && source[46] <= .5f;
                int key = 0;
                if ((effSrcDmg + 1e-6f >= target[5] || sourceBaneLethal) && target[5] > 0f && !targetProtected) key |= 2;
                if ((source[5] > effTgtDmg + 1e-6f && !targetBaneLethal) || sourceProtected) key |= 4;
                if (ward) key |= 8;
                relations[rowBase + to] = (byte)key;
            }
        }
    }

    private static void Linear(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
        => LinearSpan(w, b, x, y, outDim, inDim);

    private static void LinearTokens(float[] weights, float[] bias, float[] input, float[] output,
        int tokens, int outDim, int inDim, bool[] mask, bool skipValue = true)
    {
        int token = 0;
        if (Fma.IsSupported && inDim % Vector256<float>.Count == 0)
        {
            // Four token rows reuse each weight vector before advancing to the next output column.
            for (; token + 3 < tokens; token += 4)
            {
                if (mask[token] == skipValue || mask[token + 1] == skipValue ||
                    mask[token + 2] == skipValue || mask[token + 3] == skipValue)
                {
                    for (int i = token; i < token + 4; i++) Project(i);
                    continue;
                }
                int inputBase = token * inDim, outputBase = token * outDim;
                ref float wRef = ref MemoryMarshal.GetArrayDataReference(weights);
                ref float inRef = ref MemoryMarshal.GetArrayDataReference(input);
                for (int row = 0; row < outDim; row++)
                {
                    nuint rowOffset = (nuint)(row * inDim);
                    nuint in0 = (nuint)inputBase;
                    nuint in1 = in0 + (nuint)inDim;
                    nuint in2 = in1 + (nuint)inDim;
                    nuint in3 = in2 + (nuint)inDim;
                    var a = Vector256<float>.Zero;
                    var b = Vector256<float>.Zero;
                    var c = Vector256<float>.Zero;
                    var d = Vector256<float>.Zero;
                    for (nuint k = 0; k < (nuint)inDim; k += (nuint)Vector256<float>.Count)
                    {
                        var weight = Vector256.LoadUnsafe(ref wRef, rowOffset + k);
                        a = Fma.MultiplyAdd(weight, Vector256.LoadUnsafe(ref inRef, in0 + k), a);
                        b = Fma.MultiplyAdd(weight, Vector256.LoadUnsafe(ref inRef, in1 + k), b);
                        c = Fma.MultiplyAdd(weight, Vector256.LoadUnsafe(ref inRef, in2 + k), c);
                        d = Fma.MultiplyAdd(weight, Vector256.LoadUnsafe(ref inRef, in3 + k), d);
                    }
                    output[outputBase + row] = Vector256.Sum(a) + bias[row];
                    output[outputBase + outDim + row] = Vector256.Sum(b) + bias[row];
                    output[outputBase + 2 * outDim + row] = Vector256.Sum(c) + bias[row];
                    output[outputBase + 3 * outDim + row] = Vector256.Sum(d) + bias[row];
                }
            }
        }
        for (; token < tokens; token++)
            Project(token);

        void Project(int index)
        {
            var destination = output.AsSpan(index * outDim, outDim);
            if (mask[index] == skipValue)
                destination.Clear();
            else
                LinearSpan(weights, bias, input.AsSpan(index * inDim, inDim), destination, outDim, inDim);
        }
    }

    private static void LinearSpan(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
    {
        int o = 0;
        if (Fma.IsSupported && inDim >= Vector256<float>.Count)
        {
            int vecEnd = (inDim / Vector256<float>.Count) * Vector256<float>.Count;
            ref float xRef = ref MemoryMarshal.GetReference(x);
            ref float wRef = ref MemoryMarshal.GetArrayDataReference(w);
            for (; o + 3 < outDim; o += 4)
            {
                nuint r0 = (nuint)(o * inDim), r1 = (nuint)((o + 1) * inDim), r2 = (nuint)((o + 2) * inDim), r3 = (nuint)((o + 3) * inDim);
                var a0 = Vector256<float>.Zero;
                var a1 = Vector256<float>.Zero;
                var a2 = Vector256<float>.Zero;
                var a3 = Vector256<float>.Zero;
                for (nuint k = 0; k < (nuint)vecEnd; k += (nuint)Vector256<float>.Count)
                {
                    var xv = Vector256.LoadUnsafe(ref xRef, k);
                    a0 = Fma.MultiplyAdd(Vector256.LoadUnsafe(ref wRef, r0 + k), xv, a0);
                    a1 = Fma.MultiplyAdd(Vector256.LoadUnsafe(ref wRef, r1 + k), xv, a1);
                    a2 = Fma.MultiplyAdd(Vector256.LoadUnsafe(ref wRef, r2 + k), xv, a2);
                    a3 = Fma.MultiplyAdd(Vector256.LoadUnsafe(ref wRef, r3 + k), xv, a3);
                }
                float s0 = Vector256.Sum(a0) + b[o];
                float s1 = Vector256.Sum(a1) + b[o + 1];
                float s2 = Vector256.Sum(a2) + b[o + 2];
                float s3 = Vector256.Sum(a3) + b[o + 3];
                for (int i = vecEnd; i < inDim; i++)
                {
                    float xi = x[i];
                    s0 += w[(int)r0 + i] * xi;
                    s1 += w[(int)r1 + i] * xi;
                    s2 += w[(int)r2 + i] * xi;
                    s3 += w[(int)r3 + i] * xi;
                }
                y[o] = s0;
                y[o + 1] = s1;
                y[o + 2] = s2;
                y[o + 3] = s3;
            }
        }
        else if (Vector.IsHardwareAccelerated && inDim >= Vector<float>.Count)
        {
            int vecLen = (inDim / Vector<float>.Count) * Vector<float>.Count;
            var vx = MemoryMarshal.Cast<float, Vector<float>>(x.Slice(0, vecLen));
            int vCount = vx.Length;
            // 4-row 寄存器分块：一次加载 vx[v] 复用计算 4 行输出，减少 4x 输入访存
            for (; o + 3 < outDim; o += 4)
            {
                int r0 = o * inDim, r1 = (o + 1) * inDim, r2 = (o + 2) * inDim, r3 = (o + 3) * inDim;
                var w0 = MemoryMarshal.Cast<float, Vector<float>>(w.AsSpan(r0, vecLen));
                var w1 = MemoryMarshal.Cast<float, Vector<float>>(w.AsSpan(r1, vecLen));
                var w2 = MemoryMarshal.Cast<float, Vector<float>>(w.AsSpan(r2, vecLen));
                var w3 = MemoryMarshal.Cast<float, Vector<float>>(w.AsSpan(r3, vecLen));
                var a0 = Vector<float>.Zero;
                var a1 = Vector<float>.Zero;
                var a2 = Vector<float>.Zero;
                var a3 = Vector<float>.Zero;
                for (int v = 0; v < vCount; v++)
                {
                    var xv = vx[v];
                    a0 += w0[v] * xv;
                    a1 += w1[v] * xv;
                    a2 += w2[v] * xv;
                    a3 += w3[v] * xv;
                }
                float s0 = Vector.Sum(a0) + b[o];
                float s1 = Vector.Sum(a1) + b[o + 1];
                float s2 = Vector.Sum(a2) + b[o + 2];
                float s3 = Vector.Sum(a3) + b[o + 3];
                for (int i = vecLen; i < inDim; i++)
                {
                    float xi = x[i];
                    s0 += w[r0 + i] * xi;
                    s1 += w[r1 + i] * xi;
                    s2 += w[r2 + i] * xi;
                    s3 += w[r3 + i] * xi;
                }
                y[o] = s0;
                y[o + 1] = s1;
                y[o + 2] = s2;
                y[o + 3] = s3;
            }
        }
        for (; o < outDim; o++)
            y[o] = SimdOps.Dot(w.AsSpan(o * inDim, inDim), x) + b[o];
    }

    private static void LinearSiLU(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
    {
        LinearSpan(w, b, x, y, outDim, inDim);
        SimdOps.SiluInPlace(y[..outDim]);
    }

    private static void LinearGeluSpan(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
    {
        for (int o = 0; o < outDim; o++)
        {
            float v = SimdOps.Dot(w.AsSpan(o * inDim, inDim), x) + b[o];
            float inner = 0.79788456f * (v + 0.044715f * v * v * v);
            y[o] = 0.5f * v * (1f + MathF.Tanh(inner));
        }
    }

    private static float Silu(float v) => v / (1f + MathF.Exp(-v));

    private static void LayerNorm(ReadOnlySpan<float> x, float[] gamma, float[] beta, Span<float> y)
    {
        int n = x.Length;
        float sum = SimdOps.Sum(x);
        float mean = sum / n;
        float varSum = 0f;
        for (int i = 0; i < n; i++) { float d = x[i] - mean; varSum += d * d; }
        float invStd = 1f / MathF.Sqrt(varSum / n + 1e-5f);
        for (int i = 0; i < n; i++) y[i] = (x[i] - mean) * invStd * gamma[i] + beta[i];
    }

    private static void RmsNorm(ReadOnlySpan<float> x, float[] gamma, Span<float> y)
    {
        int n = x.Length;
        float sq = SimdOps.Dot(x, x);
        float invRms = 1f / MathF.Sqrt(sq / n + 1e-5f);
        int i = 0;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            int vecLen = (n / Vector<float>.Count) * Vector<float>.Count;
            var vx = MemoryMarshal.Cast<float, Vector<float>>(x.Slice(0, vecLen));
            var vg = MemoryMarshal.Cast<float, Vector<float>>(gamma.AsSpan(0, vecLen));
            var vy = MemoryMarshal.Cast<float, Vector<float>>(y.Slice(0, vecLen));
            var vScale = new Vector<float>(invRms);
            for (int v = 0; v < vx.Length; v++) vy[v] = vx[v] * vScale * vg[v];
            i = vecLen;
        }
        for (; i < n; i++) y[i] = x[i] * invRms * gamma[i];
    }

    public void Dispose() => _scratch.Dispose();
}

internal static class SimdOps
{
    public static float ExpNonPositiveInPlace(Span<float> values)
    {
        int i = 0;
        float sum = 0f;
        if (Avx2.IsSupported && Fma.IsSupported)
        {
            var acc = Vector256<float>.Zero;
            for (; i + Vector256<float>.Count <= values.Length; i += Vector256<float>.Count)
            {
                var result = ExpNonPositive(Vector256.LoadUnsafe(ref values[i]));
                result.StoreUnsafe(ref values[i]);
                acc = Avx.Add(acc, result);
            }
            sum = Vector256.Sum(acc);
        }
        for (; i < values.Length; i++)
            sum += values[i] = values[i] < -87f ? 0f : MathF.Exp(values[i]);
        return sum;
    }

    public static void SiluInPlace(Span<float> values)
    {
        int i = 0;
        if (Avx2.IsSupported && Fma.IsSupported)
        {
            var one = Vector256.Create(1f);
            var sign = Vector256.Create(-0.0f);
            for (; i + Vector256<float>.Count <= values.Length; i += Vector256<float>.Count)
            {
                var x = Vector256.LoadUnsafe(ref values[i]);
                var exp = ExpNonPositive(Avx.Or(x, sign));
                var nonpositive = Avx.Multiply(x, exp);
                var result = Avx.Divide(Avx.BlendVariable(x, nonpositive, x), Avx.Add(one, exp));
                result.StoreUnsafe(ref values[i]);
            }
        }
        for (; i < values.Length; i++)
            values[i] /= 1f + MathF.Exp(-values[i]);
    }

    private static Vector256<float> ExpNonPositive(Vector256<float> original)
    {
        var one = Vector256.Create(1f);
        var minimum = Vector256.Create(-87f);
        var x = Avx.Max(original, minimum);
        var n = Avx.RoundToNearestInteger(Avx.Multiply(x, Vector256.Create(1.4426950409f)));
        var r = Fma.MultiplyAdd(n, Vector256.Create(-.69314718056f), x);
        var p = Fma.MultiplyAdd(r, Vector256.Create(1f / 120f), Vector256.Create(1f / 24f));
        p = Fma.MultiplyAdd(r, p, Vector256.Create(1f / 6f));
        p = Fma.MultiplyAdd(r, p, Vector256.Create(.5f));
        p = Fma.MultiplyAdd(r, p, one);
        p = Fma.MultiplyAdd(r, p, one);
        var powers = Avx2.ShiftLeftLogical(Avx2.Add(Avx.ConvertToVector256Int32(n), Vector256.Create(127)), 23).AsSingle();
        var valid = Avx.Compare(original, minimum, FloatComparisonMode.OrderedGreaterThanOrEqualNonSignaling);
        return Avx.And(Avx.Multiply(p, powers), valid);
    }

    public static float Dot(ReadOnlySpan<float> a, ReadOnlySpan<float> b)
    {
        int n = Math.Min(a.Length, b.Length);
        int i = 0;
        float sum = 0f;
        if (Fma.IsSupported && n >= Vector256<float>.Count)
        {
            ref float a0 = ref MemoryMarshal.GetReference(a);
            ref float b0 = ref MemoryMarshal.GetReference(b);
            var acc = Vector256<float>.Zero;
            for (; i <= n - Vector256<float>.Count; i += Vector256<float>.Count)
                acc = Fma.MultiplyAdd(Vector256.LoadUnsafe(ref a0, (nuint)i), Vector256.LoadUnsafe(ref b0, (nuint)i), acc);
            sum = Vector256.Sum(acc);
        }
        else if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            var va = MemoryMarshal.Cast<float, Vector<float>>(a.Slice(0, n));
            var vb = MemoryMarshal.Cast<float, Vector<float>>(b.Slice(0, n));
            var acc = Vector<float>.Zero;
            for (int v = 0; v < va.Length; v++) acc += va[v] * vb[v];
            sum = Vector.Sum(acc);
            i = va.Length * Vector<float>.Count;
        }
        for (; i < n; i++) sum += a[i] * b[i];
        return sum;
    }

    public static void Add(ReadOnlySpan<float> a, ReadOnlySpan<float> b, Span<float> dst)
    {
        int n = Math.Min(a.Length, Math.Min(b.Length, dst.Length));
        int i = 0;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            int vecLen = (n / Vector<float>.Count) * Vector<float>.Count;
            var va = MemoryMarshal.Cast<float, Vector<float>>(a.Slice(0, vecLen));
            var vb = MemoryMarshal.Cast<float, Vector<float>>(b.Slice(0, vecLen));
            var vd = MemoryMarshal.Cast<float, Vector<float>>(dst.Slice(0, vecLen));
            for (int v = 0; v < va.Length; v++) vd[v] = va[v] + vb[v];
            i = vecLen;
        }
        for (; i < n; i++) dst[i] = a[i] + b[i];
    }

    public static void AddScaled(Span<float> dst, ReadOnlySpan<float> src, float scale)
    {
        int n = Math.Min(dst.Length, src.Length);
        int i = 0;
        if (Fma.IsSupported && n >= Vector256<float>.Count)
        {
            ref float target = ref MemoryMarshal.GetReference(dst);
            ref float source = ref MemoryMarshal.GetReference(src);
            var factor = Vector256.Create(scale);
            for (; i <= n - Vector256<float>.Count; i += Vector256<float>.Count)
                Fma.MultiplyAdd(Vector256.LoadUnsafe(ref source, (nuint)i), factor,
                    Vector256.LoadUnsafe(ref target, (nuint)i)).StoreUnsafe(ref target, (nuint)i);
        }
        else if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            int vecLen = (n / Vector<float>.Count) * Vector<float>.Count;
            var vd = MemoryMarshal.Cast<float, Vector<float>>(dst.Slice(0, vecLen));
            var vs = MemoryMarshal.Cast<float, Vector<float>>(src.Slice(0, vecLen));
            var vScale = new Vector<float>(scale);
            for (int v = 0; v < vd.Length; v++) vd[v] += vs[v] * vScale;
            i = vecLen;
        }
        for (; i < n; i++) dst[i] += src[i] * scale;
    }

    public static void ScaleInPlace(Span<float> dst, float scale)
    {
        int n = dst.Length;
        int i = 0;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            int vecLen = (n / Vector<float>.Count) * Vector<float>.Count;
            var vd = MemoryMarshal.Cast<float, Vector<float>>(dst.Slice(0, vecLen));
            var vScale = new Vector<float>(scale);
            for (int v = 0; v < vd.Length; v++) vd[v] *= vScale;
            i = vecLen;
        }
        for (; i < n; i++) dst[i] *= scale;
    }

    public static void MulInPlace(Span<float> dst, ReadOnlySpan<float> b)
    {
        int n = Math.Min(dst.Length, b.Length);
        int i = 0;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            int vecLen = (n / Vector<float>.Count) * Vector<float>.Count;
            var vd = MemoryMarshal.Cast<float, Vector<float>>(dst.Slice(0, vecLen));
            var vb = MemoryMarshal.Cast<float, Vector<float>>(b.Slice(0, vecLen));
            for (int v = 0; v < vd.Length; v++) vd[v] *= vb[v];
            i = vecLen;
        }
        for (; i < n; i++) dst[i] *= b[i];
    }

    public static float Sum(ReadOnlySpan<float> a)
    {
        int n = a.Length;
        int i = 0;
        float sum = 0f;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            var va = MemoryMarshal.Cast<float, Vector<float>>(a);
            var acc = Vector<float>.Zero;
            for (int v = 0; v < va.Length; v++) acc += va[v];
            sum = Vector.Sum(acc);
            i = va.Length * Vector<float>.Count;
        }
        for (; i < n; i++) sum += a[i];
        return sum;
    }
}

/// <summary>
/// 常驻 PyTorch CUDA FP16 守护进程高速二进制批处理客户端（支持多线程并发自动拼批与单步批量叶节点评估）。
/// </summary>
internal sealed class CudaTcpBatchClient : IOmegaInferencer
{
    internal const int MaxCudaActions = 4096;
    public int NumCards { get; }
    public string BackendName => $"CudaBatchDaemon({_host}:{_port})";
    private readonly string _host;
    private readonly int _port;
    private readonly int _maxBatch;
    private readonly double _batchWaitUs;
    private readonly int _pipelines;
    private readonly string _sharedDirectory;
    private readonly object _workerInitLock = new();
    private sealed class BatchGroup
    {
        public readonly OmegaPrediction[] Results;
        public readonly TaskCompletionSource<OmegaPrediction[]> Tcs = new(TaskCreationOptions.RunContinuationsAsynchronously);
        private int _remaining;
        public BatchGroup(int count) { Results = new OmegaPrediction[count]; _remaining = count; }
        public void SetItem(int index, OmegaPrediction pred)
        {
            Results[index] = pred;
            if (Interlocked.Decrement(ref _remaining) == 0)
                Tcs.TrySetResult(Results);
        }
        public void Fail(Exception ex) => Tcs.TrySetException(ex);
    }
    private readonly record struct Request(EncodedObservation Obs, OmegaOutput Output, byte Model,
        TaskCompletionSource<OmegaPrediction> Tcs, BatchGroup Group = null, int GroupIndex = 0, int HeadIdx = -1);
    private readonly record struct Route(OmegaOutput Output, byte Model, int Width, bool HasOverride = false, int HeadIdx = -1);
    private Channel<Request> _channel;
    private sealed record Batch(Route Key, IReadOnlyList<EncodedObservation> Observations,
        List<Request> Requests = null, TaskCompletionSource<OmegaPrediction[]> Completion = null);
    private Channel<Batch> _batches;
    private readonly SemaphoreSlim _bulkAdmission = new(1, 1);
    private readonly CancellationTokenSource _cts = new();
    private volatile Task[] _workerTasks;
    private readonly ConcurrentDictionary<TaskCompletionSource<OmegaPrediction>, byte> _pending = new();
    private readonly SemaphoreSlim _admission;
    private readonly TaskCompletionSource _requestsDrained = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private int _activeSubmissions, _disposed;
    private int _inFlight, _peakInFlight;
    internal int InFlightLimit { get; }
    internal long ReservedPayloadByteLimit { get; }
    internal int PeakInFlight => Volatile.Read(ref _peakInFlight);

    private readonly int _policyHeadCount;
    public CudaTcpBatchClient(string host, int port, int numCards, int maxBatch = 128, double batchWaitUs = 250,
        int maxInFlight = 0, long maxPayloadBytes = 64 * 1024 * 1024, int pipelines = 1, string sharedDirectory = null, int policyHeadCount = 1)
    {
        if (maxBatch is < 1 or > 128 || numCards < 1 || batchWaitUs < 0 || maxInFlight < 0)
            throw new ArgumentException("Invalid CUDA broker limits.");
        _host = host;
        _port = port;
        NumCards = numCards;
        _maxBatch = maxBatch;
        _batchWaitUs = batchWaitUs;
        _pipelines = Math.Clamp(pipelines, 1, 8);
        _sharedDirectory = sharedDirectory;
        _policyHeadCount = Math.Max(1, policyHeadCount);
        // Reserve the largest wire contract, even for reduced-output requests.
        long payloadPerRequest = ReservationPerRequest(numCards);
        if (maxPayloadBytes < payloadPerRequest) throw new ArgumentException("CUDA byte budget cannot hold one request.");
        InFlightLimit = (int)Math.Min(maxInFlight == 0 ? maxBatch * 8 : maxInFlight, maxPayloadBytes / payloadPerRequest);
        ReservedPayloadByteLimit = InFlightLimit * payloadPerRequest;
        _admission = new SemaphoreSlim(InFlightLimit, InFlightLimit);
    }

    internal static long ReservationPerRequest(int numCards, int actionWidth = OmegaEncoder.MaxActions) => 3L * OmegaEncoder.MaxEntityTokens +
            4L * OmegaEncoder.MaxEntityTokens * OmegaEncoder.EntityFeatureDim + 2L * numCards + 21 +
            4L * actionWidth * (1 + OmegaEncoder.ActionFeatureDim) +
            4L * (3 + actionWidth + numCards + 2 * OmegaEncoder.MaxEntityTokens);

    private static int ActionWidth(int count)
        => (int)BitOperations.RoundUpToPowerOf2((uint)Math.Max(OmegaEncoder.MaxActions, count));

    private void EnsureWorkerStarted()
    {
        if (_workerTasks != null) return;
        lock (_workerInitLock)
        {
            ObjectDisposedException.ThrowIf(Volatile.Read(ref _disposed) != 0, this);
            if (_workerTasks != null) return;
            _channel = Channel.CreateBounded<Request>(_maxBatch * 8);
            _batches = Channel.CreateBounded<Batch>(_maxBatch);
            int pipelines = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_CUDA_PIPELINES"), out int p) ? Math.Clamp(p, 1, 8) : _pipelines;
            var workers = new Task[pipelines + 1];
            workers[0] = Task.Run(GatherBatchesAsync);
            for (int i = 1; i < workers.Length; i++)
                workers[i] = Task.Run(DispatchLoopAsync);
            _workerTasks = workers;
        }
    }

    public OmegaPrediction Evaluate(in EncodedObservation obs)
    {
        using var timing = OmegaTiming.Begin("cuda-queue-and-request");
        EnsureWorkerStarted();
        return SubmitAsync(obs).GetAwaiter().GetResult();
    }

    private readonly struct Submission(CudaTcpBatchClient owner) : IDisposable
    {
        public void Dispose()
        {
            if (Interlocked.Decrement(ref owner._activeSubmissions) == 0 && Volatile.Read(ref owner._disposed) != 0)
                owner._requestsDrained.TrySetResult();
        }
    }

    private Submission BeginSubmission()
    {
        Interlocked.Increment(ref _activeSubmissions);
        var submission = new Submission(this);
        if (Volatile.Read(ref _disposed) == 0) return submission;
        submission.Dispose();
        throw new ObjectDisposedException(nameof(CudaTcpBatchClient));
    }

    internal async Task<OmegaPrediction> SubmitAsync(EncodedObservation obs, OmegaOutput output = OmegaOutput.Full, byte model = 0, int headIdx = -1)
    {
        using var submission = BeginSubmission();
        if (output != OmegaOutput.Value && obs.ActionCount > MaxCudaActions)
            throw new ArgumentOutOfRangeException(nameof(obs), $"CUDA action width cannot exceed {MaxCudaActions}.");
        EnsureWorkerStarted();
        using (OmegaTiming.Begin("cuda-admission-wait"))
            await _admission.WaitAsync(_cts.Token).ConfigureAwait(false);
        var tcs = new TaskCompletionSource<OmegaPrediction>(TaskCreationOptions.RunContinuationsAsynchronously);
        int active = Interlocked.Increment(ref _inFlight);
        int peak;
        do { peak = Volatile.Read(ref _peakInFlight); }
        while (active > peak && Interlocked.CompareExchange(ref _peakInFlight, active, peak) != peak);
        _pending.TryAdd(tcs, 0);
        try
        {
            int normalizedHead = (output == OmegaOutput.Value || headIdx < 0) ? -1 : headIdx;
            await _channel.Writer.WriteAsync(new Request(obs, output, model, tcs, HeadIdx: normalizedHead), _cts.Token).ConfigureAwait(false);
            return await tcs.Task.ConfigureAwait(false);
        }
        finally
        {
            _pending.TryRemove(tcs, out _);
            Interlocked.Decrement(ref _inFlight);
            _admission.Release();
        }
    }

    public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs) => SubmitAsync(obs);
    public Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch)
        => EvaluateBatchAsync(batch, OmegaOutput.Full);

    public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs, OmegaOutput output) => SubmitAsync(obs, output);
    public Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output)
        => SubmitBatchAsync(batch, output, 0);
    public Task<OmegaPrediction> EvaluateWithHeadAsync(EncodedObservation obs, OmegaOutput output, int headIdx)
        => SubmitAsync(obs, output, 0, headIdx);
    public Task<OmegaPrediction[]> EvaluateBatchWithHeadAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output, int headIdx)
        => SubmitBatchAsync(batch, output, 0, headIdx);

    internal async Task<OmegaPrediction[]> SubmitBatchAsync(
        IReadOnlyList<EncodedObservation> batch, OmegaOutput output, byte model, int headIdx = -1)
    {
        if (batch.Count == 0) return [];
        using var submission = BeginSubmission();
        if (batch.Count == 1) return [await SubmitAsync(batch[0], output, model, (output == OmegaOutput.Value || headIdx < 0) ? -1 : headIdx).ConfigureAwait(false)];
        if (output != OmegaOutput.Value && batch.Any(obs => obs.ActionCount > MaxCudaActions))
            throw new ArgumentOutOfRangeException(nameof(batch), $"CUDA action width cannot exceed {MaxCudaActions}.");
        EnsureWorkerStarted();
        // 263.md 6.2：小于 maxBatch 的小批次共享单个 BatchGroup 入队跨协程合批，消除 N 个 TCS/字典/Task.WhenAll 分配
        if (batch.Count < Math.Min(_maxBatch, InFlightLimit))
        {
            int count = batch.Count;
            int acquired = 0;
            int tracked = 0;
            var group = new BatchGroup(count);
            try
            {
                // 264.md P0-2：小批次多许可获取必须受 _bulkAdmission 序列化保护，杜绝高并发循环等待死锁
                await _bulkAdmission.WaitAsync(_cts.Token).ConfigureAwait(false);
                try
                {
                    for (; acquired < count; acquired++)
                        await _admission.WaitAsync(_cts.Token).ConfigureAwait(false);
                }
                finally
                {
                    _bulkAdmission.Release();
                }
                tracked = acquired;
                int active = Interlocked.Add(ref _inFlight, tracked);
                int peak;
                do { peak = Volatile.Read(ref _peakInFlight); }
                while (active > peak && Interlocked.CompareExchange(ref _peakInFlight, active, peak) != peak);
                for (int i = 0; i < count; i++)
                    await _channel.Writer.WriteAsync(new Request(batch[i], output, model, null, group, i, (output == OmegaOutput.Value || headIdx < 0) ? -1 : headIdx), _cts.Token).ConfigureAwait(false);
                return await group.Tcs.Task.WaitAsync(_cts.Token).ConfigureAwait(false);
            }
            finally
            {
                if (tracked > 0) Interlocked.Add(ref _inFlight, -tracked);
                if (acquired > 0) _admission.Release(acquired);
            }
        }
        var result = new OmegaPrediction[batch.Count];
        var groups = Enumerable.Range(0, batch.Count).GroupBy(i => (
            Width: output == OmegaOutput.Value ? OmegaEncoder.MaxActions : ActionWidth(batch[i].ActionCount),
            HasOverride: batch[i].OverrideDeckPosterior != null));
        var chunkTasks = new List<Task>();
        foreach (var group in groups)
        {
            int widthKey = group.Key.Width;
            bool hasOverrideKey = group.Key.HasOverride;
            foreach (var indices in group.Chunk(Math.Min(_maxBatch, InFlightLimit)))
            {
                async Task SubmitChunkAsync(int[] idxChunk)
                {
                    var observations = idxChunk.Select(i => batch[i]).ToArray();
                    var completion = new TaskCompletionSource<OmegaPrediction[]>(TaskCreationOptions.RunContinuationsAsynchronously);
                    int acquired = 0;
                    int tracked = 0;
                    try
                    {
                        await _bulkAdmission.WaitAsync(_cts.Token).ConfigureAwait(false);
                        try
                        {
                            for (; acquired < observations.Length; acquired++)
                                await _admission.WaitAsync(_cts.Token).ConfigureAwait(false);
                        }
                        finally
                        {
                            _bulkAdmission.Release();
                        }
                        tracked = acquired;
                        int active = Interlocked.Add(ref _inFlight, tracked);
                        int peak;
                        do { peak = Volatile.Read(ref _peakInFlight); }
                        while (active > peak && Interlocked.CompareExchange(ref _peakInFlight, active, peak) != peak);
                        var job = new Batch(new Route(output, model, widthKey, hasOverrideKey, (output == OmegaOutput.Value || headIdx < 0) ? -1 : headIdx), observations, Completion: completion);
                        await _batches.Writer.WriteAsync(job, _cts.Token).ConfigureAwait(false);
                        var predictions = await completion.Task.WaitAsync(_cts.Token).ConfigureAwait(false);
                        for (int i = 0; i < idxChunk.Length; i++) result[idxChunk[i]] = predictions[i];
                    }
                    finally
                    {
                        if (tracked > 0) Interlocked.Add(ref _inFlight, -tracked);
                        if (acquired > 0) _admission.Release(acquired);
                    }
                }
                chunkTasks.Add(SubmitChunkAsync(indices));
            }
        }
        await Task.WhenAll(chunkTasks).ConfigureAwait(false);
        return result;
    }

    public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
        => EvaluateBatchAsync(batch).GetAwaiter().GetResult();

    private static readonly int CachedIoTimeoutMs = ResolveIoTimeoutMsUncached();

    private static int ResolveIoTimeoutMs() => CachedIoTimeoutMs;

    private static int ResolveIoTimeoutMsUncached()
    {
        if (int.TryParse(Environment.GetEnvironmentVariable("OMEGA_CUDA_IO_TIMEOUT_MS"), out int ms))
            return Math.Clamp(ms, 5000, 600_000);
        return string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("OMEGA_GPU_SLICE_DIRECTORY"))
            ? 30_000
            : 135_000;
    }

    private async Task<TcpClient> ConnectSocketAsync(CancellationToken cancellation)
    {
        int timeoutMs = ResolveIoTimeoutMs();
        var c = new TcpClient { NoDelay = true, SendBufferSize = 1 << 20, ReceiveBufferSize = 1 << 20,
            SendTimeout = timeoutMs, ReceiveTimeout = timeoutMs };
        try
        {
            await c.ConnectAsync(_host, _port, cancellation).ConfigureAwait(false);
            return c;
        }
        catch
        {
            c.Dispose();
            throw;
        }
    }

    private async Task GatherBatchesAsync()
    {
        var buckets = new Dictionary<Route, (List<Request> Items, long Deadline)>();
        var expired = new List<Route>(8);
        long waitTicks = (long)(_batchWaitUs * Stopwatch.Frequency / 1_000_000d);
        long earliestDeadline = long.MaxValue;
        try
        {
            while (buckets.Count != 0 || await _channel.Reader.WaitToReadAsync(_cts.Token).ConfigureAwait(false))
            {
                int readsSinceCheck = 0;
                while (_channel.Reader.TryRead(out var request))
                {
                    var key = new Route(request.Output, request.Model, request.Output == OmegaOutput.Value
                        ? OmegaEncoder.MaxActions : ActionWidth(request.Obs.ActionCount),
                        request.Obs.OverrideDeckPosterior != null, (request.HeadIdx >= 0 && _policyHeadCount > 1 && request.Output != OmegaOutput.Value && ActionWidth(request.Obs.ActionCount) <= 512) ? -2 : request.HeadIdx);
                    if (!buckets.TryGetValue(key, out var bucket))
                    {
                        long deadline = Stopwatch.GetTimestamp() + waitTicks;
                        buckets.Add(key, bucket = (new List<Request>(_maxBatch), deadline));
                        if (deadline < earliestDeadline) earliestDeadline = deadline;
                    }
                    bucket.Items.Add(request);
                    if (bucket.Items.Count == _maxBatch)
                    {
                        buckets.Remove(key);
                        var obsArr = new EncodedObservation[bucket.Items.Count];
                        for (int i = 0; i < bucket.Items.Count; i++) obsArr[i] = bucket.Items[i].Obs;
                        await _batches.Writer.WriteAsync(new Batch(key, obsArr, bucket.Items), _cts.Token).ConfigureAwait(false);
                        if (bucket.Deadline == earliestDeadline)
                        {
                            long nextEarliest = long.MaxValue;
                            foreach (var kvp in buckets)
                                if (kvp.Value.Deadline < nextEarliest) nextEarliest = kvp.Value.Deadline;
                            earliestDeadline = nextEarliest;
                        }
                    }
                    if ((++readsSinceCheck & 7) == 0 && earliestDeadline <= Stopwatch.GetTimestamp())
                        break;
                }
                if (buckets.Count != 0)
                {
                    long now = Stopwatch.GetTimestamp();
                    if (earliestDeadline == long.MaxValue || earliestDeadline <= now)
                    {
                        expired.Clear();
                        long nextEarliest = long.MaxValue;
                        foreach (var kvp in buckets)
                        {
                            if (kvp.Value.Deadline <= now) expired.Add(kvp.Key);
                            else if (kvp.Value.Deadline < nextEarliest) nextEarliest = kvp.Value.Deadline;
                        }
                        earliestDeadline = nextEarliest;
                        for (int e = 0; e < expired.Count; e++)
                        {
                            var key = expired[e];
                            var items = buckets[key].Items;
                            buckets.Remove(key);
                            var obsArr = new EncodedObservation[items.Count];
                            for (int i = 0; i < items.Count; i++) obsArr[i] = items[i].Obs;
                            await _batches.Writer.WriteAsync(new Batch(key, obsArr, items), _cts.Token).ConfigureAwait(false);
                        }
                    }
                }
                if (buckets.Count != 0)
                {
                    long nowTs = Stopwatch.GetTimestamp();
                    long remaining = earliestDeadline - nowTs;
                    bool idleEarlyFlush = false;
                    // 261.md 5.2 + 262.md P2-3 + 265.md P0-3：仅当全部 GPU 分发协程均空闲（真正饿死）且无积压请求时，最多等 50us 早刷非空 bucket
                    if (Volatile.Read(ref _idleDispatchers) >= _pipelines && !_channel.Reader.TryPeek(out _))
                    {
                        long idleCap = Stopwatch.Frequency / 20_000;
                        if (remaining > idleCap)
                        {
                            remaining = idleCap;
                            idleEarlyFlush = true;
                        }
                    }
                    if (remaining > 0)
                    {
                        long waitEnd = nowTs + remaining;
                        // Sub-2ms wait: avoid Windows 15.6ms Timer granularity & per-batch CTS allocation via bounded SpinWait.
                        if (remaining <= Stopwatch.Frequency / 500)
                        {
                            var spinner = new SpinWait();
                            int spins = 0;
                            while (Stopwatch.GetTimestamp() < waitEnd && !_cts.IsCancellationRequested)
                            {
                                if (_channel.Reader.TryPeek(out _))
                                    break;
                                if (++spins <= 32) spinner.SpinOnce();
                                else Thread.Sleep(0);
                            }
                        }
                        else
                        {
                            using var wait = CancellationTokenSource.CreateLinkedTokenSource(_cts.Token);
                            wait.CancelAfter(TimeSpan.FromMilliseconds(Math.Max(1, 1000d * remaining / Stopwatch.Frequency)));
                            try
                            {
                                if (!await _channel.Reader.WaitToReadAsync(wait.Token).ConfigureAwait(false)) break;
                            }
                            catch (OperationCanceledException) when (!_cts.IsCancellationRequested) { }
                        }
                    }
                    if (idleEarlyFlush && Volatile.Read(ref _idleDispatchers) >= _pipelines && !_channel.Reader.TryPeek(out _))
                    {
                        expired.Clear();
                        foreach (var kvp in buckets) expired.Add(kvp.Key);
                        earliestDeadline = long.MaxValue;
                        for (int e = 0; e < expired.Count; e++)
                        {
                            var key = expired[e];
                            var items = buckets[key].Items;
                            buckets.Remove(key);
                            var obsArr = new EncodedObservation[items.Count];
                            for (int i = 0; i < items.Count; i++) obsArr[i] = items[i].Obs;
                            await _batches.Writer.WriteAsync(new Batch(key, obsArr, items), _cts.Token).ConfigureAwait(false);
                        }
                    }
                }
                else
                {
                    earliestDeadline = long.MaxValue;
                }
            }
        }
        catch (OperationCanceledException) { }
        finally
        {
            _batches.Writer.TryComplete();
            static void CancelRequest(in Request req)
            {
                if (req.Group != null) req.Group.Tcs.TrySetCanceled();
                else req.Tcs?.TrySetCanceled();
            }
            foreach (var bucket in buckets.Values)
                foreach (var request in bucket.Items) CancelRequest(request);
            while (_channel.Reader.TryRead(out var request)) CancelRequest(request);
        }
    }

    private int _idleDispatchers;

    private async Task DispatchLoopAsync()
    {
        TcpClient client = null;
        NetworkStream stream = null;
        OmegaSharedPayload shared = null;
        // 261.md 5.2 修复：每个分发协程复用单个 CancellationTokenSource（TryReset），消除每批争抢全局 TimerQueue 锁
        var ioTimeout = new CancellationTokenSource();
        var cancelReg = _cts.Token.UnsafeRegister(static s => ((CancellationTokenSource)s!).Cancel(), ioTimeout);
        int ioTimeoutMs = ResolveIoTimeoutMs();
        Interlocked.Increment(ref _idleDispatchers);
        try
        {
            await foreach (var batch in _batches.Reader.ReadAllAsync(_cts.Token).ConfigureAwait(false))
            {
                Interlocked.Decrement(ref _idleDispatchers);
                var key = batch.Key;
                try
                {
                    if (client == null || !client.Connected)
                    {
                        client?.Dispose();
                        shared?.Dispose();
                        shared = null;
                        using var startup = CancellationTokenSource.CreateLinkedTokenSource(_cts.Token);
                        startup.CancelAfter(TimeSpan.FromSeconds(15));
                        client = await ConnectSocketAsync(startup.Token).ConfigureAwait(false);
                        stream = client.GetStream();
                        if (_sharedDirectory != null)
                        {
                            int capacity = checked((int)Math.Max(
                                ReservationPerRequest(NumCards, MaxCudaActions) * 4,
                                ReservationPerRequest(NumCards) * _maxBatch));
                            shared = await OmegaSharedPayload.OpenAsync(_sharedDirectory, capacity, stream, startup.Token)
                                .ConfigureAwait(false);
                        }
                    }
                    int shmCapacity = shared?.Capacity ?? int.MaxValue;
                    int chunkSize = Math.Max(1, (int)Math.Min(_maxBatch,
                        shmCapacity / ReservationPerRequest(NumCards, key.Width)));
                    bool needsSplit = batch.Observations.Count > chunkSize;
                    var completed = needsSplit && batch.Completion != null ? new OmegaPrediction[batch.Observations.Count] : null;
                    for (int offset = 0; offset < batch.Observations.Count; offset += chunkSize)
                    {
                        int len = Math.Min(chunkSize, batch.Observations.Count - offset);
                        var chunk = needsSplit ? batch.Observations.Skip(offset).Take(len).ToArray() : batch.Observations;
                        ioTimeout.CancelAfter(ioTimeoutMs);
                        OmegaPrediction[] preds;
                        try
                        {
                            int[] chunkHeads = null;
                            if (key.HeadIdx == -2 && batch.Requests != null)
                            {
                                chunkHeads = new int[len];
                                for (int i = 0; i < len; i++) chunkHeads[i] = batch.Requests[offset + i].HeadIdx;
                            }
                            preds = await SendBatchOverStreamAsync(stream!, chunk, NumCards, key.Output, key.Width,
                                key.Model, shared, ioTimeout.Token, key.HeadIdx, _policyHeadCount, chunkHeads).ConfigureAwait(false);

                        }
                        finally
                        {
                            if (!ioTimeout.TryReset())
                            {
                                cancelReg.Dispose();
                                ioTimeout.Dispose();
                                ioTimeout = new CancellationTokenSource();
                                cancelReg = _cts.Token.UnsafeRegister(static s => ((CancellationTokenSource)s!).Cancel(), ioTimeout);
                            }
                        }
                        if (batch.Requests != null)
                        {
                            for (int i = 0; i < len; i++)
                            {
                                var req = batch.Requests[offset + i];
                                if (req.Group != null) req.Group.SetItem(req.GroupIndex, preds[i]);
                                else req.Tcs.TrySetResult(preds[i]);
                            }
                        }
                        if (!needsSplit) batch.Completion?.TrySetResult(preds);
                        if (completed != null) preds.CopyTo(completed, offset);
                    }
                    if (completed != null) batch.Completion.TrySetResult(completed);
                }
                catch (Exception ex)
                {
                    client?.Dispose();
                    client = null;
                    shared?.Dispose();
                    shared = null;
                    if (batch.Requests != null)
                    {
                        foreach (var item in batch.Requests)
                        {
                            if (item.Group != null) item.Group.Fail(ex);
                            else item.Tcs.TrySetException(ex);
                        }
                    }
                    batch.Completion?.TrySetException(ex);
                }
                finally
                {
                    Interlocked.Increment(ref _idleDispatchers);
                }
            }
        }
        catch (OperationCanceledException) { }
        finally
        {
            Interlocked.Decrement(ref _idleDispatchers);
            cancelReg.Dispose();
            ioTimeout.Dispose();
            client?.Dispose();
            shared?.Dispose();
        }
    }

    private static async Task<OmegaPrediction[]> SendBatchOverStreamAsync(
        NetworkStream stream, IReadOnlyList<EncodedObservation> batch, int numCards, OmegaOutput output, int maxAct,
        byte model, OmegaSharedPayload shared, CancellationToken ioCt, int headIdx = -1, int policyHeadCount = 1, int[] itemHeads = null)
    {
        using var timing = OmegaTiming.Begin("cuda-socket", batch.Count);
        OmegaTiming.Batch(batch.Count);
        int b = batch.Count;
        int maxTok = OmegaEncoder.MaxEntityTokens;
        bool wide = maxAct > OmegaEncoder.MaxActions;
        bool hasOverride = false;
        for (int i = 0; i < b; i++)
            if (batch[i].OverrideDeckPosterior != null) { hasOverride = true; break; }

        int itemBytes = maxTok * sizeof(short) + maxTok + maxTok * OmegaEncoder.EntityFeatureDim * sizeof(float)
            + 2 * numCards + 1;
        if (output != OmegaOutput.Value)
            itemBytes += (wide ? 0 : 1) + 4 * maxAct + maxAct * OmegaEncoder.ActionFeatureDim * sizeof(float);
        bool allHeads = headIdx == -2 && policyHeadCount > 1 && output != OmegaOutput.Value;
        int normalizedHead = allHeads ? -2 : (output == OmegaOutput.Value || headIdx < 0) ? -1 : headIdx;
        int headerBytes = (hasOverride || model != 0 || normalizedHead >= 0 || allHeads) ? 21 : wide ? 20 : 12;
        int overrideBytes = hasOverride ? b * numCards * sizeof(float) : 0;
        int payloadBytes = b * itemBytes + overrideBytes;
        int reqTotalBytes = headerBytes + payloadBytes;
        int polSpan = allHeads ? maxAct * policyHeadCount : maxAct;
        int respFloatsPerItem = output == OmegaOutput.Value ? 3
            : output == OmegaOutput.Policy ? polSpan
            : output == OmegaOutput.PolicyValue ? 3 + polSpan
            : 3 + polSpan + numCards + 2 * maxTok;
        int totalBytes = 4 + b * respFloatsPerItem * sizeof(float);

        if (shared != null)
        {
            PackBatchHeader(shared.Header.AsSpan(0, headerBytes), b, numCards, maxAct, output, model, hasOverride, normalizedHead);
            shared.WriteRequest(payloadBytes, (batch, b, numCards, maxTok, maxAct, output, hasOverride),
                static (payload, st) => PackBatchPayload(payload, st.batch, st.b, st.numCards, st.maxTok, st.maxAct, st.output, st.hasOverride));
            await shared.SignalAsync(stream, headerBytes, totalBytes, ioCt).ConfigureAwait(false);
            return shared.ReadResponse(totalBytes, (totalBytes, batch, b, numCards, maxTok, maxAct, polSpan, respFloatsPerItem, output, itemHeads),
                static (response, st) => UnpackBatchResponse(response, st.totalBytes, st.batch, st.b, st.numCards, st.maxTok, st.maxAct, st.polSpan, st.respFloatsPerItem, st.output, st.itemHeads));

        }

        byte[] reqBuf = ArrayPool<byte>.Shared.Rent(reqTotalBytes);
        byte[] respBuf = ArrayPool<byte>.Shared.Rent(totalBytes);
        try
        {
            PackBatchHeader(reqBuf.AsSpan(0, headerBytes), b, numCards, maxAct, output, model, hasOverride, normalizedHead);
            PackBatchPayload(reqBuf.AsSpan(headerBytes, payloadBytes), batch, b, numCards, maxTok, maxAct, output, hasOverride);
            await stream.WriteAsync(reqBuf.AsMemory(0, reqTotalBytes), ioCt).ConfigureAwait(false);
            await stream.ReadExactlyAsync(respBuf.AsMemory(0, totalBytes), ioCt).ConfigureAwait(false);
            return UnpackBatchResponse(respBuf, totalBytes, batch, b, numCards, maxTok, maxAct, polSpan, respFloatsPerItem, output, itemHeads);
        }
        finally
        {
            ArrayPool<byte>.Shared.Return(reqBuf);
            ArrayPool<byte>.Shared.Return(respBuf);
        }
    }

    private static void PackBatchHeader(Span<byte> header, int batchSize, int numCards, int maxAct, OmegaOutput output, byte model, bool hasOverride = false, int headIdx = -1)
    {
        bool wide = maxAct > OmegaEncoder.MaxActions;
        bool allHeads = headIdx == -2 && output != OmegaOutput.Value;
        int normalizedHead = allHeads ? -2 : (output == OmegaOutput.Value || headIdx < 0) ? -1 : headIdx;
        bool useModelHeader = model != 0 || normalizedHead >= 0 || allHeads;
        int magic = hasOverride ? 0x4F4D4738 : useModelHeader ? 0x4F4D4737 : wide ? 0x4F4D4735
            : output == OmegaOutput.Full ? 0x4F4D4732
            : output == OmegaOutput.Value ? 0x4F4D4736
            : output == OmegaOutput.PolicyValue ? 0x4F4D4739
            : 0x4F4D4734;
        BinaryPrimitives.WriteInt32LittleEndian(header, magic);
        BinaryPrimitives.WriteInt32LittleEndian(header[4..], batchSize);
        BinaryPrimitives.WriteInt32LittleEndian(header[8..], numCards);
        if (hasOverride || wide || useModelHeader)
        {
            BinaryPrimitives.WriteInt32LittleEndian(header[12..], maxAct);
            int mode = output == OmegaOutput.PolicyValue ? 3 : output == OmegaOutput.Policy ? 2 : output == OmegaOutput.Value ? 1 : 0;
            if (allHeads) mode |= 0x100;
            else if (normalizedHead >= 0) mode |= (normalizedHead + 1) << 4;
            BinaryPrimitives.WriteInt32LittleEndian(header[16..], mode);
            if (hasOverride || useModelHeader) header[20] = model;
        }
    }

    private static void PackBatchPayload(Span<byte> reqBuf, IReadOnlyList<EncodedObservation> batch, int b,
        int numCards, int maxTok, int maxAct, OmegaOutput output, bool hasOverride = false)
    {
        int pos = 0;
        bool wide = maxAct > OmegaEncoder.MaxActions;
        for (int i = 0; i < b; i++)
        {
            var o = batch[i];
            var cardBytes = MemoryMarshal.AsBytes(o.CardIndices.AsSpan());
            cardBytes.CopyTo(reqBuf[pos..]); pos += cardBytes.Length;
            for (int t = 0; t < maxTok; t++) reqBuf[pos++] = o.PadMask[t] ? (byte)1 : (byte)0;
            var entBytes = MemoryMarshal.AsBytes(o.EntityFeatures.AsSpan());
            entBytes.CopyTo(reqBuf[pos..]); pos += entBytes.Length;
            o.OwnDeckBag.AsSpan().CopyTo(reqBuf[pos..]); pos += o.OwnDeckBag.Length;
            o.ObservedOppBag.AsSpan().CopyTo(reqBuf[pos..]); pos += o.ObservedOppBag.Length;
            reqBuf[pos++] = o.OpponentClanIdx;
            if (output == OmegaOutput.Value) continue;
            if (!wide) reqBuf[pos++] = (byte)o.ActionCount;
            int count = o.ActionCount;
            int dim = OmegaEncoder.ActionFeatureDim;
            CopyPadded(reqBuf, ref pos, o.ActionKinds.AsSpan(0, count), maxAct);
            CopyPadded(reqBuf, ref pos, o.ActionSrcTokens.AsSpan(0, count), maxAct);
            CopyPadded(reqBuf, ref pos, o.ActionDstTokens.AsSpan(0, count), maxAct);
            CopyPadded(reqBuf, ref pos, MemoryMarshal.AsBytes(o.ActionFeatures.AsSpan(0, count * dim)), maxAct * dim * sizeof(float));
            for (int a = 0; a < maxAct; a++) reqBuf[pos++] = a < count && o.LegalActionMask[a] ? (byte)1 : (byte)0;
        }
        if (hasOverride)
        {
            int vecBytes = numCards * sizeof(float);
            for (int i = 0; i < b; i++)
            {
                var ov = batch[i].OverrideDeckPosterior;
                if (ov != null && ov.Length >= numCards)
                    MemoryMarshal.AsBytes(ov.AsSpan(0, numCards)).CopyTo(reqBuf[pos..]);
                else
                    reqBuf.Slice(pos, vecBytes).Clear();
                pos += vecBytes;
            }
        }

        static void CopyPadded(Span<byte> target, ref int pos, ReadOnlySpan<byte> source, int width)
        {
            source.CopyTo(target[pos..]);
            target.Slice(pos + source.Length, width - source.Length).Clear();
            pos += width;
        }
    }

    private static OmegaPrediction[] UnpackBatchResponse(
        ReadOnlySpan<byte> respBuf, int totalBytes, IReadOnlyList<EncodedObservation> batch, int b, int numCards, int maxTok, int maxAct, int polSpan, int respFloatsPerItem, OmegaOutput output, int[] itemHeads)
    {
        int respB = BinaryPrimitives.ReadInt32LittleEndian(respBuf);
        if (respB != b) throw new InvalidDataException($"批大小不匹配：{respB} != {b}");

        var floats = MemoryMarshal.Cast<byte, float>(respBuf.Slice(4, totalBytes - 4));
        var results = new OmegaPrediction[b];
        for (int i = 0; i < b; i++)
        {
            int baseIdx = i * respFloatsPerItem;
            int headOff = (itemHeads != null && itemHeads[i] >= 0) ? itemHeads[i] * maxAct : 0;
            if (output == OmegaOutput.PolicyValue)
            {
                float pvLoss = floats[baseIdx + 0];
                float pvDraw = floats[baseIdx + 1];
                float pvWin = floats[baseIdx + 2];
                float[] pvPolicy = floats.Slice(baseIdx + 3 + headOff, batch[i].ActionCount).ToArray();
                results[i] = new(pvPolicy, pvLoss, pvDraw, pvWin, pvWin + .5f * pvDraw, [], [], []);
                continue;
            }
            if (output != OmegaOutput.Full)
            {
                float[] policy = output == OmegaOutput.Policy ? floats.Slice(baseIdx + headOff, batch[i].ActionCount).ToArray() : [];
                float loss = output == OmegaOutput.Value ? floats[baseIdx] : float.NaN;
                float draw = output == OmegaOutput.Value ? floats[baseIdx + 1] : float.NaN;
                float win = output == OmegaOutput.Value ? floats[baseIdx + 2] : float.NaN;
                results[i] = new(policy, loss, draw, win, win + .5f * draw, [], [], []);
                continue;
            }
            float lossP = floats[baseIdx + 0];
            float drawP = floats[baseIdx + 1];
            float winP = floats[baseIdx + 2];
            int actN = batch[i].ActionCount;
            var logits = new float[actN];
            floats.Slice(baseIdx + 3 + headOff, actN).CopyTo(logits);
            var deckPost = new float[numCards];
            floats.Slice(baseIdx + 3 + polSpan, numCards).CopyTo(deckPost);
            int slotScoreOff = baseIdx + 3 + polSpan + numCards;
            var slotScores = new float[maxTok];
            floats.Slice(slotScoreOff, maxTok).CopyTo(slotScores);
            int slotIdxOff = slotScoreOff + maxTok;
            var slotIndices = new short[maxTok];
            for (int t = 0; t < maxTok; t++)
                slotIndices[t] = (short)MathF.Round(floats[slotIdxOff + t]);
            results[i] = new OmegaPrediction(
                logits, lossP, drawP, winP, winP + 0.5f * drawP,
                deckPost, slotScores, slotIndices);
        }
        return results;
    }

    public void Dispose()
    {
        if (Interlocked.Exchange(ref _disposed, 1) != 0) return;
        Task[] workers;
        lock (_workerInitLock)
        {
            _channel?.Writer.TryComplete();
            workers = _workerTasks ?? [];
        }
        _cts.Cancel();
        foreach (var request in _pending.Keys) request.TrySetCanceled();
        if (Volatile.Read(ref _activeSubmissions) == 0) _requestsDrained.TrySetResult();
        var cleanup = DisposeAfterDrainAsync(workers);
        cleanup.Wait(500);
    }

    private async Task DisposeAfterDrainAsync(Task[] workers)
    {
        try { await Task.WhenAll(workers).ConfigureAwait(false); }
        catch (Exception) { /* Worker failures are propagated to requests. */ }
        await _requestsDrained.Task.ConfigureAwait(false);
        _admission.Dispose();
        _bulkAdmission.Dispose();
        _cts.Dispose();
    }
}

/// <summary>
/// 混合异构推理器（Hybrid CPU-SIMD + 按需懒启动 CUDA-FP16-TensorCore）：
///   单条和批量请求共享 CUDA 队列，等待预测时释放执行线程。
///   OMEGA_CUDA_AGGREGATE=0 时小批走 SIMD；启动或连接故障记录计数并熔断回退。
/// </summary>
internal sealed class ManagedCudaInferencer : IOmegaInferencer
{
    public const int CudaBatchThreshold = 6;
    private readonly string _scriptPath;
    private readonly string _astBankPath;
    private readonly string _ckptPath;
    private readonly bool _allowCuda;
    private readonly bool _requireCuda;
    private readonly IReadOnlyList<int> _zeroShotIndices;
    // GPU 优先：默认把单条推理也聚合进 CUDA 守护进程批次。
    // 只有显式设置 OMEGA_CUDA_AGGREGATE=0 才退回纯 SIMD。
    // 旧版默认 false，导致守护进程从不启动、GPU 全程 0 MiB —— 那是配置失误而非设计意图。
    private readonly bool _aggregateSingles = Environment.GetEnvironmentVariable("OMEGA_CUDA_AGGREGATE") != "0";
    private readonly bool _cudaGraphs = Environment.GetEnvironmentVariable("OMEGA_CUDA_GRAPHS") != "0";
    private readonly object _daemonLock = new();
    private Process _daemon;
    private int _port;
    private volatile CudaTcpBatchClient _cudaClient;
    private volatile bool _cudaStartFailed;
    private readonly NativeSimdInferencer _simdFast;
    private readonly long _maxPayloadBytes;
    private readonly int _fixedPolicyBatch;
    private readonly int _fixedInferenceBatch;
    private readonly IReadOnlyList<string> _opponentCheckpoints;
    private string _sharedDirectory;
    internal bool HasFixedCudaPolicyShape => !_allowCuda || _fixedPolicyBatch > 0 || _fixedInferenceBatch > 0;
    public int NumCards => _simdFast.NumCards;
    public int PolicyHeadCount => _simdFast.PolicyHeadCount;
    public OmegaPrediction EvaluateWithHead(in EncodedObservation obs, OmegaOutput output, int headIdx)
        => EvaluateWithHeadAsync(obs, output, headIdx).GetAwaiter().GetResult();
    public Task<OmegaPrediction> EvaluateWithHeadAsync(EncodedObservation obs, OmegaOutput output, int headIdx)
    {
        int normalizedHead = (output == OmegaOutput.Value || headIdx < 0 || _simdFast.PolicyHeadCount <= 1) ? -1 : headIdx;
        if (normalizedHead < 0) return EvaluateAsync(obs, output);
        return EvaluateWithHeadCudaAsync(obs, output, normalizedHead);
    }
    private async Task<OmegaPrediction> EvaluateWithHeadCudaAsync(EncodedObservation obs, OmegaOutput output, int headIdx)
    {
        if (_requireCuda && output != OmegaOutput.Value && obs.ActionCount > CudaTcpBatchClient.MaxCudaActions)
            throw new InvalidOperationException($"CUDA actor cannot score {obs.ActionCount} actions.");
        if ((output == OmegaOutput.Value || obs.ActionCount <= CudaTcpBatchClient.MaxCudaActions) && _aggregateSingles &&
            TryGetOrStartCudaClient() is { } client)
        {
            try
            {
                var prediction = await client.EvaluateWithHeadAsync(obs, output, headIdx).ConfigureAwait(false);
                Interlocked.Increment(ref _cudaItems);
                RecordCudaSuccess();
                return prediction;
            }
            catch (Exception ex)
            {
                Interlocked.Increment(ref _faults);
                DisableFaultedCudaClient(client, ex);
                if (_requireCuda) throw;
            }
        }
        Interlocked.Increment(ref _simdItems);
        if (output != OmegaOutput.Value && obs.ActionCount > OmegaEncoder.MaxActions)
            Interlocked.Increment(ref _wideActionSimdItems);
        return _simdFast.Evaluate(obs, output, headIdx);
    }
    public async Task<OmegaPrediction[]> EvaluateBatchWithHeadAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output, int headIdx)
    {
        if (batch.Count == 0) return [];
        int normalizedHead = (output == OmegaOutput.Value || headIdx < 0 || _simdFast.PolicyHeadCount <= 1) ? -1 : headIdx;
        if (normalizedHead < 0) return await EvaluateBatchAsync(batch, output).ConfigureAwait(false);
        if (_allowCuda && output != OmegaOutput.Value && batch.Any(obs => obs.ActionCount > CudaTcpBatchClient.MaxCudaActions))
        {
            if (_requireCuda)
                throw new InvalidOperationException($"CUDA actor cannot score more than {CudaTcpBatchClient.MaxCudaActions} actions.");
            var predictions = new OmegaPrediction[batch.Count];
            var small = new List<EncodedObservation>();
            var smallIndices = new List<int>();
            var wideTasks = new List<(int Index, Task<OmegaPrediction> Task)>();
            for (int i = 0; i < batch.Count; i++)
            {
                bool forceSimd = output != OmegaOutput.Value && batch[i].ActionCount > CudaTcpBatchClient.MaxCudaActions;
                if (forceSimd)
                {
                    var wideObs = batch[i];
                    wideTasks.Add((i, Task.Run(() =>
                    {
                        var pred = _simdFast.Evaluate(wideObs, output, normalizedHead);
                        Interlocked.Increment(ref _simdItems);
                        if (output != OmegaOutput.Value && wideObs.ActionCount > OmegaEncoder.MaxActions)
                            Interlocked.Increment(ref _wideActionSimdItems);
                        return pred;
                    })));
                }
                else
                {
                    small.Add(batch[i]);
                    smallIndices.Add(i);
                }
            }
            Task<OmegaPrediction[]> smallTask = small.Count > 0
                ? EvaluateBatchWithHeadAsync(small, output, normalizedHead)
                : Task.FromResult(Array.Empty<OmegaPrediction>());
            var smallPredictions = await smallTask.ConfigureAwait(false);
            for (int i = 0; i < smallIndices.Count; i++)
                predictions[smallIndices[i]] = smallPredictions[i];
            foreach (var (idx, task) in wideTasks)
                predictions[idx] = await task.ConfigureAwait(false);
            return predictions;
        }
        if ((_aggregateSingles || batch.Count >= CudaBatchThreshold) && TryGetOrStartCudaClient() is { } client)
        {
            try
            {
                var predictions = await client.EvaluateBatchWithHeadAsync(batch, output, normalizedHead).ConfigureAwait(false);
                Interlocked.Add(ref _cudaItems, batch.Count);
                RecordCudaSuccess();
                return predictions;
            }
            catch (Exception ex)
            {
                Interlocked.Increment(ref _faults);
                DisableFaultedCudaClient(client, ex);
                if (_requireCuda) throw;
            }
        }
        Interlocked.Add(ref _simdItems, batch.Count);
        var simdResults = new OmegaPrediction[batch.Count];
        if (batch.Count >= 4)
            Parallel.For(0, batch.Count, i => simdResults[i] = _simdFast.Evaluate(batch[i], output, normalizedHead));
        else
            for (int i = 0; i < batch.Count; i++) simdResults[i] = _simdFast.Evaluate(batch[i], output, normalizedHead);
        return simdResults;
    }


    public string WeightFingerprint { get; }
    public string BackendName => _cudaClient != null
        ? $"Hybrid(CUDA-{(_requireCuda ? "FP32" : "FP16")}:{_port},graphs={_cudaGraphs} + {_simdFast.BackendName})"
        : (_allowCuda ? $"Hybrid(LazyCUDA,graphs={_cudaGraphs} + {_simdFast.BackendName})" : _simdFast.BackendName);

    private ManagedCudaInferencer(
        string scriptPath,
        string astBankPath,
        string ckptPath,
        bool allowCuda,
        NativeSimdInferencer simdFast,
        bool requireCuda = false,
        IReadOnlyList<int> zeroShotIndices = null,
        IReadOnlyList<string> opponentCheckpoints = null)
    {
        _scriptPath = scriptPath;
        _astBankPath = astBankPath;
        _ckptPath = ckptPath;
        _allowCuda = allowCuda;
        _requireCuda = requireCuda;
        _zeroShotIndices = zeroShotIndices;
        _opponentCheckpoints = opponentCheckpoints ?? [];
        _simdFast = simdFast;
        string policyBatch = Environment.GetEnvironmentVariable("OMEGA_POLICY_FIXED_BATCH");
        if (policyBatch != null && (!int.TryParse(policyBatch, out _fixedPolicyBatch) || _fixedPolicyBatch is < 0 or > 128))
            throw new ArgumentException("OMEGA_POLICY_FIXED_BATCH must be in [0,128].");
        string inferenceBatch = Environment.GetEnvironmentVariable("OMEGA_INFERENCE_FIXED_BATCH");
        if (inferenceBatch != null && (!int.TryParse(inferenceBatch, out _fixedInferenceBatch) || _fixedInferenceBatch is < 0 or > 128))
            throw new ArgumentException("OMEGA_INFERENCE_FIXED_BATCH must be in [0,128].");
        _maxPayloadBytes = 64L * 1024 * 1024;
        string byteSetting = Environment.GetEnvironmentVariable("OMEGA_CUDA_MAX_INFLIGHT_BYTES");
        if (allowCuda && byteSetting != null && (!long.TryParse(byteSetting, out _maxPayloadBytes) ||
            _maxPayloadBytes < CudaTcpBatchClient.ReservationPerRequest(simdFast.NumCards)))
            throw new ArgumentException("OMEGA_CUDA_MAX_INFLIGHT_BYTES must hold at least one complete request.");
        WeightFingerprint = OmegaEvidence.Fingerprint(new { native = simdFast.WeightFingerprint,
            checkpoint = OmegaResearchRun.HashFile(ckptPath), bank = OmegaResearchRun.HashFile(astBankPath),
            forward = OmegaResearchRun.HashFile(scriptPath), allowCuda, _aggregateSingles, _cudaGraphs,
            _fixedPolicyBatch, _fixedInferenceBatch, requireCuda, zeroShotIndices });
    }

    /// <summary>冷启动与运行期故障计数（拆分统计，避免重启成功后运行期持续故障陷入无限重启循环）。</summary>
    private int _cudaStartAttempts;
    private int _cudaRuntimeFaults;
    private int _cudaConsecutiveSuccesses;
    private const int CudaStartMaxAttempts = 3;
    private const int CudaSuccessResetThreshold = 50;

    private void RecordCudaSuccess()
    {
        if (Volatile.Read(ref _cudaRuntimeFaults) > 0 &&
            Interlocked.Increment(ref _cudaConsecutiveSuccesses) >= CudaSuccessResetThreshold)
        {
            Interlocked.Exchange(ref _cudaRuntimeFaults, 0);
            Interlocked.Exchange(ref _cudaConsecutiveSuccesses, 0);
        }
    }

    private CudaTcpBatchClient TryGetOrStartCudaClient()
    {
        if (!_allowCuda) return null;
        if (_cudaClient != null) return _cudaClient;
        lock (_daemonLock)
        {
            if (_cudaClient != null) return _cudaClient;
            if (_cudaStartFailed)
            {
                if (_requireCuda)
                    throw new InvalidOperationException("On-policy CUDA collector permanently faulted; refusing silent CPU fallback.");
                return null;
            }
            try
            {
                _port = PickFreePort();
                if (Environment.GetEnvironmentVariable("OMEGA_CUDA_SHM") != "0")
                    _sharedDirectory ??= Directory.CreateTempSubdirectory("omega-shm-").FullName;
                // 首次懒启动是「GPU 真的在用」的唯一证据；此前一条日志都没有，
                // 只能靠外部 nvidia-smi 猜，且在 Colab 上很难分辨是没启动还是启动后熔断。
                Console.Error.WriteLine($"[Omega] 启动 CUDA 守护进程：port={_port} ast={Path.GetFileName(_astBankPath)} ckpt={Path.GetFileName(_ckptPath)}");
                bool strictFp32 = Environment.GetEnvironmentVariable("OMEGA_STRICT_FP32_VERIFY") == "1";
                bool useFp16 = Environment.GetEnvironmentVariable("OMEGA_DAEMON_FP16") is string fp16Env
                    ? fp16Env != "0"
                    : !strictFp32;
                _daemon = Stage3SelfTest.StartDaemon(_scriptPath, _astBankPath, _ckptPath, _port, fp16: useFp16,
                    line => Console.Error.WriteLine($"[Omega-daemon] {line}"), _zeroShotIndices, _opponentCheckpoints,
                    _sharedDirectory, strictFp32: strictFp32);
                Console.Error.WriteLine($"[Omega] CUDA 守护进程已就绪：port={_port}");
                int maxBatch = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_CUDA_MAX_BATCH"), out int n)
                    ? Math.Clamp(n, 1, 128) : 128;
                double wait = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_CUDA_WAIT_US"), out int us)
                    ? Math.Clamp(us, 0, 2000) : 250;
                int pipes = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_CUDA_PIPELINES"), out int pCnt)
                    ? Math.Clamp(pCnt, 1, 8) : 2;
                _cudaClient = new CudaTcpBatchClient("127.0.0.1", _port, NumCards, maxBatch, wait,
                    maxPayloadBytes: _maxPayloadBytes, pipelines: pipes, sharedDirectory: _sharedDirectory, policyHeadCount: _simdFast.PolicyHeadCount);
                _cudaStartAttempts = 0;
                return _cudaClient;
            }
            catch (Exception ex)
            {
                if (_daemon != null)
                {
                    Stage3SelfTest.StopDaemon(_port, _daemon);
                    _daemon = null;
                }
                if (_requireCuda)
                {
                    throw new InvalidOperationException($"On-policy CUDA collector failed to start its frozen actor. {ex.Message}", ex);
                }
                // 冷启动可能因显存瞬时被占而失败；只在前几次尝试后放弃，
                // 否则一次抖动会让整场训练自对弈 / 演化静默退回 CPU。
                _cudaStartAttempts++;
                Console.Error.WriteLine($"[Omega] CUDA 守护进程启动失败（第 {_cudaStartAttempts}/{CudaStartMaxAttempts} 次）：{ex.Message}");
                if (_cudaStartAttempts >= CudaStartMaxAttempts)
                    _cudaStartFailed = true;
                return null;
            }
        }
    }

    private void DisableFaultedCudaClient(CudaTcpBatchClient faulted, Exception cause = null)
    {
        Process daemonToStop = null;
        int portToStop = 0;
        lock (_daemonLock)
        {
            if (!ReferenceEquals(_cudaClient, faulted)) return;
            Interlocked.Exchange(ref _cudaConsecutiveSuccesses, 0);
            int runtimeFaults = Interlocked.Increment(ref _cudaRuntimeFaults);
            bool permanent = runtimeFaults >= CudaStartMaxAttempts;
            // 允许瞬时超时/断连后最多重启 CudaStartMaxAttempts 次；连续故障则永久熔断回退 CPU，防止死循环重启
            Console.Error.WriteLine($"[Omega] CUDA 守护进程故障（第 {runtimeFaults}/{CudaStartMaxAttempts} 次，{(permanent ? "永久退回 " + _simdFast.BackendName : "下次调用将尝试重启")}）：{cause?.GetType().Name}: {cause?.Message}");
            if (permanent) _cudaStartFailed = true;
            _cudaClient = null;
            if (_daemon != null)
            {
                daemonToStop = _daemon;
                portToStop = _port;
                _daemon = null;
            }
        }
        // 262.md P2-3.4：在 _daemonLock 锁外释放客户端与停止守护进程，避免同步 Wait(500) 阻塞全并发线程
        try { faulted.Dispose(); } catch { }
        if (daemonToStop != null)
        {
            try { Stage3SelfTest.StopDaemon(portToStop, daemonToStop); } catch { }
        }
    }

    public OmegaPrediction Evaluate(in EncodedObservation obs)
        => EvaluateAsync(obs).GetAwaiter().GetResult();

    public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
        => EvaluateBatchAsync(batch).GetAwaiter().GetResult();

    /// <summary>
    /// 将对手牌库后验投影至可行总张数集合 [0, totalHiddenCap]（与 omega_core.py project_deck_posterior 一致）。
    /// </summary>
    internal static void ProjectDeckPosterior(float[] deckPosterior, float totalHiddenCap)
    {
        float cap = MathF.Max(0f, totalHiddenCap);
        float sum = 0f;
        for (int c = 0; c < deckPosterior.Length; c++)
        {
            if (deckPosterior[c] < 0f) deckPosterior[c] = 0f;
            sum += deckPosterior[c];
        }
        if (sum > cap && sum > 1e-20f)
        {
            float scale = cap / sum;
            for (int c = 0; c < deckPosterior.Length; c++)
                deckPosterior[c] *= scale;
        }
    }

    private long _cudaItems, _simdItems, _wideActionSimdItems, _faults;
    internal OmegaInferenceCounters Counters => new(Interlocked.Read(ref _cudaItems),
        Interlocked.Read(ref _simdItems), Interlocked.Read(ref _faults),
        _cudaClient?.InFlightLimit ?? 0, _cudaClient?.PeakInFlight ?? 0, _cudaClient?.ReservedPayloadByteLimit ?? 0,
        Interlocked.Read(ref _wideActionSimdItems));

    public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs) => EvaluateAsync(obs, OmegaOutput.Full);

    public async Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs, OmegaOutput output)
    {
        if (_requireCuda && output != OmegaOutput.Value && obs.ActionCount > CudaTcpBatchClient.MaxCudaActions)
            throw new InvalidOperationException($"CUDA actor cannot score {obs.ActionCount} actions.");
        if ((output == OmegaOutput.Value || obs.ActionCount <= CudaTcpBatchClient.MaxCudaActions) && _aggregateSingles &&
            TryGetOrStartCudaClient() is { } client)
        {
            try
            {
                var prediction = await client.EvaluateAsync(obs, output).ConfigureAwait(false);
                Interlocked.Increment(ref _cudaItems);
                RecordCudaSuccess();
                return prediction;
            }
            catch (Exception ex)
            {
                Interlocked.Increment(ref _faults);
                DisableFaultedCudaClient(client, ex);
                if (_requireCuda) throw;
            }
        }
        Interlocked.Increment(ref _simdItems);
        if (output != OmegaOutput.Value && obs.ActionCount > OmegaEncoder.MaxActions)
            Interlocked.Increment(ref _wideActionSimdItems);
        return _simdFast.Evaluate(obs, output);
    }

    public Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch) => EvaluateBatchAsync(batch, OmegaOutput.Full);

    public async Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output)
    {
        if (batch.Count == 0) return [];
        if (_allowCuda && output != OmegaOutput.Value && batch.Any(obs => obs.ActionCount > CudaTcpBatchClient.MaxCudaActions))
        {
            if (_requireCuda)
                throw new InvalidOperationException($"CUDA actor cannot score more than {CudaTcpBatchClient.MaxCudaActions} actions.");
            var predictions = new OmegaPrediction[batch.Count];
            var small = new List<EncodedObservation>();
            var smallIndices = new List<int>();
            var wideTasks = new List<(int Index, Task<OmegaPrediction> Task)>();
            for (int i = 0; i < batch.Count; i++)
            {
                bool forceSimd = output != OmegaOutput.Value && batch[i].ActionCount > CudaTcpBatchClient.MaxCudaActions;
                if (forceSimd)
                {
                    var wideObs = batch[i];
                    wideTasks.Add((i, Task.Run(() =>
                    {
                        var pred = _simdFast.Evaluate(wideObs, output);
                        Interlocked.Increment(ref _simdItems);
                        if (output != OmegaOutput.Value && wideObs.ActionCount > OmegaEncoder.MaxActions)
                            Interlocked.Increment(ref _wideActionSimdItems);
                        return pred;
                    })));
                }
                else
                {
                    small.Add(batch[i]);
                    smallIndices.Add(i);
                }
            }
            Task<OmegaPrediction[]> smallTask = small.Count > 0
                ? EvaluateBatchAsync(small, output)
                : Task.FromResult(Array.Empty<OmegaPrediction>());
            var smallPredictions = await smallTask.ConfigureAwait(false);
            for (int i = 0; i < smallIndices.Count; i++)
                predictions[smallIndices[i]] = smallPredictions[i];
            foreach (var (idx, task) in wideTasks)
                predictions[idx] = await task.ConfigureAwait(false);
            return predictions;
        }
        if ((_aggregateSingles || batch.Count >= CudaBatchThreshold) && TryGetOrStartCudaClient() is { } client)
        {
            try
            {
                var predictions = await client.EvaluateBatchAsync(batch, output).ConfigureAwait(false);
                Interlocked.Add(ref _cudaItems, batch.Count);
                RecordCudaSuccess();
                return predictions;
            }
            catch (Exception ex)
            {
                Interlocked.Increment(ref _faults);
                DisableFaultedCudaClient(client, ex);
                if (_requireCuda) throw;
            }
        }
        Interlocked.Add(ref _simdItems, batch.Count);
        return await _simdFast.EvaluateBatchAsync(batch, output).ConfigureAwait(false);
    }

    public void Dispose()
    {
        lock (_daemonLock)
        {
            _cudaClient?.Dispose();
            _cudaClient = null;
            if (_daemon != null)
            {
                Stage3SelfTest.StopDaemon(_port, _daemon);
                _daemon = null;
            }
        }
        if (_sharedDirectory != null)
        {
            try
            {
                foreach (string path in Directory.EnumerateFiles(_sharedDirectory, "*.ipc"))
                    File.Delete(path);
                Directory.Delete(_sharedDirectory);
            }
            catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
            _sharedDirectory = null;
        }
        _simdFast.Dispose();
    }

    public static IOmegaInferencer CreateBestAvailable(
        string repoRoot,
        string astBankPath,
        string ckptPath,
        string rnetPath,
        int numCards,
        bool preferCuda = true,
        OmegaEncoder encoder = null,
        CancellationToken cancellation = default)
    {
        var (effectiveCkpt, effectiveRnet, effectiveAst) = EnsurePoolCompatibleWeightsEx(repoRoot, astBankPath, ckptPath, rnetPath, numCards, encoder, cancellation);
        var simd = new NativeSimdInferencer(effectiveRnet);
        string envCuda = Environment.GetEnvironmentVariable("OMEGA_USE_CUDA");
        string scriptPath = Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py");
        // 必须用**适配后**的 AST 词表启动守护进程：旧卡池的 ast 文件卡数对不上，
        // Python 侧会在 c_cnt 校验处直接断连，进而触发熔断静默退回 CPU。
        bool canUseCuda = preferCuda
            && envCuda != "0"
            && !string.IsNullOrEmpty(effectiveCkpt) && File.Exists(effectiveCkpt)
            && !string.IsNullOrEmpty(effectiveAst) && File.Exists(effectiveAst)
            && File.Exists(scriptPath);
        return canUseCuda
            ? new ManagedCudaInferencer(scriptPath, effectiveAst, effectiveCkpt, allowCuda: true, simd)
            : simd;
    }

    internal static ManagedCudaInferencer CreateOnPolicy(
        string gameRoot, string astBank, string checkpoint, string rnet, IReadOnlyList<int> zeroShotIndices,
        IReadOnlyList<string> opponentCheckpoints = null)
    {
        var script = Path.Combine(Directory.GetParent(gameRoot)!.FullName, "tools", "reshadow_omega", "omega_core.py");
        foreach (string path in new[] { script, astBank, checkpoint })
            if (string.IsNullOrWhiteSpace(path) || !File.Exists(path))
                throw new FileNotFoundException("On-policy CUDA requires the actor checkpoint, its AST bank and inference script.", path);
        var simd = new NativeSimdInferencer(rnet, zeroShotIndices);
        ManagedCudaInferencer inferencer;
        try { inferencer = new ManagedCudaInferencer(script, astBank, checkpoint, true, simd, true, zeroShotIndices, opponentCheckpoints); }
        catch { simd.Dispose(); throw; }
        try
        {
            if (!inferencer._aggregateSingles)
                throw new InvalidOperationException("On-policy CUDA requires OMEGA_CUDA_AGGREGATE enabled.");
            inferencer.TryGetOrStartCudaClient();
            return inferencer;
        }
        catch { inferencer.Dispose(); throw; }
    }

    internal IOmegaInferencer UseOpponent(byte model, string weights)
    {
        if (model == 0 || model > _opponentCheckpoints.Count)
            throw new ArgumentOutOfRangeException(nameof(model));
        var fingerprint = OmegaEvidence.Fingerprint(new
        {
            daemon = WeightFingerprint,
            checkpoint = OmegaResearchRun.HashFile(_opponentCheckpoints[model - 1]),
            rnet = OmegaResearchRun.HashFile(weights),
        });
        return new SharedCudaOpponent(this, model, fingerprint);
    }

    private sealed class SharedCudaOpponent(ManagedCudaInferencer owner, byte model, string fingerprint) : IOmegaInferencer
    {
        public int NumCards => owner.NumCards;
        public string BackendName => $"CUDA-FP32/shared-model-{model}";
        public string WeightFingerprint => fingerprint;

        public OmegaPrediction Evaluate(in EncodedObservation obs) => EvaluateAsync(obs).GetAwaiter().GetResult();
        public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
            => EvaluateBatchAsync(batch).GetAwaiter().GetResult();
        public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs)
            => EvaluateAsync(obs, OmegaOutput.Full);
        public Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch)
            => EvaluateBatchAsync(batch, OmegaOutput.Full);
        public async Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs, OmegaOutput output)
        {
            if (obs.OverrideDeckPosterior != null)
                throw new NotSupportedException($"Shared CUDA opponent model-{model} does not support OverrideDeckPosterior.");
            var client = owner.TryGetOrStartCudaClient();
            if (client == null)
                throw new InvalidOperationException($"Shared CUDA opponent model-{model} unavailable (CUDA client disabled or failed).");
            if (output != OmegaOutput.Value && obs.ActionCount > CudaTcpBatchClient.MaxCudaActions)
                throw new ArgumentOutOfRangeException(nameof(obs), $"Shared CUDA opponent action width {obs.ActionCount} exceeds {CudaTcpBatchClient.MaxCudaActions}.");
            try
            {
                var prediction = await client.SubmitAsync(obs, output, model).ConfigureAwait(false);
                Interlocked.Increment(ref owner._cudaItems);
                owner.RecordCudaSuccess();
                return prediction;
            }
            catch (Exception ex)
            {
                Interlocked.Increment(ref owner._faults);
                owner.DisableFaultedCudaClient(client, ex);
                throw;
            }
        }
        public async Task<OmegaPrediction[]> EvaluateBatchAsync(IReadOnlyList<EncodedObservation> batch, OmegaOutput output)
        {
            if (batch.Count == 0) return [];
            if (batch.Any(obs => obs.OverrideDeckPosterior != null))
                throw new NotSupportedException($"Shared CUDA opponent model-{model} does not support OverrideDeckPosterior.");
            if (output != OmegaOutput.Value && batch.Any(obs => obs.ActionCount > CudaTcpBatchClient.MaxCudaActions))
                throw new ArgumentOutOfRangeException(nameof(batch), "Shared CUDA opponent action width exceeds the protocol limit.");
            var client = owner.TryGetOrStartCudaClient();
            if (client == null)
                throw new InvalidOperationException($"Shared CUDA opponent model-{model} unavailable.");
            try
            {
                var predictions = await client.SubmitBatchAsync(batch, output, model).ConfigureAwait(false);
                Interlocked.Add(ref owner._cudaItems, predictions.Length);
                owner.RecordCudaSuccess();
                return predictions;
            }
            catch (Exception ex)
            {
                Interlocked.Increment(ref owner._faults);
                owner.DisableFaultedCudaClient(client, ex);
                throw;
            }
        }
        public void Dispose() { }
    }

    public static (string CkptPath, string RnetPath, string AstBankPath) EnsurePoolCompatibleWeightsEx(
        string repoRoot,
        string astBankPath,
        string ckptPath,
        string rnetPath,
        int numCards,
        OmegaEncoder encoder = null,
        CancellationToken cancellation = default)
    {
        // 复用缓存的 .rnet 必须同时满足四条，缺一条就会用上过期/错维/错卡序的权重：
        //   ① 魔数与三个特征维度契约匹配（挡 28->30 这类扩维）；
        //   ② 卡数匹配；
        //   ③ 卡片顺序与当前卡池一致；
        //   ④ 不比源 .pt 旧（.pt 刚被重训过时，旧 .rnet 仍是上一版权重）。
        bool rnetMatches = false;
        if (File.Exists(rnetPath))
        {
            rnetMatches = IsValidCurrentRnet(rnetPath, numCards)
                && IsExactBaseCardOrder(ckptPath, rnetPath, encoder)
                && (!File.Exists(ckptPath)
                    || File.GetLastWriteTimeUtc(rnetPath) >= File.GetLastWriteTimeUtc(ckptPath));
        }
        if (rnetMatches)
            return (ckptPath, rnetPath, astBankPath);

        if (string.IsNullOrEmpty(ckptPath) || !File.Exists(ckptPath))
            throw new InvalidOperationException($"当前卡池共 {numCards} 张卡，与静态模型 {rnetPath} 不一致，且缺少基础 PyTorch 权重 {ckptPath} 无法执行零样本 AST 适配。");

        string workDir = !string.IsNullOrEmpty(astBankPath)
            ? Path.GetDirectoryName(Path.GetFullPath(astBankPath))!
            : Path.Combine(repoRoot, "game", ".omega-work");
        Directory.CreateDirectory(workDir);

        string poolSig = ComputePoolSignature(encoder, astBankPath, numCards);
        string adaptedAst = encoder != null
            ? Path.Combine(workDir, $"adapted_{poolSig}_ast.json")
            : (!string.IsNullOrEmpty(astBankPath) && File.Exists(astBankPath)
                ? astBankPath
                : Path.Combine(workDir, $"adapted_{poolSig}_ast.json"));
        if (encoder != null && !File.Exists(adaptedAst))
            encoder.SaveAstBankJson(adaptedAst);

        // 走到这里说明「静态权重与当前卡池不匹配」。若没有 encoder 可重建词表，
        // 而 astBankPath 仍指向旧卡池文件，它就和适配后的 .rnet 卡数对不上 ——
        // 拿它启动守护进程必然被 c_cnt 校验拒绝。此时宁可明确不带 AST（纯 SIMD），
        // 也不能给守护进程一份错卡数的词表。
        if (encoder == null)
        {
            bool astMatchesTarget = AdaptedAstMatchesCardCount(adaptedAst, numCards);
            if (!astMatchesTarget)
                adaptedAst = null;
        }

        string adaptedRnet = Path.Combine(workDir, $"adapted_{poolSig}.rnet");
        string adaptedCkpt = Path.Combine(workDir, $"adapted_{poolSig}.pt");
        DateTime srcTime = File.GetLastWriteTimeUtc(ckptPath);

        // 复用缓存必须同时满足：文件在、格式是当前 RNET 契约、且不比源 .pt 旧。
        // 只查存在性 + 时间戳是不够的 —— .omega-work 下可能残留旧魔数/旧特征维、
        // 或上一次被中断写了一半的 adapted_*.rnet，直接拿来 new NativeSimdInferencer
        // 会在任务最深处抛 InvalidDataException。
        bool adaptedUsable = File.Exists(adaptedRnet) && File.Exists(adaptedCkpt)
            && IsValidCurrentRnet(adaptedRnet, numCards)
            && File.GetLastWriteTimeUtc(adaptedRnet) >= srcTime;

        if (!adaptedUsable)
        {
            // 重导出必须有可用的 AST 词表：omega_core.py --mode adapt 需要它来确定目标卡池
            // 的卡数与卡序。当 encoder == null 且词表卡数不匹配时，adaptedAst 会是 null ——
            // 若直接把它塞进 ArgumentList，ProcessStartInfo.ArgumentList.Add(null)
            // 会当场抛 ArgumentNullException（不是 Python 报错，而是 C# 侧崩溃）。
            // 这里显式给出可诊断的失败，而不是把 null 传下去。
            if (adaptedAst == null || !File.Exists(adaptedAst))
                throw new InvalidOperationException(
                    $"跨卡池零样本适配需要目标卡池的 OmegaEncoder 或卡数匹配的 astBankPath（目标 {numCards} 张卡）。" +
                    $"当前 astBankPath=\"{astBankPath}\" 与目标卡池不匹配，且未提供 encoder，无法重建 AST 词表。");

            string scriptPath = Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py");
            Stage3SelfTest.RunPython([
                scriptPath,
                "--mode", "adapt",
                "--ast-bank", adaptedAst,
                "--ckpt", ckptPath,
                "--out-ckpt", adaptedCkpt,
                "--rnet", adaptedRnet
            ], cancellation);
        }
        // 适配后的 AST 词表必须一起返回：CUDA 守护进程按 ast-bank 决定 num_cards，
        // 沿用旧卡池的 ast 文件会让它在收到新卡池 c_cnt 时校验失败并立即断连（静默退回 CPU）。
        return (adaptedCkpt, adaptedRnet, adaptedAst);
    }

    /// <summary>兼容旧调用点：只取权重路径。</summary>
    public static (string CkptPath, string RnetPath) EnsurePoolCompatibleWeights(
        string repoRoot, string astBankPath, string ckptPath, string rnetPath, int numCards,
        OmegaEncoder encoder = null, CancellationToken cancellation = default)
    {
        var (ckpt, rnet, _) = EnsurePoolCompatibleWeightsEx(repoRoot, astBankPath, ckptPath, rnetPath, numCards, encoder, cancellation);
        return (ckpt, rnet);
    }

    /// <summary>
    /// 判断 .rnet 是否是「当前代码能正确读取」的格式：魔数必须是 RNETv211，
    /// 卡数必须匹配，且三个特征维度必须与编译期常量逐一相等。
    /// 只比卡数是不够的 —— 特征扩维后卡数不变，但后续所有张量都会字节错位。
    /// </summary>
    /// <param name="expectedNumCards">期望卡数；传 -1 表示只校验格式与特征维度契约，不比对卡数。</param>
    internal static bool IsValidCurrentRnet(string rnetPath, int expectedNumCards)
    {
        if (string.IsNullOrEmpty(rnetPath) || !File.Exists(rnetPath)) return false;
        try
        {
            using var fs = File.OpenRead(rnetPath);
            using var br = new BinaryReader(fs);
            if (fs.Length < 8 + 7 * 4) return false;
            string magic = new string(br.ReadChars(8));
            if (magic != "RNETv220" && magic != "RNETv221") return false;
            int cards = br.ReadInt32();
            br.ReadInt32();     // d_model
            br.ReadInt32();     // n_heads
            br.ReadInt32();     // n_layers
            int fDim = br.ReadInt32();
            int aDim = br.ReadInt32();
            int sDim = br.ReadInt32();
            return (expectedNumCards < 0 || cards == expectedNumCards)
                && fDim == OmegaEncoder.EntityFeatureDim
                && aDim == OmegaEncoder.ActionFeatureDim
                && sDim == NativeSimdInferencer.SlotFeatDim;
        }
        catch
        {
            return false;
        }
    }

    /// <summary>该 AST 词表文件里的卡片数是否等于目标卡数（不足或多余都算不匹配）。</summary>
    private static bool AdaptedAstMatchesCardCount(string astPath, int numCards)
    {
        if (string.IsNullOrEmpty(astPath) || !File.Exists(astPath)) return false;
        try
        {
            using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(astPath));
            return doc.RootElement.TryGetProperty("cards", out var cards)
                && cards.ValueKind == System.Text.Json.JsonValueKind.Array
                && cards.GetArrayLength() == numCards;
        }
        catch { return false; }
    }

    internal static bool IsExactBaseCardOrder(string ckptPath, string rnetPath, OmegaEncoder encoder)
    {
        if (encoder == null) return true;
        string dir = Path.GetDirectoryName(Path.GetFullPath(!string.IsNullOrEmpty(ckptPath) ? ckptPath : rnetPath))!;
        // 优先按 .pt 基名找配套词表：train_omega.py 是按 {ckpt_stem}_base_vocab.json 写出的。
        // 硬编码单一文件名会让权重改名（如 standard_omega.pt）后找不到配套词表，
        // 进而误判为「卡序不一致」而白跑一次跨域 adapt。
        string baseMeta = null;
        if (!string.IsNullOrEmpty(ckptPath))
            baseMeta = Path.Combine(dir, Path.GetFileNameWithoutExtension(ckptPath) + "_base_vocab.json");
        if (string.IsNullOrEmpty(baseMeta) || !File.Exists(baseMeta))
        {
            var stemMeta = Path.Combine(dir, "sv2_01_base_vocab.json");
            baseMeta = File.Exists(stemMeta) ? stemMeta : null;
        }
        if (baseMeta == null) return true;
        try
        {
            using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(baseMeta));
            if (!doc.RootElement.TryGetProperty("baseCardIds", out var arr) || arr.GetArrayLength() != encoder.NumCards)
                return false;
            int idx = 0;
            foreach (var el in arr.EnumerateArray())
                if (el.GetInt32() != encoder.IndexToCardId[idx++])
                    return false;
            return true;
        }
        catch
        {
            return false;
        }
    }

    internal static string ComputePoolSignature(OmegaEncoder encoder, string astBankPath, int numCards)
    {
        string raw = encoder != null
            ? string.Join(",", encoder.IndexToCardId)
            : $"{numCards}:{astBankPath}";
        byte[] hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(raw));
        return Convert.ToHexString(hash.AsSpan(0, 6)).ToLowerInvariant();
    }

    internal static int PickFreePort()
    {
        using var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        int port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        return port;
    }
}
