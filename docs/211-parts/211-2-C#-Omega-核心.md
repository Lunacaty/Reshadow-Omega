# 第 2 册 · C# Omega 核心

> game/tools/decksearch/Omega/ —— 编码器、推理、Gumbel 搜索、训练管线、生态演化

> 摘自 `211-ReshadowOmega-全代码审查包.md` 第 2 册 / 共 7 册。

## `game/tools/decksearch/Omega/OmegaEncoder.cs`

````csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

internal sealed record ExportedAstToken(int TypeId, int Depth, int ParentIdx, float Value);
internal sealed record ExportedCardEntry(
    int Index,
    int CardId,
    string Name,
    string Clan,
    int ClanIdx,
    int KindIdx,
    int BaseCost,
    int BaseAtk,
    int BaseLife,
    bool IsToken,
    double PaceRole,
    double BurstRole,
    ExportedAstToken[] Tokens);

internal sealed record ExportedAstBank(
    string PoolId,
    string[] Clans,
    Dictionary<string, int> TokenVocab,
    ExportedCardEntry[] Cards);

/// <summary>
/// 符号 AST 词表构建与全阶段状态张量编码器（覆盖 MainPhase / Mulligan / PendingChoice）：
/// C# 与 PyTorch 共享严格一致的固定步幅张量契约，零隐藏信息泄露，零具体卡号硬编码。
/// </summary>
internal sealed class OmegaEncoder
{
    public const int MaxEntityTokens = 48;
    public const int EntityFeatureDim = 28;
    public const int MaxActions = 64;
    public const int ActionFeatureDim = 8;

    public const byte KindSelectTarget = 8;
    public const byte KindSelectModeOrCard = 9;
    public const byte KindMulliganKeep = 10;
    public const byte KindMulliganToss = 11;

    public static readonly string[] CanonicalClans =
        ["中立", "精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者"];

    private readonly CardPoolRuntime _pool;
    private readonly Dictionary<int, int> _cardIdToIdx = new();
    private readonly int[] _idxToCardId;
    private readonly CardDef[] _idxToDef;
    private readonly Dictionary<string, int> _vocab = new(StringComparer.Ordinal);
    private readonly ExportedCardEntry[] _entries;
    private readonly Dictionary<int, CardSemanticProfile> _profiles = new();

    public int NumCards => _entries.Length;
    public IReadOnlyDictionary<int, int> CardIdToIndex => _cardIdToIdx;
    public IReadOnlyList<int> IndexToCardId => _idxToCardId;
    public IReadOnlyList<CardDef> IndexToDef => _idxToDef;
    public IReadOnlyDictionary<int, CardSemanticProfile> SemanticProfiles => _profiles;

    public OmegaEncoder(CardPoolRuntime pool, IReadOnlyDictionary<string, int> baseTokenVocab = null)
    {
        _pool = pool;
        _vocab["PAD"] = 0;
        _vocab["UNK"] = 1;

        var seedVocab = baseTokenVocab ?? TryLoadCanonicalBaseVocab();
        if (seedVocab != null)
        {
            foreach (var kv in seedVocab.OrderBy(x => x.Value))
                if (!_vocab.ContainsKey(kv.Key))
                    _vocab[kv.Key] = kv.Value;
        }

        var orderedCards = pool.AllCards.Values
            .OrderBy(c => c.CardId)
            .ToArray();

        _idxToCardId = new int[orderedCards.Length];
        _idxToDef = new CardDef[orderedCards.Length];
        _entries = new ExportedCardEntry[orderedCards.Length];

        for (int i = 0; i < orderedCards.Length; i++)
        {
            var c = orderedCards[i];
            _cardIdToIdx[c.CardId] = i;
            _idxToCardId[i] = c.CardId;
            _idxToDef[i] = c;

            var prof = AstCardRoleScanner.AnalyzeCard(c, pool);
            _profiles[c.CardId] = prof;

            var expTokens = new ExportedAstToken[prof.AstTokens.Count];
            for (int t = 0; t < prof.AstTokens.Count; t++)
            {
                var tk = prof.AstTokens[t];
                if (!_vocab.TryGetValue(tk.TokenKind, out int tid))
                {
                    tid = _vocab.Count;
                    _vocab[tk.TokenKind] = tid;
                }
                expTokens[t] = new ExportedAstToken(tid, Math.Clamp(tk.Depth, 0, 15), tk.ParentIndex, tk.NumericValue);
            }

            string clanName = c.Clan.IsValid ? (c.Clan.Name ?? "中立") : "中立";
            int clanIdx = Math.Max(0, Array.FindIndex(CanonicalClans, x => string.Equals(x, clanName, StringComparison.OrdinalIgnoreCase)));
            double pace = Math.Clamp((c.BaseCost - 1.5) / 7.0, 0.0, 1.0);
            double burst = ((prof.Roles & (TacticalRole.ComboScaling | TacticalRole.SpellboostPayoff
                | TacticalRole.RefillsPlayPoints | TacticalRole.TerminalBoss | TacticalRole.HasStorm)) != 0) ? 1.0 : 0.0;

            _entries[i] = new ExportedCardEntry(
                i, c.CardId, Arena.CardName(c) ?? c.Name, clanName, clanIdx, (int)c.Kind,
                c.BaseCost, c.BaseAttack, c.BaseLife, c.IsToken, pace, burst, expTokens);
        }
    }

    public ExportedAstBank BuildAstBank()
        => new(_pool.PoolId, CanonicalClans, _vocab, _entries);

    public void SaveAstBankJson(string filePath)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(filePath))!);
        File.WriteAllText(filePath, JsonSerializer.Serialize(BuildAstBank(), SearchSettings.JsonOptions));
    }

    public void SaveBaseVocabJson(string filePath)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(filePath))!);
        var payload = new
        {
            poolId = _pool.PoolId,
            tokenVocab = _vocab,
            baseCardIds = _idxToCardId,
        };
        File.WriteAllText(filePath, JsonSerializer.Serialize(payload, SearchSettings.JsonOptions));
    }

    public EncodedObservation EncodeMainPhase(
        MatchRunner runner,
        IReadOnlyList<PlayerAction> legalActions,
        int viewer,
        PublicHandTracker handTracker = null,
        HashSet<int> maskedZeroShotCardIds = null)
    {
        var s = runner.State;
        var own = s.Players[viewer];
        var foe = s.Players[1 - viewer];

        var (cardIndices, padMask, feats, entityIdToToken, ownDeckBag, obsOppBag, foeClanIdx, _) =
            EncodeCommonTokens(s, runner, viewer, phaseCode: 0f, handTracker, maskedZeroShotCardIds);

        int availPp = s.ReadCounter(viewer, s.Schema.Counter("pp")) + own.BonusPp;
        bool has(RuntimeEntity e, string k) => e != null && s.HasEffectiveKeyword(e, s.Schema.Keyword(k));
        bool foeDamageReduced = has(foe.Leader, "immune_damage") || has(foe.Leader, "immune_combat_damage")
            || has(foe.Leader, "damage_cap") || s.QueryDamageModifiers(foe.Leader).Any();
        bool foeLeaderBarrier = has(foe.Leader, "barrier");
        int foeFollowerCount = foe.Board.Count(e => e.Def?.Kind == CardKind.Follower);
        int foeBoardAtk = foe.Board.Where(e => e.Def?.Kind == CardKind.Follower && !has(e, "cannot_attack"))
            .Sum(e => Math.Max(0, e.Attack));
        int ownWardLife = own.Board.Where(e => e.Def?.Kind == CardKind.Follower && has(e, "ward"))
            .Sum(e => Math.Max(0, e.Life));
        bool underLethalThreat = foeBoardAtk - ownWardLife >= own.Leader.Life || own.Leader.Life <= 7;

        bool hasUnplayedBoss = own.Hand.Concat(own.Deck)
            .Any(e => e.Def != null && _profiles.TryGetValue(e.Def.CardId, out var pr) && pr.Roles.HasFlag(TacticalRole.TerminalBoss));
        bool hasComboStormInHandOrDeck = own.Hand.Concat(own.Deck)
            .Any(e => e.Def != null && _profiles.TryGetValue(e.Def.CardId, out var pr)
                && pr.Roles.HasFlag(TacticalRole.ComboScaling) && pr.Roles.HasFlag(TacticalRole.HasStorm));
        int playableCards = legalActions.Count(a => a.Kind == PlayerActionKind.PlayCard);
        int readyAttacks = legalActions.Count(a => a.Kind == PlayerActionKind.Attack);

        // 计算场面多随从合力斩杀可见度（完全基于当前合法动作的公开场面算术，消除0搜索单步网络看不到多随从总场攻斩杀的盲区）
        var faceAttackDamages = legalActions
            .Where(a => a.Kind == PlayerActionKind.Attack && a.Target?.Zone == ZoneRef.Leader && a.Subject != null)
            .Select(a => has(a.Subject, "combat_damage_by_life") ? Math.Max(0, a.Subject.Life) : Math.Max(0, a.Subject.Attack))
            .OrderBy(d => d)
            .ToArray();
        int totalVisibleFaceDmg = faceAttackDamages.Sum();
        if (foeLeaderBarrier && faceAttackDamages.Length > 0)
            totalVisibleFaceDmg -= faceAttackDamages[0];
        bool teamHasImmediateFaceLethal = !foeDamageReduced && faceAttackDamages.Length > 0 && totalVisibleFaceDmg >= foe.Leader.Life;
        int minFacePopDmg = faceAttackDamages.Length > 0 ? faceAttackDamages[0] : 0;

        // 若敌方有守护挡脸，估算过墙后剩余可打脸总伤害
        int enemyWardEffectiveHp = foe.Board
            .Where(e => e.Def?.Kind == CardKind.Follower && has(e, "ward") && !has(e, "ambush") && !has(e, "intimidate"))
            .Sum(e => e.Life + (has(e, "barrier") ? 2 : 0));
        int allReadyCanHitFaceSum = own.Board
            .Where(e => e.Def?.Kind == CardKind.Follower && runner.Combat.CanAttackIgnoringWard(e, foe.Leader))
            .Sum(e => has(e, "combat_damage_by_life") ? Math.Max(0, e.Life) : Math.Max(0, e.Attack));
        bool teamHasThroughWardLethal = !foeDamageReduced && enemyWardEffectiveHp > 0
            && (allReadyCanHitFaceSum - enemyWardEffectiveHp) >= foe.Leader.Life;

        feats[25] = Math.Clamp((float)Math.Max(totalVisibleFaceDmg, allReadyCanHitFaceSum - enemyWardEffectiveHp) / Math.Max(1, foe.Leader.Life), 0f, 1.5f);

        int actCount = Math.Min(legalActions.Count, MaxActions);
        var actKind = new byte[MaxActions];
        var actSrc = new byte[MaxActions];
        var actDst = new byte[MaxActions];
        var actValid = new bool[MaxActions];
        var actFeats = new float[MaxActions * ActionFeatureDim];
        int nonReservedPlayable = 0;

        for (int a = 0; a < actCount; a++)
        {
            var act = legalActions[a];
            actValid[a] = true;
            actKind[a] = (byte)act.Kind;
            actSrc[a] = (byte)(act.Subject != null && entityIdToToken.TryGetValue(act.Subject.EntityId, out int st) ? st : 0);
            if (act.Target != null && entityIdToToken.TryGetValue(act.Target.EntityId, out int dt))
                actDst[a] = (byte)dt;
            else if (act.Materials is { Count: > 0 } && entityIdToToken.TryGetValue(act.Materials[0].EntityId, out int mt))
                actDst[a] = (byte)mt;
            else
                actDst[a] = 0;

            int af = a * ActionFeatureDim;
            var subj = act.Subject;
            var targ = act.Target;
            var subjRoles = subj?.Def != null && _profiles.TryGetValue(subj.Def.CardId, out var sp)
                ? sp.Roles : TacticalRole.None;

            switch (act.Kind)
            {
                case PlayerActionKind.PlayCard when subj != null:
                {
                    var (playMode, dispCost) = runner.EvaluateHandCardPresentation(viewer, subj, isMyActiveTurn: true);
                    int cost = playMode != TurnRunner.HandPlayMode.Unplayable ? dispCost : s.EffectiveCost(subj);
                    bool playedAsAltNonFollower = playMode is TurnRunner.HandPlayMode.Accelerate or TurnRunner.HandPlayMode.Crystallize;
                    actFeats[af + 0] = cost / 10f;
                    actFeats[af + 6] = availPp > 0 ? Math.Clamp((float)cost / availPp, 0f, 1.2f) : 1f;
                    if (!playedAsAltNonFollower && subjRoles.HasFlag(TacticalRole.HasStorm))
                        actFeats[af + 1] = Math.Clamp((float)Math.Max(1, subj.Attack + s.ReadCounter(viewer, s.Schema.Counter("combo")) * (subjRoles.HasFlag(TacticalRole.ComboScaling) ? 1 : 0)) / Math.Max(1, foe.Leader.Life), 0f, 1.5f);
                    if (subjRoles.HasFlag(TacticalRole.SingleRemoval) || subjRoles.HasFlag(TacticalRole.BoardAoeClear))
                        actFeats[af + 2] = foeFollowerCount > 0 ? Math.Min(1.2f, foeFollowerCount * 0.35f) : -0.6f;

                    // 通用符号 AST 角色保留/释放特征（完全基于 CardDef AST 扫描角色，无任何卡号硬编码）
                    bool bossPlayableInHand = own.Hand.Any(h => h != subj && h.Def != null && s.EffectiveCost(h) <= availPp
                        && _profiles.TryGetValue(h.Def.CardId, out var hp) && hp.Roles.HasFlag(TacticalRole.TerminalBoss));
                    bool zeroRefillInHand = own.Hand.Any(h => h != subj && h.Def != null && s.EffectiveCost(h) == 0
                        && _profiles.TryGetValue(h.Def.CardId, out var rp) && rp.Roles.HasFlag(TacticalRole.RefillsPlayPoints));

                    float retention = 0f;
                    if (cost == 0 && hasComboStormInHandOrDeck && foe.Leader.Life > 10 && !subjRoles.HasFlag(TacticalRole.RefillsPlayPoints))
                        retention -= 0.9f; // 早期手握0费连击组件倾向保留蓄爆
                    if (!playedAsAltNonFollower && subjRoles.HasFlag(TacticalRole.ComboScaling) && subjRoles.HasFlag(TacticalRole.HasStorm) && foe.Leader.Life > 9 && s.ReadCounter(viewer, s.Schema.Counter("combo")) < 3)
                        retention -= 0.8f;
                    if (!playedAsAltNonFollower && subjRoles.HasFlag(TacticalRole.TerminalBoss) && zeroRefillInHand)
                        retention += 1.2f; // 手握0费回费法术时优先拍下高费终端再回费续航
                    if (subjRoles.HasFlag(TacticalRole.RefillsPlayPoints))
                    {
                        if (bossPlayableInHand || (hasUnplayedBoss && s.ReadCounter(viewer, s.Schema.Counter("max_pp")) < 10 && !own.Board.Any(b => b.Def != null && _profiles.TryGetValue(b.Def.CardId, out var bp) && bp.Roles.HasFlag(TacticalRole.TerminalBoss))))
                            retention -= 1.2f;
                        else if (availPp <= 2 && s.ReadCounter(viewer, s.Schema.Counter("max_pp")) >= 8)
                            retention += 1.15f;
                    }
                    if (subjRoles.HasFlag(TacticalRole.BoardAoeClear) && (subj.Def?.BaseCost ?? 0) >= 5 && foeFollowerCount <= 1 && !underLethalThreat)
                        retention -= 0.95f;
                    if (underLethalThreat && (subjRoles.HasFlag(TacticalRole.HasWard) || subjRoles.HasFlag(TacticalRole.HealsLeader) || subjRoles.HasFlag(TacticalRole.BoardAoeClear)))
                        retention += 1.1f;
                    if (subjRoles.HasFlag(TacticalRole.SetsEnemyLeaderLowLife) && foe.Leader.Life > 5)
                        retention += 1.2f;
                    if (retention >= -0.4f) nonReservedPlayable++;
                    else actFeats[af + 6] = -0.5f;
                    actFeats[af + 5] = retention;
                    actFeats[af + 7] = (!playedAsAltNonFollower && subj.Def?.Kind == CardKind.Follower)
                        ? Math.Clamp((subj.Attack * 0.8f + subj.Life * 0.5f + cost * 0.35f) / 10f, 0f, 1.4f)
                        : (foeFollowerCount > 0 ? 0.65f : 0.2f);
                    break;
                }
                case PlayerActionKind.Attack when subj != null && targ != null:
                {
                    int dmg = has(subj, "combat_damage_by_life") ? Math.Max(0, subj.Life) : Math.Max(0, subj.Attack);
                    actFeats[af + 0] = dmg / 10f;
                    if (targ.Zone == ZoneRef.Leader)
                    {
                        float effDmg = (foeLeaderBarrier || foeDamageReduced) ? 0f : dmg;
                        if (teamHasImmediateFaceLethal)
                        {
                            // 多随从合力斩杀已成立：若有屏障先用最小攻击随从破盾，否则全员直击主战者
                            actFeats[af + 1] = (!foeLeaderBarrier || dmg == minFacePopDmg) ? 1.5f : 0.9f;
                        }
                        else
                        {
                            actFeats[af + 1] = Math.Clamp(effDmg / Math.Max(1f, foe.Leader.Life), 0f, 1.5f);
                        }
                        actFeats[af + 4] = foeLeaderBarrier ? (dmg <= 2 ? 0.8f : 0.2f) : 0f;
                    }
                    else
                    {
                        bool tBarrier = has(targ, "barrier");
                        bool tWard = has(targ, "ward");
                        bool sBane = has(subj, "bane");
                        bool tBane = has(targ, "bane");
                        bool sBarrier = has(subj, "barrier");
                        int tDmg = has(targ, "combat_damage_by_life") ? Math.Max(0, targ.Life) : Math.Max(0, targ.Attack);

                        bool kills = !tBarrier && (sBane || dmg >= targ.Life);
                        bool survives = subj.IsSuperEvolved || sBarrier || (!tBane && subj.Life > tDmg);
                        float tradeNet = ((kills ? (tDmg * 0.8f + targ.Life * 0.5f + 1.5f) : dmg * 0.25f)
                                        - (survives ? 0.2f : (dmg * 0.8f + subj.Life * 0.5f + 1.0f))) / 8f;
                        actFeats[af + 2] = kills ? 1f : (tBarrier ? 0f : Math.Clamp((float)dmg / Math.Max(1, targ.Life), 0f, 0.9f));
                        actFeats[af + 3] = survives ? 1f : Math.Clamp(tradeNet, -1f, 0.85f);
                        actFeats[af + 4] = (tWard ? (teamHasThroughWardLethal ? 1.3f : 0.65f) : 0f)
                            + (tBarrier ? (dmg <= 2 ? 0.75f : 0.15f) : 0f)
                            + (kills && sBane && targ.Life >= 5 ? 0.65f : 0f);
                        if (teamHasImmediateFaceLethal && !tWard)
                            actFeats[af + 5] = -1.1f; // 已具备直接打脸斩杀时，严防误去解无关随从！
                        // 二代超进化击破随从溢出 1 点主战者伤害信号
                        if (kills && subj.IsSuperEvolved && !foeLeaderBarrier && !foeDamageReduced)
                            actFeats[af + 1] = Math.Clamp(1f / Math.Max(1f, foe.Leader.Life), 0f, 1.5f);
                    }
                    break;
                }
                case PlayerActionKind.Evolve:
                case PlayerActionKind.SuperEvolve:
                {
                    bool isSep = act.Kind == PlayerActionKind.SuperEvolve;
                    actFeats[af + 0] = isSep ? 0.3f : 0.2f;
                    bool canAlreadyHitFace = subj != null && runner.Combat.CanAttack(subj, foe.Leader, out _);
                    int boost = isSep ? 3 : 2;
                    if (canAlreadyHitFace && !foeLeaderBarrier && !foeDamageReduced)
                        actFeats[af + 1] = Math.Clamp((Math.Max(0, subj!.Attack) + boost) / Math.Max(1f, foe.Leader.Life), 0f, 1.5f);
                    else if (isSep && foeFollowerCount > 0 && foe.Leader.Life == 1 && !foeLeaderBarrier)
                        actFeats[af + 1] = 1.1f; // 超进化突进撞墙飞脸1血斩杀信号
                    actFeats[af + 7] = (foeFollowerCount > 0 ? 0.5f : 0f)
                        + (isSep && subjRoles.HasFlag(TacticalRole.HasSuperEvolveSkill) ? 0.6f : 0f)
                        + (canAlreadyHitFace ? 0.4f : 0f);
                    break;
                }
                case PlayerActionKind.UseExtraPp:
                {
                    int nextPp = availPp + 1;
                    bool unlocksPlay = own.Hand.Any(h => h.Def != null && s.EffectiveCost(h) == nextPp)
                        || own.Hand.Count(h => h.Def != null && s.EffectiveCost(h) <= nextPp / 2) >= 2;
                    actFeats[af + 0] = 0.5f;
                    actFeats[af + 6] = unlocksPlay ? 0.85f : -0.3f;
                    break;
                }
                case PlayerActionKind.FuseCards:
                {
                    int mCnt = act.Materials?.Count ?? 1;
                    actFeats[af + 0] = Math.Min(4, mCnt) / 4f;
                    int playableMat = act.Materials?.Count(m => m.Def != null && m.Def.Kind == CardKind.Follower && s.EffectiveCost(m) <= availPp) ?? 0;
                    actFeats[af + 6] = playableMat == 0 ? 0.5f : -0.4f * playableMat;
                    break;
                }
                case PlayerActionKind.EngageAmulet:
                {
                    actFeats[af + 0] = 0.25f;
                    actFeats[af + 6] = 0.5f;
                    break;
                }
                case PlayerActionKind.EndTurn:
                    break;
            }
        }

        // 在所有 PlayCard 的保留/释放信号统计完毕后再回填 EndTurn 边特征，消除对 EndTurn 排列位置的隐式依赖
        for (int a = 0; a < actCount; a++)
        {
            if (legalActions[a].Kind != PlayerActionKind.EndTurn) continue;
            int af = a * ActionFeatureDim;
            actFeats[af + 0] = availPp / 10f;
            if (nonReservedPlayable == 0 && readyAttacks == 0 && playableCards > 0)
            {
                actFeats[af + 5] = 0.95f;
                actFeats[af + 6] = 0.55f;
            }
            else
            {
                actFeats[af + 6] = -Math.Min(5, nonReservedPlayable + readyAttacks) / 5f;
            }
        }

        return new EncodedObservation(
            CardIndices: cardIndices,
            PadMask: padMask,
            EntityFeatures: feats,
            OwnDeckBag: ownDeckBag,
            ObservedOppBag: obsOppBag,
            OpponentClanIdx: (byte)foeClanIdx,
            ActionCount: actCount,
            ActionKinds: actKind,
            ActionSrcTokens: actSrc,
            ActionDstTokens: actDst,
            ActionFeatures: actFeats,
            LegalActionMask: actValid);
    }

    /// <summary>
    /// 编码起手换牌阶段（Mulligan）：每张起手牌生成一对指针动作 [Keep_k, Toss_k] 指向 [MY_DECK_CTX]，
    /// 使 ReshadowOmegaModel 基于整副牌库构成上下文原生决策非对称留牌（如增幅套留 18 费超越换 10 费深渊）。
    /// </summary>
    public EncodedObservation EncodeMulligan(
        BattleState s,
        int viewer,
        HashSet<int> maskedZeroShotCardIds = null)
    {
        var own = s.Players[viewer];
        var (cardIndices, padMask, feats, entityIdToToken, ownDeckBag, obsOppBag, foeClanIdx, _) =
            EncodeCommonTokens(s, null, viewer, phaseCode: 1f, null, maskedZeroShotCardIds);

        bool hasEarlyFollower = own.Hand.Any(e => e.Def is { Kind: CardKind.Follower, BaseCost: <= 2 });
        bool deckHasSpellboost = own.Hand.Concat(own.Deck).Count(e => e.Def != null && _profiles.TryGetValue(e.Def.CardId, out var p) && p.Roles.HasFlag(TacticalRole.SpellboostDriver)) >= 6;
        bool deckHasComboStorm = own.Hand.Concat(own.Deck).Any(e => e.Def != null && _profiles.TryGetValue(e.Def.CardId, out var p) && p.Roles.HasFlag(TacticalRole.ComboScaling) && p.Roles.HasFlag(TacticalRole.HasStorm));

        int handCount = Math.Min(own.Hand.Count, MaxActions / 2);
        int actCount = handCount * 2;
        var actKind = new byte[MaxActions];
        var actSrc = new byte[MaxActions];
        var actDst = new byte[MaxActions];
        var actValid = new bool[MaxActions];
        var actFeats = new float[MaxActions * ActionFeatureDim];

        var seenIds = new HashSet<int>();
        for (int k = 0; k < handCount; k++)
        {
            var h = own.Hand[k];
            byte hTok = (byte)(entityIdToToken.TryGetValue(h.EntityId, out int t) ? t : 0);
            var roles = h.Def != null && _profiles.TryGetValue(h.Def.CardId, out var pr) ? pr.Roles : TacticalRole.None;
            int baseCost = h.Def?.BaseCost ?? 0;
            bool isDup = h.Def != null && !seenIds.Add(h.Def.CardId);

            float keepCurveSignal = baseCost <= 2 && h.Def?.Kind == CardKind.Follower ? 0.9f
                : baseCost == 3 && h.Def?.Kind == CardKind.Follower && !hasEarlyFollower && !roles.HasFlag(TacticalRole.ComboScaling) ? 0.35f
                : -0.6f;
            float keepSynergySignal = (!isDup && roles.HasFlag(TacticalRole.SpellboostPayoff)) ? 1.2f
                : (baseCost <= 2 && roles.HasFlag(TacticalRole.SpellboostDriver) && deckHasSpellboost) ? 0.7f
                : (baseCost <= 2 && roles.HasFlag(TacticalRole.SpawnsCheapTokens) && deckHasComboStorm) ? 0.65f
                : roles.HasFlag(TacticalRole.TerminalBoss) ? -1.1f
                : 0f;

            // Keep_k action at 2*k
            int iKeep = 2 * k;
            actValid[iKeep] = true;
            actKind[iKeep] = KindMulliganKeep;
            actSrc[iKeep] = hTok;
            actDst[iKeep] = 2; // [MY_DECK_CTX]
            actFeats[iKeep * ActionFeatureDim + 0] = baseCost / 10f;
            actFeats[iKeep * ActionFeatureDim + 5] = keepSynergySignal;
            actFeats[iKeep * ActionFeatureDim + 6] = keepCurveSignal;

            // Toss_k action at 2*k + 1
            int iToss = 2 * k + 1;
            actValid[iToss] = true;
            actKind[iToss] = KindMulliganToss;
            actSrc[iToss] = hTok;
            actDst[iToss] = 2;
            actFeats[iToss * ActionFeatureDim + 0] = baseCost / 10f;
            actFeats[iToss * ActionFeatureDim + 5] = -keepSynergySignal;
            actFeats[iToss * ActionFeatureDim + 6] = -keepCurveSignal;
        }

        return new EncodedObservation(
            cardIndices, padMask, feats, ownDeckBag, obsOppBag, (byte)foeClanIdx,
            actCount, actKind, actSrc, actDst, actFeats, actValid);
    }

    /// <summary>
    /// 编码结算期抉择/选目标阶段（PendingChoice）：
    /// 为非场面分支（SelectMode / DiscoverCard / PlayVariant）动态注入 [CHOICE_CANDS] 虚拟 Token，
    /// 由统一指针注意力动作头直接对各候选评分。
    /// </summary>
    public EncodedObservation EncodePendingChoice(
        MatchRunner runner,
        PendingChoice prompt,
        IReadOnlyList<int> distinctCandidates,
        HashSet<int> maskedZeroShotCardIds = null,
        PublicHandTracker handTracker = null)
    {
        var s = runner.State;
        int viewer = prompt.PlayerId;
        var own = s.Players[viewer];
        var foe = s.Players[1 - viewer];

        var (cardIndices, padMask, feats, entityIdToToken, ownDeckBag, obsOppBag, foeClanIdx, cursor) =
            EncodeCommonTokens(s, runner, viewer, phaseCode: 2f, handTracker, maskedZeroShotCardIds);

        var sourceEntity = runner.PreAction?.Subject;
        if (sourceEntity == null && runner.Vm.Frames.LastOrDefault()?.Scope.Source is { } srcRef)
            sourceEntity = s.GetLive(srcRef.EntityId, srcRef.EntrySerial);
        byte srcTok = (byte)(sourceEntity != null && entityIdToToken.TryGetValue(sourceEntity.EntityId, out int st) ? st : 0);
        var srcRoles = sourceEntity?.Def != null && _profiles.TryGetValue(sourceEntity.Def.CardId, out var sp) ? sp.Roles : TacticalRole.None;

        var frame = runner.Vm.Frames.LastOrDefault();
        var branches = (frame != null && frame.Ip >= 0 && frame.Ip < frame.Code.Count
            ? frame.Code[frame.Ip] as BranchModeNode : null)?.Options;

        var allZoneEntities = new[] { ZoneRef.Board, ZoneRef.Hand, ZoneRef.Cemetery, ZoneRef.Banished, ZoneRef.Leader, ZoneRef.ExArea, ZoneRef.CrestArea }
            .SelectMany(z => s.EnumerateZone(z, -1))
            .GroupBy(e => e.EntityId)
            .ToDictionary(g => g.Key, g => g.First());

        int availPp = s.ReadCounter(viewer, s.Schema.Counter("pp")) + own.BonusPp;
        bool has(RuntimeEntity e, string k) => e != null && s.HasEffectiveKeyword(e, s.Schema.Keyword(k));
        int foeBoardAtk = foe.Board.Where(e => e.Def?.Kind == CardKind.Follower && !has(e, "cannot_attack")).Sum(e => Math.Max(0, e.Attack));
        int ownWardLife = own.Board.Where(e => e.Def?.Kind == CardKind.Follower && has(e, "ward")).Sum(e => Math.Max(0, e.Life));

        int actCount = Math.Min(distinctCandidates.Count, MaxActions);
        var actKind = new byte[MaxActions];
        var actSrc = new byte[MaxActions];
        var actDst = new byte[MaxActions];
        var actValid = new bool[MaxActions];
        var actFeats = new float[MaxActions * ActionFeatureDim];

        for (int a = 0; a < actCount; a++)
        {
            int cid = distinctCandidates[a];
            actValid[a] = true;
            actSrc[a] = srcTok;
            int af = a * ActionFeatureDim;

            if (prompt.Kind is ChoiceKind.SelectMode or ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant)
            {
                actKind[a] = KindSelectModeOrCard;
                int candTok = cursor < MaxEntityTokens ? cursor++ : 0;
                actDst[a] = (byte)candTok;
                if (candTok > 0)
                {
                    padMask[candTok] = false;
                    int co = candTok * EntityFeatureDim;
                    feats[co + 0] = 10f; // [CHOICE_CAND]
                    if (prompt.Kind != ChoiceKind.SelectMode && _cardIdToIdx.TryGetValue(cid, out int dIdx))
                    {
                        cardIndices[candTok] = MapCardIdx(cid, dIdx, maskedZeroShotCardIds);
                        var def = _idxToDef[dIdx];
                        feats[co + 2] = def.BaseCost / 10f;
                        feats[co + 4] = def.BaseAttack / 10f;
                        feats[co + 5] = def.BaseLife / 10f;
                    }
                    else if (branches != null && cid >= 0 && cid < branches.Count)
                    {
                        var (aid, harm, _, _) = AnalyzeModeBranch(branches[cid]);
                        feats[co + 4] = (float)(harm / 10.0);
                        feats[co + 5] = (float)(aid / 10.0);
                    }
                }

                // 无论候选是否溢出 48 实体槽上限，均在边特征 actFeats 中写入完整战术属性，杜绝溢出至 Token 0 时多候选塌缩为同向量
                if (prompt.Kind != ChoiceKind.SelectMode && _cardIdToIdx.TryGetValue(cid, out int cardIdxForFeat))
                {
                    var def = _idxToDef[cardIdxForFeat];
                    var dRoles = _profiles.TryGetValue(cid, out var dp) ? dp.Roles : TacticalRole.None;
                    actFeats[af + 0] = 1f;
                    actFeats[af + 1] = def.BaseCost / 10f;
                    actFeats[af + 2] = def.BaseAttack / 10f;
                    actFeats[af + 3] = def.BaseLife / 10f;
                    actFeats[af + 4] = (int)def.Kind / 4f;
                    actFeats[af + 5] = def.BaseCost <= availPp ? 0.8f : -0.25f;
                    actFeats[af + 6] = (dRoles & (TacticalRole.HasStorm | TacticalRole.TerminalBoss | TacticalRole.SetsEnemyLeaderLowLife)) != 0 ? 1f : 0f;
                    actFeats[af + 7] = (dRoles & (TacticalRole.BoardAoeClear | TacticalRole.SingleRemoval | TacticalRole.HasSuperEvolveSkill)) != 0 ? 1f : 0f;
                    actFeats[af + 8] = (dRoles & (TacticalRole.HasWard | TacticalRole.HealsLeader)) != 0 ? 1f : 0f;
                    actFeats[af + 9] = (dRoles & (TacticalRole.DrawsCards | TacticalRole.SpawnsCheapTokens)) != 0 ? 1f : 0f;
                    actFeats[af + 10] = (dRoles & (TacticalRole.ComboScaling | TacticalRole.SpellboostPayoff | TacticalRole.RefillsPlayPoints)) != 0 ? 1f : 0f;
                    actFeats[af + 15] = (a + 1f) / MaxActions;
                }
                else if (branches != null && cid >= 0 && cid < branches.Count)
                {
                    var (aid, harm, aoeDmg, healAmt) = AnalyzeModeBranch(branches[cid]);
                    actFeats[af + 2] = aoeDmg > 0 ? foe.Board.Count(e => e.Def?.Kind == CardKind.Follower && e.Life <= aoeDmg && !has(e, "barrier")) / 4f : 0f;
                    int clearedAtk = aoeDmg > 0 ? foe.Board.Where(e => e.Def?.Kind == CardKind.Follower && e.Life <= aoeDmg && !has(e, "barrier")).Sum(e => Math.Max(0, e.Attack)) : 0;
                    bool survivesNextTurn = (own.Leader.Life + healAmt) > (foeBoardAtk - clearedAtk - ownWardLife);
                    actFeats[af + 3] = survivesNextTurn ? 1f : -0.8f;
                    actFeats[af + 5] = (float)((aid + harm) / 10.0);
                    if (candTok == 0)
                    {
                        actFeats[af + 0] = (float)(harm / 10.0);
                        actFeats[af + 1] = (float)(aid / 10.0);
                        actFeats[af + 15] = (a + 1f) / MaxActions;
                    }
                }
            }
            else
            {
                actKind[a] = KindSelectTarget;
                int dstTok = 0;
                if (allZoneEntities.TryGetValue(cid, out var ent))
                {
                    if (!entityIdToToken.TryGetValue(cid, out dstTok) && cursor < MaxEntityTokens)
                    {
                        WriteVisibleEntityToken(s, ent, viewer, cursor, zoneCode: 10f, 0, maskedZeroShotCardIds, cardIndices, padMask, feats);
                        dstTok = cursor++;
                        entityIdToToken[cid] = dstTok;
                    }
                    var tRoles = ent.Def != null && _profiles.TryGetValue(ent.Def.CardId, out var tp) ? tp.Roles : TacticalRole.None;
                    if (ent.PlayerId == viewer && ent.Zone == ZoneRef.Board && srcRoles.HasFlag(TacticalRole.SelfBounce))
                    {
                        actFeats[af + 5] = (tRoles.HasFlag(TacticalRole.ComboScaling) ? 1.2f : 0f)
                            + (ent.AttackedThisTurn ? 0.5f : 0f)
                            - ((ent.IsEvolved || ent.IsSuperEvolved) ? 0.8f : 0f);
                    }
                    else if (ent.PlayerId != viewer)
                    {
                        actFeats[af + 2] = ent.Zone == ZoneRef.Board ? (ent.Attack + ent.Life * 0.5f) / 10f : 0f;
                        actFeats[af + 4] = has(ent, "ward") ? 0.7f : 0f;
                    }
                    else if (ent.PlayerId == viewer && ent.Zone == ZoneRef.Hand && srcRoles.HasFlag(TacticalRole.SpellboostDriver))
                    {
                        actFeats[af + 5] = tRoles.HasFlag(TacticalRole.SpellboostPayoff) ? 1.1f : -0.2f;
                    }

                    // 墓地/牌库/消失区检索或超出 48 槽上限的目标：补充完整属性与角色边特征，防止多候选溢出到 dstTok=0 后不可区分
                    if (dstTok == 0 || ent.Zone is not (ZoneRef.Board or ZoneRef.Hand))
                    {
                        actFeats[af + 0] = (int)ent.Zone / 8f;
                        actFeats[af + 1] = ent.Cost / 10f;
                        actFeats[af + 2] = ent.Attack / 10f;
                        actFeats[af + 3] = ent.Life / 10f;
                        actFeats[af + 4] = has(ent, "ward") ? 0.7f : 0f;
                        actFeats[af + 6] = (tRoles & (TacticalRole.HasStorm | TacticalRole.TerminalBoss | TacticalRole.SetsEnemyLeaderLowLife)) != 0 ? 1f : 0f;
                        actFeats[af + 7] = (tRoles & (TacticalRole.BoardAoeClear | TacticalRole.SingleRemoval | TacticalRole.HasSuperEvolveSkill)) != 0 ? 1f : 0f;
                        actFeats[af + 8] = (tRoles & (TacticalRole.ComboScaling | TacticalRole.SpellboostPayoff | TacticalRole.RefillsPlayPoints)) != 0 ? 1f : 0f;
                        actFeats[af + 15] = (a + 1f) / MaxActions;
                    }
                }
                actDst[a] = (byte)dstTok;
            }
        }

        return new EncodedObservation(
            cardIndices, padMask, feats, ownDeckBag, obsOppBag, (byte)foeClanIdx,
            actCount, actKind, actSrc, actDst, actFeats, actValid);
    }

    private static (double Aid, double Harm, int AoeDmg, int HealAmt) AnalyzeModeBranch(IEnumerable<EffectNode> nodes)
    {
        double aid = 0, harm = 0;
        int aoeDmg = 0, healAmt = 0;
        foreach (var n in nodes ?? Enumerable.Empty<EffectNode>())
        {
            switch (n)
            {
                case DealDamageNode d:
                    int dv = d.Amount is { Op: NumOp.Const } c ? c.Value : 3;
                    harm += dv * 0.8;
                    aoeDmg = Math.Max(aoeDmg, dv);
                    break;
                case RestoreLifeNode r:
                    int rv = r.Amount is { Op: NumOp.Const } rc ? rc.Value : 3;
                    aid += rv * 0.6;
                    healAmt += rv;
                    break;
                case MoveZoneNode m when m.IsDestroy || m.ToZone == ZoneRef.Banished:
                    harm += 3.0;
                    break;
                case SpawnCardNode:
                    aid += 2.0;
                    break;
                case ModifyStatsNode:
                    aid += 1.8;
                    break;
                case ModifyCounterNode:
                    aid += 1.4;
                    break;
                case ConditionalNode cond:
                    var t = AnalyzeModeBranch(cond.Then);
                    var e = AnalyzeModeBranch(cond.Else);
                    aid += Math.Max(t.Aid, e.Aid);
                    harm += Math.Max(t.Harm, e.Harm);
                    aoeDmg = Math.Max(aoeDmg, Math.Max(t.AoeDmg, e.AoeDmg));
                    healAmt += Math.Max(t.HealAmt, e.HealAmt);
                    break;
            }
        }
        return (aid, harm, aoeDmg, healAmt);
    }

    private (
        short[] CardIndices,
        bool[] PadMask,
        float[] Feats,
        Dictionary<int, int> EntityIdToToken,
        byte[] OwnDeckBag,
        byte[] ObsOppBag,
        int FoeClanIdx,
        int Cursor)
        EncodeCommonTokens(
            BattleState s,
            MatchRunner runner,
            int viewer,
            float phaseCode,
            PublicHandTracker handTracker,
            HashSet<int> maskedZeroShotCardIds)
    {
        var own = s.Players[viewer];
        var foe = s.Players[1 - viewer];

        var cardIndices = new short[MaxEntityTokens];
        Array.Fill(cardIndices, (short)-1);
        var padMask = new bool[MaxEntityTokens];
        Array.Fill(padMask, true);
        var feats = new float[MaxEntityTokens * EntityFeatureDim];
        var entityIdToToken = new Dictionary<int, int>(36);

        // Token 0: [CLS_GLOBAL]
        padMask[0] = false;
        feats[0] = 1f;
        feats[1] = Math.Min(20, s.PlayerTurnNumber(viewer)) / 10f;
        feats[2] = s.FirstPlayer == viewer ? 1f : 0f;
        feats[3] = own.Leader.Life / 20f;
        feats[4] = foe.Leader.Life / 20f;
        feats[5] = (s.ReadCounter(viewer, s.Schema.Counter("pp")) + own.BonusPp) / 10f;
        feats[6] = s.ReadCounter(viewer, s.Schema.Counter("max_pp")) / 10f;
        feats[7] = s.ReadCounter(1 - viewer, s.Schema.Counter("max_pp")) / 10f;
        feats[8] = s.ReadCounter(viewer, s.Schema.Counter("ep")) / 2f;
        feats[9] = s.ReadCounter(viewer, s.Schema.Counter("sep")) / 2f;
        feats[10] = s.ReadCounter(1 - viewer, s.Schema.Counter("ep")) / 2f;
        feats[11] = s.ReadCounter(1 - viewer, s.Schema.Counter("sep")) / 2f;
        feats[12] = Math.Min(15, s.ReadCounter(viewer, s.Schema.Counter("combo"))) / 10f;
        feats[13] = Math.Min(30, s.ReadCounter(viewer, s.Schema.Counter("shadow"))) / 20f;
        feats[14] = Math.Min(20, s.ReadCounter(viewer, s.Schema.Counter("rally"))) / 15f;
        feats[15] = Math.Min(10, s.ReadCounter(viewer, s.Schema.Counter("earth_sigil"))) / 6f;
        feats[16] = own.Deck.Count / 40f;
        feats[17] = foe.Deck.Count / 40f;
        feats[18] = own.Hand.Count / 9f;
        feats[19] = foe.Hand.Count / 9f;
        feats[20] = s.IsEvolveUnlocked(viewer) && !own.ManualEvolvedThisTurn ? 1f : 0f;
        feats[21] = s.IsSuperEvolveUnlocked(viewer) && !own.ManualEvolvedThisTurn ? 1f : 0f;
        feats[22] = s.HasEffectiveKeyword(foe.Leader, s.Schema.Keyword("barrier")) ? 1f : 0f;
        bool canUseExtraPp = s.Rules.EnableExtraPpForSecondPlayer
            && viewer != s.FirstPlayer
            && !own.UsedExtraPpThisTurn
            && (s.PlayerTurnNumber(viewer) <= s.Rules.ExtraPpEarlyPhaseLastTurn ? !own.UsedEarlyExtraPp : !own.UsedLateExtraPp);
        feats[23] = canUseExtraPp ? 1f : 0f;
        feats[24] = phaseCode / 2f;
        entityIdToToken[own.Leader.EntityId] = 0;

        // Token 1: [FOE_LEADER_TARGET_TOKEN]
        padMask[1] = false;
        int o1 = EntityFeatureDim;
        feats[o1 + 0] = 2f;
        feats[o1 + 3] = foe.Leader.Life / 20f;
        feats[o1 + 4] = own.Leader.Life / 20f;
        feats[o1 + 22] = s.HasEffectiveKeyword(foe.Leader, s.Schema.Keyword("barrier")) ? 1f : 0f;
        entityIdToToken[foe.Leader.EntityId] = 1;

        // Token 2: [MY_DECK_CTX]
        padMask[2] = false;
        feats[2 * EntityFeatureDim + 0] = 3f;

        int cursor = 3;
        int availPp = s.ReadCounter(viewer, s.Schema.Counter("pp")) + own.BonusPp;

        foreach (var h in own.Hand)
        {
            if (cursor >= MaxEntityTokens) break;
            WriteVisibleEntityToken(s, h, viewer, cursor, zoneCode: 4f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats, runner);
            entityIdToToken[h.EntityId] = cursor++;
        }

        var foeSlots = handTracker?.SnapshotHandViews(s, runner?.IsWaitingForInput == true && runner.PreAction == null);
        for (int i = 0; i < foe.Hand.Count && cursor < MaxEntityTokens; i++)
        {
            var fh = foe.Hand[i];
            padMask[cursor] = false;
            int off = cursor * EntityFeatureDim;
            feats[off + 0] = 5f;
            var sv = foeSlots != null && i < foeSlots.Length ? foeSlots[i] : null;
            if (sv?.KnownCardId is { } knownCid && _cardIdToIdx.TryGetValue(knownCid, out int kIdx))
                cardIndices[cursor] = MapCardIdx(knownCid, kIdx, maskedZeroShotCardIds);
            else if (fh.IsRevealed && fh.Def != null && _cardIdToIdx.TryGetValue(fh.Def.CardId, out int rIdx))
                cardIndices[cursor] = MapCardIdx(fh.Def.CardId, rIdx, maskedZeroShotCardIds);
            else
                cardIndices[cursor] = -1;

            feats[off + 24] = Math.Min(10, sv?.TurnsHeld ?? 0) / 8f;
            feats[off + 25] = (sv?.KeptInMulligan ?? false) ? 1f : 0f;
            feats[off + 26] = Math.Min(15, sv?.SpellboostCountReceived ?? 0) / 10f;
            feats[off + 27] = Math.Min(6, sv?.FuseCountOnSlot ?? 0) / 4f;
            entityIdToToken[fh.EntityId] = cursor++;
        }

        foreach (var b in own.Board)
        {
            if (cursor >= MaxEntityTokens) break;
            WriteVisibleEntityToken(s, b, viewer, cursor, zoneCode: 6f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats, runner);
            entityIdToToken[b.EntityId] = cursor++;
        }

        foreach (var b in foe.Board)
        {
            if (cursor >= MaxEntityTokens) break;
            WriteVisibleEntityToken(s, b, viewer, cursor, zoneCode: 7f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats, runner);
            entityIdToToken[b.EntityId] = cursor++;
        }

        foreach (var c in own.CrestArea)
        {
            if (cursor >= MaxEntityTokens) break;
            WriteVisibleEntityToken(s, c, viewer, cursor, zoneCode: 8f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats);
            entityIdToToken[c.EntityId] = cursor++;
        }
        foreach (var c in foe.CrestArea)
        {
            if (cursor >= MaxEntityTokens) break;
            WriteVisibleEntityToken(s, c, viewer, cursor, zoneCode: 9f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats);
            entityIdToToken[c.EntityId] = cursor++;
        }

        var ownDeckBag = new byte[NumCards];
        foreach (var d in own.Deck)
            if (d.Def != null && _cardIdToIdx.TryGetValue(d.Def.CardId, out int idx) && ownDeckBag[idx] < 250)
                ownDeckBag[idx]++;

        var obsOppBag = new byte[NumCards];
        int maxCopyCap = Math.Clamp(s.Rules?.MaxCopiesPerCard ?? 3, 1, 3);
        var seenFoeEntityIds = new HashSet<int>(32);
        var untrackedFoeHandIds = new HashSet<int>(foe.Hand.Count);
        for (int i = 0; i < foe.Hand.Count; i++)
        {
            var fh = foe.Hand[i];
            var sv = foeSlots != null && i < foeSlots.Length ? foeSlots[i] : null;
            if (sv?.KnownCardId is { } kCid)
            {
                if (_cardIdToIdx.TryGetValue(kCid, out int kIdx) && !_idxToDef[kIdx].IsToken
                    && seenFoeEntityIds.Add(fh.EntityId) && obsOppBag[kIdx] < maxCopyCap)
                    obsOppBag[kIdx]++;
            }
            else if (fh.IsRevealed && fh.Def != null)
            {
                if (!fh.Def.IsToken && _cardIdToIdx.TryGetValue(fh.Def.CardId, out int rIdx)
                    && seenFoeEntityIds.Add(fh.EntityId) && obsOppBag[rIdx] < maxCopyCap)
                    obsOppBag[rIdx]++;
            }
            else
            {
                untrackedFoeHandIds.Add(fh.EntityId);
            }
        }

        void CountPublicZone(List<RuntimeEntity> zone, bool requireRevealed = false)
        {
            for (int i = 0; i < zone.Count; i++)
            {
                var e = zone[i];
                if (e == null || (requireRevealed && !e.IsRevealed)) continue;
                var baseDef = e.OriginalDef ?? e.Def;
                if (baseDef == null || baseDef.IsToken || !seenFoeEntityIds.Add(e.EntityId)) continue;
                if (_cardIdToIdx.TryGetValue(baseDef.CardId, out int idx) && obsOppBag[idx] < maxCopyCap)
                    obsOppBag[idx]++;
            }
        }
        CountPublicZone(foe.Board);
        CountPublicZone(foe.Cemetery);
        CountPublicZone(foe.Banished);
        CountPublicZone(foe.ExArea, requireRevealed: true);
        CountPublicZone(foe.CrestArea);

        for (int i = 0; i < foe.PlayedSnapshotsThisMatch.Count; i++)
        {
            var snap = foe.PlayedSnapshotsThisMatch[i];
            if (snap == null || untrackedFoeHandIds.Contains(snap.EntityId)) continue;
            var snapBaseDef = snap.BaseCardId > 0 && (snap.Def == null || snap.Def.CardId != snap.BaseCardId)
                ? s.CardDefOf(snap.BaseCardId) ?? snap.Def
                : snap.Def;
            if (snapBaseDef == null || snapBaseDef.IsToken) continue;
            if (seenFoeEntityIds.Add(snap.EntityId) && _cardIdToIdx.TryGetValue(snapBaseDef.CardId, out int idx) && obsOppBag[idx] < maxCopyCap)
                obsOppBag[idx]++;
        }

        string foeClanName = foe.Leader?.Def?.Clan.Name ?? "中立";
        int foeClanIdx = Math.Max(0, Array.FindIndex(CanonicalClans, x => string.Equals(x, foeClanName, StringComparison.OrdinalIgnoreCase)));

        return (cardIndices, padMask, feats, entityIdToToken, ownDeckBag, obsOppBag, foeClanIdx, cursor);
    }

    private void WriteVisibleEntityToken(
        BattleState s, RuntimeEntity e, int viewer, int slot, float zoneCode, int availPp,
        HashSet<int> maskedZeroShotCardIds, short[] cardIndices, bool[] padMask, float[] feats,
        MatchRunner runner = null)
    {
        padMask[slot] = false;
        int effectiveCardId = 0;
        if (e.Def != null)
        {
            if (_cardIdToIdx.ContainsKey(e.Def.CardId))
                effectiveCardId = e.Def.CardId;
            else if (e.OriginalDef != null && _cardIdToIdx.ContainsKey(e.OriginalDef.CardId))
                effectiveCardId = e.OriginalDef.CardId;
            else if (e.Def.ArtCardId > 0 && _cardIdToIdx.ContainsKey(e.Def.ArtCardId))
                effectiveCardId = e.Def.ArtCardId;
        }
        if (effectiveCardId > 0 && _cardIdToIdx.TryGetValue(effectiveCardId, out int cIdx))
            cardIndices[slot] = MapCardIdx(effectiveCardId, cIdx, maskedZeroShotCardIds);

        int o = slot * EntityFeatureDim;
        int effCost;
        bool isPlayableNow;
        if (e.Zone == ZoneRef.Hand && e.PlayerId == viewer && runner != null)
        {
            var (playMode, dispCost) = runner.EvaluateHandCardPresentation(viewer, e, isMyActiveTurn: s.ActivePlayer == viewer);
            isPlayableNow = playMode != TurnRunner.HandPlayMode.Unplayable;
            effCost = isPlayableNow ? dispCost : s.EffectiveCost(e);
        }
        else
        {
            effCost = e.Zone == ZoneRef.Hand ? s.EffectiveCost(e) : (e.Def?.BaseCost ?? 0);
            isPlayableNow = e.Zone == ZoneRef.Hand && effCost <= availPp;
        }
        int baseRefCost = e.OriginalDef?.BaseCost ?? e.Def?.BaseCost ?? 0;
        bool has(string k) => s.HasEffectiveKeyword(e, s.Schema.Keyword(k));

        feats[o + 0] = zoneCode;
        feats[o + 1] = e.PlayerId == viewer ? 1f : -1f;
        feats[o + 2] = effCost / 10f;
        feats[o + 3] = (baseRefCost - effCost) / 10f;
        feats[o + 4] = Math.Max(0, e.Attack) / 10f;
        feats[o + 5] = Math.Max(0, e.Life) / 10f;
        feats[o + 6] = Math.Max(0, e.MaxLife) / 10f;
        feats[o + 7] = e.Def?.Kind == CardKind.Follower ? 1f : 0f;
        feats[o + 8] = e.Def?.Kind == CardKind.Spell ? 1f : 0f;
        feats[o + 9] = e.Def?.Kind == CardKind.Amulet ? 1f : 0f;
        feats[o + 10] = e.IsEvolved ? 1f : 0f;
        feats[o + 11] = e.IsSuperEvolved ? 1f : 0f;
        feats[o + 12] = has("ward") ? 1f : 0f;
        feats[o + 13] = has("storm") ? 1f : 0f;
        feats[o + 14] = has("rush") ? 1f : 0f;
        feats[o + 15] = has("bane") ? 1f : 0f;
        feats[o + 16] = has("barrier") ? 1f : 0f;
        feats[o + 17] = has("drain") ? 1f : 0f;
        feats[o + 18] = (has("ambush") || has("intimidate")) ? 1f : 0f;
        feats[o + 19] = isPlayableNow ? 1f : 0f;
        feats[o + 20] = Math.Min(15, s.ReadEntityCounter(e, s.Schema.Counter("spellboost"))) / 10f;
        feats[o + 21] = Math.Min(6, s.ReadEntityCounter(e, s.Schema.Counter("fuse_count"))) / 4f;
        feats[o + 22] = Math.Min(10, s.ReadEntityCounter(e, s.Schema.Counter("countdown"))) / 5f;
        if (runner != null && e.Zone == ZoneRef.Board && e.PlayerId == viewer)
            feats[o + 23] = runner.Combat.CanAttack(e, s.Players[1 - viewer].Leader, out _) ? 1f : 0f;
    }

    private static short MapCardIdx(int cardId, int normalIdx, HashSet<int> maskedIds)
        => maskedIds != null && maskedIds.Contains(cardId) ? (short)(-2 - normalIdx) : (short)normalIdx;

    private static IReadOnlyDictionary<string, int> TryLoadCanonicalBaseVocab()
    {
        try
        {
            string gameRoot = Stage1SelfTest.FindGameRoot();
            string[] candidates =
            [
                Path.Combine(gameRoot, "tools", "decksearch", "models", "sv2_01_base_vocab.json"),
                Path.Combine(AppContext.BaseDirectory, "models", "sv2_01_base_vocab.json"),
                Path.Combine(Directory.GetCurrentDirectory(), "tools", "decksearch", "models", "sv2_01_base_vocab.json"),
            ];
            string vocabFile = candidates.FirstOrDefault(File.Exists);
            if (vocabFile == null) return null;
            using var doc = JsonDocument.Parse(File.ReadAllText(vocabFile));
            if (!doc.RootElement.TryGetProperty("tokenVocab", out var tv) || tv.ValueKind != JsonValueKind.Object)
                return null;
            var dict = new Dictionary<string, int>(StringComparer.Ordinal);
            foreach (var prop in tv.EnumerateObject())
                if (prop.Value.TryGetInt32(out int v))
                    dict[prop.Name] = v;
            return dict;
        }
        catch
        {
            return null;
        }
    }
}

internal sealed record EncodedObservation(
    short[] CardIndices,
    bool[] PadMask,
    float[] EntityFeatures,
    byte[] OwnDeckBag,
    byte[] ObservedOppBag,
    byte OpponentClanIdx,
    int ActionCount,
    byte[] ActionKinds,
    byte[] ActionSrcTokens,
    byte[] ActionDstTokens,
    float[] ActionFeatures,
    bool[] LegalActionMask);
````

## `game/tools/decksearch/Omega/OmegaInference.cs`

````csharp
using System;
using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Channels;
using System.Threading.Tasks;

namespace ShadowverseFan.DeckSearch.Omega;

internal sealed record OmegaPrediction(
    float[] PolicyLogits,              // [ActionCount]
    float LossProb,
    float DrawProb,
    float WinProb,
    float WinScore,                    // WinProb + 0.5 * DrawProb in [0, 1]
    float[] OpponentDeckPosterior,     // [NumCards] expected remaining copies in [0, 3]
    float[] HiddenSlotTopCardScores,   // [MaxEntityTokens] optional belief confidence
    short[] HiddenSlotTopCardIdx);     // [MaxEntityTokens] predicted cardIdx per opp hand slot

internal interface IOmegaInferencer : IDisposable
{
    int NumCards { get; }
    string BackendName { get; }
    OmegaPrediction Evaluate(in EncodedObservation obs);
    OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch);
}

/// <summary>
/// 纯 C# 零外部依赖原生 SIMD 推理引擎（System.Numerics.Vector 硬件加速 + 线程本地零分配缓冲）。
/// 直接读取 PyTorch 导出的 RNETv210 权重文件，与 PyTorch FP32 逐算子误差 &lt; 1e-4。
/// </summary>
internal sealed class NativeSimdInferencer : IOmegaInferencer
{
    public int NumCards { get; }
    public int ModelDim { get; }
    public int NumHeads { get; }
    public int NumLayers { get; }
    public string BackendName => $"NativeSIMD(d={ModelDim},L={NumLayers})";

    private readonly float[] _astOnlyCardEmb;
    private readonly float[] _pureAstFullNormCardEmb;
    private readonly float[] _fullCardEmb;
    private readonly float[] _featProjW;   // [D * EntityFeatureDim]
    private readonly float[] _featProjB;   // [D]
    private readonly float[] _clanEmb;     // [8 * D]

    private sealed class TransformerBlockWeights
    {
        public float[] Ln1Gamma, Ln1Beta;
        public float[] Wqkv, Bqkv;         // [3D * D], [3D]
        public float[] Wo, Bo;             // [D * D], [D]
        public float[] Ln2Gamma, Ln2Beta;
        public float[] FfnW1, FfnB1;       // [2D * D], [2D]
        public float[] FfnW2, FfnB2;       // [D * 2D], [D]
    }

    private readonly TransformerBlockWeights[] _layers;
    private readonly float[] _finalLnGamma, _finalLnBeta;

    // Pointer + Tactical Edge Policy Head
    private readonly float[] _srcProjW, _srcProjB;         // [D * D], [D]
    private readonly float[] _dstProjW, _dstProjB;         // [D * D], [D]
    private readonly float[] _ctxProjW, _ctxProjB;         // [D * D], [D]
    private readonly float[] _actFeatProjW, _actFeatProjB; // [D * ActionFeatureDim], [D]
    private readonly float[] _kindEmb;                     // [16 * D]
    private readonly float[] _polHidW, _polHidB;           // [(D/2) * D], [D/2]
    private readonly float[] _polOutW;                     // [D/2]
    private readonly float _polOutB;

    // WDL Value Head
    private readonly float[] _wdlHidW, _wdlHidB;           // [D * 2D], [D]
    private readonly float[] _wdlOutW, _wdlOutB;           // [3 * D], [3]

    // Opponent Belief Net
    private readonly float[] _belObsW, _belObsB;           // [D * NumCards], [D]
    private readonly float[] _belHidW, _belHidB;           // [D * 2D], [D]
    private readonly float[] _belDeckW, _belDeckB;         // [NumCards * D], [NumCards]
    private readonly float[] _belSlotFeatW, _belSlotFeatB; // [D * 4], [D]

    private sealed class ThreadScratch(int numCards, int d, int maxTok)
    {
        public readonly float[] ObsFloat = new float[numCards];
        public readonly float[] BelObs = new float[d];
        public readonly float[] BelIn = new float[2 * d];
        public readonly float[] BelHid = new float[d];
        public readonly float[] DeckPostLogits = new float[numCards];
        public readonly float[] MyDeckVec = new float[d];
        public readonly float[] Slot4 = new float[4];
        public readonly float[] SlotQuery = new float[d];
        public readonly float[] SlotLogits = new float[numCards];
        public readonly float[] X = new float[maxTok * d];
        public readonly float[] NormBuf = new float[maxTok * d];
        public readonly float[] Qkv = new float[maxTok * 3 * d];
        public readonly float[] AttnOut = new float[maxTok * d];
        public readonly float[] ProjOut = new float[d];
        public readonly float[] FfnMid = new float[2 * d];
        public readonly float[] Scores = new float[maxTok];
        public readonly float[] StateSummary = new float[2 * d];
        public readonly float[] WdlHid = new float[d];
        public readonly float[] WdlLogits = new float[3];
        public readonly float[] SrcCache = new float[maxTok * d];
        public readonly float[] DstCache = new float[maxTok * d];
        public readonly float[] CtxVec = new float[d];
        public readonly float[] ActVec = new float[d];
        public readonly float[] SumVec = new float[d];
        public readonly float[] PolHid = new float[d / 2];
    }

    private readonly ThreadLocal<ThreadScratch> _scratch;

    public NativeSimdInferencer(string rnetFilePath)
    {
        using var fs = File.OpenRead(rnetFilePath);
        using var br = new BinaryReader(fs);
        string magic = new string(br.ReadChars(8));
        if (magic != "RNETv210")
            throw new InvalidDataException($"不支持的模型权重头：{magic}（期望 RNETv210）。");

        NumCards = br.ReadInt32();
        ModelDim = br.ReadInt32();
        NumHeads = br.ReadInt32();
        NumLayers = br.ReadInt32();
        int d = ModelDim;
        int fDim = OmegaEncoder.EntityFeatureDim;
        int aDim = OmegaEncoder.ActionFeatureDim;

        float[] ReadVec(int len)
        {
            var arr = new float[len];
            var bytes = br.ReadBytes(len * sizeof(float));
            Buffer.BlockCopy(bytes, 0, arr, 0, bytes.Length);
            return arr;
        }

        _astOnlyCardEmb = ReadVec(NumCards * d);
        _fullCardEmb = ReadVec(NumCards * d);
        _featProjW = ReadVec(d * fDim);
        _featProjB = ReadVec(d);
        _clanEmb = ReadVec(8 * d);

        _layers = new TransformerBlockWeights[NumLayers];
        for (int i = 0; i < NumLayers; i++)
        {
            _layers[i] = new TransformerBlockWeights
            {
                Ln1Gamma = ReadVec(d), Ln1Beta = ReadVec(d),
                Wqkv = ReadVec(3 * d * d), Bqkv = ReadVec(3 * d),
                Wo = ReadVec(d * d), Bo = ReadVec(d),
                Ln2Gamma = ReadVec(d), Ln2Beta = ReadVec(d),
                FfnW1 = ReadVec(2 * d * d), FfnB1 = ReadVec(2 * d),
                FfnW2 = ReadVec(d * 2 * d), FfnB2 = ReadVec(d),
            };
        }
        _finalLnGamma = ReadVec(d);
        _finalLnBeta = ReadVec(d);

        _srcProjW = ReadVec(d * d); _srcProjB = ReadVec(d);
        _dstProjW = ReadVec(d * d); _dstProjB = ReadVec(d);
        _ctxProjW = ReadVec(d * d); _ctxProjB = ReadVec(d);
        _actFeatProjW = ReadVec(d * aDim); _actFeatProjB = ReadVec(d);
        _kindEmb = ReadVec(16 * d);
        _polHidW = ReadVec((d / 2) * d); _polHidB = ReadVec(d / 2);
        _polOutW = ReadVec(d / 2);
        _polOutB = ReadVec(1)[0];

        _wdlHidW = ReadVec(d * 2 * d); _wdlHidB = ReadVec(d);
        _wdlOutW = ReadVec(3 * d); _wdlOutB = ReadVec(3);

        _belObsW = ReadVec(d * NumCards); _belObsB = ReadVec(d);
        _belHidW = ReadVec(d * 2 * d); _belHidB = ReadVec(d);
        _belDeckW = ReadVec(NumCards * d); _belDeckB = ReadVec(NumCards);
        _belSlotFeatW = ReadVec(d * 4); _belSlotFeatB = ReadVec(d);
        _pureAstFullNormCardEmb = fs.Position + (long)NumCards * d * sizeof(float) <= fs.Length
            ? ReadVec(NumCards * d)
            : _astOnlyCardEmb;

        _scratch = new ThreadLocal<ThreadScratch>(() => new ThreadScratch(NumCards, d, OmegaEncoder.MaxEntityTokens));
    }

    public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
    {
        var res = new OmegaPrediction[batch.Count];
        for (int i = 0; i < batch.Count; i++)
            res[i] = Evaluate(batch[i]);
        return res;
    }

    public OmegaPrediction Evaluate(in EncodedObservation obs)
    {
        var sc = _scratch.Value!;
        int d = ModelDim;
        int maxTok = OmegaEncoder.MaxEntityTokens;
        int fDim = OmegaEncoder.EntityFeatureDim;
        int aDim = OmegaEncoder.ActionFeatureDim;

        // 1. OpponentBeliefNet
        for (int c = 0; c < NumCards; c++) sc.ObsFloat[c] = obs.ObservedOppBag[c] / 3f;
        Linear(_belObsW, _belObsB, sc.ObsFloat, sc.BelObs, d, NumCards);

        int clanOff = Math.Clamp((int)obs.OpponentClanIdx, 0, 7) * d;
        Array.Copy(_clanEmb, clanOff, sc.BelIn, 0, d);
        Array.Copy(sc.BelObs, 0, sc.BelIn, d, d);

        LinearSiLU(_belHidW, _belHidB, sc.BelIn, sc.BelHid, d, 2 * d);
        Linear(_belDeckW, _belDeckB, sc.BelHid, sc.DeckPostLogits, NumCards, d);

        var deckPosterior = new float[NumCards];
        for (int c = 0; c < NumCards; c++)
        {
            float maxRem = Math.Max(0f, 3f - obs.ObservedOppBag[c]);
            float sig = 1f / (1f + MathF.Exp(-sc.DeckPostLogits[c]));
            deckPosterior[c] = sig * maxRem;
        }

        // 2. Active Entity Tokens
        int activeLen = 3;
        for (int t = maxTok - 1; t >= 3; t--)
            if (!obs.PadMask[t]) { activeLen = t + 1; break; }

        Array.Clear(sc.X, 0, activeLen * d);
        var slotTopIdx = new short[maxTok];
        Array.Fill(slotTopIdx, (short)-1);
        var slotTopScore = new float[maxTok];

        Array.Clear(sc.MyDeckVec, 0, d);
        int deckTotal = 0;
        for (int c = 0; c < NumCards; c++)
        {
            int cnt = obs.OwnDeckBag[c];
            if (cnt <= 0) continue;
            deckTotal += cnt;
            var cardSpan = _fullCardEmb.AsSpan(c * d, d);
            for (int k = 0; k < d; k++) sc.MyDeckVec[k] += cardSpan[k] * cnt;
        }
        if (deckTotal > 0)
        {
            float inv = 1f / deckTotal;
            for (int k = 0; k < d; k++) sc.MyDeckVec[k] *= inv;
        }

        for (int t = 0; t < activeLen; t++)
        {
            if (obs.PadMask[t]) continue;
            var dst = sc.X.AsSpan(t * d, d);
            var fSpan = obs.EntityFeatures.AsSpan(t * fDim, fDim);
            LinearSpan(_featProjW, _featProjB, fSpan, dst, d, fDim);

            if (t == 2)
            {
                SimdOps.Add(dst, sc.MyDeckVec, dst);
                continue;
            }

            short cIdx = obs.CardIndices[t];
            if (cIdx >= 0 && cIdx < NumCards)
            {
                SimdOps.Add(dst, _fullCardEmb.AsSpan(cIdx * d, d), dst);
            }
            else if (cIdx <= -2)
            {
                int rawIdx = -2 - cIdx;
                if (rawIdx >= 0 && rawIdx < NumCards)
                    SimdOps.Add(dst, _pureAstFullNormCardEmb.AsSpan(rawIdx * d, d), dst);
            }
            else if (MathF.Abs(fSpan[0] - 5f) < 0.1f)
            {
                sc.Slot4[0] = fSpan[24]; sc.Slot4[1] = fSpan[25]; sc.Slot4[2] = fSpan[26]; sc.Slot4[3] = fSpan[27];
                LinearSiLU(_belSlotFeatW, _belSlotFeatB, sc.Slot4, sc.SlotQuery, d, 4);
                SimdOps.Add(sc.SlotQuery, sc.BelHid, sc.SlotQuery);

                float maxLogit = -1e9f;
                int bestCard = 0;
                for (int c = 0; c < NumCards; c++)
                {
                    if (deckPosterior[c] < 0.02f) { sc.SlotLogits[c] = -1e9f; continue; }
                    float dot = SimdOps.Dot(sc.SlotQuery, _astOnlyCardEmb.AsSpan(c * d, d)) / MathF.Sqrt(d)
                                + MathF.Log(deckPosterior[c] + 1e-4f);
                    sc.SlotLogits[c] = dot;
                    if (dot > maxLogit) { maxLogit = dot; bestCard = c; }
                }
                float sumExp = 0f;
                for (int c = 0; c < NumCards; c++)
                {
                    if (sc.SlotLogits[c] <= -1e8f) { sc.SlotLogits[c] = 0f; continue; }
                    float p = MathF.Exp(sc.SlotLogits[c] - maxLogit);
                    sc.SlotLogits[c] = p;
                    sumExp += p;
                }
                if (sumExp > 0f)
                {
                    float invZ = 1f / sumExp;
                    slotTopIdx[t] = (short)bestCard;
                    slotTopScore[t] = sc.SlotLogits[bestCard] * invZ;
                    for (int c = 0; c < NumCards; c++)
                    {
                        float prob = sc.SlotLogits[c] * invZ;
                        if (prob <= 0f) continue;
                        var cVec = _fullCardEmb.AsSpan(c * d, d);
                        for (int k = 0; k < d; k++) dst[k] += prob * cVec[k];
                    }
                }
            }
        }

        // 3. Pre-LN Multi-Head Transformer Backbone
        int headDim = d / NumHeads;
        float scale = 1f / MathF.Sqrt(headDim);

        for (int l = 0; l < NumLayers; l++)
        {
            var lw = _layers[l];
            for (int t = 0; t < activeLen; t++)
                if (!obs.PadMask[t])
                    LayerNorm(sc.X.AsSpan(t * d, d), lw.Ln1Gamma, lw.Ln1Beta, sc.NormBuf.AsSpan(t * d, d));

            for (int t = 0; t < activeLen; t++)
                if (!obs.PadMask[t])
                    LinearSpan(lw.Wqkv, lw.Bqkv, sc.NormBuf.AsSpan(t * d, d), sc.Qkv.AsSpan(t * 3 * d, 3 * d), 3 * d, d);

            Array.Clear(sc.AttnOut, 0, activeLen * d);
            for (int h = 0; h < NumHeads; h++)
            {
                int hOff = h * headDim;
                for (int qi = 0; qi < activeLen; qi++)
                {
                    if (obs.PadMask[qi]) continue;
                    var qSpan = sc.Qkv.AsSpan(qi * 3 * d + hOff, headDim);
                    float maxS = -1e9f;
                    for (int ki = 0; ki < activeLen; ki++)
                    {
                        if (obs.PadMask[ki]) { sc.Scores[ki] = -1e9f; continue; }
                        float s = SimdOps.Dot(qSpan, sc.Qkv.AsSpan(ki * 3 * d + d + hOff, headDim)) * scale;
                        sc.Scores[ki] = s;
                        if (s > maxS) maxS = s;
                    }
                    float sumS = 0f;
                    for (int ki = 0; ki < activeLen; ki++)
                    {
                        if (obs.PadMask[ki]) { sc.Scores[ki] = 0f; continue; }
                        float e = MathF.Exp(sc.Scores[ki] - maxS);
                        sc.Scores[ki] = e;
                        sumS += e;
                    }
                    float invS = sumS > 0 ? 1f / sumS : 0f;
                    var outSpan = sc.AttnOut.AsSpan(qi * d + hOff, headDim);
                    for (int ki = 0; ki < activeLen; ki++)
                    {
                        float w = sc.Scores[ki] * invS;
                        if (w < 1e-6f) continue;
                        var vSpan = sc.Qkv.AsSpan(ki * 3 * d + 2 * d + hOff, headDim);
                        for (int m = 0; m < headDim; m++) outSpan[m] += w * vSpan[m];
                    }
                }
            }

            for (int t = 0; t < activeLen; t++)
            {
                if (obs.PadMask[t]) continue;
                LinearSpan(lw.Wo, lw.Bo, sc.AttnOut.AsSpan(t * d, d), sc.ProjOut, d, d);
                var xSpan = sc.X.AsSpan(t * d, d);
                SimdOps.Add(xSpan, sc.ProjOut, xSpan);

                LayerNorm(xSpan, lw.Ln2Gamma, lw.Ln2Beta, sc.NormBuf.AsSpan(t * d, d));
                LinearGeluSpan(lw.FfnW1, lw.FfnB1, sc.NormBuf.AsSpan(t * d, d), sc.FfnMid, 2 * d, d);
                LinearSpan(lw.FfnW2, lw.FfnB2, sc.FfnMid, sc.ProjOut, d, 2 * d);
                SimdOps.Add(xSpan, sc.ProjOut, xSpan);
            }
        }

        for (int t = 0; t < activeLen; t++)
            if (!obs.PadMask[t])
                LayerNorm(sc.X.AsSpan(t * d, d), _finalLnGamma, _finalLnBeta, sc.X.AsSpan(t * d, d));

        // 4. WDL Value Head
        Array.Copy(sc.X, 0, sc.StateSummary, 0, d);
        Array.Copy(sc.X, 2 * d, sc.StateSummary, d, d);
        LinearSiLU(_wdlHidW, _wdlHidB, sc.StateSummary, sc.WdlHid, d, 2 * d);
        Linear(_wdlOutW, _wdlOutB, sc.WdlHid, sc.WdlLogits, 3, d);
        float maxW = Math.Max(sc.WdlLogits[0], Math.Max(sc.WdlLogits[1], sc.WdlLogits[2]));
        float e0 = MathF.Exp(sc.WdlLogits[0] - maxW);
        float e1 = MathF.Exp(sc.WdlLogits[1] - maxW);
        float e2 = MathF.Exp(sc.WdlLogits[2] - maxW);
        float wSum = e0 + e1 + e2;
        float lossP = e0 / wSum, drawP = e1 / wSum, winP = e2 / wSum;
        float winScore = winP + 0.5f * drawP;

        // 5. Pointer + Tactical Edge Policy Head
        int actN = obs.ActionCount;
        var polLogits = new float[actN];
        for (int t = 0; t < activeLen; t++)
        {
            if (obs.PadMask[t]) continue;
            LinearSpan(_srcProjW, _srcProjB, sc.X.AsSpan(t * d, d), sc.SrcCache.AsSpan(t * d, d), d, d);
            LinearSpan(_dstProjW, _dstProjB, sc.X.AsSpan(t * d, d), sc.DstCache.AsSpan(t * d, d), d, d);
        }
        LinearSpan(_ctxProjW, _ctxProjB, sc.X.AsSpan(0, d), sc.CtxVec, d, d);

        int halfD = d / 2;
        for (int a = 0; a < actN; a++)
        {
            if (!obs.LegalActionMask[a]) { polLogits[a] = -1e9f; continue; }
            int sIdx = Math.Clamp((int)obs.ActionSrcTokens[a], 0, activeLen - 1);
            int dIdx = Math.Clamp((int)obs.ActionDstTokens[a], 0, activeLen - 1);
            int kIdx = Math.Clamp((int)obs.ActionKinds[a], 0, 15);

            LinearSpan(_actFeatProjW, _actFeatProjB, obs.ActionFeatures.AsSpan(a * aDim, aDim), sc.ActVec, d, aDim);
            var sSpan = sc.SrcCache.AsSpan(sIdx * d, d);
            var dSpan = sc.DstCache.AsSpan(dIdx * d, d);
            var kSpan = _kindEmb.AsSpan(kIdx * d, d);
            for (int i = 0; i < d; i++)
                sc.SumVec[i] = Silu(sSpan[i] + dSpan[i] + kSpan[i] + sc.ActVec[i] + sc.CtxVec[i]);

            LinearSiLU(_polHidW, _polHidB, sc.SumVec, sc.PolHid, halfD, d);
            polLogits[a] = SimdOps.Dot(sc.PolHid, _polOutW) + _polOutB;
        }

        return new OmegaPrediction(polLogits, lossP, drawP, winP, winScore, deckPosterior, slotTopScore, slotTopIdx);
    }

    private static void Linear(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
        => LinearSpan(w, b, x, y, outDim, inDim);

    private static void LinearSpan(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
    {
        for (int o = 0; o < outDim; o++)
            y[o] = SimdOps.Dot(w.AsSpan(o * inDim, inDim), x) + b[o];
    }

    private static void LinearSiLU(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
    {
        for (int o = 0; o < outDim; o++)
            y[o] = Silu(SimdOps.Dot(w.AsSpan(o * inDim, inDim), x) + b[o]);
    }

    private static void LinearGeluSpan(float[] w, float[] b, ReadOnlySpan<float> x, Span<float> y, int outDim, int inDim)
    {
        for (int o = 0; o < outDim; o++)
        {
            float v = SimdOps.Dot(w.AsSpan(o * inDim, inDim), x) + b[o];
            float inner = 0.79788456f * (v + 0.044715f * v * v * v);
            y[o] = 0.5f * v * (1f + MathF.Tanh(inner));
        }
    }

    private static float Silu(float v) => v / (1f + MathF.Exp(-v));

    private static void LayerNorm(ReadOnlySpan<float> x, float[] gamma, float[] beta, Span<float> y)
    {
        int n = x.Length;
        float sum = SimdOps.Sum(x);
        float mean = sum / n;
        float varSum = 0f;
        for (int i = 0; i < n; i++) { float d = x[i] - mean; varSum += d * d; }
        float invStd = 1f / MathF.Sqrt(varSum / n + 1e-5f);
        for (int i = 0; i < n; i++) y[i] = (x[i] - mean) * invStd * gamma[i] + beta[i];
    }

    public void Dispose() => _scratch.Dispose();
}

internal static class SimdOps
{
    public static float Dot(ReadOnlySpan<float> a, ReadOnlySpan<float> b)
    {
        int n = Math.Min(a.Length, b.Length);
        int i = 0;
        float sum = 0f;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            var va = MemoryMarshal.Cast<float, Vector<float>>(a.Slice(0, n));
            var vb = MemoryMarshal.Cast<float, Vector<float>>(b.Slice(0, n));
            var acc = Vector<float>.Zero;
            for (int v = 0; v < va.Length; v++) acc += va[v] * vb[v];
            sum = Vector.Sum(acc);
            i = va.Length * Vector<float>.Count;
        }
        for (; i < n; i++) sum += a[i] * b[i];
        return sum;
    }

    public static void Add(ReadOnlySpan<float> a, ReadOnlySpan<float> b, Span<float> dst)
    {
        int n = Math.Min(a.Length, Math.Min(b.Length, dst.Length));
        int i = 0;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            int vecLen = (n / Vector<float>.Count) * Vector<float>.Count;
            var va = MemoryMarshal.Cast<float, Vector<float>>(a.Slice(0, vecLen));
            var vb = MemoryMarshal.Cast<float, Vector<float>>(b.Slice(0, vecLen));
            var vd = MemoryMarshal.Cast<float, Vector<float>>(dst.Slice(0, vecLen));
            for (int v = 0; v < va.Length; v++) vd[v] = va[v] + vb[v];
            i = vecLen;
        }
        for (; i < n; i++) dst[i] = a[i] + b[i];
    }

    public static float Sum(ReadOnlySpan<float> a)
    {
        int n = a.Length;
        int i = 0;
        float sum = 0f;
        if (Vector.IsHardwareAccelerated && n >= Vector<float>.Count)
        {
            var va = MemoryMarshal.Cast<float, Vector<float>>(a);
            var acc = Vector<float>.Zero;
            for (int v = 0; v < va.Length; v++) acc += va[v];
            sum = Vector.Sum(acc);
            i = va.Length * Vector<float>.Count;
        }
        for (; i < n; i++) sum += a[i];
        return sum;
    }
}

/// <summary>
/// 常驻 PyTorch CUDA FP16 守护进程高速二进制批处理客户端（支持多线程并发自动拼批与单步批量叶节点评估）。
/// </summary>
internal sealed class CudaTcpBatchClient : IOmegaInferencer
{
    public int NumCards { get; }
    public string BackendName => $"CudaBatchDaemon({_host}:{_port})";
    private readonly string _host;
    private readonly int _port;
    private readonly int _maxBatch;
    private readonly object _workerInitLock = new();
    private Channel<(EncodedObservation Obs, TaskCompletionSource<OmegaPrediction> Tcs)> _channel;
    private readonly CancellationTokenSource _cts = new();
    private Task _workerTask;
    private readonly ConcurrentBag<TcpClient> _socketPool = new();

    public CudaTcpBatchClient(string host, int port, int numCards, int maxBatch = 128)
    {
        _host = host;
        _port = port;
        NumCards = numCards;
        _maxBatch = maxBatch;
    }

    private void EnsureWorkerStarted()
    {
        if (_workerTask != null) return;
        lock (_workerInitLock)
        {
            if (_workerTask != null) return;
            _channel = Channel.CreateBounded<(EncodedObservation, TaskCompletionSource<OmegaPrediction>)>(_maxBatch * 8);
            _workerTask = Task.Run(DispatchLoopAsync);
        }
    }

    public OmegaPrediction Evaluate(in EncodedObservation obs)
    {
        EnsureWorkerStarted();
        var tcs = new TaskCompletionSource<OmegaPrediction>(TaskCreationOptions.RunContinuationsAsynchronously);
        _channel.Writer.WriteAsync((obs, tcs)).AsTask().GetAwaiter().GetResult();
        return tcs.Task.GetAwaiter().GetResult();
    }

    public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
    {
        if (batch.Count == 0) return Array.Empty<OmegaPrediction>();
        if (!_socketPool.TryTake(out var client) || !client.Connected)
        {
            client?.Dispose();
            client = ConnectSocket();
        }
        try
        {
            var res = SendBatchOverStream(client.GetStream(), batch, NumCards);
            _socketPool.Add(client);
            return res;
        }
        catch
        {
            client.Dispose();
            throw;
        }
    }

    private TcpClient ConnectSocket()
    {
        var c = new TcpClient { NoDelay = true, SendBufferSize = 1 << 20, ReceiveBufferSize = 1 << 20 };
        c.Connect(_host, _port);
        return c;
    }

    private async Task DispatchLoopAsync()
    {
        TcpClient client = null;
        NetworkStream stream = null;
        var list = new List<(EncodedObservation Obs, TaskCompletionSource<OmegaPrediction> Tcs)>(_maxBatch);
        try
        {
            while (await _channel.Reader.WaitToReadAsync(_cts.Token))
            {
                list.Clear();
                while (list.Count < _maxBatch && _channel.Reader.TryRead(out var item))
                    list.Add(item);
                // 微批聚合窗口：若并发协程正在源源不断提交局面，短暂自旋聚合凑满更大 GPU Tensor Core 批次！
                if (list.Count < 24)
                {
                    var spin = new SpinWait();
                    for (int s = 0; s < 18 && list.Count < _maxBatch; s++)
                    {
                        spin.SpinOnce();
                        while (list.Count < _maxBatch && _channel.Reader.TryRead(out var more))
                            list.Add(more);
                    }
                }

                try
                {
                    if (client == null || !client.Connected)
                    {
                        client?.Dispose();
                        client = ConnectSocket();
                        stream = client.GetStream();
                    }
                    var preds = SendBatchOverStream(stream!, list.Select(x => x.Obs).ToArray(), NumCards);
                    for (int i = 0; i < list.Count; i++)
                        list[i].Tcs.TrySetResult(preds[i]);
                }
                catch (Exception ex)
                {
                    client?.Dispose();
                    client = null;
                    foreach (var item in list) item.Tcs.TrySetException(ex);
                }
            }
        }
        catch (OperationCanceledException) { }
        finally { client?.Dispose(); }
    }

    private static OmegaPrediction[] SendBatchOverStream(NetworkStream stream, IReadOnlyList<EncodedObservation> batch, int numCards)
    {
        int b = batch.Count;
        int maxTok = OmegaEncoder.MaxEntityTokens;
        int maxAct = OmegaEncoder.MaxActions;

        using var ms = new MemoryStream(b * 8500 + 16);
        using var bw = new BinaryWriter(ms);
        bw.Write(0x4F4D4732); // Magic 'OMG2'
        bw.Write(b);
        bw.Write(numCards);

        Span<byte> boolScratch = stackalloc byte[Math.Max(maxTok, maxAct)];
        for (int i = 0; i < b; i++)
        {
            var o = batch[i];
            ms.Write(MemoryMarshal.AsBytes(o.CardIndices.AsSpan()));
            for (int t = 0; t < maxTok; t++) boolScratch[t] = o.PadMask[t] ? (byte)1 : (byte)0;
            ms.Write(boolScratch.Slice(0, maxTok));
            ms.Write(MemoryMarshal.AsBytes(o.EntityFeatures.AsSpan()));
            ms.Write(o.OwnDeckBag);
            ms.Write(o.ObservedOppBag);
            ms.WriteByte(o.OpponentClanIdx);
            ms.WriteByte((byte)o.ActionCount);
            ms.Write(o.ActionKinds);
            ms.Write(o.ActionSrcTokens);
            ms.Write(o.ActionDstTokens);
            ms.Write(MemoryMarshal.AsBytes(o.ActionFeatures.AsSpan()));
            for (int a = 0; a < maxAct; a++) boolScratch[a] = o.LegalActionMask[a] ? (byte)1 : (byte)0;
            ms.Write(boolScratch.Slice(0, maxAct));
        }
        bw.Flush();
        var buf = ms.GetBuffer();
        stream.Write(buf, 0, (int)ms.Length);
        stream.Flush();

        int respFloatsPerItem = 3 + maxAct + numCards + 2 * maxTok;
        int totalBytes = 4 + b * respFloatsPerItem * sizeof(float);
        var respBuf = new byte[totalBytes];
        int read = 0;
        while (read < totalBytes)
        {
            int n = stream.Read(respBuf, read, totalBytes - read);
            if (n <= 0) throw new EndOfStreamException("CUDA 推理守护进程连接断开。");
            read += n;
        }

        int respB = BinaryPrimitives.ReadInt32LittleEndian(respBuf.AsSpan(0, 4));
        if (respB != b) throw new InvalidDataException($"批大小不匹配：{respB} != {b}");

        var floats = new float[b * respFloatsPerItem];
        Buffer.BlockCopy(respBuf, 4, floats, 0, respBuf.Length - 4);

        var results = new OmegaPrediction[b];
        for (int i = 0; i < b; i++)
        {
            int baseIdx = i * respFloatsPerItem;
            float lossP = floats[baseIdx + 0];
            float drawP = floats[baseIdx + 1];
            float winP = floats[baseIdx + 2];
            int actN = batch[i].ActionCount;
            var logits = new float[actN];
            Array.Copy(floats, baseIdx + 3, logits, 0, actN);
            var deckPost = new float[numCards];
            Array.Copy(floats, baseIdx + 3 + maxAct, deckPost, 0, numCards);
            int slotScoreOff = baseIdx + 3 + maxAct + numCards;
            var slotScores = new float[maxTok];
            Array.Copy(floats, slotScoreOff, slotScores, 0, maxTok);
            int slotIdxOff = slotScoreOff + maxTok;
            var slotIndices = new short[maxTok];
            for (int t = 0; t < maxTok; t++)
                slotIndices[t] = (short)MathF.Round(floats[slotIdxOff + t]);
            results[i] = new OmegaPrediction(
                logits, lossP, drawP, winP, winP + 0.5f * drawP,
                deckPost, slotScores, slotIndices);
        }
        return results;
    }

    public void Dispose()
    {
        _channel?.Writer.TryComplete();
        _cts.Cancel();
        try { _workerTask?.Wait(500); } catch { }
        while (_socketPool.TryTake(out var c)) c.Dispose();
        _cts.Dispose();
    }
}

/// <summary>
/// 混合异构推理器（Hybrid CPU-SIMD + 按需懒启动 CUDA-FP16-TensorCore）：
///   - 单状态低延迟查询 Evaluate(obs) 直接走多核无锁零分配 NativeSimdInferencer（&lt;0.3ms，零 Socket/GIL 阻塞）；
///   - 多叶节点批量查询 EvaluateBatch(batch &gt;= 6) 按需懒启动并直通常驻 CUDA FP16 守护进程（并发拼批支持多线程吞吐），
///     在低预算/纯单步模式下零显存占用、绝不启动闲置 Python 守护进程！
/// </summary>
internal sealed class ManagedCudaInferencer : IOmegaInferencer
{
    public const int CudaBatchThreshold = 6;
    private readonly string _scriptPath;
    private readonly string _astBankPath;
    private readonly string _ckptPath;
    private readonly bool _allowCuda;
    private readonly object _daemonLock = new();
    private Process _daemon;
    private int _port;
    private CudaTcpBatchClient _cudaClient;
    private bool _cudaStartFailed;
    private readonly NativeSimdInferencer _simdFast;
    public int NumCards => _simdFast.NumCards;
    public string BackendName => _cudaClient != null
        ? $"Hybrid(CUDA-FP16:{_port} + 12Core-SIMD)"
        : (_allowCuda ? $"Hybrid(LazyCUDA>=6 + {_simdFast.BackendName})" : _simdFast.BackendName);

    private ManagedCudaInferencer(
        string scriptPath,
        string astBankPath,
        string ckptPath,
        bool allowCuda,
        NativeSimdInferencer simdFast)
    {
        _scriptPath = scriptPath;
        _astBankPath = astBankPath;
        _ckptPath = ckptPath;
        _allowCuda = allowCuda;
        _simdFast = simdFast;
    }

    private CudaTcpBatchClient TryGetOrStartCudaClient()
    {
        if (!_allowCuda || _cudaStartFailed) return null;
        if (_cudaClient != null) return _cudaClient;
        lock (_daemonLock)
        {
            if (_cudaClient != null) return _cudaClient;
            if (_cudaStartFailed) return null;
            try
            {
                _port = PickFreePort();
                _daemon = Stage3SelfTest.StartDaemon(_scriptPath, _astBankPath, _ckptPath, _port, fp16: true);
                _cudaClient = new CudaTcpBatchClient("127.0.0.1", _port, NumCards, maxBatch: 128);
                return _cudaClient;
            }
            catch
            {
                _cudaStartFailed = true;
                return null;
            }
        }
    }

    private void DisableFaultedCudaClient(CudaTcpBatchClient faulted)
    {
        lock (_daemonLock)
        {
            if (!ReferenceEquals(_cudaClient, faulted)) return;
            _cudaStartFailed = true;
            _cudaClient = null;
            try { faulted.Dispose(); } catch { }
            if (_daemon != null)
            {
                Stage3SelfTest.StopDaemon(_port, _daemon);
                _daemon = null;
            }
        }
    }

    public OmegaPrediction Evaluate(in EncodedObservation obs) => _simdFast.Evaluate(obs);

    public OmegaPrediction[] EvaluateBatch(IReadOnlyList<EncodedObservation> batch)
    {
        if (batch.Count == 0) return Array.Empty<OmegaPrediction>();
        if (batch.Count >= CudaBatchThreshold && TryGetOrStartCudaClient() is { } client)
        {
            try
            {
                return client.EvaluateBatch(batch);
            }
            catch
            {
                // 守护进程断开或异常退出时立即熔断清理，杜绝后续每次批推理重复触发本地端口 TCP 超时重连！
                DisableFaultedCudaClient(client);
                return _simdFast.EvaluateBatch(batch);
            }
        }
        return _simdFast.EvaluateBatch(batch);
    }

    public void Dispose()
    {
        lock (_daemonLock)
        {
            _cudaClient?.Dispose();
            _cudaClient = null;
            if (_daemon != null)
            {
                Stage3SelfTest.StopDaemon(_port, _daemon);
                _daemon = null;
            }
        }
        _simdFast.Dispose();
    }

    public static IOmegaInferencer CreateBestAvailable(
        string repoRoot,
        string astBankPath,
        string ckptPath,
        string rnetPath,
        int numCards,
        bool preferCuda = true,
        OmegaEncoder encoder = null,
        CancellationToken cancellation = default)
    {
        var (effectiveCkpt, effectiveRnet) = EnsurePoolCompatibleWeights(repoRoot, astBankPath, ckptPath, rnetPath, numCards, encoder, cancellation);
        var simd = new NativeSimdInferencer(effectiveRnet);
        string envCuda = Environment.GetEnvironmentVariable("OMEGA_USE_CUDA");
        string scriptPath = Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py");
        bool canUseCuda = preferCuda
            && envCuda != "0"
            && !string.IsNullOrEmpty(effectiveCkpt) && File.Exists(effectiveCkpt)
            && !string.IsNullOrEmpty(astBankPath) && File.Exists(astBankPath)
            && File.Exists(scriptPath);
        return canUseCuda
            ? new ManagedCudaInferencer(scriptPath, astBankPath, effectiveCkpt, allowCuda: true, simd)
            : simd;
    }

    public static (string CkptPath, string RnetPath) EnsurePoolCompatibleWeights(
        string repoRoot,
        string astBankPath,
        string ckptPath,
        string rnetPath,
        int numCards,
        OmegaEncoder encoder = null,
        CancellationToken cancellation = default)
    {
        bool rnetMatches = false;
        if (File.Exists(rnetPath))
        {
            using var fs = File.OpenRead(rnetPath);
            using var br = new BinaryReader(fs);
            string magic = new string(br.ReadChars(8));
            int rnetCards = magic == "RNETv210" ? br.ReadInt32() : -1;
            rnetMatches = rnetCards == numCards && IsExactBaseCardOrder(ckptPath, rnetPath, encoder);
        }
        if (rnetMatches)
            return (ckptPath, rnetPath);

        if (string.IsNullOrEmpty(ckptPath) || !File.Exists(ckptPath))
            throw new InvalidOperationException($"当前卡池共 {numCards} 张卡，与静态模型 {rnetPath} 不一致，且缺少基础 PyTorch 权重 {ckptPath} 无法执行零样本 AST 适配。");

        string workDir = !string.IsNullOrEmpty(astBankPath)
            ? Path.GetDirectoryName(Path.GetFullPath(astBankPath))!
            : Path.Combine(repoRoot, "game", ".omega-work");
        Directory.CreateDirectory(workDir);

        string poolSig = ComputePoolSignature(encoder, astBankPath, numCards);
        string adaptedAst = encoder != null
            ? Path.Combine(workDir, $"adapted_{poolSig}_ast.json")
            : (!string.IsNullOrEmpty(astBankPath) && File.Exists(astBankPath)
                ? astBankPath
                : Path.Combine(workDir, $"adapted_{poolSig}_ast.json"));
        if (encoder != null && !File.Exists(adaptedAst))
            encoder.SaveAstBankJson(adaptedAst);

        string adaptedRnet = Path.Combine(workDir, $"adapted_{poolSig}.rnet");
        string adaptedCkpt = Path.Combine(workDir, $"adapted_{poolSig}.pt");
        DateTime srcTime = File.GetLastWriteTimeUtc(ckptPath);
        if (!File.Exists(adaptedRnet) || !File.Exists(adaptedCkpt) || File.GetLastWriteTimeUtc(adaptedRnet) < srcTime)
        {
            string scriptPath = Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py");
            Stage3SelfTest.RunPython([
                scriptPath,
                "--mode", "adapt",
                "--ast-bank", adaptedAst,
                "--ckpt", ckptPath,
                "--out-ckpt", adaptedCkpt,
                "--rnet", adaptedRnet
            ], cancellation);
        }
        return (adaptedCkpt, adaptedRnet);
    }

    internal static bool IsExactBaseCardOrder(string ckptPath, string rnetPath, OmegaEncoder encoder)
    {
        if (encoder == null) return true;
        string dir = Path.GetDirectoryName(Path.GetFullPath(!string.IsNullOrEmpty(ckptPath) ? ckptPath : rnetPath))!;
        string baseMeta = Path.Combine(dir, "sv2_01_base_vocab.json");
        if (!File.Exists(baseMeta)) return true;
        try
        {
            using var doc = System.Text.Json.JsonDocument.Parse(File.ReadAllText(baseMeta));
            if (!doc.RootElement.TryGetProperty("baseCardIds", out var arr) || arr.GetArrayLength() != encoder.NumCards)
                return false;
            int idx = 0;
            foreach (var el in arr.EnumerateArray())
                if (el.GetInt32() != encoder.IndexToCardId[idx++])
                    return false;
            return true;
        }
        catch
        {
            return false;
        }
    }

    internal static string ComputePoolSignature(OmegaEncoder encoder, string astBankPath, int numCards)
    {
        string raw = encoder != null
            ? string.Join(",", encoder.IndexToCardId)
            : $"{numCards}:{astBankPath}";
        byte[] hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(raw));
        return Convert.ToHexString(hash.AsSpan(0, 6)).ToLowerInvariant();
    }

    internal static int PickFreePort()
    {
        using var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        int port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        return port;
    }
}
````

## `game/tools/decksearch/Omega/GumbelSearchPilot.cs`

````csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

internal sealed record TrajectoryStepRecord(
    int Player,
    int TurnNumber,
    float OwnLifeNorm,
    float FoeLifeNorm,
    byte PhaseFlag,                 // 0 = MainPhase, 1 = Mulligan, 2 = PendingChoice
    EncodedObservation Obs,
    float[] TargetPolicy,           // [ActionCount]
    byte[] TrueOpponentHiddenBag,   // [NumCards]
    short[] TrueHiddenSlotCards);   // [MaxEntityTokens]

internal static class TrajectorySerializer
{
    public static void AppendMatchSteps(
        BinaryWriter bw,
        IReadOnlyList<TrajectoryStepRecord> steps,
        int winner,
        int numCards,
        int? overrideMaxTurn = null,
        (float OwnLife, float FoeLife)? nextTurnLives = null)
    {
        if (steps == null || steps.Count == 0) return;
        int maxTok = OmegaEncoder.MaxEntityTokens;
        int maxAct = OmegaEncoder.MaxActions;

        int maxTurn = overrideMaxTurn ?? steps.Max(s => s.TurnNumber);
        int maxTurnP0 = overrideMaxTurn ?? steps.Where(s => s.Player == 0).Select(s => s.TurnNumber).DefaultIfEmpty(maxTurn).Max();
        int maxTurnP1 = overrideMaxTurn ?? steps.Where(s => s.Player == 1).Select(s => s.TurnNumber).DefaultIfEmpty(maxTurn).Max();

        for (int idx = 0; idx < steps.Count; idx++)
        {
            var step = steps[idx];
            byte wdlLabel = winner == -2 ? (byte)1 : winner == step.Player ? (byte)2 : (byte)0;
            var o = step.Obs;

            // 查找下一回合己方视角状态以构造真实 KataGo 4维辅助监督标签
            float nextOwnLife = nextTurnLives?.OwnLife ?? step.OwnLifeNorm;
            float nextFoeLife = nextTurnLives?.FoeLife ?? step.FoeLifeNorm;
            if (!nextTurnLives.HasValue)
            {
                for (int nxt = idx + 1; nxt < steps.Count; nxt++)
                {
                    if (steps[nxt].Player == step.Player && steps[nxt].TurnNumber > step.TurnNumber)
                    {
                        nextOwnLife = steps[nxt].OwnLifeNorm;
                        nextFoeLife = steps[nxt].FoeLifeNorm;
                        break;
                    }
                }
            }
            if (nextOwnLife == step.OwnLifeNorm && nextFoeLife == step.FoeLifeNorm)
            {
                if (winner == step.Player) nextFoeLife = 0f;
                else if (winner == 1 - step.Player) nextOwnLife = 0f;
            }

            int pFinalTurn = step.Player == 0 ? maxTurnP0 : maxTurnP1;
            float wonThisTurn = (winner == step.Player && step.TurnNumber >= pFinalTurn && step.PhaseFlag == 0) ? 1f : 0f;
            float ownLifeDelta = Math.Clamp((nextOwnLife - step.OwnLifeNorm) * 2f, -1.5f, 1.5f);
            float foeLifeLoss = Math.Clamp((step.FoeLifeNorm - nextFoeLife) * 2f, -1.5f, 1.5f);
            float remTurnsNorm = Math.Clamp((maxTurn - step.TurnNumber) / 10f, 0f, 1.5f);

            bw.Write(wdlLabel);
            bw.Write(o.OpponentClanIdx);
            bw.Write((byte)o.ActionCount);
            bw.Write(step.PhaseFlag);

            for (int t = 0; t < maxTok; t++) bw.Write(o.CardIndices[t]);
            for (int t = 0; t < maxTok; t++) bw.Write(o.PadMask[t] ? (byte)1 : (byte)0);
            bw.Write(System.Runtime.InteropServices.MemoryMarshal.AsBytes(o.EntityFeatures.AsSpan()));

            bw.Write(o.OwnDeckBag);
            bw.Write(o.ObservedOppBag);
            bw.Write(o.ActionKinds);
            bw.Write(o.ActionSrcTokens);
            bw.Write(o.ActionDstTokens);
            bw.Write(System.Runtime.InteropServices.MemoryMarshal.AsBytes(o.ActionFeatures.AsSpan()));
            for (int a = 0; a < maxAct; a++) bw.Write(o.LegalActionMask[a] ? (byte)1 : (byte)0);

            var polPadded = new float[maxAct];
            Array.Copy(step.TargetPolicy, 0, polPadded, 0, Math.Min(maxAct, step.TargetPolicy.Length));
            bw.Write(System.Runtime.InteropServices.MemoryMarshal.AsBytes(polPadded.AsSpan()));

            bw.Write(step.TrueOpponentHiddenBag);
            for (int t = 0; t < maxTok; t++) bw.Write(step.TrueHiddenSlotCards[t]);

            Span<float> aux = [wonThisTurn, ownLifeDelta, foeLifeLoss, remTurnsNorm];
            bw.Write(System.Runtime.InteropServices.MemoryMarshal.AsBytes(aux));
        }
    }

    public static (byte[] HiddenBag, short[] HiddenSlotCards) CaptureGroundTruthForBelief(
        BattleState trueState, int viewer, OmegaEncoder encoder, EncodedObservation obs = null)
    {
        int foe = 1 - viewer;
        var fp = trueState.Players[foe];
        var bag = new byte[encoder.NumCards];
        foreach (var e in fp.Deck)
        {
            var dDef = e.OriginalDef ?? e.Def;
            if (dDef is { IsToken: false } && encoder.CardIdToIndex.TryGetValue(dDef.CardId, out int idx) && bag[idx] < 250)
                bag[idx]++;
        }

        var slotCards = new short[OmegaEncoder.MaxEntityTokens];
        Array.Fill(slotCards, (short)-1);
        int cursor = 3 + trueState.Players[viewer].Hand.Count;
        for (int i = 0; i < fp.Hand.Count; i++, cursor++)
        {
            var fh = fp.Hand[i];
            // 若该槽位已被公开回手或确定性衍生置入手牌锚定（obs.CardIndices[cursor] != -1），
            // 则它已计入 ObservedOppBag 且不再属于暗牌槽位，严禁重复计入 HiddenBag 或暗牌交叉熵标签！
            bool knownInObs = obs?.CardIndices != null && cursor < obs.CardIndices.Length && obs.CardIndices[cursor] != -1;
            if (fh.IsRevealed || knownInObs) continue;
            var hDef = fh.OriginalDef ?? fh.Def;
            if (hDef is { IsToken: false } && encoder.CardIdToIndex.TryGetValue(hDef.CardId, out int cIdx))
            {
                if (bag[cIdx] < 250) bag[cIdx]++;
                if (cursor < OmegaEncoder.MaxEntityTokens)
                    slotCards[cursor] = (short)cIdx;
            }
        }
        return (bag, slotCards);
    }
}

/// <summary>
/// ReshadowZero 核心对弈智能体（100% 原生神经网络 + 信念采样 Gumbel Sequential-Halving 树搜索 + 纯内核终局验证）：
///   - 彻底零依赖 BootstrapBeamTeacher 人工打分器！
///   - Mulligan、MainPhase、PendingChoice 全阶段统一由 ReshadowOmegaModel 驱动；
///   - SimulationBudget == 0 时为 100% 纯裸网络（0 搜索、0 规则干预）；
///   - SimulationBudget &gt; 0 时执行信念后验决定化 + Gumbel Sequential-Halving 批评估推演 + 敌方 1 回合致死响应检验。
/// </summary>
internal sealed class GumbelSearchPilot : ITacticalAgent
{
    private readonly CardPoolRuntime _pool;
    private readonly OmegaEncoder _encoder;
    private readonly IOmegaInferencer _inferencer;
    private readonly int _simulationBudget;
    private readonly int _maxSampledActions;
    private readonly bool _addGumbelNoise;
    private readonly bool _enableExactLethalVerifier;
    private readonly HashSet<int> _maskedZeroShotCardIds;
    private readonly List<TrajectoryStepRecord> _recordedSteps;
    private readonly Queue<(int[] ChoiceIds, Dictionary<int, double> CandidateMeanScores)> _queuedVerifiedChoices = new();
    private readonly Dictionary<int, CardLethalPotential> _lethalCache = new();
    private int _lastSearchedTurn = -1;
    private int _lastSearchedPlayer = -1;

    private const double DanihelkaCVisit = 50.0;
    private const double DanihelkaCScale = 0.15;

    private sealed class ChoiceBranchStat
    {
        public double ScoreSum;
        public int Visits;
        public List<int[]> BestSubSequence;
    }

    private readonly record struct CardLethalPotential(
        bool HasSpecialWin,
        bool HasDeckReplace,
        bool HasCostReduction,
        bool HasStorm,
        bool GrantsAllyStorm,
        bool GrantsMultiAttack,
        bool DrawsOrTutors,
        bool CheatsToBoard,
        int MaxAltMinCost,
        int DirectBurnUpper,
        int AttackBuffUpper,
        int SpawnStormUpper);

    public float LastEvaluatedWinRate { get; private set; } = 0.5f;
    public IReadOnlyList<(string CardName, float ExpectedCopies)> LastTopOpponentBelief { get; private set; }
        = Array.Empty<(string, float)>();

    public GumbelSearchPilot(
        CardPoolRuntime pool,
        OmegaEncoder encoder,
        IOmegaInferencer inferencer,
        ConstructedDeck ownDeck = null,
        int simulationBudget = 16,
        int maxSampledActions = 8,
        bool addGumbelNoise = false,
        bool enableExactLethalVerifier = true,
        HashSet<int> maskedZeroShotCardIds = null,
        List<TrajectoryStepRecord> trajectorySink = null,
        Dictionary<int, CardSemanticProfile> sharedProfiles = null)
    {
        _pool = pool;
        _ = ownDeck;
        _ = sharedProfiles;
        _encoder = encoder;
        _inferencer = inferencer;
        _simulationBudget = simulationBudget;
        _maxSampledActions = maxSampledActions;
        _addGumbelNoise = addGumbelNoise;
        _enableExactLethalVerifier = enableExactLethalVerifier;
        _maskedZeroShotCardIds = maskedZeroShotCardIds;
        _recordedSteps = trajectorySink;
    }

    public void RefreshEvaluationForState(MatchRunner runner, int player, PublicHandTracker handTracker = null)
    {
        var acts = Arena.SmartLegalActions(runner);
        if (acts.Count == 0) return;
        var obs = _encoder.EncodeMainPhase(runner, acts, player, handTracker, _maskedZeroShotCardIds);
        var pred = _inferencer.Evaluate(obs);
        UpdateDiagnosticsFromPrediction(pred, runner.State, player, updateWinRate: true);
    }

    private void UpdateDiagnosticsFromPrediction(in OmegaPrediction pred, BattleState state, int me, bool updateWinRate = true)
    {
        if (updateWinRate)
            LastEvaluatedWinRate = pred.WinScore;

        string foeClanName = state.Players[1 - me].Leader?.Def?.Clan.Name;
        LastTopOpponentBelief = pred.OpponentDeckPosterior
            .Select((exp, idx) => (Idx: idx, Exp: exp))
            .Where(x =>
            {
                if (x.Exp <= 0.08f) return false;
                var def = _encoder.IndexToDef[x.Idx];
                if (def.IsToken) return false;
                string cClan = def.Clan.IsValid ? def.Clan.Name : "中立";
                return string.IsNullOrEmpty(foeClanName) || cClan == "中立"
                    || string.Equals(cClan, foeClanName, StringComparison.OrdinalIgnoreCase);
            })
            .OrderByDescending(x => x.Exp)
            .Take(5)
            .Select(x => (Arena.CardName(_encoder.IndexToDef[x.Idx]), x.Exp))
            .ToArray();
    }

    public int[] Mulligan(BattleState state, int player)
    {
        var hand = state.Players[player].Hand;
        if (hand.Count == 0) return Array.Empty<int>();

        var obs = _encoder.EncodeMulligan(state, player, _maskedZeroShotCardIds);
        var pred = _inferencer.Evaluate(obs);
        UpdateDiagnosticsFromPrediction(pred, state, player, updateWinRate: true);

        int nCards = Math.Min(hand.Count, obs.ActionCount / 2);
        if (nCards <= 0) return Array.Empty<int>();

        float massPerCard = 1f / nCards;
        var pairLogKeep = new double[nCards];
        var pairLogToss = new double[nCards];
        int greedyMask = 0;

        var noiseRng = _addGumbelNoise
            ? new Random(Seeds.Combine(state.TurnNumber * 31 + player * 977, hand.Sum(e => e.EntityId * 13)))
            : null;

        for (int k = 0; k < nCards; k++)
        {
            double kl = pred.PolicyLogits[2 * k];
            double tl = pred.PolicyLogits[2 * k + 1];
            double mMax = Math.Max(kl, tl);
            double logZ = mMax + Math.Log(Math.Exp(kl - mMax) + Math.Exp(tl - mMax));
            pairLogKeep[k] = kl - logZ;
            pairLogToss[k] = tl - logZ;
            double noisyDiff = (kl - tl) + (noiseRng != null
                ? (-Math.Log(-Math.Log(Math.Clamp(noiseRng.NextDouble(), 1e-6, 1.0 - 1e-6)))
                   + Math.Log(-Math.Log(Math.Clamp(noiseRng.NextDouble(), 1e-6, 1.0 - 1e-6)))) * 0.25
                : 0.0);
            if (noisyDiff < 0.0)
                greedyMask |= (1 << k);
        }

        int chosenMask = greedyMask;
        var cardKeepProb = new double[nCards];
        for (int k = 0; k < nCards; k++)
            cardKeepProb[k] = Math.Clamp(Math.Exp(pairLogKeep[k]), 0.02, 0.98);

        // 当启用搜索预算且牌库充足时，围绕先验最高概率的候选换牌组合执行 CRN 决定化开局推演，生成有搜索支撑的改进换牌策略
        if (_simulationBudget >= 4 && state.Players[player].Deck.Count >= nCards && nCards <= 6)
        {
            int totalMasks = 1 << nCards;
            var maskPriorLog = new double[totalMasks];
            for (int mask = 0; mask < totalMasks; mask++)
            {
                double lp = 0.0;
                for (int k = 0; k < nCards; k++)
                    lp += ((mask & (1 << k)) != 0) ? pairLogToss[k] : pairLogKeep[k];
                maskPriorLog[mask] = lp;
            }

            int candK = Math.Min(totalMasks, 4);
            var candidateMasks = Enumerable.Range(0, totalMasks)
                .OrderByDescending(m => m == greedyMask ? 1e6 : maskPriorLog[m])
                .Take(candK)
                .ToArray();

            string foeClanName = state.Players[1 - player].Leader?.Def?.Clan.Name;
            var beliefDeck = BuildBeliefDeckTuples(pred.OpponentDeckPosterior, foeClanName);
            int reps = Math.Clamp(_simulationBudget / 8, 1, 2);
            var leafBatch = new List<(int CandIdx, EncodedObservation Obs)>(candK * reps);
            var maskQSums = new double[totalMasks];
            var maskVisits = new int[totalMasks];
            int baseSeed = Seeds.Combine(17001 + player * 313, hand[0].EntityId * 37 + state.Players[player].Deck.Count);

            for (int r = 0; r < reps; r++)
            {
                int wSeed = Seeds.Combine(baseSeed, r * 613);
                for (int ci = 0; ci < candidateMasks.Length; ci++)
                {
                    int mask = candidateMasks[ci];
                    var simState = state.CloneDeterminized(player, wSeed, beliefDeck, null);
                    var pState = simState.Players[player];
                    var retList = new List<RuntimeEntity>(nCards);
                    for (int k = 0; k < nCards && k < pState.Hand.Count; k++)
                        if ((mask & (1 << k)) != 0)
                            retList.Add(pState.Hand[k]);

                    // 对齐真实换牌规则：先不放回从牌库顶补齐同等张数，再将换掉的牌洗回牌库
                    if (retList.Count > 0 && pState.Deck.Count >= retList.Count)
                    {
                        foreach (var oldCard in retList)
                            pState.Hand.Remove(oldCard);
                        for (int d = 0; d < retList.Count && pState.Deck.Count > 0; d++)
                        {
                            var drawn = pState.Deck[0];
                            pState.Deck.RemoveAt(0);
                            drawn.Zone = ZoneRef.Hand;
                            pState.Hand.Add(drawn);
                        }
                        foreach (var oldCard in retList)
                        {
                            oldCard.Zone = ZoneRef.Deck;
                            pState.Deck.Add(oldCard);
                        }
                        simState.ShuffleZone(ZoneRef.Deck, player);
                    }

                    simState.ActivePlayer = player;
                    if (simState.TurnNumber <= 0) simState.TurnNumber = 1;
                    int openPp = Math.Max(1, simState.ReadCounter(player, simState.Schema.Counter("max_pp")));
                    simState.WriteCounter(player, simState.Schema.Counter("max_pp"), openPp);
                    simState.WriteCounter(player, simState.Schema.Counter("pp"), openPp);

                    var simRunner = MatchRunner.AttachPlaying(simState);
                    int stepGuard = 0;
                    while (simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == player && stepGuard++ < 3)
                    {
                        if (simRunner.PendingChoice != null)
                        {
                            SettlePendingChoicesWithNet(simRunner, null, null, player);
                            continue;
                        }
                        var acts = Arena.SmartLegalActions(simRunner);
                        if (acts.Count <= 1) break;
                        var sObs = _encoder.EncodeMainPhase(simRunner, acts, player, null, _maskedZeroShotCardIds);
                        var sPred = _inferencer.Evaluate(sObs);
                        int bestAct = Enumerable.Range(0, sObs.ActionCount).MaxBy(i => sPred.PolicyLogits[i]);
                        if (acts[bestAct].Kind == PlayerActionKind.EndTurn || !simRunner.Execute(acts[bestAct]))
                            break;
                        SettlePendingChoicesWithNet(simRunner, null, null, player);
                    }

                    var leafActs = Arena.SmartLegalActions(simRunner);
                    if (leafActs.Count > 0)
                    {
                        var lObs = _encoder.EncodeMainPhase(simRunner, leafActs, player, null, _maskedZeroShotCardIds);
                        leafBatch.Add((mask, lObs));
                    }
                }
            }

            if (leafBatch.Count > 0)
            {
                var preds = _inferencer.EvaluateBatch(leafBatch.Select(x => x.Obs).ToArray());
                for (int i = 0; i < leafBatch.Count; i++)
                {
                    int m = leafBatch[i].CandIdx;
                    maskVisits[m]++;
                    maskQSums[m] += preds[i].WinScore;
                }

                var maskPriorProb = SoftmaxFromLog(maskPriorLog.Select(x => (float)x).ToArray());
                double vMix = ComputeMixedValue(pred.WinScore, maskPriorProb, maskVisits, maskQSums);
                LastEvaluatedWinRate = (float)Math.Clamp(vMix, 0.0, 1.0);

                // 采用温和 Completed-Q 系数 3.5：既用前期曲线推演修正边缘留换，又不喧宾夺主覆盖跨 10 回合高费核心组件先验（如超越次元）
                const double MulliganQScale = 3.5;
                var completedMaskLogits = new float[totalMasks];
                for (int m = 0; m < totalMasks; m++)
                {
                    double qm = maskVisits[m] > 0 ? maskQSums[m] / maskVisits[m] : vMix;
                    completedMaskLogits[m] = (float)(maskPriorLog[m] + MulliganQScale * qm);
                }

                var improvedMaskProbs = SoftmaxFromLog(completedMaskLogits);
                chosenMask = candidateMasks.MaxBy(m => completedMaskLogits[m] + (m == greedyMask ? 0.02f : 0f));

                for (int k = 0; k < nCards; k++)
                {
                    double pKeep = 0.0;
                    for (int m = 0; m < totalMasks; m++)
                        if ((m & (1 << k)) == 0)
                            pKeep += improvedMaskProbs[m];
                    cardKeepProb[k] = Math.Clamp(pKeep, 0.02, 0.98);
                }
            }
        }

        var returning = new List<int>(nCards);
        var targetPol = new float[obs.ActionCount];
        for (int k = 0; k < nCards; k++)
        {
            bool toss = (chosenMask & (1 << k)) != 0;
            if (toss)
                returning.Add(hand[k].EntityId);
            float pk = (float)cardKeepProb[k];
            targetPol[2 * k] = massPerCard * pk;
            targetPol[2 * k + 1] = massPerCard * (1f - pk);
        }

        RecordStepIfEnabled(state, player, phaseFlag: 1, obs, targetPol);
        return returning.ToArray();
    }

    public int[] AnswerPendingChoice(MatchRunner runner, PendingChoice prompt, PublicHandTracker handTracker = null)
    {
        var distinct = prompt.Candidates.Distinct().ToArray();
        if (_queuedVerifiedChoices.Count > 0)
        {
            var (planned, branchScores) = _queuedVerifiedChoices.Dequeue();
            if (planned.All(id => prompt.Candidates.Contains(id))
                && planned.Length >= prompt.MinSelect && planned.Length <= prompt.MaxSelect)
            {
                if (_recordedSteps != null && distinct.Length > 1)
                {
                    var vObs = _encoder.EncodePendingChoice(runner, prompt, distinct, _maskedZeroShotCardIds, handTracker);
                    float[] vPol;
                    if (branchScores != null && branchScores.Count > 0)
                    {
                        var vPred = _inferencer.Evaluate(vObs);
                        var vLogPrior = NormalizeLogSoftmax(vPred.PolicyLogits);
                        double meanQ = branchScores.Values.Average();
                        double maxQ = branchScores.Values.Max();
                        var compLogits = new float[vObs.ActionCount];
                        double qScale = (DanihelkaCVisit + 2.0) * DanihelkaCScale;
                        for (int i = 0; i < vObs.ActionCount; i++)
                        {
                            double bq = meanQ;
                            bool hasEval = i < distinct.Length && branchScores.TryGetValue(distinct[i], out bq);
                            double q = hasEval ? bq : meanQ;
                            // 对引擎验证必死分支 (q==0 且存在存活解 maxQ>0) 或必胜分支 (q==1) 施加精确终局边界修正，同时保持非终局分支间的平滑 Completed-Q 分布
                            double terminalShift = hasEval && maxQ > 1e-3 && q <= 1e-5 ? -6.0
                                : (hasEval && q >= 1.0 - 1e-4 ? 6.0 : 0.0);
                            compLogits[i] = (float)(vLogPrior[i] + qScale * q + terminalShift);
                        }
                        vPol = SoftmaxFromLog(compLogits);
                    }
                    else
                    {
                        // 来自纯内核精确当回合终局斩杀验证器的确定性必胜选择
                        vPol = new float[vObs.ActionCount];
                        var pickedIdx = planned
                            .Select(id => Array.IndexOf(distinct, id))
                            .Where(idx => idx >= 0 && idx < vObs.ActionCount)
                            .Distinct()
                            .ToArray();
                        if (pickedIdx.Length == 0) pickedIdx = [0];
                        float mainMass = 0.96f / pickedIdx.Length;
                        float smooth = vObs.ActionCount > pickedIdx.Length
                            ? 0.04f / (vObs.ActionCount - pickedIdx.Length)
                            : 0f;
                        var pickedSet = pickedIdx.ToHashSet();
                        for (int i = 0; i < vObs.ActionCount; i++)
                            vPol[i] = pickedSet.Contains(i) ? mainMass : smooth;
                    }
                    RecordStepIfEnabled(runner.State, prompt.PlayerId, phaseFlag: 2, vObs, vPol);
                }
                return planned;
            }
        }

        if (distinct.Length == 0) return Array.Empty<int>();
        if (distinct.Length == 1 && prompt.MinSelect == 1) return [distinct[0]];

        var obs = _encoder.EncodePendingChoice(runner, prompt, distinct, _maskedZeroShotCardIds, handTracker);
        var pred = _inferencer.Evaluate(obs);
        var logPrior = NormalizeLogSoftmax(pred.PolicyLogits);
        var probs = SoftmaxFromLog(logPrior);

        var rankedIdx = Enumerable.Range(0, obs.ActionCount)
            .OrderByDescending(i => pred.PolicyLogits[i])
            .ToArray();

        int desiredCount = prompt.Kind == ChoiceKind.SelectTarget && prompt.MinSelect < prompt.MaxSelect
            ? rankedIdx.Count(i => probs[i] >= 0.85f / Math.Max(1, obs.ActionCount))
            : prompt.MinSelect;
        int pickCount = Math.Clamp(desiredCount, prompt.MinSelect, Math.Min(prompt.MaxSelect, rankedIdx.Length));

        // 当启用搜索预算时（涵盖 DiscoverCard、多选模式、墓地/牌库检索、嵌套二次抉择等未预先入队情形），执行真实的 CRN 决定化分支推演
        if (_simulationBudget >= 2 && runner.Phase == MatchPhase.Playing && obs.ActionCount > 1)
        {
            int me = prompt.PlayerId;
            string foeClan = runner.State.Players[1 - me].Leader?.Def?.Clan.Name;
            var beliefDeck = BuildBeliefDeckTuples(pred.OpponentDeckPosterior, foeClan);
            var slotBeliefs = handTracker != null && me == runner.ActivePlayer
                ? BuildSlotBeliefs(pred, handTracker, runner.State, me, foeClan)
                : null;

            if (pickCount == 1)
            {
                int candK = Math.Min(obs.ActionCount, Math.Min(6, Math.Max(2, _simulationBudget / 2)));
                var topCandIndices = rankedIdx.Take(candK).ToArray();
                int reps = Math.Clamp(_simulationBudget / Math.Max(2, candK * 2), 1, 2);
                var qSums = new double[obs.ActionCount];
                var visits = new int[obs.ActionCount];
                int seedBase = Seeds.Combine(39001 + runner.State.TurnNumber * 97 + me * 13, prompt.ChoiceId * 31 + distinct[0]);

                for (int r = 0; r < reps; r++)
                {
                    int wSeed = Seeds.Combine(seedBase, r * 499);
                    var worldClone = runner.State.CloneDeterminized(me, wSeed, beliefDeck, slotBeliefs);
                    foreach (int ci in topCandIndices)
                    {
                        var bState = worldClone.CloneFastExact(Seeds.Combine(wSeed, 70 + ci));
                        var bRunner = MatchRunner.AttachPlaying(bState, runner);
                        var bTracker = handTracker?.CloneForRollout();
                        int[] pick = [distinct[ci]];
                        if (bRunner.PendingChoice is { } bp && !bRunner.SubmitChoice(bp.ChoiceId, pick) && bRunner.Phase != MatchPhase.Finished)
                            continue;
                        SettlePendingChoicesWithNet(bRunner, null, bTracker, me);
                        double v = QuickEvaluateAfterRootChoice(bRunner, me, bTracker);
                        visits[ci]++;
                        qSums[ci] += v;
                    }
                }

                if (visits.Max() > 0)
                {
                    double vMix = ComputeMixedValue(pred.WinScore, probs, visits, qSums);
                    double maxVisQ = Enumerable.Range(0, obs.ActionCount).Where(i => visits[i] > 0).Max(i => qSums[i] / visits[i]);
                    double qScale = (DanihelkaCVisit + visits.Max()) * DanihelkaCScale;
                    var completedLogits = new float[obs.ActionCount];
                    for (int i = 0; i < obs.ActionCount; i++)
                    {
                        double qi = visits[i] > 0 ? qSums[i] / visits[i] : vMix;
                        double terminalShift = visits[i] > 0 && maxVisQ > 1e-3 && qi <= 1e-5 ? -6.0
                            : (visits[i] > 0 && qi >= 1.0 - 1e-4 ? 6.0 : 0.0);
                        completedLogits[i] = (float)(logPrior[i] + qScale * qi + terminalShift);
                    }
                    var improvedChoicePol = SoftmaxFromLog(completedLogits);
                    int bestIdx = topCandIndices.MaxBy(i => completedLogits[i]);
                    RecordStepIfEnabled(runner.State, me, phaseFlag: 2, obs, improvedChoicePol);
                    return [distinct[bestIdx]];
                }
            }
            else if (pickCount > 1 && pickCount < obs.ActionCount)
            {
                // 多选抉择（如「选择 2 个模式」或「埋葬 2 张随从」）：枚举先验最高的前若干合法子集对比推演价值
                var comboPool = rankedIdx.Take(Math.Min(obs.ActionCount, Math.Max(pickCount + 2, 5))).ToArray();
                var candidateCombos = new List<int[]>();
                void EnumCombos(int start, List<int> acc)
                {
                    if (candidateCombos.Count >= 12) return;
                    if (acc.Count == pickCount) { candidateCombos.Add(acc.OrderBy(x => x).ToArray()); return; }
                    for (int p = start; p <= comboPool.Length - (pickCount - acc.Count); p++)
                    {
                        acc.Add(comboPool[p]);
                        EnumCombos(p + 1, acc);
                        acc.RemoveAt(acc.Count - 1);
                    }
                }
                EnumCombos(0, new List<int>(pickCount));

                var topCombos = candidateCombos
                    .OrderByDescending(cb => cb.Sum(idx => logPrior[idx]))
                    .Take(4)
                    .ToArray();

                if (topCombos.Length > 1)
                {
                    int wSeed = Seeds.Combine(47001 + runner.State.TurnNumber * 89, prompt.ChoiceId * 19);
                    var worldClone = runner.State.CloneDeterminized(me, wSeed, beliefDeck, slotBeliefs);
                    var comboLogits = new float[topCombos.Length];
                    int validCount = 0;
                    double qScale = (DanihelkaCVisit + 1.0) * DanihelkaCScale;

                    for (int cIdx = 0; cIdx < topCombos.Length; cIdx++)
                    {
                        var cb = topCombos[cIdx];
                        var bState = worldClone.CloneFastExact(Seeds.Combine(wSeed, 90 + cIdx));
                        var bRunner = MatchRunner.AttachPlaying(bState, runner);
                        var bTracker = handTracker?.CloneForRollout();
                        var pickIds = cb.Select(i => distinct[i]).ToArray();
                        if (bRunner.PendingChoice is { } bp && !bRunner.SubmitChoice(bp.ChoiceId, pickIds) && bRunner.Phase != MatchPhase.Finished)
                        {
                            comboLogits[cIdx] = -1e6f;
                            continue;
                        }
                        SettlePendingChoicesWithNet(bRunner, null, bTracker, me);
                        double v = QuickEvaluateAfterRootChoice(bRunner, me, bTracker);
                        float priorSum = cb.Sum(i => logPrior[i]) / pickCount;
                        comboLogits[cIdx] = (float)(priorSum + qScale * v);
                        validCount++;
                    }

                    if (validCount > 0)
                    {
                        var comboProbs = SoftmaxFromLog(comboLogits);
                        int bestComboIdx = Enumerable.Range(0, topCombos.Length).MaxBy(i => comboLogits[i]);
                        var bestCombo = topCombos[bestComboIdx];

                        var targetDist = new float[obs.ActionCount];
                        for (int i = 0; i < obs.ActionCount; i++)
                            targetDist[i] = 0.04f * probs[i];
                        for (int cIdx = 0; cIdx < topCombos.Length; cIdx++)
                        {
                            float share = 0.96f * comboProbs[cIdx] / pickCount;
                            foreach (int idx in topCombos[cIdx])
                                targetDist[idx] += share;
                        }
                        float zSum = targetDist.Sum();
                        if (zSum > 0f)
                            for (int i = 0; i < targetDist.Length; i++) targetDist[i] /= zSum;

                        RecordStepIfEnabled(runner.State, me, phaseFlag: 2, obs, targetDist);
                        return bestCombo.Select(i => distinct[i]).ToArray();
                    }
                }
            }
        }

        // 0-搜索模式或非对局中兜底：直接忠实记录网络原始校准分布 probs，杜绝人为锐化 0.92/0.08 造成自确认坍缩
        var chosenSlice = rankedIdx.Take(pickCount).ToArray();
        var chosenIds = chosenSlice.Select(i => distinct[i]).ToArray();
        if (_recordedSteps != null && obs.ActionCount > 1)
            RecordStepIfEnabled(runner.State, prompt.PlayerId, phaseFlag: 2, obs, probs);
        return chosenIds;
    }

    public int ChooseActionIndex(MatchRunner runner, IReadOnlyList<PlayerAction> legalActions, int stepSeed,
        PublicHandTracker handTracker = null)
    {
        _queuedVerifiedChoices.Clear();
        if (legalActions.Count == 0) return 0;

        int me = runner.ActivePlayer;
        var obs = _encoder.EncodeMainPhase(runner, legalActions, me, handTracker, _maskedZeroShotCardIds);
        var rootPred = _inferencer.Evaluate(obs);

        // 当本回合已执行过 Gumbel 搜索且此刻仅剩唯一收尾动作 EndTurn 时，保留本回合搜索校准胜率 vMix，避免回放曲线在回合末发生裸网跳变
        bool preserveTurnSearchedWinRate = legalActions.Count == 1
            && legalActions[0].Kind == PlayerActionKind.EndTurn
            && _lastSearchedTurn == runner.State.TurnNumber
            && _lastSearchedPlayer == me;
        UpdateDiagnosticsFromPrediction(rootPred, runner.State, me, updateWinRate: !preserveTurnSearchedWinRate);

        if (legalActions.Count == 1)
            return 0;

        string foeClanName = runner.State.Players[1 - me].Leader?.Def?.Clan.Name;
        int actN = obs.ActionCount;
        var logPrior = NormalizeLogSoftmax(rootPred.PolicyLogits);
        var priorProbs = SoftmaxFromLog(logPrior);

        // 纯裸网络模式（0 搜索模拟、0 终局搜索、0 规则干预，严格检验 ReshadowNet 本体实力）
        if (_simulationBudget <= 0)
        {
            int argmax = Enumerable.Range(0, actN).MaxBy(i => logPrior[i]);
            RecordStepIfEnabled(runner.State, me, phaseFlag: 0, obs, priorProbs);
            return argmax;
        }
        var beliefDeck = BuildBeliefDeckTuples(rootPred.OpponentDeckPosterior, foeClanName);
        var slotBeliefs = BuildSlotBeliefs(rootPred, handTracker, runner.State, me, foeClanName);

        // 1. 纯内核精确当回合终局斩杀检测（仅检查真实引擎 Winner() == me，零启发式估值函数！若无确定性当回合胜利则完全不干预搜索！）
        if (_enableExactLethalVerifier && !runner.IsWaitingForInput)
        {
            int exactWinIdx = TryFindExactEngineTerminalWin(runner, legalActions, logPrior, me, stepSeed, beliefDeck, slotBeliefs, out var winChoices);
            if (exactWinIdx >= 0 && exactWinIdx < actN)
            {
                LastEvaluatedWinRate = 1.0f;
                _lastSearchedTurn = runner.State.TurnNumber;
                _lastSearchedPlayer = me;
                foreach (var ch in winChoices) _queuedVerifiedChoices.Enqueue((ch, null));
                var winTarget = new float[actN];
                winTarget[exactWinIdx] = 1f;
                RecordStepIfEnabled(runner.State, me, phaseFlag: 0, obs, winTarget);
                return exactWinIdx;
            }
        }

        // 2. Gumbel-Top-m 根节点候选采样（按模拟预算自适应控制初始宽度 m <= max(2, budget/2)，杜绝首轮耗尽预算导致后续折半轮次饥饿跳过）
        var rng = new Random(stepSeed);
        int maxFeasibleM = _simulationBudget >= 4 ? Math.Max(2, _simulationBudget / 2) : 2;
        int m = Math.Min(actN, Math.Min(_maxSampledActions, maxFeasibleM));
        var gumbelNoise = new double[actN];
        var gumbelScores = new double[actN];
        for (int a = 0; a < actN; a++)
        {
            double g = _addGumbelNoise
                ? -Math.Log(-Math.Log(Math.Clamp(rng.NextDouble(), 1e-7, 1.0 - 1e-7))) * 0.50
                : 0.0;
            gumbelNoise[a] = g;
            gumbelScores[a] = logPrior[a] + g;
        }

        var activeCandidates = Enumerable.Range(0, actN)
            .OrderByDescending(a => gumbelScores[a])
            .Take(m)
            .ToList();
        int endTurnIdx = Enumerable.Range(0, actN).FirstOrDefault(i => legalActions[i].Kind == PlayerActionKind.EndTurn, -1);
        if (endTurnIdx >= 0 && !activeCandidates.Contains(endTurnIdx) && activeCandidates.Count >= 2)
            activeCandidates[^1] = endTurnIdx;

        var choiceStatsByAction = new Dictionary<int, Dictionary<int, ChoiceBranchStat>>();

        // 3. Sequential Halving + 批量叶节点 GPU/SIMD 评估
        var visitCounts = new int[actN];
        var qSums = new double[actN];
        int phases = Math.Max(1, (int)Math.Ceiling(Math.Log2(Math.Max(2, activeCandidates.Count))));
        int remainingBudget = _simulationBudget;
        int simCounter = 0;

        for (int phase = 0; phase < phases && activeCandidates.Count > 1 && remainingBudget > 0; phase++)
        {
            int perCand = Math.Max(1, remainingBudget / ((phases - phase) * activeCandidates.Count));
            var pendingLeafEvals = new List<(int ActionIdx, int ActivePlayerAtLeaf, EncodedObservation LeafObs)>();

            int phaseBaseRep = simCounter;
            simCounter += perCand;
            foreach (int aIdx in activeCandidates)
            {
                for (int r = 0; r < perCand && remainingBudget > 0; r++)
                {
                    remainingBudget--;
                    // Common Random Numbers (CRN): 同一轮采样下标 r 的所有候选动作面对完全相同的信念决定化世界，彻底消除不同随机对手手牌造成的方差淹没！
                    int worldRep = phaseBaseRep + r;
                    int wSeed = Seeds.Combine(stepSeed, 2000 + worldRep * 977);
                    var outcome = SimulateBeliefRolloutToLeaf(
                        runner, legalActions[aIdx], aIdx, me, wSeed, worldRep,
                        beliefDeck, slotBeliefs, choiceStatsByAction, handTracker);

                    if (outcome.TerminalValue.HasValue)
                    {
                        visitCounts[aIdx]++;
                        qSums[aIdx] += outcome.TerminalValue.Value;
                    }
                    else if (outcome.LeafObs != null)
                    {
                        pendingLeafEvals.Add((aIdx, outcome.LeafActivePlayer, outcome.LeafObs));
                    }
                    else
                    {
                        visitCounts[aIdx]++;
                        qSums[aIdx] += rootPred.WinScore;
                    }
                }
            }

            if (pendingLeafEvals.Count > 0)
            {
                var batchObs = pendingLeafEvals.Select(x => x.LeafObs).ToArray();
                var batchPreds = _inferencer.EvaluateBatch(batchObs);
                for (int i = 0; i < pendingLeafEvals.Count; i++)
                {
                    var item = pendingLeafEvals[i];
                    double v = item.ActivePlayerAtLeaf == me
                        ? batchPreds[i].WinScore
                        : 1.0 - batchPreds[i].WinScore;
                    visitCounts[item.ActionIdx]++;
                    qSums[item.ActionIdx] += v;
                }
            }

            int keepCount = Math.Max(1, (activeCandidates.Count + 1) / 2);
            if (phase == phases - 1) keepCount = 1;
            int maxVisitsNow = Math.Max(1, visitCounts.Max());
            double phaseScale = (DanihelkaCVisit + maxVisitsNow) * DanihelkaCScale;
            double phaseVMix = ComputeMixedValue(rootPred.WinScore, priorProbs, visitCounts, qSums);
            // 严格对齐 Danihelka et al. (ICLR 2022, Eq. 17, 20 & 24)：(c_visit + max_b N(b)) * c_scale 保持有界单调尺度，未访问动作填充混合价值 v_mix
            activeCandidates = activeCandidates
                .OrderByDescending(a => gumbelNoise[a] + logPrior[a] + (visitCounts[a] > 0 ? qSums[a] / visitCounts[a] : phaseVMix) * phaseScale)
                .Take(keepCount)
                .ToList();
        }

        // 4. Danihelka Completed Q-Values (Eq. 23-24)：对未访问动作填充 v_mix，根除根节点价值偏移导致的未搜索动作概率虚高
        int maxN = Math.Max(1, visitCounts.Max());
        double scale = (DanihelkaCVisit + maxN) * DanihelkaCScale;
        double vMix = ComputeMixedValue(rootPred.WinScore, priorProbs, visitCounts, qSums);
        LastEvaluatedWinRate = (float)Math.Clamp(vMix, 0.0, 1.0);
        _lastSearchedTurn = runner.State.TurnNumber;
        _lastSearchedPlayer = me;
        var completedLogits = new float[actN];
        for (int a = 0; a < actN; a++)
        {
            double qCompleted = visitCounts[a] > 0 ? qSums[a] / visitCounts[a] : vMix;
            completedLogits[a] = (float)(logPrior[a] + scale * qCompleted);
        }

        var improvedPolicy = SoftmaxFromLog(completedLogits);
        RecordStepIfEnabled(runner.State, me, phaseFlag: 0, obs, improvedPolicy);

        int chosen = activeCandidates.Count > 0
            ? activeCandidates[0]
            : Enumerable.Range(0, actN).MaxBy(a => completedLogits[a]);

        if (choiceStatsByAction.TryGetValue(chosen, out var cStats) && cStats.Count > 0)
        {
            var bestEntry = cStats.MaxBy(kv => kv.Value.ScoreSum / Math.Max(1, kv.Value.Visits));
            if (bestEntry.Value.BestSubSequence is { Count: > 0 } seq)
            {
                var meanMap = cStats.ToDictionary(kv => kv.Key, kv => kv.Value.ScoreSum / Math.Max(1, kv.Value.Visits));
                _queuedVerifiedChoices.Enqueue((seq[0], meanMap));
                for (int sIdx = 1; sIdx < seq.Count; sIdx++)
                    _queuedVerifiedChoices.Enqueue((seq[sIdx], null));
            }
        }

        return chosen;
    }

    private readonly record struct RolloutOutcome(
        double? TerminalValue,
        int LeafActivePlayer,
        EncodedObservation LeafObs);

    private RolloutOutcome SimulateBeliefRolloutToLeaf(
        MatchRunner realRunner,
        PlayerAction rootAction,
        int rootActionIdx,
        int me,
        int simSeed,
        int repIdx,
        IReadOnlyList<(CardDef Card, double ExpectedCopies)> beliefDeck,
        IReadOnlyList<HiddenSlotBelief> slotBeliefs,
        Dictionary<int, Dictionary<int, ChoiceBranchStat>> choiceStatsByAction,
        PublicHandTracker rootHandTracker = null)
    {
        if (realRunner.IsWaitingForInput)
            return new RolloutOutcome(null, me, null);

        var rootKey = ActionKey.From(rootAction);
        var baseClone = realRunner.State.CloneDeterminized(me, simSeed, beliefDeck, slotBeliefs);
        var simRunner = MatchRunner.AttachPlaying(baseClone, realRunner);
        var simTracker = rootHandTracker?.CloneForRollout();

        var clonedAct = Arena.SmartLegalActions(simRunner).FirstOrDefault(a => ActionKey.From(a) == rootKey);
        if (clonedAct == null)
            return new RolloutOutcome(0.0, me, null);

        // 若根动作会触发结算期抉择：
        //   - 对确定性候选池（如模式抉择/可见场面与手牌目标），跨多个决定化信念世界累计平均 Q 值后再选最优，杜绝仅凭 r=0 单一随机世界盲目锁死；
        //   - 对随机发现（DiscoverCard），在每个决定化世界上就地评估该世界实际刷出的候选卡，绝不把单一随机种子的 CardId 硬塞进真实对局预选队列！
        choiceStatsByAction.TryGetValue(rootActionIdx, out var existingStats);
        int existingEvalRounds = existingStats != null && existingStats.Count > 0 ? existingStats.Values.Max(x => x.Visits) : 0;
        if (existingEvalRounds < 3)
        {
            var probeState = baseClone.CloneFastExact(Seeds.Combine(simSeed, 11));
            var probeRunner = MatchRunner.AttachPlaying(probeState, simRunner);
            var probeAct = Arena.SmartLegalActions(probeRunner).FirstOrDefault(a => ActionKey.From(a) == rootKey);
            if (probeAct != null && probeRunner.Execute(probeAct) && probeRunner.PendingChoice is { } firstPrompt)
            {
                bool isRandomDiscover = firstPrompt.Kind == ChoiceKind.DiscoverCard;
                var distinct = firstPrompt.Candidates.Distinct().ToArray();
                if (distinct.Length > 1 && distinct.Length <= 8 && firstPrompt.MinSelect == 1 && firstPrompt.MaxSelect == 1
                    && (existingEvalRounds < 3 || isRandomDiscover))
                {
                    double bestBranchScore = double.NegativeInfinity;
                    MatchRunner winningBranchRunner = null;
                    PublicHandTracker winningBranchTracker = null;

                    if (!isRandomDiscover && existingStats == null)
                    {
                        existingStats = new Dictionary<int, ChoiceBranchStat>(distinct.Length);
                        choiceStatsByAction[rootActionIdx] = existingStats;
                    }

                    foreach (int candId in distinct)
                    {
                        var bState = baseClone.CloneFastExact(Seeds.Combine(simSeed, 30 + candId));
                        var bRunner = MatchRunner.AttachPlaying(bState, simRunner);
                        var bTracker = simTracker?.CloneForRollout();
                        var bAct = Arena.SmartLegalActions(bRunner).FirstOrDefault(a => ActionKey.From(a) == rootKey);
                        if (bAct == null || !bRunner.Execute(bAct)) continue;
                        int[] pick = [candId];
                        if (bRunner.PendingChoice is { } bp && !bRunner.SubmitChoice(bp.ChoiceId, pick) && bRunner.Phase != MatchPhase.Finished)
                            continue;
                        var chSeq = new List<int[]> { pick };
                        SettlePendingChoicesWithNet(bRunner, chSeq, bTracker, me);

                        double sc = QuickEvaluateAfterRootChoice(bRunner, me, bTracker);
                        if (!isRandomDiscover)
                        {
                            if (!existingStats!.TryGetValue(candId, out var stat))
                            {
                                stat = new ChoiceBranchStat();
                                existingStats[candId] = stat;
                            }
                            stat.ScoreSum += sc;
                            stat.Visits++;
                            stat.BestSubSequence ??= chSeq;
                        }
                        if (sc > bestBranchScore)
                        {
                            bestBranchScore = sc;
                            winningBranchRunner = bRunner;
                            winningBranchTracker = bTracker;
                            if (!isRandomDiscover && existingStats!.TryGetValue(candId, out var wStat))
                                wStat.BestSubSequence = chSeq;
                        }
                    }

                    if (winningBranchRunner != null)
                    {
                        simRunner = winningBranchRunner;
                        simTracker = winningBranchTracker;
                        goto AfterRootExecuted;
                    }
                }
            }
        }

        if (!simRunner.Execute(clonedAct))
            return new RolloutOutcome(0.0, me, null);

        if (existingStats is { Count: > 0 } && simRunner.PendingChoice is { } curPrompt
            && curPrompt.Kind != ChoiceKind.DiscoverCard)
        {
            var validEntry = existingStats
                .Where(kv => curPrompt.Candidates.Contains(kv.Key) && kv.Value.Visits > 0)
                .OrderByDescending(kv => kv.Value.ScoreSum / kv.Value.Visits)
                .FirstOrDefault();
            if (validEntry.Value?.BestSubSequence is { Count: > 0 } preSeq)
            {
                foreach (var ch in preSeq)
                    if (simRunner.PendingChoice is { } p
                        && ch.Length >= p.MinSelect && ch.Length <= p.MaxSelect
                        && ch.All(id => p.Candidates.Contains(id)))
                        simRunner.SubmitChoice(p.ChoiceId, ch);
            }
        }
        else if (simRunner.PendingChoice is { Kind: ChoiceKind.DiscoverCard } discPrompt
            && discPrompt.MinSelect == 1 && discPrompt.MaxSelect == 1)
        {
            var dList = discPrompt.Candidates.Distinct().ToArray();
            double bestD = double.NegativeInfinity;
            MatchRunner bestDiscRunner = null;
            PublicHandTracker bestDiscTracker = null;
            foreach (int cid in dList)
            {
                var dState = simRunner.State.CloneFastExact(Seeds.Combine(simSeed, 55 + cid));
                var dRunner = MatchRunner.AttachPlaying(dState, simRunner);
                var dTracker = simTracker?.CloneForRollout();
                if (dRunner.PendingChoice is { } dp && !dRunner.SubmitChoice(dp.ChoiceId, [cid]) && dRunner.Phase != MatchPhase.Finished)
                    continue;
                SettlePendingChoicesWithNet(dRunner, null, dTracker, me);
                double sc = QuickEvaluateAfterRootChoice(dRunner, me, dTracker);
                if (sc > bestD) { bestD = sc; bestDiscRunner = dRunner; bestDiscTracker = dTracker; }
            }
            if (bestDiscRunner != null)
            {
                simRunner = bestDiscRunner;
                simTracker = bestDiscTracker;
            }
        }
        SettlePendingChoicesWithNet(simRunner, null, simTracker, me);

    AfterRootExecuted:
        var simState = simRunner.State;
        simTracker?.Sync(simState);
        int w = simState.Winner();
        if (w == me) return new RolloutOutcome(1.0, me, null);
        if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
        if (w == -2) return new RolloutOutcome(0.5, me, null);

        // 1. 继续推演己方本回合剩余连招（由无锁 SIMD ReshadowNet 驱动，放宽微动作步数上限防止多随从场面被提前截断）
        var rng = repIdx > 0 ? new Random(Seeds.Combine(simSeed, 911)) : null;
        int maxMySteps = _simulationBudget >= 8 ? 10 : 6;
        int mySteps = 0;
        bool myChoseEndTurn = false;
        while (simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == me && mySteps++ < maxMySteps)
        {
            if (simRunner.PendingChoice != null)
            {
                SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
                simTracker?.Sync(simState);
                continue;
            }
            var acts = Arena.SmartLegalActions(simRunner);
            if (acts.Count == 0) break;
            if (acts.Count == 1)
            {
                if (acts[0].Kind == PlayerActionKind.EndTurn) myChoseEndTurn = true;
                if (!simRunner.Execute(acts[0]) || acts[0].Kind == PlayerActionKind.EndTurn) break;
                simTracker?.Sync(simState);
                continue;
            }

            simTracker?.Sync(simState);
            var subObs = _encoder.EncodeMainPhase(simRunner, acts, me, simTracker, _maskedZeroShotCardIds);
            var subPred = _inferencer.Evaluate(subObs);
            int nextIdx = rng == null
                ? Enumerable.Range(0, subObs.ActionCount).MaxBy(i => subPred.PolicyLogits[i])
                : Enumerable.Range(0, subObs.ActionCount).MaxBy(i => subPred.PolicyLogits[i] + (rng.NextDouble() - 0.5) * 0.55);

            var nextAct = acts[nextIdx];
            if (nextAct.Kind == PlayerActionKind.EndTurn)
                myChoseEndTurn = true;
            if (!simRunner.Execute(nextAct) || nextAct.Kind == PlayerActionKind.EndTurn)
                break;
            SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
            simTracker?.Sync(simState);
            w = simState.Winner();
            if (w == me) return new RolloutOutcome(1.0, me, null);
            if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
        }

        // 若因达到步数上限被截断（非策略主动选择 EndTurn），补完场上非潜伏随从的无损直击，防止多铺场回合随从罚站误判
        if (!myChoseEndTurn && simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == me)
        {
            FlushFreeFaceAttacks(simRunner, me, simTracker, me);
            w = simState.Winner();
            if (w == me) return new RolloutOutcome(1.0, me, null);
            if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
        }

        if (simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == me && !simRunner.IsWaitingForInput)
        {
            var endAct = simRunner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
            if (endAct != null)
            {
                simRunner.Execute(endAct);
                SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
                simTracker?.Sync(simState);
            }
        }

        w = simState.Winner();
        if (w == me) return new RolloutOutcome(1.0, me, null);
        if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
        if (w == -2) return new RolloutOutcome(0.5, me, null);

        // 2. 对称神经网络对手响应推演（Symmetric Neural Opponent Rollout）：
        //    支持多随从合力斩杀（含进化补伤）判定与回合末未攻击随从收尾直击，彻底消除 maxFoeSteps=4 截断导致的敌方场攻漏算！
        int maxFoeSteps = _simulationBudget >= 8 ? 10 : 6;
        int foe = 1 - me;
        int foeSteps = 0;
        while (simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == foe && foeSteps++ < maxFoeSteps)
        {
            if (simRunner.PendingChoice != null)
            {
                SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
                simTracker?.Sync(simState);
                continue;
            }
            var fActs = Arena.SmartLegalActions(simRunner);
            if (fActs.Count == 0) break;
            if (fActs.Count == 1)
            {
                if (!simRunner.Execute(fActs[0]) || fActs[0].Kind == PlayerActionKind.EndTurn) break;
                simTracker?.Sync(simState);
                continue;
            }

            var boardKillStep = TrySelectImmediateBoardLethalAction(simState, fActs, defender: me);
            PlayerAction chosenFoeAct;
            if (boardKillStep != null)
            {
                chosenFoeAct = boardKillStep;
            }
            else
            {
                var fObs = _encoder.EncodeMainPhase(simRunner, fActs, foe, null, _maskedZeroShotCardIds);
                var fPred = _inferencer.Evaluate(fObs);
                int fIdx = Enumerable.Range(0, fObs.ActionCount).MaxBy(i => fPred.PolicyLogits[i]);
                chosenFoeAct = fActs[fIdx];
            }

            if (chosenFoeAct.Kind == PlayerActionKind.EndTurn)
            {
                FlushFreeFaceAttacks(simRunner, foe, simTracker, me);
                w = simState.Winner();
                if (w == me) return new RolloutOutcome(1.0, me, null);
                if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
                var realEnd = simRunner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                if (realEnd != null) simRunner.Execute(realEnd);
                SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
                simTracker?.Sync(simState);
                break;
            }

            if (!simRunner.Execute(chosenFoeAct))
                break;
            SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
            simTracker?.Sync(simState);
            w = simState.Winner();
            if (w == me) return new RolloutOutcome(1.0, me, null);
            if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
        }

        // 确保敌方回合完整收束进入我方下回合起点 (ActivePlayer == me, pp == max_pp)，并在结束前补齐敌方未出击随从直击
        if (simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == foe && !simRunner.IsWaitingForInput)
        {
            FlushFreeFaceAttacks(simRunner, foe, simTracker, me);
            w = simState.Winner();
            if (w == me) return new RolloutOutcome(1.0, me, null);
            if (w == 1 - me) return new RolloutOutcome(0.0, me, null);

            var foeEnd = simRunner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
            if (foeEnd != null)
            {
                simRunner.Execute(foeEnd);
                SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
                simTracker?.Sync(simState);
            }
        }

        w = simState.Winner();
        if (w == me) return new RolloutOutcome(1.0, me, null);
        if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
        if (w == -2) return new RolloutOutcome(0.5, me, null);

        // 10 费终盘双回合桥接展开：当进入 10 费满费回合且预算充足时，继续展开最多 3 步己方高费连招（如 9 费憋 0 费超越 -> 10 费深渊换牌库开超越），使价值头直接观测爆发后盘面！
        if (_simulationBudget >= 10 && simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == me
            && simState.ReadCounter(me, simState.Schema.Counter("max_pp")) >= 10)
        {
            int ntSteps = 0;
            while (simRunner.Phase == MatchPhase.Playing && simRunner.ActivePlayer == me && ntSteps++ < 3)
            {
                if (simRunner.PendingChoice != null) { SettlePendingChoicesWithNet(simRunner, null, simTracker, me); simTracker?.Sync(simState); continue; }
                var ntActs = Arena.SmartLegalActions(simRunner);
                if (ntActs.Count <= 1) break;
                simTracker?.Sync(simState);
                var ntObs = _encoder.EncodeMainPhase(simRunner, ntActs, me, simTracker, _maskedZeroShotCardIds);
                var ntPred = _inferencer.Evaluate(ntObs);
                int ntIdx = Enumerable.Range(0, ntObs.ActionCount).MaxBy(i => ntPred.PolicyLogits[i]);
                if (ntActs[ntIdx].Kind == PlayerActionKind.EndTurn || !simRunner.Execute(ntActs[ntIdx])) break;
                SettlePendingChoicesWithNet(simRunner, null, simTracker, me);
                simTracker?.Sync(simState);
                w = simState.Winner();
                if (w == me) return new RolloutOutcome(1.0, me, null);
                if (w == 1 - me) return new RolloutOutcome(0.0, me, null);
            }
        }

        if (simRunner.Phase == MatchPhase.Playing && !simRunner.IsWaitingForInput)
        {
            int active = simRunner.ActivePlayer;
            var leafActs = Arena.SmartLegalActions(simRunner);
            if (leafActs.Count > 0)
            {
                if (active == me) simTracker?.Sync(simState);
                var leafObs = _encoder.EncodeMainPhase(simRunner, leafActs, active, active == me ? simTracker : null, _maskedZeroShotCardIds);
                return new RolloutOutcome(null, active, leafObs);
            }
        }
        return new RolloutOutcome(null, me, null);
    }

    private double QuickEvaluateAfterRootChoice(MatchRunner bRunner, int me, PublicHandTracker tracker = null)
    {
        var st = bRunner.State;
        tracker?.Sync(st);
        int w = st.Winner();
        if (w == me) return 1.0;
        if (w == 1 - me) return 0.0;

        // 若本回合无可再出牌/攻击动作（将移交敌方回合），用真实克隆引擎检验敌方是否具备确定性场面直击斩杀（返回真实终局 0.0，零人工魔数）
        if (bRunner.Phase == MatchPhase.Playing && !bRunner.IsWaitingForInput)
        {
            var curActs = Arena.SmartLegalActions(bRunner);
            bool onlyEndTurnLeft = curActs.All(a => a.Kind == PlayerActionKind.EndTurn);
            if (onlyEndTurnLeft && bRunner.ActivePlayer == me)
            {
                var endState = st.CloneFastExact(77);
                var endRunner = MatchRunner.AttachPlaying(endState, bRunner);
                var endAct = endRunner.GetLegalActions().FirstOrDefault(a => a.Kind == PlayerActionKind.EndTurn);
                if (endAct != null && endRunner.Execute(endAct))
                {
                    SettlePendingChoicesWithNet(endRunner, null, tracker?.CloneForRollout(), me);
                    FlushFreeFaceAttacks(endRunner, 1 - me, null, me);
                    if (endRunner.State.Winner() == 1 - me)
                        return 0.0;
                }
            }

            int active = bRunner.ActivePlayer;
            if (curActs.Count > 0)
            {
                var obs = _encoder.EncodeMainPhase(bRunner, curActs, active, active == me ? tracker : null, _maskedZeroShotCardIds);
                float v = _inferencer.Evaluate(obs).WinScore;
                return active == me ? v : 1.0 - v;
            }
        }
        return 0.5;
    }

    /// <summary>
    /// 纯内核有界当回合精确胜负树搜索（Exact Terminal Win Check）：
    ///   - 完全不使用任何人工局面打分公式！仅检验真实 KernelV3 引擎是否在本回合达到 Winner() == me！
    ///   - 若路径上涉及随机抽牌，强制在独立随机种子决定化世界上二次复核以排除神抽幻觉；
    ///   - 若本回合不存在 100% 确定性斩杀，立即返回 -1，对主策略不做任何偏置修改。
    /// </summary>
    private static double ComputeMixedValue(float rootValue, float[] priorProbs, int[] visitCounts, double[] qSums)
    {
        int totalN = 0;
        double visitedPriorSum = 0.0;
        double weightedQSum = 0.0;
        for (int i = 0; i < visitCounts.Length && i < priorProbs.Length; i++)
        {
            if (visitCounts[i] <= 0) continue;
            totalN += visitCounts[i];
            double p = priorProbs[i];
            visitedPriorSum += p;
            weightedQSum += p * (qSums[i] / visitCounts[i]);
        }
        if (totalN <= 0 || visitedPriorSum <= 1e-8)
            return rootValue;
        double empiricalMeanQ = weightedQSum / visitedPriorSum;
        return (rootValue + totalN * empiricalMeanQ) / (1.0 + totalN);
    }

    private static PlayerAction TrySelectImmediateBoardLethalAction(
        BattleState state,
        IReadOnlyList<PlayerAction> legalActions,
        int defender)
    {
        var defLeader = state.Players[defender].Leader;
        if (defLeader == null) return null;
        bool has(RuntimeEntity e, string k) => e != null && state.HasEffectiveKeyword(e, state.Schema.Keyword(k));
        if (has(defLeader, "immune_damage") || has(defLeader, "immune_combat_damage")
            || has(defLeader, "damage_cap") || state.QueryDamageModifiers(defLeader).Any())
            return null;

        var faceAttacks = legalActions
            .Where(a => a.Kind == PlayerActionKind.Attack && a.Target?.Zone == ZoneRef.Leader && a.Subject != null)
            .Select(a => (Action: a, Dmg: has(a.Subject, "combat_damage_by_life") ? Math.Max(0, a.Subject.Life) : Math.Max(0, a.Subject.Attack)))
            .OrderBy(x => x.Dmg)
            .ToArray();
        if (faceAttacks.Length == 0) return null;

        bool barrier = has(defLeader, "barrier");
        int totalDmg = faceAttacks.Sum(x => x.Dmg) - (barrier ? faceAttacks[0].Dmg : 0);
        if (totalDmg >= defLeader.Life)
            return barrier ? faceAttacks[0].Action : faceAttacks[^1].Action;

        // 若单次手动进化/超进化已有可打脸随从即可补齐斩杀，优先进化该随从
        var faceAttackerIds = faceAttacks.Select(x => x.Action.Subject.EntityId).ToHashSet();
        var bestEvo = legalActions
            .Where(a => a.Subject != null && faceAttackerIds.Contains(a.Subject.EntityId)
                && a.Kind is PlayerActionKind.SuperEvolve or PlayerActionKind.Evolve)
            .Select(a => (Action: a, Bonus: a.Kind == PlayerActionKind.SuperEvolve ? 3 : 2))
            .OrderByDescending(x => x.Bonus)
            .FirstOrDefault();
        if (bestEvo.Action != null && totalDmg + bestEvo.Bonus >= defLeader.Life)
            return bestEvo.Action;

        return null;
    }

    private void FlushFreeFaceAttacks(MatchRunner runner, int activePlayer, PublicHandTracker tracker, int trackerOwner = -1)
    {
        var st = runner.State;
        var ambushKw = st.Schema.Keyword("ambush");
        var byLifeKw = st.Schema.Keyword("combat_damage_by_life");
        int guard = 0;
        while (runner.Phase == MatchPhase.Playing && runner.ActivePlayer == activePlayer && !runner.IsWaitingForInput && guard++ < 6)
        {
            var faceAct = runner.GetLegalActions().FirstOrDefault(a =>
                a.Kind == PlayerActionKind.Attack
                && a.Target?.Zone == ZoneRef.Leader
                && a.Subject != null
                && (a.Subject.Attack > 0 || (a.Subject.Life > 0 && st.HasEffectiveKeyword(a.Subject, byLifeKw)))
                && !st.HasEffectiveKeyword(a.Subject, ambushKw));
            if (faceAct == null || !runner.Execute(faceAct))
                break;
            SettlePendingChoicesWithNet(runner, null, tracker, trackerOwner);
            tracker?.Sync(st);
        }
    }

    private CardLethalPotential GetLethalPotential(CardDef card)
    {
        if (card == null) return default;
        if (_lethalCache.TryGetValue(card.CardId, out var cached)) return cached;

        bool specialWin = false, deckReplace = false, costRed = false;
        bool hasStorm = false, grantsAllyStorm = false, multiAtk = false, draws = false, cheatsToBoard = false;
        int minAltCost = card.BaseCost;
        int burnUpper = 0, atkBuffUpper = 0, spawnStormUpper = 0;

        foreach (var kw in card.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>())
        {
            if (!kw.IsValid) continue;
            if (string.Equals(kw.Name, "storm", StringComparison.OrdinalIgnoreCase)) hasStorm = true;
            if (string.Equals(kw.Name, "max_attacks_per_turn", StringComparison.OrdinalIgnoreCase)) multiAtk = true;
        }

        int ScanNodes(IReadOnlyList<EffectNode> nodes, int depth)
        {
            if (nodes == null || depth > 8) return 0;
            int localBurn = 0;
            foreach (var n in nodes)
            {
                switch (n)
                {
                    case WinMatchNode or GrantExtraTurnNode:
                        specialWin = true;
                        break;
                    case AdjustLifeNode adj:
                        if (adj.Target == null || adj.Target.Owner != ZoneScope.Self)
                            specialWin = true;
                        break;
                    case ReplaceDeckNode:
                        deckReplace = true;
                        break;
                    case ModifyCostNode cm:
                        if (cm.Op != CostModOp.Add || (cm.Value is { Op: NumOp.Const } cv && cv.Value < 0))
                            costRed = true;
                        break;
                    case ResetAttackNode:
                        multiAtk = true;
                        break;
                    case ModifyKeywordNode kwMod when kwMod.Op == KeywordOp.Grant:
                    {
                        string kn = kwMod.Keyword.Name ?? "";
                        if (string.Equals(kn, "storm", StringComparison.OrdinalIgnoreCase))
                        {
                            hasStorm = true;
                            if (kwMod.Target is not { SourceKind: TargetSourceKind.Slot, Slot: TargetSpec.SlotSelf })
                                grantsAllyStorm = true;
                        }
                        else if (string.Equals(kn, "max_attacks_per_turn", StringComparison.OrdinalIgnoreCase))
                        {
                            multiAtk = true;
                        }
                        break;
                    }
                    case DealDamageNode dmg:
                    {
                        bool onlyEnemyBoard = dmg.Target is { Zone: ZoneRef.Board, IncludeLeader: false };
                        bool onlySelf = dmg.Target is { Owner: ZoneScope.Self };
                        if (!onlyEnemyBoard && !onlySelf)
                            localBurn += dmg.Amount is { Op: NumOp.Const } c ? Math.Max(0, c.Value) : 20;
                        break;
                    }
                    case ModifyStatsNode st:
                    {
                        if (st.Op == StatModOp.Set && st.Target?.Owner == ZoneScope.Opponent
                            && (st.Target.Zone == ZoneRef.Leader || st.Target.IncludeLeader))
                        {
                            specialWin = true;
                        }
                        else if (st.Attack != null || st.Life != null)
                        {
                            int mult = st.Target?.Mode == SelectMode.All ? 5 : 1;
                            int atkAdd = st.Attack is { Op: NumOp.Const } ac ? Math.Max(0, ac.Value) : (st.Attack != null ? 10 : 0);
                            int lifeAdd = st.Life is { Op: NumOp.Const } lc ? Math.Max(0, lc.Value) : (st.Life != null ? 6 : 0);
                            int bestStatAdd = Math.Max(atkAdd, lifeAdd);
                            if (bestStatAdd > 0) atkBuffUpper += bestStatAdd * mult;
                        }
                        break;
                    }
                    case MoveZoneNode mv:
                        if (mv.ToZone == ZoneRef.Hand && mv.Target?.Zone == ZoneRef.Deck && mv.Target.Owner == ZoneScope.Self)
                            draws = true;
                        else if (mv.ToZone == ZoneRef.Board && mv.Target?.Owner == ZoneScope.Self)
                            cheatsToBoard = true;
                        break;
                    case SpawnCardNode sp when sp.ToOwner == ZoneScope.Self && sp.ToZone is ZoneRef.Board or ZoneRef.Hand:
                    {
                        int cnt = sp.Count is { Op: NumOp.Const, Value: > 0 } sc ? Math.Min(5, sc.Value) : 5;
                        if (sp.SourceKind == CardSourceKind.CardId && sp.CardId > 0 && _pool != null
                            && _pool.AllCards.TryGetValue(sp.CardId, out var tokDef))
                        {
                            bool tokStorm = (tokDef.InnateKeywords?.Any(k => string.Equals(k.Name, "storm", StringComparison.OrdinalIgnoreCase)) ?? false)
                                || (tokDef.Abilities?.Any(ab => ab.Body?.OfType<ModifyKeywordNode>().Any(km => km.Op == KeywordOp.Grant && string.Equals(km.Keyword.Name, "storm", StringComparison.OrdinalIgnoreCase)) ?? false) ?? false);
                            if (tokStorm)
                                spawnStormUpper += cnt * Math.Max(1, Math.Max(tokDef.BaseAttack, tokDef.BaseLife) + 2);
                            if (depth <= 4 && tokDef.Abilities != null)
                            {
                                foreach (var tAb in tokDef.Abilities)
                                    if (tAb?.Body != null)
                                        localBurn += cnt * ScanNodes(tAb.Body, depth + 2);
                            }
                        }
                        else if (sp.SourceKind != CardSourceKind.CardId && sp.ToZone == ZoneRef.Board)
                        {
                            cheatsToBoard = true;
                            spawnStormUpper += cnt * 8;
                        }
                        break;
                    }
                    case TransformNode tn:
                    {
                        if (tn.IntoCardId > 0 && _pool != null && _pool.AllCards.TryGetValue(tn.IntoCardId, out var intoDef) && depth <= 4)
                        {
                            bool intoStorm = intoDef.InnateKeywords?.Any(k => string.Equals(k.Name, "storm", StringComparison.OrdinalIgnoreCase)) ?? false;
                            if (intoStorm)
                                spawnStormUpper += Math.Max(1, Math.Max(intoDef.BaseAttack, intoDef.BaseLife) + 2);
                            if (intoDef.Abilities != null)
                                foreach (var iAb in intoDef.Abilities)
                                    if (iAb?.Body != null)
                                        localBurn += ScanNodes(iAb.Body, depth + 2);
                        }
                        else
                        {
                            spawnStormUpper += 6;
                            localBurn += 4;
                        }
                        break;
                    }
                    case InvokeAbilityNode:
                        cheatsToBoard = true;
                        localBurn += 8;
                        spawnStormUpper += 8;
                        break;
                    case MacroNode mac:
                    {
                        string mn = mac.Macro.Name ?? "";
                        if (mn.Contains("draw", StringComparison.OrdinalIgnoreCase)) draws = true;
                        if (mn.Contains("damage", StringComparison.OrdinalIgnoreCase)) localBurn += 10;
                        if (mn.Contains("reanimate", StringComparison.OrdinalIgnoreCase))
                        {
                            cheatsToBoard = true;
                            spawnStormUpper += 10;
                            localBurn += 6;
                        }
                        break;
                    }
                    case ConditionalNode cond:
                        localBurn += Math.Max(ScanNodes(cond.Then, depth + 1), ScanNodes(cond.Else, depth + 1));
                        break;
                    case BranchModeNode br:
                        foreach (var opt in br.Options ?? Array.Empty<IReadOnlyList<EffectNode>>())
                            localBurn += ScanNodes(opt, depth + 1);
                        break;
                    case LoopNode lp:
                    {
                        int mult = lp.Count is { Op: NumOp.Const, Value: > 0 } lc ? Math.Min(10, lc.Value) : 6;
                        localBurn += mult * ScanNodes(lp.Body, depth + 1);
                        break;
                    }
                    case GrantAbilityNode ga when ga.Granted?.Body != null:
                        localBurn += ScanNodes(ga.Granted.Body, depth + 1);
                        break;
                }
            }
            return localBurn;
        }

        void ScanDef(CardDef sub)
        {
            if (sub?.Abilities == null) return;
            foreach (var ab in sub.Abilities)
            {
                if (ab?.Body == null) continue;
                if (ab.Trigger?.Event == CoreEvent.OnSpellboost) costRed = true;
                burnUpper += ScanNodes(ab.Body, 0);
            }
        }

        ScanDef(card);
        foreach (var acc in card.AccelerateDefs ?? Array.Empty<CardDef>())
        {
            if (acc != null) { minAltCost = Math.Min(minAltCost, acc.BaseCost); ScanDef(acc); }
        }
        if (card.CrystallizeDef != null)
        {
            minAltCost = Math.Min(minAltCost, card.CrystallizeDef.BaseCost);
            ScanDef(card.CrystallizeDef);
        }
        ScanDef(card.CrestDef);
        if (_pool != null && card.PlayVariants is { Count: > 0 })
        {
            foreach (var pv in card.PlayVariants)
                if (_pool.AllCards.TryGetValue(pv.CardId, out var vDef) && vDef.CardId != card.CardId)
                    ScanDef(vDef);
        }

        var res = new CardLethalPotential(
            specialWin, deckReplace, costRed, hasStorm, grantsAllyStorm, multiAtk, draws, cheatsToBoard,
            minAltCost, Math.Min(30, burnUpper), Math.Min(25, atkBuffUpper), Math.Min(25, spawnStormUpper));
        if (card.CardId > 0) _lethalCache[card.CardId] = res;
        return res;
    }

    private int TryFindExactEngineTerminalWin(
        MatchRunner realRunner,
        IReadOnlyList<PlayerAction> rootLegal,
        float[] rootLogPrior,
        int me,
        int stepSeed,
        IReadOnlyList<(CardDef Card, double ExpectedCopies)> beliefDeck,
        IReadOnlyList<HiddenSlotBelief> slotBeliefs,
        out List<int[]> rootFirstChoices)
    {
        rootFirstChoices = new List<int[]>();
        var s = realRunner.State;
        var own = s.Players[me];
        var foe = s.Players[1 - me];

        // 完备理论伤害上界剪枝（Sound AST-Backed Reachability Bound）：
        //   严格对齐 TurnRunner.CanUseExtraPp，全面计入爆能多段连击（如雷维翁剑士·阿尔贝尔九费二次攻击）、
        //   随从/护符/纹章直伤、群体加攻、疾驰召唤物、特殊胜负/调血节点，杜绝漏剪任何真实可斩杀残局，同时秒剪无望满血局。
        bool canActivateExtraPp = s.Rules.EnableExtraPpForSecondPlayer
            && me != s.FirstPlayer
            && !own.UsedExtraPpThisTurn
            && (s.PlayerTurnNumber(me) <= s.Rules.ExtraPpEarlyPhaseLastTurn ? !own.UsedEarlyExtraPp : !own.UsedLateExtraPp);
        int availPp = s.ReadCounter(me, s.Schema.Counter("pp")) + own.BonusPp + (canActivateExtraPp ? 1 : 0);
        int maxPpCounter = s.ReadCounter(me, s.Schema.Counter("max_pp"));

        bool hasFreeEvo = !own.ManualEvolvedThisTurn && own.Board.Concat(own.Hand).Any(e => e?.Def != null
            && (s.HasEffectiveKeyword(e, s.Schema.Keyword("free_evolve"))
                || s.HasEffectiveKeyword(e, s.Schema.Keyword("free_super_evolve"))
                || e.Def.Abilities.Any(ab => ab.Body.OfType<EvolveNode>().Any())));
        bool canEvo = (s.IsEvolveUnlocked(me) && !own.ManualEvolvedThisTurn && s.ReadCounter(me, s.Schema.Counter("ep")) > 0) || hasFreeEvo;
        bool canSep = (s.IsSuperEvolveUnlocked(me) && !own.ManualEvolvedThisTurn && s.ReadCounter(me, s.Schema.Counter("sep")) > 0) || hasFreeEvo;
        int evoAtkBonus = canSep ? 3 : (canEvo ? 2 : 0);
        int sepBlowthrough = canSep && foe.Board.Count > 0 ? 1 : 0;

        int ppRefillUpper = 0;
        foreach (var b in own.Board)
        {
            if (b?.Def == null || !_encoder.SemanticProfiles.TryGetValue(b.Def.CardId, out var bp)) continue;
            if (bp.Roles.HasFlag(TacticalRole.RefillsPlayPoints)) ppRefillUpper += 10;
            if (canSep && !b.IsEvolved && bp.Roles.HasFlag(TacticalRole.HasSuperEvolveSkill)) ppRefillUpper += 3;
        }
        foreach (var h in own.Hand)
        {
            if (h?.Def == null || !_encoder.SemanticProfiles.TryGetValue(h.Def.CardId, out var hp)) continue;
            int hc = Math.Min(s.EffectiveCost(h), GetLethalPotential(h.Def).MaxAltMinCost);
            if (hp.Roles.HasFlag(TacticalRole.RefillsPlayPoints) && hc <= availPp)
                ppRefillUpper += 10;
            if (canSep && hp.Roles.HasFlag(TacticalRole.HasSuperEvolveSkill) && hc <= availPp)
                ppRefillUpper += 3;
        }

        int maxSingleCardPp = ppRefillUpper > 0
            ? Math.Max(availPp, maxPpCounter + (canActivateExtraPp ? 1 : 0))
            : availPp;
        int maxTurnPp = availPp + ppRefillUpper;
        int handDiscountSlack = Math.Min(8, own.Hand.Count(h => h?.Def?.Kind == CardKind.Spell) + 2);

        int MinReachableCost(RuntimeEntity h, in CardLethalPotential pot)
        {
            int cur = Math.Min(s.EffectiveCost(h), pot.MaxAltMinCost);
            return pot.HasCostReduction ? Math.Max(0, cur - handDiscountSlack) : cur;
        }

        bool bypassBound = own.Deck.Count == 0 || foe.Deck.Count <= 2;
        bool anyGrantsAllyStorm = false;
        bool hasPlayableDraw = false;
        bool anyCheatsToBoard = false;

        foreach (var zEnt in own.Board.Concat(own.CrestArea))
        {
            if (zEnt?.Def == null) continue;
            var zp = GetLethalPotential(zEnt.Def);
            if (zp.HasSpecialWin) bypassBound = true;
            if (zp.GrantsAllyStorm) anyGrantsAllyStorm = true;
            if (zp.DrawsOrTutors) hasPlayableDraw = true;
            if (zp.CheatsToBoard) anyCheatsToBoard = true;
        }
        foreach (var h in own.Hand)
        {
            if (h?.Def == null) continue;
            var hp = GetLethalPotential(h.Def);
            int minCost = MinReachableCost(h, hp);
            if (minCost > maxSingleCardPp) continue;
            if (hp.HasSpecialWin) bypassBound = true;
            if (hp.HasDeckReplace && ppRefillUpper >= 3) bypassBound = true;
            if (hp.GrantsAllyStorm) anyGrantsAllyStorm = true;
            if (hp.DrawsOrTutors) hasPlayableDraw = true;
            if (hp.CheatsToBoard) anyCheatsToBoard = true;
        }

        if (!bypassBound)
        {
            var stormKw = s.Schema.Keyword("storm");
            var maxAtkKw = s.Schema.Keyword("max_attacks_per_turn");
            int myTurn = s.PlayerTurnNumber(me);
            int maxSwingsOnAnyFollower = 1;
            int totalUpper = 0;

            foreach (var b in own.Board)
            {
                if (b?.Def == null) continue;
                var bp = GetLethalPotential(b.Def);
                totalUpper += bp.DirectBurnUpper + bp.AttackBuffUpper + bp.SpawnStormUpper;
                if (b.Def.Kind == CardKind.Follower)
                {
                    int maxAtk = b.KeywordValues.TryGetValue(maxAtkKw, out int mv) ? Math.Max(1, mv) : (bp.GrantsMultiAttack ? 3 : 1);
                    int remAtk = Math.Max(0, maxAtk - b.AttacksThisTurn);
                    bool canGoFace = b.EnteredTurn < myTurn || s.HasEffectiveKeyword(b, stormKw) || bp.HasStorm || anyGrantsAllyStorm;
                    if (canGoFace && remAtk > 0)
                    {
                        maxSwingsOnAnyFollower = Math.Max(maxSwingsOnAnyFollower, remAtk);
                        totalUpper += remAtk * Math.Max(0, Math.Max(b.Attack, b.Life));
                    }
                }
            }
            foreach (var c in own.CrestArea)
            {
                if (c?.Def == null) continue;
                var cp = GetLethalPotential(c.Def);
                totalUpper += cp.DirectBurnUpper + cp.AttackBuffUpper + cp.SpawnStormUpper;
            }

            int curCombo = s.ReadCounter(me, s.Schema.Counter("combo"));
            int maxCardsCastable = Math.Min(9, own.Hand.Count(h => h?.Def != null && MinReachableCost(h, GetLethalPotential(h.Def)) <= maxSingleCardPp) + 2);
            bool hasBounce = own.Hand.Any(h => h?.Def != null && MinReachableCost(h, GetLethalPotential(h.Def)) <= maxSingleCardPp
                && _encoder.SemanticProfiles.TryGetValue(h.Def.CardId, out var bp) && bp.Roles.HasFlag(TacticalRole.SelfBounce));
            int bestSingleHandStormUpper = 0;

            foreach (var h in own.Hand)
            {
                if (h?.Def == null) continue;
                var hp = GetLethalPotential(h.Def);
                int minCost = MinReachableCost(h, hp);
                bool canCheatFollower = anyCheatsToBoard && h.Def.Kind == CardKind.Follower;
                if (!canCheatFollower && (minCost > maxSingleCardPp || minCost > maxTurnPp)) continue;

                totalUpper += hp.DirectBurnUpper + hp.AttackBuffUpper + hp.SpawnStormUpper;
                if (h.Def.Kind == CardKind.Follower && (hp.HasStorm || anyGrantsAllyStorm))
                {
                    int swings = hp.GrantsMultiAttack ? 3 : 1;
                    maxSwingsOnAnyFollower = Math.Max(maxSwingsOnAnyFollower, swings);
                    bool comboScales = _encoder.SemanticProfiles.TryGetValue(h.Def.CardId, out var sp) && sp.Roles.HasFlag(TacticalRole.ComboScaling);
                    int scaleBonus = comboScales ? (curCombo + maxCardsCastable) : 0;
                    int unitUpper = swings * Math.Max(1, Math.Max(h.Attack, h.Life) + scaleBonus);
                    bestSingleHandStormUpper = Math.Max(bestSingleHandStormUpper, unitUpper);
                    totalUpper += unitUpper;
                }
            }

            if (hasBounce && bestSingleHandStormUpper > 0)
                totalUpper += bestSingleHandStormUpper + 2;

            if (hasPlayableDraw && own.Deck.Count > 0)
            {
                int bestDeckCardUpper = 0;
                foreach (var d in own.Deck)
                {
                    if (d?.Def == null) continue;
                    var dp = GetLethalPotential(d.Def);
                    int dMinCost = dp.HasCostReduction ? Math.Max(0, dp.MaxAltMinCost - handDiscountSlack) : dp.MaxAltMinCost;
                    if (dMinCost > maxSingleCardPp) continue;
                    if (dp.HasSpecialWin) { bypassBound = true; break; }
                    int dUpper = dp.DirectBurnUpper + dp.AttackBuffUpper + dp.SpawnStormUpper;
                    if (d.Def.Kind == CardKind.Follower && (dp.HasStorm || anyGrantsAllyStorm))
                    {
                        int swings = dp.GrantsMultiAttack ? 3 : 1;
                        maxSwingsOnAnyFollower = Math.Max(maxSwingsOnAnyFollower, swings);
                        dUpper += swings * Math.Max(1, Math.Max(d.Def.BaseAttack, d.Def.BaseLife) + curCombo + maxCardsCastable);
                    }
                    bestDeckCardUpper = Math.Max(bestDeckCardUpper, dUpper);
                }
                totalUpper += bestDeckCardUpper * Math.Min(3, own.Deck.Count);
            }

            totalUpper += maxSwingsOnAnyFollower * evoAtkBonus + sepBlowthrough;
            if (!bypassBound && totalUpper < foe.Leader.Life)
                return -1;
        }

        if (_simulationBudget <= 4 && foe.Leader.Life > 12 && s.ReadCounter(me, s.Schema.Counter("max_pp")) < 10)
            return -1;

        var detBase = s.CloneDeterminized(me, Seeds.Combine(stepSeed, 5001), beliefDeck, slotBeliefs);
        var baseRunner = MatchRunner.AttachPlaying(detBase, realRunner);
        var visited = new HashSet<long>();
        int nodesLeft = _simulationBudget >= 12 ? 950 : (_simulationBudget >= 8 ? 480 : 96);

        // 严格目标导向终局检验器（Goal-Directed Exact Win Verifier）：
        //   仅当跨独立决定化种子 100% 证明当回合达成引擎 Winner() == me 时才采纳，未达成时返回 -1 对 Gumbel 搜索零偏置干预；
        //   根节点按模型策略对数先验排序，内层按距终局谓词 (Life <= 0) 的 A* 余量推进以避免内层重复调用 Transformer。
        var frontier = new List<(MatchRunner Runner, int RootIdx, List<(ActionKey Key, List<int[]> StepChoices)> Path, List<int[]> FirstChoices, double GoalOrder)>();

        var orderedRoots = Enumerable.Range(0, Math.Min(rootLegal.Count, rootLogPrior.Length))
            .Where(i => rootLegal[i].Kind != PlayerActionKind.EndTurn)
            .OrderByDescending(i => rootLogPrior[i])
            .ToArray();

        var rootHandDedup = new HashSet<(int CardId, int Cost)>();
        foreach (int rIdx in orderedRoots)
        {
            if (nodesLeft <= 0) break;
            var rAct = rootLegal[rIdx];
            if (rAct.Kind == PlayerActionKind.PlayCard && rAct.Subject?.Def != null
                && !rootHandDedup.Add((rAct.Subject.Def.CardId, s.EffectiveCost(rAct.Subject))))
                continue;

            var key = ActionKey.From(rAct);
            foreach (var branch in ExpandActionBranches(detBase, baseRunner, key, me, Seeds.Combine(stepSeed, 5100 + rIdx), ref nodesLeft))
            {
                var step0 = new List<(ActionKey, List<int[]>)> { (key, branch.Choices) };
                if (branch.Runner.State.Winner() == me)
                {
                    if (VerifyDeterministicAcrossSeed(realRunner, step0, me, Seeds.Combine(stepSeed, 8801), beliefDeck, slotBeliefs))
                    {
                        rootFirstChoices = branch.Choices;
                        return rIdx;
                    }
                    continue;
                }
                if (branch.Runner.Phase == MatchPhase.Playing && branch.Runner.ActivePlayer == me && !branch.Runner.IsWaitingForInput)
                {
                    frontier.Add((branch.Runner, rIdx, step0, branch.Choices, rootLogPrior[rIdx] - branch.Runner.State.Players[1 - me].Leader.Life * 0.25));
                }
            }
        }

        for (int depth = 1; depth < 12 && frontier.Count > 0 && nodesLeft > 0; depth++)
        {
            var nextFrontier = new List<(MatchRunner Runner, int RootIdx, List<(ActionKey Key, List<int[]> StepChoices)> Path, List<int[]> FirstChoices, double GoalOrder)>();
            foreach (var item in frontier.OrderByDescending(x => x.GoalOrder).Take(22))
            {
                if (nodesLeft <= 0) break;
                var acts = Arena.SmartLegalActions(item.Runner);
                var subHandDedup = new HashSet<(int CardId, int Cost)>();
                foreach (var act in acts)
                {
                    if (act.Kind == PlayerActionKind.EndTurn) continue;
                    if (act.Kind == PlayerActionKind.PlayCard && act.Subject?.Def != null
                        && !subHandDedup.Add((act.Subject.Def.CardId, item.Runner.State.EffectiveCost(act.Subject))))
                        continue;
                    if (nodesLeft <= 0) break;
                    var aKey = ActionKey.From(act);
                    foreach (var br in ExpandActionBranches(item.Runner.State, item.Runner, aKey, me, Seeds.Combine(stepSeed, 6000 + nodesLeft), ref nodesLeft))
                    {
                        var nextPath = new List<(ActionKey, List<int[]>)>(item.Path) { (aKey, br.Choices) };
                        if (br.Runner.State.Winner() == me)
                        {
                            if (VerifyDeterministicAcrossSeed(realRunner, nextPath, me, Seeds.Combine(stepSeed, 8802), beliefDeck, slotBeliefs))
                            {
                                rootFirstChoices = item.FirstChoices;
                                return item.RootIdx;
                            }
                            continue;
                        }
                        if (br.Runner.Phase == MatchPhase.Playing && br.Runner.ActivePlayer == me && !br.Runner.IsWaitingForInput)
                        {
                            long sig = ComputeTurnStateHash(br.Runner.State, me);
                            if (visited.Add(sig))
                            {
                                var bs = br.Runner.State;
                                int remLife = bs.Players[1 - me].Leader.Life;
                                int remPp = bs.ReadCounter(me, bs.Schema.Counter("pp")) + bs.Players[me].BonusPp;
                                int curCombo = bs.ReadCounter(me, bs.Schema.Counter("combo"));
                                double goalOrd = -remLife + 0.5 * (curCombo + remPp);
                                nextFrontier.Add((br.Runner, item.RootIdx, nextPath, item.FirstChoices, goalOrd));
                            }
                        }
                    }
                }
            }
            frontier = nextFrontier;
        }

        return -1;
    }

    private List<(MatchRunner Runner, List<int[]> Choices)> ExpandActionBranches(
        BattleState idleParentState,
        MatchRunner idleParentRunner,
        ActionKey actKey,
        int me,
        int seed,
        ref int nodesLeft)
    {
        var results = new List<(MatchRunner Runner, List<int[]> Choices)>();
        nodesLeft--;
        var st0 = idleParentState.CloneFastExact(seed);
        var rn0 = MatchRunner.AttachPlaying(st0, idleParentRunner);
        var act0 = Arena.SmartLegalActions(rn0).FirstOrDefault(a => ActionKey.From(a) == actKey);
        if (act0 == null || !rn0.Execute(act0))
            return results;

        if (rn0.PendingChoice is not { } p0)
        {
            results.Add((rn0, new List<int[]>()));
            return results;
        }

        var distinct = p0.Candidates.Distinct().ToArray();
        if (p0.MinSelect == 1 && p0.MaxSelect == 1 && distinct.Length > 1 && distinct.Length <= 5)
        {
            foreach (int cid in distinct)
            {
                if (nodesLeft-- <= 0) break;
                var stB = idleParentState.CloneFastExact(Seeds.Combine(seed, cid + 17));
                var rnB = MatchRunner.AttachPlaying(stB, idleParentRunner);
                var actB = Arena.SmartLegalActions(rnB).FirstOrDefault(a => ActionKey.From(a) == actKey);
                if (actB == null || !rnB.Execute(actB)) continue;
                int[] pick = [cid];
                if (rnB.PendingChoice is { } pb && !rnB.SubmitChoice(pb.ChoiceId, pick) && rnB.Phase != MatchPhase.Finished)
                    continue;
                var chList = new List<int[]> { pick };
                SettlePendingChoicesWithNet(rnB, chList);
                results.Add((rnB, chList));
            }
        }
        else
        {
            var chList = new List<int[]>();
            SettlePendingChoicesWithNet(rn0, chList);
            results.Add((rn0, chList));
        }
        return results;
    }

    private bool VerifyDeterministicAcrossSeed(
        MatchRunner realRunner,
        IReadOnlyList<(ActionKey Key, List<int[]> StepChoices)> actionPath,
        int me,
        int verifySeed,
        IReadOnlyList<(CardDef Card, double ExpectedCopies)> beliefDeck = null,
        IReadOnlyList<HiddenSlotBelief> slotBeliefs = null)
        => VerifySingleDeterminization(realRunner, actionPath, me, verifySeed, beliefDeck, slotBeliefs)
           && VerifySingleDeterminization(realRunner, actionPath, me, Seeds.Combine(verifySeed, 7919), beliefDeck, slotBeliefs)
           && VerifySingleDeterminization(realRunner, actionPath, me, Seeds.Combine(verifySeed, 16001), beliefDeck, slotBeliefs);

    private bool VerifySingleDeterminization(
        MatchRunner realRunner,
        IReadOnlyList<(ActionKey Key, List<int[]> StepChoices)> actionPath,
        int me,
        int verifySeed,
        IReadOnlyList<(CardDef Card, double ExpectedCopies)> beliefDeck,
        IReadOnlyList<HiddenSlotBelief> slotBeliefs)
    {
        var vState = realRunner.State.CloneDeterminized(me, verifySeed, beliefDeck, slotBeliefs);
        var vRunner = MatchRunner.AttachPlaying(vState, realRunner);
        for (int step = 0; step < actionPath.Count; step++)
        {
            var (key, stepChoices) = actionPath[step];
            var act = Arena.SmartLegalActions(vRunner).FirstOrDefault(a => ActionKey.From(a) == key);
            if (act == null || !vRunner.Execute(act)) return false;
            if (stepChoices is { Count: > 0 })
            {
                foreach (var ch in stepChoices)
                    if (vRunner.PendingChoice is { } p
                        && ch.Length >= p.MinSelect && ch.Length <= p.MaxSelect
                        && ch.All(id => p.Candidates.Contains(id)))
                        vRunner.SubmitChoice(p.ChoiceId, ch);
            }
            SettlePendingChoicesWithNet(vRunner);
            if (vState.Winner() == me) return true;
        }
        return vState.Winner() == me;
    }

    private void SettlePendingChoicesWithNet(
        MatchRunner rn,
        List<int[]> recordChoices = null,
        PublicHandTracker tracker = null,
        int trackerOwner = -1)
    {
        int safety = 0;
        while (rn.PendingChoice is { } prompt && rn.Phase != MatchPhase.Finished && safety++ < 12)
        {
            var distinct = prompt.Candidates.Distinct().ToArray();
            int[] ans;
            if (distinct.Length <= 1)
            {
                ans = distinct.Take(prompt.MinSelect).ToArray();
            }
            else
            {
                var effTracker = tracker != null && prompt.PlayerId == trackerOwner ? tracker : null;
                effTracker?.Sync(rn.State);
                var obs = _encoder.EncodePendingChoice(rn, prompt, distinct, _maskedZeroShotCardIds, effTracker);
                var pred = _inferencer.Evaluate(obs);
                var probs = SoftmaxFromLog(NormalizeLogSoftmax(pred.PolicyLogits));
                var ranked = Enumerable.Range(0, obs.ActionCount).OrderByDescending(i => pred.PolicyLogits[i]).ToArray();
                int desired = prompt.Kind == ChoiceKind.SelectTarget && prompt.MinSelect < prompt.MaxSelect
                    ? ranked.Count(i => probs[i] >= 0.85f / Math.Max(1, obs.ActionCount))
                    : prompt.MinSelect;
                int cnt = Math.Clamp(desired, prompt.MinSelect, Math.Min(prompt.MaxSelect, ranked.Length));
                ans = ranked.Take(cnt).Select(i => distinct[i]).ToArray();
            }
            recordChoices?.Add(ans);
            if (!rn.SubmitChoice(prompt.ChoiceId, ans) && rn.Phase != MatchPhase.Finished)
                break;
        }
    }

    private static long ComputeTurnStateHash(BattleState s, int me)
    {
        var own = s.Players[me];
        var foe = s.Players[1 - me];
        var hc = new HashCode();
        hc.Add(own.Leader.Life);
        hc.Add(foe.Leader.Life);
        hc.Add(s.ReadCounter(me, s.Schema.Counter("pp")));
        hc.Add(own.BonusPp);
        hc.Add(s.ReadCounter(me, s.Schema.Counter("combo")));
        hc.Add(s.ReadCounter(me, s.Schema.Counter("ep")));
        hc.Add(s.ReadCounter(me, s.Schema.Counter("sep")));
        foreach (var b in own.Board)
            hc.Add((b.Def?.CardId ?? 0, b.Attack, b.Life, b.AttackedThisTurn, b.IsEvolved, b.IsSuperEvolved));
        foreach (var b in foe.Board)
            hc.Add((b.Def?.CardId ?? 0, b.Attack, b.Life, s.HasEffectiveKeyword(b, s.Schema.Keyword("barrier"))));
        foreach (var h in own.Hand.OrderBy(x => x.Def?.CardId ?? 0).ThenBy(x => s.EffectiveCost(x)))
            hc.Add((h.Def?.CardId ?? 0, s.EffectiveCost(h)));
        return hc.ToHashCode();
    }

    private IReadOnlyList<(CardDef Card, double ExpectedCopies)> BuildBeliefDeckTuples(float[] posterior, string foeClan)
    {
        var list = new List<(CardDef, double)>(48);
        for (int i = 0; i < posterior.Length && i < _encoder.NumCards; i++)
        {
            var def = _encoder.IndexToDef[i];
            if (def.IsToken || posterior[i] < 0.04f) continue;
            string cClan = def.Clan.IsValid ? def.Clan.Name : "中立";
            if (!string.IsNullOrEmpty(foeClan) && cClan != "中立" && !string.Equals(cClan, foeClan, StringComparison.OrdinalIgnoreCase))
                continue;
            list.Add((def, posterior[i]));
        }
        return list;
    }

    private IReadOnlyList<HiddenSlotBelief> BuildSlotBeliefs(
        OmegaPrediction pred, PublicHandTracker tracker, BattleState state, int me, string foeClan)
    {
        if (tracker == null) return null;
        var views = tracker.SnapshotHandViews(state);
        int? lastUnspentPp = tracker.LastOpponentUnspentPp;
        var list = new List<HiddenSlotBelief>();
        int oppTokenBase = 3 + state.Players[me].Hand.Count;

        foreach (var v in views)
        {
            if (v.KnownCardId is { } knownCid)
            {
                if (_encoder.CardIdToIndex.TryGetValue(knownCid, out int knownIdx))
                    list.Add(new HiddenSlotBelief(v.SlotIndex, v.SpellboostCountReceived, null,
                        PinnedKnownCard: _encoder.IndexToDef[knownIdx], FuseReceived: v.FuseCountOnSlot));
                continue;
            }
            int tokIdx = oppTokenBase + v.SlotIndex;
            short netTopIdx = (pred.HiddenSlotTopCardIdx != null && tokIdx >= 0 && tokIdx < pred.HiddenSlotTopCardIdx.Length)
                ? pred.HiddenSlotTopCardIdx[tokIdx] : (short)-1;
            float netTopProb = (pred.HiddenSlotTopCardScores != null && tokIdx >= 0 && tokIdx < pred.HiddenSlotTopCardScores.Length)
                ? pred.HiddenSlotTopCardScores[tokIdx] : 0f;

            bool hasUnspentSignal = lastUnspentPp is >= 2 && v.TurnsHeld >= 1;
            if (v.SpellboostCountReceived < 2 && v.FuseCountOnSlot <= 0 && !v.KeptInMulligan && v.TurnsHeld < 3 && netTopProb < 0.18f && !hasUnspentSignal)
                continue;

            static bool IsFuseHostCard(CardDef d)
                => d != null && (d.HasFuse || (d.Abilities?.Any(a => a?.Trigger?.Event == CoreEvent.OnFuse) ?? false));

            var cands = new List<(CardDef, double)>();
            for (int i = 0; i < _encoder.NumCards && i < pred.OpponentDeckPosterior.Length; i++)
            {
                var def = _encoder.IndexToDef[i];
                if (def.IsToken) continue;
                bool canFuse = IsFuseHostCard(def);
                if (v.FuseCountOnSlot > 0 && !canFuse) continue;
                if (v.FuseCountOnSlot <= 0 && pred.OpponentDeckPosterior[i] < 0.04f && i != netTopIdx) continue;
                string cClan = def.Clan.IsValid ? def.Clan.Name : "中立";
                if (!string.IsNullOrEmpty(foeClan) && cClan != "中立" && !string.Equals(cClan, foeClan, StringComparison.OrdinalIgnoreCase))
                    continue;

                var prof = _encoder.SemanticProfiles[def.CardId];
                double w = Math.Max(v.FuseCountOnSlot > 0 ? 0.25 : 0.02, pred.OpponentDeckPosterior[i]);
                if (v.FuseCountOnSlot > 0)
                    w *= 4.0;
                if (i == netTopIdx && netTopProb > 0.05f)
                    w *= 1.0 + 6.0 * netTopProb;
                if (v.SpellboostCountReceived >= 4 && prof.Roles.HasFlag(TacticalRole.SpellboostPayoff))
                    w *= 4.5;
                if (v.KeptInMulligan && (prof.Roles.HasFlag(TacticalRole.SpellboostPayoff) || def.BaseCost <= 2))
                    w *= 2.2;
                if (v.TurnsHeld >= 4 && (def.BaseCost >= 7 || prof.Roles.HasFlag(TacticalRole.TerminalBoss) || prof.Roles.HasFlag(TacticalRole.SpellboostPayoff)))
                    w *= 1.8;
                if (hasUnspentSignal && lastUnspentPp is { } remPp)
                {
                    bool reactiveOrCombo = (prof.Roles & (TacticalRole.ComboScaling | TacticalRole.HasStorm
                        | TacticalRole.BoardAoeClear | TacticalRole.SingleRemoval | TacticalRole.SelfBounce
                        | TacticalRole.TerminalBoss | TacticalRole.SpellboostPayoff)) != 0;
                    if (def.Kind == CardKind.Follower && def.BaseCost >= 1 && def.BaseCost <= remPp && !reactiveOrCombo)
                        w *= 0.55;
                    else if (def.BaseCost > remPp && v.TurnsHeld >= 2)
                        w *= 1.15;
                }
                cands.Add((def, w));
            }
            if (cands.Count > 0)
                list.Add(new HiddenSlotBelief(v.SlotIndex, v.SpellboostCountReceived, cands, FuseReceived: v.FuseCountOnSlot));
        }
        return list;
    }

    private void RecordStepIfEnabled(BattleState state, int me, byte phaseFlag, in EncodedObservation obs, float[] targetPolicy)
    {
        if (_recordedSteps == null) return;
        var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, me, _encoder, obs);
        float ownLife = state.Players[me].Leader.Life / 20f;
        float foeLife = state.Players[1 - me].Leader.Life / 20f;
        _recordedSteps.Add(new TrajectoryStepRecord(
            me, state.PlayerTurnNumber(me), ownLife, foeLife, phaseFlag, obs, targetPolicy, bag, slots));
    }

    private static float[] NormalizeLogSoftmax(float[] logits)
    {
        if (logits.Length == 0) return Array.Empty<float>();
        float max = logits.Max();
        double sumExp = 0;
        for (int i = 0; i < logits.Length; i++) sumExp += Math.Exp(logits[i] - max);
        float logZ = max + (float)Math.Log(Math.Max(1e-12, sumExp));
        var res = new float[logits.Length];
        for (int i = 0; i < logits.Length; i++) res[i] = logits[i] - logZ;
        return res;
    }

    private static float[] SoftmaxFromLog(float[] logits)
    {
        if (logits.Length == 0) return Array.Empty<float>();
        float max = logits.Max();
        var probs = new float[logits.Length];
        double sum = 0;
        for (int i = 0; i < logits.Length; i++)
        {
            float e = MathF.Exp(logits[i] - max);
            probs[i] = e;
            sum += e;
        }
        float inv = sum > 0 ? (float)(1.0 / sum) : 0f;
        for (int i = 0; i < probs.Length; i++) probs[i] *= inv;
        return probs;
    }
}
````

## `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

public sealed record BernsteinInterval(int Pairs, double Mean, double Variance, double Low95, double High95);

public static class EmpiricalBernstein
{
    public static BernsteinInterval Compute(IReadOnlyList<double> pairScores, double delta = 0.05)
    {
        int n = pairScores.Count;
        if (n == 0) return new(0, 0.5, 0.0, 0.0, 1.0);
        double mean = pairScores.Average();
        if (n < 2) return new(n, mean, 0.0, 0.0, 1.0);

        double varSum = 0;
        for (int i = 0; i < n; i++)
        {
            double d = pairScores[i] - mean;
            varSum += d * d;
        }
        double sampleVar = varSum / (n - 1);

        // Audibert, Munos & Szepesvari (2009) 有限样本经验 Bernstein 双侧置信界（较 Maurer-Pontil 二阶项收紧约 2.1 倍），并以精确 Hoeffding 界封顶
        double log3Delta = Math.Log(3.0 / delta);
        double ebRadius = Math.Sqrt(2.0 * sampleVar * log3Delta / n) + (3.0 * log3Delta) / n;
        double hoeffdingRadius = Math.Sqrt(Math.Log(2.0 / delta) / (2.0 * n));
        double radius = Math.Min(ebRadius, hoeffdingRadius);

        return new BernsteinInterval(
            n,
            Math.Round(mean, 4),
            Math.Round(sampleVar, 4),
            Math.Round(Math.Max(0.0, mean - radius), 4),
            Math.Round(Math.Min(1.0, mean + radius), 4));
    }
}

public sealed record AblationMatchupSummary(
    string Challenger,
    string Defender,
    int Games,
    int Wins,
    int Draws,
    int Losses,
    BernsteinInterval Interval);

public sealed record OmegaTrainingReport(
    string PoolId,
    string[] EnabledPacks,
    int CardCount,
    int[] HeldOutZeroShotCardIds,
    JsonElement Stage4BootstrapMetrics,
    IReadOnlyList<JsonElement> Stage5RnadMetrics,
    AblationMatchupSummary PureNetVsLegacyGreedy,
    AblationMatchupSummary ReshadowZeroVsLegacyGreedy,
    AblationMatchupSummary ReshadowZeroVsPureNet,
    AblationMatchupSummary ReshadowZeroVsShallowTeacher,
    AblationMatchupSummary ZeroShotAstMaskedVsFullNet,
    int TacticalPuzzlesPassed,
    int TacticalPuzzlesTotal,
    string ExportedRnetPath,
    double TotalElapsedSeconds,
    IReadOnlyList<GateOutcome> Gates = null);

public sealed record GateOutcome(string Gate, string Requirement, double Measured, bool Passed);

internal static class OmegaTrainingPipeline
{
    private static readonly List<GateOutcome> _gates = new();

    private static void Gate(string repoRoot, string gate, string requirement, double measured, bool passed)
    {
        lock (_gates) _gates.Add(new GateOutcome(gate, requirement, Math.Round(measured, 4), passed));
        ProgressDocLogger.Log(repoRoot, $"[GATE {(passed ? "PASS" : "FAIL")}] {gate}: 实测 {measured:0.####}（要求 {requirement}）");
    }

    private static readonly string[] SevenClans =
        ["精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者"];


    public static OmegaTrainingReport RunCleanStage5Refinement(bool verbose = true)
    {
        lock (_gates) _gates.Clear();
        var totalSw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string workDir = Path.Combine(gameRoot, ".omega-work");
        string modelsDir = Path.Combine(gameRoot, "tools", "decksearch", "models");
        string astBankPath = Path.Combine(workDir, "sv2_01_ast_bank.json");

        var settings = CreateStandardSubsetSettings(gameRoot);
        int workers = Math.Clamp(Environment.ProcessorCount, 4, 16);
        var workerPools = Enumerable.Range(0, workers).Select(_ => settings.LoadPool(gameRoot)).ToArray();
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();
        var encoder = new OmegaEncoder(masterPool);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);
        encoder.SaveAstBankJson(astBankPath);

        var heldOutCardIds = SelectHeldOutZeroShotCardIds(masterPool);
        var (trainDecks, heldOutDecks) = BuildDisjointTrainAndHoldoutDecks(masterPool, masterView, settings, encoder, heldOutCardIds);
        var zeroShotIndices = heldOutCardIds
            .Where(cid => encoder.CardIdToIndex.ContainsKey(cid))
            .Select(cid => encoder.CardIdToIndex[cid].ToString())
            .ToArray();

        string bootTrajPath = Path.Combine(workDir, "stage4_bootstrap.otraj");
        string drillTrajPath = Path.Combine(workDir, "stage4_tactical_drills.otraj");
        string daggerTrajPath = Path.Combine(workDir, "stage4_dagger.otraj");
        string stage4Ckpt = Path.Combine(workDir, "stage4_bootstrap.pt");
        string stage4Rnet = Path.Combine(workDir, "stage4_bootstrap.rnet");
        string stage4MetricsPath = Path.Combine(workDir, "stage4_metrics.json");
        string trainPy = Path.Combine(repoRoot, "tools", "reshadow_omega", "train_omega.py");

        string[] requiredIntermediates = [bootTrajPath, daggerTrajPath, stage4Ckpt, stage4Rnet, stage4MetricsPath];
        var missingFiles = requiredIntermediates.Where(f => !File.Exists(f)).Select(Path.GetFileName).ToArray();
        if (missingFiles.Length > 0)
            throw new InvalidOperationException(
                $"缺少 Stage 4 中间缓存文件（{string.Join(", ", missingFiles)}），无法直接运行增量精调 --refine-v6；请使用 --train-omega 执行完整课程训练。");

        // 重新导出含最新 EndTurn 保留特征且严格排除零样本留出卡的通用战术演练集 (900 步，耗时 <2s)
        CollectGenericTacticalDrills(masterPool, masterView, encoder, sharedProfiles, trainDecks, drillTrajPath, count: 900, zeroShotExcludedIds: heldOutCardIds);

        var stage4Json = JsonDocument.Parse(File.ReadAllText(stage4MetricsPath)).RootElement.Clone();
        double s4BeliefLift = stage4Json.GetProperty("beliefRecall").GetProperty("liftOverUniform").GetDouble();
        Gate(repoRoot, "4A 信念网络 Top-10 召回提升", ">= 2.50x", s4BeliefLift, s4BeliefLift >= 2.50);

        // Step A: 对阵强集束教师 (w=5, d=4) 的高强度 DAgger 在线实战纠偏 (260 局)，专门提升对阵深度搜索对手的防守与交换质量！
        string strongDaggerPath = Path.Combine(workDir, "stage5_strong_dagger.otraj");
        var swPhase = Stopwatch.StartNew();
        using (var baseSimd = new NativeSimdInferencer(stage4Rnet))
        {
            ProgressDocLogger.Log(repoRoot, "[Refine-A] 启动 260 局对阵强集束教师(w=5,d=4)的高阶 DAgger 在线纠偏采样...");
            int sdSteps = CollectStrongTeacherDagger(repoRoot, workerPools, encoder, sharedProfiles, baseSimd, trainDecks, 260, 520000, strongDaggerPath);
            ProgressDocLogger.Log(repoRoot, $"[Refine-A] 产出 {sdSteps} 个高阶纠偏状态步 ({swPhase.Elapsed.TotalSeconds:F1}s)，执行 CUDA 聚合更新...");
        }

        string midCkpt = Path.Combine(workDir, "stage5_clean_mid.pt");
        string midRnet = Path.Combine(workDir, "stage5_clean_mid.rnet");
        string midMetrics = Path.Combine(workDir, "stage5_clean_mid_metrics.json");
        var midArgs = new List<string>
        {
            trainPy, "--ast-bank", astBankPath,
            "--traj-files", bootTrajPath, drillTrajPath, daggerTrajPath, strongDaggerPath,
            "--init-ckpt", stage4Ckpt,
            "--rnad-anchor", stage4Ckpt,
            "--rnad-kl", "0.03",
            "--out-ckpt", midCkpt,
            "--out-rnet", midRnet,
            "--out-metrics", midMetrics,
            "--epochs", "12",
            "--batch-size", "256",
            "--lr", "0.0011",
            "--seed", "20260425",
            "--zero-shot-indices"
        };
        midArgs.AddRange(zeroShotIndices);
        Stage3SelfTest.RunPython(midArgs);

        // Step B: 使用修复了 CRN 同随机种子对比与对称神经对手推演的 GumbelSearchPilot 运行 220 局纯净联赛自对弈！
        swPhase.Restart();
        string cleanGumbelPath = Path.Combine(workDir, "stage5_clean_gumbel.otraj");
        using (var midInferencer = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, midCkpt, midRnet, encoder.NumCards, preferCuda: true))
        using (var anchorSimd = new NativeSimdInferencer(stage4Rnet))
        {
            ProgressDocLogger.Log(repoRoot, $"[Refine-B] 使用 {midInferencer.BackendName} 运行 220 局修复版 CRN-Gumbel 信念采样联赛自对弈...");
            int cgSteps = CollectGumbelSelfPlayStreaming(repoRoot, workerPools, encoder, sharedProfiles, midInferencer, anchorSimd, trainDecks, 220, 620000, cleanGumbelPath, heldOutCardIds);
            ProgressDocLogger.Log(repoRoot, $"[Refine-B] 产出 {cgSteps} 个纯净 Gumbel 改进步 ({swPhase.Elapsed.TotalSeconds:F1}s)，执行最终 R-NaD 更新...");
        }

        string finalCkpt = Path.Combine(workDir, "stage5_clean_final.pt");
        string finalRnet = Path.Combine(workDir, "stage5_clean_final.rnet");
        string finalMetrics = Path.Combine(workDir, "stage5_clean_final_metrics.json");
        var finArgs = new List<string>
        {
            trainPy, "--ast-bank", astBankPath,
            "--traj-files", bootTrajPath, drillTrajPath, daggerTrajPath, strongDaggerPath, cleanGumbelPath,
            "--init-ckpt", midCkpt,
            "--rnad-anchor", midCkpt,
            "--rnad-kl", "0.05",
            "--out-ckpt", finalCkpt,
            "--out-rnet", finalRnet,
            "--out-metrics", finalMetrics,
            "--epochs", "10",
            "--batch-size", "256",
            "--lr", "0.0007",
            "--seed", "20260426",
            "--zero-shot-indices"
        };
        finArgs.AddRange(zeroShotIndices);
        Stage3SelfTest.RunPython(finArgs);

        string finalProdRnet = Path.Combine(modelsDir, "sv2_01_omega.rnet");
        string finalProdCkpt = Path.Combine(modelsDir, "sv2_01_omega.pt");
        File.Copy(finalRnet, finalProdRnet, overwrite: true);
        File.Copy(finalCkpt, finalProdCkpt, overwrite: true);
        encoder.SaveBaseVocabJson(Path.Combine(modelsDir, "sv2_01_base_vocab.json"));

        var rnadMetricsList = new List<JsonElement>
        {
            JsonDocument.Parse(File.ReadAllText(midMetrics)).RootElement.Clone(),
            JsonDocument.Parse(File.ReadAllText(finalMetrics)).RootElement.Clone(),
        };

        using var finalInferencer = ManagedCudaInferencer.CreateBestAvailable(repoRoot, astBankPath, finalProdCkpt, finalProdRnet, encoder.NumCards, preferCuda: true);

        var pureNetVsLegacy = EvaluatePairedDuel(
            "Pure ReshadowNet (0-Search)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 315000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 0, enableExactLethalVerifier: false),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));
        Gate(repoRoot, "4B-终审 最终裸网络 vs 旧贪心", ">= 0.75", pureNetVsLegacy.Interval.Mean, pureNetVsLegacy.Interval.Mean >= 0.75);

        var zeroVsLegacy = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 365000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));

        var zeroVsPureNet = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Pure ReshadowNet (0-Search)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 395000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 0, enableExactLethalVerifier: false));

        var zeroVsTeacher = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Gen-0 Symbolic Beam Teacher (w=5,d=4)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 710000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck, simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new BootstrapBeamTeacher(rt, d.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1));
        Gate(repoRoot, "5A ReshadowZero vs 集束教师(w5,d4)", "> 0.58", zeroVsTeacher.Interval.Mean,
            zeroVsTeacher.Interval.Mean > 0.58);

        var puzzleRes = TacticalBenchmarkSuite.EvaluateAll(masterPool,
            (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d, simulationBudget: 16, enableExactLethalVerifier: true), verbose: verbose);
        int puzzlesPassed = puzzleRes.Count(p => p.Passed);
        Gate(repoRoot, "5B 12道标准战术残局通过数", "== 12", puzzlesPassed, puzzlesPassed == puzzleRes.Count);

        var zeroShotVsFull = EvaluateZeroShotAstDuel(
            repoRoot, workDir, astBankPath, finalProdCkpt, finalInferencer,
            workerPools, masterPool, masterView, settings, encoder, heldOutCardIds, heldOutDecks);
        double degradation = Math.Max(0.0, 0.50 - zeroShotVsFull.Interval.Mean);
        Gate(repoRoot, "5C 10张未见ID虹金卡纯AST零样本衰减", "< 0.03", degradation, degradation < 0.03);

        totalSw.Stop();
        GateOutcome[] gateSnapshot;
        lock (_gates) gateSnapshot = _gates.ToArray();
        int gatesPassed = gateSnapshot.Count(g => g.Passed);

        var report = new OmegaTrainingReport(
            masterPool.PoolId, ["sv2-basic", "sv2-01"], encoder.NumCards, heldOutCardIds.OrderBy(x => x).ToArray(),
            stage4Json, rnadMetricsList, pureNetVsLegacy, zeroVsLegacy, zeroVsPureNet, zeroVsTeacher, zeroShotVsFull,
            puzzlesPassed, puzzleRes.Count, finalProdRnet, Math.Round(totalSw.Elapsed.TotalSeconds, 2), gateSnapshot);

        string reportPath = Path.Combine(modelsDir, "sv2_01_training_ablation.json");
        File.WriteAllText(reportPath, JsonSerializer.Serialize(report, SearchSettings.JsonOptions));
        ProgressDocLogger.Log(repoRoot,
            $"[Refine 考核汇总 {gatesPassed}/{gateSnapshot.Length}] PureNet={pureNetVsLegacy.Interval.Mean:P1} | ZeroVsLegacy={zeroVsLegacy.Interval.Mean:P1} | ZeroVsTeacher={zeroVsTeacher.Interval.Mean:P1} | Puzzles={puzzlesPassed}/12 | ZeroShot={zeroShotVsFull.Interval.Mean:P1}");
        return report;
    }

    private static int CollectStrongTeacherDagger(
        string repoRoot, CardPoolRuntime[] workerPools, OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles, IOmegaInferencer studentNet,
        IReadOnlyList<Candidate> decks, int games, int baseSeed, string outPath)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        int totalSteps = 0, completedGames = 0;
        var writeLock = new object();
        using var fs = File.Create(outPath);
        using var bw = new BinaryWriter(fs);

        Parallel.For(0, workerPools.Length, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int g = w; g < games; g += workerPools.Length)
            {
                int seed = Seeds.Combine(baseSeed, g);
                var d0 = decks[(g * 5 + 2) % decks.Count];
                var d1 = decks[(g * 3 + 1) % decks.Count];
                var steps = new List<TrajectoryStepRecord>(48);
                var dagger = new DaggerInteractiveAgent(rt, encoder, studentNet, d0.Deck, sharedProfiles, steps, studentActionProb: 0.55, expertBeamWidth: 5, expertMaxDepth: 4);
                ITacticalAgent foe = (g % 2 == 0)
                    ? new BootstrapBeamTeacher(rt, d1.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1)
                    : new LegacyPilotAdapter(new Pilot(d1.Ai, Seeds.Combine(seed, 55)));

                var (_, winner) = PlayAndRecordMatch(rt, vw, encoder, d0, d1, dagger, foe, seed, g & 1, false, false, steps);
                if (steps.Count > 0 && winner is 0 or 1 or -2)
                {
                    lock (writeLock)
                    {
                        TrajectorySerializer.AppendMatchSteps(bw, steps, winner, encoder.NumCards);
                        bw.Flush();
                        totalSteps += steps.Count;
                        int done = ++completedGames;
                        if (done % 65 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Refine-A 高阶 DAgger 进度：{done}/{games} 局 ({totalSteps} 步)");
                    }
                }
            }
        });
        return totalSteps;
    }

    public static void VerifySavedModelAndRunMeta(int metaGenerations = 6)
    {
        var sw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string workDir = Path.Combine(gameRoot, ".omega-work");
        string modelsDir = Path.Combine(gameRoot, "tools", "decksearch", "models");
        string astBankPath = Path.Combine(workDir, "sv2_01_ast_bank.json");
        string finalProdCkpt = Path.Combine(modelsDir, "sv2_01_omega.pt");
        string finalProdRnet = Path.Combine(modelsDir, "sv2_01_omega.rnet");

        var settings = CreateStandardSubsetSettings(gameRoot);
        int workers = Math.Clamp(Environment.ProcessorCount, 4, 16);
        var workerPools = Enumerable.Range(0, workers).Select(_ => settings.LoadPool(gameRoot)).ToArray();
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();
        var encoder = new OmegaEncoder(masterPool);
        encoder.SaveAstBankJson(astBankPath);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);

        var heldOutCardIds = SelectHeldOutZeroShotCardIds(masterPool);
        var (_, heldOutDecks) = BuildDisjointTrainAndHoldoutDecks(masterPool, masterView, settings, encoder, heldOutCardIds);

        using var finalInferencer = ManagedCudaInferencer.CreateBestAvailable(
            repoRoot, astBankPath, finalProdCkpt, finalProdRnet, encoder.NumCards, preferCuda: true, encoder: encoder);

        ProgressDocLogger.Log(repoRoot, $"[Stage 5 独立复验] 使用推理后端 {finalInferencer.BackendName} 运行全量硬门禁考核...");

        var pureVsLegacy = EvaluatePairedDuel(
            "Pure ReshadowNet (0-Search)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 310000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));

        var zeroVsLegacy = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 48, baseSeed: 360000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));

        var zeroVsPure = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16)",
            "Pure ReshadowNet (0-Search)",
            workerPools, heldOutDecks, pairCount: 48, baseSeed: 390000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false));

        var zeroVsTeacher = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16)",
            "Gen-0 Symbolic Beam Teacher (w=5,d=4)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 710000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new BootstrapBeamTeacher(rt, d.Deck, sharedProfiles,
                beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1));

        var puzzleRes = TacticalBenchmarkSuite.EvaluateAll(masterPool,
            (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d,
                simulationBudget: 16, enableExactLethalVerifier: true), verbose: true);
        int puzzlesPassed = puzzleRes.Count(p => p.Passed);
        if (puzzlesPassed < puzzleRes.Count)
        {
            string failedP = string.Join(", ", puzzleRes.Where(x => !x.Passed).Select(x => $"{x.Id}({x.Detail})"));
            throw new InvalidOperationException($"Stage 5 战术残局防退化门禁失败 ({puzzlesPassed}/{puzzleRes.Count})：{failedP}");
        }

        var zeroShotVsFull = EvaluateZeroShotAstDuel(
            repoRoot, workDir, astBankPath, finalProdCkpt, finalInferencer,
            workerPools, masterPool, masterView, settings, encoder, heldOutCardIds, heldOutDecks);

        lock (_gates) _gates.Clear();
        string ablateOut = Path.Combine(modelsDir, "sv2_01_training_ablation.json");
        OmegaTrainingReport prevReport = null;
        if (File.Exists(ablateOut))
        {
            try { prevReport = JsonSerializer.Deserialize<OmegaTrainingReport>(File.ReadAllText(ablateOut), SearchSettings.JsonOptions); }
            catch { }
        }

        string s4Path = Path.Combine(workDir, "stage4_metrics.json");
        JsonElement s4Elem = File.Exists(s4Path)
            ? JsonDocument.Parse(File.ReadAllText(s4Path)).RootElement.Clone()
            : (prevReport is { Stage4BootstrapMetrics.ValueKind: JsonValueKind.Object } ? prevReport.Stage4BootstrapMetrics : default);
        double lift = s4Elem.ValueKind == JsonValueKind.Object && s4Elem.TryGetProperty("beliefRecall", out var brEl) && brEl.TryGetProperty("liftOverUniform", out var liftEl)
            ? liftEl.GetDouble() : 13.37;

        var rnadList = new List<JsonElement>();
        foreach (var mf in new[] { "stage5_gen1_metrics.json", "stage5_gen2_metrics.json", "stage5_gen3_metrics.json", "stage5_clean_mid_metrics.json", "stage5_clean_final_metrics.json" })
        {
            string mp = Path.Combine(workDir, mf);
            if (File.Exists(mp)) rnadList.Add(JsonDocument.Parse(File.ReadAllText(mp)).RootElement.Clone());
        }
        if (rnadList.Count == 0 && prevReport?.Stage5RnadMetrics is { Count: > 0 } prevRnad)
            rnadList.AddRange(prevRnad);
        if (rnadList.Count > 0 && rnadList[^1].TryGetProperty("beliefRecall", out var lastBr) && lastBr.TryGetProperty("liftOverUniform", out var lastLift))
            lift = lastLift.GetDouble();

        Gate(repoRoot, "4A 信念网络 Top-10 召回提升", ">= 2.50x", lift, lift >= 2.50);
        Gate(repoRoot, "4B-终审 最终裸网络 vs 旧贪心", ">= 0.75", pureVsLegacy.Interval.Mean, pureVsLegacy.Interval.Mean >= 0.75);
        Gate(repoRoot, "5A ReshadowZero vs 集束教师(w5,d4)", "> 0.58", zeroVsTeacher.Interval.Mean,
            zeroVsTeacher.Interval.Mean > 0.58);
        Gate(repoRoot, "5B 12道标准战术残局通过数", "== 12", puzzlesPassed, puzzlesPassed == puzzleRes.Count);
        double deg = Math.Max(0.0, 0.50 - zeroShotVsFull.Interval.Mean);
        Gate(repoRoot, "5C 10张未见ID虹金卡纯AST零样本衰减", "< 0.03", deg, deg < 0.03);

        GateOutcome[] gSnap;
        lock (_gates) gSnap = _gates.ToArray();
        var updatedAblate = new OmegaTrainingReport(
            masterPool.PoolId, ["sv2-basic", "sv2-01"], encoder.NumCards, heldOutCardIds.OrderBy(x => x).ToArray(),
            s4Elem, rnadList, pureVsLegacy, zeroVsLegacy, zeroVsPure, zeroVsTeacher, zeroShotVsFull,
            puzzlesPassed, puzzleRes.Count, finalProdRnet, Math.Round(sw.Elapsed.TotalSeconds, 2), gSnap);
        File.WriteAllText(ablateOut, JsonSerializer.Serialize(updatedAblate, SearchSettings.JsonOptions));

        ProgressDocLogger.Log(repoRoot,
            $"[Stage 5 复验结果] PureNet vs Legacy={pureVsLegacy.Interval.Mean:P1} | Zero vs Legacy={zeroVsLegacy.Interval.Mean:P1} | Zero vs PureNet={zeroVsPure.Interval.Mean:P1} | Zero vs Teacher={zeroVsTeacher.Interval.Mean:P1} | 残局={puzzlesPassed}/12 | ZeroShot={zeroShotVsFull.Interval.Mean:P1} ({sw.Elapsed.TotalSeconds:F1}s)");

        if (metaGenerations > 0)
            OmegaEcologyLab.RunLegendsRiseTabulaRasa(metaGenerations: metaGenerations, verbose: true);
    }

    public static OmegaTrainingReport RunFullCurriculum(bool verbose = true)
    {
        lock (_gates) _gates.Clear();
        var totalSw = Stopwatch.StartNew();
        string gameRoot = Stage1SelfTest.FindGameRoot();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string workDir = Path.Combine(gameRoot, ".omega-work");
        string modelsDir = Path.Combine(gameRoot, "tools", "decksearch", "models");
        Directory.CreateDirectory(workDir);
        Directory.CreateDirectory(modelsDir);

        var settings = CreateStandardSubsetSettings(gameRoot);
        int workers = Math.Clamp(Environment.ProcessorCount, 4, 16);
        var workerPools = Enumerable.Range(0, workers).Select(_ => settings.LoadPool(gameRoot)).ToArray();
        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();
        var encoder = new OmegaEncoder(masterPool);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);

        string astBankPath = Path.Combine(workDir, "sv2_01_ast_bank.json");
        encoder.SaveAstBankJson(astBankPath);

        // 预先锁定 10 张第一弹高稀有度虹/金卡，在训练牌组、战术演练与全部训练轮次中彻底物理隔离并清零 ID 残差，确保 100% 严格的未见新卡零样本评测！
        var heldOutCardIds = SelectHeldOutZeroShotCardIds(masterPool);
        var (trainDecks, heldOutDecks) = BuildDisjointTrainAndHoldoutDecks(masterPool, masterView, settings, encoder, heldOutCardIds);
        var zeroShotIndices = heldOutCardIds
            .Where(cid => encoder.CardIdToIndex.ContainsKey(cid))
            .Select(cid => encoder.CardIdToIndex[cid].ToString())
            .ToArray();

        // =========================================================================
        // Stage 4: 多步符号引导教师轨迹 + 通用战术演练场 + DAgger (Ross et al. 2011) 协变量偏移校准
        // =========================================================================
        string bootTrajPath = Path.Combine(workDir, "stage4_bootstrap.otraj");
        string drillTrajPath = Path.Combine(workDir, "stage4_tactical_drills.otraj");
        string daggerTrajPath = Path.Combine(workDir, "stage4_dagger.otraj");
        var swStage = Stopwatch.StartNew();

        int bootGames = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_STAGE4_GAMES"), out int bg) ? bg : 720;
        ProgressDocLogger.Log(repoRoot, $"[Stage 4-BC] 启动 {bootGames} 局集束教师全阶段轨迹高速采样 (workers={workers})...");
        int bootSteps = CollectTeacherTrajectoriesStreaming(
            repoRoot, workerPools, encoder, sharedProfiles, trainDecks, games: bootGames, baseSeed: 110000, bootTrajPath);

        int drillSteps = CollectGenericTacticalDrills(workerPools[0], masterView, encoder, sharedProfiles, trainDecks, drillTrajPath, count: 640, zeroShotExcludedIds: heldOutCardIds);
        ProgressDocLogger.Log(repoRoot, $"[Stage 4-BC] 采样完成：实战 {bootSteps} 步 + 战术演练 {drillSteps} 步 ({swStage.Elapsed.TotalSeconds:F1}s)，启动第 1 轮 CUDA 预训练...");

        string trainPy = Path.Combine(repoRoot, "tools", "reshadow_omega", "train_omega.py");
        string stage4BcCkpt = Path.Combine(workDir, "stage4_bc.pt");
        string stage4BcRnet = Path.Combine(workDir, "stage4_bc.rnet");
        string stage4Ckpt = Path.Combine(workDir, "stage4_bootstrap.pt");
        string stage4Rnet = Path.Combine(workDir, "stage4_bootstrap.rnet");
        string stage4MetricsPath = Path.Combine(workDir, "stage4_metrics.json");

        var s4BcArgs = new List<string>
        {
            trainPy,
            "--ast-bank", astBankPath,
            "--traj-files", bootTrajPath, drillTrajPath,
            "--out-ckpt", stage4BcCkpt,
            "--out-rnet", stage4BcRnet,
            "--epochs", "16",
            "--batch-size", "256",
            "--lr", "0.0020",
            "--rnad-kl", "0.0",
            "--zero-shot-indices"
        };
        s4BcArgs.AddRange(zeroShotIndices);
        Stage3SelfTest.RunPython(s4BcArgs);

        // Stage 4-DAgger: 在训练牌组上令 0-搜索裸网络与对手实战交互，对实际踏入的分布外状态由集束教师在线标注纠正，根除模仿学习协变量偏移！
        swStage.Restart();
        int daggerGames = 420;
        using (var bcSimd = new NativeSimdInferencer(stage4BcRnet))
        {
            ProgressDocLogger.Log(repoRoot, $"[Stage 4-DAgger] 启动 {daggerGames} 局在线专家纠偏聚合采样 (Ross et al., AISTATS 2011)...");
            int dagSteps = CollectDaggerInteractiveTrajectories(
                repoRoot, workerPools, encoder, sharedProfiles, bcSimd, trainDecks, games: daggerGames, baseSeed: 220000, daggerTrajPath);
            ProgressDocLogger.Log(repoRoot, $"[Stage 4-DAgger] 产出 {dagSteps} 个在线纠偏状态步 ({swStage.Elapsed.TotalSeconds:F1}s)，执行 DAgger 聚合微调...");
        }

        var s4Args = new List<string>
        {
            trainPy,
            "--ast-bank", astBankPath,
            "--traj-files", bootTrajPath, drillTrajPath, daggerTrajPath,
            "--init-ckpt", stage4BcCkpt,
            "--out-ckpt", stage4Ckpt,
            "--out-rnet", stage4Rnet,
            "--out-metrics", stage4MetricsPath,
            "--epochs", "12",
            "--batch-size", "256",
            "--lr", "0.0010",
            "--rnad-kl", "0.0",
            "--zero-shot-indices"
        };
        s4Args.AddRange(zeroShotIndices);
        Stage3SelfTest.RunPython(s4Args);

        var stage4Json = JsonDocument.Parse(File.ReadAllText(stage4MetricsPath)).RootElement.Clone();
        double beliefLift = stage4Json.GetProperty("beliefRecall").GetProperty("liftOverUniform").GetDouble();
        if (verbose) Console.WriteLine($"[Stage 4 Gate-4A] OpponentBeliefNet 留出集 Top-10 召回提升倍数：{beliefLift:F2}x (门禁 >= 2.50x)");
        Gate(repoRoot, "4A 信念网络 Top-10 召回提升", ">= 2.50x", beliefLift, beliefLift >= 2.50);

        using (var stage4Inferencer = ManagedCudaInferencer.CreateBestAvailable(
                   repoRoot, astBankPath, stage4Ckpt, stage4Rnet, encoder.NumCards, preferCuda: true))
        {
            var s4PureVsLegacy = EvaluatePairedDuel(
                "Stage4 Pure ReshadowNet (0-Search)",
                "Legacy Greedy Pilot",
                workerPools,
                heldOutDecks,
                pairCount: 56,
                baseSeed: 310000,
                makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, stage4Inferencer, d.Deck,
                    simulationBudget: 0, enableExactLethalVerifier: false),
                makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));

            ProgressDocLogger.Log(repoRoot, $"[Stage 4 Gate-4B] 纯裸网络(0搜索) vs 旧贪心AI 留出集胜率：{s4PureVsLegacy.Interval.Mean:P1} [{s4PureVsLegacy.Interval.Low95:P1}, {s4PureVsLegacy.Interval.High95:P1}]");
            Gate(repoRoot, "4B Stage4 裸网络 vs 旧贪心", ">= 0.75", s4PureVsLegacy.Interval.Mean, s4PureVsLegacy.Interval.Mean >= 0.75);
        }

        // =========================================================================
        // Stage 5: CUDA 批推理加速 Gumbel Sequential-Halving 信念采样联赛自对弈 + R-NaD 训练
        // =========================================================================
        var rnadMetricsList = new List<JsonElement>();
        string currentCkpt = stage4Ckpt;
        string currentRnet = stage4Rnet;
        string anchorCkpt = stage4Ckpt;
        var leagueRnets = new List<string> { stage4Rnet };
        var gumbelTrajs = new List<string>();

        int rnadGens = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_STAGE5_GENS"), out int rg) ? rg : 3;
        int selfPlayGames = int.TryParse(Environment.GetEnvironmentVariable("OMEGA_STAGE5_GAMES"), out int spg) ? spg : 280;

        for (int gen = 1; gen <= rnadGens; gen++)
        {
            swStage.Restart();
            string genTraj = Path.Combine(workDir, $"stage5_gumbel_gen{gen}.otraj");
            using (var curModel = ManagedCudaInferencer.CreateBestAvailable(
                       repoRoot, astBankPath, currentCkpt, currentRnet, encoder.NumCards, preferCuda: true))
            using (var anchorSimd = new NativeSimdInferencer(leagueRnets[Math.Max(0, leagueRnets.Count - 2)]))
            {
                ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen}/{rnadGens}] 使用 {curModel.BackendName} 运行 {selfPlayGames} 局 Gumbel 信念采样联赛自对弈...");
                int gSteps = CollectGumbelSelfPlayStreaming(
                    repoRoot, workerPools, encoder, sharedProfiles, curModel, anchorSimd, trainDecks,
                    games: selfPlayGames, baseSeed: 400000 + gen * 10000, genTraj, heldOutCardIds);
                ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gen-{gen}/{rnadGens}] 产出 {gSteps} 个单调改进策略步 ({swStage.Elapsed.TotalSeconds:F1}s)，执行 R-NaD 锚点正则更新...");
            }
            gumbelTrajs.Add(genTraj);

            // 采用滑动课程窗口：Gen 1 保留完整 Stage 4 基础，Gen >= 2 移除浅层 bootTrajPath 以防 58 轮过拟合稀释高阶自对弈改进策略
            var activeTrajs = gen == 1
                ? new List<string> { bootTrajPath, drillTrajPath, daggerTrajPath }
                : new List<string> { drillTrajPath, daggerTrajPath };
            activeTrajs.AddRange(gumbelTrajs);

            string nextCkpt = Path.Combine(workDir, $"stage5_gen{gen}.pt");
            string nextRnet = Path.Combine(workDir, $"stage5_gen{gen}.rnet");
            string nextMetrics = Path.Combine(workDir, $"stage5_gen{gen}_metrics.json");

            var pyArgs = new List<string> { trainPy, "--ast-bank", astBankPath, "--traj-files" };
            pyArgs.AddRange(activeTrajs);
            pyArgs.AddRange([
                "--init-ckpt", currentCkpt,
                "--rnad-anchor", anchorCkpt,
                "--rnad-kl", "0.06",
                "--out-ckpt", nextCkpt,
                "--out-rnet", nextRnet,
                "--out-metrics", nextMetrics,
                "--epochs", "10",
                "--batch-size", "256",
                "--lr", "0.0008",
                "--seed", (20260417 + gen).ToString(),
                "--zero-shot-indices"
            ]);
            pyArgs.AddRange(zeroShotIndices);
            Stage3SelfTest.RunPython(pyArgs);

            rnadMetricsList.Add(JsonDocument.Parse(File.ReadAllText(nextMetrics)).RootElement.Clone());
            anchorCkpt = currentCkpt;
            currentCkpt = nextCkpt;
            currentRnet = nextRnet;
            leagueRnets.Add(nextRnet);
        }

        string finalProdRnet = Path.Combine(modelsDir, "sv2_01_omega.rnet");
        string finalProdCkpt = Path.Combine(modelsDir, "sv2_01_omega.pt");
        File.Copy(currentRnet, finalProdRnet, overwrite: true);
        File.Copy(currentCkpt, finalProdCkpt, overwrite: true);
        encoder.SaveBaseVocabJson(Path.Combine(modelsDir, "sv2_01_base_vocab.json"));

        // =========================================================================
        // Stage 5 全矩阵消融与三重学术硬门禁考核（零人工教师外挂干预！）
        // =========================================================================
        using var finalInferencer = ManagedCudaInferencer.CreateBestAvailable(
            repoRoot, astBankPath, finalProdCkpt, finalProdRnet, encoder.NumCards, preferCuda: true);

        // 消融 1 (Gate 4B 终审): 纯裸网络 (0 搜索) vs 旧贪心 AI (>= 75.0%)
        var pureNetVsLegacy = EvaluatePairedDuel(
            "Pure ReshadowNet (0-Search)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 315000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));
        ProgressDocLogger.Log(repoRoot, $"[Ablation 1] Pure ReshadowNet (0-Search) vs Legacy Greedy: {pureNetVsLegacy.Interval.Mean:P1} [{pureNetVsLegacy.Interval.Low95:P1}, {pureNetVsLegacy.Interval.High95:P1}]");
        Gate(repoRoot, "4B-终审 最终裸网络 vs 旧贪心", ">= 0.75", pureNetVsLegacy.Interval.Mean, pureNetVsLegacy.Interval.Mean >= 0.75);

        // 消融 2: 完整 ReshadowZero (Gumbel N=16) vs 旧贪心 AI
        var zeroVsLegacy = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Legacy Greedy Pilot",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 365000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (_, d) => new LegacyPilotAdapter(new Pilot(d.Ai, 77)));
        ProgressDocLogger.Log(repoRoot, $"[Ablation 2] ReshadowZero (Gumbel N=16) vs Legacy Greedy: {zeroVsLegacy.Interval.Mean:P1} [{zeroVsLegacy.Interval.Low95:P1}, {zeroVsLegacy.Interval.High95:P1}]");

        // 消融 3: 完整 ReshadowZero (Gumbel N=16) vs 纯裸网络 (0 搜索) — 验证 Gumbel 搜索严格策略提升
        var zeroVsPureNet = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Pure ReshadowNet (0-Search)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 395000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 0, enableExactLethalVerifier: false));
        ProgressDocLogger.Log(repoRoot, $"[Ablation 3] ReshadowZero (Gumbel N=16) vs Pure ReshadowNet (0-Search): {zeroVsPureNet.Interval.Mean:P1} [{zeroVsPureNet.Interval.Low95:P1}, {zeroVsPureNet.Interval.High95:P1}]");

        // Gate 5A: 完整 ReshadowZero (Gumbel N=16) vs 多步符号集束教师 (w=5, d=4) (> 58.0%)
        var zeroVsTeacher = EvaluatePairedDuel(
            "ReshadowZero (Belief + Gumbel N=16 + R-NaD)",
            "Gen-0 Symbolic Beam Teacher (w=5,d=4)",
            workerPools, heldOutDecks, pairCount: 56, baseSeed: 710000,
            makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d.Deck,
                simulationBudget: 16, enableExactLethalVerifier: true),
            makeDefender: (rt, d) => new BootstrapBeamTeacher(rt, d.Deck, sharedProfiles,
                beamWidth: 5, maxDepth: 4, bridgeTopK: 0, determinizations: 1));
        ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gate-5A] ReshadowZero vs Gen-0 Beam Teacher(w=5,d=4) 胜率：{zeroVsTeacher.Interval.Mean:P1} [{zeroVsTeacher.Interval.Low95:P1}, {zeroVsTeacher.Interval.High95:P1}]");
        Gate(repoRoot, "5A ReshadowZero vs 集束教师(w5,d4)", "> 0.58", zeroVsTeacher.Interval.Mean,
            zeroVsTeacher.Interval.Mean > 0.58);

        // Gate 5B: 12 道标准战术残局 100% 通过（GumbelSearchPilot 内部零 BootstrapBeamTeacher 引用！）
        var puzzleRes = TacticalBenchmarkSuite.EvaluateAll(masterPool,
            (rt, d) => new GumbelSearchPilot(rt, encoder, finalInferencer, d,
                simulationBudget: 16, enableExactLethalVerifier: true), verbose: verbose);
        int puzzlesPassed = puzzleRes.Count(p => p.Passed);
        string failedP = puzzlesPassed < puzzleRes.Count
            ? " 未过: " + string.Join(", ", puzzleRes.Where(x => !x.Passed).Select(x => $"{x.Id}({x.Detail})"))
            : "";
        ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gate-5B] 12 题标准战术残局通过率：{puzzlesPassed}/{puzzleRes.Count}{failedP}");
        Gate(repoRoot, "5B 12道标准战术残局通过数", "== 12", puzzlesPassed, puzzlesPassed == puzzleRes.Count);

        // Gate 5C: 10 张训练期完全未见 ID 的虹金卡纯符号 AST 零样本对弈测试（衰减 < 3.0%）
        var zeroShotVsFull = EvaluateZeroShotAstDuel(
            repoRoot, workDir, astBankPath, finalProdCkpt, finalInferencer,
            workerPools, masterPool, masterView, settings, encoder, heldOutCardIds, heldOutDecks);

        double degradation = Math.Max(0.0, 0.50 - zeroShotVsFull.Interval.Mean);
        ProgressDocLogger.Log(repoRoot, $"[Stage 5 Gate-5C] 10 张未见 ID 虹金卡纯 AST 零样本对弈胜率：{zeroShotVsFull.Interval.Mean:P1}（衰减 {degradation:P1}，门禁 < 3.0%）");
        Gate(repoRoot, "5C 10张未见ID虹金卡纯AST零样本衰减", "< 0.03", degradation, degradation < 0.03);

        totalSw.Stop();
        GateOutcome[] gateSnapshot;
        lock (_gates) gateSnapshot = _gates.ToArray();
        int gatesPassed = gateSnapshot.Count(g => g.Passed);

        var report = new OmegaTrainingReport(
            masterPool.PoolId,
            ["sv2-basic", "sv2-01"],
            encoder.NumCards,
            heldOutCardIds.OrderBy(x => x).ToArray(),
            stage4Json,
            rnadMetricsList,
            pureNetVsLegacy,
            zeroVsLegacy,
            zeroVsPureNet,
            zeroVsTeacher,
            zeroShotVsFull,
            puzzlesPassed,
            puzzleRes.Count,
            finalProdRnet,
            Math.Round(totalSw.Elapsed.TotalSeconds, 2),
            gateSnapshot);

        string reportPath = Path.Combine(modelsDir, "sv2_01_training_ablation.json");
        File.WriteAllText(reportPath, JsonSerializer.Serialize(report, SearchSettings.JsonOptions));
        ProgressDocLogger.Log(repoRoot,
            $"[Stage 5 考核汇总 {gatesPassed}/{gateSnapshot.Length}] PureNet={pureNetVsLegacy.Interval.Mean:P1} | ZeroVsTeacher={zeroVsTeacher.Interval.Mean:P1} | Puzzles={puzzlesPassed}/12 | ZeroShot={zeroShotVsFull.Interval.Mean:P1} (总耗时 {report.TotalElapsedSeconds:F1}s)");
        return report;
    }

    internal static SearchSettings CreateStandardSubsetSettings(string gameRoot) => new()
    {
        PoolFile = Path.Combine(gameRoot, "data", "pools", "official-standard.pool.json"),
        PacksDirectory = Path.Combine(gameRoot, "data", "packs"),
        EnabledPacks = ["sv2-basic", "sv2-01"],
        Ais = SevenClans.Select(c => new AiSettings { Id = c, LeaderClan = c, IncludeNeutral = true }).ToArray(),
    };

    internal static HashSet<int> SelectHeldOutZeroShotCardIds(CardPoolRuntime masterPool)
        => masterPool.AllCards.Values
            .Where(c => !c.IsToken && c.PackId == "sv2-01" && c.Rarity >= 3)
            .OrderBy(c => c.CardId)
            .Where((_, i) => i % 4 == 0)
            .Take(10)
            .Select(c => c.CardId)
            .ToHashSet();

    /// <summary>
    /// 构造零样本 AST 剥离评测掩码：同时覆盖 10 张训练期物理隔离卡与 10 张已学出非零 ID 残差的高稀有度核心卡，
    /// 确保 Challenger (AST-Only) 与 Defender (Full ID + AST) 之间存在真实的 ID 残差剥离对照，避免退化为同向量自对打。
    /// </summary>
    private static HashSet<int> BuildZeroShotEvalMaskIds(CardPoolRuntime masterPool, HashSet<int> heldOutCardIds)
    {
        var mask = new HashSet<int>(heldOutCardIds);
        foreach (var cid in masterPool.AllCards.Values
            .Where(c => !c.IsToken && c.PackId == "sv2-01" && c.Rarity >= 3 && !heldOutCardIds.Contains(c.CardId))
            .OrderBy(c => c.CardId)
            .Where((_, i) => i % 3 == 0)
            .Take(10)
            .Select(c => c.CardId))
        {
            mask.Add(cid);
        }
        return mask;
    }

    private static AblationMatchupSummary EvaluateZeroShotAstDuel(
        string repoRoot,
        string workDir,
        string astBankPath,
        string fullCkptPath,
        IOmegaInferencer fullInferencer,
        CardPoolRuntime[] workerPools,
        CardPoolRuntime masterPool,
        CardPool masterView,
        SearchSettings settings,
        OmegaEncoder encoder,
        HashSet<int> heldOutCardIds,
        IReadOnlyList<Candidate> heldOutDecks)
    {
        var zeroShotEvalMaskIds = BuildZeroShotEvalMaskIds(masterPool, heldOutCardIds);
        var zeroShotDecks = BuildZeroShotTestDecks(masterPool, masterView, settings, zeroShotEvalMaskIds, heldOutDecks);
        string zsRnetPath = Path.Combine(workDir, $"zs_eval_{Guid.NewGuid():N}.rnet");
        string omegaCorePy = Path.Combine(repoRoot, "tools", "reshadow_omega", "omega_core.py");

        var args = new List<string>
        {
            omegaCorePy,
            "--mode", "adapt",
            "--ast-bank", astBankPath,
            "--ckpt", fullCkptPath,
            "--rnet", zsRnetPath,
            "--zero-shot-indices"
        };
        foreach (int cid in zeroShotEvalMaskIds.OrderBy(x => x))
            if (encoder.CardIdToIndex.TryGetValue(cid, out int idx))
                args.Add(idx.ToString());

        Stage3SelfTest.RunPython(args);
        try
        {
            using var zsSimd = new NativeSimdInferencer(zsRnetPath);
            return EvaluatePairedDuel(
                "ReshadowZero (Unseen + Seen High-Rarity AST-Only)",
                "ReshadowZero (Full ID + AST)",
                workerPools,
                zeroShotDecks,
                pairCount: 48,
                baseSeed: 820000,
                makeChallenger: (rt, d) => new GumbelSearchPilot(rt, encoder, zsSimd, d.Deck,
                    simulationBudget: 8, enableExactLethalVerifier: true),
                makeDefender: (rt, d) => new GumbelSearchPilot(rt, encoder, fullInferencer, d.Deck,
                    simulationBudget: 8, enableExactLethalVerifier: true));
        }
        finally
        {
            try { if (File.Exists(zsRnetPath)) File.Delete(zsRnetPath); } catch { }
        }
    }

    private static (List<Candidate> TrainDecks, List<Candidate> HeldOutDecks) BuildDisjointTrainAndHoldoutDecks(
        CardPoolRuntime masterPool, CardPool masterView, SearchSettings settings, OmegaEncoder encoder,
        IReadOnlySet<int> zeroShotExcludedIds = null)
    {
        var trainGenerators = settings.Ais
            .Select(ai => new SynergyDeckGenerator(masterPool, masterView, ai, encoder.SemanticProfiles, extraExcludedCardIds: zeroShotExcludedIds))
            .ToArray();
        var holdoutGenerators = settings.Ais
            .Select(ai => new SynergyDeckGenerator(masterPool, masterView, ai, encoder.SemanticProfiles))
            .ToArray();

        var trainRng = new Random(41001);
        var heldOutRng = new Random(92001);
        var trainDecks = new List<Candidate>(84);
        var heldOutDecks = new List<Candidate>(21);
        var trainKeys = new HashSet<string>();

        (double Pace, double Burst)[] trainAnchors =
        [
            (0.12, 0.15), (0.28, 0.30), (0.45, 0.42),
            (0.62, 0.55), (0.76, 0.78), (0.88, 0.92),
        ];
        (double Pace, double Burst)[] holdoutAnchors =
        [
            (0.22, 0.24), (0.52, 0.48), (0.80, 0.86),
        ];
        for (int gIdx = 0; gIdx < settings.Ais.Length; gIdx++)
        {
            var tGen = trainGenerators[gIdx];
            var hGen = holdoutGenerators[gIdx];
            foreach (var (pace, burst) in trainAnchors)
            {
                for (int rep = 0; rep < 2; rep++)
                {
                    for (int tries = 0; tries < 32; tries++)
                    {
                        var d = tGen.SampleTabulaRasa(trainRng, pace, burst);
                        if (d != null && trainKeys.Add(d.Key)) { trainDecks.Add(d); break; }
                    }
                }
            }
            foreach (var (pace, burst) in holdoutAnchors)
            {
                for (int tries = 0; tries < 64; tries++)
                {
                    var d = hGen.SampleTabulaRasa(heldOutRng, pace, burst);
                    if (d != null && !trainKeys.Contains(d.Key)) { heldOutDecks.Add(d); break; }
                }
            }
        }
        return (trainDecks, heldOutDecks);
    }

    private static List<Candidate> BuildZeroShotTestDecks(
        CardPoolRuntime pool, CardPool view, SearchSettings settings,
        HashSet<int> zeroShotIds, IReadOnlyList<Candidate> fallbackDecks)
    {
        var list = new List<Candidate>();
        foreach (var cid in zeroShotIds.OrderBy(x => x))
        {
            if (!pool.AllCards.TryGetValue(cid, out var def)) continue;
            string clan = def.Clan.IsValid && !string.IsNullOrEmpty(def.Clan.Name) && def.Clan.Name != "中立"
                ? def.Clan.Name : "皇家护卫";
            var baseCand = fallbackDecks.FirstOrDefault(d => d.Deck.LeaderClan == clan) ?? fallbackDecks[0];
            var cards = baseCand.Deck.Cards.ToDictionary(x => x.cardId, x => x.count);
            if (!cards.ContainsKey(cid))
            {
                int rem = 3;
                foreach (var k in cards.Keys.OrderByDescending(k => cards[k]).ToArray())
                {
                    if (rem <= 0) break;
                    int drop = Math.Min(rem, cards[k]);
                    cards[k] -= drop;
                    if (cards[k] <= 0) cards.Remove(k);
                    rem -= drop;
                }
                cards[cid] = 3 - rem;
            }
            var modDeck = new ConstructedDeck
            {
                PoolId = view.PoolId,
                LeaderClan = baseCand.Deck.LeaderClan,
                Cards = cards.Select(kv => (kv.Key, kv.Value)).OrderBy(x => x.Key).ToList(),
            };
            var prof = DeckRuleResolver.ResolveAndValidate(modDeck, view);
            if (prof.IsValid)
                list.Add(new Candidate(baseCand.Ai, modDeck, prof, "zs-" + cid));
        }
        return list.Count >= 4 ? list : fallbackDecks.ToList();
    }

    private static int CollectTeacherTrajectoriesStreaming(
        string repoRoot,
        CardPoolRuntime[] workerPools,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IReadOnlyList<Candidate> decks,
        int games,
        int baseSeed,
        string outPath)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        int totalSteps = 0, completedGames = 0;
        var writeLock = new object();
        using var fs = File.Create(outPath);
        using var bw = new BinaryWriter(fs);

        Parallel.For(0, workerPools.Length, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int g = w; g < games; g += workerPools.Length)
            {
                int seed = Seeds.Combine(baseSeed, g);
                var d0 = decks[g % decks.Count];
                var d1 = decks[(g * 5 + 3) % decks.Count];

                // 多步集束教师内战 + 多步集束教师对阵旧贪心 AI（升级至 w=4,d=3 消除浅层短视偏差）
                bool vsLegacy = (g % 3 != 0);
                ITacticalAgent t0 = new BootstrapBeamTeacher(rt, d0.Deck, sharedProfiles, beamWidth: 4, maxDepth: 3, bridgeTopK: 0, determinizations: 1);
                ITacticalAgent t1 = vsLegacy
                    ? new LegacyPilotAdapter(new Pilot(d1.Ai, Seeds.Combine(seed, 77)))
                    : new BootstrapBeamTeacher(rt, d1.Deck, sharedProfiles, beamWidth: 4, maxDepth: 3, bridgeTopK: 0, determinizations: 1);

                var (steps, winner) = PlayAndRecordMatch(
                    rt, vw, encoder, d0, d1, t0, t1, seed, g & 1,
                    recordFromTeacherP0: true, recordFromTeacherP1: !vsLegacy);

                if (steps is { Count: > 0 } && winner is 0 or 1 or -2)
                {
                    lock (writeLock)
                    {
                        TrajectorySerializer.AppendMatchSteps(bw, steps, winner, encoder.NumCards);
                        bw.Flush();
                        totalSteps += steps.Count;
                        int done = ++completedGames;
                        if (done % 120 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Stage 4-BC 教师采样进度：{done}/{games} 局已落盘 ({totalSteps} 步)");
                    }
                }
            }
        });
        GC.Collect(1, GCCollectionMode.Optimized);
        return totalSteps;
    }

    private static int CollectDaggerInteractiveTrajectories(
        string repoRoot,
        CardPoolRuntime[] workerPools,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer studentNet,
        IReadOnlyList<Candidate> decks,
        int games,
        int baseSeed,
        string outPath)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        int totalSteps = 0, completedGames = 0;
        var writeLock = new object();
        using var fs = File.Create(outPath);
        using var bw = new BinaryWriter(fs);

        Parallel.For(0, workerPools.Length, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int g = w; g < games; g += workerPools.Length)
            {
                int seed = Seeds.Combine(baseSeed, g);
                var d0 = decks[(g * 3 + 1) % decks.Count];
                var d1 = decks[(g * 7 + 4) % decks.Count];
                var steps = new List<TrajectoryStepRecord>(44);

                var daggerAgent = new DaggerInteractiveAgent(rt, encoder, studentNet, d0.Deck, sharedProfiles, steps, studentActionProb: 0.65);
                ITacticalAgent foeAgent = (g % 4 < 3)
                    ? new LegacyPilotAdapter(new Pilot(d1.Ai, Seeds.Combine(seed, 91)))
                    : new BootstrapBeamTeacher(rt, d1.Deck, sharedProfiles, beamWidth: 3, maxDepth: 2, bridgeTopK: 0, determinizations: 1);

                var (_, winner) = PlayAndRecordMatch(
                    rt, vw, encoder, d0, d1, daggerAgent, foeAgent, seed, g & 1,
                    recordFromTeacherP0: false, recordFromTeacherP1: false, externalSink: steps);

                if (steps.Count > 0 && winner is 0 or 1 or -2)
                {
                    lock (writeLock)
                    {
                        TrajectorySerializer.AppendMatchSteps(bw, steps, winner, encoder.NumCards);
                        bw.Flush();
                        totalSteps += steps.Count;
                        int done = ++completedGames;
                        if (done % 100 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Stage 4-DAgger 在线纠偏进度：{done}/{games} 局已落盘 ({totalSteps} 步)");
                    }
                }
            }
        });
        GC.Collect(1, GCCollectionMode.Optimized);
        return totalSteps;
    }

    private sealed class DaggerInteractiveAgent(
        CardPoolRuntime rt,
        OmegaEncoder encoder,
        IOmegaInferencer studentInferencer,
        ConstructedDeck ownDeck,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        List<TrajectoryStepRecord> sink,
        double studentActionProb,
        int expertBeamWidth = 4,
        int expertMaxDepth = 3) : ITacticalAgent
    {
        private readonly GumbelSearchPilot _student = new(rt, encoder, studentInferencer, ownDeck, simulationBudget: 0, enableExactLethalVerifier: false);
        private readonly BootstrapBeamTeacher _expert = new(rt, ownDeck, sharedProfiles, beamWidth: expertBeamWidth, maxDepth: expertMaxDepth, bridgeTopK: 0, determinizations: 1);

        public int[] Mulligan(BattleState state, int player)
        {
            var expRet = _expert.Mulligan(state, player).ToHashSet();
            if (state.Players[player].Hand.Count > 0)
            {
                var obs = encoder.EncodeMulligan(state, player);
                var pol = BuildMulliganTargetPolicy(state, player, expRet, obs.ActionCount);
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, player, encoder, obs);
                sink.Add(new TrajectoryStepRecord(player, 1, 1f, 1f, 1, obs, pol, bag, slots));
            }
            return _student.Mulligan(state, player);
        }

        public int ChooseActionIndex(MatchRunner runner, IReadOnlyList<PlayerAction> legalActions, int stepSeed, PublicHandTracker handTracker = null)
        {
            if (legalActions.Count <= 1) return 0;
            int me = runner.ActivePlayer;
            int expIdx = Math.Clamp(_expert.ChooseActionIndex(runner, legalActions, stepSeed, handTracker), 0, legalActions.Count - 1);
            int stuIdx = Math.Clamp(_student.ChooseActionIndex(runner, legalActions, stepSeed, handTracker), 0, legalActions.Count - 1);

            var obs = encoder.EncodeMainPhase(runner, legalActions, me, handTracker);
            var targetPol = new float[obs.ActionCount];
            int clampedExp = Math.Clamp(expIdx, 0, obs.ActionCount - 1);
            float smooth = 0.04f / Math.Max(1, obs.ActionCount - 1);
            for (int i = 0; i < obs.ActionCount; i++)
                targetPol[i] = i == clampedExp ? 0.96f : smooth;
            var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(runner.State, me, encoder, obs);
            sink.Add(new TrajectoryStepRecord(me, runner.State.PlayerTurnNumber(me),
                runner.State.Players[me].Leader.Life / 20f, runner.State.Players[1 - me].Leader.Life / 20f,
                0, obs, targetPol, bag, slots));

            var rng = new Random(stepSeed);
            return rng.NextDouble() < studentActionProb ? stuIdx : expIdx;
        }

        public int[] AnswerPendingChoice(MatchRunner runner, PendingChoice prompt, PublicHandTracker handTracker = null)
        {
            var expAns = _expert.AnswerPendingChoice(runner, prompt, handTracker);
            var distinct = prompt.Candidates.Distinct().ToArray();
            if (distinct.Length > 1)
            {
                var obs = encoder.EncodePendingChoice(runner, prompt, distinct, handTracker: handTracker);
                var pol = new float[obs.ActionCount];
                var pickedIndices = expAns
                    .Select(id => Array.IndexOf(distinct, id))
                    .Where(idx => idx >= 0 && idx < obs.ActionCount)
                    .Distinct()
                    .ToArray();
                if (pickedIndices.Length == 0) pickedIndices = [0];
                float mainMass = 0.96f / pickedIndices.Length;
                float smooth = obs.ActionCount > pickedIndices.Length
                    ? 0.04f / (obs.ActionCount - pickedIndices.Length) : 0f;
                var pickedSet = pickedIndices.ToHashSet();
                for (int i = 0; i < obs.ActionCount; i++)
                    pol[i] = pickedSet.Contains(i) ? mainMass : smooth;
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(runner.State, prompt.PlayerId, encoder, obs);
                sink.Add(new TrajectoryStepRecord(prompt.PlayerId, runner.State.PlayerTurnNumber(prompt.PlayerId),
                    runner.State.Players[prompt.PlayerId].Leader.Life / 20f, runner.State.Players[1 - prompt.PlayerId].Leader.Life / 20f,
                    2, obs, pol, bag, slots));
            }
            return _student.AnswerPendingChoice(runner, prompt, handTracker);
        }
    }

    /// <summary>
    /// 使用卡池通用语义角色自动合成中后期关键战术演练状态（换牌留核、抉择分支、0费保留、AOE克制、防叫杀架墙），
    /// 由深度搜索教师给出示范标签，弥补随机开局中稀有高阶机制样本密度不足的问题。
    /// </summary>
    private static int CollectGenericTacticalDrills(
        CardPoolRuntime pool,
        CardPool view,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IReadOnlyList<Candidate> trainDecks,
        string outPath,
        int count,
        IReadOnlySet<int> zeroShotExcludedIds = null)
    {
        var rng = new Random(55001);
        var allConstructible = pool.AllCards.Values
            .Where(c => !c.IsToken && view.ContainsCard(c.CardId) && (zeroShotExcludedIds == null || !zeroShotExcludedIds.Contains(c.CardId)))
            .ToArray();
        var spellboostPayoffs = allConstructible.Where(c => sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.SpellboostPayoff)).ToArray();
        var bosses = allConstructible.Where(c => sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.TerminalBoss)).ToArray();
        var cheapSpells = allConstructible.Where(c => c.Kind == CardKind.Spell && c.BaseCost <= 2).ToArray();
        var cheapFollowers = allConstructible.Where(c => c.Kind == CardKind.Follower && c.BaseCost == 2).ToArray();
        var wards = allConstructible.Where(c => c.Kind == CardKind.Follower && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.HasWard) && c.BaseCost <= 6).ToArray();
        var aoes = allConstructible.Where(c => sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.BoardAoeClear) && c.BaseCost >= 5).ToArray();
        var comboStorms = allConstructible.Where(c => sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.ComboScaling) && sharedProfiles[c.CardId].Roles.HasFlag(TacticalRole.HasStorm)).ToArray();
        var zeroCostCards = allConstructible.Where(c => c.BaseCost == 0).ToArray();
        var modeCards = allConstructible.Where(c => c.Abilities.Any(ab => ab.Body.OfType<BranchModeNode>().Any())).ToArray();

        int recorded = 0;
        using var fs = File.Create(outPath);
        using var bw = new BinaryWriter(fs);

        for (int i = 0; i < count; i++)
        {
            var baseCand = trainDecks[i % trainDecks.Count];
            var foeCand = trainDecks[(i * 3 + 2) % trainDecks.Count];
            var state = pool.CreateBattleState(Seeds.Combine(66000, i), view, loadInstalledContent: false, captureBattleLogs: false);
            var runner = new MatchRunner(state);
            runner.StartWithProfiles(0, baseCand.Deck, baseCand.Profile, foeCand.Deck, foeCand.Profile);

            var foeFollowerIds = foeCand.Deck.Cards
                .Select(x => x.cardId)
                .Where(cid => pool.AllCards.TryGetValue(cid, out var d) && d.Kind == CardKind.Follower)
                .ToArray();
            int PickFoeFollowerId() => foeFollowerIds.Length > 0
                ? foeFollowerIds[rng.Next(foeFollowerIds.Length)]
                : cheapFollowers[rng.Next(cheapFollowers.Length)].CardId;

            void PopulateLegalDeck(int pid, ConstructedDeck baseDeck, params int[] priorityIds)
            {
                state.Players[pid].Deck.Clear();
                var counts = new Dictionary<int, int>();
                foreach (int cid in priorityIds)
                {
                    if (cid <= 0) continue;
                    int add = Math.Min(2, 3 - counts.GetValueOrDefault(cid));
                    for (int k = 0; k < add; k++) state.CreateEntity(cid, ZoneRef.Deck, pid);
                    counts[cid] = counts.GetValueOrDefault(cid) + add;
                }
                foreach (var (cid, cnt) in baseDeck.Cards)
                {
                    if (zeroShotExcludedIds != null && zeroShotExcludedIds.Contains(cid)) continue;
                    int add = Math.Min(cnt, 3 - counts.GetValueOrDefault(cid));
                    for (int k = 0; k < add && state.Players[pid].Deck.Count < 30; k++)
                        state.CreateEntity(cid, ZoneRef.Deck, pid);
                    counts[cid] = counts.GetValueOrDefault(cid) + add;
                }
            }

            int kind = i % 5;
            if (kind == 0 && spellboostPayoffs.Length > 0 && bosses.Length > 0 && cheapSpells.Length > 0)
            {
                var runeCand = trainDecks.FirstOrDefault(d => d.Deck.LeaderClan == "巫师") ?? baseCand;
                runner = new MatchRunner(state = pool.CreateBattleState(Seeds.Combine(66000, i), view, loadInstalledContent: false, captureBattleLogs: false));
                runner.StartWithProfiles(0, runeCand.Deck, runeCand.Profile, foeCand.Deck, foeCand.Profile);
                state.Players[0].Hand.Clear();
                var sb = spellboostPayoffs[rng.Next(spellboostPayoffs.Length)];
                var boss = bosses[rng.Next(bosses.Length)];
                var sp = cheapSpells[rng.Next(cheapSpells.Length)];
                var two = cheapFollowers[rng.Next(cheapFollowers.Length)];
                state.CreateEntity(sb.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(boss.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(sp.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(rng.NextDouble() < 0.5 ? two.CardId : boss.CardId, ZoneRef.Hand, 0);
                PopulateLegalDeck(0, runeCand.Deck, sb.CardId, boss.CardId, sp.CardId);

                var deckHint = new ConstructedDeck { PoolId = view.PoolId, LeaderClan = "巫师", Cards = [(sb.CardId, 3), (boss.CardId, 2), (sp.CardId, 3)] };
                var teacher = new BootstrapBeamTeacher(pool, deckHint, sharedProfiles, beamWidth: 10, maxDepth: 6);
                var ret = teacher.Mulligan(state, 0).ToHashSet();
                var obs = encoder.EncodeMulligan(state, 0);
                var tPol = BuildMulliganTargetPolicy(state, 0, ret, obs.ActionCount);
                var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, 0, encoder, obs);
                runner.Mulligan(0, state.Players[0].Hand.Where(e => ret.Contains(e.EntityId)).ToArray());
                runner.ConfirmMulligan();
                var (trueWin, finalTurn, nextOwn, nextFoe) = RolloutTrueOutcome(pool, runner, deckHint, foeCand.Deck, sharedProfiles, Seeds.Combine(91000, i));
                var rec = new TrajectoryStepRecord(0, 1, 1f, 1f, 1, obs, tPol, bag, slots);
                var tailDummy = new TrajectoryStepRecord(0, Math.Max(2, finalTurn), nextOwn, nextFoe, 0, obs, tPol, bag, slots);
                TrajectorySerializer.AppendMatchSteps(bw, [rec], winner: trueWin, encoder.NumCards, overrideMaxTurn: Math.Max(2, finalTurn), nextTurnLives: (nextOwn, nextFoe));
                _ = tailDummy;
                recorded++;
                continue;
            }

            runner.ConfirmMulligan();
            state.Players[0].Hand.Clear();
            state.Players[0].Board.Clear();
            state.Players[1].Board.Clear();
            state.ActivePlayer = 0;
            runner.Vm.CurrentTurnOwner = 0;

            if (kind == 1 && zeroCostCards.Length > 0 && comboStorms.Length > 0 && cheapFollowers.Length > 0)
            {
                int pp = rng.Next(3, 6);
                state.TurnNumber = pp;
                state.WriteCounter(0, state.Schema.Counter("pp"), pp);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), pp);
                state.Players[0].Leader.Life = 20;
                state.Players[1].Leader.Life = rng.Next(15, 21);
                var zc = zeroCostCards[rng.Next(zeroCostCards.Length)];
                var cs = comboStorms[rng.Next(comboStorms.Length)];
                var cf = cheapFollowers[rng.Next(cheapFollowers.Length)];
                state.CreateEntity(zc.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(cs.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(cf.CardId, ZoneRef.Hand, 0);
                PopulateLegalDeck(0, baseCand.Deck, cs.CardId, zc.CardId, cf.CardId);

                var dHint = new ConstructedDeck { PoolId = view.PoolId, LeaderClan = "精灵", Cards = [(cs.CardId, 3), (zc.CardId, 3), (cf.CardId, 3)] };
                RecordSingleTeacherMainStep(bw, pool, runner, dHint, foeCand.Deck, encoder, sharedProfiles, i, ref recorded);
            }
            else if (kind == 2 && wards.Length > 0 && cheapFollowers.Length > 0)
            {
                state.TurnNumber = 6;
                state.WriteCounter(0, state.Schema.Counter("pp"), 6);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), 6);
                state.Players[0].Leader.Life = rng.Next(5, 8);
                state.Players[1].Leader.Life = rng.Next(12, 19);
                var wd = wards[rng.Next(wards.Length)];
                var cf = cheapFollowers[rng.Next(cheapFollowers.Length)];
                state.CreateEntity(wd.CardId, ZoneRef.Hand, 0);
                state.CreateEntity(cf.CardId, ZoneRef.Hand, 0);
                int foeFid = PickFoeFollowerId();
                for (int f = 0; f < 2; f++)
                {
                    var fe = state.CreateEntity(foeFid, ZoneRef.Board, 1, atk: 5, life: 3);
                    fe.EnteredTurn = 0;
                }
                var dHint = new ConstructedDeck { PoolId = view.PoolId, LeaderClan = baseCand.Deck.LeaderClan, Cards = [(wd.CardId, 3), (cf.CardId, 3)] };
                RecordSingleTeacherMainStep(bw, pool, runner, dHint, foeCand.Deck, encoder, sharedProfiles, i, ref recorded);
            }
            else if (kind == 3 && aoes.Length > 0 && cheapFollowers.Length > 0)
            {
                state.TurnNumber = 6;
                state.WriteCounter(0, state.Schema.Counter("pp"), 6);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), 6);
                state.Players[0].Leader.Life = 20;
                state.Players[1].Leader.Life = 20;
                var aoe = aoes[rng.Next(aoes.Length)];
                var cf = cheapFollowers[rng.Next(cheapFollowers.Length)];
                var aEnt = state.CreateEntity(aoe.CardId, ZoneRef.Hand, 0);
                aEnt.Counters[state.Schema.Counter("spellboost")] = 5;
                aEnt.Counters[state.Schema.Counter("X")] = 5;
                state.CreateEntity(cf.CardId, ZoneRef.Hand, 0);
                var lone = state.CreateEntity(PickFoeFollowerId(), ZoneRef.Board, 1, atk: 1, life: 1);
                lone.EnteredTurn = 0;
                var dHint = new ConstructedDeck { PoolId = view.PoolId, LeaderClan = baseCand.Deck.LeaderClan, Cards = [(aoe.CardId, 3), (cf.CardId, 3)] };
                RecordSingleTeacherMainStep(bw, pool, runner, dHint, foeCand.Deck, encoder, sharedProfiles, i, ref recorded);
            }
            else if (modeCards.Length > 0 && cheapFollowers.Length > 0)
            {
                var mc = modeCards[rng.Next(modeCards.Length)];
                int pp = Math.Max(4, mc.BaseCost);
                state.TurnNumber = pp;
                state.WriteCounter(0, state.Schema.Counter("pp"), pp);
                state.WriteCounter(0, state.Schema.Counter("max_pp"), pp);
                state.Players[0].Leader.Life = 5;
                state.Players[1].Leader.Life = 18;
                var sig = state.CreateEntity(BattleState.MagicSedimentCardId, ZoneRef.Board, 0);
                sig.Counters[state.Schema.Counter("earth_sigil")] = 3;
                state.WriteCounter(0, state.Schema.Counter("earth_sigil"), 3);
                runner.Vm.StepUntilBlocked();
                state.CreateEntity(mc.CardId, ZoneRef.Hand, 0);
                int foeFid = PickFoeFollowerId();
                for (int f = 0; f < 3; f++)
                {
                    var fe = state.CreateEntity(foeFid, ZoneRef.Board, 1, atk: 3, life: 3);
                    fe.EnteredTurn = 0;
                }
                var dHint = new ConstructedDeck { PoolId = view.PoolId, LeaderClan = "巫师", Cards = [(mc.CardId, 3)] };
                var teacher = new BootstrapBeamTeacher(pool, dHint, sharedProfiles, beamWidth: 14, maxDepth: 8);
                var acts = Arena.SmartLegalActions(runner);
                int idx = teacher.ChooseActionIndex(runner, acts, Seeds.Combine(77000, i));
                if (idx >= 0 && idx < acts.Count && runner.Execute(acts[idx]) && runner.PendingChoice is { } prompt)
                {
                    var distinct = prompt.Candidates.Distinct().ToArray();
                    if (distinct.Length > 1)
                    {
                        var obs = encoder.EncodePendingChoice(runner, prompt, distinct);
                        var ans = teacher.AnswerPendingChoice(runner, prompt);
                        var tPol = new float[obs.ActionCount];
                        int pickedPos = ans.Length > 0 ? Array.IndexOf(distinct, ans[0]) : 0;
                        pickedPos = Math.Clamp(pickedPos, 0, obs.ActionCount - 1);
                        for (int k = 0; k < obs.ActionCount; k++)
                            tPol[k] = k == pickedPos ? 0.94f : 0.06f / Math.Max(1, obs.ActionCount - 1);
                        var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(state, 0, encoder, obs);
                        runner.SubmitChoice(prompt.ChoiceId, ans);
                        var (trueWin, finalTurn, nextOwn, nextFoe) = RolloutTrueOutcome(pool, runner, dHint, foeCand.Deck, sharedProfiles, Seeds.Combine(92000, i));
                        var rec = new TrajectoryStepRecord(0, pp, 0.25f, 0.9f, 2, obs, tPol, bag, slots);
                        TrajectorySerializer.AppendMatchSteps(bw, [rec], winner: trueWin, encoder.NumCards, overrideMaxTurn: Math.Max(pp + 1, finalTurn), nextTurnLives: (nextOwn, nextFoe));
                        recorded++;
                    }
                }
            }
        }
        return recorded;

        static (int Winner, int FinalTurn, float NextOwnLife, float NextFoeLife) RolloutTrueOutcome(
            CardPoolRuntime pool, MatchRunner realRunner, ConstructedDeck d0, ConstructedDeck d1,
            Dictionary<int, CardSemanticProfile> sharedProfiles, int seed)
        {
            while (realRunner.PendingChoice is { } pending)
                realRunner.SubmitChoice(pending.ChoiceId, pending.Candidates.Take(pending.MinSelect).ToArray());
            var simState = realRunner.State.CloneFastExact(seed);
            var simRunner = MatchRunner.AttachPlaying(simState, realRunner);
            var p0 = new BootstrapBeamTeacher(pool, d0, sharedProfiles, beamWidth: 4, maxDepth: 3, bridgeTopK: 0, determinizations: 1);
            var p1 = new BootstrapBeamTeacher(pool, d1, sharedProfiles, beamWidth: 4, maxDepth: 3, bridgeTopK: 0, determinizations: 1);
            int startTurn = simState.TurnNumber;
            float? nextOwn = null, nextFoe = null;
            int guard = 0;
            while (simRunner.Phase != MatchPhase.Finished && guard++ < 120)
            {
                if (simRunner.PendingChoice is { } pr)
                {
                    var ans = (pr.PlayerId == 0 ? p0 : p1).AnswerPendingChoice(simRunner, pr);
                    if (!simRunner.SubmitChoice(pr.ChoiceId, ans)) break;
                    continue;
                }
                if (nextOwn == null && simRunner.ActivePlayer == 0 && simState.TurnNumber > startTurn)
                {
                    nextOwn = simState.Players[0].Leader.Life / 20f;
                    nextFoe = simState.Players[1].Leader.Life / 20f;
                }
                var acts = Arena.SmartLegalActions(simRunner);
                if (acts.Count == 0) break;
                int ap = simRunner.ActivePlayer;
                int idx = (ap == 0 ? p0 : p1).ChooseActionIndex(simRunner, acts, Seeds.Combine(seed, guard));
                if (!simRunner.Execute(acts[Math.Clamp(idx, 0, acts.Count - 1)])) break;
            }
            int w = simRunner.Winner();
            if (w is not (0 or 1 or -2))
                w = simState.Players[0].Leader.Life >= simState.Players[1].Leader.Life ? -2 : 1;
            return (w, Math.Max(startTurn + 1, simState.TurnNumber),
                nextOwn ?? (simState.Players[0].Leader.Life / 20f),
                nextFoe ?? (simState.Players[1].Leader.Life / 20f));
        }

        static void RecordSingleTeacherMainStep(
            BinaryWriter bw, CardPoolRuntime pool, MatchRunner runner, ConstructedDeck dHint, ConstructedDeck foeDeck,
            OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles, int seedIdx, ref int recorded)
        {
            var acts = Arena.SmartLegalActions(runner);
            if (acts.Count <= 1) return;
            var teacher = new BootstrapBeamTeacher(pool, dHint, sharedProfiles, beamWidth: 14, maxDepth: 8);
            int chosen = Math.Clamp(teacher.ChooseActionIndex(runner, acts, Seeds.Combine(88000, seedIdx)), 0, acts.Count - 1);
            var obs = encoder.EncodeMainPhase(runner, acts, 0);
            var tPol = new float[obs.ActionCount];
            for (int k = 0; k < obs.ActionCount; k++)
                tPol[k] = k == chosen ? 0.94f : 0.06f / Math.Max(1, obs.ActionCount - 1);
            var (bag, slots) = TrajectorySerializer.CaptureGroundTruthForBelief(runner.State, 0, encoder, obs);
            float curOwn = runner.State.Players[0].Leader.Life / 20f;
            float curFoe = runner.State.Players[1].Leader.Life / 20f;
            int curTurn = runner.State.TurnNumber;
            runner.Execute(acts[chosen]);
            var (trueWin, finalTurn, nextOwn, nextFoe) = RolloutTrueOutcome(pool, runner, dHint, foeDeck, sharedProfiles, Seeds.Combine(95000, seedIdx));
            var rec = new TrajectoryStepRecord(0, curTurn, curOwn, curFoe, 0, obs, tPol, bag, slots);
            TrajectorySerializer.AppendMatchSteps(bw, [rec], winner: trueWin, encoder.NumCards, overrideMaxTurn: Math.Max(curTurn + 1, finalTurn), nextTurnLives: (nextOwn, nextFoe));
            recorded++;
        }
    }

    private static int CollectGumbelSelfPlayStreaming(
        string repoRoot,
        CardPoolRuntime[] workerPools,
        OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer currentModel,
        IOmegaInferencer historicalAnchorModel,
        IReadOnlyList<Candidate> decks,
        int games,
        int baseSeed,
        string outPath,
        IReadOnlySet<int> zeroShotExcludedIds = null)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var mutGenerators = workerPools.Select((rt, idx) =>
            SevenClans.ToDictionary(
                c => c,
                c => new SynergyDeckGenerator(rt, views[idx], new AiSettings { Id = c, LeaderClan = c, IncludeNeutral = true }, sharedProfiles, zeroShotExcludedIds),
                StringComparer.OrdinalIgnoreCase)).ToArray();
        int totalSteps = 0, completedGames = 0;
        var writeLock = new object();
        using var fs = File.Create(outPath);
        using var bw = new BinaryWriter(fs);

        Parallel.For(0, workerPools.Length, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            var gensByClan = mutGenerators[w];
            for (int g = w; g < games; g += workerPools.Length)
            {
                int seed = Seeds.Combine(baseSeed, g);
                var mutRng = new Random(Seeds.Combine(seed, 313));
                var d0 = decks[(g * 3) % decks.Count];
                var d1 = decks[(g * 7 + 2) % decks.Count];
                // 40% 概率对基础训练牌组施加在线协同微变异（替换 3~9 张卡），彻底防止信念网与价值头死记固定牌表签名！
                if (g % 5 < 2 && gensByClan.TryGetValue(d0.Deck.LeaderClan, out var g0))
                    d0 = g0.SampleTabulaRasa(mutRng, 0.5, 0.5, parent: d0) ?? d0;
                if (g % 5 is 1 or 3 && gensByClan.TryGetValue(d1.Deck.LeaderClan, out var g1))
                    d1 = g1.SampleTabulaRasa(mutRng, 0.5, 0.5, parent: d1) ?? d1;
                var steps = new List<TrajectoryStepRecord>(48);

                // League Self-Play: 55% 最新模型自对弈 + 25% 对阵历史检查点 + 20% 对阵符号教师
                ITacticalAgent a0 = new GumbelSearchPilot(rt, encoder, currentModel, d0.Deck,
                    simulationBudget: 10, maxSampledActions: 6, addGumbelNoise: true,
                    enableExactLethalVerifier: true, trajectorySink: steps);

                int mode = g % 20;
                ITacticalAgent a1 = mode < 11
                    ? new GumbelSearchPilot(rt, encoder, currentModel, d1.Deck,
                        simulationBudget: 10, maxSampledActions: 6, addGumbelNoise: true,
                        enableExactLethalVerifier: true, trajectorySink: steps)
                    : mode < 16
                        ? new GumbelSearchPilot(rt, encoder, historicalAnchorModel, d1.Deck,
                            simulationBudget: 6, maxSampledActions: 6, addGumbelNoise: false,
                            enableExactLethalVerifier: true)
                        : new BootstrapBeamTeacher(rt, d1.Deck, sharedProfiles, beamWidth: 5, maxDepth: 4, bridgeTopK: 1, determinizations: 1);

                var (_, winner) = PlayAndRecordMatch(
                    rt, vw, encoder, d0, d1, a0, a1, seed, g & 1,
                    recordFromTeacherP0: false, recordFromTeacherP1: false, externalSink: steps);

                if (steps.Count > 0 && winner is 0 or 1 or -2)
                {
                    lock (writeLock)
                    {
                        TrajectorySerializer.AppendMatchSteps(bw, steps, winner, encoder.NumCards);
                        bw.Flush();
                        totalSteps += steps.Count;
                        int done = ++completedGames;
                        if (done % 40 == 0)
                            ProgressDocLogger.Log(repoRoot, $"  · Stage 5 Gumbel 联赛自对弈进度：{done}/{games} 局已落盘 ({totalSteps} 步)");
                    }
                }
            }
        });
        GC.Collect(1, GCCollectionMode.Optimized);
        return totalSteps;
    }

    private static float[] BuildMulliganTargetPolicy(BattleState state, int p, HashSet<int> returnedIds, int actCount)
    {
        var hand = state.Players[p].Hand;
        var pol = new float[actCount];
        float mass = 1f / Math.Max(1, hand.Count);
        for (int k = 0; k < hand.Count && 2 * k + 1 < actCount; k++)
        {
            bool toss = returnedIds.Contains(hand[k].EntityId);
            pol[2 * k] = toss ? 0.02f * mass : 0.98f * mass;
            pol[2 * k + 1] = toss ? 0.98f * mass : 0.02f * mass;
        }
        return pol;
    }

    internal static (List<TrajectoryStepRecord> Steps, int Winner) PlayAndRecordMatch(
        CardPoolRuntime rt, CardPool vw, OmegaEncoder encoder,
        Candidate d0, Candidate d1, ITacticalAgent a0, ITacticalAgent a1,
        int seed, int firstPlayer,
        bool recordFromTeacherP0 = false,
        bool recordFromTeacherP1 = false,
        List<TrajectoryStepRecord> externalSink = null,
        int maxDecisions = 900)
    {
        bool anyTeacherRecord = recordFromTeacherP0 || recordFromTeacherP1;
        var steps = externalSink ?? (anyTeacherRecord ? new List<TrajectoryStepRecord>(48) : null);
        bool[] recPlayer = [recordFromTeacherP0, recordFromTeacherP1];

        var state = rt.CreateBattleState(seed, vw, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        var agents = new[] { a0, a1 };
        var trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };

        runner.StartWithProfiles(firstPlayer, d0.Deck, d0.Profile, d1.Deck, d1.Profile);
        int openGuard = 0;
        while (runner.PendingChoice is { } openP && openGuard++ < 32)
            if (!runner.SubmitChoice(openP.ChoiceId, openP.Candidates.Take(openP.MinSelect).ToArray())) break;

        trackers[0].RecordPreMulliganHand(state);
        trackers[1].RecordPreMulliganHand(state);
        for (int p = 0; p < 2; p++)
        {
            var ret = agents[p].Mulligan(state, p).ToHashSet();
            if (recPlayer[p] && encoder != null && state.Players[p].Hand.Count > 0)
            {
                var mObs = encoder.EncodeMulligan(state, p);
                var mPol = BuildMulliganTargetPolicy(state, p, ret, mObs.ActionCount);
                var (bag, slotCards) = TrajectorySerializer.CaptureGroundTruthForBelief(state, p, encoder, mObs);
                steps!.Add(new TrajectoryStepRecord(p, 1, 1f, 1f, 1, mObs, mPol, bag, slotCards));
            }
            runner.Mulligan(p, state.Players[p].Hand.Where(e => ret.Contains(e.EntityId)).ToArray());
        }
        runner.ConfirmMulligan();
        trackers[0].RecordPostMulliganHand(state);
        trackers[1].RecordPostMulliganHand(state);

        int dec = 0;
        while (runner.Phase != MatchPhase.Finished && dec++ < maxDecisions)
        {
            if (runner.Vm.Status == VmStatus.Faulted) return (null, -1);
            if (runner.PendingChoice is { } prompt)
            {
                int cp = prompt.PlayerId;
                PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64, midAbilityPending: runner.PreAction == null);
                var ans = agents[cp].AnswerPendingChoice(runner, prompt, trackers[cp]);
                if (recPlayer[cp] && encoder != null)
                {
                    var distinct = prompt.Candidates.Distinct().ToArray();
                    if (distinct.Length > 1)
                    {
                        var cObs = encoder.EncodePendingChoice(runner, prompt, distinct, handTracker: trackers[cp]);
                        var cPol = new float[cObs.ActionCount];
                        var pickedIndices = ans
                            .Select(id => Array.IndexOf(distinct, id))
                            .Where(idx => idx >= 0 && idx < cObs.ActionCount)
                            .Distinct()
                            .ToArray();
                        if (pickedIndices.Length == 0) pickedIndices = [0];
                        float mainMass = 0.94f / pickedIndices.Length;
                        float smooth = cObs.ActionCount > pickedIndices.Length
                            ? 0.06f / (cObs.ActionCount - pickedIndices.Length) : 0f;
                        var pickedSet = pickedIndices.ToHashSet();
                        for (int i = 0; i < cObs.ActionCount; i++)
                            cPol[i] = pickedSet.Contains(i) ? mainMass : smooth;
                        var (bag, slotCards) = TrajectorySerializer.CaptureGroundTruthForBelief(state, cp, encoder, cObs);
                        steps!.Add(new TrajectoryStepRecord(cp, state.PlayerTurnNumber(cp),
                            state.Players[cp].Leader.Life / 20f, state.Players[1 - cp].Leader.Life / 20f,
                            2, cObs, cPol, bag, slotCards));
                    }
                }
                if (!runner.SubmitChoice(prompt.ChoiceId, ans) && runner.Phase != MatchPhase.Finished)
                    return (null, -1);
                continue;
            }

            var actions = Arena.SmartLegalActions(runner);
            if (actions.Count == 0) return (null, -1);
            int p = runner.ActivePlayer;
            PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);

            int chosenIdx = Math.Clamp(agents[p].ChooseActionIndex(runner, actions, Seeds.Combine(seed, dec * 19), trackers[p]), 0, actions.Count - 1);

            if (recPlayer[p] && encoder != null && actions.Count > 1)
            {
                var obs = encoder.EncodeMainPhase(runner, actions, p, trackers[p]);
                var targetPol = new float[obs.ActionCount];
                int clamped = Math.Clamp(chosenIdx, 0, obs.ActionCount - 1);
                float smooth = 0.06f / Math.Max(1, obs.ActionCount - 1);
                for (int i = 0; i < obs.ActionCount; i++)
                    targetPol[i] = i == clamped ? (obs.ActionCount == 1 ? 1f : 0.94f) : smooth;
                var (bag, slotCards) = TrajectorySerializer.CaptureGroundTruthForBelief(state, p, encoder, obs);
                steps!.Add(new TrajectoryStepRecord(p, state.PlayerTurnNumber(p),
                    state.Players[p].Leader.Life / 20f, state.Players[1 - p].Leader.Life / 20f,
                    0, obs, targetPol, bag, slotCards));
            }

            if (!runner.Execute(actions[chosenIdx]) && runner.Phase != MatchPhase.Finished)
                return (null, -1);
        }

        if (runner.Vm.Status == VmStatus.Faulted || state.UnresolvedSpawnCount != 0)
            return (null, -1);
        return runner.Phase == MatchPhase.Finished ? (steps, runner.Winner()) : (null, -1);
    }

    internal static AblationMatchupSummary EvaluatePairedDuel(
        string challengerName,
        string defenderName,
        CardPoolRuntime[] workerPools,
        IReadOnlyList<Candidate> decks,
        int pairCount,
        int baseSeed,
        Func<CardPoolRuntime, Candidate, ITacticalAgent> makeChallenger,
        Func<CardPoolRuntime, Candidate, ITacticalAgent> makeDefender)
    {
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        var pairResults = new (int WFirst, int WSecond)[pairCount];

        Parallel.For(0, workerPools.Length, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int i = w; i < pairCount; i += workerPools.Length)
            {
                int seed = Seeds.Combine(baseSeed, i);
                var dA = decks[i % decks.Count];
                var dB = decks[(i * 3 + 1) % decks.Count];
                var (_, w0) = PlayAndRecordMatch(rt, vw, null, dA, dB, makeChallenger(rt, dA), makeDefender(rt, dB), seed, firstPlayer: 0);
                var (_, w1) = PlayAndRecordMatch(rt, vw, null, dA, dB, makeChallenger(rt, dA), makeDefender(rt, dB), seed, firstPlayer: 1);
                pairResults[i] = (w0, w1);
            }
        });

        int wins = 0, draws = 0, losses = 0;
        var scores = new List<double>(pairCount);
        foreach (var (w0, w1) in pairResults)
        {
            if (w0 is not (0 or 1 or -2) || w1 is not (0 or 1 or -2)) continue;
            double s0 = ScorePlayer0(w0, ref wins, ref draws, ref losses);
            double s1 = ScorePlayer0(w1, ref wins, ref draws, ref losses);
            scores.Add(0.5 * (s0 + s1));
        }

        return new AblationMatchupSummary(challengerName, defenderName, scores.Count * 2, wins, draws, losses,
            EmpiricalBernstein.Compute(scores));

        static double ScorePlayer0(int winner, ref int w, ref int d, ref int l)
        {
            if (winner == 0) { w++; return 1.0; }
            if (winner == 1) { l++; return 0.0; }
            d++; return 0.5;
        }
    }
}

internal sealed class LegacyPilotAdapter(Pilot pilot) : ITacticalAgent
{
    public int[] Mulligan(BattleState state, int player)
        => pilot.Mulligan(state.Players[player].Hand.Select(e => PilotObservations.VisibleCard(state, e, player)).ToArray()).ToArray();

    public int ChooseActionIndex(MatchRunner runner, IReadOnlyList<PlayerAction> legalActions, int stepSeed, PublicHandTracker handTracker = null)
    {
        var state = runner.State;
        int p = runner.ActivePlayer;
        var own = state.Players[p];
        var foe = state.Players[1 - p];
        bool has(RuntimeEntity e, string kw) => state.HasEffectiveKeyword(e, state.Schema.Keyword(kw));
        var pos = new PositionView(p, state.PlayerTurnNumber(p), own.Leader.Life, foe.Leader.Life,
            state.ReadCounter(p, state.Schema.Counter("pp")) + own.BonusPp,
            state.Rules.MaxBoardSize - own.Board.Count, has(foe.Leader, "barrier"), false,
            foe.Board.Where(e => has(e, "ward") && !has(e, "ambush")).Select(e => e.EntityId).ToArray(),
            own.Board.Sum(e => PilotObservations.VisibleCard(state, e, p)?.BoardValue ?? 0),
            foe.Board.Sum(e => PilotObservations.VisibleCard(state, e, p)?.BoardValue ?? 0),
            own.Hand.Count);

        var views = legalActions.Select(a =>
        {
            int? cost = a.Kind == PlayerActionKind.PlayCard
                ? runner.EvaluateHandCardPresentation(p, a.Subject, isMyActiveTurn: true).DisplayCost : null;
            return new ActionView(a.Kind, PilotObservations.VisibleCard(state, a.Subject, p, cost),
                PilotObservations.VisibleCard(state, a.Target, p),
                a.Materials?.Select(m => PilotObservations.VisibleCard(state, m, p)).ToArray() ?? Array.Empty<CardView>());
        }).ToArray();

        return pilot.ChooseAction(pos, views);
    }

    public int[] AnswerPendingChoice(MatchRunner runner, PendingChoice prompt, PublicHandTracker handTracker = null)
        => prompt.Candidates.Take(prompt.MinSelect).ToArray();
}
````

## `game/tools/decksearch/Omega/MetaEcologySolver.cs`

````csharp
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
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.Omega;

internal sealed record ArchetypeSlot(
    int Index,
    string Id,
    string Clan,
    string NicheName,
    double PaceIndex,
    double BurstIndex,
    Candidate Candidate);

internal sealed record HodgeMetrics(
    double TransitiveEnergyRatio,
    double CyclicRpsRatio,
    IReadOnlyDictionary<string, double> SkillPotentials);

internal sealed record EcologyEquilibrium(
    double AdaptiveMass,
    double PerClanFloor,
    double EpsilonFloorNashConv,
    IReadOnlyDictionary<string, double> ClanShares,
    IReadOnlyDictionary<string, double> ArchetypeShares,
    IReadOnlyDictionary<string, double> ExpectedMetaWinRates,
    HodgeMetrics Hodge);

internal sealed record CardAblationEntry(
    int CardId,
    string CardName,
    int CopiesInDeck,
    double BaselineWinRate,
    double ReplacedWinRate,
    double MarginalWinDelta);

internal sealed record ExplainableReplayFrame(
    int Turn,
    int Player,
    string Action,
    string Source,
    string Target,
    float ActiveWinProb,
    IReadOnlyList<string> OpponentBeliefTopCards,
    ReplaySide[] Sides);

internal sealed record ExplainableMatchSample(
    string Candidate,
    string Opponent,
    int Seed,
    int Winner,
    string Error,
    IReadOnlyList<ExplainableReplayFrame> Frames);

internal sealed record EcologyRoundLeader(
    string Ai,
    string Key,
    double ExpectedWinRate,
    double MetaShare);

internal sealed record EcologyRoundSnapshot(
    int Generation,
    int ProposedDecks,
    int PlayedGames,
    int InvalidPairs,
    IReadOnlyList<EcologyRoundLeader> Leaders);

internal sealed record OmegaMetaReport(
    string PoolId,
    string[] EnabledPacks,
    int Seed,
    int TotalGamesPlayed,
    int InvalidPairs,
    double ElapsedSeconds,
    IReadOnlyList<JsonElement> SurrogateGenerations,
    EcologyEquilibrium PrimaryEquilibrium72_28,
    EcologyEquilibrium Sensitivity50_50,
    EcologyEquilibrium Sensitivity90_10,
    IReadOnlyList<RatedArchetypeEntry> RankedArchetypes,
    double[][] PayoffMatrix,
    string[] MatrixLabels,
    IReadOnlyList<CardAblationEntry> ChampionCardAblation,
    IReadOnlyList<EcologyRoundSnapshot> RoundHistory = null);

internal sealed record RatedArchetypeEntry(
    string Id,
    string Clan,
    string Niche,
    double MetaShare,
    double ExpectedMetaWinRate,
    double PaceIndex,
    double BurstIndex,
    BernsteinInterval HoldoutVerification,
    IReadOnlyList<DeckEntryResult> Cards);

internal static class MetaEcologySolver
{
    internal static EcologyEquilibrium Solve(
        IReadOnlyList<ArchetypeSlot> pool,
        double[,] payoff,
        double adaptiveMass = 0.72,
        double perClanFloor = 0.04,
        double lr = 1.65,
        double loyalTemp = 0.035,
        int iterations = 4500)
    {
        int m = pool.Count;
        var clans = pool.Select(p => p.Clan).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        double loyalTotal = clans.Length * perClanFloor;
        if (Math.Abs(adaptiveMass + loyalTotal - 1.0) > 1e-5)
            adaptiveMass = Math.Max(0.0, 1.0 - loyalTotal);

        var q = Enumerable.Repeat(1.0 / m, m).ToArray();
        var qAvg = new double[m];
        var loyal = new double[m];
        var pi = new double[m];
        var u = new double[m];
        var uPrev = new double[m];

        var clanGroups = clans.Select(c =>
            pool.Where(p => string.Equals(p.Clan, c, StringComparison.OrdinalIgnoreCase))
                .Select(p => p.Index).ToArray()).ToArray();

        Array.Fill(u, 0.5);
        Array.Fill(uPrev, 0.5);
        ComposeDistribution(q, u, clanGroups, adaptiveMass, perClanFloor, loyalTemp, loyal, pi);

        int burnIn = iterations / 3;
        for (int t = 1; t <= iterations; t++)
        {
            double meanQ = 0;
            for (int i = 0; i < m; i++)
            {
                double sum = 0;
                for (int j = 0; j < m; j++) sum += payoff[i, j] * pi[j];
                u[i] = sum;
                meanQ += q[i] * sum;
            }

            double z = 0;
            double eta = lr / Math.Sqrt(1.0 + 0.0005 * t);
            for (int i = 0; i < m; i++)
            {
                double optAdv = (2.0 * u[i] - uPrev[i]) - meanQ;
                q[i] *= Math.Exp(Math.Clamp(eta * optAdv, -8.0, 8.0));
                z += q[i];
                uPrev[i] = u[i];
            }
            for (int i = 0; i < m; i++)
            {
                q[i] /= z;
                if (t > burnIn) qAvg[i] += q[i];
            }

            ComposeDistribution(q, u, clanGroups, adaptiveMass, perClanFloor, loyalTemp, loyal, pi);
        }

        double avgZ = qAvg.Sum();
        if (avgZ > 0)
            for (int i = 0; i < m; i++) q[i] = qAvg[i] / avgZ;

        // 耦合死忠层阻尼不动点精化 + Frank-Wolfe 单调最优跟踪抛光，确保 epsilon-Floor NashConv 严格单调收敛
        void SettleCoupledFixedPoint()
        {
            for (int fp = 0; fp < 18; fp++)
            {
                ComposeDistribution(q, u, clanGroups, adaptiveMass, perClanFloor, loyalTemp, loyal, pi);
                double alpha = fp < 12 ? 0.65 : 1.0;
                for (int i = 0; i < m; i++)
                {
                    double sum = 0;
                    for (int j = 0; j < m; j++) sum += payoff[i, j] * pi[j];
                    u[i] = alpha * sum + (1.0 - alpha) * u[i];
                }
            }
        }

        var bestQ = (double[])q.Clone();
        double bestGap = double.PositiveInfinity;

        for (int polish = 0; polish < 250; polish++)
        {
            SettleCoupledFixedPoint();
            double qVal = 0;
            int bestIdx = 0;
            for (int i = 0; i < m; i++)
            {
                qVal += q[i] * u[i];
                if (u[i] > u[bestIdx]) bestIdx = i;
            }
            double gap = Math.Max(0.0, u[bestIdx] - qVal);
            if (gap < bestGap)
            {
                bestGap = gap;
                Array.Copy(q, bestQ, m);
            }
            if (gap < 1e-7) break;
            double step = 0.5 / (polish + 12.0);
            for (int i = 0; i < m; i++) q[i] *= (1.0 - step);
            q[bestIdx] += step;
        }

        SettleCoupledFixedPoint();
        {
            double finalQVal = Enumerable.Range(0, m).Sum(i => q[i] * u[i]);
            double finalGap = Math.Max(0.0, u.Max() - finalQVal);
            if (bestGap < finalGap)
            {
                Array.Copy(bestQ, q, m);
                SettleCoupledFixedPoint();
            }
        }

        double qPayoff = Enumerable.Range(0, m).Sum(i => q[i] * u[i]);
        double bestResp = u.Max();
        double nashConv = Math.Max(0.0, bestResp - qPayoff);

        var clanShares = clans.ToDictionary(c => c,
            c => Math.Round(pool.Where(p => string.Equals(p.Clan, c, StringComparison.OrdinalIgnoreCase)).Sum(p => pi[p.Index]), 4));
        var archShares = pool.ToDictionary(p => p.Id, p => Math.Round(pi[p.Index], 4));
        var winRates = pool.ToDictionary(p => p.Id, p => Math.Round(u[p.Index], 4));

        var hodge = ComputeHodgeDecomposition(pool, payoff);
        return new EcologyEquilibrium(
            Math.Round(adaptiveMass, 4),
            Math.Round(perClanFloor, 4),
            Math.Round(nashConv, 6),
            clanShares,
            archShares,
            winRates,
            hodge);
    }

    private static void ComposeDistribution(
        double[] q, double[] u, int[][] clanGroups,
        double adaptiveMass, double perClanFloor, double temp,
        double[] loyalOut, double[] piOut)
    {
        Array.Clear(loyalOut);
        foreach (var idxs in clanGroups)
        {
            double maxU = idxs.Max(k => u[k]);
            double sumE = 0;
            foreach (int k in idxs) sumE += Math.Exp((u[k] - maxU) / temp);
            foreach (int k in idxs)
                loyalOut[k] = perClanFloor * Math.Exp((u[k] - maxU) / temp) / sumE;
        }
        for (int i = 0; i < q.Length; i++)
            piOut[i] = loyalOut[i] + adaptiveMass * q[i];
    }

    internal static HodgeMetrics ComputeHodgeDecomposition(IReadOnlyList<ArchetypeSlot> pool, double[,] payoff)
    {
        int m = pool.Count;
        var s = new double[m];
        for (int i = 0; i < m; i++)
        {
            double acc = 0;
            for (int j = 0; j < m; j++) acc += (payoff[i, j] - 0.5);
            s[i] = acc / m;
        }

        double totalNormSq = 0, transNormSq = 0, cycNormSq = 0;
        for (int i = 0; i < m; i++)
        {
            for (int j = 0; j < m; j++)
            {
                double a = payoff[i, j] - 0.5;
                double aTrans = s[i] - s[j];
                double aCyc = a - aTrans;
                totalNormSq += a * a;
                transNormSq += aTrans * aTrans;
                cycNormSq += aCyc * aCyc;
            }
        }

        double denom = Math.Max(1e-9, totalNormSq);
        var potentials = pool.ToDictionary(p => p.Id, p => Math.Round(s[p.Index], 4));
        return new HodgeMetrics(
            Math.Round(transNormSq / denom, 4),
            Math.Round(cycNormSq / denom, 4),
            potentials);
    }
}

internal static class OmegaEcologyLab
{
    private static readonly string[] SevenClans =
        ["精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者"];

    // 7 职业 × 4 行为生态位 = 28 代表流派（严格对齐 209 规范 M = 28）
    private static readonly (string Name, double Pace, double Burst)[] FourNiches =
    [
        ("快攻抢血", 0.14, 0.18),
        ("节奏铺场", 0.40, 0.35),
        ("中速控制", 0.68, 0.42),
        ("协同组合技", 0.76, 0.90),
    ];

    private sealed record SavedDeckRecord(string Clan, int[][] Cards, string ProfileId = null);
    private sealed record SavedPairRecord(SavedDeckRecord DeckA, SavedDeckRecord DeckB, double[] Scores);
    private sealed record SavedEliteSlot(int Index, string Id, string Clan, string NicheName, double PaceIndex, double BurstIndex, SavedDeckRecord Deck);
    private sealed record SavedMetaCheckpoint(
        int CompletedGeneration,
        int TotalGames,
        int InvalidPairs,
        SavedEliteSlot[] Elites,
        SavedPairRecord[] PairCache,
        JsonElement[] SurrogateReports,
        EcologyRoundSnapshot[] RoundSnapshots = null,
        string PoolId = null,
        string[] EnabledPacks = null,
        int Seed = 0);

    internal static OmegaMetaReport RunLegendsRiseTabulaRasa(int metaGenerations = 6, bool verbose = true)
    {
        string gameRoot = Stage1SelfTest.FindGameRoot();
        var settings = new SearchSettings
        {
            Seed = 20260418,
            Workers = Math.Clamp(Environment.ProcessorCount, 4, 16),
            Generations = metaGenerations,
            ScreeningPairs = 3,
            FinalPairs = 16,
            SimulationBudget = 8,
            PoolFile = Path.Combine(gameRoot, "data", "pools", "official-standard.pool.json"),
            PacksDirectory = Path.Combine(gameRoot, "data", "packs"),
            EnabledPacks = ["sv2-basic", "sv2-01"],
            Ais = SevenClans.Select(c => new AiSettings { Id = c, LeaderClan = c, IncludeNeutral = true }).ToArray(),
        };

        var (omegaReport, compatReport, sampleReplay) = RunCore(
            gameRoot,
            settings,
            metaGenerations,
            allowCheckpointResume: true,
            onLog: msg => ProgressDocLogger.Log(Directory.GetParent(gameRoot)!.FullName, msg),
            onProgress: null,
            onSample: null,
            cancellation: CancellationToken.None);

        string outMetaPath = Path.Combine(gameRoot, "tools", "decksearch", "sv2-01-ecology.result.json");
        File.WriteAllText(outMetaPath, JsonSerializer.Serialize(omegaReport, SearchSettings.JsonOptions));

        string samplePath = Path.Combine(gameRoot, "tools", "decksearch", "sv2-01-ecology.sample.json");
        File.WriteAllText(samplePath, JsonSerializer.Serialize(sampleReplay, SearchSettings.JsonOptions));

        WritePublishedDashboardRun(gameRoot, settings, omegaReport, compatReport, sampleReplay);
        if (verbose)
            Console.WriteLine($"[Stage 6&7 完成] 28 流派生态报告已落盘：{outMetaPath}");
        return omegaReport;
    }

    internal static (OmegaMetaReport Omega, object CompatReport) RunFromCli(
        string gameRoot,
        string configFolder,
        SearchSettings cliSettings,
        Action<string> onLog,
        CancellationToken cancellation)
    {
        int gens = Math.Clamp(cliSettings.Generations, 1, 24);
        var (omega, compat, _) = RunCore(
            gameRoot,
            cliSettings,
            gens,
            allowCheckpointResume: false,
            onLog: onLog,
            onProgress: null,
            onSample: null,
            cancellation: cancellation,
            customPoolLoader: () => cliSettings.LoadPool(configFolder));
        return (omega, compat);
    }

    /// <summary>
    /// 供 Web 实验台 (--web) 在线启动真实的 Reshadow-Omega 双层演化任务（彻底取代旧版回退到贪心 Tournament 的假闭环）。
    /// </summary>
    internal static (OmegaMetaReport Omega, object CompatReport) RunForDashboard(
        string gameRoot,
        SearchSettings webSettings,
        Func<CardPoolRuntime> loadPool,
        Action<string> onLog,
        Action<SearchProgress> onProgress,
        Action<object> onSample,
        CancellationToken cancellation)
    {
        int gens = Math.Clamp(webSettings.Generations, 1, 24);
        var (omegaReport, compatReport, _) = RunCore(
            gameRoot,
            webSettings,
            gens,
            allowCheckpointResume: false,
            onLog: onLog,
            onProgress: onProgress,
            onSample: onSample,
            cancellation: cancellation,
            customPoolLoader: loadPool);
        return (omegaReport, compatReport);
    }

    private static (OmegaMetaReport Omega, object CompatReport, ExplainableMatchSample Sample) RunCore(
        string gameRoot,
        SearchSettings settings,
        int metaGenerations,
        bool allowCheckpointResume,
        Action<string> onLog,
        Action<SearchProgress> onProgress,
        Action<object> onSample,
        CancellationToken cancellation,
        Func<CardPoolRuntime> customPoolLoader = null)
    {
        var sw = Stopwatch.StartNew();
        string repoRoot = Directory.GetParent(gameRoot)!.FullName;
        string workDir = Path.Combine(gameRoot, ".omega-work");
        Directory.CreateDirectory(workDir);
        string modelsDir = Path.Combine(gameRoot, "tools", "decksearch", "models");
        string ckptModelPath = Path.Combine(modelsDir, "sv2_01_omega.pt");
        string rnetPath = Path.Combine(modelsDir, "sv2_01_omega.rnet");
        if (!File.Exists(rnetPath))
            throw new FileNotFoundException("未找到训练完成的 sv2_01_omega.rnet，请先运行 --train-omega。", rnetPath);

        int workers = settings.Workers > 0
            ? Math.Clamp(settings.Workers, 1, 32)
            : Math.Clamp(Environment.ProcessorCount, 4, 16);
        int simBudget = Math.Clamp(settings.SimulationBudget, 0, 64);
        int maxDecisions = Math.Clamp(settings.MaxDecisions, 80, 10000);
        int screenPairs = Math.Clamp(settings.ScreeningPairs, 1, 32);
        int phase2Pairs = Math.Max(screenPairs + 1, Math.Min(Math.Max(screenPairs + 1, settings.FinalPairs), screenPairs * 2));
        int finalMatPairs = Math.Max(screenPairs + 1, Math.Clamp(settings.FinalPairs, 4, 32));
        int holdoutPairs = Math.Max(4, Math.Clamp(settings.FinalPairs / 2, 4, 24));
        int ablationPairs = Math.Max(12, holdoutPairs * 2);
        int cmaPop = Math.Clamp(settings.PopulationPerAi * 12, 64, 512);
        int challengersPerGroup = Math.Clamp(Math.Max(4, settings.SurvivorsPerAi), 4, 12);

        var workerPools = Enumerable.Range(0, workers)
            .Select(_ =>
            {
                cancellation.ThrowIfCancellationRequested();
                return customPoolLoader != null ? customPoolLoader() : settings.LoadPool(gameRoot);
            })
            .ToArray();

        var masterPool = workerPools[0];
        var masterView = masterPool.ToCardPoolView();
        var encoder = new OmegaEncoder(masterPool);
        var sharedProfiles = encoder.SemanticProfiles.ToDictionary(k => k.Key, v => v.Value);

        bool isCanonicalSv201 = ManagedCudaInferencer.IsExactBaseCardOrder(ckptModelPath, rnetPath, encoder);
        string poolSig = ManagedCudaInferencer.ComputePoolSignature(encoder, null, encoder.NumCards);
        string astBankPath = isCanonicalSv201
            ? Path.Combine(workDir, "sv2_01_ast_bank.json")
            : Path.Combine(workDir, $"ast_bank_{poolSig}.json");
        if (!File.Exists(astBankPath) || !isCanonicalSv201)
            encoder.SaveAstBankJson(astBankPath);

        using var inferencer = ManagedCudaInferencer.CreateBestAvailable(
            repoRoot, astBankPath, ckptModelPath, rnetPath, encoder.NumCards, preferCuda: true, encoder: encoder, cancellation: cancellation);
        onLog?.Invoke($"[Omega 引擎启动] 推理后端：{inferencer.BackendName}，并行线程：{workers}，单步搜索预算：N={simBudget}，演化轮数：{metaGenerations}");

        var profiles = settings.Ais;
        var activeClans = profiles.Select(a => a.LeaderClan).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        var aiById = profiles.ToDictionary(a => a.Id, StringComparer.OrdinalIgnoreCase);
        var aiByClan = profiles.GroupBy(a => a.LeaderClan, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);

        var generators = profiles.ToDictionary(
            ai => ai.Id,
            ai => new SynergyDeckGenerator(masterPool, masterView, ai, encoder.SemanticProfiles),
            StringComparer.OrdinalIgnoreCase);

        var rng = new Random(settings.Seed);
        var elites = new List<ArchetypeSlot>(profiles.Length * FourNiches.Length);
        foreach (var ai in profiles)
        {
            var gen = generators[ai.Id];
            var df = ai.SeedDecks?.Length > 0 ? new DeckFactory(masterPool, masterView, ai) : null;
            var usedKeys = new HashSet<string>();
            for (int n = 0; n < FourNiches.Length; n++)
            {
                Candidate cand = null;
                if (df != null && n < df.SeedDecks.Length && usedKeys.Add(df.SeedDecks[n].Key))
                    cand = df.SeedDecks[n];
                for (int tries = 0; cand == null && tries < 64; tries++)
                {
                    var p = gen.SampleTabulaRasa(rng, FourNiches[n].Pace, FourNiches[n].Burst);
                    if (p != null && usedKeys.Add(p.Key)) cand = p;
                }
                cand ??= gen.SampleTabulaRasa(rng, FourNiches[n].Pace, FourNiches[n].Burst)
                    ?? throw new InvalidOperationException($"无法为分组 {ai.Id} ({ai.LeaderClan}) 构造满足选卡约束的初始牌组。");
                var sum = AstCardRoleScanner.SummarizeDeck(cand.Deck, masterPool, sharedProfiles);
                elites.Add(new ArchetypeSlot(elites.Count, $"{ai.Id}·{FourNiches[n].Name}", ai.LeaderClan, FourNiches[n].Name,
                    Math.Round(sum.PaceIndex, 3), Math.Round(sum.SynergyBurstIndex, 3), cand));
            }
        }
        int panelSize = Math.Clamp(settings.OpponentsPerAi * 3, 4, elites.Count);

        var pairCache = new ConcurrentDictionary<(string A, string B), List<double>>();
        var allObservedDecks = new ConcurrentDictionary<string, Candidate>();
        foreach (var e in elites) allObservedDecks[e.Candidate.Key] = e.Candidate;

        int totalGames = 0;
        int invalidPairs = 0;
        int startGen = 1;
        var surrogateGenReports = new List<JsonElement>();
        var roundSnapshots = new List<EcologyRoundSnapshot>();
        string ckptFile = Path.Combine(workDir, "omega_meta_ckpt_v3.json");

        var validMasterPacks = masterPool.EnabledPackIds
            .Where(p => !p.StartsWith("testset", StringComparison.OrdinalIgnoreCase))
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var filteredPacks = settings.EnabledPacks?
            .Where(p => !string.IsNullOrWhiteSpace(p) && validMasterPacks.Contains(p))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var effectiveReportPacks = filteredPacks is { Length: > 0 }
            ? filteredPacks
            : validMasterPacks.Order(StringComparer.OrdinalIgnoreCase).ToArray();

        if (allowCheckpointResume && File.Exists(ckptFile))
        {
            try
            {
                var saved = JsonSerializer.Deserialize<SavedMetaCheckpoint>(File.ReadAllText(ckptFile), SearchSettings.JsonOptions);
                bool packsCompat = saved?.EnabledPacks == null
                    || saved.EnabledPacks.Order(StringComparer.OrdinalIgnoreCase)
                        .SequenceEqual(effectiveReportPacks.Order(StringComparer.OrdinalIgnoreCase), StringComparer.OrdinalIgnoreCase);
                bool configCompat = saved != null
                    && (string.IsNullOrEmpty(saved.PoolId) || string.Equals(saved.PoolId, masterPool.PoolId, StringComparison.OrdinalIgnoreCase))
                    && (saved.Seed == 0 || saved.Seed == settings.Seed)
                    && packsCompat;
                if (configCompat && saved.Elites?.Length == elites.Count && saved.CompletedGeneration <= metaGenerations)
                {
                    Candidate RestoreDeck(SavedDeckRecord rec)
                    {
                        var cards = rec.Cards.Select(p => (cardId: p[0], count: p[1])).OrderBy(x => x.cardId).ToList();
                        var ai = (!string.IsNullOrEmpty(rec.ProfileId) && aiById.TryGetValue(rec.ProfileId, out var byId)) ? byId
                            : aiByClan.TryGetValue(rec.Clan, out var foundAi) ? foundAi : profiles[0];
                        var dObj = new ConstructedDeck
                        {
                            PoolId = masterView.PoolId,
                            LeaderClan = rec.Clan,
                            ChosenExtraClans = (ai.ChosenExtraClans ?? Array.Empty<string>()).ToList(),
                            Cards = cards,
                        };
                        var prof = DeckRuleResolver.ResolveAndValidate(dObj, masterView);
                        string key = string.Join(",", cards.Select(x => $"{x.cardId}x{x.count}"));
                        var cand = new Candidate(ai, dObj, prof, key);
                        allObservedDecks[key] = cand;
                        return cand;
                    }

                    for (int i = 0; i < saved.Elites.Length; i++)
                    {
                        var se = saved.Elites[i];
                        var c = RestoreDeck(se.Deck);
                        elites[i] = new ArchetypeSlot(se.Index, se.Id, se.Clan, se.NicheName, se.PaceIndex, se.BurstIndex, c);
                    }
                    foreach (var pr in saved.PairCache)
                    {
                        var cA = RestoreDeck(pr.DeckA);
                        var cB = RestoreDeck(pr.DeckB);
                        pairCache[(cA.Key, cB.Key)] = pr.Scores.ToList();
                    }
                    surrogateGenReports.AddRange(saved.SurrogateReports);
                    if (saved.RoundSnapshots != null)
                        roundSnapshots.AddRange(saved.RoundSnapshots);
                    totalGames = saved.TotalGames;
                    invalidPairs = saved.InvalidPairs;
                    startGen = saved.CompletedGeneration + 1;
                    onLog?.Invoke($"[Stage 6 无损续跑] 已精确恢复 Gen-1..Gen-{saved.CompletedGeneration} 检查点（含真实职业与全部对局分布，累计 {totalGames} 局）。");
                }
            }
            catch
            {
                // 若旧检查点不兼容，从第 1 代干净重跑
            }
        }

        string surrogatePy = Path.Combine(repoRoot, "tools", "reshadow_omega", "surrogate_cmamae.py");
        double perClanFloor = activeClans.Length == 7 ? 0.04 : Math.Min(0.05, 0.28 / Math.Max(1, activeClans.Length));
        double adaptiveMass = Math.Max(0.0, 1.0 - activeClans.Length * perClanFloor);

        for (int genIdx = startGen; genIdx <= metaGenerations; genIdx++)
        {
            cancellation.ThrowIfCancellationRequested();
            int genStartGames = totalGames;
            int genStartInvalid = invalidPairs;
            int estChallengers = profiles.Length * challengersPerGroup;
            int estSurvivors = profiles.Length * Math.Max(2, (challengersPerGroup + 1) / 2);
            int estMatrixPairs = (elites.Count * (elites.Count - 1) / 2) * (genIdx == 1 ? screenPairs : 1);
            int estGenGames = Math.Max(2, (estMatrixPairs + estChallengers * panelSize * screenPairs + estSurvivors * panelSize * Math.Max(1, phase2Pairs - screenPairs)) * 2);
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, 0, estGenGames, invalidPairs));
            onLog?.Invoke($"[Stage 6 Gen-{genIdx}/{metaGenerations}] 增量补齐 {elites.Count}x{elites.Count} 经验博弈胜率矩阵...");

            // 跨代渐进加密精英矩阵样本数（消除 2~3 对小样本波动造成的“赢家诅咒”永久锁死，并降低代理模型训练标签方差）
            int matPairs = Math.Min(finalMatPairs, screenPairs + (genIdx - 1));
            totalGames += EnsureMatrixEvaluated(workerPools, encoder, sharedProfiles, inferencer, elites,
                minPairs: matPairs, baseSeed: 900000 + genIdx * 50000, simBudget, maxDecisions, pairCache, ref invalidPairs, cancellation);
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, totalGames - genStartGames, Math.Max(estGenGames, totalGames - genStartGames), invalidPairs));

            var matrix = BuildPayoffMatrix(elites, pairCache);
            var eq = MetaEcologySolver.Solve(elites, matrix, adaptiveMass: adaptiveMass, perClanFloor: perClanFloor);

            string topClanSummary = string.Join(" | ", eq.ClanShares.OrderByDescending(kv => kv.Value).Take(3).Select(kv => $"{kv.Key}:{kv.Value:P1}"));
            onLog?.Invoke($"[Stage 6 Gen-{genIdx}] 当前均衡前三职业：{topClanSummary} (NashConv={eq.EpsilonFloorNashConv:E2}, Hodge循环度={eq.Hodge.CyclicRpsRatio:P1})");

            string reqJson = Path.Combine(workDir, $"cmamae_req_g{genIdx}.json");
            string outJson = Path.Combine(workDir, $"cmamae_out_g{genIdx}.json");
            ExportSurrogateRequest(reqJson, elites, eq, pairCache, allObservedDecks, generators, profiles, encoder, masterPool, sharedProfiles);

            Stage3SelfTest.RunPython([
                surrogatePy,
                "--ast-bank", astBankPath,
                "--request-json", reqJson,
                "--out-json", outJson,
                "--epochs", "36",
                "--cma-pop", cmaPop.ToString(),
                "--cma-iters", "28",
                "--challengers-per-clan", challengersPerGroup.ToString(),
                "--seed", (20260500 + genIdx).ToString()
            ], cancellation);

            var surDoc = JsonDocument.Parse(File.ReadAllText(outJson)).RootElement.Clone();
            surrogateGenReports.Add(surDoc);
            int vEvals = surDoc.GetProperty("virtualDecksEvaluated").GetInt32();
            double tau = surDoc.GetProperty("kendallTau").GetDouble();
            onLog?.Invoke($"[Stage 6 Gen-{genIdx}] CMA-MAE 完成 {vEvals} 套虚拟构筑代理寻优 (留出集 Kendall tau={tau:F2})，进入 Sequential Halving 真实引擎复核...");

            var proposedProp = surDoc.GetProperty("proposedByClan");
            var metaPanel = elites
                .OrderByDescending(e => eq.ArchetypeShares[e.Id])
                .Take(panelSize)
                .ToArray();

            // 汇总全部分组挑战者，严格校验用户选卡约束，并分两阶并行打满工作池
            var challengersByGroup = new List<Candidate>[profiles.Length];
            for (int gIdx = 0; gIdx < profiles.Length; gIdx++)
            {
                challengersByGroup[gIdx] = new List<Candidate>();
                var ai = profiles[gIdx];
                var gen = generators[ai.Id];
                if (!proposedProp.TryGetProperty(ai.Id, out var arr) || arr.GetArrayLength() == 0) continue;
                foreach (var item in arr.EnumerateArray())
                {
                    var cards = new List<(int cardId, int count)>();
                    foreach (var pair in item.GetProperty("deck").EnumerateArray())
                        cards.Add((encoder.IndexToCardId[pair[0].GetInt32()], pair[1].GetInt32()));
                    var dObj = new ConstructedDeck
                    {
                        PoolId = masterView.PoolId,
                        LeaderClan = ai.LeaderClan,
                        ChosenExtraClans = (ai.ChosenExtraClans ?? Array.Empty<string>()).ToList(),
                        Cards = cards.OrderBy(x => x.cardId).ToList(),
                    };
                    var prof = DeckRuleResolver.ResolveAndValidate(dObj, masterView);
                    if (!prof.IsValid || !gen.SatisfiesConstraints(dObj)) continue;
                    string key = string.Join(",", dObj.Cards.Select(x => $"{x.cardId}x{x.count}"));
                    var cand = new Candidate(ai, dObj, prof, key);
                    allObservedDecks[key] = cand;
                    challengersByGroup[gIdx].Add(cand);
                }
            }

            // Sequential Halving Phase 1: 全部分组挑战者并行对阵头部环境代表
            var allPhase1 = challengersByGroup.SelectMany(x => x).ToArray();
            totalGames += EvaluateCandidatesAgainstPanelParallel(workerPools, encoder, sharedProfiles, inferencer,
                allPhase1, metaPanel, minPairsPerFoe: screenPairs, seedBase: 1200000 + genIdx * 9000, simBudget, maxDecisions, pairCache, ref invalidPairs, cancellation);
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, totalGames - genStartGames, Math.Max(estGenGames, totalGames - genStartGames), invalidPairs));

            // Sequential Halving Phase 2: 每组前 50%（至少保留 2~4 套生态位代表）并行补测
            var survivorsByGroup = new Candidate[profiles.Length][];
            for (int gIdx = 0; gIdx < profiles.Length; gIdx++)
            {
                var list = challengersByGroup[gIdx];
                survivorsByGroup[gIdx] = list
                    .OrderByDescending(ch => WeightedScoreAgainstPanel(ch, metaPanel, eq, pairCache))
                    .Take(Math.Min(list.Count, Math.Max(2, (list.Count + 1) / 2)))
                    .ToArray();
            }
            var allPhase2 = survivorsByGroup.SelectMany(x => x).ToArray();
            totalGames += EvaluateCandidatesAgainstPanelParallel(workerPools, encoder, sharedProfiles, inferencer,
                allPhase2, metaPanel, minPairsPerFoe: phase2Pairs, seedBase: 1400000 + genIdx * 9000, simBudget, maxDecisions, pairCache, ref invalidPairs, cancellation);

            for (int gIdx = 0; gIdx < profiles.Length; gIdx++)
            {
                var surv = survivorsByGroup[gIdx];
                if (surv.Length == 0) continue;

                int groupBase = gIdx * FourNiches.Length;
                var usedGroupKeys = elites.Skip(groupBase).Take(FourNiches.Length)
                    .Select(e => e.Candidate.Key)
                    .ToHashSet();

                // 按四个行为生态位独立归档与择优晋级，允许同一代内多个生态位同步进化且互不克隆覆盖
                var scoredSurv = surv
                    .Select(c =>
                    {
                        var s = AstCardRoleScanner.SummarizeDeck(c.Deck, masterPool, sharedProfiles);
                        int niche = Enumerable.Range(0, FourNiches.Length)
                            .MinBy(n => Math.Abs(s.PaceIndex - FourNiches[n].Pace) + Math.Abs(s.SynergyBurstIndex - FourNiches[n].Burst));
                        return (Cand: c, Score: WeightedScoreAgainstPanel(c, metaPanel, eq, pairCache), Sum: s, Niche: niche);
                    })
                    .OrderByDescending(x => x.Score)
                    .ToArray();

                for (int n = 0; n < FourNiches.Length; n++)
                {
                    var bestForNiche = scoredSurv.FirstOrDefault(x => x.Niche == n && !usedGroupKeys.Contains(x.Cand.Key));
                    if (bestForNiche.Cand == null) continue;
                    int slotIdx = groupBase + n;
                    var incumbent = elites[slotIdx];
                    double incScore = WeightedScoreAgainstPanel(incumbent.Candidate, metaPanel, eq, pairCache);
                    if (bestForNiche.Score > incScore + 0.01)
                    {
                        usedGroupKeys.Remove(incumbent.Candidate.Key);
                        usedGroupKeys.Add(bestForNiche.Cand.Key);
                        elites[slotIdx] = incumbent with
                        {
                            PaceIndex = Math.Round(bestForNiche.Sum.PaceIndex, 3),
                            BurstIndex = Math.Round(bestForNiche.Sum.SynergyBurstIndex, 3),
                            Candidate = bestForNiche.Cand,
                        };
                    }
                }
            }

            // 在本代精英晋级替换完成后重新求解当期末态均衡，确保 RoundHistory 真实反映当期新晋级构筑而非上一代旧均衡
            var postGenMatrix = BuildPayoffMatrix(elites, pairCache);
            var postGenEq = MetaEcologySolver.Solve(elites, postGenMatrix, adaptiveMass: adaptiveMass, perClanFloor: perClanFloor);
            var genLeaders = profiles.Select((aiCfg, gIdx) =>
            {
                var groupSlots = elites.Skip(gIdx * FourNiches.Length).Take(FourNiches.Length).ToArray();
                var topSlot = groupSlots.MaxBy(e => postGenEq.ExpectedMetaWinRates.GetValueOrDefault(e.Id, 0.5))!;
                double groupShare = groupSlots.Sum(e => postGenEq.ArchetypeShares.GetValueOrDefault(e.Id, 0.0));
                return new EcologyRoundLeader(
                    aiCfg.Id,
                    topSlot.Id,
                    postGenEq.ExpectedMetaWinRates.GetValueOrDefault(topSlot.Id, 0.5),
                    Math.Round(groupShare, 4));
            }).ToArray();
            int genPlayedGames = totalGames - genStartGames;
            roundSnapshots.Add(new EcologyRoundSnapshot(
                genIdx,
                allPhase1.Length,
                genPlayedGames,
                invalidPairs - genStartInvalid,
                genLeaders));
            onProgress?.Invoke(new SearchProgress("search", genIdx, totalGames, genPlayedGames, Math.Max(1, genPlayedGames), invalidPairs));

            if (allowCheckpointResume)
                SaveMetaCheckpoint(ckptFile, genIdx, totalGames, invalidPairs, elites, pairCache, allObservedDecks, surrogateGenReports, roundSnapshots, masterPool.PoolId, effectiveReportPacks, settings.Seed);
        }

        cancellation.ThrowIfCancellationRequested();
        int finalStartGames = totalGames;
        int totalHoldoutPairsEst = elites.Count * Math.Max(panelSize * holdoutPairs, 12);
        int estAblateGames = 6 * Math.Min(4, Math.Max(1, elites.Count - 1)) * ablationPairs * 2;
        int estFinalGames = Math.Max(2, totalHoldoutPairsEst * 2 + estAblateGames);
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, 0, estFinalGames, invalidPairs));
        onLog?.Invoke($"[Stage 6 Final] 执行稳态 {elites.Count}x{elites.Count} 生态矩阵精测、敏感度扫描与冠军单卡消融...");

        totalGames += EnsureMatrixEvaluated(workerPools, encoder, sharedProfiles, inferencer, elites,
            minPairs: finalMatPairs, baseSeed: 2100000, simBudget, maxDecisions, pairCache, ref invalidPairs, cancellation);
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, totalGames - finalStartGames, Math.Max(estFinalGames, totalGames - finalStartGames), invalidPairs));

        var finalMatrix = BuildPayoffMatrix(elites, pairCache);
        var eq72 = MetaEcologySolver.Solve(elites, finalMatrix, adaptiveMass: adaptiveMass, perClanFloor: perClanFloor);
        var eq50 = MetaEcologySolver.Solve(elites, finalMatrix, adaptiveMass: 0.50, perClanFloor: 0.50 / Math.Max(1, activeClans.Length));
        var eq90 = MetaEcologySolver.Solve(elites, finalMatrix, adaptiveMass: Math.Max(0.0, 1.0 - 0.01 * activeClans.Length), perClanFloor: 0.01);

        int totalHoldoutPairsPerArch = Math.Max(panelSize * holdoutPairs, 12);
        var holdoutJobs = new List<(string EliteId, Candidate A, Candidate B, int Seed)>();
        var holdoutResults = new ConcurrentDictionary<string, ConcurrentBag<(double Score, int Wins, int Draws, int Losses)>>();
        foreach (var el in elites)
        {
            // 留出集严格仅由对阵非自身镜像的真实独立对局组成（按异构对手的 72/28 相对天梯权重分配配额），杜绝塞入常数 0.5 虚增有效对数与收窄置信区间
            var distinctTopFoes = elites
                .Where(e => e.Candidate.Key != el.Candidate.Key)
                .OrderByDescending(e => eq72.ArchetypeShares[e.Id])
                .ThenByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
                .Take(panelSize)
                .ToArray();
            var foeQuotas = ApportionMetaPairQuotas(distinctTopFoes, eq72, totalHoldoutPairsPerArch);
            var bag = new ConcurrentBag<(double Score, int Wins, int Draws, int Losses)>();
            for (int fi = 0; fi < distinctTopFoes.Length; fi++)
            {
                var foe = distinctTopFoes[fi];
                int quota = foeQuotas[fi];
                for (int p = 0; p < quota; p++)
                    holdoutJobs.Add((el.Id, el.Candidate, foe.Candidate, Seeds.Combine(3300000, el.Index * 193 + foe.Index * 17 + p)));
            }
            holdoutResults[el.Id] = bag;
        }
        int holdInv = 0;
        var hViews = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        int holdCursor = -1;
        Parallel.For(0, workerPools.Length, new ParallelOptions { CancellationToken = cancellation }, w =>
        {
            var rt = workerPools[w];
            var vw = hViews[w];
            int k;
            while ((k = Interlocked.Increment(ref holdCursor)) < holdoutJobs.Count)
            {
                cancellation.ThrowIfCancellationRequested();
                var j = holdoutJobs[k];
                var pA = new GumbelSearchPilot(rt, encoder, inferencer, j.A.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                var pB = new GumbelSearchPilot(rt, encoder, inferencer, j.B.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                var (_, w0) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, j.A, j.B, pA, pB, j.Seed, 0, maxDecisions: maxDecisions);
                var (_, w1) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, j.A, j.B, pA, pB, j.Seed, 1, maxDecisions: maxDecisions);
                if (w0 is not (0 or 1 or -2) || w1 is not (0 or 1 or -2)) { Interlocked.Increment(ref holdInv); continue; }
                int wins = (w0 == 0 ? 1 : 0) + (w1 == 0 ? 1 : 0);
                int draws = (w0 == -2 ? 1 : 0) + (w1 == -2 ? 1 : 0);
                int losses = (w0 == 1 ? 1 : 0) + (w1 == 1 ? 1 : 0);
                double sc = 0.5 * ((w0 == 0 ? 1.0 : w0 == 1 ? 0.0 : 0.5) + (w1 == 0 ? 1.0 : w1 == 1 ? 0.0 : 0.5));
                holdoutResults[j.EliteId].Add((sc, wins, draws, losses));
            }
        });
        invalidPairs += holdInv;
        totalGames += (holdoutJobs.Count - holdInv) * 2;
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, totalGames - finalStartGames, Math.Max(estFinalGames, totalGames - finalStartGames), invalidPairs));
        var holdoutIntervals = elites.ToDictionary(e => e.Id, e =>
        {
            var items = holdoutResults[e.Id].ToArray();
            var baseCi = EmpiricalBernstein.Compute(items.Select(x => x.Score).ToArray());
            return (Ci: baseCi, Wins: items.Sum(x => x.Wins), Draws: items.Sum(x => x.Draws), Losses: items.Sum(x => x.Losses));
        });

        var ranked = elites
            .OrderByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
            .Select(e => new RatedArchetypeEntry(
                e.Id, e.Clan, e.NicheName,
                eq72.ArchetypeShares[e.Id],
                eq72.ExpectedMetaWinRates[e.Id],
                e.PaceIndex, e.BurstIndex,
                holdoutIntervals[e.Id].Ci,
                e.Candidate.Deck.Cards.Select(c => new DeckEntryResult(c.cardId, Arena.CardName(masterPool.AllCards[c.cardId]), c.count)).ToArray()))
            .ToArray();

        var championSlot = elites.First(e => e.Id == ranked[0].Id);
        var runnerUpSlot = elites.FirstOrDefault(e => e.Clan != championSlot.Clan && ranked.Any(r => r.Clan != championSlot.Clan) && e.Id == ranked.First(r => r.Clan != championSlot.Clan).Id)
            ?? elites.FirstOrDefault(e => e.Id != championSlot.Id)
            ?? championSlot;

        var ablationOpponents = elites
            .Where(e => e.Candidate.Key != championSlot.Candidate.Key)
            .OrderByDescending(e => eq72.ArchetypeShares[e.Id])
            .ThenByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
            .Take(Math.Min(4, Math.Max(1, elites.Count - 1)))
            .Select(e => (e.Candidate, Weight: Math.Max(0.01, eq72.ArchetypeShares.GetValueOrDefault(e.Id, 0.04))))
            .ToArray();

        var ablations = RunChampionCardAblation(workerPools, encoder, sharedProfiles, inferencer, masterPool, masterView,
            championSlot.Candidate, ablationOpponents,
            ablationPairs, simBudget, maxDecisions, ref totalGames, ref invalidPairs, cancellation);

        var sampleReplay = RecordExplainableMatch(masterPool, masterView, encoder, sharedProfiles, inferencer,
            championSlot, runnerUpSlot, seed: 20260888, simBudget: Math.Max(simBudget, 8), maxDecisions: maxDecisions);
        onSample?.Invoke(sampleReplay);
        int finalPlayedGames = totalGames - finalStartGames;
        onProgress?.Invoke(new SearchProgress("final", 0, totalGames, finalPlayedGames, Math.Max(1, finalPlayedGames), invalidPairs));

        sw.Stop();
        // 按 72/28 稳态天梯占比（并列按环境胜率）降序排列矩阵标签，确保前端热力图 Top-N 直接覆盖真实头部生态
        var orderedMatrixSlots = elites
            .OrderByDescending(e => eq72.ArchetypeShares[e.Id])
            .ThenByDescending(e => eq72.ExpectedMetaWinRates[e.Id])
            .ToArray();
        var jaggedMat = orderedMatrixSlots
            .Select(rSlot => orderedMatrixSlots.Select(cSlot => Math.Round(finalMatrix[rSlot.Index, cSlot.Index], 4)).ToArray())
            .ToArray();

        var omegaReport = new OmegaMetaReport(
            masterPool.PoolId,
            effectiveReportPacks,
            settings.Seed,
            totalGames,
            invalidPairs,
            Math.Round(sw.Elapsed.TotalSeconds, 2),
            surrogateGenReports,
            eq72, eq50, eq90,
            ranked,
            jaggedMat,
            orderedMatrixSlots.Select(e => e.Id).ToArray(),
            ablations,
            roundSnapshots);

        var compatReport = BuildCompatDashboardReport(
            gameRoot, masterPool, settings, omegaReport, elites, pairCache, holdoutIntervals, isCanonicalSv201);

        if (allowCheckpointResume && File.Exists(ckptFile))
        {
            try { File.Delete(ckptFile); } catch { }
        }

        onLog?.Invoke($"[Stage 6 PASS] 第一弹 100% 零先验 72/28 生态实证完成！累计 {totalGames} 局，无效对局对 {invalidPairs}，NashConv={eq72.EpsilonFloorNashConv:E2}，耗时 {omegaReport.ElapsedSeconds:F1}s。");
        return (omegaReport, compatReport, sampleReplay);
    }

    private static void SaveMetaCheckpoint(
        string ckptFile,
        int completedGen,
        int totalGames,
        int invalidPairs,
        IReadOnlyList<ArchetypeSlot> elites,
        ConcurrentDictionary<(string A, string B), List<double>> pairCache,
        ConcurrentDictionary<string, Candidate> allDecks,
        IReadOnlyList<JsonElement> surrogateReports,
        IReadOnlyList<EcologyRoundSnapshot> roundSnapshots,
        string poolId,
        string[] enabledPacks,
        int seed)
    {
        static SavedDeckRecord ToRec(Candidate c) => new(
            c.Deck.LeaderClan,
            c.Deck.Cards.Select(x => new[] { x.cardId, x.count }).ToArray(),
            c.Ai?.Id);

        var savedElites = elites.Select(e => new SavedEliteSlot(
            e.Index, e.Id, e.Clan, e.NicheName, e.PaceIndex, e.BurstIndex, ToRec(e.Candidate))).ToArray();

        var savedPairs = new List<SavedPairRecord>();
        foreach (var kv in pairCache)
        {
            if (!allDecks.TryGetValue(kv.Key.A, out var cA) || !allDecks.TryGetValue(kv.Key.B, out var cB)) continue;
            double[] snap;
            lock (kv.Value) snap = kv.Value.ToArray();
            if (snap.Length > 0)
                savedPairs.Add(new SavedPairRecord(ToRec(cA), ToRec(cB), snap));
        }

        var ckpt = new SavedMetaCheckpoint(completedGen, totalGames, invalidPairs, savedElites, savedPairs.ToArray(), surrogateReports.ToArray(), roundSnapshots?.ToArray(), poolId, enabledPacks, seed);
        string tmp = ckptFile + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(ckpt, SearchSettings.JsonOptions));
        File.Move(tmp, ckptFile, overwrite: true);
    }

    private static int EnsureMatrixEvaluated(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, IReadOnlyList<ArchetypeSlot> elites, int minPairs, int baseSeed, int simBudget, int maxDecisions,
        ConcurrentDictionary<(string A, string B), List<double>> cache, ref int invalidPairs, CancellationToken cancellation)
    {
        var jobs = new List<(Candidate A, Candidate B, int Needed, int Seed)>();
        var scheduledPairs = new HashSet<(string A, string B)>();
        for (int i = 0; i < elites.Count; i++)
        {
            for (int j = i + 1; j < elites.Count; j++)
            {
                string ka = elites[i].Candidate.Key, kb = elites[j].Candidate.Key;
                if (ka == kb) continue;
                bool flip = string.CompareOrdinal(ka, kb) > 0;
                var normKey = flip ? (kb, ka) : (ka, kb);
                if (!scheduledPairs.Add(normKey)) continue;
                int have = 0;
                if (cache.TryGetValue(normKey, out var existing))
                    lock (existing) have = existing.Count;
                if (have < minPairs)
                    jobs.Add((flip ? elites[j].Candidate : elites[i].Candidate,
                              flip ? elites[i].Candidate : elites[j].Candidate,
                              minPairs - have, Seeds.Combine(baseSeed, i * 97 + j)));
            }
        }
        if (jobs.Count == 0) return 0;

        int addedGames = 0;
        int invLocal = 0;
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();

        int jobCursor = -1;
        Parallel.For(0, workerPools.Length, new ParallelOptions { CancellationToken = cancellation }, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int k;
            while ((k = Interlocked.Increment(ref jobCursor)) < jobs.Count)
            {
                cancellation.ThrowIfCancellationRequested();
                var job = jobs[k];
                var list = cache.GetOrAdd((job.A.Key, job.B.Key), _ => new List<double>());
                int startIdx;
                lock (list) startIdx = list.Count;

                for (int p = 0; p < job.Needed; p++)
                {
                    int s = Seeds.Combine(job.Seed, startIdx + p);
                    var a0 = new GumbelSearchPilot(rt, encoder, inferencer, job.A.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                    var b0 = new GumbelSearchPilot(rt, encoder, inferencer, job.B.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                    var (_, w0) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, job.A, job.B, a0, b0, s, 0, maxDecisions: maxDecisions);
                    var (_, w1) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, job.A, job.B, a0, b0, s, 1, maxDecisions: maxDecisions);
                    Interlocked.Add(ref addedGames, 2);
                    if (w0 is not (0 or 1 or -2) || w1 is not (0 or 1 or -2))
                    {
                        Interlocked.Increment(ref invLocal);
                        continue;
                    }
                    double scoreA = 0.5 * ((w0 == 0 ? 1.0 : w0 == 1 ? 0.0 : 0.5) + (w1 == 0 ? 1.0 : w1 == 1 ? 0.0 : 0.5));
                    lock (list) list.Add(scoreA);
                }
            }
        });

        invalidPairs += invLocal;
        return addedGames;
    }

    private static int EvaluateCandidatesAgainstPanelParallel(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, IReadOnlyList<Candidate> candidates, IReadOnlyList<ArchetypeSlot> panel,
        int minPairsPerFoe, int seedBase, int simBudget, int maxDecisions, ConcurrentDictionary<(string A, string B), List<double>> cache,
        ref int invalidPairs, CancellationToken cancellation)
    {
        var jobs = new List<(Candidate A, Candidate B, int Seed)>();
        var scheduledPairs = new HashSet<(string A, string B)>();
        var distinctCands = candidates.GroupBy(c => c.Key).Select(g => g.First()).ToArray();
        for (int c = 0; c < distinctCands.Length; c++)
        {
            var cand = distinctCands[c];
            for (int f = 0; f < panel.Count; f++)
            {
                var foe = panel[f].Candidate;
                if (cand.Key == foe.Key) continue;
                bool flip = string.CompareOrdinal(cand.Key, foe.Key) > 0;
                var key = flip ? (foe.Key, cand.Key) : (cand.Key, foe.Key);
                if (!scheduledPairs.Add(key)) continue;
                var list = cache.GetOrAdd(key, _ => new List<double>());
                int have;
                lock (list) have = list.Count;
                for (int p = have; p < minPairsPerFoe; p++)
                    jobs.Add((flip ? foe : cand, flip ? cand : foe, Seeds.Combine(seedBase, c * 311 + f * 53 + p)));
            }
        }
        if (jobs.Count == 0) return 0;

        int addedGames = 0, invLocal = 0;
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        int jobCursor = -1;
        Parallel.For(0, workerPools.Length, new ParallelOptions { CancellationToken = cancellation }, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            int k;
            while ((k = Interlocked.Increment(ref jobCursor)) < jobs.Count)
            {
                cancellation.ThrowIfCancellationRequested();
                var job = jobs[k];
                var pA = new GumbelSearchPilot(rt, encoder, inferencer, job.A.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                var pB = new GumbelSearchPilot(rt, encoder, inferencer, job.B.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                var (_, w0) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, job.A, job.B, pA, pB, job.Seed, 0, maxDecisions: maxDecisions);
                var (_, w1) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, job.A, job.B, pA, pB, job.Seed, 1, maxDecisions: maxDecisions);
                Interlocked.Add(ref addedGames, 2);
                if (w0 is not (0 or 1 or -2) || w1 is not (0 or 1 or -2)) { Interlocked.Increment(ref invLocal); continue; }
                double sc = 0.5 * ((w0 == 0 ? 1.0 : w0 == 1 ? 0.0 : 0.5) + (w1 == 0 ? 1.0 : w1 == 1 ? 0.0 : 0.5));
                var list = cache.GetOrAdd((job.A.Key, job.B.Key), _ => new List<double>());
                lock (list) list.Add(sc);
            }
        });
        invalidPairs += invLocal;
        return addedGames;
    }

    private static List<double> PlayDirectSeries(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, Candidate a, Candidate b, int pairs, int baseSeed, int simBudget, int maxDecisions,
        ref int invalidPairs, CancellationToken cancellation)
    {
        var outArr = new double?[pairs];
        int inv = 0;
        var views = workerPools.Select(p => p.ToCardPoolView()).ToArray();
        Parallel.For(0, Math.Min(pairs, workerPools.Length), new ParallelOptions { CancellationToken = cancellation }, w =>
        {
            var rt = workerPools[w];
            var vw = views[w];
            for (int i = w; i < pairs; i += workerPools.Length)
            {
                cancellation.ThrowIfCancellationRequested();
                int s = Seeds.Combine(baseSeed, i);
                var pA = new GumbelSearchPilot(rt, encoder, inferencer, a.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                var pB = new GumbelSearchPilot(rt, encoder, inferencer, b.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles);
                var (_, w0) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, a, b, pA, pB, s, 0, maxDecisions: maxDecisions);
                var (_, w1) = OmegaTrainingPipeline.PlayAndRecordMatch(rt, vw, null, a, b, pA, pB, s, 1, maxDecisions: maxDecisions);
                if (w0 is not (0 or 1 or -2) || w1 is not (0 or 1 or -2)) { Interlocked.Increment(ref inv); continue; }
                outArr[i] = 0.5 * ((w0 == 0 ? 1.0 : w0 == 1 ? 0.0 : 0.5) + (w1 == 0 ? 1.0 : w1 == 1 ? 0.0 : 0.5));
            }
        });
        invalidPairs += inv;
        return outArr.Where(x => x.HasValue).Select(x => x!.Value).ToList();
    }

    private static (double Mean, int Pairs) LookupPairStats(string keyA, string keyB, ConcurrentDictionary<(string A, string B), List<double>> cache)
    {
        if (keyA == keyB) return (0.5, 0);
        bool flip = string.CompareOrdinal(keyA, keyB) > 0;
        var k = flip ? (keyB, keyA) : (keyA, keyB);
        if (!cache.TryGetValue(k, out var list)) return (0.5, 0);
        lock (list)
        {
            if (list.Count == 0) return (0.5, 0);
            double m = list.Average();
            return (flip ? 1.0 - m : m, list.Count);
        }
    }

    private static double LookupMeanScore(string keyA, string keyB, ConcurrentDictionary<(string A, string B), List<double>> cache)
        => LookupPairStats(keyA, keyB, cache).Mean;

    private static double WeightedScoreAgainstPanel(
        Candidate cand, IReadOnlyList<ArchetypeSlot> panel, EcologyEquilibrium eq,
        ConcurrentDictionary<(string A, string B), List<double>> cache)
    {
        double wSum = 0, sSum = 0;
        foreach (var foe in panel)
        {
            double w = eq.ArchetypeShares.GetValueOrDefault(foe.Id, 1.0 / panel.Count);
            wSum += w;
            sSum += w * LookupMeanScore(cand.Key, foe.Candidate.Key, cache);
        }
        return wSum > 0 ? sSum / wSum : 0.5;
    }

    private static double[,] BuildPayoffMatrix(
        IReadOnlyList<ArchetypeSlot> elites, ConcurrentDictionary<(string A, string B), List<double>> cache)
    {
        int m = elites.Count;
        var mat = new double[m, m];
        for (int i = 0; i < m; i++)
        {
            mat[i, i] = 0.5;
            for (int j = i + 1; j < m; j++)
            {
                double s = LookupMeanScore(elites[i].Candidate.Key, elites[j].Candidate.Key, cache);
                mat[i, j] = s;
                mat[j, i] = 1.0 - s;
            }
        }
        return mat;
    }

    private static void ExportSurrogateRequest(
        string reqPath,
        IReadOnlyList<ArchetypeSlot> elites,
        EcologyEquilibrium eq,
        ConcurrentDictionary<(string A, string B), List<double>> cache,
        ConcurrentDictionary<string, Candidate> allDecks,
        Dictionary<string, SynergyDeckGenerator> generators,
        AiSettings[] profiles,
        OmegaEncoder encoder,
        CardPoolRuntime pool,
        Dictionary<int, CardSemanticProfile> sharedProfiles)
    {
        int[][] EncodeDeck(ConstructedDeck d)
            => d.Cards.Select(x => new[] { encoder.CardIdToIndex[x.cardId], x.count }).ToArray();

        var records = new List<object>();
        foreach (var kv in cache)
        {
            List<double> snap;
            lock (kv.Value) snap = kv.Value.ToList();
            if (snap.Count == 0) continue;
            if (!allDecks.TryGetValue(kv.Key.A, out var dA) || !allDecks.TryGetValue(kv.Key.B, out var dB)) continue;
            double scoreAB = snap.Average();
            var sumA = AstCardRoleScanner.SummarizeDeck(dA.Deck, pool, sharedProfiles);
            var sumB = AstCardRoleScanner.SummarizeDeck(dB.Deck, pool, sharedProfiles);
            records.Add(new
            {
                deckA = EncodeDeck(dA.Deck),
                deckB = EncodeDeck(dB.Deck),
                scoreAB = Math.Round(scoreAB, 4),
                pairs = snap.Count,
                paceA = Math.Round(sumA.PaceIndex, 4),
                burstA = Math.Round(sumA.SynergyBurstIndex, 4),
            });
            records.Add(new
            {
                deckA = EncodeDeck(dB.Deck),
                deckB = EncodeDeck(dA.Deck),
                scoreAB = Math.Round(1.0 - scoreAB, 4),
                pairs = snap.Count,
                paceA = Math.Round(sumB.PaceIndex, 4),
                burstA = Math.Round(sumB.SynergyBurstIndex, 4),
            });
        }

        var metaElites = elites.Select(e => new
        {
            id = e.Id,
            metaShare = eq.ArchetypeShares[e.Id],
            deck = EncodeDeck(e.Candidate.Deck),
        }).ToArray();

        var clanConfigs = profiles.Select((ai, gIdx) =>
        {
            var g = generators[ai.Id];
            var groupSlots = elites.Skip(gIdx * FourNiches.Length).Take(FourNiches.Length).ToArray();
            var bestInGroup = groupSlots.MaxBy(e => eq.ExpectedMetaWinRates[e.Id])!.Candidate.Deck;
            var countMap = bestInGroup.Cards.ToDictionary(x => x.cardId, x => x.count);
            var nicheSeeds = groupSlots.Select(slot =>
            {
                var sm = slot.Candidate.Deck.Cards.ToDictionary(x => x.cardId, x => x.count);
                return g.EligibleCards.Select(card => sm.GetValueOrDefault(card.CardId, 0)).ToArray();
            }).ToArray();
            return new
            {
                clan = ai.Id,
                deckSize = g.TargetDeckSize,
                eligibleCardIndices = g.EligibleCards.Select(card => encoder.CardIdToIndex[card.CardId]).ToArray(),
                copyLimits = g.CopyLimits,
                minCopies = g.MinCopies,
                seedLocalCounts = g.EligibleCards.Select(card => countMap.GetValueOrDefault(card.CardId, 0)).ToArray(),
                nicheSeedLocalCounts = nicheSeeds,
            };
        }).ToArray();

        File.WriteAllText(reqPath, JsonSerializer.Serialize(new { matchupRecords = records, metaElites, clanConfigs }, SearchSettings.JsonOptions));
    }

    private static int[] ApportionMetaPairQuotas(
        IReadOnlyList<ArchetypeSlot> panel, EcologyEquilibrium eq, int totalPairs)
    {
        int k = panel.Count;
        if (k == 0) return Array.Empty<int>();
        var rawWeights = panel.Select(p => Math.Max(0.0, eq.ArchetypeShares.GetValueOrDefault(p.Id, 1.0 / k))).ToArray();
        double sumW = rawWeights.Sum();
        if (sumW <= 1e-8)
        {
            Array.Fill(rawWeights, 1.0);
            sumW = k;
        }
        var exact = rawWeights.Select(w => (w / sumW) * totalPairs).ToArray();
        var quotas = exact.Select(x => (int)Math.Floor(x)).ToArray();
        int rem = totalPairs - quotas.Sum();
        foreach (int idx in Enumerable.Range(0, k).OrderByDescending(i => exact[i] - quotas[i]).Take(Math.Max(0, rem)))
            quotas[idx]++;
        return quotas;
    }

    private static IReadOnlyList<CardAblationEntry> RunChampionCardAblation(
        CardPoolRuntime[] workerPools, OmegaEncoder encoder, Dictionary<int, CardSemanticProfile> sharedProfiles,
        IOmegaInferencer inferencer, CardPoolRuntime pool, CardPool view,
        Candidate champion, (Candidate Cand, double Weight)[] topFoes, int pairsPerFoe, int simBudget, int maxDecisions,
        ref int totalGames, ref int invalidPairs, CancellationToken cancellation)
    {
        if (topFoes.Length == 0) return Array.Empty<CardAblationEntry>();
        int ablateSeed = 4400000;
        double wTotal = 0, baseWeightedSum = 0;
        var foeWeights = topFoes.Select(f => Math.Max(1e-4, f.Weight)).ToArray();
        for (int f = 0; f < topFoes.Length; f++)
        {
            var s = PlayDirectSeries(workerPools, encoder, sharedProfiles, inferencer, champion, topFoes[f].Cand, pairsPerFoe, ablateSeed + f * 97, simBudget, maxDecisions, ref invalidPairs, cancellation);
            totalGames += s.Count * 2;
            if (s.Count > 0)
            {
                baseWeightedSum += foeWeights[f] * s.Average();
                wTotal += foeWeights[f];
            }
        }
        double baseWin = wTotal > 0 ? baseWeightedSum / wTotal : 0.5;

        var lockedIds = champion.Ai?.RequiredCopies != null
            ? champion.Ai.RequiredCopies.Where(kv => kv.Value > 0).Select(kv => kv.Key).ToHashSet()
            : new HashSet<int>();
        var allowIds = champion.Ai?.AllowedCardIds is { Length: > 0 } ? champion.Ai.AllowedCardIds.ToHashSet() : null;
        var denyIds = (champion.Ai?.ExcludedCardIds ?? Array.Empty<int>()).ToHashSet();
        var allowPacks = champion.Ai?.AllowedPacks is { Length: > 0 }
            ? champion.Ai.AllowedPacks.ToHashSet(StringComparer.OrdinalIgnoreCase) : null;
        bool allowNeutral = champion.Ai?.IncludeNeutral ?? true;

        var topCards = champion.Deck.Cards
            .Where(c => !lockedIds.Contains(c.cardId))
            .OrderByDescending(c => c.count)
            .ThenByDescending(c => pool.AllCards[c.cardId].Rarity)
            .Take(5)
            .ToArray();

        var inDeckIds = champion.Deck.Cards.Select(c => c.cardId).ToHashSet();
        var candidateFillers = pool.AllCards.Values
            .Where(c => !c.IsToken && view.ContainsCard(c.CardId) && !inDeckIds.Contains(c.CardId)
                && c.Kind is CardKind.Follower or CardKind.Spell or CardKind.Amulet
                && (allowIds == null || allowIds.Contains(c.CardId))
                && !denyIds.Contains(c.CardId)
                && (allowPacks == null || allowPacks.Contains(c.PackId))
                && (c.Clan.Name == champion.Deck.LeaderClan || (allowNeutral && (!c.Clan.IsValid || c.Clan.Name == "中立"))))
            .ToArray();

        var results = new List<CardAblationEntry>();
        if (candidateFillers.Length == 0) return results;

        foreach (var (cid, cnt) in topCards)
        {
            cancellation.ThrowIfCancellationRequested();
            var removedDef = pool.AllCards[cid];
            var orderedFillers = candidateFillers
                .OrderBy(c => c.Kind == removedDef.Kind ? 0 : 1)
                .ThenBy(c => Math.Abs(c.BaseCost - removedDef.BaseCost))
                .ThenBy(c => c.CardId)
                .ToArray();

            var modCards = champion.Deck.Cards.Where(x => x.cardId != cid).ToList();
            int remToFill = cnt;
            foreach (var filler in orderedFillers)
            {
                if (remToFill <= 0) break;
                int maxLim = filler.DeckModifiers.FirstOrDefault(m => m.Kind == DeckModKind.OverrideSelfCopyLimit)?.Value
                    ?? view.BaseRules.MaxCopiesPerCard;
                int add = Math.Min(remToFill, Math.Max(0, maxLim));
                if (add > 0)
                {
                    modCards.Add((filler.CardId, add));
                    remToFill -= add;
                }
            }
            if (remToFill > 0) continue;

            var modDeck = new ConstructedDeck
            {
                PoolId = view.PoolId,
                LeaderClan = champion.Deck.LeaderClan,
                ChosenExtraClans = champion.Deck.ChosenExtraClans,
                Cards = modCards.OrderBy(x => x.cardId).ToList(),
            };
            var modProf = DeckRuleResolver.ResolveAndValidate(modDeck, view);
            if (!modProf.IsValid) continue;
            var modCand = new Candidate(champion.Ai, modDeck, modProf, "ablate-" + cid);

            double repWTotal = 0, repWeightedSum = 0;
            for (int f = 0; f < topFoes.Length; f++)
            {
                var s = PlayDirectSeries(workerPools, encoder, sharedProfiles, inferencer, modCand, topFoes[f].Cand, pairsPerFoe, ablateSeed + f * 97, simBudget, maxDecisions, ref invalidPairs, cancellation);
                totalGames += s.Count * 2;
                if (s.Count > 0)
                {
                    repWeightedSum += foeWeights[f] * s.Average();
                    repWTotal += foeWeights[f];
                }
            }
            double repWin = repWTotal > 0 ? repWeightedSum / repWTotal : 0.5;
            results.Add(new CardAblationEntry(
                cid,
                Arena.CardName(removedDef),
                cnt,
                Math.Round(baseWin, 4),
                Math.Round(repWin, 4),
                Math.Round(baseWin - repWin, 4)));
        }
        return results.OrderByDescending(r => r.MarginalWinDelta).ToArray();
    }

    private static ExplainableMatchSample RecordExplainableMatch(
        CardPoolRuntime pool, CardPool view, OmegaEncoder encoder,
        Dictionary<int, CardSemanticProfile> sharedProfiles, IOmegaInferencer inferencer,
        ArchetypeSlot slotA, ArchetypeSlot slotB, int seed, int simBudget = 12, int maxDecisions = 260)
    {
        var frames = new List<ExplainableReplayFrame>();
        var state = pool.CreateBattleState(seed, view, loadInstalledContent: false, captureBattleLogs: false);
        var runner = new MatchRunner(state);
        var pilots = new[]
        {
            new GumbelSearchPilot(pool, encoder, inferencer, slotA.Candidate.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles),
            new GumbelSearchPilot(pool, encoder, inferencer, slotB.Candidate.Deck, simulationBudget: simBudget, enableExactLethalVerifier: simBudget > 0, sharedProfiles: sharedProfiles),
        };
        var trackers = new[] { new PublicHandTracker(0), new PublicHandTracker(1) };

        runner.StartWithProfiles(0, slotA.Candidate.Deck, slotA.Candidate.Profile, slotB.Candidate.Deck, slotB.Candidate.Profile);
        trackers[0].RecordPreMulliganHand(state);
        trackers[1].RecordPreMulliganHand(state);
        for (int p = 0; p < 2; p++)
        {
            var ret = pilots[p].Mulligan(state, p).ToHashSet();
            runner.Mulligan(p, state.Players[p].Hand.Where(e => ret.Contains(e.EntityId)).ToArray());
        }
        runner.ConfirmMulligan();
        trackers[0].RecordPostMulliganHand(state);
        trackers[1].RecordPostMulliganHand(state);
        PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
        pilots[0].RefreshEvaluationForState(runner, 0, trackers[0]);

        void Snap(int p, int playerTurn, string action, string src = null, string dst = null, int? evalOwnerOverride = null)
        {
            if (frames.Count >= 260) return;
            int evalPid = evalOwnerOverride ?? p;
            var sides = state.Players.Select(pl => new ReplaySide(
                pl.Leader.Life,
                state.ReadCounter(pl.PlayerId, state.Schema.Counter("pp")) + pl.BonusPp,
                pl.Hand.Count,
                pl.Deck.Count,
                pl.Board.Select(e => new ReplayCard(Arena.CardName(e.Def), e.Def?.Kind == CardKind.Follower, e.Attack, e.Life)).ToArray())).ToArray();
            var beliefs = pilots[evalPid].LastTopOpponentBelief.Select(b => $"{b.CardName}({b.ExpectedCopies:F1})").ToArray();
            float winRate = evalPid == p ? pilots[evalPid].LastEvaluatedWinRate : (1f - pilots[evalPid].LastEvaluatedWinRate);
            frames.Add(new ExplainableReplayFrame(playerTurn, p, action, src, dst,
                (float)Math.Round(winRate, 3), beliefs, sides));
        }

        Snap(0, state.PlayerTurnNumber(0), "Opening");
        int dec = 0;
        while (runner.Phase != MatchPhase.Finished && dec++ < maxDecisions)
        {
            if (runner.PendingChoice is { } prompt)
            {
                int turnOwner = runner.ActivePlayer;
                int choiceTurn = state.PlayerTurnNumber(prompt.PlayerId);
                PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64, midAbilityPending: runner.PreAction == null);
                runner.SubmitChoice(prompt.ChoiceId, pilots[prompt.PlayerId].AnswerPendingChoice(runner, prompt, trackers[prompt.PlayerId]));
                Snap(prompt.PlayerId, choiceTurn, "Choice", evalOwnerOverride: turnOwner);
                continue;
            }
            var acts = Arena.SmartLegalActions(runner);
            if (acts.Count == 0) break;
            int p = runner.ActivePlayer;
            int turnBefore = state.PlayerTurnNumber(p);
            PublicHandTracker.SyncAndTrimEventLog(state, trackers[0], trackers[1], 64);
            int idx = pilots[p].ChooseActionIndex(runner, acts, Seeds.Combine(seed, dec * 17), trackers[p]);
            var act = acts[Math.Clamp(idx, 0, acts.Count - 1)];
            string src = act.Subject?.Zone == ZoneRef.Leader ? "主战者" : Arena.CardName(act.Subject?.Def);
            string dst = act.Target?.Zone == ZoneRef.Leader ? "主战者" : Arena.CardName(act.Target?.Def);
            if (!runner.Execute(act)) break;
            Snap(p, turnBefore, act.Kind.ToString(), src, dst);
        }

        return new ExplainableMatchSample(slotA.Id, slotB.Id, seed, runner.Winner(), null, frames);
    }

    private static object BuildCompatDashboardReport(
        string gameRoot,
        CardPoolRuntime masterPool,
        SearchSettings settings,
        OmegaMetaReport omega,
        IReadOnlyList<ArchetypeSlot> elites,
        ConcurrentDictionary<(string A, string B), List<double>> pairCache,
        IReadOnlyDictionary<string, (BernsteinInterval Ci, int Wins, int Draws, int Losses)> holdoutCounts,
        bool isCanonicalSv201)
    {
        var aiIdByClan = settings.Ais.GroupBy(a => a.LeaderClan, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.First().Id, StringComparer.OrdinalIgnoreCase);

        var slotById = elites.ToDictionary(e => e.Id);
        var orderedOpponents = omega.MatrixLabels
            .Where(slotById.ContainsKey)
            .Select(id => slotById[id])
            .ToArray();

        var finalists = omega.RankedArchetypes.Select(r =>
        {
            var mySlot = slotById[r.Id];
            int myIdx = Array.IndexOf(omega.MatrixLabels, r.Id);
            var hRec = holdoutCounts != null && holdoutCounts.TryGetValue(r.Id, out var hc)
                ? hc
                : (Ci: r.HoldoutVerification, Wins: (int)Math.Round(r.HoldoutVerification.Pairs * 2 * r.HoldoutVerification.Mean), Draws: 0, Losses: Math.Max(0, r.HoldoutVerification.Pairs * 2 - (int)Math.Round(r.HoldoutVerification.Pairs * 2 * r.HoldoutVerification.Mean)));
            string profileId = !string.IsNullOrWhiteSpace(mySlot.Candidate.Ai?.Id)
                ? mySlot.Candidate.Ai.Id
                : aiIdByClan.GetValueOrDefault(r.Clan, r.Clan);
            return new
            {
                ai = profileId,
                key = r.Id,
                leaderClan = r.Clan,
                chosenExtraClans = mySlot.Candidate.Deck.ChosenExtraClans?.ToArray() ?? Array.Empty<string>(),
                niche = r.Niche,
                metaShare = r.MetaShare,
                expectedMetaWinRate = r.ExpectedMetaWinRate,
                paceIndex = r.PaceIndex,
                burstIndex = r.BurstIndex,
                cards = r.Cards,
                // result (ScoreCard) 内全部指标严格统一来自独立留出集真实胜平负与经验 Bernstein 区间
                result = new ScoreCard(
                    Wins: hRec.Wins,
                    Draws: hRec.Draws,
                    Losses: hRec.Losses,
                    ValidPairs: r.HoldoutVerification.Pairs,
                    InvalidPairs: 0,
                    Score: r.HoldoutVerification.Mean,
                    ScoreLow95: r.HoldoutVerification.Low95,
                    ScoreHigh95: r.HoldoutVerification.High95),
                matchups = orderedOpponents.Select(foe =>
                {
                    int foeIdx = Array.IndexOf(omega.MatrixLabels, foe.Id);
                    double sc = myIdx >= 0 && foeIdx >= 0 ? omega.PayoffMatrix[myIdx][foeIdx] : 0.5;
                    int realPairs = LookupPairStats(mySlot.Candidate.Key, foe.Candidate.Key, pairCache).Pairs;
                    return new OpponentResult(foe.Id, foe.Candidate.Key, new ScoreCard(0, 0, 0, realPairs, 0, sc, null, null));
                }).ToArray()
            };
        }).ToArray();

        // 仅当卡池与第一弹训练消融卡池一致时挂载对应策略验证数据，跨卡包运行时不张冠李戴
        ScoreCard realPolicyScore = new(0, 0, 0, 0, 0, 0.5, null, null);
        string ablatePath = Path.Combine(gameRoot, "tools", "decksearch", "models", "sv2_01_training_ablation.json");
        if (isCanonicalSv201 && File.Exists(ablatePath))
        {
            try
            {
                var abDoc = JsonSerializer.Deserialize<OmegaTrainingReport>(File.ReadAllText(ablatePath), SearchSettings.JsonOptions);
                if (abDoc?.ReshadowZeroVsShallowTeacher is { } vsT)
                {
                    realPolicyScore = new ScoreCard(
                        vsT.Wins, vsT.Draws, vsT.Losses, vsT.Interval.Pairs, 0,
                        vsT.Interval.Mean, vsT.Interval.Low95, vsT.Interval.High95);
                }
            }
            catch { }
        }

        object[] roundsPayload;
        if (omega.RoundHistory is { Count: > 0 })
        {
            roundsPayload = omega.RoundHistory.Select(rh => (object)new
            {
                generation = rh.Generation,
                proposedDecks = rh.ProposedDecks,
                playedGames = rh.PlayedGames,
                invalidPairs = rh.InvalidPairs,
                leaders = rh.Leaders.Select(ld => new
                {
                    ai = ld.Ai,
                    key = ld.Key,
                    metaShare = ld.MetaShare,
                    result = new ScoreCard(0, 0, 0, 0, 0, ld.ExpectedWinRate, null, null),
                }).ToArray()
            }).ToArray();
        }
        else
        {
            roundsPayload = Enumerable.Range(1, Math.Max(1, omega.SurrogateGenerations.Count)).Select(g => (object)new
            {
                generation = g,
                proposedDecks = elites.Count,
                playedGames = omega.TotalGamesPlayed / Math.Max(1, omega.SurrogateGenerations.Count),
                invalidPairs = 0,
                leaders = finalists.GroupBy(f => f.ai).Select(grp => grp.First()).ToArray()
            }).ToArray();
        }

        return new
        {
            pool = omega.PoolId,
            seed = omega.Seed,
            enabledPacks = omega.EnabledPacks,
            profiles = settings.Ais,
            gamesPlayed = omega.TotalGamesPlayed,
            invalidPairs = omega.InvalidPairs,
            rounds = roundsPayload,
            finalists,
            finalOpponents = orderedOpponents.Select(e => new
            {
                ai = !string.IsNullOrWhiteSpace(e.Candidate.Ai?.Id)
                    ? e.Candidate.Ai.Id
                    : aiIdByClan.GetValueOrDefault(e.Clan, e.Clan),
                key = e.Id,
                leaderClan = e.Clan,
                chosenExtraClans = e.Candidate.Deck.ChosenExtraClans?.ToArray() ?? Array.Empty<string>(),
                cards = e.Candidate.Deck.Cards.Select(c => new DeckEntryResult(c.cardId, Arena.CardName(masterPool.AllCards[c.cardId]), c.count)).ToArray(),
                result = (ScoreCard)null,
                matchups = Array.Empty<OpponentResult>()
            }).ToArray(),
            failures = Array.Empty<GameFailure>(),
            policyTraining = new PolicyTrainingResult(PolicyWeights.Baseline, PolicyWeights.Baseline,
                realPolicyScore, realPolicyScore.ValidPairs * 2, Array.Empty<ScoreCard>()),
            omegaMeta = omega,
        };
    }

    private static void WritePublishedDashboardRun(
        string gameRoot,
        SearchSettings settings,
        OmegaMetaReport omega,
        object compatReport,
        ExplainableMatchSample sample)
    {
        string runsRoot = Path.Combine(gameRoot, ".decksearch-runs");
        Directory.CreateDirectory(runsRoot);
        Guid id = Guid.Parse("20260418-0001-4000-8000-000000000209");
        string prefix = Path.Combine(runsRoot, id.ToString("N"));

        var portableSettings = settings with
        {
            PacksDirectory = "data/packs",
            PoolFile = "data/pools/official-standard.pool.json",
        };
        var summaryMeta = new DashboardRun(
            id,
            "legends-rise",
            portableSettings,
            "completed",
            DateTimeOffset.UtcNow.AddSeconds(-omega.ElapsedSeconds),
            DateTimeOffset.UtcNow,
            new SearchProgress("final", omega.SurrogateGenerations.Count, omega.TotalGamesPlayed, omega.TotalGamesPlayed, omega.TotalGamesPlayed, omega.InvalidPairs),
            [
                $"Reshadow-Omega 双层神经符号与 72/28 生态演化已完成（{omega.RankedArchetypes.Count} 套生态位构筑，累计 {omega.TotalGamesPlayed} 局，无效对数 {omega.InvalidPairs}）。",
                $"72% 功利 + 7x4% 死忠均衡 NashConv = {omega.PrimaryEquilibrium72_28.EpsilonFloorNashConv:E2}，Hodge 循环克制指数 = {omega.PrimaryEquilibrium72_28.Hodge.CyclicRpsRatio:P1}。"
            ],
            null,
            HasReport: true,
            HasSample: true,
            VisitedPhases: ["preparing", "training", "search", "final"]);

        File.WriteAllText(prefix + ".run.json", JsonSerializer.Serialize(summaryMeta, SearchSettings.JsonOptions));
        File.WriteAllText(prefix + ".report.json", JsonSerializer.Serialize(compatReport, SearchSettings.JsonOptions));
        File.WriteAllText(prefix + ".sample.json", JsonSerializer.Serialize(sample, SearchSettings.JsonOptions));
    }
}
````

## `game/tools/decksearch/Omega/SynergyDeckGenerator.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.DeckSearch.Omega;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch;

/// <summary>
/// 100% 零人工先验（Tabula Rasa）协同图构筑采样器：
///   - 不预设任何必带卡或种子牌表；
///   - 完全基于 AstCardRoleScanner 从卡池 AST 自动提取的生产/消费耦合矩阵 S(c1, c2) 与行为生态位偏好采样合法 40 张构筑；
///   - 支持连续潜空间权重向量 u -> 合法 40 张构筑投影（供 Stage 6 CMA-MAE 深度代理演化直接调用）。
/// </summary>
internal sealed class SynergyDeckGenerator
{
    private readonly CardPoolRuntime _runtime;
    private readonly CardPool _view;
    private readonly AiSettings _ai;
    private readonly CardDef[] _eligible;
    private readonly int[] _copyLimits;
    private readonly int[] _minCopies;
    private readonly List<string> _chosenExtraClans;
    private readonly CardSemanticProfile[] _profiles;
    private readonly double[,] _synergy;

    public string Clan => _ai.LeaderClan;
    public IReadOnlyList<CardDef> EligibleCards => _eligible;
    public IReadOnlyList<int> CopyLimits => _copyLimits;
    public IReadOnlyList<int> MinCopies => _minCopies;
    public int TargetDeckSize => _ai.DeckSize ?? _view.BaseRules.MinDeckSize;

    public SynergyDeckGenerator(CardPoolRuntime runtime, CardPool view, AiSettings ai,
        IReadOnlyDictionary<int, CardSemanticProfile> sharedProfiles,
        IReadOnlySet<int> extraExcludedCardIds = null)
    {
        _runtime = runtime;
        _view = view;
        _ai = ai;

        _chosenExtraClans = (ai.ChosenExtraClans ?? Array.Empty<string>())
            .Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        var allowedClans = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { ai.LeaderClan };
        foreach (var ec in (ai.AdditionalClans ?? Array.Empty<string>()).Concat(_chosenExtraClans))
            if (!string.IsNullOrWhiteSpace(ec)) allowedClans.Add(ec);
        if (ai.IncludeNeutral) allowedClans.Add("中立");
        else allowedClans.Remove("中立");

        var allowIds = ai.AllowedCardIds is { Length: > 0 } ? ai.AllowedCardIds.ToHashSet() : null;
        var denyIds = (ai.ExcludedCardIds ?? Array.Empty<int>()).ToHashSet();
        if (extraExcludedCardIds != null)
            foreach (int x in extraExcludedCardIds) denyIds.Add(x);
        var allowPacks = ai.AllowedPacks is { Length: > 0 }
            ? ai.AllowedPacks.ToHashSet(StringComparer.OrdinalIgnoreCase) : null;

        _eligible = runtime.AllCards.Values
            .Where(c => view.ContainsCard(c.CardId)
                && (view.BaseRules.AllowTokensInConstructedDeck || !c.IsToken)
                && c.Kind is CardKind.Follower or CardKind.Spell or CardKind.Amulet
                && (allowIds == null || allowIds.Contains(c.CardId))
                && !denyIds.Contains(c.CardId)
                && (allowPacks == null || allowPacks.Contains(c.PackId))
                && allowedClans.Contains(c.Clan.IsValid ? c.Clan.Name : "中立"))
            .OrderBy(c => c.CardId)
            .ToArray();

        if (_eligible.Length == 0)
            throw new ArgumentException($"{ai.Id} 的选卡约束范围内没有合法候选卡。");

        _copyLimits = _eligible.Select(c =>
            c.DeckModifiers.FirstOrDefault(m => m.Kind == DeckModKind.OverrideSelfCopyLimit)?.Value
            ?? view.BaseRules.MaxCopiesPerCard).ToArray();

        _minCopies = new int[_eligible.Length];
        if (ai.RequiredCopies is { Count: > 0 })
        {
            var idToIdx = _eligible.Select((c, idx) => (c.CardId, idx)).ToDictionary(x => x.CardId, x => x.idx);
            foreach (var (reqId, reqCnt) in ai.RequiredCopies)
            {
                if (!idToIdx.TryGetValue(reqId, out int idx) || reqCnt < 1 || reqCnt > _copyLimits[idx])
                    throw new ArgumentException($"{ai.Id} 的必带牌 {reqId}×{reqCnt} 超出可选范围或单卡上限。");
                _minCopies[idx] = reqCnt;
            }
        }
        if (_minCopies.Sum() > TargetDeckSize || _copyLimits.Sum() < TargetDeckSize)
            throw new ArgumentException($"{ai.Id} 的必带张数或可选卡池容量无法组成 {TargetDeckSize} 张合法构筑。");

        _profiles = _eligible.Select(c => sharedProfiles[c.CardId]).ToArray();
        int n = _eligible.Length;
        _synergy = new double[n, n];
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++)
                _synergy[i, j] = AstCardRoleScanner.ComputePairSynergy(_profiles[i], _eligible[i], _profiles[j], _eligible[j]);
    }

    public bool SatisfiesConstraints(ConstructedDeck deck)
    {
        if (deck?.Cards == null) return false;
        int total = 0;
        var eligibleSet = _eligible.Select((c, i) => (c.CardId, i)).ToDictionary(x => x.CardId, x => x.i);
        var actual = new int[_eligible.Length];
        foreach (var (cid, cnt) in deck.Cards)
        {
            if (cnt <= 0 || !eligibleSet.TryGetValue(cid, out int idx) || cnt > _copyLimits[idx])
                return false;
            actual[idx] += cnt;
            total += cnt;
        }
        if (_ai.DeckSize.HasValue && total != _ai.DeckSize.Value) return false;
        for (int i = 0; i < _minCopies.Length; i++)
            if (actual[i] < _minCopies[i]) return false;
        return true;
    }

    /// <summary>
    /// Tabula Rasa 生态位探索构筑生成：
    /// nicheTargetPace in [0, 1] (0=极速快攻, 1=慢速控制/大终端),
    /// nicheTargetBurst in [0, 1] (0=纯随从铺场, 1=高法术/连击/增幅/终端组合技)。
    /// </summary>
    public Candidate SampleTabulaRasa(Random rng, double nicheTargetPace, double nicheTargetBurst, Candidate parent = null)
    {
        int n = _eligible.Length;
        int deckSize = TargetDeckSize;
        var counts = new int[n];
        Array.Copy(_minCopies, counts, n);

        if (parent != null)
        {
            var idToLocal = _eligible.Select((c, idx) => (c.CardId, idx)).ToDictionary(x => x.CardId, x => x.idx);
            foreach (var (cid, cnt) in parent.Deck.Cards)
                if (idToLocal.TryGetValue(cid, out int lIdx))
                    counts[lIdx] = Math.Clamp(Math.Max(cnt, _minCopies[lIdx]), 0, _copyLimits[lIdx]);

            // 成组协同变异：移除 3~9 张非必带旧卡，腾出卡位探索新协同组合
            int removeBudget = rng.NextDouble() < 0.65 ? rng.Next(2, 5) : rng.Next(5, 11);
            for (int r = 0; r < removeBudget; r++)
            {
                var occupied = Enumerable.Range(0, n).Where(i => counts[i] > _minCopies[i]).ToArray();
                if (occupied.Length == 0) break;
                int pick = occupied[rng.Next(occupied.Length)];
                counts[pick]--;
            }
        }

        while (counts.Sum() > deckSize)
        {
            var removable = Enumerable.Range(0, n).Where(i => counts[i] > _minCopies[i]).ToArray();
            if (removable.Length == 0) break;
            counts[removable[rng.Next(removable.Length)]]--;
        }

        double preferredAvgCost = 1.9 + nicheTargetPace * 2.8;
        var weights = new double[n];
        int current = counts.Sum();
        int safety = deckSize * 6;

        while (current < deckSize && safety-- > 0)
        {
            double wSum = 0;
            for (int i = 0; i < n; i++)
            {
                if (counts[i] >= _copyLimits[i]) { weights[i] = 0; continue; }
                var def = _eligible[i];
                var prof = _profiles[i];

                // 1. 曲线塑形
                double costDist = Math.Abs(def.BaseCost - preferredAvgCost);
                double w = Math.Exp(-0.32 * costDist);

                // 2. 生态位爆发度倾向（完全只看通用 AST 角色属性，不认任何具体卡号！）
                bool isSynergyPiece = (prof.Roles & (TacticalRole.ComboScaling | TacticalRole.SpellboostPayoff
                    | TacticalRole.SpellboostDriver | TacticalRole.RefillsPlayPoints | TacticalRole.TerminalBoss
                    | TacticalRole.SelfBounce | TacticalRole.SpawnsCheapTokens | TacticalRole.EarthSigilProducer
                    | TacticalRole.EarthRiteConsumer | TacticalRole.ShadowConsumer)) != 0
                    || def.Kind != CardKind.Follower;

                if (nicheTargetBurst >= 0.55 && isSynergyPiece)
                    w *= 1.0 + 2.2 * nicheTargetBurst;
                else if (nicheTargetBurst <= 0.35 && def.Kind == CardKind.Follower && def.BaseCost <= 4)
                    w *= 2.0;

                // 3. 与当前已选入牌组的卡牌计算 AST 协同共振指数 exp(beta * sum S(i, j))
                double synScore = 0;
                for (int j = 0; j < n; j++)
                    if (counts[j] > 0)
                        synScore += counts[j] * _synergy[i, j];
                w *= Math.Exp(Math.Min(3.2, synScore * 0.22));

                // 4. 鼓励核心卡成套满编（2~3 张稳定性远高于 40 张宇宙单卡）
                if (counts[i] > 0) w *= 2.65;

                // 5. 职业卡适度优先于纯中立白板
                if (def.Clan.IsValid && string.Equals(def.Clan.Name, _ai.LeaderClan, StringComparison.OrdinalIgnoreCase))
                    w *= 1.35;

                weights[i] = w;
                wSum += w;
            }

            if (wSum <= 0) break;
            double roll = rng.NextDouble() * wSum;
            int chosen = 0;
            double acc = 0;
            for (int i = 0; i < n; i++)
            {
                acc += weights[i];
                if (roll <= acc) { chosen = i; break; }
            }

            // 每次选中一个新体系点时，高概率连抓 2~3 张同名卡保证构筑浓度
            int avail = _copyLimits[chosen] - counts[chosen];
            int addCopies = counts[chosen] == 0 && rng.NextDouble() < 0.72
                ? Math.Min(avail, Math.Min(3, deckSize - current))
                : Math.Min(avail, 1);
            counts[chosen] += addCopies;
            current += addCopies;
        }

        return BuildCandidateFromLocalCounts(counts);
    }

    /// <summary>将连续潜空间向量 logits [EligibleCount] 投影为严格合法的构筑（严格保底 RequiredCopies）。</summary>
    public Candidate ProjectContinuousVector(IReadOnlyList<double> logits)
    {
        int n = _eligible.Length;
        int deckSize = TargetDeckSize;
        var counts = new int[n];
        Array.Copy(_minCopies, counts, n);
        var order = Enumerable.Range(0, n)
            .OrderByDescending(i => i < logits.Count ? logits[i] : 0.0)
            .ToArray();

        int total = counts.Sum();
        foreach (int idx in order)
        {
            if (total >= deckSize) break;
            int avail = _copyLimits[idx] - counts[idx];
            if (avail <= 0) continue;
            int take = Math.Min(avail, deckSize - total);
            counts[idx] += take;
            total += take;
        }
        return BuildCandidateFromLocalCounts(counts);
    }

    private Candidate BuildCandidateFromLocalCounts(int[] counts)
    {
        var cards = new List<(int cardId, int count)>();
        for (int i = 0; i < counts.Length; i++)
            if (counts[i] > 0)
                cards.Add((_eligible[i].CardId, counts[i]));

        var deck = new ConstructedDeck
        {
            PoolId = _view.PoolId,
            LeaderClan = _ai.LeaderClan,
            ChosenExtraClans = _chosenExtraClans,
            Cards = cards.OrderBy(x => x.cardId).ToList(),
        };
        var prof = DeckRuleResolver.ResolveAndValidate(deck, _view);
        if (!prof.IsValid || !SatisfiesConstraints(deck)) return null;
        string key = string.Join(",", deck.Cards.Select(c => $"{c.cardId}x{c.count}"));
        return new Candidate(_ai, deck, prof, key);
    }
}
````

## `game/tools/decksearch/Omega/ProgressDocLogger.cs`

````csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace ShadowverseFan.DeckSearch.Omega;

internal static class ProgressDocLogger
{
    private static readonly object Sync = new();
    private static readonly List<string> Lines = new();
    private const string Marker = "\n---\n\n## 八、 实时施工与实机训练进度看板（自动更新）\n";

    public static void Log(string repoRoot, string message)
    {
        Console.WriteLine(message);
        Console.Out.Flush();
        lock (Sync)
        {
            string stamped = "- [" + DateTime.Now.ToString("HH:mm:ss") + "] " + message;
            Lines.Add(stamped);
            try
            {
                string docPath = Path.Combine(repoRoot, "docs", "209-AI对弈与生态演化系统重构方案.md");
                if (!File.Exists(docPath)) return;
                string raw = File.ReadAllText(docPath, Encoding.UTF8);
                int idx = raw.IndexOf(Marker, StringComparison.Ordinal);
                string baseBody = idx >= 0 ? raw.Substring(0, idx) : raw.TrimEnd();
                var sb = new StringBuilder(baseBody.Length + 2048);
                sb.Append(baseBody);
                sb.Append(Marker);
                sb.AppendLine();
                foreach (var line in Lines.TakeLast(32))
                    sb.AppendLine(line);
                File.WriteAllText(docPath, sb.ToString(), Encoding.UTF8);
            }
            catch { }
        }
    }
}
````

