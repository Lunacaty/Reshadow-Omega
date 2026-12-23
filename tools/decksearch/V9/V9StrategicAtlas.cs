using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// Immutable printed capability graph. A reachability edge only gives a reason
// to spend search budget; conditions, quantities and targets belong to the
// live engine. No recipe can manufacture an available card or a terminal win.
internal sealed class V9StrategicAtlas
{
    internal const string Develop="ast-develop-payoff",Break="ast-break-opponent-route",Stabilize="ast-stabilize";
    private sealed record Face(int Id,int Attack,int Price,int Damage,bool Win,bool Board,bool Protect,bool Recurring,
         int Disrupt,int Draw,HashSet<string> Needs,HashSet<string> Supplies,int[] Products);
    private static readonly HashSet<string> Administrative = new(StringComparer.Ordinal)
        {"pp","max_pp","pp_at_play","ep","sep","hp","life","combo","play_count","extra_pp","turn"};
    private static bool SharedStock(V9StateVar v)=>v is
        {Scope:ZoneScope.Self,Domain:"counter",ResetBoundary:V9ResetBoundary.Permanent,IsEntityScoped:false} &&
        !Administrative.Contains(v.Key);
    // A Set/Fill does not assert progress in the current world. Unknown or
    // target-scoped effects remain usable by the legal solver; they do not
    // become global cross-card edges.
    private static bool Funds(V9DependencyEdge e)=>SharedStock(e.Variable)&&e.Kind==V9DependencyEdgeKind.Write &&
        e.FieldPath=="counter.Add" && e.ValueExpr is {Op:NumOp.Const,Value:>0};
    internal static void CheckStock()
    {
        var current=new V9StateVar("counter","combo",ZoneScope.Self,V9ResetBoundary.TurnStart);
        var tracked=new V9StateVar("counter","fixture_resource",ZoneScope.Self,V9ResetBoundary.Permanent);
        V9DependencyEdge Edge(V9StateVar v,int n=1,string field="counter.Add")=>
            new("audit",V9DependencyEdgeKind.Write,v,field,NumExpr.Const(n));
        if(Funds(Edge(current))||Funds(Edge(tracked with{IsEntityScoped=true}))||
           Funds(Edge(tracked with{Scope=ZoneScope.Opponent}))||Funds(Edge(tracked,-1))||
           Funds(Edge(tracked,1,"counter.Set"))||!Funds(Edge(tracked)))
            throw new InvalidOperationException("nontransferable context escaped the planning graph");
        var printed=new CardDef{CardId=41,Kind=CardKind.Follower};
        var need=new TargetSpec{Owner=ZoneScope.Self,Zone=ZoneRef.Board,
            Where=new HasCardNameExpr{CardId=41}};
        var bad=new TargetSpec{Owner=ZoneScope.Opponent,Zone=ZoneRef.Board,Where=need.Where};
        var unspecific=new TargetSpec{Owner=ZoneScope.Self,Zone=ZoneRef.Board,Where=BoolExpr.True};
        var nope=new CardDef{CardId=42,Kind=CardKind.Follower};
        var d=new Delivery(41,ZoneRef.Hand);
        if(!Binds(d,need,printed)||Binds(d,need,nope)||Binds(d,bad,printed)||
           Binds(d,unspecific,printed)||Binds(new(41,ZoneRef.Cemetery),need,printed))
            throw new InvalidOperationException("typed receiver accepted wrong identity, scope or zone");
    }
    private readonly record struct Delivery(int Face,ZoneRef Zone);
    private sealed record Receiver(int Face,TargetSpec Filter);
    private readonly Dictionary<int,HashSet<int>> _entityEdges=new();
    private readonly Dictionary<int,HashSet<int>> _receiversByMaterial=new();
    internal bool ConnectsMaterial(int face,int finish)=>_receiversByMaterial.TryGetValue(face,out var n)&&
        (finish==0||n.Contains(finish));
    private static IEnumerable<EffectNode> Effects(IReadOnlyList<EffectNode> body)
    {
        foreach(var n in body??Array.Empty<EffectNode>())
        {
            if(n==null)continue;
            yield return n;
            var children=n switch
            {
                ConditionalNode v=>v.Then.Concat(v.Else),
                LoopNode l=>l.Body,
                BranchModeNode b=>b.Options.SelectMany(y=>y),
                _=>Array.Empty<EffectNode>()
            };
            foreach(var sub in Effects(children.ToArray()))yield return sub;
        }
    }
    private static bool Item(TargetSpec t)=>t==null ||
        t.SourceKind==TargetSourceKind.Slot && t.Slot is TargetSpec.SlotItem or TargetSpec.SlotTrigger;
    private static bool Anchor(BoolExpr e)=>e switch
    {
        HasTraitExpr t=>Item(t.Of),
        HasCardNameExpr c=>c.CardId>0&&Item(c.Of),
        CompareExpr{Op:CompareOp.Eq,Left:{Op:NumOp.Property,Stat:StatKey.BaseCardId} l,
            Right:{Op:NumOp.Const,Value:>0}}=>Item(l.Of),
        AndExpr a=>a.Items.Any(Anchor),
        OrExpr o=>o.Items.Count>0&&o.Items.All(Anchor),
        _=>false
    };
    private static bool? Printed(BoolExpr e,CardDef d)
    {
        switch(e)
        {
            case null:return true;
            case ConstBoolExpr v:return v.Value;
            case HasTraitExpr t when Item(t.Of):return d.Traits?.Contains(t.Trait)==true;
            case HasCardNameExpr c when c.CardId>0&&Item(c.Of):return d.CardId==c.CardId;
            case HasKindExpr t when Item(t.Of):return d.Kind==t.Kind;
            case CompareExpr{Op:CompareOp.Eq,Left:{Op:NumOp.Property,Stat:StatKey.BaseCardId} l,
                 Right:{Op:NumOp.Const} r} when Item(l.Of):return d.CardId==r.Value;
            case AndExpr a:
            {
                bool unknown=false;
                foreach(var part in a.Items)
                {
                    var v=Printed(part,d);
                    if(v==false)return false;
                    unknown|=!v.HasValue;
                }
                return unknown?null:true;
            }
            case OrExpr o:
            {
                bool unknown=false;
                foreach(var part in o.Items)
                {
                    var v=Printed(part,d);
                    if(v==true)return true;
                    unknown|=!v.HasValue;
                }
                return unknown?null:false;
            }
            default:return null;
        }
    }
    private static bool OwnTyped(TargetSpec s)=>s is {SourceKind:TargetSourceKind.Zone,Owner:ZoneScope.Self,
        Zone:ZoneRef.Hand or ZoneRef.Board,History:HistoryScope.None,TopN:0,DuplicatesOnly:false} &&
        !s.IncludeLeader && (s.CardId>0||Anchor(s.Where));
    private static bool Binds(Delivery v,TargetSpec use,CardDef f)
    {
        if(!OwnTyped(use) || (use.CardId>0&&f.CardId!=use.CardId) || Printed(use.Where,f)!=true)return false;
        if(use.Zone==v.Zone)return true;
        // A hand follower can reach an entry listener only through a future
        // legal play. This is a possible dependency, not a free summon.
        return v.Zone==ZoneRef.Hand&&use.Zone==ZoneRef.Board&&f.Kind==CardKind.Follower &&
            f.InnateKeywords?.Any(k=>k.Name=="cannot_be_played")!=true;
    }
    private static bool GrantsPressure(EffectNode node)=>node switch
    {
        ModifyKeywordNode {Op:KeywordOp.Grant,Keyword.Name:"storm"}=>true,
        GrantAbilityNode g=>Effects(g.Granted?.Body).Any(v=>v is DealDamageNode n &&
            (n.Target==null || n.Target.Owner==ZoneScope.Opponent&&(n.Target.Zone==ZoneRef.Leader||n.Target.IncludeLeader))),
        _=>false
    };
    private static TargetSpec ReceiverTarget(EffectNode n,TriggerSpec t)
    {
        if(!GrantsPressure(n))return null;
        var s=n is ModifyKeywordNode m?m.Target:((GrantAbilityNode)n).Target;
        if(s?.SourceKind==TargetSourceKind.Slot&&s.Slot==TargetSpec.SlotTrigger &&
           t?.Event is CoreEvent.OnEnterField or CoreEvent.OnPlay)
            return t.SubjectFilter;
        return s;
    }

