using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// V2 最高上限合体搜索器：Gumbel-IS-MCTS（Gumbel 根部 Sequential Halving + 多步共享观测历史树 + 敌方 1 回合响应展开）：
///   1. 根节点（Depth 0）：采用 Danihelka Gumbel Sequential Halving + Completed-Q，在小预算（N=8~32）下零浪费、严格单调策略改进；
///   2. 树内部（Depth 1..D）：沿根方共享观测历史树递归展开多步连招，随算力提升（N=32~256）持续突破 1 步搜索天花板；
///   3. 敌方回合展开：己方结束回合后，在信念决定化世界中用冻结网络展开敌方 1 回合贪心响应，精准识别敌方反杀与清场；
///   4. 严格战争迷雾隔离：始终传入由 OpponentDeckPosterior 构造的非空信念先验给 CloneDeterminized；
///   5. 完整保留 227 全部契约（换牌返回 EntityId、精确采样分布 old_logp、65+ 跨页记录、跨进程确定性 Seeds.Combine）。
/// </summary>
internal sealed class OmegaHistoryPilot : IAsyncTacticalAgent
{
    private readonly OmegaEncoder _encoder;
    private readonly IOmegaInferencer _inferencer;
    private readonly int _simulationBudget;
    private readonly int _playoutCapFullBudget;
    private readonly double _playoutCapFullProb;
    private readonly int _leafBatchSize;
    private readonly int _maxSearchDepth;
    private readonly int _maxSearchTurns;
    private readonly double _cPuct;
    private readonly double _virtualLoss;
    private readonly bool _sampleFromVisitDistribution;
    private readonly bool _useGumbelNoise;
    private readonly float _temperature;
    private readonly bool _enableEnemyResponse;
    private readonly bool _fastLeafEval;
    private readonly int _maxSearchMs;
    private readonly bool _useAutoregressiveChoice;
    private readonly double _particleNullFallbackProb;
    private readonly HashSet<int> _maskedZeroShotCardIds;
    private readonly OpponentRosterBelief.IncrementalFilter _particles;
    private readonly List<OnPolicyStepRecord> _onPolicyLog;
    private readonly List<TrajectoryStepRecord> _trajectorySink;
    private readonly GumbelSearchPilot _lethalVerifier;
    private readonly Queue<int[]> _queuedVerifiedChoices = new();
    private readonly bool _recordChoicePolicy;
    private readonly long _episodeId;
    private int _loggedDecisionCounter;
    private Random _evaluationRng;

    // 跨步同回合精确观测张量缓存（KV-Cache 式零损置换表）：
    // 仅以完整神经网络输入张量哈希 ComputePolicyObservationHash 为键，
    // 顺序改变若导致任何规则/状态/合法动作差异则哈希必不同、绝不误命中；
    // 换回合、换视角或换对局（BattleState 引用变化）时自动清空，且设 4096 硬上限防内存膨胀。
    private readonly Dictionary<ulong, (float Loss, float Draw, float Win)> _turnTransposition = new();
    private readonly Dictionary<ulong, float[]> _turnPolicyCache = new();
    private BattleState _cacheStateRef;
    private int _cacheViewer = -1;
    private int _cacheTurn = -1;
    // 回合内子树复用（Intra-Turn Tree Reuse）：走完本回合第 1 步后，把对应子节点直接提升为下一步根节点，
    // 零额外算力把回合内有效搜索深度翻 3~5 倍（解决连击/斩杀出牌顺序算不透的问题）。
    private HistoryNode _lastRootNode;
    private int _lastChosenActIdx = -1;
    private readonly bool _enableTreeReuse = Environment.GetEnvironmentVariable("OMEGA_DISABLE_TREE_REUSE") != "1";
    // 自适应 2 回合前瞻（OMEGA_TWO_TURN_MIN_TURN=5）：从指定回合起自动把 maxSearchTurns 从 1 扩到 2，
    // 让搜索树直接看见“本回合留牌/留必杀/留进化/融大造物 → 下回合反杀或斩杀”的跨回合收益。
    private readonly int _twoTurnMinTurn = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_TWO_TURN_MIN_TURN"), out int tmt)
        ? Math.Clamp(tmt, 0, 30) : 0;

    // 262.md P0-4：对齐 GumbelCVisit=12.0，防止 1-visit 单决定化噪声乘以 12.5 掀翻先验
    private const double GumbelCVisit = 12.0;
    private const double GumbelCScale = 0.50;

    private sealed class HistoryNode
    {
        public readonly string HistoryKey;
        public readonly int ActiveSeat;
        public readonly float[] Priors;
        public float[] RawLogits;
        public string[] ActionKeys;
        public int[] Visits;
        public double[] ValueSum;
        public int[] VirtualInFlight;
        public int[] Availability;
        private int[] _priorCount;
        private readonly Dictionary<string, int> _actionIndex;
        public int TotalVisits;
        public readonly float[] OpponentDeckPosterior;
        // 229.md P2-8：按 (父动作索引, 动作后公开可观察哈希) 定位子节点，避免把不同公开结果混并到同一子树
        public readonly Dictionary<(int ActIdx, ulong PostHash), HistoryNode> Children = new();

        private static (string[] Keys, float[] LogProbs) AggregateCanonicalLogProbs(string[] keys, float[] logits)
        {
            int count = keys == null || logits == null ? 0 : Math.Min(keys.Length, logits.Length);
            if (count == 0) return ([], []);
            float max = logits[0];
            for (int i = 1; i < count; i++)
                if (logits[i] > max) max = logits[i];
            double totalExp = 0.0;
            var uniqueKeys = new List<string>(count);
            var sumExpByKey = new List<double>(count);
            var keyToPos = new Dictionary<string, int>(count, StringComparer.Ordinal);
            for (int i = 0; i < count; i++)
            {
                double e = Math.Exp(logits[i] - max);
                totalExp += e;
                if (keyToPos.TryGetValue(keys[i], out int pos))
                    sumExpByKey[pos] += e;
                else
                {
                    keyToPos[keys[i]] = uniqueKeys.Count;
                    uniqueKeys.Add(keys[i]);
                    sumExpByKey.Add(e);
                }
            }
            double logTotal = Math.Log(Math.Max(totalExp, 1e-12));
            var logProbs = new float[uniqueKeys.Count];
            for (int i = 0; i < uniqueKeys.Count; i++)
                logProbs[i] = (float)(Math.Log(Math.Max(sumExpByKey[i], 1e-30)) - logTotal);
            return (uniqueKeys.ToArray(), logProbs);
        }

        public HistoryNode(string key, float[] priors, float[] rawLogits, string[] actionKeys, int activeSeat,
            float[] opponentDeckPosterior = null, bool dynamicActions = false)
        {
            HistoryKey = key;
            ActiveSeat = activeSeat;
            OpponentDeckPosterior = opponentDeckPosterior;
            Priors = priors;
            if (dynamicActions)
            {
                // 268.md P1-1：敌方暗手同名同费多张卡映射到同一规范键，按概率求和(logsumexp)去重避免先验加倍与访问分裂
                var (uKeys, uLogProbs) = AggregateCanonicalLogProbs(actionKeys, rawLogits);
                ActionKeys = uKeys;
                RawLogits = uLogProbs;
                int n = uKeys.Length;
                Visits = new int[n];
                ValueSum = new double[n];
                VirtualInFlight = new int[n];
                _actionIndex = new Dictionary<string, int>(n, StringComparer.Ordinal);
                Availability = new int[n];
                _priorCount = new int[n];
                for (int i = 0; i < n; i++)
                {
                    _actionIndex[uKeys[i]] = i;
                    _priorCount[i] = 1;
                }
            }
            else
            {
                RawLogits = rawLogits;
                ActionKeys = actionKeys;
                Visits = new int[priors.Length];
                ValueSum = new double[priors.Length];
                VirtualInFlight = new int[priors.Length];
            }
        }

        public bool NeedsActionPriors(IEnumerable<string> keys)
            => _actionIndex != null && keys.Any(key => !_actionIndex.ContainsKey(key));

        public void AddActionPriors(string[] keys, float[] logits)
        {
            if (_actionIndex == null || keys.Length == 0) return;
            var (uKeys, uLogProbs) = AggregateCanonicalLogProbs(keys, logits);
            int count = ActionKeys.Length;
            int size = count;
            foreach (var key in uKeys)
                if (_actionIndex.TryAdd(key, size)) size++;
            if (size > count)
            {
                Array.Resize(ref ActionKeys, size);
                Array.Resize(ref RawLogits, size);
                Array.Resize(ref Visits, size);
                Array.Resize(ref ValueSum, size);
                Array.Resize(ref VirtualInFlight, size);
                Array.Resize(ref Availability, size);
                Array.Resize(ref _priorCount, size);
            }

            for (int i = 0; i < uKeys.Length; i++)
            {
                int edge = _actionIndex[uKeys[i]];
                ActionKeys[edge] = uKeys[i];
                RawLogits[edge] += (uLogProbs[i] - RawLogits[edge]) / ++_priorCount[edge];
            }
        }
    }

    public int LastTranspositionHits { get; private set; }
    internal bool LastRootReused { get; private set; }
    public int LastBatchedWaves { get; private set; }
    public int LastSimulationsRun { get; private set; }
    public int LastSimulationsRequested { get; private set; }
    public int LastSimulationsSucceeded { get; private set; }
    public int LastDeepTruncations { get; private set; }
    public int LastMaxDepthReached { get; private set; }
    public int LastActionMatchFailures { get; private set; }
    public double LastEffectiveSimulationsPerSec { get; private set; }
    public float[] LastRootSamplingProbs { get; private set; } = Array.Empty<float>();
    public float[] LastRootSearchProbs { get; private set; } = Array.Empty<float>();
    internal float[] LastRootSearchLogits { get; private set; } = [];
    internal EncodedObservation[] LastRootPages { get; private set; } = [];
    public (float Loss, float Draw, float Win) LastSearchWdl { get; private set; }

    public OmegaHistoryPilot(
        OmegaEncoder encoder,
        IOmegaInferencer inferencer,
        int simulationBudget = 16,
        int leafBatchSize = 4,
        int maxSearchDepth = 3,
        double cPuct = 1.5,
        double virtualLoss = 1.0,
        bool sampleFromVisitDistribution = false,
        float temperature = 1.0f,
        List<OnPolicyStepRecord> onPolicyLog = null,
        long episodeId = 0,
        bool enableEnemyResponse = true,
        int maxSearchTurns = 0,
        OpponentRosterBelief opponentRoster = null,
        bool? useGumbelNoise = null,
        bool useAutoregressiveChoice = true,
        double particleNullFallbackProb = 0.2,
        HashSet<int> maskedZeroShotCardIds = null,
        CardPoolRuntime pool = null,
        int exactLethalNodeLimit = 512,
        List<TrajectoryStepRecord> trajectorySink = null,
        bool? fastLeafEval = null,
        int maxSearchMs = 0,
        bool recordChoicePolicy = false,
        int playoutCapFullBudget = 0,
        double playoutCapFullProb = 0.0)
    {
        _encoder = encoder;
        _inferencer = inferencer;
        _maskedZeroShotCardIds = maskedZeroShotCardIds;
        if (opponentRoster != null)
            _particles = new(opponentRoster, encoder.IndexToCardId);
        _simulationBudget = Math.Max(0, simulationBudget);
        _playoutCapFullBudget = Math.Max(0, playoutCapFullBudget);
        _playoutCapFullProb = Math.Clamp(playoutCapFullProb, 0.0, 1.0);
        // 263.md 5.2：低预算 (sims<=32) 收紧单树波宽上限为 3，避免同波次多 walker 撞在同一未展开子节点上
        int peakBudget = Math.Max(_simulationBudget, _playoutCapFullBudget);
        int effectiveLeafBatch = peakBudget is > 0 and <= 32 ? Math.Min(leafBatchSize, 3) : leafBatchSize;
        _leafBatchSize = Math.Clamp(effectiveLeafBatch, 1, 64);
        _maxSearchDepth = Math.Clamp(maxSearchDepth, 1, 36);
        _maxSearchTurns = Math.Clamp(maxSearchTurns, 0, 4);
        _cPuct = cPuct;
        _virtualLoss = virtualLoss;
        _sampleFromVisitDistribution = sampleFromVisitDistribution;
        _useGumbelNoise = useGumbelNoise ?? sampleFromVisitDistribution;
        _temperature = Math.Max(1e-3f, temperature);
        _onPolicyLog = onPolicyLog;
        _trajectorySink = trajectorySink;
        _recordChoicePolicy = recordChoicePolicy;
        _episodeId = episodeId;
        _enableEnemyResponse = enableEnemyResponse;
        _useAutoregressiveChoice = useAutoregressiveChoice;
        _particleNullFallbackProb = Math.Clamp(particleNullFallbackProb, 0.0, 1.0);
        // 267.md P0-2：为搜索态接入现成精确斩杀验证器（零重复开发，消除漏斩）
        if (pool != null && _simulationBudget > 0 && exactLethalNodeLimit > 0)
        {
            _lethalVerifier = new GumbelSearchPilot(pool, encoder, inferencer, ownDeck: null,
                simulationBudget: _simulationBudget, enableExactLethalVerifier: true,
                maskedZeroShotCardIds: maskedZeroShotCardIds, exactLethalNodeLimit: exactLethalNodeLimit);
        }
        // 261.md 4.1：按预算分档控制叶尾展开——高预算多回合搜索/重分析 (N>=64, turns>=1) 默认快叶直读价值头，低预算 (N<=32) 保留 258 轻量尾补全；
        // 也允许调用方（如单线程 CPU 游戏客户端）显式开启 fastLeafEval 避免叶尾展开卡顿。
        string fastLeafEnv = Environment.GetEnvironmentVariable("OMEGA_FAST_LEAF_EVAL");
        _fastLeafEval = fastLeafEval ?? (fastLeafEnv == "1" || (fastLeafEnv != "0" && _simulationBudget >= 64 && _maxSearchTurns >= 1));
        _maxSearchMs = Math.Max(0, maxSearchMs);
        if (_onPolicyLog != null && _simulationBudget > 0)
            throw new InvalidOperationException("On-policy PPO logging requires simulationBudget=0; route search-improved policies to distillation.");
    }

    /// <summary>返回要换掉的手牌 EntityId（与 GumbelSearchPilot 及对局执行器严格一致）。</summary>
    internal bool UsesSampledPolicy => _simulationBudget == 0 && _sampleFromVisitDistribution;

    internal void InitializeMatchSampling(int seed)
    {
        if (UsesSampledPolicy || _recordChoicePolicy)
            _evaluationRng = new Random(seed);
    }

    public int[] Mulligan(BattleState state, int player)
        => SampleMulligan(state, player, _evaluationRng?.Next(), null);

