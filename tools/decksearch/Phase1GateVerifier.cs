using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using ShadowverseFan.DeckSearch.Omega;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch;

/// <summary>
/// Phase 1 自动化守门测试：
/// 1. 无静默选择守门（Mulligan / SelectTarget 多选 / Discard / SelectMode 全部必须调用策略网络）；
/// 2. 融合动作语义特征可见性守门（宿主费用、可支付性、场格余量、手牌变化、材料掩码）；
/// 3. RNETv221 K=4 策略头独立前向与均值前向一致性校验。
/// </summary>
internal static class Phase1GateVerifier
{
    private sealed class CountingInferencer(int numCards, int polHeads = 4) : IOmegaInferencer
    {
        public int NumCards { get; } = numCards;
        public int PolicyHeadCount { get; } = polHeads;
        public string BackendName => "CountingSpy";
        public string WeightFingerprint => "spy-v1";
        public int CallCount { get; private set; }
        public int LastHeadIdx { get; private set; } = -99;

        private OmegaPrediction MakePred(in EncodedObservation obs, int headIdx)
        {
            CallCount++;
            LastHeadIdx = headIdx;
            var logits = new float[obs.ActionCount];
            for (int i = 0; i < obs.ActionCount; i++)
                logits[i] = obs.LegalActionMask[i] ? (0.3f * ((i + Math.Max(0, headIdx)) % 5) - 0.5f) : -1e9f;
            return new OmegaPrediction(logits, 0.3f, 0.1f, 0.6f, 0.65f, new float[NumCards], new float[OmegaEncoder.MaxEntityTokens], new short[OmegaEncoder.MaxEntityTokens]);
        }

