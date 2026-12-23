using System.Runtime.InteropServices;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

internal sealed partial class V8TerminalNavigator
{
    // R61. The object under test is a function of the observations seen
    // so far, not a fixed list of menu indices. A projection can suggest a
    // route, but a new observation invalidates its *entire* remaining suffix.
    // The same deterministic repair algorithm runs on each held deal and
    // live, without access to the hidden state of that deal.
    internal bool Adaptive;
    private readonly record struct Instruction(ulong Observation,int Action,ulong Token);
    private sealed class Continuation(Instruction[] steps,int seed)
    {
        internal Instruction[] Steps=steps;
        internal readonly int Seed=seed;
        internal int Cursor,Repairs,Length;
    }
    private Continuation _liveContinuation;
    private int _adaptTurn=-1,_adaptConsidered,_adaptCalls,_adaptNodes,_adaptPaths,_adaptFound,
                _adaptChecked,_adaptSupported,_adaptAccepted,_adaptChanged,_adaptRepairs,_adaptIssued,
                _adaptDropped,_adaptPrompt,_adaptRenewed,_adaptMixed,_adaptZero,_adaptOne,_adaptTwo,
                _frozenWouldFail,_frozenComparisons;
    internal object AdaptiveStats=>!Adaptive?null:new {
        opportunities=_adaptConsidered,attempts=_adaptCalls,nodes=_adaptNodes,paths=_adaptPaths,
        proposed=_adaptFound,checks=_adaptChecked,supported=_adaptSupported,accepted=_adaptAccepted,
        conditional=_adaptChanged,replans=_adaptRepairs,issued=_adaptIssued,aborted=_adaptDropped,
        prompts=_adaptPrompt,renewed=_adaptRenewed,mixed=_adaptMixed,none=_adaptZero,one=_adaptOne,two=_adaptTwo,
        frozen_comparisons=_frozenComparisons,frozen_would_fail=_frozenWouldFail
    };

    internal static ulong Observation(ReadOnlySpan<float> wire,int e,int n)
    {
        // The normalized visible snapshot and complete legal menu are the
        // same policy inputs the native encoder would have provided.
        ulong h=unchecked((14695981039346656037UL^(uint)e)*1099511628211UL^(uint)n);
        foreach(uint x in MemoryMarshal.Cast<float,uint>(wire))
            h=unchecked((h^x)*1099511628211UL);
        return h;
    }

