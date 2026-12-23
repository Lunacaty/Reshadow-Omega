using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// On-policy controller: rank cached, visibly bound programs without replay,
// make exactly one neural decision, then reconcile the cursor with the actual
// accepted action. The interpreter never forces a teacher action here.
internal sealed class V8ZeroSearchStudent(
    V8StudentBridge model, string sessionId, V8ConstraintSolver solver, V8FragmentCache cache)
    : IV8FallbackController
{
    private readonly V8PlanExecutor _validator = new();
    private V8PolicyGraph _plan;
    private V8PlanCursor _cursor;
    private V8PlanCursor _proposed;
    public int RankCalls { get; private set; }
    public int AcceptedMatches { get; private set; }
    public int Deviations { get; private set; }
    public int DecodedCandidates { get; private set; }
    public int DecodedSelections { get; private set; }
    public int DecodedAgreement { get; private set; }

    public int ChooseActionIndex(MatchRunner runner, List<PlayerAction> legal, Random rng)
    {
        int actor = runner.ActivePlayer;
        var view = V8SampleSerializer.CaptureActorObservableState(runner.State, actor);
        var actions = V8SampleSerializer.CaptureLegalActions(runner.State, legal);
        int[] expected = Array.Empty<int>();
        for (int attempt = 0; attempt < 2; attempt++)
        {
            if (_plan == null)
            {
                var proposals = solver.BindCandidatesOnline(runner, actor, cache, maxCandidates: 6, replayFirstAction: false)
                    .Select(x => x.Plan).ToList();
                var learned = model.Construct(runner,solver,sessionId,verify:false,limit:2);
                DecodedCandidates += learned.Count;
                proposals.AddRange(learned.Select(x => x.Plan));
                if (proposals.Count == 0) break;
                var (_, index) = model.RankCandidates(view, proposals, new(), actions, sessionId);
                RankCalls++;
                _plan = proposals[index];
                if (_plan.PlanId.StartsWith("neural_pair_", StringComparison.Ordinal)) DecodedSelections++;
                _cursor = new() { PlanId = _plan.PlanId, ReplanCount = Deviations };
            }
            _proposed = _cursor.Clone();
            var parsed = _validator.SelectAction(runner, actor, _plan, _proposed, legal, new Random(1));
            if (!parsed.UsedFallback)
            {
                expected = parsed.EquivIndices;
                break;
            }
            _plan = null;
            _cursor = _proposed = null;
        }
        int chosen = model.QueryAct(view, _plan, _cursor, actions, sessionId).ActionIndex;
        if (!expected.Contains(chosen)) _proposed = null;
        return chosen;
    }

    internal void Confirm(bool accepted)
    {
        if (accepted && _proposed != null)
        {
            _cursor = _proposed;
            AcceptedMatches++;
            if (_plan?.PlanId.StartsWith("neural_pair_", StringComparison.Ordinal)==true) DecodedAgreement++;
        }
        else
        {
            _cursor = null;
            _plan = null;
            Deviations++;
        }
        _proposed = null;
    }

    public int[] ChoosePendingChoice(MatchRunner runner, PendingChoice prompt, Random rng)
    {
        var menu = V8PromptMenu.Create(prompt, runner.State);
        var view = V8SampleSerializer.CaptureActorObservableState(runner.State, prompt.PlayerId);
        int index = model.QueryAct(view, _plan, _cursor, menu.Features, sessionId).ActionIndex;
        return menu.Choices[index];
    }
}
