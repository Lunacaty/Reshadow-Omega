using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — High-Throughput Batched Binary IPC Wave Server (`--v9-wave`)
//
// Handshake: "V9WAVE03" (8 bytes) + int32(digestLen) + digestUtf8 + int32(ruleCount)
// Supports modes:
//   - natural        : full natural games (train 272-cell or eval 392-cell)
//   - handoff        : Section 2.1 / 5.1 paired handoff (teacher_assisted & natural_fork)
//   - search_distill : Section 7.2 Group A pre-execution Q_T distillation
//   - four_cell      : Section 7.1 A/B/C/D four-cell diagnostic
//   - exit_curve     : Section 2.1 Teacher Exit Curve J_g(k) sweep
// ============================================================================

public static class V9WaveServer
{
    public const string Magic = "V9WAVE03";
    public const string ExpectedRosterHash = "F3A7B2DA242E05ECB2BD06F3D64E5F1E75C4BA0AEE9CCBD094D7642EB4CA9A22";

    // Four disjoint seed domains, each split into an opening and a post-fork band.
    // Kernel treats 0 as time-seeded and Random(+s) == Random(-s). All seeds here
    // are positive. The prime field and x^5 permutation give distinct parents per
    // wave; changing lane count, A/B/C, policy, k or eval control never changes a deal.
    internal const string Schedule = "v9.seed-bands/1";
    internal const int BandWidth = 268435399;
    internal static int Domain(string split, string mode) => split switch
    {
        "train" => mode is "exit_curve" or "four_cell" ? 1 : 0,
        "val" => 2,
        "blind_test" or "eval" => 3,
        _ => throw new ArgumentException("unknown wave split"),
    };

    internal static int ParentSeed(int domain, int seed, int parent, bool fork=false)
    {
        if ((uint)domain>=4 || (uint)parent>=BandWidth) throw new ArgumentOutOfRangeException();
        int band=domain*2+(fork?1:0);
        ulong key=((ulong)band<<32)|(uint)seed;
        unchecked
        {
            key+=0x9E3779B97F4A7C15UL;
            key=(key^(key>>30))*0xBF58476D1CE4E5B9UL;
            key=(key^(key>>27))*0x94D049BB133111EBUL;
            key^=key>>31;
        }
        long stride=1+(long)((key>>32)%(BandWidth-1));
        long x=((long)(key%BandWidth)+parent*stride)%BandWidth;
        long xx=x*x%BandWidth;
        return 1+band*BandWidth+(int)(xx*xx%BandWidth*x%BandWidth);
    }

