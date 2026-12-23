using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

/// Public causal proposals, never a game evaluator. "Feasible" is NOT a
/// deduction from a rule edge. Costs below are a relaxation for allocating
/// counterfactuals; guards, pressure, sequencing, random targets and bindings
/// can invalidate it. Only the real kernel can resolve a priced continuation.
internal sealed class V9Supply
{
    private sealed class Face
    {
        public readonly HashSet<string> Demands=new(StringComparer.Ordinal),Supplies=new(StringComparer.Ordinal);
        public readonly HashSet<int> Next=new();
        public bool Goal,Converter,Space,Body,Boost,Recycle,Credit,Draw,Deferred;
        public int Price;
    }
    internal sealed record Path(int Kind,int Capacity,int AbsentA,int AbsentB,bool InHand,int Available);
    private readonly Dictionary<int,Face> _faces=new();
    private readonly Dictionary<int,HashSet<int>> _goals=new();

    public V9Supply(V9RuleGraph graph)
    {
        foreach(var (key,ops) in graph.OperatorsByCardId)
        {
            var x=_faces[key]=new Face{Price=graph.CompiledCards.TryGetValue(key,out var card)?card.BaseCost:99};
            foreach(var op in ops)
            {
                if(op.IsCoreEngineRule || op.GrantTemplate!=null)continue;
                x.Goal|=op.TerminalModes.Any(t=>t!=V9TerminalMode.SurvivalTurnEnd);
                x.Converter|=op.HasFuse || op.FuseBranches.Count!=0 || op.ReplacedDeckNames.Count!=0;
                foreach(int y in op.SpawnedOrTransformedCardIds) if(y>0)x.Next.Add(y);
                foreach(var branch in op.FuseBranches) if(branch.TargetCardId>0)x.Next.Add(branch.TargetCardId);
                foreach(var e in op.Edges)
                {
                    var v=e.Variable;
                    if(v.Scope!=ZoneScope.Self)continue;
                    if(v.Domain=="counter" && v.ResetBoundary==V9ResetBoundary.TurnStart && !v.IsEntityScoped)
                    {
                        string id=V9RuleGraph.VarLookupKey(v);
                        if(e.Kind==V9DependencyEdgeKind.Read)x.Demands.Add(id);
                        if(e.Kind==V9DependencyEdgeKind.Write && e.ValueExpr?.Op==NumOp.Const &&
                           e.ValueExpr.Value==1 && op.ActionKind==PlayerActionKind.PlayCard)
                            x.Supplies.Add(id);
                    }
                    if(e.Kind!=V9DependencyEdgeKind.Write)continue;
                    x.Body|=v.Domain=="zone" && v.Key=="board_follower" && e.FieldPath!="board.slot_freed";
                    x.Boost|=v.Domain=="stat" && v.Key=="attack";
                    x.Space|=e.FieldPath=="board.slot_freed";
                    x.Recycle|=e.FieldPath=="board.bounce_to_hand";
                    x.Credit|=v.Domain=="cost" || v.Domain=="counter"&&v.Key=="pp";
                    x.Draw|=e.FieldPath=="self.draw";
                    x.Deferred|=v.Domain=="turn"&&v.Key=="extra_turns";
                }
            }
        }
        // Least fixpoint over printed creates, transforms, and fuse branches.
        // A cycle with no way to a terminal contributes nothing.
        foreach(var (id,f) in _faces)_goals[id]=f.Goal?new(){id}:new();
        bool changed;
        do
        {
            changed=false;
            foreach(var (id,f)in _faces)foreach(int k in f.Next)
            {
                if(!_goals.TryGetValue(k,out var edges))continue;
                var set=_goals[id];int before=set.Count;set.UnionWith(edges);
                changed|=set.Count!=before;
            }
        }while(changed);
    }

