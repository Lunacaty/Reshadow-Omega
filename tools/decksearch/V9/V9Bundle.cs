using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

/// Train-only factorial intervention. Propose two distinct *instances* of
/// expendable cards, then compare empty / A / B / A+B for this owner's turn.
/// No rank filtering based on the outcome of either single. The learner
/// never receives these flags, a deck label or a hypothetical card face.
internal sealed class V9Bundle
{
    internal sealed record Nomination(int Seat,int Turn,int A,int B,int CostA,int CostB,
                                        bool SameFace,bool Material,int Tag,V9Supply.Path Route);
    private sealed class Track
    {
        readonly RuntimeEntity _entity;
        readonly int _serial;
        readonly CardDef _original;
        private bool _ended;
        private int _when;
        private string _how="";
        public Track(RuntimeEntity entity)
        {
            _entity=entity;_serial=entity.EntrySerial;_original=entity.Def;
        }
        public bool Same(RuntimeEntity card)=>!_ended && ReferenceEquals(card,_entity)
            && card.EntrySerial==_serial && ReferenceEquals(card.Def,_original);
        public bool Visible(V9MatchWorld w,int seat)=>
            Same(_entity) && w.State.Players[seat].Hand.Contains(_entity);
        public void Check(V9MatchWorld w,int seat,int turn,int from,bool material)
        {
            if(_ended)return;
            if(from>=0 && w.State.EventLog.Skip(from).Any(e=>
                e.Kind==CoreEvent.OnPlay && e.Subject?.EntityId==_entity.EntityId))
            { _how="played";_ended=true;_when=turn; }
            else if(!Visible(w,seat))
            { _how=material?"material":"lost";_ended=true;_when=turn; }
        }
        public object Outcome()=>new { kind=_how,turn=_when };
    }
    internal static readonly int[] Primary={5,7,8,9};
    internal static readonly int[] Twin={4,6,2,3};

    // Both must be options to actually spend *now*. Never ask the kernel
    // whether an unrevealed future draw would complement a card.
    internal static Nomination Find(V9MatchWorld w,int[] order,int pick,V9Supply routes=null)
    {
        int seat=w.CurrentActor,now=w.State.PlayerTurnNumber(seat);
        if(now<1 || now>8 || w.CurrentPrompt!=null || w.MulliganCount!=2 ||
            w.Runner.ActivePlayer!=seat || w.ActionCount<2)return null;
        if(order.Length!=w.ActionCount || order[0]!=pick)
            throw new InvalidDataException("Unaligned bundle origin");
        var hand=w.State.Players[seat].Hand;
        var chosen=w.CurrentLegal[pick];
        bool mats=chosen.Materials is { Count:>0 };
        RuntimeEntity a=mats?hand.FirstOrDefault(h=>chosen.Materials.Contains(h)):
                        chosen.Kind==PlayerActionKind.PlayCard ? chosen.Subject:null;
        if(a?.Def==null || !hand.Contains(a))return null;
        var rivals=new List<RuntimeEntity>();
        void Add(RuntimeEntity b)
        {
            if (b?.Def!=null && !ReferenceEquals(a,b) && hand.Contains(b) && !rivals.Contains(b))
                rivals.Add(b);
        }
        foreach(int j in order)
        {
            var act=w.CurrentLegal[j];
            if(act.Kind==PlayerActionKind.PlayCard)Add(act.Subject);
            if(act.Materials!=null)foreach(var h in act.Materials)Add(h);
        }
        if(rivals.Count==0)return null;
        // Preserve both copies rather than collapsing a card ID. Equal
        // printed faces can have different prices, grants and slot effects.
        V9Supply.Path witness=null;
        RuntimeEntity b;
        if(routes!=null)
        {
            (b,witness)=routes.Find(w,a,rivals);
            if(b==null)return null;
        }
        else b=rivals.FirstOrDefault(x=>x.Def.CardId==a.Def.CardId)??rivals[0];
        int price=w.State.EffectiveCost(a);
        bool same=b.Def.CardId==a.Def.CardId;
        int tag=same?0:mats?1:price<=0?2:price<a.Def.BaseCost?3:4;
        if(routes==null && tag==4 && now<4)return null;
        bool avoid=order.Any(j=>{
            var m=w.CurrentLegal[j];
            return m.Subject!=a && m.Subject!=b && m.Materials?.Contains(a)!=true && m.Materials?.Contains(b)!=true;
        });
        if(!avoid)return null;
        return new Nomination(seat,now,hand.ToList().IndexOf(a),hand.ToList().IndexOf(b),
                              price,w.State.EffectiveCost(b),same,mats,tag,witness);
    }

