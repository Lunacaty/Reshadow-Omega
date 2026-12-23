using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// R117. Both sides of a forecast know how to close. A hypothetical
// response may terminate one branch, never prescribe a live action.
internal sealed partial class V8TerminalNavigator
{
    internal bool ReplyRace;
    private int _raceTurns,_raceProbes,_racePaths,_raceWitnesses,_raceDrift;

    private bool OpponentCanFinish(V8Wave.Lane at,int seed,int ply,ref int inspected)
    {
        int foe=1-_seat;
        if(!ReplyRace || !FallbackBridge || at.Actor!=foe || at.Runner.ActivePlayer!=foe ||
           at.P!=null || at.Runner.TurnNumber==inspected || at.Actions.Count<2)return false;
        _raceTurns++;
        int e=Math.Max(1,at.View.VisibleEntities.Count);
        if(TimePolicy.CloseNow(Encode(at),e,at.Actions.Count)<.012f)return false;
        inspected=at.Runner.TurnNumber;
        _raceProbes++;
        int k=V8Seeds.Mix(seed,117431,ply);
        var reply=new V8TerminalNavigator(_model,_encoder,_pool,foe,4,k);
        reply._turn=inspected;
        // Solve first re-samples the *responder's* unknowns, then verifies
        // its first proposal on three untouched responder-side hypotheses.
        var plan=reply.Solve(at,k);
        _racePaths+=reply._paths;
        if(plan==null)return false;
        // Judge only on the initial sampled world. No reads of the live
        // root's hidden information; no projection-specific move export.
        var r=MatchRunner.AttachPlaying(at.Runner.State.CloneFastExact(V8Seeds.Mix(k,117437)),at.Runner);
        var lane=new V8Wave.Lane(r);
        foreach(var step in plan)
        {
            if(r.Phase!=MatchPhase.Playing || r.ActivePlayer!=foe || r.TurnNumber!=inspected ||
               !lane.Ready() || lane.Actor!=foe || (uint)step.Number>=(uint)lane.Actions.Count ||
               Mark(reply.Encode(lane),Math.Max(1,lane.View.VisibleEntities.Count),step.Number)!=step.Mark)
            { _raceDrift++;return false; }
            lane.Apply(step.Number);
            if(lane.Reason!=0){_raceDrift++;return false;}
        }
        if(r.Phase!=MatchPhase.Finished || r.Winner()!=foe){_raceDrift++;return false;}
        _raceWitnesses++;
        return true;
    }
}
