using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// R99. Backward slice of a successful projected play. Its only possible
// instructions refer to resources present in the original public hand.
// Neither a speculative action string nor a future identity can be used.
internal sealed partial class V8TerminalNavigator
{
    private sealed class UseProgram
    {
        internal readonly Dictionary<Claim,int> Until=new();
        private readonly Dictionary<Claim,int> _first=new();
        internal bool Blocks(PlayerAction a,int age)
        {
            foreach(var (item,release) in Until)
                if(age<release && Uses(a,item))return true;
            return false;
        }
        internal int Allowed(V8Wave.Lane l,int pick,ReadOnlySpan<float> rank,int age)
        {
            if(!Blocks(l.Legal[pick],age))return pick;
            int best=-1;
            for(int j=0;j<l.Actions.Count;j++)
                if(!Blocks(l.Legal[j],age) && (best<0 || rank[j]>rank[best]))best=j;
            return best<0?pick:best;
        }
        internal void Used(PlayerAction action,int age)
        {
            foreach(var item in Until.Keys)
                if(Uses(action,item))_first.TryAdd(item,age);
        }
        internal UseProgram Slice(int origin)
        {
            var result=new UseProgram();
            foreach(var (k,v) in _first)
                if(v>origin)result.Until.Add(k,v-origin);
            return result;
        }
        internal int Realized=>_first.Count;
    }

    internal bool LearnUses;
    private UseProgram _currentUses;
    private int _useStart=-1,_useAsked,_useTurn=-1,_useReviewed=-1;
    private int _useVisited,_useSamples,_useDiscovery,_useWins,_useViable,_useSelected,
        _useValidation,_useFavorable,_useUnfavorable,_useVerified,_useProofs,_useInvalid,
        _useAccepted,_useMore,_useAcross,_useTwo,_useGroup,_useObserved,_useExpired,
        _useContested,_useRejected,_useTerminated,_useApplied,_usePrimary,_useWithdrawals;
    internal object UseStats=>!LearnUses?null:new {
        visited=_useVisited,questions=_useAsked,samples=_useSamples,discovery=_useDiscovery,
        wins=_useWins,viable=_useViable,selected=_useSelected,validation=_useValidation,
        better=_useFavorable,worse=_useUnfavorable,verified=_useVerified,proven=_useProofs,
        invalid=_useInvalid,accepted=_useAccepted,more=_useMore,across=_useAcross,two=_useTwo,
        group=_useGroup,observed=_useObserved,expired=_useExpired,contested=_useContested,
        rejected=_useRejected,terminal=_useTerminated,applied=_useApplied,primary=_usePrimary,
        withdrawn=_useWithdrawals
    };

