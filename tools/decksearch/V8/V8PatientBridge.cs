using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// A decision can remove several legal options. Compare doing it now,
// changing just the first move, and making that identical change while
// delaying the expenditure. The last comparison identifies the value of
// the delay itself. No cost, card, play pattern or damage term is used.
internal sealed partial class V8TerminalNavigator
{
    private Claim _patientItem;
    private int _patientStart=-1,_patientUntil=-1,_patientCall=-1,_patientFresh,_patientTurnCalls;
    private readonly HashSet<Claim> _patientSeen=new();

    private Claim AtRisk(V8Wave.Lane l,int original,int alternative,int seed)
    {
        var choices=new List<Claim>();
        foreach(var item in l.View.VisibleEntities)
        {
            if(!item.IsSelf || item.Zone!="hand")continue;
            var c=new Claim(item.EntityId,item.CardId);
            if(!Uses(l.Legal[original],c))continue;
            if(_patientItem==c)return c;
            choices.Add(c);
        }
        if(choices.Count==0)return default;
        int Rare(Claim c)=>(_patientSeen.Contains(c)?2:0)+(Uses(l.Legal[alternative],c)?1:0);
        // Uniform tie breaking over currently visible sources and materials.
        int low=choices.Min(Rare);
        var ties=choices.Where(c=>Rare(c)==low).ToArray();
        return ties[seed%ties.Length];
    }

