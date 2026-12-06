using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;
using System.Text.Json;
using System.Collections.Immutable;

namespace ShadowverseFan.DeckSearch.Omega;

// First experimental model: exchangeable draws from a mixture of whole legal rosters.
// Histories with ambiguous deck provenance remain on the established sampler.
internal sealed class OpponentRosterBelief
{
    private readonly (Candidate Candidate, double Weight)[] _rosters;
    private readonly Dictionary<string, (Dictionary<int, int> Counts, int Total, int[] CardIds)> _deckCounts;

    internal OpponentRosterBelief(IEnumerable<Candidate> candidates)
        : this(candidates.Select(c => (c, 1.0))) { }

    internal OpponentRosterBelief(IEnumerable<(Candidate Candidate, double Weight)> candidates)
    {
        _rosters = candidates.GroupBy(x => x.Candidate.Key, StringComparer.Ordinal)
            .Select(group => (group.First().Candidate, Weight: group.Sum(x => x.Weight)))
            .OrderBy(x => x.Candidate.Key, StringComparer.Ordinal).ToArray();
        _deckCounts = _rosters.ToDictionary(x => x.Candidate.Key, x =>
        {
            var cards = x.Candidate.Deck.Cards.ToDictionary(card => card.cardId, card => card.count);
            return (cards, cards.Values.Sum(), cards.Keys.Order().ToArray());
        }, StringComparer.Ordinal);
        if (_rosters.Length == 0 || _rosters.Any(x => !double.IsFinite(x.Weight) || x.Weight <= 0))
            throw new InvalidDataException("The public roster requires finite positive prior weights.");
    }

    private sealed record RosterEntry(ConstructedDeck Deck, double Weight);

    internal OpponentRosterBelief WithUnknownVariants(CardPoolRuntime pool, SearchSettings settings,
        IReadOnlyDictionary<int, CardSemanticProfile> profiles, IReadOnlyList<Candidate> holdout, int perClan = 64)
    {
        var result = new List<(Candidate, double)>();
        foreach (var group in _rosters.GroupBy(x => x.Candidate.Deck.LeaderClan).OrderBy(x => x.Key, StringComparer.Ordinal))
        {
            double mass = group.Sum(x => x.Weight);
            result.AddRange(group.Select(x => (x.Candidate, .8 * x.Weight / mass)));
            var generator = new SynergyDeckGenerator(pool, pool.ToCardPoolView(),
                new AiSettings { Id = "unknown-" + group.Key, LeaderClan = group.Key, IncludeNeutral = true }, profiles);
            var rng = new Random(Seeds.Combine(settings.Seed, group.First().Candidate.Deck.Cards.Sum(c => c.cardId % 100003)));
            var unknown = new Dictionary<string, Candidate>(StringComparer.Ordinal);
            for (int attempt = 0; attempt < perClan * 20 && unknown.Count < perClan; attempt++)
            {
                var candidate = generator.SampleTabulaRasa(rng, rng.NextDouble(), rng.NextDouble());
                if (candidate == null || holdout.Any(h => OmegaTransferStudy.Overlap(h.Deck, candidate.Deck) >= .85)) continue;
                string key = "unknown:" + OmegaEvidence.DeckKey(candidate.Deck);
                unknown.TryAdd(key, candidate with { Key = key });
            }
            if (unknown.Count == 0) throw new InvalidDataException("No isolated unknown roster variants could be frozen.");
            result.AddRange(unknown.Values.Select(candidate => (candidate, .2 / unknown.Count)));
        }
        return new(result);
    }

    internal object Snapshot() => _rosters.Select(x => new { roster = x.Candidate.Key,
        deck = OmegaEvidence.DescribeDeck(x.Candidate), prior = x.Weight }).ToArray();

