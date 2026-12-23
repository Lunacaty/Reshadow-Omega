using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Serialization;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// Stage 1 comes from the Neon DSL extractor. Stage 2 operates on authentic
// public ledgers and the concrete instance, never the minimum price by id.
internal sealed class V9AtlasProfiles
{
    public sealed record Axis([property:JsonPropertyName("Axis")]string AxisId,int[] Pay,int[] Open,int[] Reuse,int[] Rare)
    {
        public bool Has(int id)=>Pay.Contains(id)||Open.Contains(id)||Reuse.Contains(id);
    }
    public sealed record Face(int Kind,int Cost,int Multi,int[] Match,int[] Gift,int Draw,bool Bounce,bool Ramp,
        int Delay,bool Discount,int Clear,int Team,int Burn,int Dash,bool Ward,int Heal);
    public sealed record Source(int Schema,Dictionary<string,Axis[]> Decks,Dictionary<int,Face> Faces);
    private readonly Source _data;
    public V9AtlasProfiles(string file)
    {
        _data=JsonSerializer.Deserialize<Source>(File.ReadAllBytes(file));
        if(_data==null || _data.Schema!=1 || _data.Decks?.Count!=14 || _data.Faces==null ||
           _data.Decks.Values.Any(v=>v.Length<1 || v.Any(a=>string.IsNullOrWhiteSpace(a.AxisId) ||
             a.Open.Concat(a.Pay).Concat(a.Reuse).Any(i=>!_data.Faces.ContainsKey(i)))))
            throw new InvalidDataException("invalid stage-1 metadata");
    }
    public object Receipt()=>new{faces=_data.Faces.Count,axes=_data.Decks.Values.SelectMany(x=>x).GroupBy(x=>x.AxisId)
        .ToDictionary(p=>p.Key,p=>p.Count())};
    public Axis[] Opening(V9MatchWorld w)
    {
        var ledger=w.OwnVisibleLedger().Where(z=>z.Start>0).OrderBy(x=>x.Card);
        var key=string.Join(";",ledger.Select(x=>x.Card+":"+x.Start));
        if(!_data.Decks.TryGetValue(key,out var a))throw new InvalidDataException("unknown PUBLIC list");
        return a;
    }
    public Face Lookup(int card)=>_data.Faces.GetValueOrDefault(card);
    private static int Id(RuntimeEntity x)=>x?.Def?.CardId??-1;
    internal const string Combo="COMBO_SCALING_OTK",Forge="FUSE_SYNTHESIS_AND_COPY_ENGINE",
      Refresh="SPELLBOOST_CHEAT_AND_DECK_REPLACE",Token="HAND_TOKEN_BANK_SYNERGY",
      Burst="MULTI_ATTACK_STORM_FINISHER",Ramp="PP_RAMP_TO_HIGH_COST_BURST",
      Count="COUNTDOWN_AMULET_SYNC_BURST",Swarm="SWARM_BOARD_TEMPO",Hold="CONTROL_CLEAR_HEAL_GRIND",
      Hit="DIRECT_BURN_AND_STORM_PRESSURE",Pool="LATE_DECK_REPLACE_WINCON";

    public (int pick,string motive) OpeningChoice(V9MatchWorld w,int raw,Axis[] axes,Dictionary<int,float> trials,bool withAxis)
    {
        int us=w.CurrentActor;
        var cards=w.State.Players[us].Hand.ToArray();
        var menu=w.CurrentPromptMenu.Choices;
        bool tested=trials.Count==menu.Count;
        if(!withAxis)return tested?(trials.OrderByDescending(x=>x.Value).ThenByDescending(x=>x.Key==raw).First().Key,"mull-probe"):(raw,"no-evidence");
        var priority=axes.Where(x=>x.AxisId is Combo or Forge or Refresh or Token or Burst or Ramp or Count).ToArray();
        // Use the highest-overlap archetype as a hypothesis only. No draw
        // order, real reshuffle, opponent list or hidden holding is consulted.
        var focus=priority.OrderByDescending(a=>cards.Count(h=>a.Has(Id(h)))).FirstOrDefault(a=>cards.Any(h=>a.Has(Id(h))));
        var keep=new HashSet<int>();
        foreach(var h in cards.OrderBy(x=>x.Cost))
        {
            int id=Id(h);var face=Lookup(id);
            bool engine=focus!=null && (focus.Open.Contains(id)||focus.Reuse.Contains(id));
            if((h.Cost<=2 || engine && h.Cost<=3 || face?.Discount==true && focus?.AxisId==Refresh && keep.Count<3)
               && !cards.Any(x=>keep.Contains(x.EntityId)&&Id(x)==id))keep.Add(h.EntityId);
        }
        var pool=Enumerable.Range(0,menu.Count).Where(i=>!tested || trials[i]>=trials.Values.Max()-.04f);
        int priorityCost(int i)=>cards.Count(h=>menu[i].Contains(h.EntityId)==keep.Contains(h.EntityId));
        int answer=pool.OrderBy(priorityCost).ThenByDescending(i=>tested?trials[i]:0).ThenByDescending(i=>i==raw).First();
        return (answer,"mull-"+(focus?.AxisId??"curve"));
    }

