using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// Online receding policy gate. The physical engine pauses *before* the
// disputed move. Only public-prior projections progress while the ballot is
// open; in particular the true result cannot participate in the vote.
internal sealed class V8Ballot
{
    internal const int Worlds=3;
    private readonly (CardDef Card,double ExpectedCopies)[] _prior;
    private readonly Dictionary<int,V8Reachability.Profile> _profiles;
    private readonly byte[] _guide;
    private readonly int _owner,_id,_belief;
    private readonly V8ListPosterior _posterior;
    private readonly bool _condition;
    private int _inferences,_fallback,_diverse,_plays;
    private double _weight;
    private bool _requested;
    internal bool AllowFollowUp {get;init;}
    // R130: one contested decision, complete neural continuations on six isolated lanes.
    internal bool TerminalBallot {get;init;}
    internal bool BlindJury {get;init;}
    private bool _followed;
    private readonly bool _temporal,_extended,_settle;
    private readonly bool _develop,_program;
    private readonly bool _exchange,_renew,_portfolio,_evidence,_credit;
    // One world per request is picked before seeing either price or outcome.
    // All of its policies finish for learning; they still vote on the original
    // two-turn horizon. The future winner is never exposed to the controller.
    private int _extendedWorld=-1;
    private bool FollowThrough(int slot)=>_credit && slot/Arms==_extendedWorld;
    private int?[] AtVote()=>_scores.Select((s,i)=>_value[i].HasValue?null:s).ToArray();
    private int?[] AfterPlay()=>_credit?_scores.ToArray():null;
    private bool _free;
    // Four arms: immediate action (baseline/proposed) by next-turn policy
    // (plain/conditional). Restrict to the explicitly declared challenger.
    private readonly bool _conditional;
    private int Arms=>_conditional?4:_portfolio?6:_program?4:_extended && !_free?3:2;
    private readonly List<object> _reviews=new();
    private List<object> _commits;
    private readonly double?[] _value;
    private bool Horizon(V8Wave.Lane l)=>_temporal && !TerminalBallot && l.PerspectiveSlot>0 && !_value[l.PerspectiveSlot-1].HasValue && l.P==null &&
        l.Actor==_owner && l.Runner.State.PlayerTurnNumber(_owner)>=_turn+(_extended?2:1);
    private int _initial,_proposal,_step,_turn;
    private V8Wave.Lane[] _shadows;
    private readonly int?[] _scores;
    private int _complete;
    private int _pro,_con,_draw;
    internal List<V8Wave.Lane> Rows {get;}=new();
    internal int Resolution {get;private set;}
    internal object Report=>new {requested=_requested,belief=new {conditioned=_condition,votes=_inferences,plays=_plays,diverse=_diverse,fallback=_fallback,peak_sum=_weight},step=_step,turn=_turn,
        initial=_initial,alternative=_proposal,complete=_complete,positive=_pro,
        negative=_con,tied=_draw,accepted=Resolution>0 && Resolution!=2,reviews=_reviews,commits=_commits};

    internal V8Ballot(int id,byte[] guide,(CardDef Card,double ExpectedCopies)[] prior,
        Dictionary<int,V8Reachability.Profile> profiles,bool temporal=false,bool extended=false,bool settle=false,bool develop=false,bool program=false,bool exchange=false,bool renew=false,bool portfolio=false,bool evidence=false,bool credit=false,int beliefSalt=0,V8ListPosterior posterior=null,bool compareLists=false,bool conditional=false)
    {
        _temporal=temporal;_extended=extended;_settle=settle;_develop=develop;_program=program;_exchange=exchange;_renew=renew;_portfolio=portfolio;_evidence=evidence;_credit=credit;
        _conditional=conditional;
        _value=new double?[Worlds*Arms];_scores=new int?[Worlds*Arms];
        _owner=guide[id*4];_id=id;
        _posterior=posterior;_condition=posterior!=null && (!compareLists || (id&1)==_owner);
        // Couple counterfactual worlds for two policies on one natural deal.
        // Only the random key is shared, never a hand, feature or response.
        _belief=beliefSalt!=0 ? (int)((uint)V8Seeds.Mix(beliefSalt,id/2,84847)%120000001u) : id;_prior=prior;_profiles=profiles;_guide=guide;
    }

