using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.Omega;

internal sealed record ClosePrefix(int CollectionSeed, int MatchSeed, int FirstPlayer, int Deck0, int Deck1,
    int Viewer, int CaptureSeed, float WinScore, long Lineage, string DeckPair, string StateHash,
    OmegaReplayEvent[] Events);
internal sealed record ClosePrefixPool(string Protocol, string EngineHash, string RosterHash, ClosePrefix[] Prefixes);

internal static class OmegaClosePrefixes
{
    internal const int Capacity = 2048;

    internal static ClosePrefix[] Load(string path, string engineHash, string rosterHash)
    {
        var saved = JsonSerializer.Deserialize<ClosePrefixPool>(File.ReadAllText(path), SearchSettings.JsonOptions);
        if (saved?.Protocol != "omega-close-prefix-v1" || saved.EngineHash != engineHash ||
            saved.RosterHash != rosterHash || saved.Prefixes is not { Length: <= Capacity }
            || saved.Prefixes.Any(prefix => prefix == null))
            throw new InvalidDataException("Close-state pool does not match the engine and training roster.");
        return saved.Prefixes;
    }

    internal static string StateHash(BattleState state) => OmegaEvidence.Fingerprint(new
    {
        publicA = OmegaHistoryPilot.ComputePublicStateHash(state, 0),
        publicB = OmegaHistoryPilot.ComputePublicStateHash(state, 1),
        cards = state.Players.Select(player => new
        {
            hand = player.Hand.Select(card => new { card.EntityId, CardId = card.Def?.CardId }),
            deck = player.Deck.Select(card => new { card.EntityId, CardId = card.Def?.CardId }),
        }),
    });

