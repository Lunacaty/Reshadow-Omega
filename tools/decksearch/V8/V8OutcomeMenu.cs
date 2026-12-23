using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V8;

internal sealed partial class V8TerminalNavigator
{
    // R64. Complete randomized blocks of alternatives. Start by comparing
    // a change in action, then compare *that same change* with different
    // stopping times. Outcomes for all branches are recorded, including
    // draws and failures, even when no new policy is put into service.
    private int CompareMenu(V8Wave.Lane l,int second,int seed,Experiment current,
                            Move refMove,out int record)
    {
        record=0;
        int n=l.Actions.Count,e=Math.Max(1,l.View.VisibleEntities.Count);
        var wire=Encode(l);
        var rank=new float[n];
        TimePolicy.Choose(wire,e,n,new(2,2,0),rank,out _,out _);
        int reference=current.Index;
        Claim bound=Item(l,reference);
        var orders=new List<Experiment>{current};
        void Offer(int i)
        {
            if(i<0 || orders.Count>=7 || orders.Any(x=>x.Index==i))return;
            orders.Add(new(i,default,0));
        }
        Offer(second);
        int chain=-1;
        if(ContestedWindow)
        {
            if(_contested.Id==0 || Uses(l.Legal[second],_contested))
                throw new InvalidDataException("missing public expenditure");
            orders.Add(new(second,_contested,1));
            orders.Add(new(second,_contested,2));
        }
        else if(Futures)
        {
            // A and B both have an ordinary arm, and an explicitly paired
            // promise. Choosing the same first action with a different
            // rule for later is not counted as changing that action.
            orders.Add(new(reference,default,1,true));
            orders.Add(new(reference,default,2,true));
            orders.Add(new(second,default,1,true));
            orders.Add(new(second,default,2,true));
        }
        else
        {
            if(bound.Id!=0)
            {
                int alternative=!Uses(l.Legal[second],bound)?second:Other(l,rank,bound);
                if(alternative>=0)
                {
                    Offer(alternative);
                    orders.Add(new(alternative,bound,1));
                    orders.Add(new(alternative,bound,2));
                }
            }
            chain=Revisable?Link(l,reference,rank):-1;
            if(chain>=0)
            {
                _linkedQueries++;
                if(!orders.Any(q=>q.Index==chain))_linkedOrders++;
                Offer(chain);
            }
            int top=Best(rank);
            Offer(top);
            // A diffuse proposal has support on every remaining valid action.
            // Avoid repeatedly paying to compare two identical encoded choices.
            var rng=new Random(V8Seeds.Mix(seed,9883));
            var marks=new HashSet<ulong>();
            foreach(var o in orders)marks.Add(Mark(wire,e,o.Index));
            var draw=Enumerable.Range(0,n).OrderBy(_=>rng.Next()).ToArray();
            foreach(int i in draw)
            {
                if(orders.Count>=7)break;
                if(marks.Add(Mark(wire,e,i)))Offer(i);
            }
        }
        int count=orders.Count;
        var moves=new Move[count];
        moves[0]=refMove;
        for(int i=1;i<count;i++)moves[i]=new(orders[i].Index,Mark(wire,e,orders[i].Index));
        // The pilot and every competitor see the same projected cards,
        // simulation stream and opponent response stream in each block.
        const int worlds=2;
        var table=new int[count][];
        for(int i=0;i<count;i++)
        {
            var o=orders[i];
            table[i]=[o.Index,o.Timing,-1,-1];
        }
        PathSketch[,] proposals=LinkedRoute?new PathSketch[count,worlds]:null;
        _choiceSets++;_variants+=count;
        bool losing=false;
        for(int j=0;j<worlds;j++)
        {
            int key=V8Seeds.Mix(seed,9787,j);
            var deal=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,9769,j));
            var firstPair=Futures?new[]{new ProspectReceipt(),new ProspectReceipt()}:null;
            for(int i=0;i<count;i++)
            {
                if(Futures && i>=2 && !firstPair[(i-2)/2].WouldExercise)
                {
                    // Identical actions would be taken all the way to
                    // terminal. Reuse, do not manufacture extra evidence.
                    table[i][2+j]=table[(i-2)/2][2+j];_filtered++;
                }
                else
                {
                    var report=Futures && i<2?firstPair[i]:null;
                    PathSketch path=null;
                    if(LinkedRoute && i>0)proposals[i,j]=path=new PathSketch();
                    table[i][2+j]=FinishTrial(deal,key,orders[i],moves[i],j,report,path);
                    if(report!=null){_examined++;if(report.WouldExercise)_seenCreators++;}
                }
                ++_totalViews;
            }
            if(table[0][2+j]==0)losing=true;
        }
        if(losing)_tLosing++;
        int best=0,high=0;
        bool changedTime=false;
        for(int i=1;i<count;i++)
        {
            int score=0;
            bool complete=true;
            for(int k=2;k<2+worlds;k++)
            {
                if(table[0][k]<0 || table[i][k]<0){complete=false;break;}
                score+=table[i][k]-table[0][k];
                if(table[i][1]>0)
                {
                    int other=orders.FindIndex(x=>x.Index==orders[i].Index && x.Timing==0);
                    if(other>=0 && table[other][k]>=0 && table[i][k]!=table[other][k])changedTime=true;
                }
            }
            if(complete && score>high){high=score;best=i;}
        }
        if(changedTime)_timingChanged++;
        if(high>0)_distinct++;
        int good=0,bad=0,points=0,anchor=0,missing=0,addedProof=0;
        bool adopt=false;
        int waitingPlus=0,waitingMinus=0,waitingUnknown=0;
        bool isolate=Revisable && best>0 && orders[best].Timing>0;
        bool sameStart=best>0 && orders[best].Index==reference;
        if(sameStart)_sameIntroduction++;
        List<PathSketch> checks=LinkedRoute?new():null;
        if(best>0)
        {
            // The four confirmation deals can veto this nomination only.
            // They cannot select a different winner from the menu.
            _tProposed++;
            for(int j=0;j<4;j++)
            {
                var deal=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,9929,j));
                int key=V8Seeds.Mix(seed,9949,j);
                PathSketch path=LinkedRoute?new():null;
                int a=FinishTrial(deal,key,orders[best],moves[best],j,null,path);
                int b=FinishTrial(deal,key,current,refMove,j);
                _tExams++;
                if(isolate)
                {
                    int plain=sameStart?b:FinishTrial(deal,key,new(orders[best].Index,default,0),moves[best],j);
                    if(plain<0 || a<0)waitingUnknown++;
                    else if(a>plain)waitingPlus++;
                    else if(a<plain)waitingMinus++;
                }
                if(a<0 || b<0){missing++;continue;}
                if(a>b){good++;if(path!=null)checks.Add(path);}
                if(a<b)bad++;
                points+=a;anchor+=b;
            }
            _tDamage+=bad;_tUnresolved+=missing;
            adopt=missing==0 && bad==0 && good>=2 && points-anchor>=4;
            if(isolate)
            {
                // A hold has to add value compared to the SAME first move.
                // These comparisons can only veto a frozen proposal.
                _waitChecks++;
                _waitGain+=waitingPlus;_waitLoss+=waitingMinus;_waitMiss+=waitingUnknown;
                adopt &= waitingUnknown==0 && waitingMinus==0 && waitingPlus>0;
            }
            if(!adopt && SecondPass && missing==0 && !sameStart &&
               (!isolate || (waitingUnknown==0 && waitingMinus==0)))
                adopt=SecondOpinion(l,seed,current,refMove,orders[best],moves[best],
                                   good,bad,isolate,out addedProof);
            if(adopt && isolate){_waitProof++;if(Futures)_deferredWins+=waitingPlus;}
        }
        var proposal=orders[best];
        if(Experiments!=null)
        {
            Menus.Add(table);
            Experiments.Add([l.Main,_turn,reference,proposal.Index,proposal.Timing,
                points,anchor,good,bad,missing,best,adopt && !sameStart?1:0]);
            record=Experiments.Count;
        }
        if(!adopt)return -1;
        if(LinkedRoute)
        {
            var found=new List<PathSketch>();
            for(int j=0;j<worlds;j++)
                if(table[best][2+j]>table[0][2+j])found.Add(proposals[best,j]);
            CompileRoute(l,found,checks);
        }
        _tAdopt++;_tProof+=good+addedProof;
        if(Revisable)
        {
            if(proposal.Index==chain)_linkedWins++;
            Remember(l,reference,proposal.Index);
        }
        if(proposal.Emerging)
        {
            _tKeys++;
            OfferFuture(l,proposal,sameStart);
            if(proposal.Duration>1)_extended++;
            if(sameStart)return -1;
        }
        else if(proposal.Defer.Id!=0)
        {
            _defer=proposal.Defer;_deferTurn=_turn;_tKeys++;
            _releaseAt=l.Runner.State.PlayerTurnNumber(_seat)+proposal.Duration;
            if(proposal.Duration>1)_extended++;
        }
        Pick=proposal.Index;_planned=true;
        return Pick;
    }
}
