using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

// New source games only. Strict native identities followed by the actual incremental adapter.
// This audit never exports hidden cards or seeds of RNG state as network features.
internal static class V107Step0
{
    internal sealed record Move(int Actor, int Turn, string State, string Action,
        int[] Choice, string[] ChoiceEntities, int[] Materials, bool Draw, bool Random, int EnemyHp);
    internal sealed record Substep(int Actor, int Deck, int Turn, int Pick, int Width,
        string Hash, bool Commit, string Step, string Action, int NativeMove, int EnemyHp);
    private static readonly JsonSerializerOptions Json = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private static string Sha(byte[] b) => Convert.ToHexString(SHA256.HashData(b)).ToLowerInvariant();
    private static string Sha(string s) => Sha(Encoding.UTF8.GetBytes(s));
    private static void Check(bool ok, string why) { if (!ok) throw new InvalidDataException(why); }
    private static string Id(RuntimeEntity e) => e == null ? "-" : $"{e.EntityId}:{e.EntrySerial}:{e.Def?.CardId ?? -1}";
    private static string Face(RuntimeEntity e) => Id(e) + $":{e?.Attack ?? 0}:{e?.Life ?? 0}";
    private static string Act(PlayerAction a) =>
        a == null ? "" : $"{a.Kind}|{Id(a.Subject)}|{Id(a.Target)}|{string.Join(",",a.Materials?.Select(Id) ?? Enumerable.Empty<string>())}";
    private static string PublicState(V9MatchWorld w)
    {
        var st = w.State; int a=w.CurrentActor;
        var parts = new List<string> { $"{a}|{st.ActivePlayer}|{st.PlayerTurnNumber(0)}|{st.PlayerTurnNumber(1)}|{w.Runner.Phase}" };
        for(int i=0;i<2;i++)
        {
            var p=st.Players[i];
            parts.Add($"{i}:{Face(p.Leader)}:{st.ReadCounter(i,st.Schema.Counter("pp"))}:{p.Hand.Count}:{p.Deck.Count}");
            parts.Add(string.Join(",",p.Board.Select(Face)));
            if(i==a) parts.Add(string.Join(",",p.Hand.Select(Face)));
        }
        if(w.CurrentPrompt != null)
            parts.Add($"{w.CurrentPrompt.Kind}:{w.CurrentPrompt.MinSelect}:{w.CurrentPrompt.MaxSelect}:{w.CurrentPrompt.CanCancel}");
        return Sha(string.Join("|",parts));
    }
    // .NET seeded System.Random stores its exact advancing CompatPrng table and offsets.
    // If this runtime representation is not readable, fail closed; never sample the RNG to inspect it.
    private static string RandomState(Random rng)
    {
        var ints = new List<int>(); bool found=false;
        void Visit(object o, int depth)
        {
            if(o==null || depth>5) return;
            foreach(var f in o.GetType().GetFields(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).OrderBy(x=>x.Name))
            {
                var v=f.GetValue(o);
                if(v is int n) ints.Add(n);
                else if(v is int[] a && a.Length>=55) { found=true; ints.AddRange(a); }
                else if(v!=null && (f.Name.Contains("impl",StringComparison.OrdinalIgnoreCase) || f.Name.Contains("prng",StringComparison.OrdinalIgnoreCase))) Visit(v,depth+1);
            }
        }
        Visit(rng,0);
        Check(found && ints.Count>=57,"rng-state-uninspectable");
        using var stream=new MemoryStream(); using var wr=new BinaryWriter(stream);
        foreach(int n in ints) wr.Write(n); wr.Flush();
        return Sha(stream.ToArray());
    }
    private static bool Valid(V9MatchWorld w) =>
        w.Runner.Vm.Status!=VmStatus.Faulted && !w.Runner.Vm.StateCorrupted && w.State.UnresolvedSpawnCount==0;
    private static bool Win(V9MatchWorld w,int r,int turn) =>
        Valid(w) && w.Runner.Phase==MatchPhase.Finished && w.State.ActivePlayer==r &&
        w.State.PlayerTurnNumber(r)==turn && w.Score(r)==1;
    private static bool DrawSince(V9MatchWorld w,int from) =>
        w.State.EventLog.Skip(from).Any(e=>e!=null && (e.Kind==CoreEvent.OnDraw || e.Kind==CoreEvent.OnDeckToHand));
    private static bool Prepare(V9MatchWorld w,bool ar) => w.PrepareDecision(emitLegacyOpponentRows:false,incrementalAr:ar);
    private static bool PromptMatch(V9MatchWorld w,Move m) =>
        w.CurrentPrompt!=null && m.Choice!=null && m.ChoiceEntities.SequenceEqual(m.Choice.Select(x=>ChoiceIdentity(w,x)));
    private static string ChoiceIdentity(V9MatchWorld w,int value)
    {
        // Pending prompt values refer to entity pool IDs or explicitly numbered modes.
        // For all other values bind the prompt kind and actual integer, never card definition or stale menu row.
        if(w.CurrentPrompt.Kind is ChoiceKind.SelectMode or ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant)
            return $"mode:{w.CurrentPrompt.Kind}:{value}";
        var entity=w.State.Players.SelectMany(p=>p.Hand.Concat(p.Board).Concat(p.Cemetery).Concat(p.Banished).Concat(p.ExArea).Concat(p.CrestArea).Concat(p.Deck).Append(p.Leader)).FirstOrDefault(e=>e!=null && e.EntityId==value);
        Check(entity!=null,"unbound-choice-entity");
        return entity==null ? $"prompt:{w.CurrentPrompt.Kind}:{value}" : Id(entity);
    }
    private static Move Record(V9MatchWorld w,int pick,bool random,bool draw,string stamp)
    {
        var ids=w.CurrentPrompt!=null ? w.CurrentPromptMenu.Choices[pick].ToArray() : null;
        var a=ids==null ? w.CurrentLegal[pick] : null;
        return new Move(w.CurrentActor,w.State.PlayerTurnNumber(w.CurrentActor),stamp,ids==null?Act(a):$"prompt:{w.CurrentPrompt.Kind}",
            ids,ids?.Select(x=>ChoiceIdentity(w,x)).ToArray(),a?.Materials?.Select(x=>x.EntityId).ToArray(),
            draw,random,w.State.Players[1-w.CurrentActor].Leader?.Life ?? 0);
    }
    private static int Unique(IEnumerable<int> rows,string reason)
    {
        var a=rows.Take(2).ToArray(); Check(a.Length==1,reason); return a[0];
    }
    private static void NativeReplay(V9MatchWorld w,IReadOnlyList<Move> moves,int start,int r,int turn)
    {
        for(int i=start;i<moves.Count;i++)
        {
            Check(Prepare(w,false),"clone-prepare");
            var m=moves[i]; Check(w.CurrentActor==r && w.State.PlayerTurnNumber(r)==turn && PublicState(w)==m.State,"clone-public-state-drift");
            int ix;
            if(m.Choice!=null)
            {
                Check(PromptMatch(w,m),"clone-prompt-binding");
                ix=Unique(Enumerable.Range(0,w.CurrentPromptMenu.Choices.Count).Where(j=>w.CurrentPromptMenu.Choices[j].SequenceEqual(m.Choice)),"clone-choice");
            }
            else
            {
                Check(w.CurrentPrompt==null,"clone-unexpected-prompt");
                ix=Unique(Enumerable.Range(0,w.CurrentLegal.Count).Where(j=>Act(w.CurrentLegal[j])==m.Action),"clone-action-binding");
            }
            var rng=RandomState(w.State.Rng); int ev=w.State.EventLog.Count;
            Check(w.Apply(ix,false,null,m.Choice)&&Valid(w),"clone-native-failure");
            Check(rng==RandomState(w.State.Rng)&&!DrawSince(w,ev),"clone-random-or-draw");
        }
        Check(Win(w,r,turn),"clone-not-same-turn-win");
    }
    private static string FrameHash(V9MatchWorld w,V10ActionAdapter a,V10FullObservation packet,string[] clans)
    {
        using var ms = new MemoryStream(); using var bw = new BinaryWriter(ms);
        var c=w.State.Players[1-w.CurrentActor].Leader?.Def?.Clan;
        Span<float> prior=stackalloc float[15];
        V10Live.WritePublicPriorPublic(c is { IsValid:true } x ? x.Name : null,w.CurrentObs.GlobalVec[30]>0,clans,prior);
        foreach(float f in prior) bw.Write(f);
        packet.WriteTo(bw);
        bw.Write(a.Options.Count);
        for(int j=0;j<a.Options.Count;j++)
        {
            V10Live.WriteOptionPublic(bw,a.Options[j]);
            var n=a.NativeIndicesAt(j); bw.Write(n.Length); foreach(int k in n) bw.Write(k);
        }
        bw.Write(a.Prefix.Count);
        foreach(var p in a.Prefix) V10Live.WriteOptionPublic(bw,p);
        bw.Flush(); return Sha(ms.ToArray());
    }
    private static List<Substep> ArReplay(V9MatchWorld w,IReadOnlyList<Move> moves,int t0,int r,int turn,string[] clans,
        out V9MatchWorld root,out string rootHash)
    {
        root=null;rootHash=null;
        var ar=new List<Substep>(); var clock=new V10OwnHandClock(); clock.Reset(w.State);
        int lastSeat=-1,lastTurn=-1,tsteps=0,extra=0;
        for(int i=0;i<moves.Count;i++)
        {
            var m=moves[i]; Check(Prepare(w,true),"ar-prepare");
            Check(w.CurrentActor==m.Actor && w.State.PlayerTurnNumber(m.Actor)==m.Turn && PublicState(w)==m.State,"ar-native-state-drift");
            int seat=w.State.ActivePlayer,t=w.State.PlayerTurnNumber(seat);
            if(seat!=lastSeat||t!=lastTurn) { lastSeat=seat;lastTurn=t;tsteps=0;extra=0; }
            var a=new V10ActionAdapter(w,enableCancel:true,forbidExtraPp:extra>=2);
            var packet=V10FullObservation.Capture(w.CurrentObs,clock.CaptureAges(w.State,w.CurrentActor));
            if(i==t0) { root=w.CloneExactForReadOnlyAudit(1234567); rootHash=FrameHash(w,a,packet,clans); }
            bool isPrompt=m.Choice!=null;
            int native=-1; bool fuse=!isPrompt && m.Materials!=null && m.Materials.Length!=0;
            if(isPrompt) Check(PromptMatch(w,m),"ar-prompt-binding");
            else
            {
                Check(w.CurrentPrompt==null,"ar-unexpected-prompt");
                if(!fuse)
                    native=Unique(Enumerable.Range(0,w.CurrentLegal.Count).Where(j=>Act(w.CurrentLegal[j])==m.Action),"ar-native-action-binding");
                else
                {
                    // Incremental native menus enumerate only one material at a time; require
                    // the exact host ID+entry serial+definition, then exact selected material IDs.
                    string host=m.Action.Split('|')[1];
                    var hosts=Enumerable.Range(0,w.CurrentLegal.Count).Where(j=>w.CurrentLegal[j].Kind==PlayerActionKind.FuseCards&&Id(w.CurrentLegal[j].Subject)==host).ToArray();
                    Check(hosts.Length>0,"ar-fuse-host"); native=hosts[0];
                }
            }
            int chosen=0; bool first=true; int? leaf;
            do
            {
                Check(a.Options.Count>0 && ar.Count<V10Live.MaxEpisodeSteps && tsteps<V10Live.MaxTurnActions,"ar-step-limit");
                int slot;
                if(isPrompt)
                {
                    if(chosen==m.Choice.Length) slot=Unique(Enumerable.Range(0,a.Options.Count).Where(j=>a.Options[j].Step==V10ActionStep.Stop),"ar-missing-stop");
                    else
                    {
                        int value=m.Choice[chosen++];
                        slot=Unique(Enumerable.Range(0,a.Options.Count).Where(j=>a.Options[j].Value==value && a.Options[j].Step is V10ActionStep.Target or V10ActionStep.Mode or V10ActionStep.Mulligan),"ar-choice-ambiguous");
                    }
                }
                else if(fuse&&!first)
                {
                    if(chosen==m.Materials.Length) slot=Unique(Enumerable.Range(0,a.Options.Count).Where(j=>a.Options[j].Step==V10ActionStep.Stop),"ar-fuse-stop");
                    else { int v=m.Materials[chosen++]; slot=Unique(Enumerable.Range(0,a.Options.Count).Where(j=>a.Options[j].Step==V10ActionStep.Material&&a.Options[j].Value==v),"ar-fuse-material"); }
                }
                else slot=Unique(Enumerable.Range(0,a.Options.Count).Where(j=>a.NativeIndicesAt(j).Contains(native)),"ar-native-row-ambiguous");
                int width=a.Options.Count; string hash=FrameHash(w,a,packet,clans); string step=a.Options[slot].Step.ToString();
                leaf=a.Pick(slot); tsteps++; first=false;
                Check(!a.CommittedCancel,"unexpected-cancel");
                ar.Add(new Substep(m.Actor,m.Actor==0?w.Deck0Index:w.Deck1Index,m.Turn,slot,width,hash,leaf.HasValue,step,m.Action,i,m.EnemyHp));
            } while(!leaf.HasValue);
            if(isPrompt) Check(a.CommittedChoice!=null && a.CommittedChoice.SequenceEqual(m.Choice),"ar-commit-choice-mismatch");
            else
            {
                var act=a.CommittedFuse??w.CurrentLegal[leaf.Value]; Check(Act(act)==m.Action,"ar-commit-action-mismatch");
                if(act.Kind==PlayerActionKind.UseExtraPp) extra++;
            }
            int ev=w.State.EventLog.Count; var rng=i>=t0?RandomState(w.State.Rng):null;
            Check(w.Apply(leaf.Value,false,a.CommittedFuse,a.CommittedChoice)&&Valid(w),"ar-apply-fault");
            if(i>=t0) Check(rng==RandomState(w.State.Rng)&&!DrawSince(w,ev),"ar-draw-random");
            clock.Observe(w.State);
            if(i+1<moves.Count) Check(!w.Stopped && ar.Count<V10Live.MaxEpisodeSteps && (w.State.ActivePlayer!=seat||w.State.PlayerTurnNumber(seat)!=t||tsteps<V10Live.MaxTurnActions),"ar-truncated");
        }
        Check(root!=null && Win(w,r,turn),"ar-not-same-turn-win");
        return ar;
    }

