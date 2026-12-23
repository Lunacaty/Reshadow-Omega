using System;

namespace ShadowverseFan.DeckSearch.V9;

/// A finite resource option sampled only in an isolated, unlabelled study.
/// Until the first real disagreement there is no counterfactual. Its clone
/// includes every prompt and keeps the very same engine randomness. Holding
/// the product counts ONCE, even if pi would spend it in ten menus.
internal sealed class V9Cue
{
    internal V9OrderProbe Probe=new();
    internal bool Guard=true;
    internal bool Cash=true;
    internal bool HasOrderControl;
    internal int Due;
    internal int Held;
    internal bool AtHold=>Probe?.NominateHold??false;
    internal bool BeforeHold=>Due==0;
    internal bool Reached;
    internal bool Present;
    private int _queries,_offered,_changed,_calls;
    private bool _proof;
    internal int Suggest(V9MatchWorld w,V9Guide g)
    {
        _proof=false;
        int t=w.State.PlayerTurnNumber(w.CurrentActor);
        if (Due>0 && t>=Due)
        {
            if(!Reached)
            {
                Reached=true;
                Present=Probe?.WitnessStillPresent(w)??false;
            }
            if(!Cash || t>=Due+2)return -1;
            _proof=true;
            int tries=g.ProposalsAttempted;
            int pick=g.SuggestAction(w,-1,proofOnly:true);
            _calls++;_queries+=g.ProposalsAttempted-tries;
            if(pick>=0)_offered++;
            if(g.ConsultedTactical)throw new InvalidOperationException("A free rollout is not a proof.");
            return pick;
        }
        return Guard?Probe.Offer(w,g,true):-1;
    }
    internal V9Cue Branch(int role)
    {
        if(role is not (8 or 9) || !AtHold || !BeforeHold)throw new InvalidOperationException("Not a new hold.");
        return new V9Cue { Probe=role==8?Probe.SplitHold():null,Guard=role==8,Cash=role==9,
                           Due=Probe.ReleaseTurn };
    }
    internal void Applied(bool accepted,int chosen,int student)
    {
        if (_proof)
        {
            if(chosen>=0 && chosen!=student)_changed++;
            return;
        }
        if(!Guard || Reached)return;
        if(AtHold && chosen>=0)
        {
            if(BeforeHold)Due=Probe.ReleaseTurn;
            Held++;
        }
        Probe.Applied(accepted,chosen,student);
    }
    internal object Receipt()=>new { due=Due,held=Held,reached=Reached,present=Present,
        calls=_calls,attempts=_queries,offered=_offered,changed=_changed };
}
