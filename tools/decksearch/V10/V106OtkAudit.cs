using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

/// <summary>
/// Read-only, zero-fog-leak bypass OTK & combo telemetry for V10.6 audits.
/// Enabled ONLY when RESHADOW_V106_OTK_AUDIT_JSONL is set; never mutates live world state,
/// never overrides policy decisions, and never alters rewards.
///
/// Strictly separates immutable pre-decision solver fields (`pre_solver_*`) from actual policy
/// outcomes (`actual_*`) to prevent denominator/conversion contamination.
/// When RESHADOW_V106_OTK_FORENSIC_DETAIL=1 is also set, exports complete solved lethal action
/// sequences, real-world + 5-shuffle hidden-deck determinism verification, draw/RNG flags, and
/// actual human-readable actions taken by the policy on audited turns.
/// </summary>
internal static class V106OtkAudit
{
    internal const int DefaultTargetDeck = 8;

    internal sealed class Context : IDisposable
    {
        internal readonly V9RuleGraph Graph;
        internal readonly V10SymbolicTeacher.AstKnowledge Kb;
        internal readonly int TargetDeck;
        internal readonly int SolverBudget;
        internal readonly bool ForensicDetail;
        private readonly object _lock = new();
        private readonly StreamWriter _writer;

        internal Context(
            V9RuleGraph graph,
            string jsonlPath,
            int targetDeck = DefaultTargetDeck,
            int solverBudget = 240,
            bool forensicDetail = false)
        {
            Graph = graph;
            var catalog = new V9AxisCatalog(graph);
            Kb = new V10SymbolicTeacher.AstKnowledge(graph, catalog);
            TargetDeck = targetDeck;
            SolverBudget = Math.Clamp(solverBudget, 32, 2000);
            ForensicDetail = forensicDetail;
            string dir = Path.GetDirectoryName(Path.GetFullPath(jsonlPath));
            if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
            _writer = new StreamWriter(jsonlPath, append: false, new UTF8Encoding(encoderShouldEmitUTF8Identifier: false))
            {
                AutoFlush = true,
            };
        }

        internal void WriteLine(string jsonLine)
        {
            lock (_lock)
            {
                _writer.WriteLine(jsonLine);
            }
        }

        public void Dispose()
        {
            lock (_lock)
            {
                _writer.Dispose();
            }
        }
    }

    internal sealed class SolvedStepRecord
    {
        public int StepIdx { get; set; }
        public int NativeIdx { get; set; }
        public bool IsPrompt { get; set; }
        public int[] ChoiceIds { get; set; }
        public string Kind { get; set; }
        public int SubjectCardId { get; set; }
        public string SubjectName { get; set; }
        public int TargetCardId { get; set; }
        public string TargetName { get; set; }
        public string Desc { get; set; }
        public int PpBefore { get; set; }
        public int PpAfter { get; set; }
        public int HandBefore { get; set; }
        public int BoardBefore { get; set; }
        public int OppHpBefore { get; set; }
        public int OppHpAfter { get; set; }
        public bool UsedDraw { get; set; }
        public int DrawsInStep { get; set; }
    }

    internal sealed class LethalForensicRecord
    {
        public string SolverSource { get; set; } // "teacher" | "backward"
        public bool UsedDraw { get; set; }
        public int TotalDraws { get; set; }
        public bool RealWorldKilled { get; set; }
        public bool RealWorldUsedDraw { get; set; }
        public int ShufflesKilledOf5 { get; set; }
        public bool DeterministicCertified { get; set; } // !UsedDraw && RealWorldKilled && ShufflesKilledOf5 == 5
        public bool ArWalkKilled { get; set; }
        public List<int> ArOptionPicks { get; set; } = new();
        public List<int> ArStepMap { get; set; } = new();
        public List<SolvedStepRecord> Steps { get; set; } = new();
    }

    internal sealed class TurnRecord
    {
        public int Turn { get; set; }
        public int OppHpStart { get; set; }
        public int OwnHpStart { get; set; }
        public int ZeroCardsInHand { get; set; }
        public int EstPotential { get; set; }

        // Immutable pre-decision solver fields (NEVER overwritten by actual policy play!)
        public bool PreSolverLethal { get; set; }
        public bool PreSolverLethalUnknown { get; set; }
        public bool PreSolverReach16 { get; set; }
        public bool PreSolverReach16Unknown { get; set; }
        public int PreSolverBurstPeak { get; set; }

        // Actual policy execution fields (strictly separated)
        public int ActualFaceDmg { get; set; }
        public int ActualMaxCombo { get; set; }
        public bool ActualKilledThisTurn { get; set; }

        // Optional forensic fields (populated only when ForensicDetail=true)
        public LethalForensicRecord LethalForensic { get; set; }
        public List<string> ActualActions { get; set; }
    }

