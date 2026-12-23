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

// Targeted, isolated engineering fixtures. Never called from wave, training,
// policy, search ordering, or the held-out mechanism scoring path.
internal static class V9ActivationProbe
{
    internal static int Run(CardPoolRuntime pool,V9RuleGraph graph,string path)
    {
        if(File.Exists(path)) throw new InvalidDataException("output exists");
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var ops=V9SolverPrograms.For(graph);
        var printed=graph.Operators.Where(x=>x.ActionKind==PlayerActionKind.EngageAmulet &&
            !x.IsAlternateForm && x.GrantTemplate==null && x.CardId>0).ToArray();
        var pay=new List<object>();
        int exact=0;
        foreach(var op in printed)
        {
            var st=V9SolverSelfTest.CreateIdleMatch(pool,out var r,out _);
            var face=st.SpawnCard(op.CardId,ZoneRef.Board,0);
            V9SolverSelfTest.DrainFixture(r);
            if(face.Zone!=ZoneRef.Board) continue;
            int charge=V9SolverPrograms.Fee(op);
            var vals=new List<bool>();
            foreach(int pp in new[]{Math.Max(0,charge-1),charge}.Distinct())
            {
                st.WriteCounter(0,st.Schema.Counter("max_pp"),Math.Max(1,charge));
                st.WriteCounter(0,st.Schema.Counter("pp"),pp);
                var legal=r.Turns.CanEngageAmulet(0,face,out int engineCharge);
                var sym=SymbolicWorldState.FromObservableState(st,0,graph);
                var subject=sym.Entities.Single(e=>e.Id.EntityId==face.EntityId);
                var choice=ops.Activation(subject);
                var observed=choice!=null && V9SymbolicConstraints.ValidateActionPreconditions(sym,choice,subject,null,out _);
                bool match=observed==legal && (!legal || V9SolverPrograms.Fee(choice)==engineCharge);
                vals.Add(match);
            }
            if(vals.All(ok=>ok)) exact++;
            pay.Add(new{face=op.CardId,charge,observed=vals});
        }

        // The positive card is fixture data only: printed cost 2, activation
        // 0, self-destroy + choose a follower to get +1/+1. Put a fresh
        // non-attacker first so simply taking target zero cannot succeed.
        const int fixture=10112210;
        int unit=pool.AllCards.Values.First(c=>!c.IsToken && c.Kind==CardKind.Follower &&
            c.Abilities.Count==0 && (c.InnateKeywords==null || c.InnateKeywords.Count==0)).CardId;
        var cases=new List<object>();
        int passed=0;
        foreach(string pattern in new[]{"on_board","reversed","from_hand","already_used","silenced","insufficient_hand_pp"})
        {
            var s=V9SolverSelfTest.CreateIdleMatch(pool,out var r,out _);
            bool hand=pattern is "from_hand" or "insufficient_hand_pp";
            int pp=pattern=="from_hand"?2:pattern=="insufficient_hand_pp"?1:0;
            s.WriteCounter(0,s.Schema.Counter("pp"),pp);
            s.WriteCounter(0,s.Schema.Counter("max_pp"),Math.Max(1,pp));
            s.WriteCounter(0,s.Schema.Counter("ep"),0);
            s.WriteCounter(0,s.Schema.Counter("sep"),0);
            var target=s.SpawnCard(unit,ZoneRef.Board,0);
            var decoy=s.SpawnCard(unit,ZoneRef.Board,0);
            if(pattern!="reversed") (target,decoy)=(decoy,target);
            var host=s.SpawnCard(fixture,hand?ZoneRef.Hand:ZoneRef.Board,0);
            V9SolverSelfTest.DrainFixture(r);
            target.EnteredTurn=s.PlayerTurnNumber(0)-1;
            target.Attack=2;
            decoy.Attack=1; decoy.EnteredTurn=s.PlayerTurnNumber(0);
            decoy.AttacksThisTurn=1;
            host.EngagedThisTurn=pattern=="already_used";
            host.IsSilenced=pattern=="silenced";
            s.Players[1].Leader.Life=3;
            using var solver=new V9BackwardSolver(graph);
            var ans=solver.Solve(r,0,128,maxTurnSpan:0,verifySeed:7114103);
            var steps=ans.VerifiedPrefix;
            var trigger=steps.FirstOrDefault(x=>x.ActionKind==PlayerActionKind.EngageAmulet);
            bool expect=pattern is "on_board" or "reversed" or "from_hand";
            bool bound=trigger!=null && trigger.SubjectEntityId==host.EntityId &&
                trigger.ChoiceSelections.Any(ids=>ids.SequenceEqual(new[]{target.EntityId})) &&
                steps.Any(x=>x.ActionKind==PlayerActionKind.Attack && x.SubjectEntityId==target.EntityId);
            bool ok=expect ? ans.Solved && bound && (!hand || steps[0].ActionKind==PlayerActionKind.PlayCard) : !ans.Solved;
            if(ok) passed++;
            cases.Add(new{pattern,ok,expect,ans.Solved,bound,verified=ans.Accounting.VerifiedPrefixes,
                route=steps.Select(x=>x.ActionKind.ToString()).ToArray(),errors=ans.Refinements.Take(2).Select(e=>e.FailureReason).ToArray()});
        }
        var note=new{tested=pay.Count,matched=exact,fixtures=cases.Count,passed};
        using(var f=File.Open(path,FileMode.CreateNew,FileAccess.Write)) JsonSerializer.Serialize(f,new{note,pay,cases});
        Console.WriteLine(JsonSerializer.Serialize(note));
        return passed==cases.Count && exact==pay.Count && exact>0 ? 0:1;
    }
}
