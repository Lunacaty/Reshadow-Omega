using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// Engine counterexamples only. No training data and no production card-specific decisions.
internal static class V9AuditContract
{
    static void Check(bool ok,string why) { if(!ok) throw new InvalidDataException("V9 counterexample: "+why); }

    internal static void Run(CardPoolRuntime pool,
        List<(string DeckKey,ConstructedDeck Deck,EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,V9RuleGraphIndex index)
    {
        V9MatchWorld Main(V9RuleGraph rules=null,V9RuleGraphIndex ri=null)
        {
            var w=new V9MatchWorld(pool,roster,rules??graph,ri??index,224,20261214,extended:true);
            for(int i=0;i<2;i++) Check(w.PrepareDecision() && w.CurrentIsMulligan && w.Apply(0),"mulligan");
            Check(w.PrepareDecision() && !w.CurrentIsMulligan,"main");
            return w;
        }
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        {
            int Train(int seed,int parent) => V9WaveServer.ParentSeed(V9WaveServer.Domain("train","handoff"),seed,parent);
            int Eval(int seed,int parent) => V9WaveServer.ParentSeed(V9WaveServer.Domain("eval","natural"),seed,parent);
            // Old affine Int32 schedule reused cell 2 and all 80 cards here. A different
            // key produced a zero seed, which the Kernel deliberately randomizes.
            Check(Train(20262223,0)!=Eval(1924812509,394) && Train(-10174747,0)>0
                && V9WaveServer.ParentSeed(0,1025852721,0,true)>0,"overlapping or nondeterministic seed");
            var seeds=new HashSet<int>();
            foreach(var (split,waveMode) in new[] {("train","search_distill"),("train","exit_curve"),("val","natural"),("eval","natural")})
            foreach(bool forked in new[]{false,true})
            for(int i=0;i<9408;i++)
            {
                int domain=V9WaveServer.Domain(split,waveMode);
                int actual=V9WaveServer.ParentSeed(domain,20261214,i,forked);
                Check(actual>0 && seeds.Add(actual),"overlapping random schedule");
            }
            Check(V9WaveServer.Domain("train","handoff")==V9WaveServer.Domain("train","search_distill")
                && V9WaveServer.Domain("eval","natural")==V9WaveServer.Domain("eval","exit_curve"),"paired schedules");
            string Deal(int s) => V9WaveServer.OpeningCommitment(new V9MatchWorld(pool,roster,graph,index,2,s),s);
            Check(Deal(Train(-10174747,0))==Deal(Train(-10174747,0)), "opening replay");
        }
        {
            // Probe repeated seats using the actual 16-way opening and guide, without
            // playing 2,176 games. Regeneration of a fresh parent must be deterministic.
            var w = new V9MatchWorld(pool, roster, graph, index, 24, 314159, extended:true);
            Check(w.PrepareDecision() && w.CurrentIsMulligan && w.ActionCount == 16, "opening menu");
            int Select(int cycle)
            {
                var g = new V9Guide(graph, w.CurrentActor,
                    V9WaveServer.GuideSeed(1729, cycle*272), 0, 0);
                return g.SuggestExploreAlternative(w,-1);
            }
            var draws = Enumerable.Range(0,8).Select(Select).ToArray();
            Check(draws.Distinct().Count()>=4 && draws.SequenceEqual(Enumerable.Range(0,8).Select(Select)),
                "alternative locked to schedule low bits");
            var chooser = new V9Guide(graph,w.CurrentActor,1189,0,0);
            Check(Enumerable.Range(0,16).Select(_=>chooser.SuggestExploreAlternative(w,-1)).Distinct().Count()==16
                && chooser.SuggestExploreAlternative(w,7)!=7, "alternative rotation / exclusion");
            while (!w.Stopped && (w.CurrentIsMulligan || w.Runner.IsWaitingForInput || w.ActionCount<=1))
                Check(w.Apply(0) && w.PrepareDecision(), "public control opening");
            var retained = w.CurrentObs;
            int n = w.StepsTaken;
            // Synthetic differential test on a private fixture only: change one non-public
            // engine counter, leave the observation, decision menu and whole state untouched.
            var counter = typeof(V9MatchWorld).GetProperty(nameof(V9MatchWorld.StepsTaken));
            float[] baseline = null;
            int first = -1;
            for (int i=0; i<4; i++)
            {
                counter.SetValue(w,n+i);
                var g = new V9Guide(graph, w.CurrentActor,4242,0,0);
                var (_, q) = g.EstimateActionQValues(w,new[]{0,1},2);
                int action = g.SuggestAction(w,-1,false);
                if (i==0) { first=action; baseline=q; }
                Check(ReferenceEquals(retained,w.CurrentObs) && q.Length==2 && q.SequenceEqual(baseline)
                    && first>=0 && action==first,"private step count affected public planning");
            }
            Console.WriteLine($"[V9-Decision] opening={string.Join(',',draws)}, private-clock=4/4 action={first}, Q={string.Join(',',baseline)}");
        }
        int passive=0;
        foreach(var op in graph.Operators.Where(x=>!x.IsCoreEngineRule && x.CardKind is CardKind.Crest or CardKind.Faith))
        {
            int key=op.CardKind==CardKind.Faith ? index.GetFaithRule(op.CardId) : index.GetCrestRule(op.CardId);
            Check(key>=0 && key!=index.GetPlayRule(op.CardId) && key==index.GetOperatorRule(op.OperatorId),
                "passive operator");
            Check(op.Edges.Any(e=>e.FieldPath=="passive_face_present") &&
                !op.Edges.Any(e=>e.FieldPath is "self.hand_card" or "self.combo+1" or "self.pp"),"passive charged as played");
            passive++;
        }
        Check(passive>=1,"no passive coverage");

        {
            var w=Main(); var s=w.State; int a=w.CurrentActor,b=1-a;
            var me=s.Players[a]; var foe=s.Players[b];
            var t=new V9SeatTracker(a,roster[a==0 ? w.Deck0Index : w.Deck1Index].Deck.Cards
                .SelectMany(x=>Enumerable.Repeat(x.cardId,x.Item2)),true);
            t.ResetOpening(s);
            void Record(Action op) { int start=s.EventLog.Count; op(); t.ObserveKernel(s,start,index); }
            var direct=me.Deck.First(e=>e.Def.Kind==CardKind.Follower);
            Record(()=>s.MoveEntity(direct,ZoneRef.Board,a));
            Check(t.DeckView(s).All(row=>row.Known && row.Remaining==me.Deck.Count(x=>x.Def.CardId==row.Card)),"deck directly summoned");
            Record(()=>s.MoveEntity(me.Deck[0],ZoneRef.Hand,a));
            Record(()=>s.DrawCards(a,1));
            var flow=t.Events.Where(e=>e[14]==1).Select(e=>e[28]).ToArray();
            Check(flow.SequenceEqual(new[]{0.5f,0.25f}),"tutor/draw multiplicity "+string.Join(",",flow));
            Check(t.DeckView(s).All(row=>row.Known && row.Remaining==me.Deck.Count(x=>x.Def.CardId==row.Card)),"tutor/draw ledger");
            var shown=s.CreateEntity(direct.Def.CardId,ZoneRef.Board,b);
            void Damage(RuntimeEntity obj) => Record(()=>s.EmitEvent(new VmEvent{
                Kind=CoreEvent.OnDamaged,Subject=EntityRef.From(me.Leader),Object=EntityRef.From(obj),Amount=1,PlayerId=a}));
            Check(index.GetPlayRule(foe.Hand[0].Def.CardId)>=0,"hidden face must be in graph");
            Damage(foe.Hand[0]); Check(t.EventTargetRules[^1]==-1,"hidden damage source");
            Damage(shown); Check(t.EventTargetRules[^1]==index.GetPlayRule(direct.Def.CardId),"public damage source");
            Record(()=>s.BanishEntity(shown));
            Check(t.Events.Any(e=>e[13]==1 && e[16]==-1 && e[28]==0.30f),"opposing banish");
            var returned=s.CreateEntity(direct.Def.CardId,ZoneRef.Board,b);
            Record(()=>s.MoveEntity(returned,ZoneRef.Hand,b));
            Check(t.Events.Any(e=>e[13]==1 && e[16]==-1 && e[28]==0.60f),"opposing return");
            Check(w.PrepareDecision(),"public hand observation");
            int slot=foe.Hand.IndexOf(returned);
            Check(slot>=0 && !returned.IsRevealed && w.PublicOpponentSlots()[slot].KnownCardId==direct.Def.CardId,
                "public bounce lost from slot ledger");
            var verify=new V9BackwardSolver(graph,w.PublicOpponentSlots());
            foreach(int seed in new[]{43,71,243})
            {
                var sample=V9Guide.DeterminizePublicState(w,a,seed);
                Check(sample.Players[b].Hand[slot].Def.CardId==direct.Def.CardId &&
                    verify.SampleForVerification(sample,a,seed+1).Players[b].Hand[slot].Def.CardId==direct.Def.CardId,
                    "teacher replaced public bounce");
            }
            var original=V9Guide.DeterminizePublicState(w,a,530).Players[a].Deck.Select(e=>e.EntityId).ToArray();
            me.Deck.Reverse();
            Check(original.SequenceEqual(V9Guide.DeterminizePublicState(w,a,530).Players[a].Deck.Select(e=>e.EntityId)),
                "same-face duplicate order leak");
            for(int i=0;i<205;i++) t.RecordVisibleEvent(a,1,2,null,null,0,0,0,0,0,0,false,false,i,-1);
            Check(t.Events.Count==192 && t.EventSubjectRules.Count==192 && t.EventTargetRules.Count==192
                && t.EventSubjectRules[0]==13 && t.EventSubjectRules[^1]==204,"ring alignment");
            int oldCount=t.Archive.Count;
            var clone=t.Clone();
            Check(oldCount>=13 && t.Archive[^13].Subject==0 && clone.Archive[^1].Subject==12,"history outside hot ring");
            clone.RecordVisibleEvent(a,2,2,null,null,0,0,0,0,0,0,false,false,205,-1);
            Check(clone.Archive.Count==oldCount+1 && t.Archive.Count==oldCount && clone.Archive[^1].Subject==13,
                "fork history attached to wrong branch");
        }
        {
            var w=Main(); var s=w.State; int a=w.CurrentActor;
            var key=s.Schema.Counter("earth_sigil"); s.WriteCounter(a,key,3);
            var f=s.CreateEntity(10114110,ZoneRef.Board,a);
            f.EnteredTurn=s.PlayerTurnNumber(a); f.IsEvolved=true;
            var body=s.CreateEntity(10114110,ZoneRef.Board,1-a);
            var sym=SymbolicWorldState.FromObservableState(s,a,graph);
            var nearer=sym.Clone(); nearer.EnemyLeaderLife=1; nearer.Combo+=6; nearer.Pp++;
            var key0=new TaskBucketKey(V9TerminalMode.EnemyLeaderZero,1,0);
            var key1=new TaskBucketKey(V9TerminalMode.DirectEffectWin,1,0);
            int Rank(SymbolicWorldState state,TaskBucketKey bucket) =>
                V9BackwardSolver.ScoreTaskPriority(new V9BackwardTask{State=state,Bucket=bucket}).Phase;
            Check(Rank(nearer,key0)==Rank(sym,key0),"nonterminal damage priority");
            nearer.SelfEffectWin=true;
            Check(Rank(nearer,key1)<Rank(nearer,key0) && Rank(nearer.Clone(),key1)==Rank(nearer,key1),
                "effect win aliased to lethal");
            var marked=sym.Clone(); marked.SelfHasVictoryCard=true; marked.SelfDeckCount=0;
            var deckWin=new TaskBucketKey(V9TerminalMode.VictoryCardDeckOut,1,0);
            Check(V9BackwardSolver.RouteTerminalBucket(sym,marked,key0.TerminalMode)==deckWin.TerminalMode
                && Rank(marked,deckWin)==Rank(sym,key0),"empty deck is not yet a winning draw");
            marked.SelfDeckCount--;
            Check(Rank(marked,deckWin)<Rank(sym,key0),"missed victory draw");
            var outOfCards=sym.Clone(); outOfCards.EnemyDeckCount=-1;
            Check(V9BackwardSolver.RouteTerminalBucket(sym,outOfCards,key0.TerminalMode)==V9TerminalMode.OpponentDeckOut
                && V9BackwardSolver.RouteTerminalBucket(sym,nearer,key0.TerminalMode)==V9TerminalMode.DirectEffectWin,
                "shared prefix lost a terminal branch");
            Check(sym.EarthSigil==3 && sym.EarthSigil==s.ReadCounter(a,key),"earth stack counted twice");
            var token=sym.Entities.Single(e=>e.Id.EntityId==f.EntityId);
            Check(token.CanAttackFollower && !token.CanAttackLeader
                && w.Runner.Combat.CanAttack(f,body,out _) && !w.Runner.Combat.CanAttack(f,s.Players[1-a].Leader,out _),
                "fresh evolved rush");
            Check(w.PrepareDecision(),"posterior");
            string before=JsonSerializer.Serialize(w.CurrentObs);
            body.IsOriginFromDeck=!body.IsOriginFromDeck;
            body.OriginalDef=s.Players[1-a].Hand[0].Def;
            Check(w.PrepareDecision() && before==JsonSerializer.Serialize(w.CurrentObs),"concealed origin leak");
        }

        const int face=90021310, mode=10852310;
        var expanded=V9RuleGraphCompiler.Compile(pool,graph.CompiledCards.Keys.Concat(new[]{face,mode,10114110}).Distinct().ToArray(),0);
        var keys=V9RuleGraphExporter.BuildIndexOnly(expanded);
        V9MatchWorld Fixture()
        {
            var w=Main(expanded,keys); var s=w.State; int a=w.CurrentActor;
            foreach(string c in new[]{"max_pp","pp"}) s.WriteCounter(a,s.Schema.Counter(c),10);
            s.Players[a].Hand.Clear();
            return w;
        }
        {
            var w=Fixture(); var s=w.State; int a=w.CurrentActor;
            var card=s.CreateEntity(mode,ZoneRef.Hand,a);
            Check(w.PrepareDecision(),"mode play"); var solver=new V9BackwardSolver(expanded);
            var r=solver.Solve(w.Runner,a,1,0);
            var variants=solver.UnresolvedBudgetTasks.Where(t=>t.PendingPlay==card.EntityId)
                .Select(t=>string.Join(",",t.Modes.Single())).Distinct().Order().ToArray();
            int i=w.CurrentLegal.FindIndex(q=>q.Kind==PlayerActionKind.PlayCard && q.Subject==card);
            Check(i>=0 && w.Apply(i) && w.PrepareDecision() && w.CurrentPrompt?.Kind==ChoiceKind.SelectMode,"mode prompt");
            var actual=w.CurrentPromptMenu.Choices.Select(q=>string.Join(",",q)).Order().ToArray();
            Check(r.Accounting.BackwardExpansions==1 && actual.Length==6 && actual.SequenceEqual(variants),
                "budgeted mode frontier "+string.Join(";",variants)+" vs "+string.Join(";",actual));
        }
        {
            var w=Fixture(); var s=w.State; int a=w.CurrentActor;
            var card=s.CreateEntity(face,ZoneRef.Hand,a);
            var foe=s.Players[1-a]; foe.Leader.Life=1;
            var decoy=s.CreateEntity(10114110,ZoneRef.Board,1-a); decoy.Life=20; decoy.Attack=20;
            Check(w.PrepareDecision(),"face play"); var guide=new V9Guide(expanded,a,1207,120,0);
            int play=guide.SuggestAction(w,-1,forceSolver:true);
            Check(play>=0 && w.CurrentLegal[play].Subject==card && guide.ProposalsFound==1,"face candidate");
            var reversed=w.CurrentLegal.AsEnumerable().Reverse().ToList();
            Check(V9Guide.RebindPublicAction(reversed,w.CurrentLegal[play])==reversed.Count-1-play,
                "sampled menu reorder");
            reversed.RemoveAt(reversed.Count-1-play);
            Check(V9Guide.RebindPublicAction(reversed,w.CurrentLegal[play])==-1,"missing action substituted");
            Check(w.Apply(play) && w.PrepareDecision() && w.CurrentPrompt?.Kind==ChoiceKind.SelectTarget,"face prompt");
            int exact=w.CurrentPromptMenu.Find(new[]{foe.Leader.EntityId});
            int fallback=V9Guide.SelectPublicPendingChoiceIndex(w.CurrentPrompt,w.CurrentPromptMenu,s,a,w.Runner);
            int bound=guide.SuggestAction(w,-1);
            Check(exact>=0 && bound==exact && fallback==exact && guide.RebindsSucceeded==1,"face binding "+exact+"/"+bound+"/"+fallback);
            Check(w.Apply(bound) && w.Runner.Winner()==a,"verified play did not win");
        }
        int promoted;
        {
            var w=Fixture(); var s=w.State; int a=w.CurrentActor;
            // Two independent copies matter: a failed "lethal" is a valid
            // shield-breaking prefix. Neither of the two one-step answers suffices.
            s.CreateEntity(face,ZoneRef.Hand,a); s.CreateEntity(face,ZoneRef.Hand,a).Cost=0;
            var enemy=s.Players[1-a].Leader;
            enemy.Life=1;
            enemy.Keywords.Add(s.Schema.Keyword("barrier"));
            Check(w.PrepareDecision(),"barrier menu");
            var solver=new V9BackwardSolver(expanded);
            var r=solver.Solve(w.Runner,a,60,0);
            promoted=solver.RecoveryPromotions;
            Check(r.Solved && r.VerifiedPrefix.Count==2 && r.Accounting.RefinementCount>0 && promoted>0,
                $"barrier repair: solved={r.Solved}, promoted={promoted}, steps={r.VerifiedPrefix.Count}, errors="+
                string.Join(";",r.Refinements.Take(4).Select(q=>q.FailureReason)));
            var staged=new V9BackwardSolver(expanded);
            var early=staged.Solve(w.Runner,a,1,0);
            var late=staged.Solve(w.Runner,a,59,0,resumeExistingQueue:true);
            Check(!early.Solved && late.Solved &&
                late.Accounting.BackwardExpansions+1==r.Accounting.BackwardExpansions &&
                late.VerifiedPrefix.Select(e=>e.SubjectEntityId).SequenceEqual(r.VerifiedPrefix.Select(e=>e.SubjectEntityId)),
                "resume lost queue order");
        }
        CheckMechanisms(pool,roster,graph,index);
        Console.WriteLine($"[V9-Contract 8] PASS | passive={passive}, direct+tutor+draw, hidden/public, banish/return, belief=3/3, witness=3/3, menu reorder + missing, ring=192, earth=3, rush, modes=6/6, bound leader, resume=1+59, CEGAR promoted={promoted}");
    }

    // Engine fixtures only: no optimizer, teacher targets, corpus or skill claims.
    private static void CheckMechanisms(CardPoolRuntime pool,
        List<(string DeckKey,ConstructedDeck Deck,EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,V9RuleGraphIndex index)
    {
        V9MatchWorld Deal(int deck)
        {
            var w=new V9MatchWorld(pool,roster,graph,index,deck*28,314159,extended:true);
            for(int i=0;i<2;i++) Check(w.PrepareDecision() && w.Apply(0),"fixture opening");
            var s=w.State;
            foreach(var h in s.Players[0].Hand.ToArray()) s.MoveEntity(h,ZoneRef.Deck,0);
            foreach(var c in new[]{"pp","max_pp"}) s.WriteCounter(0,s.Schema.Counter(c),10);
            return w;
        }
        static void Step(V9MatchWorld w,V9IsolatedMechanismTracker t,Predicate<PlayerAction> pick,
                         params int[] selected)
        {
            Check(w.PrepareDecision(),"fixture decision");
            int j=w.CurrentPrompt==null ? w.CurrentLegal.FindIndex(pick) :
                w.CurrentPromptMenu.Choices.FindIndex(ids=>ids.Length==selected.Length && selected.All(ids.Contains));
            Check(j>=0,"missing fixture move");
            if(w.CurrentActor==0)
            {
                t.ObserveBeforeOwnerAction(w,j);
                Check(w.Apply(j),"fixture owner apply");
                t.ObserveAfterOwnerAction(w);
            }
            else Check(w.Apply(j),"fixture other apply");
        }
        static Predicate<PlayerAction> Play(RuntimeEntity e) => x=>x.Kind==PlayerActionKind.PlayCard && x.Subject==e;
        static Predicate<PlayerAction> Attack(RuntimeEntity e) =>
            x=>x.Kind==PlayerActionKind.Attack && x.Subject==e && x.Target?.Zone==ZoneRef.Leader;
        foreach(bool priorDamage in new[]{false,true})
        {
            var w=Deal(8); var s=w.State; var t=new V9IsolatedMechanismTracker(0,8);
            var old=s.CreateEntity(10113140,ZoneRef.Board,0); old.EnteredTurn=0;
            int firstEntry=old.EntrySerial;
            var back=s.CreateEntity(10012310,ZoneRef.Hand,0);
            s.WriteCounter(0,s.Schema.Counter("combo"),19);
            if(priorDamage)
            {
                var oldAttack=s.CreateEntity(90011110,ZoneRef.Board,0); oldAttack.EnteredTurn=0;
                Step(w,t,Attack(oldAttack));
            }
            Step(w,t,Play(back));
            Step(w,t,null,old.EntityId);
            Step(w,t,Play(old));
            Step(w,t,Attack(old));
            var stats=new V9IsolatedMechanismStats();
            t.CommitOnFinish(stats,w.Score(0));
            Check(w.Score(0)==1 && old.EntrySerial!=firstEntry &&
                stats.RoachOldBoardMixedWins==(priorDamage?1:0) && stats.RoachBurstFrom20==(priorDamage?0:1),
                "old attacker and replayed insect conflated: "+JsonSerializer.Serialize(t.Snapshot()));
        }
        foreach(int deck in new[]{4,12})
        {
            var w=Deal(deck); var s=w.State; var t=new V9IsolatedMechanismTracker(0,deck);
            var rep=s.CreateEntity(10104120,ZoneRef.Hand,0);
            var spell=s.CreateEntity(10134310,ZoneRef.Hand,0); spell.Cost=0;
            Step(w,t,Play(rep)); Step(w,t,Play(spell));
            var snap=JsonSerializer.SerializeToElement(t.Snapshot());
            Check(snap.GetProperty("draws").GetInt32()==5 && snap.GetProperty("replacement").GetBoolean()
                && snap.GetProperty("regular_at_replacement").GetInt32()==10 && !snap.GetProperty("from20").GetBoolean(),
                "hybrid / pure replacement receipt");
            var stats=new V9IsolatedMechanismStats();
            t.CommitOnFinish(stats,null);
            Check(stats.UnknownGames==1 && stats.HybridUnknown==(deck==4?1:0) &&
                  stats.PureSpellboostUnknown==(deck==12?1:0),"unknown denominator");
        }
        foreach(bool later in new[]{false,true})
        {
            var w=Deal(13); var s=w.State; var t=new V9IsolatedMechanismTracker(0,13);
            var src=s.CreateEntity(90072110,ZoneRef.Hand,0);
            var other=s.CreateEntity(90072110,ZoneRef.Hand,0);
            var fuel=s.CreateEntity(90071210,ZoneRef.Hand,0);
            var copy=s.CreateEntity(10172320,ZoneRef.Hand,0);
            Step(w,t,x=>x.Kind==PlayerActionKind.FuseCards && x.Subject==src &&
                       x.Materials.Count==1 && x.Materials[0]==fuel);
            if(later) for(int i=0;i<2;i++) Step(w,t,x=>x.Kind==PlayerActionKind.EndTurn);
            Step(w,t,Play(copy));
            Step(w,t,null,src.EntityId,other.EntityId);
            var snap=JsonSerializer.SerializeToElement(t.Snapshot());
            Check(snap.GetProperty("copied_held").GetBoolean() && snap.GetProperty("copied_later").GetBoolean()==later &&
                  snap.GetProperty("multi_choices").GetArrayLength()==1 && !snap.GetProperty("spent_original").GetBoolean(),
                  "copy timing or original fate: "+snap);
        }
        Console.WriteLine("[V9-Mechanisms] PASS | bounce replay vs old-board, hybrid vs pure five-draw, immediate vs deferred copy");
    }
}
