using System.Runtime.InteropServices;
using System.Text.Json;

namespace ShadowverseFan.DeckSearch.V8;

// One archived training prefix per distinct natural starting hand. No
// policy evaluation, rollouts, opponent substitution or terminal calls.
// Require exactly the bit fingerprint observed online before any result
// can be joined. The end-of-game entry cursor is not an input feature.
internal static class V8PanelPrefix
{
    internal static int Extract(string root,string source,string target,string table,
                               string rosterDir,string roster,string rules,int seed)
    {
        var pool=V8BlindBenchHarness.LoadStandardPool(root);
        var cards=V8ExperimentRoster.Load(pool,rosterDir);
        int n=cards.Count;
        if(n!=14 || V8RouteArchive.Roster(cards.Select(c=>c.Deck))!=roster ||
           V8RuleCompiler.Compile(pool).RulesHash!=rules)
            throw new InvalidDataException("prefix game content changed");
        var cells=V8BlindBenchHarness.OrderedCells(cards.Select(c=>c.Deck).ToArray())
            .Where(c=>V8BlindBenchHarness.ComputeDeckPairSplit(cards[c/2/n].Deck,cards[c/2%n].Deck)=="train").ToArray();
        var encoder=new V8WaveEncoder(table);
        var seen=new HashSet<int>();
        using var output=new BinaryWriter(new FileStream(target,FileMode.CreateNew,FileAccess.Write));
        foreach(string text in File.ReadLines(source))
        {
            using var doc=JsonDocument.Parse(text);
            var p=doc.RootElement;
            int Key(string k)=>p.GetProperty(k).GetInt32();
            int i=Key("index"),cell=cells[i%cells.Length],draw=V8Seeds.Mix(seed,i,0x7A16);
            if(!seen.Add(i) || Key("shuffle")!=draw || Key("d0")!=cell/2/n ||
               Key("d1")!=cell/2%n || Key("first")!=cell%2)
                throw new InvalidDataException("wrong training prefix "+i);
            var lane=new V8Wave.Lane(pool,cards,i*4,cell,draw,384,false);
            foreach(var row in p.GetProperty("prefix").EnumerateArray())
            {
                if(!lane.Ready() || lane.Main!=row[0].GetInt32() || lane.Actor!=row[1].GetInt32() ||
                    lane.Actions.Count!=row[2].GetInt32() || (lane.P!=null)!=row[4].GetBoolean())
                    throw new InvalidDataException("cannot reconstruct prefix "+i);
                lane.Apply(row[3].GetInt32());
            }
            if(!lane.Ready() || lane.P!=null || lane.Actor!=Key("seat") ||
               lane.Main!=Key("step") || lane.Runner.State.PlayerTurnNumber(lane.Actor)!=Key("turn"))
                throw new InvalidDataException("wrong decision");
            int e=Math.Max(1,lane.View.VisibleEntities.Count),m=lane.Actions.Count;
            var input=new float[16+e*52+m*172];
            encoder.Encode(lane.View,lane.Actions,input,e);
            if(V8TerminalNavigator.Observation(input,e,m).ToString("x16")!=p.GetProperty("hash").GetString())
                throw new InvalidDataException("visible prefix drift "+i);
            output.Write(i);output.Write(e);output.Write(m);
            output.Write(MemoryMarshal.AsBytes(input.AsSpan()));
        }
        Console.WriteLine($"Verified {seen.Count} immutable actor inputs");
        return 0;
    }
}