    public int[] AnswerPendingChoice(MatchRunner runner, PendingChoice prompt, PublicHandTracker handTracker = null)
    {
        return ChoosePending(runner, prompt, handTracker, _evaluationRng?.Next());
    }

    internal int[] SampleMulligan(BattleState state, int player, int? seed, PublicHandTracker tracker)
        => SampleMulliganAsync(state, player, seed, tracker).GetAwaiter().GetResult();

    internal async Task<int[]> SampleMulliganAsync(BattleState state, int player, int? seed, PublicHandTracker tracker,
        List<OnPolicyStepRecord> log = null)
    {
        var obs = _encoder.EncodeMulligan(state, player, _maskedZeroShotCardIds);
        // 267.md P1-1：在线采集仅需 logits 与 WinScore，改用 OmegaOutput.PolicyValue 砍掉 10x-18x 载荷
        var pred = await _inferencer.EvaluateAsync(obs, seed.HasValue && _onPolicyLog != null
            ? OmegaOutput.PolicyValue : OmegaOutput.Policy).ConfigureAwait(false);
        var hand = state.Players[player].Hand;
        var selected = new List<int>();
        var order = new byte[obs.ActionCount];
        var actionLogp = new float[obs.ActionCount];
        var rng = seed.HasValue ? new Random(seed.Value) : null;
        double logp = 0;
        for (int i = 0; i + 1 < obs.ActionCount; i += 2)
        {
            var decision = i == 0 || !_useAutoregressiveChoice
                ? obs : WithSelectionPrefix(obs, order, i / 2, obs.ActionCount / 2);
            var policy = decision == obs ? pred : await _inferencer.EvaluateAsync(decision, OmegaOutput.Policy).ConfigureAwait(false);
            int[] allowed = [i, i + 1];
            var pick = SelectFromLogits(policy.PolicyLogits, allowed, rng, _temperature);
            if (_recordChoicePolicy && seed.HasValue && _trajectorySink != null)
            {
                RecordPhaseDecision(state, player, decision, phase: 1, turnNumber: 0,
                    allowed, policy.PolicyLogits, pick.Action);
            }
            order[pick.Action] = (byte)(i / 2 + 1);
            actionLogp[pick.Action] = (float)pick.Logp;
            logp += pick.Logp;
            if (pick.Action == i + 1) selected.Add(hand[i / 2].EntityId);
        }
        OmegaActionAudit.Record("mulligan", hand.Count * 2, hand.Count * 2, obs.ActionCount);
        if (seed.HasValue && obs.ActionCount > 0)
            LogDecision(state, player, tracker, obs, 1, Array.FindIndex(order, rank => rank == 1), logp,
                pred.WinScore, order, actionLogp: actionLogp, log: log);
        if (_trajectorySink != null && obs.ActionCount > 0 && (!_recordChoicePolicy || !seed.HasValue))
            RecordUnsearchedPhaseTrajectoryStep(state, player, obs, phaseFlag: 1, turnNumber: 0);
        return selected.ToArray();
    }

    internal int[] ChoosePending(MatchRunner runner, PendingChoice prompt, PublicHandTracker tracker, int? seed)
        => ChoosePendingAsync(runner, prompt, tracker, seed).GetAwaiter().GetResult();

    internal async Task<int[]> ChoosePendingAsync(MatchRunner runner, PendingChoice prompt, PublicHandTracker tracker, int? seed,
        bool recordTrajectory = true)
    {
        var candidates = prompt.Candidates.Distinct().ToArray();
        int maximum = Math.Min(prompt.MaxSelect, candidates.Length);
        if (maximum == 0) return [];
        if (_onPolicyLog == null && _queuedVerifiedChoices.Count > 0)
        {
            var queued = _queuedVerifiedChoices.Dequeue();
            if (queued.Length >= prompt.MinSelect && queued.Length <= maximum && queued.All(c => candidates.Contains(c)))
            {
                if (_recordChoicePolicy && recordTrajectory && _trajectorySink != null
                    && prompt.MinSelect == 1 && maximum == 1 && candidates.Length > 1)
                {
                    var decision = _encoder.EncodePendingChoice(runner, prompt, candidates, _maskedZeroShotCardIds, tracker, fullActionSet: true);
                    int chosen = Array.IndexOf(candidates, queued[0]);
                    RecordPhaseDecision(runner.State, prompt.PlayerId, decision, phase: 2, runner.State.TurnNumber,
                        Enumerable.Range(0, candidates.Length).ToArray(), logits: null, chosen);
                }
                return queued;
            }
            _queuedVerifiedChoices.Clear();
        }
        // The VM executes mode branches in mode-number order regardless of submission order.
        if (prompt.Kind == ChoiceKind.SelectMode && prompt.MinSelect == candidates.Length && prompt.MinSelect == maximum)
            return candidates;
        if (prompt.MinSelect > maximum || maximum >= byte.MaxValue)
            throw new InvalidDataException($"Unsupported selection bounds {prompt.MinSelect}..{maximum}.");
        var obs = _encoder.EncodePendingChoice(runner, prompt, candidates, _maskedZeroShotCardIds, tracker, fullActionSet: true);
        if (_useAutoregressiveChoice && prompt.MinSelect < maximum)
            obs = AppendStopAction(obs);
        // 267.md P1-1：在线采集仅需 logits 与 WinScore，改用 OmegaOutput.PolicyValue
        var pred = await _inferencer.EvaluateAsync(obs, seed.HasValue && _onPolicyLog != null
            ? OmegaOutput.PolicyValue : OmegaOutput.Policy).ConfigureAwait(false);
        var order = new byte[obs.ActionCount];
        var actionLogp = new float[obs.ActionCount];
        var remaining = Enumerable.Range(0, candidates.Length).ToList();
        var selected = new List<int>(maximum);
        var rng = seed.HasValue ? new Random(seed.Value) : null;
        double logp = 0;
        // 267.md P0-1：修复非自回归分支强制选满 MaxSelect 的 BUG（保留 262 P0-4 对 Stage 4/5 关自回归防 OOD）
        int targetCount;
        if (_useAutoregressiveChoice)
        {
            targetCount = maximum;
        }
        else if (prompt.MinSelect < maximum)
        {
            if (prompt.Kind == ChoiceKind.SelectTarget)
            {
                float[] probs = SoftmaxLogits(pred.PolicyLogits, candidates.Length, 1.0f);
                float threshold = 0.85f / Math.Max(1, candidates.Length);
                int above = 0;
                for (int ci = 0; ci < candidates.Length; ci++)
                    if (probs[ci] >= threshold) above++;
                targetCount = Math.Clamp(above, prompt.MinSelect, maximum);
            }
            else
            {
                targetCount = prompt.MinSelect;
            }
        }
        else
        {
            targetCount = maximum;
        }
        while (selected.Count < targetCount)
        {
            bool mayStop = _useAutoregressiveChoice && prompt.MinSelect < maximum && selected.Count >= prompt.MinSelect;
            if (mayStop) remaining.Add(candidates.Length);
            var decision = selected.Count == 0 || !_useAutoregressiveChoice
                ? obs : WithSelectionPrefix(obs, order, selected.Count, maximum);
            var policy = decision == obs ? pred : await _inferencer.EvaluateAsync(decision, OmegaOutput.Policy).ConfigureAwait(false);
            var pick = SelectFromLogits(policy.PolicyLogits, remaining, rng, _temperature);
            if (_recordChoicePolicy && seed.HasValue && recordTrajectory && _trajectorySink != null && remaining.Count > 1)
            {
                RecordPhaseDecision(runner.State, prompt.PlayerId, decision, phase: 2, runner.State.TurnNumber,
                    remaining, policy.PolicyLogits, pick.Action);
            }
            if (mayStop) remaining.RemoveAt(remaining.Count - 1);
            order[pick.Action] = (byte)(selected.Count + 1);
            actionLogp[pick.Action] = (float)pick.Logp;
            logp += pick.Logp;
            if (pick.Action == candidates.Length) break;
            selected.Add(candidates[pick.Action]);
            remaining.Remove(pick.Action);
        }
        OmegaActionAudit.Record("pending", candidates.Length, candidates.Length, candidates.Length);
        if (seed.HasValue && obs.ActionCount > 1)
            LogDecision(runner.State, prompt.PlayerId, tracker, obs, 2,
                Array.FindIndex(order, rank => rank == 1), logp, pred.WinScore, order, prompt.MinSelect, maximum,
                midAbilityPending: runner.PreAction == null, actionLogp: actionLogp);
        if (recordTrajectory && _trajectorySink != null && obs.ActionCount > 1 && (!_recordChoicePolicy || !seed.HasValue))
            RecordUnsearchedPhaseTrajectoryStep(runner.State, prompt.PlayerId, obs, phaseFlag: 2, turnNumber: runner.State.TurnNumber);
        return selected.ToArray();
    }

    internal static EncodedObservation WithSelectionPrefix(EncodedObservation observation, byte[] order, int selected, int capacity)
    {
        var features = (float[])observation.ActionFeatures.Clone();
        for (int i = 0; i < observation.ActionCount; i++)
        {
            int offset = i * OmegaEncoder.ActionFeatureDim;
            features[offset + 8] = order[i] / (float)capacity;
            features[offset + 9] = selected / (float)capacity;
        }
        return observation with { ActionFeatures = features };
    }

    private static EncodedObservation AppendStopAction(EncodedObservation obs)
    {
        int count = obs.ActionCount + 1;
        int width = Math.Max(count, OmegaEncoder.MaxActions);
        var result = obs with
        {
            ActionCount = count,
            ActionKinds = new byte[width], ActionSrcTokens = new byte[width], ActionDstTokens = new byte[width],
            ActionFeatures = new float[width * OmegaEncoder.ActionFeatureDim], LegalActionMask = new bool[width],
        };
        Array.Copy(obs.ActionKinds, result.ActionKinds, obs.ActionCount);
        Array.Copy(obs.ActionSrcTokens, result.ActionSrcTokens, obs.ActionCount);
        Array.Copy(obs.ActionDstTokens, result.ActionDstTokens, obs.ActionCount);
        Array.Copy(obs.ActionFeatures, result.ActionFeatures, obs.ActionCount * OmegaEncoder.ActionFeatureDim);
        Array.Fill(result.LegalActionMask, true, 0, count);
        result.ActionKinds[count - 1] = OmegaEncoder.KindStopChoice;
        return result;
    }

    internal static (int Action, double Logp) SelectFromLogits(float[] logits, IReadOnlyList<int> candidates,
        Random rng, float temperature)
    {
        int best = candidates[0];
        foreach (int i in candidates)
        {
            if (!float.IsFinite(logits[i])) throw new InvalidDataException("Non-finite behavior logits.");
            if (logits[i] > logits[best]) best = i;
        }
        if (rng == null) return (best, 0);
        double max = logits[best];
        double sum = 0;
        foreach (int i in candidates) sum += Math.Exp((logits[i] - max) / temperature);
        double draw = rng.NextDouble() * sum;
        foreach (int i in candidates)
        {
            double scaled = (logits[i] - max) / temperature;
            draw -= Math.Exp(scaled);
            if (draw < 0) return (i, scaled - Math.Log(sum));
        }
        return (best, -Math.Log(sum)); // Double rounding at the endpoint.
    }

    public int ChooseActionIndex(MatchRunner runner, IReadOnlyList<PlayerAction> legalActions, int stepSeed, PublicHandTracker handTracker = null)
        => ChooseActionIndexAsync(runner, legalActions, stepSeed, handTracker).GetAwaiter().GetResult();

