namespace ShadowverseFan.DeckSearch.V8;

// R83. Do not value the initial move under a continuation and then
// unconditionally hand its next decisions back to another actor.
// Keep a tiny public, revocable certificate, never a world or a card id.
internal sealed partial class V8TerminalNavigator
{
    internal bool LinkedRoute;
    private readonly record struct PublicPoint(int Age,int Slot,ulong Visible,int Index,ulong Token);
    private sealed class PathSketch
    {
        internal readonly List<PublicPoint> Points=[];
        private readonly int[] _count=new int[3];
        internal void Note(V8Wave.Lane l,int age,int n,int e,int pick,V8TerminalNavigator pilot)
        {
            if((uint)age>2 || _count[age]>=14 || n<2 || l.P!=null ||
               l.Actor!=pilot._seat || l.Runner.ActivePlayer!=pilot._seat)return;
            var wire=pilot.Encode(l);
            Points.Add(new(age,_count[age]++,Observation(wire,e,n),pick,Mark(wire,e,pick)));
        }
    }
    private readonly record struct Endorsed(PublicPoint Point,int Exact);
    private readonly List<Endorsed> _endorsed=[];
    private int _proofStart=-1,_proofAge=-1,_position;
    private int _pBegun,_pFresh,_pUseful,_pSlots,_pSuggestions,_pExact,_pSame,
              _pTrials,_pAuthorized,_pUnknown,_pExpense,_pAcross,_pSpent,_pRejected,_pEarly,
              _pFirst=-1,_pLater,_pRepeated;
    internal object ExecutionStats=>!LinkedRoute?null:new {
        planned=_pBegun,covered=_pFresh,eligible=_pUseful,slots=_pSlots,
        offered=_pSuggestions,exact=_pExact,agreed=_pSame,checks=_pTrials,
        approved=_pAuthorized,unknown=_pUnknown,extra_rollouts=_pExpense,
        applied=_pSpent,crossed=_pAcross,rejected=_pRejected,early=_pEarly,
        first=_pFirst,second_turn=_pLater,additional=_pRepeated
    };

    private void CompileRoute(V8Wave.Lane root,List<PathSketch> found,List<PathSketch> checks)
    {
        _endorsed.Clear();_pBegun++;
        _proofStart=root.Runner.State.PlayerTurnNumber(_seat);_proofAge=-1;
        // Only programs proposed on the initial two worlds are eligible.
        // Independent wins may veto an action, never invent a new one.
        foreach(var group in found.SelectMany(x=>x.Points).GroupBy(x=>(x.Age,x.Slot)))
        {
            PublicPoint p=group.First();
            if(group.Any(x=>x.Token!=p.Token))continue;
            int ok=0,exact=0;
            foreach(var q in checks)
            {
                var candidate=q.Points.Find(x=>x.Age==p.Age && x.Slot==p.Slot);
                if(candidate.Token!=p.Token)continue;
                ok++;
                if(candidate.Visible==p.Visible && candidate.Index==p.Index)exact++;
            }
            if(ok<2)continue;
            _endorsed.Add(new(p,exact));_pUseful++;
        }
        if(_endorsed.Count>0)_pFresh++;
    }

    private int EnactRoute(V8Wave.Lane lane,int actor)
    {
        if(_endorsed.Count==0)return -1;
        int own=lane.Runner.State.PlayerTurnNumber(_seat);
        int age=own-_proofStart;
        if((uint)age>2){_endorsed.Clear();return -1;}
        if(_proofAge!=age){_proofAge=age;_position=0;}
        int slot=_position++;
        var found=_endorsed.FindIndex(o=>o.Point.Age==age && o.Point.Slot==slot);
        if(found<0)return -1;
        var next=_endorsed[found];var p=next.Point;
        _pSlots++;
        // Existing withdrawal/renewal logic takes priority; the original
        // reservation never gets cancelled just by a memo from a simulation.
        if(_defer.Id!=0 && Uses(lane.Legal[actor],_defer))return -1;
        int n=lane.Actions.Count,e=Math.Max(1,lane.View.VisibleEntities.Count);
        var wire=Encode(lane);
        bool exact=next.Exact>=2 && Observation(wire,e,n)==p.Visible &&
                   (uint)p.Index<(uint)n && Mark(wire,e,p.Index)==p.Token;
        int proposed=-1;
        if(exact)proposed=p.Index;
        else
        {
            // A changed visible world is a new problem. Do not replay a
            // numeric action or force an ambiguous target on the player.
            for(int i=0;i<n;i++)
            {
                if(Mark(wire,e,i)!=p.Token)continue;
                if(proposed>=0)return -1;
                proposed=i;
            }
            if(proposed<0 || _defer.Id!=0)return -1;
        }
        if(_defer.Id!=0 && Uses(lane.Legal[proposed],_defer))return -1;
        _pSuggestions++;
        if(proposed==actor){_pSame++;return -1;}
        if(!exact)
        {
            // Three newly projected deals price the lone surviving proposal.
            // They cannot originate new instructions. The prior move wins ties.
            int seed=V8Seeds.Mix(_key,_turn,lane.Main,85103);
            var first=new Move(actor,Mark(wire,e,actor));
            var other=new Move(proposed,p.Token);
            int gain=0,lost=0;
            _pTrials++;
            for(int j=0;j<3;j++)
            {
                var deal=V8Prospect.Project(lane.Runner,_seat,_pool,V8Seeds.Mix(seed,85201,j));
                int key=V8Seeds.Mix(seed,85217,j);
                int a=FinishTrial(deal,key,new(actor,default,0),first,j);
                int b=FinishTrial(deal,key,new(proposed,default,0),other,j);
                _pExpense+=2;
                if(a<0 || b<0){lost++;_pUnknown++;}
                else if(b>a)gain++;
                else if(b<a)lost++;
            }
            if(gain==0 || lost!=0){_pRejected++;return -1;}
            _pAuthorized++;
        }
        else _pExact++;
        if(_pSpent>0)_pRepeated++;
        if(age>0)_pAcross++;
        if(age==2)_pLater++;
        if(_pFirst<0)_pFirst=own;
        if(own<=4)_pEarly++;
        _pSpent++;
        Pick=proposed;_planned=true;
        return proposed;
    }
}
