using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Net;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

/// Counterexamples only, not a training source. All card IDs here create engine fixtures.
internal static class V9PublicContract
{
    private const int E=V9ObservationEncoder.EntityDim,L=V9ObservationEncoder.LegalDim;
    private static void Require(bool pass,string reason)
    {
        if (!pass) throw new InvalidDataException("V9 public view: "+reason);
    }
    private static string Obs(V9MatchWorld w)
    {
        Require(w.PrepareDecision(),"missing engine decision");
        return JsonSerializer.Serialize(w.CurrentObs);
    }
    private static void Pp(V9MatchWorld w)
    {
        foreach(var counter in new[]{"max_pp","pp"})
            w.State.WriteCounter(w.CurrentActor,w.State.Schema.Counter(counter),10);
    }

    internal static void Run(CardPoolRuntime pool,
        List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,V9RuleGraphIndex index)
    {
        V9MatchWorld Main(V9RuleGraph x=null,V9RuleGraphIndex y=null)
        {
            var w=new V9MatchWorld(pool,roster,x??graph,y??index,224,20261214,extended:true);
            for(int i=0;i<2;i++) Require(w.PrepareDecision() && w.CurrentIsMulligan && w.Apply(0),"mulligan");
            Require(w.PrepareDecision() && !w.CurrentIsMulligan,"main");
            return w;
        }
        static void Deck(V9MatchWorld w,int opening)
        {
            var o=w.CurrentObs;
            var rows=Enumerable.Range(0,o.EntityCount).Where(i=>o.EntityFeats[i*E+61]==1).ToArray();
            Require(rows.Length>0 && rows.All(i=>o.EntityFeats[i*E+64]==1 && o.EntityRules[i]>=0),"deck unknown");
            Require(rows.Sum(i=>o.EntityFeats[i*E+62])*4==opening,"starting quantities");
            Require(rows.Sum(i=>o.EntityFeats[i*E+63])*4==w.State.Players[w.CurrentActor].Deck.Count,"remaining quantities");
        }
        foreach (var (a,b,seed) in new[]{(4,12,4),(3,8,262)})
        {
            var x=new V9MatchWorld(pool,roster,graph,index,28*a,seed,extended:true);
            var y=new V9MatchWorld(pool,roster,graph,index,28*b,seed,extended:true);
            var l=Obs(x); var r=Obs(y);
            Require(x.State.Players[0].Hand.Select(e=>e.Def.CardId).SequenceEqual(y.State.Players[0].Hand.Select(e=>e.Def.CardId)),
                "same initial hand fixture");
            Deck(x,40); Deck(y,40);
            Require(l!=r,"distinct own lists, identical hand");
            x.State.Players[0].Deck.Reverse();
            Require(Obs(x)==l,"own deck order leak");
        }
        Deck(Main(),40);

        (int id,string dto,string before,string after,string sampled,string exposed) Burn(bool swap)
        {
            var w=Main();
            var s=w.State; int a=w.CurrentActor,b=1-a; var p=s.Players[b];
            s.DrawCards(b,s.Rules.MaxHandSize-p.Hand.Count);
            int j=p.Deck.FindIndex(e=>e.Def.CardId!=p.Deck[0].Def.CardId);
            Require(j>0,"no distinct top");
            if(swap) (p.Deck[0],p.Deck[j])=(p.Deck[j],p.Deck[0]);
            string before=Obs(w);
            int prior=s.EventLog.Count, count=p.Cemetery.Count, shadow=s.ReadCounter(b,s.Schema.Counter("shadow"));
            s.DrawCards(b,1);
            Require(p.Hand.Count==s.Rules.MaxHandSize && p.Cemetery.Count==count+1 &&
                s.ReadCounter(b,s.Schema.Counter("shadow"))==shadow+1,"burn rules");
            string after=Obs(w);
            var dto=FogOfWarSanitizer.BuildForViewer(s,w.Runner,a,prior);
            Require(dto.NewEvents.Any(e=>e.Kind=="OnCardBurned" && e.SubjectCardId==-1),"client masking");
            var draw=V9PublicState.Sample(s,a,1289).Players[b];
            string sampled=string.Join(",",draw.Hand.Concat(draw.Deck).Concat(draw.Cemetery).Select(e=>e.Def.CardId));
            var def=p.Cemetery[^1].Def;
            p.PlayedThisMatch.Add(def); // positive control: same identity made public via play history
            return (def.CardId,JsonSerializer.Serialize(dto),before,after,sampled,Obs(w));
        }
        var first=Burn(false); var second=Burn(true);
        Require(first.id!=second.id && first.before==second.before && first.dto==second.dto,"unmatched burn worlds");
        Require(first.after==second.after && first.sampled==second.sampled,"hidden burn identity leak");
        Require(first.before!=first.after && first.exposed!=second.exposed,"public counts/history suppressed");

        var doc=new V9TypedRuleShadow().Capture(graph);
        int crests=0;
        foreach(var c in graph.CompiledCards.Values.Where(c=>c.CrestDef?.CardId==c.CardId))
        {
            var op=doc.Operators[index.GetPlayRule(c.CardId)];
            var d=doc.Definitions.Single(k=>k.Ref==op.DefinitionRef);
            var nested=doc.Nodes[d.Crest];
            Require(doc.Nodes[d.Kind].Scalar==c.Kind.ToString() && nested.Type=="EmbeddedCard" &&
                doc.Nodes[nested.Children.Single(n=>n.Role=="Kind").Child].Scalar==c.CrestDef.Kind.ToString(),
                "crest replaced owner or lost its own body");
            crests++;
        }
        Require(doc.StructurallyComplete && crests>=6,"crest coverage");

        int engage=0,prompts=0;
        foreach(int id in new[]{10112210,10113210,10143210,10152210,10161210,10162210,
                                10162220,10163210,10163220,10031210,10061210,10062210})
        {
            var w=Main(); Pp(w); var s=w.State; int a=w.CurrentActor;
            var e=s.CreateEntity(id,ZoneRef.Board,a);
            s.CreateEntity(10114110,ZoneRef.Board,a);s.CreateEntity(10114110,ZoneRef.Board,1-a);
            Require(w.PrepareDecision(),"engage menu");
            int i=w.CurrentLegal.FindIndex(q=>q.Kind==PlayerActionKind.EngageAmulet && q.Subject==e);
            Require(w.Runner.Turns.CanEngageAmulet(a,e,out int cost) && i>=0 &&
                Math.Abs(10*w.CurrentObs.LegalFeats[i*L+10]-cost)<1e-4 &&
                Math.Abs(10*w.CurrentObs.LegalFeats[i*L+13]-(10+s.Players[a].BonusPp-cost))<1e-4,
                "engage price or remaining PP");
            engage++;
            if(id is 10112210 or 10113210)
            {
                int key=index.GetEngageRule(id);
                Require(key>=0 && key!=index.GetPlayRule(id) && w.Apply(i) && w.PrepareDecision()
                    && w.CurrentPrompt!=null && w.CurrentObs.ActionRules.All(r=>r==key),"engage prompt binding");
                prompts++;
            }
        }

        {
            var w=Main(); var s=w.State; int a=w.CurrentActor;
            var basis=s.CreateEntity(90072110,ZoneRef.Hand,a);
            var fuel=s.CreateEntity(90072120,ZoneRef.Hand,a);
            fuel.Cost=1;
            Require(w.PrepareDecision(),"fusion menu");
            int i=w.CurrentLegal.FindIndex(v=>v.Kind==PlayerActionKind.FuseCards && v.Subject==basis
                && v.Materials.Count==1 && v.Materials[0]==fuel);
            var o=w.CurrentObs;
            Require(i>=0 && o.ProductRules[i]>=0 && Math.Abs(o.LegalFeats[i*L+19]*10-1)<1e-4
                && w.Apply(i) && o.ProductRules[i]==index.GetPlayRule(basis.Def.CardId),"stored material price");
        }

        {
            var w=Main(); var s=w.State; int a=w.CurrentActor;
            var card=s.CreateEntity(10131320,ZoneRef.Hand,a);
            var key=s.Schema.Counter("X");
            s.WriteEntityCounter(card,key,2); string before=Obs(w);
            s.WriteEntityCounter(card,key,8); string after=Obs(w);
            Require(before!=after,"X counter");
            s.Players[1-a].Leader.Keywords.Add(s.Schema.Keyword("barrier"));
            Require(after!=Obs(w),"leader barrier");
            var attacker=s.CreateEntity(10114110,ZoneRef.Board,a);
            attacker.EnteredTurn=0;
            var ward=graph.CompiledCards.Values.First(c=>c.Kind==CardKind.Follower && c.InnateKeywords.Any(k=>k.Name=="ward"));
            s.CreateEntity(ward.CardId,ZoneRef.Board,1-a);
            Require(w.PrepareDecision(),"attack menu");
            int attack=w.CurrentLegal.FindIndex(v=>v.Subject==attacker && v.Kind==PlayerActionKind.Attack);
            Require(attack>=0 && !w.Runner.Combat.CanAttack(attacker,s.Players[1-a].Leader,out _)
                && w.CurrentObs.EntityFeats[E*w.CurrentObs.SubjectIdx[attack]+46]==0,"ward blocks leader");
        }

        {
            const int testCard=10852310; // actual two-of-four modal, outside the 14-deck roster
            var expanded=V9RuleGraphCompiler.Compile(pool,graph.CompiledCards.Keys.Append(testCard).Distinct().ToArray(),0);
            var keys=V9RuleGraphExporter.BuildIndexOnly(expanded);
            var w=Main(expanded,keys); Pp(w);
            var card=w.State.CreateEntity(testCard,ZoneRef.Hand,w.CurrentActor);
            Require(w.PrepareDecision(),"play menu");
            int play=w.CurrentLegal.FindIndex(v=>v.Kind==PlayerActionKind.PlayCard && v.Subject==card);
            Require(play>=0 && w.Apply(play) && w.PrepareDecision() && w.CurrentPrompt?.Kind==ChoiceKind.SelectMode
                && w.ActionCount==6,"two-of-four prompt");
            var o=w.CurrentObs;
            var distinct=new HashSet<string>();
            for(int i=0;i<o.ActionCount;i++)
            {
                int start=o.MaterialPtr[i],end=o.MaterialPtr[i+1];
                var modes=o.MaterialIdx[start..end].Select(k=>(int)(o.EntityFeats[k*E+69]*8)-1).ToArray();
                Require(o.ActionRules[i]==keys.GetPlayRule(testCard) && modes.Length==2
                    && modes.SequenceEqual(w.CurrentPromptMenu.Choices[i]),"lost mode content");
                distinct.Add(string.Join(",",o.LegalFeats[(i*L)..((i+1)*L)]));
            }
            Require(distinct.Count==6,"mode collision");
        }
        {
            // Choose either of two identical *private* bases with the same
            // material. The other seat may see an event but not its slot.
            (string before,string after,string sample) FusionHost(int which)
            {
                var w=new V9MatchWorld(pool,roster,graph,index,364,314159,extended:true);
                for (int t=0;t<2;t++) Require(w.PrepareDecision() && w.Apply(0),"fuse opening");
                var s=w.State;
                var hosts=Enumerable.Range(0,2).Select(_=>s.CreateEntity(90072110,ZoneRef.Hand,0)).ToArray();
                var fuel=s.CreateEntity(90072120,ZoneRef.Hand,0);
                void Pass()
                {
                    int end=w.CurrentLegal.FindIndex(act=>act.Kind==PlayerActionKind.EndTurn);
                    Require(end>=0 && w.Apply(end) && w.PrepareDecision(),"fuse fixture pass");
                }
                Require(w.PrepareDecision(),"initial pass");
                Pass(); var before=JsonSerializer.Serialize(w.CurrentObs); Pass();
                int i=w.CurrentLegal.FindIndex(v=>v.Kind==PlayerActionKind.FuseCards && v.Subject==hosts[which]
                    && v.Materials.Count==1 && v.Materials[0]==fuel);
                Require(i>=0 && w.Apply(i) && w.PrepareDecision() &&
                    hosts[which].Def.CardId!=hosts[1-which].Def.CardId &&
                    hosts.All(x=>!x.IsRevealed),"private host not transformed");
                Pass(); var o=w.CurrentObs;
                Require(w.CurrentActor==1 && w.PublicOpponentSlots().Entries.All(q=>q.FuseCountOnSlot==0) &&
                    Enumerable.Range(0,o.EntityCount).All(k=>o.EntityFeats[k*E+87]==0) &&
                    Enumerable.Range(0,o.EventCount).Any(k=>o.EventFeats[k*32+14]==1 &&
                        o.EventFeats[k*32+28]==1 && o.EventFeats[k*32+16]==-1),"hidden slot or missing public fusion");
                var sample=V9Guide.DeterminizePublicState(w,1,4821);
                var bag=string.Join(",",sample.Players[0].Hand.Select(e=>e.Def.CardId));
                return (before,JsonSerializer.Serialize(o),bag);
            }
            var a=FusionHost(0); var b=FusionHost(1);
            Require(a==b && a.before!=a.after,"private fusion position reached player or teacher");
        }
        {
            // Same public client payload, same two private materials. Only
            // *which* copy is consumed changes. Their ages and draw epochs differ.
            (string before,string dto,string after,string sample,int truth) Material(bool later,bool replaced)
            {
                var w=new V9MatchWorld(pool,roster,graph,index,364,314159,extended:true);
                for(int t=0;t<2;t++) Require(w.PrepareDecision() && w.Apply(0),"receipt opening");
                var s=w.State; var mine=s.Players[0];
                var basis=s.CreateEntity(90072110,ZoneRef.Hand,0);
                var old=s.CreateEntity(90072120,ZoneRef.Hand,0);
                void End(V9MatchWorld x)
                {
                    int end=x.CurrentLegal.FindIndex(q=>q.Kind==PlayerActionKind.EndTurn);
                    Require(end>=0 && x.Apply(end) && x.PrepareDecision(),"receipt pass");
                }
                Require(w.PrepareDecision(),"first material");
                End(w);
                if(replaced) s.ReplaceDeck(0,"fixture",Enumerable.Repeat(90072120,5).ToArray());
                string before=Obs(w);
                End(w);
                var fresh=replaced ? mine.Hand[^1] : s.CreateEntity(90072120,ZoneRef.Hand,0);
                Require(fresh.Def==old.Def && w.PrepareDecision(),"same material face");
                var fuel=later ? fresh : old;
                int pick=w.CurrentLegal.FindIndex(q=>q.Kind==PlayerActionKind.FuseCards && q.Subject==basis &&
                    q.Materials.Count==1 && q.Materials[0]==fuel);
                int start=s.EventLog.Count;
                Require(pick>=0 && w.Apply(pick) && w.PrepareDecision(),"consume material");
                End(w);
                var client=FogOfWarSanitizer.BuildForViewer(s,w.Runner,1,start);
                Require(w.CurrentActor==1 && client.NewEvents.Any(ev=>ev.Kind=="OnFusedMaterial" &&
                    ev.SubjectEntityId<0 && ev.SubjectCardId<0),"material must be censored");
                var view=w.PublicOpponentSlots();
                Require(view.Entries.All(q=>q.IsCurrentlyRevealed || q.Origin==HandSlotOrigin.Unknown),
                        "identity from remaining age");
                if(replaced) Require(view.Low==0 && view.High==1 && view.Epochs.All(e=>e<0),
                                      "unobservable replacement origin");
                int truth=mine.Hand.Count(h=>h.DrawnFromReplacedDeckEpoch==1);
                var draws=new List<string>();
                foreach(int seed in new[]{72,134,4821,7822})
                {
                    var p=V9Guide.DeterminizePublicState(w,1,seed).Players[0];
                    draws.Add(string.Join(",",p.Hand.Concat(p.Deck).Select(e=>
                        $"{e.Def.CardId}:{e.DrawnFromReplacedDeckEpoch}")));
                }
                Require(truth==mine.Hand.Count(h=>h.DrawnFromReplacedDeckEpoch==1),"sampling changed real world");
                var after=JsonSerializer.Serialize(w.CurrentObs);
                // Do not erase a new, separately observed public return.
                var shown=s.CreateEntity(10114110,ZoneRef.Board,0);
                s.MoveEntity(shown,ZoneRef.Hand,0);
                Require(w.PublicOpponentSlots()[mine.Hand.IndexOf(shown)].KnownCardId==10114110,
                        "new public return after opaque loss");
                return (before,JsonSerializer.Serialize(client,new JsonSerializerOptions{IncludeFields=true}),
                        after,string.Join("|",draws),truth);
            }
            foreach(bool replaced in new[]{false,true})
            {
                var x=Material(false,replaced); var y=Material(true,replaced);
                Require(x.before==y.before && x.dto==y.dto && x.after==y.after && x.sample==y.sample &&
                        (!replaced || x.truth!=y.truth),"material age/epoch reached player or teacher");
            }
        }
        {
            var w=Main(); var s=w.State;
            int a=w.CurrentActor,b=1-a;
            var hidden=s.Players[b].Hand[0]; var grant=new AbilityDef();
            var shown=s.CreateEntity(10114110,ZoneRef.Board,b);
            s.GrantAbility(shown,grant);
            string before=Obs(w);
            s.GrantAbility(hidden,grant);
            Require(before==Obs(w),"private grant in observation");
            var sample=V9Guide.DeterminizePublicState(w,a,12529);
            Require(s.GrantedAbilities.Any(g=>g.e==hidden) &&
                !sample.GrantedAbilities.Any(g=>g.e.EntityId==hidden.EntityId) &&
                sample.GrantedAbilities.Any(g=>g.e.EntityId==shown.EntityId),
                "private grant transferred to hypothetical card, lost public grant or altered original");
        }
        {
            // Real play returns two identical cards to the deck and draws
            // both back *within one Apply*. No second observation in between.
            var w=Main(); Pp(w);
            var s=w.State; int a=w.CurrentActor; var side=s.Players[a];
            foreach (var h in side.Hand.ToArray()) s.MoveEntity(h,ZoneRef.Deck,a);
            while (side.Deck.Count>3) s.MoveEntity(side.Deck[0],ZoneRef.Banished,a);
            var pair=Enumerable.Range(0,2).Select(_=>s.CreateEntity(90072110,ZoneRef.Hand,a)).ToArray();
            var spell=s.CreateEntity(10134310,ZoneRef.Hand,a); spell.Cost=0;
            int[] Refs()=>pair.Select(h=>side.Hand.IndexOf(h)).Select(i=>
                i<0 ? -1 : (int)(w.CurrentObs.EntityFeats[E*i+15]*32)-1).ToArray();
            Require(w.PrepareDecision(),"redraw before");
            var prior=Refs();
            int play=w.CurrentLegal.FindIndex(x=>x.Kind==PlayerActionKind.PlayCard && x.Subject==spell);
            Require(play>=0 && w.Apply(play) && w.PrepareDecision(),"redraw after");
            var fresh=Refs();
            Require(side.Hand.Count==5 && side.Deck.Count==0 && prior.Concat(fresh).All(n=>n>=0)
                && prior.Concat(fresh).Distinct().Count()==4,"concealed copy relinked through same-effect reshuffle");
        }
        Console.WriteLine("[V9-Fog] PASS | private fusion + anonymous materials / 2 ages / 2 epochs / 4 sampled worlds, grants, identity reset");
        V9ExposureContract.Run(pool,roster,graph,index);
        Console.WriteLine($"[V9-Contract 6] Public inputs: PASS | hidden burn + sampled worlds, list pairs=2, owner/crest={crests}, engage={engage}, prompt={prompts}, X/barrier/ward, fusion, distinct modes=6");
    }
}