    public async Task<int> ChooseActionIndexAsync(
        MatchRunner runner,
        IReadOnlyList<PlayerAction> legalActions,
        int stepSeed,
        PublicHandTracker handTracker = null)
    {
        LastTranspositionHits = 0;
        LastRootReused = false;
        LastBatchedWaves = 0;
        LastSimulationsRun = 0;
        LastSimulationsRequested = 0;
        LastSimulationsSucceeded = 0;
        LastDeepTruncations = 0;
        LastMaxDepthReached = 0;
        LastActionMatchFailures = 0;
        LastEffectiveSimulationsPerSec = 0.0;
        LastRootSearchProbs = [];
        LastRootSearchLogits = [];
        LastRootPages = [];
        LastSearchWdl = (0f, 1f, 0f);
        var searchWatch = Stopwatch.StartNew();

        if (legalActions == null || legalActions.Count == 0)
        {
            LastRootSamplingProbs = Array.Empty<float>();
            return 0;
        }
        if (legalActions.Count == 1)
        {
            LastRootSamplingProbs = new[] { 1f };
            return 0;
        }

        _queuedVerifiedChoices.Clear();
        int viewer = runner.ActivePlayer;
        var paginated = _encoder.EncodeMainPhasePaginated(runner, legalActions, viewer, handTracker, _maskedZeroShotCardIds, includeCanonicalKeys: _simulationBudget > 0);
        // 267.md P1-1：在线采集 (_simulationBudget == 0 && _onPolicyLog != null) 改用 OmegaOutput.PolicyValue，砍掉 10x-18x 通信与 GPU scatter
        var rootOutput = _simulationBudget > 0
            ? OmegaOutput.Full
            : (_onPolicyLog != null ? OmegaOutput.PolicyValue : OmegaOutput.Policy);
        var rootEval = await OmegaActionAudit.EvaluatePaginatedAsync(_inferencer, paginated, rootOutput).ConfigureAwait(false);

        LastRootPages = paginated.Pages;
        LastRootSearchLogits = rootEval.RawLogits;
        float[] baseProbs = rootEval.PolicyProbs;
        LastSearchWdl = (rootEval.LossProb, rootEval.DrawProb, rootEval.WinProb);
        int gumbelWinner = -1;
        bool pcrActive = _simulationBudget > 0 && _playoutCapFullBudget > _simulationBudget && _playoutCapFullProb > 0.0;
        bool isFullSearch = !pcrActive || new Random(Seeds.Combine(stepSeed, 9137)).NextDouble() < _playoutCapFullProb;
        int stepBudget = (pcrActive && isFullSearch) ? _playoutCapFullBudget : _simulationBudget;
        int stepLeafBatch = stepBudget is > 0 and <= 32 ? Math.Min(_leafBatchSize, 3) : _leafBatchSize;

        if (stepBudget > 0 && !runner.IsWaitingForInput)
        {
            var beliefPrior = BuildBeliefDeckPrior(rootEval.OpponentDeckPosterior, runner.State, viewer);
            string opponentClan = runner.State.Players[1 - viewer].Leader?.Def?.Clan.Name;
            var slotBeliefs = GumbelSearchPilot.BuildSlotBeliefs(_encoder, rootEval.OpponentDeckPosterior,
                rootEval.HiddenSlotTopCardScores, rootEval.HiddenSlotTopCardIdx, handTracker, runner.State,
                viewer, opponentClan);
            var sampleWorld = await CreateParticleSamplerAsync(runner.State, viewer, handTracker, rootEval.OpponentDeckPosterior).ConfigureAwait(false);
            if (_lethalVerifier != null)
            {
                int lethalWallMs = _maxSearchMs > 0 ? Math.Max(250, _maxSearchMs / 3) : 0;
                var (exactWinIdx, winChoices) = await _lethalVerifier.TryFindExactEngineTerminalWinAsync(
                    runner, legalActions, rootEval.RawLogits, viewer, stepSeed, beliefPrior, slotBeliefs, sampleWorld,
                    maxWallMs: lethalWallMs).ConfigureAwait(false);
                if (exactWinIdx >= 0 && exactWinIdx < legalActions.Count)
                {
                    foreach (var ch in winChoices) _queuedVerifiedChoices.Enqueue(ch);
                    var winProbs = new float[legalActions.Count];
                    var winLogits = new float[legalActions.Count];
                    Array.Fill(winLogits, -10f);
                    winProbs[exactWinIdx] = 1f;
                    winLogits[exactWinIdx] = 10f;
                    LastRootSearchProbs = winProbs;
                    LastRootSearchLogits = winLogits;
                    LastRootSamplingProbs = winProbs;
                    LastSearchWdl = (0f, 0f, 1f);
                    LastSimulationsRun = _simulationBudget;
                    LastSimulationsRequested = _simulationBudget;
                    LastSimulationsSucceeded = _simulationBudget;
                    RecordSearchTrajectoryStep(runner.State, viewer, handTracker, paginated.Pages, winProbs, LabelSource.SampledLethal);
                    return exactWinIdx;
                }
            }
            // 训练自博弈根节点 Dirichlet 探索噪声 + 最低先验保底：
            // 仅作用于 rootNode.Priors（驱动 PUCT 试探被教师压成 0.1% 的冷门长线动作如拍引擎护符），
            // 绝不污染 rootNode.RawLogits（确保 Completed-Q 蒸馏目标纯净），且评估/实战（_useGumbelNoise=false）完全不触发。
            float[] rootPriors = rootEval.PolicyProbs;
            if (_useGumbelNoise && isFullSearch && rootPriors.Length > 1)
            {
                double eps = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_ROOT_DIRICHLET_EPS"),
                    System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double envEps)
                    ? Math.Clamp(envEps, 0.0, 0.5) : 0.20;
                if (eps > 1e-6)
                {
                    double alpha = double.TryParse(Environment.GetEnvironmentVariable("OMEGA_ROOT_DIRICHLET_ALPHA"),
                        System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out double envAlpha)
                        ? Math.Clamp(envAlpha, 0.05, 2.0) : 0.35;
                    rootPriors = MixDirichletNoise(rootPriors, eps, alpha, Seeds.Combine(stepSeed, 7919));
                }
            }
            int curTurnNum = runner.State.PlayerTurnNumber(viewer);
            bool sameTurnContext = ReferenceEquals(_cacheStateRef, runner.State) && _cacheViewer == viewer && _cacheTurn == curTurnNum;
            if (!sameTurnContext || _turnTransposition.Count > 4096 || _turnPolicyCache.Count > 2048)
            {
                _turnTransposition.Clear();
                _turnPolicyCache.Clear();
                _lastRootNode = null;
                _lastChosenActIdx = -1;
                _cacheStateRef = runner.State;
                _cacheViewer = viewer;
                _cacheTurn = curTurnNum;
            }
            HistoryNode rootNode = null;
            if (_enableTreeReuse && sameTurnContext && _lastRootNode != null && _lastChosenActIdx >= 0)
            {
                ulong curRootHash = ComputeFastViewerNodeHash(runner.State, viewer);
                if (_lastRootNode.Children.TryGetValue((_lastChosenActIdx, curRootHash), out var reused)
                    && reused.ActiveSeat == viewer
                    && reused.Priors.Length == rootPriors.Length
                    && reused.ActionKeys.Length == paginated.CanonicalKeys.Length)
                {
                    bool keysMatch = true;
                    for (int ki = 0; ki < paginated.CanonicalKeys.Length; ki++)
                    {
                        if (!string.Equals(reused.ActionKeys[ki], paginated.CanonicalKeys[ki], StringComparison.Ordinal))
                        {
                            keysMatch = false;
                            break;
                        }
                    }
                    if (keysMatch)
                    {
                        Array.Copy(rootPriors, reused.Priors, rootPriors.Length);
                        reused.RawLogits = rootEval.RawLogits;
                        Array.Clear(reused.VirtualInFlight);
                        rootNode = reused;
                        LastRootReused = true;
                    }
                }
            }
            rootNode ??= new HistoryNode("ROOT", rootPriors, rootEval.RawLogits, paginated.CanonicalKeys, viewer);
            var transposition = _turnTransposition;
            var rootWdlSums = new (double Loss, double Draw, double Win)[legalActions.Count];

            // 231.md 维度3 修复：标准 Gumbel(0,1) 噪声采样（确定性绑定 stepSeed），实现真正的 Gumbel Sequential Halving
            var gumbelNoise = new double[legalActions.Count];
            if (_useGumbelNoise)
            {
                var gRng = new Random(Seeds.Combine(stepSeed, 4099));
                for (int i = 0; i < legalActions.Count; i++)
                {
                    double u = Math.Clamp(gRng.NextDouble(), 1e-7, 1.0 - 1e-7);
                    gumbelNoise[i] = -Math.Log(-Math.Log(u));
                }
            }

            // 放宽根节点候选宽度：Sequential Halving 总模拟次数由 _simulationBudget 硬锁定，放宽 maxM 几乎零额外算力，
            // 却能让排在第 3~8 名的正确出牌顺序（如先铺小怪再吃群体 Buff）真正进入搜索树比较。
            // N=16/20 -> maxM=8 (8->4->2 折半), N>=32 -> 8..12；也支持 OMEGA_ROOT_MAX_M 显式覆盖。
            int defaultMaxM = stepBudget >= 4
                ? (stepBudget <= 28
                    ? Math.Clamp(stepBudget / 2, 2, 8)
                    : Math.Clamp(stepBudget / 3, 8, 12))
                : Math.Max(1, stepBudget);
            if (int.TryParse(Environment.GetEnvironmentVariable("OMEGA_ROOT_MAX_M"), out int envMaxM) && envMaxM >= 2)
                defaultMaxM = Math.Clamp(envMaxM, 2, 16);
            int maxM = Math.Min(legalActions.Count, defaultMaxM);
            var activeCandidates = Enumerable.Range(0, legalActions.Count)
                .OrderByDescending(i => gumbelNoise[i] + rootEval.RawLogits[i])
                .Take(maxM)
                .ToList();

            // Phase 0：禁用旧版按动作类型硬加探索槽（OMEGA_EXPLORE_SLOTS），保持纯策略/搜索分布干净无定向动作偏置。

            int rounds = Math.Max(1, (int)Math.Ceiling(Math.Log2(Math.Max(2, activeCandidates.Count))));
            int simsDone = 0;

            for (int r = 0; r < rounds && simsDone < stepBudget && activeCandidates.Count > 0; r++)
            {
                if (_maxSearchMs > 0 && searchWatch.ElapsedMilliseconds >= _maxSearchMs) break;
                int remBudget = stepBudget - simsDone;
                int visitsPerCand = Math.Max(1, remBudget / Math.Max(1, (rounds - r) * activeCandidates.Count));
                var roundBatch = new List<int>(activeCandidates.Count * visitsPerCand);
                for (int v = 0; v < visitsPerCand && roundBatch.Count < remBudget; v++)
                    for (int ci = 0; ci < activeCandidates.Count && roundBatch.Count < remBudget; ci++)
                        roundBatch.Add(activeCandidates[ci]);
                // 每轮按 stepLeafBatch 切片批量评估
                for (int offset = 0; offset < roundBatch.Count && simsDone < stepBudget; offset += stepLeafBatch)
                {
                    if (_maxSearchMs > 0 && searchWatch.ElapsedMilliseconds >= _maxSearchMs) break;
                    int waveSize = Math.Min(stepLeafBatch, Math.Min(roundBatch.Count - offset, stepBudget - simsDone));
                    var pendingLeaves = new List<(List<(HistoryNode Node, int ActIdx)> Path, List<(HistoryNode Node, int Action)> AvailabilityUpdates, HistoryNode ExpandParent, int ExpandActIdx, ulong ExpandPostHash, string ExpandKey, EncodedObservation[] LeafPages, int LeafActivePlayer, string[] LeafActionKeys, (float Loss, float Draw, float Win)? ImmediateWdl, EncodedObservation EvalStateObs, int EvalStateActive)>(waveSize);

                    var ownTails = new List<(int Leaf, MatchRunner Runner, PublicHandTracker Tracker)>();
                    var enemyTails = new List<(int Leaf, MatchRunner Runner, PublicHandTracker Tracker)>();

                    // 261.md 4.1 修复：波次内锁步前沿批处理，合并所有 PendingChoice 与敌方 NeedsActionPriors 为单次 EvaluateBatchAsync
                    int rootViewerTurnsStarted = runner.State.Players[viewer].OwnTurnsStarted;
                    int effectiveMaxTurns = (_maxSearchTurns == 1 && _twoTurnMinTurn > 0 && curTurnNum >= _twoTurnMinTurn)
                        ? 2 : _maxSearchTurns;
                    bool AtTurnHorizon(MatchRunner sim) => effectiveMaxTurns > 0 && sim.ActivePlayer == viewer
                        && sim.State.Players[viewer].OwnTurnsStarted - rootViewerTurnsStarted >= effectiveMaxTurns;
                    int depthLimit = effectiveMaxTurns >= 2
                        ? Math.Max(48, _maxSearchDepth)
                        : (effectiveMaxTurns > 0 ? Math.Max(32, _maxSearchDepth) : _maxSearchDepth);

                    var walkers = new List<(int RootActIdx, MatchRunner SimRunner, PublicHandTracker SimTracker, List<(HistoryNode Node, int ActIdx)> Path, List<(HistoryNode Node, int Action)> AvailabilityUpdates, HistoryNode CurNode, int Depth, bool SimFailed, bool Done, bool NeedsOwnTail, bool NeedsEnemyTail, (float Loss, float Draw, float Win)? ImmediateWdl, EncodedObservation[] LeafPages, int LeafActive, string[] LeafKeys, HistoryNode ExpandParent, int ExpandActIdx, ulong ExpandPostHash, string ExpandKey)>(waveSize);
                    for (int w = 0; w < waveSize; w++)
                    {
                        LastSimulationsRequested++;
                        int rootActIdx = roundBatch[offset + w];
                        int sampleSlot = (offset + w) / Math.Max(1, activeCandidates.Count);
                        int worldSeed = Seeds.Combine(stepSeed, (r * 997) + sampleSlot * 31 + 7);
                        try
                        {
                            var detState = GumbelSearchPilot.CloneSearchWorld(runner.State, viewer, worldSeed, beliefPrior, slotBeliefs, sampleWorld);
                            var simRunner = MatchRunner.AttachPlaying(detState, runner);
                            var simTracker = handTracker?.CloneForRollout();
                            walkers.Add((rootActIdx, simRunner, simTracker,
                                new List<(HistoryNode, int)>(_maxSearchDepth), new List<(HistoryNode, int)>(),
                                rootNode, 0, false, false, false, false, null, null, viewer, null, null, -1, 0UL, null));
                        }
                        catch
                        {
                            // Failed clone: nothing to roll back.
                        }
                    }

                    for (int stepDepth = 0; stepDepth < depthLimit; stepDepth++)
                    {
                        var waitingChoices = new List<(int Leaf, MatchRunner Runner, PublicHandTracker Tracker)>();
                        bool anyActive = false;
                        for (int wi = 0; wi < walkers.Count; wi++)
                        {
                            var st = walkers[wi];
                            if (st.Done || st.SimFailed) continue;
                            anyActive = true;
                            try
                            {
                                var simActs = Arena.SmartLegalActions(st.SimRunner, capForFixedPolicy: false);
                                int actIdx;
                                int matchedIdx;
                                if (stepDepth == 0)
                                {
                                    actIdx = st.RootActIdx;
                                    matchedIdx = MatchActionByKeyExact(simActs, st.SimRunner.State, st.CurNode.ActionKeys[actIdx]);
                                }
                                else
                                {
                                    actIdx = SelectPuctAction(st.CurNode, simActs, st.SimRunner.State, st.AvailabilityUpdates, out matchedIdx);
                                }
                                if (actIdx < 0 || matchedIdx < 0)
                                {
                                    LastActionMatchFailures++;
                                    st.SimFailed = true;
                                    walkers[wi] = st;
                                    continue;
                                }
                                st.CurNode.VirtualInFlight[actIdx]++;
                                st.Path.Add((st.CurNode, actIdx));
                                if (stepDepth + 1 > LastMaxDepthReached) LastMaxDepthReached = stepDepth + 1;
                                if (!st.SimRunner.Execute(simActs[matchedIdx]) && st.SimRunner.Phase != MatchPhase.Finished)
                                {
                                    st.SimFailed = true;
                                    walkers[wi] = st;
                                    continue;
                                }
                                st.SimTracker?.Sync(st.SimRunner.State);
                                if (st.SimRunner.IsWaitingForInput)
                                    waitingChoices.Add((wi, st.SimRunner, st.SimTracker));
                                st.Depth = stepDepth;
                                walkers[wi] = st;
                            }
                            catch
                            {
                                st.SimFailed = true;
                                walkers[wi] = st;
                            }
                        }
                        if (!anyActive) break;

                        if (waitingChoices.Count > 0)
                        {
                            await SettleChoicesBatchAsync(waitingChoices, viewer).ConfigureAwait(false);
                            foreach (var (wi, simR, simT) in waitingChoices)
                                simT?.Sync(simR.State);
                        }

                        // Auto-pass forced single legal actions in lockstep waves (up to 4 passes)
                        for (int ap = 0; ap < 4; ap++)
                        {
                            waitingChoices.Clear();
                            bool anyAutoPassed = false;
                            for (int wi = 0; wi < walkers.Count; wi++)
                            {
                                var st = walkers[wi];
                                if (st.Done || st.SimFailed) continue;
                                if (st.SimRunner.Phase == MatchPhase.Finished) continue;
                                bool atTurnHorizon = AtTurnHorizon(st.SimRunner);
                                bool atHorizon = atTurnHorizon || stepDepth + 1 >= depthLimit;
                                if (atTurnHorizon || st.SimRunner.IsWaitingForInput) continue;
                                try
                                {
                                    var nextActs = Arena.SmartLegalActions(st.SimRunner, capForFixedPolicy: false);
                                    if (nextActs.Count == 1 && (!atHorizon || st.SimRunner.ActivePlayer == viewer))
                                    {
                                        if (st.SimRunner.Execute(nextActs[0]))
                                        {
                                            anyAutoPassed = true;
                                            st.SimTracker?.Sync(st.SimRunner.State);
                                            if (st.SimRunner.IsWaitingForInput)
                                                waitingChoices.Add((wi, st.SimRunner, st.SimTracker));
                                        }
                                    }
                                }
                                catch
                                {
                                    st.SimFailed = true;
                                    walkers[wi] = st;
                                }
                            }
                            if (waitingChoices.Count > 0)
                            {
                                await SettleChoicesBatchAsync(waitingChoices, viewer).ConfigureAwait(false);
                                foreach (var (wi, simR, simT) in waitingChoices)
                                    simT?.Sync(simR.State);
                            }
                            if (!anyAutoPassed) break;
                        }

                        var needPriors = new List<(int Wi, HistoryNode Child, PaginatedEncodedObservation Pag, EncodedObservation Merged)>();
                        for (int wi = 0; wi < walkers.Count; wi++)
                        {
                            var st = walkers[wi];
                            if (st.Done || st.SimFailed) continue;
                            try
                            {
                                if (st.SimRunner.Phase == MatchPhase.Finished)
                                {
                                    st.ImmediateWdl = TerminalWdl(st.SimRunner.State.Winner(), viewer);
                                    st.Done = true;
                                    walkers[wi] = st;
                                    continue;
                                }
                                bool atTurnHorizon = AtTurnHorizon(st.SimRunner);
                                bool atHorizon = atTurnHorizon || stepDepth + 1 >= depthLimit;
                                st.LeafActive = st.SimRunner.ActivePlayer;
                                var nextActs = Arena.SmartLegalActions(st.SimRunner, capForFixedPolicy: false);
                                if (_enableEnemyResponse && st.SimRunner.ActivePlayer != viewer && atHorizon)
                                {
                                    LastDeepTruncations++;
                                    st.NeedsEnemyTail = true;
                                    st.Done = true;
                                    walkers[wi] = st;
                                    continue;
                                }
                                bool willExpand = !st.SimRunner.IsWaitingForInput && nextActs.Count > 1 &&
                                    (st.LeafActive == viewer || _enableEnemyResponse) && !atHorizon;
                                if (atHorizon)
                                    LastDeepTruncations++;
                                if (!willExpand)
                                {
                                    st.LeafPages = new[] { _encoder.EncodeStateOnly(st.SimRunner, st.LeafActive, st.LeafActive == viewer ? st.SimTracker : null, _maskedZeroShotCardIds) };
                                    st.Done = true;
                                    walkers[wi] = st;
                                    continue;
                                }
                                int lastActIdx = st.Path[^1].ActIdx;
                                bool opponentNode = st.LeafActive != viewer;
                                ulong nodeHash = opponentNode
                                    ? ComputePublicOpponentNodeHash(st.SimRunner.State, st.LeafActive)
                                    : ComputeFastViewerNodeHash(st.SimRunner.State, st.LeafActive);
                                if (st.CurNode.Children.TryGetValue((lastActIdx, nodeHash), out var existingChild))
                                {
                                    if (opponentNode)
                                    {
                                        var oppKeys = new string[nextActs.Count];
                                        for (int ki = 0; ki < nextActs.Count; ki++)
                                            oppKeys[ki] = OmegaActionAudit.CanonicalOpponentActionKey(nextActs[ki], st.SimRunner.State);
                                        if (existingChild.NeedsActionPriors(oppKeys))
                                        {
                                            var newActions = _encoder.EncodeMainPhasePaginated(st.SimRunner, nextActs, st.LeafActive, null, _maskedZeroShotCardIds, includeCanonicalKeys: false);
                                            needPriors.Add((wi, existingChild, newActions with { CanonicalKeys = oppKeys }, OmegaActionAudit.MergeActionPages(newActions.Pages)));
                                        }
                                    }
                                    st.CurNode = existingChild;
                                    walkers[wi] = st;
                                    continue;
                                }
                                var nextPag = _encoder.EncodeMainPhasePaginated(st.SimRunner, nextActs, st.LeafActive,
                                    opponentNode ? null : st.SimTracker, _maskedZeroShotCardIds, includeCanonicalKeys: !opponentNode);
                                st.LeafPages = nextPag.Pages;
                                if (opponentNode)
                                {
                                    var oppKeys = new string[nextActs.Count];
                                    for (int ki = 0; ki < nextActs.Count; ki++)
                                        oppKeys[ki] = OmegaActionAudit.CanonicalOpponentActionKey(nextActs[ki], st.SimRunner.State);
                                    st.LeafKeys = oppKeys;
                                }
                                else
                                {
                                    st.LeafKeys = nextPag.CanonicalKeys;
                                }
                                st.ExpandParent = st.CurNode;
                                st.ExpandActIdx = lastActIdx;
                                st.ExpandPostHash = nodeHash;
                                st.ExpandKey = $"{st.CurNode.HistoryKey}|{st.CurNode.ActionKeys[lastActIdx]}@{nodeHash:X16}";
                                if (!_fastLeafEval && !opponentNode && _enableEnemyResponse && !atHorizon)
                                    st.NeedsOwnTail = true;
                                else if (!_fastLeafEval && opponentNode && _enableEnemyResponse)
                                    st.NeedsEnemyTail = true;
                                st.Done = true;
                                walkers[wi] = st;
                            }
                            catch
                            {
                                st.SimFailed = true;
                                walkers[wi] = st;
                            }
                        }

                        if (needPriors.Count > 0)
                        {
                            var missPriors = new List<(HistoryNode Child, PaginatedEncodedObservation Pag, EncodedObservation Merged, ulong Hash)>(needPriors.Count);
                            for (int pi = 0; pi < needPriors.Count; pi++)
                            {
                                var (_, child, pag, merged) = needPriors[pi];
                                ulong ph = ComputePolicyObservationHash(merged, child.ActiveSeat, pag.CanonicalKeys, pag.Pages);
                                if (_turnPolicyCache.TryGetValue(ph, out var cachedLogits) && cachedLogits.Length == pag.CanonicalKeys.Length)
                                {
                                    LastTranspositionHits++;
                                    child.AddActionPriors(pag.CanonicalKeys, cachedLogits);
                                }
                                else
                                {
                                    missPriors.Add((child, pag, merged, ph));
                                }
                            }
                            if (missPriors.Count > 0)
                            {
                                LastBatchedWaves++;
                                var priorObs = new EncodedObservation[missPriors.Count];
                                for (int pi = 0; pi < missPriors.Count; pi++) priorObs[pi] = missPriors[pi].Merged;
                                var priorPreds = await _inferencer.EvaluateBatchAsync(priorObs, OmegaOutput.Policy).ConfigureAwait(false);
                                for (int pi = 0; pi < missPriors.Count; pi++)
                                {
                                    var (child, pag, _, ph) = missPriors[pi];
                                    var logits = priorPreds[pi].PolicyLogits;
                                    if (logits != null && logits.Length == pag.CanonicalKeys.Length)
                                        _turnPolicyCache[ph] = logits;
                                    child.AddActionPriors(pag.CanonicalKeys, logits);
                                }
                            }
                        }
                    }

                    for (int wi = 0; wi < walkers.Count; wi++)
                    {
                        var st = walkers[wi];
                        if (st.SimFailed)
                        {
                            foreach (var (node, actIdx) in st.Path)
                                node.VirtualInFlight[actIdx]--;
                            foreach (var (node, action) in st.AvailabilityUpdates)
                                node.Availability[action]--;
                            continue;
                        }
                        if (st.NeedsOwnTail) ownTails.Add((pendingLeaves.Count, st.SimRunner, st.SimTracker));
                        else if (st.NeedsEnemyTail) enemyTails.Add((pendingLeaves.Count, st.SimRunner, st.SimTracker));
                        pendingLeaves.Add((st.Path, st.AvailabilityUpdates, st.ExpandParent, st.ExpandActIdx, st.ExpandPostHash, st.ExpandKey, st.LeafPages, st.LeafActive, st.LeafKeys, st.ImmediateWdl, null, st.LeafActive));
                    }

                    if (ownTails.Count > 0)
                    {
                        await CompleteOwnTurnTailsAsync(ownTails, viewer).ConfigureAwait(false);
                        foreach (var (i, tail, tracker) in ownTails)
                        {
                            var leaf = pendingLeaves[i];
                            if (tail.Phase == MatchPhase.Finished)
                            {
                                leaf.ImmediateWdl = TerminalWdl(tail.State.Winner(), viewer);
                                pendingLeaves[i] = leaf;
                            }
                            else if (_enableEnemyResponse && tail.ActivePlayer != viewer)
                            {
                                enemyTails.Add((i, tail, tracker));
                            }
                            else
                            {
                                leaf.EvalStateActive = tail.ActivePlayer;
                                leaf.EvalStateObs = _encoder.EncodeStateOnly(tail, tail.ActivePlayer,
                                    tail.ActivePlayer == viewer ? tracker : null, _maskedZeroShotCardIds);
                                pendingLeaves[i] = leaf;
                            }
                        }
                    }

                    if (enemyTails.Count > 0)
                    {
                        await CompleteEnemyTailsAsync(enemyTails, viewer).ConfigureAwait(false);
                        foreach (var (i, tail, tracker) in enemyTails)
                        {
                            var leaf = pendingLeaves[i];
                            if (tail.Phase == MatchPhase.Finished)
                            {
                                int winner = tail.State.Winner();
                                leaf.ImmediateWdl = TerminalWdl(winner, viewer);
                            }
                            else
                            {
                                leaf.EvalStateActive = tail.ActivePlayer;
                                leaf.EvalStateObs = _encoder.EncodeStateOnly(tail, tail.ActivePlayer,
                                    tail.ActivePlayer == viewer ? tracker : null, _maskedZeroShotCardIds);
                                if (leaf.ExpandParent == null)
                                {
                                    leaf.LeafActivePlayer = tail.ActivePlayer;
                                    leaf.LeafPages = [leaf.EvalStateObs];
                                }
                            }
                            pendingLeaves[i] = leaf;
                        }
                    }

                    var evalItems = new List<(int PendingIdx, int PageIdx, EncodedObservation Obs, OmegaOutput Mode)>();
                    for (int i = 0; i < pendingLeaves.Count; i++)
                    {
                        var leaf = pendingLeaves[i];
                        bool hasRolloutEval = leaf.ExpandParent != null && (leaf.ImmediateWdl.HasValue || leaf.EvalStateObs != null);
                        if (hasRolloutEval)
                        {
                            if (leaf.LeafPages is { Length: > 0 } expPages)
                                evalItems.Add((i, 0, OmegaActionAudit.MergeActionPages(expPages), OmegaOutput.Policy));
                            if (!leaf.ImmediateWdl.HasValue && leaf.EvalStateObs != null)
                            {
                                if (transposition.TryGetValue(ComputePolicyObservationHash(leaf.EvalStateObs, leaf.EvalStateActive), out var cached))
                                {
                                    LastTranspositionHits++;
                                    leaf.ImmediateWdl = cached;
                                    pendingLeaves[i] = leaf;
                                }
                                else
                                {
                                    evalItems.Add((i, 1, leaf.EvalStateObs, OmegaOutput.Value));
                                }
                            }
                        }
                        else if (!leaf.ImmediateWdl.HasValue && leaf.LeafPages is { Length: > 0 } pages)
                        {
                            // 265.md §3.2.7：非根叶节点统一使用 OmegaOutput.PolicyValue，跳过从未读取的信念后验与暗手槽传输分配
                            var mode = leaf.ExpandParent != null ? OmegaOutput.PolicyValue : OmegaOutput.Value;
                            if (mode == OmegaOutput.Value &&
                                transposition.TryGetValue(ComputePolicyObservationHash(pages[0], leaf.LeafActivePlayer), out var cached))
                            {
                                LastTranspositionHits++;
                                leaf.ImmediateWdl = cached;
                                pendingLeaves[i] = leaf;
                                continue;
                            }
                            var obs = mode == OmegaOutput.PolicyValue ? OmegaActionAudit.MergeActionPages(pages) : pages[0];
                            evalItems.Add((i, 0, obs, mode));
                        }
                    }

                    var predMap = new Dictionary<(int PendingIdx, int PageIdx), OmegaPrediction>();
                    if (evalItems.Count > 0)
                    {
                        LastBatchedWaves++;
                        var groups = await Task.WhenAll(evalItems.GroupBy(x => x.Mode).Select(async group =>
                        {
                            var items = group.ToArray();
                            var predictions = await _inferencer.EvaluateBatchAsync(items.Select(x => x.Obs).ToArray(), group.Key)
                                .ConfigureAwait(false);
                            return (items, predictions);
                        })).ConfigureAwait(false);
                        foreach (var (items, predictions) in groups)
                            for (int k = 0; k < items.Length; k++)
                                predMap[(items[k].PendingIdx, items[k].PageIdx)] = predictions[k];
                    }

                    for (int i = 0; i < pendingLeaves.Count; i++)
                    {
                        var leaf = pendingLeaves[i];
                        if (leaf.ExpandParent != null && leaf.LeafActionKeys is { Length: > 0 } && predMap.TryGetValue((i, 0), out var prExp))
                        {
                            var combinedLogits = prExp.PolicyLogits;
                            if (combinedLogits.Length != leaf.LeafActionKeys.Length)
                                throw new InvalidDataException("Search leaf policy does not cover its action set.");
                            var key = (leaf.ExpandActIdx, leaf.ExpandPostHash);
                            if (leaf.ExpandParent.Children.TryGetValue(key, out var existingChild))
                                existingChild.AddActionPriors(leaf.LeafActionKeys, combinedLogits);
                            else
                                leaf.ExpandParent.Children[key] = new HistoryNode(
                                    leaf.ExpandKey, SoftmaxLogits(combinedLogits, leaf.LeafActionKeys.Length),
                                    combinedLogits, leaf.LeafActionKeys, leaf.LeafActivePlayer,
                                    prExp.OpponentDeckPosterior, dynamicActions: leaf.LeafActivePlayer != viewer);
                        }

                        (float Loss, float Draw, float Win) wdl;
                        if (leaf.ImmediateWdl.HasValue)
                        {
                            wdl = leaf.ImmediateWdl.Value;
                        }
                        else if (predMap.TryGetValue((i, 1), out var prVal) && leaf.EvalStateObs != null)
                        {
                            wdl = leaf.EvalStateActive == viewer
                                ? (prVal.LossProb, prVal.DrawProb, prVal.WinProb)
                                : (prVal.WinProb, prVal.DrawProb, prVal.LossProb);
                            transposition[ComputePolicyObservationHash(leaf.EvalStateObs, leaf.EvalStateActive)] = wdl;
                        }
                        else if (predMap.TryGetValue((i, 0), out var pr0) && !float.IsNaN(pr0.WinProb))
                        {
                            wdl = leaf.LeafActivePlayer == viewer
                                ? (pr0.LossProb, pr0.DrawProb, pr0.WinProb)
                                : (pr0.WinProb, pr0.DrawProb, pr0.LossProb);
                            transposition[ComputePolicyObservationHash(leaf.LeafPages[0], leaf.LeafActivePlayer)] = wdl;
                        }
                        else
                        {
                            foreach (var (node, actIdx) in leaf.Path)
                                node.VirtualInFlight[actIdx]--;
                            foreach (var (node, action) in leaf.AvailabilityUpdates)
                                if (node.Availability != null && action < node.Availability.Length && node.Availability[action] > 0)
                                    node.Availability[action]--;
                            continue;
                        }

                        LastSimulationsSucceeded++;

                        int rootAction = leaf.Path[0].ActIdx;
                        var rootWdl = rootWdlSums[rootAction];
                        rootWdlSums[rootAction] = (rootWdl.Loss + wdl.Loss, rootWdl.Draw + wdl.Draw, rootWdl.Win + wdl.Win);
                        float v = wdl.Win + .5f * wdl.Draw;
                        foreach (var (node, actIdx) in leaf.Path)
                        {
                            node.VirtualInFlight[actIdx]--;
                            RecordVisit(node, actIdx, node.ActiveSeat == viewer ? v : 1f - v);
                        }
                        simsDone++;
                    }
                }

                // 本轮淘汰赛结束后，按 Gumbel Completed-Q 分数淘汰后半候选（保留 Top ceil(k/2)，未访问动作使用 v_mix 估值）
                if (activeCandidates.Count > 1)
                {
                    int maxVisit = rootNode.Visits.Length > 0 ? rootNode.Visits.Max() : 0;
                    double qScale = (GumbelCVisit + maxVisit) * GumbelCScale;
                    double visPrior = 0.0, wQSum = 0.0;
                    for (int a = 0; a < rootNode.Priors.Length; a++)
                    {
                        if (rootNode.Visits[a] > 0)
                        {
                            visPrior += rootNode.Priors[a];
                            wQSum += rootNode.Priors[a] * (rootNode.ValueSum[a] / rootNode.Visits[a]);
                        }
                    }
                    double vMix = (rootEval.WinScore + rootNode.TotalVisits * (visPrior > 1e-6 ? wQSum / visPrior : rootEval.WinScore))
                                  / (1.0 + rootNode.TotalVisits);
                    int keep = Math.Max(1, (activeCandidates.Count + 1) / 2);
                    activeCandidates = activeCandidates
                        .OrderByDescending(a =>
                        {
                            double q = rootNode.Visits[a] > 0 ? rootNode.ValueSum[a] / rootNode.Visits[a] : vMix;
                            double termBonus = rootNode.Visits[a] >= 4
                                ? (q >= 0.999 ? 1.5 : q <= 0.001 ? -1.5 : 0.0) * Math.Min(rootNode.Visits[a], 16) / 16.0
                                : 0.0;
                            return gumbelNoise[a] + rootNode.RawLogits[a] + qScale * q + termBonus;
                        })
                        .Take(keep)
                        .ToList();
                }
            }

            LastSimulationsRun = simsDone;
            LastEffectiveSimulationsPerSec = LastSimulationsSucceeded / Math.Max(1e-6, searchWatch.Elapsed.TotalSeconds);
            // 用 Danihelka Completed-Q 构造改进根分布（保证小预算下严格单调策略改进）
            LastRootSearchLogits = BuildGumbelCompletedQLogits(rootNode, rootEval.WinScore);
            baseProbs = SoftmaxLogits(LastRootSearchLogits, LastRootSearchLogits.Length);
            if (activeCandidates.Count > 0)
            {
                int finalMaxVisit = rootNode.Visits.Length > 0 ? rootNode.Visits.Max() : 0;
                double finalQScale = (GumbelCVisit + finalMaxVisit) * GumbelCScale;
                double visPrior = 0.0, wQSum = 0.0;
                for (int a = 0; a < rootNode.Priors.Length; a++)
                {
                    if (rootNode.Visits[a] > 0)
                    {
                        visPrior += rootNode.Priors[a];
                        wQSum += rootNode.Priors[a] * (rootNode.ValueSum[a] / rootNode.Visits[a]);
                    }
                }
                double finalVMix = (rootEval.WinScore + rootNode.TotalVisits * (visPrior > 1e-6 ? wQSum / visPrior : rootEval.WinScore))
                                   / (1.0 + rootNode.TotalVisits);
                gumbelWinner = activeCandidates
                    .OrderByDescending(a =>
                    {
                        double q = rootNode.Visits[a] > 0 ? rootNode.ValueSum[a] / rootNode.Visits[a] : finalVMix;
                        double termBonus = rootNode.Visits[a] >= 4
                            ? (q >= 0.999 ? 1.5 : q <= 0.001 ? -1.5 : 0.0) * Math.Min(rootNode.Visits[a], 16) / 16.0
                            : 0.0;
                        return gumbelNoise[a] + rootNode.RawLogits[a] + finalQScale * q + termBonus;
                    })
                    .First();

                // Phase 0：移除根节点定向行为覆盖（原 exploreFuseIdx / exploreEndTurnIdx / exploreRandomIdx 强行覆写 gumbelWinner）。
            }
            if (rootNode.TotalVisits > 0)
            {
                double prior = 0, weightedLoss = 0, weightedDraw = 0, weightedWin = 0;
                for (int a = 0; a < rootWdlSums.Length; a++)
                {
                    double wdlMass = rootWdlSums[a].Loss + rootWdlSums[a].Draw + rootWdlSums[a].Win;
                    if (wdlMass <= 1e-6) continue;
                    prior += rootNode.Priors[a];
                    double weight = rootNode.Priors[a] / wdlMass;
                    weightedLoss += weight * rootWdlSums[a].Loss;
                    weightedDraw += weight * rootWdlSums[a].Draw;
                    weightedWin += weight * rootWdlSums[a].Win;
                }
                double Mix(double estimate, double weighted) =>
                    (estimate + rootNode.TotalVisits * (prior > 1e-6 ? weighted / prior : estimate))
                    / (1.0 + rootNode.TotalVisits);
                double mixLoss = Mix(rootEval.LossProb, weightedLoss);
                double mixDraw = Mix(rootEval.DrawProb, weightedDraw);
                double mixWin = Mix(rootEval.WinProb, weightedWin);
                double loss = 0, draw = 0, win = 0, wSum = 0;
                for (int a = 0; a < rootWdlSums.Length; a++)
                {
                    double prob = a < baseProbs.Length ? baseProbs[a] : 0.0;
                    if (prob <= 1e-9) continue;
                    wSum += prob;
                    double wdlMass = rootWdlSums[a].Loss + rootWdlSums[a].Draw + rootWdlSums[a].Win;
                    if (wdlMass > 1e-6)
                    {
                        double inv = 1.0 / wdlMass;
                        loss += prob * rootWdlSums[a].Loss * inv;
                        draw += prob * rootWdlSums[a].Draw * inv;
                        win += prob * rootWdlSums[a].Win * inv;
                    }
                    else
                    {
                        loss += prob * mixLoss;
                        draw += prob * mixDraw;
                        win += prob * mixWin;
                    }
                }
                if (wSum > 1e-9)
                    LastSearchWdl = ((float)(loss / wSum), (float)(draw / wSum), (float)(win / wSum));
            }
            if (_enableTreeReuse)
            {
                _lastRootNode = rootNode;
                _lastChosenActIdx = gumbelWinner;
            }
        }

