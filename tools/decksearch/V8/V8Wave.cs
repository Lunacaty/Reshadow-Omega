using System.Runtime.InteropServices;
using System.IO.Compression;
using System.Text;
using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;
using static ShadowverseFan.DeckSearch.V8.V8WaveEncoder;

namespace ShadowverseFan.DeckSearch.V8;

// Parallel lockstep games. A lane is a complete engine instance; only the current
// actor's observation is serialized, never its opponent's memory or route tapes.
// Finished outcomes travel in a physically separate result vector. A failed
// submission is explicitly unresolved and cannot produce a learning target.
internal static class V8Wave
{
    internal sealed class Lane
    {
        internal readonly int Id, Cell, Seed, Limit;
        internal MatchRunner Runner;
        internal V8Prospect Prospect;
        internal V8Ballot Ballot;
        internal V8DeferredLine Deferred;
        internal int PerspectiveSlot;
        // Offline training counterfactuals: follow the same self-visible
        // object through a transaction. Entity IDs never reach the actor.
        internal int Pivot=-1,Owner=-1;
        internal bool Transfer,SameOrigin,RepeatTransactions;
        private bool _considered;
        internal bool Reserve;
        private bool _pinned;
        internal bool Basket,Origin;
        internal V8Cohort Cohort;
        private int _inventoryTurn=-1;
        private HashSet<int> _visibleInventory;
        private Dictionary<int,int> _held;
        private void RetireMissing()
        {
            if(RepeatTransactions && _considered && !Runner.State.Players[Owner].Hand.Any(
                v=>v.EntityId==_subject && v.Def.CardId==_successor))
            {
                _considered=false;
                _subject=_successor=-1;
            }
            if(_held==null||_held.Count==0)return;
            var hand=Runner.State.Players[Owner].Hand;
            foreach(var entry in _held.ToArray())
                if(!hand.Any(v=>v.EntityId==entry.Key && v.Def.CardId==entry.Value))_held.Remove(entry.Key);
        }
        private void SetHeld(int bits)
        {
            if(!Reserve || Owner!=Actor || P!=null)throw new InvalidDataException("visible hand required");
            var current=View.VisibleEntities.Where(v=>v.IsSelf&&v.Zone=="hand").ToArray();
            if(current.Length>=24 || bits<0 || (bits>>current.Length)!=0)
                throw new InvalidDataException("unobservable basket objects");
            _held??=new();
            _held.Clear();
            for(int k=0;k<current.Length;k++)
                if((bits&(1<<k))!=0)_held.Add(current[k].EntityId,current[k].CardId);
        }

