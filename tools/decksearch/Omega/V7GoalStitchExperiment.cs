using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// V7 Goal-Conditioned Bidirectional Planning — Artifact Portal A/B/C Falsification Experiment.
///
/// Strict scientific protocol:
/// 1. 0% human replays, 0% card-name / deck-specific hardcoding in discovery, skill learning, or planning.
///    (Card names are resolved strictly post-hoc for human-readable reporting.)
/// 2. Strict episode-level isolation: training seeds (700000+) vs held-out eval root seeds (800000+).
/// 3. Equal NN evaluation budget (B = 24) across all three groups on identical held-out natural roots:
///    - Group A (普通搜索): standard Gumbel short search (budget = B).
///    - Group B (单个目标): offline-learned single-step goal skill g1 (MakeCard / immediate state), NO 2-step stitching (budget = B).
///    - Group C (两段拼接): same network, same offline skill library, same budget = B, allowed to stitch g1 -> g2
///      (execute g1 in C# engine -> invoke learned g2 UseCard skill in C# engine -> evaluate post-g2 state).
/// 4. Unbiased paired continuation evaluation: K = 4 paired full-game rollouts to terminal Win/Loss using
///    identical determinized hidden worlds and identical continuation agent for all groups.
/// </summary>
internal static class V7GoalStitchExperiment
{
    private const int EqualBudget = 24;
    private const int ContinuationPairs = 4;
    private const int ContinuationSims = 4;

    private sealed class CardUseStats
    {
        public int CardId;
        public int Plays;
        public double SumFoeKilled;
        public double SumFoeAtkRemoved;
        public double SumFoeDmg;
        public double SumOwnHeal;
        public double SumWin;
        // Generic public-state context buckets (0=lowPressure, 1=highPressure)
        public int PlaysHighPressure;
        public double WinHighPressure;
        public int PlaysLowPressure;
        public double WinLowPressure;
        // Empirical goal reachability (denominator includes ALL plays, not just successes!)
        public int BoardClearHits; // >=2 followers killed or >=5 foe atk removed
        public int FaceBurstHits;  // >=4 foe leader dmg
        public int HealHits;       // >=2 own leader heal

        public double AvgFoeKilled => Plays > 0 ? SumFoeKilled / Plays : 0;
        public double AvgFoeAtkRemoved => Plays > 0 ? SumFoeAtkRemoved / Plays : 0;
        public double AvgFoeDmg => Plays > 0 ? SumFoeDmg / Plays : 0;
        public double AvgOwnHeal => Plays > 0 ? SumOwnHeal / Plays : 0;
        public double OverallWinRate => Plays > 0 ? SumWin / Plays : 0.5;
        public double BoardClearReach => Plays > 0 ? (double)BoardClearHits / Plays : 0;
        public double FaceBurstReach => Plays > 0 ? (double)FaceBurstHits / Plays : 0;
        public double HealReach => Plays > 0 ? (double)HealHits / Plays : 0;

        public double ContextWinRate(bool highPressure)
        {
            if (highPressure && PlaysHighPressure >= 3) return WinHighPressure / PlaysHighPressure;
            if (!highPressure && PlaysLowPressure >= 3) return WinLowPressure / PlaysLowPressure;
            return OverallWinRate;
        }
    }

    private sealed class MakeCardStats
    {
        public int CardId;
        public int Attempts;
        public int Successes;
        public double Reachability => Attempts > 0 ? (double)Successes / Attempts : 0;
    }

    private sealed class SkillLibrary
    {
        public readonly ConcurrentDictionary<int, MakeCardStats> MakeSkills = new();
        public readonly ConcurrentDictionary<int, CardUseStats> UseSkills = new();

        public void RecordMakeAttempt(int cardId, bool success)
        {
            var st = MakeSkills.GetOrAdd(cardId, id => new MakeCardStats { CardId = id });
            lock (st)
            {
                st.Attempts++;
                if (success) st.Successes++;
            }
        }

        public void RecordCardUse(int cardId, bool highPressure, int foeKilled, int foeAtkRemoved,
            int foeDmg, int ownHeal, double terminalScore)
        {
            var st = UseSkills.GetOrAdd(cardId, id => new CardUseStats { CardId = id });
            lock (st)
            {
                st.Plays++;
                st.SumFoeKilled += foeKilled;
                st.SumFoeAtkRemoved += foeAtkRemoved;
                st.SumFoeDmg += foeDmg;
                st.SumOwnHeal += ownHeal;
                st.SumWin += terminalScore;
                if (highPressure) { st.PlaysHighPressure++; st.WinHighPressure += terminalScore; }
                else { st.PlaysLowPressure++; st.WinLowPressure += terminalScore; }
                if (foeKilled >= 2 || foeAtkRemoved >= 5) st.BoardClearHits++;
                if (foeDmg >= 4) st.FaceBurstHits++;
                if (ownHeal >= 2) st.HealHits++;
            }
        }
    }

    private sealed class HeldOutRoot
    {
        public int RootId;
        public int EpisodeSeed;
        public int AiSeat;
        public int TurnNumber;
        public int OwnPp;
        public int OwnMaxPp;
        public int OwnHp;
        public int FoeHp;
        public int FoeBoardCount;
        public int FoeBoardAtk;
        public bool HighPressure => FoeBoardAtk >= 5 || FoeBoardCount >= 3;
        public BattleState Snapshot;
        public int DistinctCraftCardCount;
    }

    private sealed record PlayEvent(int CardId, bool HighPressure, int FoeKilled, int FoeAtkRemoved, int FoeDmg, int OwnHeal);

    private static (int Count, int TotalAtk) BoardStats(BattleState s, int seat)
    {
        int cnt = 0, atk = 0;
        foreach (var e in s.Players[seat].Board)
        {
            if (e.Def?.Kind == CardKind.Follower && e.Life > 0)
            {
                cnt++;
                atk += Math.Max(0, e.Attack);
            }
        }
        return (cnt, atk);
    }

