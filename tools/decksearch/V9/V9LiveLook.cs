using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
namespace ShadowverseFan.DeckSearch.V9;

// Receding-horizon public-information search controller used by the isolated
// deployment candidate. It cannot read a match, a deck list or private cards.
// The caller supplies verified moves and scores from two shared public worlds.
internal sealed class V9LiveLook
{
    internal const int Worlds=2, Width=3, FullWidth=4, PlyCap=28, MaxTurnDepth=2;
    private int _last=-1;
    internal int Calls,Unresolved,Changed,Transitions,Proofs,ProofEdits,Deep,Terminal,Leaves,Nominated,ChosenTyped;
    internal readonly List<object> Decisions=new();
    internal bool CanOpen(int ownTurn)=>ownTurn>=2 && _last!=ownTurn;
    internal Quote Open(int ownTurn,int raw,int[] ordered,int ordinal=-1,int typed=-1,string reason=null,
        bool full=false,V9LiveCampaign.Move[] plans=null)
    {
        plans??=new V9LiveCampaign.Move[ordered.Length];
        bool bound=plans.Length==ordered.Length && ordered.Length>0 && plans[0]==null &&
            plans.Select((p,i)=>p==null||p.Pick==ordered[i]).All(ok=>ok);
        if(!bound||(!full&&!CanOpen(ownTurn))||(!full&&plans.Any(x=>x!=null))||
           ordered.Length<2||ordered.Length>(full?FullWidth:Width)||ordered[0]!=raw||
           ordered.Select((a,i)=>(a,plans[i]?.Axis,plans[i]?.Focus??0)).Distinct().Count()!=ordered.Length||ordered.Any(i=>i<0))
            throw new InvalidDataException("Illegal live search menu");
        _last=ownTurn;Calls++;
        if(typed>=0||plans.Any(x=>x!=null))Nominated++;
        return new Quote(this,ownTurn,ordered,ordinal,typed,reason,full,plans);
    }
    internal sealed class Quote
    {
        private readonly V9LiveLook _origin;
        private readonly double?[,] _value;
        private readonly bool[,] _done;
        private readonly int[,] _depth;
        private readonly bool[,] _terminal;
        private readonly long _started=Stopwatch.GetTimestamp();
        internal readonly int Turn,Ordinal;
        private readonly int _typed;
        private readonly string _basis;
        internal readonly int[] Actions;
        internal readonly bool Full;
        internal readonly V9LiveCampaign.Move[] Plans;
        internal V9LiveCampaign.Move ChosenMove=>_best>=0?Plans[_best]:null;
        internal bool ChosenPlan=>ChosenMove!=null;
        internal int Stride=>Full?FullWidth:Width;
        private readonly V9LiveCampaign.Witness[,][] _witness;
        private int _count,_best=-1;
        internal Quote(V9LiveLook from,int turn,int[] acts,int ordinal,int typed,string basis,bool full,V9LiveCampaign.Move[] plans)
        {
            _origin=from;Turn=turn;Actions=acts;Ordinal=ordinal;_typed=typed;_basis=basis;Full=full;Plans=plans;
            if(Full)_witness=new V9LiveCampaign.Witness[Worlds,acts.Length][];
            _value=new double?[Worlds,acts.Length];_done=new bool[Worlds,acts.Length];
            _depth=new int[Worlds,acts.Length];_terminal=new bool[Worlds,acts.Length];
        }
        internal bool Mark(int slot,double? score,int plies,int turns,bool terminal,V9LiveCampaign.Witness[] trace=null)
        {
            int w=slot/Stride,a=slot%Stride;
            if(w>=Worlds||a>=Actions.Length||_done[w,a]||plies<0||plies>(Full?V9LiveCampaign.PlyCap:PlyCap)+1||
               score.HasValue&&(!double.IsFinite(score.Value)||score.Value<0||score.Value>1))
                throw new InvalidDataException("Invalid live search return");
            _done[w,a]=true;_count++;_value[w,a]=score;_depth[w,a]=turns;_terminal[w,a]=terminal;
            if(Full)_witness[w,a]=trace??Array.Empty<V9LiveCampaign.Witness>();
            _origin.Transitions+=plies;
            if(score.HasValue)
            {
                if(turns>=2)_origin.Deep++;
                if(terminal)_origin.Terminal++;else _origin.Leaves++;
            }
            return _count==Worlds*Actions.Length;
        }
        internal bool Practice{get;private set;}
        internal int Close(bool allowPractice=false)
        {
            if(_count!=Worlds*Actions.Length)throw new InvalidDataException("Unpaired live comparison");
            int best=0;if(Enumerable.Range(0,Worlds).Any(w=>!_value[w,0].HasValue))_origin.Unresolved++;
            else
            {
                double merit=.045;
                for(int j=1;j<Actions.Length;j++)
                {
                    if(Enumerable.Range(0,Worlds).Any(w=>!_value[w,j].HasValue))continue;
                    var differences=Enumerable.Range(0,Worlds).Select(w=>_value[w,j].Value-_value[w,0].Value).ToArray();
                    // A confident opportunity must survive both common draws.
                    // In particular a known loss cannot outrank a non-loss in
                    // the same experiment merely because a second world wins.
                    bool lost=Enumerable.Range(0,Worlds).Any(w=>_terminal[w,j]&&_value[w,j]==0&&!(_terminal[w,0]&&_value[w,0]==0));
                    double score=.65*differences.Average()+.35*differences.Min();
                    if(lost||differences.Min()<-.035||score<=merit)continue;
                    best=j;merit=score;
                }
            }
            // Train-only acquisition. A structurally supported preparation
            // may be worth *trying* before its value is learned. A realized
            // new terminal loss in either matched world always defeats it.
            // No such trial is ever presented as a positive Q label.
            if(allowPractice && Full && !V9LiveCampaign.IsPreparation(Plans[best]) &&
               Enumerable.Range(0,Worlds).All(w=>_value[w,best].HasValue))
            {
                for(int j=1;j<Actions.Length;j++)
                {
                    if(!V9LiveCampaign.IsPreparation(Plans[j]) || Actions[j]==Actions[0] ||
                        Enumerable.Range(0,Worlds).Any(w=>!_value[w,j].HasValue ||
                        _terminal[w,j]&&_value[w,j]==0&&!(_terminal[w,best]&&_value[w,best]==0)))continue;
                    Practice=true;best=j;break;
                }
            }
            _best=best;
            if(Actions[best]!=Actions[0])_origin.Changed++;
            if(Actions[best]==_typed||ChosenPlan)_origin.ChosenTyped++;
            var worlds=Enumerable.Range(0,Worlds).Select(w=>Enumerable.Range(0,Actions.Length)
                .Select(j=>new{value=_value[w,j],terminal=_terminal[w,j],depth=_depth[w,j]}).ToArray()).ToArray();
            _origin.Decisions.Add(new {turn=Turn,menu=Ordinal,options=Actions,pick=Actions[best],worlds,typed=_typed,basis=_basis,
                branch=Full?_best:-1,plan=ChosenMove?.Axis,intent=ChosenMove?.Why,chosen_plan=ChosenPlan,
                routes=Full?Plans:null,practice=Practice,
                batch_ms=Stopwatch.GetElapsedTime(_started).TotalMilliseconds});
            return Actions[best];
        }
        internal IEnumerable<V9LiveCampaign.Witness> CommonWitnesses()
        {
            if(!Full||_best<0 || !_value[0,_best].HasValue || !_value[1,_best].HasValue)yield break;
            var a=_witness[0,_best];var b=_witness[1,_best];
            // Long plans reprice every real own turn. Only the corroborated
            // same-turn prefix is reusable; branch state is never transported.
            for(int i=0;i<Math.Min(a.Length,b.Length) && a[i]==b[i];i++)yield return a[i];
        }
    }
    internal object Receipt(int parent,int role,object campaign=null,object focus=null,int seat=-1)=>new{parent,role,seat,calls=Calls,unknown=Unresolved,changed=Changed,campaign,focus,
        virtual_steps=Transitions,proofs=Proofs,proof_edits=ProofEdits,deep=Deep,terminal=Terminal,leaves=Leaves,nominated=Nominated,typed_chosen=ChosenTyped,decisions=Decisions};