    internal static int Scan(string[] args)
    {
        Check(args.Length==6,"--v10-v107-scan OUT START COUNT BASE WORKERS");
        string outPath=Path.GetFullPath(args[1]); int start=int.Parse(args[2]);int count=int.Parse(args[3]);int baseSeed=int.Parse(args[4]);int workers=int.Parse(args[5]);
        Check(start>=0&&count>0&&start+count<=4096&&workers is >=1 and <=4,"scanner-budget");
        Check(!File.Exists(outPath),"chunk-already-exists");
        var root=Stage1SelfTest.FindGameRoot(); var pool=V9WaveServer.LoadStandardPool(root);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster=V9WaveServer.Load14DeckRoster(pool,root,Path.Combine(root,"build","decks","ladder-sv2-01"));
        var graph=V9RuleGraphCompiler.Compile(pool,roster.SelectMany(x=>x.Deck.Cards.Select(c=>c.cardId)).Distinct().ToArray(),permuteSeed:0);
        var index=V9RuleGraphExporter.BuildIndexOnly(graph);var kb=new V10SymbolicTeacher.AstKnowledge(graph,new V9AxisCatalog(graph));
        var clans=roster.Select(x=>x.Deck.LeaderClan).ToArray();
        var rows=new string[count]; int next=-1; object gate=new();
        Directory.CreateDirectory(Path.GetDirectoryName(outPath)!);
        using var writer=new StreamWriter(new FileStream(outPath,FileMode.CreateNew),new UTF8Encoding(false)){AutoFlush=true};
        var wp=Enumerable.Range(0,workers).Select(i=>i==0?pool:V9WaveServer.LoadStandardPool(root)).ToArray();
        foreach(var p in wp.Skip(1))V9ObservationEncoder.PrewarmSchema(p.Schema);
        var tasks=Enumerable.Range(0,workers).Select(wi=>Task.Run(()=>
        {
            var p=wp[wi];var view=p.ToCardPoolView();
            while(true)
            {
                int k=System.Threading.Interlocked.Increment(ref next);if(k>=count)break;int ordinal=start+k;
                int first=ordinal%2,d0=(ordinal/2)%2==0?8:4,d1=d0==8?4:8,roach=d0==8?0:1;
                int cell=(d0*roster.Count+d1)*2+first,seed=unchecked(baseSeed+ordinal*104729)&0x7fffffff;if(seed==0)seed=1;
                string sourceGameId=$"{seed}:{roach}:{first}";var sw=Stopwatch.StartNew();
                object row;
                try
                {
                    V9MatchWorld Make()=>new(p,roster,graph,index,cell,seed,extended:true,cachedPoolView:view,legacyObserverSeat:-1);
                    var w=Make();var teachers=new[]{new V10SymbolicTeacher(kb,0,seed+13,beam:null,solverBudget:240),new V10SymbolicTeacher(kb,1,seed+29,beam:null,solverBudget:240)};
                    var moves=new List<Move>();var starts=new Dictionary<int,int>();
                    while(moves.Count<320&&!w.Stopped&&w.Runner.Phase!=MatchPhase.Finished)
                    {
                        Check(Prepare(w,false),"source-prepare");int actor=w.CurrentActor,t=w.State.PlayerTurnNumber(actor);
                        if(actor==roach&&!w.CurrentIsMulligan&&w.CurrentPrompt==null)starts.TryAdd(t,moves.Count);
                        string stamp=PublicState(w),rng=RandomState(w.State.Rng); int ev=w.State.EventLog.Count;
                        int pick=teachers[actor].ChooseAction(w,out _);Check((uint)pick<(uint)w.ActionCount,"source-illegal");
                        Check(stamp==PublicState(w)&&rng==RandomState(w.State.Rng),"teacher-mutated-public-or-rng");
                        var move=Record(w,pick,false,false,stamp);
                        Check(w.Apply(pick,false,null,move.Choice)&&Valid(w),"source-native-fault");
                        moves.Add(move with { Draw=DrawSince(w,ev),Random=rng!=RandomState(w.State.Rng) });
                    }
                    int turn=w.State.PlayerTurnNumber(roach);Check(Win(w,roach,turn),"source-no-roach-lethal");
                    Check(starts.TryGetValue(turn,out int t0)&&t0<moves.Count,"source-no-t0");
                    Check(moves.Skip(t0).All(m=>m.Actor==roach&&m.Turn==turn&&!m.Draw&&!m.Random),"source-suffix-draw-rng-or-cross-turn");
                    var ar=ArReplay(Make(),moves,t0,roach,turn,clans,out var at,out var hash);
                    // Exact clone is additional evidence, never substitutes for the true seeded replay.
                    NativeReplay(at.CloneExactForReadOnlyAudit(0x11701),moves,t0,roach,turn);
                    for(int re=0;re<5;re++)
                        NativeReplay(at.CloneForWithinTurnSearch(roach,(seed^(0x71B655+re*104729))&0x7fffffff),moves,t0,roach,turn);
                    int arT0=ar.FindIndex(x=>x.NativeMove==t0);
                    Check(arT0>=0&&ar.Count>arT0&&ar.Take(arT0).All(x=>x.NativeMove<t0),"ar-root-boundary");
                    row=new{ordinal,seed,first,roach,cell,sourceGameId,status="candidate",turn,hp=moves[t0].EnemyHp,
                        nativeT0=t0,arT0,rootHash=hash,rootState=moves[t0].State,deterministicCertified=true,
                        exactReplay=true,hiddenReplayWins=5,source="new-teacher-v106-symbolic",moves,ar,seconds=sw.Elapsed.TotalSeconds};
                }
                catch(Exception e)
                {
                    row=new{ordinal,seed,first,roach,cell,sourceGameId,status="reject",reason=e.Message,exception=e.GetType().Name,seconds=sw.Elapsed.TotalSeconds};
                }
                rows[k]=JsonSerializer.Serialize(row,Json);
                lock(gate)writer.WriteLine(rows[k]);
            }
        })).ToArray();
        Task.WaitAll(tasks); Console.WriteLine($"[V107] scanned {count} source games, rows={rows.Count(x=>x!=null)} -> {outPath}");return 0;
    }
}