    private static Dictionary<int, int> HandCardCounts(BattleState s, int seat)
    {
        var map = new Dictionary<int, int>();
        foreach (var e in s.Players[seat].Hand)
        {
            int cid = e.Def?.CardId ?? 0;
            if (cid == 0) continue;
            map[cid] = map.TryGetValue(cid, out int c) ? c + 1 : 1;
        }
        return map;
    }

    private static int FindNewlyGainedCardId(Dictionary<int, int> before, BattleState after, int seat)
    {
        var afterMap = HandCardCounts(after, seat);
        foreach (var kv in afterMap)
        {
            int prev = before.TryGetValue(kv.Key, out int c) ? c : 0;
            if (kv.Value > prev) return kv.Key;
        }
        return 0;
    }

    private static void AutoResolvePrompts(MatchRunner runner, ITacticalAgent aiAgent, ITacticalAgent oppAgent,
        int aiSeat, PublicHandTracker aiTracker, PublicHandTracker oppTracker)
    {
        int guard = 0;
        while (runner.Phase == MatchPhase.Playing && runner.PendingChoice is { } prompt && guard++ < 16)
        {
            int[] ans;
            if (prompt.PlayerId == aiSeat && aiAgent != null)
                ans = aiAgent.AnswerPendingChoice(runner, prompt, aiTracker);
            else if (prompt.PlayerId != aiSeat && oppAgent != null)
                ans = oppAgent.AnswerPendingChoice(runner, prompt, oppTracker);
            else
                ans = prompt.Candidates.Take(Math.Max(1, prompt.MinSelect)).ToArray();
            if (!runner.SubmitChoice(prompt.ChoiceId, ans)) break;
        }
    }

