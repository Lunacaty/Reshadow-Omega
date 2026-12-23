using System.Diagnostics;
using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V8;

// Evaluation only. The learner never scans this directory or sees the trace.
// Treat a card table as a legal input, not as a play demonstration. Pair policies
// by swapping them on the SAME physical seats, decks, turn order and initial shuffle.
internal static class V8OpenLeague
{
    private record EvalDeck(ConstructedDeck Deck, EffectiveDeckProfile Profile, V8ConstraintSolver Solver, V8FragmentCache Cache);
    internal static int Run(string gameRoot, string[] args)
    {
        string Arg(string flag, string fallback = null)
        {
            int i = Array.IndexOf(args, flag);
            return i >= 1 && i + 1 < args.Length ? args[i + 1]
                : fallback ?? throw new ArgumentException("Missing " + flag);
        }
        var outDir = Path.GetFullPath(args[1]);
        Directory.CreateDirectory(outDir);
        var seed = int.Parse(Arg("--seed"));
        int offset = int.Parse(Arg("--start", "0")), count = int.Parse(Arg("--count"));
        int cap = int.Parse(Arg("--max-steps", "384"));
        if (seed <= 0 || offset < 0 || count < 1 || cap < 1 || cap > 2048)
            throw new InvalidDataException("Invalid fixed evaluation schedule.");
        string mode = Arg("--mode","raw");
        if (mode is not ("raw" or "zero" or "planned-left" or "planned-right")) throw new ArgumentException("Unknown controller.");
        bool planned = mode != "raw";
        var pool = V8BlindBenchHarness.LoadStandardPool(gameRoot);
        var roster = V8ExperimentRoster.Load(pool, Arg("--roster-dir"));
        var signature = V8RouteArchive.Roster(roster.Select(x => x.Deck));
        var decks = roster.Select(x => {
            if (!planned) return new EvalDeck(x.Deck, x.Profile, null, null);
            var solver = new V8ConstraintSolver(V8RuleCompiler.Compile(pool, x.Deck.Cards.Select(c => c.cardId)), 5, 16);
            return new EvalDeck(x.Deck, x.Profile, solver, solver.BuildOfflineFragmentCache(x.DeckKey));
        }).ToArray();
        int n = decks.Length;
        var rules = V8RuleCompiler.Compile(pool).RulesHash;
        string bank = Arg("--rule-bank");
        string repo = Directory.GetParent(gameRoot)?.FullName ?? Directory.GetCurrentDirectory();
        V8StudentBridge Open(string name) => name == "neutral" ? null :
            new V8StudentBridge(name, bank, repoRoot: repo);
        using var left = Open(Arg("--left"));
        using var right = Open(Arg("--right"));
        foreach (var b in new[]{left,right})
            if (b != null && b.RulesHash != rules) throw new InvalidDataException("Rule index changed.");
        string leftSha = left?.CkptSha256 ?? "neutral", rightSha = right?.CkptSha256 ?? "neutral";
        V8RouteArchive.Save(Path.Combine(outDir, "frozen.json"), new {
            contract="v8-normal-deal-crossover-v1", rules, roster=signature, mode,
            left=leftSha, right=rightSha, seed, offset, count, cap,
            schedule="physical same decks + first player + shuffle, policies exchange seats within deal",
            step_unit="main action; complete prompt menus resolved by each controller", search=0 });
        using var results = new StreamWriter(new FileStream(Path.Combine(outDir,"games.jsonl"), FileMode.CreateNew));
        using var traces = new StreamWriter(new FileStream(Path.Combine(outDir,"private_steps.jsonl"), FileMode.CreateNew));
        var watch=Stopwatch.StartNew();
        int completed=0, leftWins=0, rightWins=0, draws=0, unknown=0;
        for (int i=offset;i<offset+count;i++)
        {
            // The coprime rotation spreads every stratum even for small diagnostics.
            int grid = n*n*2, raw = (i % grid) * (grid-1) % grid;
            int first = raw % 2, deck0=(raw/2) % n, k=raw/2/n;
            int deck1=(deck0+k*3) % n;
            // For a non-coprime roster size, use the ordinary cyclic order.
            if (n%3==0) deck1=(deck0+k)%n;
            int shuffle = V8Seeds.Mix(seed, i, 0x484D), policySeed = V8Seeds.Mix(seed, i, 0x315E);
            var d = new[]{decks[deck0],decks[deck1]};
            for (int lseat=0;lseat<2;lseat++)
            {
                var nets = lseat==0 ? new[]{left,right} : new[]{right,left};
                string[] ses=[$"ev_{i}_{lseat}_0",$"ev_{i}_{lseat}_1"];
                IV8FallbackController Controller(int seat)
                {
                    if (nets[seat]==null) return new V8NeutralController();
                    if (!planned || (mode=="planned-left" && seat!=lseat) || (mode=="planned-right" && seat==lseat)) return nets[seat].CreateScopedController(ses[seat]);
                    return new V8ZeroSearchStudent(nets[seat],ses[seat],d[seat].Solver,d[seat].Cache);
                }
                var ctrls=new[]{Controller(0),Controller(1)};
                var state=pool.CreateBattleState(shuffle,pool.ToCardPoolView(),loadInstalledContent:false,captureBattleLogs:false);
                var runner=new MatchRunner(state);
                runner.StartWithProfiles(first,d[0].Deck,d[0].Profile,d[1].Deck,d[1].Profile);
                var rng=new Random(policySeed);
                // Public re-determinization streams are intentionally disabled. This is
                // an ordinary game, with one independent private memory per player.
                var streams=new V8PrefixStreams(runner,rng,ctrls[0],ctrls[1],null,null,ses[0],ses[1]);
                string reason="";
                int step=0, prompts=0;
                int[] turns=new int[2], peak=new int[2], startLife=new int[2], deals=new int[2], fused=new int[2];
                var events=new List<object>();
                bool Drain()
                {
                    int guard=0;
                    while (runner.PendingChoice is { } p)
                    {
                        if (++guard>64) {reason="prompt_budget";return false;}
                        var choices=ctrls[p.PlayerId].ChoosePendingChoice(runner,p,rng);
                        prompts++;
                        if (!V8PromptMenu.Submit(runner,p,choices)) {reason="prompt_rejected";return false;}
                    }
                    return true;
                }
                try
                {
                    if (Drain()) {streams.Mulligan();runner.ConfirmMulligan();}
                    while (reason=="" && runner.Phase==MatchPhase.Playing && step<cap)
                    {
                        if(!Drain() || runner.Phase!=MatchPhase.Playing) break;
                        int seat=runner.ActivePlayer,other=1-seat,turn=state.PlayerTurnNumber(seat);
                        int hp=state.Players[other].Leader.Life;
                        if (step==0 || turns[seat]!=turn || startLife[seat]==0)
                        {turns[seat]=turn;startLife[seat]=hp;}
                        var legal=Arena.LegalActions(runner);
                        if(legal.Count==0){reason="empty_menu";break;}
                        int pick=ctrls[seat].ChooseActionIndex(runner,legal,rng);
                        if ((uint)pick>=(uint)legal.Count){reason="invalid_index";break;}
                        var act=legal[pick];
                        var own=state.Players[seat];
                        // Retrospective trace. Never presented to either controller.
                        var stamp=new {i,lseat,step,seat,turn,kind=act.Kind.ToString(),
                            card=act.Subject?.Def?.CardId,src=act.Subject?.EntityId,target=act.Target?.EntityId,
                            target_zone=act.Target?.Zone.ToString(), start_enemy=startLife[seat],hp,
                            pp=state.ReadCounter(seat,state.Schema.Counter("pp")),bonus=own.BonusPp,
                            combo=state.ReadCounter(seat,state.Schema.Counter("combo")),
                            cost=act.Subject==null?0:state.EffectiveCost(act.Subject),
                            legal=legal.Count, picked=pick,
                            offered=legal.Select(x=>x.Kind.ToString()).Distinct().ToArray(),
                            zero=own.Hand.Where(x=>state.EffectiveCost(x)==0).Select(x=>x.EntityId).ToArray(),
                            mats=act.Materials?.Select(x=>x.EntityId).ToArray()};
                        bool ok=runner.Execute(act);
                        if (ctrls[seat] is V8ZeroSearchStudent zs) zs.Confirm(ok);
                        if(!ok) {reason="execute_rejected";break;}
                        step++;
                        if (!Drain()) break;
                        int after=state.Players[other].Leader.Life;
                        if (act.Kind==PlayerActionKind.FuseCards) fused[seat]++;
                        if (hp>after) deals[seat]++;
                        // Diagnostic only: net enemy life change, capped at zero,
                        // NOT attribution to a specific card or a certified OTK.
                        if (act.Kind!=PlayerActionKind.EndTurn)
                            peak[seat]=Math.Max(peak[seat],startLife[seat]-Math.Max(0,after));
                        events.Add(new{stamp,after,active_after=runner.ActivePlayer,
                            terminal=runner.Phase==MatchPhase.Finished, turn_after=state.PlayerTurnNumber(seat)});
                    }
                    int winner=runner.Winner();
                    if(reason=="" && (winner==-1 || runner.Phase!=MatchPhase.Finished))
                        reason=step>=cap?"step_budget":"nonterminal";
                    bool known=reason=="";
                    float? score=known?(winner==-2?0.5f:winner==lseat?1f:0f):null;
                    if(!known) unknown++; else if(score==1)leftWins++;else if(score==0)rightWins++;else draws++;
                    var cursor=ctrls.Select(c=>c is V8ZeroSearchStudent z
                        ? new{rank=z.RankCalls,accepted=z.AcceptedMatches,deviation=z.Deviations,
                            decoded=z.DecodedCandidates,decoded_selected=z.DecodedSelections,decoded_steps=z.DecodedAgreement}:null).ToArray();
                    results.WriteLine(JsonSerializer.Serialize(new { i,lseat,deck0,deck1,first,shuffle,policy_seed=policySeed,
                        known,reason,score,turns,step,prompts,deals,peak,fused,cursor,
                        left_calls=left?.CallCount??0,right_calls=right?.CallCount??0},V8SampleSerializer.JsonlOptions));
                    results.Flush();
                    foreach(var row in events) traces.WriteLine(JsonSerializer.Serialize(row,V8SampleSerializer.JsonlOptions));
                    traces.Flush();
                    completed++;
                    Console.WriteLine($"[v8-game] finished={completed} total={2*count} won={leftWins} drawn={draws} lost={rightWins} unknown={unknown}");
                }
                finally {for(int s=0;s<2;s++)nets[s]?.DropSession(ses[s]);}
            }
        }
        V8RouteArchive.Save(Path.Combine(outDir,"result.json"),new{completed,leftWins,rightWins,draws,unknown,seconds=watch.Elapsed.TotalSeconds});
        return 0;
    }
}