    internal static string DescribeAction(V9MatchWorld world, int nativeIdx, PlayerAction fuseOverride = null, int[] choiceIds = null)
    {
        if (world.CurrentPrompt != null)
        {
            string ids = choiceIds != null ? string.Join(",", choiceIds) : $"choice#{nativeIdx}";
            return $"Prompt({world.CurrentPrompt.Kind}: [{ids}])";
        }
        var act = fuseOverride ?? ((uint)nativeIdx < (uint)(world.CurrentLegal?.Count ?? 0) ? world.CurrentLegal[nativeIdx] : null);
        if (act == null) return $"Unknown({nativeIdx})";
        string sName = act.Subject?.Def != null ? $"{act.Subject.Def.Name}#{act.Subject.Def.CardId}" : "";
        string tName = act.Target == null ? ""
            : act.Target.Zone == ZoneRef.Leader ? "EnemyLeader"
            : act.Target.Def != null ? $"{act.Target.Def.Name}#{act.Target.Def.CardId}" : $"Ent#{act.Target.EntityId}";
        return act.Kind switch
        {
            PlayerActionKind.PlayCard => $"PlayCard({sName}, cost={world.State.EffectiveCost(act.Subject)})",
            PlayerActionKind.Attack => $"Attack({sName} [{act.Subject?.Attack}/{act.Subject?.Life}] -> {tName})",
            PlayerActionKind.Evolve => $"Evolve({sName})",
            PlayerActionKind.SuperEvolve => $"SuperEvolve({sName})",
            PlayerActionKind.UseExtraPp => "UseExtraPp",
            PlayerActionKind.EndTurn => "EndTurn",
            _ => $"{act.Kind}({sName}{(string.IsNullOrEmpty(tName) ? "" : "->" + tName)})",
        };
    }

    internal sealed class LaneTracker
    {
        private readonly Context _ctx;
        private int _seed;
        private int _cell;
        private int _targetSeat = -1;
        private int _firstPlayer = -1;
        private int _lastAuditedTurn = -1;
        private readonly Dictionary<int, TurnRecord> _turns = new();

        internal LaneTracker(Context ctx)
        {
            _ctx = ctx;
        }

        internal void Reset(V9MatchWorld world, int seed, int cell)
        {
            _seed = seed;
            _cell = cell;
            _firstPlayer = world.FirstPlayer;
            _targetSeat = world.Deck0Index == _ctx.TargetDeck ? 0
                : world.Deck1Index == _ctx.TargetDeck ? 1 : -1;
            _lastAuditedTurn = -1;
            _turns.Clear();
        }

        internal void OnDecisionPrepared(V9MatchWorld world)
        {
            if (_targetSeat < 0 || world == null || world.Stopped) return;
            if (world.CurrentIsMulligan || world.CurrentPrompt != null) return;
            if (world.CurrentActor != _targetSeat) return;

            var st = world.State;
            int turn = st.PlayerTurnNumber(_targetSeat);
            if (turn <= 0 || turn == _lastAuditedTurn) return;
            _lastAuditedTurn = turn;

            int opp = 1 - _targetSeat;
            var me = st.Players[_targetSeat];
            var foe = st.Players[opp];
            int oppHp = foe.Leader?.Life ?? 0;
            int ownHp = me.Leader?.Life ?? 0;
            int zeroCount = 0;
            foreach (var c in me.Hand)
                if (st.EffectiveCost(c) == 0) zeroCount++;

            var rec = new TurnRecord
            {
                Turn = turn,
                OppHpStart = oppHp,
                OwnHpStart = ownHp,
                ZeroCardsInHand = zeroCount,
                ActualActions = _ctx.ForensicDetail ? new List<string>() : null,
            };

            if (turn >= 5 && oppHp > 0)
            {
                int detSeed = unchecked(_seed * 31 + turn * 997 + _targetSeat * 13) & 0x7fffffff;
                if (detSeed == 0) detSeed = 1;

                var estTeacher = new V10SymbolicTeacher(_ctx.Kb, _targetSeat, detSeed, solverBudget: _ctx.SolverBudget);
                rec.EstPotential = estTeacher.EstimateTurnPotential(world);

                // 1) Pre-decision exact same-turn lethal against ACTUAL enemy HP
                var (lethalOk, lethalTimeout, actualRunDmg, forensic) = VerifyKillAtGoal(
                    world, _targetSeat, oppHp, detSeed, overrideGoal: false, captureForensic: _ctx.ForensicDetail);
                rec.PreSolverLethal = lethalOk;
                rec.PreSolverLethalUnknown = !lethalOk && lethalTimeout;
                if (lethalOk && forensic != null)
                    rec.LethalForensic = forensic;

                int bestVerifiedBurst = Math.Max(actualRunDmg, lethalOk ? oppHp : 0);

                // 2) Pre-decision Reach16 check (executable >= 16 face damage)
                if (oppHp >= 16 && lethalOk)
                {
                    rec.PreSolverReach16 = true;
                    rec.PreSolverReach16Unknown = false;
                }
                else if (oppHp == 16)
                {
                    rec.PreSolverReach16 = lethalOk;
                    rec.PreSolverReach16Unknown = rec.PreSolverLethalUnknown;
                }
                else
                {
                    var (r16Ok, r16Timeout, r16Dmg, _) = VerifyKillAtGoal(
                        world, _targetSeat, 16, detSeed + 101, overrideGoal: true, captureForensic: false);
                    rec.PreSolverReach16 = r16Ok;
                    rec.PreSolverReach16Unknown = !r16Ok && r16Timeout;
                    if (r16Ok) bestVerifiedBurst = Math.Max(bestVerifiedBurst, 16);
                    bestVerifiedBurst = Math.Max(bestVerifiedBurst, r16Dmg);
                }

                // 3) Pre-decision Verified BurstPeak
                if (rec.EstPotential > bestVerifiedBurst)
                {
                    int probeGoal = Math.Clamp(rec.EstPotential, 1, 35);
                    int dmg1 = RunVerifiedTeacherBurst(world, _targetSeat, probeGoal, detSeed + 202, overrideGoal: true, out _, out _);
                    bestVerifiedBurst = Math.Max(bestVerifiedBurst, dmg1);
                    if (dmg1 < probeGoal && probeGoal > 4)
                    {
                        int dmg2 = RunVerifiedTeacherBurst(world, _targetSeat, Math.Max(1, probeGoal - 3), detSeed + 303, overrideGoal: true, out _, out _);
                        bestVerifiedBurst = Math.Max(bestVerifiedBurst, dmg2);
                    }
                }
                if (bestVerifiedBurst == 0)
                {
                    int dmgFallback = RunVerifiedBoardFaceFallback(world, _targetSeat, detSeed + 404);
                    bestVerifiedBurst = Math.Max(bestVerifiedBurst, dmgFallback);
                }
                if (bestVerifiedBurst >= 16)
                {
                    rec.PreSolverReach16 = true;
                    rec.PreSolverReach16Unknown = false;
                }
                rec.PreSolverBurstPeak = bestVerifiedBurst;
            }

            _turns[turn] = rec;
        }