    private int UseOutcome(MatchRunner world,int initial,Move move,int key,int style,UseProgram policy)
    {
        _useSamples++;
        int score=BridgeOutcome(world,initial,move,key,style,3,default,0,policy);
        if(score==-2)_useInvalid++;
        return score;
    }
    private static UseProgram Shift(UseProgram p,int age)
    {
        var result=new UseProgram();
        foreach(var (k,v) in p.Until)
            if(v>age)result.Until[k]=v-age;
        return result;
    }
    // Only freshly resampled worlds may certify a program. On a later
    // turn we recompute on the actual public menu and allow a veto.
    private bool Defend(V8Wave.Lane l,int turn,Move direct,Move keep,UseProgram frozen,int seed,bool renewal,
                        out int yes,out int no,out int use)
    {
        yes=0;no=0;use=0;
        int count=renewal?2:3;
        for(int w=0;w<count;w++)
        {
            var state=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,99179,w));
            int key=V8Seeds.Mix(seed,99181,w);
            var policy=Shift(frozen,0);
            int a=UseOutcome(state,turn,direct,key,w,new UseProgram());
            int b=UseOutcome(state,turn,keep,key,w,policy);
            _useValidation++;
            if(a< -1 || b< -1 || a==0 || (a>0 && b<=0))no++;
            if(a==-1 && b>0)
            {
                yes++;
                if(policy.Realized>0)use++;
            }
        }
        _useFavorable+=yes;_useUnfavorable+=no;_useVerified+=use;
        return no==0 && (renewal || use>0);
    }
    private int Respect(V8Wave.Lane l,int direct,int second,int turn,out bool done)
    {
        done=false;
        if(_currentUses==null)return -1;
        int age=turn-_useStart;
        foreach(var (k,time) in _currentUses.Until.ToArray())
        {
            if(!Present(l,k) || age>=time)
            {
                if(age>=time && Present(l,k))_useObserved++;
                else _useExpired++;
                _currentUses.Until.Remove(k);
            }
        }
        if(_currentUses.Until.Count==0){_currentUses=null;return -1;}
        done=true;
        if(!_currentUses.Blocks(l.Legal[direct],age))return -1;
        int e=Math.Max(1,l.View.VisibleEntities.Count),n=l.Actions.Count;
        var wire=Encode(l);
        var rank=new float[n];
        TimePolicy.Choose(wire,e,n,default,rank,out _,out _);
        int alternate=!_currentUses.Blocks(l.Legal[second],age)?second:_currentUses.Allowed(l,direct,rank,age);
        if(alternate==direct){_currentUses=null;_useWithdrawals++;return -1;}
        if(age>0 && _useReviewed!=turn)
        {
            _useReviewed=turn;_useContested++;
            var a=new Move(direct,Mark(wire,e,direct));
            var b=new Move(alternate,Mark(wire,e,alternate));
            if(!Defend(l,turn,a,b,Shift(_currentUses,age),V8Seeds.Mix(_key,l.Main,99419),true,
                        out _,out _,out _))
            {
                _currentUses=null;_useRejected++;return -1;
            }
        }
        _useMore++;
        if(age>0)_useAcross++;
        if(age>1)_useTwo++;
        _useApplied++;
        _planned=true;
        return Pick=alternate;
    }

    // The existing planner retains priority. Its output is identical on
    // both arms until the first independently confirmed intervention.
    internal int LearnFromUse(V8Wave.Lane l,int direct,int second,int existing,out int trace)
    {
        trace=0;
        if(existing>=0)
        {
            if(_currentUses!=null){_currentUses=null;_useWithdrawals++;}
            return existing;
        }
        int n=l.Actions.Count;
        if(l.P!=null || l.Runner.Phase!=MatchPhase.Playing || l.Actor!=_seat || l.PerspectiveSlot!=0 ||
           l.Runner.ActivePlayer!=_seat || n<2 || l.Runner.IsWaitingForInput || _defer.Id!=0)return -1;
        int start=l.Runner.State.PlayerTurnNumber(_seat);
        int next=Respect(l,direct,second,start,out bool decided);
        if(decided)return next;
        if(_useAsked>=4 || start==_useTurn)return -1;
        int seed=V8Seeds.Mix(_key,start,l.Main,99079);
        var origin=l.View.VisibleEntities.Where(x=>x.IsSelf && x.Zone=="hand")
            .Select(x=>new Claim(x.EntityId,x.CardId)).ToArray();
        var disputed=origin.Where(c=>Uses(l.Legal[direct],c)).ToArray();
        if(disputed.Length==0)return -1;
        _useVisited++;
        int e=Math.Max(1,l.View.VisibleEntities.Count);
        var wire=Encode(l);
        if(TimePolicy.CloseNow(wire,e,n)>=.02f)return -1;
        if(TimePolicy.Opportunity(wire,e,n)<TimePolicy.Cut*.4f && seed%3!=0)return -1;
        var rank=new float[n];
        TimePolicy.Choose(wire,e,n,new(2,2,0),rank,out _,out _);
        var focus=disputed[seed%disputed.Length];
        int save=Uses(l.Legal[second],focus)?Other(l,rank,focus):second;
        if(save<0)return -1;
        var a=new Move(direct,Mark(wire,e,direct));
        var b=new Move(save,Mark(wire,e,save));
        // Exploration includes the threatened object and random groups of
        // other current objects. The compiler deletes every untouched
        // member and replaces a fixed duration by its actual first use.
        var rest=origin.Where(c=>c!=focus && !Uses(l.Legal[save],c)).ToArray();
        new Random(V8Seeds.Mix(seed,99083)).Shuffle(rest.AsSpan());
        _useAsked++;_useTurn=start;
        UseProgram chosen=null;
        int best=-1;
        int[] table=new int[22];Array.Fill(table,-3);
        table[0]=l.Main;table[1]=l.View.TurnNumber;table[2]=direct;table[3]=second;
        table[4]=save;table[5]=-1;table[6]=n;table[7]=0;
        for(int w=0;w<2;w++)
        {
            var state=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,99121,w));
            int key=V8Seeds.Mix(seed,99131,w);
            int control=UseOutcome(state,start,a,key,w,new UseProgram());
            table[8+4*w]=control;
            if(control!=-1)continue;
            int width=w==0?0:Math.Min(rest.Length,2);
            var probe=new UseProgram();
            probe.Until[focus]=3;
            for(int j=0;j<width;j++)probe.Until[rest[j]]=3;
            _useDiscovery++;
            int horizon=UseOutcome(state,start,b,key,w,probe);
            table[9+4*w]=horizon;
            if(horizon<=0)continue;
            _useWins++;
            var reduced=probe.Slice(0);
            table[10+4*w]=reduced.Until.Count;
            if(!reduced.Until.ContainsKey(focus) || !reduced.Blocks(l.Legal[direct],0))continue;
            _useViable++;
            // A sparse program must still win after removing the extras.
            int replay=UseOutcome(state,start,b,key,w,Shift(reduced,0));
            table[11+4*w]=replay;
            if(replay<=0)continue;
            _useProofs++;
            if(chosen==null || reduced.Until.Count<chosen.Until.Count)
                {chosen=reduced;best=w;}
        }
        if(chosen!=null)
        {
            _useSelected++;
            bool ok=Defend(l,start,a,b,chosen,seed,false,out int yes,out int no,out int used);
            table[7]=chosen.Until.Count;table[16]=best;table[17]=yes;table[18]=no;table[19]=used;
            table[20]=chosen.Until[focus];table[21]=chosen.Until.Values.Max();
            if(ok)
            {
                _useAccepted++;_useApplied++;
                if(chosen.Until.Count>1)_useGroup++;
                if(chosen.Until[focus]>1)_usePrimary++;
                _useStart=start;_currentUses=chosen;_useReviewed=-1;
                Pick=save;_planned=true;table[5]=save;
            }
        }
        if(ChoiceProof!=null){ChoiceProof.Add(table);trace=ChoiceProof.Count;}
        return Pick;
    }
    private void ReleaseOnTerminal()
    {
        if(LearnUses && _currentUses!=null && Pick>=0)
        {
            _currentUses=null;
            _useTerminated++;
        }
    }
}
