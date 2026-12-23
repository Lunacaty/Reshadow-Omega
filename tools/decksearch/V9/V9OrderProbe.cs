using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

/// Train-only counterfactual sampler. Compare TWO orders of the same live objects
/// in the same two public worlds. An extra option or lower price nominates an
/// experiment, never a reward or an inference override. Only terminal pairs
/// can assign credit. Actual prompts and all continuation decisions belong to pi.
internal sealed class V9OrderProbe
{
    private readonly record struct Key(int Entity,int Entry,int Face)
    {
        public static Key Of(RuntimeEntity e)=>new(e.EntityId,e.EntrySerial,e.Def?.CardId??-1);
    }
    private sealed record Bag(int Pp,Dictionary<int,int[]> Prices);
    private readonly HashSet<(int,int,int)> _seen=new();
    private Key[] _plan;
    private int _turn, _step, _queries, _candidates, _paired, _offers, _bound, _gain, _changed;
    private bool _abandoned;
    private const int Cap=32;
    private static bool Playable(PlayerAction a) =>
        a.Kind==PlayerActionKind.PlayCard && a.Subject!=null &&
        a.Target==null && (a.Materials?.Count??0)==0;
    private static int Find(List<PlayerAction> moves,Key k)
    {
        int index=-1;
        for(int i=0;i<moves.Count;i++)
        {
            if(!Playable(moves[i]) || Key.Of(moves[i].Subject)!=k)continue;
            if(index>=0)return -1;
            index=i;
        }
        return index;
    }
    private static Bag Run(V9MatchWorld w,int seed,Key[] schedule)
    {
        int seat=w.CurrentActor;
        var state=V9Guide.DeterminizePublicState(w,seat,seed);
        var sim=MatchRunner.AttachPlaying(state,w.Runner);
        foreach(var k in schedule)
        {
            var legal=Arena.LegalActions(sim);
            int hit=Find(legal,k);
            if(hit<0)return null;
            V9WorkMeter.Tick(speculative:true);
            if(!sim.Execute(legal[hit]))return null;
            int guard=0;
            while(sim.PendingChoice is { } pc)
            {
                if(++guard>6 || pc.PlayerId!=seat || sim.Phase!=MatchPhase.Playing)return null;
                var menu=V9MatchWorld.FullMenu(pc,sim);
                if(menu.Choices.Count==0)return null;
                int choice=V9Guide.SelectPublicPendingChoiceIndex(pc,menu,state,seat,sim);
                if((uint)choice>=menu.Choices.Count)return null;
                V9WorkMeter.Tick(speculative:true);
                if(!V8PromptMenu.Submit(sim,pc,menu.Choices[choice]))return null;
            }
            if (sim.Phase!=MatchPhase.Playing || sim.ActivePlayer!=seat || sim.Vm.StateCorrupted ||
                sim.Vm.Status==VmStatus.Faulted || state.UnresolvedSpawnCount!=0 ||
                state.PlayerTurnNumber(seat)!=w.State.PlayerTurnNumber(seat))return null;
        }
        int pp=state.ReadCounter(seat,state.Schema.Counter("pp"))+state.Players[seat].BonusPp;
        var prices=state.Players[seat].Hand.GroupBy(h=>h.Def?.CardId??-1)
            .ToDictionary(g=>g.Key,g=>g.Select(h=>Math.Max(0,state.EffectiveCost(h))).Order().ToArray());
        return prices.ContainsKey(-1)?null:new Bag(pp,prices);
    }