        internal void OnPreAction(V9MatchWorld world, int actionActor, int actionTurn, int nativeIdx, PlayerAction fuseOverride, int[] choiceIds)
        {
            if (!_ctx.ForensicDetail || _targetSeat < 0 || actionActor != _targetSeat || actionTurn <= 0) return;
            if (_turns.TryGetValue(actionTurn, out var rec) && rec.ActualActions != null)
            {
                var st = world.State;
                int pp = st.ReadCounter(_targetSeat, st.Schema.Counter("pp"));
                int oppHp = st.Players[1 - _targetSeat].Leader?.Life ?? 0;
                rec.ActualActions.Add($"[pp={pp},oppHP={oppHp}] {DescribeAction(world, nativeIdx, fuseOverride, choiceIds)}");
            }
        }

        /// <summary>
        /// Strictly updates ONLY `Actual*` fields — NEVER overwrites `PreSolver*` fields!
        /// </summary>
        internal void OnPostAction(V9MatchWorld world, int actionActor, int actionTurn, int oppSeat, int oppLifeBefore)
        {
            if (_targetSeat < 0 || world == null) return;
            if (actionActor != _targetSeat || actionTurn <= 0) return;

            var st = world.State;
            if (!_turns.TryGetValue(actionTurn, out var rec))
            {
                rec = new TurnRecord
                {
                    Turn = actionTurn,
                    OppHpStart = oppLifeBefore,
                    OwnHpStart = st.Players[_targetSeat].Leader?.Life ?? 0,
                };
                _turns[actionTurn] = rec;
            }

            int oppLifeAfter = st.Players[oppSeat].Leader?.Life ?? 0;
            int dmg = Math.Max(0, oppLifeBefore - oppLifeAfter);
            rec.ActualFaceDmg += dmg;

            int combo = st.ReadCounter(_targetSeat, st.Schema.Counter("combo"));
            if (combo > rec.ActualMaxCombo) rec.ActualMaxCombo = combo;

            if (world.Stopped)
            {
                var sc0 = world.Score(0);
                int winner = sc0 == 1 ? 0 : sc0 == 0 ? 1 : -1;
                if (winner == _targetSeat && st.ActivePlayer == _targetSeat)
                {
                    rec.ActualKilledThisTurn = true;
                }
            }
        }