    internal static OpponentRosterBelief Load(string path, CardPool pool, IReadOnlyList<Candidate> holdout)
    {
        var roster = JsonSerializer.Deserialize<RosterEntry[]>(File.ReadAllText(path), SearchSettings.JsonOptions)
            ?? throw new InvalidDataException("The public roster is missing.");
        return new OpponentRosterBelief(roster.Select(entry =>
        {
            if (entry.Deck == null || !double.IsFinite(entry.Weight) || entry.Weight <= 0)
                throw new InvalidDataException("Each public roster row needs a deck and positive prior weight.");
            if (holdout.Any(d => OmegaTransferStudy.Overlap(d.Deck, entry.Deck) >= 0.85))
                throw new InvalidDataException("A public roster deck is too close to a held-out deck.");
            return (OmegaTransferStudy.ToCandidate(entry.Deck, pool), entry.Weight);
        }));
    }

    private static double LogBinom(int n, int k)
    {
        if (k < 0 || k > n) return double.NegativeInfinity;
        if (k == 0 || k == n) return 0.0;
        if (k > n - k) k = n - k;
        double acc = 0.0;
        for (int i = 1; i <= k; i++)
            acc += Math.Log(n - k + i) - Math.Log(i);
        return acc;
    }

    internal Hypothesis[] Condition(string clan, IReadOnlyDictionary<int, int> reveals, int remaining,
        IReadOnlyDictionary<string, double> actionEvidence = null)
    {
        var hypotheses = new List<Hypothesis>();
        int totalRevealed = reveals.Values.Sum();
        foreach (var (candidate, weight) in _rosters)
        {
            if (!string.Equals(candidate.Deck.LeaderClan, clan, StringComparison.Ordinal)) continue;
            var (cards, totalDeck, cardIds) = _deckCounts[candidate.Key];
            if (reveals.Any(r => cards.GetValueOrDefault(r.Key) < r.Value)) continue;
            // 无放回超几何对数似然：sum_i log C(n_i, k_i) - log C(N, K)
            double hyperLogLik = -LogBinom(totalDeck, totalRevealed);
            foreach (var (id, exposed) in reveals)
                hyperLogLik += LogBinom(cards[id], exposed);
            if (totalDeck - totalRevealed != remaining) continue;
            hypotheses.Add(new(candidate.Key, cardIds
                .SelectMany(id => Enumerable.Repeat(id, cards[id] - reveals.GetValueOrDefault(id))).ToArray(),
                Math.Log(weight) + hyperLogLik + (actionEvidence?.GetValueOrDefault(candidate.Key) ?? 0)));
        }
        return hypotheses.ToArray();
    }

