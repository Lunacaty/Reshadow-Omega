using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// R62. Make the actual pilot nominate its move before asking for a
// counterfactual. Play out a losing hypothesis, change a decision there,
// freeze the change, then compare both policies through the real terminal
// in fresh hypotheses. There is no proxy return for an unfinished game.
internal sealed partial class V8TerminalNavigator
{
    internal bool Treatment;
    internal bool MenuExperiment;
    internal List<int[][]> Menus;
    internal List<int[]> Experiments;
    private int _tTurn=-1,_tSeen,_tCalls,_tLosing,_tProposed,_tExams,_tAdopt,
        _tKeys,_tLater,_tDisplaced,_tProof,_tDamage,_tUnresolved,_tRolls,_tNodes;
    private Claim _defer;
    private int _deferTurn=-1,_releaseAt=-1,_choiceSets,_variants,_distinct,
        _extended,_extendedUse,_timingChanged,_totalViews;
    private readonly record struct Experiment(int Index,Claim Defer,int Duration=1,bool Emerging=false)
    {
        internal int Timing=>Emerging || Defer.Id!=0?Duration:0;
    }
    internal object MenuStats=>!MenuExperiment?null:new {
        sets=_choiceSets,variants=_variants,episodes=_totalViews,distinct=_distinct,
        extended=_extended,beyond=_extendedUse,timing_changed=_timingChanged
    };
    internal object InterventionStats=>!Treatment?null:new {
        eligible=_tSeen,queries=_tCalls,losing=_tLosing,proposals=_tProposed,
        checks=_tExams,accepted=_tAdopt,reserved=_tKeys,continued=_tLater,
        displaced=_tDisplaced,evidence=_tProof,adverse=_tDamage,unresolved=_tUnresolved,
        rollouts=_tRolls,nodes=_tNodes
    };

    private static Claim Item(V8Wave.Lane l,int index)
    {
        var o=l.Legal[index].Subject;
        if(o==null)return default;
        foreach(var e in l.View.VisibleEntities)
            if(e.IsSelf && e.Zone=="hand" && e.EntityId==o.EntityId)
                return new Claim(e.EntityId,e.CardId);
        return default;
    }

    private static int Other(V8Wave.Lane l,ReadOnlySpan<float> rank,Claim defer)
    {
        int best=-1;
        for(int j=0;j<rank.Length;j++)
        {
            if(Uses(l.Legal[j],defer))continue;
            if(best<0 || rank[j]>rank[best])best=j;
        }
        return best;
    }

