using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// R95. One public decision now, an independent reply, and an actual
// terminal witness one or two friendly turns later. A private projection
// may only label a proposal; its move list never enters the live player.
internal sealed partial class V8TerminalNavigator
{
    private int _bridgeEligible,_bridgeQueried=-1,_bridgeAccepted=-1;
    private int BridgeOutcome(MatchRunner world,int initial,Move first,int seed,int style,
                              int horizon=2,Claim reserve=default,int duration=0,UseProgram course=null,HashSet<Cue> narration=null)
    {
        var game=MatchRunner.AttachPlaying(world.State.CloneFastExact(seed),world);
        var l=new V8Wave.Lane(game);
        var scores=Array.Empty<float>();
        var probe=new V8TerminalNavigator(_model,_encoder,_pool,_seat,course==null && !FallbackBridge?_budget:4,seed);
        int opponent=0,checkedTurn=-1,replyTurn=-1;
        for(int k=0;k<112 && game.Phase==MatchPhase.Playing && l.Ready();k++)
        {
            int elapsed=game.State.PlayerTurnNumber(_seat)-initial;
            if(elapsed>horizon || (elapsed==horizon && game.ActivePlayer!=_seat))break;
            int n=l.Actions.Count,e=Math.Max(1,l.View.VisibleEntities.Count);
            if(n<1)return -2;
            int chosen=-1;
            if(k==0)
            {
                if(l.Actor!=_seat || (uint)first.Number>=(uint)n ||
                   Mark(Encode(l),e,first.Number)!=first.Mark)return -2;
                chosen=first.Number;
            }
            else
            {
                if(ReplyRace && OpponentCanFinish(l,seed,elapsed,ref replyTurn))return -1;
                if(elapsed>0 && checkedTurn!=elapsed && game.ActivePlayer==_seat && l.Actor==_seat &&
                   l.P==null && n>=2 && TimePolicy.CloseNow(Encode(l),e,n)>=.012f)
                {
                    checkedTurn=elapsed;
                    probe._turn=game.TurnNumber;
                    // Solve on a *new* projection. Check every instruction
                    // on the untouched rollout. Reject on observation drift.
                    var path=probe.Solve(l,V8Seeds.Mix(seed,60991,elapsed));
                    if(path!=null)
                    {
                        for(int j=0;j<path.Length;j++)
                        {
                            if(j>0 && (game.Phase!=MatchPhase.Playing || game.ActivePlayer!=_seat ||
                               !l.Ready() || l.Actor!=_seat))return -1;
                            var step=path[j];
                            if((uint)step.Number>=(uint)l.Actions.Count ||
                               Mark(Encode(l),Math.Max(1,l.View.VisibleEntities.Count),step.Number)!=step.Mark)
                                return -1;
                            if(course!=null && l.P==null)course.Used(l.Legal[step.Number],elapsed);
                            l.Apply(step.Number);
                            if(l.Reason!=0)return -2;
                        }
                        return game.Phase==MatchPhase.Finished && game.Winner()==_seat?elapsed:-1;
                    }
                }
                if(scores.Length<n)scores=new float[n];
                var rank=scores.AsSpan(0,n);
                var wire=Encode(l);
                if(style==2)
                    TimePolicy.Choose(wire,e,n,new(0,0,0),rank,out _,out _);
                else Transit.Score(wire,e,n,rank);
                if(l.Actor!=_seat && style>0)
                {
                    var random=new Random(V8Seeds.Mix(seed,61001,++opponent));
                    for(int i=0;i<n;i++)
                        rank[i]-=(float)(.21*Math.Log(-Math.Log(Math.Max(1e-9,random.NextDouble()))));
                }
                chosen=Best(rank);
                if(course!=null && l.Actor==_seat && l.P==null && n>1)
                    chosen=course.Allowed(l,chosen,rank,elapsed);
                // A verified finish always releases the resource. Delay
                // only voluntary expenditures. Private choices and forced
                // moves are still resolved from their real observations.
                if(elapsed<duration && l.Actor==_seat && l.P==null && n>1 &&
                   Present(l,reserve) && Uses(l.Legal[chosen],reserve))
                {
                    int next=Other(l,rank,reserve);
                    if(next>=0)chosen=next;
                }
            }
            if((uint)chosen>=(uint)n)return -2;
            if(k>0 && narration!=null && l.Actor==_seat && l.P==null && n>1)
                narration.Add(new(elapsed,CueKey(Encode(l),e,chosen)));
            if(course!=null && l.Actor==_seat && l.P==null)course.Used(l.Legal[chosen],elapsed);
            l.Apply(chosen);
            if(l.Reason!=0)return -2;
        }
        if(game.Phase!=MatchPhase.Finished || game.Winner()!=_seat)return -1;
        int span=game.State.PlayerTurnNumber(_seat)-initial;
        return span>=0 && span<=horizon ? span : -1;
    }

