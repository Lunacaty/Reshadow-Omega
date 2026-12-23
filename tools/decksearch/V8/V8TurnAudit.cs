using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using Lane = ShadowverseFan.DeckSearch.V8.V8Wave.Lane;
using static ShadowverseFan.DeckSearch.V8.V8WaveEncoder;

namespace ShadowverseFan.DeckSearch.V8;

// Sealed evaluations only. A window starts at the first idle decision of an own turn.
// A direct win must precede EndTurn, a change of turn and any opponent decision.
// A negative certificate applies to this one recorded opening and this boundary only.
internal static class V8TurnAudit
{
    private sealed record Reply(int Seat, int Entities, int Count, int Pick, byte[] Hash);
    private sealed record Game(int id, int lseat, int deck0, int deck1, int first, int shuffle,
        bool known, int winner, int step, int prompts);
    private sealed record Move(int pick, string key, int hp, int after);
    private sealed record Result(Move[] Path, int Edges, string Stop);
    private sealed record Window(int at, int seat, int turn, int deck, int hp, int pp, int menu,
        bool raw, string status, string assist, int simulated, int actual, string stop, Move[] route);

    private static string Sha(string file)
    {
        using var stream = File.OpenRead(file);
        return Convert.ToHexStringLower(SHA256.HashData(stream));
    }

    private static List<Reply>[] ReadTape(string path, int games)
    {
        using var f = new BinaryReader(File.OpenRead(path));
        if (Encoding.ASCII.GetString(f.ReadBytes(8)) != "V8TAPE01" || (f.BaseStream.Length - 8) % 52 != 0)
            throw new InvalidDataException("invalid decision tape");
        var result = Enumerable.Range(0, games).Select(_ => new List<Reply>()).ToArray();
        while (f.BaseStream.Position < f.BaseStream.Length)
        {
            int id=f.ReadInt32(), seat=f.ReadInt32(), entities=f.ReadInt32(), count=f.ReadInt32(), pick=f.ReadInt32();
            if ((uint)id >= games || seat is not (0 or 1) || entities < 1 || count < 1 || (uint)pick >= count)
                throw new InvalidDataException("invalid decision record");
            result[id].Add(new(seat, entities, count, pick, f.ReadBytes(32)));
        }
        return result;
    }

    private static bool Same(Lane lane, Reply reply, V8WaveEncoder encoder)
    {
        int width = Math.Max(1, lane.View.VisibleEntities.Count);
        if (lane.Actor != reply.Seat || lane.Actions.Count != reply.Count || width != reply.Entities) return false;
        var data = new float[G + E * width + A * lane.Actions.Count];
        encoder.Encode(lane.View, lane.Actions, data, width);
        return SHA256.HashData(MemoryMarshal.AsBytes(data.AsSpan())).AsSpan().SequenceEqual(reply.Hash);
    }

    private static bool End(Lane l, int pick) =>
        l.Legal != null && l.Legal[pick].Kind == PlayerActionKind.EndTurn;

    private static string Key(Lane l, int pick) => l.Legal != null
        ? V8PlanExecutor.FormatActionKey(l.Legal[pick])
        : $"{l.P.Kind}:[{string.Join(",", l.Prompt.Choices[pick])}]";

    private static Move Play(Lane l, int pick)
    {
        string key = Key(l, pick);
        int seat = l.Actor, hp = l.View.EnemyLeaderLife;
        l.Apply(pick);
        return new(pick, key, hp, l.Runner.State.Players[1-seat].Leader.Life);
    }

    private static bool Inside(Lane l, int seat, int turn) =>
        l.Runner.ActivePlayer == seat && l.Runner.State.PlayerTurnNumber(seat) == turn;

    // Never clone a suspended VM or reset random streams between edges. Replay the
    // whole branch from the same factory. Actual factories replay from the opening.
    private static Lane Follow(Func<Lane> factory, IReadOnlyList<Move> prefix, int seat, int turn,
        List<Move> played = null)
    {
        var l = factory();
        foreach (var move in prefix)
        {
            if (!Inside(l,seat,turn) || !l.Ready() || l.Actor != seat ||
                (uint)move.pick >= l.Actions.Count || Key(l,move.pick) != move.key || End(l,move.pick))
                return null;
            var hit = Play(l,move.pick);
            if (l.Reason != 0 || !Inside(l,seat,turn)) return null;
            played?.Add(hit);
        }
        return l;
    }