    internal static void Smoke()
    {
        var z=new V9LiveLook();var q=z.Open(3,0,new[]{0,2,3});
        var values=new[]{.25,.48,1.0,.33,.46,0.0};
        for(int i=0;i<values.Length;i++)
            if(q.Mark(i,values[i],10,1,i is 2 or 5)!=(i==5))throw new InvalidDataException("premature decision");
        if(q.Close()!=2||z.CanOpen(3)||z.Calls!=1||z.Changed!=1||z.Terminal!=2)
            throw new InvalidDataException("public worlds or turn budget did not pair");
    }
    internal static void CampaignSmoke()
    {
        V9LiveCampaign.MaterialSmoke();
        var z=new V9LiveLook();
        var plans=new V9LiveCampaign.Move[]{null,null,new(1,"a","same first, supported later"),new(2,"b","unsafe world")};
        var q=z.Open(0,1,new[]{1,0,1,2},full:true,plans:plans);
        double[] a={.3,.32,.8,1,.35,.37,.8,0};
        for(int i=0;i<a.Length;i++)
        {
            var trace=new[]{new V9LiveCampaign.Witness("same",1),new V9LiveCampaign.Witness(i<4?"x":"y",2)};
            if(q.Mark(i,a[i],5,1,i==7,trace)!=(i==a.Length-1))
               throw new InvalidDataException("premature campaign consensus");
        }
        if(q.Close()!=1||q.ChosenMove?.Axis!="a"||z.Changed!=0||z.ChosenTyped!=1||
           q.CommonWitnesses().Single().Root!="same")
            throw new InvalidDataException("same first action lost a supported continuation or a split witness escaped");
        for(int risk=0;risk<2;risk++)
        {
            var train=z.Open(2,0,new[]{0,1},full:true,plans:new V9LiveCampaign.Move[]{null,
               new(1,V9AtlasProfiles.Combo,"guard-lay-foundation")});
            train.Mark(0,.60,1,0,false);train.Mark(1,.52,1,0,false);
            train.Mark(4,.61,1,0,false);train.Mark(5,risk==0?.48:0,1,0,risk!=0);
            if(train.Close(allowPractice:true)!=(risk==0?1:0)||train.Practice!=(risk==0))
                throw new InvalidDataException("train-only acquisition ignored the paired terminal loss guard");
        }
    }
}
