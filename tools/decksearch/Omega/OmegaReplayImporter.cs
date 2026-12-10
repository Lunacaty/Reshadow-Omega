using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.Omega;

/// <summary>
/// 将游戏客户端保存的标准 .replay.json 对局文件（例如人类高手手打的虫妖示范局）
/// 确定性重放并转换为标准 OTRAJ008 训练轨迹文件，供 train_omega.py 直接作为示范种籽使用。
/// </summary>
internal static class OmegaReplayImporter
{
    public static int ImportDirectory(string gameRoot, string replayDir, string outOtrajPath, bool winnerOnly = true)
    {
        if (!Directory.Exists(replayDir))
            throw new DirectoryNotFoundException("找不到回放目录：" + replayDir);

        var settings = OmegaTrainingPipeline.CreateStandardSubsetSettings(gameRoot);
        var pool = settings.LoadPool(gameRoot);
        var encoder = new OmegaEncoder(pool);

        var files = Directory.GetFiles(replayDir, "*.replay.json", SearchOption.AllDirectories)
            .OrderBy(f => f, StringComparer.OrdinalIgnoreCase)
            .ToArray();

        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outOtrajPath))!);
        using var fs = File.Create(outOtrajPath);
        using var bw = new BinaryWriter(fs);

        int importedGames = 0;
        int importedSteps = 0;

        foreach (var path in files)
        {
            BattleReplayFile replay;
            try { replay = BattleReplayFile.Load(path); }
            catch { continue; }
            if (replay.Winner is not (0 or 1)) continue;

            var steps = ReplayToSteps(pool, encoder, replay, winnerOnly);
            if (steps.Count == 0) continue;

            TrajectorySerializer.AppendMatchSteps(
                bw, steps, replay.Winner, encoder.NumCards,
                episodeId: importedGames + 1);
            importedGames++;
            importedSteps += steps.Count;
        }

        Console.WriteLine($"[ImportReplays] 已导入 {importedGames}/{files.Length} 局回放，共 {importedSteps} 个训练步 -> {outOtrajPath}");
        return importedSteps > 0 ? 0 : 1;
    }

    private static List<TrajectoryStepRecord> ReplayToSteps(
        CardPoolRuntime pool, OmegaEncoder encoder, BattleReplayFile replay, bool winnerOnly)
    {
        var deck0 = replay.Deck0.ToConstructed();
        var deck1 = replay.Deck1.ToConstructed();
        var state = pool.CreateBattleState(replay.Seed);
        var runner = new MatchRunner(state, state.Schema) { AutoChoicePolicy = null };
        runner.StartWithConstructedDecks(pool, replay.FirstPlayer, deck0, deck1);

        var tracker0 = new PublicHandTracker(0);
        var tracker1 = new PublicHandTracker(1);
        tracker0.RecordPreMulliganHand(state);
        tracker1.RecordPreMulliganHand(state);

        var records = new List<TrajectoryStepRecord>(64);

        foreach (var step in replay.Steps)
        {
            if (step.Kind == "mulligan")
            {
                var hand = state.Players[step.Player].Hand;
                var idSet = new HashSet<int>(step.Values ?? Array.Empty<int>());
                var ret = hand.Where(e => idSet.Contains(e.EntityId)).ToList();
                if (ret.Count > 0) runner.Mulligan(step.Player, ret);
                continue;
            }
            if (step.Kind == "confirm-mulligan")
            {
                if (runner.Phase == MatchPhase.Mulligan)
                {
                    runner.ConfirmMulligan();
                    tracker0.RecordPostMulliganHand(state);
                    tracker1.RecordPostMulliganHand(state);
                }
                continue;
            }
            if (step.Kind == "choice")
            {
                if (runner.PendingChoice != null)
                    runner.SubmitChoice(runner.PendingChoice.ChoiceId, step.Values ?? Array.Empty<int>());
                continue;
            }
            if (step.Kind == "action")
            {
                if (runner.Phase == MatchPhase.Mulligan)
                {
                    runner.ConfirmMulligan();
                    tracker0.RecordPostMulliganHand(state);
                    tracker1.RecordPostMulliganHand(state);
                }
                if (runner.Phase != MatchPhase.Playing) break;

                int active = state.ActivePlayer;
                var tracker = active == 0 ? tracker0 : tracker1;
                tracker.Sync(state);

                var allLegal = runner.GetLegalActions();
                if (allLegal.Count == 0) continue;

                var smart = Arena.SmartLegalActions(runner, capForFixedPolicy: false);
                var poolActions = smart.Count > 0 ? smart : allLegal;

                int matchedIdx = FindMatchingActionIndex(poolActions, step);
                PlayerAction chosen = matchedIdx >= 0
                    ? poolActions[matchedIdx]
                    : (FindMatchingActionIndex(allLegal, step) is >= 0 and int ai ? allLegal[ai] : allLegal[0]);

                if (matchedIdx >= 0 && (!winnerOnly || active == replay.Winner))
                {
                    var pag = encoder.EncodeMainPhasePaginated(runner, poolActions, active, tracker, includeCanonicalKeys: false);
                    if (pag.Pages.Length > 0)
                    {
                        var merged = OmegaActionAudit.MergeActionPages(pag.Pages);
                        int actCount = poolActions.Count;
                        var pol = new float[actCount];
                        if (actCount == 1) pol[0] = 1f;
                        else
                        {
                            float off = 0.04f / (actCount - 1);
                            for (int k = 0; k < actCount; k++) pol[k] = k == matchedIdx ? 0.96f : off;
                        }
                        var (hidBag, hidSlots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, active, encoder, merged);
                        records.Add(new TrajectoryStepRecord(
                            active,
                            state.TurnNumber,
                            Math.Clamp(state.Players[active].Leader.Life / 20f, 0f, 1.5f),
                            Math.Clamp(state.Players[1 - active].Leader.Life / 20f, 0f, 1.5f),
                            0,
                            merged,
                            pol,
                            hidBag,
                            hidSlots,
                            Source: LabelSource.Teacher));
                    }
                }

                runner.Execute(chosen);
            }
        }
        return records;
    }

    private static int FindMatchingActionIndex(IReadOnlyList<PlayerAction> legal, BattleReplayStep step)
    {
        for (int i = 0; i < legal.Count; i++)
        {
            var act = legal[i];
            if (!string.Equals(act.Kind.ToString(), step.ActionKind, StringComparison.OrdinalIgnoreCase)) continue;
            if ((act.Subject?.EntityId ?? -1) != step.SubjectEntityId) continue;
            if ((act.Target?.EntityId ?? -1) != step.TargetEntityId) continue;
            if (step.MaterialEntityIds != null)
            {
                if (act.Materials == null || act.Materials.Count != step.MaterialEntityIds.Length) continue;
                bool same = true;
                for (int k = 0; k < step.MaterialEntityIds.Length; k++)
                    if (act.Materials[k].EntityId != step.MaterialEntityIds[k]) { same = false; break; }
                if (!same) continue;
            }
            return i;
        }
        return -1;
    }
}