    private int FinishTrial(MatchRunner world,int seed,Experiment intervention,Move first,int reply,ProspectReceipt receipt=null,PathSketch trace=null,
                            AlternativesAtReply search=null,Gate gate=null)
    {
        _tRolls++;
        var r=MatchRunner.AttachPlaying(world.State.CloneFastExact(seed),world);
        var lane=new V8Wave.Lane(r);
        int responses=0;
        int firstTurn=r.State.PlayerTurnNumber(_seat);
        var reserved=intervention.Defer;
        bool waiting=reserved.Id!=0;
        var origin=(receipt!=null || intervention.Emerging)?Inventory(lane):null;
        int originTurn=r.TurnNumber;
        var inner=(ContestedWindow || _checkingMargin)?new InnerPolicy(this,seed):null;
        float[] scores=[];
        for(int step=0;step<155 && r.Phase==MatchPhase.Playing && lane.Ready();step++)
        {
            int n=lane.Actions.Count,e=Math.Max(1,lane.View.VisibleEntities.Count);
            _tNodes++;
            if(waiting && MenuExperiment && (!Present(lane,reserved) ||
                r.State.PlayerTurnNumber(_seat)-firstTurn>=intervention.Duration))waiting=false;
            int chosen;
            if(step==0)
            {
                chosen=intervention.Index;
                if(lane.Actor!=_seat || (uint)chosen>=(uint)n ||
                   Mark(Encode(lane),e,chosen)!=first.Mark)return -1;
            }
            else if(inner!=null && inner.Issue(lane,out int terminal))
            {
                chosen=terminal;
                if(waiting && lane.Actor==_seat){waiting=false;_internalReplaced++;}
            }
            else if(n==1)chosen=0;
            else
            {
                var wire=Encode(lane);
                if(scores.Length<n)scores=new float[n];
                var rank=scores.AsSpan(0,n);
                bool enemy=lane.Actor!=_seat;
                bool urgent=_model.Score(wire,e,n,Span<float>.Empty)>=_model.Threshold;
                if(urgent)_model.Score(wire,e,n,rank);
                else if(enemy)Transit.Score(wire,e,n,rank);
                else TimePolicy.Choose(wire,e,n,default,rank,out _,out _);
                if(enemy && reply>0)
                {
                    var rng=new Random(V8Seeds.Mix(seed,9803,++responses));
                    for(int j=0;j<n;j++)
                        rank[j]-=(float)(reply*.145*Math.Log(-Math.Log(Math.Max(1e-9,rng.NextDouble()))));
                }
                chosen=Best(rank);
                if(origin!=null && originTurn!=r.TurnNumber)origin=null;
                if(origin!=null && !enemy && lane.P==null)
                {
                    var change=ChangeAtSpend(lane,chosen,origin,out _);
                    if(change.Id!=0 && Other(lane,rank,change)>=0)
                    {
                        if(receipt!=null)receipt.WouldExercise=true;
                        if(intervention.Emerging){reserved=change;waiting=true;}
                        origin=null;
                    }
                }
                if(!enemy && lane.P==null && (MenuExperiment || r.TurnNumber==_turn) && waiting &&
                   Present(lane,reserved) && Uses(lane.Legal[chosen],reserved))
                {
                    int alt=Other(lane,rank,reserved);
                    if(alt>=0)chosen=alt;
                }
                if((search!=null || gate!=null) && !enemy && lane.P==null && r.ActivePlayer==_seat)
                {
                    int age=r.State.PlayerTurnNumber(_seat)-firstTurn;
                    if(search!=null)search.Read(age,chosen,wire,e,rank);
                    if(gate!=null)chosen=MatchGate(gate,age,wire,n,e,chosen);
                }
            }
            if(step>0 && trace!=null)trace.Note(lane,r.State.PlayerTurnNumber(_seat)-firstTurn,n,e,chosen,this);
            lane.Apply(chosen);
            if(lane.Reason!=0)return -1;
        }
        if(r.Phase!=MatchPhase.Finished)return -1;
        int winner=r.Winner();
        return winner==_seat?2:winner==1-_seat?0:1;
    }