        LastRootSearchProbs = baseProbs;
        if (stepBudget > 0 && _trajectorySink != null && LastSimulationsSucceeded > 0)
        {
            bool recordPolicyTarget = !pcrActive || isFullSearch;
            double sampleProb = pcrActive ? (isFullSearch ? _playoutCapFullProb : 1.0 - _playoutCapFullProb) : 1.0;
            RecordSearchTrajectoryStep(runner.State, viewer, handTracker, paginated.Pages,
                recordPolicyTarget ? baseProbs : null, LabelSource.Search,
                rootBudget: stepBudget, policyTargetValid: recordPolicyTarget, rootSampleProbability: sampleProb);
        }
        if (_simulationBudget == 0 && _sampleFromVisitDistribution)
        {
            LastRootSamplingProbs = SoftmaxLogits(rootEval.RawLogits, rootEval.RawLogits.Length, _temperature);
            var pick = SelectFromLogits(rootEval.RawLogits, Enumerable.Range(0, legalActions.Count).ToArray(),
                new Random(stepSeed), _temperature);
            LogDecision(runner.State, viewer, handTracker, paginated.Pages, 0, pick.Action, pick.Logp, rootEval.WinScore);
            return pick.Action;
        }
        LastRootSamplingProbs = BuildExactSamplingDistribution(baseProbs, _sampleFromVisitDistribution, _temperature);
        if (gumbelWinner >= 0)
            return gumbelWinner;
        return SampleFromExactDistribution(LastRootSamplingProbs, stepSeed);
    }

    private void RecordSearchTrajectoryStep(BattleState state, int viewer, PublicHandTracker tracker,
        EncodedObservation[] pages, float[] targetPolicy, LabelSource source = LabelSource.Search,
        int? rootBudget = null, bool policyTargetValid = true, double rootSampleProbability = 1.0)
    {
        if (_trajectorySink == null || pages == null || pages.Length == 0 || (policyTargetValid && (targetPolicy == null || targetPolicy.Length == 0)))
            return;
        var merged = OmegaActionAudit.MergeActionPages(pages);
        var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, viewer, _encoder, merged);
        // 268.md P0-1：完整终局自对弈轨迹必须置 SearchWdl: null（非空 SearchWdl 仅用于截断重分析根，否则 AppendMatchSteps 必抛异常）
        _trajectorySink.Add(new TrajectoryStepRecord(
            viewer, state.TurnNumber, state.Players[viewer].Leader.Life / 20f,
            state.Players[1 - viewer].Leader.Life / 20f, 0, merged, policyTargetValid ? targetPolicy : null, bag, slots,
            Source: source, RootBudget: rootBudget ?? _simulationBudget, RootSampleProbability: rootSampleProbability,
            PolicyTargetValid: policyTargetValid, SearchWdl: null));
    }

    private void RecordUnsearchedPhaseTrajectoryStep(BattleState state, int viewer, EncodedObservation obs,
        byte phaseFlag, int turnNumber)
    {
        if (_trajectorySink == null || obs.ActionCount <= 0)
            return;
        var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, viewer, _encoder, obs);
        // 268.md P0-2：Stage 5 自对弈换牌/抉择阶段写入 PolicyTargetValid: false，保留真实终局 WDL 与对手信念而不伪造策略标签
        _trajectorySink.Add(new TrajectoryStepRecord(
            viewer, turnNumber, state.Players[viewer].Leader.Life / 20f,
            state.Players[1 - viewer].Leader.Life / 20f, phaseFlag, obs, null, bag, slots,
            Source: LabelSource.PolicyPrior, RootBudget: 0, PolicyTargetValid: false, SearchWdl: null,
            PolicyHeadIdx: (byte)(_inferencer is HeadScopedInferencer scope ? scope.HeadIdx : 0)));
    }

    private void RecordPhaseDecision(BattleState state, int viewer, EncodedObservation obs, byte phase, int turnNumber,
        IReadOnlyList<int> allowed, float[] logits, int chosen)
    {
        var probabilities = new float[obs.ActionCount];
        bool sampled = logits != null;
        if (sampled)
        {
            float max = allowed.Max(i => logits[i]);
            double sum = 0;
            foreach (int index in allowed)
            {
                probabilities[index] = (float)Math.Exp((logits[index] - max) / _temperature);
                sum += probabilities[index];
            }
            foreach (int index in allowed) probabilities[index] = (float)(probabilities[index] / sum);
        }
        else
        {
            probabilities[chosen] = 1f;
        }
        var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, viewer, _encoder, obs);
        _trajectorySink.Add(new TrajectoryStepRecord(viewer, turnNumber, state.Players[viewer].Leader.Life / 20f,
            state.Players[1 - viewer].Leader.Life / 20f, phase, obs, probabilities,
            bag, slots, Source: sampled ? LabelSource.PolicyPrior : LabelSource.SampledLethal,
            RootBudget: sampled ? 0 : _simulationBudget,
            BehaviorActionProbability: sampled ? probabilities[chosen] : null,
            PolicyHeadIdx: (byte)(_inferencer is HeadScopedInferencer scope ? scope.HeadIdx : 0),
            ChosenActionIdx: sampled ? (short)chosen : (short)-1));
    }

    private void LogDecision(BattleState state, int viewer, PublicHandTracker tracker, EncodedObservation obs,
        byte phase, int chosen, double logp, float value, byte[] order, int min = 0, int max = 0,
        bool midAbilityPending = false, float[] actionLogp = null, List<OnPolicyStepRecord> log = null)
    {
        log ??= _onPolicyLog;
        if (log == null) return;
        int width = OmegaEncoder.MaxActions;
        if (obs.ActionCount <= width)
        {
            LogDecision(state, viewer, tracker, [obs], phase, chosen, logp, value, order, min, max, midAbilityPending, actionLogp, log);
            return;
        }
        var pages = new EncodedObservation[(obs.ActionCount + width - 1) / width];
        for (int page = 0; page < pages.Length; page++)
        {
            int start = page * width;
            int count = Math.Min(width, obs.ActionCount - start);
            int dim = OmegaEncoder.ActionFeatureDim;
            var storage = obs with
            {
                ActionCount = count,
                ActionKinds = new byte[width], ActionSrcTokens = new byte[width], ActionDstTokens = new byte[width],
                ActionFeatures = new float[width * dim], LegalActionMask = new bool[width],
            };
            Array.Copy(obs.ActionKinds, start, storage.ActionKinds, 0, count);
            Array.Copy(obs.ActionSrcTokens, start, storage.ActionSrcTokens, 0, count);
            Array.Copy(obs.ActionDstTokens, start, storage.ActionDstTokens, 0, count);
            Array.Copy(obs.ActionFeatures, start * dim, storage.ActionFeatures, 0, count * dim);
            Array.Copy(obs.LegalActionMask, start, storage.LegalActionMask, 0, count);
            pages[page] = storage;
        }
        LogDecision(state, viewer, tracker, pages, phase, chosen, logp, value, order, min, max, midAbilityPending, actionLogp, log);
    }

    private void LogDecision(BattleState state, int viewer, PublicHandTracker tracker, EncodedObservation[] pages,
        byte phase, int chosen, double logp, float value, byte[] order = null, int min = 0, int max = 0,
        bool midAbilityPending = false, float[] actionLogp = null, List<OnPolicyStepRecord> log = null)
    {
        log ??= _onPolicyLog;
        if (log == null) return;
        int width = OmegaEncoder.MaxActions;
        var hiddenBag = ExtractTrueHiddenBag(state, viewer, tracker, pages[0].ObservedOppBag, midAbilityPending);
        var hiddenSlots = new short[OmegaEncoder.MaxEntityTokens];
        Array.Fill(hiddenSlots, (short)-1);
        var opponentHand = state.Players[1 - viewer].Hand;
        int start = 3 + state.Players[viewer].Hand.Count;
        for (int i = 0; i < opponentHand.Count && start + i < hiddenSlots.Length; i++)
        {
            int token = start + i;
            var card = opponentHand[i];
            var def = card.OriginalDef ?? card.Def;
            if (card.IsOriginFromDeck && !card.IsRevealed && def is { IsToken: false } &&
                pages[0].CardIndices[token] == -1 && !pages[0].PadMask[token] &&
                Math.Abs(pages[0].EntityFeatures[token * OmegaEncoder.EntityFeatureDim] - 5f) < .1f &&
                _encoder.CardIdToIndex.TryGetValue(def.CardId, out int index))
                hiddenSlots[token] = (short)index;
        }
        int step = _loggedDecisionCounter++;
        long decision = (_episodeId << 12) ^ (uint)(step * 2 + viewer);
        for (int page = 0; page < pages.Length; page++)
        {
            bool chosenPage = page == chosen / width;
            byte[] ranks = null;
            if (order != null)
            {
                ranks = new byte[width];
                Array.Copy(order, page * width, ranks, 0, pages[page].ActionCount);
            }
            float[] pageLogp = null;
            if (actionLogp != null)
            {
                pageLogp = new float[width];
                Array.Copy(actionLogp, page * width, pageLogp, 0, pages[page].ActionCount);
            }
            log.Add(new OnPolicyStepRecord(
                _episodeId, (byte)viewer, (short)state.TurnNumber, phase, chosenPage, false, 1,
                chosenPage ? (short)(chosen % width) : (short)-1, chosenPage ? (float)logp : 0f, value,
                0f, null, pages[page], hiddenBag, AuxValidMask: 0,
                StepIndex: step, DecisionId: decision, PageIndex: (short)page, PageCount: (short)pages.Length,
                OwnLifeNorm: Math.Max(0, state.Players[viewer].Leader.Life) / 20f,
                FoeLifeNorm: Math.Max(0, state.Players[1 - viewer].Leader.Life) / 20f,
                SelectionOrder: ranks, MinSelections: (short)min, MaxSelections: (short)max, TrueHiddenSlotCards: hiddenSlots, OldActionLogp: pageLogp));
        }
    }

    private async Task CompleteEnemyTailsAsync(
        IReadOnlyList<(int Leaf, MatchRunner Runner, PublicHandTracker Tracker)> tails, int viewer)
    {
        var active = tails.ToList();
        for (int step = 0; step < 12 && active.Count > 0; step++)
        {
            await SettleChoicesBatchAsync(active, viewer).ConfigureAwait(false);
            var queries = new List<(MatchRunner Runner, PublicHandTracker Tracker, IReadOnlyList<PlayerAction> Actions, EncodedObservation Obs)>();
            foreach (var (_, runner, tracker) in active)
            {
                if (runner.Phase == MatchPhase.Finished || runner.ActivePlayer == viewer)
                    continue;
                if (runner.IsWaitingForInput)
                    continue;
                var legal = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                if (legal.Count == 1)
                {
                    runner.Execute(legal[0]);
                    tracker?.Sync(runner.State);
                }
                else if (legal.Count > 1)
                {
                    queries.Add((runner, tracker, legal, _encoder.EncodeFullMainPhase(runner, legal, runner.ActivePlayer, null, _maskedZeroShotCardIds)));
                }
            }
            if (queries.Count > 0)
            {
                LastBatchedWaves++;
                var predictions = await _inferencer.EvaluateBatchAsync(
                    queries.Select(query => query.Obs).ToArray(), OmegaOutput.Policy).ConfigureAwait(false);
                for (int i = 0; i < queries.Count; i++)
                {
                    var (runner, tracker, legal, _) = queries[i];
                    var logits = predictions[i].PolicyLogits;
                    if (logits.Length != legal.Count)
                        throw new InvalidDataException("Enemy tail policy does not cover its action set.");
                    int best = 0;
                    for (int a = 1; a < logits.Length; a++)
                        if (logits[a] > logits[best]) best = a;
                    var chosen = legal[best];
                    if (chosen.Kind == PlayerActionKind.EndTurn)
                    {
                        var freeFace = SelectSafeFreeFaceAttack(runner.State, legal);
                        if (freeFace != null)
                            chosen = freeFace;
                    }
                    runner.Execute(chosen);
                    tracker?.Sync(runner.State);
                }
            }
            await SettleChoicesBatchAsync(active, viewer).ConfigureAwait(false);
            foreach (var (_, runner, tracker) in active)
                tracker?.Sync(runner.State);
            active.RemoveAll(tail => tail.Runner.Phase == MatchPhase.Finished || tail.Runner.ActivePlayer == viewer);
        }
        // Force EndTurn on any enemy tail still mid-turn after hitting the 12-step cap; flush safe free face attacks first.
        if (active.Count > 0)
        {
            foreach (var (_, runner, tracker) in active)
            {
                if (runner.Phase != MatchPhase.Finished && runner.ActivePlayer != viewer && !runner.IsWaitingForInput)
                {
                    for (int atk = 0; atk < 5 && runner.Phase != MatchPhase.Finished && runner.ActivePlayer != viewer && !runner.IsWaitingForInput; atk++)
                    {
                        var legal = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                        var freeFace = SelectSafeFreeFaceAttack(runner.State, legal);
                        if (freeFace == null) break;
                        runner.Execute(freeFace);
                        tracker?.Sync(runner.State);
                    }
                    if (runner.Phase != MatchPhase.Finished && runner.ActivePlayer != viewer && !runner.IsWaitingForInput)
                    {
                        var endAct = runner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                        if (endAct != null)
                        {
                            runner.Execute(endAct);
                            tracker?.Sync(runner.State);
                        }
                    }
                }
            }
            await SettleChoicesBatchAsync(active, viewer).ConfigureAwait(false);
        }
    }

    /// <summary>将叶展开时仍处于己方回合中途的模拟按波次批量贪心走完本回合，确保小预算搜索始终拥有完整回合 + 敌方反打视野。</summary>
    private async Task CompleteOwnTurnTailsAsync(
        IReadOnlyList<(int Leaf, MatchRunner Runner, PublicHandTracker Tracker)> tails, int viewer)
    {
        var active = new List<(int Leaf, MatchRunner Runner, PublicHandTracker Tracker)>(tails);
        for (int step = 0; step < 12 && active.Count > 0; step++)
        {
            var needPolicy = new List<(MatchRunner Runner, PublicHandTracker Tracker, IReadOnlyList<PlayerAction> Legal, EncodedObservation Obs)>();
            foreach (var (_, runner, tracker) in active)
            {
                if (runner.Phase == MatchPhase.Finished || runner.ActivePlayer != viewer || runner.IsWaitingForInput)
                    continue;
                var legal = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                if (legal.Count == 0) continue;
                if (legal.Count == 1)
                {
                    runner.Execute(legal[0]);
                    tracker?.Sync(runner.State);
                    continue;
                }
                // 267.md P0-2：复用立即场攻斩杀快捷路径
                var boardKill = GumbelSearchPilot.TrySelectImmediateBoardLethalAction(runner.State, legal, defender: 1 - viewer);
                if (boardKill != null)
                {
                    runner.Execute(boardKill);
                    tracker?.Sync(runner.State);
                    continue;
                }
                needPolicy.Add((runner, tracker, legal, _encoder.EncodeFullMainPhase(runner, legal, viewer, tracker, _maskedZeroShotCardIds)));
            }
            if (needPolicy.Count > 0)
            {
                LastBatchedWaves++;
                var preds = await _inferencer.EvaluateBatchAsync(
                    needPolicy.Select(item => item.Obs).ToArray(), OmegaOutput.Policy).ConfigureAwait(false);
                for (int i = 0; i < needPolicy.Count; i++)
                {
                    var (runner, tracker, legal, _) = needPolicy[i];
                    var logits = preds[i].PolicyLogits;
                    int best = 0;
                    for (int a = 1; a < logits.Length; a++)
                        if (logits[a] > logits[best]) best = a;
                    var chosen = legal[best];
                    if (chosen.Kind == PlayerActionKind.EndTurn)
                    {
                        var freeFace = SelectSafeFreeFaceAttack(runner.State, legal);
                        if (freeFace != null) chosen = freeFace;
                    }
                    runner.Execute(chosen);
                    tracker?.Sync(runner.State);
                }
            }
            await SettleChoicesBatchAsync(active, viewer).ConfigureAwait(false);
            foreach (var (_, runner, tracker) in active)
                tracker?.Sync(runner.State);
            active.RemoveAll(tail => tail.Runner.Phase == MatchPhase.Finished || tail.Runner.ActivePlayer != viewer);
        }
        if (active.Count > 0)
        {
            foreach (var (_, runner, tracker) in active)
            {
                if (runner.Phase != MatchPhase.Finished && runner.ActivePlayer == viewer && !runner.IsWaitingForInput)
                {
                    for (int atk = 0; atk < 5 && runner.Phase != MatchPhase.Finished && runner.ActivePlayer == viewer && !runner.IsWaitingForInput; atk++)
                    {
                        var legal = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                        var freeFace = SelectSafeFreeFaceAttack(runner.State, legal);
                        if (freeFace == null) break;
                        runner.Execute(freeFace);
                        tracker?.Sync(runner.State);
                    }
                    if (runner.Phase != MatchPhase.Finished && runner.ActivePlayer == viewer && !runner.IsWaitingForInput)
                    {
                        var endAct = runner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                        if (endAct != null)
                        {
                            runner.Execute(endAct);
                            tracker?.Sync(runner.State);
                        }
                    }
                }
            }
            await SettleChoicesBatchAsync(active, viewer).ConfigureAwait(false);
        }
    }

    /// <summary>将多个尾部的待结算抉择（PendingChoice）打包为单次波次推理，消除逐条同步阻塞。</summary>
    private async Task SettleChoicesBatchAsync(
        IReadOnlyList<(int Leaf, MatchRunner Runner, PublicHandTracker Tracker)> tails, int viewer)
    {
        for (int guard = 0; guard < 8; guard++)
        {
            var batched = new List<(MatchRunner Runner, PendingChoice Prompt, int[] Candidates, EncodedObservation Obs)>();
            bool anyProgress = false;
            foreach (var (_, runner, tracker) in tails)
            {
                if (!runner.IsWaitingForInput || runner.Phase == MatchPhase.Finished)
                    continue;
                var prompt = runner.PendingChoice;
                if (prompt == null) continue;
                var candidates = prompt.Candidates.Distinct().ToArray();
                int maximum = Math.Min(prompt.MaxSelect, candidates.Length);
                if (maximum == 0)
                {
                    if (runner.SubmitChoice(prompt.ChoiceId, [])) anyProgress = true;
                }
                else if (prompt.MinSelect == 1 && maximum == 1 && candidates.Length == 1)
                {
                    if (runner.SubmitChoice(prompt.ChoiceId, [candidates[0]])) anyProgress = true;
                }
                else if (prompt.MinSelect == 1 && maximum == 1 && candidates.Length > 1)
                {
                    var obs = _encoder.EncodePendingChoice(runner, prompt, candidates, _maskedZeroShotCardIds,
                        prompt.PlayerId == viewer ? tracker : null, fullActionSet: true);
                    batched.Add((runner, prompt, candidates, obs));
                }
                else
                {
                    var ans = await ChoosePendingAsync(runner, prompt, prompt.PlayerId == viewer ? tracker : null, null,
                        recordTrajectory: false)
                        .ConfigureAwait(false);
                    if (runner.SubmitChoice(prompt.ChoiceId, ans)) anyProgress = true;
                }
            }
            if (batched.Count > 0)
            {
                LastBatchedWaves++;
                var preds = await _inferencer.EvaluateBatchAsync(
                    batched.Select(item => item.Obs).ToArray(), OmegaOutput.Policy).ConfigureAwait(false);
                for (int i = 0; i < batched.Count; i++)
                {
                    var (runner, prompt, candidates, _) = batched[i];
                    var logits = preds[i].PolicyLogits;
                    int best = 0;
                    int lim = Math.Min(candidates.Length, logits.Length);
                    for (int c = 1; c < lim; c++)
                        if (logits[c] > logits[best]) best = c;
                    if (runner.SubmitChoice(prompt.ChoiceId, [candidates[best]])) anyProgress = true;
                }
            }
            if (!anyProgress) break;
        }
    }

    private async Task SettleChoicesGreedyAsync(MatchRunner simRunner, int viewer, PublicHandTracker tracker)
    {
        int guard = 0;
        while (simRunner.IsWaitingForInput && simRunner.Phase != MatchPhase.Finished && guard++ < 8)
        {
            var p = simRunner.PendingChoice;
            if (p == null) break;
            var ans = await ChoosePendingAsync(simRunner, p, p.PlayerId == viewer ? tracker : null, null,
                recordTrajectory: false).ConfigureAwait(false);
            if (!simRunner.SubmitChoice(p.ChoiceId, ans)) break;
        }
    }

    /// <summary>
    /// 标准 Dirichlet(alpha) 根节点探索混合（确定性 RNG，仅训练自博弈期作用于 Priors）。
    /// 使用 Marsaglia-Tsang Gamma 采样，保证在合法动作数多时仍能给被教师压低的动作提供非零试探机会。
    /// </summary>
    private static float[] MixDirichletNoise(float[] priors, double eps, double alpha, int seed)
    {
        int n = priors.Length;
        var rng = new Random(seed);
        var noise = new double[n];
        double sum = 0.0;
        for (int i = 0; i < n; i++)
        {
            double g = SampleGamma(rng, alpha);
            noise[i] = g;
            sum += g;
        }
        if (sum <= 1e-12)
        {
            double u = 1.0 / n;
            for (int i = 0; i < n; i++) noise[i] = u;
        }
        else
        {
            for (int i = 0; i < n; i++) noise[i] /= sum;
        }
        var mixed = new float[n];
        double floor = Math.Min(0.015, 0.25 / n);
        double msum = 0.0;
        for (int i = 0; i < n; i++)
        {
            double v = (1.0 - eps) * Math.Max(0.0, priors[i]) + eps * noise[i];
            if (v < floor) v = floor;
            mixed[i] = (float)v;
            msum += v;
        }
        if (msum > 1e-12)
            for (int i = 0; i < n; i++) mixed[i] = (float)(mixed[i] / msum);
        return mixed;
    }

    private static double SampleGamma(Random rng, double shape)
    {
        if (shape < 1.0)
        {
            double u = Math.Clamp(rng.NextDouble(), 1e-12, 1.0 - 1e-12);
            return SampleGamma(rng, shape + 1.0) * Math.Pow(u, 1.0 / shape);
        }
        double d = shape - 1.0 / 3.0;
        double c = 1.0 / Math.Sqrt(9.0 * d);
        for (int iter = 0; iter < 64; iter++)
        {
            double x, v;
            do
            {
                double u1 = Math.Clamp(rng.NextDouble(), 1e-12, 1.0 - 1e-12);
                double u2 = Math.Clamp(rng.NextDouble(), 1e-12, 1.0 - 1e-12);
                x = Math.Sqrt(-2.0 * Math.Log(u1)) * Math.Cos(2.0 * Math.PI * u2);
                v = 1.0 + c * x;
            } while (v <= 0.0);
            v = v * v * v;
            double u = Math.Clamp(rng.NextDouble(), 1e-12, 1.0 - 1e-12);
            if (u < 1.0 - 0.0331 * (x * x) * (x * x)) return d * v;
            if (Math.Log(u) < 0.5 * x * x + d * (1.0 - v + Math.Log(v))) return d * v;
        }
        return d;
    }

    /// <summary>Danihelka Completed-Q 改进策略分布：已访问动作使用真实 Q，未访问动作使用 v_mix 混合估值。</summary>
    private static float[] BuildGumbelCompletedQLogits(HistoryNode node, float rootV)
    {
        int n = node.Priors.Length;
        if (n == 0 || node.TotalVisits <= 0)
            return (float[])node.RawLogits.Clone();

        double visitedPriorSum = 0.0;
        double weightedQSum = 0.0;
        int maxVisit = 0;
        for (int a = 0; a < n; a++)
        {
            if (node.Visits[a] > maxVisit) maxVisit = node.Visits[a];
            if (node.Visits[a] > 0)
            {
                double q = node.ValueSum[a] / node.Visits[a];
                visitedPriorSum += node.Priors[a];
                weightedQSum += node.Priors[a] * q;
            }
        }
        double vMix = (rootV + node.TotalVisits * (visitedPriorSum > 1e-6 ? weightedQSum / visitedPriorSum : rootV))
                      / (1.0 + node.TotalVisits);
        double qScale = (GumbelCVisit + maxVisit) * GumbelCScale;

        var improvedLogits = new float[n];
        for (int a = 0; a < n; a++)
        {
            double q = node.Visits[a] > 0 ? node.ValueSum[a] / node.Visits[a] : vMix;
            double termBonus = node.Visits[a] >= 4
                ? (q >= 0.999 ? 1.5 : q <= 0.001 ? -1.5 : 0.0) * Math.Min(node.Visits[a], 16) / 16.0
                : 0.0;
            improvedLogits[a] = (float)(node.RawLogits[a] + qScale * q + termBonus);
        }
        return improvedLogits;
    }

    internal IReadOnlyList<(CardDef Card, double ExpectedCopies)> BuildBeliefDeckPrior(
        float[] posterior, BattleState state, int viewer)
    {
        var list = new List<(CardDef Card, double ExpectedCopies)>();
        if (posterior != null)
        {
            int n = Math.Min(posterior.Length, _encoder.IndexToDef.Count);
            for (int i = 0; i < n; i++)
            {
                if (posterior[i] > 1e-4f && !_encoder.IndexToDef[i].IsToken)
                    list.Add((_encoder.IndexToDef[i], posterior[i]));
            }
        }
        if (list.Count == 0)
        {
            string foeClan = state.Players[1 - viewer].Leader?.Def?.Clan.Name ?? "中立";
            foreach (var def in _encoder.IndexToDef)
            {
                if (def.IsToken) continue;
                string cName = def.Clan.IsValid ? (def.Clan.Name ?? "中立") : "中立";
                if (cName == "中立" || cName == foeClan)
                    list.Add((def, 1.0));
            }
        }
        return list;
    }

    private async Task<Func<int, OmegaHiddenWorld>> CreateParticleSamplerAsync(BattleState state, int viewer,
        PublicHandTracker tracker, float[] marginal)
    {
        if (_particles == null || tracker == null) return null;
        var posterior = await _particles.UpdateAsync(state, viewer, tracker).ConfigureAwait(false);
        if (posterior.Filter == null)
        {
            OmegaTiming.Count("history-particle-fallback", 1);
            return null;
        }
        OmegaTiming.Count("history-particle-roots", 1);
        var slots = tracker.SnapshotHandViews(state);
        var networkMass = marginal.Select(p => float.IsFinite(p) ? Math.Max(0d, p) : 0d).ToArray();
        double totalNetworkMass = networkMass.Sum();
        if (totalNetworkMass <= 0) return null;

        var worlds = posterior.Filter.Worlds;
        var hiddenCards = new int[worlds.Count][];
        var priorMass = new double[marginal.Length];
        for (int i = 0; i < worlds.Count; i++)
        {
            var sample = worlds[i];
            var world = sample.World;
            hiddenCards[i] = world.Deck.Concat(world.KnownTop).Concat(world.KnownBottom).Concat(world.Hand.Values)
                .Where(card => card.Origin != OmegaCardOrigin.Generated)
                .Select(card => _encoder.CardIdToIndex.GetValueOrDefault(card.Card, -1))
                .Where(index => index >= 0 && index < marginal.Length).ToArray();
            foreach (int card in hiddenCards[i]) priorMass[card] += sample.Weight;
        }
        double totalPriorMass = priorMass.Sum();
        if (totalPriorMass <= 0) return null;
        var logRatio = new double[marginal.Length];
        double floor = .01 / logRatio.Length;
        for (int card = 0; card < logRatio.Length; card++)
        {
            double net = .99 * networkMass[card] / totalNetworkMass + floor;
            double prior = .99 * priorMass[card] / totalPriorMass + floor;
            logRatio[card] = Math.Log(net / prior);
        }

        var logWeights = new double[worlds.Count];
        for (int i = 0; i < logWeights.Length; i++)
        {
            double meanLogRatio = hiddenCards[i].Length > 0
                ? hiddenCards[i].Sum(card => logRatio[card]) / hiddenCards[i].Length
                : 0.0;
            logWeights[i] = Math.Log(worlds[i].Weight) + meanLogRatio;
        }
        double maxLog = logWeights.Max();
        if (!double.IsFinite(maxLog)) return null;
        var weights = logWeights.Select(weight => Math.Exp(weight - maxLog)).ToArray();
        var cache = new Dictionary<int, OmegaHiddenWorld>();
        return seed =>
        {
            if (!cache.TryGetValue(seed, out var world))
            {
                // Keep a path for plausible decks absent from the frozen roster (0.0 for exact in-distribution reanalysis).
                world = (_particleNullFallbackProb > 0.0 && new Random(Seeds.Combine(seed, 7351)).NextDouble() < _particleNullFallbackProb) ? null
                    : OpponentRosterBelief.SampleParticles(posterior, seed, slots, state.CardDefOf, out _, weights);
                cache.Add(seed, world);
            }
            return world;
        };
    }

    internal static float[] SoftmaxLogits(float[] logits, int count, float temperature = 1f)
    {
        int n = Math.Min(count, logits?.Length ?? 0);
        if (n <= 0) return Array.Empty<float>();
        float maxL = float.NegativeInfinity;
        for (int i = 0; i < n; i++) if (logits[i] > maxL) maxL = logits[i];
        var res = new float[count];
        double sum = 0.0;
        for (int i = 0; i < n; i++)
        {
            double e = Math.Exp(((double)logits[i] - maxL) / temperature);
            res[i] = (float)e;
            sum += e;
        }
        double inv = sum > 0.0 ? 1.0 / sum : 1.0 / n;
        for (int i = 0; i < n; i++) res[i] = (float)(res[i] * inv);
        return res;
    }

    private static void RecordVisit(HistoryNode node, int action, float value)
    {
        node.Visits[action]++;
        node.ValueSum[action] += value;
        node.TotalVisits++;
    }

    private static (float Loss, float Draw, float Win) TerminalWdl(int winner, int viewer)
        => winner == viewer ? (0f, 0f, 1f) : winner == 1 - viewer ? (1f, 0f, 0f) : (0f, 1f, 0f);

    private int SelectPuctAction(HistoryNode node, IReadOnlyList<PlayerAction> legalActs, BattleState state,
        List<(HistoryNode Node, int Action)> availabilityUpdates, out int matchedLegalIdx)
    {
        bool dynamicActions = node.Availability != null;
        var keyToLegal = new Dictionary<string, int>(legalActs.Count, StringComparer.Ordinal);
        for (int i = 0; i < legalActs.Count; i++)
            keyToLegal.TryAdd(dynamicActions
                ? OmegaActionAudit.CanonicalOpponentActionKey(legalActs[i], state)
                : OmegaActionAudit.CanonicalActionKey(legalActs[i], state), i);

        double parentQ = node.TotalVisits > 0 ? node.ValueSum.Sum() / node.TotalVisits : 0.5;
        double fpu = Math.Clamp(parentQ - 0.15, 0.05, 0.95);
        double vl = Math.Max(0.1, _virtualLoss);
        double sqrtTotal = Math.Sqrt(node.TotalVisits + node.VirtualInFlight.Sum() + 1.0);
        float maxLegal = float.NegativeInfinity;
        if (dynamicActions)
            for (int a = 0; a < node.ActionKeys.Length; a++)
                if (keyToLegal.ContainsKey(node.ActionKeys[a]))
                    maxLegal = Math.Max(maxLegal, node.RawLogits[a]);
        double priorSum = 0.0;
        for (int a = 0; a < node.ActionKeys.Length; a++)
            if (keyToLegal.ContainsKey(node.ActionKeys[a]))
                priorSum += dynamicActions ? Math.Exp(node.RawLogits[a] - maxLegal) : node.Priors[a];

        int best = -1;
        matchedLegalIdx = -1;
        double bestScore = double.NegativeInfinity;
        for (int a = 0; a < node.ActionKeys.Length; a++)
        {
            if (!keyToLegal.TryGetValue(node.ActionKeys[a], out int legalIdx))
                continue;
            double effN = node.Visits[a] + node.VirtualInFlight[a] * vl;
            double q = effN > 0.0
                ? (node.ValueSum[a] + node.VirtualInFlight[a] * vl * Math.Max(0.0, fpu - 0.15)) / effN
                : fpu;
            double mass = dynamicActions ? Math.Exp(node.RawLogits[a] - maxLegal) : node.Priors[a];
            double prior = priorSum > 0.0 ? mass / priorSum : 1.0 / keyToLegal.Count;
            double availability = sqrtTotal;
            if (dynamicActions)
            {
                availability = Math.Sqrt(++node.Availability[a]);
                availabilityUpdates.Add((node, a));
            }
            double score = q + _cPuct * prior * availability / (1.0 + effN);
            if (score > bestScore)
            {
                bestScore = score;
                best = a;
                matchedLegalIdx = legalIdx;
            }
        }
        return best;
    }

    internal static float[] BuildExactSamplingDistribution(float[] baseProbs, bool stochastic, float temperature)
    {
        int n = baseProbs.Length;
        var dist = new float[n];
        if (n == 0) return dist;
        if (!stochastic)
        {
            int best = 0;
            for (int i = 1; i < n; i++)
                if (baseProbs[i] > baseProbs[best]) best = i;
            dist[best] = 1f;
            return dist;
        }
        double invT = 1.0 / Math.Max(1e-3, temperature);
        double maxLog = double.NegativeInfinity;
        var logScaled = new double[n];
        for (int i = 0; i < n; i++)
        {
            double lv = Math.Log(Math.Max(1e-8, baseProbs[i])) * invT;
            logScaled[i] = lv;
            if (lv > maxLog) maxLog = lv;
        }
        double sum = 0.0;
        for (int i = 0; i < n; i++)
        {
            double e = Math.Exp(logScaled[i] - maxLog);
            logScaled[i] = e;
            sum += e;
        }
        double inv = sum > 0.0 ? 1.0 / sum : 1.0 / n;
        for (int i = 0; i < n; i++) dist[i] = (float)(logScaled[i] * inv);
        return dist;
    }

    private static int SampleFromExactDistribution(float[] samplingProbs, int seed)
    {
        var rng = new Random(seed);
        double r = rng.NextDouble();
        double acc = 0.0;
        for (int i = 0; i < samplingProbs.Length; i++)
        {
            acc += samplingProbs[i];
            if (acc >= r) return i;
        }
        return Math.Max(0, samplingProbs.Length - 1);
    }

    private static int MatchActionByKeyExact(IReadOnlyList<PlayerAction> acts, BattleState state, string targetKey)
    {
        for (int i = 0; i < acts.Count; i++)
            if (OmegaActionAudit.CanonicalActionKey(acts[i], state) == targetKey)
                return i;
        return -1;
    }

    internal static ulong ComputePublicOpponentNodeHash(BattleState s, int actor)
    {
        unchecked
        {
            ulong hash = 14695981039346656037UL;
            void Mix(uint value) => hash = (hash ^ value) * 1099511628211UL;
            Mix((uint)actor);
            Mix((uint)s.TurnNumber);
            var countdown = s.Schema.Counter("countdown");
            var faith = s.Schema.Counter("faith");
            for (int p = 0; p < 2; p++)
            {
                var pl = s.Players[p];
                Mix((uint)pl.Leader.Life);
                Mix((uint)pl.Leader.MaxLife);
                Mix((uint)pl.Hand.Count);
                Mix((uint)pl.Deck.Count);
                Mix((uint)pl.Cemetery.Count);
                Mix((uint)pl.Banished.Count);
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("pp")));
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("max_pp")));
                Mix((uint)pl.BonusPp);
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("ep")));
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("sep")));
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("combo")));
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("shadow")));
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("rally")));
                Mix((uint)s.ReadCounter(p, s.Schema.Counter("earth_sigil")));
                Mix((uint)((pl.ManualEvolvedThisTurn ? 1 : 0) | (pl.UsedExtraPpThisTurn ? 2 : 0)
                    | (pl.UsedEarlyExtraPp ? 4 : 0) | (pl.UsedLateExtraPp ? 8 : 0)
                    | (s.HasEffectiveKeyword(pl.Leader, s.Schema.Keyword("barrier")) ? 16 : 0)
                    | (s.HasEffectiveKeyword(pl.Leader, s.Schema.Keyword("damage_cap")) ? 32 : 0)
                    | (pl.CrestArea.Count << 6) | (pl.ExArea.Count << 10) | (pl.PlayedSnapshotsThisTurn.Count << 14)));
                Mix((uint)pl.Board.Count);
                int pTurn = s.PlayerTurnNumber(p);
                var xCtr = s.Schema.Counter("x");
                foreach (var e in pl.Board)
                {
                    Mix((uint)(e.Def?.CardId ?? 0));
                    Mix((uint)e.Attack);
                    Mix((uint)e.Life);
                    uint kw = (uint)((e.IsEvolved ? 1 : 0) | (e.IsSuperEvolved ? 2 : 0) | (e.AttacksThisTurn << 2));
                    if (e.EnteredTurn < pTurn) kw |= 1u << 7;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("ward"))) kw |= 1u << 8;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("barrier"))) kw |= 1u << 9;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("bane"))) kw |= 1u << 10;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("storm"))) kw |= 1u << 11;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("ambush"))) kw |= 1u << 12;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("cannot_attack"))) kw |= 1u << 13;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("rush"))) kw |= 1u << 14;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("intimidate"))) kw |= 1u << 15;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("drain"))) kw |= 1u << 16;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("cannot_be_destroyed"))) kw |= 1u << 17;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("immune_damage"))) kw |= 1u << 18;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("immune_combat_damage"))) kw |= 1u << 19;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("untargetable"))) kw |= 1u << 20;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("cannot_attack_next_turn"))) kw |= 1u << 21;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("combat_damage_by_life"))) kw |= 1u << 22;
                    if (e.KeywordValues.TryGetValue(s.Schema.Keyword("max_attacks_per_turn"), out int maxAtk)) kw |= ((uint)Math.Clamp(maxAtk, 0, 7)) << 23;
                    if (e.EngagedThisTurn) kw |= 1u << 26;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("silenced"))) kw |= 1u << 27;
                    if (s.HasEffectiveKeyword(e, s.Schema.Keyword("free_evolve"))) kw |= 1u << 28;
                    if (e.KeywordValues.TryGetValue(s.Schema.Keyword("damage_cap"), out int dCap)) Mix((uint)(dCap + 1));
                    Mix(kw);
                    Mix((uint)s.ReadEntityCounter(e, countdown));
                    Mix((uint)s.ReadEntityCounter(e, xCtr));
                }
                foreach (var c in pl.CrestArea)
                {
                    Mix((uint)(c.Def?.CardId ?? 0));
                    Mix((uint)s.ReadEntityCounter(c, countdown));
                    Mix((uint)s.ReadEntityCounter(c, faith));
                }
                foreach (var ex in pl.ExArea)
                {
                    if (ex.IsRevealed || p == 1 - actor)
                        Mix((uint)(ex.Def?.CardId ?? 0));
                }
                if (p == 1 - actor)
                {
                    var sbCtr = s.Schema.Counter("spellboost");
                    var fuseCtr = s.Schema.Counter("fuse_count");
                    uint handXor = 0, handSum = 0;
                    foreach (var h in pl.Hand)
                    {
                        uint sig = (uint)(h.Def?.CardId ?? 0) * 2654435761u
                            ^ ((uint)s.EffectiveCost(h) * 2246822519u)
                            ^ ((uint)s.ReadEntityCounter(h, sbCtr) * 3266489917u)
                            ^ ((uint)s.ReadEntityCounter(h, fuseCtr) * 668265263u)
                            ^ ((uint)h.Attack * 374761393u)
                            ^ ((uint)h.Life * 1274126177u)
                            ^ (h.FusedThisTurn ? 0x9e3779b9u : 0u);
                        handXor ^= sig;
                        handSum += sig;
                    }
                    Mix(handXor);
                    Mix(handSum);
                }
                else
                {
                    foreach (var h in pl.Hand)
                        if (h.IsRevealed) Mix((uint)(h.Def?.CardId ?? 0) ^ 0x517cc1b7u);
                }
            }
            return hash;
        }
    }

    private static PlayerAction SelectSafeFreeFaceAttack(BattleState s, IReadOnlyList<PlayerAction> legal)
    {
        var ambushKw = s.Schema.Keyword("ambush");
        var barrierKw = s.Schema.Keyword("barrier");
        var byLifeKw = s.Schema.Keyword("combat_damage_by_life");
        PlayerAction best = null;
        int bestScore = int.MinValue;
        foreach (var act in legal)
        {
            if (act.Kind != PlayerActionKind.Attack || act.Target?.Zone != ZoneRef.Leader || act.Subject == null)
                continue;
            // 不破坏潜伏随从的隐身保护
            if (s.HasEffectiveKeyword(act.Subject, ambushKw)) continue;
            int dmg = Math.Max(0, s.HasEffectiveKeyword(act.Subject, byLifeKw) ? act.Subject.Life : act.Subject.Attack);
            if (dmg <= 0) continue;
            bool leaderBarrier = s.HasEffectiveKeyword(act.Target, barrierKw);
            // 敌方主战者有圣盾时优先用最小攻破盾，否则用最大攻打脸
            int score = leaderBarrier ? -dmg : dmg;
            if (score > bestScore) { bestScore = score; best = act; }
        }
        return best;
    }

    private static ulong ComputeFastViewerNodeHash(BattleState s, int viewer)
        => ComputePublicOpponentNodeHash(s, 1 - viewer) ^ ((ulong)(viewer + 1) * 0x9E3779B97F4A7C15UL);

    internal static ulong ComputePolicyObservationHash(EncodedObservation obs, int actor,
        IReadOnlyList<string> actionKeys = null, IReadOnlyList<EncodedObservation> actionPages = null)
    {
        unchecked
        {
            ulong hash = 14695981039346656037UL;
            void Mix(uint value) => hash = (hash ^ value) * 1099511628211UL;
            Mix((uint)actor);
            Mix(obs.OpponentClanIdx);
            foreach (var card in obs.CardIndices) Mix((uint)card);
            foreach (var padding in obs.PadMask) Mix(padding ? 1u : 0u);
            foreach (var feature in obs.EntityFeatures) Mix(BitConverter.SingleToUInt32Bits(feature));
            foreach (var count in obs.OwnDeckBag) Mix(count);
            foreach (var count in obs.ObservedOppBag) Mix(count);
            if (actionKeys != null)
            {
                foreach (var page in actionPages ?? [obs])
                    foreach (var feature in page.ActionFeatures) Mix(BitConverter.SingleToUInt32Bits(feature));
                foreach (var key in actionKeys)
                {
                    Mix((uint)key.Length);
                    foreach (char c in key) Mix(c);
                }
            }
            return hash;
        }
    }

    internal static ulong ComputePublicStateHash(BattleState s, int viewer)
    {
        unchecked
        {
            ulong h = 14695981039346656037UL;
            void Mix(long v) { h ^= (ulong)v; h *= 1099511628211UL; }
            bool HasKw(RuntimeEntity e, string k) => e != null && s.HasEffectiveKeyword(e, s.Schema.Keyword(k));
            long KwBits(RuntimeEntity e)
            {
                long bits = 0;
                if (HasKw(e, "ward")) bits |= 1L << 0;
                if (HasKw(e, "barrier")) bits |= 1L << 1;
                if (HasKw(e, "bane")) bits |= 1L << 2;
                if (HasKw(e, "storm")) bits |= 1L << 3;
                if (HasKw(e, "rush")) bits |= 1L << 4;
                if (HasKw(e, "ambush")) bits |= 1L << 5;
                if (HasKw(e, "intimidate")) bits |= 1L << 6;
                if (HasKw(e, "cannot_attack")) bits |= 1L << 7;
                if (e.IsEvolved) bits |= 1L << 8;
                if (e.IsSuperEvolved) bits |= 1L << 9;
                return bits;
            }

            int foeSeat = 1 - viewer;
            var own = s.Players[viewer];
            var foe = s.Players[foeSeat];
            Mix(s.TurnNumber);
            Mix(s.ActivePlayer);
            Mix(own.Leader.Life);
            Mix(foe.Leader.Life);
            Mix(own.Leader.MaxLife);
            Mix(foe.Leader.MaxLife);
            Mix(KwBits(own.Leader));
            Mix(KwBits(foe.Leader));
            // 232.md 维度3 P1 修复：双方全量公开资源计数器 + ManualEvolvedThisTurn + 纹章 CardId
            Mix(s.ReadCounter(viewer, s.Schema.Counter("pp")));
            Mix(s.ReadCounter(viewer, s.Schema.Counter("max_pp")));
            Mix(own.BonusPp);
            Mix(s.ReadCounter(viewer, s.Schema.Counter("ep")));
            Mix(s.ReadCounter(viewer, s.Schema.Counter("sep")));
            Mix(s.ReadCounter(viewer, s.Schema.Counter("combo")));
            Mix(s.ReadCounter(viewer, s.Schema.Counter("shadow")));
            Mix(s.ReadCounter(viewer, s.Schema.Counter("rally")));
            Mix(s.ReadCounter(viewer, s.Schema.Counter("earth_sigil")));
            Mix(own.ManualEvolvedThisTurn ? 1 : 0);

            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("pp")));
            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("max_pp")));
            Mix(foe.BonusPp);
            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("ep")));
            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("sep")));
            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("combo")));
            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("shadow")));
            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("rally")));
            Mix(s.ReadCounter(foeSeat, s.Schema.Counter("earth_sigil")));
            Mix(foe.ManualEvolvedThisTurn ? 1 : 0);

            Mix(own.Hand.Count);
            Mix(foe.Hand.Count);
            Mix(own.Deck.Count);
            Mix(foe.Deck.Count);
            Mix(own.Cemetery.Count);
            Mix(foe.Cemetery.Count);
            var cdCounter = s.Schema.Counter("countdown");
            var faithCounter = s.Schema.Counter("faith");
            Mix(own.CrestArea.Count);
            Mix(foe.CrestArea.Count);
            foreach (var cr in own.CrestArea)
                Mix(((long)(cr.Def?.CardId ?? 0) << 16) ^ (s.ReadEntityCounter(cr, cdCounter) << 8) ^ s.ReadEntityCounter(cr, faithCounter) ^ 0x1111);
            foreach (var cr in foe.CrestArea)
                Mix(((long)(cr.Def?.CardId ?? 0) << 16) ^ (s.ReadEntityCounter(cr, cdCounter) << 8) ^ s.ReadEntityCounter(cr, faithCounter) ^ 0x2222);
            Mix(own.ExArea.Count);
            Mix(foe.ExArea.Count);
            foreach (var ex in own.ExArea)
                Mix(((long)(ex.Def?.CardId ?? 0) << 12) ^ (s.EffectiveCost(ex) << 4) ^ 0x3333);
            foreach (var ex in foe.ExArea)
                if (ex.IsRevealed) Mix(((long)(ex.Def?.CardId ?? 0) << 12) ^ (s.EffectiveCost(ex) << 4) ^ 0x4444);

            var sbCounter = s.Schema.Counter("spellboost");
            var fuseCounter = s.Schema.Counter("fuse_count");
            if (own.Hand.Count > 0)
            {
                Span<long> handHashes = own.Hand.Count <= 16 ? stackalloc long[own.Hand.Count] : new long[own.Hand.Count];
                for (int i = 0; i < own.Hand.Count; i++)
                {
                    var c = own.Hand[i];
                    handHashes[i] = ((long)(c.Def?.CardId ?? 0) << 16) ^ (s.EffectiveCost(c) << 8) ^ (s.ReadEntityCounter(c, sbCounter) << 4) ^ s.ReadEntityCounter(c, fuseCounter) ^ (c.Attack << 2) ^ c.Life;
                }
                handHashes.Sort();
                for (int i = 0; i < handHashes.Length; i++) Mix(handHashes[i]);
            }
            foreach (var c in foe.Hand)
                if (c.IsRevealed) Mix(((long)(c.Def?.CardId ?? 0) << 12) ^ (s.EffectiveCost(c) << 4) ^ 0x5A5A);
            foreach (var b in own.Board)
                Mix(((long)(b.Def?.CardId ?? 0) << 20) ^ (b.Attack << 12) ^ (b.Life << 6) ^ (b.AttacksThisTurn << 3) ^ (s.ReadEntityCounter(b, cdCounter) << 16) ^ KwBits(b));
            foreach (var b in foe.Board)
                Mix(((long)(b.Def?.CardId ?? 0) << 20) ^ (b.Attack << 12) ^ (b.Life << 6) ^ (b.AttacksThisTurn << 3) ^ (s.ReadEntityCounter(b, cdCounter) << 16) ^ KwBits(b));
            return h;
        }
    }

    internal byte[] ExtractTrueHiddenBag(BattleState s, int viewer, PublicHandTracker handTracker = null,
        byte[] obsOppBag = null, bool midAbilityPending = false)
    {
        // 232.md 维度2 P0 修复：严格排除 Token、非初始牌组衍生卡、已明牌与追踪器已知手牌，并保证 <= 3 - obsOppBag[c]
        var bag = new byte[_encoder.NumCards];
        var foe = s.Players[1 - viewer];
        int maxCopyCap = Math.Clamp(s.Rules?.MaxCopiesPerCard ?? 3, 1, 3);
        bool hasDeckOriginInfo = foe.Deck.Any(x => x != null && x.IsOriginFromDeck)
            || foe.Hand.Any(x => x != null && x.IsOriginFromDeck)
            || foe.Board.Any(x => x != null && x.IsOriginFromDeck)
            || foe.Cemetery.Any(x => x != null && x.IsOriginFromDeck);
        var foeSlots = handTracker?.SnapshotHandViews(s, midAbilityPending);

        for (int i = 0; i < foe.Hand.Count; i++)
        {
            var e = foe.Hand[i];
            if (e == null || e.IsRevealed) continue;
            if (foeSlots != null && i < foeSlots.Length && foeSlots[i]?.KnownCardId != null) continue;
            if (hasDeckOriginInfo && !e.IsOriginFromDeck) continue;
            var baseDef = e.OriginalDef ?? e.Def;
            if (baseDef == null || baseDef.IsToken) continue;
            if (_encoder.CardIdToIndex.TryGetValue(baseDef.CardId, out int idx) && bag[idx] < maxCopyCap)
                bag[idx]++;
        }
        for (int i = 0; i < foe.Deck.Count; i++)
        {
            var e = foe.Deck[i];
            if (e == null) continue;
            if (hasDeckOriginInfo && !e.IsOriginFromDeck) continue;
            var baseDef = e.OriginalDef ?? e.Def;
            if (baseDef == null || baseDef.IsToken) continue;
            if (_encoder.CardIdToIndex.TryGetValue(baseDef.CardId, out int idx) && bag[idx] < maxCopyCap)
                bag[idx]++;
        }
        if (obsOppBag != null)
        {
            for (int c = 0; c < bag.Length && c < obsOppBag.Length; c++)
            {
                int remCap = Math.Max(0, maxCopyCap - obsOppBag[c]);
                if (bag[c] > remCap) bag[c] = (byte)remCap;
            }
        }
        return bag;
    }
}