    /// <summary>
    /// 基于当前环境花名册先验与对手已公开牌（严格遵守战争迷雾，绝不读取未公开暗手/牌库），
    /// 用无放回超几何贝叶斯后验计算对手剩余牌库+暗手中每张卡的期望张数分布，供 0-搜索裸网或搜索先验直接使用。
    /// 若对手已打出任何不在花名册支持域内的牌，返回 null 以无缝回退至神经网络静态信念头。
    /// </summary>
    internal float[] ComputeExpectedRemainingDeckPosterior(BattleState state, int viewer, OmegaEncoder encoder,
        PublicHandTracker tracker = null)
    {
        var foe = state.Players[1 - viewer];
        // 249.md 4.1 修复：牌库被替换后（如撒旦/启示）立即退出，不再沿用过期初始牌表后验
        if (foe.ReplacedDeckEpoch > 0) return null;
        string clan = foe.Leader?.Def?.Clan.Name;
        if (string.IsNullOrEmpty(clan)) return null;

        // 仅统计严格公开且源自初始构筑的敌方牌（Board / Cemetery / Banished / 已明牌 ExArea / 已明牌 Hand）
        var reveals = new Dictionary<int, int>();
        void AddReveal(RuntimeEntity e)
        {
            if (e?.Def == null || !e.IsOriginFromDeck) return;
            int cid = (e.OriginalDef ?? e.Def).CardId;
            reveals[cid] = reveals.GetValueOrDefault(cid) + 1;
        }
        foreach (var e in foe.Board) AddReveal(e);
        foreach (var e in foe.Cemetery) AddReveal(e);
        foreach (var e in foe.Banished) AddReveal(e);
        // 261.md 1.1 修复：严禁读取 foe.FuseMaterial（BattleState.Clone.cs:187-200 明确规定融合素材始终为暗置手牌，读取属于战争迷雾泄露）
        foreach (var e in foe.ExArea) if (e.IsRevealed) AddReveal(e);
        var slots = tracker?.SnapshotHandViews(state);
        for (int i = 0; i < foe.Hand.Count; i++)
        {
            var fh = foe.Hand[i];
            if (fh.IsRevealed) AddReveal(fh);
            // 249.md 4.1 修复：严禁读取未明牌对手手牌的 fh.IsOriginFromDeck，仅依赖公开追踪器槽位信息
            else if (slots != null && i < slots.Length && slots[i].OriginalDeckCardId is { } knownCid)
                reveals[knownCid] = reveals.GetValueOrDefault(knownCid) + 1;
        }

        int totalRevealed = reveals.Values.Sum();
        var matched = new List<(Dictionary<int, int> Remaining, double LogWeight)>();
        foreach (var (candidate, weight) in _rosters)
        {
            if (!string.Equals(candidate.Deck.LeaderClan, clan, StringComparison.Ordinal)) continue;
            var (cards, totalDeck, _) = _deckCounts[candidate.Key];
            if (totalRevealed > totalDeck) continue;
            bool ok = true;
            double hyperLogLik = -LogBinom(totalDeck, totalRevealed);
            foreach (var (id, exposed) in reveals)
            {
                int copies = cards.GetValueOrDefault(id);
                if (copies < exposed) { ok = false; break; }
                hyperLogLik += LogBinom(copies, exposed);
            }
            if (!ok) continue;
            matched.Add((cards, Math.Log(weight) + hyperLogLik));
        }
        if (matched.Count == 0) return null;

        double maxLog = matched.Max(m => m.LogWeight);
        double sumW = 0.0;
        var probs = new double[matched.Count];
        for (int i = 0; i < matched.Count; i++)
        {
            probs[i] = Math.Exp(matched[i].LogWeight - maxLog);
            sumW += probs[i];
        }
        if (sumW <= 0.0 || !double.IsFinite(sumW)) return null;

        var posterior = new float[encoder.NumCards];
        for (int i = 0; i < matched.Count; i++)
        {
            float p = (float)(probs[i] / sumW);
            if (p <= 1e-7f) continue;
            foreach (var (cid, copies) in matched[i].Remaining)
            {
                int rem = copies - reveals.GetValueOrDefault(cid);
                if (rem > 0 && encoder.CardIdToIndex.TryGetValue(cid, out int idx))
                    posterior[idx] += p * rem;
            }
        }
        return posterior;
    }

    internal sealed record Hypothesis(string RosterKey, int[] RemainingCards, double LogWeight);

    internal sealed record ParticlePosterior(OmegaParticleFilter<OmegaRosterWorld> Filter, string FallbackReason,
        int Replays, string ObservationDigest);

