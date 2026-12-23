using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// One engine-approved selectable set per logit, including the empty set when
// optional. Never truncate a prompt and silently pretend the result was legal.
internal sealed class V8PromptMenu
{
    public List<int[]> Choices { get; } = new();
    public List<V8LegalActionFeat> Features { get; } = new();

    public static V8PromptMenu Create(PendingChoice prompt, BattleState state)
    {
        var menu = new V8PromptMenu();
        var ids = prompt.Candidates.Distinct().ToArray();
        int min = Math.Max(0, prompt.MinSelect);
        int max = Math.Min(ids.Length, prompt.MaxSelect);
        var selection = new List<int>();
        void Visit(int from)
        {
            if (selection.Count >= min)
            {
                if (menu.Choices.Count >= 4096)
                    throw new InvalidDataException("V8 prompt set exceeds explicit enumeration budget.");
                var a = selection.ToArray();
                int first = a.Length != 0 ? a[0] : -1;
                int card = prompt.Kind == ChoiceKind.DiscoverCard ? first : -1;
                int entity = prompt.Kind is ChoiceKind.SelectTarget or ChoiceKind.Mulligan ? first : -1;
                menu.Features.Add(new(menu.Choices.Count, $"choice_{prompt.Kind}", entity, card,
                    -1, -1, a.Length, 0, a.ToList()));
                menu.Choices.Add(a);
            }
            if (selection.Count >= max) return;
            for (int i = from; i < ids.Length; i++)
            {
                selection.Add(ids[i]);
                Visit(i + 1);
                selection.RemoveAt(selection.Count - 1);
            }
        }
        Visit(0);
        if (menu.Choices.Count == 0) throw new InvalidDataException("No legal V8 choice set.");
        return menu;
    }

    public int Find(int[] chosen)
        => Choices.FindIndex(a => a.Order().SequenceEqual(chosen.Order()));

    public static bool Submit(MatchRunner runner, PendingChoice prompt, int[] chosen)
    {
        // SubmitChoice returns false ALSO on a successful terminal resolution.
        if (runner.PendingChoice?.ChoiceId != prompt.ChoiceId) return false;
        return runner.SubmitChoice(prompt.ChoiceId, chosen) ||
               (runner.Phase == MatchPhase.Finished && runner.Winner() != -1);
    }
}
