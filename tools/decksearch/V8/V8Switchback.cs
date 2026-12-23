using System.Runtime.InteropServices;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// R87. Discover conditional second changes in *losing* projected
// continuations. The nomination has to beat not only the starting pilot,
// but each half of the proposed change in isolation. A deferred trigger
// names a public operation, never a slot, draw order or entity identifier.
internal sealed partial class V8TerminalNavigator
{
    internal bool Switchback;
    internal List<int[]> SwitchTape;
    private readonly record struct Clause(int Age,ulong Op);
    private sealed class Gate
    {
        internal readonly Clause Target;
        internal bool Found,Changed;
        internal Gate(Clause target){Target=target;}
    }
    private Gate _activeGate;
    private int _originTurn,_forkTurn=-1,_srQuestions,_srBothLost,_srBranches,_srLocal,
        _srVotes,_srFresh,_srApproval,_srActivation,_srApply,_srLate,_srShort,
        _srOnlyFirst,_srOnlySecond,_srBoth,_srUncertain,_srDrop,_srTied,_srFuture;
    internal object SwitchStats=>!Switchback?null:new {
        questions=_srQuestions,missed=_srBothLost,alternatives=_srBranches,
        repaired=_srLocal,proposals=_srVotes,worlds=_srFresh,issued=_srApproval,
        fired=_srActivation,changed=_srApply,beyond=_srLate,early=_srShort,
        first=_srOnlyFirst,second=_srOnlySecond,joint=_srBoth,
        unknown=_srUncertain,dropped=_srDrop,same=_srTied,scheduled_two=_srFuture
    };