    internal sealed class IncrementalFilter(OpponentRosterBelief roster, IReadOnlyList<int> generatedDomain,
        int count = 32, bool batchHistoricalPolicy = false)
    {
        private PublicHandTracker _tracker;
        private string _digest;
        private ParticlePosterior _posterior;

        internal ParticlePosterior Update(BattleState state, int viewer, PublicHandTracker tracker)
            => UpdateAsync(state, viewer, tracker).GetAwaiter().GetResult();

        internal async Task<ParticlePosterior> UpdateAsync(BattleState state, int viewer, PublicHandTracker tracker)
        {
            tracker.Sync(state);
            bool sameTracker = ReferenceEquals(_tracker, tracker);
            var history = tracker.BeliefHistory;
            if (sameTracker && _digest == history.Digest && _posterior != null) return _posterior;
            _tracker = tracker;
            _digest = history.Digest;
            var foe = state.Players[1 - viewer];
            if (foe.ExArea.Any(e => !e.IsRevealed) || history.LastSequence == 0)
                return _posterior = new(null, "unsupported-extra-zone-or-missing-initialization", 0, _digest);

            ParticlePosterior result = null;
            if (sameTracker && _posterior?.Filter is { } existing && existing.LastSequence <= history.LastSequence)
            {
                bool supported = true;
                foreach (var observation in history.Events.Skip((int)existing.LastSequence))
                {
                    if (observation.Kind == OmegaObservationKind.Action)
                        await tracker.PrimeParticleActionLikelihoodAsync(existing.Worlds.Select(world => world.World).ToArray(),
                            observation, batchHistoricalPolicy).ConfigureAwait(false);
                    if (!existing.Observe(observation.Sequence,
                        world => world.Transition(observation, generatedDomain, tracker.ParticleActionLikelihood)))
                    {
                        supported = false;
                        break;
                    }
                }
                if (supported) result = _posterior with { ObservationDigest = _digest, Replays = 0 };
            }
            int seed = Seeds.Combine(Seeds.Combine(9471, state.TurnNumber), unchecked((int)history.LastSequence));
            result ??= await roster.ConditionParticlesAsync(foe.Leader?.Def?.Clan.Name, history, count, seed,
                generatedDomain, tracker.ParticleActionLikelihood,
                (worlds, observation) => tracker.PrimeParticleActionLikelihoodAsync(worlds, observation, batchHistoricalPolicy),
                minAttempt: 0).ConfigureAwait(false);
            var slots = tracker.SnapshotHandViews(state);
            var keys = slots.Select(s => SlotKey(s.EntityId, s.EntrySerial)).ToHashSet(StringComparer.Ordinal);
            if (result.Filter != null && result.Filter.Worlds.Any(w => w.World.DeckCount != foe.Deck.Count ||
                !keys.SetEquals(w.World.Hand.Keys) || slots.Any(s => s.KnownCardId is { } known &&
                    w.World.Hand[SlotKey(s.EntityId, s.EntrySerial)].Card != known)))
                result = new(null, "public-zone-count-or-slot-mismatch", result.Replays, _digest);
            return _posterior = result;
        }
    }

    internal ParticlePosterior ConditionParticles(string clan, OmegaPublicHistory history, int count, int seed,
        IReadOnlyList<int> generatedDomain,
        Func<OmegaRosterWorld, OmegaPublicObservation, double> likelihood = null)
        => ConditionParticlesAsync(clan, history, count, seed, generatedDomain, likelihood, null).GetAwaiter().GetResult();

    private async Task<ParticlePosterior> ConditionParticlesAsync(string clan, OmegaPublicHistory history, int count, int seed,
        IReadOnlyList<int> generatedDomain, Func<OmegaRosterWorld, OmegaPublicObservation, double> likelihood,
        Func<IReadOnlyList<OmegaRosterWorld>, OmegaPublicObservation, Task> primeLikelihood, int minAttempt = 0)
    {
        if (count is < 1 or > 4096) throw new ArgumentOutOfRangeException(nameof(count));
        var unsupported = history.Events.FirstOrDefault(observation => observation.Kind == OmegaObservationKind.Unsupported);
        if (unsupported != null)
            return new(null, unsupported.Detail ?? "unsupported-public-transition", 0, history.Digest);
        var prior = _rosters.Where(x => string.Equals(x.Candidate.Deck.LeaderClan, clan, StringComparison.Ordinal))
            .Select(x => new OmegaWeightedWorld<OmegaRosterWorld>(new(x.Candidate.Key,
                x.Candidate.Deck.Cards.ToImmutableDictionary(c => c.cardId, c => c.count),
                x.Candidate.Deck.Cards.OrderBy(c => c.cardId).SelectMany(c => Enumerable.Repeat(
                    new OmegaParticleCard(c.cardId, OmegaCardOrigin.Original, 0), c.count)).ToImmutableArray(),
                ImmutableDictionary<string, OmegaParticleCard>.Empty, ImmutableDictionary<string, OmegaParticleCard>.Empty), x.Weight)).ToArray();
        if (prior.Length == 0) return new(null, "no-prior-roster", 0, history.Digest);
        var revealedSlots = history.Events.Where(o => o.Slot != null && o.Card != null &&
            o.Kind is OmegaObservationKind.Reveal or OmegaObservationKind.LeaveHand)
            .GroupBy(o => o.Slot, StringComparer.Ordinal).ToDictionary(g => g.Key, g => g.First().Card.Value, StringComparer.Ordinal);
        for (int attempt = minAttempt; attempt < 3; attempt++)
        {
            var filter = new OmegaParticleFilter<OmegaRosterWorld>(prior, world => world.Key,
                Math.Min(16384, count * (1 << (attempt * 2))), Seeds.Combine(seed, 9411 + attempt));
            bool supported = true;
            foreach (var observation in history.Events)
            {
                if (observation.Kind == OmegaObservationKind.Action && primeLikelihood != null)
                    await primeLikelihood(filter.Worlds.Select(world => world.World).ToArray(), observation).ConfigureAwait(false);
                if (!filter.Observe(observation.Sequence,
                    world => world.Transition(observation, generatedDomain, likelihood,
                        observation.Kind == OmegaObservationKind.Draw && revealedSlots.TryGetValue(observation.Slot, out int card) ? card : null)))
                {
                    supported = false;
                    if (observation.Kind == OmegaObservationKind.Unsupported)
                        return new(null, observation.Detail ?? "unsupported-public-transition", attempt, history.Digest);
                    break;
                }
            }
            if (supported) return new(filter, null, attempt, history.Digest);
        }
        return new(null, "history-outside-particle-support", 3, history.Digest);
    }