    // For each terminal that reads an own-turn counter, remove each of two
    // potential producers from a relaxed hand separately. No card is allowed
    // to pay for itself twice. Presence in the ledger is an opportunity, not
    // an assertion that the next draw will be a particular face.
    internal (RuntimeEntity Partner, Path Why) Find(V9MatchWorld w,RuntimeEntity a,List<RuntimeEntity> candidates)
    {
        int us=w.CurrentActor;
        var me=w.State.Players[us];
        if(!_faces.TryGetValue(a.Def.CardId,out var fa))return default;
        int effective(RuntimeEntity h)=>Math.Max(0,w.State.EffectiveCost(h));
        int available=Math.Min(w.State.Rules.MaxPpCap,w.State.ReadCounter(us,w.State.Schema.Counter("max_pp"))+1);
        var inHand=me.Hand.Where(h=>h.Def!=null && _faces.ContainsKey(h.Def.CardId)).ToList();
        var printed=w.OwnVisibleLedger().Where(k=>k.Known && k.Remaining>0)
            .Select(k=>k.Card).Where(_faces.ContainsKey).ToArray();
        var goals=new List<(RuntimeEntity Entity,Face F,int Price)>();
        foreach(var h in inHand)if(_faces[h.Def.CardId]is{Goal:true} f)goals.Add((h,f,effective(h)));
        foreach(var id in printed)if(_faces[id]is{Goal:true} f)goals.Add((null,f,Math.Max(0,f.Price)));
        int best=-1;
        RuntimeEntity partner=null;
        Path path=null;
        foreach(var b in candidates)
        {
            if(!_faces.TryGetValue(b.Def.CardId,out var fb) || b==a)continue;
            void Submit(int tier,int kind,int cap,int abA,int abB,bool live)
            {
                if(tier<=best)return;
                (best,partner,path)=(tier,b,new(kind,cap,abA,abB,live,available));
            }
            foreach(var target in goals)
            {
                int budget=available-target.Price;
                if(budget<0)continue;
                foreach(var demand in target.F.Demands)
                {
                    bool supplies(RuntimeEntity h)=>h!=target.Entity && _faces[h.Def.CardId].Supplies.Contains(demand)
                        && !h.Def.InnateKeywords.Any(x=>x.Name=="cannot_be_played");
                    var pool=inHand.Where(supplies).OrderBy(effective).ToArray();
                    int Max(RuntimeEntity remove)
                    {
                        int pp=budget,k=0;
                        foreach(var h in pool)
                        {
                            if(h==remove)continue;
                            int price=effective(h);
                            if(pp<price)break;
                            pp-=price;k++;
                        }
                        return k;
                    }
                    int units=Max(null);
                    int minusA=a==target.Entity?0:Max(a);
                    int minusB=b==target.Entity?0:Max(b);
                    if(units>minusA && units>minusB)
                        Submit((target.Entity!=null?600:520)+units,1,units,minusA,minusB,target.Entity!=null);
                    if(units>0 && ((a==target.Entity && fb.Recycle)||(b==target.Entity && fa.Recycle)))
                        Submit(580,2,1,0,0,true);
                }
            }
            bool outcome(Face f,RuntimeEntity h)=>f.Goal||_goals[h.Def.CardId].Count>0;
            bool pa=outcome(fa,a),pb=outcome(fb,b);
            // Further possible joins. They only choose where to spend a trial;
            // no legal mask, outcome, loss weight or ranking is inferred here.
            if(fa.Next.Contains(b.Def.CardId)&&pb || fb.Next.Contains(a.Def.CardId)&&pa)
                Submit(470,3,1,0,0,true);
            if((fa.Deferred && (pb||fb.Converter))||(fb.Deferred && (pa||fa.Converter)))
                Submit(450,4,1,0,0,true);
            if(fa.Converter && pb || fb.Converter && pa)
                Submit(430,5,1,0,0,true);
            if((fa.Credit||fa.Recycle)&&pb || (fb.Credit||fb.Recycle)&&pa)
                Submit(400,6,1,0,0,true);
            if((fa.Boost && fb.Body || fb.Boost && fa.Body) &&
                effective(a)+effective(b)<=available)Submit(280,7,1,0,0,true);
            if(pa && pb && effective(a)+effective(b)<=available)
                Submit(200,8,2,1,1,true);
        }
        return(partner,path);
    }
}