    private readonly Nomination _n;
    private readonly Track _a,_b;
    private readonly int _mask;
    private int _edits,_blocked,_cross=-1,_received=-1,_attempts,_forced;
    private float _gap;
    private int _proofCalls,_proofChanges;
    internal void Consulted(int n)=>_proofCalls+=n;
    internal void Assisted()=>_proofChanges++;

    internal V9Bundle(V9MatchWorld w,Nomination n,int mask)
    {
        var h=w.State.Players[n.Seat].Hand;
        if((uint)mask>=4 || n.A==n.B || w.CurrentActor!=n.Seat || w.State.PlayerTurnNumber(n.Seat)!=n.Turn
            || w.State.EffectiveCost(h[n.A])!=n.CostA || w.State.EffectiveCost(h[n.B])!=n.CostB
            || (h[n.A].Def.CardId==h[n.B].Def.CardId)!=n.SameFace)
            throw new InvalidDataException("unbound resource pair");
        _a=new Track(h[n.A]);_b=new Track(h[n.B]);_mask=mask;_n=n;
    }

    public bool Open(V9MatchWorld w)=>_mask!=0 && _cross<0 && w.Runner.ActivePlayer==_n.Seat
        && w.State.PlayerTurnNumber(_n.Seat)==_n.Turn;
    private int Bits(V9MatchWorld w)=> (_a.Visible(w,_n.Seat)?1:0) | (_b.Visible(w,_n.Seat)?2:0);
    public void Boundary(V9MatchWorld w)
    {
        int t=w.State.PlayerTurnNumber(_n.Seat);
        if(_cross<0 && (w.Runner.ActivePlayer!=_n.Seat || t>_n.Turn))_cross=Bits(w);
        if(_received<0 && t>_n.Turn && w.Runner.ActivePlayer==_n.Seat && w.CurrentActor==_n.Seat &&
            w.CurrentObs!=null && !w.Stopped)_received=Bits(w);
    }

    public int Choose(V9MatchWorld w,int[] order,int ordinary,float[] values)
    {
        if(w.CurrentActor!=_n.Seat || w.CurrentPrompt!=null || order[0]!=ordinary ||
            order.Length!=w.ActionCount || values.Length!=order.Length ||
            values.Any(x=>!float.IsFinite(x)) ||
            !order.SequenceEqual(Enumerable.Range(0,order.Length).OrderByDescending(j=>values[j])))
            throw new InvalidDataException("inconsistent factorial rank");
        if(!Open(w))return ordinary;
        int Touch(int j)
        {
            var act=w.CurrentLegal[j];
            bool Match(Track tr)=>tr.Same(act.Subject) || act.Materials?.Any(tr.Same)==true;
            return (Match(_a)?1:0)|(Match(_b)?2:0);
        }
        int spent=Touch(ordinary)&_mask;
        if(spent==0)return ordinary;
        _attempts++;
        int rank=Array.FindIndex(order,j=>(Touch(j)&_mask)==0);
        if(rank<0){_forced++;return ordinary;}
        int next=order[rank];
        _edits++;_blocked|=spent;_gap+=values[ordinary]-values[next];
        return next;
    }
    public bool Apply(V9MatchWorld w,int action)
    {
        Boundary(w);
        int turn=w.State.PlayerTurnNumber(_n.Seat);
        bool own=w.CurrentActor==_n.Seat;
        int from=own?w.State.EventLog.Count:-1;
        var mat=own && w.CurrentPrompt==null?w.CurrentLegal[action].Materials:null;
        bool ma=mat?.Any(_a.Same)==true,mb=mat?.Any(_b.Same)==true;
        if(!w.Apply(action))return false;
        _a.Check(w,_n.Seat,turn,from,ma);_b.Check(w,_n.Seat,turn,from,mb);
        // Reading CurrentObs after Apply would confuse the previous seat
        // with the new one. Only the boundary is observable at this point.
        if(_cross<0 && (w.Runner.ActivePlayer!=_n.Seat || w.State.PlayerTurnNumber(_n.Seat)>_n.Turn))_cross=Bits(w);
        return true;
    }
    public object Receipt(int pid,int role)=>new { parent=pid,role,mask=_mask,started=_n.Turn,tag=_n.Tag,
        prices=new[]{_n.CostA,_n.CostB},same=_n.SameFace,material=_n.Material,attempts=_attempts,
        blocked=_blocked,changed=_edits,forced=_forced,gap=_gap,cross=_cross,received=_received,
        a=_a.Outcome(),b=_b.Outcome(),path=_n.Route,queries=_proofCalls,helped=_proofChanges };
}