    internal static OmegaHiddenWorld SampleParticles(ParticlePosterior posterior, int seed,
        IReadOnlyList<PublicSlotView> slots, Func<int, CardDef> resolve, out OmegaRosterWorld selected,
        IReadOnlyList<double> reweighted = null)
    {
        var rng = new Random(Seeds.Combine(seed, 9497));
        var worlds = posterior.Filter.Worlds;
        double total = reweighted?.Sum() ?? 1.0;
        int index = 0;
        if (total > 0 && double.IsFinite(total))
        {
            double point = rng.NextDouble() * total;
            while (index + 1 < worlds.Count && (point -= reweighted?[index] ?? worlds[index].Weight) >= 0) index++;
        }
        else
            index = rng.Next(worlds.Count);
        selected = worlds[index].World;
        var world = selected;
        var deck = world.Deck.ToArray();
        rng.Shuffle(deck);
        var ordered = selected.KnownTop.Concat(deck).Concat(selected.KnownBottom).Select(c => resolve(c.Card)).ToArray();
        return new(slots.Where(s => !s.IsCurrentlyRevealed).Select(s => new OmegaHiddenHand(s.SlotIndex,
            resolve(world.Hand[SlotKey(s.EntityId, s.EntrySerial)].Card), s.SpellboostCountReceived, s.FuseCountOnSlot,
            world.Hand[SlotKey(s.EntityId, s.EntrySerial)].DrawEpoch)).ToArray(), ordered);
    }

    internal static string SlotKey(int entity, int entry) => $"{entity}:{entry}";

    internal static OmegaHiddenWorld Sample(IReadOnlyList<Hypothesis> hypotheses, int handCount, int seed,
        IReadOnlyList<PublicSlotView> slots, Func<int, CardDef> resolve)
    {
        var rng = new Random(Seeds.Combine(seed, 9427));
        double max = hypotheses.Max(h => h.LogWeight);
        var weights = hypotheses.Select(h => Math.Exp(h.LogWeight - max)).ToArray();
        double cursor = rng.NextDouble() * weights.Sum();
        int selected = 0;
        while (selected < weights.Length - 1 && (cursor -= weights[selected]) >= 0) selected++;
        var remaining = (int[])hypotheses[selected].RemainingCards.Clone();
        rng.Shuffle(remaining);
        var hand = new OmegaHiddenHand[handCount];
        for (int i = 0; i < hand.Length; i++)
        {
            var slot = slots[i];
            hand[i] = new(i, resolve(remaining[i]), slot.SpellboostCountReceived, slot.FuseCountOnSlot);
        }
        return new(hand, remaining.Skip(handCount).Select(resolve).ToArray());
    }
}