        internal void FinalizeAndWrite(V9MatchWorld world, int outcome, V10Live.ZeroOpportunityAudit opAudit)
        {
            if (_targetSeat < 0 || world == null) return;

            Span<int> opBuf = stackalloc int[16];
            opAudit.WriteTo(opBuf);
            int seatBase = _targetSeat == 0 ? 0 : 8;
            int zOpp = opBuf[seatBase + 0];
            int zHeld = opBuf[seatBase + 1];
            int zGe2 = opBuf[seatBase + 2];

            var ordered = _turns.Values.OrderBy(t => t.Turn).ToList();
            bool win = outcome == _targetSeat;
            bool invalid = outcome == -3;

            bool preReach16 = ordered.Any(t => t.Turn >= 5 && t.PreSolverReach16);
            bool preReach16Unknown = !preReach16 && ordered.Any(t => t.Turn >= 5 && t.PreSolverReach16Unknown);

            // Strictly pre-solver independent denominator!
            int preL16Opp = 0, preL16Conv = 0, preL16Miss = 0, preL16Unk = 0;
            int preLAnyOpp = 0, preLAnyConv = 0, preLAnyMiss = 0, preLAnyUnk = 0;
            int actualKillsTotal = 0, actualKillsPreSolverMissed = 0;

            foreach (var t in ordered)
            {
                if (t.Turn < 5) continue;
                if (t.ActualKilledThisTurn)
                {
                    actualKillsTotal++;
                    if (!t.PreSolverLethal) actualKillsPreSolverMissed++;
                }
                if (t.PreSolverLethal)
                {
                    preLAnyOpp++;
                    if (t.ActualKilledThisTurn) preLAnyConv++;
                    else preLAnyMiss++;
                    if (t.OppHpStart >= 16)
                    {
                        preL16Opp++;
                        if (t.ActualKilledThisTurn) preL16Conv++;
                        else preL16Miss++;
                    }
                }
                else if (t.PreSolverLethalUnknown)
                {
                    preLAnyUnk++;
                    if (t.OppHpStart >= 16) preL16Unk++;
                }
            }

            int PreBurstAt(int turnNum) => _turns.TryGetValue(turnNum, out var r) ? r.PreSolverBurstPeak : -1;
            int maxPreBurst = ordered.Where(t => t.Turn >= 5).Select(t => t.PreSolverBurstPeak).DefaultIfEmpty(0).Max();
            int maxFace = ordered.Select(t => t.ActualFaceDmg).DefaultIfEmpty(0).Max();
            int maxCombo = ordered.Select(t => t.ActualMaxCombo).DefaultIfEmpty(0).Max();
            int earlyDmg = ordered.Where(t => t.Turn <= 5).Sum(t => t.ActualFaceDmg);

            var killRec = ordered.LastOrDefault(t => t.ActualKilledThisTurn);
            int killTurn = killRec?.Turn ?? (win ? world.State.PlayerTurnNumber(_targetSeat) : 0);
            int killDmg = killRec?.ActualFaceDmg ?? 0;
            int killOppHp = killRec?.OppHpStart ?? 0;

            var payload = new
            {
                key = $"{_seed}:{_targetSeat}:{_firstPlayer}",
                seed = _seed,
                cell = _cell,
                roach_seat = _targetSeat,
                first = _firstPlayer,
                outcome,
                win,
                invalid,
                turns = world.State.PlayerTurnNumber(_targetSeat),
                z_opp = zOpp,
                z_held = zHeld,
                z_ge2 = zGe2,
                // Strictly pre-decision solver metrics
                pre_solver_reach16 = preReach16,
                pre_solver_reach16_unknown = preReach16Unknown,
                pre_solver_lethal16_opp_turns = preL16Opp,
                pre_solver_lethal16_converted = preL16Conv,
                pre_solver_missed_lethal16 = preL16Miss,
                pre_solver_lethal16_unknown_turns = preL16Unk,
                pre_solver_lethal_any_opp_turns = preLAnyOpp,
                pre_solver_lethal_any_converted = preLAnyConv,
                pre_solver_missed_lethal_any = preLAnyMiss,
                pre_solver_lethal_any_unknown_turns = preLAnyUnk,
                pre_solver_burst_t5 = PreBurstAt(5),
                pre_solver_burst_t6 = PreBurstAt(6),
                pre_solver_burst_t7 = PreBurstAt(7),
                pre_solver_burst_t8 = PreBurstAt(8),
                pre_solver_burst_t9 = PreBurstAt(9),
                pre_solver_max_burst = maxPreBurst,
                // Strictly actual policy metrics
                actual_kills_t5_plus = actualKillsTotal,
                actual_kills_solver_missed = actualKillsPreSolverMissed,
                actual_max_turn_face_dmg = maxFace,
                actual_max_combo = maxCombo,
                actual_early_dmg_t1_5 = earlyDmg,
                kill_turn = killTurn,
                kill_turn_dmg = killDmg,
                kill_turn_opp_hp_start = killOppHp,
                turns_detail = ordered.Select(t => new
                {
                    t = t.Turn,
                    opp_hp = t.OppHpStart,
                    own_hp = t.OwnHpStart,
                    z_hand = t.ZeroCardsInHand,
                    est = t.EstPotential,
                    pre_solver_lethal = t.PreSolverLethal,
                    pre_solver_lethal_unk = t.PreSolverLethalUnknown,
                    pre_solver_r16 = t.PreSolverReach16,
                    pre_solver_r16_unk = t.PreSolverReach16Unknown,
                    pre_solver_burst = t.PreSolverBurstPeak,
                    actual_dmg = t.ActualFaceDmg,
                    actual_combo = t.ActualMaxCombo,
                    actual_killed = t.ActualKilledThisTurn,
                    forensic = t.LethalForensic,
                    actual_actions = t.ActualActions,
                }).ToArray(),
            };

            _ctx.WriteLine(JsonSerializer.Serialize(payload));
        }