    private readonly Dictionary<int,Face> _faces;
    private readonly Dictionary<int,(int to,int steps)[]> _links;

    public V9StrategicAtlas(V9RuleGraph rules)
    {
        _faces=new();
        var supplies=new Dictionary<int,HashSet<Delivery>>();
        var consumers=new List<Receiver>();
        foreach(var (id,ops) in rules.OperatorsByCardId)
        {
            if(!rules.CompiledCards.TryGetValue(id,out var card))continue;
            bool typedEnd=false;
            foreach(var a in ops.SelectMany(o=>o.ExpandedAbilities))
            foreach(var n in Effects(a.Body))
            {
                var target=ReceiverTarget(n,a.Trigger);
                if(OwnTyped(target))
                { consumers.Add(new Receiver(id,target));typedEnd=true; }
                if(n is SpawnCardNode{SourceKind:CardSourceKind.CardId,ToOwner:ZoneScope.Self,
                     ToZone:ZoneRef.Hand or ZoneRef.Board,CardId:>0} g)
                {
                    if(!supplies.TryGetValue(id,out var ds))supplies[id]=ds=new();
                    ds.Add(new(g.CardId,g.ToZone));
                }
            }
            var edges=ops.SelectMany(o=>o.Edges).ToArray();
            var writes=edges.Where(x=>x.Kind==V9DependencyEdgeKind.Write).ToArray();
            int damage=writes.Where(x=>x.Variable is { Domain:"leader",Key:"life",Scope:ZoneScope.Opponent } &&
                (x.FieldPath=="opponent.leader.life"||x.FieldPath=="storm_attack_potential") &&
                x.ValueExpr?.Op==NumOp.Const).Select(x=>Math.Clamp(x.ValueExpr.Value,0,20)).DefaultIfEmpty().Max();
            bool terminal=ops.Any(o=>o.TerminalModes.Any(t=>t is V9TerminalMode.EnemyLeaderZero or
                V9TerminalMode.DirectEffectWin or V9TerminalMode.VictoryCardDeckOut or V9TerminalMode.OpponentDeckOut));
            bool board=card.Kind==CardKind.Follower || writes.Any(x=>x.FieldPath.Contains("summon",StringComparison.Ordinal));
            bool protect=ops.Any(o=>o.TerminalModes.Contains(V9TerminalMode.SurvivalTurnEnd)) ||
                         ops.Any(o=>o.InnateKeywords.Contains("ward",StringComparer.OrdinalIgnoreCase));
            int disrupt=writes.Count(x=>x.Variable.Scope==ZoneScope.Opponent &&
                 x.Variable.Domain is "zone" or "guard" && x.Variable.Key is not "hand");
            int draw=writes.Count(x=>x.FieldPath=="self.draw");
            bool recurring=ops.Any(x=>x.TriggerEvent is CoreEvent.TurnStart or CoreEvent.TurnEnd ||
                 x.ExpandedAbilities.Any(b=>b.Trigger?.Event is CoreEvent.TurnStart or CoreEvent.TurnEnd));
            static string key(V9DependencyEdge e)=>e.Variable.Domain+":"+e.Variable.Key+":"+e.Variable.ResetBoundary;
            var need=edges.Where(e=>e.Kind is V9DependencyEdgeKind.Read or V9DependencyEdgeKind.Consume)
                .Where(e=>SharedStock(e.Variable)).Select(key).ToHashSet();
            var supply=writes.Where(Funds).Select(key).ToHashSet();
            var children=ops.SelectMany(o=>o.SpawnedOrTransformedCardIds.Concat(o.FuseBranches.Select(f=>f.TargetCardId)))
                .Where(c=>c!=id&&c>0).Distinct().ToArray();
            _faces[id]=new(id,card.BaseAttack,card.BaseCost,damage,terminal||typedEnd,board,protect,recurring,disrupt,draw,need,supply,children);
        }
        foreach(var (from,products) in supplies)
        foreach(var v in products)
        {
            if(!rules.CompiledCards.TryGetValue(v.Face,out var print))continue;
            foreach(var t in consumers)
            {
                if(from==t.Face||!Binds(v,t.Filter,print))continue;
                if(!_entityEdges.TryGetValue(from,out var e))_entityEdges[from]=e=new();
                e.Add(t.Face);
                if(!_receiversByMaterial.TryGetValue(v.Face,out var needs))_receiversByMaterial[v.Face]=needs=new();
                needs.Add(t.Face);
            }
        }
        _links=new();
        // Preserve direct and composite options incl. generated cards absent
        // in the original list. Only player-scoped, persistent, positive
        // typed transfers join different cards. Short-lived quantities and
        // per-entity buffs are handled by the real same-turn engine instead.
        var readers=_faces.Values.SelectMany(f=>f.Needs.Select(k=>(k,f.Id))).GroupBy(x=>x.k)
            .ToDictionary(g=>g.Key,g=>g.Select(x=>x.Id).ToArray());
        var immediate=_faces.Values.ToDictionary(f=>f.Id,f=>f.Products.Concat(f.Supplies.Where(readers.ContainsKey)
            .SelectMany(k=>readers[k])).Concat(_entityEdges.TryGetValue(f.Id,out var t)?t:Array.Empty<int>())
            .Where(i=>i!=f.Id&&_faces.ContainsKey(i)).Distinct().Order().ToArray());
        foreach(var id in _faces.Keys)
        {
            var d=new Dictionary<int,int>{{id,0}};
            var q=new Queue<int>();q.Enqueue(id);
            while(q.TryDequeue(out int at))
            {
                int n=d[at]+1;
                if(n>3)continue;
                foreach(int to in immediate[at])
                    if(d.TryAdd(to,n))q.Enqueue(to);
            }
            _links[id]=d.Where(x=>x.Value>0).Select(k=>(k.Key,k.Value)).ToArray();
        }
    }

