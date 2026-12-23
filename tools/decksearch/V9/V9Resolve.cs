using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Battle;
namespace ShadowverseFan.DeckSearch.V9;

// Acquire a training intervention ONLY from the difference between two legal
// choices, not a high absolute forecast, a small logit gap, or the card name.
// Nomination and confirmation use disjoint matched public hypotheses. The
// resulting short-horizon aspiration is never copied into the terminal label.
internal sealed class V9Resolve
{
    internal sealed record Offer(int Seat,int Turn,int Pick,int Alt,int Runner,int Legal,string Kind,
                                  int PlainWin,int PlainLoss,int NewWin,int NewLoss,int FirstHit,int NearHit=0,V9Opportunity.Option Kept=null);
    internal sealed record Step(int Turn,int Pick,int Alt,string Reason);
    private readonly int _mode;
    private readonly Offer _o;
    private readonly List<Step> _changes=new();
    private readonly V9MenuDynamics _next=new();
    private bool _done;
    private int _renew,_asks,_agrees,_miss,_prompt,_released,_retired;
    internal V9Resolve(Offer o,int mode) { _mode=mode;_o=o; }
    internal bool Active(V9MatchWorld w)=>_mode==3 && !_done && _asks<12 &&
        w.CurrentActor==_o.Seat && w.Runner.ActivePlayer==_o.Seat && w.State.PlayerTurnNumber(_o.Seat)>=_o.Turn &&
        w.State.PlayerTurnNumber(_o.Seat)<=_o.Turn+(_o.Kind=="prepare"?1:0);
    private static int Z(float[] a,int i,int k,int col=27)=>(int)a[(i*2+k)*V9MenuDynamics.Width+col];
    private static int Count(float[] a,int i,int z,int col=27)=>(Z(a,i,0,col)==z?1:0)+(Z(a,i,1,col)==z?1:0);
    internal static int Why(float[] a,int old,int alt,bool advance=false)
    {
        if(alt==old)return 0;
        if(advance)
        {
            // Ask what the next own turn unlocks, never credit a win already
            // available on this turn. Both forecasts must depend on waiting.
            return Count(a,alt,2,29)==0 && Count(a,alt,2)==2 && Count(a,old,2)==0 ? 3:0;
        }
        // If both moves already win, there is nothing to teach here.
        if(Count(a,alt,2)==2 && Count(a,old,2)==0)return 2;
        if(Count(a,alt,-2)==0 && Count(a,old,-2)==2)return 1;
        return 0;
    }
    private static Offer Delayed(V9MatchWorld w,int[] ranks,V9MenuDynamics probe,V9Opportunity graph)
    {
        int pick=ranks[0],turn=w.State.PlayerTurnNumber(w.CurrentActor);
        var items=graph.Proposals(w,w.CurrentLegal[pick]).ToArray();
        if(items.Length==0 || !probe.TryRoot(turn))return null;
        const int explore=0x78101f,verify=0x32af517;
        foreach(var plan in items)
        {
            probe.Tested++;
            if(plan.Role!="use-later")probe.Linked++;
            var q=probe.Estimate(w,salt:explore,perTurn:4,advance:true,plan:plan);
            if(q==null)continue;
            int all=(1<<plan.Count)-1;
            int found=-1;
            foreach(int i in ranks)
            {
                if(!plan.Allows(w.CurrentLegal[i]) || Why(q,pick,i,true)!=3)continue;
                probe.Delayed++;
                if(Count(q,i,all,28)!=2)continue;
                probe.Challenge++;
                if(probe.Depends(w,plan,i,explore)){found=i;break;}
            }
            if(found<0)continue;
            // Confirmation cannot re-select a more flattering move or bundle.
            var independent=new V9MenuDynamics();
            var v=independent.Estimate(w,salt:verify,advance:true,plan:plan);
            if(v==null || Why(v,pick,found,true)!=3 || Count(v,found,all,28)!=2 ||
                !independent.Depends(w,plan,found,verify))return null;
            probe.Verified++;
            int C(int i,int z,int col=27)=>Count(q,i,z,col)+Count(v,i,z,col);
            return new Offer(w.CurrentActor,turn,pick,found,ranks[1],ranks.Length,"prepare",
                C(pick,2),C(pick,-2),C(found,2),C(found,-2),C(found,2,26),C(found,2,29),plan);
        }
        return null;
    }
    internal static Offer Question(V9MatchWorld w,int[] ranks,V9MenuDynamics probe,bool advance=false,V9Opportunity assets=null)
    {
        if(w.CurrentPrompt!=null || w.CurrentActor!=0 || ranks.Length<2 ||
           ranks.Length!=w.ActionCount)return null;
        if(advance && w.State.PlayerTurnNumber(w.CurrentActor) is <3 or >8)return null;
        if(assets!=null)return Delayed(w,ranks,probe,assets);
        var y=probe.Estimate(w,advance:advance);
        if(y==null)return null;
        int pick=ranks[0],turn=w.State.PlayerTurnNumber(w.CurrentActor);
        int best=0,first=-1;
        foreach(int i in ranks)
        {
            int z=Why(y,pick,i,advance);
            if(z>best){best=z;first=i;}
        }
        if(first<0)return null;
        // No re-selection on the confirmation pair.
        var second=new V9MenuDynamics().Estimate(w,salt:0x146aa10,advance:advance);
        if(second==null || Why(second,pick,first,advance)<best ||
           best==1 && Count(second,pick,-2)!=2)return null;
        int All(int i,int z,int col=27)=>Count(y,i,z,col)+Count(second,i,z,col);
        return new Offer(w.CurrentActor,turn,pick,first,ranks[1],ranks.Length,advance?"prepare":best==2?"convert":"survive",
                         All(pick,2),All(pick,-2),All(first,2),All(first,-2),All(first,2,26),advance?All(first,2,29):0);
    }
    internal int Continue(V9MatchWorld w,int[] ranks)
    {
        if(!Active(w))throw new InvalidOperationException("expired public challenge");
        _asks++;
        int pick=ranks[0];
        int now=w.State.PlayerTurnNumber(_o.Seat);
        bool advance=_o.Kind=="prepare" && now==_o.Turn;
        bool victory=_o.Kind!="survive";
        int Decision(int replacement,string reason)
        {
            if(replacement<0 || replacement>=ranks.Length){_miss++;_done=true;return pick;}
            if(pick==replacement)_agrees++;
            else _changes.Add(new Step(now,pick,replacement,reason));
            return replacement;
        }
        var plan=_o.Kept;
        if(plan!=null && (w.State.Players[_o.Seat].ReplacedDeckEpoch!=plan.Epoch ||
            advance && !plan.Intact(w)))
        {
            _retired++;
            return Decision(-1,"changed-asset");
        }
        // Complete the currently pending instruction according to the same
        // neutral continuation used by the proposal. Re-ask at the next fork.
        if(w.CurrentPrompt!=null)
        {
            _prompt++;
            return Decision(V9Guide.SelectPublicPendingChoiceIndex(w.CurrentPrompt,w.CurrentPromptMenu,
                            w.State,_o.Seat,w.Runner),"prompt");
        }
        var y=_next.Estimate(w,salt:0x1a55301,perTurn:12,advance:advance,plan:advance?plan:null);
        if(y==null)return Decision(-1,"unresolved");
        bool Good(int i)=>victory?Count(y,i,2)==2:Count(y,i,-2)==0;
        int Adopt(int j,string why)
        {
            // A live winning use now outranks the old idea of waiting. In
            // particular, protection is never a ban in the real branch.
            if(plan!=null && !plan.Allows(w.CurrentLegal[j]))_released++;
            return Decision(j,why);
        }
        if(Good(pick))return Adopt(pick,"ok");
        int next=Array.FindIndex(ranks,Good);
        if(next<0)return Decision(-1,"lost");
        int alt=ranks[next];
        var cert=new V9MenuDynamics().Estimate(w,salt:0x275a5b2,advance:advance,plan:advance?plan:null);
        if(cert==null || (victory?Count(cert,alt,2)!=2:Count(cert,alt,-2)!=0))
            return Decision(-1,"unconfirmed");
        _renew++;return Adopt(alt,"renew");
    }
    internal object Report(int p,int role)=>new{parent=p,role,policy=_mode,root=_o,
             steps=_changes,edits=(_mode==0?0:1)+_changes.Count,renew=_renew,prompt=_prompt,
             queries=_asks,agree=_agrees,miss=_miss,released=_released,retired=_retired};
}
