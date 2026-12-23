using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

// Purposeful course only. A conditional resource program compares the same
// current stock with and without the legal move, including joint use by the
// real future engine. A public possible draw is a hypothesis, not a new card.
internal static class V9CarryRoute
{
    internal sealed record Change(int Pick,int Keep,int Spend,bool Future,int Price);
    internal static Change Propose(V9MatchWorld w,V9Debt.Atlas atlas,int raw,int[] priority)
    {
        if(w.CurrentLegal==null || w.CurrentPrompt!=null || w.ActionCount<2 ||
           w.CurrentActor!=w.Runner.ActivePlayer || w.MulliganCount!=2)return null;
        var s=w.State;int us=w.CurrentActor;
        var own=s.Players[us];var foe=s.Players[1-us];
        int life=own.Leader.Life,goal=foe.Leader.Life,room=s.Rules.MaxBoardSize-own.Board.Count;
        int pressure=foe.Board.Sum(e=>Math.Max(0,e.Attack));
        if(room<=0||life<=pressure+3||own.Hand.Count is 0 or >11||own.Hand.Count>=s.Rules.MaxHandSize)return null;
        var material=own.Hand.Select((e,j)=>new V9Debt.Atlas.Unit(atlas.Faces.GetValueOrDefault(e.Def?.CardId??0),
            Math.Max(0,s.EffectiveCost(e)),j)).Where(z=>z.F!=null).ToList();
        if(!material.Any(x=>x.Price==0||x.F.Recycle))return null;
        int Mask(int j)
        {
            var act=w.CurrentLegal[j];int take=0;
            foreach(var x in material)
            {
                var e=own.Hand[x.Pos];
                if(act.Kind==PlayerActionKind.PlayCard&&act.Subject==e || act.Materials?.Contains(e)==true)
                    take|=1<<x.Pos;
            }
            return take;
        }
        int spent=Mask(raw);
        if(spent==0 || !material.Any(m=>(spent&(1<<m.Pos))!=0&&(m.Price==0||m.F.Recycle)))return null;
        V9Debt.Face draw=null;
        bool actual=material.Any(z=>z.F.Strike>=0);
        if(!actual)
        {
            var ledger=w.OwnVisibleLedger().ToArray();
            if(ledger.Any(x=>!x.Known))return null;
            draw=ledger.Where(x=>x.Remaining>0).Select(x=>atlas.Faces.GetValueOrDefault(x.Card))
                .Where(f=>f!=null&&f.Strike>=0).OrderBy(f=>f.Cost).FirstOrDefault();
            if(draw==null)return null;
        }
        int pp=s.ReadCounter(us,s.Schema.Counter("pp"))+own.BonusPp;
        int cap=Math.Min(s.Rules.MaxPpCap,s.ReadCounter(us,s.Schema.Counter("max_pp"))+2);
        int combo=s.ReadCounter(us,s.Schema.Counter("combo"));
        var instant=V9Debt.Atlas.Capacity(material,pp,room,combo,null);
        if(actual&&instant.Damage>=goal)return null; // let the real solver cash out
        var ownLater=V9Debt.Atlas.Capacity(material,cap,room,0,draw);
        var gone=V9Debt.Atlas.Capacity(material.Where(x=>(spent&(1<<x.Pos))==0).ToList(),cap,room,0,draw);
        int retained=ownLater.Damage-gone.Damage;
        if(retained<1||ownLater.Damage<4)return null;
        // Rank ordinary alternatives before EndTurn. Force neither a finish
        // that is unavailable nor retention against an immediate defense need.
        foreach(int j in priority.Concat(Enumerable.Range(0,w.ActionCount)).Distinct()
                   .Where(k=>k!=raw).OrderBy(k=>w.CurrentLegal[k].Kind==PlayerActionKind.EndTurn))
        {
            var move=w.CurrentLegal[j];int use=Mask(j);
            if((use&spent)!=0)continue;
            if(move.Kind==PlayerActionKind.UseExtraPp)continue;
            if(move.Kind==PlayerActionKind.EndTurn && (pressure*2>=life || pp>=cap-1&&retained<2))continue;
            var left=V9Debt.Atlas.Capacity(material.Where(x=>(use&(1<<x.Pos))==0).ToList(),cap,room,0,draw);
            if(left.Damage>=ownLater.Damage)return new(j,ownLater.Damage,gone.Damage,draw!=null,pp);
        }
        return null;
    }
}
