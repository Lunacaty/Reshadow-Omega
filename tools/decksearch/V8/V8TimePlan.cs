using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

internal sealed partial class V8TerminalNavigator
{
    internal V8TimePolicy TimePolicy;
    private int _timeDelay,_timeChange,_timeEarly,_timeRescue,_timeReady;
    internal object TimeStats=>TimePolicy==null?null:new {
        ready=_timeReady,changed=_timeChange,postponed=_timeDelay,
        early=_timeEarly,prevented=_timeRescue};

    // A policy can target a closing window or invert the likelihood of
    // a losing reply. The final two proposals test opposite adjustments
    // to the probability of consuming a subject with predicted later use.
    // There is no order, card or action sequence in a carried option.
    private static V8TimePolicy.Option Schedule(int mode,int left)=>mode switch
    {
        0=>new(1,2.5f,0),
        1=>new(left,3.5f,0),
        2=>new(4,-2.5f,0),
        3=>new(left,2f,3.5f),
        4=>new(4,-1.5f,4f),
        5=>new(1,2f,-3.5f),
        6=>new(left,0,6f),
        7=>new(3,3f,0),
        _=>default
    };

    // Only a real terminal outcome changes the verdict. Horizon labels
    // are supplied by a proposal, never by the true future. The same
    // player and terminal policy complete both sides of a comparison.
    private int CompareTime(V8Wave.Lane root,int seed,int previous)
    {
        int start=root.Runner.State.PlayerTurnNumber(_seat);
        int horizon=previous<0?2:1;
        var scores=Array.Empty<float>();
        bool Sim(MatchRunner deal,int key,int mode,int reply,out bool first,
                 out bool far,out bool beaten)
        {
            first=far=beaten=false;
            var r=MatchRunner.AttachPlaying(deal.State.CloneFastExact(key),deal);
            var lane=new V8Wave.Lane(r);
            int responses=0;
            _planRolls++;
            for(int step=0;step<110 && r.Phase==MatchPhase.Playing && lane.Ready();++step)
            {
                int offset=r.State.PlayerTurnNumber(_seat)-start;
                if(offset>horizon || (offset==horizon && r.ActivePlayer!=_seat))break;
                int n=lane.Actions.Count;
                if(scores.Length<n)scores=new float[n];
                var ranks=scores.AsSpan(0,n);
                ++_planVisited;
                int selected;
                if(n==1)selected=0;
                else
                {
                    int e=Math.Max(1,lane.View.VisibleEntities.Count);
                    var wire=Encode(lane);
                    bool rival=lane.Actor!=_seat;
                    bool last=offset==horizon && !rival;
                    bool closing=last || ((rival || offset>0) &&
                        _model.Score(wire,e,n,Span<float>.Empty)>=_model.Threshold);
                    if(closing || rival)
                    {
                        (closing?_model:Transit).Score(wire,e,n,ranks);
                        if(last && lane.P==null)
                            for(int j=0;j<n;++j)
                                if(lane.Legal[j].Kind==PlayerActionKind.EndTurn)
                                    ranks[j]=float.NegativeInfinity;
                        if(rival && reply>0)
                        {
                            var rng=new Random(V8Seeds.Mix(seed,5177+reply,++responses));
                            for(int j=0;j<n;++j)
                                ranks[j]-=(float)(.23*reply*Math.Log(-Math.Log(Math.Max(1e-9,rng.NextDouble()))));
                        }
                        selected=Best(ranks);
                        if(!float.IsFinite(ranks[selected]))return false;
                    }
                    else
                    {
                        var branch=Schedule(mode,horizon-offset);
                        selected=TimePolicy.Choose(wire,e,n,branch,ranks,out _,out bool changed);
                        if(offset==0 && changed)first=true;
                    }
                }
                lane.Apply(selected);
                if(lane.Reason!=0)return false;
            }
            int elapsed=r.State.PlayerTurnNumber(_seat)-start;
            far=elapsed>=2;
            beaten=r.Phase==MatchPhase.Finished && r.Winner()==1-_seat;
            return r.Phase==MatchPhase.Finished && r.Winner()==_seat &&
                   (mode<0 || elapsed>0 || previous>=0);
        }
        int plan=previous;
        if(plan<0)
        {
            var deal=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,5317));
            int key=V8Seeds.Mix(seed,5333);
            if(Sim(deal,key,-1,0,out _,out _,out _)){_vetoEasy++;return -1;}
            for(int i=0;i<8;i++)
            {
                int proposal=(seed+i*5)&7;
                if(!Sim(deal,key,proposal,0,out bool first,out _,out _) || !first)continue;
                plan=proposal;_proposalFound++;break;
            }
            if(plan<0)return -1;
        }
        int gain=0,wins=0,distant=0,rescued=0;
        for(int i=1;i<=3;i++)
        {
            var deal=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,5363,i));
            int key=V8Seeds.Mix(seed,5381,i);
            _tested++;
            bool candidate=Sim(deal,key,plan,i,out bool changed,out bool far,out _);
            bool baseWin=Sim(deal,key,-1,i,out _,out _,out bool lost);
            if(baseWin && !candidate)return -1;
            if(candidate)wins++;
            if(candidate && !baseWin && changed)
            {
                gain++;
                if(lost)rescued++;
            }
            if(candidate && far)distant++;
            if(previous<0 && gain+3-i<2){_vetoShared++;return -1;}
        }
        if(previous>=0)return wins>0?plan:-1;
        if(distant>=2)_laterPlans++;
        if(rescued>0)_timeRescue++;
        _confirmed+=gain;
        return plan;
    }
    private void ExecuteTimePolicy(V8Wave.Lane l)
    {
        if(l.Runner.Phase!=MatchPhase.Playing || l.Actor!=_seat || l.Runner.ActivePlayer!=_seat)return;
        int now=l.Runner.State.PlayerTurnNumber(_seat);
        if(Pick>=0)
        {
            if(_intent>=0){_replaced++;_intent=-1;}
            return;
        }
        if(_intent>=0 && now>_entered+1)_intent=-1;
        int seed=V8Seeds.Mix(_key,l.Runner.TurnNumber,l.Main,53513);
        if(_intent>=0 && now==_entered+1 && _responded!=now)
        {
            _recheck++;_responded=now;_planTurn=l.Runner.TurnNumber;
            _intent=CompareTime(l,seed,_intent);
            if(_intent<0){_unfit++;return;}
            _renewed++;
        }
        int n=l.Actions.Count,e=Math.Max(1,l.View.VisibleEntities.Count);
        if(_intent<0)
        {
            if(_planTries>=3 || _planTurn==l.Runner.TurnNumber || l.P!=null || n<2)return;
            ++_timeReady;
            if(TimePolicy.Opportunity(Encode(l),e,n)<TimePolicy.Cut)
            {
                if(seed%29!=0)return;
                _exploratory++;
            }
            _planTurn=l.Runner.TurnNumber;_planTries++;
            _intent=CompareTime(l,seed,-1);
            if(_intent<0)return;
            _entered=now;_proven++;
            if(now<=4)_timeEarly++;
        }
        Span<float> ranks=n<=256?stackalloc float[n]:new float[n];
        var option=Schedule(_intent,2-(now-_entered));
        Pick=TimePolicy.Choose(Encode(l),e,n,option,ranks,out bool delayed,out bool altered);
        if(delayed)_timeDelay++;
        if(altered)_timeChange++;
        _planned=true;_played++;
        if(now==_entered)_departed++;else _delivered++;
    }
}