    private Instruction[] Explore(V8Wave.Lane root,int seed,int budget,int style)
    {
        if(root.P!=null || root.Runner.IsWaitingForInput)return null;
        var belief=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,7919));
        var queue=new PriorityQueue<Instruction[],double>();
        queue.Enqueue([],0);
        var path=new List<Instruction>(32);
        float[] scores=[],alternative=[];
        int key=V8Seeds.Mix(seed,8087);
        var frontier=style>=2?new HashSet<(ulong,ulong)>():null;
        var lottery=style>=2?new Random(V8Seeds.Mix(seed,7249)):null;
        for(int attempt=0;attempt<budget && queue.TryDequeue(out var stem,out double gap);++attempt)
        {
            var fork=MatchRunner.AttachPlaying(belief.State.CloneFastExact(key),belief);
            var lane=new V8Wave.Lane(fork);
            _adaptPaths++;
            path.Clear();
            for(int step=0;step<36 && fork.Phase==MatchPhase.Playing && fork.ActivePlayer==_seat &&
                fork.TurnNumber==_turn && lane.Ready() && lane.Actor==_seat;step++)
            {
                int e=Math.Max(1,lane.View.VisibleEntities.Count),n=lane.Actions.Count;
                var wire=Encode(lane);
                ulong h=Observation(wire,e,n);
                _adaptNodes++;
                int action=-1;
                if(step<stem.Length)
                {
                    var s=stem[step];
                    if(s.Observation!=h || (uint)s.Action>=(uint)n)break;
                    action=s.Action;
                }
                else if(n==1)
                {
                    if(lane.P==null && lane.Legal[0].Kind==PlayerActionKind.EndTurn)break;
                    action=0;
                }
                else
                {
                    if(scores.Length<n){scores=new float[n];alternative=new float[n];}
                    var rank=scores.AsSpan(0,n);
                    var other=alternative.AsSpan(0,n);
                    _model.Score(wire,e,n,rank);
                    TimePolicy.Choose(wire,e,n,new(0,style==0?2.2f:4f,0),other,out _,out _);
                    float weight=style==0?.5f:.82f;
                    for(int i=0;i<n;i++)
                    {
                        rank[i]=(1-weight)*rank[i]+weight*other[i];
                        // R72: every encoded legal action retains support.
                        // Different siblings draw from disjoint choice tapes.
                        if(style>=2)
                            rank[i]-=(style==2?.4f:1.2f)*(float)Math.Log(-Math.Log(Math.Max(1e-9,lottery.NextDouble())));
                        if(lane.P==null && lane.Legal[i].Kind==PlayerActionKind.EndTurn)
                            rank[i]=float.NegativeInfinity;
                    }
                    action=Best(rank);
                    if(!float.IsFinite(rank[action]))break;
                    float best=rank[action];
                    rank[action]=float.NegativeInfinity;
                    for(int j=0;j<4 && attempt+1<budget;j++)
                    {
                        int k=Best(rank);
                        if(!float.IsFinite(rank[k]))break;
                        if(frontier!=null && !frontier.Add((h,Mark(wire,e,k))))
                            {rank[k]=float.NegativeInfinity;continue;}
                        var branch=new Instruction[path.Count+1];
                        path.CopyTo(branch);branch[^1]=new(h,k,Mark(wire,e,k));
                        queue.Enqueue(branch,style<2?gap+.13+best-rank[k]:
                            gap+.08+Math.Log(1+best-rank[k])/(1+Math.Sqrt(path.Count+1)));
                        rank[k]=float.NegativeInfinity;
                    }
                }
                path.Add(new(h,action,Mark(wire,e,action)));
                lane.Apply(action);
                if(lane.Reason!=0)break;
            }
            if(fork.Phase==MatchPhase.Finished && fork.Winner()==_seat && path.Count>0 && lane.Reason==0)
                return path.ToArray();
        }
        return null;
    }

    private int Follow(V8Wave.Lane now,Continuation c,bool live)
    {
        int e=Math.Max(1,now.View.VisibleEntities.Count),n=now.Actions.Count;
        var wire=Encode(now);
        var h=Observation(wire,e,n);
        if(++c.Length>40)return -1;
        if(c.Cursor<c.Steps.Length && c.Steps[c.Cursor].Observation==h)
        {
            int j=c.Steps[c.Cursor++].Action;
            return (uint)j<(uint)n?j:-1;
        }
        // Never reinterpret a sampled menu number in a different menu.
        // A pending callback cannot be cloned. Resolve it on the current
        // public options and project from the next idle decision.
        c.Cursor=0;c.Steps=[];
        if(now.P!=null)
        {
            if(live)_adaptPrompt++;
            Span<float> rank=n<=128?stackalloc float[n]:new float[n];
            return TimePolicy.Choose(wire,e,n,new(0,2.2f,0),rank,out _,out _);
        }
        if(c.Repairs>=3)return -1;
        ++c.Repairs;
        if(live)_adaptRepairs++;
        // A deterministic substream indexed by the position in this
        // transcript. Held dealing keys never enter the repair algorithm.
        int key=V8Seeds.Mix(c.Seed,c.Length,c.Repairs,8269);
        var alt=Explore(now,key,_budget,0) ?? Explore(now,V8Seeds.Mix(key,8273),_budget,1);
        if(alt==null || alt[0].Observation!=h)return -1;
        c.Steps=alt;c.Cursor=1;
        if(live)_adaptRenewed++;
        return alt[0].Action;
    }

    private bool ContinueAdaptive(V8Wave.Lane real)
    {
        int next=Follow(real,_liveContinuation,true);
        if(next<0){_adaptDropped++;_liveContinuation=null;return false;}
        Pick=next;_planned=Transit!=null;_adaptIssued++;
        return true;
    }

    private bool Validate(V8Wave.Lane root,Instruction[] program,int policySeed,int world,out bool changed)
    {
        ++_adaptChecked;
        var deal=V8Prospect.Project(root.Runner,_seat,_pool,world);
        var l=new V8Wave.Lane(deal);
        var fixedPolicy=new Continuation(program,policySeed);
        changed=false;
        while(deal.Phase==MatchPhase.Playing && deal.ActivePlayer==_seat &&
              deal.TurnNumber==_turn && l.Ready() && l.Actor==_seat)
        {
            ++_adaptNodes;
            int next=Follow(l,fixedPolicy,false);
            if(next<0)return false;
            if(fixedPolicy.Repairs>0 || fixedPolicy.Steps.Length==0)changed=true;
            l.Apply(next);
            if(l.Reason!=0)return false;
        }
        return deal.Phase==MatchPhase.Finished && deal.Winner()==_seat;
    }

    // An action that did not exist in the old legal menu can open a
    // genuinely different problem. A failed search is not a verdict on
    // that new problem. No zone order, card id or hidden draw is compared.
    internal bool ReactiveWindow;
    private readonly HashSet<ulong> _windowKeys=new();
    private int _windowOriginal=-1,_windowTaken=-1,_windowCalls,_windowOffered,
                _windowAccepted,_windowOpportunity,_windowAdded,_windowFirst=-1,_windowConfidence;
    private float _windowPrior;
    internal object WindowReceipt=>!ReactiveWindow?null:new
    {
        triggers=_windowOpportunity,attempts=_windowCalls,fresh=_windowAdded,confidence=_windowConfidence,
        discovered=_windowOffered,accepted=_windowAccepted,onset=_windowFirst
    };
    private bool Reopen(V8Wave.Lane real,int e,float probability)
    {
        if(_windowOriginal!=_turn || _windowTaken==_turn || _windowCalls>=2)return false;
        _windowOpportunity++;
        var wire=Encode(real);
        bool newAction=false;
        for(int j=0;j<real.Actions.Count;j++)
            if(!_windowKeys.Contains(Operation(wire,e,j))){newAction=true;break;}
        bool sharper=probability>=Math.Max(.025f,1.35f*_windowPrior);
        if(!sharper && (!newAction || probability<.018f))return false;
        _windowTaken=_turn;_windowCalls++;
        if(newAction)_windowAdded++;
        if(sharper)_windowConfidence++;
        return true;
    }

    private void TryAdaptive(V8Wave.Lane real)
    {
        bool again=_adaptTurn==_turn;
        if(Pick>=0 || (again?!ReactiveWindow:_adaptCalls-_windowCalls>=3) || real.Actor!=_seat ||
           real.Runner.ActivePlayer!=_seat || real.Runner.Phase!=MatchPhase.Playing ||
           real.P!=null || real.Actions.Count<2)return;
        int seed=V8Seeds.Mix(_key,_turn,real.Main,8527);
        int e=Math.Max(1,real.View.VisibleEntities.Count);
        ++_adaptConsidered;
        float p=TimePolicy.CloseNow(Encode(real),e,real.Actions.Count);
        if(again)
        {
            if(!Reopen(real,e,p))return;
            seed=V8Seeds.Mix(seed,80363);
        }
        else
        {
            if(p<.020f && seed%37!=0)return;
            if(ReactiveWindow)
            {
                _windowPrior=p;_windowOriginal=_turn;_windowKeys.Clear();
                var wire=Encode(real);
                for(int j=0;j<real.Actions.Count;j++)_windowKeys.Add(Operation(wire,e,j));
            }
        }
        _adaptTurn=_turn;_adaptCalls++;
        var initial=Explore(real,V8Seeds.Mix(seed,8563),_budget,0);
        if(initial==null)initial=Explore(real,V8Seeds.Mix(seed,8573),_budget,1);
        if(initial==null)return;
        _adaptFound++;
        if(again)_windowOffered++;
        // Commit before viewing any validation deal. Do not select a
        // different route after learning that this one failed.
        int policySeed=V8Seeds.Mix(seed,8581);
        int wins=0;bool adapted=false;
        for(int i=0;i<3;i++)
        {
            if(Validate(real,initial,policySeed,V8Seeds.Mix(seed,8623,i),out bool changed))
            {
                _adaptSupported++;wins++;
                adapted|=changed;
            }
        }
        if(wins<3)
        {
            if(wins==0)_adaptZero++;
            else if(wins==1)_adaptOne++;
            else _adaptTwo++;
            return;
        }
        ++_adaptAccepted;
        if(again){_windowAccepted++;if(_windowFirst<0)_windowFirst=real.View.TurnNumber;}
        if(adapted)_adaptChanged++;
        // A passive counterfactual. Would those very same discoveries
        // have been accepted by a fixed-action suffix? Compare on the
        // same held deals only after the live choice is locked.
        if(adapted)
        {
            var frozen=initial.Select(s=>new Move(s.Action,s.Token)).ToArray();
            int checks=_checking,nodes=_nodes;
            bool stable=true;
            for(int i=0;i<3;i++)
                stable&=Replay(real,V8Seeds.Mix(seed,8623,i),frozen);
            _checking=checks;_nodes=nodes;
            _frozenComparisons++;
            if(!stable)_frozenWouldFail++;
        }
        if(p<.020f)_adaptMixed++;
        _liveContinuation=new(initial,policySeed);
        ContinueAdaptive(real);
    }
}