    // Only speak about hand options. This is NOT a claim of Pareto dominance:
    // one more card can cause a burn, lower cost can hinder a fusion, etc.
    private static int Richer(Bag a,Bag b)
    {
        if(a.Pp<b.Pp)return 0;
        int n=0;bool lower=false;
        foreach(var (face,other) in b.Prices)
        {
            if(!a.Prices.TryGetValue(face,out var own) || own.Length<other.Length)return 0;
            n+=other.Length;
            for(int i=0;i<other.Length;i++)
            {
                if(own[i]>other[i])return 0;
                lower|=own[i]<other[i];
            }
        }
        return a.Prices.Values.Sum(xs=>xs.Length)>n ? 2 : lower ? 1 : 0;
    }
    private readonly record struct Evidence(int Face,int MaxPrice,int HeldAtOrBelow);
    private static Evidence? Difference(Bag winner,Bag other)
    {
        // Match by a public *menu threshold*, not simulated instance ids or a
        // particular card. A discount and an additional card are both a +1 in
        // the number available at some price. Prefer the lowest such price.
        Evidence? best=null;
        foreach(var (face,fees) in winner.Prices)
        {
            var reference=other.Prices.GetValueOrDefault(face);
            for(int i=0;i<fees.Length;i++)
            {
                if (reference!=null && i<reference.Length && fees[i]>=reference[i]) continue;
                if(!best.HasValue || fees[i]<best.Value.MaxPrice)best=new(face,fees[i],i+1);
                break;
            }
        }
        return best;
    }
    private Dictionary<Key,int> _before;
    private Evidence? _proof;
    private Key? _subject;
    private int _checks, _held, _holdAt, _multi, _firstHoldTurn, _mature;
    private bool _inspected;
    internal bool NominateHold {get; private set;}
    private int ProbeUse(V9MatchWorld w,int turn)
    {
        if (!_proof.HasValue || _before==null) return -1;
        int seat=w.CurrentActor;
        var hand=w.State.Players[seat].Hand;
        if (!_inspected)
        {
            _inspected=true;
            var e=_proof.Value;
            int witnessed=0;
            Key? seen=null;
            foreach(var h in hand)
            {
                if(h.Def?.CardId!=e.Face)continue;
                int now=Math.Max(0,w.State.EffectiveCost(h));
                if(now>e.MaxPrice)continue;
                witnessed++;
                var key=Key.Of(h);
                // Validate the realized, actually visible object after all
                // prompts. Never transfer a sampled draw to the live game.
                if(!_before.TryGetValue(key,out int old) || old>e.MaxPrice)seen??=key;
            }
            if(witnessed>=e.HeldAtOrBelow && seen.HasValue)_subject=seen;
            _before.Clear();
        }
        if (!_subject.HasValue || !hand.Any(h=>Key.Of(h)==_subject.Value)) return -1;
        if (turn>=_turn+2)
        {
            _mature=1;
            return -1;  // no forced use; release belongs to the unmodified policy
        }
        int index=Find(w.CurrentLegal,_subject.Value);
        if (index<0 || w.CurrentLegal.Count<2)return -1;
        for(int j=0;j<w.CurrentLegal.Count;j++)
        {
            if(j==index)continue;
            var a=w.CurrentLegal[j];
            if(a.Subject!=null && Key.Of(a.Subject)==_subject.Value ||
               a.Target!=null && Key.Of(a.Target)==_subject.Value ||
               a.Materials!=null && a.Materials.Any(h=>Key.Of(h)==_subject.Value))
            { _multi++;return -1; }
        }
        _checks++;
        NominateHold=true;
        _holdAt=turn;
        return index;
    }
    private int Compare(V9MatchWorld w,int seed,Key[] a,Key[] b,out Evidence? proof)
    {
        proof=null;
        var x=Run(w,seed,a);
        if(x==null)return 0;
        var y=Run(w,seed,b);
        if(y==null)return 0;
        _paired++;
        int gain=Richer(x,y)-Richer(y,x);
        if(gain!=0)proof=gain>0?Difference(x,y):Difference(y,x);
        return gain;
    }
    private static IEnumerable<(Key[],Key[])> Variants(Key[] pool)
    {
        // Each 3-card set has three choices of pivot to move to the end.
        for(int i=0;i<pool.Length;i++)
        for(int j=i+1;j<pool.Length;j++)
        for(int k=j+1;k<pool.Length;k++)
        {
            var a=pool[i];var b=pool[j];var c=pool[k];
            yield return (new[]{a,b,c},new[]{b,c,a});
            yield return (new[]{b,a,c},new[]{a,c,b});
            yield return (new[]{c,a,b},new[]{a,b,c});
        }
        for(int i=0;i<pool.Length;i++)
        for(int j=i+1;j<pool.Length;j++)
            yield return (new[]{pool[i],pool[j]},new[]{pool[j],pool[i]});
    }
    public int Offer(V9MatchWorld w,V9Guide guide,bool delay=false)
    {
        NominateHold=false;
        if (_abandoned || w.MulliganCount!=2 || w.CurrentPrompt!=null ||
            w.CurrentLegal==null || w.Runner.ActivePlayer!=w.CurrentActor)return -1;
        int seat=w.CurrentActor, turn=w.State.PlayerTurnNumber(seat);
        if (_plan!=null)
        {
            if(_step>=_plan.Length)return delay?ProbeUse(w,turn):-1;
            int next=_turn==turn ? Find(w.CurrentLegal,_plan[_step]) : -1;
            if(next<0){_abandoned=true;return -1;}
            _offers++;return next;
        }
        if(_queries>=Cap)return -1;
        var legal=w.CurrentLegal;
        int pp=w.State.ReadCounter(seat,w.State.Schema.Counter("pp"))+w.State.Players[seat].BonusPp;
        var prices=legal.Where(Playable).GroupBy(a=>Key.Of(a.Subject)).Where(g=>g.Count()==1)
            .ToDictionary(g=>g.Key,g=>Math.Max(0,w.State.EffectiveCost(g.Single().Subject)));
        if(prices.Count<2)return -1;
        // Equivalence only for throttling proposals; never prunes any legal
        // decision. No function of private action history or future outcomes.
        int seed=guide.TacticalSeed(w,0);
        int menu=17;
        foreach(var p in prices)menu=unchecked(menu*31+p.Key.Face*17+p.Value);
        if(!_seen.Add((turn,pp,menu)))return -1;
        var pool=prices.Keys.ToArray();
        new Random(seed).Shuffle(pool);
        int trials=0;
        foreach(var (a,b) in Variants(pool))
        {
            if(a.Sum(x=>prices[x])>pp)continue;
            if(_queries>=Cap || trials>=8)break;
            _queries++;trials++;
            int gain=Compare(w,seed,a,b,out var witness);
            if(gain==0)continue;
            _candidates++;
            if(Compare(w,guide.TacticalSeed(w,1),a,b,out var shadow)!=gain)continue;
            if(delay)
            {
                if(!witness.HasValue || !witness.Equals(shadow))continue;
                _proof=witness;
                _before=w.State.Players[seat].Hand.ToDictionary(Key.Of,h=>Math.Max(0,w.State.EffectiveCost(h)));
            }
            _plan=gain>0?a:b;_turn=turn;_gain=Math.Abs(gain);
            int first=Find(legal,_plan[0]);
            if(first<0)throw new InvalidOperationException("Order root was not legal.");
            _offers++;return first;
        }
        return -1;
    }
    public void Applied(bool applied,int suggested,int actor)
    {
        if(NominateHold)
        {
            NominateHold=false;
            if (suggested<0)return; // the student already chose something else
            if (!applied || suggested==actor)throw new InvalidOperationException("invalid delay");
            if (_held==0)_firstHoldTurn=_holdAt;
            _held++;return;
        }
        if(suggested<0)return;
        if(_plan==null || !applied || _offers!=_step+1)
            throw new InvalidOperationException("Entered an unbound option.");
        _step++;_bound++;
        if(suggested!=actor)_changed++;
    }
    internal int ReleaseTurn=>_turn+2;
    internal bool WitnessStillPresent(V9MatchWorld w) =>
        _subject.HasValue && w.State.Players[w.CurrentActor].Hand.Any(h=>Key.Of(h)==_subject.Value);
    internal V9OrderProbe SplitHold()
    {
        if(!NominateHold || !_subject.HasValue || _held!=0 || _plan==null ||
            _step!=_plan.Length || !_inspected || _before?.Count!=0)
            throw new InvalidOperationException("Delay split did not start at the first intervention.");
        // This lane never proposes a new order. No mutable choices/sets shared.
        return new V9OrderProbe {
            _turn=_turn,_step=_step,_plan=_plan.ToArray(),_inspected=true,_holdAt=_holdAt,
            _proof=_proof,_subject=_subject,_before=new(),NominateHold=true
        };
    }
    public object Receipt()=>new { tried=_queries, comparable=_paired, productive=_candidates,
        chosen=_plan?.Length??0, at=_turn, kind=_gain, issued=_offers, applied=_bound,
        changed=_changed, abandoned=_abandoned, bound_product=_subject.HasValue, hold_menus=_checks,
        hold_changes=_held, blocked_multiple=_multi, first_hold=_firstHoldTurn, mature=_mature };
}
