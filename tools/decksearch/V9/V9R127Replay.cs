using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text.Json;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V9;

/// <summary>
/// Re-materialize the already sealed *training* bot's actions with today's engine.
/// No historical field is copied into the features. Reject any replay difference.
/// </summary>
internal static class V9R127Replay
{
    private sealed record Move(int Seat,int Turn,int Legal,int Pick,string Kind,int? Card,int? Source,
        int? Target,int[] Materials,int[] Choice);
    private sealed record Start(int Seat,int Cell,int Seed,int Main,int Choices,Move[] Moves);
    internal static int Run(CardPoolRuntime pool,
        List<(string DeckKey,ConstructedDeck Deck,EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph, string dir)
    {
        var decks=roster.Select(r=>r.Deck).ToArray();
        if (roster.Count!=14 || !string.Equals(V8RouteArchive.Roster(decks),V9WaveServer.ExpectedRosterHash,
                StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("R127 roster mismatch");
        var index=V9RuleGraphExporter.BuildIndexOnly(graph);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        Directory.CreateDirectory(dir);
        using var frames=new BinaryWriter(new GZipStream(
            new FileStream(Path.Combine(dir,"visible.v9.gz"),FileMode.CreateNew),CompressionLevel.Fastest));
        using var links=new StreamWriter(new FileStream(Path.Combine(dir,"groups.jsonl"),FileMode.CreateNew));
        frames.Write("V9VIS007"u8);
        foreach (int dim in V9ObservationEncoder.Layout) frames.Write(dim);
        int rows=0, starts=0, moves=0;
        // Start descriptors come over stdin with no results, no future rewards and no model settings.
        while (Console.ReadLine() is { } line)
        {
            var root=JsonSerializer.Deserialize<Start>(line) ?? throw new InvalidDataException("empty replay");
            if (root.Cell<0 || root.Cell>=392 || root.Seat is <0 or >1 || root.Moves.Length>800 ||
                root.Moves.Length!=root.Main+root.Choices ||
                V8BlindBenchHarness.ComputeDeckPairSplit(decks[root.Cell/28],decks[root.Cell/2%14])!="train")
                throw new InvalidDataException("R127 input must be complete training roots");
            var w=new V9MatchWorld(pool,roster,graph,index,root.Cell,root.Seed,801,extended:true);
            foreach(var m in root.Moves)
            {
                void Require(bool ok,string reason)
                {
                    if(!ok) throw new InvalidDataException($"R127 alignment failed at {starts}:{w.StepsTaken} ({reason})");
                }
                Require(w.PrepareDecision() && w.CurrentActor==m.Seat && w.State.PlayerTurnNumber(m.Seat)==m.Turn,"seat/turn");
                int pick=m.Pick;
                if (w.CurrentPrompt!=null)
                {
                    // V8 and V9 need not enumerate combinations in the same order.
                    Require(m.Choice!=null && m.Kind==w.CurrentPrompt.Kind.ToString(),"prompt");
                    pick=V9MatchWorld.FindChoice(w.CurrentPromptMenu,m.Choice);
                    Require(pick>=0 && w.CurrentPromptMenu.Choices[pick].SequenceEqual(m.Choice),"binding");
                }
                else
                {
                    Require(m.Choice==null && m.Legal==w.ActionCount && (uint)pick<(uint)w.ActionCount,"menu");
                    var a=w.CurrentLegal[pick];
                    Require(m.Kind==a.Kind.ToString() && m.Card==a.Subject?.Def?.CardId &&
                        m.Source==a.Subject?.EntityId && m.Target==a.Target?.EntityId &&
                        (m.Materials??Array.Empty<int>()).SequenceEqual(a.Materials?.Select(x=>x.EntityId)??Array.Empty<int>()),
                        "physical action");
                    if (m.Seat==root.Seat && w.ActionCount>1)
                    {
                        var o=w.CurrentObs;
                        frames.Write(rows); frames.Write(o.EntityCount); frames.Write(o.EventCount);
                        frames.Write(o.ActionCount); frames.Write(o.MaterialIdx.Length); frames.Write(pick);
                        foreach(float v in o.GlobalVec) frames.Write(v);
                        foreach(float v in o.EntityFeats) frames.Write(v);
                        foreach(int v in o.EntityRules) frames.Write(v);
                        foreach(float v in o.EventFeats) frames.Write(v);
                        foreach(int v in o.EventSubjectRules) frames.Write(v);
                        foreach(int v in o.EventTargetRules) frames.Write(v);
                        foreach(float v in o.LegalFeats) frames.Write(v);
                        foreach(int[] field in new[]{o.SubjectIdx,o.TargetIdx,o.ActionRules,
                            o.ProductRules,o.MaterialPtr,o.MaterialIdx})
                            foreach(int v in field) frames.Write(v);
                        links.WriteLine(JsonSerializer.Serialize(new[]{rows++,starts,m.Turn}));
                    }
                }
                Require(w.Apply(pick),"apply");
                moves++;
            }
            if (w.MainActions!=root.Main || w.ChoiceActions+w.MulliganCount!=root.Choices)
                throw new InvalidDataException("R127 action count changed");
            starts++;
        }
        if (starts==0 || rows==0) throw new InvalidDataException("no teacher decisions");
        Console.WriteLine(JsonSerializer.Serialize(new{starts,rows,moves,rules=graph.RulesDigest,
            binary=typeof(V9R127Replay).Assembly.ManifestModule.ModuleVersionId}));
        return 0;
    }
}