    // Order face attacks first, then use the engine order. No deck, card, score,
    // recorded action, future tape or model ranking is available in this search.
    private static Result Find(Func<Lane> factory, int seat, int turn, int budget)
    {
        var path = new List<Move>();
        Move[] found = null;
        int edges = 0;
        string stop = null;
        void Visit(Lane l)
        {
            if (l.Reason != 0) { stop = "rejected"; return; }
            if (!Inside(l,seat,turn)) return;
            if (l.Runner.Phase == MatchPhase.Finished)
            {
                if (l.Runner.Winner() == seat) found = path.ToArray();
                else if (l.Runner.Winner() == -1) stop = "unresolved";
                return;
            }
            if (!l.Ready()) { stop = "menu"; return; }
            if (l.Actor != seat) { stop = "response"; return; }
            var picks = Enumerable.Range(0,l.Actions.Count).Where(i => !End(l,i))
                .OrderByDescending(i => l.Legal != null && l.Legal[i].Kind == PlayerActionKind.Attack &&
                    l.Legal[i].Target?.Zone.ToString() == "Leader").ToArray();
            if (picks.Length != 0 && path.Count >= 48) { stop = "depth"; return; }
            for (int k=0;k<picks.Length;k++)
            {
                if (edges >= budget) { stop = "budget"; return; }
                int pick = picks[k];
                var fork = l;
                if (k+1 < picks.Length)
                {
                    fork = Follow(factory,path,seat,turn);
                    if (fork == null || !fork.Ready() || fork.Actor != seat ||
                        fork.Actions.Count != l.Actions.Count || Key(fork,pick) != Key(l,pick))
                        throw new InvalidDataException("nonrepeatable branch");
                }
                edges++;
                path.Add(Play(fork,pick));
                Visit(fork);
                path.RemoveAt(path.Count-1);
                if (found != null) return;
            }
        }
        Visit(factory());
        return new(found,edges,found != null ? "win" : stop ?? "exhausted");
    }

    private static bool Wins(Lane lane, int seat) =>
        lane != null && lane.Runner.Phase == MatchPhase.Finished && lane.Runner.Winner() == seat;

    private static Window Probe(Lane root, int at, int deck, Func<Lane> actual,
        Reply reply, V8WaveEncoder encoder, int blindBudget, int actualBudget, int probeSeed,
        bool raw)
    {
        int seat = root.Actor, turn = root.Runner.TurnNumber;
        Result blind = new(null,0,"no-action"), exact = new(null,0,"skipped");
        string assist = "abstain", status = raw ? "raw" : "unknown";
        Move[] route = null;
        if (root.Legal.Any(a => a.Kind != PlayerActionKind.EndTurn) && blindBudget > 0)
        {
            // One fixed sampled world, no retries using actual draws. The search can
            // only propose one script before the exact factory is consulted.
            var (world,_,_) = V8PairedEvaluator.SampleUnseenFutureWorld(root.Runner,seat,probeSeed);
            int rng = V8Seeds.Mix(probeSeed,701);
            Lane Sim() => new(MatchRunner.AttachPlaying(world.State.CloneFastExact(rng),world));
            var sample = Sim();
            if (!sample.Ready() || !Same(sample,reply,encoder)) assist = "view-change";
            else
            {
                blind = Find(Sim,seat,turn,blindBudget);
                if (blind.Path != null)
                {
                    var played = new List<Move>();
                    var end = Follow(actual,blind.Path,seat,turn,played);
                    assist = Wins(end,seat) ? "win" : end == null ? "diverged" : "miss";
                    if (assist == "win")
                    {
                        route = played.ToArray();
                        if (!raw) status = "assisted";
                    }
                }
            }
        }
        if (status == "unknown")
        {
            exact = Find(actual,seat,turn,actualBudget);
            if (exact.Path != null)
            {
                status = "hindsight";
                route = exact.Path;
            }
            else if (exact.Stop == "exhausted") status = "excluded";
        }
        if (route != null && !Wins(Follow(actual,route,seat,turn),seat))
            throw new InvalidDataException("witness failed independent replay");
        return new(at,seat,turn,deck,root.View.EnemyLeaderLife,root.View.OwnPp,root.Actions.Count,
            raw,status,assist,blind.Edges,exact.Edges,exact.Stop,route);
    }

