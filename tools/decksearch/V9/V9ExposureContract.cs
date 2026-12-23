using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// Non-learning counterexamples for public/7; fixtures never reach the sampler.
internal static class V9ExposureContract
{
    private const int E=V9ObservationEncoder.EntityDim,L=V9ObservationEncoder.LegalDim;
    private static void Check(bool ok,string what)
    {
        if(!ok) throw new InvalidDataException("public/7: "+what);
    }
    internal static void Run(CardPoolRuntime pool,List<(string,ConstructedDeck,EffectiveDeckProfile)> roster,
        V9RuleGraph graph,V9RuleGraphIndex index)
    {
        V9MatchWorld Start(V9RuleGraph g=null,V9RuleGraphIndex ix=null)
        {
            var w=new V9MatchWorld(pool,roster,g??graph,ix??index,224,314159,280,true);
            for(int j=0;j<2;j++) Check(w.PrepareDecision() && w.Apply(0),"start");
            Check(w.PrepareDecision() && w.CurrentActor==0,"main"); return w;
        }
        static void Refresh(V9MatchWorld w)=>Check(w.PrepareDecision(),"observation");
        static void Pass(V9MatchWorld w)
        {
            int end=w.CurrentLegal.FindIndex(x=>x.Kind==PlayerActionKind.EndTurn);
            Check(end>=0 && w.Apply(end),"pass"); Refresh(w);
        }
        static IEnumerable<int> Rows(V9EncodedObservation o,int feature)=>Enumerable.Range(0,o.EntityCount)
            .Where(k=>o.EntityFeats[E*k+feature]==1);
        {
            var w=Start(); var s=w.State;
            var known=s.CreateEntity(10114110,ZoneRef.Board,0);
            s.MoveEntity(known,ZoneRef.Hand,0); Refresh(w); Pass(w);
            int returned=index.GetPlayRule(10114110);
            bool Seen()=>Rows(w.CurrentObs,79).Any(i=>w.CurrentObs.EntityRules[i]==returned);
            Check(returned>=0 && Seen(),"initial bounce");
            Pass(w); s.WriteCounter(0,s.Schema.Counter("pp"),10);
            foreach(var n in new[]{90011110,90072120})
            {
                var card=s.CreateEntity(n,ZoneRef.Hand,0); Refresh(w);
                int i=w.CurrentLegal.FindIndex(q=>q.Subject==card && q.Kind==PlayerActionKind.PlayCard);
                Check(i>=0 && w.Apply(i),"unrelated play"); Refresh(w);
            }
            Pass(w);
            Check(Seen() && Rows(w.CurrentObs,118).Any(i=>w.CurrentObs.EntityFeats[i*E+81]>0),"named losses erased history");
        }
        {
            var w=Start(); var s=w.State; var foe=s.Players[1];
            var def=roster[w.Deck1Index].Item2;
            int cid=def.Cards.First(x=>x.Item2==3).Item1;
            var evidence=new V9HandEvidence();
            float Expected()
            {
                var rows=new List<V9PublicState.Fact>();
                V9PublicState.AppendOppMetaPosterior(rows,s,0,new[]{(def,1d)},null,index,evidence);
                Check(rows.Count>0,"empty roster");
                return rows.Where(x=>x.Rule==index.GetPlayRule(cid)).Sum(x=>x.F0)*4;
            }
            float initial=Expected();
            var face=s.CardDefOf(cid);
            foe.PlayedThisMatch.Add(face);
            float one=Expected();
            foe.PlayedThisMatch.Add(face); foe.PlayedThisMatch.Add(face);
            Check(initial>one && one>0 && Expected()==0,"three copies still appear available");
            var body=s.CreateEntity(cid,ZoneRef.Board,1); int first=s.EventLog.Count;
            s.MoveEntity(body,ZoneRef.Hand,1);
            s.EmitEvent(new VmEvent{Kind=CoreEvent.OnPlay,Subject=EntityRef.From(body),PlayerId=1});
            evidence.Observe(s,1,first,1,first);
            Check(evidence.ReplayCredit(cid)==1 && Expected()>0,"public replay double debit");
            string name="the Apocalypse Deck";
            s.ReplaceDeck(1,name,pool.DeckDefs.Expand(name).ToArray()); Refresh(w);
            int[] counts=Rows(w.CurrentObs,83).Select(i=>(int)(4*w.CurrentObs.EntityFeats[E*i+62])).Order().ToArray();
            Check(counts.SequenceEqual(new[]{1,3,3,3}) && Rows(w.CurrentObs,83).All(i=>w.CurrentObs.EntityRules[i]>=0),
                "public named composition");
            var before=w.CurrentObs; foe.Deck.Reverse(); Refresh(w);
            Check(before.EntityFeats.SequenceEqual(w.CurrentObs.EntityFeats),"hidden named order");
        }
        {
            var w=Start(); var s=w.State;
            var unit=s.CreateEntity(90011110,ZoneRef.Board,0);
            var other=s.CreateEntity(90072120,ZoneRef.Board,0);
            var hand=s.CreateEntity(90072110,ZoneRef.Hand,0);
            hand.FusedKinds.Add(90072120);
            unit.Traits.Add(s.Schema.Trait("亡者"));
            unit.TempModifiers.Add(new TemporaryModifier{IsCostMod=true,Cost=-2,
                Duration=DurationKind.UntilEndOfNextOwnTurn,ExpiresAtOwnTurn=4});
            unit.KeywordValues[s.Schema.Keyword("damage_taken_bonus")]=2;
            unit.Keywords.Add(s.Schema.Keyword("ignores ward"));
            hand.Counters[s.Schema.Counter("skybound_gauge")]=12;
            s.WriteCounter(1,s.Schema.Counter("mode_count"),2);
            var grants=graph.Operators.Where(o=>o.GrantTemplate!=null).ToList();
            Check(grants.Count>=2,"grants not compiled");
            foreach(var op in grants) s.GrantAbility(unit,op.GrantTemplate);
            Refresh(w);
            var o=w.CurrentObs; int off=E*s.Players[0].Hand.Count;
            Check(o.EntityFeats[off+111]==1 && o.EntityFeats[off+92]==.2f && o.EntityFeats[off+93]==1 &&
                o.GlobalVec[97]==.5f && o.EntityFeats[E*s.Players[0].Hand.IndexOf(hand)+91]==.8f,"live state");
            Check(Rows(o,115).Any(i=>o.EntityFeats[i*E+15]==o.EntityFeats[off+15] &&
                o.EntityFeats[i*E+21]==4/12f && o.EntityFeats[i*E+31]==-.2f),"modifier binding");
            Check(Rows(o,116).Select(i=>o.EntityRules[i]).Order().SequenceEqual(
                grants.Select(g=>index.GetOperatorRule(g.OperatorId)).Order()),"grant copies");
            Check(Rows(o,117).Any(i=>o.EntityRules[i]==index.GetPlayRule(90072120)),"material history");
            unit.BoardEntryOrder=other.BoardEntryOrder+1; Refresh(w);
            Check(w.CurrentObs.EntityFeats[off+90]!=o.EntityFeats[off+90],"entry order");
        }
        {
            // Actual alternate face and activation (not in the 14-deck closure).
            const int id=10962120;
            var g=V9RuleGraphCompiler.Compile(pool,new[]{id});
            var ix=V9RuleGraphExporter.BuildIndexOnly(g);
            var w=Start(g,ix); var s=w.State; s.WriteCounter(0,s.Schema.Counter("pp"),1);
            var card=s.CreateEntity(id,ZoneRef.Hand,0); Refresh(w);
            int i=w.CurrentLegal.FindIndex(q=>q.Subject==card && q.Kind==PlayerActionKind.PlayCard);
            Check(i>=0,"crystal play");
            int alt=w.CurrentObs.ActionRules[i];
            Check(alt>=0 && alt!=ix.GetPlayRule(id) && w.Apply(i),"crystal play operator");
            s.WriteCounter(0,s.Schema.Counter("pp"),3); Refresh(w);
            i=w.CurrentLegal.FindIndex(q=>q.Subject==card && q.Kind==PlayerActionKind.EngageAmulet);
            Check(i>=0 && w.CurrentObs.EntityRules[w.CurrentObs.SubjectIdx[i]]==alt &&
                w.CurrentObs.ActionRules[i]>=0 && w.CurrentObs.ActionRules[i]!=alt,"crystal activation");
            int before=s.ReadEntityCounter(card,s.Schema.Counter("countdown"));
            Check(w.Apply(i) && s.ReadEntityCounter(card,s.Schema.Counter("countdown"))==before-1,"crystal execution");
        }
        {
            // Grant the real engage body through a fixture rule. Confirm the ability
            // is joined on the cloned engine template, not the base owner's play.
            var granted=pool.AllCards[10962120].CrystallizeDef.Abilities.Single(x=>x.Trigger.Event==CoreEvent.OnEngage);
            var mini=new CardPoolRuntime{Schema=pool.Schema,DeckDefs=pool.DeckDefs};
            mini.RegisterCompiledCard(new CardDef{CardId=1,Kind=CardKind.Spell,Abilities=new[]{new AbilityDef{
                Trigger=TriggerSpec.Of(CoreEvent.OnPlay),Body=new EffectNode[]{new GrantAbilityNode{
                    Granted=granted,Target=TargetSpec.Self}}}}});
            var g=V9RuleGraphCompiler.Compile(mini); var ix=V9RuleGraphExporter.BuildIndexOnly(g);
            var w=Start(g,ix); var s=w.State; s.WriteCounter(0,s.Schema.Counter("pp"),3);
            var host=s.CreateEntity(pool.AllCards.Values.First(c=>c.Kind==CardKind.Amulet &&
                !c.Abilities.Any(t=>t.Trigger.Event==CoreEvent.OnEngage)).CardId,ZoneRef.Board,0);
            s.GrantAbility(host,granted); Refresh(w);
            int i=w.CurrentLegal.FindIndex(q=>q.Kind==PlayerActionKind.EngageAmulet && q.Subject==host);
            Check(i>=0 && ix.GetGrantRule(granted)>=0 && w.CurrentObs.ActionRules[i]==ix.GetGrantRule(granted),
                "runtime activation rule");
        }
        {
            var w=Start(); var s=w.State;
            var vm=w.Runner.Vm;
            var scope=new VmScope{Controller=0,Owner=ZoneScope.Self};
            var one=s.CreateEntity(90011110,ZoneRef.Board,1);
            var two=s.CreateEntity(90011110,ZoneRef.Board,1);
            one.Life=two.Life=one.MaxLife=two.MaxLife=8;
            vm.PushBody(new EffectNode[]{new DealDamageNode{Target=TargetSpec.ChooseInZone(ZoneRef.Board,ZoneScope.Opponent,2),
                OrderedAmounts=new[]{1,3}}},scope);
            vm.StepUntilBlocked(); Refresh(w);
            int a=V9MatchWorld.FindChoice(w.CurrentPromptMenu,new[]{one.EntityId,two.EntityId});
            int b=V9MatchWorld.FindChoice(w.CurrentPromptMenu,new[]{two.EntityId,one.EntityId});
            Check(a>=0 && b>=0 && a!=b && w.CurrentObs.LegalFeats[b*L+28]==1 && w.Apply(b) &&
                one.Life==5 && two.Life==7,"ordered damage");
        }
        {
            var w=Start(); var s=w.State; var vm=w.Runner.Vm;
            vm.PushBody(new EffectNode[]{new SpawnCardNode{SourceKind=CardSourceKind.PoolQuery,
                CopyFrom=TargetSpec.ChooseInZone(ZoneRef.CardPool,ZoneScope.Self,2),OfferCount=3,
                ToZone=ZoneRef.Hand,Count=NumExpr.Const(2)}},new VmScope{Controller=0,Owner=ZoneScope.Self});
            vm.StepUntilBlocked(); Refresh(w);
            Check(w.CurrentPrompt?.Kind==ChoiceKind.DiscoverCard && w.ActionCount==6,"discover permutations");
            var picked=w.CurrentPromptMenu.Choices[^1]; var o=w.CurrentObs;
            Check(o.MaterialPtr[^1]==12 && Rows(o,121).Count()==3 &&
                o.MaterialIdx.TakeLast(2).Distinct().Count()==2 && w.Apply(w.ActionCount-1) &&
                s.Players[0].Hand.TakeLast(2).Select(x=>x.Def.CardId).SequenceEqual(picked),"all discover products");
        }
        {
            var w=Start(); var s=w.State;
            var t=new V9SeatTracker(0,extended:true);
            var shown=s.CreateEntity(90011110,ZoneRef.Board,1);
            var hidden=s.Players[1].Hand[0];
            int first=s.EventLog.Count;
            s.EmitEvent(new VmEvent{Kind=CoreEvent.OnSelectMode,PlayerId=1});
            foreach(var e in new[]{shown,hidden})
            {
                s.EmitEvent(new VmEvent{Kind=CoreEvent.OnBuff,PlayerId=1,Subject=EntityRef.From(e),Amount=2,SecondaryAmount=1});
                s.EmitEvent(new VmEvent{Kind=CoreEvent.OnKeywordModified,PlayerId=1,Subject=EntityRef.From(e),Amount=-1,CounterName="barrier"});
                s.EmitEvent(new VmEvent{Kind=CoreEvent.OnTransform,Subject=EntityRef.From(e)});
            }
            t.ObserveKernel(s,first,index);
            Check(t.Events.Count==4 && t.Events.Select(r=>r[30]).SequenceEqual(new[]{.25f,.5f,1f,.75f})
                && t.EventSubjectRules[0]==-1 && t.EventSubjectRules.Skip(1).All(k=>k==index.GetPlayRule(90011110)),
                "public event type or concealed mutation leaked");
            for(int i=0;i<200;i++) t.RecordVisibleEvent(0,2,1,null,null,0,0,0,0,0,0,false,false);
            var obs=V9ObservationEncoder.EncodeMainPhase(s,0,w.CurrentLegal,t,graph,index);
            Check(obs.EventCount==204 && obs.EventFeats[30]==.25f && obs.EventSubjectRules[3]==index.GetPlayRule(90011110),
                "full trace lost a pre-window receipt");
        }
        {
            var w=Start(); Pass(w);
            var s=w.State; var turn=w.Runner.Turns;
            var player=s.Players[1];
            var prev=(player.UsedEarlyExtraPp,player.UsedLateExtraPp,player.BonusPp,player.UsedExtraPpThisTurn);
            Check(turn.CanUseExtraPp(1) && turn.UseExtraPp(1) && turn.CanCancelExtraPp(1)
                && turn.UseExtraPp(1) && prev==(player.UsedEarlyExtraPp,player.UsedLateExtraPp,
                    player.BonusPp,player.UsedExtraPpThisTurn),"unspent extra PP cancellation");
            var m=Start(); var state=m.State;
            state.WriteCounter(0,state.Schema.Counter("pp"),10);
            state.CreateEntity(10114110,ZoneRef.Board,1);
            var host=state.CreateEntity(10112210,ZoneRef.Board,0);
            state.CreateEntity(10114110,ZoneRef.Board,0); Refresh(m);
            int ix=m.CurrentLegal.FindIndex(q=>q.Kind==PlayerActionKind.EngageAmulet && q.Subject==host);
            int before=state.ReadCounter(0,state.Schema.Counter("pp"));
            Check(ix>=0 && m.Apply(ix) && m.Runner.PendingChoice?.CanCancel==true
                && m.Runner.CancelPendingChoice() && !host.EngagedThisTurn &&
                state.ReadCounter(0,state.Schema.Counter("pp"))==before,"preflight cancellation");
        }
        Console.WriteLine("[V9-Exposure] PASS | two unrelated plays, copies/replay, public replacement, live facts, printed/granted engage, ordered damage, 3P2 discover, 204 receipts, preflight & unused PP cancel");
    }
}