        private (bool Verified, bool TimedOut, int ExecutedDmg, LethalForensicRecord Forensic) VerifyKillAtGoal(
            V9MatchWorld rootWorld, int actor, int goalHp, int detSeed, bool overrideGoal, bool captureForensic)
        {
            // Stage A: deterministic teacher lethal execution on fog-determinized clone
            int teacherDmg = RunVerifiedTeacherBurst(
                rootWorld, actor, goalHp, detSeed, overrideGoal: overrideGoal,
                out bool teacherKilled, out List<SolvedStepRecord> teacherSteps);
            if (teacherKilled || teacherDmg >= goalHp)
            {
                LethalForensicRecord f = null;
                if (captureForensic && !overrideGoal && teacherSteps != null && teacherSteps.Count > 0)
                    f = CertifyForensicSequence(rootWorld, actor, detSeed, "teacher", teacherSteps);
                return (true, false, Math.Max(teacherDmg, goalHp), f);
            }

            // Stage B: V9BackwardSolver same-turn proof (maxTurnSpan=0)
            bool timedOut = false;
            try
            {
                var clone = rootWorld.CloneForWithinTurnSearch(actor, detSeed + 17);
                var foeLeader = clone.State.Players[1 - actor].Leader;
                if (overrideGoal && foeLeader != null)
                {
                    foeLeader.MaxLife = Math.Max(Math.Max(foeLeader.MaxLife, 40), goalHp);
                    foeLeader.Life = goalHp;
                }
                using var solver = new V9BackwardSolver(_ctx.Graph);
                var res = solver.Solve(
                    clone.Runner,
                    actor,
                    expansionBudget: _ctx.SolverBudget,
                    maxTurnSpan: 0,
                    resumeExistingQueue: false,
                    simulateActiveOpponent: false,
                    minTurnSpan: 0,
                    verifySeed: detSeed + 29);
                if (res.Solved)
                {
                    LethalForensicRecord f = null;
                    if (captureForensic && !overrideGoal)
                    {
                        var steps = ExtractBackwardSteps(rootWorld, actor, detSeed + 17, res);
                        if (steps.Count > 0)
                            f = CertifyForensicSequence(rootWorld, actor, detSeed, "backward", steps);
                    }
                    return (true, false, Math.Max(teacherDmg, goalHp), f);
                }
                if (res.Accounting.UnresolvedBudgetCount > 0)
                    timedOut = true;
            }
            catch
            {
                timedOut = true;
            }
            return (false, timedOut, teacherDmg, null);
        }

        private LethalForensicRecord CertifyForensicSequence(
            V9MatchWorld rootWorld, int actor, int detSeed, string source, List<SolvedStepRecord> steps)
        {
            int totalDraws = steps.Sum(s => s.DrawsInStep);
            bool usedDraw = totalDraws > 0;

            bool realKilled = ReplaySequenceOnClone(
                rootWorld.CloneExactForReadOnlyAudit(detSeed + 505), actor, steps, out bool realUsedDraw);

            int shufflesKilled = 0;
            for (int k = 1; k <= 5; k++)
            {
                var shufClone = rootWorld.CloneForWithinTurnSearch(actor, unchecked(detSeed + k * 1009));
                if (ReplaySequenceOnClone(shufClone, actor, steps, out bool shufDraw))
                {
                    shufflesKilled++;
                    if (shufDraw) usedDraw = true;
                }
            }
            if (realUsedDraw) usedDraw = true;

            var arPicks = new List<int>();
            var arStepMap = new List<int>();
            bool arKilled = CaptureArWalkOnExactClone(
                rootWorld.CloneExactForReadOnlyAudit(detSeed + 505), actor, steps, arPicks, arStepMap);

            return new LethalForensicRecord
            {
                SolverSource = source,
                UsedDraw = usedDraw,
                TotalDraws = totalDraws,
                RealWorldKilled = realKilled,
                RealWorldUsedDraw = realUsedDraw,
                ShufflesKilledOf5 = shufflesKilled,
                DeterministicCertified = !usedDraw && realKilled && shufflesKilled == 5,
                ArWalkKilled = arKilled,
                ArOptionPicks = arPicks,
                ArStepMap = arStepMap,
                Steps = steps,
            };
        }

