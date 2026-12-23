using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V9;

// Fault regression fixtures only, isolated from self-play, proposal and evaluation.
internal static class V9ChoiceProbe
{
    internal static int Run(CardPoolRuntime pool, V9RuleGraph graph, string path)
    {
        if(File.Exists(path)) throw new InvalidDataException("existing output");
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var rows=new List<object>();
        bool choicesOk=true;
        foreach (var (n,extra) in new[]{(2,true),(4,true),(4,false),(5,true)})
        {
            var st=V9SolverSelfTest.CreateIdleMatch(pool,out var r,out _);
            st.WriteCounter(0,st.Schema.Counter("max_pp"),10);
            st.WriteCounter(0,st.Schema.Counter("pp"),10);
            var card=st.SpawnCard(10131310,ZoneRef.Hand,0);
            var held=st.SpawnCard(10133310,ZoneRef.Hand,0);
            var alt=extra ? st.SpawnCard(10134310,ZoneRef.Hand,0) : null;
            var draw=st.SpawnCard(10131310,ZoneRef.Deck,0);
            V9SolverSelfTest.DrainFixture(r);
            var sb=st.Schema.Counter("spellboost");
            held.Counters[sb]=n;
            held.Counters[st.Schema.Counter("X")]=n;
            bool play=r.PlayCard(card);
            var pc=r.PendingChoice;
            bool menu=pc!=null && pc.Candidates.Contains(held.EntityId);
            bool rejected=menu && !r.SubmitChoice(pc.ChoiceId,new[]{draw.EntityId});
            bool ok=menu && r.SubmitChoice(pc.ChoiceId,new[]{held.EntityId});
            int now=held.Counters.TryGetValue(sb,out int v)?v:-1;
            int other=extra && alt.Counters.TryGetValue(sb,out int u)?u:-1;
            choicesOk&=play && menu && rejected && ok && !r.Vm.StateCorrupted && r.PendingChoice==null
                && st.Players[0].Hand.Contains(draw) && (!extra || other==1)
                && (n==2 ? now==4 && held.Def.CardId==10133310 : held.Def.CardId==90033310);
            rows.Add(new {n,extra,play,menu,rejected,ok,fault=r.Vm.StateCorrupted,msg=r.Vm.FaultMessage,
                face=held.Def.CardId,now,other,drawn=st.Players[0].Hand.Contains(draw),waiting=r.PendingChoice!=null});
        }
        var stock=new List<object>();
        bool okAll=true;
        // Threshold, off by one, and overflow of the *second* generated card.
        foreach(var (combo,initial) in new[]{(1,1),(2,1),(2,8),(2,9)})
        {
            var s=V9SolverSelfTest.CreateIdleMatch(pool,out var r,out _);
            s.WriteCounter(0,s.Schema.Counter("max_pp"),10);
            s.WriteCounter(0,s.Schema.Counter("pp"),10);
            s.WriteCounter(0,s.Schema.Counter("combo"),combo);
            var face=s.SpawnCard(10112210,ZoneRef.Hand,0);
            for(int i=1;i<initial;i++)s.SpawnCard(10112120,ZoneRef.Hand,0);
            V9SolverSelfTest.DrainFixture(r);
            var branch=SymbolicAfter(r,face);
            int symbolic=branch.Entities.Count(e=>e.Zone==ZoneRef.Hand && e.CardId==90011310);
            bool played=r.PlayCard(face);
            V9SolverSelfTest.DrainFixture(r);
            int engine=s.Players[0].Hand.Count(e=>e.Def.CardId==90011310 && s.EffectiveCost(e)==0);
            int expected=(combo>=2 && initial<9)?1:0;
            bool pass=played && !r.Vm.StateCorrupted && symbolic==engine && engine==expected;
            okAll&=pass;stock.Add(new{combo,initial,symbolic,engine,pass});
        }
        foreach(var follower in new[]{true,false})
        {
            var s=V9SolverSelfTest.CreateIdleMatch(pool,out var r,out _);
            s.WriteCounter(0,s.Schema.Counter("max_pp"),10);
            s.WriteCounter(0,s.Schema.Counter("pp"),10);
            var spell=s.SpawnCard(10012310,ZoneRef.Hand,0);
            var watched=s.SpawnCard(10113130,ZoneRef.Hand,0);watched.Cost=1;
            var gone=s.SpawnCard(follower?10112120:10112210,ZoneRef.Board,0);
            V9SolverSelfTest.DrainFixture(r);
            var branch=SymbolicAfter(r,spell);
            int symbolic=branch.Entities.Single(e=>e.Id.EntityId==watched.EntityId).EffectiveCost;
            bool played=r.PlayCard(spell);
            V9SolverSelfTest.DrainFixture(r);
            int engine=s.EffectiveCost(watched);
            bool pass=played && !r.Vm.StateCorrupted && gone.Zone==ZoneRef.Hand
                && symbolic==engine && engine==(follower?0:1);
            okAll&=pass;stock.Add(new{follower,symbolic,engine,left=gone.Zone==ZoneRef.Hand,pass});
        }
        // A writer targeting a different hand card is not itself a receiver.
        bool receiverOk=true;
        {
            var st=V9SolverSelfTest.CreateIdleMatch(pool,out var r,out _);
            st.WriteCounter(0,st.Schema.Counter("max_pp"),10);st.WriteCounter(0,st.Schema.Counter("pp"),10);
            var spell=st.SpawnCard(10131310,ZoneRef.Hand,0);
            int[] defs={10131310,10132110,10134120,10132130,10134310};
            var faces=defs.Select(id=>st.SpawnCard(id,ZoneRef.Hand,0)).ToArray();
            st.SpawnCard(10133320,ZoneRef.Deck,0);V9SolverSelfTest.DrainFixture(r);
            var after=SymbolicAfter(r,spell);
            int[] prices=faces.Select(f=>after.Entities.Single(e=>e.Id.EntityId==f.EntityId).Spellboost).ToArray();
            bool active=r.PlayCard(spell);
            var pc=r.PendingChoice;
            bool[] offered=faces.Select(f=>pc!=null && pc.Candidates.Contains(f.EntityId)).ToArray();
            bool applied=pc!=null && r.SubmitChoice(pc.ChoiceId,new[]{faces[3].EntityId});
            int[] counters=faces.Select(f=>f.Counters.GetValueOrDefault(st.Schema.Counter("spellboost"))).ToArray();
            receiverOk=active&&applied&&!r.Vm.StateCorrupted&&offered.SequenceEqual(new[]{false,false,false,true,true})
                && counters.SequenceEqual(new[]{0,0,0,2,1}) && prices.SequenceEqual(counters);
            stock.Add(new{offered,engine=counters,symbolic=prices,receiverOk});
        }
        File.WriteAllText(path,JsonSerializer.Serialize(new{choices=rows,stock,okAll,choicesOk,receiverOk}));
        return okAll&&choicesOk&&receiverOk ? 0:2;

        SymbolicWorldState SymbolicAfter(MatchRunner runner,RuntimeEntity card)
        {
            using var solver=new V9BackwardSolver(graph);
            solver.Solve(runner,0,expansionBudget:1,maxTurnSpan:0);
            return solver.UnresolvedBudgetTasks.First(t=>t.PrefixSteps.Count==1 &&
                t.PrefixSteps[0].SubjectEntityId==card.EntityId).State;
        }
    }
}
