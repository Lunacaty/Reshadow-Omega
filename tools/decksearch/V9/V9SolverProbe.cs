using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading.Tasks;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V9;

/// <summary>Solver engineering only. New self-play snapshots; never network data,
/// never a win-rate experiment. No persisted hand, draw order, or player history.</summary>
internal static class V9SolverProbe
{
    private const int Budget=160;
    private sealed record Case(int Cell,int Seed,int WorldSeed,int Steps,int Turn,int Legal,
                               string Prefix,V9MatchWorld World);
    private sealed record Result(string Exact,string Answer,int Expanded,int Transitions,
                                 int Failures,bool Solved,long Us,long Bytes);
    private static string Digest<T>(T body) =>
        Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(body)));

    private static int CheckIndex()
    {
        // Every key deliberately collides. Mutate the original objects AFTER
        // insertion, reverse an unordered set, exercise growth and query reset.
        using var idx=new V9SearchIndex(hashMask:0);
        var state=new SymbolicWorldState();
        var a=new SymbolicEntityState{Id=new(1,0,1),CardId=11,Traits=new[]{"a","b"}};
        a.FusedKinds.UnionWith([4,1]);
        state.Entities.Add(a);
        state.Entities.Add(new SymbolicEntityState{Id=new(2,0,2),CardId=12});
        var t=new V9BackwardTask{State=state};
        int n=0;
        void Need(bool ok){if(!ok) throw new InvalidDataException($"index assertion {n}");n++;}
        Need(idx.AddPosition(t)); Need(!idx.AddPosition(t)); Need(idx.AddWriter(t));
        a.FusedKinds.Clear(); a.FusedKinds.UnionWith([1,4]); Need(!idx.AddPosition(t));
        a.Spellboost++; Need(idx.AddPosition(t)); a.Spellboost--; Need(!idx.AddPosition(t));
        state.Entities.Reverse(); Need(idx.AddPosition(t)); state.Entities.Reverse();
        a.EngagedThisTurn=true; Need(idx.AddPosition(t)); a.EngagedThisTurn=false;
        state.NextSyntheticEntityId++; Need(idx.AddPosition(t)); state.NextSyntheticEntityId--;
        for(int i=1;i<=320;i++){state.Pp=i;Need(idx.AddPosition(t));}
        for(int i=320;i>=0;i--){state.Pp=i;Need(!idx.AddPosition(t));}
        idx.Reset(); Need(idx.Keys==0); Need(idx.AddPosition(t)); Need(!idx.AddPosition(t));
        Need(idx.AddWriter(new V9BackwardTask{State=state,PendingPlay=1,Modes=[[1,2]]}));
        Need(idx.AddWriter(new V9BackwardTask{State=state,PendingPlay=1,Modes=[[2,1]]}));
        Need(idx.AddWriter(new V9BackwardTask{State=state,PendingPlay=1,Modes=[[1],[2]]}));
        Need(!idx.AddWriter(new V9BackwardTask{State=state,PendingPlay=1,Modes=[[1],[2]]}));
        return n;
    }

    private static Result Measure(Case c,V9RuleGraph graph,bool text)
    {
        var w=c.World;
        int actor=w.CurrentActor;
        var sampled=V9Guide.DeterminizePublicState(w,actor,c.WorldSeed);
        var runner=MatchRunner.AttachPlaying(sampled,w.Runner);
        var slots=w.PublicOpponentSlots();
        int span=(c.Seed&1);
        long mem=GC.GetAllocatedBytesForCurrentThread();
        long t=Stopwatch.GetTimestamp();
        int expanded=0,used=0;
        V9SolveResult res;
        using(var solver=new V9BackwardSolver(graph,slots){TextReferenceForProbe=text})
        {
            res=solver.Solve(runner,actor,Budget/2,span,
                simulateActiveOpponent:true,minTurnSpan:span,verifySeed:c.WorldSeed);
            expanded+=res.Accounting.BackwardExpansions;
            used+=res.Accounting.EngineTransitions;
            if(!res.Solved && solver.UnresolvedBudgetTasks.Count>0)
            {
                res=solver.Solve(runner,actor,Budget/2,span,resumeExistingQueue:true,
                    simulateActiveOpponent:true,minTurnSpan:span,verifySeed:c.WorldSeed);
                expanded+=res.Accounting.BackwardExpansions;
                used+=res.Accounting.EngineTransitions;
            }
        }
        long us=(long)Stopwatch.GetElapsedTime(t).TotalMicroseconds;
        long bytes=GC.GetAllocatedBytesForCurrentThread()-mem;
        string answer=Digest(new{res.Solved,res.WinningTerminalMode,res.VerifiedPrefix,res.ObservationBranch});
        string exact=Digest(new{answer,expanded,used,res.Refinements,res.Accounting.UnresolvedBudgetCount});
        return new(exact,answer,expanded,used,res.Refinements.Count,res.Solved,us,bytes);
    }

    internal static int Run(CardPoolRuntime pool,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,string output)
    {
        if(File.Exists(output) || roster.Count!=14 ||
           !string.Equals(V8RouteArchive.Roster(roster.Select(r=>r.Deck).ToArray()),
              V9WaveServer.ExpectedRosterHash,StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Need fresh output path and original fourteen-deck schedule");
        int assertions=CheckIndex();
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var idx=V9RuleGraphExporter.BuildIndexOnly(graph);
        var cases=new List<Case>();
        int attempts=0;
        for(int slot=0;slot<56;slot++)
        {
            int owner=slot%14, bucket=slot/14;
            int minTurn=bucket+4;
            for(int retry=0;retry<6;retry++)
            {
                attempts++;
                int cell=2*(owner*14+(owner*3+bucket+5+retry)%14)+(slot%2);
                int seed=171409002+slot*32+retry*2+bucket;
                var game=new V9MatchWorld(pool,roster,graph,idx,cell,seed);
                var dice=new Random(seed^0x3031CA7);
                while(!game.Stopped && game.StepsTaken<220 && game.PrepareDecision())
                {
                    if(game.CurrentLegal is { Count: >=5 } && game.CurrentActor==0 &&
                       game.State.PlayerTurnNumber(0)>=minTurn)
                    {
                        cases.Add(new(cell,seed,seed^0x732116A,game.StepsTaken,
                            game.State.PlayerTurnNumber(0),game.ActionCount,game.EvalActionPrefix(),game));
                        break;
                    }
                    int pick=dice.Next(game.ActionCount);
                    // Both seats use exactly the same legal-menu policy.
                    if(game.CurrentLegal is { Count: >1 } menu && menu[pick].Kind==PlayerActionKind.EndTurn)
                        pick=dice.Next(game.ActionCount);
                    if(!game.Apply(pick)) break;
                }
                if(cases.Count>slot) break;
            }
            if(cases.Count<=slot) throw new InvalidDataException("no fresh public branching root: "+slot);
        }
        var old=new Result[cases.Count]; var now=new Result[cases.Count]; var parallel=new Result[cases.Count];
        for(int i=0;i<cases.Count;i++)
        {
            if((i&1)==0) old[i]=Measure(cases[i],graph,true);
            now[i]=Measure(cases[i],graph,false);
            if((i&1)!=0) old[i]=Measure(cases[i],graph,true);
        }
        Parallel.For(0,cases.Count,new ParallelOptions{MaxDegreeOfParallelism=2},
            i=>parallel[i]=Measure(cases[i],graph,false));
        int[] Changed(Func<int,bool> test)=>Enumerable.Range(0,cases.Count).Where(test).ToArray();
        object Summary(Result[] rows)=>new{micros=rows.Sum(x=>x.Us),allocated=rows.Sum(x=>x.Bytes),
            expansions=rows.Sum(x=>x.Expanded),verifiedTransitions=rows.Sum(x=>x.Transitions),
            solved=rows.Count(x=>x.Solved),refinements=rows.Sum(x=>x.Failures)};
        var note=new{tests=assertions,roots=cases.Count,attempts,budget=Budget,
            control=Summary(old),candidate=Summary(now),
            differentAnswers=Changed(i=>old[i].Answer!=now[i].Answer),
            differentFrontiers=Changed(i=>old[i].Exact!=now[i].Exact),
            workerMismatch=Changed(i=>now[i].Exact!=parallel[i].Exact)};
        var rows=cases.Select((c,i)=>new{c.Cell,c.Seed,c.WorldSeed,c.Steps,c.Turn,c.Legal,c.Prefix,
            reference=old[i],packed=now[i],parallel=parallel[i].Exact}).ToArray();
        using(var f=File.Open(output,FileMode.CreateNew,FileAccess.Write))JsonSerializer.Serialize(f,new{note,rows});
        Console.WriteLine(JsonSerializer.Serialize(note));
        return note.differentAnswers.Length==0 && note.workerMismatch.Length==0 ? 0:1;
    }

    // Engineering-only decision fixture, never a source of examples or labels.
    // Synthesize only the past turn boundary; the old suffix, its legal binding,
    // the new public position, and the revised line all use the actual engine.
    internal static int Returned(CardPoolRuntime pool,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,string output)
    {
        if(File.Exists(output) || roster.Count!=14 ||
            !string.Equals(V8RouteArchive.Roster(roster.Select(r=>r.Deck).ToArray()),
            V9WaveServer.ExpectedRosterHash,StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Need fresh output path and fourteen-deck schedule");
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var idx=V9RuleGraphExporter.BuildIndexOnly(graph);
        int unit=pool.AllCards.Values.First(c=>!c.IsToken && c.Kind==CardKind.Follower &&
            c.Abilities.Count==0 && (c.InnateKeywords==null || c.InnateKeywords.Count==0)).CardId;
        var rows=new List<object>(); int passed=0;
        foreach(bool healed in new[]{false,true})
        foreach(bool fork in new[]{false,true})
        {
            var w=new V9MatchWorld(pool,roster,graph,idx,cell:0,gameSeed:8011601);
            for(int i=0;i<8;i++)
            {
                if(!w.PrepareDecision()) throw new InvalidDataException("opening");
                if(w.CurrentPrompt==null) break;
                if(!w.Apply(0)) throw new InvalidDataException("mulligan");
            }
            if(w.CurrentPrompt!=null || w.CurrentActor!=0) throw new InvalidDataException("turn");
            var s=w.State;
            foreach(var key in new[]{"pp","ep","sep"}) s.WriteCounter(0,s.Schema.Counter(key),0);
            var target=s.SpawnCard(unit,ZoneRef.Board,0);
            var host=s.SpawnCard(10112210,ZoneRef.Board,0);
            V9SolverSelfTest.DrainFixture(w.Runner);
            target.EnteredTurn=s.PlayerTurnNumber(0)-1; target.Attack=2;
            s.Players[1].Leader.Life=2;
            if(!w.PrepareDecision()) throw new InvalidDataException("board");
            using var solver=new V9BackwardSolver(graph,w.PublicOpponentSlots());
            var prior=solver.Solve(w.Runner,0,128,maxTurnSpan:0,verifySeed:8011613);
            if(!prior.Solved || prior.VerifiedPrefix.Count!=1 ||
                prior.VerifiedPrefix[0].ActionKind!=PlayerActionKind.Attack)
                throw new InvalidDataException("need original direct lethal");
            var boundary=new V9SolvedActionStep(0,0,"core:end_turn",PlayerActionKind.EndTurn,
                -1,-1,-1,Array.Empty<int>(),Array.Empty<int[]>(),"fixture past boundary");
            var installed=prior with { VerifiedPrefix=new[]{boundary,
                prior.VerifiedPrefix[0] with {StepIndex=1,TurnOffset=1}} };
            var first=new V9Guide(graph,0,8011627,solverBudget:192,maxTurnSpan:0);
            first.InstallPlan(installed,s.PlayerTurnNumber(0)-1,false);
            var guide=fork?first.Clone():first;
            s.Players[1].Leader.Life=healed?3:2;
            if(!w.PrepareDecision()) throw new InvalidDataException("return");
            int old=V9Guide.BindStepToLegalMenu(prior.VerifiedPrefix[0],w.CurrentLegal,s);
            if(old<0) throw new InvalidDataException("old attack must still be legal");
            int choice=guide.SuggestAction(w,old);
            var actual=choice>=0?w.CurrentLegal[choice].Kind.ToString():"none";
            bool selected=healed?actual=="EngageAmulet" && guide.ProposalsFound==1:choice==old;
            var route=new List<string>();
            for(int i=0;i<6 && choice>=0;i++)
            {
                route.Add(w.CurrentPrompt?.Kind.ToString() ?? w.CurrentLegal[choice].Kind.ToString());
                if(!w.Apply(choice) || w.Stopped || !w.PrepareDecision() || w.CurrentActor!=0) break;
                if(w.ActionCount==1) { guide.AdvanceForced(w); choice=0; }
                else choice=guide.SuggestAction(w,0);
            }
            var winner=w.Runner.Winner();
            bool ok=winner==0 && selected && guide.SuffixChecks==1 && guide.SuffixTransitions>0 &&
                guide.SuffixRejections==(healed?1:0) && (!fork || first.SuffixChecks==0);
            if(ok) passed++;
            rows.Add(new{healed,fork,oldAttackLegal=old>=0,route,winner,selected,guide.SuffixChecks,
                guide.SuffixRejections,guide.SuffixTransitions,guide.ProposalsFound,ok});
        }
        var note=new{fixture="engine_suffix_synthetic_past_boundary",passed,rows};
        using(var f=File.Open(output,FileMode.CreateNew,FileAccess.Write))JsonSerializer.Serialize(f,note);
        Console.WriteLine(JsonSerializer.Serialize(note));
        return passed==rows.Count ? 0 : 1;
    }
}