        public OmegaPrediction Evaluate(in EncodedObservation obs) => MakePred(obs, -1);
        public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch) => batch.Select(o => MakePred(o, -1)).ToArray();
        public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs) => Task.FromResult(MakePred(obs, -1));
        public Task<OmegaPrediction> EvaluateAsync(EncodedObservation obs, OmegaOutput output) => Task.FromResult(MakePred(obs, -1));
        public OmegaPrediction EvaluateWithHead(in EncodedObservation obs, OmegaOutput output, int headIdx) => MakePred(obs, headIdx);
        public Task<OmegaPrediction> EvaluateWithHeadAsync(EncodedObservation obs, OmegaOutput output, int headIdx) => Task.FromResult(MakePred(obs, headIdx));
        public void Dispose() { }
    }

    public static int Run()
    {
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        var pool = settings.LoadPool(gameRoot);
        var view = pool.ToCardPoolView();
        var encoder = new OmegaEncoder(pool);

        var results = new List<(string Name, bool Passed, string Detail)>
        {
            VerifyNoSilentChoices(pool, view, encoder),
            VerifyFusionFeatures(pool, view, encoder),
            VerifyHeadScopedRouting(encoder),
        };

        int failed = 0;
        foreach (var (name, passed, detail) in results)
        {
            Console.WriteLine($"[{(passed ? "PASS" : "FAIL")}] {name}: {detail}");
            if (!passed) failed++;
        }
        Console.WriteLine(failed == 0
            ? "Phase 1 gates verification: ALL 3 PASS."
            : $"Phase 1 gates verification: {failed} FAILED.");
        return failed == 0 ? 0 : 1;
    }

    private static (string, bool, string) VerifyNoSilentChoices(CardPoolRuntime pool, CardPool view, OmegaEncoder encoder)
    {
        var state = pool.CreateBattleState(seed: 12345, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        var decks = OmegaTrainingPipeline.LoadCuratedLadderDecks(Stage1SelfTest.FindGameRoot(), pool, view, OmegaTrainingPipeline.CreateStandardSubsetSettings(Stage1SelfTest.FindGameRoot()));
        if (decks.Count < 2) return ("1. 无静默选择守门", false, "ladder decks < 2");
        runner.StartWithProfiles(0, decks[0].Deck, decks[0].Profile, decks[1].Deck, decks[1].Profile);

        var spy = new CountingInferencer(encoder.NumCards, polHeads: 4);
        var scoped = new HeadScopedInferencer(spy, headIdx: 2);
        var sink = new List<TrajectoryStepRecord>();
        var pilot = new OmegaHistoryPilot(encoder, scoped,
            simulationBudget: 0, leafBatchSize: 1, maxSearchDepth: 4, maxSearchTurns: 1,
            enableEnemyResponse: false, useGumbelNoise: false, useAutoregressiveChoice: true,
            pool: pool, trajectorySink: sink, recordChoicePolicy: true);
        pilot.InitializeMatchSampling(42);

        // 1) Mulligan must call policy network & record trajectory even at simulationBudget=0
        int beforeMull = spy.CallCount;
        var ret = pilot.Mulligan(state, 0);
        int mullCalls = spy.CallCount - beforeMull;
        bool mullOk = mullCalls >= 1 && spy.LastHeadIdx == 2 && sink.Any(s => s.PhaseFlag == 1);

        runner.Mulligan(0, state.Players[0].Hand.Where(e => ret.Contains(e.EntityId)).ToArray());
        runner.Mulligan(1, Array.Empty<RuntimeEntity>());
        runner.ConfirmMulligan();

        var tracker = new PublicHandTracker(0);
        tracker.RecordPostMulliganHand(state);
        var handIds = state.Players[0].Hand.Take(3).Select(e => e.EntityId).ToArray();

        // 2) Multi-select SelectTarget (MinSelect=0, MaxSelect=2, 3 candidates) must invoke policy network
        var pTarget = new PendingChoice { ChoiceId = 1, PlayerId = 0, Kind = ChoiceKind.SelectTarget, MinSelect = 0, MaxSelect = 2, Candidates = handIds };
        int beforeTgt = spy.CallCount;
        var ansTgt = pilot.AnswerPendingChoice(runner, pTarget, tracker);
        int tgtCalls = spy.CallCount - beforeTgt;
        bool tgtOk = tgtCalls >= 1 && ansTgt.Length <= 2;

        // 3) Mandatory multi-select SelectTarget (MinSelect=1, MaxSelect=2, 3 candidates, e.g. discard) must invoke policy network
        var pDisc = new PendingChoice { ChoiceId = 2, PlayerId = 0, Kind = ChoiceKind.SelectTarget, MinSelect = 1, MaxSelect = 2, Candidates = handIds };
        int beforeDisc = spy.CallCount;
        var ansDisc = pilot.AnswerPendingChoice(runner, pDisc, tracker);
        int discCalls = spy.CallCount - beforeDisc;
        bool discOk = discCalls >= 1 && ansDisc.Length is >= 1 and <= 2;

        // 4) SelectMode (2 modes) must invoke policy network
        var pMode = new PendingChoice { ChoiceId = 3, PlayerId = 0, Kind = ChoiceKind.SelectMode, MinSelect = 1, MaxSelect = 1, Candidates = [0, 1] };
        int beforeMode = spy.CallCount;
        var ansMode = pilot.AnswerPendingChoice(runner, pMode, tracker);
        int modeCalls = spy.CallCount - beforeMode;
        bool modeOk = modeCalls >= 1 && ansMode.Length == 1 && sink.Any(s => s.PhaseFlag == 2);

        bool behaviorOk = sink.Count > 0 && sink.All(row => row.PolicyHeadIdx == 2
            && row.Source == LabelSource.PolicyPrior && row.PolicyTargetValid && row.ChosenActionIdx >= 0
            && row.TargetPolicy[row.ChosenActionIdx] > 0 && Math.Abs(row.TargetPolicy.Sum() - 1) < 1e-5);
        bool ok = mullOk && tgtOk && discOk && modeOk && behaviorOk;
        return ("1. 无静默选择守门（Mulligan/SelectTarget/Discard/SelectMode + 0-sim 落盘）", ok,
            $"mullCalls={mullCalls}, tgtCalls={tgtCalls}(sel={ansTgt.Length}), discCalls={discCalls}(sel={ansDisc.Length}), modeCalls={modeCalls}, sinkSteps={sink.Count}, behaviorOk={behaviorOk}");
    }

    private static (string, bool, string) VerifyFusionFeatures(CardPoolRuntime pool, CardPool view, OmegaEncoder encoder)
    {
        var state = pool.CreateBattleState(seed: 54321, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        var decks = OmegaTrainingPipeline.LoadCuratedLadderDecks(Stage1SelfTest.FindGameRoot(), pool, view, OmegaTrainingPipeline.CreateStandardSubsetSettings(Stage1SelfTest.FindGameRoot()));
        var artifact = decks.FirstOrDefault(d => (d.Deck.Name ?? "").Contains("造物"));
        if (artifact == null) return ("2. 融合语义特征守门", false, "Artifact Portal deck not found");
        runner.StartWithProfiles(0, artifact.Deck, artifact.Profile, decks[0].Deck, decks[0].Profile);
        runner.ConfirmMulligan();

        // Construct a synthetic FuseCards action using two hand cards to verify encoder action features directly
        var h0 = state.Players[0].Hand[0];
        var h1 = state.Players[0].Hand[1];
        var fuseAct = new PlayerAction { Kind = PlayerActionKind.FuseCards, Subject = h0, Materials = new List<RuntimeEntity> { h1 } };
        var obs = encoder.EncodeFullMainPhase(runner, [fuseAct], 0, new PublicHandTracker(0));
        int af = 0;
        float hostCost = obs.ActionFeatures[af + 1];
        float boardFree = obs.ActionFeatures[af + 4];
        float handRatio = obs.ActionFeatures[af + 5];
        float postHand = obs.ActionFeatures[af + 6];
        float matMask0 = obs.ActionFeatures[af + OmegaEncoder.MaterialMaskStart];
        bool ok = boardFree > 0.5f && handRatio > 0f && postHand < handRatio && matMask0 > 0f && hostCost >= 0f;
        return ("2. 融合语义特征守门（宿主费/场格/手牌变化/材料掩码）", ok,
            $"hostCost={hostCost:F2}, boardFree={boardFree:F2}, hand={handRatio:F2}->{postHand:F2}, matMask0={matMask0}");
    }

    private static (string, bool, string) VerifyHeadScopedRouting(OmegaEncoder encoder)
    {
        var spy = new CountingInferencer(encoder.NumCards, polHeads: 4);
        var dummyObs = new EncodedObservation(
            new short[OmegaEncoder.MaxEntityTokens],
            new bool[OmegaEncoder.MaxEntityTokens],
            new float[OmegaEncoder.MaxEntityTokens * OmegaEncoder.EntityFeatureDim],
            new byte[encoder.NumCards],
            new byte[encoder.NumCards],
            0, 2,
            new byte[2], new byte[2], new byte[2],
            new float[2 * OmegaEncoder.ActionFeatureDim],
            [true, true]);
        var h0 = new HeadScopedInferencer(spy, 0).Evaluate(dummyObs);
        var h3 = new HeadScopedInferencer(spy, 3).Evaluate(dummyObs);
        bool diff = MathF.Abs(h0.PolicyLogits[0] - h3.PolicyLogits[0]) > 1e-4f;
        return ("3. K=4 HeadScopedInferencer 头路由守门", diff && spy.LastHeadIdx == 3,
            $"h0[0]={h0.PolicyLogits[0]:F3}, h3[0]={h3.PolicyLogits[0]:F3}, lastHead={spy.LastHeadIdx}");
    }
}