    /// <summary>
    /// Phase 1: Play natural training games (strictly isolated seeds) to populate generic MakeCard + UseCard skills.
    /// </summary>
    private static void RunSkillDiscoveryGame(
        CardPoolRuntime rt, CardPool vw, Candidate aiDeck, Candidate oppDeck,
        OmegaEncoder encoder, IOmegaInferencer inf, SkillLibrary lib, int seed, int firstPlayer)
    {
        const int aiSeat = 0;
        var state = rt.CreateBattleState(seed, vw, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        runner.StartWithProfiles(firstPlayer, aiDeck.Deck, aiDeck.Profile, oppDeck.Deck, oppDeck.Profile);
        var aiTracker = new PublicHandTracker(aiSeat);
        var oppTracker = new PublicHandTracker(1 - aiSeat);
        var aiAgent = new GumbelSearchPilot(rt, encoder, inf, aiDeck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);
        var oppAgent = new GumbelSearchPilot(rt, encoder, inf, oppDeck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);
        var rng = new Random(Seeds.Combine(seed, 9137));

        AutoResolvePrompts(runner, aiAgent, oppAgent, aiSeat, aiTracker, oppTracker);
        aiTracker.RecordPreMulliganHand(state);
        oppTracker.RecordPreMulliganHand(state);
        var m0 = aiAgent.Mulligan(state, 0).ToHashSet();
        var m1 = oppAgent.Mulligan(state, 1).ToHashSet();
        runner.Mulligan(0, state.Players[0].Hand.Where(e => m0.Contains(e.EntityId)).ToArray());
        runner.Mulligan(1, state.Players[1].Hand.Where(e => m1.Contains(e.EntityId)).ToArray());
        runner.ConfirmMulligan();
        aiTracker.RecordPostMulliganHand(state);
        oppTracker.RecordPostMulliganHand(state);

        var playedEvents = new List<PlayEvent>();
        int decisions = 0;
        while (runner.Phase == MatchPhase.Playing && decisions++ < 500)
        {
            if (runner.PendingChoice != null)
            {
                AutoResolvePrompts(runner, aiAgent, oppAgent, aiSeat, aiTracker, oppTracker);
                continue;
            }
            int active = runner.ActivePlayer;
            var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
            if (actions.Count == 0) break;

            int picked;
            if (active == aiSeat)
            {
                // Light generic exploration (25% on FuseCards when multiple fuses exist) so all crafts are experienced
                var fuseIndices = new List<int>();
                for (int i = 0; i < actions.Count; i++)
                    if (actions[i].Kind == PlayerActionKind.FuseCards) fuseIndices.Add(i);

                if (fuseIndices.Count >= 2 && rng.NextDouble() < 0.35)
                    picked = fuseIndices[rng.Next(fuseIndices.Count)];
                else
                    picked = aiAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), aiTracker);

                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                var act = actions[picked];

                var handBefore = HandCardCounts(state, aiSeat);
                var (foeCntBefore, foeAtkBefore) = BoardStats(state, 1 - aiSeat);
                int foeHpBefore = state.Players[1 - aiSeat].Leader.Life;
                int ownHpBefore = state.Players[aiSeat].Leader.Life;
                bool highP = foeAtkBefore >= 5 || foeCntBefore >= 3;
                int playCid = act.Kind == PlayerActionKind.PlayCard ? (act.Subject?.Def?.CardId ?? 0) : 0;

                if (!runner.Execute(act)) break;
                AutoResolvePrompts(runner, aiAgent, oppAgent, aiSeat, aiTracker, oppTracker);

                if (act.Kind == PlayerActionKind.FuseCards)
                {
                    int gained = FindNewlyGainedCardId(handBefore, state, aiSeat);
                    if (gained != 0) lib.RecordMakeAttempt(gained, true);
                }
                else if (playCid != 0)
                {
                    var (foeCntAfter, foeAtkAfter) = BoardStats(state, 1 - aiSeat);
                    int foeHpAfter = state.Players[1 - aiSeat].Leader.Life;
                    int ownHpAfter = state.Players[aiSeat].Leader.Life;
                    // Also check end-of-turn triggered effects if we observe immediate change
                    playedEvents.Add(new PlayEvent(
                        playCid, highP,
                        Math.Max(0, foeCntBefore - foeCntAfter),
                        Math.Max(0, foeAtkBefore - foeAtkAfter),
                        Math.Max(0, foeHpBefore - foeHpAfter),
                        Math.Max(0, ownHpAfter - ownHpBefore)));
                }
                else if (act.Kind == PlayerActionKind.EndTurn && playedEvents.Count > 0)
                {
                    // Capture end-of-turn triggered effects (e.g. end-of-turn AoE / burn / heal) on the last played card of the turn!
                    var (foeCntAfter, foeAtkAfter) = BoardStats(state, 1 - aiSeat);
                    int foeHpAfter = state.Players[1 - aiSeat].Leader.Life;
                    int ownHpAfter = state.Players[aiSeat].Leader.Life;
                    int dKill = Math.Max(0, foeCntBefore - foeCntAfter);
                    int dAtk = Math.Max(0, foeAtkBefore - foeAtkAfter);
                    int dDmg = Math.Max(0, foeHpBefore - foeHpAfter);
                    int dHeal = Math.Max(0, ownHpAfter - ownHpBefore);
                    if (dKill > 0 || dAtk > 0 || dDmg > 0 || dHeal > 0)
                    {
                        var last = playedEvents[^1];
                        playedEvents[^1] = last with
                        {
                            FoeKilled = last.FoeKilled + dKill,
                            FoeAtkRemoved = last.FoeAtkRemoved + dAtk,
                            FoeDmg = last.FoeDmg + dDmg,
                            OwnHeal = last.OwnHeal + dHeal,
                        };
                    }
                }
            }
            else
            {
                picked = oppAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), oppTracker);
                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                if (!runner.Execute(actions[picked])) break;
            }
        }

        int winner = runner.Winner();
        double score = winner == aiSeat ? 1.0 : (winner == 1 - aiSeat ? 0.0 : 0.5);
        foreach (var ev in playedEvents)
            lib.RecordCardUse(ev.CardId, ev.HighPressure, ev.FoeKilled, ev.FoeAtkRemoved, ev.FoeDmg, ev.OwnHeal, score);
    }

    /// <summary>
    /// Generic detector: find all distinct FuseCards actions that transform/produce distinct CardIds in hand.
    /// Returns list of (actionIndex, producedCardId).
    /// </summary>
    private static List<(int ActionIdx, int ProducedCardId)> DetectDistinctCraftOptions(
        BattleState state, int aiSeat, IReadOnlyList<PlayerAction> actions)
    {
        var byProduct = new Dictionary<int, int>();
        var handBefore = HandCardCounts(state, aiSeat);
        for (int i = 0; i < actions.Count; i++)
        {
            if (actions[i].Kind != PlayerActionKind.FuseCards) continue;
            var clone = state.CloneFastExact(1000 + i);
            var simRunner = MatchRunner.AttachPlaying(clone);
            var simActs = Arena.SmartLegalActions(simRunner, capForFixedPolicy: false);
            if (i >= simActs.Count || simActs[i].Kind != PlayerActionKind.FuseCards) continue;
            if (!simRunner.Execute(simActs[i])) continue;
            int gained = FindNewlyGainedCardId(handBefore, clone, aiSeat);
            if (gained != 0 && !byProduct.ContainsKey(gained))
                byProduct[gained] = i;
        }
        return byProduct.Select(kv => (kv.Value, kv.Key)).ToList();
    }

    /// <summary>
    /// Phase 2: Collect strictly episode-isolated held-out natural pre-fusion roots (at most 1 per episode).
    /// </summary>
    private static HeldOutRoot TryCollectHeldOutRoot(
        CardPoolRuntime rt, CardPool vw, Candidate aiDeck, Candidate oppDeck,
        OmegaEncoder encoder, IOmegaInferencer inf, int seed, int firstPlayer)
    {
        const int aiSeat = 0;
        var state = rt.CreateBattleState(seed, vw, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        runner.StartWithProfiles(firstPlayer, aiDeck.Deck, aiDeck.Profile, oppDeck.Deck, oppDeck.Profile);
        var aiTracker = new PublicHandTracker(aiSeat);
        var oppTracker = new PublicHandTracker(1 - aiSeat);
        var aiAgent = new GumbelSearchPilot(rt, encoder, inf, aiDeck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);
        var oppAgent = new GumbelSearchPilot(rt, encoder, inf, oppDeck.Deck, simulationBudget: 0, enableExactLethalVerifier: false);

        AutoResolvePrompts(runner, aiAgent, oppAgent, aiSeat, aiTracker, oppTracker);
        aiTracker.RecordPreMulliganHand(state);
        oppTracker.RecordPreMulliganHand(state);
        var m0 = aiAgent.Mulligan(state, 0).ToHashSet();
        var m1 = oppAgent.Mulligan(state, 1).ToHashSet();
        runner.Mulligan(0, state.Players[0].Hand.Where(e => m0.Contains(e.EntityId)).ToArray());
        runner.Mulligan(1, state.Players[1].Hand.Where(e => m1.Contains(e.EntityId)).ToArray());
        runner.ConfirmMulligan();
        aiTracker.RecordPostMulliganHand(state);
        oppTracker.RecordPostMulliganHand(state);

        int decisions = 0;
        while (runner.Phase == MatchPhase.Playing && decisions++ < 400)
        {
            if (runner.PendingChoice != null)
            {
                AutoResolvePrompts(runner, aiAgent, oppAgent, aiSeat, aiTracker, oppTracker);
                continue;
            }
            int active = runner.ActivePlayer;
            var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
            if (actions.Count == 0) break;

            if (active == aiSeat)
            {
                int maxPp = state.ReadCounter(aiSeat, state.Schema.Counter("max_pp"));
                if (maxPp >= 4 && actions.Count(a => a.Kind == PlayerActionKind.FuseCards) >= 2)
                {
                    var crafts = DetectDistinctCraftOptions(state, aiSeat, actions);
                    if (crafts.Count >= 2)
                    {
                        var (foeCnt, foeAtk) = BoardStats(state, 1 - aiSeat);
                        return new HeldOutRoot
                        {
                            EpisodeSeed = seed,
                            AiSeat = aiSeat,
                            TurnNumber = state.TurnNumber,
                            OwnPp = state.ReadCounter(aiSeat, state.Schema.Counter("pp")),
                            OwnMaxPp = maxPp,
                            OwnHp = state.Players[aiSeat].Leader.Life,
                            FoeHp = state.Players[1 - aiSeat].Leader.Life,
                            FoeBoardCount = foeCnt,
                            FoeBoardAtk = foeAtk,
                            Snapshot = state.CloneFastExact(seed),
                            DistinctCraftCardCount = crafts.Count,
                        };
                    }
                }
                int picked = aiAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), aiTracker);
                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                if (!runner.Execute(actions[picked])) break;
            }
            else
            {
                int picked = oppAgent.ChooseActionIndex(runner, actions, Seeds.Combine(seed, decisions), oppTracker);
                if ((uint)picked >= actions.Count) picked = actions.Count - 1;
                if (!runner.Execute(actions[picked])) break;
            }
        }
        return null;
    }

    private static float EvalStateValue(MatchRunner runner, int aiSeat, OmegaEncoder encoder, IOmegaInferencer inf)
    {
        if (runner.Phase != MatchPhase.Playing)
        {
            int w = runner.Winner();
            return w == aiSeat ? 1f : (w == 1 - aiSeat ? 0f : 0.5f);
        }
        var obs = encoder.EncodeStateOnly(runner, aiSeat);
        return inf.Evaluate(obs).WinScore;
    }

    /// <summary>
    /// Advance 1 simulated opponent turn using visible opponent board combat only (zero hidden-hand peeking).
    /// </summary>
    private static void SimulateVisibleOpponentTurn(MatchRunner runner, int aiSeat)
    {
        int oppSeat = 1 - aiSeat;
        int guard = 0;
        while (runner.Phase == MatchPhase.Playing && runner.ActivePlayer == oppSeat && guard++ < 20)
        {
            if (runner.PendingChoice is { } p)
            {
                if (!runner.SubmitChoice(p.ChoiceId, p.Candidates.Take(Math.Max(1, p.MinSelect)).ToArray())) break;
                continue;
            }
            var acts = runner.GetLegalActions();
            var atk = acts.FirstOrDefault(a => a.Kind == PlayerActionKind.Attack && a.Target == runner.State.Players[aiSeat].Leader)
                      ?? acts.FirstOrDefault(a => a.Kind == PlayerActionKind.Attack);
            if (atk != null && runner.Execute(atk)) continue;
            var end = acts.FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
            if (end == null || !runner.Execute(end)) break;
        }
    }

    /// <summary>
    /// Group A (普通搜索): Standard Gumbel short search with budget = EqualBudget.
    /// </summary>
    private static int ChooseActionGroupA(
        CardPoolRuntime rt, HeldOutRoot root, Candidate aiDeck, OmegaEncoder encoder, IOmegaInferencer inf)
    {
        var state = root.Snapshot.CloneDeterminized(root.AiSeat, Seeds.Combine(root.EpisodeSeed, 111));
        var runner = MatchRunner.AttachPlaying(state);
        var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
        var pilot = new GumbelSearchPilot(rt, encoder, inf, aiDeck.Deck,
            simulationBudget: EqualBudget, enableExactLethalVerifier: true);
        int idx = pilot.ChooseActionIndex(runner, actions, Seeds.Combine(root.EpisodeSeed, 112), new PublicHandTracker(root.AiSeat));
        return Math.Clamp(idx, 0, actions.Count - 1);
    }

    /// <summary>
    /// Group B (单个目标): Same base network + same budget (EqualBudget).
    /// Evaluates each reachable single-step goal g1 = MakeCard(c) (plus base top non-fuse action)
    /// via immediate post-g1 value V(s1) + short 1-step rollout, WITHOUT g1 -> g2 stitching.
    /// </summary>
    private static int ChooseActionGroupB(
        HeldOutRoot root, OmegaEncoder encoder, IOmegaInferencer inf,
        List<(int ActionIdx, int ProducedCardId)> crafts)
    {
        var baseState = root.Snapshot.CloneDeterminized(root.AiSeat, Seeds.Combine(root.EpisodeSeed, 221));
        var baseRunner = MatchRunner.AttachPlaying(baseState);
        var baseActions = Arena.SmartLegalActions(baseRunner, capForFixedPolicy: false);

        // Candidate set: all distinct craft options + top policy non-craft action
        var candidates = new List<(int ActionIdx, int ProducedCid)>();
        foreach (var c in crafts) candidates.Add(c);

        // Add best non-fuse action from bare policy (costs 1 NN eval)
        int evalsUsed = 1;
        var obs0 = encoder.EncodeMainPhase(baseRunner, baseActions, root.AiSeat, null);
        var pred0 = inf.Evaluate(obs0);
        int bestNonFuse = -1;
        float bestLogit = float.NegativeInfinity;
        for (int i = 0; i < baseActions.Count && i < pred0.PolicyLogits.Length; i++)
        {
            if (baseActions[i].Kind == PlayerActionKind.FuseCards) continue;
            if (pred0.PolicyLogits[i] > bestLogit) { bestLogit = pred0.PolicyLogits[i]; bestNonFuse = i; }
        }
        if (bestNonFuse >= 0) candidates.Add((bestNonFuse, 0));

        int budgetPerCand = Math.Max(1, (EqualBudget - evalsUsed) / Math.Max(1, candidates.Count));
        int bestAct = candidates[0].ActionIdx;
        double bestScore = double.NegativeInfinity;

        foreach (var (actIdx, _) in candidates)
        {
            double scoreSum = 0;
            for (int r = 0; r < budgetPerCand; r++)
            {
                var st = root.Snapshot.CloneDeterminized(root.AiSeat, Seeds.Combine(root.EpisodeSeed, 230 + r * 31 + actIdx));
                var rn = MatchRunner.AttachPlaying(st);
                var acts = Arena.SmartLegalActions(rn, capForFixedPolicy: false);
                if (actIdx >= acts.Count || !rn.Execute(acts[actIdx])) continue;
                AutoResolvePrompts(rn, null, null, root.AiSeat, null, null);
                // Group B evaluates single-step successor s1 directly (no g2 stitching!)
                scoreSum += EvalStateValue(rn, root.AiSeat, encoder, inf);
            }
            double avg = scoreSum / budgetPerCand;
            if (avg > bestScore) { bestScore = avg; bestAct = actIdx; }
        }
        return bestAct;
    }

    /// <summary>
    /// Group C (两段拼接): Exact same network, exact same offline skill library, exact same total budget (EqualBudget).
    /// For each reachable g1 = MakeCard(c):
    ///   1) Execute g1 in C# engine -> exact real state s1.
    ///   2) Invoke learned g2 = UseCard(c) in C# engine (this turn if PP allows, else next turn after visible opp combat) -> exact real state s2.
    ///   3) Evaluate s2 via V_net(s2) blended with offline-learned context-conditioned win-rate of UseCard(c).
    /// </summary>
    private static int ChooseActionGroupC(
        HeldOutRoot root, OmegaEncoder encoder, IOmegaInferencer inf, SkillLibrary lib,
        List<(int ActionIdx, int ProducedCardId)> crafts)
    {
        var baseState = root.Snapshot.CloneDeterminized(root.AiSeat, Seeds.Combine(root.EpisodeSeed, 331));
        var baseRunner = MatchRunner.AttachPlaying(baseState);
        var baseActions = Arena.SmartLegalActions(baseRunner, capForFixedPolicy: false);

        var candidates = new List<(int ActionIdx, int ProducedCid)>();
        foreach (var c in crafts) candidates.Add(c);

        int evalsUsed = 1;
        var obs0 = encoder.EncodeMainPhase(baseRunner, baseActions, root.AiSeat, null);
        var pred0 = inf.Evaluate(obs0);
        int bestNonFuse = -1;
        float bestLogit = float.NegativeInfinity;
        for (int i = 0; i < baseActions.Count && i < pred0.PolicyLogits.Length; i++)
        {
            if (baseActions[i].Kind == PlayerActionKind.FuseCards) continue;
            if (pred0.PolicyLogits[i] > bestLogit) { bestLogit = pred0.PolicyLogits[i]; bestNonFuse = i; }
        }
        if (bestNonFuse >= 0) candidates.Add((bestNonFuse, 0));

        int budgetPerCand = Math.Max(1, (EqualBudget - evalsUsed) / Math.Max(1, candidates.Count));
        int bestAct = candidates[0].ActionIdx;
        double bestScore = double.NegativeInfinity;

        foreach (var (actIdx, producedCid) in candidates)
        {
            double scoreSum = 0;
            for (int r = 0; r < budgetPerCand; r++)
            {
                var st = root.Snapshot.CloneDeterminized(root.AiSeat, Seeds.Combine(root.EpisodeSeed, 340 + r * 31 + actIdx));
                var rn = MatchRunner.AttachPlaying(st);
                var acts = Arena.SmartLegalActions(rn, capForFixedPolicy: false);
                if (actIdx >= acts.Count || !rn.Execute(acts[actIdx])) continue;
                AutoResolvePrompts(rn, null, null, root.AiSeat, null, null);

                // Two-step stitching g1 -> g2 (execute UseCard(producedCid) in C# engine!)
                if (producedCid != 0 && rn.Phase == MatchPhase.Playing)
                {
                    bool playedG2 = TryInvokeUseCardSkill(rn, root.AiSeat, producedCid);
                    if (!playedG2 && rn.Phase == MatchPhase.Playing)
                    {
                        // Not enough PP this turn: end turn, simulate visible enemy board attack, then invoke g2 next turn!
                        var endAct = rn.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                        if (endAct != null && rn.Execute(endAct))
                        {
                            AutoResolvePrompts(rn, null, null, root.AiSeat, null, null);
                            SimulateVisibleOpponentTurn(rn, root.AiSeat);
                            if (rn.Phase == MatchPhase.Playing && rn.ActivePlayer == root.AiSeat)
                                playedG2 = TryInvokeUseCardSkill(rn, root.AiSeat, producedCid);
                        }
                    }
                    // Also trigger end-of-turn effects of g2 so engine resolves any end-of-turn AoE/burn/heal!
                    if (playedG2 && rn.Phase == MatchPhase.Playing && rn.ActivePlayer == root.AiSeat)
                    {
                        var endAct2 = rn.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                        if (endAct2 != null)
                        {
                            rn.Execute(endAct2);
                            AutoResolvePrompts(rn, null, null, root.AiSeat, null, null);
                        }
                    }
                }

                double vPost = EvalStateValue(rn, root.AiSeat, encoder, inf);
                if (producedCid != 0 && lib.UseSkills.TryGetValue(producedCid, out var useSt) && useSt.Plays >= 3)
                {
                    // Blend exact post-g2 engine state value with offline-learned context-conditioned outcome prior
                    double ctxPrior = useSt.ContextWinRate(root.HighPressure);
                    scoreSum += 0.75 * vPost + 0.25 * ctxPrior;
                }
                else
                {
                    scoreSum += vPost;
                }
            }
            double avg = scoreSum / budgetPerCand;
            if (avg > bestScore) { bestScore = avg; bestAct = actIdx; }
        }
        return bestAct;
    }

    private static bool TryInvokeUseCardSkill(MatchRunner runner, int aiSeat, int targetCardId)
    {
        var acts = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
        var play = acts.FirstOrDefault(a => a.Kind == PlayerActionKind.PlayCard && (a.Subject?.Def?.CardId ?? 0) == targetCardId);
        if (play == null) return false;
        if (!runner.Execute(play)) return false;
        AutoResolvePrompts(runner, null, null, aiSeat, null, null);
        // If the played card is a Storm/Rush follower, let it attack immediately as part of UseCard execution
        var followActs = runner.GetLegalActions();
        var atk = followActs.FirstOrDefault(a => a.Kind == PlayerActionKind.Attack && (a.Subject?.Def?.CardId ?? 0) == targetCardId && a.Target == runner.State.Players[1 - aiSeat].Leader)
                  ?? followActs.FirstOrDefault(a => a.Kind == PlayerActionKind.Attack && (a.Subject?.Def?.CardId ?? 0) == targetCardId);
        if (atk != null)
        {
            runner.Execute(atk);
            AutoResolvePrompts(runner, null, null, aiSeat, null, null);
        }
        return true;
    }

    /// <summary>
    /// Phase 4: Unbiased paired continuation from root after executing chosenActionIdx to terminal Win/Loss.
    /// </summary>
    private static double PlayPairedContinuation(
        CardPoolRuntime rt, HeldOutRoot root, int chosenActionIdx, int pairSeed,
        Candidate aiDeck, Candidate oppDeck, OmegaEncoder encoder, IOmegaInferencer inf)
    {
        var state = root.Snapshot.CloneDeterminized(root.AiSeat, pairSeed);
        var runner = MatchRunner.AttachPlaying(state);
        var actions = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
        if (chosenActionIdx >= actions.Count || !runner.Execute(actions[chosenActionIdx]))
            return 0.0;

        var aiTracker = new PublicHandTracker(root.AiSeat);
        var oppTracker = new PublicHandTracker(1 - root.AiSeat);
        var aiAgent = new GumbelSearchPilot(rt, encoder, inf, aiDeck.Deck, simulationBudget: ContinuationSims, enableExactLethalVerifier: true);
        var oppAgent = new GumbelSearchPilot(rt, encoder, inf, oppDeck.Deck, simulationBudget: ContinuationSims, enableExactLethalVerifier: true);

        int decisions = 0;
        while (runner.Phase == MatchPhase.Playing && decisions++ < 450)
        {
            if (runner.PendingChoice != null)
            {
                AutoResolvePrompts(runner, aiAgent, oppAgent, root.AiSeat, aiTracker, oppTracker);
                continue;
            }
            int active = runner.ActivePlayer;
            var acts = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
            if (acts.Count == 0) break;
            var agent = active == root.AiSeat ? aiAgent : oppAgent;
            var tracker = active == root.AiSeat ? aiTracker : oppTracker;
            int picked = agent.ChooseActionIndex(runner, acts, Seeds.Combine(pairSeed, decisions), tracker);
            if ((uint)picked >= acts.Count) picked = acts.Count - 1;
            if (!runner.Execute(acts[picked])) break;
        }

        int winner = runner.Winner();
        return winner == root.AiSeat ? 1.0 : (winner == 1 - root.AiSeat ? 0.0 : 0.5);
    }

    /// <summary>
    /// CLI entry: --v7-stitch-exp <rnet> <train_games> <eval_roots> <workers> <out.json>
    /// </summary>
    public static int Run(string rnetPath, int trainGames, int targetEvalRoots, int workers, string outJsonPath)
    {
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        int wCount = Math.Clamp(workers, 1, 16);
        var workerPools = Enumerable.Range(0, wCount).AsParallel().Select(_ => settings.LoadPool(gameRoot)).ToArray();
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var masterPool = workerPools[0];
        var masterView = views[0];
        var encoder = new OmegaEncoder(masterPool);
        var ladder = OmegaTrainingPipeline.LoadCuratedLadderDecks(gameRoot, masterPool, masterView, settings);

        var aiDeck = ladder.First(d => d.Deck.Name == "造物鱼");
        var oppDeck = ladder.First(d => d.Deck.Name == "中速皇");
        using var inf = new NativeSimdInferencer(rnetPath);

        string CardLabel(int cid)
        {
            if (cid == 0) return "(非融合)";
            if (masterPool.AllCards.TryGetValue(cid, out var def))
                return $"{Arena.CardName(def) ?? def.Name}#{cid}";
            return $"#{cid}";
        }

        // === PHASE 1: Offline Skill Discovery (training seeds 700000+) ===
        Console.WriteLine($"[V7-Exp] Phase 1: Discovering generic MakeCard/UseCard skills from {trainGames} natural training games (seeds 700000+)...");
        var lib = new SkillLibrary();
        int tCursor = -1;
        Parallel.For(0, wCount, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int idx;
            while ((idx = Interlocked.Increment(ref tCursor)) < trainGames)
            {
                var trainOpp = (idx % 3 == 0) ? oppDeck : ladder[idx % ladder.Count];
                RunSkillDiscoveryGame(rt, vw, aiDeck, trainOpp, encoder, inf, lib, 700000 + idx, idx % 2);
            }
        });
        Console.WriteLine($"[V7-Exp] Phase 1 DONE ({sw.Elapsed.TotalSeconds:F1}s): MakeSkills={lib.MakeSkills.Count}, UseSkills={lib.UseSkills.Count}");
        foreach (var kv in lib.MakeSkills.OrderByDescending(x => x.Value.Successes).Take(8))
        {
            lib.UseSkills.TryGetValue(kv.Key, out var u);
            Console.WriteLine($"  · {CardLabel(kv.Key),-22} crafted={kv.Value.Successes,3} | used={u?.Plays ?? 0,3} | avgKill={u?.AvgFoeKilled ?? 0:F2} avgDmg={u?.AvgFoeDmg ?? 0:F2} avgHeal={u?.AvgOwnHeal ?? 0:F2} | wr(HiP)={(u?.ContextWinRate(true) ?? 0.5) * 100:F1}% wr(LoP)={(u?.ContextWinRate(false) ?? 0.5) * 100:F1}%");
        }

        // === PHASE 2: Collect Strictly Isolated Held-Out Pre-Fusion Roots (eval seeds 800000+) ===
        Console.WriteLine($"[V7-Exp] Phase 2: Collecting {targetEvalRoots} episode-isolated held-out pre-fusion roots (造物鱼 vs 中速皇, seeds 800000+)...");
        var roots = new ConcurrentBag<HeldOutRoot>();
        int eCursor = -1;
        int maxEvalGames = targetEvalRoots * 6;
        Parallel.For(0, wCount, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            while (roots.Count < targetEvalRoots)
            {
                int idx = Interlocked.Increment(ref eCursor);
                if (idx >= maxEvalGames) break;
                var root = TryCollectHeldOutRoot(rt, vw, aiDeck, oppDeck, encoder, inf, 800000 + idx, idx % 2);
                if (root != null) roots.Add(root);
            }
        });
        var rootList = roots.OrderBy(r => r.EpisodeSeed).Take(targetEvalRoots).ToList();
        for (int i = 0; i < rootList.Count; i++) rootList[i].RootId = i;
        Console.WriteLine($"[V7-Exp] Phase 2 DONE ({sw.Elapsed.TotalSeconds:F1}s): Collected {rootList.Count} independent roots (highPressure={rootList.Count(r => r.HighPressure)}, lowPressure={rootList.Count(r => !r.HighPressure)})");

        // === PHASE 3 & 4: Equal-Budget A / B / C Decisions + Paired Full-Game Continuations ===
        Console.WriteLine($"[V7-Exp] Phase 3-4: Running A/B/C (budget={EqualBudget}) + {ContinuationPairs} paired continuations (sims={ContinuationSims}) per root...");
        var results = new object[rootList.Count];
        double sumA = 0, sumB = 0, sumC = 0;
        int diffCB = 0; double sumC_vsB = 0, sumB_vsC = 0;
        int diffCA = 0; double sumC_vsA = 0, sumA_vsC = 0;
        int diffBA = 0; double sumB_vsA = 0, sumA_vsB = 0;
        var choiceCountsA = new ConcurrentDictionary<string, int>();
        var choiceCountsB = new ConcurrentDictionary<string, int>();
        var choiceCountsC = new ConcurrentDictionary<string, int>();
        var hiChoiceC = new ConcurrentDictionary<string, int>();
        var hiChoiceB = new ConcurrentDictionary<string, int>();
        object aggLock = new();

        int rCursor = -1;
        Parallel.For(0, wCount, w =>
        {
            var rt = workerPools[w];
            int idx;
            while ((idx = Interlocked.Increment(ref rCursor)) < rootList.Count)
            {
                var root = rootList[idx];
                var snap = root.Snapshot.CloneFastExact(root.EpisodeSeed);
                var snapRunner = MatchRunner.AttachPlaying(snap);
                var snapActs = Arena.SmartLegalActions(snapRunner, capForFixedPolicy: false);
                var crafts = DetectDistinctCraftOptions(snap, root.AiSeat, snapActs);
                var craftMap = crafts.ToDictionary(x => x.ActionIdx, x => x.ProducedCardId);

                int actA = ChooseActionGroupA(rt, root, aiDeck, encoder, inf);
                int actB = ChooseActionGroupB(root, encoder, inf, crafts);
                int actC = ChooseActionGroupC(root, encoder, inf, lib, crafts);

                // Paired continuation oracle (same pairSeed across A, B, C; deduplicate identical actions!)
                var uniqueActs = new[] { actA, actB, actC }.Distinct().ToArray();
                var actScores = new Dictionary<int, double>();
                foreach (int a in uniqueActs)
                {
                    double s = 0;
                    for (int k = 0; k < ContinuationPairs; k++)
                    {
                        int pSeed = Seeds.Combine(root.EpisodeSeed, 99000 + k * 773);
                        s += PlayPairedContinuation(rt, root, a, pSeed, aiDeck, oppDeck, encoder, inf);
                    }
                    actScores[a] = s / ContinuationPairs;
                }

                double scA = actScores[actA], scB = actScores[actB], scC = actScores[actC];
                int cidA = craftMap.TryGetValue(actA, out int ca) ? ca : 0;
                int cidB = craftMap.TryGetValue(actB, out int cb) ? cb : 0;
                int cidC = craftMap.TryGetValue(actC, out int cc) ? cc : 0;

                choiceCountsA.AddOrUpdate(CardLabel(cidA), 1, (_, v) => v + 1);
                choiceCountsB.AddOrUpdate(CardLabel(cidB), 1, (_, v) => v + 1);
                choiceCountsC.AddOrUpdate(CardLabel(cidC), 1, (_, v) => v + 1);
                if (root.HighPressure)
                {
                    hiChoiceB.AddOrUpdate(CardLabel(cidB), 1, (_, v) => v + 1);
                    hiChoiceC.AddOrUpdate(CardLabel(cidC), 1, (_, v) => v + 1);
                }

                lock (aggLock)
                {
                    sumA += scA; sumB += scB; sumC += scC;
                    if (actC != actB) { diffCB++; sumC_vsB += scC; sumB_vsC += scB; }
                    if (actC != actA) { diffCA++; sumC_vsA += scC; sumA_vsC += scA; }
                    if (actB != actA) { diffBA++; sumB_vsA += scB; sumA_vsB += scA; }
                }

                results[idx] = new
                {
                    rootId = root.RootId,
                    seed = root.EpisodeSeed,
                    turn = root.TurnNumber,
                    pp = root.OwnPp,
                    maxPp = root.OwnMaxPp,
                    ownHp = root.OwnHp,
                    foeHp = root.FoeHp,
                    foeBoardAtk = root.FoeBoardAtk,
                    highPressure = root.HighPressure,
                    craftOptions = crafts.Select(c => CardLabel(c.ProducedCardId)).ToArray(),
                    choiceA = CardLabel(cidA),
                    choiceB = CardLabel(cidB),
                    choiceC = CardLabel(cidC),
                    winA = Math.Round(scA, 4),
                    winB = Math.Round(scB, 4),
                    winC = Math.Round(scC, 4),
                };
            }
        });

        int n = Math.Max(1, rootList.Count);
        double avgA = sumA / n, avgB = sumB / n, avgC = sumC / n;
        double wrC_disB = diffCB > 0 ? sumC_vsB / diffCB : 0;
        double wrB_disC = diffCB > 0 ? sumB_vsC / diffCB : 0;
        double wrC_disA = diffCA > 0 ? sumC_vsA / diffCA : 0;
        double wrA_disC = diffCA > 0 ? sumA_vsC / diffCA : 0;

        Console.WriteLine($"\n================ V7 A/B/C FALSIFICATION REPORT ({sw.Elapsed.TotalSeconds:F1}s) ================");
        Console.WriteLine($"All {n} held-out roots (equal budget={EqualBudget}, {ContinuationPairs} paired rollouts @ sims={ContinuationSims}):");
        Console.WriteLine($"  Group A (普通搜索): {avgA * 100:F2}%");
        Console.WriteLine($"  Group B (单个目标): {avgB * 100:F2}%");
        Console.WriteLine($"  Group C (两段拼接): {avgC * 100:F2}%  (C - B = {(avgC - avgB) * 100:+0.00;-0.00}%, C - A = {(avgC - avgA) * 100:+0.00;-0.00}%)");
        Console.WriteLine($"Disagreement-only paired win rates:");
        Console.WriteLine($"  C vs B ({diffCB} roots): C = {wrC_disB * 100:F2}% vs B = {wrB_disC * 100:F2}%  (delta = {(wrC_disB - wrB_disC) * 100:+0.00;-0.00}%)");
        Console.WriteLine($"  C vs A ({diffCA} roots): C = {wrC_disA * 100:F2}% vs A = {wrA_disC * 100:F2}%  (delta = {(wrC_disA - wrA_disC) * 100:+0.00;-0.00}%)");
        Console.WriteLine($"  B vs A ({diffBA} roots): B = {(diffBA > 0 ? sumB_vsA / diffBA : 0) * 100:F2}% vs A = {(diffBA > 0 ? sumA_vsB / diffBA : 0) * 100:F2}%");
        Console.WriteLine($"Choices (all roots): A={JsonSerializer.Serialize(choiceCountsA)} | B={JsonSerializer.Serialize(choiceCountsB)} | C={JsonSerializer.Serialize(choiceCountsC)}");
        Console.WriteLine($"Choices (high board pressure): B={JsonSerializer.Serialize(hiChoiceB)} | C={JsonSerializer.Serialize(hiChoiceC)}");

        var report = new
        {
            model = rnetPath,
            trainGames,
            evalRoots = n,
            equalBudget = EqualBudget,
            continuationPairs = ContinuationPairs,
            continuationSims = ContinuationSims,
            elapsedSec = Math.Round(sw.Elapsed.TotalSeconds, 1),
            overall = new { winA = Math.Round(avgA, 4), winB = Math.Round(avgB, 4), winC = Math.Round(avgC, 4), deltaCB = Math.Round(avgC - avgB, 4), deltaCA = Math.Round(avgC - avgA, 4) },
            disagreement = new
            {
                cbCount = diffCB, winC_vsB = Math.Round(wrC_disB, 4), winB_vsC = Math.Round(wrB_disC, 4), deltaCB = Math.Round(wrC_disB - wrB_disC, 4),
                caCount = diffCA, winC_vsA = Math.Round(wrC_disA, 4), winA_vsC = Math.Round(wrA_disC, 4), deltaCA = Math.Round(wrC_disA - wrA_disC, 4),
                baCount = diffBA,
            },
            choicesAll = new { A = choiceCountsA, B = choiceCountsB, C = choiceCountsC },
            choicesHighPressure = new { B = hiChoiceB, C = hiChoiceC },
            discoveredSkills = lib.MakeSkills.OrderByDescending(x => x.Value.Successes).Take(12).Select(kv =>
            {
                lib.UseSkills.TryGetValue(kv.Key, out var u);
                return new
                {
                    card = CardLabel(kv.Key),
                    crafted = kv.Value.Successes,
                    used = u?.Plays ?? 0,
                    avgFoeKilled = Math.Round(u?.AvgFoeKilled ?? 0, 2),
                    avgFoeDmg = Math.Round(u?.AvgFoeDmg ?? 0, 2),
                    avgOwnHeal = Math.Round(u?.AvgOwnHeal ?? 0, 2),
                    boardClearReach = Math.Round(u?.BoardClearReach ?? 0, 3),
                    faceBurstReach = Math.Round(u?.FaceBurstReach ?? 0, 3),
                    healReach = Math.Round(u?.HealReach ?? 0, 3),
                    winRateHighPressure = Math.Round(u?.ContextWinRate(true) ?? 0.5, 3),
                    winRateLowPressure = Math.Round(u?.ContextWinRate(false) ?? 0.5, 3),
                };
            }).ToArray(),
            roots = results,
        };

        if (!string.IsNullOrWhiteSpace(outJsonPath))
        {
            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outJsonPath)) ?? ".");
            File.WriteAllText(outJsonPath, JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
        }
        return 0;
    }
}