    private bool FollowUp(V8Wave.Lane l)=>AllowFollowUp && !_followed && _requested && Resolution==2 &&
        l.PerspectiveSlot==0 && l.Main>_step && l.Runner.State.PlayerTurnNumber(_owner)==_turn;

    internal int Available(V8Wave.Lane l)=>Horizon(l)?(_settle?3:2):(!_requested || FollowUp(l) || (_temporal && !TerminalBallot && (_renew || _reviews.Count<3) && l.Runner.State.PlayerTurnNumber(_owner)>_turn+(!_program&&Resolution==3?1:0))) && l.PerspectiveSlot==0 && l.Actor==_owner &&
        l.P==null && l.Runner.ActivePlayer==_owner && l.Actions.Count>1 && l.Advisor.Win==0 ? 1:0;

    internal bool Prepare(V8Wave.Lane root)
    {
        Rows.Clear();
        if(_shadows!=null)
        {
            for(int k=0;k<_shadows.Length;k++)
            {
                if(_scores[k].HasValue || (_value[k].HasValue && !FollowThrough(k)))continue;
                var s=_shadows[k];
                if(s.Ready())
                {
                    s.Advisor.Propose(s);
                    Rows.Add(s);
                }
                else _scores[k]=s.Outcome();
            }
            if(Rows.Count>0)return true;
            int Utility(int w)=>w==-2?0:w==_owner?1:-1;
            for(int x=0;x<Worlds;x++)
            {
                int a=_scores[Arms*x]??-1,b=_scores[Arms*x+1]??-1;
                if(a==-1||b==-1 || _value[Arms*x].HasValue || _value[Arms*x+1].HasValue)continue;
                int v=Utility(b)-Utility(a);
                _complete++;
                if(v>0)_pro++;else if(v<0)_con++;else _draw++;
            }
            // Frozen rule: abstain on any unresolved, opposing or all-tie
            // ballot. No score, actor identity or card type overrides it.
            Resolution=_complete==Worlds&&_pro>0&&_con==0?1:2;
            _shadows=null;
            // A model query occurs only at the next own decision, after
            // both agents have actually taken their turns in a sampled
            // projection. A real simulated terminal supersedes the critic.
            if(TerminalBallot)
            {
                // Resolution is determined by true paired endpoints only;
                // no clipped future value and no inferred loss on censoring.
                int anchor=Resolution==1?1:0,chosen=anchor,margin=0;
                if(_conditional && _complete==Worlds)
                {
                    // Keep the existing two-arm adjudicator as the reference.
                    // An unknown or a single harmful paired ending vetoes a
                    // revision. Prefer the incumbent opener on equal evidence.
                    for (int i=0;i<2;i++)
                    {
                        int k=2+(anchor^i),gain=0;
                        bool safe=true;
                        for(int w=0;w<Worlds;w++)
                        {
                            int a=_scores[Arms*w+anchor]??-1,b=_scores[Arms*w+k]??-1;
                            if(a==-1||b==-1||Utility(b)<Utility(a)){safe=false;break;}
                            gain+=Utility(b)-Utility(a);
                        }
                        if(safe&&gain>margin){chosen=k;margin=gain;}
                    }
                    if(chosen>=2)Resolution=chosen+1;
                }
                _reviews.Add(new {turn=_turn,step=_step,initial=_initial,alternative=_proposal,
                    complete=_complete,plus=_pro,minus=_con,ties=_draw,arms=Arms,anchor,chosen,margin,
                    accept=chosen!=0,terminals=BlindJury?null:AtVote()});
            }
            else if(_temporal)
            {
                double? Price(int i)=>_value[i]??(_scores[i] switch
                {
                    null or -1=>null, -2=>.5, int who=>who==_owner?1.0:0.0
                });
                // The one-turn and two-turn plans share worlds, initial
                // actions and horizon. A longer commitment must also beat
                // the short plan under the paired uncertainty rule.
                (double Mean,double Se,int Positive,int Count,bool Supported) Compare(int alt,int basis)
                {
                    var diffs=new List<double>();
                    for(int i=0;i<Worlds;i++)
                        if(Price(Arms*i+basis) is double a && Price(Arms*i+alt) is double b)diffs.Add(b-a);
                    double mu=diffs.Count==0?0:diffs.Average();
                    double uncertainty=diffs.Count<2?1:Math.Sqrt(diffs.Sum(v=>(v-mu)*(v-mu))/(diffs.Count*(diffs.Count-1)));
                    int yes=diffs.Count(v=>v>0);
                    return (mu,uncertainty,yes,diffs.Count,diffs.Count==Worlds && mu>uncertainty+.006 && yes>=2);
                }
                if(_portfolio)
                {
                    // Cross a first action with three continuation policies.
                    // Keep the simpler plan unless the extra intervention
                    // improves on it in the SAME imagined worlds.
                    var contrast=Enumerable.Range(0,Arms).Select(k=>Compare(k,0)).ToArray();
                    int coverage=contrast.Min(c=>c.Count);
                    int policy=0;
                    double edge=0;
                    if(coverage==Worlds)
                    {
                        for(int arm=1;arm<Arms;arm++)
                        {
                            var c=contrast[arm];
                            if(!c.Supported || c.Mean-c.Se<=edge)continue;
                            if(arm>=3 && (arm&1)!=0 &&
                                ((contrast[1].Supported && !Compare(arm,1).Supported) ||
                                 (contrast[arm-1].Supported && !Compare(arm,arm-1).Supported)))continue;
                            policy=arm;
                            edge=c.Mean-c.Se;
                        }
                    }
                    var result=contrast[policy];
                    Resolution=policy switch {0=>2,1=>1,_=>policy+1};
                    _reviews.Add(new {turn=_turn,step=_step,initial=_initial,alternative=_proposal,
                        agreement=result.Positive,mean=result.Mean,se=result.Se,accept=policy!=0,
                        coverage,duration=0,unbound=true,program=policy,terminals=_evidence?AtVote():null,
                        creditWorld=_extendedWorld,finished=AfterPlay(),
                        advantages=contrast.Select(c=>c.Mean).ToArray(),
                        uncertainty=contrast.Select(c=>c.Se).ToArray(),
                        terminal=AtVote().Count(s=>s.HasValue && s!=-1)});
                }
                else if(_program)
                {
                    // Per public world: 00 unchanged, 10 first action only,
                    // 01 successor controller only, 11 the complete program.
                    // Prefer a simpler positive intervention if its marginal
                    // loss to a full program is inconclusive.
                    var left=Compare(1,0);
                    var right=Compare(2,0);
                    var both=Compare(3,0);
                    var afterFirst=Compare(3,1);
                    var afterLater=Compare(3,2);
                    bool all=left.Count==Worlds && right.Count==Worlds && both.Count==Worlds;
                    int policy=0;
                    if(all && left.Supported)policy=1;
                    if(all && right.Supported && (policy==0 || right.Mean>left.Mean))policy=2;
                    if(all && both.Supported && (policy==0 ||
                        (policy==1?afterFirst.Supported:afterLater.Supported)))policy=3;
                    var result=policy switch {1=>left,2=>right,_=>both};
                    Resolution=policy switch {0=>2,1=>1,2=>3,_=>4};
                    _reviews.Add(new {turn=_turn,step=_step,initial=_initial,alternative=_proposal,
                        agreement=result.Positive,mean=result.Mean,se=result.Se,accept=policy!=0,
                        coverage=Math.Min(left.Count,Math.Min(right.Count,both.Count)),
                        duration=0,unbound=true,program=policy,terminals=_evidence?AtVote():null,
                        creditWorld=_extendedWorld,finished=AfterPlay(),demand=root.Deferred?.Count??0,
                        due=root.Deferred?.Due??-1,first=left.Mean,follow=right.Mean,
                        joint=both.Mean,afterFirst=afterFirst.Mean,afterLater=afterLater.Mean,
                        interaction=both.Mean-left.Mean-right.Mean,terminal=AtVote().Count(s=>s.HasValue && s!=-1)});
                }
                else
                {
                var one=Compare(1,0);
                var two=Arms==3?Compare(2,0):one;
                var extra=Arms==3?Compare(2,1):default;
                bool complete=one.Count==Worlds && two.Count==Worlds;
                bool renew=Arms==3 && complete && two.Supported && extra.Supported;
                var pick=renew?two:one;
                bool accept=complete && pick.Supported;
                Resolution=renew?3:accept?1:2;
                _reviews.Add(new {turn=_turn,step=_step,initial=_initial,alternative=_proposal,
                    agreement=pick.Positive,mean=pick.Mean,se=pick.Se,accept,coverage=Math.Min(one.Count,two.Count),
                    unbound=_free,duration=_free?0:renew?2:accept?1:0,solo=one.Mean,longer=two.Mean,marginal=extra.Mean,
                    terminal=AtVote().Count(s=>s.HasValue && s!=-1)});
                }
                root.ReleaseReservation();
            }
            bool adopted=(_program||_conditional)?Resolution is 1 or 4 or 6:Resolution is 1 or 3;
            if(_exchange)root.Deferred=Resolution>=(_portfolio?5:3) ?
                V8DeferredLine.Exchange(root,root.Legal[adopted?_initial:_proposal]):null;
            if(root.Reserve && adopted && !_free)root.Pin(_initial);
            root.Apply(adopted?_proposal:_initial);
        }
        if(!root.Ready())return false;
        root.Advisor.Propose(root);
        if(!_exchange && root.Deferred!=null && Available(root)==1)
            root.Deferred.Find(root,_prior,_profiles,_guide);
        Rows.Add(root);
        return true;
    }