    // Additional candidate generation when the strict typed witnesses cannot
    // yet be executed. A proposal is not a certificate of lethal damage.
    public (int index,string reason) Step(V9MatchWorld w,Axis[] original,int baseline,bool routeOnly=false,bool readyOnly=false)
    {
        var st=w.State;int us=w.CurrentActor;var me=st.Players[us];var foe=st.Players[1-us];
        var moves=w.CurrentLegal;if(moves==null||moves.Count<=1||w.Runner.ActivePlayer!=us)return (baseline,null);
        int pp=st.ReadCounter(us,st.Schema.Counter("pp"))+me.BonusPp;
        int cap=st.Rules.MaxPpCap,room=st.Rules.MaxBoardSize-me.Board.Count;
        int hp=foe.Leader.Life,life=me.Leader.Life,free=st.Rules.MaxHandSize-me.Hand.Count;
        long exposed=foe.Board.Sum(x=>(long)Math.Max(0,x.Attack));
        int price(RuntimeEntity e)=>Math.Max(0,st.EffectiveCost(e));
        var hand=me.Hand.Where(h=>h.Def!=null).ToArray();
        var live=w.OwnVisibleLedger().ToArray();
        bool known=live.All(x=>x.Known);
        int Rem(int id)=>known?live.Where(x=>x.Card==id).Sum(x=>x.Remaining):-1;
        bool Exists(int id)=>hand.Any(x=>Id(x)==id) || Rem(id)>0;
        // Stale recipe lists must not survive even a forced deck replacement.
        bool reset=me.ReplacedDeckEpoch>0;
        var axes=reset?Array.Empty<Axis>():original.Where(a=>a.Pay.Any(Exists)).ToArray();
        var combo=axes.FirstOrDefault(a=>a.AxisId==Combo);
        var token=axes.FirstOrDefault(a=>a.AxisId==Token);
        var sb=axes.FirstOrDefault(a=>a.AxisId==Refresh);
        var forge=axes.FirstOrDefault(a=>a.AxisId==Forge);
        var burst=axes.FirstOrDefault(a=>a.AxisId==Burst);
        var legal=Enumerable.Range(0,moves.Count);
        var plays=legal.Where(i=>moves[i].Kind==PlayerActionKind.PlayCard).ToArray();
        bool FaceHit(int i)=>moves[i].Kind==PlayerActionKind.Attack&&(moves[i].Target==null||moves[i].Target.Zone==ZoneRef.Leader);
        var strikes=legal.Where(FaceHit).OrderByDescending(i=>moves[i].Subject?.Attack??0).ToArray();
        if(strikes.Length>0 && strikes.Sum(i=>Math.Max(0,moves[i].Subject?.Attack??0))>=hp)
            return (strikes[0],"open-face");
        bool crisis=exposed+3>=life;
        bool hasToken(int key)=>hand.Any(x=>price(x)<=1 && Lookup(key)?.Match?.Contains(Id(x))==true);
        var reserved=new Dictionary<RuntimeEntity,string>();
        if(known && !crisis && free>0)
        foreach(var h in hand)
        {
            int id=Id(h);var f=Lookup(id);if(f==null || f.Kind==2)continue;
            bool unique=hand.Count(x=>Id(x)==id)==1 && Rem(id)<=2;
            if(combo!=null && (price(h)==0 || unique && (combo.Pay.Contains(id)||combo.Reuse.Contains(id))))
                reserved[h]="scale-or-reuse";
            if(token!=null && price(h)==0 && token.Pay.Any(k=>Exists(k)&&Lookup(k)?.Match?.Contains(id)==true))
                reserved[h]="trait-match";
            if(burst!=null&&burst.Pay.Contains(id)&&f.Multi>pp&&f.Multi<=cap)reserved[h]="wait-enhance";
            if(sb!=null&&sb.Reuse.Contains(id)&&unique&&sb.Rare.Any(k=>!sb.Reuse.Contains(k)&&Exists(k)))
                reserved[h]="wait-refresh";
            if(forge!=null&&forge.Reuse.Contains(id)&&unique)reserved[h]="copy-slot";
        }
        string Risk(int j)
        {
            var a=moves[j];
            if(a.Kind==PlayerActionKind.PlayCard)return reserved.GetValueOrDefault(a.Subject);
            if(a.Kind==PlayerActionKind.FuseCards)
            {
                if(a.Materials?.Any(h=>reserved.ContainsKey(h))==true)return "reserved-material";
                if(a.Materials?.Any(h=>forge!=null && !live.Any(x=>x.Start>0&&x.Card==Id(h)) &&
                   Lookup(Id(h))?.Kind==1 && price(h)<=5)==true)return "produced-material";
            }
            return null;
        }
        var options=new List<(int j,int stage,int value,string why)>();
        foreach(int j in plays)
        {
            var h=moves[j].Subject;int id=Id(h);var f=Lookup(id);if(f==null)continue;
            void Offer(int stage,int v,string why)=>options.Add((j,stage,v,why));
            if(crisis)
            {
                if(f.Clear>0&&foe.Board.Count>0 || f.Ward || f.Heal>0)Offer(10,f.Heal+f.Clear+(f.Ward?1:0),"defend");
                continue;
            }
            if(token?.Pay.Contains(id)==true && hasToken(id) && room>=2)Offer(9,room,"enable-token");
            if(f.Multi>0 && pp>=f.Multi && f.Dash>0)Offer(9,f.Dash,"multi-ready");
            if(Risk(j)!=null)continue;
            if(sb!=null && sb.Open.Contains(id)&&f.Kind==3 && hand.Any(x=>Lookup(Id(x))?.Discount==true&&price(x)>0))
                Offer(8,-price(h),"boost-discount");
            if(combo!=null && combo.Open.Contains(id) && f.Kind==2 && free>1)Offer(8,-price(h),"deploy-source");
            if(sb!=null && f.Discount&&price(h)<=Math.Max(0,f.Cost-4)&&!sb.Reuse.Contains(id))Offer(7,f.Cost-price(h),"discount");
            if(f.Ramp&&axes.Any(a=>a.AxisId==Ramp)&&pp<cap)Offer(7,1,"grow-budget");
            if(f.Delay>0&&axes.Any(a=>a.AxisId==Count)&&room>=2)Offer(6,-price(h),"delayed-board");
            if(f.Team>0&&me.Board.Count>=2)Offer(6,f.Team*me.Board.Count,"wide-buff");
            if(f.Draw>0&&free>=f.Draw && !reset && (sb!=null||forge!=null||combo!=null))Offer(5,f.Draw,"draw-missing");
            if(f.Burn>0||f.Dash>0)Offer(4,Math.Max(f.Burn,f.Dash),reset?"new-pool-clock":"pressure-source");
        }
        if(crisis)
        {
            foreach(int j in legal.Where(i=>moves[i].Kind==PlayerActionKind.Attack && !FaceHit(i)))
                if(moves[j].Subject.Attack>=moves[j].Target.Life)options.Add((j,11,moves[j].Target.Attack,"trade-threat"));
        }
        else if(Risk(baseline)!=null && !options.Any())
        {
            foreach(int j in legal.Where(i=>Risk(i)==null))
            {
                if(moves[j].Kind==PlayerActionKind.UseExtraPp || moves[j].Kind==PlayerActionKind.FuseCards)continue;
                int pr=FaceHit(j)?6:moves[j].Kind==PlayerActionKind.PlayCard?5:moves[j].Kind==PlayerActionKind.EndTurn?1:3;
                options.Add((j,3,pr,"protect-"+Risk(baseline)));
            }
        }
        if(routeOnly)
        {
            // No standalone attack or generic development motive counts
            // as a resource plan. The trade/defend escape remains common.
            options.RemoveAll(x=>x.why is "pressure-source" or "new-pool-clock" ||
                readyOnly && x.why is not ("trade-threat" or "defend" or "enable-token" or
                    "multi-ready" or "wide-buff" or "discount"));
        }
        if(options.Count==0)return (baseline,null);
        var offer=options.OrderByDescending(x=>x.stage).ThenByDescending(x=>x.value)
             .ThenByDescending(x=>x.j==baseline).ThenBy(x=>x.j).First();
        return(offer.j,offer.why);
    }
}