    // -3 = not queried; -2 = invalid and whole comparison is censored;
    // -1 = no certified terminal in the horizon, NOT a loss. 0 is today's
    // win, a veto for changing the direct action, never a future witness.
    internal int ForwardBridge(V8Wave.Lane l,int direct,int second,out int trace)
    {
        trace=0;int n=l.Actions.Count;
        if(ChoiceProof==null || l.PerspectiveSlot!=0 || l.Actor!=_seat ||
           (uint)direct>=(uint)n || (uint)second>=(uint)n || direct==second || Pick>=0)
            throw new InvalidDataException("Bridge proposal must precede any intervention");
        if(_bridgeAccepted>=0 || ChoiceProof.Count>=2 || l.P!=null || l.Runner.Phase!=MatchPhase.Playing ||
           l.Runner.ActivePlayer!=_seat || n<2 || l.Runner.IsWaitingForInput)return -1;
        int start=l.Runner.State.PlayerTurnNumber(_seat);
        if(_bridgeQueried==start || _bridgeEligible++<V8Seeds.Mix(_key,61977)%16)return -1;
        int seed=V8Seeds.Mix(_key,start,l.Main,61311);
        int e=Math.Max(1,l.View.VisibleEntities.Count);
        var wire=Encode(l);
        if(TimePolicy.CloseNow(wire,e,n)>=.020f)return -1;
        _bridgeQueried=start;
        var scores=new float[n];
        var indices=new List<int>{direct,second};
        int varied=TimePolicy.Choose(wire,e,n,new(2,3f,3f),scores,out _,out _);
        if((uint)varied<(uint)n && !indices.Contains(varied))indices.Add(varied);
        int[] others=Enumerable.Range(0,n).Where(z=>!indices.Contains(z)).ToArray();
        new Random(V8Seeds.Mix(seed,61031)).Shuffle(others.AsSpan());
        indices.AddRange(others.Take(4-indices.Count));
        var lead=new Move[indices.Count];
        for(int i=0;i<lead.Length;i++)lead[i]=new(indices[i],Mark(wire,e,indices[i]));
        // All prefixes are fixed before any projected state can be read.
        var tape=new int[8+lead.Length*5];Array.Fill(tape,-3);
        for(int i=0;i<lead.Length;i++)tape[8+i*5]=lead[i].Number;
        void Test(int world,int challenger=-1)
        {
            var state=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,61051,world));
            int key=V8Seeds.Mix(seed,61057,world);
            for(int i=0;i<lead.Length;i++)if(challenger<0||i==0||i==challenger)
                tape[9+world+5*i]=BridgeOutcome(state,start,lead[i],key,world==3?2:world%2);
        }
        int Support(int i,int first)
        {
            int score=0;
            for(int w=first;w<first+2;w++)
            {
                int a=tape[9+w],b=tape[9+w+5*i];
                if(a< -1 || b< -1 || a==0 || (a>0 && b<=0))return -1;
                if(a<0 && b>0)score++;
            }
            return score;
        }
        Test(0);Test(1);
        int choice=-1,best=0;
        for(int i=1;i<lead.Length;i++)
        {
            int v=Support(i,0);
            if(v>best){best=v;choice=i;}
        }
        int confirms=-1;
        if(choice>0)
        {
            Test(2,choice);Test(3,choice);
            confirms=Support(choice,2);
            if(confirms>0)
            {
                _bridgeAccepted=start;
                Pick=lead[choice].Number;
            }
        }
        tape[0]=l.Main;tape[1]=l.View.TurnNumber;tape[2]=direct;tape[3]=choice;
        tape[4]=confirms;tape[5]=Pick;tape[6]=lead.Length;tape[7]=n;
        ChoiceProof.Add(tape);trace=ChoiceProof.Count;
        return Pick;
    }
}