    // Remove hand order, internal indices and material hashes even from
    // the local identity comparison. Resolve from this live legal menu only.
    private static ulong Operation(ReadOnlySpan<float> wire,int e,int index)
    {
        ulong hash=14695981039346656037UL;
        var fields=MemoryMarshal.Cast<float,uint>(wire.Slice(16+52*e+172*index,172));
        for(int i=0;i<fields.Length;i++)
        {
            if(i is 12 or 13 or 14 or 33 or 85 or 137)continue;
            hash=unchecked((hash^fields[i])*1099511628211UL);
        }
        return hash;
    }
    private static int MatchGate(Gate gate,int age,ReadOnlySpan<float> wire,int n,int e,int fallback)
    {
        if(gate.Found || gate.Target.Age!=age)return fallback;
        int selected=-1;
        for(int i=0;i<n;i++)
        {
            if(Operation(wire,e,i)!=gate.Target.Op)continue;
            if(selected>=0)return fallback;
            selected=i;
        }
        if(selected<0)return fallback;
        gate.Found=true;gate.Changed=selected!=fallback;
        return selected;
    }
    private sealed class AlternativesAtReply
    {
        internal readonly HashSet<Clause> Reachable=new();
        internal readonly Dictionary<Clause,float> Offers=new();
        internal void Read(int age,int current,ReadOnlySpan<float> wire,int e,ReadOnlySpan<float> ranks)
        {
            if(age<1 || age>2)return;
            ulong prior=Operation(wire,e,current);
            for(int i=0;i<ranks.Length;i++)
            {
                ulong q=Operation(wire,e,i);var key=new Clause(age,q);
                // The offered event must differ from what the default
                // would do on the first public occasion that could fire it.
                if(!Reachable.Add(key) || q==prior)continue;
                float distance=ranks[current]-ranks[i];
                if(float.IsFinite(distance))Offers[key]=distance;
            }
        }
    }
    private int SwitchAt(V8Wave.Lane l,int actor,int second,out int record)
    {
        record=0;
        int turn=l.Runner.State.PlayerTurnNumber(_seat);
        int e=Math.Max(1,l.View.VisibleEntities.Count),n=l.Actions.Count;
        if(_activeGate!=null)
        {
            int age=turn-_originTurn;
            if(age>_activeGate.Target.Age){_activeGate=null;_srDrop++;return -1;}
            int pick=MatchGate(_activeGate,age,Encode(l),n,e,actor);
            if(!_activeGate.Found)return -1;
            _activeGate=null;_srActivation++;
            if(pick==actor){_srTied++;return -1;}
            _srApply++;if(age>1)_srLate++;
            Pick=pick;_planned=true;return pick;
        }
        if(_srApproval>0 || _srQuestions>=2 || _forkTurn==turn)return -1;
        var wire=Encode(l);
        if(Operation(wire,e,actor)==Operation(wire,e,second))return -1;
        var m0=new Move(actor,Mark(wire,e,actor));var m1=new Move(second,Mark(wire,e,second));
        var orig=new Experiment(actor,default,0);var other=new Experiment(second,default,0);
        _forkTurn=turn;_srQuestions++;
        int salt=V8Seeds.Mix(_key,_turn,l.Main,87059);
        // One projection for proposing, four unused ones for deciding.
        var discovery=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(salt,87103));
        int stream=V8Seeds.Mix(salt,87107);
        var reach=new AlternativesAtReply();var branch=new AlternativesAtReply();
        int a=FinishTrial(discovery,stream,orig,m0,0,search:reach);
        if(a<0){_srUncertain++;return -1;}
        if(a==2)return -1;
        int b=FinishTrial(discovery,stream,other,m1,0,search:branch);
        if(b<0){_srUncertain++;return -1;}
        if(b==2)return -1;
        ++_srBothLost;
        // Each age gets a first chance. Prefer a new opportunity made by
        // the first change; learned action scores split the remaining ties.
        var test=branch.Offers.GroupBy(x=>x.Key.Age)
            .SelectMany(v=>v.OrderBy(x=>reach.Reachable.Contains(x.Key))
                .ThenBy(x=>x.Value).Take(3).Select((x,i)=>(x.Key,i)))
            .OrderBy(x=>x.i).ThenBy(x=>x.Key.Age).ToArray();
        Clause best=default;
        foreach(var t in test)
        {
            var gate=new Gate(t.Key);_srBranches++;
            int d=FinishTrial(discovery,stream,other,m1,0,gate:gate);
            if(!gate.Changed || d!=2)continue;
            _srLocal++;
            int c=FinishTrial(discovery,stream,orig,m0,0,gate:new Gate(t.Key));
            if(c<0 || c>=d)continue;
            best=t.Key;break;
        }
        if(best.Age==0)return -1;
        _srVotes++;int full=0,without=0,alone=0,incomplete=0,down=0,joint=0;
        var tally=new int[4*4];
        for(int j=0;j<4;j++)
        {
            int key=V8Seeds.Mix(salt,87221,j);
            var deal=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(salt,87223,j));
            int x=FinishTrial(deal,key,orig,m0,j);
            int y=FinishTrial(deal,key,other,m1,j);
            int z=FinishTrial(deal,key,orig,m0,j,gate:new Gate(best));
            var trial=new Gate(best);
            int w=FinishTrial(deal,key,other,m1,j,gate:trial);
            _srFresh++;
            tally[j*4]=x;tally[j*4+1]=y;tally[j*4+2]=z;tally[j*4+3]=w;
            if(x<0 || y<0 || z<0 || w<0){incomplete++;continue;}
            if(y>x)_srOnlyFirst++;
            if(z>x)_srOnlySecond++;
            if(w>Math.Max(x,Math.Max(y,z))){joint++;_srBoth++;}
            if(w<x || w<y || w<z)down++;
            full+=w-x;without+=w-y;alone+=w-z;
        }
        _srUncertain+=incomplete;
        bool approve=incomplete==0 && down==0 && joint>=1 &&
                     full>=2 && without>=2 && alone>=2;
        if(SwitchTape!=null)
            SwitchTape.Add([l.Main,turn,actor,second,best.Age,approve?1:0,..tally]);
        if(!approve)return -1;
        _originTurn=turn;_activeGate=new Gate(best);
        _srApproval++;
        if(best.Age>1)_srFuture++;
        if(turn<=4)_srShort++;
        Pick=second;_planned=true;return Pick;
    }
}
