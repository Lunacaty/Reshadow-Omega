using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// A conditional resource certificate, NOT a solved battle. No index into a
// roster, no privileged draw, no learned value or terminal reward is consumed.
// The graph is used backwards: face damage -> scaling expression -> writers
// -> useful reserves -> guarded producers of reserves. A card ID is only a
// foreign key. An unsupported expression contributes no certificate.
internal sealed class V9Debt
{
    internal sealed record Face(int Id,int Cost,int Size,int Strike,int Makes,int At,bool Recycle);
    internal sealed class Atlas
    {
        internal readonly Dictionary<int,Face> Faces=new();
        internal readonly HashSet<int> EngageReturns=new();
        internal int Terminals=>Faces.Values.Count(f=>f.Strike>=0);
        internal int Pumps=>Faces.Values.Count(f=>f.Makes>0);
        public Atlas(V9RuleGraph graph)
        {
            foreach(var active in graph.Operators.Where(x=>x.ActionKind==PlayerActionKind.EngageAmulet &&
                    x.CardId>0 && !x.IsAlternateForm && x.GrantTemplate==null))
            foreach(var ab in active.ExpandedAbilities)
            {
                if(ab.Trigger?.Event!=CoreEvent.OnEngage ||
                   ab.Condition is not (null or ConstBoolExpr {Value:true}))continue;
                string bound=null;
                foreach(var node in ab.Body)
                {
                    if(node.If is not (null or ConstBoolExpr {Value:true}))continue;
                    if(node is SelectTargetNode pick && pick.Target?.Owner==ZoneScope.Self && pick.Target.Zone==ZoneRef.Board)
                        bound=pick.OutSlot;
                    if(node is MoveZoneNode mv && mv.ToZone==ZoneRef.Hand && bound!=null && mv.Target?.Slot==bound)
                        EngageReturns.Add(active.CardId);
                }
            }
            var plays=graph.Operators.Where(x=>!x.IsCoreEngineRule && x.GrantTemplate==null &&
                !x.IsAlternateForm && x.ActionKind==PlayerActionKind.PlayCard && x.CardId>0 &&
                x.Edges.Any(e=>e.FieldPath=="self.combo+1" && e.ValueExpr is{Op:NumOp.Const,Value:1}))
                .GroupBy(o=>o.CardId).ToDictionary(g=>g.Key,g=>g.First());
            bool Counter(NumExpr n)=>n?.Op==NumOp.Counter && n.Counter.Name=="combo" &&
                (n.Of==null || n.Of.SourceKind!=TargetSourceKind.Slot && n.Of.Owner==ZoneScope.Self);
            int Need(BoolExpr v)=>v is CompareExpr c && Counter(c.Left) && c.Right is {Op:NumOp.Const} amount &&
                c.Op is CompareOp.Ge or CompareOp.Gt ? amount.Value+(c.Op==CompareOp.Gt?1:0):-1;
            foreach(var (key,op)in plays)
            {
                int strike=-1,makes=0,at=0;
                bool recycle=false;
                bool storm=op.Edges.Any(e=>e.FieldPath=="self.storm_ready") &&
                    op.TerminalModes.Contains(V9TerminalMode.EnemyLeaderZero);
                foreach(var ab in op.ExpandedAbilities)
                {
                    if(ab.Trigger?.Event!=CoreEvent.OnPlay || ab.Condition is not (null or ConstBoolExpr {Value:true}) || ab.Costs is { Count:>0 })continue;
                    string slot=null;
                    foreach(var node in ab.Body)
                    {
                        if(node.If is not (null or ConstBoolExpr {Value:true}))continue;
                        if(storm && node is ModifyStatsNode m && m.Op==StatModOp.Add &&
                           m.Target?.Slot==TargetSpec.SlotSelf && Counter(m.Attack))
                            strike=op.BaseAttack;
                        if(node is SelectTargetNode pick && pick.Target?.Owner==ZoneScope.Self &&
                           pick.Target.Zone==ZoneRef.Board)slot=pick.OutSlot;
                        if(node is MoveZoneNode mv && mv.ToZone==ZoneRef.Hand && slot!=null && mv.Target?.Slot==slot)
                            recycle=true;
                        void Spawn(EffectNode e,int cost)
                        {
                            if(e is not SpawnCardNode p || p.ToOwner!=ZoneScope.Self || p.ToZone!=ZoneRef.Hand ||
                               cost<=0 || !plays.TryGetValue(p.CardId,out var gift) || gift.BaseCost!=0 ||
                               p.Count is not {Op:NumOp.Const,Value:>0})return;
                            if(at==0 || at==cost){makes+=p.Count.Value;at=cost;}
                        }
                        if(node is ConditionalNode guard)
                            foreach(var born in guard.Then)if(born.If is null or ConstBoolExpr {Value:true})Spawn(born,Need(guard.Condition));
                    }
                }
                if(!op.InnateKeywords.Contains("cannot_be_played"))
                    Faces[key]=new Face(key,op.BaseCost,op.CardKind==CardKind.Spell?0:1,strike,makes,at,recycle);
            }
        }
        internal sealed record Unit(Face F,int Price,int Pos,bool Hypothetical=false);
        internal sealed record Quote(int Damage,int UsedPp,int UsedSlots,int Steps,int Strikes,
                                      bool Loop,bool Missing,int Resources,int First,int Final);
        internal sealed record Offer(int Seat,int Turn,int Pick,int Alt,string Kind,Quote Keep,Quote Spend,
                                     int Ready,int Needed,int Remain,int Counter,int Room,int Price,int Legal);
        // Enumerate mutually exclusive allocations: one copy cannot be both a
        // spell counted as fuel and the return spell that reuses the attacker.
        // The forecast charges for the full second play, resets the per-turn
        // counter and conserves board slots even on return. No draw is assumed.
        internal static Quote Capacity(List<Unit> hand,int pp,int room,int start,Face future)
        {
            var pool=hand.Where(x=>x.F.Strike>=0).ToList();
            if(pool.Count==0 && future!=null)pool.Add(new Unit(future,future.Cost,-1,true));
            Quote best=new(0,0,0,0,0,false,false,0,-1,-1);
            foreach(var a in pool)
            {
                void Plan(Unit b,Unit ret)
                {
                    int cost=a.Price+(b?.Price??0)+(ret==null?0:ret.Price+a.F.Cost);
                    int slots=a.F.Size+(b?.F.Size??0)+(ret?.F.Size??0);
                    if(cost>pp || slots>room)return;
                    var fills=hand.Where(x=>x!=a && x!=b && x!=ret && x.Price<=pp-cost).ToList();
                    // Minimum total PP for k actions under BOTH independent
                    // capacities. Merge the sorted zero-slot and one-slot lists.
                    fills.Sort((x,y)=>x.Price!=y.Price?x.Price.CompareTo(y.Price):x.Pos.CompareTo(y.Pos));
                    int k=0,mask=0,first=a.Pos;
                    foreach(var x in fills)
                    {
                        if(x.Price+cost>pp || x.F.Size+slots>room)continue;
                        if(k++==0)first=x.Pos;
                        mask|=1<<x.Pos;cost+=x.Price;slots+=x.F.Size;
                    }
                    int firstStrike=start+k+1;
                    int damage=a.F.Strike+firstStrike+(b==null?0:b.F.Strike+firstStrike+1)
                        +(ret==null?0:a.F.Strike+firstStrike+2);
                    if(damage<best.Damage || damage==best.Damage && cost>=best.UsedPp)return;
                    if(a.Pos>=0)mask|=1<<a.Pos;
                    if(b!=null)mask|=1<<b.Pos;
                    if(ret!=null)mask|=1<<ret.Pos;
                    best=new Quote(damage,cost,slots,k,ret!=null || b!=null?2:1,
                                   ret!=null,a.Hypothetical,mask,first,a.Pos);
                }
                Plan(null,null);
                foreach(var b in pool)if(b!=a)Plan(b,null);
                foreach(var r in hand)if(r!=a && r.F.Recycle)Plan(null,r);
            }
            return best;
        }
        internal bool CostContract()
        {
            var x=new Face(0,2,1,0,0,0,false);
            var y=new Face(1,0,0,-1,0,0,false);
            var z=new Face(2,1,0,-1,0,0,true);
            var toy=new List<Unit>{new(x,2,0),new(y,0,1),new(y,0,2),new(z,1,3)};
            // A,B,+3,+bounce,+5 costs 5, free slots 1. Distinct physical
            // copies remain separate. No phantom use on an empty board.
            return Capacity(toy,5,1,0,null) is {Damage:8,Loop:true,Steps:2,UsedPp:5,UsedSlots:1}
                && Capacity(toy,4,1,0,null).Damage<8 && Capacity(toy,9,0,0,null).Damage==0
                && Capacity(toy.Skip(1).ToList(),5,1,0,x) is {Damage:8,Missing:true}
                && Capacity(toy.Where(t=>t.Pos!=1).ToList(),5,1,0,null).Damage==6;
        }
        internal Offer Examine(V9MatchWorld w,int[] rank)
        {
            int us=w.CurrentActor;
            if(w.MulliganCount!=2 || w.CurrentPrompt!=null || w.Runner.ActivePlayer!=us ||
               rank.Length<2 || rank.Length!=w.ActionCount)return null;
            var st=w.State;
            var me=st.Players[us];var op=st.Players[1-us];
            int t=st.PlayerTurnNumber(us),pick=rank[0];
            var ordinary=w.CurrentLegal[pick];
            if(op.Leader==null || me.Leader==null || me.Hand.Count is 0 or >12)return null;
            var stock=new List<Unit>();
            for(int i=0;i<me.Hand.Count;i++)
            {
                var card=me.Hand[i];
                if(card.Def!=null && Faces.TryGetValue(card.Def.CardId,out var f))
                    stock.Add(new Unit(f,Math.Max(0,st.EffectiveCost(card)),i));
            }
            bool real=stock.Any(x=>x.F.Strike>=0);
            if(!real && !stock.Any(x=>x.F.Makes>0 || x.Price==0))return null;
            Face provision=null;
            if(!real)
            {
                // Only account for the possibility of one later draw from
                // our public ledger. It never schedules an immediate strike.
                foreach(var z in w.OwnVisibleLedger())
                    if(z.Known && z.Remaining>0 && Faces.TryGetValue(z.Card,out var v) &&
                       v.Strike>=0 && (provision==null || v.Cost<provision.Cost))provision=v;
                if(provision==null)return null;
            }
            int goal=op.Leader.Life;
            int cash=st.ReadCounter(us,st.Schema.Counter("pp"))+me.BonusPp;
            int cap=Math.Min(st.Rules.MaxPpCap,st.ReadCounter(us,st.Schema.Counter("max_pp"))+2);
            int combo=st.ReadCounter(us,st.Schema.Counter("combo")),room=st.Rules.MaxBoardSize-me.Board.Count;
            int free=st.Rules.MaxHandSize-me.Hand.Count;
            int Play(int i)=>Array.FindIndex(rank,j=>w.CurrentLegal[j].Kind==PlayerActionKind.PlayCard &&
                    ReferenceEquals(w.CurrentLegal[j].Subject,me.Hand[i]));
            int Mask(int j)
            {
                var a=w.CurrentLegal[j];
                int used=0;
                foreach(var x in stock)if((a.Kind==PlayerActionKind.PlayCard && a.Subject==me.Hand[x.Pos])||
                        a.Materials?.Contains(me.Hand[x.Pos])==true)used|=1<<x.Pos;
                return used;
            }
            // Never infer that a visible blocker, attack restriction or life
            // total will be unchanged two turns from now. Forecast is a
            // resource comparison, not a lethal announcement.
            bool road=op.Board.Any(v=>st.HasEffectiveKeyword(v,st.Schema.Keyword("ward"))) ||
                      st.HasEffectiveKeyword(op.Leader,st.Schema.Keyword("barrier")) ||
                      st.HasEffectiveKeyword(op.Leader,st.Schema.Keyword("immune_damage"));
            long danger=op.Board.Sum(h=>(long)Math.Max(0,h.Attack));
            int threat=(int)Math.Min(10000,danger);
            int origMask=Mask(pick);
            var actor=stock.FirstOrDefault(x=>((1<<x.Pos)&origMask)!=0);
            Offer Ticket(int alt,string why,Quote a,Quote b,int need=0,int got=0)=>alt==pick?null:
                new Offer(us,t,pick,alt,why,a,b,got,need,goal,combo,room,actor?.Price??-1,rank.Length);
            // Real current cash-out. Recompute after every legal move; any
            // pending choice still belongs to the student. If a real face hit
            // is available first, don't leave damage on the board.
            if(real && !road)
            {
                var now=Capacity(stock,cash,room,combo,null);
                if(now.Damage>=goal && now.First>=0)
                {
                    if(rank.Any(j=>w.CurrentLegal[j].Kind==PlayerActionKind.Attack &&
                       (w.CurrentLegal[j].Target==null || w.CurrentLegal[j].Target.Zone==ZoneRef.Leader)))return null;
                    int at=Play(now.First);
                    if(at>=0)return Ticket(rank[at],"cash",now,now,goal,now.Damage);
                }
            }
            if(threat>=me.Leader.Life || free<=0 || room<=0 || ordinary.Kind is PlayerActionKind.Attack
                or PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve or PlayerActionKind.UseExtraPp)
                return null;
            var keep=Capacity(stock,cap,room,0,provision);
            var spent=stock.Where(x=>((1<<x.Pos)&Mask(pick))==0).ToList();
            var spend=Capacity(spent,cap,room,0,provision);
            // Back-chain through the cost of actually unlocking a guarded
            // reserve this turn. The desired guard includes its own play.
            // Enumerate subsets and prefer non-rare fillers; an existing
            // zero-cost unit may not be spent just to receive an equal copy.
            int next=-1,saved=-1,required=0;
            foreach(var p in stock)
            {
                if(p.F.Makes<=0 || p.F.At<1 || p.Price>cash || p.F.Size>room)continue;
                int pos=Play(p.Pos);
                if(pos<0)continue;
                int k=Math.Max(0,p.F.At-combo-1);
                var usable=stock.Where(x=>x!=p && x.F.Strike<0 && !x.F.Recycle && x.F.Makes==0
                                      && x.Price>0 && Play(x.Pos)>=0).ToArray();
                if(usable.Length<k || free+k<p.F.Makes)continue;
                int best=int.MaxValue,want=-1;
                for(int m=0;m<(1<<usable.Length);m++)
                {
                    if(System.Numerics.BitOperations.PopCount((uint)m)!=k)continue;
                    int bill=p.Price,space=p.F.Size,first=k==0?pos:int.MaxValue;
                    for(int n=0;n<usable.Length;n++)if((m&(1<<n))!=0)
                    {
                        var x=usable[n];bill+=x.Price;space+=x.F.Size;first=Math.Min(first,Play(x.Pos));
                    }
                    if(bill>cash || space>room || first>=best)continue;
                    best=first;want=rank[first];
                }
                if(want<0 || p.F.Makes<=saved)continue;
                next=want;saved=p.F.Makes;required=p.F.At;
            }
            if(next>=0)return Ticket(next,"unlock",keep,spend,required,combo+1);
            if(actor==null || actor.F.Makes>0 && combo+1>=actor.F.At)return null;
            bool gate=actor.F.Makes>0 && combo+1<actor.F.At && free>1;
            bool enough=keep.Damage>=goal && spend.Damage<goal && !keep.Missing;
            bool fragile=(actor.Price==0 || actor.F.Recycle && keep.Loop ||
                          actor.F.Strike>=0 && keep.Strikes>1) && keep.Damage>spend.Damage;
            if(!gate && !enough && !fragile)return null;
            if(!gate && keep.Damage<=1)return null;
            foreach(int j in rank.Skip(1))
            {
                if((Mask(j)&(1<<actor.Pos))!=0)continue;
                var after=stock.Where(x=>((1<<x.Pos)&Mask(j))==0).ToList();
                var alt=Capacity(after,cap,room,0,provision);
                if(alt.Damage<keep.Damage || (!keep.Missing && alt.Missing))continue;
                if(w.CurrentLegal[j].Kind==PlayerActionKind.EndTurn &&
                   (threat*2>=me.Leader.Life || cash>=Math.Max(2,cap-2)))continue;
                return Ticket(j,gate?"defer_guard":enough?"keep_finish":"reserve",alt,spend,
                               gate?actor.F.At:goal,gate?combo+1:alt.Damage);
            }
            return null;
        }
    }
    private readonly Atlas _atlas;
    private readonly Atlas.Offer _o;
    private readonly int _policy;
    private readonly List<Atlas.Offer> _exceptions=new();
    private readonly Dictionary<RuntimeEntity,(int Turn,int Serial)> _free=new();
    private int _edits,_held,_used,_strikes,_face,_power,_big,_bigTurn,_turn,_open,_max,_spentAt;
    private int _chains,_freeGained,_multi,_activated;
    private bool _cashed;
    private readonly V9Settlement _settle;
    internal bool PendingTarget=>_settle?.NeedsChoice==true;
    internal V9Debt(Atlas atlas,Atlas.Offer o,int policy,bool settle=false)
    { _atlas=atlas;_o=o;_policy=policy;if(settle)_settle=new V9Settlement(atlas,policy); }
    internal int Choose(V9MatchWorld w,int[] ranks,int natural,bool first)
    {
        if(!first && !Continue)return natural;
        var d=first?_o:_atlas.Examine(w,ranks);
        if(!first && _settle!=null)
        {
            int at=_settle.Maybe(w,d?.Alt??natural,out string why);
            if(at>=0)
            {
                if(at==natural)return natural;
                d=new Atlas.Offer(_o.Seat,w.State.PlayerTurnNumber(_o.Seat),natural,at,why,null,null,
                     0,0,w.State.Players[1-_o.Seat].Leader.Life,0,0,-1,ranks.Length);
            }
        }
        if(d==null)return natural;
        int chosen=_policy switch{0=>natural,1 when _settle==null=>ranks[1],_=>d.Alt};
        if(d.Pick!=natural || d.Turn!=w.State.PlayerTurnNumber(_o.Seat) || d.Seat!=w.CurrentActor ||
           d.Legal!=ranks.Length || (uint)chosen>=d.Legal)throw new InvalidDataException("stale debt offer");
        if(chosen!=natural)
        {
            if(_policy!=1 || _settle!=null)_exceptions.Add(d);
            _edits++;
        }
        return chosen;
    }
    internal bool Continue=>_settle!=null?_policy!=0:_policy==3;
    internal bool Apply(V9MatchWorld w,int move)
    {
        int us=_o.Seat;
        if(w.CurrentActor!=us || w.CurrentPrompt!=null || w.Runner.ActivePlayer!=us)return w.Apply(move);
        var st=w.State;var me=st.Players[us];
        int turn=st.PlayerTurnNumber(us);
        var a=w.CurrentLegal[move];
        bool ramp(RuntimeEntity h)=>h?.Def!=null && _atlas.Faces.TryGetValue(h.Def.CardId,out var f) && f.Strike>=0;
        bool noCost(RuntimeEntity h)=>h.Def!=null&&!ramp(h)&&st.EffectiveCost(h)==0;
        if(turn!=_turn)
        {
            _turn=turn;_open=st.Players[1-us].Leader.Life;_face=0;_activated=0;_cashed=false;
        }
        foreach(var h in _free.Keys.ToArray())if(!me.Hand.Contains(h) || h.EntrySerial!=_free[h].Serial || !noCost(h))_free.Remove(h);
        foreach(var h in me.Hand)if(noCost(h))_free.TryAdd(h,(turn,h.EntrySerial));
        int reserved=_free.Values.Count(x=>x.Turn<turn);
        _held=Math.Max(_held,reserved);_max=Math.Max(_max,_free.Count);
        var e=a.Subject;
        int known=_free.Count,prev=st.Players[1-us].Leader.Life;
        bool play=a.Kind==PlayerActionKind.PlayCard;
        bool later=play && e!=null && _free.TryGetValue(e,out var tag) && tag.Turn<turn;
        bool payoff=play && ramp(e);
        bool face=a.Kind==PlayerActionKind.Attack && ramp(e) && (a.Target==null || a.Target.Zone==ZoneRef.Leader);
        bool unlock=play && e?.Def!=null && _atlas.Faces.TryGetValue(e.Def.CardId,out var f) && f.Makes>0;
        if(!w.Apply(move))return false;
        if(later){_used++;_spentAt=turn;}
        if(unlock)_freeGained+=Math.Max(0,me.Hand.Count(noCost)-known);
        if(payoff)_strikes++;
        if(face)
        {
            _activated++;
            _multi=Math.Max(_multi,_activated);
            int paid=Math.Max(0,prev-st.Players[1-us].Leader.Life);
            _face+=paid;_power=Math.Max(_power,_face);
            if(paid>0 && _spentAt==turn && !_cashed){_chains++;_cashed=true;}
        }
        if(_open-st.Players[1-us].Leader.Life>_big)
        { _big=_open-st.Players[1-us].Leader.Life;_bigTurn=turn; }
        return true;
    }
    internal object Receipt(int p,int r)=>new { parent=p,role=r,policy=_policy,root=_o,edits=_edits,
        steps=_exceptions,ever=_max,held=_held,used=_used,generated=_freeGained,played=_strikes,
        connected=_chains,hits=_multi,power=_power,damage=_big,peak=_bigTurn,settlement=_settle?.Report() };
}
