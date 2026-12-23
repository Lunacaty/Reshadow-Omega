using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V8;

// The only input here is a set of legal constructed decks. No game, action,
// archetype, outcome, player/draw preference, benchmark or priority is loaded.
internal static class V8ExperimentRoster
{
    internal static List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> Load(
        CardPoolRuntime pool, string dir)
    {
        var view = pool.ToCardPoolView();
        var rows = new List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)>();
        foreach (var file in Directory.GetFiles(dir, "*.deck.json").OrderBy(Path.GetFileName, StringComparer.Ordinal))
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(file));
            var root = doc.RootElement;
            string key = $"constructed_{rows.Count:D2}";
            var deck = new ConstructedDeck
            {
                DeckId = key, Name = key, PoolId = pool.PoolId,
                LeaderClan = root.GetProperty("leader_clan").GetString(),
                Cards = root.GetProperty("cards").EnumerateArray()
                    .Select(x => (cardId: x.GetProperty("card_id").GetInt32(), count: x.GetProperty("count").GetInt32()))
                    .OrderBy(x => x.cardId).ToList()
            };
            if (deck.Cards.Any(x => x.count <= 0 || !pool.AllCards.ContainsKey(x.cardId)) ||
                deck.Cards.Select(x => x.cardId).Distinct().Count() != deck.Cards.Count)
                throw new InvalidDataException("Invalid card count/identity or duplicate row in constructed deck.");
            var profile = DeckRuleResolver.ResolveAndValidate(deck, view);
            if (!profile.IsValid)
                throw new InvalidDataException($"Illegal deck in roster: {key}");
            rows.Add((key, deck, profile));
        }
        if (rows.Count < 2 || rows.Select(x => V8RouteArchive.Deck(x.Deck)).Distinct().Count() != rows.Count)
            throw new InvalidDataException("Need at least two different valid deck lists.");
        return rows;
    }

    internal static int Offset()
    {
        var value = Environment.GetEnvironmentVariable("V8_ROOT_START");
        if (value == null) return 0;
        if (!int.TryParse(value, out int n) || n < 0 || n > 1_000_000)
            throw new InvalidDataException("Invalid deterministic shard offset");
        return n;
    }

    internal static void Progress(int count, int total, int compared, int truncated, int pairs)
    {
        if (Environment.GetEnvironmentVariable("V8_REPORT_ROOTS") != "1") return;
        Console.WriteLine($"[v8-root] completed={count} total={total} compared={compared} truncated={truncated} pairs={pairs}");
    }
}
