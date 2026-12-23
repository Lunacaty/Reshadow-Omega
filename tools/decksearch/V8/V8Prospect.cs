using System.Security.Cryptography;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// One prospective choice per natural opening. Arms 0 and 1 NEVER alter
// their hidden zones. Every subsequent PAIR sees the same independently
// sampled public belief and random stream; each side is then played out by
// the live frozen neural policy. Only actual arms may teach a real outcome.
internal sealed class V8Prospect
{
    private readonly int _seat,_arm,_opening;
    private readonly (CardDef Card,double ExpectedCopies)[] _prior;
    private readonly int _salt;
    private int _eligible;
    private object _record;
    internal bool Simulated => _arm>=2;
    internal object Record => _record;
    internal V8Prospect(int id,int branches,int seat,(CardDef Card,double ExpectedCopies)[] prior,int salt)
    {
        _arm=id%branches;_opening=id/branches;_seat=seat;_prior=prior;_salt=salt;
    }
    internal int Available(V8Wave.Lane lane)
    {
        if(_record!=null || lane.Actor!=_seat || lane.P!=null ||
           lane.Runner.ActivePlayer!=_seat || lane.Actions.Count<2)return 0;
        return ++_eligible;
    }
    internal int Choose(V8Wave.Lane lane,int reference,int proposal)
    {
        if(proposal==-1)return reference;
        if(_record!=null || lane.Actor!=_seat || lane.P!=null ||
           lane.Runner.ActivePlayer!=_seat || (uint)reference>=lane.Actions.Count ||
           (uint)proposal>=lane.Actions.Count || reference==proposal)
            throw new InvalidOperationException("Invalid prospective request");
        int pick=_arm%2==0?reference:proposal;
        string Key(PlayerAction x)=>V8PlanExecutor.FormatActionKey(x);
        // This commitment is only for an offline sibling-alignment check.
        // Card IDs, seeds and world indices never leave in the policy pipe.
        byte[] visible=System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(
            new {view=lane.View,actions=lane.Legal.Select(Key).ToArray()},
            V8SampleSerializer.JsonlOptions);
        _record=new{step=lane.Main,choices=lane.Choices,eligible=_eligible,
            turn=lane.Runner.State.PlayerTurnNumber(_seat),reference,proposal,
            commitment=Convert.ToHexString(SHA256.HashData(visible))[..24]};
        if(!Simulated)return pick;
        int world=(_arm-2)/2;
        int key=V8Seeds.Mix(_salt,_opening,world+391);
        var original=lane.Runner;
        var fork=Project(original,_seat,_prior,key);
        string required=Key(lane.Legal[pick]);
        lane.Runner=fork;
        if(!lane.Ready() || lane.Actor!=_seat || lane.P!=null)
        {lane.Reason=9;return -1;}
        if((uint)pick<lane.Legal.Count && Key(lane.Legal[pick])==required)return pick;
        int remap=lane.Legal.FindIndex(a=>Key(a)==required);
        if(remap<0)lane.Reason=9;
        return remap;
    }

    internal static MatchRunner Project(MatchRunner original,int seat,
        (CardDef Card,double ExpectedCopies)[] population,int key)
    {
        var belief=Sample(original,seat,population,key);
        return MatchRunner.AttachPlaying(belief.CloneFastExact(V8Seeds.Mix(key,479)),original);
    }

    internal static BattleState Sample(MatchRunner original,int seat,
        (CardDef Card,double ExpectedCopies)[] population,int key)
    {
        var clan=original.State.Players[1-seat].Leader?.Def?.Clan.Name;
        var prior=population.Where(p=>string.IsNullOrEmpty(clan) || !p.Card.Clan.IsValid ||
            p.Card.Clan.Name=="中立" || p.Card.Clan.Name==clan).ToArray();
        var belief=original.State.CloneDeterminized(seat,key,prior);
        // Canonicalize before the independent draw; physical order is not
        // available as a planning feature even indirectly via a fixed seed.
        var deck=belief.Players[seat].Deck;
        var order=deck.OrderBy(c=>c.Def.CardId).ThenBy(c=>c.EntityId).ToArray();
        new Random(V8Seeds.Mix(key,193)).Shuffle(order);
        for(int k=0;k<order.Length;k++)deck[k]=order[k];
        return belief;
    }
}