    // Each row has a short header and candidate blocks:
    // [action, duration, discovery0, discovery1, validation0, validation1].
    // A row with stage 1 is an actual second expenditure on the same turn;
    // stage 2 is a fresh test on a later turn. No projected ID is exported.
    internal int PatientBridge(V8Wave.Lane l,int direct,int second,out int trace,
                               int coverFirst=-1,int coverSecond=-1)
    {
        trace=0;
        int n=l.Actions.Count;
        if(ChoiceProof==null || l.PerspectiveSlot!=0 || l.Actor!=_seat || direct==second ||
           (uint)direct>=(uint)n || (uint)second>=(uint)n || Pick>=0)
            throw new InvalidDataException("Missing public decision");
        if(l.P!=null || l.Runner.Phase!=MatchPhase.Playing || l.Runner.ActivePlayer!=_seat ||
           n<2 || l.Runner.IsWaitingForInput)return -1;
        int start=l.Runner.State.PlayerTurnNumber(_seat);
        if(_patientCall!=start){_patientCall=start;_patientTurnCalls=0;}
        if(_patientItem.Id!=0 && (start>=_patientUntil || !Present(l,_patientItem)))_patientItem=default;
        int seed=V8Seeds.Mix(_key,start,l.Main,97703);
        bool review=_patientItem.Id!=0 && Uses(l.Legal[direct],_patientItem);
        if(_patientItem.Id!=0 && !review)return -1;
        var bound=AtRisk(l,direct,second,seed);
        int e=Math.Max(1,l.View.VisibleEntities.Count);
        var wire=Encode(l);
        if(!review)
        {
            if(_patientFresh>=6 || _patientTurnCalls>=2 || TimePolicy.CloseNow(wire,e,n)>=.020f)return -1;
            bool newOption=bound.Id!=0 && !_patientSeen.Contains(bound);
            float urgency=TimePolicy.Opportunity(wire,e,n);
            if(urgency<.65f*TimePolicy.Cut && seed%(newOption?3:9)!=0)return -1;
            if(!newOption && _patientTurnCalls>0)return -1;
        }
        var scores=new float[n];
        int other=TimePolicy.Choose(wire,e,n,new(2,2,0),scores,out _,out _);
        int unused=bound.Id==0?-1:Other(l,scores,bound);
        int keep=unused<0?-1:Uses(l.Legal[second],bound)?unused:second;
        if(review && start==_patientStart)
        {
            if(keep<0)return -1;
            Pick=keep;
            ChoiceProof.Add([l.Main,l.View.TurnNumber,direct,-1,-1,Pick,0,n,1,1,second,_patientUntil-start]);
            trace=ChoiceProof.Count;
            return Pick;
        }
        if(review)_patientItem=default;
        else {_patientFresh++;_patientTurnCalls++;}
        if(bound.Id!=0)_patientSeen.Add(bound);
        var list=new List<(int Index,int Span)>{(direct,0)};
        void Offer(int action,int span=0)
        {
            if(action>=0 && !list.Contains((action,span)))list.Add((action,span));
        }
        Offer(second);Offer(keep);
        if(list.Count<4)Offer(coverFirst);
        if(list.Count<4)Offer(coverSecond);
        if(list.Count<4)Offer(other);
        if(list.Count<4)
        {
            var others=Enumerable.Range(0,n).Where(i=>!list.Contains((i,0))).ToArray();
            new Random(V8Seeds.Mix(seed,97711)).Shuffle(others.AsSpan());
            foreach(int i in others.Take(4-list.Count))Offer(i);
        }
        int plain=list.FindIndex(x=>x.Index==keep);
        if(keep>=0)Offer(keep,2);
        int count=list.Count;
        var first=new Move[count];
        var tape=new int[12+count*6];Array.Fill(tape,-3);
        for(int i=0;i<count;i++)
        {
            var (j,span)=list[i];
            first[i]=new(j,Mark(wire,e,j));
            tape[12+i*6]=j;tape[13+i*6]=span;
        }
        int Get(int i,int w)=>tape[14+i*6+w];
        Dictionary<int,List<HashSet<Cue>>> ribbons=CuePilot?new():null;
        void Test(int w,int nominee=-1)
        {
            var state=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,97713,w));
            int key=V8Seeds.Mix(seed,97717,w);
            for(int i=0;i<count;i++)
            {
                if(nominee>=0 && i!=0 && i!=nominee && !(list[nominee].Span>0 && i==plain))continue;
                HashSet<Cue> sketch=CuePilot && i>0?new():null;
                tape[14+i*6+w]=BridgeOutcome(state,start,first[i],key,w==3?2:w%2,3,bound,list[i].Span,null,sketch);
                if(sketch!=null && tape[14+i*6+w]>0)
                {
                    if(!ribbons.ContainsKey(i))ribbons[i]=new();
                    ribbons[i].Add(sketch);
                }
            }
        }
        int Support(int i,int reference,int begin)
        {
            int score=0;
            for(int w=begin;w<begin+2;w++)
            {
                int a=Get(reference,w),b=Get(i,w);
                if(a< -1 || b< -1 || a==0 || (a>0 && b<=0))return -1;
                if(a<0 && b>0)score++;
            }
            return score;
        }
        Test(0);Test(1);
        int best=-1,high=0;
        for(int i=1;i<count;i++)
        {
            int score=Support(i,0,0);
            if(list[i].Span>0 && Support(i,plain,0)<1)continue;
            if(score>high){best=i;high=score;}
        }
        int confirm=-1,isolate=-1;
        if(best>0)
        {
            Test(2,best);Test(3,best);
            confirm=Support(best,0,2);
            if(list[best].Span>0)isolate=Support(best,plain,2);
            if(confirm>0 && (list[best].Span==0 || isolate>0))
            {
                Pick=list[best].Index;
                if(CuePilot)InstallCues(start,ribbons[best]);
                if(list[best].Span>0)
                {
                    _patientItem=bound;_patientStart=start;_patientUntil=start+list[best].Span;
                }
            }
        }
        tape[0]=l.Main;tape[1]=l.View.TurnNumber;tape[2]=direct;tape[3]=best;
        tape[4]=confirm;tape[5]=Pick;tape[6]=count;tape[7]=n;tape[8]=plain;
        tape[9]=review?2:0;tape[10]=second;tape[11]=isolate;
        ChoiceProof.Add(tape);trace=ChoiceProof.Count;
        return Pick;
    }
}