        private static bool CaptureArWalkOnExactClone(
            V9MatchWorld clone, int actor, List<SolvedStepRecord> steps,
            List<int> arPicks, List<int> arStepMap)
        {
            try
            {
                int startTurn = clone.State.PlayerTurnNumber(actor);
                for (int si = 0; si < steps.Count; si++)
                {
                    if (clone.Stopped) break;
                    if (clone.State.ActivePlayer != actor || clone.State.PlayerTurnNumber(actor) != startTurn) return false;
                    if (!clone.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: true)) return false;
                    if (clone.CurrentActor != actor) return false;

                    int nativeIdx = ResolveStepIndex(clone, steps[si]);
                    if (nativeIdx < 0 || nativeIdx >= clone.ActionCount) return false;

                    var menu = new V10ActionAdapter(clone, enableCancel: true, forbidExtraPp: false);
                    for (int sub = 0; sub < 12; sub++)
                    {
                        int chosenOpt = menu.FindOptionForTeacher(nativeIdx, steps[si].ChoiceIds, clone);
                        if (chosenOpt < 0) return false;

                        arPicks.Add(chosenOpt);
                        arStepMap.Add(si);
                        var leaf = menu.Pick(chosenOpt);
                        if (leaf.HasValue)
                        {
                            if (!clone.Apply(leaf.Value, replay: false, menu.CommittedFuse, menu.CommittedChoice))
                                return false;
                            if (clone.Runner.Vm.Status == VmStatus.Faulted || clone.Runner.Vm.StateCorrupted)
                                return false;
                            break;
                        }
                    }
                }
                if (clone.Stopped && clone.State.ActivePlayer == actor && clone.State.PlayerTurnNumber(actor) == startTurn)
                {
                    var sc0 = clone.Score(0);
                    int winner = sc0 == 1 ? 0 : sc0 == 0 ? 1 : -1;
                    return winner == actor;
                }
                return false;
            }
            catch
            {
                return false;
            }
        }