    internal static int Run(string root,string[] args)
    {
        string Arg(string key, string fallback = null)
        {
            int k = Array.IndexOf(args,key);
            return k >= 0 && k+1 < args.Length ? args[k+1] : fallback ?? throw new ArgumentException(key);
        }
        string source=Path.GetFullPath(Arg("--source")), output=Path.GetFullPath(Arg("--out"));
        string FileIn(string name) => Path.Combine(source,name);
        JsonElement Read(string name) => JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(FileIn(name)));
        int workers=int.Parse(Arg("--workers","4")), blind=int.Parse(Arg("--blind","160")),
            actual=int.Parse(Arg("--actual","12")), from=int.Parse(Arg("--from-turn","1")),
            limit=int.Parse(Arg("--limit-games","200000")), probeSeed=int.Parse(Arg("--probe-seed","122018"));
        string side = Arg("--side","both"), filter=Arg("--decks","all");
        var decks = filter == "all" ? Enumerable.Range(0,14).ToHashSet() : filter.Split(',').Select(int.Parse).ToHashSet();
        if (side is not ("L" or "R" or "both") || decks.Count==0 || decks.Any(i=> i is <0 or >=14) ||
            workers is <1 or >16 || from < 1 || limit < 1 || blind < 0 || actual < 0 || probeSeed <= 0)
            throw new ArgumentException("invalid audit scope");
        var design = Read("arena/design.json");
        var protocol = Read("design.json");
        var summary = Read("summary.json");
        var pool=V8BlindBenchHarness.LoadStandardPool(root);
        var cards=V8ExperimentRoster.Load(pool,Arg("--roster-dir"));
        int n=cards.Count, count=design.GetProperty("count").GetInt32(), seed=design.GetProperty("seed").GetInt32();
        if (design.GetProperty("mode").GetString() != "eval" || n != 14 || design.GetProperty("offset").GetInt32() != 0 ||
            design.GetProperty("roster").GetString() != V8RouteArchive.Roster(cards.Select(c=>c.Deck)) ||
            design.GetProperty("rules").GetString() != V8RuleCompiler.Compile(pool).RulesHash ||
            protocol.GetProperty("table").GetString() != Sha(FileIn("semantics.bin")) ||
            protocol.GetProperty("seed").GetInt32() != seed || protocol.GetProperty("deals").GetInt32() != count ||
            summary.GetProperty("tape_sha256").GetString() != Sha(FileIn("private_tape.bin")))
            throw new InvalidDataException("expected sealed wave evaluation");
        var encoder = new V8WaveEncoder(FileIn("semantics.bin"));
        var tape = ReadTape(FileIn("private_tape.bin"),2*count);
        var games = File.ReadLines(FileIn("arena/games.jsonl")).Select(s=>JsonSerializer.Deserialize<Game>(s))
            .OrderBy(g=>g.id).ToArray();
        if (games.Length != 2*count || !games.Select(g=>g.id).SequenceEqual(Enumerable.Range(0,2*count)) ||
            tape.Sum(t=>t.Count) != summary.GetProperty("timing").GetProperty("rows").GetInt32())
            throw new InvalidDataException("incomplete evidence");
        bool Included(Game g,int seat) => decks.Contains(seat == 0 ? g.deck0 : g.deck1) &&
            (side == "both" || (seat == g.lseat) == (side == "L"));
        var selected = games.Where(g=>Included(g,0)||Included(g,1)).Take(limit).ToArray();
        if (selected.Length == 0 || Directory.Exists(output)) throw new IOException("expected games and new output");
        Directory.CreateDirectory(output);
        V8RouteArchive.Save(Path.Combine(output,"design.json"),new {
            source=Sha(FileIn("summary.json")), engine=Sha(typeof(V8TurnAudit).Assembly.Location),
            seed, side, decks=decks.Order().ToArray(), from, blind, actual, workers, probeSeed,
            selected=selected.Length, limit, scope="evaluation only, first idle decision, no EndTurn or opponent reply"
        });
        int done=0;
        var lines=new string[games.Length];
        // Opening construction populates the shared schema. Wave does this serially.
        // Keep that boundary here too, while each lane resolves its own actions.
        try
        {
        Parallel.ForEach(selected,new ParallelOptions {MaxDegreeOfParallelism=workers},g=>
        {
            int id=g.id, i=id/2, grid=n*n*2, rawCell=i%grid*(grid-1)%grid;
            int d0=rawCell/2%n, d1=(d0+rawCell/2/n*3)%n, cell=(d0*n+d1)*2+rawCell%2;
            if (g.lseat!=id%2 || g.deck0!=d0 || g.deck1!=d1 || g.first!=rawCell%2 ||
                g.shuffle!=V8Seeds.Mix(seed,i,0x484D) || g.step+g.prompts!=tape[id].Count)
                throw new InvalidDataException($"game identity {id}");
            Lane Opening()
            {
                lock (pool) return new(pool,cards,id,cell,g.shuffle,design.GetProperty("max").GetInt32(),false);
            }
            var live=Opening();
            var windows=new List<Window>();
            var starts=new List<int>();
            int direct=-1, lastSeat=-1, lastTurn=-1;
            int[] turns = new int[2];
            for (int k=0;k<tape[id].Count;k++)
            {
                var reply=tape[id][k];
                if (!live.Ready() || !Same(live,reply,encoder))
                    throw new InvalidDataException($"state or menu mismatch at {id}/{k}");
                int seat=live.Actor, turn=live.Runner.TurnNumber;
                if (live.P==null && turns[seat]!=turn)
                {
                    turns[seat]=turn;
                    direct=k;
                    lastSeat=seat;
                    lastTurn=turn;
                    if (turn>=from && Included(g,seat)) starts.Add(k);
                }
                if (seat!=lastSeat || turn!=lastTurn || End(live,reply.Pick)) direct=-1;
                live.Apply(reply.Pick);
            }
            if (live.Ready() || live.Outcome()!=g.winner || live.Main!=g.step || live.Choices!=g.prompts ||
                (g.winner != -1) != g.known)
                throw new InvalidDataException($"outcome mismatch at {id}");
            if (lastSeat!=g.winner || lastSeat<0 || !Inside(live,lastSeat,lastTurn)) direct=-1;
            if (g.known)
            {
                var anchor=Opening();
                int next=0;
                foreach (int at in starts)
                {
                    while (next<at)
                    {
                        if (!anchor.Ready()) throw new InvalidDataException("lost prefix");
                        anchor.Apply(tape[id][next++].Pick);
                    }
                    if (!anchor.Ready() || !Same(anchor,tape[id][at],encoder)) throw new InvalidDataException("anchor");
                    Lane Actual()
                    {
                        var r=Opening();
                        for (int j=0;j<at;j++)
                        {
                            if (!r.Ready()) throw new InvalidDataException("lost replay");
                            r.Apply(tape[id][j].Pick);
                        }
                        if (!r.Ready() || !Same(r,tape[id][at],encoder)) throw new InvalidDataException("replay root");
                        return r;
                    }
                    int deck=anchor.Actor==0 ? g.deck0 : g.deck1;
                    windows.Add(Probe(anchor,at,deck,Actual,tape[id][at],encoder,blind,actual,
                        V8Seeds.Mix(probeSeed,id,at),direct==at));
                }
            }
            lines[id]=JsonSerializer.Serialize(new {id, g.lseat,g.deck0,g.deck1,g.known,g.winner,
                verified=tape[id].Count, windows});
            int finished=Interlocked.Increment(ref done);
            if (finished%32==0 || finished==selected.Length) Console.WriteLine($"AUDIT {finished}/{selected.Length}");
        });
        }
        catch (AggregateException e)
        {
            throw new InvalidDataException(e.Flatten().InnerExceptions[0].ToString(),e);
        }
        File.WriteAllLines(Path.Combine(output,"windows.jsonl"),lines.Where(s=>s!=null));
        Console.WriteLine($"VERIFIED {selected.Length} games, {selected.Sum(g=>tape[g.id].Count)} decisions");
        return 0;
    }
}