    internal static (MatchRunner Runner, PublicHandTracker[] Trackers) Restore(
        CardPoolRuntime pool, CardPool view, ConstructedDeck[] decks, ClosePrefix prefix,
        object createStateLock = null, EffectiveDeckProfile[] resolvedDecks = null)
    {
        if ((uint)prefix.Deck0 >= decks.Length || (uint)prefix.Deck1 >= decks.Length ||
            prefix.FirstPlayer is not (0 or 1) || prefix.Viewer is not (0 or 1) || prefix.Events is not { Length: > 0 })
            throw new InvalidDataException("Invalid close-state prefix metadata.");
        if (prefix.Events.Any(step => step == null || (step.Kind != "action" && step.Values == null)))
            throw new InvalidDataException("Invalid close-state prefix replay event.");
        var d0 = decks[prefix.Deck0];
        var d1 = decks[prefix.Deck1];
        BattleState state;
        if (createStateLock != null)
        {
            lock (createStateLock)
                state = pool.CreateBattleState(prefix.MatchSeed, view, loadInstalledContent: false, captureBattleLogs: false);
        }
        else
        {
            state = pool.CreateBattleState(prefix.MatchSeed, view, loadInstalledContent: false, captureBattleLogs: false);
        }
        var runner = new MatchRunner(state);
        var p0 = resolvedDecks != null ? resolvedDecks[prefix.Deck0] : DeckRuleResolver.ResolveAndValidate(d0, view);
        var p1 = resolvedDecks != null ? resolvedDecks[prefix.Deck1] : DeckRuleResolver.ResolveAndValidate(d1, view);
        runner.StartWithProfiles(prefix.FirstPlayer, d0, p0, d1, p1);
        var replay = new OmegaReplayTrace.ReplayAgent(prefix.Events);
        while (runner.PendingChoice is { } opening && !replay.Complete)
            if (!runner.SubmitChoice(opening.ChoiceId, replay.AnswerOpeningChoice(opening)))
                throw new InvalidDataException("Could not replay close-state opening choice.");
        var trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };
        foreach (var tracker in trackers) tracker.RecordPreMulliganHand(state);
        for (int seat = 0; seat < 2; seat++)
        {
            var returned = replay.Mulligan(state, seat).ToHashSet();
            runner.Mulligan(seat, state.Players[seat].Hand.Where(card => returned.Contains(card.EntityId)).ToArray());
        }
        runner.ConfirmMulligan();
        foreach (var tracker in trackers) tracker.RecordPostMulliganHand(state);
        while (!replay.Complete && runner.Phase != MatchPhase.Finished)
        {
            if (runner.PendingChoice is { } prompt)
            {
                PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64,
                    midAbilityPending: runner.PreAction == null);
                if (!runner.SubmitChoice(prompt.ChoiceId, replay.AnswerPendingChoice(runner, prompt)))
                    throw new InvalidDataException("Could not replay close-state pending choice.");
            }
            else
            {
                var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
                if (!runner.Execute(actions[replay.ChooseActionIndex(runner, actions, 0)]))
                    throw new InvalidDataException("Could not replay close-state action.");
            }
        }
        PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
        if (!replay.Complete || runner.Phase == MatchPhase.Finished || runner.IsWaitingForInput ||
            runner.ActivePlayer != prefix.Viewer || StateHash(state) != prefix.StateHash)
            throw new InvalidDataException("Close-state prefix did not restore an identical actionable snapshot.");
        return (runner, trackers);
    }

    private static bool ReplayEventsEqual(OmegaReplayEvent a, OmegaReplayEvent b)
    {
        if (ReferenceEquals(a, b)) return true;
        if (a == null || b == null) return false;
        if (a.Kind != b.Kind || a.Player != b.Player || a.Context != b.Context ||
            a.Action != b.Action || a.PlayedCardId != b.PlayedCardId)
            return false;
        if (a.Values == null && b.Values == null) return true;
        if (a.Values == null || b.Values == null || a.Values.Length != b.Values.Length) return false;
        for (int i = 0; i < a.Values.Length; i++)
            if (a.Values[i] != b.Values[i]) return false;
        return true;
    }

    /// <summary>
    /// 267.md P1-2：同一对局后续残局前缀复用已有 MatchRunner 与 PublicHandTracker 增量推进，
    /// 避免每次重新 Restore 导致 IncrementalFilter 的 ReferenceEquals 恒为 false。
    /// </summary>
    internal static bool TryAdvance(
        MatchRunner runner, PublicHandTracker[] trackers, ClosePrefix prev, ClosePrefix next)
    {
        if (runner == null || trackers == null || prev?.Events == null || next?.Events == null)
            return false;
        if (prev.Deck0 != next.Deck0 || prev.Deck1 != next.Deck1 ||
            prev.FirstPlayer != next.FirstPlayer || prev.MatchSeed != next.MatchSeed ||
            next.Events.Length < prev.Events.Length)
            return false;
        for (int i = 0; i < prev.Events.Length; i++)
            if (!ReplayEventsEqual(prev.Events[i], next.Events[i]))
                return false;
        if (next.Events.Length == prev.Events.Length)
            return runner.Phase != MatchPhase.Finished && !runner.IsWaitingForInput &&
                   runner.ActivePlayer == next.Viewer && StateHash(runner.State) == next.StateHash;
        var delta = new OmegaReplayEvent[next.Events.Length - prev.Events.Length];
        Array.Copy(next.Events, prev.Events.Length, delta, 0, delta.Length);
        var state = runner.State;
        var replay = new OmegaReplayTrace.ReplayAgent(delta);
        try
        {
            while (!replay.Complete && runner.Phase != MatchPhase.Finished)
            {
                if (runner.PendingChoice is { } prompt)
                {
                    PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64,
                        midAbilityPending: runner.PreAction == null);
                    if (!runner.SubmitChoice(prompt.ChoiceId, replay.AnswerPendingChoice(runner, prompt)))
                        return false;
                }
                else
                {
                    var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                    PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
                    if (!runner.Execute(actions[replay.ChooseActionIndex(runner, actions, 0)]))
                        return false;
                }
            }
            PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
            return replay.Complete && runner.Phase != MatchPhase.Finished && !runner.IsWaitingForInput &&
                   runner.ActivePlayer == next.Viewer && StateHash(state) == next.StateHash;
        }
        catch (Exception)
        {
            return false;
        }
    }
}