        private static bool ReplaySequenceOnClone(
            V9MatchWorld clone, int actor, List<SolvedStepRecord> steps, out bool usedDraw)
        {
            usedDraw = false;
            try
            {
                int startTurn = clone.State.PlayerTurnNumber(actor);
                foreach (var st in steps)
                {
                    if (clone.Stopped) break;
                    if (clone.State.ActivePlayer != actor || clone.State.PlayerTurnNumber(actor) != startTurn) return false;
                    if (!clone.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: false)) return false;
                    if (clone.CurrentActor != actor) return false;

                    int actIdx = ResolveStepIndex(clone, st);
                    if (actIdx < 0 || actIdx >= clone.ActionCount) return false;

                    int[] choiceIds = null;
                    if (clone.CurrentPrompt != null && clone.CurrentPromptMenu != null &&
                        (uint)actIdx < (uint)clone.CurrentPromptMenu.Choices.Count)
                    {
                        choiceIds = (int[])clone.CurrentPromptMenu.Choices[actIdx].Clone();
                    }

                    int evStart = clone.State.EventLog.Count;
                    if (!clone.Apply(actIdx, replay: false, null, choiceIds)) return false;
                    if (clone.Runner.Vm.Status == VmStatus.Faulted || clone.Runner.Vm.StateCorrupted) return false;
                    for (int ei = evStart; ei < clone.State.EventLog.Count; ei++)
                    {
                        var ev = clone.State.EventLog[ei];
                        if (ev != null && ev.Kind == CoreEvent.OnDraw && ev.PlayerId == actor)
                            usedDraw = true;
                    }
                }
                if (clone.Stopped && clone.State.ActivePlayer == actor && clone.State.PlayerTurnNumber(actor) == startTurn)
                {
                    var sc0 = clone.Score(0);
                    int winner = sc0 == 1 ? 0 : sc0 == 0 ? 1 : -1;
                    return winner == actor;
                }
                return false;
            }
            catch
            {
                return false;
            }
        }

        internal static int ResolveStepIndex(V9MatchWorld world, SolvedStepRecord step)
        {
            if (world.CurrentPrompt != null)
            {
                if (step.ChoiceIds != null && world.CurrentPromptMenu != null)
                {
                    int idx = V9MatchWorld.FindChoice(world.CurrentPromptMenu, step.ChoiceIds);
                    if (idx >= 0) return idx;
                }
                return (uint)step.NativeIdx < (uint)world.ActionCount ? step.NativeIdx : -1;
            }
            var legal = world.CurrentLegal;
            if (legal == null) return -1;
            // Prefer exact kind + cardId + target match so entity IDs or slot ordering differences across shuffles still match cleanly
            if ((uint)step.NativeIdx < (uint)legal.Count)
            {
                var cand = legal[step.NativeIdx];
                if (MatchesAction(cand, step)) return step.NativeIdx;
            }
            for (int i = 0; i < legal.Count; i++)
                if (MatchesAction(legal[i], step)) return i;
            return -1;
        }

        private static bool MatchesAction(PlayerAction a, SolvedStepRecord step)
        {
            if (a == null || !string.Equals(a.Kind.ToString(), step.Kind, StringComparison.Ordinal))
                return false;
            int scid = a.Subject?.Def?.CardId ?? 0;
            if (step.SubjectCardId != 0 && scid != step.SubjectCardId) return false;
            if (a.Kind == PlayerActionKind.Attack)
            {
                bool stepIsLeader = step.TargetName == "EnemyLeader";
                bool aIsLeader = a.Target == null || a.Target.Zone == ZoneRef.Leader;
                if (stepIsLeader != aIsLeader) return false;
                if (!stepIsLeader && step.TargetCardId != 0 && (a.Target?.Def?.CardId ?? 0) != step.TargetCardId)
                    return false;
            }
            return true;
        }

        private List<SolvedStepRecord> ExtractBackwardSteps(
            V9MatchWorld rootWorld, int actor, int detSeed, V9SolveResult solved)
        {
            var steps = new List<SolvedStepRecord>();
            try
            {
                var clone = rootWorld.CloneForWithinTurnSearch(actor, detSeed);
                int opp = 1 - actor;
                int startTurn = clone.State.PlayerTurnNumber(actor);
                var guide = new V9Guide(_ctx.Graph, actor, detSeed + 17, solverBudget: _ctx.SolverBudget, maxTurnSpan: 0);
                for (int stepIdx = 0; stepIdx < 48; stepIdx++)
                {
                    if (clone.Stopped) break;
                    if (clone.State.ActivePlayer != actor || clone.State.PlayerTurnNumber(actor) != startTurn) break;
                    if (!clone.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: false)) break;
                    if (clone.CurrentActor != actor) break;
                    int act = guide.SuggestAction(clone, -1, proofOnly: true);
                    if (act < 0 || act >= clone.ActionCount) break;
                    if (!ApplyAndRecordStep(clone, actor, opp, stepIdx, act, steps)) break;
                }
            }
            catch { }
            return steps;
        }

        private int RunVerifiedTeacherBurst(
            V9MatchWorld rootWorld, int actor, int goalHp, int detSeed, bool overrideGoal,
            out bool killed, out List<SolvedStepRecord> recordedSteps)
        {
            killed = false;
            recordedSteps = new List<SolvedStepRecord>();
            try
            {
                var clone = rootWorld.CloneForWithinTurnSearch(actor, detSeed);
                int opp = 1 - actor;
                var foeLeader = clone.State.Players[opp].Leader;
                if (foeLeader == null) return 0;
                int startTurn = clone.State.PlayerTurnNumber(actor);
                if (overrideGoal)
                {
                    foeLeader.MaxLife = Math.Max(Math.Max(foeLeader.MaxLife, 40), goalHp);
                    foeLeader.Life = goalHp;
                }
                int startHp = foeLeader.Life;

                var teacher = new V10SymbolicTeacher(_ctx.Kb, actor, detSeed, solverBudget: Math.Min(120, _ctx.SolverBudget));
                int totalDealt = 0;
                for (int step = 0; step < 48; step++)
                {
                    if (clone.Stopped) break;
                    if (clone.State.ActivePlayer != actor || clone.State.PlayerTurnNumber(actor) != startTurn) break;
                    if (!clone.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: false)) break;
                    if (clone.CurrentActor != actor) break;

                    int act = teacher.TryExactLethalOnly(clone, out _);
                    if (act < 0 || act >= clone.ActionCount) break;

                    int hpBefore = clone.State.Players[opp].Leader?.Life ?? 0;
                    if (!ApplyAndRecordStep(clone, actor, opp, step, act, recordedSteps)) break;
                    int hpAfter = clone.State.Players[opp].Leader?.Life ?? 0;
                    if (hpBefore > hpAfter) totalDealt += hpBefore - hpAfter;
                }

                if (clone.Stopped && clone.State.ActivePlayer == actor && clone.State.PlayerTurnNumber(actor) == startTurn)
                {
                    var sc0 = clone.Score(0);
                    int winner = sc0 == 1 ? 0 : sc0 == 0 ? 1 : -1;
                    if (winner == actor)
                    {
                        killed = true;
                        totalDealt = Math.Max(totalDealt, startHp);
                    }
                }
                return totalDealt;
            }
            catch
            {
                return 0;
            }
        }

        private static bool ApplyAndRecordStep(
            V9MatchWorld clone, int actor, int opp, int stepIdx, int act, List<SolvedStepRecord> steps)
        {
            var st = clone.State;
            var me = st.Players[actor];
            int ppBefore = st.ReadCounter(actor, st.Schema.Counter("pp"));
            int handBefore = me.Hand.Count;
            int boardBefore = me.Board.Count;
            int hpBefore = st.Players[opp].Leader?.Life ?? 0;
            bool isPrompt = clone.CurrentPrompt != null;
            int[] choiceIds = null;
            if (isPrompt && clone.CurrentPromptMenu != null && (uint)act < (uint)clone.CurrentPromptMenu.Choices.Count)
                choiceIds = (int[])clone.CurrentPromptMenu.Choices[act].Clone();

            var pa = !isPrompt && (uint)act < (uint)(clone.CurrentLegal?.Count ?? 0) ? clone.CurrentLegal[act] : null;
            string kind = isPrompt ? $"Prompt:{clone.CurrentPrompt.Kind}" : (pa?.Kind.ToString() ?? "Unknown");
            int sCid = pa?.Subject?.Def?.CardId ?? 0;
            string sName = pa?.Subject?.Def?.Name ?? "";
            int tCid = pa?.Target != null && pa.Target.Zone != ZoneRef.Leader ? (pa.Target.Def?.CardId ?? 0) : 0;
            string tName = pa?.Target == null ? ""
                : pa.Target.Zone == ZoneRef.Leader ? "EnemyLeader"
                : (pa.Target.Def?.Name ?? "");
            string desc = DescribeAction(clone, act, null, choiceIds);

            int evStart = st.EventLog.Count;
            if (!clone.Apply(act, replay: false, null, choiceIds)) return false;
            if (clone.Runner.Vm.Status == VmStatus.Faulted || clone.Runner.Vm.StateCorrupted) return false;

            int draws = 0;
            for (int ei = evStart; ei < st.EventLog.Count; ei++)
            {
                var ev = st.EventLog[ei];
                if (ev != null && ev.Kind == CoreEvent.OnDraw && ev.PlayerId == actor)
                    draws++;
            }

            int ppAfter = st.ReadCounter(actor, st.Schema.Counter("pp"));
            int hpAfter = st.Players[opp].Leader?.Life ?? 0;

            steps.Add(new SolvedStepRecord
            {
                StepIdx = stepIdx,
                NativeIdx = act,
                IsPrompt = isPrompt,
                ChoiceIds = choiceIds,
                Kind = kind,
                SubjectCardId = sCid,
                SubjectName = sName,
                TargetCardId = tCid,
                TargetName = tName,
                Desc = desc,
                PpBefore = ppBefore,
                PpAfter = ppAfter,
                HandBefore = handBefore,
                BoardBefore = boardBefore,
                OppHpBefore = hpBefore,
                OppHpAfter = hpAfter,
                UsedDraw = draws > 0,
                DrawsInStep = draws,
            });
            return true;
        }

        private int RunVerifiedBoardFaceFallback(V9MatchWorld rootWorld, int actor, int detSeed)
        {
            try
            {
                var clone = rootWorld.CloneForWithinTurnSearch(actor, detSeed);
                int opp = 1 - actor;
                var foeLeader = clone.State.Players[opp].Leader;
                if (foeLeader == null) return 0;
                foeLeader.MaxLife = Math.Max(foeLeader.MaxLife, 40);
                foeLeader.Life = 40;
                int startTurn = clone.State.PlayerTurnNumber(actor);
                int totalDealt = 0;

                for (int step = 0; step < 12; step++)
                {
                    if (clone.Stopped) break;
                    if (clone.State.ActivePlayer != actor || clone.State.PlayerTurnNumber(actor) != startTurn) break;
                    if (!clone.PrepareDecision(emitLegacyOpponentRows: false, incrementalAr: false)) break;
                    if (clone.CurrentActor != actor || clone.CurrentPrompt != null) break;
                    var legal = clone.CurrentLegal;
                    if (legal == null) break;
                    int faceIdx = -1, bestAtk = -1;
                    for (int i = 0; i < legal.Count; i++)
                    {
                        var a = legal[i];
                        if (a.Kind == PlayerActionKind.Attack &&
                            (a.Target == null || a.Target.Zone == ZoneRef.Leader))
                        {
                            int atk = a.Subject?.Attack ?? 0;
                            if (atk > bestAtk) { bestAtk = atk; faceIdx = i; }
                        }
                    }
                    if (faceIdx < 0) break;
                    int hpBefore = clone.State.Players[opp].Leader?.Life ?? 0;
                    if (!clone.Apply(faceIdx, replay: false)) break;
                    int hpAfter = clone.State.Players[opp].Leader?.Life ?? 0;
                    if (hpBefore > hpAfter) totalDealt += hpBefore - hpAfter;
                }
                return totalDealt;
            }
            catch
            {
                return 0;
            }
        }
    }
}
