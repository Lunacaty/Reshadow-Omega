using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V10;

// Opt-in offline collection for both seats. This never runs in the game UI.
// Full native teacher proposals and incremental network actions must not mix indices.
internal sealed class V12Coverage
{
    private readonly V10SymbolicTeacher[] _teacher;
    internal V12Coverage(V10SymbolicTeacher.AstKnowledge kb)
    {
        // No dependence on private deal, lane or program identity.
        _teacher = [new(kb, 0, 120361, solverBudget:120), new(kb, 1, 120362, solverBudget:120)];
    }

    internal V10ActionAdapter TryFinish(V9MatchWorld w, int actor)
    {
        if (w.Runner.Phase != MatchPhase.Playing || w.State.ActivePlayer != actor ||
            w.State.PlayerTurnNumber(actor) < 4) return null;
        // Preserve incremental handling for large multi-select prompts. FullMenu
        // otherwise enumerates every permutation before the teacher gets a vote.
        if (w.Runner.PendingChoice is {} prompt)
        {
            int n = prompt.Candidates.Distinct().Count();
            bool ordered = V9MatchWorld.Ordered(prompt,w.Runner);
            long count = 1, level = 1;
            for (int d=1; d<=Math.Min(n,prompt.MaxSelect); d++)
            {
                level = level*(n-d+1)/(ordered ? 1 : d);
                count += level;
                if (count>1024) return null;
            }
        }
        if (!w.PrepareDecision(emitLegacyOpponentRows:false, incrementalAr:false) ||
            w.CurrentActor!=actor) throw new InvalidDataException("V12 native menu unavailable");
        int native = _teacher[actor].TryExactLethalOnly(w,out _);
        if (native<0) return null;
        if (native>=w.ActionCount) throw new InvalidDataException("V12 native choice out of range");
        // The adapter commits exactly this action on the same native menu, including
        // prompt choices. The single synthetic wire option never reaches an actor network.
        return Bind(native,w.CurrentObs);
    }

    private static V10ActionAdapter Bind(int native,V9EncodedObservation obs)
    {
        var marker = new V10ActionOption(V10ActionStep.NativeAlternative,-1,-1,Opt15:12f);
        return new V10ActionAdapter(new[] { (native, new[] { marker }) }, obs);
    }

    // Exercise the real adapter and binary writer on fabricated rows only.
    internal static int Contract(Action<BinaryWriter,V10ActionOption> write)
    {
        using var output = new BinaryWriter(Console.OpenStandardOutput());
        foreach (bool prompt in new[] {false,true})
        {
            var obs = new V9EncodedObservation { IsChoicePrompt=prompt, ActionCount=5,
                SubjectIdx=new int[5], TargetIdx=new int[5], ActionRules=new int[5],
                ProductRules=new int[5] };
            int target = prompt ? 4 : 2;
            var adapter = Bind(target,obs);
            if (adapter.Options.Count!=1 || !adapter.NativeIndicesAt(0).SequenceEqual(new[] {target}))
                throw new InvalidDataException("Incorrect teacher support");
            write(output,adapter.Options[0]);
            if (adapter.Pick(0)!=target) throw new InvalidDataException("Incorrect teacher binding");
        }
        return 0;
    }

    // Private protocol extension for --v12-coverage only. Bit 2 in the offline
    // AST roles signals a generator. The actor wire and its logits are unchanged.
    internal static void MarkProducers(V9Debt.Atlas atlas, V9MatchWorld w, V106ConditionProbe.ProbeResult p)
    {
        var hand = w.State.Players[w.CurrentActor].Hand;
        for (int i=0;i<hand.Count;i++)
            if (p.HandAstRole[i]>=0 && hand[i].Def!=null &&
                atlas.Faces.TryGetValue(hand[i].Def.CardId,out var f) && f.Makes>0)
                p.HandAstRole[i] |= 4;
    }
}