    internal IEnumerable<V9LiveCampaign.Move> Nominate(V9MatchWorld w,int raw,string restrict=null,int focus=0)
    {
        var menu=w.CurrentLegal;if(menu==null || menu.Count<2)return Array.Empty<V9LiveCampaign.Move>();
        int u=w.CurrentActor;var s=w.State;var you=s.Players[u];var foe=s.Players[1-u];
        int pp=s.ReadCounter(u,s.Schema.Counter("pp"))+you.BonusPp;
        int pNext=Math.Min(s.Rules.MaxPpCap,s.ReadCounter(u,s.Schema.Counter("max_pp"))+1);
        int hp=you.Leader.Life,enemy=foe.Leader.Life,race=foe.Board.Sum(x=>Math.Max(0,x.Attack));
        int id(RuntimeEntity e)=>e?.Def?.CardId??0;
        var own=you.Hand.Concat(you.Board).Select(id).ToHashSet();
        var latent=w.OwnVisibleLedger().Where(x=>x.Known&&x.Remaining>0).ToDictionary(x=>x.Card,x=>x.Remaining);
        var hypo=restrict==null||restrict==Break?w.OpponentHypotheses():Array.Empty<V9PublicState.DeckHypothesis>();
        double Impending(int target)
        {
            if(!_faces.TryGetValue(target,out var f))return 0;
            // Visible face and local AST only. We don't assume matches in a
            // known list have not moved, or claim any particular card in hand.
            double e=f.Win?1.0:0;
            if(f.Recurring || f.Draw>0)e+=1.2;
            foreach(var d in hypo)
                e+=d.Weight*Math.Min(2,_links[target].Count(x=>d.Cards.ContainsKey(x.to)&&_faces[x.to].Win))*.6;
            if(foe.ReplacedDeckEpoch>0&&s.DeckDefs?.TryGet(foe.ReplacedDeckName)!=null)
                e+=s.DeckDefs.Expand(foe.ReplacedDeckName).Any(k=>_links[target].Any(a=>a.to==k&&_faces[k].Win)) ? .8 : 0;
            return e;
        }
        bool May(string k)=>restrict==null || restrict==k;
        var offers=new List<(V9LiveCampaign.Move move,double order)>();
        void Offer(int i,string direction,string why,int piece,double score)
        {
            if(!May(direction) || focus!=0&&focus!=piece || !double.IsFinite(score)||score<=0)return;
            offers.Add((new(i,direction,why,piece),score));
        }
        int Consume(int i,int need)
        {
            var z=menu[i];
            return (z.Kind==PlayerActionKind.PlayCard&&id(z.Subject)==need?1:0)+
                (z.Materials?.Count(x=>id(x)==need)??0);
        }
        for(int i=0;i<menu.Count;i++)
        {
            var act=menu[i];
            if(!_faces.TryGetValue(id(act.Subject),out var f) && act.Kind!=PlayerActionKind.EndTurn)continue;
            if(act.Kind==PlayerActionKind.Attack && act.Target!=null && act.Target.Zone!=ZoneRef.Leader &&
               act.Target.PlayerId!=u)
            {
                double route=Impending(id(act.Target));
                int dmg=Math.Max(0,act.Subject.Attack),cut=Math.Max(0,act.Target.Attack);
                if(dmg>=act.Target.Life)
                    Offer(i,Break,"remove-public-link",id(act.Target),.5+route*2+cut*.42);
                continue;
            }
            if(f==null||act.Kind is not (PlayerActionKind.PlayCard or PlayerActionKind.EngageAmulet or
                 PlayerActionKind.FuseCards or PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve))continue;
            int price=act.Kind==PlayerActionKind.PlayCard?Math.Max(0,s.EffectiveCost(act.Subject)):0;
            int progress=f.Disrupt>0||f.Protect?1:0;
            if(progress>0)
            {
                Offer(i,Stabilize,"protect-next-turn",f.Id,1.1+race/(double)Math.Max(1,hp)+Math.Min(f.Disrupt,3)*.35-price*.055);
                if(f.Disrupt>0&&foe.Board.Count>0)
                {
                    var t=foe.Board.OrderByDescending(t=>Impending(id(t))+.20*t.Attack).First();
                    double engine=Impending(id(t));
                    if(engine>0)Offer(i,Break,"make-public-engine-removable",id(t),engine+(t.Attack*.20)-price*.06);
                }
            }
            if(f.Win||f.Board && f.Attack>=3)
            {
                double harm=Math.Max(f.Damage,f.Board ? .55*f.Attack:0.0);
                if(f.Win&&harm==0)harm=1; // conditional endpoint, not literal lethal
                Offer(i,Develop,"presently-reachable-payoff",f.Id,
                    harm/(1+.22*price)+(harm>=enemy?.8:0)-Math.Max(0,race-hp)*.10);
            }
            foreach(var (goal,steps) in _links[f.Id])
            {
                var g=_faces[goal];if(!g.Win&&(!g.Board||g.Attack<3))continue;
                bool here=own.Contains(goal);
                if(!here && !latent.ContainsKey(goal) && !f.Products.Contains(goal))continue;
                bool generated=f.Products.Contains(goal);
                if(!generated&&g.Price>pNext+1 && !here)continue;
                var (risk,persistence)=(race>hp/2.0?.8:0.0,here?1.0:generated ? .75 : .3);
                double harm=Math.Max(1.0,Math.Max(g.Damage,g.Attack*.45));
                string reason=generated?"create-typed-payoff":_entityEdges.TryGetValue(f.Id,out var feeds)&&feeds.Contains(goal)?
                    "create-matching-trigger-entity":"supply-typed-prerequisite";
                Offer(i,Develop,reason,goal,
                    1.7*persistence+harm/(2+steps)-price*.09-risk);
                if(Consume(raw,goal)>0&&Consume(i,goal)==0 && you.Hand.Count(x=>id(x)==goal)<=1 &&
                   !latent.ContainsKey(goal))
                    Offer(i,Develop,"preserve-unreplaced-payoff",goal,1.3+harm*.2-risk-price*.08);
            }
        }
        return offers.OrderByDescending(x=>x.order).ThenByDescending(x=>x.move.Pick!=raw)
            .Select(x=>x.move).DistinctBy(x=>(x.Axis,x.Focus)).Take(8).ToArray();
    }

    internal object Roster(IEnumerable<(string Name,int[] Cards)> roster)=>roster.Select(deck=>
    {
        var roots=deck.Cards.Distinct().Where(_faces.ContainsKey).ToArray();
        int[] Pool=roots.SelectMany(x=>_links[x].Select(z=>z.to).Append(x)).Distinct().ToArray();
        return new {deck=deck.Name,faces=roots.Length,pool=Pool.Length,ends=Pool.Count(x=>_faces[x].Win),
             converters=roots.Count(x=>_links[x].Any(z=>_faces[z.to].Win)),
             printed_products=roots.Count(x=>_faces[x].Products.Length>0),
             stock_sources=roots.Count(x=>_faces[x].Supplies.Count>0),
             typed_entity_handoffs=roots.Sum(x=>_entityEdges.TryGetValue(x,out var d)?d.Count:0),
             rooted_handoffs=roots.Where(_entityEdges.ContainsKey).ToDictionary(x=>x,x=>_entityEdges[x].Order().ToArray()),
             terminal_faces=roots.Count(x=>_faces[x].Win),control=roots.Count(x=>_faces[x].Disrupt>0),
             shields=roots.Count(x=>_faces[x].Protect)};
    }).ToArray();
}