        // Act on one currently visible object only. The request is a menu
        // index, never a shuffled identifier. Once it leaves or transforms,
        // it cannot be followed into a hidden zone or recognized on redraw.
        internal void ReleaseReservation()
        {
            if(!Reserve || Basket || Transfer)throw new InvalidOperationException("Reservation scope");
            _pinned=false;_subject=_successor=-1;
        }
        internal void Pin(int index)
        {
            if(index<0)return;
            if(Basket){SetHeld(index);return;}
            if(!Reserve || Actor!=Owner || _pinned || P!=null || (uint)index>=Legal.Count)
                throw new InvalidDataException("Invalid reservation");
            var a=Legal[index];
            if(a.Kind!=PlayerActionKind.PlayCard || a.Subject==null ||
               !Runner.State.Players[Owner].Hand.Contains(a.Subject))
                throw new InvalidDataException("Reservation requires playable object");
            _subject=a.Subject.EntityId;_successor=a.Subject.Def.CardId;
            _pinned=true;
        }
        private void Exposures(Span<float> target)
        {
            // Each bit names an index in the actor's current visible hand,
            // matching the model's own-hand row order, not an engine id.
            var positions=new Dictionary<int,int>();
            foreach(var card in View.VisibleEntities)
                if(card.IsSelf && card.Zone=="hand")
                {
                    if(positions.Count>=23)throw new InvalidDataException("Hand visibility width");
                    positions.Add(card.EntityId,1<<positions.Count);
                }
            int Index(int? n) => n.HasValue?positions.GetValueOrDefault(n.Value):0;
            int held=0;
            if(Basket && _held!=null)
                foreach(var id in _held.Keys)held|=Index(id);
            // Track only the delta between two consecutive main decisions
            // actually observed by this seat, never a hidden draw queue.
            // A turn boundary invalidates the association. 10+10+1 bits
            // remain exact in the existing float32 side channel.
            if(Origin)
            {
                if(positions.Count>10)throw new InvalidDataException("Inventory delta width");
                int turn=Runner.State.PlayerTurnNumber(Actor),created=0;
                if(_inventoryTurn==turn && _visibleInventory!=null)
                    foreach(var entry in positions)
                        if(!_visibleInventory.Contains(entry.Key))created|=entry.Value;
                (_visibleInventory??=new()).Clear();
                _visibleInventory.UnionWith(positions.Keys);
                _inventoryTurn=turn;
                held|=(created<<10)|(1<<20);
            }
            for(int i=0;i<Legal.Count;i++)
            {
                var a=Legal[i];
                int bits=Index(a.Subject?.EntityId);
                if(a.Materials!=null)foreach(var card in a.Materials)bits|=Index(card.EntityId);
                target[2*i]=bits;
                if(Basket)target[2*i+1]=held;
            }
            Cohort?.Note(this,positions,target);
        }
        internal bool Tokenize => Main==Pivot || (Transfer && !_considered && Actor==Owner);
        private bool Pivotable => Main==Pivot || (Transfer && !_considered && Actor==Owner && Advisor.ProductTokens?.Any(n=>n>=2)==true);
        private int _subject=-1,_successor=-1;
        internal void Continuity(Span<float> target)
        {
            target.Clear();
            if(P!=null || Owner!=Actor)return;
            if(Reserve)Exposures(target);
            if(Deferred!=null){Deferred.Describe(this,target);return;}
            if(Basket || Cohort!=null)return;
            var live=Runner.State.Players[Owner].Hand
                .FirstOrDefault(v=>v.EntityId==_subject && v.Def.CardId==_successor);
            for(int i=0;i<Legal.Count;i++)
            {
                var a=Legal[i];
                if(Pivotable && Advisor.ProductTokens!=null)target[2*i]=Advisor.ProductTokens[i];
                if(live==null)continue;
                if(a.Subject?.EntityId==_subject)
                   target[2*i+1]=a.Kind==PlayerActionKind.PlayCard?1:2;
                else if(a.Materials?.Any(x=>x.EntityId==_subject)==true)target[2*i+1]=2;
            }
        }
        internal readonly bool Eval;
        internal int Branches;
        internal V8Reachability Advisor;
        internal V8TerminalNavigator Navigator;
        internal int ForkOwnerTurn=-1;
        internal long[] NavigationForecast;
        internal int Main, Choices, Reason, Actor, M;
        internal List<PlayerAction> Legal;
        internal V8PromptMenu Prompt;
        internal PendingChoice P;
        internal V8ActorStateSnapshot View;
        internal List<V8LegalActionFeat> Actions;
        internal readonly List<object> Traces = new();
        private readonly int[] _turns=new int[2], _startHp=new int[2];
        private bool _mull;
        // Evaluation forks start at an idle main phase and reuse the exact Wave menus.
        internal Lane(MatchRunner runner,int id=0)
        {
            if (runner.Phase != MatchPhase.Playing || runner.IsWaitingForInput)
                throw new InvalidOperationException("Expected idle play");
            Runner=runner;Id=id;
            Limit=2048;
        }
        internal Lane(CardPoolRuntime pool, List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> cards,
                      int id,int cell,int seed,int limit,bool eval)
        {
            Id=id;Cell=cell;Seed=seed;Limit=limit;Eval=eval;
            var d0=cards[cell/2/cards.Count];var d1=cards[cell/2%cards.Count];
            var s=pool.CreateBattleState(seed,pool.ToCardPoolView(),loadInstalledContent:false,captureBattleLogs:false);
            Runner=new MatchRunner(s);
            Runner.StartWithProfiles(cell%2,d0.Deck,d0.Profile,d1.Deck,d1.Profile);
        }
        internal bool Ready()
        {
            if(Reason!=0 || Runner.Phase==MatchPhase.Finished)return false;
            var s=Runner.State;
            if(Main>=Limit || Choices>Limit){Reason=1;return false;}
            _mull=false; Prompt=null; Legal=null;
            P=Runner.PendingChoice;
            if(P==null && Runner.Phase==MatchPhase.Mulligan)
            {
                if(M>=2){Reason=2;return false;}
                P=V8PrefixStreams.MulliganPrompt(Runner,M);
                _mull=true;
            }
            if(P!=null)
            {
                Actor=P.PlayerId;Prompt=V8PromptMenu.Create(P,s); Actions=Prompt.Features;
            }
            else
            {
                if(Runner.Phase!=MatchPhase.Playing){Reason=3;return false;}
                Actor=Runner.ActivePlayer; Legal=Arena.LegalActions(Runner);
                Actions=V8SampleSerializer.CaptureLegalActions(s,Legal);
            }
            if(Actions.Count==0 || Actions.Count>4096){Reason=4;return false;}
            View=V8SampleSerializer.CaptureActorObservableState(s,Actor);
            return true;
        }
        internal void Apply(int index)
        {
            if((uint)index>=Actions.Count)throw new InvalidDataException("wave invalid action");
            var s=Runner.State;
            if(P!=null)
            {
                var ids=Prompt.Choices[index];
                if (Branches>0 || Advisor!=null) Traces.Add(new {game=Id,step=Main,seat=Actor,prompt=P.Kind.ToString(),
                    turn=s.PlayerTurnNumber(Actor),picked=index,ids,legal=Actions.Count});
                if(_mull)
                {
                    Runner.Mulligan(Actor,s.Players[Actor].Hand.Where(c=>ids.Contains(c.EntityId)).ToArray());
                    if(++M==2) Runner.ConfirmMulligan();
                }
                else if(!V8PromptMenu.Submit(Runner,P,ids)){Reason=5;return;}
                Deferred?.Retire(this);
                if(Basket || RepeatTransactions)RetireMissing();
                Choices++;
                return;
            }
            var a=Legal[index]; object stamp=null;
            if(Eval)
            {
                int turn=s.PlayerTurnNumber(Actor);
                if(_turns[Actor]!=turn||_startHp[Actor]==0){_turns[Actor]=turn;_startHp[Actor]=View.EnemyLeaderLife;}
                stamp=new{i=Id/(Branches>0?Branches:2),lseat=Id%(Branches>0?Branches:2),step=Main,seat=Actor,turn,kind=a.Kind.ToString(),card=a.Subject?.Def?.CardId,
                    src=a.Subject?.EntityId,target=a.Target?.EntityId,target_zone=a.Target?.Zone.ToString(),
                    start_enemy=_startHp[Actor],hp=View.EnemyLeaderLife,pp=View.OwnPp,bonus=View.OwnBonusPp,combo=View.OwnCombo,
                    cost=Actions[index].EffectiveCost,legal=Legal.Count,picked=index,
                    offered=Legal.Select(x=>x.Kind.ToString()).Distinct().ToArray(),
                    // Private post-game diagnostics only. Nothing from these arrays enters the action pipe.
                    hand=View.VisibleEntities.Where(x=>x.IsSelf && x.Zone=="hand").Select(x=>new[]{x.EntityId,x.CardId,x.Cost}).ToArray(),
                    playable=Legal.Where(x=>x.Kind==PlayerActionKind.PlayCard).Select(x=>x.Subject.EntityId).Distinct().ToArray(),
                    zero=s.Players[Actor].Hand.Where(x=>s.EffectiveCost(x)==0).Select(x=>x.EntityId).ToArray(),
                    mats=a.Materials?.Select(x=>x.EntityId).ToArray(),
                    // Post-hoc menu opportunities. Never serialized on the policy input stream.
                    forecast=Advisor?.Products,advised=Navigator?.Pick??Advisor?.Pick,projectedWin=Navigator?.Win??Advisor?.Win,
                    maxpp=View.OwnMaxPp,
                    position=Branches>0||Advisor!=null?new {life=View.OwnLeaderLife,field=View.VisibleEntities.Where(x=>x.Zone=="board")
                        .Select(x=>new[]{x.EntityId,x.CardId,x.IsSelf?1:0,x.Attack,x.Life,x.HasWard?1:0}).ToArray()}:null};
            }
            bool track=Pivotable && Owner==Actor && Advisor?.ProductTokens?[index]>0;
            // A declined menu need not consume the only decision for an
            // entire game. In repeated mode one actual transaction owns the
            // ledger until its physical result leaves or changes in hand.
            if(Transfer && Pivotable && (!RepeatTransactions || track))_considered=true;
            if(!Runner.Execute(a)){Reason=6;return;}
            Deferred?.Retire(this);
            if(track && a.Subject?.Def!=null)
            {
                _subject=a.Subject.EntityId;
                _successor=a.Subject.Def.CardId;
            }
            if(Basket || RepeatTransactions)RetireMissing();
            if(Reserve && _pinned && _subject>=0 && !s.Players[Owner].Hand.Any(
                v=>v.EntityId==_subject && v.Def.CardId==_successor))_subject=-1;
            if(Eval) Traces.Add(new{stamp,after=s.Players[1-Actor].Leader.Life,active_after=Runner.ActivePlayer,
                product=(Branches>0 || Advisor!=null) && a.Kind==PlayerActionKind.FuseCards?a.Subject?.Def?.CardId:null,
                terminal=Runner.Phase==MatchPhase.Finished,turn_after=s.PlayerTurnNumber(Actor)});
            Main++;
        }
        internal int Outcome()
        {
            var winner=Runner.Winner();
            if(Reason==0 && (Runner.Phase!=MatchPhase.Finished || winner==-1))Reason=7;
            return Reason==0?winner:-1;
        }
    }
    internal static int Run(string root,string[] args)
    {
        string Arg(string flag,string otherwise=null)
        {
            int k=Array.IndexOf(args,flag);return k>0&&k+1<args.Length?args[k+1]:otherwise??throw new ArgumentException(flag);
        }
        if(args.Contains("--ask-parity"))
            return V8TransactionMap.ExportScores(Arg("--query-map"),Arg("--table"),Arg("--ask-parity"),Arg("--out"));
        if(args.Contains("--panel-prefix"))
            return V8PanelPrefix.Extract(root,Arg("--panel-prefix"),Arg("--out"),Arg("--table"),
                        Arg("--roster-dir"),Arg("--roster"),Arg("--rules"),int.Parse(Arg("--seed")));
        int seed=int.Parse(Arg("--seed")), count=int.Parse(Arg("--count")), lanes=int.Parse(Arg("--lanes")),
            max=int.Parse(Arg("--limit","384")), offset=int.Parse(Arg("--start","0")), workers=int.Parse(Arg("--workers","3"));
        if(seed<=0||offset<0||count<1||count>100000||lanes<1||lanes>512||max is <8 or >2048||workers is <1 or >16)
            throw new ArgumentException("wave schedule");
        var dir=Path.GetFullPath(Arg("--out"));
        if(Directory.Exists(dir))throw new IOException("Private wave output must be new");
        Directory.CreateDirectory(dir);
        var mode=Arg("--mode");
        bool research=mode=="research";
        bool prospective=mode=="prospective";
        bool frontier=mode=="frontier"||prospective;
        bool online=mode=="online";
        bool eval=mode=="eval"||research||online,paired=mode=="paired"||frontier;
        if(!eval && !paired && mode!="train" && mode!="probe")throw new InvalidDataException("wave scope");
        // During paired self-play, siblings independently play the same ordered
        // decks, physical seats, shuffle and initial RNG. No simulator clone,
        // future read, card-specific curriculum, or evaluation cell is used.
        int siblings=frontier?int.Parse(Arg("--branches")):(eval || paired)?2:1;
        if (frontier && siblings is <2 or >64) throw new ArgumentException("frontier branch count");
        var encoder=new V8WaveEncoder(Arg("--table"));
        var pool=V8BlindBenchHarness.LoadStandardPool(root);
        var cards=V8ExperimentRoster.Load(pool,Arg("--roster-dir"));
        if(cards.Count!=14)throw new InvalidDataException("wave roster");
        int n=cards.Count;
        var training=V8BlindBenchHarness.OrderedCells(cards.Select(c=>c.Deck).ToArray())
            .Where(c=>V8BlindBenchHarness.ComputeDeckPairSplit(cards[c/2/n].Deck,cards[c/2%n].Deck)=="train").ToArray();
        if(training.Length==0 || training.Distinct().Count()!=training.Length)throw new InvalidDataException("wave split");
        var ruleIndex=V8RuleCompiler.Compile(pool);
        string rules=ruleIndex.RulesHash;
        byte[] guide=args.Contains("--guide") ? File.ReadAllBytes(Arg("--guide")) : null;
        bool details=args.Contains("--details");
        bool yoked=args.Contains("--yoked");
        bool horizon=args.Contains("--turn-critic"), trainHorizon=args.Contains("--turn-critic-train");
        bool extended=args.Contains("--turn-options"), settle=args.Contains("--turn-settle");
        bool develop=args.Contains("--turn-develop"), program=args.Contains("--turn-program");
        bool demand=args.Contains("--turn-demand"),exchange=args.Contains("--turn-exchange");
        bool renew=args.Contains("--turn-renew"),portfolio=args.Contains("--turn-portfolio");
        bool evidence=args.Contains("--turn-evidence"), credit=args.Contains("--turn-credit");
        bool common=args.Contains("--turn-common-prior");
        bool reconsider=args.Contains("--turn-reconsider");
        if(reconsider && (!common || !renew || !portfolio || trainHorizon || credit || evidence))
            throw new InvalidDataException("Follow-up requires a paired portfolio evaluation");
        if(common && (!program || !yoked || !online))throw new InvalidDataException("Common trials require paired programs");
        bool posterior=args.Contains("--turn-list-posterior");
        bool pairedLists=args.Contains("--turn-list-paired");
        if((pairedLists && !posterior) || (posterior && (!common || !program || !portfolio)))
            throw new InvalidDataException("A common portfolio world is required");
        string priorPath=args.Contains("--terminal-prior")?Arg("--terminal-prior"):null;
        int navBudget=int.Parse(Arg("--terminal-budget","0"));
        string navScope=Arg("--terminal-scope","direct");
        if(navScope is not ("direct" or "live" or "foresee" or "together" or "transit" or "relay"))throw new InvalidDataException("Terminal scope");
        if(navScope is not ("direct" or "transit" or "relay") && (priorPath==null || !common || !portfolio || !exchange || !renew || credit || !settle))
            throw new InvalidDataException("Expected identical portfolio worlds in both seats");
        if(priorPath==null?navBudget!=0:(!online || !yoked || !horizon || (extended && (navScope=="direct" || navScope=="transit" || navScope=="relay")) || !details ||
            navBudget is <1 or >40 || Enumerable.Range(0,count*2).Any(q=>guide[4*q+2]!=0)))
            throw new InvalidDataException("Expected paired direct comparison, other guidance disabled");
        string transitPath=args.Contains("--transit-prior")?Arg("--transit-prior"):null;
        if((navScope is "transit" or "relay")!=(transitPath!=null) || (transitPath!=null && priorPath==null))
            throw new InvalidDataException("Preparation prior");
        V8TerminalPrior transit=transitPath==null?null:new V8TerminalPrior(transitPath,Arg("--table"));
        V8TerminalPrior nav=priorPath==null?null:new V8TerminalPrior(priorPath,Arg("--table"));
        bool demandPair=args.Contains("--release-option");
        bool siblingProof=args.Contains("--sibling-proof");
        string timePath=args.Contains("--time-policy")?Arg("--time-policy"):null;
        bool adaptive=args.Contains("--adaptive-terminal");
        bool pairedLive=adaptive && navScope=="live";
        if(timePath!=null && !pairedLive && (navScope!="relay" || transit==null || demandPair || siblingProof))
            throw new InvalidDataException("Unpaired time policy");
        var timePolicy=timePath==null?null:new V8TimePolicy(timePath,Arg("--table"));
        if(adaptive && timePolicy==null)throw new InvalidDataException("Adaptive prior missing");
        bool treatment=args.Contains("--outcome-options");
        bool menuExperiment=args.Contains("--paired-menu");
        if(menuExperiment && !treatment)throw new InvalidDataException("A paired menu requires the pilot's action");
        bool revise=args.Contains("--revisable-exchange");
        bool transaction=args.Contains("--transaction-panel");
        bool settlement=args.Contains("--settlement-panel");
        if(settlement && !transaction)throw new InvalidDataException("settlement requires training panel");
        bool futures=args.Contains("--future-exchange");
        bool contested=args.Contains("--contested-window");
        bool appeal=args.Contains("--extended-confirmation");
        bool teach=args.Contains("--neural-transfer");
        string mapPath=args.Contains("--query-map")?Arg("--query-map"):null;
        var map=mapPath==null?null:new V8TransactionMap(mapPath,Arg("--table"));
        if(teach && (!trainHorizon || !revise || transaction || contested || futures || appeal || map!=null || navScope!="relay"))
            throw new InvalidDataException("only a single verified planner can supply the teaching arm");
        if(appeal && map!=null)throw new InvalidDataException("separate query policies");
        bool route=args.Contains("--linked-route");
        bool useProgram=args.Contains("--use-program");
        bool fallback=args.Contains("--fallback-bridge");
        bool cuePilot=args.Contains("--cue-pilot");
        bool replyRace=args.Contains("--reply-race");
        if(cuePilot && (!fallback || replyRace))throw new InvalidDataException("requires paired R105");
        if(replyRace && !fallback)throw new InvalidDataException("Reply race requires paired fallback");
        bool proof=args.Contains("--choice-proof");
        bool forwardBridge=args.Contains("--forward-bridge");
        bool patientBridge=args.Contains("--patient-bridge");
        bool covering=args.Contains("--common-outcomes");
        if(covering && !patientBridge)throw new InvalidDataException("Coverage requires the R97 paired experiment");
        if(patientBridge && !forwardBridge)throw new InvalidDataException("Requires the shared adaptive controller");
        bool auditNomination=args.Contains("--audit-nomination");
        if(auditNomination && (!proof || forwardBridge || navBudget!=4))throw new InvalidDataException("Requires a silent nomination audit");
        if(forwardBridge && (!proof || navBudget!=4))throw new InvalidDataException("Requires a paired forward bridge");
        if(proof && (!trainHorizon || !adaptive || !treatment || !revise || route || appeal ||
           map!=null || teach || futures || transaction || contested || args.Contains("--paired-switchback")
           || args.Contains("--reactive-window")))throw new InvalidDataException("forced menu collector is training-only");
        bool window=args.Contains("--reactive-window");
        if(window && (!revise || route || appeal || map!=null || teach || futures || transaction || contested || args.Contains("--paired-switchback")))
            throw new InvalidDataException("Open-window planner requires the standard adaptive pair");
        bool sw=args.Contains("--paired-switchback");
        bool square=args.Contains("--future-square");
        bool cohorts=args.Contains("--public-cohorts");
        if(cohorts && !square)throw new InvalidDataException("Cohorts require four training siblings");
        if(square && (!online || !adaptive || treatment || revise || !trainHorizon || transaction || sw ||
             extended || navScope!="relay" || transit==null || count%2!=0 || siblings!=2 ||
             Enumerable.Range(0,count*2).Any(k=>guide[4*k]!=guide[4*(k/4*4)])))
            throw new InvalidDataException("A future square needs four independent training siblings");
        if(sw && (route || map!=null || appeal || teach || !revise || contested || futures || transaction))
            throw new InvalidDataException("Invalid paired switchback");
        if(route && (map!=null || appeal || teach))throw new InvalidDataException("overlapping execution controllers");
        if(useProgram && (route || window || sw || square || proof || map!=null || appeal || teach || navBudget!=12))
            throw new InvalidDataException("Use program requires the frozen paired R65 controller");
        // A slate comparison also runs the complete R97 simulation on
        // its reference arm, including the projected response policy.
        if(fallback && (route || useProgram || window || sw || square || proof || map!=null || appeal || teach ||
                        navBudget!=12 || navScope!="relay" || !adaptive || !menuExperiment || !revise))
            throw new InvalidDataException("Requires a paired R65 controller");
        bool overlay=map!=null || appeal || route || window || useProgram || covering || fallback;
        if(overlay && (!revise || contested || futures || transaction))throw new InvalidDataException("bad overlay");
        if(contested && (futures || transaction || !revise))throw new InvalidDataException("wrong window controller");
        if(futures && (transaction || !revise))throw new InvalidDataException("wrong contingent comparison");
        if(transaction && (!revise || !trainHorizon || count%2!=0 || navScope!="relay" ||
           Enumerable.Range(0,count*2).Any(k=>guide[4*k]!=guide[4*(k/4*4)])))
            throw new InvalidDataException("Transaction panel requires four training siblings");
        if(revise != (adaptive && treatment && menuExperiment))
            throw new InvalidDataException("Revisable comparison requires matched adaptive seats");
        if(treatment && (timePolicy==null || (adaptive && !revise) || extended || !online || !yoked))
            throw new InvalidDataException("Outcome options require a paired direct player");
        if(siblingProof && (!trainHorizon || nav==null || navScope!="direct" || extended || !online || !horizon))
            throw new InvalidDataException("Post-decision siblings require direct training");
        if(demandPair && (navScope!="relay" || transit==null || !transit.HasIntent))
            throw new InvalidDataException("Resource windows require the frozen paired policy");
        bool blindBallot=args.Contains("--terminal-jury-eval"), captureBill=args.Contains("--terminal-ballot");
        bool terminalBallot=blindBallot || captureBill;
        bool contingent=args.Contains("--conditional-jury");
        if(contingent && !terminalBallot)throw new InvalidDataException("Conditional jury requires terminal comparisons");
        if(terminalBallot && (blindBallot==captureBill || trainHorizon!=captureBill || !horizon || !online ||
           extended || nav!=null || program || reconsider || common || !yoked || research || !eval || args.Contains("--revisit") || evidence || credit))
            throw new InvalidDataException("Full terminal two-action comparison requires a distinct, consistent split");
        int beliefSalt=common||terminalBallot?(V8Seeds.Mix(seed,14482189)|1):0;
        if(credit && (!evidence || !settle))throw new InvalidDataException("Extra outcomes are training-only");
        if(evidence && (!trainHorizon || !program))throw new InvalidDataException("Training evidence outside train");
        if(portfolio && !exchange)throw new InvalidDataException("Missing physical continuation");
        if(renew && !program)throw new InvalidDataException("Renewable program budget");
        if(exchange && (demand || !program))throw new InvalidDataException("Exchange requires independent programs");
        if(demand && !program)throw new InvalidDataException("Deferred lines require program votes");
        if(program && !develop)throw new InvalidDataException("Conditional program requires development");
        if(develop && !settle)throw new InvalidDataException("Unbound planning requires settlement");
        if(settle && !extended)throw new InvalidDataException("Hands must actually expire before settlement");
        if(((extended || trainHorizon) && !horizon) || (horizon && (!online || !yoked || !args.Contains("--reserve") || !args.Contains("--opening-chance"))))
            throw new InvalidDataException("Temporal branch scope");
        if(yoked && ((!horizon && (mode!="eval" || !(args.Contains("--basket") || args.Contains("--transactions")))) || !details || guide==null))
            throw new InvalidDataException("Yoked evaluation only");
        if(details && guide==null)throw new ArgumentException("extended menus need a guide");
        if(online && guide==null)throw new InvalidDataException("missing ballot owner");
        if(guide!=null && ((!frontier && !online && mode!="eval") || offset!=0 || guide.Length!=4*count*siblings))
            throw new InvalidDataException("guide must match the declared grid");
        if(guide!=null && (mode=="eval"||online))
        {
            // The evaluated policy occupies the left seat, alternating on the
            // same physical deal. No choice of guide can direct the opponent.
            if(!details)throw new InvalidDataException("evaluation needs projected menus");
            for(int row=0;row<count*siblings;row++)
                if(yoked)
                {
                    // Both actual games grant the same player the same
                    // public view and budget. Only the policy adapter differs.
                    if(guide[4*row]>1 || !guide.AsSpan(4*row,4).SequenceEqual(guide.AsSpan(4*(row^1),4)))
                        throw new InvalidDataException("unmatched evaluation view");
                }
                else if(guide[4*row]!=row%2)throw new InvalidDataException("wrong evaluation seat");
        }
        if(prospective)
        {
            if(guide==null || !details || siblings<4 || siblings%2!=0)throw new InvalidDataException("prospective pairs");
            for(int slot=0;slot<count*siblings;slot++)
                if(guide[4*slot]>1 || guide[4*slot]!=guide[4*(slot/siblings*siblings)] || guide[4*slot+2]!=0)
                    throw new InvalidDataException("prospective queries cannot read tactical hints");
        }
        int[] schedule=null;
        bool revisit=args.Contains("--revisit");
        bool transfer=args.Contains("--transactions");
        bool repeatTransactions=args.Contains("--transactions-many");
        if(repeatTransactions && (!transfer || !args.Contains("--same-source")))
            throw new InvalidDataException("Repeated transactions require public same-origin menus");
        if(transfer && (revisit || guide==null || !details || (mode!="eval" && mode!="frontier")))
            throw new InvalidDataException("Live transactions need a permitted, non-replayed grid");
        bool reserve=args.Contains("--reserve");
        bool basket=args.Contains("--basket");
        bool origin=args.Contains("--origin");
        if(origin && !basket)throw new InvalidDataException("Origin requires a visible basket");
        if(basket && (!reserve || online))throw new InvalidDataException("disjoint basket mode");
        if(reserve && (transfer || revisit || !details || guide==null || (mode!="frontier" && mode!="eval" && !online) || args.Contains("--same-source")))
            throw new InvalidDataException("Reservation scope");
        bool lineage=revisit||transfer||reserve;
        bool singleSource=args.Contains("--same-source");
        bool compact=args.Contains("--compact");
        if((singleSource && !lineage) || (compact && !eval))throw new InvalidDataException("wrong transaction scope");
        if(revisit)
        {
            if(mode!="frontier" || !details || guide==null || offset!=0)
                throw new InvalidDataException("Revisits are restricted to self-play training");
            var data=File.ReadAllBytes(Arg("--revisit"));
            if(data.Length!=16*count)throw new InvalidDataException("Revisit schedule");
            schedule=MemoryMarshal.Cast<byte,int>(data.AsSpan()).ToArray();
            for(int i=0;i<count;i++)
            {
                if(schedule[i*4]<1 || schedule[i*4+1]<0 || schedule[i*4+1]>=100000 ||
                   (uint)schedule[i*4+2]>1 || (uint)schedule[i*4+3]>=max)throw new InvalidDataException("Revisit origin");
                for(int k=0;k<siblings;k++)
                    if(guide[4*(i*siblings+k)]!=schedule[i*4+2] || guide[4*(i*siblings+k)+2]!=0)
                        throw new InvalidDataException("Revisit seat or budget");
            }
        }
        bool openingChance=args.Contains("--opening-chance");
        if(openingChance && (!details || guide==null || revisit || prospective ||
             (mode!="frontier" && mode!="eval" && !horizon)))throw new InvalidDataException("Natural opening channel only");
        const int OfferWidth=96;
        int chanceWidth=openingChance?OfferWidth:0;
        var population=posterior?new V8ListPosterior(cards.Select(d=>(d.Deck.LeaderClan,
            d.Deck.Cards.Select(x=>(pool.AllCards[x.cardId],x.count)).ToArray()))):null;
        var publicPrior=(prospective||online)?cards.SelectMany(d=>d.Deck.Cards)
                .GroupBy(x=>x.cardId).OrderBy(group=>group.Key)
                .Select(group=>(Card:pool.AllCards[group.Key],ExpectedCopies:group.Sum(x=>x.count)/(double)cards.Count)).ToArray():null;
        var profiles=guide==null?null:V8Reachability.Profiles(pool.AllCards.Values,ruleIndex);
        string roster=V8RouteArchive.Roster(cards.Select(c=>c.Deck));
        if(rules!=Arg("--rules")||roster!=Arg("--roster"))throw new InvalidDataException("wave rules or roster differs");
        V8RouteArchive.Save(Path.Combine(dir,"design.json"),new {contract="wave-1",mode,seed,count,offset,lanes,workers,max,siblings,revisit,transfer,repeat_transactions=repeatTransactions,opening_chance=openingChance,turn_critic=horizon,turn_options=extended,turn_settle=settle,turn_develop=develop,turn_program=program,turn_demand=demand,turn_exchange=exchange,turn_renew=renew,turn_portfolio=portfolio,turn_evidence=evidence,turn_credit=credit,turn_common_prior=common,turn_list_posterior=posterior,turn_list_paired=pairedLists,training_critic=trainHorizon,terminal_ballot=terminalBallot,blind_jury=blindBallot,conditional_jury=contingent,reserve,basket,yoked,origin,single_source=singleSource,compact,
            terminal_prior=nav==null?null:Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(priorPath))),
            transit_prior=transitPath==null?null:Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(transitPath))),
            time_policy=timePath==null?null:Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(timePath))),
            adaptive_terminal=adaptive,
            outcome_options=treatment,
                        neural_transfer=teach,extended_confirmation=appeal,linked_route=route,use_program=useProgram,fallback_bridge=fallback,reply_race=replyRace,cue_pilot=cuePilot,reactive_window=window,choice_proof=proof,forward_bridge=forwardBridge,audit_nomination=auditNomination,patient_bridge=patientBridge,common_outcomes=covering,paired_switchback=sw,future_square=square,public_cohorts=cohorts,query_map=mapPath==null?null:Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(mapPath))),
            paired_menu=menuExperiment,revisable_exchange=revise,transaction_panel=transaction,settlement_panel=settlement,future_exchange=futures,contested_window=contested,
            terminal_scope=navScope,terminal_budget=navBudget,demand_pair=demandPair,sibling_proof=siblingProof,turn_reconsider=reconsider,roster,rules,train_cells=training.Length,full_cells=n*n*2,model_input="actor-only + complete legal menu",
            scope=prospective?"two physical games per opening; remaining arms are model-only forecasts":research?"diagnostic train-grid, no optimization or held-out pairs":mode});
        using var games=new StreamWriter(new FileStream(Path.Combine(dir,"games.jsonl"),FileMode.CreateNew));
        using var audit=(frontier || compact)?new StreamWriter(new GZipStream(
            new FileStream(Path.Combine(dir,"private_steps.jsonl.gz"),FileMode.CreateNew), CompressionLevel.Fastest)):
            eval?new StreamWriter(new FileStream(Path.Combine(dir,"private_steps.jsonl"),FileMode.CreateNew)):null;
        using var verify=mode=="probe"?new StreamWriter(new FileStream(Path.Combine(dir,"wire_probes.jsonl"),FileMode.CreateNew)):null;
        using var stdin=Console.OpenStandardInput();
        using var pipe=new BinaryWriter(new BufferedStream(Console.OpenStandardOutput(),262144));
        Console.SetOut(Console.Error);
        pipe.Write(Encoding.ASCII.GetBytes(treatment?"V8WAVE25":posterior?"V8WAVE24":common?"V8WAVE23":credit?"V8WAVE22":portfolio?"V8WAVE21":renew?"V8WAVE20":exchange?"V8WAVE19":demand?"V8WAVE18":program?"V8WAVE17":develop?"V8WAVE16":settle?"V8WAVE15":extended?"V8WAVE14":horizon?"V8WAVE13":openingChance?"V8WAVE12":origin?"V8WAVE11":basket?"V8WAVE10":reserve && online?"V8WAVE09":reserve?"V8WAVE08":transfer?"V8WAVE07":revisit?"V8WAVE06":online?"V8WAVE05":prospective?"V8WAVE04":guide==null?"V8WAVE01":details?"V8WAVE03":"V8WAVE02"));pipe.Flush();
        var active=new List<Lane>();
        var opts=new ParallelOptions{MaxDegreeOfParallelism=workers};
        int next=0,done=0,round=0;
        int limit=checked(count*siblings);
        var finished=new List<int>();
        var packet=Array.Empty<float>();
        var reply=new int[lanes*((prospective||online||reserve)?2:1)];
        var alternatives=covering?new int[lanes*2]:null;
        while(true)
        {
            finished.Clear();
            while(active.Count<lanes && next<limit)
            {
                int id=checked(siblings*offset+next++);
                int i=(transaction||square)?id/4:id/siblings;
                int cell;
                if(revisit)cell=training[schedule[i*4+1]%training.Length];
                else if(eval && !research && !trainHorizon)
                {
                    int grid=n*n*2, raw=(i%grid)*(grid-1)%grid;
                    int d0=(raw/2)%n,k=raw/2/n,d1=(d0+k*3)%n;
                    cell=(d0*n+d1)*2+raw%2;
                }
                else cell=training[i%training.Length];
                int draw=revisit?V8Seeds.Mix(schedule[i*4],schedule[i*4+1],0x7A16):V8Seeds.Mix(seed,i,eval&&!trainHorizon?0x484D:0x7A16);
                active.Add(new Lane(pool,cards,id,cell,draw,max,eval||frontier&&(!prospective||id%siblings<2)){Branches=frontier?siblings:0,
                    Cohort=cohorts?new V8Cohort():null,Basket=basket,Origin=origin,Reserve=reserve,SameOrigin=singleSource,Transfer=transfer,RepeatTransactions=repeatTransactions,Owner=revisit?schedule[i*4+2]:(transfer||reserve)?guide[id*4]:-1,Pivot=revisit?schedule[i*4+3]:-1,
                    Deferred=demand && id%2==guide[id*4]?new V8DeferredLine():null,
                    Ballot=online?new V8Ballot(id,guide,publicPrior,profiles,horizon,extended,settle,develop,program,exchange,renew,portfolio,evidence,credit,beliefSalt,population,pairedLists,contingent && id%2==guide[4*id])
                        {TerminalBallot=terminalBallot,BlindJury=blindBallot,AllowFollowUp=reconsider && id%2==guide[4*id]}:null,
                    Prospect=prospective?new V8Prospect(id,siblings,guide[4*id],publicPrior,756109):null,
                    NavigationForecast=nav!=null && id%2==guide[id*4] && (navScope=="foresee" || navScope=="together")?
                        new long[7]:null,
                    Navigator=nav!=null && (square?id%4>=2:pairedLive || (transit!=null && !teach) || navScope=="foresee" || id%2==guide[id*4])?
                        new V8TerminalNavigator(nav,encoder,publicPrior,guide[id*4],navBudget,
                            V8Seeds.Mix(783983,(transaction||square)?id/4:id/2,guide[id*4])){Panel=transaction?id%4:-1,Settlement=settlement,Alternatives=siblingProof?new List<int[]>():null,Transit=square || overlay || transaction || demandPair || id%2==guide[id*4]?transit:null,Relay=navScope=="relay",Demand=demandPair && id%2==guide[id*4],
                            TimePolicy=square || revise || id%2==guide[id*4]?timePolicy:null,Adaptive=adaptive && (square || revise || id%2==guide[id*4]),
                            CuePilot=cuePilot && id%2==guide[id*4],FallbackBridge=fallback && (cuePilot || id%2==guide[id*4]),ReplyRace=replyRace && id%2==guide[id*4],ChoiceProof=cuePilot || covering || (proof || fallback || (useProgram && trainHorizon)) && id%2==guide[id*4]?new List<int[]>():null,LearnUses=useProgram && id%2==guide[id*4],ReactiveWindow=window && id%2==guide[id*4],Switchback=sw && id%2==guide[id*4],
                            SwitchTape=sw && trainHorizon && id%2==guide[id*4]?new List<int[]>():null,
                            LinkedRoute=route && id%2==guide[id*4],SecondPass=appeal && id%2==guide[id*4],QueryMap=id%2==guide[id*4]?map:null,Revisable=revise && (overlay || id%2==guide[id*4]),Futures=futures && id%2==guide[id*4],ContestedWindow=contested && id%2==guide[id*4],
                            Treatment=treatment && (overlay || transaction || id%2==guide[id*4]),
                            MenuExperiment=menuExperiment && (overlay || id%2==guide[id*4]),
                            Menus=menuExperiment && trainHorizon && id%2==guide[id*4]?new List<int[][]>():null,
                            Experiments=treatment && trainHorizon && id%2==guide[id*4]?new List<int[]>():null}:null,
                    Advisor=guide==null?null:new V8Reachability(profiles,guide,id)});
            }
            var ready=new bool[active.Count];
            Parallel.For(0,active.Count,opts,i=>
            {
                var l=active[i];
                if(online)
                {
                    ready[i]=l.Ballot.Prepare(l);
                    // A future-square solver cannot see the offered preparation or act on
                    // its turn. Each game starts the solver on its own public clock.
                    if(ready[i] && proof && !forwardBridge && l.Navigator!=null){l.Navigator.ClearBorrow();return;}
                    if(ready[i] && l.Navigator!=null && (!square ||
                         (l.ForkOwnerTurn>=0 && l.Runner.State.PlayerTurnNumber(guide[4*l.Id])>l.ForkOwnerTurn)))
                    {
                        // A real decision never receives a simulated suffix. Each projection
                        // owns a private queue. Only the original ballot edge crosses back.
                        foreach(var leaf in l.Ballot.Rows)
                        {
                            if(ReferenceEquals(leaf,l)){l.Navigator.Propose(l);l.Navigator.Prepare(l);continue;}
                            if(leaf.PerspectiveSlot<=0 || navScope=="direct")throw new InvalidDataException("Misrouted terminal proposal");
                            if(l.NavigationForecast==null)continue;
                            leaf.Navigator??=new V8TerminalNavigator(nav,encoder,publicPrior,guide[4*l.Id],navBudget,
                                V8Seeds.Mix(897931,l.Id/2,(leaf.PerspectiveSlot-1)/6,l.View.TurnNumber));
                            leaf.Navigator.Foresee(leaf,l.NavigationForecast);
                        }
                    }
                    return;
                }
                ready[i]=l.Ready();
                if(ready[i])l.Advisor?.Propose(l);
            });
            for(int i=active.Count-1;i>=0;i--)
                if(!ready[i])
                {
                    var lane=active[i];int win=lane.Outcome();
                    finished.AddRange([lane.Id,win,lane.Reason,lane.Main,lane.Choices]); done++;
                    int deck0=lane.Cell/2/n,deck1=lane.Cell/2%n;
                    int observer=yoked?guide[lane.Id*4]:lane.Id%2;
                    float? score=win==-1||paired?null:win==-2?.5f:win==observer?1:0;
                    games.WriteLine(JsonSerializer.Serialize(new{id=lane.Id,i=lane.Id/siblings,lseat=paired?null:(int?)observer,arm=paired?(int?)(lane.Id%siblings):null,deck0,deck1,
                        first=lane.Cell%2,shuffle=lane.Seed,known=win!=-1,winner=win,reason=lane.Reason,score,
                    step=lane.Main,prompts=lane.Choices,advice=lane.Advisor?.Info,navigation=lane.Navigator?.Report,siblings=lane.Navigator?.Alternatives,transit=lane.Navigator?.Forecast,demand=lane.Navigator?.DemandStats,shadow_navigation=lane.NavigationForecast,
                    temporal=lane.Navigator?.TimeStats,adaptation=lane.Navigator?.AdaptiveStats,
                    future_marker=square?(int?)lane.ForkOwnerTurn:null,proof_table=fallback && (!trainHorizon || cuePilot)?null:lane.Navigator?.ChoiceProof,rescue=lane.Navigator?.FallbackStats,cues=lane.Navigator?.CueStats,resource_use=lane.Navigator?.UseStats,reactive=lane.Navigator?.WindowReceipt,switchback=lane.Navigator?.SwitchStats,switch_pairs=lane.Navigator?.SwitchTape,
                    execution=lane.Navigator?.ExecutionStats,intervention=lane.Navigator?.InterventionStats,experiments=lane.Navigator?.Experiments,
                    alternatives=lane.Navigator?.MenuStats,trial_menu=lane.Navigator?.Menus,revision=lane.Navigator?.RevisionStats,panel=lane.Navigator?.PanelAudit,settlement=lane.Navigator?.SettlementAudit,futures=lane.Navigator?.FutureStats,window=lane.Navigator?.WindowStats,margin=lane.Navigator?.MarginStats,margin_check=lane.Navigator?.MarginRecords,
                        ballot=lane.Ballot?.Report,prospect=lane.Prospect?.Record,model_only=lane.Prospect?.Simulated},V8SampleSerializer.JsonlOptions));
                    if(eval||frontier&&(!prospective||lane.Id%siblings<2))foreach(var trace in lane.Traces)audit.WriteLine(JsonSerializer.Serialize(trace,V8SampleSerializer.JsonlOptions));
                    active.RemoveAt(i);
                }
            if(finished.Count>0){games.Flush();audit?.Flush();}
            // One very wide legal menu must not multiply its padding by the
            // entire frontier. Split by *packet size*, never cap legal actions.
            // A lane is still advanced exactly once per engine wave; terminal
            // records are delivered with the first chunk only. No policy needs
            // access to a different seat or to the results of a sibling lane.
            var live=online?active.SelectMany(l=>l.Ballot.Rows).ToList():active;
            const int MaxFloats = 4_000_000;
            int offsetInWave=0;
            do
            {
                int b=0,e=1,a=0;
                while(offsetInWave+b<live.Count && b<lanes)
                {
                    var candidate=live[offsetInWave+b];
                    int ne=Math.Max(e,candidate.View.VisibleEntities.Count);
                    int na=Math.Max(a,candidate.Actions.Count);
                    if((long)(b+1)*(chanceWidth+G+E*ne+A*na+(lineage?2*na:0)+(details?(ne+na)*V8Reachability.Width:0))>MaxFloats)
                    {
                        if(b==0)throw new InvalidDataException("individual legal observation too large");
                        break;
                    }
                    e=ne;a=na;b++;
                }
                int basic=checked(G+E*e+A*a), span=basic+chanceWidth+(lineage?2*a:0)+(details?(e+a)*V8Reachability.Width:0),size=checked(b*span);
                if(packet.Length<size)packet=new float[size];
                int first=offsetInWave;
                Parallel.For(0,b,opts,i=>
                {
                    var l=live[first+i];
                    encoder.Encode(l.View,l.Actions,packet.AsSpan(i*span,basic),e);
                    if(details)l.Advisor.Describe(l,packet.AsSpan(i*span+basic,(e+a)*V8Reachability.Width),e);
                    if(lineage)l.Continuity(packet.AsSpan((i+1)*span-chanceWidth-2*a,2*a));
                    if(openingChance)
                    {
                        // Public PRIOR, not a peek at the actual shuffled
                        // stock. Construct from this player's entry recipe
                        // minus observed cards. No opposing recipe, physical
                        // order, entity identity or RNG is read or exported.
                        var chance=packet.AsSpan((i+1)*span-OfferWidth,OfferWidth);
                        chance.Clear();
                        if(l.P?.Kind==ChoiceKind.Mulligan && l.Actor==guide[l.Id*4])
                        {
                            int own=l.Actor==0?l.Cell/2/n:l.Cell/2%n;
                            var recipe=cards[own].Deck.ExpandToCardIds().ToList();
                            bool ok=true;
                            foreach(var card in l.View.VisibleEntities.Where(c=>c.IsSelf && c.Zone=="hand"))
                                ok &= recipe.Remove(card.CardId);
                            if(ok && recipe.Count==l.View.OwnDeckCount && recipe.Count is >0 and <=46)
                            {
                                int first=l.Runner.State.FirstPlayer;
                                chance[0]=recipe.Count;chance[1]=first==l.Actor?1:0;
                                chance[2]=l.Runner.State.Rules.TurnStartDrawCount(1,l.Actor,first);
                                for(int ix=0;ix<recipe.Count;ix++)
                                {
                                    int row=encoder.RoleRow(recipe[ix]);
                                    if(row<1){chance.Clear();break;}
                                    // The ordinal is decoded transparently
                                    // to the same public mechanics as hands.
                                    chance[4+ix*2]=row;
                                    chance[5+ix*2]=pool.AllCards[recipe[ix]].BaseCost;
                                }
                            }
                        }
                    }
                });
                pipe.Write(b);pipe.Write(first==0?finished.Count/5:0);pipe.Write(e);pipe.Write(a);pipe.Write(done);
                if(first==0)foreach(int f in finished)pipe.Write(f);
                for(int i=0;i<b;i++)
                {
                    var l=live[first+i];
                    pipe.Write(l.Id);pipe.Write(l.Actor);pipe.Write(Math.Max(1,l.View.VisibleEntities.Count));pipe.Write(l.Actions.Count);
                    pipe.Write(l.View.TurnNumber);
                    if(guide!=null)
                    {
                        pipe.Write(l.Navigator?.Pick??l.Advisor.Pick);pipe.Write(l.Ballot?.Available(l)??l.Prospect?.Available(l)??l.Advisor.Pressure);pipe.Write(l.Navigator?.Win??l.Advisor.Win);
                        if(online){pipe.Write(l.PerspectiveSlot);pipe.Write(l.Ballot.Resolution);}
                    }
                    if(verify!=null && (round<4 || i==0))verify.WriteLine(JsonSerializer.Serialize(
                        new{round,i,actor_state=l.View,legal_set=l.Actions},V8SampleSerializer.JsonlOptions));
                }
                verify?.Flush();
                pipe.Write(MemoryMarshal.AsBytes(packet.AsSpan(0,size)));pipe.Flush();
                if(b>0)
                {
                    if(treatment)
                    {
                        // Both nominated actions come from the real, current
                        // pilot. The chosen move is sent back before the
                        // neural memory or actual game has been advanced.
                        stdin.ReadExactly(MemoryMarshal.AsBytes(reply.AsSpan(0,2*b)));
                        if(covering)stdin.ReadExactly(MemoryMarshal.AsBytes(alternatives.AsSpan(0,2*b)));
                        Parallel.For(0,b,opts,i=>
                        {
                            var lane=live[first+i];int j=2*i;
                            int reference=reply[j],second=reply[j+1];
                            reply[j]=-1;reply[j+1]=0;
                            if(reference<0)
                            {
                                if(reference!=-1 || second!=-1)throw new InvalidDataException("Invalid nomination");
                                return;
                            }
                            if(lane.Navigator==null)throw new InvalidDataException("Reference without navigator");
                            int c1=covering?alternatives[j]:-1,c2=covering?alternatives[j+1]:-1;
                            if(covering && ((lane.Id%2!=guide[lane.Id*4] && (c1!=-1 || c2!=-1)) ||
                               c1< -1 || c2< -1 || c1>=lane.Actions.Count || c2>=lane.Actions.Count))
                                throw new InvalidDataException("Cross-arm or unavailable proposal");
                            reply[j]=patientBridge?lane.Navigator.PatientBridge(lane,reference,second,out reply[j+1],c1,c2):
                                forwardBridge?lane.Navigator.ForwardBridge(lane,reference,second,out reply[j+1]):
                                auditNomination?lane.Navigator.AuditNomination(lane,reference,second,out reply[j+1]):
                                proof?lane.Navigator.BorrowOne(lane,reference,out reply[j+1]):
                                lane.Navigator.Contrast(lane,reference,second,out reply[j+1]);
                            if(fallback)
                            {
                                reply[j+1]=0;
                                if(lane.Navigator.FallbackBridge)
                                {
                                    reply[j]=lane.Navigator.Fallback(lane,reference,second,reply[j],out reply[j+1]);
                                    if(cuePilot)
                                    {
                                        reply[j+1]=0;
                                        if(reply[j]<0 && lane.Navigator.CuePilot)reply[j]=lane.Navigator.CheckCues(lane,reference);
                                    }
                                }
                            }
                            if(useProgram)
                            {
                                reply[j+1]=0;
                                if(lane.Navigator.LearnUses)
                                    reply[j]=lane.Navigator.LearnFromUse(lane,reference,second,reply[j],out reply[j+1]);
                            }
                        });
                        pipe.Write(MemoryMarshal.AsBytes(reply.AsSpan(0,2*b)));pipe.Flush();
                    }
                    stdin.ReadExactly(MemoryMarshal.AsBytes(reply.AsSpan(0,b*((prospective||online||reserve)?2:1))));
                    Parallel.For(0,b,opts,i=>
                    {
                        var lane=live[first+i];
                        if(online)
                        {
                            if(lane.Navigator is {Pick:>=0} pilot && reply[2*i]!=pilot.Pick)
                                throw new InvalidDataException("Terminal proposal overwritten");
                            int option=reply[2*i+1];
                            if(square && option!=-1)
                            {
                                if((option!=0 && lane.Cohort==null) || lane.ForkOwnerTurn>=0 || lane.Actor!=guide[4*lane.Id] ||
                                   lane.PerspectiveSlot!=0 || lane.P!=null || lane.Actions.Count<2 ||
                                   lane.Runner.ActivePlayer!=lane.Actor)
                                    throw new InvalidDataException("Expected one voluntary preparation");
                                lane.Cohort?.Bind(option);
                                lane.ForkOwnerTurn=lane.Runner.State.PlayerTurnNumber(lane.Actor);
                                option=-1;
                            }
                            if(siblingProof && option>=0)
                            {
                                if(lane.Navigator==null)throw new InvalidDataException("Sibling on control");
                                lane.Navigator.CompareFrozen(lane,option);option=-1;
                            }
                            if(transaction)lane.Navigator.ObservePanelAction(lane,reply[2*i]);
                            lane.Ballot.Accept(lane,reply[2*i],option);return;
                        }
                        if(reserve){lane.Pin(reply[2*i+1]);lane.Apply(reply[2*i]);return;}
                        int decision=prospective?lane.Prospect.Choose(lane,reply[2*i],reply[2*i+1]):reply[i];
                        if(decision>=0)lane.Apply(decision);
                    });
                }
                offsetInWave+=b;
                round++;
            }
            while(offsetInWave<live.Count);
            if(done==limit && active.Count==0)break;
        }
        return 0;
    }
}