    // One-way commitment before the first decision. Never expose deal tokens in
    // the model/teacher interface. Only the isolated evaluator sees each digest.
    internal static string OpeningCommitment(V9MatchWorld world, int gameSeed)
    {
        using var ms=new MemoryStream(384);
        using var w=new BinaryWriter(ms);
        w.Write(gameSeed); w.Write(world.Deck0Index); w.Write(world.Deck1Index); w.Write(world.FirstPlayer);
        foreach (var p in world.State.Players)
        {
            w.Write(p.Hand.Count);
            foreach (var card in p.Hand) w.Write(card.Def.CardId);
            w.Write(p.Deck.Count);
            foreach (var card in p.Deck) w.Write(card.Def.CardId);
        }
        return Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(ms.GetBuffer().AsSpan(0,(int)ms.Length)));
    }

    private sealed class ActiveLane
    {
        public int LaneId;
        public int ParentLaneId;
        // Each new fork starts at zero: it transmits its own inherited trace.
        public readonly int[] Transmitted=new int[2];
        public int PriorEvents => Transmitted[World.CurrentObs.Seat];
        public int ParentId;
        public int ArmRole; // 0=prefix, 1=arm_a, 2=arm_b, 3=arm_c, 4=arm_d, 5=natural, 6=teacher_full
        public int OwnerSeat;
        public int HandoffK;
        public int SourceKind; // 0=natural_fork, 1=teacher_assisted, 2=search_distill, 3=four_cell, 4=exit_curve
        public int BudgetBucket; // 0=natural(40%), 1=scheduled(40%), 2=uniform(20%) for transition-budget accounting
        public bool StudentPrefix; // True when student controls prefix 1..k-1 (natural_fork OR Group A autonomous prefix!)
        public int ForkSeed;
        public int OwnerNonForcedCount;
        public bool HandoffCompleted;
        public bool GuideControlsOwnerAfterFork;
        // In the crossed experiment 5/7 and 4/6 stay fully autonomous
        // after the one nominated action. 8/9 and 2/3 are materialized
        // only on first actual, later-turn terminal disagreement.
        public int FinishAfter;
        public bool CompletionClosed, CompletionActive;
        public V9Guide Preparation;
        public V9Maturity.Quote HeldOffer;
        public V9Bundle Bundle;
        public V9Debt Debt;
        public V9Resolve Answer;
        public V9Course Course; public int CloseProposal; public V9RouteProgram PlanAxis; public V9ColdWorkshop Workshop; public int AttemptsHere;
        public ActiveLane Reserved;
        public V9MatchWorld World;
        public V9Guide Guide;
        public V9IsolatedMechanismTracker IsolatedTracker;
        public bool CrossRebound;
        public V9LiveLook LiveLook;
        public V9LiveLook.Quote LiveQuote;
        public V9LookNomination Nomination;
        public V9LiveCampaign Campaign,ShadowCampaign;
        public V9FocusProof Focused;
        public bool RestoredPrepared;
        public V9FullRouteFeedback.Arm TrainingReceipt;
        public sealed record SeatSearch(V9Guide Guide,V9LiveLook Look,V9LiveCampaign Campaign,V9PublicPlaybook Tape,int Menus);
        public SeatSearch[] Seats;
        public int ScoreSeat=>Seats==null?OwnerSeat:0;
        public void RememberSeat()
        {
            if(Seats!=null)Seats[OwnerSeat]=new(Guide,LiveLook,Campaign,GoalTape,OwnerNonForcedCount);
        }
        public void SwitchSeat(int u)
        {
            if(Seats==null||OwnerSeat==u)return;
            if(LiveQuote!=null||u is not (0 or 1))throw new InvalidDataException("mixed real actor contexts");
            RememberSeat();
            OwnerSeat=u;
            var a=Seats[u];
            Guide=a.Guide;LiveLook=a.Look;Campaign=a.Campaign;GoalTape=a.Tape;OwnerNonForcedCount=a.Menus;
        }
        public V9Guide[] ShadowGuides;
        public V9LiveCampaign.Move ShadowPlan;
        public List<V9LiveCampaign.Witness> ShadowWitness;
        public int CachedCampaign=-1;
        public V9PublicPlaybook GoalTape;
        public int PendingGuideSuggestion = -1;
        public int PendingGuideBackup = -1;
        public bool IsCurrentHandoffPoint;
        public V9Cue Cue;
        public V9ExitLadder Ladder; // spine only; released children always use the plain student
        public int[] GroupACandidates = Array.Empty<int>();
        public int[] GroupACompared = Array.Empty<int>();
        public float[] GroupAQ = Array.Empty<float>();
    }

    private sealed class FinishedRecord
    {
        public int LaneId;
        public int ParentId;
        public int ArmRole;
        public int OwnerSeat;
        public int OutcomeCode; // 0=loss, 1=draw, 2=win, -1=unknown
        public int Steps;
        public int OwnerDeckIdx;
    }

    public static int RunExportRules(string[] args)
    {
        string outPath = GetArg(args, "--out", "rule_graph.json");
        string rosterDir = GetArg(args, "--roster-dir", "");
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var pool = LoadStandardPool(gameRoot);
        var roster = Load14DeckRoster(pool, gameRoot, rosterDir);
        var rootIds = roster.SelectMany(r => r.Deck.Cards.Select(e => e.cardId)).Distinct().ToArray();
        var graph = V9RuleGraphCompiler.Compile(pool, rootIds, permuteSeed: 0);
        if(args.Contains("--audit-public-plan"))
        {
            V9StrategicAtlas.CheckStock();
            var atlas=new V9StrategicAtlas(graph);
            if(roster.Count!=14 || !string.Equals(V8RouteArchive.Roster(roster.Select(x=>x.Deck).ToArray()),
                      ExpectedRosterHash,StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("wrong planning audit roster");
            var table=atlas.Roster(roster.Select(r=>(r.Deck.Name,r.Deck.Cards.Select(x=>x.cardId).ToArray())));
            using var receipt=new FileStream(outPath,FileMode.CreateNew);
            JsonSerializer.Serialize(receipt,table);
            return 0;
        }
        if (args.Contains("--probe-v9-choice"))
                return V9ChoiceProbe.Run(pool,graph,outPath);
            if (args.Contains("--probe-v9-activation"))
            return V9ActivationProbe.Run(pool,graph,outPath);
        if (args.Contains("--probe-v9-suffix"))
            return V9SolverProbe.Returned(pool,roster,graph,outPath);
        if (args.Contains("--probe-v9-search"))
            return V9SolverProbe.Run(pool,roster,graph,outPath);
        if (args.Contains("--warm-r127"))
            return V9R127Replay.Run(pool,roster,graph,outPath);
        var treePath = GetArg(args, "--typed-ir", "");
        if (!string.IsNullOrEmpty(treePath))
        {
            V9TypedRuleShadow.CheckSmallPairs();
            V9TypedRuleShadow.CheckSemanticKernel(new V9MatchWorld(pool, roster, graph, V9RuleGraphExporter.BuildIndexOnly(graph), 0, 20261214).State);
            V9TypedRuleShadow.Export(graph, treePath, args.Contains("--strict-ir"));
            if (args.Contains("--tree-only")) return 0;
        }
        var idx = V9RuleGraphExporter.BuildIndexAndExportJson(graph, outPath);
        Console.WriteLine($"[V9-ExportRules] digest={idx.RulesDigest} rules={idx.RuleCount} cards={graph.ReachableCardIds.Count} out={outPath}");
        return 0;
    }

    public static int RunWave(string[] args)
    {
        // Redirect Console.Out to Console.Error so stdout remains a pristine binary IPC stream!
        var rawStdout = Console.OpenStandardOutput();
        var rawStdin = Console.OpenStandardInput();
        Console.SetOut(Console.Error);

        string mode = GetArg(args, "--mode", "handoff");
        string split = GetArg(args, "--split", "train");
        string outDir = GetArg(args, "--out", "v9_wave_out");
        string rosterDir = GetArg(args, "--roster-dir", "");
        string kScheduleRaw = GetArg(args, "--k-schedule", "1,2,4,8");
        int seed = int.Parse(GetArg(args, "--seed", "20261214"), CultureInfo.InvariantCulture);
        int count = int.Parse(GetArg(args, "--count", "64"), CultureInfo.InvariantCulture);
        int maxLanes = int.Parse(GetArg(args, "--lanes", "64"), CultureInfo.InvariantCulture);
        int workers = Math.Clamp(int.Parse(GetArg(args, "--workers", "4"), CultureInfo.InvariantCulture), 1, Environment.ProcessorCount);
        int solverBudget = int.Parse(GetArg(args, "--solver-budget", "160"), CultureInfo.InvariantCulture);
        int maxTurnSpan = int.Parse(GetArg(args, "--max-turn-span", "1"), CultureInfo.InvariantCulture);
        double tacticalMargin = double.Parse(GetArg(args, "--tactical-margin", "0.0"), CultureInfo.InvariantCulture);
        string cellWeightsRaw = GetArg(args, "--cell-weights", "");
        int stepLimit = int.Parse(GetArg(args, "--step-limit", "280"), CultureInfo.InvariantCulture);
        double naturalRatio = double.Parse(GetArg(args, "--natural-ratio", "0.4"), CultureInfo.InvariantCulture);
        double teacherRatio = double.Parse(GetArg(args, "--teacher-ratio", "0.4"), CultureInfo.InvariantCulture);
        string kWeightsRaw = GetArg(args, "--k-weights", "");
        int ladderWindow = int.Parse(GetArg(args, "--ladder-window", "0"), CultureInfo.InvariantCulture);
        int ladderCuts = int.Parse(GetArg(args, "--ladder-cuts", "0"), CultureInfo.InvariantCulture);
        bool sharedExits = args.Contains("--shared-exits");
        bool practice = ladderWindow!=0 || ladderCuts!=0;
        if ((practice && mode!="handoff") || (sharedExits && mode!="exit_curve") ||
            ((practice || sharedExits) && split!="train"))
            throw new ArgumentException("A ladder may only collect train handoffs or isolated train exits.");
        if (practice) _=V9ExitLadder.Practice(1,ladderWindow,ladderCuts);
        if (!double.IsFinite(tacticalMargin) || tacticalMargin<0) throw new ArgumentException("Invalid gate");
        bool commonMulligan=args.Contains("--common-mulligan");
        bool budgetSearch=args.Contains("--budget-search");
        bool runtimeLook=args.Contains("--runtime-look");
        bool runtimeSmoke=args.Contains("--runtime-look-probe");
        bool runtimeParallel=args.Contains("--runtime-look-parallel");
        bool runtimeCorpus=args.Contains("--runtime-corpus");
        bool runtimeCompare=args.Contains("--runtime-compare");
        bool runtimeGoal=args.Contains("--runtime-goal-candidate");
        bool runtimePlan=args.Contains("--runtime-plan-candidate");
        bool symmetric=args.Contains("--runtime-symmetric");
        bool contextCompare=args.Contains("--runtime-context-compare");
        if(contextCompare&&(!runtimeCompare||!runtimePlan||!runtimeParallel||symmetric||split!="val"))
            throw new ArgumentException("same-context comparison must be two independent held policy arms");
        bool publicPlan=symmetric||contextCompare;
        int fullRoutes=int.Parse(GetArg(args,"--runtime-full-routes","0"),CultureInfo.InvariantCulture);
        bool feedbackPortfolio=args.Contains("--runtime-portfolio-routes");
        if(feedbackPortfolio && fullRoutes is <1 or >32)
            throw new ArgumentException("portfolio has the same maximum 288 terminal arms as paired acquisition");
        if(fullRoutes is <0 or >72 || fullRoutes>0 && (!symmetric || !runtimeParallel || fullRoutes>count ||
           runtimeSmoke && fullRoutes>3))
            throw new ArgumentException("bounded complete route feedback needs symmetric self-play training");
        int runtimeCourse=int.Parse(GetArg(args,"--runtime-curriculum","0"),CultureInfo.InvariantCulture);
        if(symmetric&&(!runtimePlan||!runtimeCorpus||runtimeCompare||runtimeCourse!=0||split!="train"))
            throw new ArgumentException("symmetric corpus needs one complete unsteered training policy");
        if(runtimeCourse is <0 or >6 || runtimeCourse!=0&&(!runtimePlan||!runtimeCorpus||split!="train"))
            throw new ArgumentException("route acquisition may only run on an isolated synthetic train corridor");
        string anchors=GetArg(args,"--runtime-focus-anchors","");
        if((runtimeCourse==6)!=!string.IsNullOrEmpty(anchors)||runtimeCourse==6&&runtimeSmoke)
            throw new ArgumentException("causal re-entry requires fixed train anchors");
        var lockedRoots=runtimeCourse==6?V9FocusProof.Read(anchors):null;
        if(lockedRoots!=null&&lockedRoots.Length!=count)throw new ArgumentException("wrong fixed origin count");
        if(runtimePlan&&(!runtimeGoal||!(runtimeCompare||runtimeCorpus)))
            throw new ArgumentException("full plan candidate needs matched controls or an isolated corpus");
        if(runtimeGoal&&!runtimeCompare&&!runtimePlan)throw new ArgumentException("typed shortlist changes require a matched look control");
        if(runtimeCompare&&(!runtimeLook||runtimeCorpus))throw new ArgumentException("same-search comparison is held only");
        if(runtimeCorpus&&!runtimeLook)throw new ArgumentException("runtime training without search");
        if(runtimeParallel&&!runtimeLook)throw new ArgumentException("parallel virtual actions without lookahead");
        if(runtimeSmoke&&!runtimeLook)throw new ArgumentException("runtime probe without evaluation");
        if(runtimeLook)
        {
            // No handoff labels, train folds, controller stacking or budget-censored results.
            var denied=new[]{"--budget-search","--common-mulligan","--paired-correction","--first-suffix",
                            "--neural-meter","--full-program","--stock-probe","--market","--maturity"};
            if(mode!="natural"||split!=(runtimeCorpus?"train":"val")||solverBudget<=0||maxTurnSpan!=0||
               kScheduleRaw!="1"||denied.Any(args.Contains)||runtimeSmoke&&count>8)
                throw new ArgumentException("runtime look must use untouched paired evaluation");
            if(runtimeSmoke)
            {
                if(runtimePlan)V9LiveLook.CampaignSmoke();
                else V9LiveLook.Smoke();
            }
        }
        bool redraw=args.Contains("--conditional-redraw");
        if(redraw && (!practice || mode!="handoff" || split!="train"))
            throw new ArgumentException("conditional redraw is train-only and requires a ladder");
        // Applies only to autonomous train-prefix proposals, never to
        // validation, synthetic opponents, exploration, or a symbolic proof.
        bool deferFallback=args.Contains("--defer-fallback");
        if (deferFallback && (!practice || split!="train"
            || mode!="handoff" || args.Contains("--stop-contrast") || args.Contains("--vote-fallback")
            || solverBudget<=0 || maxTurnSpan<1))
            throw new ArgumentException("Independent train decision expected");
        bool voteFallback=args.Contains("--vote-fallback");
        bool stopStudy=args.Contains("--stop-contrast");
        if (stopStudy && (!redraw || ladderCuts!=1 || ladderWindow!=64 || (voteFallback ?
            (solverBudget<=0 || maxTurnSpan<1) : (solverBudget!=0 || maxTurnSpan!=0)) || kScheduleRaw!="1" || naturalRatio!=1 || teacherRatio!=0))
            throw new ArgumentException("Stop contrast requires one natural train cut; no search controller.");
        bool neuralMeter=args.Contains("--neural-meter");
        if (voteFallback && !neuralMeter) throw new ArgumentException("Vote requires independent prediction.");
        if (neuralMeter && !stopStudy) throw new ArgumentException("Neural predictor requires train-only nomination.");
        bool factorial=args.Contains("--first-suffix");
        bool intentProbe=args.Contains("--stock-probe");
        bool matchedPolicy=args.Contains("--paired-correction") || factorial || intentProbe;
        if(intentProbe && (factorial || args.Contains("--paired-correction") || split!="train" || practice ||
            solverBudget!=0 || maxTurnSpan!=0 || commonMulligan || budgetSearch || args.Contains("--coverage-grid") || kScheduleRaw!="1"))
            throw new ArgumentException("Intent probes require an autonomous natural training root.");
        if(factorial && args.Contains("--paired-correction"))
            throw new ArgumentException("Select a single paired design.");
        if (matchedPolicy && (mode!="natural" || split!=(intentProbe?"train":"val") || budgetSearch || commonMulligan ||
            solverBudget!=0 || args.Contains("--paired-students")))
            throw new ArgumentException("Paired correction is a teacher-free development match only.");
        if ((commonMulligan || budgetSearch) && mode!="natural")
            throw new ArgumentException("Independent evaluation options require natural mode");
        bool anchored = mode == "four_cell" && args.Contains("--paired-students");
        string coverageRaw = GetArg(args, "--coverage-grid", "");
        bool orderProbe=args.Contains("--order-probe");
        bool resourceBlock=args.Contains("--resource-block");
        bool assetStudy=args.Contains("--asset-choice");
        bool menuChoice=args.Contains("--menu-choice");
        if(menuChoice && !assetStudy)throw new ArgumentException("Menu challenge requires a single matched fork.");
        bool quoteMenu=args.Contains("--quote-menu");
        if(quoteMenu && !menuChoice)throw new ArgumentException("Only matched menu challenges are priceable.");
        bool maturity=args.Contains("--maturity-check");
        bool terminalOnly=args.Contains("--terminal-only");
        if(terminalOnly && (mode!="handoff" || split!="train" || !practice || solverBudget<=0 || maxTurnSpan!=0 ||
            naturalRatio!=1 || teacherRatio!=0 || kScheduleRaw!="1" || ladderWindow!=64 || ladderCuts!=12 ||
            coverageRaw!="" || kWeightsRaw!="" || cellWeightsRaw!="" || args.Contains("--dependency-weights") ||
            orderProbe || resourceBlock || maturity || assetStudy || stopStudy || redraw || sharedExits ||
            voteFallback || deferFallback || commonMulligan || budgetSearch || matchedPolicy || tacticalMargin!=0))
            throw new ArgumentException("Only closed terminal-led handoffs on autonomous training roots.");
        bool exchange=args.Contains("--resource-futures");
        if(exchange && !maturity)throw new ArgumentException("resource futures require isolated timing mode");
        bool prepCross=args.Contains("--preparation-cross");
        bool planCross=args.Contains("--plan-cross");
        bool renew=args.Contains("--renew-timing");
        bool market=args.Contains("--reprice");
        bool bundle=args.Contains("--bundle-practice");
        bool debt=args.Contains("--debt-practice");
        bool settle=args.Contains("--settle-practice");
        bool motion=args.Contains("--measure-choices");
        bool resolve=args.Contains("--resolve-choices");
        bool advance=args.Contains("--resolve-advance");
        bool entire=args.Contains("--full-program");
        bool guardSources=args.Contains("--guarded-sources");
        bool syllabus=args.Contains("--episode-course");
        bool slate=args.Contains("--route-slate");
        bool routeQuote=args.Contains("--route-quote");
        bool longQuote=args.Contains("--quote-horizon");
        bool isolateQuote=args.Contains("--quote-isolate");
        if(isolateQuote&&!longQuote)throw new ArgumentException("unpaired route isolation");
        if(longQuote&&!routeQuote)throw new ArgumentException("horizon without quote contrast");
        if(routeQuote&&!slate)throw new ArgumentException("a quote must use the matched AST protocol");
        if(slate && (!syllabus || !entire || guardSources || args.Contains("--shared-prefix-options")))
            throw new ArgumentException("AST option slates require paired natural training trajectories.");
        bool stagger=args.Contains("--shared-prefix-options");
        if(stagger&&!syllabus)throw new ArgumentException("shared-prefix options require whole trajectories");
        bool portfolio=args.Contains("--resource-portfolio");
        bool assembly=args.Contains("--resource-assembly");
        if(assembly&&!portfolio)throw new ArgumentException("assembly requires portfolio");
        if(portfolio && (!guardSources||syllabus))throw new ArgumentException("portfolio needs its own source cohort");
        if(syllabus && (!entire || guardSources))throw new ArgumentException("choose a single full-game protocol");
        if(guardSources && !entire)throw new ArgumentException("anonymous source test requires matched full programs");
        if(entire && args.Contains("--axis-program"))throw new ArgumentException("choose one program");
        bool axis=entire||args.Contains("--axis-program");
        bool cuts=args.Contains("--route-handoff");
        if(axis && (cuts||args.Contains("--cold-course")))throw new ArgumentException("choose a single route protocol");
        if(cuts && args.Contains("--cold-course"))throw new ArgumentException("choose a single route protocol");
        bool course=axis||cuts||args.Contains("--cold-course");
        if(course && (mode!="natural"||split!="train"||solverBudget<=0||maxTurnSpan!=0||commonMulligan||
           budgetSearch||matchedPolicy||practice||maturity||assetStudy||resourceBlock||bundle||stopStudy||
           orderProbe||motion||tacticalMargin!=0||kScheduleRaw!="1"||args.Contains("--paired-students")||
           cellWeightsRaw!=""||coverageRaw!=""||args.Contains("--dependency-weights")||kWeightsRaw!=""))
            throw new ArgumentException("isolated training only, natural openings with verified suffix");
        bool holdout=args.Contains("--trace-opportunity");
        if(holdout && !advance)throw new ArgumentException("opportunity requires paired advance");
        if(advance && (!resolve || split!="train" || mode!="natural" || maxTurnSpan!=0))
            throw new ArgumentException("advance requires a natural train challenge");
        if(resolve && (!bundle || debt || args.Contains("--supply-pair") || motion || solverBudget!=0))
           throw new ArgumentException("only verified root challenges");
        if(motion && (mode!="natural"||split!="train"||solverBudget!=0||maxTurnSpan!=0||commonMulligan||
           budgetSearch||matchedPolicy||practice||maturity||assetStudy||resourceBlock||bundle||stopStudy||
           orderProbe||tacticalMargin!=0||kScheduleRaw!="1"||args.Contains("--paired-students")||
           cellWeightsRaw!=""||coverageRaw!=""||args.Contains("--dependency-weights")||kWeightsRaw!=""))
           throw new ArgumentException("counterfactual measurement is isolated passive training only");
        if(settle && !debt)throw new ArgumentException("settlement without intent");
        if(debt && (!bundle || args.Contains("--supply-pair")))throw new ArgumentException("independent debt study only");
        bool supply=args.Contains("--supply-pair");
        if(supply && !bundle)throw new ArgumentException("Requires paired resource study");
        if(bundle && (!maturity || exchange || prepCross || renew || (supply?solverBudget<=0:solverBudget!=0) || tacticalMargin!=0 ||
                      args.Contains("--paired-students")))
            throw new ArgumentException("Matched hands only");
        if(market && !renew)throw new ArgumentException("Only price paired timing decisions.");
        if(renew && (!exchange || !maturity || prepCross || (market?solverBudget!=0:solverBudget<=0) || tacticalMargin!=0 ||
                     planCross || args.Contains("--paired-students")))
            throw new ArgumentException("Paired reservation timing only.");
        if(planCross && !prepCross)throw new ArgumentException("A matched late counterfactual is required.");
        if(prepCross && (!exchange || solverBudget<=0 || tacticalMargin!=0))
            throw new ArgumentException("Only paired owner-visible preparations.");
        if(maturity && (mode!="natural" || split!="train" || (!prepCross && !renew && !supply && solverBudget!=0) || maxTurnSpan!=0 ||
            commonMulligan || budgetSearch || matchedPolicy || practice || orderProbe || resourceBlock ||
            assetStudy || stopStudy || deferFallback || redraw || kScheduleRaw!="1" ||
            coverageRaw!="" || cellWeightsRaw!="" || kWeightsRaw!="" || args.Contains("--dependency-weights")))
            throw new ArgumentException("Unlabelled, autonomous resource probe only.");
        if(assetStudy && (!redraw || !practice || split!="train" || mode!="handoff" || orderProbe ||
            stopStudy || resourceBlock || deferFallback || solverBudget!=0 || maxTurnSpan!=0 ||
            ladderWindow!=64 || ladderCuts!=1 || kScheduleRaw!="1" || naturalRatio!=1 || teacherRatio!=0 ||
            coverageRaw!="" || cellWeightsRaw!="" || kWeightsRaw!="" || args.Contains("--dependency-weights")))
            throw new ArgumentException("Asset proposals require an unsteered student prefix and paired redraw.");
        if(resourceBlock && (mode!="natural" || split!="train" || solverBudget<=0 || maxTurnSpan!=0 ||
            commonMulligan || budgetSearch || matchedPolicy || practice || orderProbe || kScheduleRaw!="1" ||
            coverageRaw!="" || cellWeightsRaw!="" || kWeightsRaw!=""))
            throw new ArgumentException("Only unlabelled, matched resource trials may use the block protocol.");
        bool delayOrder=args.Contains("--delay-order");
        if(delayOrder && !orderProbe)throw new ArgumentException("A delay requires a certified option.");
        if (orderProbe && (split!="train" || mode!="handoff" || !practice || ladderWindow!=64 ||
            ladderCuts!=(delayOrder?8:3) || kScheduleRaw!="1" || redraw || stopStudy || solverBudget!=0 ||
            maxTurnSpan!=0 || naturalRatio!=1 || teacherRatio!=0 || cellWeightsRaw!="" || coverageRaw!=""))
            throw new ArgumentException("Order proposals require an autonomous training grid, no teacher or selection.");
        V9WorkMeter.Init(long.Parse(GetArg(args,"--engine-cap","0"), CultureInfo.InvariantCulture),
                         long.Parse(GetArg(args,"--forward-cap","0"), CultureInfo.InvariantCulture));
        if (maxLanes < 1 || count < 1 || count > BandWidth || solverBudget < 0 || maxTurnSpan < 0 || stepLimit<1)
            throw new ArgumentException("Positive parent/lane counts and non-negative search budgets required.");

        Directory.CreateDirectory(outDir);
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var pool = LoadStandardPool(gameRoot);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster = Load14DeckRoster(pool, gameRoot, rosterDir);
        var decksOnly = roster.Select(r => r.Deck).ToArray();
        string rosterSha = V8RouteArchive.Roster(decksOnly);
        if (roster.Count != 14)
            throw new InvalidDataException($"Expected 14 decks in V9 roster, found {roster.Count}.");
        if (!string.Equals(rosterSha, ExpectedRosterHash, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("Constructed roster fingerprint mismatch. Refuse to relabel a changed roster.");

        var rootCardIds = decksOnly.SelectMany(d => d.Cards.Select(e => e.cardId)).Distinct().ToArray();
        var graph = V9RuleGraphCompiler.Compile(pool, rootCardIds, permuteSeed: 0);
        var atlas=debt?new V9Debt.Atlas(graph):null;
        var axisIndex=axis||runtimeGoal?new V9AxisCatalog(graph):null;
        var profiles=entire||runtimeGoal?new V9AtlasProfiles(Path.Combine(outDir,"profiles.json")):null;
        var liveAssemblies=runtimePlan?new V9Assembly(axisIndex,9):null;
        var liveStrategy=runtimePlan?new V9StrategicAtlas(graph):null;
        if(runtimePlan)File.WriteAllText(Path.Combine(outDir,"route_roster.json"),
            JsonSerializer.Serialize(liveStrategy.Roster(roster.Select(r=>(r.Deck.Name,r.Deck.Cards.Select(x=>x.cardId).ToArray())))));
        using var playbookOut=entire||runtimeGoal?V9PublicPlaybook.Open(outDir):null;
        var links=holdout||course?new V9Opportunity(graph,cuts):null;
        if(debt && !atlas.CostContract())throw new InvalidDataException("resource arithmetic failed");
        string ruleGraphPath = Path.Combine(outDir, "rule_graph.json");
        var ruleIndex = V9RuleGraphExporter.BuildIndexAndExportJson(graph, ruleGraphPath);
        bool extended = args.Contains("--tree-v1");
        if (extended)
            V9TypedRuleShadow.Export(graph, Path.Combine(outDir,"rule_tree.json"), true);

        // Exact V8 grid splits: 272 train cells, val, blind_test, and 392 full eval cells
        var ordered = V8BlindBenchHarness.OrderedCells(decksOnly);
        int[] SelectSplitCells(string splitName) => ordered.Where(c =>
        {
            int d0 = (c / 2) / 14;
            int d1 = (c / 2) % 14;
            return V8BlindBenchHarness.ComputeDeckPairSplit(decksOnly[d0], decksOnly[d1]) == splitName;
        }).ToArray();

        int[] trainCells = SelectSplitCells("train");
        int[] valCells = SelectSplitCells("val");
        int[] blindTestCells = SelectSplitCells("blind_test");
        string resetInput=GetArg(args,"--backplay-reset-proof","");
        string restoredInput=GetArg(args,"--backplay-observer-trial","");
        V9BackplayReset.Restored[] restoredStarts=null;
        if(resetInput.Length!=0||restoredInput.Length!=0)
        {
            bool proof=resetInput.Length!=0;
            if(split!="train"||mode!="natural"||!extended||runtimeLook||solverBudget!=0||maxTurnSpan!=0||
               practice||course||axis||cellWeightsRaw!=""||kScheduleRaw!="1"||
               (proof?(count!=1||restoredInput.Length!=0||maxLanes>2):(count>24||maxLanes>8)))
                throw new ArgumentException("synthetic backward resets are separate from natural training and held evaluation");
            restoredStarts=V9BackplayReset.Restore(proof?resetInput:restoredInput,outDir,pool,roster,graph,ruleIndex,trainCells,rosterSha);
            if(proof)return 0;
            if(restoredStarts.Length!=count)throw new InvalidDataException("censored or duplicate unknown replay future");
        }
        int[] evalCells = Enumerable.Range(0, 392).ToArray();
        int[] activeCells = split switch
        {
            "train" => trainCells,
            "val" => valCells,
            "blind_test" => blindTestCells,
            "eval" => evalCells,
            _ => throw new ArgumentException($"Unknown --split '{split}'. Expected train|val|blind_test|eval."),
        };
        if(guardSources)
        {
            // Allocate compute to a MECHANISM, not a card/deck answer. Selection is
            // frozen from the public rules before any hands or outcomes exist.
            var masks=portfolio ? decksOnly.Select(d=>d.Cards.Any(x=>axisIndex.Copies.ContainsKey(x.cardId))).ToArray() :
                decksOnly.Select(d=>d.Cards.Select(x=>axisIndex.Scale.Faces.GetValueOrDefault(x.cardId))
                         .Where(a=>a!=null).ToArray())
                 .Select(a=>a.Any(x=>x.Strike>=0)&&a.Any(x=>x.At>0 && x.Makes>0)).ToArray();
            activeCells=activeCells.Where(c=>masks[c/2/14]).ToArray();
        }
        if(runtimeGoal&&runtimeSmoke)
        {
            // Small interface test: choose starts whose typed rule graph can
            // actually reach a conditional generator. Never steer the full held schedule.
            var focus=activeCells.Where(c=>decksOnly[c/2/14].Cards.Any(k=>
                axisIndex.Scale.Faces.TryGetValue(k.cardId,out var f)&&f.Makes>0&&f.At>1)).ToArray();
            if(focus.Length!=0)activeCells=focus;
        }
        if(runtimeCourse!=0)
        {
            bool Eligible(ConstructedDeck d)
            {
                var ids=d.Cards.Select(x=>x.cardId).ToArray();
                var scale=ids.Select(i=>axisIndex.Scale.Faces.GetValueOrDefault(i)).Where(z=>z!=null).ToArray();
                return scale.Any(x=>x.Makes>0&&x.At>1)&&scale.Any(x=>x.Strike>=0) ||
                       ids.Any(axisIndex.Copies.ContainsKey) ||
                       ids.Any(axisIndex.Replace.Contains)&&ids.Any(axisIndex.Refresh.Contains);
            }
            // Study allocation uses printed capability predicates, frozen
            // before any hand. Keep the complete 14-deck roster as opponents.
            var buckets=activeCells.Where(i=>Eligible(decksOnly[i/28]))
                .GroupBy(i=>i/28).OrderBy(g=>g.Key).Select(g=>g.Order().ToArray()).ToArray();
            activeCells=buckets.Length==0?Array.Empty<int>():
                Enumerable.Range(0,buckets.Max(b=>b.Length)).SelectMany(i=>
                    buckets.Where(b=>i<b.Length).Select(b=>b[i])).ToArray();
        }
        if(fullRoutes>0&&!runtimeSmoke)
        {
            var buckets=activeCells.GroupBy(c=>c/28).OrderBy(z=>z.Key).Select(z=>z.Order().ToArray()).ToArray();
            if(buckets.Length!=14 || count<84 || count%14!=0 || count/14>buckets.Min(z=>z.Length))
                throw new ArgumentException("whole-roster balanced route feedback requires train cells for all 14 decks");
            // The root schedule is fixed before anyone sees a hand. Rotate
            // opponents within each deck, then sample equally from every deck.
            int take=count/14;
            activeCells=Enumerable.Range(0,take).SelectMany(i=>buckets.Select((z,j)=>
                z[(i+(int)((uint)GuideSeed(seed^0x2105d6,j)%(uint)z.Length))%z.Length])).ToArray();
        }
        if (activeCells.Length == 0) throw new ArgumentException("Requested split is empty.");
        if(runtimeCorpus&&count%activeCells.Length!=0&&!runtimeSmoke&&runtimeCourse==0)
            throw new ArgumentException("search self-play must cover complete training cycles");
        if(syllabus && count%activeCells.Length!=0 && !(args.Contains("--episode-probe")&&count<=10))
            throw new ArgumentException("whole-roster episode cycle required");
        if(args.Contains("--episode-probe") && (!syllabus||count>10))throw new ArgumentException("invalid episode probe");
        if(guardSources && count%activeCells.Length!=0)
        {
            if(!args.Contains("--source-probe") || count>10)
                throw new ArgumentException($"A guarded-source wave must use whole rotations of {activeCells.Length} starts (before any game).");
        }
        if(args.Contains("--source-probe") && (!guardSources||count>10))throw new ArgumentException("source probe too large");
        if (mode is not ("natural" or "search_distill" or "handoff" or "exit_curve" or "four_cell"))
            throw new ArgumentException("Unknown wave mode");
        if (!double.IsFinite(naturalRatio + teacherRatio) || naturalRatio<0 || teacherRatio<0 || naturalRatio+teacherRatio>1)
            throw new ArgumentException("Invalid source ratio");

        int[] kValues = kScheduleRaw
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Select(s => int.Parse(s, CultureInfo.InvariantCulture))
            .Where(k => k >= 0)
            .ToArray();
        if (kValues.Length == 0) kValues = new[] { 1, 2, 4, 8 };

        if (sharedExits) _=V9ExitLadder.Exits(kValues);
        double[] kWeights = ParseWeights(kWeightsRaw, kValues.Length);
        double[] cellWeights = null;
        if (!string.IsNullOrWhiteSpace(cellWeightsRaw))
        {
            if (split != "train" || (mode != "handoff" && mode != "search_distill"))
                throw new ArgumentException("cell-weights only allowed on train handoff/search_distill waves");
            cellWeights = ParseWeights(cellWeightsRaw, activeCells.Length);
        }
        var strata=JsonSerializer.Deserialize<Dictionary<string,string>>(
            GetArg(args,"--dependency-weights","{}"))!.ToDictionary(x=>x.Key,x=>ParseWeights(x.Value,kValues.Length));
        if (strata.Count!=0 && mode!="handoff") throw new ArgumentException("conditioning outside handoff");
        int domain=Domain(split,mode);
        var openings=new string[count];
        var dependencyByParent=new string[count];
        var scheduledParents=new List<int>();
        int[] coverage = string.IsNullOrWhiteSpace(coverageRaw) ? kValues :
            coverageRaw.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                       .Select(x => int.Parse(x,CultureInfo.InvariantCulture)).ToArray();
        if (coverage.Length == 0) throw new ArgumentException("Empty coverage grid.");

        // Write de-identified protocol receipt
        File.WriteAllText(Path.Combine(outDir, "protocol.json"), JsonSerializer.Serialize(new
        {
            protocol = Magic, schedule = Schedule, seed_domain = domain, step_limit = stepLimit,
            group_a_order = mode=="search_distill" ? "student_then_q_before_execute_v1" : null,
            observation = V9ObservationEncoder.ObservationSchema, layout = V9ObservationEncoder.Layout,
            mode,
            split,
            seed,
            count,
            train_cells = trainCells.Length,
            eval_cells = evalCells.Length,
            roster_sha256 = rosterSha,
            rules_digest = ruleIndex.RulesDigest,
            rule_count = ruleIndex.RuleCount,
            solver_budget = solverBudget,
            max_turn_span = maxTurnSpan,
            tactical_margin = tacticalMargin,
            cell_weights_sha256 = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(Encoding.ASCII.GetBytes(cellWeightsRaw))),
            ladder = practice || sharedExits ? V9ExitLadder.Version : null,
            ladder_window = ladderWindow, ladder_cuts = ladderCuts, shared_exits = sharedExits, conditional_redraw=redraw,
            stop_contrast=stopStudy, neural_meter=neuralMeter, vote_fallback=voteFallback, defer_fallback=deferFallback,
            order_probe=orderProbe,delay_order=delayOrder,resource_block=resourceBlock,asset_choice=assetStudy,menu_choice=menuChoice,quote_menu=quoteMenu,maturity=maturity,resource_futures=exchange, terminal_only=terminalOnly, preparation_cross=prepCross, plan_cross=planCross, renew_timing=renew, reprice=market, bundle_practice=bundle, supply_pair=supply, debt_practice=debt, settle_practice=settle, measure_choices=motion, resolve_choices=resolve, resolve_advance=advance, trace_opportunity=holdout, full_program=entire,resource_portfolio=portfolio,resource_assembly=assembly,shared_prefix_options=stagger,episode_course=syllabus,route_slate=slate,route_quote=routeQuote,quote_horizon=longQuote,quote_isolate=isolateQuote,guarded_sources=guardSources,mechanism_cells=guardSources?activeCells.Length:0,profiles=profiles?.Receipt(),axis_program=axis&&!entire, axis_catalog=axisIndex?.Report(), cold_course=course&&!cuts&&!axis, route_handoff=cuts, measure_width=motion?V9MenuDynamics.Width:0, debt_strikes=atlas?.Terminals??0, debt_gates=atlas?.Pumps??0,
            k_values = kValues,
            k_weights = kWeights, coverage_grid = coverage, paired_students = anchored,
            rule_tree = args.Contains("--tree-v1") ? V9TypedRuleShadow.Schema : null,
            engine_cap = V9WorkMeter.EngineCap, forward_cap = V9WorkMeter.ForwardCap,
            common_mulligan = commonMulligan, budget_search = budgetSearch, runtime_look=runtimeLook, runtime_look_parallel=runtimeParallel, runtime_corpus=runtimeCorpus, runtime_compare=runtimeCompare, runtime_goal_candidate=runtimeGoal, runtime_plan_candidate=runtimePlan, runtime_curriculum=runtimeCourse,
            route_training_cells=runtimeCourse!=0?activeCells:null,focused_origins=lockedRoots?.Select(a=>a.Origin).ToArray(),
            runtime_symmetric=symmetric,runtime_full_routes=fullRoutes,runtime_context_compare=contextCompare,
            runtime_portfolio_routes=feedbackPortfolio,
            backplay_observer_trial=restoredStarts!=null,
            backplay_origins=restoredStarts?.Select((x,i)=>new {parent=i,source_parent=x.Parent,seat=x.Seat,
                  turn=x.Turn,scenario=x.Scenario,opening=x.Opening,steps_before=x.World.StepsTaken}).ToArray(),
            full_route_train_schedule=fullRoutes>0&&!runtimeSmoke?activeCells:null,
            public_plan_width=publicPlan?V9LiveCampaign.PlanWidth:0,
            public_plan_slots=publicPlan?V9LiveCampaign.PlanSlots:0,
            paired_correction = matchedPolicy && !factorial && !intentProbe, first_suffix=factorial,stock_probe=intentProbe,
            rule_tree_sha256 = extended ? Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                File.ReadAllBytes(Path.Combine(outDir,"rule_tree.json")))) : null,
            graph_sha256 = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(ruleGraphPath))),
            binary = typeof(V9WaveServer).Assembly.ManifestModule.ModuleVersionId,
        }, new JsonSerializerOptions { WriteIndented = true }));

        using var writer = new BinaryWriter(new BufferedStream(rawStdout, 262144), Encoding.UTF8, leaveOpen: true);
        using var reader = new BinaryReader(rawStdin, Encoding.UTF8, leaveOpen: true);

        // 1. Handshake
        writer.Write(Encoding.ASCII.GetBytes(Magic));
        byte[] digestBytes = Encoding.UTF8.GetBytes(ruleIndex.RulesDigest);
        writer.Write(digestBytes.Length);
        writer.Write(digestBytes);
        writer.Write(ruleIndex.RuleCount);
        writer.Flush();

        // 2. Lane scheduler
        int nextParentIdx = 0;
        int nextLaneId = 1;
        var active = new List<ActiveLane>();
        var pendingNewLanes = new Queue<ActiveLane>();
        var finishedBuffer = new List<FinishedRecord>();
        var emittedRoles = new int[count];
        void SendHeader(int queries, int entities = 0, int events = 0, int actions = 0, int materials = 0)
        {
            writer.Write(queries);
            writer.Write(finishedBuffer.Count);
            writer.Write(entities);
            writer.Write(events);
            writer.Write(actions);
            writer.Write(materials);
            // NF x 7 x int32. A final results-only frame costs no extra inference.
            foreach (var f in finishedBuffer)
            {
                int bit = 1 << f.ArmRole;
                if ((emittedRoles[f.ParentId] & bit) != 0)
                    throw new InvalidDataException("Repeated terminal arm in V9 wave");
                emittedRoles[f.ParentId] |= bit;
                writer.Write(f.LaneId);
                writer.Write(f.ParentId);
                writer.Write(f.ArmRole);
                writer.Write(f.OwnerSeat);
                writer.Write(f.OutcomeCode);
                writer.Write(f.Steps);
                writer.Write(f.OwnerDeckIdx);
            }
            finishedBuffer.Clear();
        }
        var isolatedStats = new V9IsolatedMechanismStats();
        var parOpts = new ParallelOptions { MaxDegreeOfParallelism = workers };
        bool sendGroupAQ = mode == "search_distill";
        string stopReason = "parent_count";
        int completePrefix = count;
        long forkErrors = 0;
        long suffixChecks=0, suffixRejected=0, suffixTransitions=0;
        long crossAttempts=0, crossPlans=0, crossReal=0, rebindFailed=0, refinementsPending=0, resumed=0;
        var finishedIsolated = new List<(int ParentId, int ArmRole, int SourceKind, V9IsolatedMechanismTracker Tracker, double? Score, object Row)>();
        var isolatedPairs = new List<(int ParentId, int Source, object Match)>();
        // Nominations are recorded at the fork, before outcomes. Count a later match
        // only in D and only if its original plan (not a replan) is still executing.
        var crossProposed = new Dictionary<int,(int Revision,int Turn)>();
        var crossReached = new HashSet<int>();
        var ladderByParent = new V9ExitLadder[count];
        var orders=orderProbe ? new V9OrderProbe[count] : null;
        var terminalCalls=terminalOnly ? new int[count] : null;
        var terminalOffers=terminalOnly ? new int[count] : null;
        var blocks=resourceBlock ? new V9Cue[count] : null;
        var future=maturity?Enumerable.Range(0,count).Select(_=>new V9Maturity(exchange)).ToArray():null;
        var altFuture=exchange?new V9Maturity[count]:null;
        var courses=course?new List<object>():null;
        var axisReports=axis?new List<object>():null;
        var rawExit=cuts?new int[count]:null;
        var packages=bundle?new List<object>():null;
        var measures=motion||resolve?Enumerable.Range(0,count).Select(_=>new V9MenuDynamics()).ToArray():null;
        var routes=supply?new V9Supply(graph):null;
        var payments=renew ? new V9Maturity.Use[count*10]:null;
        bool ApplyTimed(ActiveLane origin,V9MatchWorld w,int which,int act)
        {
            if(!renew)return w.Apply(act);
            int slot=10*origin.ParentId+which;
            if(payments[slot]==null && Option(origin).Split)
                payments[slot]=Option(origin).BindUse(origin.World,w);
            return payments[slot]?.Trace(w,act)??w.Apply(act);
        }
        var leadCount=planCross?new int[count]:null;
        var leadAttempt=planCross?new int[count]:null;
        var leadMiss=planCross?new int[count*10]:null;
        var closeQueries=prepCross?new int[count*10]:null;
        var closeChanges=prepCross?new int[count*10]:null;
        int WithFinish(int role)=>role switch {5=>8,7=>9,4=>2,6=>3,_=>throw new InvalidDataException("Wrong original lane")};
        V9Maturity Option(ActiveLane l)=>l.ArmRole==5?future[l.ParentId]:altFuture[l.ParentId];
        var heldOnly=resourceBlock ? new V9Cue[count] : null;
        var cashOnly=resourceBlock ? new V9Cue[count] : null;
        var corrections = matchedPolicy ? new int[count] : null;
        var firstCorrection = matchedPolicy ? new int[count] : null;
        // 0 = no eligible cut, -1 = incompatible history, 2..13 = donor cut role.
        int[] twinSource=redraw?new int[count]:null;
        int[] stopTurn=stopStudy ? new int[count] : null;
        int[] stopPoint=stopStudy ? new int[count] : null;
        double?[] stopPrior=stopStudy ? new double?[count] : null;
        // Selection happens before either continuation. One per parent.
        // 0 missed, 1 symbolic, 2 abstention, 3 agreement, 4 disagreement.
        int[] ballotKind=voteFallback ? new int[count] : null;
        int[] ballotAt=voteFallback ? new int[count] : null;
        // Prediction-only lanes share the batched scorer but never enter the real
        // lane pool, sample reservoir, branch labels, or acceptance denominator.
        var forecasts=new Queue<ActiveLane>();
        int slotsPerForecast=quoteMenu?6:4;
        double?[][] forecast=(neuralMeter||quoteMenu)?Enumerable.Range(0,count).Select(_=>new double?[slotsPerForecast]).ToArray():null;
        int[][] forecastKind=(neuralMeter||quoteMenu)?Enumerable.Range(0,count).Select(_=>new int[slotsPerForecast]).ToArray():null;
        int[] quoteSupport=quoteMenu?new int[count]:null;
        int probeQueries=0,probeSteps=0;
        long deferredTactics=0;
        void DoneProbe(ActiveLane l, double? value,int mark)
        {
            int i=l.ParentId,q=l.ArmRole-16;
            if(forecastKind[i][q]!=0 || value.HasValue && (!double.IsFinite(value.Value) ||
                value.Value<0 || value.Value>1))
                throw new InvalidDataException("Repeated or invalid forecast");
            forecast[i][q]=value;
            forecastKind[i][q]=value.HasValue ? mark : -1;
        }
        void EnqueueProbe(ActiveLane origin,int proposal,int control,int now)
        {
            int pid=origin.ParentId;
            // Pair the two actions under the same two public worlds and
            // horizon as the scored heuristic; the first move is already fixed.
            V9WorkMeter.IsProposal=true;
            try
            {
                for(int q=0;q<4;q++)
                {
                    int seed=origin.Guide.TacticalSeed(origin.World,q/2);
                    var branch=origin.World.ForecastAfter(q%2==0 ? proposal : control,seed);
                    var l=new ActiveLane { LaneId=-1-4*pid-q,ParentId=pid,
                        ArmRole=16+q,OwnerSeat=origin.OwnerSeat,World=branch,
                        SourceKind=5,HandoffK=now+2 };
                    if(branch==null) DoneProbe(l,null,-1);
                    else { forecasts.Enqueue(l); probeSteps++; }
                }
            }
            finally { V9WorkMeter.IsProposal=false; }
        }
        void PrepareForecasts(List<ActiveLane> lanes)
        {
            // Bounded parallel inference, never interleave virtual choices
            // into the real lane scheduler or its random streams.
            int n=Math.Min(maxLanes,forecasts.Count);
            for(int j=0;j<n;j++)
            {
                var l=forecasts.Dequeue();
                var w=l.World;
                if (w.Stopped) { DoneProbe(l,w.Score(l.OwnerSeat),1);continue; }
                if (!w.PrepareDecision()) { DoneProbe(l,null,-1);continue; }
                bool end=w.CurrentPrompt==null && w.CurrentActor==l.OwnerSeat &&
                         w.State.PlayerTurnNumber(l.OwnerSeat)>=l.HandoffK;
                if (!end && w.StepsTaken>=53) { DoneProbe(l,null,-1);continue; }
                l.SourceKind=end ? 6 : 5;
                Array.Clear(l.Transmitted);
                lanes.Add(l);
                probeQueries++;
            }
        }
        int nextVirtual=-1,quotes=0,pricedFrames=0,pricedSteps=0,booked=0;
        var runtimeRows=runtimeLook?new List<object>():null;
        int liveVirtualRows=0,liveLeafRows=0,tailVirtualRows=0;
        var fullFeedback=new List<V9FullRouteFeedback>();
        var feedbackParents=new HashSet<int>();
        void ReturnLive(ActiveLane probe,double? value,bool terminal)
        {
            var parent=probe.Reserved;
            var w=probe.World;
            int elapsed=w==null?0:w.StepsTaken;
            if(probe.TrainingReceipt is {} feedback)
            {
                if(feedback.Tailing || feedback.Ended)throw new InvalidDataException("paired tail returned twice");
                if(terminal)feedback.Finish(value,"terminal");
                else if(value.HasValue && w!=null && !w.Stopped && w.CurrentObs!=null)
                {
                    // The leaf finished this LIVE quote, not this training route.
                    // Keep the exact prepared scenario; do not sample another
                    // draw or re-prepare a transmitted event frame.
                    feedback.Tailing=true;feedback.AlreadyPrepared=true;
                    forecasts.Enqueue(probe);
                }
                else feedback.Finish(null,"unresolved-before-tail");
            }
            int turn=w==null?0:Math.Max(0,w.State.PlayerTurnNumber(probe.OwnerSeat)-parent.LiveQuote.Turn);
            if(!parent.LiveQuote.Mark(probe.ArmRole-16,value,elapsed,turn,terminal,probe.ShadowWitness?.ToArray()))return;
            var q=parent.LiveQuote;
            int raw=q.Actions[0];
            int chosen=q.Close(parent.Campaign?.CanPractice(parent.World)==true);parent.LiveQuote=null;
            var world=parent.World;
            parent.Campaign?.Accept(world,q);
            parent.GoalTape?.Begin(world,raw,chosen,q.Practice?"training-practice":q.ChosenPlan?"paired-route":
                chosen==raw?"actor":"public-look",1);
            if((uint)chosen>=world.ActionCount)throw new InvalidDataException("stale live ranking");
            V9WorkMeter.IsProposal=false;
            if(parent.OwnerSeat==parent.ScoreSeat)parent.IsolatedTracker.ObserveBeforeOwnerAction(world,chosen);
            if(!world.Apply(chosen))throw new InvalidDataException("public decision could not be applied");
            if(parent.OwnerSeat==parent.ScoreSeat)parent.IsolatedTracker.ObserveAfterOwnerAction(world);
            parent.GoalTape?.End(world,parent.OwnerSeat);
            parent.Campaign?.EndDecision(world);
            parent.OwnerNonForcedCount++;
            booked--;pendingNewLanes.Enqueue(parent);
        }
        void EnqueueLive(ActiveLane parent,int raw,int[] ordered)
        {
            var w=parent.World;
            if(parent.LiveLook==null||parent.LiveQuote!=null||!(parent.ArmRole==7||runtimeCompare&&parent.ArmRole==5)||w.CurrentActor!=parent.OwnerSeat||
               (w.CurrentLegal==null||w.CurrentPrompt!=null)&&
                 !(parent.Campaign!=null&&w.CurrentIsMulligan)||ordered.Any(a=>(uint)a>=w.ActionCount))
                throw new InvalidDataException("live look outside owner menu");
            int typed=-1;string reason=null;V9LiveCampaign.Move[] choices=null;
            if(parent.Campaign!=null)
            {
                parent.Campaign.Open(w);
                var opts=parent.Campaign.Nominate(w,raw,ordered)
                    .Where(p=>p.Axis!=null||!ordered.Contains(p.Pick)).ToArray();
                if(opts.Length!=0)
                {
                    if(opts.Any(p=>(uint)p.Pick>=w.ActionCount))
                        throw new InvalidDataException("unbound route choice");
                    // Same initial move/different continuation is intentional;
                    // never collapse this experiment back to a first-action Q.
                    ordered=ordered.Take(2).Concat(opts.Select(p=>p.Pick)).ToArray();
                    choices=new V9LiveCampaign.Move[ordered.Length];
                    Array.Copy(opts,0,choices,2,opts.Length);
                }
            }
            else if(parent.Nomination!=null)
            {
                var p=parent.Nomination.Propose(w,raw,ordered);
                if(p.index>=0 && !ordered.Contains(p.index))
                {
                    if((uint)p.index>=w.ActionCount||ordered.Length!=V9LiveLook.Width)
                        throw new InvalidDataException("typed choice cannot change the look budget");
                    typed=p.index;reason=p.basis;
                    ordered=(int[])ordered.Clone();ordered[^1]=typed;
                }
            }
            bool full=parent.Campaign!=null;
            var menu=parent.LiveQuote=parent.LiveLook.Open(w.CurrentIsMulligan?0:w.State.PlayerTurnNumber(parent.OwnerSeat),raw,
                ordered,parent.OwnerNonForcedCount,typed,reason,full,choices);
            int cap=full?V9LiveCampaign.PlyCap:V9LiveLook.PlyCap;
            booked++;
            V9FullRouteFeedback feedback=null;
            int[] optionSlots=Array.Empty<int>();
            if(fullRoutes>fullFeedback.Count&&full&&
               !w.CurrentIsMulligan && menu.Turn<=7 &&
               (runtimeSmoke || (menu.Turn+parent.ParentId)%3==0 && parent.OwnerSeat==(parent.ParentId/14+parent.ParentId%14)%2) &&
               !feedbackParents.Contains(parent.ParentId))
            {
                // Predeclared eligibility depends only on the public root,
                // not the leaf value, terminal results or actual hidden cards.
                int required=feedbackPortfolio?2:1;
                optionSlots=Enumerable.Range(1,ordered.Length-1).Where(j=>menu.Plans[j]?.Axis!=null)
                    .OrderByDescending(j=>ordered[j]==ordered[0]).Take(required).ToArray();
                if(optionSlots.Length==required)
                {
                    var plans=optionSlots.Select(i=>menu.Plans[i]).ToArray();
                    var cues=new[]{V9LiveCampaign.VisibleCue(w,null,0)}.Concat(plans.Select(x=>
                                     V9LiveCampaign.VisibleCue(w,x.Axis,x.Focus))).ToArray();
                    feedback=new V9FullRouteFeedback(fullFeedback.Count,parent.ParentId,parent.OwnerSeat,
                        menu.Ordinal,menu.Turn,V9LiveCampaign.Key(w),ordered[0],plans,cues);
                    fullFeedback.Add(feedback);feedbackParents.Add(parent.ParentId);
                }
            }
            int worlds=feedback?.Portfolio==true?3:V9LiveLook.Worlds;
            for(int k=0;k<worlds;k++)
            {
                // The reserved third deal is inaccessible to live quotation
                // and to route selection. It is an independent audit only.
                bool held=k>=V9LiveLook.Worlds;
                int noise=held?parent.Guide.PortfolioValidationSeed(w,parent.OwnerNonForcedCount):
                               parent.Guide.ReservationSeed(w,parent.OwnerNonForcedCount,k);
                var prior=parent.Campaign?.AssumedDeck(w,held?-1:k,noise);
                for(int c=0;c<ordered.Length;c++)
                {
                    int which=c==0?0:Array.IndexOf(optionSlots,c)+1;
                    var training=feedback!=null && (c==0||which>0)?feedback.Arms[k,which]:null;
                    if(held&&training==null)continue;
                    if(held)training.Tailing=true;
                    V9MatchWorld branch;
                    V9WorkMeter.IsProposal=true;
                    try{branch=w.ForecastOutcomeAfter(ordered[c],noise,training!=null?V9FullRouteFeedback.TailLimit:cap+2,full,prior);}
                    finally{V9WorkMeter.IsProposal=false;}
                    var shadow=new ActiveLane{LaneId=nextVirtual--,ParentId=parent.ParentId,
                        ArmRole=16+(held?0:k)*menu.Stride+c,OwnerSeat=parent.OwnerSeat,World=branch,
                        Reserved=parent,SourceKind=5,TrainingReceipt=training,HandoffK=menu.Turn+(full?V9LiveCampaign.TurnDepth:V9LiveLook.MaxTurnDepth)};
                    if(full&&branch!=null)
                    {
                        shadow.ShadowWitness=new();
                        shadow.ShadowGuides=Enumerable.Range(0,2).Select(seat=>
                            new V9Guide(graph,seat,noise,V9LiveCampaign.ShadowProofBudget,0)).ToArray();
                        if(menu.Plans[c]?.Axis!=null)
                        {
                            shadow.ShadowPlan=menu.Plans[c];
                            shadow.ShadowCampaign=new V9LiveCampaign(axisIndex,profiles,liveAssemblies,liveStrategy,runtimeCourse);
                            // Route rules after a pool change must not use the
                            // old pool's bindings or intended resource values.
                            shadow.ForkSeed=branch.State.Players[parent.OwnerSeat].ReplacedDeckEpoch;
                        }
                    }
                    if(branch==null)
                    {
                        if(held)training.Finish(null,"unresolved-held-root");
                        else ReturnLive(shadow,null,false);
                    }
                    else forecasts.Enqueue(shadow);
                }
            }
        }
        void PrepareLive(List<ActiveLane> lanes)
        {
            int n=Math.Min(maxLanes,forecasts.Count);
            var q=new ActiveLane[n];
            for(int i=0;i<n;i++)q[i]=forecasts.Dequeue();
            Parallel.For(0,n,parOpts,i=>
            {
                V9WorkMeter.IsProposal=true;V9WorkMeter.Bucket=0;
                try
                {
                    var l=q[i];
                    if(l.TrainingReceipt?.AlreadyPrepared==true)l.TrainingReceipt.AlreadyPrepared=false;
                    else if(!l.World.Stopped)l.World.PrepareDecision();
                }
                finally{V9WorkMeter.IsProposal=false;}
            });
            foreach(var shadow in q)
            {
                var w=shadow.World;
                if(shadow.TrainingReceipt is {Tailing:true} tail)
                {
                    if(w.Stopped||w.CurrentObs==null)
                    {
                        double? score=w.Stopped?w.Score(shadow.OwnerSeat):null;
                        tail.Finish(score,score.HasValue?"terminal":"unresolved-tail");
                        continue;
                    }
                    shadow.SourceKind=5;Array.Clear(shadow.Transmitted);
                    lanes.Add(shadow);liveVirtualRows++;tailVirtualRows++;
                    continue;
                }
                if(w.Stopped||w.CurrentObs==null)
                {ReturnLive(shadow,w.Stopped?w.Score(shadow.OwnerSeat):null,w.Stopped&&w.Score(shadow.OwnerSeat).HasValue);continue;}
                var deep=w.CurrentActor==shadow.OwnerSeat && w.CurrentPrompt==null &&
                         w.State.PlayerTurnNumber(shadow.OwnerSeat)>=shadow.HandoffK;
                int cap=shadow.Reserved.LiveQuote.Full?V9LiveCampaign.PlyCap:V9LiveLook.PlyCap;
                shadow.SourceKind=deep||w.StepsTaken>=cap?6:5;
                Array.Clear(shadow.Transmitted);
                lanes.Add(shadow);liveVirtualRows++;
                if(shadow.SourceKind==6)liveLeafRows++;
            }
        }
        // These branches see the observer's information only and have independent
        // streams from both the real draw and the conditional holdout. Selectors
        // never inspect this study's real outcomes, nor do forecasts become labels.
        void PriceMenu(ActiveLane origin,int pick)
        {
            var w=origin.World;
            int pid=origin.ParentId;
            if(quoteSupport[pid]!=0 || origin.ArmRole!=0 || w.CurrentActor!=origin.OwnerSeat ||
                w.MulliganCount!=2 || origin.PendingGuideSuggestion<0)
                throw new InvalidDataException("Invalid pricing point");
            if(w.CurrentPrompt!=null || w.CurrentLegal==null || w.Runner.ActivePlayer!=origin.OwnerSeat)
            { quoteSupport[pid]=-1;return; }
            var visible=w.OwnVisibleLedger().ToList();
            if(visible.Count==0 || visible.Any(x=>!x.Known))
            { quoteSupport[pid]=-2;return; }
            int[] choices={pick,origin.PendingGuideSuggestion,origin.PendingGuideBackup};
            quoteSupport[pid]=choices[2]<0 ? 2 : 3;
            quotes++;
            V9WorkMeter.IsProposal=true;
            try
            {
                for(int wi=0;wi<2;wi++)
                {
                    int draw=origin.Guide.ReservationSeed(w,origin.OwnerNonForcedCount,wi);
                    for(int m=0;m<quoteSupport[pid];m++)
                    {
                        int q=3*wi+m;
                        var branch=w.ForecastOutcomeAfter(choices[m],draw,180);
                        var probe=new ActiveLane { LaneId=nextVirtual--, ParentId=pid,
                            ArmRole=16+q,SourceKind=5,OwnerSeat=origin.OwnerSeat,World=branch };
                        if(branch==null)DoneProbe(probe,null,-1);
                        else {forecasts.Enqueue(probe);pricedSteps++;}
                    }
                }
            }
            finally {V9WorkMeter.IsProposal=false;}
        }
        void QuoteResult(ActiveLane branch,double? value)
        {
            if(quoteMenu)DoneProbe(branch,value,value.HasValue?1:-1);
            else CompleteQuote(branch,value);
        }
        void CompleteQuote(ActiveLane branch,double? result)
        {
            var parent=branch.Reserved;
            var quote=parent.HeldOffer;
            quote.Finish(branch.ArmRole-16,result);
            if(quote.Ready)
            {
                booked--;
                pendingNewLanes.Enqueue(parent);
            }
        }
        void EnqueueQuotes(ActiveLane lane,V9Maturity.Quote quote)
        {
            if(lane.HeldOffer!=null || lane.ArmRole is not (5 or 4))
                throw new InvalidDataException("Quote from a hypothetical branch");
            lane.HeldOffer=quote;
            quotes++;booked++;
            V9WorkMeter.IsProposal=true;
            try
            {
                for(int j=0;j<4;j++)
                {
                    int draw=lane.Guide.ReservationSeed(lane.World,lane.OwnerNonForcedCount,j/2);
                    var w=lane.World.ForecastOutcomeAfter(j%2==0?quote.Ordinary:quote.Alternative,draw,180);
                    var probe=new ActiveLane { LaneId=nextVirtual--, ParentId=lane.ParentId,
                        ArmRole=16+j,SourceKind=5,OwnerSeat=lane.OwnerSeat,World=w,Reserved=lane };
                    if(w==null)CompleteQuote(probe,null);
                    else {forecasts.Enqueue(probe);pricedSteps++;}
                }
            }
            finally {V9WorkMeter.IsProposal=false;}
        }
        void PrepareQuotes(List<ActiveLane> lanes)
        {
            // A fixed per-wave budget schedules work, never limits how
            // many real turns an accepted reservation is allowed to span.
            int n=Math.Min(maxLanes,forecasts.Count);
            var batch=new ActiveLane[n];
            for(int j=0;j<n;j++)batch[j]=forecasts.Dequeue();
            Parallel.For(0,n,parOpts,j=>
            {
                var w=batch[j].World;
                if(!w.Stopped)w.PrepareDecision();
            });
            foreach(var l in batch)
            {
                var w=l.World;
                if(w.Stopped || w.CurrentObs==null)
                { QuoteResult(l,w.Stopped ? w.Score(l.OwnerSeat) : null);continue; }
                Array.Clear(l.Transmitted);
                lanes.Add(l);pricedFrames++;
            }
        }
        var firstOld=factorial?Enumerable.Repeat(-1,count).ToArray():null;
        var firstNew=factorial?Enumerable.Repeat(-1,count).ToArray():null;

        void SpawnNextParent()
        {
            int pIdx = nextParentIdx++;
            var restored=restoredStarts?[pIdx];
            int origin=lockedRoots?[pIdx].Origin??pIdx;
            int cell = restored?.Cell ?? (cellWeights != null
                ? SampleWeighted(new Random(unchecked(seed * 73856093 ^ (origin * 19349663))), activeCells, cellWeights)
                : activeCells[origin % activeCells.Length]);
            int gameSeed=restored?.GameSeed??ParentSeed(domain,seed,origin);
            int forkSeed=ParentSeed(domain,seed,origin,fork:true);
            // Fix P0-1: activeCells already alternates FirstPlayer = cell % 2 (0, 1, 0, 1, ...) and covers both (d0, d1) & (d1, d0).
            // The unweighted grid is balanced on whole cycles. Weighted training is only balanced in expectation
            // when total mass is equal on the two first-player strata.
            int ownerSeat = restored?.Seat??0;

            // Assignment is made once, before play. No deck, outcome or future RNG in the choice.
            if (stopStudy) stopTurn[pIdx]=1+(int)((uint)GuideSeed(seed^0x6C1208,pIdx)%7);
            int selectorSeed=ParentSeed(domain,seed^0x5A17C3,pIdx,fork:true);
            var rng = new Random(selectorSeed);
            int handoffK = SampleWeighted(rng, kValues, kWeights);

            int sourceKind;
            int budgetBucket = 0;
            bool studentPrefix = false;
            int initRole = 0;
            bool guideAfter = false;
            if (mode == "natural")
            {
                sourceKind = 0;
                budgetBucket = 0;
                studentPrefix = true;
                initRole = 5;
            }
            else if (mode == "search_distill")
            {
                // Group A: 40% student-autonomous prefix + 60% teacher prefix -> queries teacher Q_T on BOTH!
                sourceKind = 2;
                initRole = 0;
                if (handoffK < 1) handoffK = 1;
                // A has only two sources. Steer by cumulative work as in B/C, with
                // one guaranteed autonomous prefix even in a one-lane diagnostic.
                studentPrefix = pIdx==0 ? naturalRatio>0 : (V9WorkMeter.Total<500
                    ? rng.NextDouble()<naturalRatio : V9WorkMeter.BySource[0] < naturalRatio*V9WorkMeter.Total);
                budgetBucket = studentPrefix ? 0 : 1;
            }
            else if (mode == "four_cell")
            {
                sourceKind = 3;
                budgetBucket = 1;
                initRole = 0;
                if (handoffK < 1) handoffK = 1;
            }
            else if (mode == "exit_curve")
            {
                // Section 2.1 exact paired exit curve J_g(k):
                // All parents pIdx=0..count-1 run at the SAME k = kValues[0] on identical (cell, gameSeed, ownerSeat):
                //   k == 0    -> pure student J_g(0)
                //   k >= 9999 -> full teacher J_g(inf)
                //   1 <= k    -> teacher for steps 1..k, student for steps > k
                sourceKind = 4;
                budgetBucket = 1;
                initRole = 1;
                if (sharedExits) initRole=0;
                handoffK = sharedExits ? kValues[^1] : kValues[0];
                guideAfter = handoffK >= 9999;
            }
            else
            {
                // Section 5.3 TRANSITION-BUDGET steering: steer new parents toward 40% natural / 40% scheduled / 20% uniform
                // based on actual cumulative engine transitions (not just raw parent count!).
                double totT = Math.Max(1.0, V9WorkMeter.Total);
                double defNat = naturalRatio - (V9WorkMeter.BySource[0] / totT);
                double defSch = teacherRatio - (V9WorkMeter.BySource[1] / totT);
                double defUni = Math.Max(0.0, 1.0 - naturalRatio - teacherRatio) - (V9WorkMeter.BySource[2] / totT);
                if (V9WorkMeter.Total < 500)
                {
                    double u = rng.NextDouble();
                    budgetBucket = u < naturalRatio ? 0 : (u < naturalRatio + teacherRatio ? 1 : 2);
                }
                else
                {
                    budgetBucket = (defNat >= defSch && defNat >= defUni) ? 0 : (defSch >= defUni ? 1 : 2);
                }

                if (budgetBucket == 0)
                {
                    sourceKind = 0;
                    studentPrefix = true;
                    handoffK = Math.Max(1, coverage[rng.Next(coverage.Length)]);
                }
                else if (budgetBucket == 1)
                {
                    sourceKind = 1;
                    studentPrefix = false;
                    handoffK = Math.Max(1, handoffK);
                }
                else
                {
                    sourceKind = 1;
                    studentPrefix = false;
                    handoffK = Math.Max(1, coverage[rng.Next(coverage.Length)]);
                }
            }

            var world = restored?.World??new V9MatchWorld(pool, roster, graph, ruleIndex, cell, gameSeed, stepLimit, extended);
            openings[pIdx]=restored?.Opening??OpeningCommitment(world,gameSeed);
            if(lockedRoots!=null && !string.Equals(openings[pIdx],lockedRoots[pIdx].Opening,StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("fixed causal root opening changed");
            // The same pre-mulligan opening, before either policy acts. No future cards,
            // empirical mechanism labels, deck IDs or outcomes enter the stratum.
            string key = dependencyByParent[pIdx]=OpeningDependency(world,graph,ownerSeat);
            if (mode=="handoff" && budgetBucket==1)
            {
                scheduledParents.Add(pIdx);
                if (strata.TryGetValue(key,out var weights))
                    handoffK=Math.Max(1,SampleWeighted(new Random(selectorSeed),kValues,weights));
            }
            if(orderProbe)orders[pIdx]=new V9OrderProbe();
            var guide = new V9Guide(graph, ownerSeat, GuideSeed(seed,origin), solverBudget, maxTurnSpan, tacticalMargin);
            int ownerDeckIdx = ownerSeat == 0 ? world.Deck0Index : world.Deck1Index;
            active.Add(new ActiveLane
            {
                LaneId = nextLaneId++,
                ParentLaneId = 0,
                ParentId = pIdx,
                Cue=resourceBlock ? blocks[pIdx]=new V9Cue() : null,
                Ladder = ladderByParent[pIdx] = practice ? V9ExitLadder.Practice(handoffK,ladderWindow,ladderCuts)
                    : sharedExits ? V9ExitLadder.Exits(kValues) : null,
                ArmRole = initRole,
                OwnerSeat = ownerSeat,
                HandoffK = handoffK,
                SourceKind = sourceKind,
                BudgetBucket = budgetBucket,
                StudentPrefix = studentPrefix,
                ForkSeed = forkSeed,
                GuideControlsOwnerAfterFork = guideAfter,
                World = world,
                RestoredPrepared=restored!=null,
                Guide = guide,
                IsolatedTracker = restored?.PrefixObserver ?? new V9IsolatedMechanismTracker(ownerSeat, ownerDeckIdx),
            });
            if(runtimeLook)
            {
                var raw=active[^1];
                raw.LiveLook=new V9LiveLook();
                if(runtimeGoal)raw.GoalTape=new V9PublicPlaybook();
                if(contextCompare)raw.Campaign=new V9LiveCampaign(axisIndex,profiles,liveAssemblies,liveStrategy);
                if(runtimeCorpus)
                {
                    raw.ArmRole=7;
                    if(runtimePlan)raw.Campaign=new V9LiveCampaign(axisIndex,profiles,liveAssemblies,liveStrategy,runtimeCourse);
                    if(lockedRoots!=null)raw.Focused=new V9FocusProof(lockedRoots[pIdx],axisIndex.Scale);
                    if(symmetric)
                    {
                        raw.Seats=new ActiveLane.SeatSearch[2];
                        raw.RememberSeat();
                        raw.Seats[1]=new(new V9Guide(graph,1,GuideSeed(seed,origin),solverBudget,maxTurnSpan,tacticalMargin),
                            new V9LiveLook(),new V9LiveCampaign(axisIndex,profiles,liveAssemblies,liveStrategy),
                            new V9PublicPlaybook(),0);
                    }
                    return;
                }
                for(int role=runtimeCompare?7:6;role<=7;role++)
                {
                    var twin=new V9MatchWorld(pool,roster,graph,ruleIndex,cell,gameSeed,stepLimit,extended);
                    if(OpeningCommitment(twin,gameSeed)!=openings[pIdx])throw new InvalidDataException("unmatched live look opening");
                    var added=MakeForkLane(raw,nextLaneId++,role,twin,false,new V9IsolatedMechanismTracker(ownerSeat,ownerDeckIdx));
                    added.ParentLaneId=0;
                    added.LiveLook=new V9LiveLook();
                    if(runtimeGoal)
                    {
                        added.GoalTape=new V9PublicPlaybook();
                        if(role==7)
                        {
                            if(runtimePlan)added.Campaign=new V9LiveCampaign(axisIndex,profiles,liveAssemblies,liveStrategy);
                            else added.Nomination=new V9LookNomination(axisIndex,profiles);
                        }
                    }
                    active.Add(added);
                }
                return;
            }
            if(course)
            {
                if(ownerSeat!=0 || initRole!=5)throw new InvalidDataException("non-natural course start");
                var root=active[^1];
                int salt=GuideSeed(unchecked(seed^0x7312953),pIdx);
                // An independent start time, not an oracle for whether a future
                // intervention will work. Seed, cell and cutoff are never inputs.
                int onset=stagger ? 1+new Random(unchecked(salt^0x1623685)).Next(7) : 0;
                if(cuts)
                {
                    root.Course=new V9Course(3,true,salt,links,true);
                    return;
                }
                root.Course=new V9Course(portfolio?3:0,slate||guardSources||axis&&!entire,salt,links,pressureOnly:portfolio,all:slate||guardSources);
                if(entire)root.Workshop=new V9ColdWorkshop(profiles,axisIndex,5,guardSources,syllabus,portfolio,onset,assembly,slate,routeQuote,longQuote,isolateQuote);
                // All arms start BEFORE mulligan, with the same shuffled
                // draw, game, solver and sampling streams. No synthetic forks.
                for(int k=1;k<(slate?4:syllabus?2:guardSources?4:entire?6:axis?4:V9Course.Arms.Length);k++)
                {
                    var twin=new V9MatchWorld(pool,roster,graph,ruleIndex,cell,gameSeed,stepLimit,extended);
                    if(OpeningCommitment(twin,gameSeed)!=openings[pIdx])
                        throw new InvalidDataException("different course opening");
                    var branch=MakeForkLane(root,nextLaneId++,slate?5+k:syllabus?6:V9Course.Arms[k],twin,false,
                         new V9IsolatedMechanismTracker(ownerSeat,ownerDeckIdx));
                    branch.ParentLaneId=0;
                    if(entire)
                    {
                        int arm=branch.ArmRole;
                        bool board=!slate && (portfolio || (guardSources ? arm is 8 or 9 : arm is 4 or 6));
                        branch.Course=new V9Course(board?3:0,slate||guardSources||arm!=8,salt,links,pressureOnly:board,all:true);
                        branch.Workshop=new V9ColdWorkshop(profiles,axisIndex,arm,guardSources,syllabus,portfolio,onset,assembly,slate,routeQuote,longQuote,isolateQuote);
                    }
                    else
                    {
                        branch.Course=axis?new V9Course(k==1?3:0,true,salt,links,pressureOnly:k==1):
                            new V9Course(k%4,k>=4,salt,links);
                        if(axis && k>=2)branch.PlanAxis=new V9RouteProgram(axisIndex,k==3);
                    }
                    pendingNewLanes.Enqueue(branch);
                }
            }
            if (anchored)
            {
                // Independent unassisted replay, from the same natural start and before any score is seen.
                var own = new V9MatchWorld(pool, roster, graph, ruleIndex, cell, gameSeed, stepLimit, extended);
                if (OpeningCommitment(own,gameSeed)!=openings[pIdx])
                    throw new InvalidDataException("Unassisted replay did not reproduce the locked opening.");
                pendingNewLanes.Enqueue(new ActiveLane { LaneId=nextLaneId++, ParentId=pIdx,
                    ArmRole=9, OwnerSeat=ownerSeat, HandoffK=handoffK, SourceKind=3, BudgetBucket=budgetBucket, StudentPrefix=true,
                    HandoffCompleted=true, ForkSeed=forkSeed, World=own, Guide=guide.Clone() });
            }
        }

        try
        {
        // A hard cap may interrupt the newest wave. Train only the closed parent prefix,
        // never whichever (usually shortest) arms happened to finish first.
        while (nextParentIdx < count || active.Count > 0 || pendingNewLanes.Count > 0 || forecasts.Count>0)
        {
            while (pendingNewLanes.Count > 0 && active.Count < maxLanes * 2)
                active.Add(pendingNewLanes.Dequeue());
            while (active.Count < maxLanes && nextParentIdx < count && booked<maxLanes && (!course||pendingNewLanes.Count<maxLanes))
                SpawnNextParent();

            if (active.Count == 0 && forecasts.Count==0) break;

            // Prepare all active lanes concurrently
            Parallel.For(0, active.Count, parOpts, i =>
            {
                var lane = active[i];
                V9WorkMeter.Bucket = lane.BudgetBucket;
                V9WorkMeter.IsProposal = true;
                lane.CrossRebound = false;
                if(lane.HeldOffer!=null)
                {
                    if(!market || !lane.HeldOffer.Ready || lane.World.CurrentObs==null ||
                       lane.PendingGuideBackup!=-6)throw new InvalidDataException("Bad resumed decision");
                    return;
                }
                lane.IsCurrentHandoffPoint = false;
                lane.PendingGuideSuggestion = -1;
                lane.PendingGuideBackup = -1;
                    lane.GroupACandidates = Array.Empty<int>();
                    lane.GroupACompared = Array.Empty<int>();
                lane.GroupAQ = Array.Empty<float>();

                if(lane.RestoredPrepared)
                {
                    if(lane.World.CurrentObs==null||lane.World.Stopped)
                        throw new InvalidDataException("restored root is not ready");
                    lane.RestoredPrepared=false;
                }
                else if (!lane.World.PrepareDecision())return;
                lane.SwitchSeat(lane.World.CurrentActor);
                var gd=lane.Guide;
                var suffixBefore=(gd.SuffixChecks,gd.SuffixRejections,gd.SuffixTransitions);
                var old=(gd.CrossTurnAttempts,gd.CrossTurnFound,gd.CrossTurnExecuted,
                         gd.RebindsFailed,gd.UnresolvedTasks,gd.TasksResumed);

                bool isOwner = lane.World.CurrentActor == lane.OwnerSeat;
                bool isNonForced = lane.World.ActionCount > 1;

                if (isOwner && !isNonForced)
                {
                    gd.AdvanceForced(lane.World);
                    if(planCross && lane.Preparation!=null)
                    {
                        int failed=lane.Preparation.RebindsFailed;
                        lane.Preparation.AdvanceForced(lane.World);
                        leadMiss[lane.ParentId*10+lane.ArmRole]+=lane.Preparation.RebindsFailed-failed;
                    }
                }
                if(runtimeLook)
                {
                    var w=lane.World;
                    lane.CachedCampaign=-1;
                    if((lane.ArmRole>=6||runtimeCompare)&&isOwner)
                    {
                        lane.Campaign?.StartDecision(w);
                        if(isNonForced&&w.MulliganCount==2)
                        {
                            lane.PendingGuideSuggestion=gd.SuggestAction(w,-1,proofOnly:true);
                            if(gd.ConsultedTactical)throw new InvalidDataException("unproved same-turn fallback");
                            if(lane.PendingGuideSuggestion>=0)lane.LiveLook.Proofs++;
                        }
                        if(lane.Campaign!=null)lane.CachedCampaign=lane.Campaign.Continue(w,lane.PendingGuideSuggestion);
                        bool preserve=isNonForced&&lane.Focused?.QuoteAlternate(w,lane.OwnerNonForcedCount,lane.PendingGuideSuggestion)==true;
                        if(preserve)lane.PendingGuideBackup=-13;
                        bool open=!preserve&&(lane.Campaign!=null?lane.Campaign.CanOpen(w):
                            w.CurrentLegal!=null&&w.CurrentPrompt==null&&lane.LiveLook.CanOpen(w.State.PlayerTurnNumber(lane.OwnerSeat)));
                        if(isNonForced&&lane.PendingGuideSuggestion<0&&lane.CachedCampaign<0&&open&&
                           (lane.ArmRole==7||runtimeCompare)&& (w.CurrentIsMulligan||w.Runner.ActivePlayer==lane.OwnerSeat))
                        {
                            var pool=w.OwnVisibleLedger().ToArray();
                            // Unknown replacement: tactical proofs and raw policy
                            // still act; no invented long-route stock.
                            if(pool.Length!=0&&!pool.Any(e=>!e.Known))lane.PendingGuideBackup=-12;
                        }
                    }
                }
                else if (commonMulligan && lane.World.CurrentIsMulligan)
                {
                    // Explicit paired isolation: legal return-none on both seats, not the scored main table.
                    lane.PendingGuideSuggestion=Enumerable.Range(0,lane.World.ActionCount)
                        .Single(j=>lane.World.CurrentPromptMenu.Choices[j].Length==0);
                }
                else if(course)
                {
                    int before=gd.ProposalsAttempted;
                    lane.CloseProposal=lane.Course!=null && isOwner && isNonForced && (lane.Workshop?.Ready(lane.World)??true)?lane.Course.Finish(lane.World,gd):-1;
                    lane.AttemptsHere=gd.ProposalsAttempted-before;
                }
                else if(supply && lane.Bundle!=null && lane.CompletionActive && lane.FinishAfter>0 &&
                         isOwner && isNonForced && lane.World.Runner.ActivePlayer==lane.OwnerSeat &&
                         lane.World.State.PlayerTurnNumber(lane.OwnerSeat)>lane.FinishAfter)
                {
                    int q=gd.ProposalsAttempted;
                    lane.PendingGuideSuggestion=gd.SuggestAction(lane.World,-1,proofOnly:true);
                    lane.Bundle.Consulted(gd.ProposalsAttempted-q);
                    if(gd.ConsultedTactical)throw new InvalidDataException("Ungrounded release");
                }
                else if(prepCross && lane.FinishAfter>0 && !lane.CompletionClosed && isOwner && isNonForced &&
                    lane.World.State.PlayerTurnNumber(lane.OwnerSeat)>lane.FinishAfter)
                {
                    // The first policy controls the whole remainder of its
                    // current turn. The helper can never influence it here.
                    int before=gd.ProposalsAttempted;
                    lane.PendingGuideSuggestion=gd.SuggestAction(lane.World,-1,proofOnly:true);
                    if(gd.ConsultedTactical)throw new InvalidDataException("Unproved fallback");
                    int role=lane.CompletionActive?lane.ArmRole:WithFinish(lane.ArmRole);
                    closeQueries[10*lane.ParentId+role]+=gd.ProposalsAttempted-before;
                }
                else if(planCross && (lane.ArmRole is 5 or 4) && isOwner && isNonForced &&
                    lane.World.MulliganCount==2 && lane.World.Runner.ActivePlayer==lane.OwnerSeat &&
                    (lane.FinishAfter==0 || lane.World.State.PlayerTurnNumber(lane.OwnerSeat)==lane.FinishAfter))
                {
                    var gen=lane.Preparation ??=new V9Guide(graph,lane.OwnerSeat,
                        unchecked(GuideSeed(seed,lane.ParentId)^0x3391d64f),solverBudget,1);
                    int asks=gen.CrossTurnAttempts,found=gen.CrossTurnFound,errors=gen.RebindsFailed;
                    int decision=gen.ProposePreparation(lane.World,lane.FinishAfter!=0);
                    if(lane.ArmRole==5)
                    {
                        leadAttempt[lane.ParentId]+=gen.CrossTurnAttempts-asks;
                        leadCount[lane.ParentId]+=gen.CrossTurnFound-found;
                    }
                    leadMiss[lane.ParentId*10+lane.ArmRole]+=gen.RebindsFailed-errors;
                    if(decision>=0)
                    {
                        lane.PendingGuideSuggestion=decision;
                        lane.PendingGuideBackup=-8;
                    }
                }
                else if(resolve && isOwner && isNonForced && lane.World.MulliganCount==2 &&
                    lane.World.Runner.ActivePlayer==lane.OwnerSeat && (lane.Answer==null ?
                      lane.ArmRole==5 && lane.World.CurrentPrompt==null && lane.World.State.PlayerTurnNumber(lane.OwnerSeat)<=12 :
                      lane.Answer.Active(lane.World)))
                    lane.PendingGuideBackup=-6;
                else if(bundle && !resolve && isOwner && isNonForced && lane.World.MulliganCount==2 &&
                    (lane.World.CurrentPrompt==null || settle && lane.Debt?.PendingTarget==true) &&
                    lane.World.Runner.ActivePlayer==lane.OwnerSeat &&
                    (debt ? (lane.Debt==null ? lane.ArmRole==5 && lane.World.State.PlayerTurnNumber(lane.OwnerSeat)<=8 : lane.Debt.Continue)
                          : (lane.Bundle==null ? lane.ArmRole==5 && lane.World.State.PlayerTurnNumber(lane.OwnerSeat)<=8
                                              : lane.Bundle.Open(lane.World))))
                    lane.PendingGuideBackup=-6;
                else if(!bundle && !planCross && maturity && (lane.ArmRole==5 || exchange && lane.ArmRole==4) && isOwner && !Option(lane).Finished &&
                    (!prepCross || lane.FinishAfter==0 && lane.World.State.PlayerTurnNumber(lane.OwnerSeat)<=6) &&
                    lane.World.MulliganCount==2 && lane.World.CurrentPrompt==null &&
                    lane.World.CurrentLegal is {Count:>0} && lane.World.Runner.ActivePlayer==lane.OwnerSeat)
                    lane.PendingGuideBackup=-6;
                else if(resourceBlock && lane.Cue!=null && isOwner && isNonForced)
                {
                    lane.PendingGuideSuggestion=lane.Cue.Suggest(lane.World,gd);
                    if(lane.Cue.AtHold)lane.PendingGuideBackup=-4;
                }
                else if (budgetSearch && isOwner && isNonForced)
                    lane.PendingGuideSuggestion=gd.SuggestAction(lane.World,-1,false);
                else if (lane.SourceKind == 4 && isOwner && isNonForced && (!sharedExits || lane.Ladder!=null))
                {
                    // Single-arm paired exit curve J_g(k): teacher controls steps 1..HandoffK (or all if >= 9999), student thereafter
                    int nextNonForced = lane.OwnerNonForcedCount + 1;
                    if (lane.GuideControlsOwnerAfterFork || (lane.HandoffK > 0 && nextNonForced <= lane.HandoffK))
                        lane.PendingGuideSuggestion = lane.Guide.SuggestAction(lane.World, studentPick: -1, allowExploreAlternative: false);
                }
                else if (lane.ArmRole == 0 && !lane.HandoffCompleted && isOwner && isNonForced)
                {
                    int nextNonForced = lane.OwnerNonForcedCount + 1;
                    if (practice && nextNonForced>=lane.HandoffK)
                    {
                        // Every comparison is chosen before its result. No next-step oracle,
                        // no alternative upon agreement and no implicit random label on deferral.
                        lane.IsCurrentHandoffPoint=true;
                        if(terminalOnly)
                        {
                            // No mulligan overrides, fallback plays, setup labels or
                            // opponent lookahead. Search clocks count only this spine.
                            if(lane.SourceKind!=0 || lane.BudgetBucket!=0 || !lane.StudentPrefix)
                                throw new InvalidDataException("Wrong terminal lane");
                            int before=gd.ProposalsAttempted;
                            int action=gd.SuggestAction(lane.World,-1,proofOnly:true);
                            if(gd.ConsultedTactical)throw new InvalidDataException("Unexpected fallback");
                            terminalCalls[lane.ParentId]+=gd.ProposalsAttempted-before;
                            if(action>=0)terminalOffers[lane.ParentId]++;
                            lane.PendingGuideSuggestion=action;
                        }
                        else if(assetStudy)
                        {
                            // Nomination arrives separately from the actual student move.
                            if(lane.World.MulliganCount==2 && (menuChoice || (lane.World.CurrentPrompt==null &&
                                lane.World.CurrentLegal is { Count: >1 } && lane.World.Runner.ActivePlayer==lane.OwnerSeat)))
                                lane.PendingGuideBackup=-5;
                        }
                        else if(orderProbe)
                        {
                            var nomination=orders[lane.ParentId];
                            lane.PendingGuideSuggestion=nomination.Offer(lane.World,gd,delayOrder);
                            // -4: withhold only if pi itself wants to use this
                            // object. Query pi again in the same batch, masking
                            // that single action. No learned score in the VM.
                            if (nomination.NominateHold) lane.PendingGuideBackup=-4;
                        }
                        else if(stopStudy)
                        {
                            // Stop-only excludes active attacks. The neural comparison
                            // covers all action classes and commits a pair from pi.
                            int rootId=lane.ParentId;
                            if (stopPoint[rootId]==0 && (!voteFallback || ballotAt[rootId]==0) && lane.World.CurrentPrompt==null &&
                                lane.World.CurrentLegal is { Count: >1 } legal &&
                                lane.World.State.PlayerTurnNumber(lane.OwnerSeat)>=stopTurn[rootId] &&
                                (neuralMeter || !legal.Any(move=>move.Kind==PlayerActionKind.Attack)))
                            {
                                int end=legal.FindIndex(move=>move.Kind==PlayerActionKind.EndTurn);
                                if (voteFallback)
                                {
                                    // No dummy action or future label is allowed to manufacture
                                    // a disagreement. Use the real symbolic and tactical gates.
                                    ballotAt[rootId]=nextNonForced;
                                    int offered=gd.SuggestAction(lane.World,-1,false,forceSolver:true);
                                    if(!gd.ConsultedTactical)
                                    {
                                        ballotKind[rootId]=1;
                                        gd.InvalidateBinding();
                                    }
                                    else if(offered<0) ballotKind[rootId]=2;
                                    else
                                    {
                                        ballotKind[rootId]=3;
                                        lane.PendingGuideSuggestion=offered;
                                        lane.PendingGuideBackup=-3;
                                    }
                                }
                                else if (neuralMeter)
                                {
                                    stopPoint[rootId]=nextNonForced;
                                    lane.PendingGuideBackup=-2;
                                }
                                else if (end>=0) { stopPoint[rootId]=nextNonForced; lane.PendingGuideSuggestion=end; }
                            }
                        }
                        else
                        {
                            bool first=nextNonForced==lane.HandoffK;
                            lane.PendingGuideSuggestion=first && lane.BudgetBucket==2
                                ? gd.SuggestExploreAlternative(lane.World,excludeIdx:-1)
                                : gd.SuggestAction(lane.World,-1,false,forceSolver:first);
                        if (deferFallback && lane.SourceKind==0 && !(first && lane.BudgetBucket==2)
                            && gd.ConsultedTactical && lane.PendingGuideSuggestion>=0)
                        {
                            // Defer to the actual student's move from this very
                            // observation. No disagreement label is manufactured.
                            lane.PendingGuideSuggestion=-1;
                            System.Threading.Interlocked.Increment(ref deferredTactics);
                        }
                        }
                    }
                    else if (nextNonForced == lane.HandoffK)
                    {
                        lane.IsCurrentHandoffPoint = true;
                        int primaryA;
                        if (lane.BudgetBucket == 2 && lane.SourceKind == 1)
                        {
                            // Uniform exploration arm: pick prior-independent alternative directly without wasting full Teacher search!
                            primaryA = lane.Guide.SuggestExploreAlternative(lane.World, excludeIdx: -1);
                        }
                        else
                        {
                            // Pure symbolic plan + tactical lookahead (forceSolver=true so fork point is never skipped by _turnSolverCalls!)
                            primaryA = lane.Guide.SuggestAction(lane.World, studentPick: -1, allowExploreAlternative: false, forceSolver: true);
                        }
                        bool allowExplore = lane.SourceKind == 0 || lane.SourceKind == 1 || lane.SourceKind == 2;
                        if (primaryA >= 0)
                        {
                            lane.PendingGuideSuggestion = primaryA;
                            // Natural/scheduled agreement is real evidence, not a signal to swap candidates.
                            // The uniform arm has already selected an alternative before seeing the student's pick.
                            lane.PendingGuideBackup = -1;
                        }
                        else if (allowExplore)
                        {
                            int alt1 = lane.Guide.SuggestExploreAlternative(lane.World, excludeIdx: -1);
                            lane.PendingGuideSuggestion = alt1;
                            lane.PendingGuideBackup = -1;
                        }

                        if (sendGroupAQ)
                        {
                            // Diverse up-to-6 candidate set covering primaryA, distinct action kinds, distinct fuse products, and EndTurn
                            var candList = new List<int>();
                            void AddCand(int idx)
                            {
                                if (idx >= 0 && idx < lane.World.ActionCount && !candList.Contains(idx) && candList.Count < 6)
                                    candList.Add(idx);
                            }
                            AddCand(lane.PendingGuideSuggestion);
                            AddCand(lane.PendingGuideBackup);
                            if (lane.World.CurrentLegal != null && lane.World.CurrentPrompt == null)
                            {
                                var seenKinds = new HashSet<PlayerActionKind>();
                                var seenFuseProducts = new HashSet<int>();
                                // Reserve EndTurn before the first six menu slots are exhausted.
                                AddCand(lane.World.CurrentLegal.FindIndex(x => x.Kind == PlayerActionKind.EndTurn));
                                for (int c = 0; c < lane.World.CurrentLegal.Count && candList.Count < 6; c++)
                                {
                                    var la = lane.World.CurrentLegal[c];
                                    if (la.Kind == PlayerActionKind.EndTurn) continue;
                                    if (la.Kind == PlayerActionKind.FuseCards && lane.World.CurrentObs != null
                                        && c < lane.World.CurrentObs.ProductRules.Length)
                                    {
                                        int pr = lane.World.CurrentObs.ProductRules[c];
                                        if (pr >= 0 && seenFuseProducts.Add(pr) && seenFuseProducts.Count <= 2)
                                            AddCand(c);
                                    }
                                    else if (seenKinds.Add(la.Kind))
                                    {
                                        AddCand(c);
                                    }
                                }

                            }
                            for (int c = 0; c < lane.World.ActionCount && candList.Count < 6; c++)
                                AddCand(c);
                            lane.GroupACandidates=candList.ToArray();
                        }
                    }
                    else if (nextNonForced < lane.HandoffK && !lane.StudentPrefix && (lane.SourceKind == 1 || lane.SourceKind == 2 || lane.SourceKind == 3))
                    {
                        // Teacher controls prefix before k (skipped when lane.StudentPrefix == true for natural_fork or Group A autonomous prefix!)
                        lane.PendingGuideSuggestion = lane.Guide.SuggestAction(lane.World, studentPick: -1, allowExploreAlternative: false);
                    }
                }
                else if (lane.GuideControlsOwnerAfterFork && isOwner && isNonForced)
                {
                    lane.PendingGuideSuggestion = lane.Guide.SuggestAction(lane.World, studentPick: -1, allowExploreAlternative: false);
                }
                System.Threading.Interlocked.Add(ref suffixChecks,gd.SuffixChecks-suffixBefore.SuffixChecks);
                        System.Threading.Interlocked.Add(ref suffixRejected,gd.SuffixRejections-suffixBefore.SuffixRejections);
                        System.Threading.Interlocked.Add(ref suffixTransitions,gd.SuffixTransitions-suffixBefore.SuffixTransitions);
                        System.Threading.Interlocked.Add(ref crossAttempts,gd.CrossTurnAttempts-old.CrossTurnAttempts);
                System.Threading.Interlocked.Add(ref crossPlans,gd.CrossTurnFound-old.CrossTurnFound);
                System.Threading.Interlocked.Add(ref rebindFailed,gd.RebindsFailed-old.RebindsFailed);
                System.Threading.Interlocked.Add(ref refinementsPending,gd.UnresolvedTasks-old.UnresolvedTasks);
                System.Threading.Interlocked.Add(ref resumed,gd.TasksResumed-old.TasksResumed);
                lane.CrossRebound = gd.CrossTurnExecuted > old.CrossTurnExecuted;
            });

            // Harvest newly finished lanes
            var readyLanes = new List<ActiveLane>(active.Count);
            foreach (var lane in active)
            {
                lane.Bundle?.Boundary(lane.World);
                if (lane.World.Stopped || lane.World.CurrentObs == null)
                {
                    if(runtimeLook&&symmetric)
                    {
                        lane.RememberSeat();
                        for(int u=0;u<2;u++)
                        {
                            var a=lane.Seats[u];
                            runtimeRows.Add(a.Look.Receipt(lane.ParentId,lane.ArmRole,a.Campaign.Receipt(),seat:u));
                            a.Tape.Save(playbookOut,lane.ParentId,lane.ArmRole,u);
                        }
                    }
                    else
                    {
                        if(runtimeLook)
                        {
                            if(lane.Focused is {Started:false})throw new InvalidDataException("did not reach precommitted causal menu");
                            runtimeRows.Add(lane.LiveLook.Receipt(lane.ParentId,lane.ArmRole,lane.Campaign?.Receipt(),lane.Focused?.Receipt()));
                        }
                        if(runtimeGoal)lane.GoalTape.Save(playbookOut,lane.ParentId,lane.ArmRole);
                    }
                    if(lane.Course!=null)
                    {
                        courses.Add(lane.Course.Receipt(lane.ParentId,lane.ArmRole));
                        if(entire)axisReports.Add(lane.Workshop.Save(playbookOut,lane.ParentId));
                        if(lane.PlanAxis!=null)axisReports.Add(lane.PlanAxis.Report(lane.ParentId,lane.ArmRole));
                        if(cuts)rawExit[lane.ParentId]=lane.Course.Baseline;
                    }
                    if(lane.Answer!=null)packages.Add(lane.Answer.Report(lane.ParentId,lane.ArmRole));
                    if(lane.Debt!=null)packages.Add(lane.Debt.Receipt(lane.ParentId,lane.ArmRole));
                    if(lane.Bundle!=null)packages.Add(lane.Bundle.Receipt(lane.ParentId,lane.ArmRole));
                    double? sc = lane.World.Score(lane.ScoreSeat);
                    int outCode = sc.HasValue ? (sc.Value > 0.75 ? 2 : (sc.Value > 0.25 ? 1 : 0)) : -1;
                    finishedBuffer.Add(new FinishedRecord
                    {
                        LaneId = lane.LaneId,
                        ParentId = lane.ParentId,
                        ArmRole = lane.ArmRole,
                        OwnerSeat = lane.ScoreSeat,
                        OutcomeCode = outCode,
                        Steps = lane.World.StepsTaken,
                        OwnerDeckIdx = 0, // Strictly de-identified in training IPC; deck stats stay in File 3 only!
                    });
                    if (lane.IsolatedTracker != null)
                    {
                        lane.IsolatedTracker.RecordFinal(lane.World);
                        // Buffer until wave ends so EngineCap/ForwardCap only commits ParentId < completePrefix (no short-game survivorship bias!).
                        var row = new { parent=lane.ParentId, role=lane.ArmRole, score=sc,
                            opening_sha256=openings[lane.ParentId],
                            deck=lane.World.Deck0Index, other=lane.World.Deck1Index, first=lane.World.FirstPlayer,
                            matchup=V8BlindBenchHarness.ComputeDeckPairSplit(decksOnly[lane.World.Deck0Index],decksOnly[lane.World.Deck1Index]),
                            reason=lane.World.Reason, stopStep=lane.World.StepsTaken,
                            unknown=sc.HasValue?null:lane.World.UnknownReason,
                            mechanism=lane.IsolatedTracker.Snapshot() };
                        finishedIsolated.Add((lane.ParentId, lane.ArmRole, lane.SourceKind, lane.IsolatedTracker, sc, row));
                    }
                }
                else
                {
                    readyLanes.Add(lane);
                }
            }
            active = readyLanes;

            int realB=active.Count;
            if(runtimeLook)PrepareLive(active);
            if(neuralMeter) PrepareForecasts(active);
            if(market || quoteMenu) PrepareQuotes(active);
            int B = active.Count;
            int NF = finishedBuffer.Count;
            if (B == 0 && NF == 0) continue;
            V9WorkMeter.Query(B);

            int eMax = B > 0 ? Math.Max(1, active.Max(l => l.World.CurrentObs.EntityCount)) : 0;
            int tMax = B > 0 ? Math.Max(1, active.Max(l => l.World.CurrentObs.EventCount-l.PriorEvents)) : 0;
            int aMax = B > 0 ? Math.Max(1, active.Max(l => l.World.CurrentObs.ActionCount)) : 0;
            int mTotal = B > 0 ? active.Sum(l => l.World.CurrentObs.MaterialIdx.Length) : 0;

            SendHeader(B, eMax, tMax, aMax, mTotal);

            if (B == 0)
            {
                writer.Flush();
                continue;
            }

            // Per-row metadata: B x 16. EventCount is the full prefix length;
            // PriorEvents names the verified suffix offset for this lane and seat.
            foreach (var l in active)
            {
                var o = l.World.CurrentObs;
                writer.Write(l.LaneId);
                writer.Write(l.ParentLaneId);
                writer.Write(l.ParentId);
                writer.Write(l.ArmRole);
                writer.Write(o.Seat);
                writer.Write(o.TurnNumber);
                writer.Write(o.EntityCount);
                writer.Write(o.EventCount);
                writer.Write(o.ActionCount);
                writer.Write(l.IsCurrentHandoffPoint ? 1 : 0);
                writer.Write(l.PendingGuideSuggestion);
                writer.Write(l.PendingGuideBackup);
                // Hypothetical branches need the owner policy, never the actual parent's event prefix.
                writer.Write(runtimeCompare&&l.LaneId<0?l.Reserved.LaneId:
                    practice && l.IsCurrentHandoffPoint ? l.OwnerNonForcedCount+1 : l.HandoffK);
                writer.Write(l.OwnerSeat);
                writer.Write(l.SourceKind);
                writer.Write(l.PriorEvents);
            }

            // Write packed observation tensors
            WritePaddedFloats(writer, active, l => l.World.CurrentObs.GlobalVec, V9ObservationEncoder.GlobalDim);
            WritePaddedMatrixFloats(writer, active, l => l.World.CurrentObs.EntityFeats, l => l.World.CurrentObs.EntityCount, eMax, V9ObservationEncoder.EntityDim);
            WritePaddedInts(writer, active, l => l.World.CurrentObs.EntityRules, eMax, -1);
            WritePaddedMatrixFloats(writer, active, l => l.World.CurrentObs.EventFeats, l => l.World.CurrentObs.EventCount, tMax, V9ObservationEncoder.EventDim,l=>l.PriorEvents);
            WritePaddedInts(writer, active, l => l.World.CurrentObs.EventSubjectRules, tMax, -1,l=>l.PriorEvents);
            WritePaddedInts(writer, active, l => l.World.CurrentObs.EventTargetRules, tMax, -1,l=>l.PriorEvents);
            foreach(var lane in active)
                lane.Transmitted[lane.World.CurrentObs.Seat]=lane.World.CurrentObs.EventCount;
            WritePaddedMatrixFloats(writer, active, l => l.World.CurrentObs.LegalFeats, l => l.World.CurrentObs.ActionCount, aMax, V9ObservationEncoder.LegalDim);
            WritePaddedInts(writer, active, l => l.World.CurrentObs.SubjectIdx, aMax, -1);
            WritePaddedInts(writer, active, l => l.World.CurrentObs.TargetIdx, aMax, -1);
            WritePaddedInts(writer, active, l => l.World.CurrentObs.ActionRules, aMax, -1);
            WritePaddedInts(writer, active, l => l.World.CurrentObs.ProductRules, aMax, -1);

            // CSR material_ptr [B * aMax + 1] and material_idx [mTotal]
            int runningMat = 0;
            for (int bi = 0; bi < B; bi++)
            {
                var obs = active[bi].World.CurrentObs;
                int aCnt = obs.ActionCount;
                for (int ai = 0; ai < aMax; ai++)
                {
                    writer.Write(runningMat);
                    if (ai < aCnt)
                        runningMat += obs.MaterialPtr[ai + 1] - obs.MaterialPtr[ai];
                }
            }
            writer.Write(runningMat);
            for (int bi = 0; bi < B; bi++)
            {
                var midx = active[bi].World.CurrentObs.MaterialIdx;
                for (int mi = 0; mi < midx.Length; mi++)
                    writer.Write(midx[mi]);
            }

            // Summary snapshots [B, 16] for L_event deltas
            WritePaddedFloats(writer, active, l => l.World.CurrentObs.SummarySnapshot, V9ObservationEncoder.EventTargetDim);
            if(publicPlan)
            {
                foreach(var l in active)
                {
                    float[] cue=l.LaneId>=0
                        ? (l.World.CurrentActor==l.OwnerSeat?l.Campaign?.VisibleCue(l.World):null)
                            ??new float[V9LiveCampaign.PlanSlots*V9LiveCampaign.PlanWidth]
                        :
                        V9LiveCampaign.VisibleCue(l.World,l.World.CurrentActor==l.OwnerSeat?l.ShadowPlan?.Axis:null,
                                                 l.World.CurrentActor==l.OwnerSeat?l.ShadowPlan?.Focus??0:0);
                    foreach(float z in cue)writer.Write(z);
                }
            }

            // Provenance is persisted separately; the network only sees the
            // current observer's tensors and its own plan input.
            if(fullRoutes>0)
                foreach(var lane in active)
                {
                    var train=lane.TrainingReceipt;
                    writer.Write(train?.Group.Index??-1);writer.Write(train?.World??-1);
                    writer.Write(train?.Side??-1);writer.Write(train?.Group.Seat??-1);
                    writer.Write(train!=null?lane.World.StepsTaken:-1);
                }

                // For A, receive the student's choice of the very same menu BEFORE
                // selecting the final comparison set. Never execute a real action yet.

            writer.Flush();

            // Read Python responses: int32[B]
            var picks = new int[B];
            for (int bi = 0; bi < B; bi++)
                picks[bi] = reader.ReadInt32();
            int[][] liveOrder=runtimeLook?new int[realB][]:null;
            int[][] focusOrder=lockedRoots!=null?new int[realB][]:null;
            if(runtimeLook)
            {
                for(int i=0;i<B;i++)
                {
                    int a=reader.ReadInt32(),b=reader.ReadInt32();
                    var lane=active[i];
                    if(i>=realB||lane.PendingGuideBackup is not (-12 or -13))
                    {
                        if(a!=-1||b!=-1)throw new InvalidDataException("unrequested runtime prior");
                        continue;
                    }
                    if((uint)picks[i]>=lane.World.ActionCount||(uint)a>=lane.World.ActionCount||
                        a==picks[i]||b< -1||b>=lane.World.ActionCount||b==a||b==picks[i])
                        throw new InvalidDataException("invalid runtime candidates");
                    var order=b<0?new[]{picks[i],a}:new[]{picks[i],a,b};
                    if(lane.PendingGuideBackup==-12)liveOrder[i]=order;
                    else focusOrder[i]=order;
                }
                int shadowCount=B-realB;
                var seenValue=new double[shadowCount];var done=new bool[shadowCount];
                for(int i=0;i<shadowCount;i++)
                    if(active[realB+i].SourceKind==6)seenValue[i]=reader.ReadSingle();
                void StepShadow(int i)
                {
                    var w=active[realB+i];
                    if(w.SourceKind==6)return;
                    V9WorkMeter.IsProposal=true;V9WorkMeter.Bucket=0;
                    try
                    {
                        var v=w.World;int move=picks[realB+i];
                        if(w.ShadowGuides!=null && v.ActionCount>1 && !v.CurrentIsMulligan)
                        {
                            int a=v.CurrentActor;var g=w.ShadowGuides[a];
                            int solved=g.SuggestAction(v,-1,proofOnly:true);
                            if(g.ConsultedTactical)throw new InvalidDataException("unsound tactical fallback in full candidate");
                            if(solved>=0)move=solved;
                            else if(a==w.OwnerSeat && w.ShadowPlan!=null &&
                                    v.State.Players[a].ReplacedDeckEpoch==w.ForkSeed)
                                move=w.ShadowCampaign.Follow(v,move,w.ShadowPlan);
                            else if(a==w.OwnerSeat && w.ShadowPlan!=null)
                                    w.ShadowPlan=null;
                            if(w.TrainingReceipt?.Tailing!=true && a==w.OwnerSeat&&
                               v.State.PlayerTurnNumber(a)==w.Reserved.LiveQuote.Turn&&
                               w.ShadowWitness.Count<V9LiveCampaign.ContinuationLength)
                                w.ShadowWitness.Add(new(V9LiveCampaign.Key(v),move));
                        }
                        if(w.TrainingReceipt is {} route&&v.CurrentActor==route.Group.Seat&&v.ActionCount>1)
                            route.Steps.Add(new(v.StepsTaken,v.CurrentObs.TurnNumber,picks[realB+i],move,v.ActionCount));
                        done[i]=v.Apply(move);
                    }
                    finally{V9WorkMeter.IsProposal=false;}
                 }
                if(runtimeParallel&&shadowCount>1)
                    Parallel.For(0,shadowCount,parOpts,StepShadow);
                else for(int i=0;i<shadowCount;i++)StepShadow(i);
                // Parallel worlds never mutate a real lane or the scheduler.
                // Publish updates back in the exact serial order.
                for(int i=0;i<shadowCount;i++)
                {
                    var probe=active[realB+i];
                    if(probe.TrainingReceipt is {Tailing:true} tail)
                    {
                         if(!done[i])tail.Finish(null,"illegal-tail");
                         else forecasts.Enqueue(probe);
                    }
                    else if(probe.SourceKind==6)ReturnLive(probe,seenValue[i],false);
                    else if(!done[i])ReturnLive(probe,null,false);
                    else forecasts.Enqueue(probe);
                }
                active.RemoveRange(realB,B-realB);B=realB;
            }
            int[][] preferences=null;
            float[][] asks=(renew||bundle)?new float[B][]:null;
            if(maturity)
            {
                preferences=new int[B][];
                for(int i=0;i<B;i++) if(active[i].PendingGuideBackup==-6)
                {
                    var lane=active[i];
                    if(i>=realB || !bundle && lane.ArmRole!=5 && !(exchange && lane.ArmRole==4) || lane.World.CurrentActor!=lane.OwnerSeat)
                        throw new InvalidDataException("Unowned menu");
                    int[] rank=new int[lane.World.ActionCount];
                    for(int k=0;k<rank.Length;k++) rank[k]=reader.ReadInt32();
                    preferences[i]=rank;
                    if(renew||bundle)
                    {
                        asks[i]=new float[rank.Length];
                        for(int k=0;k<rank.Length;k++)asks[i][k]=reader.ReadSingle();
                    }
                }
            }
            if(assetStudy)
            {
                for(int j=0;j<B;j++)
                {
                    int suggestion=reader.ReadInt32();
                    var lane=active[j];
                    if(suggestion < -1 || suggestion>=lane.World.ActionCount ||
                         suggestion>=0 && (lane.PendingGuideBackup!=-5 || lane.ArmRole!=0 ||
                         !lane.IsCurrentHandoffPoint || lane.World.CurrentActor!=lane.OwnerSeat ||
                         suggestion==picks[j] || lane.Ladder.Cuts!=0))
                        throw new InvalidDataException("Unbound asset action");
                    lane.PendingGuideSuggestion=suggestion;
                    lane.PendingGuideBackup=-1;
                }
                // The runner-up control is fixed at the same time as the proposal.
                // A shared action reuses exactly one physical arm in each deal.
                if(menuChoice)for(int j=0;j<B;j++)
                {
                    var lane=active[j];
                    int runner=reader.ReadInt32();
                    if(lane.PendingGuideSuggestion<0 ? runner!=-1 :
                        (uint)runner >= (uint)lane.World.ActionCount || runner==picks[j])
                        throw new InvalidDataException("Unmatched menu challenger");
                    if(runner!=lane.PendingGuideSuggestion)lane.PendingGuideBackup=runner;
                }
            }
            if(delayOrder || resourceBlock)
            {
                for(int j=0;j<B;j++)
                {
                    int alternate=reader.ReadInt32();
                    var lane=active[j];
                    if(lane.PendingGuideBackup!=-4)
                    {
                        if(alternate!=-1)throw new InvalidDataException("unsolicited alternative");
                        continue;
                    }
                    int withheld=lane.PendingGuideSuggestion;
                    if(j>=realB || (resourceBlock ? lane.ArmRole is not (5 or 8) || lane.Cue==null ||
                        !lane.Cue.AtHold || lane.World.CurrentActor!=lane.OwnerSeat :
                        lane.ArmRole!=0 || !lane.IsCurrentHandoffPoint) ||
                       (uint)withheld>=lane.World.ActionCount || lane.World.ActionCount<2 ||
                       (picks[j]==withheld
                        ? (uint)alternate>=lane.World.ActionCount || alternate==withheld
                        : alternate!=-1))
                        throw new InvalidDataException("unbound alternative");
                    lane.PendingGuideSuggestion=alternate;
                    lane.PendingGuideBackup=-1;
                }
            }
            if(neuralMeter)
            {
                // Read the alternative locked by pi, BEFORE estimating or
                // observing any return. All non-nominations must stay -1.
                for (int j=0;j<B;j++)
                {
                    int proposed=reader.ReadInt32();
                    var l=active[j];
                    if (l.PendingGuideBackup==-2)
                    {
                        if (j>=realB || (uint)proposed>=l.World.ActionCount || proposed==picks[j])
                            throw new InvalidDataException("invalid nominated move");
                        l.PendingGuideSuggestion=proposed; l.PendingGuideBackup=-1;
                    }
                    else if (proposed!=-1) throw new InvalidDataException("extra nominated move");
                }
                V9WorkMeter.Bucket=0; V9WorkMeter.IsProposal=true;
                try
                {
                    for(int j=realB;j<B;j++)
                    {
                        var l=active[j];
                        if(l.SourceKind==6)
                            DoneProbe(l,reader.ReadSingle(),2);
                        else
                        {
                            probeSteps++;
                            if (!l.World.Apply(picks[j])) DoneProbe(l,null,-1);
                            else forecasts.Enqueue(l);
                        }
                    }
                }
                finally { V9WorkMeter.IsProposal=false; }
                active.RemoveRange(realB,B-realB);
                B=realB;
            }
            int exchangeB=B;
            if(market || quoteMenu)
            {
                V9WorkMeter.Bucket=0;V9WorkMeter.IsProposal=true;
                try
                {
                    for(int j=realB;j<B;j++)
                    {
                        var l=active[j];
                        if((l.Reserved==null)!=quoteMenu || l.LaneId>=0 || (uint)picks[j]>=l.World.ActionCount)
                            throw new InvalidDataException("Illegal price lane");
                        pricedSteps++;
                        if(!l.World.Apply(picks[j]))QuoteResult(l,null);
                        else forecasts.Enqueue(l);
                    }
                }
                finally {V9WorkMeter.IsProposal=false;}
                active.RemoveRange(realB,B-realB);B=realB;
            }
                int[] original = null;
                if (matchedPolicy)
                {
                    original = new int[B];
                    for (int j=0; j<B; j++) original[j] = reader.ReadInt32();
                }

                if (sendGroupAQ)
                {
                    // The model has now committed. Q is computed only in independently
                    // sampled worlds; it is not mixed into the inference request.
                    try
                    {
                        Parallel.For(0,B,parOpts,bi=>
                        {
                            var lane=active[bi];
                            if(!lane.IsCurrentHandoffPoint) return;
                            V9WorkMeter.Bucket=lane.BudgetBucket;
                            V9WorkMeter.IsProposal=true;
                            int student=picks[bi];
                            if ((uint)student>=(uint)lane.World.ActionCount)
                                throw new InvalidDataException("Invalid student candidate.");
                            var compared=lane.GroupACandidates.Prepend(student).Distinct().Take(6).ToArray();
                            var (ix,q)=lane.Guide.EstimateActionQValues(lane.World,compared,worldsPerAction:2);
                            // If the baseline is unsimulatable, abstain rather than
                            // comparing only the alternatives and dropping the student.
                            if(ix.Contains(student))
                                (lane.GroupACompared,lane.GroupAQ)=(ix,q);
                        });
                    }
                    finally
                    {
                        // Even a cap crossing while calculating Q must close this
                        // frame. The interrupted parent will be cut by completePrefix.
                        foreach(var l in active)
                            for(int q=0;q<6;q++) writer.Write(q<l.GroupACompared.Length ? l.GroupACompared[q] : -1);
                        foreach(var l in active)
                            for(int q=0;q<6;q++) writer.Write(q<l.GroupAQ.Length ? l.GroupAQ[q] : 0f);
                        writer.Flush();
                    }
                }

                // Evaluation only: independent lane Q calls may run concurrently.
                // A finite engine cap keeps the original parent/step ordering.
                int ResolveBudgetChoice(int i)
                {
                    var l=active[i];
                    int pick=picks[i], guide=l.PendingGuideSuggestion;
                    if (l.World.CurrentActor!=l.OwnerSeat || l.World.ActionCount<=1 ||
                        guide<0 || pick==guide || (commonMulligan && l.World.CurrentIsMulligan))
                        return pick;
                    V9WorkMeter.Bucket=l.BudgetBucket;
                    V9WorkMeter.IsProposal=true;
                    try
                    {
                        var (ix,q)=l.Guide.EstimateActionQValues(l.World,new[]{pick,guide},worldsPerAction:2);
                        return ix.Length==2 && q[1]>q[0] ? ix[1] : pick;
                    }
                    finally { V9WorkMeter.IsProposal=false; }
                }
                int[] budgetPicks=null;
                if (budgetSearch && V9WorkMeter.EngineCap==0 && workers>1 && B>1)
                {
                    budgetPicks=new int[B];
                    Parallel.For(0,B,parOpts,i=>budgetPicks[i]=ResolveBudgetChoice(i));
                }

                // Apply actions & perform exact V9 Handoff forks!
            var receipt=exchange?new int[2*exchangeB]:null;
            var bundleReceipt=bundle?new int[4*B]:null;
            var opportunities=resolve?new V9Resolve.Offer[B]:null;
            var plans=resolve||course?new int[B]:null;
            var released=axis||cuts?new int[2*B]:null;
            if(course)
            {
                if(B!=realB)throw new InvalidDataException("virtual course arm");
                Parallel.For(0,B,parOpts,i=>{
                    var l=active[i];plans[i]=picks[i];
                    if(l.Course==null || l.World.CurrentActor!=l.OwnerSeat || l.World.ActionCount<=1)return;
                    V9WorkMeter.Bucket=l.BudgetBucket;
                    V9WorkMeter.IsProposal=true;
                    try{
                        int proposed=l.Workshop?.Ready(l.World)==false?picks[i]:l.Course.Choose(l.World,picks[i],l.CloseProposal);
                        plans[i]=entire?l.Workshop.Choose(l.World,l.Guide,picks[i],proposed,l.CloseProposal,l.AttemptsHere):
                            l.PlanAxis==null?proposed:l.PlanAxis.Suggest(l.World,proposed,l.CloseProposal);
                    }
                    finally{V9WorkMeter.IsProposal=false;}
                });
            }
            if(resolve)
            {
                if(realB!=B)throw new InvalidDataException("virtual root");
                Parallel.For(0,B,parOpts,i=>{
                    var l=active[i];var rank=preferences[i];plans[i]=picks[i];
                    if(rank==null)return;
                    if(l.World.CurrentActor!=l.OwnerSeat || l.OwnerSeat!=0 || rank.Length!=l.World.ActionCount ||
                        rank[0]!=picks[i] || asks[i].Any(x=>!float.IsFinite(x)) ||
                        !rank.SequenceEqual(Enumerable.Range(0,rank.Length).OrderByDescending(j=>asks[i][j])))
                        throw new InvalidDataException("foreign ranks");
                    V9WorkMeter.Bucket=l.BudgetBucket;
                    V9WorkMeter.IsProposal=true;
                    try
                    {
                        if(l.Answer==null)
                            opportunities[i]=V9Resolve.Question(l.World,rank,measures[l.ParentId],advance,links);
                        else plans[i]=l.Answer.Continue(l.World,rank);
                    }
                    finally{V9WorkMeter.IsProposal=false;}
                });
            }
            if(motion)
            {
                if(realB!=B)throw new InvalidDataException("virtual observer");
                var readings=new float[B][];
                Parallel.For(0,B,parOpts,i=>{
                    var l=active[i];
                    if(l.World.CurrentActor!=l.OwnerSeat || l.World.ActionCount<=1)return;
                    if(l.ArmRole!=5 || l.OwnerSeat!=0)throw new InvalidDataException("only unassisted natural owner");
                    V9WorkMeter.Bucket=l.BudgetBucket;
                    V9WorkMeter.IsProposal=true;
                    try{readings[i]=measures[l.ParentId].Estimate(l.World);}
                    finally{V9WorkMeter.IsProposal=false;}
                });
                for(int i=0;i<B;i++)
                {
                    writer.Write(readings[i]?.Length??0);
                    if(readings[i]!=null)foreach(float z in readings[i])writer.Write(z);
                }
                writer.Flush();
            }
            var nextActive = new List<ActiveLane>(B);
            for (int bi = 0; bi < B; bi++)
            {
                var lane = active[bi];
                V9WorkMeter.Bucket = lane.BudgetBucket;
                V9WorkMeter.IsProposal = false;
                int pyPick = picks[bi];
                bool isOwner = lane.World.CurrentActor == lane.OwnerSeat;
                bool isNonForced = lane.World.ActionCount > 1;

                if(course)
                {
                    int selected=plans[bi];
                    if(axis && (selected!=pyPick || syllabus && isOwner && isNonForced))
                    {
                        if(lane.Course==null || !isOwner || !isNonForced)
                            throw new InvalidDataException("intervention outside owner");
                        released[2*bi]=lane.CloseProposal>=0?-lane.ArmRole:lane.ArmRole;
                        released[2*bi+1]=selected+1;
                    }
                    if(cuts && selected!=pyPick)
                    {
                        if(lane.Course==null || !isOwner || !isNonForced || lane.ArmRole!=5)
                            throw new InvalidDataException("intervention after release");
                        // Keep the incumbent as an independent endpoint prior
                        // to EVERY edit. The next cut therefore differs from
                        // the preceding one at exactly one owner action before
                        // control goes back to the same bare actor.
                        int cut=lane.Course.Cut(lane.CloseProposal>=0);
                        released[2*bi]=cut;released[2*bi+1]=selected+1;
                        if(cut!=-1)
                        {
                            var clone=lane.World.ReplayExact();
                            var watch=lane.IsolatedTracker?.Clone();
                            watch?.ObserveBeforeOwnerAction(clone,pyPick);
                            if(!clone.Apply(pyPick))throw new InvalidDataException("illegal raw exit");
                            watch?.ObserveAfterOwnerAction(clone);
                            var arm=MakeForkLane(lane,nextLaneId++,Math.Abs(cut),clone,false,watch);
                            arm.Guide.InvalidateBinding();arm.OwnerNonForcedCount++;
                            pendingNewLanes.Enqueue(arm);
                        }
                    }
                    if(entire && isOwner)lane.Workshop.Begin(lane.World,pyPick,selected);
                    if(isOwner)lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,selected);
                    if(!lane.World.Apply(selected))throw new InvalidDataException("illegal course step");
                    if(entire && isOwner)lane.Workshop.End(lane.World,lane.OwnerSeat);
                    if(isOwner)lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                    if(isOwner && isNonForced)lane.OwnerNonForcedCount++;
                    nextActive.Add(lane);continue;
                }
                if(resolve)
                {
                    int action=plans[bi];
                    if(opportunities[bi] is {} q)
                    {
                        if(lane.Answer!=null||lane.ArmRole!=5||pyPick!=q.Pick||q.Pick==q.Alt)
                            throw new InvalidDataException("unmatched challenge");
                        int[] menu={pyPick,q.Runner,q.Alt,q.Alt};
                        var origin=lane.World.ReplayTogether(lane.ForkSeed,out var twin);
                        void Spawn(V9MatchWorld src,int which,bool other)
                        {
                            var branch=which==3?src:src.ReplayExact();
                            int r=(other?V9Bundle.Twin:V9Bundle.Primary)[which];
                            int pick=menu[which];var tracker=lane.IsolatedTracker?.Clone();
                            if(branch.ActionCount!=q.Legal || branch.CurrentActor!=q.Seat ||
                                branch.State.PlayerTurnNumber(q.Seat)!=q.Turn)
                                throw new InvalidDataException("detached menu");
                            tracker?.ObserveBeforeOwnerAction(branch,pick);
                            if(!branch.Apply(pick))throw new InvalidDataException("invalid answer");
                            tracker?.ObserveAfterOwnerAction(branch);
                            var fork=MakeForkLane(lane,nextLaneId++,r,branch,false,tracker);
                            fork.Answer=new V9Resolve(q,which);
                            fork.Guide.InvalidateBinding();fork.OwnerNonForcedCount++;pendingNewLanes.Enqueue(fork);
                        }
                        for(int k=1;k<4;k++)Spawn(origin,k,false);
                        if(twin!=null)for(int k=0;k<4;k++)Spawn(twin,k,true);
                        lane.Answer=new V9Resolve(q,0);
                        for(int k=0;k<4;k++)bundleReceipt[bi*4+k]=menu[k]+1;
                    }
                    else if(action!=pyPick)bundleReceipt[bi*4]=action+1;
                    if(isOwner)lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,action);
                    if(!lane.World.Apply(action))throw new InvalidDataException("unresolved live step");
                    if(isOwner)lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                    if(isOwner && isNonForced)lane.OwnerNonForcedCount++;
                    nextActive.Add(lane);continue;
                }
                if(debt && (lane.Debt!=null || preferences[bi]!=null))
                {
                    int main=pyPick;
                    var ranks=preferences[bi];
                    if(ranks!=null && (ranks[0]!=pyPick || ranks.Length!=lane.World.ActionCount ||
                       asks[bi].Any(x=>!float.IsFinite(x)) ||
                       !ranks.SequenceEqual(Enumerable.Range(0,ranks.Length).OrderByDescending(j=>asks[bi][j]))))
                        throw new InvalidDataException("unbound public menu");
                    var offer=lane.Debt==null?atlas.Examine(lane.World,ranks):null;
                    if(offer!=null)
                    {
                        if(offer.Seat!=lane.OwnerSeat || offer.Pick==offer.Alt || lane.ArmRole!=5)
                            throw new InvalidDataException("Not a true intervention");
                        var origin=lane.World.ReplayTogether(lane.ForkSeed,out var twin);
                        int[] menu={pyPick,settle?offer.Alt:ranks[1],offer.Alt,offer.Alt};
                        void Arm(V9MatchWorld source,int policy,bool other)
                        {
                            var control=policy==3?source:source.ReplayExact();
                            int role=(other?V9Bundle.Twin:V9Bundle.Primary)[policy];
                            var bond=new V9Debt(atlas,offer,policy,settle);
                            int move=bond.Choose(control,ranks,pyPick,true);
                            if(move!=menu[policy])throw new InvalidDataException("root decision changed between worlds");
                            var watch=lane.IsolatedTracker?.Clone();
                            watch?.ObserveBeforeOwnerAction(control,move);
                            if(!bond.Apply(control,move))throw new InvalidDataException("illegal candidate");
                            watch?.ObserveAfterOwnerAction(control);
                            var plan=MakeForkLane(lane,nextLaneId++,role,control,false,watch);
                            plan.Debt=bond;
                            plan.Guide.InvalidateBinding();plan.OwnerNonForcedCount++;pendingNewLanes.Enqueue(plan);
                        }
                        for(int k=1;k<4;k++)Arm(origin,k,false);
                        if(twin!=null)for(int k=0;k<4;k++)Arm(twin,k,true);
                        lane.Debt=new V9Debt(atlas,offer,0,settle);
                        for(int k=0;k<4;k++)bundleReceipt[bi*4+k]=menu[k]+1;
                    }
                    else if(lane.Debt!=null && ranks!=null)
                    {
                        main=lane.Debt.Choose(lane.World,ranks,pyPick,false);
                        if(main!=pyPick)bundleReceipt[bi*4]=main+1;
                    }
                    if(isOwner)lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,main);
                    if(!(lane.Debt?.Apply(lane.World,main)??lane.World.Apply(main)))
                        throw new InvalidDataException("failed debt step");
                    if(isOwner)lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                    if(isOwner && isNonForced)lane.OwnerNonForcedCount++;
                    nextActive.Add(lane);
                    continue;
                }
                if(bundle && (lane.Bundle!=null || preferences[bi]!=null))
                {
                    var ranking=preferences[bi];
                    var prices=asks[bi];
                    var pair=lane.Bundle==null ? V9Bundle.Find(lane.World,ranking,pyPick,routes):null;
                    int main=pyPick;
                    if(pair!=null)
                    {
                        if(lane.ArmRole!=5 || pair.Seat!=lane.OwnerSeat)
                            throw new InvalidDataException("Not the natural bundle spine");
                        var cut=lane.World.ReplayTogether(supply?0:lane.ForkSeed,out var twin);
                        // Both sets share the SAME deal this time. The only
                        // change is whether post-release verified finish help
                        // is allowed on every arm starting the next owner turn.
                        if(supply)twin=lane.World.ReplayExact();
                        var menu=new int[4];menu[0]=pyPick;
                        void Arm(V9MatchWorld source,int mask,bool other)
                        {
                            int role=(other?V9Bundle.Twin:V9Bundle.Primary)[mask];
                            var control=mask==3?source:source.ReplayExact();
                            var bond=new V9Bundle(control,pair,mask);
                            int move=bond.Choose(control,ranking,pyPick,prices);
                            if(!other)menu[mask]=move;
                            else if(menu[mask]!=move)
                                throw new InvalidDataException("Unequal joint root menu");
                            var watch=lane.IsolatedTracker?.Clone();
                            watch?.ObserveBeforeOwnerAction(control,move);
                            if(!bond.Apply(control,move))throw new InvalidDataException("Invalid package move");
                            watch?.ObserveAfterOwnerAction(control);
                            var plan=MakeForkLane(lane,nextLaneId++,role,control,false,watch);
                            plan.Bundle=bond;
                            if(supply && other){ plan.CompletionActive=true;plan.FinishAfter=pair.Turn; }
                            plan.Guide.InvalidateBinding();
                            plan.OwnerNonForcedCount++;
                            pendingNewLanes.Enqueue(plan);
                        }
                        for(int m=1;m<=3;m++)Arm(cut,m,false);
                        if(twin!=null)for(int m=0;m<=3;m++)Arm(twin,m,true);
                        if(menu[1]==pyPick || menu[3]==pyPick)
                            throw new InvalidDataException("No interference despite exposed A");
                        for(int m=0;m<4;m++)bundleReceipt[bi*4+m]=menu[m]+1;
                        lane.Bundle=new V9Bundle(lane.World,pair,0);
                    }
                    else if(lane.Bundle!=null && ranking!=null)
                    {
                        main=lane.Bundle.Choose(lane.World,ranking,pyPick,prices);
                        if(main!=pyPick)bundleReceipt[bi*4]=main+1;
                    }
                    if(supply && lane.PendingGuideSuggestion>=0 && lane.PendingGuideSuggestion!=pyPick)
                    {
                        if(!isOwner || !isNonForced || ranking!=null || lane.Bundle==null ||
                           !lane.CompletionActive || lane.World.State.PlayerTurnNumber(lane.OwnerSeat)<=lane.FinishAfter ||
                           (uint)lane.PendingGuideSuggestion>=lane.World.ActionCount)
                            throw new InvalidDataException("Early or misplaced intervention");
                        main=lane.PendingGuideSuggestion;
                        lane.Bundle.Assisted();
                        bundleReceipt[bi*4]=main+1;bundleReceipt[bi*4+1]=-1;
                    }
                    if(isOwner)lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,main);
                    bool acted=lane.Bundle!=null?lane.Bundle.Apply(lane.World,main):lane.World.Apply(main);
                    if(!acted)throw new InvalidDataException("Failed matched bundle execution");
                    if(isOwner)lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                    if(isOwner && isNonForced)lane.OwnerNonForcedCount++;
                    nextActive.Add(lane);
                    continue;
                }
                if(prepCross && lane.PendingGuideBackup!=-8 && lane.FinishAfter>0 && !lane.CompletionClosed && isOwner && isNonForced &&
                    lane.PendingGuideSuggestion>=0 && lane.PendingGuideSuggestion!=pyPick)
                {
                    int proof=lane.PendingGuideSuggestion;
                    if (lane.World.State.PlayerTurnNumber(lane.OwnerSeat)<=lane.FinishAfter ||
                        (uint)proof>=lane.World.ActionCount || preferences[bi]!=null)
                        throw new InvalidDataException("Proof before release");
                    int role=lane.CompletionActive?lane.ArmRole:WithFinish(lane.ArmRole);
                    closeChanges[10*lane.ParentId+role]++;
                    receipt[2*bi]=proof+1;receipt[2*bi+1]=3;
                    if (!lane.CompletionActive)
                    {
                        var w=lane.World.ReplayExact();
                        var tr=lane.IsolatedTracker?.Clone();
                        tr?.ObserveBeforeOwnerAction(w,proof);
                        if(!w.Apply(proof))throw new InvalidDataException("Bad suffix");
                        tr?.ObserveAfterOwnerAction(w);
                        var child=MakeForkLane(lane,nextLaneId++,role,w,false,tr);
                        child.CompletionActive=true;child.FinishAfter=lane.FinishAfter;
                        pendingNewLanes.Enqueue(child);
                        lane.CompletionClosed=true;lane.Guide.InvalidateBinding();
                        // Fall through: this original still applies pyPick.
                    }
                    else
                    {
                        lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,proof);
                        if(!lane.World.Apply(proof))throw new InvalidDataException("Bad suffix action");
                        lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                        lane.OwnerNonForcedCount++;nextActive.Add(lane);
                        continue;
                    }
                }
                bool preparing=planCross && lane.PendingGuideBackup==-8;
                if(maturity && (preferences[bi]!=null || preparing))
                {
                    if (preparing && ((uint)lane.PendingGuideSuggestion>=lane.World.ActionCount ||
                        !isOwner || !isNonForced || preferences[bi]!=null))
                        throw new InvalidDataException("Bad preparation");
                    var quote=lane.HeldOffer;
                    if(market)
                    {
                        if(quote==null)
                        {
                            var fresh=Option(lane).Ask(lane.World,preferences[bi],pyPick,asks[bi]);
                            if(fresh!=null)
                            {
                                EnqueueQuotes(lane,fresh);
                                continue;
                            }
                        }
                        else
                        {
                            if(quote.Ordinary!=pyPick)throw new InvalidDataException("The locked original choice changed");
                            lane.HeldOffer=null;
                        }
                    }
                    var (take,free)=market
                        ? (quote!=null ? Option(lane).Settle(lane.World,quote):(pyPick,0))
                        : preparing
                        ? (lane.PendingGuideSuggestion, lane.FinishAfter==0 && lane.PendingGuideSuggestion!=pyPick ? 7:0)
                        : renew ? Option(lane).Renew(lane.World,preferences[bi],pyPick,asks[bi],lane.Guide)
                                : Option(lane).Step(lane.World,preferences[bi],pyPick);
                    if(preparing && take!=pyPick)
                    {
                        int now=lane.World.State.PlayerTurnNumber(lane.OwnerSeat);
                        if (lane.FinishAfter==0)lane.FinishAfter=now;
                        Option(lane).RecordPlan(now);
                    }
                    if(prepCross && !preparing && take!=pyPick)
                    {
                        int at=lane.World.State.PlayerTurnNumber(lane.OwnerSeat);
                        if(lane.FinishAfter!=0 || lane.ArmRole!=5 || at<1 || at>6 || free!=7)
                            throw new InvalidDataException("Not a single early change");
                        lane.FinishAfter=at;
                    }
                    if (exchange && take!=pyPick)
                    {
                        receipt[2*bi]=take+1;
                        receipt[2*bi+1]=free==8?2:1;
                        if(renew && free==0)
                        {
                            var opt=Option(lane);
                            int now=lane.World.State.PlayerTurnNumber(lane.OwnerSeat);
                            bool later=opt.Later(now);
                            receipt[2*bi+1]=later?4:2;
                            // Materialize the exact shorter intervention at
                            // its first real disagreement, never before it.
                            if(opt.FirstOfPhase(now))
                            {
                                int role=lane.ArmRole==5?(later?9:8):(later?3:2);
                                var cut=lane.World.ReplayExact();
                                var watch=lane.IsolatedTracker?.Clone();
                                watch?.ObserveBeforeOwnerAction(cut,pyPick);
                                if(!ApplyTimed(lane,cut,role,pyPick))throw new InvalidDataException("Failed reservation exit");
                                watch?.ObserveAfterOwnerAction(cut);
                                var stop=MakeForkLane(lane,nextLaneId++,role,cut,false,watch);
                                stop.Guide.InvalidateBinding();
                                pendingNewLanes.Enqueue(stop);
                            }
                        }
                    }
                    if (free!=0)
                    {
                        if (take==pyPick || free is not (7 or 8))
                            throw new InvalidDataException("No alternate opportunity");
                        bool pair=exchange && free==7;
                        var fork=lane.World.ReplayTogether(pair?lane.ForkSeed:0,out var twin);
                        if (pair && twin!=null)
                        {
                            if (lane.ArmRole!=5 || altFuture[lane.ParentId]!=null)
                                throw new InvalidDataException("Duplicate future");
                            var option=altFuture[lane.ParentId]=new V9Maturity(true);
                            if(preparing)option.RecordPlan(lane.FinishAfter);
                            else if((market?option.Settle(twin,quote,true)
                                            :renew?option.Renew(twin,preferences[bi],pyPick,asks[bi],lane.Guide)
                                            :option.Step(twin,preferences[bi],pyPick))!=(take,free))
                                throw new InvalidDataException("Resource offer changed before the branch");
                            void NewTwin(V9MatchWorld world,int move,int extraRole)
                            {
                                var copy=lane.IsolatedTracker?.Clone();
                                copy?.ObserveBeforeOwnerAction(world,move);
                                if(!ApplyTimed(lane,world,extraRole,move))throw new InvalidDataException("Invalid twin move");
                                copy?.ObserveAfterOwnerAction(world);
                                var child=MakeForkLane(lane,nextLaneId++,extraRole,world,false,copy);
                                child.FinishAfter=lane.FinishAfter;
                                if(preparing && extraRole==4)child.Preparation=lane.Preparation.Clone();
                                child.Guide.InvalidateBinding();pendingNewLanes.Enqueue(child);
                            }
                            var mirror=twin.ReplayExact();
                            NewTwin(mirror,pyPick,6);NewTwin(twin,take,4);
                        }
                        if (lane.ArmRole==4)
                        {
                            if(free!=8)throw new InvalidDataException("Bad second release");
                            free=9;
                        }
                        var track=lane.IsolatedTracker?.Clone();
                        track?.ObserveBeforeOwnerAction(fork,pyPick);
                        if(!ApplyTimed(lane,fork,free,pyPick))throw new InvalidDataException("Failed release control");
                        track?.ObserveAfterOwnerAction(fork);
                        var arm=MakeForkLane(lane,nextLaneId++,free,fork,false,track);
                        arm.FinishAfter=lane.FinishAfter;
                        arm.Guide.InvalidateBinding();
                        pendingNewLanes.Enqueue(arm);
                    }
                    lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,take);
                    if(!ApplyTimed(lane,lane.World,lane.ArmRole,take))throw new InvalidDataException("Failed resource step");
                    lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                    if(isNonForced)lane.OwnerNonForcedCount++;
                    nextActive.Add(lane);
                    continue;
                }

                if(resourceBlock && lane.Cue is {} term && isOwner && isNonForced)
                {
                    int suggested=lane.PendingGuideSuggestion;
                    if((uint)pyPick>=lane.World.ActionCount || suggested>=lane.World.ActionCount)
                        throw new InvalidDataException("Invalid block move");
                    int take=suggested>=0?suggested:pyPick;
                    // 5=order, wait and late proof; 6=unmodified; 7=order only;
                    // 8=order+wait; 9=order+proof. No speculative branches.
                    void NewExit(int role,int index,V9Cue next=null)
                    {
                        var w=lane.World.ReplayExact();
                        var tr=lane.IsolatedTracker?.Clone();
                        tr?.ObserveBeforeOwnerAction(w,index);
                        if(!w.Apply(index))throw new InvalidDataException("Resource control failed");
                        tr?.ObserveAfterOwnerAction(w);
                        var child=MakeForkLane(lane,nextLaneId++,role,w,false,tr);
                        child.Guide.InvalidateBinding();
                        child.Cue=next;
                        if(role==8)next.Applied(true,index,pyPick);
                        pendingNewLanes.Enqueue(child);
                    }
                    if(take!=pyPick && lane.ArmRole==5 && term.BeforeHold)
                    {
                        if(term.AtHold)
                        {
                            int p=lane.ParentId;
                            if(heldOnly[p]!=null || cashOnly[p]!=null)
                                throw new InvalidOperationException("Repeated block fork");
                            NewExit(7,pyPick);
                            NewExit(8,take,heldOnly[p]=term.Branch(8));
                            NewExit(9,pyPick,cashOnly[p]=term.Branch(9));
                        }
                        else if(!term.HasOrderControl)
                        {
                            term.HasOrderControl=true;
                            NewExit(6,pyPick);
                        }
                    }
                    lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,take);
                    if(!lane.World.Apply(take))throw new InvalidDataException("Resource proposal failed");
                    term.Applied(true,suggested,pyPick);
                    lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                    lane.OwnerNonForcedCount++;
                    nextActive.Add(lane);
                    continue;
                }

                // In the 2x2 design both policies see the same public input until the
                // first disagreement. The alternate choices are never observation fields.
                if (matchedPolicy)
                {
                    int control=original[bi];
                    if ((uint)control>=lane.World.ActionCount || (uint)pyPick>=lane.World.ActionCount)
                        throw new InvalidDataException("Invalid correction action");
                    if (pyPick!=control)
                    {
                        if (!isOwner || lane.ArmRole!=5 || !isNonForced)
                            throw new InvalidDataException("Correction outside the candidate seat");
                        if (factorial && corrections[lane.ParentId]!=0)
                            throw new InvalidDataException("already split a factorial parent");
                        if (corrections[lane.ParentId]++==0)
                        {
                            firstCorrection[lane.ParentId]=lane.World.State.PlayerTurnNumber(lane.OwnerSeat);
                            void ForkChoice(int role,int choice)
                            {
                                var mirror=lane.World.ReplayExact();
                                var mt=lane.IsolatedTracker?.Clone();
                                mt?.ObserveBeforeOwnerAction(mirror,choice);
                                if(!mirror.Apply(choice))
                                    throw new InvalidDataException("paired branch could not submit legal choice");
                                mt?.ObserveAfterOwnerAction(mirror);
                                var arm=MakeForkLane(lane,nextLaneId++,role,mirror,false,mt);
                                arm.Guide.InvalidateBinding();
                                pendingNewLanes.Enqueue(arm);
                            }
                            ForkChoice(6,control); // incumbent choice & incumbent continuation
                            if(intentProbe) ForkChoice(7,pyPick); // new initial action, immediate handback
                            if (factorial)
                            {
                                int Family(int i)=>lane.World.CurrentPrompt!=null ? 8 :
                                    (int)lane.World.CurrentLegal[i].Kind;
                                firstOld[lane.ParentId]=Family(control);
                                firstNew[lane.ParentId]=Family(pyPick);
                                ForkChoice(7,pyPick);  // candidate change only
                                ForkChoice(8,control); // candidate continuation only
                            }
                        }
                    }
                }

                if (lane.Ladder is { } ladder && isOwner && isNonForced &&
                    (lane.IsCurrentHandoffPoint || sharedExits && lane.OwnerNonForcedCount<lane.HandoffK))
                {
                    if ((uint)pyPick >= (uint)lane.World.ActionCount || lane.PendingGuideSuggestion>=lane.World.ActionCount)
                        throw new InvalidDataException("Bad ladder edge");
                    int now=lane.World.State.PlayerTurnNumber(lane.OwnerSeat);
                    int role=ladder.Record(++lane.OwnerNonForcedCount,now,lane.PendingGuideSuggestion,pyPick);
                    if (role!=0)
                    {
                        // Lock the two actions first. Never sample extra deals based on
                        // a terminal score, card identity or whether either route won.
                        if(stopStudy)
                        {
                            if (voteFallback)
                            {
                                if (ballotKind[lane.ParentId]!=3 || ballotAt[lane.ParentId]!=lane.OwnerNonForcedCount)
                                    throw new InvalidDataException("Repeated or unoffered ballot");
                                ballotKind[lane.ParentId]=4;
                                stopPoint[lane.ParentId]=lane.OwnerNonForcedCount;
                            }
                            if (role!=2 || lane.OwnerNonForcedCount!=stopPoint[lane.ParentId])
                                throw new InvalidDataException("unbound stop contrast");
                            if (!voteFallback) stopPrior[lane.ParentId]=lane.Guide.TacticalContrast(lane.World,lane.PendingGuideSuggestion,pyPick);
                            if(neuralMeter) EnqueueProbe(lane,lane.PendingGuideSuggestion,pyPick,now);
                        }
                        if(quoteMenu)PriceMenu(lane,pyPick);
                        bool tryTwin=redraw && twinSource[lane.ParentId]==0 && lane.World.MulliganCount==2;
                        var childWorld=lane.World.ReplayTogether(tryTwin?lane.ForkSeed:0,out var twin);
                        void AddSibling(V9MatchWorld branch,int action,int arm)
                        {
                            var tr=lane.IsolatedTracker?.Clone();
                            tr?.ObserveBeforeOwnerAction(branch,action);
                            if(!branch.Apply(action))
                                throw new InvalidDataException("conditional action rejected");
                            tr?.ObserveAfterOwnerAction(branch);
                            var added=MakeForkLane(lane,nextLaneId++,arm,branch,false,tr);
                            added.Guide.InvalidateBinding();
                            pendingNewLanes.Enqueue(added);
                        }
                        bool compare=menuChoice && lane.PendingGuideBackup>=0;
                        if(compare)AddSibling(childWorld.ReplayExact(),lane.PendingGuideBackup,12);
                        if (tryTwin)
                        {
                            twinSource[lane.ParentId]=twin==null?-1:role;
                            if(twin!=null)
                            {
                                var partner=twin.ReplayExact();
                                if(compare)AddSibling(twin.ReplayExact(),lane.PendingGuideBackup,13);
                                AddSibling(twin,lane.PendingGuideSuggestion,14);
                                AddSibling(partner,pyPick,15);
                            }
                        }
                        var ct=lane.IsolatedTracker?.Clone();
                        ct?.ObserveBeforeOwnerAction(childWorld,pyPick);
                        if(!childWorld.Apply(pyPick))throw new InvalidDataException("control action rejected");
                        ct?.ObserveAfterOwnerAction(childWorld);
                        var child=MakeForkLane(lane,nextLaneId++,role,childWorld,false,ct);
                        child.Guide.InvalidateBinding();
                        pendingNewLanes.Enqueue(child);
                    }
                    int actual=lane.PendingGuideSuggestion>=0 ? lane.PendingGuideSuggestion : pyPick;
                    lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World,actual);
                    bool accepted=lane.World.Apply(actual);
                    if(orderProbe)orders[lane.ParentId].Applied(accepted,lane.PendingGuideSuggestion,pyPick);
                    if (accepted && lane.CrossRebound && lane.PendingGuideSuggestion==actual)
                        crossReal++;
                    lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                    if (ladder.Done)
                    {
                        lane.HandoffCompleted=true;
                        lane.ArmRole=1;
                        lane.Guide.InvalidateBinding();
                    }
                    nextActive.Add(lane);
                    continue;
                }

                if (lane.IsCurrentHandoffPoint)
                {
                    lane.OwnerNonForcedCount++;
                    lane.HandoffCompleted = true;
                    int bAction = Math.Clamp(pyPick, 0, lane.World.ActionCount - 1);
                    // Deterministic two-candidate rule shared byte-for-byte with Python wave_client.py!
                    int aAction = lane.PendingGuideSuggestion >= 0 && lane.PendingGuideSuggestion < lane.World.ActionCount
                        ? lane.PendingGuideSuggestion
                        : bAction;
                    if (aAction == bAction && lane.PendingGuideBackup >= 0 && lane.PendingGuideBackup < lane.World.ActionCount)
                        aAction = lane.PendingGuideBackup;
                    if ((lane.OwnerSeat==0 ? lane.World.Deck0Index : lane.World.Deck1Index)==13 && aAction!=bAction)
                    {
                        var match = V9IsolatedMechanismTracker.CompareProducts(lane.World,aAction,bAction);
                        if (match!=null) isolatedPairs.Add((lane.ParentId,lane.SourceKind,match));
                    }

                    if (lane.SourceKind == 3)
                    {
                        // Section 7.1 Four-Cell Diagnostic: A(b, stu), B(a, stu), C(b, guide), D(a, guide)
                        int now=lane.World.State.PlayerTurnNumber(lane.OwnerSeat);
                        if (aAction!=bAction && lane.PendingGuideSuggestion==aAction && lane.Guide.ContinuesAfter(now))
                            crossProposed.Add(lane.ParentId,(lane.Guide.ProposalsFound,now));
                        try
                        {
                            // All arms use literally the same live parent, two frozen early
                            // choices and fork seed. 7/8 differ from 1/2 ONLY in later weights.
                            var children = new List<ActiveLane>(6);
                            void Add(int role, int chosen, bool guideAfter)
                            {
                                var clone = lane.World.Fork(lane.ForkSeed);
                                var tracker = lane.IsolatedTracker?.Clone();
                                tracker?.ObserveBeforeOwnerAction(clone, chosen);
                                clone.Apply(chosen);
                                tracker?.ObserveAfterOwnerAction(clone);
                                var child = MakeForkLane(lane, nextLaneId++, role, clone, guideAfter, tracker);
                                if (chosen != lane.PendingGuideSuggestion) child.Guide.InvalidateBinding();
                                children.Add(child);
                            }
                            Add(2, bAction, false); Add(3, bAction, true);
                            if (anchored) Add(8, bAction, false);
                            // For equal actions the client aliases 2->1, 3->4 and 8->7, not extra games.
                            if (aAction != bAction)
                            {
                                Add(1, aAction, false); Add(4, aAction, true);
                                if (anchored) Add(7, aAction, false);
                            }
                            foreach (var child in children) pendingNewLanes.Enqueue(child);
                        }
                        catch (Exception ex) when (!V9WorkMeter.IsLimit(ex))
                        {
                            forkErrors++;
                            Console.Error.WriteLine($"[V9-Wave] Four-cell fork fallback parent={lane.ParentId}: {ex.Message}");
                            lane.ArmRole = 2;
                            lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World, bAction);
                            lane.World.Apply(bAction);
                            lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                            nextActive.Add(lane);
                        }
                    }
                    else if (lane.SourceKind == 2)
                    {
                        // Group A Search Distillation: execute teacher action to terminal
                        lane.ArmRole = 1;
                        lane.GuideControlsOwnerAfterFork = true;
                        lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World, aAction);
                        lane.World.Apply(aAction);
                        lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                        nextActive.Add(lane);
                    }
                    else if (aAction == bAction)
                    {
                        // Appendix item 4: same action runs only ONE arm!
                        lane.ArmRole = 2; // baseline student arm
                        lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World, bAction);
                        lane.World.Apply(bAction);
                        lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                        nextActive.Add(lane);
                    }
                    else
                    {
                        // Exact paired fork: Arm A (a -> student) and Arm B (b -> student) with identical fork seed!
                        try
                        {
                            var wA = lane.World.Fork(lane.ForkSeed);
                            var wB = lane.World.Fork(lane.ForkSeed);
                            var trA = lane.IsolatedTracker?.Clone();
                            var trB = lane.IsolatedTracker?.Clone();
                            trA?.ObserveBeforeOwnerAction(wA, aAction);
                            trB?.ObserveBeforeOwnerAction(wB, bAction);
                            wA.Apply(aAction); trA?.ObserveAfterOwnerAction(wA);
                            wB.Apply(bAction); trB?.ObserveAfterOwnerAction(wB);
                            pendingNewLanes.Enqueue(MakeForkLane(lane, nextLaneId++, armRole: 1, wA, guideAfter: false, trA));
                            pendingNewLanes.Enqueue(MakeForkLane(lane, nextLaneId++, armRole: 2, wB, guideAfter: false, trB));
                        }
                        catch (Exception ex) when (!V9WorkMeter.IsLimit(ex))
                        {
                            forkErrors++;
                        Console.Error.WriteLine($"[V9-Wave] Handoff fork fallback parent={lane.ParentId}: {ex.Message}");
                            lane.ArmRole = 2;
                            lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World, bAction);
                            lane.World.Apply(bAction);
                            lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                            nextActive.Add(lane);
                        }
                    }
                    continue;
                }

                if(runtimeLook&&liveOrder[bi]!=null)
                {
                    EnqueueLive(lane,pyPick,liveOrder[bi]);
                    continue;
                }
                if (isOwner && isNonForced)
                    lane.OwnerNonForcedCount++;

                int execIdx = pyPick;
                bool courseStep=false,focusStep=false;
                if(isOwner&&focusOrder?[bi]!=null)
                {
                    var anchor=lane.Focused;
                    if(anchor==null||lane.PendingGuideSuggestion>=0)
                        throw new InvalidDataException("nontrain preservation request reached execution");
                    execIdx=anchor.Explore(lane.World,pyPick,focusOrder[bi],!anchor.Started);
                    focusStep=execIdx!=pyPick;
                }
                if(runtimeLook&&isOwner&&focusOrder?[bi]==null&&lane.PendingGuideSuggestion<0&&lane.CachedCampaign<0&&isNonForced&&lane.Campaign!=null)
                {
                    execIdx=lane.Campaign.ContinueCourse(lane.World,pyPick);
                    courseStep=execIdx!=pyPick;
                }
                if(runtimeLook&&isOwner&&lane.PendingGuideSuggestion>=0)
                {
                    execIdx=lane.PendingGuideSuggestion;
                    if(execIdx!=pyPick)lane.LiveLook.ProofEdits++;
                }
                else if(runtimeLook&&isOwner&&focusOrder?[bi]==null&&lane.CachedCampaign>=0)
                    execIdx=lane.CachedCampaign;
                else if (commonMulligan && lane.World.CurrentIsMulligan)
                    execIdx = lane.PendingGuideSuggestion;
                else if (budgetSearch && isOwner && isNonForced && lane.PendingGuideSuggestion>=0
                    && lane.PendingGuideSuggestion!=pyPick)
                {
                    execIdx = budgetPicks == null ? ResolveBudgetChoice(bi) : budgetPicks[bi];
                    if (execIdx!=lane.PendingGuideSuggestion) lane.Guide.InvalidateBinding();
                }
                else if (isOwner && isNonForced && lane.PendingGuideSuggestion >= 0
                    && ((lane.ArmRole == 0 && !lane.StudentPrefix && (lane.SourceKind == 1 || lane.SourceKind == 2 || lane.SourceKind == 3))
                        || lane.SourceKind == 4
                        || lane.GuideControlsOwnerAfterFork))
                {
                    execIdx = lane.PendingGuideSuggestion;
                }
                execIdx = Math.Clamp(execIdx, 0, lane.World.ActionCount - 1);
                if(runtimeGoal&&isOwner)lane.GoalTape.Begin(lane.World,pyPick,execIdx,
                    !isNonForced?"forced":lane.PendingGuideSuggestion>=0?"verified-solver":
                    focusStep?"causal-resource-carry":lane.CachedCampaign>=0&&focusOrder?[bi]==null?
                    "corroborated-suffix":courseStep?"training-contract":"actor",0);
                if (isOwner && lane.OwnerSeat==lane.ScoreSeat)
                    lane.IsolatedTracker?.ObserveBeforeOwnerAction(lane.World, execIdx);
                int crossTurn = lane.CrossRebound ? lane.World.State.PlayerTurnNumber(lane.OwnerSeat) : 0;
                bool committed=(renew && payments[10*lane.ParentId+lane.ArmRole] is {} readout)
                    ? readout.Trace(lane.World,execIdx) : lane.World.Apply(execIdx);
                if (committed && isOwner && lane.CrossRebound &&
                    lane.PendingGuideSuggestion == execIdx)
                {
                    crossReal++;
                    if (lane.ArmRole==4 && crossProposed.TryGetValue(lane.ParentId,out var plan)
                        && plan.Revision==lane.Guide.ProposalsFound && crossTurn>plan.Turn)
                        crossReached.Add(lane.ParentId);
                }
                if (isOwner && lane.OwnerSeat==lane.ScoreSeat)
                    lane.IsolatedTracker?.ObserveAfterOwnerAction(lane.World);
                if(runtimeGoal&&isOwner)lane.GoalTape.End(lane.World,lane.OwnerSeat);
                if(runtimePlan&&isOwner)lane.Campaign?.EndDecision(lane.World);
                nextActive.Add(lane);
            }
            if(cuts||axis)
            {
                foreach(int x in released)writer.Write(x);
                writer.Flush();
            }
            if (bundle)
            {
                foreach(int x in bundleReceipt)writer.Write(x);
                writer.Flush();
            }
            if (exchange)
            {
                foreach(int x in receipt)writer.Write(x);
                writer.Flush();
            }
            active = nextActive;
        }
        }
        catch (Exception err) when (V9WorkMeter.IsLimit(err))
        {
            stopReason = err is AggregateException ae ? ae.Flatten().InnerExceptions[0].Message : err.Message;
            // Query(B) can reject the NEXT batch after terminal records were harvested.
            // Flush those records before the sentinel, but never close a parent if even
            // one of its arms is outstanding. Counts and roles exclude synthetic aliases.
            if (finishedBuffer.Count != 0) SendHeader(0);
            completePrefix = active.Select(l => l.ParentId)
                .Concat(pendingNewLanes.Select(l => l.ParentId))
                .Append(nextParentIdx).Min();
        }
        if(runtimeLook&&(stopReason!="parent_count"||booked!=0||forecasts.Count!=0||runtimeRows.Count!=(runtimeCorpus?(symmetric?2*count:count):runtimeCompare?2*count:3*count)))
            throw new InvalidDataException("incomplete real-time look package");
        if(quoteMenu && (stopReason!="parent_count" || booked!=0 || forecasts.Count!=0 ||
            quotes!=quoteSupport.Count(n=>n>0)))
            throw new InvalidDataException("Incomplete menu forecast");
        if(market && (stopReason!="parent_count" || booked!=0 || forecasts.Count!=0 ||
            quotes!=future.Sum(x=>x.Quotes().Length)+altFuture.Sum(x=>x==null?0:x.Quotes().Length-1)))
            throw new InvalidDataException("Partial pricing cannot be used as paired training data");
        long totalEngineTransitions = V9WorkMeter.Total;
        var bucketTransitions = V9WorkMeter.BySource; // charged before each engine step
        // Send final sentinel frame (all zeros)
        for (int z = 0; z < 6; z++) writer.Write(0);
        writer.Flush();

        // Save exact engine-transition budget accounting (Section 5.3 & 7.2)
        File.WriteAllText(
            Path.Combine(outDir, "wave_accounting.json"),
            JsonSerializer.Serialize(new
            {
                mode,
                split,
                total_engine_transitions = totalEngineTransitions,
            stop_reason = stopReason, complete_prefix = completePrefix, started = nextParentIdx,
                emitted_roles = emittedRoles.Take(completePrefix).ToArray(),
                correction_counts = corrections?.Take(completePrefix).ToArray(),
                first_correction_turn = firstCorrection?.Take(completePrefix).ToArray(),
            redraw_source=twinSource?.Take(completePrefix).ToArray(),
            stop_turn=stopTurn?.Take(completePrefix).ToArray(),
            stop_point=stopPoint?.Take(completePrefix).ToArray(),
            stop_prior=stopPrior?.Take(completePrefix).ToArray(),
            neural_values=forecast, neural_kinds=forecastKind, neural_steps=probeSteps, neural_queries=probeQueries,
                ballot_kind=ballotKind, ballot_at=ballotAt, deferred_tactics=deferredTactics,
                terminal_calls=terminalCalls?.Take(completePrefix).ToArray(),
                terminal_offers=terminalOffers?.Take(completePrefix).ToArray(),
                runtime_search=runtimeRows, live_forecasts=liveVirtualRows, live_leaves=liveLeafRows,
                 training_routes=fullRoutes>0?fullFeedback.Select(x=>x.Receipt()).ToArray():null,tail_virtual_rows=tailVirtualRows,
                market_count=quotes, virtual_queries=pricedFrames, virtual_steps=pricedSteps, menu_support=quoteSupport,
                axis_rows=axisReports,course_rows=courses,bundle_rows=packages,
                measured=motion||resolve?new{seen=measures.Sum(x=>x.Seen),large=measures.Sum(x=>x.Large),
                    tested=measures.Sum(x=>x.Tested),linked=measures.Sum(x=>x.Linked),delayed=measures.Sum(x=>x.Delayed),
                    challenge=measures.Sum(x=>x.Challenge),verified=measures.Sum(x=>x.Verified),
                   unknown=measures.Sum(x=>x.Unknown),invalid=measures.Sum(x=>x.Invalid),offered=measures.Sum(x=>x.Offered)}:null,
                offers=market?future.Take(completePrefix).Select(z=>z.Quotes()).ToArray():null,
                other_offers=market?altFuture.Take(completePrefix).Select(z=>z?.Quotes()).ToArray():null,
                reservation_rows=renew?future.Take(completePrefix).Select(z=>z.RenewalReceipt()).ToArray():null,
                reservation_twins=renew?altFuture.Take(completePrefix).Select(z=>z?.RenewalReceipt()).ToArray():null,
                payments=payments?.Take(10*completePrefix).ToArray(),
                lead_attempts=leadAttempt?.Take(completePrefix).ToArray(),
                lead_plans=leadCount?.Take(completePrefix).ToArray(),
                lead_miss=leadMiss?.Take(completePrefix*10).ToArray(),
                finish_queries=closeQueries?.Take(completePrefix*10).ToArray(),
                finish_changes=closeChanges?.Take(completePrefix*10).ToArray(),
                maturity_rows=future?.Take(completePrefix).Select(q=>q.Receipt()).ToArray(),
                extension_rows=altFuture?.Take(completePrefix).Select(q=>q?.Receipt()).ToArray(),
            order_rows=orders?.Take(completePrefix).Select(o=>o.Receipt()).ToArray(),
            option_rows=blocks?.Take(completePrefix).Select((b,i)=>new {
                order=b.Probe.Receipt(),raw=b.HasOrderControl,
                both=b.Receipt(),hold=heldOnly[i]?.Receipt(),cash=cashOnly[i]?.Receipt()
            }).ToArray(),
            first_old_kind=firstOld?.Take(completePrefix).ToArray(),
            first_new_kind=firstNew?.Take(completePrefix).ToArray(),
                ladder_rows = practice || sharedExits ? ladderByParent.Take(completePrefix).Select(x=>
                    new { at=x.At, turns=x.Turns, shared=x.ExitRoles, agree=x.Agreement, defer=x.Defer }).ToArray() : null,
                openings_sha256=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                    Encoding.ASCII.GetBytes(string.Concat(openings.Take(completePrefix))))),
            proposal_transitions = V9WorkMeter.Proposal, replay_transitions = V9WorkMeter.Replay,
                suffix_checks=suffixChecks, suffix_rejected=suffixRejected, suffix_transitions=suffixTransitions,
                cross_turn_attempts=crossAttempts, cross_turn_plans=crossPlans, cross_turn_executed=crossReal,
                cross_locked_nominated=crossProposed.Keys.Where(i=>i<completePrefix).OrderBy(i=>i).ToArray(),
                cross_locked_reached=crossReached.Where(i=>i<completePrefix).OrderBy(i=>i).ToArray(),
                rebind_failures=rebindFailed, unresolved_plan_tasks=refinementsPending, resumed_tasks=resumed,
            network_rows = V9WorkMeter.Forward, fork_fallbacks = forkErrors,
            dependency_by_parent=dependencyByParent.Take(completePrefix).ToArray(),
            scheduled_parents=scheduledParents.Where(x=>x<completePrefix).ToArray(), dependency_weights=strata,
            engine_cap = V9WorkMeter.EngineCap, forward_cap = V9WorkMeter.ForwardCap,
                natural_transitions = bucketTransitions[0],
                scheduled_transitions = bucketTransitions[1],
                uniform_transitions = bucketTransitions[2],
                natural_share = totalEngineTransitions > 0 ? (double)bucketTransitions[0] / totalEngineTransitions : 0.0,
                scheduled_share = totalEngineTransitions > 0 ? (double)bucketTransitions[1] / totalEngineTransitions : 0.0,
                uniform_share = totalEngineTransitions > 0 ? (double)bucketTransitions[2] / totalEngineTransitions : 0.0,
            }, new JsonSerializerOptions { WriteIndented = true }));

        // Commit isolated stats & rows ONLY for closed parent prefix (< completePrefix) to prevent short-game survivorship bias!
        var committedRows = new List<object>(finishedIsolated.Count);
        foreach (var item in finishedIsolated.OrderBy(x => x.ParentId).ThenBy(x => x.ArmRole))
        {
            if (item.ParentId >= completePrefix) continue;
            // A ladder has one baseline per parent, regardless of the number of later cuts.
            int baseline=cuts?rawExit[item.ParentId]:course?5:maturity ? (future[item.ParentId].Split?7:5) : resourceBlock ? blocks[item.ParentId].HasOrderControl?6:blocks[item.ParentId].BeforeHold?5:7 :
                sharedExits ? ladderByParent[item.ParentId].ExitRoles[0] :
                practice ? (ladderByParent[item.ParentId].Cuts!=0 ? 2 :
                    (emittedRoles[item.ParentId]&1)!=0 ? 0 : 1) : -1;
            if (baseline>=0 ? item.ArmRole==baseline :
                item.ArmRole is 5 or 2 or 0 || (item.ArmRole == 1 && item.SourceKind is 2 or 4))
                item.Tracker.CommitOnFinish(isolatedStats, item.Score);
            committedRows.Add(item.Row);
        }
        // Join only the matched student continuations; a single teacher run
        // or failed fork remains an unknown alternative, never a fabricated pair.
        var alternatives=isolatedPairs.Select(p=>p.ParentId).ToHashSet();
        var endpoints=finishedIsolated.Where(x=>x.ParentId<completePrefix && alternatives.Contains(x.ParentId))
            .ToDictionary(x=>(x.ParentId,x.ArmRole),x=>x.Score);
        var committedPairs=isolatedPairs.Where(p=>p.ParentId<completePrefix).Select(p=>
        {
            bool studentPair=p.Source is 0 or 1 or 3;
            double? scoreA=studentPair ? endpoints.GetValueOrDefault((p.ParentId,1)) : null;
            double? scoreB=studentPair ? endpoints.GetValueOrDefault((p.ParentId,2)) : null;
            return new { parent=p.ParentId, match=p.Match, student_a=scoreA, student_b=scoreB,
                resolved=scoreA.HasValue && scoreB.HasValue };
        }).ToList();

        // Save strictly isolated evaluation mechanism stats (NEVER read by Learner!)
        File.WriteAllText(
            Path.Combine(outDir, "isolated_eval_stats.json"),
            JsonSerializer.Serialize(isolatedStats, new JsonSerializerOptions { WriteIndented = true, IncludeFields = true }));
        File.WriteAllText(Path.Combine(outDir,"isolated_arms.json"),
            JsonSerializer.Serialize(new { accepted_parent_prefix=completePrefix,
                rows=committedRows, same_condition_product_pairs=committedPairs }));
        return 0;
    }

    private static ActiveLane MakeForkLane(
        ActiveLane parent,
        int newLaneId,
        int armRole,
        V9MatchWorld world,
        bool guideAfter,
        V9IsolatedMechanismTracker tracker) => new()
    {
        LaneId = newLaneId,
        ParentLaneId = parent.LaneId,
        ParentId = parent.ParentId,
        ArmRole = armRole,
        OwnerSeat = parent.OwnerSeat,
        HandoffK = parent.HandoffK,
        SourceKind = parent.SourceKind,
        BudgetBucket = parent.BudgetBucket,
        StudentPrefix = false,
        ForkSeed = parent.ForkSeed,
        OwnerNonForcedCount = parent.OwnerNonForcedCount,
        HandoffCompleted = true,
        GuideControlsOwnerAfterFork = guideAfter,
        World = world,
        Guide = parent.Guide.Clone(),
        IsolatedTracker = tracker,
    };

    private static void WritePaddedFloats(BinaryWriter w, List<ActiveLane> lanes, Func<ActiveLane, float[]> getter, int width)
    {
        foreach (var l in lanes)
        {
            var arr = getter(l);
            for (int i = 0; i < width; i++)
                w.Write(i < arr.Length ? arr[i] : 0f);
        }
    }

    private static void WritePaddedMatrixFloats(BinaryWriter w, List<ActiveLane> lanes, Func<ActiveLane, float[]> getter, Func<ActiveLane, int> countGetter, int maxRows, int cols,Func<ActiveLane,int> skip=null)
    {
        int rowBytes = maxRows * cols;
        foreach (var l in lanes)
        {
            var arr = getter(l);
            int start=(skip?.Invoke(l)??0)*cols;
            int validFloats=Math.Min(arr.Length,countGetter(l)*cols)-start;
            if(validFloats<0 || validFloats>rowBytes) throw new InvalidDataException("V9 event prefix mismatch.");
            for(int i=0;i<validFloats;i++) w.Write(arr[start+i]);
            for (int i = validFloats; i < rowBytes; i++) w.Write(0f);
        }
    }

    private static void WritePaddedInts(BinaryWriter w, List<ActiveLane> lanes, Func<ActiveLane, int[]> getter, int maxLen, int padValue,Func<ActiveLane,int> skip=null)
    {
        foreach (var l in lanes)
        {
            var arr = getter(l);
            int start=skip?.Invoke(l)??0;
            int n=Math.Min(arr.Length-start,maxLen);
            for(int i=0;i<n;i++) w.Write(arr[start+i]);
            for (int i = n; i < maxLen; i++) w.Write(padValue);
        }
    }

    public static CardPoolRuntime LoadStandardPool(string gameRoot)
    {
        string[] sevenClans = { "精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者" };
        string preferred = Path.Combine(gameRoot, "data", "二代", "二代.pool.json");
        string poolFile = File.Exists(preferred)
            ? "data/二代/二代.pool.json"
            : Directory.GetFiles(Path.Combine(gameRoot, "data"), "*.pool.json", SearchOption.AllDirectories)
                .OrderBy(p => p, StringComparer.Ordinal).First();
        var settings = new SearchSettings
        {
            PacksDirectory = "data",
            PoolFile = poolFile,
            Ais = sevenClans.Select(c => new AiSettings { Id = c, LeaderClan = c }).ToArray(),
        };
        return settings.LoadPool(gameRoot);
    }

    public static List<(string DeckKey, ConstructedDeck Deck, EffectiveDeckProfile Profile)> Load14DeckRoster(
        CardPoolRuntime pool,
        string gameRoot,
        string explicitRosterDir = "")
    {
        string dir = !string.IsNullOrWhiteSpace(explicitRosterDir)
            ? explicitRosterDir
            : Path.Combine(gameRoot, "build", "decks");
        var files = Directory.GetFiles(dir, "*.deck.json")
            .Where(f => !string.Equals(Path.GetFileName(f), "3222d277.deck.json", StringComparison.OrdinalIgnoreCase))
            .OrderBy(Path.GetFileName, StringComparer.Ordinal)
            .ToArray();

        var view = pool.ToCardPoolView();
        var result = new List<(string, ConstructedDeck, EffectiveDeckProfile)>();
        foreach (string f in files)
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(f));
            var root = doc.RootElement;
            string key = $"constructed_{result.Count:D2}";
            var deck = new ConstructedDeck
            {
                DeckId = key,
                Name = key,
                PoolId = pool.PoolId,
                LeaderClan = root.GetProperty("leader_clan").GetString(),
                Cards = root.GetProperty("cards").EnumerateArray()
                    .Select(x => (cardId: x.GetProperty("card_id").GetInt32(), count: x.GetProperty("count").GetInt32()))
                    .OrderBy(x => x.cardId).ToList(),
            };
            var profile = DeckRuleResolver.ResolveAndValidate(deck, view);
            result.Add((key, deck, profile));
        }
        return result;
    }

    private static double[] ParseWeights(string raw, int len)
    {
        var w = new double[len];
        if (!string.IsNullOrWhiteSpace(raw))
        {
            var parts = raw.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
            if (parts.Length == len)
            {
                double sum = 0;
                for (int i = 0; i < len; i++)
                {
                    w[i]=double.Parse(parts[i],CultureInfo.InvariantCulture);
                    if (!double.IsFinite(w[i]) || w[i]<0) throw new ArgumentException("k weights must be finite and nonnegative");
                    sum+=w[i];
                }
                if (double.IsFinite(sum) && sum > 0)
                {
                    for (int i = 0; i < len; i++) w[i] /= sum;
                    return w;
                }
            }
            throw new ArgumentException("k weights must match the schedule and have positive sum");
        }
        for (int i = 0; i < len; i++) w[i] = 1.0 / len;
        return w;
    }

    private static string OpeningDependency(V9MatchWorld world,V9RuleGraph graph,int seat)
    {
        var ops=new List<V9RuleOperator>();
        foreach(var card in world.State.Players[seat].Hand)
            if (graph.OperatorsByCardId.TryGetValue(card.Def.CardId,out var group)) ops.AddRange(group);
        var edges=ops.SelectMany(op=>op.Edges).ToArray();
        var reads=edges.Where(e=>e.Kind!=V9DependencyEdgeKind.Write)
            .Select(e=>V9RuleGraph.VarLookupKey(e.Variable)).ToHashSet();
        var linked=edges.Where(e=>e.Kind==V9DependencyEdgeKind.Write && reads.Contains(V9RuleGraph.VarLookupKey(e.Variable)))
            .Select(e=>e.Variable).ToArray();
        int durable=linked.Any(v=>v.ResetBoundary is V9ResetBoundary.Permanent or V9ResetBoundary.TransformOrBounce) ? 1:0;
        int timing=linked.Any(v=>v.ResetBoundary is V9ResetBoundary.TurnEnd or V9ResetBoundary.TurnStart) ? 1:0;
        int local=edges.Any(e=>e.Variable.IsEntityScoped && e.Variable.ResetBoundary==V9ResetBoundary.TransformOrBounce) ? 1:0;
        return $"persistent{durable}_turn{timing}_entity{local}";
    }

    internal static int GuideSeed(int seed, int parent) => unchecked(seed*150001 + parent*9301 + 0x314159);

    private static int SampleWeighted(Random rng, int[] vals, double[] weights)
    {
        double u = rng.NextDouble();
        double acc = 0;
        for (int i = 0; i < vals.Length; i++)
        {
            acc += weights[i];
            if (weights[i] > 0 && u < acc) return vals[i];
        }
        return vals[Array.FindLastIndex(weights,x=>x>0)];
    }

    private static string GetArg(string[] args, string name, string fallback)
    {
        for (int i = 0; i < args.Length - 1; i++)
            if (args[i] == name) return args[i + 1];
        return fallback;
    }
}