    internal void Accept(V8Wave.Lane lane,int action,int candidate)
    {
        if(Horizon(lane))
        {
            // Stop only on an actual policy's EndTurn proposal. A quote
            // before the option has its first chance to execute systematically
            // undervalues its downstream utility. A simulated terminal wins over
            // a learned quotation, including one reached at the last action.
            if(_settle)
            {
                if((uint)action>=lane.Legal.Count)throw new InvalidDataException("Terminal choice");
                bool end=lane.Legal[action].Kind==PlayerActionKind.EndTurn;
                if(!end && candidate==-1){lane.Apply(action);return;}
                if(!end)throw new InvalidDataException("Premature settlement quote");
            }
            if(candidate is >-2 or <-1000002)throw new InvalidDataException("Missing terminal price");
            int slot=lane.PerspectiveSlot-1;
            _value[slot]=(-2-candidate)/1000000.0;
            if(FollowThrough(slot))lane.Apply(action);
            return;
        }
        if(candidate>=8192)
        {
            // Execute a policy-selected option on the physical lane. Keep the
            // same resource lineage and the same resolution wire values as a
            // vote, but never create hypothetical worlds or ballot labels.
            int program=(candidate>>12)-2, alternative=candidate&4095;
            if(AllowFollowUp || !_portfolio || !_exchange || !_renew || _credit || _evidence ||
               lane.PerspectiveSlot!=0 || Available(lane)!=1 || (uint)program>=6 ||
               alternative==action || (uint)action>=lane.Legal.Count ||
               (uint)alternative>=lane.Legal.Count)
                throw new InvalidDataException("Invalid direct program");
            _requested=true;
            _turn=lane.Runner.State.PlayerTurnNumber(_owner);
            _step=lane.Main;
            _initial=action;
            _proposal=alternative;
            Resolution=program switch {0=>2,1=>1,_=>program+1};
            bool change=(program&1)!=0;
            lane.Deferred=program>=4 ?
                V8DeferredLine.Exchange(lane,lane.Legal[change?action:alternative]):null;
            (_commits??=new()).Add(new {turn=_turn,step=_step,initial=action,alternative,program});
            lane.Apply(change?alternative:action);
            return;
        }
        if(candidate< -1)throw new InvalidDataException("Price on a live choice");
        if(candidate<0){lane.Apply(action);return;}
        // The public menu has at most 4096 actions. Bit 12 asks to
        // compare a different continuation without restricting the hand.
        // Neither proposal spends hidden information or assumes a resource
        // will materialize; both have to reach the same settlement turn.
        _free=_develop && candidate>=4096;
        if(_program && !_free)throw new InvalidDataException("Missing program marker");
        if(_free)candidate-=4096;
        if(TerminalBallot)_free=true; // compare decisions, not spending bans
        if(Available(lane)!=1 || candidate==action || (uint)candidate>=lane.Actions.Count ||
           (uint)action>=lane.Actions.Count)throw new InvalidOperationException("Invalid ballot");
        // Pay only on a real second consultation, after a rejected offer
        // and an actual action. Never replace a committed trajectory.
        if(FollowUp(lane))_followed=true;
        if(_temporal)
        {
            Array.Clear(_value);Array.Clear(_scores);Resolution=0;
            _complete=_pro=_con=_draw=0;
        }
        _requested=true;_step=lane.Main;_turn=lane.Runner.State.PlayerTurnNumber(_owner);
        _initial=action;_proposal=candidate;
        _extendedWorld=_credit?(int)((uint)V8Seeds.Mix(_belief,_turn,629141)%Worlds):-1;
        if(_posterior!=null)
        {
            if(!_temporal || !_program || !_free)throw new InvalidDataException("Public mixture requires free programs");
            var tickets=Enumerable.Repeat(_prior,Worlds).ToArray();
            if(_condition)
            {
                tickets=_posterior.Sample(lane.Runner,_owner,V8Seeds.Mix(_belief,_turn,930701),Worlds,_prior,
                    out int observed,out int distinct,out double peak);
                _inferences++;_plays+=observed;_diverse+=distinct>1?1:0;_weight+=peak;
                if(distinct==0)_fallback++;
            }
            _shadows=V8ListPosterior.Fork(lane,_owner,_belief,_turn,_id,Arms,Worlds,action,candidate,
                tickets,this,_profiles,_guide,_exchange);
            for(int k=0;k<_shadows.Length;k++)if(_shadows[k].Reason==9)_scores[k]=-1;
            return;
        }
        _shadows=new V8Wave.Lane[Arms*Worlds];
        for(int k=0;k<_shadows.Length;k++)
        {
            // V8Prospect uses independent actor-visible priors for arms >=2.
            // Each lane immediately swaps to the synthetic world before play.
            int option=k%Arms;
            int synthetic=(_belief*(2+2*Worlds))+2+2*(k/Arms)+((_program||_conditional)?option%2:Math.Min(1,option));
            var p=new V8Prospect(synthetic,2+2*Worlds,_owner,_prior,_temporal?V8Seeds.Mix(812905,_turn,719):812905);
            var child=new V8Wave.Lane(lane.Runner,_id){PerspectiveSlot=k+1,Ballot=this,
                Advisor=new V8Reachability(_profiles,_guide,_id)};
            child.Owner=_owner;
            if(!_exchange)child.Deferred=lane.Deferred?.Fork();
            child.Reserve=lane.Reserve;
            _shadows[k]=child;
            if(!child.Ready()){_scores[k]=-1;continue;}
            int selected=p.Choose(child,action,candidate);
            if(selected<0){_scores[k]=-1;continue;}
            if(ReferenceEquals(child.Runner,lane.Runner))throw new InvalidOperationException("Unforked ballot");
            if(_exchange && option>=(_portfolio?4:2))
            {
                string key=V8PlanExecutor.FormatActionKey(lane.Legal[(option&1)==0?candidate:action]);
                var alt=child.Legal.FirstOrDefault(v=>V8PlanExecutor.FormatActionKey(v)==key);
                if(alt==null){_scores[k]=-1;continue;}
                child.Deferred=V8DeferredLine.Exchange(child,alt);
            }
            if(child.Reserve && !_free && option!=0)
            {
                // The proposal defers the object selected by the baseline,
                // not the replacement action. Match both legal keys in the
                // synthetic world, without consulting the real hand order.
                string label=V8PlanExecutor.FormatActionKey(lane.Legal[action]);
                int at=child.Legal.FindIndex(x=>V8PlanExecutor.FormatActionKey(x)==label);
                if(at<0){_scores[k]=-1;continue;}
                child.Pin(at);
            }
            child.Apply(selected);
        }
    }
}