    // An active option lasts at most the remainder of this turn. If the
    // live policy has changed its mind it retains control. A certified
    // immediate finish always has priority, even over an accepted option.
    internal int Contrast(V8Wave.Lane l,int actor,int second,out int record)
    {
        record=0;
        if(!Treatment || l.Actor!=_seat || l.PerspectiveSlot!=0 || Pick>=0 ||
           (uint)actor>=(uint)l.Actions.Count || (uint)second>=(uint)l.Actions.Count || actor==second)
            throw new InvalidDataException("Unmatched action nomination");
        if(l.P!=null || l.Runner.ActivePlayer!=_seat || l.Runner.Phase!=MatchPhase.Playing ||
           l.Runner.IsWaitingForInput)return -1;
        if(Switchback)return SwitchAt(l,actor,second,out record);
        if(Panel>=0)return PanelExchange(l,actor,second,out record);
        if(Futures && _futureAtIssue!=null)return ExerciseFuture(l,actor,second);
        int n=l.Actions.Count,e=Math.Max(1,l.View.VisibleEntities.Count);
        if(MenuExperiment && _defer.Id!=0 && (_releaseAt<=l.Runner.State.PlayerTurnNumber(_seat) || !Present(l,_defer)))
            _defer=default;
        if(LinkedRoute && EnactRoute(l,actor)>=0)return Pick;
        if((MenuExperiment || _deferTurn==_turn) && _defer.Id!=0 && Present(l,_defer) && Uses(l.Legal[actor],_defer))
        {
            int change=second;
            if(Uses(l.Legal[second],_defer))
            {
                Span<float> rank=n<=256?stackalloc float[n]:new float[n];
                TimePolicy.Choose(Encode(l),e,n,default,rank,out _,out _);
                change=Other(l,rank,_defer);
            }
            if(change<0 || (Revisable && !Review(l,actor,change)))return -1;
            if(_deferTurn!=_turn)_extendedUse++;
            _tLater++;Pick=change;_planned=true;return Pick;
        }
        if(MenuExperiment && _defer.Id!=0)return -1;
        if(_tTurn==_turn || _tCalls-(QueryMap==null?0:_contractCalls)>=4)
            return Reconsider(l,actor,second,out record);
        if(ContestedWindow && !AtWindow(l,actor,ref second))return -1;
        var data=Encode(l);
        int seed=V8Seeds.Mix(_key,_turn,l.Main,92251);
        ++_tSeen;
        // Broad support before the learned near-terminal window. No
        // numeric card features, special menus or outcomes choose the seat.
        float urgency=TimePolicy.Opportunity(data,e,n);
        bool activeLink=Revisable && _carry.Count>0;
        if(activeLink)_linkedAlive++;
        if(!Futures && !ContestedWindow && urgency<TimePolicy.Cut*.65f && seed%5!=0 && !activeLink)return -1;
        // Ask before learning whether the first move will create anything.
        // A fixed integer lottery distributes attention across the game.
        if(Futures && seed%3!=0 && urgency<TimePolicy.Cut*.65f)return -1;
        _tTurn=_turn;_tCalls++;
        var current=new Experiment(actor,default);
        var refMove=new Move(actor,Mark(data,e,actor));
        if(MenuExperiment)return CompareMenu(l,second,seed,current,refMove,out record);
        MatchRunner lost=null;
        int key=0;
        for(int j=0;j<2;j++)
        {
            var world=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,9301,j));
            key=V8Seeds.Mix(seed,9323,j);
            if(FinishTrial(world,key,current,refMove,0)==0){lost=world;break;}
        }
        if(lost==null)return -1;
        ++_tLosing;
        // Simulation uses the same thread's scratch buffer. Encode the
        // actual public menu anew after every batch of projected games.
        data=Encode(l);
        var order=new float[n];
        TimePolicy.Choose(data,e,n,new(2,2f,0),order,out _,out _);
        var waiting=Item(l,actor);
        var options=new List<Experiment>();
        void Add(int i)
        {
            if(i==actor || i<0 || options.Any(o=>o.Index==i))return;
            var delay=waiting.Id!=0 && !Uses(l.Legal[i],waiting)?waiting:default;
            options.Add(new Experiment(i,delay));
        }
        Add(second);
        if(waiting.Id!=0)Add(Other(l,order,waiting));
        // Generate alternatives across distinct public subjects. The
        // within-subject pass below includes different targets or inputs.
        var ranking=Enumerable.Range(0,n).Where(i=>i!=actor).OrderByDescending(i=>order[i]).ToArray();
        foreach(var group in ranking.GroupBy(i=>l.Actions[i].SubjectEntityId))
        {
            Add(group.First());
            if(options.Count>=5)break;
        }
        if(options.Count<7)foreach(var i in ranking){Add(i);if(options.Count>=7)break;}
        if(options.Count<1)return -1;
        var marks=options.Select(x=>new Move(x.Index,Mark(Encode(l),e,x.Index))).ToArray();
        int chosen=-1;
        for(int j=0;j<options.Count;j++)
        {
            if(FinishTrial(lost,key,options[j],marks[j],0)==2){chosen=j;break;}
        }
        if(chosen<0)return -1;
        _tProposed++;
        var proposal=options[chosen];
        int good=0,bad=0,points=0,other=0,missing=0;
        for(int i=0;i<4;i++)
        {
            var deal=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,9349,i));
            int state=V8Seeds.Mix(seed,9377,i);
            int b=FinishTrial(deal,state,current,refMove,i);
            int a=FinishTrial(deal,state,proposal,marks[chosen],i);
            ++_tExams;
            if(a<0 || b<0){missing++;continue;}
            points+=a;other+=b;
            if(a>b)good++;
            if(a<b)bad++;
        }
        _tDamage+=bad;_tUnresolved+=missing;
        bool adopt=missing==0 && bad==0 && good>=2 && points-other>=4;
        if(Experiments!=null)
        {
            Experiments.Add([l.Main,_turn,actor,proposal.Index,proposal.Defer.Id!=0?1:0,
                points,other,good,bad,missing,adopt?1:0]);
            record=Experiments.Count;
        }
        if(!adopt)return -1;
        ++_tAdopt;_tProof+=good;
        if(proposal.Defer.Id!=0){_defer=proposal.Defer;_deferTurn=_turn;_tKeys++;}
        Pick=proposal.Index;_planned=true;
        return Pick;
    }
}
