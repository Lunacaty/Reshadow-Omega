using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// The real controller sees its own prefix. A re-determinized opponent must
// not recover its original private hand via a GRU snapshot, so maintain a
// second stream with private zones redacted and no private action menu.
internal sealed class V8PrefixStreams(MatchRunner runner, Random rng,
    IV8FallbackController seat0, IV8FallbackController seat1,
    V8StudentBridge net0, V8StudentBridge net1, string p0, string p1, V8ReplayTape tape = null)
{
    public List<V8ActorStateSnapshot>[] States { get; } = [new(), new()];
    private V8StudentBridge Bridge(int seat) => seat == 0 ? net0 : net1;
    private IV8FallbackController Controller(int seat) => seat == 0 ? seat0 : seat1;
    public bool HasHistory(int seat) => Bridge(seat) != null && States[seat].Count != 0;
    public string PublicSession(int seat) => (seat == 0 ? p0 : p1) + "_public";

    private void Record(int seat)
    {
        var state = V8SampleSerializer.CaptureActorObservableState(runner.State, seat);
        States[seat].Add(state);
        if (Bridge(seat) == null) return;
        var visible = state.VisibleEntities.Where(e => e.Zone is "board" or "crest" or "hand_revealed").ToList();
        Bridge(seat).QueryAct(state with { VisibleEntities = visible }, null, null,
            new() { new(0, "observe", -1, -1, -1, -1, 0, 0) }, PublicSession(seat));
    }

    public bool Drain()
    {
        int limit = 0;
        while (runner.PendingChoice is { } p)
        {
            if (++limit > 64) return false;
            int[] selected = Controller(p.PlayerId).ChoosePendingChoice(runner, p, rng);
            Record(p.PlayerId);
            tape?.RecordChoice(runner, p, selected);
            if (!V8PromptMenu.Submit(runner, p, selected)) return false;
        }
        return true;
    }

    internal static PendingChoice MulliganPrompt(MatchRunner current, int seat)
    {
        var hand = current.State.Players[seat].Hand;
        return new() { PlayerId = seat, Kind = ChoiceKind.Mulligan, MinSelect = 0,
            MaxSelect = hand.Count, Candidates = hand.Select(e => e.EntityId).ToList() };
    }

    public void Mulligan()
    {
        if (runner.Phase != MatchPhase.Mulligan) return;
        for (int seat = 0; seat < 2; seat++)
        {
            var hand = runner.State.Players[seat].Hand;
            var prompt = MulliganPrompt(runner, seat);
            var selected = Controller(seat).ChoosePendingChoice(runner, prompt, rng);
            Record(seat);
            tape?.RecordChoice(runner, prompt, selected, mulligan: true);
            runner.Mulligan(seat, hand.Where(e => selected.Contains(e.EntityId)).ToArray());
        }
    }

    public bool Decide(List<PlayerAction> legal)
    {
        int seat = runner.ActivePlayer;
        int index = Controller(seat).ChooseActionIndex(runner, legal, rng);
        Record(seat);
        tape?.RecordDecision(runner, legal, index);
        bool accepted = runner.Execute(legal[index]);
        if (Controller(seat) is V8ZeroSearchStudent student) student.Confirm(accepted);
        return accepted;
    }
}
