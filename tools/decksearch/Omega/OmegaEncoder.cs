using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Lang;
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
    ExportedAstToken[] Tokens,
    string OrderedRules,
    string RuleDescription);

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
    public const int MaxEntityTokens = 64;
    /// <summary>
    /// 实体特征维度。槽 0..27 是原契约（24..27 为暗牌槽位专用，feats[0,24] 兼作阶段标志）；
    /// 槽 28/29 是第十轮新增的信仰/纹章面板特征，**必须追加在 28 之后** ——
    /// 挪动 24..27 会让暗牌槽位与阶段判定静默错位。
    /// 与 omega_core.py 的 FEAT_DIM 严格对应，改一处必须同步改另一处。
    /// </summary>
    public const int LegacyEntityFeatureDim = 40;
    public const int EntityFeatureDim = 56;
    public const int CemeteryFeatureStart = 52;
    public const int Sv2RuleFeatureStart = 53;
    public const int EarlyExtraPpFeature = Sv2RuleFeatureStart;
    public const int LateExtraPpFeature = Sv2RuleFeatureStart + 1;
    public const int AvailableExtraPpFeature = Sv2RuleFeatureStart + 2;
    public const int CannotAttackNextTurnFeature = Sv2RuleFeatureStart;
    public const int DamageCapFeature = Sv2RuleFeatureStart + 1;
    public const int ExplicitDestinationFeature = 19;
    /// <summary>暗牌槽位特征区的起始下标（与 omega_core.py 的 SLOT_FEAT_START 对应）。</summary>
    public const int SlotFeatStart = 24;
    /// <summary>信仰/纹章面板当前值（信仰值、纹章层数/倒计时）。</summary>
    public const int FeatCrestPanelValue = 28;
    /// <summary>信仰/纹章区分位：1 = 信仰，0 = 纹章（仅对纹章区实体有意义）。</summary>
    public const int FeatCrestIsFaith = 29;
    public const int MaxActions = 64;
    /// <summary>
    /// V2 动作特征维度：0..7 保留既有核心动作特征，8..19 为引擎预计算的确定性后果特征
    /// （动作后剩余 PP、可继续出牌数、交换击杀/存活、破守护/破膜、明牌斩杀、回合末反杀风险、场面身材净值、手牌差、进化/连击推进、全量槽位归一化位置）。
    /// 与 omega_core.py 的 ACT_FEAT_DIM 严格同步。
    /// </summary>
    public const int LegacyActionFeatureDim = 20;
    public const int ActionFeatureDim = 28;
    public const int MaterialMaskStart = 24;

    public const byte KindSelectTarget = 8;
    public const byte KindSelectModeOrCard = 9;
    public const byte KindMulliganKeep = 10;
    public const byte KindMulliganToss = 11;
    public const byte KindStopChoice = 12;

    /// <summary>V5 默认关闭换牌人工启发式分数（仅当 OMEGA_DISABLE_MULLIGAN_HEURISTIC=0 时启用）。</summary>
    public static bool DisableMulliganHeuristics =
        !string.Equals(Environment.GetEnvironmentVariable("OMEGA_DISABLE_MULLIGAN_HEURISTIC"), "0", StringComparison.Ordinal);

    public static readonly string[] CanonicalClans =
        ["中立", "精灵", "皇家护卫", "巫师", "龙族", "梦魇", "主教", "超越者"];

    private sealed class SchemaIds(GameSchema schema)
    {
        public readonly SymbolId<KeywordTag> AmbushKeyword = schema.Keyword("ambush");
        public readonly SymbolId<KeywordTag> BaneKeyword = schema.Keyword("bane");
        public readonly SymbolId<KeywordTag> BarrierKeyword = schema.Keyword("barrier");
        public readonly SymbolId<KeywordTag> CannotAttackKeyword = schema.Keyword("cannot_attack");
        public readonly SymbolId<KeywordTag> CannotAttackNextTurnKeyword = schema.Keyword("cannot_attack_next_turn");
        public readonly SymbolId<KeywordTag> CannotBeDestroyedKeyword = schema.Keyword("cannot_be_destroyed");
        public readonly SymbolId<KeywordTag> CombatDamageByLifeKeyword = schema.Keyword("combat_damage_by_life");
        public readonly SymbolId<KeywordTag> DamageCapKeyword = schema.Keyword("damage_cap");
        public readonly SymbolId<KeywordTag> DrainKeyword = schema.Keyword("drain");
        public readonly SymbolId<KeywordTag> FreeEvolveKeyword = schema.Keyword("free_evolve");
        public readonly SymbolId<KeywordTag> FreeSuperEvolveKeyword = schema.Keyword("free_super_evolve");
        public readonly SymbolId<KeywordTag> ImmuneCombatDamageKeyword = schema.Keyword("immune_combat_damage");
        public readonly SymbolId<KeywordTag> ImmuneDamageKeyword = schema.Keyword("immune_damage");
        public readonly SymbolId<KeywordTag> IntimidateKeyword = schema.Keyword("intimidate");
        public readonly SymbolId<KeywordTag> MaxAttacksPerTurnKeyword = schema.Keyword("max_attacks_per_turn");
        public readonly SymbolId<KeywordTag> RushKeyword = schema.Keyword("rush");
        public readonly SymbolId<KeywordTag> SilencedKeyword = schema.Keyword("silenced");
        public readonly SymbolId<KeywordTag> StormKeyword = schema.Keyword("storm");
        public readonly SymbolId<KeywordTag> UntargetableKeyword = schema.Keyword("untargetable");
        public readonly SymbolId<KeywordTag> WardKeyword = schema.Keyword("ward");
        public readonly SymbolId<CounterTag> BounceCountCounter = schema.Counter("bounce_count");
        public readonly SymbolId<CounterTag> BurialRiteCounter = schema.Counter("burial_rite");
        public readonly SymbolId<CounterTag> CardsDiscardedByAbilityCounter = schema.Counter("cards_discarded_by_ability");
        public readonly SymbolId<CounterTag> ComboCounter = schema.Counter("combo");
        public readonly SymbolId<CounterTag> CountdownCounter = schema.Counter("countdown");
        public readonly SymbolId<CounterTag> EarthRiteCountCounter = schema.Counter("earth_rite_count");
        public readonly SymbolId<CounterTag> EarthSigilCounter = schema.Counter("earth_sigil");
        public readonly SymbolId<CounterTag> EpCounter = schema.Counter("ep");
        public readonly SymbolId<CounterTag> EvolutionsThisTurnCounter = schema.Counter("evolutions_this_turn");
        public readonly SymbolId<CounterTag> EvolveCountCounter = schema.Counter("evolve_count");
        public readonly SymbolId<CounterTag> FaithCounter = schema.Counter("faith");
        public readonly SymbolId<CounterTag> FuseCountCounter = schema.Counter("fuse_count");
        public readonly SymbolId<CounterTag> LeaderDamagedThisTurnCounter = schema.Counter("leader_damaged_this_turn");
        public readonly SymbolId<CounterTag> LeaderHealedThisTurnCounter = schema.Counter("leader_healed_this_turn");
        public readonly SymbolId<CounterTag> MaxPpCounter = schema.Counter("max_pp");
        public readonly SymbolId<CounterTag> NecromancyTotalCounter = schema.Counter("necromancy_total");
        public readonly SymbolId<CounterTag> PpCounter = schema.Counter("pp");
        public readonly SymbolId<CounterTag> RallyCounter = schema.Counter("rally");
        public readonly SymbolId<CounterTag> SepCounter = schema.Counter("sep");
        public readonly SymbolId<CounterTag> ShadowCounter = schema.Counter("shadow");
        public readonly SymbolId<CounterTag> SpellboostCounter = schema.Counter("spellboost");
        public readonly SymbolId<CounterTag> SpentPpThisMatchCounter = schema.Counter("spent_pp_this_match");
        public readonly SymbolId<CounterTag> WrathCounter = schema.Counter("wrath");
        public readonly SymbolId<CounterTag> XCounter = schema.Counter("x");
    }

    private readonly CardPoolRuntime _pool;
    private readonly SchemaIds _schemaIds;
    private readonly System.Runtime.CompilerServices.ConditionalWeakTable<GameSchema, SchemaIds> _otherSchemas = new();

    private SchemaIds Symbols(GameSchema schema)
        => ReferenceEquals(_pool.Schema, schema) ? _schemaIds : _otherSchemas.GetValue(schema, static key => new SchemaIds(key));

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
        _schemaIds = new SchemaIds(pool.Schema);
        _vocab["PAD"] = 0;
        _vocab["UNK"] = 1;

        var seedVocab = baseTokenVocab ?? TryLoadCanonicalBaseVocab();
        if (seedVocab != null)
        {
            foreach (var kv in seedVocab.OrderBy(x => x.Value))
                if (!_vocab.ContainsKey(kv.Key))
                    _vocab[kv.Key] = kv.Value;
        }

        // 新 Token 的 ID 必须严格大于所有已存在 ID。
        // 旧实现用 _vocab.Count 分配，这在种子词表编号连续时恰好成立；
        // 一旦种子词表存在任何空洞（max(Values) >= Count），新 Token 就会
        // 直接占用已有 ID 的嵌入槽位，把两个不同 Token 悄悄映射成同一个向量。
        int nextTid = _vocab.Count == 0 ? 0 : _vocab.Values.Max() + 1;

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
                    tid = nextTid++;
                    _vocab[tk.TokenKind] = tid;
                }
                expTokens[t] = new ExportedAstToken(tid, tk.Depth, tk.ParentIndex, tk.NumericValue);
            }

            string clanName = c.Clan.IsValid ? (c.Clan.Name ?? "中立") : "中立";
            int clanIdx = Math.Max(0, Array.FindIndex(CanonicalClans, x => string.Equals(x, clanName, StringComparison.OrdinalIgnoreCase)));
            double pace = Math.Clamp((c.BaseCost - 1.5) / 7.0, 0.0, 1.0);
            double burst = ((prof.Roles & (TacticalRole.ComboScaling | TacticalRole.SpellboostPayoff
                | TacticalRole.RefillsPlayPoints | TacticalRole.TerminalBoss | TacticalRole.HasStorm)) != 0) ? 1.0 : 0.0;

            _entries[i] = new ExportedCardEntry(
                i, c.CardId, Arena.CardName(c) ?? c.Name, clanName, clanIdx, (int)c.Kind,
                c.BaseCost, c.BaseAttack, c.BaseLife, c.IsToken, pace, burst, expTokens, OrderedRules(c), null);
        }
    }

    internal static string OrderedRules(CardDef card)
    {
        string rules = AstCanonicalPrinter.PrintCard(card).Replace("\r\n", "\n", StringComparison.Ordinal);
        int body = rules.IndexOf('\n');
        int searchEnd = body > 0 ? body - 1 : (body == 0 ? -1 : rules.Length - 1);
        int attributes = searchEnd >= 0 ? rules.LastIndexOf(" (", searchEnd, StringComparison.Ordinal) : -1;
        if (attributes < 0) throw new InvalidDataException($"Canonical card {card.CardId} has no attribute header.");
        // The outer name and card number are identity, not executable semantics.
        rules = rules[attributes..].Trim();
        return System.Text.RegularExpressions.Regex.Replace(rules,
            @"(?m)^(\s+(?:crest|faith|accelerate|crystallize)) #\d+(?= \(cost=)", "$1");
    }

    public ExportedAstBank BuildAstBank()
    {
        var printer = new ChineseCardPrinter(_pool.Glossary);
        return new(_pool.PoolId, CanonicalClans, _vocab, _entries.Select((entry, i) =>
            entry with { RuleDescription = printer.PrintCardBody(_idxToDef[i]) }).ToArray());
    }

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
        var paginated = EncodeMainPhasePaginated(
            runner, legalActions, viewer, handTracker, maskedZeroShotCardIds,
            maxPages: 1, kernelActionCount: legalActions.Count);
        return paginated.Pages[0];
    }

    private (int VisibleDamage, int MinFaceDamage, int WardLife, int DamageIgnoringWard, bool HasCombatImmuneWard)
        EvaluateFaceThreat(
            BattleState state, MatchRunner runner, int viewer,
            IReadOnlyList<PlayerAction> legalActions = null,
            Func<int, DamageSourceMask, int> effectiveFaceDamage = null,
            bool foeDamageBlocked = false)
    {
        var ids = Symbols(state.Schema);
        var own = state.Players[viewer];
        var foe = state.Players[1 - viewer];
        bool Has(RuntimeEntity entity, SymbolId<KeywordTag> key) => state.HasEffectiveKeyword(entity, key);
        int Damage(RuntimeEntity entity)
        {
            int raw = Math.Max(0, Has(entity, ids.CombatDamageByLifeKeyword) ? entity.Life : entity.Attack);
            if (foeDamageBlocked) return 0;
            return effectiveFaceDamage != null ? effectiveFaceDamage(raw, DamageSourceMask.Combat) : raw;
        }

        int rawDamage = 0, minDamage = int.MaxValue, wardLife = 0, damageIgnoringWard = 0, minDamageIgnoringWard = int.MaxValue;
        bool hasCombatImmuneWard = false;
        void AddAttack(RuntimeEntity entity)
        {
            int swings = RemainingFaceAttacks(entity, ids.MaxAttacksPerTurnKeyword);
            if (swings == 0) return;
            int damage = Damage(entity);
            rawDamage += damage * swings;
            minDamage = Math.Min(minDamage, damage);
        }

        if (legalActions != null)
            foreach (var action in legalActions)
                if (action.Kind == PlayerActionKind.Attack && action.Target?.Zone == ZoneRef.Leader && action.Subject != null)
                    AddAttack(action.Subject);
        foreach (var entity in own.Board)
        {
            if (entity.Def?.Kind != CardKind.Follower) continue;
            if (legalActions == null && runner.Combat.CanAttack(entity, foe.Leader, out _)) AddAttack(entity);
            if (runner.Combat.CanAttackIgnoringWard(entity, foe.Leader))
            {
                int swings = RemainingFaceAttacks(entity, ids.MaxAttacksPerTurnKeyword);
                if (swings > 0)
                {
                    int dmg = Damage(entity);
                    damageIgnoringWard += dmg * swings;
                    minDamageIgnoringWard = Math.Min(minDamageIgnoringWard, dmg);
                }
            }
        }
        foreach (var entity in foe.Board)
        {
            if (entity.Def?.Kind == CardKind.Follower && Has(entity, ids.WardKeyword)
                && !Has(entity, ids.AmbushKeyword) && !Has(entity, ids.IntimidateKeyword))
            {
                // 保持 WardLife 为真实血量（绝不塞 +2/+999 魔法数），伤害/交战免疫守护改由独立布尔标志表达
                wardLife += Math.Max(0, entity.Life);
                if (Has(entity, ids.ImmuneDamageKeyword) || Has(entity, ids.ImmuneCombatDamageKeyword)
                    || (entity.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int cap) && cap <= 0))
                    hasCombatImmuneWard = true;
            }
        }

        if (minDamage != int.MaxValue && Has(foe.Leader, ids.BarrierKeyword)) rawDamage -= minDamage;
        int effMinPop = minDamage != int.MaxValue ? minDamage : (minDamageIgnoringWard != int.MaxValue ? minDamageIgnoringWard : int.MaxValue);
        return (rawDamage, effMinPop, wardLife, damageIgnoringWard, hasCombatImmuneWard);
    }

    private static int RemainingFaceAttacks(RuntimeEntity entity, SymbolId<KeywordTag> maxAttacks)
    {
        int maximum = entity.KeywordValues.TryGetValue(maxAttacks, out int count)
            ? Math.Max(1, count) : 1;
        return Math.Max(0, maximum - entity.AttacksThisTurn);
    }

    internal EncodedObservation EncodeFullMainPhase(MatchRunner runner, IReadOnlyList<PlayerAction> actions,
        int viewer, PublicHandTracker tracker = null, HashSet<int> maskedCards = null)
        => EncodeMainPhaseCore(runner, actions, viewer, tracker, maskedCards,
            maxPages: 0, kernelActionCount: null, includeCanonicalKeys: false, paginate: false).Pages[0];

    /// <summary>
    /// S0 无上限分页主阶段编码器：
    /// 共享同一份实体编码张量，把任意数量的合法动作按每页 64 槽切片，并填充 20 维动作确定性后果特征。
    /// maxPages = 1 时等价于传统 64 槽模式并记录裁剪审计；maxPages = 0 时不截断全量编码。
    /// </summary>
    public PaginatedEncodedObservation EncodeMainPhasePaginated(
        MatchRunner runner,
        IReadOnlyList<PlayerAction> legalActions,
        int viewer,
        PublicHandTracker handTracker = null,
        HashSet<int> maskedZeroShotCardIds = null,
        int maxPages = 0,
        int? kernelActionCount = null,
        bool includeCanonicalKeys = false)
        => EncodeMainPhaseCore(runner, legalActions, viewer, handTracker, maskedZeroShotCardIds,
            maxPages, kernelActionCount, includeCanonicalKeys, paginate: true);

    private PaginatedEncodedObservation EncodeMainPhaseCore(
        MatchRunner runner,
        IReadOnlyList<PlayerAction> legalActions,
        int viewer,
        PublicHandTracker handTracker,
        HashSet<int> maskedZeroShotCardIds,
        int maxPages,
        int? kernelActionCount,
        bool includeCanonicalKeys,
        bool paginate)
    {
        var s = runner.State;
        var ids = Symbols(s.Schema);
        var own = s.Players[viewer];
        var foe = s.Players[1 - viewer];

        var handPresentation = new (TurnRunner.HandPlayMode Mode, int Cost)[own.Hand.Count];
        for (int card = 0; card < own.Hand.Count; card++)
            handPresentation[card] = runner.EvaluateHandCardPresentation(viewer, own.Hand[card], isMyActiveTurn: true);

        int availPp = s.ReadCounter(viewer, ids.PpCounter) + own.BonusPp;
        bool has(RuntimeEntity e, SymbolId<KeywordTag> key) => e != null && s.HasEffectiveKeyword(e, key);
        // 264.md P0-5：先定义 EffectiveFaceDamage 与 foeDamageBlocked，再传入 EvaluateFaceThreat，确保主阶段斩杀与全局 feats[38] 全部经过伤害修正
        bool foeImmuneCombatFace = has(foe.Leader, ids.ImmuneDamageKeyword) || has(foe.Leader, ids.ImmuneCombatDamageKeyword);
        bool foeImmuneAbilityFace = has(foe.Leader, ids.ImmuneDamageKeyword);
        bool hasFoeDamageCap = foe.Leader.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int foeLeaderCap);
        var foeDamageMods = s.QueryDamageModifiers(foe.Leader).ToList();
        int EffectiveFaceDamage(int rawDmg, DamageSourceMask srcMask)
        {
            if (rawDmg <= 0) return 0;
            bool immune = (srcMask & DamageSourceMask.Combat) != 0 ? foeImmuneCombatFace : foeImmuneAbilityFace;
            if (immune) return 0;
            int dealt = rawDmg;
            if (foeDamageMods.Count > 0)
            {
                var eval = new VmEval(s);
                for (int mi = 0; mi < foeDamageMods.Count; mi++)
                {
                    var (dm, scope) = foeDamageMods[mi];
                    if (dm.Kind != DamageAuraKind.TakenDelta || (dm.SourceMask & srcMask) == 0) continue;
                    int x;
                    try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }
                    dealt = dm.IsReduction ? dealt - x : dealt + x;
                }
                if (dealt <= 0) return 0;
                for (int mi = 0; mi < foeDamageMods.Count; mi++)
                {
                    var (dm, scope) = foeDamageMods[mi];
                    if (dm.Kind != DamageAuraKind.TakenCap || (dm.SourceMask & srcMask) == 0) continue;
                    int x;
                    try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }
                    if (x >= 0 && dealt > x) dealt = x;
                }
            }
            if (hasFoeDamageCap) dealt = Math.Min(dealt, Math.Max(0, foeLeaderCap));
            return Math.Max(0, dealt);
        }
        bool foeDamageBlocked = foeImmuneCombatFace || (hasFoeDamageCap && foeLeaderCap <= 0);
        var faceThreat = EvaluateFaceThreat(s, runner, viewer, legalActions, EffectiveFaceDamage, foeDamageBlocked);
        var (cardIndices, padMask, feats, entityIdToToken, ownDeckBag, obsOppBag, foeClanIdx, _) =
            EncodeCommonTokens(s, runner, viewer, phaseCode: 0f, handTracker, maskedZeroShotCardIds,
                handPresentation: s.ActivePlayer == viewer ? handPresentation : null, boardThreat: faceThreat);
        bool foeLeaderBarrier = has(foe.Leader, ids.BarrierKeyword);
        int foeFollowerCount = 0;
        int foeBoardAtk = 0;
        for (int i = 0; i < foe.Board.Count; i++)
        {
            var e = foe.Board[i];
            if (e.Def?.Kind != CardKind.Follower) continue;
            foeFollowerCount++;
            if (!has(e, ids.CannotAttackKeyword) && !has(e, ids.CannotAttackNextTurnKeyword))
            {
                int dmg = has(e, ids.CombatDamageByLifeKeyword) ? Math.Max(0, e.Life) : Math.Max(0, e.Attack);
                int maxAtk = e.KeywordValues.TryGetValue(ids.MaxAttacksPerTurnKeyword, out int cnt) ? Math.Max(1, cnt) : 1;
                foeBoardAtk += dmg * maxAtk;
            }
        }
        int ownWardLife = 0;
        for (int i = 0; i < own.Board.Count; i++)
        {
            var e = own.Board[i];
            if (e.Def?.Kind == CardKind.Follower && has(e, ids.WardKeyword) && !has(e, ids.AmbushKeyword) && !has(e, ids.IntimidateKeyword))
                ownWardLife += Math.Max(0, e.Life);
        }
        int playableCards = 0;
        for (int i = 0; i < legalActions.Count; i++)
            if (legalActions[i].Kind == PlayerActionKind.PlayCard) playableCards++;

        var (totalVisibleFaceDmg, minFaceDamage, enemyWardEffectiveHp, allReadyCanHitFaceSum, hasCombatImmuneWard) = faceThreat;
        // 265.md §3.2.8：区分直接打脸与穿盾打脸的破盾最小伤害，修复“守护+圣盾”误减 0
        bool hasFaceAttack = enemyWardEffectiveHp == 0 && minFaceDamage != int.MaxValue;
        int minFacePopDmg = minFaceDamage != int.MaxValue ? minFaceDamage : 0;
        bool hasAnyFaceMod = hasFoeDamageCap || foeDamageMods.Count > 0;
        // 263.md 3.5：totalVisibleFaceDmg 已过 EffectiveFaceDamage 修正，不再因存在任意伤害修正就强行置 false
        bool teamHasImmediateFaceLethal = !foeDamageBlocked && hasFaceAttack && totalVisibleFaceDmg >= foe.Leader.Life;
        int throughWardFaceBudget = allReadyCanHitFaceSum - enemyWardEffectiveHp - (foeLeaderBarrier ? minFacePopDmg : 0);
        bool teamHasThroughWardLethal = !foeDamageBlocked && !hasAnyFaceMod && !hasCombatImmuneWard && enemyWardEffectiveHp > 0
            && throughWardFaceBudget >= foe.Leader.Life;

        int totalLegal = legalActions.Count;
        int allowedActions = maxPages > 0 ? Math.Min(totalLegal, maxPages * MaxActions) : totalLegal;
        int pageCount = Math.Max(1, (allowedActions + MaxActions - 1) / MaxActions);
        var audit = OmegaActionAudit.Record("main", kernelActionCount ?? totalLegal, totalLegal, allowedActions, pageCount);

        var canonicalKeys = includeCanonicalKeys ? new string[allowedActions] : [];
        int actionWidth = Math.Max(MaxActions, allowedActions);
        var fullKind = new byte[actionWidth];
        var fullSrc = new byte[actionWidth];
        var fullDst = new byte[actionWidth];
        var fullFeats = new float[actionWidth * ActionFeatureDim];

        int ownLifeSafe = Math.Max(1, own.Leader.Life);
        int foeLifeSafe = Math.Max(1, foe.Leader.Life);
        float baseEndTurnThreat = Math.Clamp((float)(foeBoardAtk - ownWardLife) / ownLifeSafe, -1f, 2f);
        Span<int> handCosts = stackalloc int[own.Hand.Count];
        for (int hi = 0; hi < own.Hand.Count; hi++)
        {
            if (own.Hand[hi].Def == null) { handCosts[hi] = int.MaxValue; continue; }
            var (pm, dc) = handPresentation[hi];
            handCosts[hi] = pm != TurnRunner.HandPlayMode.Unplayable ? dc : s.EffectiveCost(own.Hand[hi]);
        }

        for (int a = 0; a < allowedActions; a++)
        {
            var act = legalActions[a];
            if (includeCanonicalKeys) canonicalKeys[a] = OmegaActionAudit.CanonicalActionKey(act, s);
            fullKind[a] = (byte)act.Kind;
            fullSrc[a] = (byte)(act.Subject != null && entityIdToToken.TryGetValue(act.Subject.EntityId, out int st) ? st : 0);
            if (act.Target != null && entityIdToToken.TryGetValue(act.Target.EntityId, out int dt))
                fullDst[a] = (byte)dt;
            else if (act.Materials is { Count: > 0 } && entityIdToToken.TryGetValue(act.Materials[0].EntityId, out int mt))
                fullDst[a] = (byte)mt;
            else
                fullDst[a] = 0;

            int af = a * ActionFeatureDim;
            var subj = act.Subject;
            var targ = act.Target;
            var subjRoles = subj?.Def != null && _profiles.TryGetValue(subj.Def.CardId, out var sp)
                ? sp.Roles : TacticalRole.None;

            // V2 确定性后果特征默认值（槽 8..19；232.md 维度1 修复：移除 af+19 枚举序号，严格保持 ActionSetAttention 置换不变性）
            fullFeats[af + 8] = Math.Clamp(availPp / 10f, 0f, 1.5f);
            fullFeats[af + 15] = baseEndTurnThreat;
            fullFeats[af + ExplicitDestinationFeature] = act.Target?.EntityId == own.Leader.EntityId ? 1f : 0f;

            switch (act.Kind)
            {
                case PlayerActionKind.PlayCard when subj != null:
                {
                    int handIndex = own.Hand.IndexOf(subj);
                    var (playMode, dispCost) = handIndex >= 0 ? handPresentation[handIndex]
                        : runner.EvaluateHandCardPresentation(viewer, subj, isMyActiveTurn: true);
                    int cost = playMode != TurnRunner.HandPlayMode.Unplayable ? dispCost : s.EffectiveCost(subj);
                    fullFeats[af + 20] = (int)playMode / 4f;
                    fullFeats[af + 21] = availPp > 0 ? Math.Clamp((float)cost / availPp, 0f, 1.2f) : 1f;
                    bool playedAsAltNonFollower = playMode is TurnRunner.HandPlayMode.Accelerate or TurnRunner.HandPlayMode.Crystallize;
                    int remPp = Math.Max(0, availPp - cost);
                    int morePlayable = 0;
                    for (int hi = 0; hi < handCosts.Length; hi++)
                        if (hi != handIndex && handCosts[hi] <= remPp) morePlayable++;
                    for (int ei = 0; ei < own.ExArea.Count; ei++)
                    {
                        var ex = own.ExArea[ei];
                        if (ex != subj && ex.Def != null && s.EffectiveCost(ex) <= remPp) morePlayable++;
                    }
                    fullFeats[af + 0] = cost / 10f;
                    // 265.md §3.2.8：去掉静态 TacticalRole.HasStorm，避免条件疾驰牌在未满足条件时误报立即斩杀
                    bool hasStormNow = !playedAsAltNonFollower && has(subj, ids.StormKeyword);
                    if (hasStormNow)
                        fullFeats[af + 1] = Math.Clamp((float)Math.Max(1, subj.Attack + s.ReadCounter(viewer, ids.ComboCounter) * (subjRoles.HasFlag(TacticalRole.ComboScaling) ? 1 : 0)) / foeLifeSafe, 0f, 1.5f);
                    if (subjRoles.HasFlag(TacticalRole.SingleRemoval) || subjRoles.HasFlag(TacticalRole.BoardAoeClear))
                        fullFeats[af + 2] = foeFollowerCount > 0 ? Math.Min(1.2f, foeFollowerCount * 0.35f) : -0.6f;

                    fullFeats[af + 7] = (!playedAsAltNonFollower && subj.Def?.Kind == CardKind.Follower)
                        ? Math.Clamp((subj.Attack * 0.8f + subj.Life * 0.5f + cost * 0.35f) / 10f, 0f, 1.4f)
                        : (foeFollowerCount > 0 ? 0.65f : 0.2f);

                    // V2 确定性后果特征 8..18
                    fullFeats[af + 8] = Math.Clamp(remPp / 10f, 0f, 1.5f);
                    fullFeats[af + 9] = Math.Clamp(morePlayable / 5f, 0f, 1.5f);
                    fullFeats[af + 10] = (subjRoles.HasFlag(TacticalRole.SingleRemoval) || subjRoles.HasFlag(TacticalRole.BoardAoeClear)) && foeFollowerCount > 0 ? 0.8f : 0f;
                    fullFeats[af + 11] = (!playedAsAltNonFollower && subj.Def?.Kind == CardKind.Follower) ? 1f : 0f;
                    fullFeats[af + 12] = (subjRoles.HasFlag(TacticalRole.SingleRemoval) || subjRoles.HasFlag(TacticalRole.BoardAoeClear)) && enemyWardEffectiveHp > 0 ? 0.7f : 0f;
                    int rawStormDmg = hasStormNow
                        ? Math.Max(0, subj.Attack + (subjRoles.HasFlag(TacticalRole.ComboScaling) ? s.ReadCounter(viewer, ids.ComboCounter) : 0))
                        : 0;
                    int stormDmg = EffectiveFaceDamage(rawStormDmg, DamageSourceMask.Combat);
                    int effStormTotal = (foeLeaderBarrier && !hasFaceAttack) ? 0 : (totalVisibleFaceDmg + stormDmg);
                    fullFeats[af + 14] = (stormDmg > 0 && enemyWardEffectiveHp == 0 && effStormTotal >= foe.Leader.Life) ? 1f : 0f;
                    int addedWard = (!playedAsAltNonFollower && subj.Def?.Kind == CardKind.Follower && subjRoles.HasFlag(TacticalRole.HasWard)) ? Math.Max(0, subj.Life) : 0;
                    fullFeats[af + 15] = Math.Clamp((float)(foeBoardAtk - (ownWardLife + addedWard)) / ownLifeSafe, -1f, 2f);
                    fullFeats[af + 16] = (!playedAsAltNonFollower && subj.Def?.Kind == CardKind.Follower)
                        ? Math.Clamp((subj.Attack + subj.Life) / 20f, 0f, 1.5f) : 0f;
                    fullFeats[af + 17] = (subjRoles.HasFlag(TacticalRole.DrawsCards) || subjRoles.HasFlag(TacticalRole.SpellboostDriver) || subjRoles.HasFlag(TacticalRole.SpawnsCheapTokens)) ? 0.25f : -0.25f;
                    fullFeats[af + 18] = (subjRoles.HasFlag(TacticalRole.SpellboostDriver) || subjRoles.HasFlag(TacticalRole.ComboScaling) || subjRoles.HasFlag(TacticalRole.RefillsPlayPoints)) ? 1f : 0f;
                    break;
                }
                case PlayerActionKind.Attack when subj != null && targ != null:
                {
                    int dmg = has(subj, ids.CombatDamageByLifeKeyword) ? Math.Max(0, subj.Life) : Math.Max(0, subj.Attack);
                    fullFeats[af + 0] = dmg / 10f;
                    if (targ.Zone == ZoneRef.Leader)
                    {
                        int effCombatDmg = EffectiveFaceDamage(dmg, DamageSourceMask.Combat);
                        float effDmg = foeLeaderBarrier ? 0f : effCombatDmg;
                        if (teamHasImmediateFaceLethal)
                        {
                            // 265.md §3.2.8：破盾最小攻击手按修正后有效伤害比较，避免减伤/上限下恒不相等
                            fullFeats[af + 1] = (!foeLeaderBarrier || effCombatDmg == minFacePopDmg) ? 1.5f : 0.9f;
                        }
                        else
                        {
                            fullFeats[af + 1] = Math.Clamp(effDmg / foeLifeSafe, 0f, 1.5f);
                        }
                        fullFeats[af + 4] = foeLeaderBarrier ? (dmg <= 2 ? 0.8f : 0.2f) : 0f;
                        fullFeats[af + 11] = 1f;
                        fullFeats[af + 13] = foeLeaderBarrier ? 1f : 0f;
                        fullFeats[af + 14] = (teamHasImmediateFaceLethal || effDmg >= foe.Leader.Life) ? 1f : 0f;
                    }
                    else
                    {
                        bool tBarrier = has(targ, ids.BarrierKeyword);
                        bool tWard = has(targ, ids.WardKeyword);
                        bool sBane = has(subj, ids.BaneKeyword);
                        bool tBane = has(targ, ids.BaneKeyword);
                        bool sBarrier = has(subj, ids.BarrierKeyword);
                        bool sWard = has(subj, ids.WardKeyword);
                        int tDmg = has(targ, ids.CombatDamageByLifeKeyword) ? Math.Max(0, targ.Life) : Math.Max(0, targ.Attack);

                        bool tImmune = has(targ, ids.ImmuneCombatDamageKeyword) || has(targ, ids.ImmuneDamageKeyword);
                        bool sImmune = has(subj, ids.ImmuneCombatDamageKeyword) || has(subj, ids.ImmuneDamageKeyword);
                        bool tCannotDestroy = has(targ, ids.CannotBeDestroyedKeyword);
                        bool sCannotDestroy = has(subj, ids.CannotBeDestroyedKeyword);
                        int effDmg = (tBarrier || tImmune) ? 0
                            : (targ.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int tCap) ? Math.Min(dmg, Math.Max(0, tCap)) : dmg);
                        int effTDmg = (subj.IsSuperEvolved || sBarrier || sImmune) ? 0
                            : (subj.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int sCap) ? Math.Min(tDmg, Math.Max(0, sCap)) : tDmg);
                        // 严格按有效伤害 (effDmg / effTDmg) 判定交战结果：同时尊重 Barrier、Immune、DamageCap 与 CannotBeDestroyed（仅防必杀与破坏，不防减血致死）
                        bool kills = (effDmg >= targ.Life && targ.Life > 0) || (sBane && effDmg > 0 && !tCannotDestroy);
                        bool survives = (subj.Life > effTDmg) && (!tBane || effTDmg <= 0 || sCannotDestroy);
                        float tradeNet = ((kills ? (tDmg * 0.8f + targ.Life * 0.5f + 1.5f) : effDmg * 0.25f)
                                        - (survives ? 0.2f : (dmg * 0.8f + subj.Life * 0.5f + 1.0f))) / 8f;
                        fullFeats[af + 2] = kills ? 1f : Math.Clamp((float)effDmg / Math.Max(1, targ.Life), 0f, 0.9f);
                        fullFeats[af + 3] = survives ? 1f : Math.Clamp(tradeNet, -1f, 0.85f);
                        fullFeats[af + 4] = (tWard ? (teamHasThroughWardLethal ? 1.3f : 0.65f) : 0f)
                            + (tBarrier ? (dmg <= 2 ? 0.75f : 0.15f) : 0f)
                            + (kills && sBane && targ.Life >= 5 ? 0.65f : 0f);
                        int sepKnockbackDmg = (kills && subj.IsSuperEvolved && !foeLeaderBarrier)
                            ? EffectiveFaceDamage(1, DamageSourceMask.Ability) : 0;
                        if (sepKnockbackDmg > 0)
                            fullFeats[af + 1] = Math.Clamp((float)sepKnockbackDmg / foeLifeSafe, 0f, 1.5f);

                        // V2 确定性交换后果特征 10..16
                        fullFeats[af + 10] = kills ? 1f : 0f;
                        fullFeats[af + 11] = survives ? 1f : -1f;
                        fullFeats[af + 12] = (kills && tWard) ? 1f : 0f;
                        fullFeats[af + 13] = tBarrier ? 1f : 0f;
                        fullFeats[af + 14] = (sepKnockbackDmg >= foe.Leader.Life && sepKnockbackDmg > 0) ? 1f
                            : (kills && tWard && teamHasThroughWardLethal ? 0.9f : 0f);
                        int tMaxAtk = targ.KeywordValues.TryGetValue(ids.MaxAttacksPerTurnKeyword, out int tCnt) ? Math.Max(1, tCnt) : 1;
                        int remFoeAtk = Math.Max(0, foeBoardAtk - (kills && !has(targ, ids.CannotAttackKeyword) && !has(targ, ids.CannotAttackNextTurnKeyword) ? tDmg * tMaxAtk : 0));
                        int remOwnWard = Math.Max(0, ownWardLife - (sWard ? (survives ? Math.Min(subj.Life, effTDmg) : subj.Life) : 0));
                        fullFeats[af + 15] = Math.Clamp((float)(remFoeAtk - remOwnWard) / ownLifeSafe, -1f, 2f);
                        int statDelta = (kills ? (targ.Attack + targ.Life) : Math.Min(effDmg, targ.Life))
                                      - (survives ? Math.Min(effTDmg, subj.Life) : (subj.Attack + subj.Life));
                        fullFeats[af + 16] = Math.Clamp(statDelta / 20f, -1.5f, 1.5f);
                    }
                    break;
                }
                case PlayerActionKind.Evolve:
                case PlayerActionKind.SuperEvolve:
                {
                    bool isSep = act.Kind == PlayerActionKind.SuperEvolve;
                    fullFeats[af + 0] = isSep ? 0.3f : 0.2f;
                    bool canAlreadyHitFace = subj != null && runner.Combat.CanAttack(subj, foe.Leader, out _);
                    var evoStats = isSep ? subj?.Def?.SuperEvolvedStats : subj?.Def?.EvolvedStats;
                    int atkBoost = evoStats.HasValue && subj?.Def != null ? evoStats.Value.Attack - subj.Def.BaseAttack : (isSep ? 3 : 2);
                    int lifeBoost = evoStats.HasValue && subj?.Def != null ? evoStats.Value.Life - subj.Def.BaseLife : (isSep ? 3 : 2);
                    bool byLife = subj != null && has(subj, ids.CombatDamageByLifeKeyword);
                    int baseHitDmg = subj == null ? 0 : Math.Max(0, byLife ? subj.Life : subj.Attack);
                    int dmgBoost = byLife ? lifeBoost : atkBoost;
                    int swings = subj != null ? RemainingFaceAttacks(subj, ids.MaxAttacksPerTurnKeyword) : 1;
                    int faceBoost = Math.Max(0, dmgBoost) * Math.Max(1, swings);
                    int effEvoFaceHit = EffectiveFaceDamage(baseHitDmg + dmgBoost, DamageSourceMask.Combat);
                    int effSwings = Math.Max(1, swings);
                    int effEvoFaceTotal = effEvoFaceHit * effSwings;
                    int effBaseHit = EffectiveFaceDamage(baseHitDmg, DamageSourceMask.Combat);
                    int effBaseFaceTotal = effBaseHit * effSwings;
                    int effFaceBoost = Math.Max(0, effEvoFaceTotal - effBaseFaceTotal);
                    // 266.md P0-6：敌主战有圣盾且当前随从就是破盾最小攻击者时，第一击仍被圣盾吸收，仅剩余连击次数享受进化加攻
                    int netFaceBoost = (foeLeaderBarrier && canAlreadyHitFace && effBaseHit == minFaceDamage)
                        ? Math.Max(0, (effEvoFaceHit - effBaseHit) * Math.Max(0, effSwings - 1))
                        : effFaceBoost;
                    if (canAlreadyHitFace && !foeLeaderBarrier && effEvoFaceTotal > 0)
                        fullFeats[af + 1] = Math.Clamp(effEvoFaceTotal / (float)foeLifeSafe, 0f, 1.5f);
                    else if (isSep && foeFollowerCount > 0 && !foeLeaderBarrier && EffectiveFaceDamage(1, DamageSourceMask.Ability) >= foe.Leader.Life)
                        fullFeats[af + 1] = 1.1f;
                    fullFeats[af + 7] = (foeFollowerCount > 0 ? 0.5f : 0f)
                        + (isSep && subjRoles.HasFlag(TacticalRole.HasSuperEvolveSkill) ? 0.6f : 0f)
                        + (canAlreadyHitFace ? 0.4f : 0f);
                    fullFeats[af + 11] = 1f;
                    fullFeats[af + 14] = (canAlreadyHitFace && !foeDamageBlocked && (!foeLeaderBarrier || hasFaceAttack) && (totalVisibleFaceDmg + netFaceBoost) >= foe.Leader.Life) ? 1f : 0f;
                    fullFeats[af + 16] = (atkBoost + lifeBoost) / 20f;
                    fullFeats[af + 18] = isSep ? 1.2f : 1.0f;
                    break;
                }
                case PlayerActionKind.UseExtraPp:
                {
                    int nextPp = availPp + 1;
                    bool hasExactNext = false;
                    int halfCount = 0, playableNext = 0;
                    for (int hi = 0; hi < handCosts.Length; hi++)
                    {
                        int hc = handCosts[hi];
                        if (hc == nextPp) hasExactNext = true;
                        if (hc <= nextPp / 2) halfCount++;
                        if (hc <= nextPp) playableNext++;
                    }
                    bool unlocksPlay = hasExactNext || halfCount >= 2;
                    fullFeats[af + 0] = 0.5f;
                    fullFeats[af + 8] = Math.Clamp(nextPp / 10f, 0f, 1.5f);
                    fullFeats[af + 9] = Math.Clamp(playableNext / 5f, 0f, 1.5f);
                    fullFeats[af + 18] = unlocksPlay ? 0.8f : 0f;
                    break;
                }
                case PlayerActionKind.FuseCards:
                {
                    int mCnt = act.Materials?.Count ?? 1;
                    fullFeats[af + 0] = Math.Min(4, mCnt) / 4f;
                    int totalMatCost = 0;
                    if (act.Materials != null)
                        for (int mi = 0; mi < act.Materials.Count; mi++)
                            if (act.Materials[mi].Def != null) totalMatCost += s.EffectiveCost(act.Materials[mi]);
                    int extraMatCost = 0, followerMats = 0, spellAmuletMats = 0;
                    if (act.Materials != null)
                    {
                        for (int mi = 0; mi < act.Materials.Count; mi++)
                        {
                            if (entityIdToToken.TryGetValue(act.Materials[mi].EntityId, out int token))
                            {
                                int fragment = af + MaterialMaskStart + token / 22;
                                fullFeats[fragment] = (int)fullFeats[fragment] | (1 << (token % 22));
                            }
                            var md = act.Materials[mi].Def;
                            if (md == null) continue;
                            if (mi > 0) extraMatCost += s.EffectiveCost(act.Materials[mi]);
                            if (md.Kind == CardKind.Follower) followerMats++;
                            else spellAmuletMats++;
                        }
                    }
                    // Phase 1.2 融合语义特征补强：直接编码宿主费用、当前是否买得起宿主、宿主已融合次数、己方场格余量、融合前后手牌数与纹章数
                    int hostCost = act.Subject?.Def != null ? s.EffectiveCost(act.Subject) : 0;
                    fullFeats[af + 1] = Math.Clamp(hostCost / 10f, 0f, 1.5f);
                    fullFeats[af + 2] = availPp >= hostCost ? 1f : 0f;
                    fullFeats[af + 3] = act.Subject != null ? Math.Clamp(s.ReadEntityCounter(act.Subject, ids.FuseCountCounter) / 6f, 0f, 1.5f) : 0f;
                    fullFeats[af + 4] = Math.Max(0, 5 - own.Board.Count) / 5f;
                    fullFeats[af + 5] = Math.Clamp(own.Hand.Count / 9f, 0f, 1.5f);
                    fullFeats[af + 6] = Math.Clamp(Math.Max(0, own.Hand.Count - mCnt) / 9f, 0f, 1.5f);
                    fullFeats[af + 7] = Math.Clamp(own.CrestArea.Count / 5f, 0f, 1f);
                    // 235.md 维度1 修复 + 241.md 多素材消歧特征：编码非首素材费用与素材种类构成
                    fullFeats[af + 8] = Math.Clamp(availPp / 10f, 0f, 1.5f);
                    fullFeats[af + 9] = Math.Clamp(playableCards / 5f, 0f, 1.5f);
                    fullFeats[af + 10] = mCnt > 1 ? Math.Clamp(extraMatCost / (10f * (mCnt - 1)), 0f, 1.5f) : 0f;
                    fullFeats[af + 11] = followerMats / (float)Math.Max(1, mCnt);
                    fullFeats[af + 12] = spellAmuletMats / (float)Math.Max(1, mCnt);
                    fullFeats[af + 17] = -Math.Clamp(mCnt / 4f, 0f, 1.5f);
                    fullFeats[af + 18] = Math.Clamp(totalMatCost / 20f, 0f, 1.5f);
                    break;
                }
                case PlayerActionKind.EngageAmulet:
                {
                    int engCost = 0;
                    if (act.Subject?.Def?.Abilities != null)
                    {
                        foreach (var ab in act.Subject.Def.Abilities)
                        {
                            if (ab.Trigger?.Event != CoreEvent.OnEngage) continue;
                            if (ab.Costs != null)
                                foreach (var c in ab.Costs)
                                    if (c.Kind == CostKind.UsePp && c.Amount?.Op == NumOp.Const)
                                        engCost = c.Amount.Value;
                            break;
                        }
                    }
                    int remPpEng = Math.Max(0, availPp - engCost);
                    fullFeats[af + 0] = Math.Clamp(engCost / 10f, 0f, 1.5f);
                    fullFeats[af + 8] = Math.Clamp(remPpEng / 10f, 0f, 1.5f);
                    fullFeats[af + 18] = 0.5f;
                    break;
                }
                case PlayerActionKind.EndTurn:
                    break;
            }
        }

        // 回填 EndTurn 边特征
        for (int a = 0; a < allowedActions; a++)
        {
            if (legalActions[a].Kind != PlayerActionKind.EndTurn) continue;
            int af = a * ActionFeatureDim;
            fullFeats[af + 0] = availPp / 10f;
            fullFeats[af + 8] = Math.Clamp(availPp / 10f, 0f, 1.5f);
            fullFeats[af + 9] = Math.Clamp(playableCards / 5f, 0f, 1.5f);
        }

        if (!paginate || pageCount == 1)
        {
            var legal = new bool[actionWidth];
            Array.Fill(legal, true, 0, allowedActions);
            var single = new EncodedObservation(cardIndices, padMask, feats, ownDeckBag, obsOppBag, (byte)foeClanIdx,
                allowedActions, fullKind, fullSrc, fullDst, fullFeats, legal);
            return new PaginatedEncodedObservation([single], allowedActions, canonicalKeys, audit);
        }
        var pages = new EncodedObservation[pageCount];
        for (int p = 0; p < pageCount; p++)
        {
            int start = p * MaxActions;
            int count = Math.Min(MaxActions, Math.Max(0, allowedActions - start));
            var actKind = new byte[MaxActions];
            var actSrc = new byte[MaxActions];
            var actDst = new byte[MaxActions];
            var actValid = new bool[MaxActions];
            var actFeats = new float[MaxActions * ActionFeatureDim];

            for (int i = 0; i < count; i++)
            {
                int srcIdx = start + i;
                actValid[i] = true;
                actKind[i] = fullKind[srcIdx];
                actSrc[i] = fullSrc[srcIdx];
                actDst[i] = fullDst[srcIdx];
                Array.Copy(fullFeats, srcIdx * ActionFeatureDim, actFeats, i * ActionFeatureDim, ActionFeatureDim);
            }

            pages[p] = new EncodedObservation(
                CardIndices: cardIndices,
                PadMask: padMask,
                EntityFeatures: feats,
                OwnDeckBag: ownDeckBag,
                ObservedOppBag: obsOppBag,
                OpponentClanIdx: (byte)foeClanIdx,
                ActionCount: count,
                ActionKinds: actKind,
                ActionSrcTokens: actSrc,
                ActionDstTokens: actDst,
                ActionFeatures: actFeats,
                LegalActionMask: actValid);
        }

        return new PaginatedEncodedObservation(pages, allowedActions, canonicalKeys, audit);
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

            bool disableHeuristic = DisableMulliganHeuristics;
            float keepCurveSignal = disableHeuristic ? 0f
                : baseCost <= 2 && h.Def?.Kind == CardKind.Follower ? 0.9f
                : baseCost == 3 && h.Def?.Kind == CardKind.Follower && !hasEarlyFollower && !roles.HasFlag(TacticalRole.ComboScaling) ? 0.35f
                : -0.6f;
            float keepSynergySignal = disableHeuristic ? 0f
                : (!isDup && roles.HasFlag(TacticalRole.SpellboostPayoff)) ? 1.2f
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
    /// <summary>
    /// 仅编码局面实体与牌库状态（跳过合法动作展开与 20 维动作特征计算），专供 Value-only 叶估值路径。
    /// </summary>
    public EncodedObservation EncodeStateOnly(
        MatchRunner runner,
        int viewer,
        PublicHandTracker handTracker = null,
        HashSet<int> maskedZeroShotCardIds = null)
    {
        var s = runner.State;
        var (cardIndices, padMask, feats, _, ownDeckBag, obsOppBag, foeClanIdx, _) =
            EncodeCommonTokens(s, runner, viewer, phaseCode: 0f, handTracker, maskedZeroShotCardIds);
        return new EncodedObservation(
            cardIndices, padMask, feats, ownDeckBag, obsOppBag, (byte)foeClanIdx,
            0, Array.Empty<byte>(), Array.Empty<byte>(), Array.Empty<byte>(), Array.Empty<float>(), Array.Empty<bool>());
    }

    public EncodedObservation EncodePendingChoice(
        MatchRunner runner,
        PendingChoice prompt,
        IReadOnlyList<int> distinctCandidates,
        HashSet<int> maskedZeroShotCardIds = null,
        PublicHandTracker handTracker = null,
        bool fullActionSet = false)
    {
        var s = runner.State;
        var ids = Symbols(s.Schema);
        int viewer = prompt.PlayerId;
        var own = s.Players[viewer];
        var foe = s.Players[1 - viewer];

        // 精准估算所需预留槽位：排除已在手牌/场面/纹章/ExArea 中的实体，并保底为公开出牌历史留出空间
        int reserve = Math.Min(20, (distinctCandidates?.Count ?? 0) + 1);
        var (cardIndices, padMask, feats, entityIdToToken, ownDeckBag, obsOppBag, foeClanIdx, cursor) =
            EncodeCommonTokens(s, runner, viewer, phaseCode: 2f, handTracker, maskedZeroShotCardIds, reserveSlots: reserve);

        var sourceEntity = runner.PreAction?.Subject;
        if (sourceEntity == null && runner.Vm.Frames.LastOrDefault()?.Scope.Source is { } srcRef)
        {
            sourceEntity = s.GetLive(srcRef.EntityId, srcRef.EntrySerial);
            // 262.md P0-5.1：法术结算中或谢幕曲触发时源实体已进墓地/消失区，按 EntityId 回查保留完整卡面 AST 语义
            if (sourceEntity == null && srcRef.EntityId > 0)
            {
                foreach (var z in new[] { ZoneRef.Cemetery, ZoneRef.Banished, ZoneRef.Hand, ZoneRef.Board, ZoneRef.ExArea, ZoneRef.CrestArea })
                {
                    foreach (var ent in s.EnumerateZone(z, -1))
                    {
                        if (ent.EntityId == srcRef.EntityId) { sourceEntity = ent; break; }
                    }
                    if (sourceEntity != null) break;
                }
            }
        }
        int availPpForSrc = s.ReadCounter(viewer, ids.PpCounter) + own.BonusPp;
        byte srcTok = 0;
        if (sourceEntity != null)
        {
            if (entityIdToToken.TryGetValue(sourceEntity.EntityId, out int st))
            {
                srcTok = (byte)st;
            }
            else if (cursor < MaxEntityTokens && (sourceEntity.PlayerId == viewer || sourceEntity.IsRevealed
                || sourceEntity.Zone is ZoneRef.Board or ZoneRef.Cemetery or ZoneRef.Banished or ZoneRef.Leader or ZoneRef.CrestArea))
            {
                WriteVisibleEntityToken(s, sourceEntity, viewer, cursor, zoneCode: 15f, availPpForSrc, maskedZeroShotCardIds, cardIndices, padMask, feats);
                srcTok = (byte)cursor;
                entityIdToToken[sourceEntity.EntityId] = cursor++;
            }
        }
        var srcRoles = sourceEntity?.Def != null && _profiles.TryGetValue(sourceEntity.Def.CardId, out var sp) ? sp.Roles : TacticalRole.None;

        // 模式分支候选的选择界面有两套来源，必须都覆盖：
        //   · VM 结算中途（Vm.Frames 非空）：当前帧 IP 指向的 BranchModeNode；
        //   · 发动前预选（PreAction，Vm.Frames 为空）：由 PreChoiceInspector 从卡面 AST 直接扫出来的
        //     BranchModeNode —— 这里若只看 Vm.Frames，所有预选模式候选的 aid/harm/aoe 特征会整体退化为 0，
        //     网络在「先选模式再扣费上场」这条主路径上完全看不到分支效果差异。
        var frame = runner.Vm.Frames.LastOrDefault();
        var branches = (frame != null && frame.Ip >= 0 && frame.Ip < frame.Code.Count
            ? frame.Code[frame.Ip] as BranchModeNode : null)?.Options
            ?? ResolvePreActionModeOptions(runner, sourceEntity, prompt.Kind);

        // 必须包含 ZoneRef.Deck：牌库定向检索（「检视牌库选一张」）的候选实体就住在牌库里，
        // 漏掉它会让 allZoneEntities.TryGetValue 恒为 false，所有检索候选的 dstTok=0、
        // actFeats 全 0 —— 网络与教师看到的是一堆完全相同的空候选，只能盲拿第一张。
        var allZoneEntities = new Dictionary<int, RuntimeEntity>(64);
        ReadOnlySpan<ZoneRef> searchZones = [ZoneRef.Board, ZoneRef.Hand, ZoneRef.Cemetery, ZoneRef.Banished, ZoneRef.Leader, ZoneRef.ExArea, ZoneRef.CrestArea, ZoneRef.Deck];
        foreach (var z in searchZones)
        {
            foreach (var ent in s.EnumerateZone(z, -1))
                allZoneEntities.TryAdd(ent.EntityId, ent);
        }

        // 现在牌库进入了查找表，可见性守卫就成了硬要求：敌方牌库/暗手牌/未公开 ExArea
        // 的实体绝不能被当成「可见目标」去读真实卡号与攻防。
        // 这里预取 handTracker 已合法锚定的敌方明牌实体（公开回手 / 公开衍生入手）。
        var foeKnownEntityIds = new HashSet<int>();
        if (handTracker != null)
        {
            var views = handTracker.SnapshotHandViews(s, runner?.IsWaitingForInput == true && runner.PreAction == null);
            var foeHand = s.Players[1 - viewer].Hand;
            for (int i = 0; i < foeHand.Count && i < views.Length; i++)
                if (views[i]?.KnownCardId != null)
                    foeKnownEntityIds.Add(foeHand[i].EntityId);
        }

        int availPp = s.ReadCounter(viewer, ids.PpCounter) + own.BonusPp;
        // 232.md 维度1 修复：在 Token 0 写入 PendingChoice 的 (Kind, MinSelect, MaxSelect) 元信息
        int choiceContext = 2 * EntityFeatureDim;
        feats[choiceContext + 26] = (int)prompt.Kind / 6f;
        feats[choiceContext + 27] = Math.Clamp(prompt.MinSelect, 0, 5) / 5f;
        feats[choiceContext + 28] = Math.Clamp(prompt.MaxSelect, 0, 5) / 5f;
        bool has(RuntimeEntity e, SymbolId<KeywordTag> key) => e != null && s.HasEffectiveKeyword(e, key);
        int foeBoardAtk = foe.Board.Where(e => e.Def?.Kind == CardKind.Follower && !has(e, ids.CannotAttackKeyword) && !has(e, ids.CannotAttackNextTurnKeyword)).Sum(e =>
        {
            int dmg = has(e, ids.CombatDamageByLifeKeyword) ? Math.Max(0, e.Life) : Math.Max(0, e.Attack);
            int maxAtk = e.KeywordValues.TryGetValue(ids.MaxAttacksPerTurnKeyword, out int cnt) ? Math.Max(1, cnt) : 1;
            return dmg * maxAtk;
        });
        int ownWardLife = own.Board.Where(e => e.Def?.Kind == CardKind.Follower && has(e, ids.WardKeyword) && !has(e, ids.AmbushKeyword) && !has(e, ids.IntimidateKeyword)).Sum(e => Math.Max(0, e.Life));

        int actCount = fullActionSet ? distinctCandidates.Count : Math.Min(distinctCandidates.Count, MaxActions);
        int width = Math.Max(MaxActions, actCount);
        var actKind = new byte[width];
        var actSrc = new byte[width];
        var actDst = new byte[width];
        var actValid = new bool[width];
        var actFeats = new float[width * ActionFeatureDim];
        // 牌库检索/墓地多选等候选去重复用表：相同 (CardId, Cost, Atk, Life, Spellboost, X) 复用同一实体 Token，杜绝 >20 候选时溢出截断成 _nullDst
        var dedupTargetTokens = new Dictionary<(int CardId, int Cost, int Atk, int Life, int Sb, int X), int>(16);

        for (int a = 0; a < actCount; a++)
        {
            int cid = distinctCandidates[a];
            actValid[a] = true;
            actSrc[a] = srcTok;
            int af = a * ActionFeatureDim;

            if (prompt.Kind is ChoiceKind.SelectMode or ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant)
            {
                var mode = branches != null && cid >= 0 && cid < branches.Count
                    ? AnalyzeModeBranch(s, viewer, sourceEntity, branches[cid]) : default;
                actKind[a] = KindSelectModeOrCard;
                int candTok = cursor < MaxEntityTokens ? cursor++ : 0;
                actDst[a] = (byte)candTok;
                if (candTok > 0)
                {
                    padMask[candTok] = false;
                    int co = candTok * EntityFeatureDim;
                    feats[co + 0] = 14f; // [CHOICE_CAND] (与 10=own.ExArea、15=retrieved_target 严格区分)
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
                        var (aid, harm, _, _, _, spawnCardId) = mode;
                        if (spawnCardId > 0 && _cardIdToIdx.TryGetValue(spawnCardId, out int spIdx))
                            cardIndices[candTok] = MapCardIdx(spawnCardId, spIdx, maskedZeroShotCardIds);
                        feats[co + 1] = (cid + 1f) / Math.Max(1, branches.Count);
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
                    WriteRoleFlags(actFeats, af, dRoles);
                }
                else if (branches != null && cid >= 0 && cid < branches.Count)
                {
                    var (aid, harm, aoeDmg, singleDmg, healAmt, _) = mode;
                    bool KilledBySpellDamage(RuntimeEntity e, int rawDmg)
                    {
                        if (e.Def?.Kind != CardKind.Follower || has(e, ids.BarrierKeyword) || has(e, ids.ImmuneDamageKeyword))
                            return false;
                        int eff = e.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int cap) ? Math.Min(rawDmg, Math.Max(0, cap)) : rawDmg;
                        return e.Life > 0 && e.Life <= eff;
                    }
                    // AOE 清场：按真实「全场」语义统计能被伤害打死的敌方随从（尊重 Barrier / ImmuneDamage / DamageCap；伤害归零致死不受 CannotBeDestroyed 保护）。
                    int clearedByAoe = aoeDmg > 0
                        ? foe.Board.Where(e => KilledBySpellDamage(e, aoeDmg)).Count()
                        : 0;
                    // 单体解场：最多只能解掉 **1 个** 敌方随从（旧实现把它当全场 AOE 统计）。
                    int clearedBySingle = singleDmg > 0
                        ? (foe.Board.Any(e => KilledBySpellDamage(e, singleDmg)) ? 1 : 0)
                        : 0;
                    int clearedCount = Math.Min(foe.Board.Count, clearedByAoe + clearedBySingle);
                    actFeats[af + 2] = foe.Board.Count > 0 ? clearedCount / 4f : 0f;
                    int clearedAtk = aoeDmg > 0
                        ? foe.Board.Where(e => KilledBySpellDamage(e, aoeDmg)).Sum(e => Math.Max(0, e.Attack))
                        : 0;
                    if (aoeDmg <= 0 && singleDmg > 0)
                    {
                        // 单解只抵消「一个」目标：取血量够得着的最高攻随从。
                        clearedAtk = foe.Board
                            .Where(e => KilledBySpellDamage(e, singleDmg))
                            .Select(e => Math.Max(0, e.Attack))
                            .DefaultIfEmpty(0).Max();
                    }
                    bool survivesNextTurn = (own.Leader.Life + healAmt) > (foeBoardAtk - clearedAtk - ownWardLife);
                    actFeats[af + 3] = survivesNextTurn ? 1f : -0.8f;
                    actFeats[af + 4] = Math.Clamp(healAmt / 10f, 0f, 2f);
                    actFeats[af + 5] = (float)((aid + harm) / 10.0);
                    actFeats[af + 6] = (cid + 1f) / Math.Max(1, branches.Count);
                    actFeats[af + 20] = (float)(harm / 10.0);
                    actFeats[af + 21] = (float)(aid / 10.0);
                    actFeats[af + 22] = Math.Clamp(aoeDmg / 10f, 0f, 2f);
                    actFeats[af + 23] = Math.Clamp(singleDmg / 10f, 0f, 2f);
                    actFeats[af + 27] = 1f;
                }
                else if (prompt.Kind == ChoiceKind.SelectMode)
                {
                    // 262.md P0-5.4：即使 AST 分支未匹配，也写入模式下标区分各候选，杜绝同类模式完全撞车
                    actFeats[af + 6] = (cid + 1f) / Math.Max(1, actCount);
                    actFeats[af + 27] = 1f;
                }
            }
            else
            {
                actKind[a] = KindSelectTarget;
                int dstTok = 0;
                if (allZoneEntities.TryGetValue(cid, out var ent))
                {
                    // 战争迷雾可见性守卫。只有这些情况观察者才允许读真实卡面与属性：
                    //   · 己方实体（含己方牌库检索候选：内核只把候选下发给本人，见 FogOfWarSanitizer）；
                    //   · 已明牌；
                    //   · 公开区域（战场 / 墓地 / 消失区 / 主战者 / 纹章区）；
                    //   · handTracker 已合法锚定的敌方明牌（公开回手 / 公开衍生入手）。
                    // 敌方牌库、未公开手牌、未公开 ExArea 一律走匿名掩码分支。
                    bool isVisibleToViewer = ent.PlayerId == viewer
                        || ent.IsRevealed
                        || ent.Zone is ZoneRef.Board or ZoneRef.Cemetery or ZoneRef.Banished or ZoneRef.Leader or ZoneRef.CrestArea
                        || foeKnownEntityIds.Contains(ent.EntityId);

                    if (!isVisibleToViewer)
                    {
                        // 262.md P0-5.2：战争迷雾安全目标指针——若该敌方暗手已在 EncodeCommonTokens 编码为匿名信念槽，
                        // 直接将 actDst 指向该槽位（零隐藏信息泄露，恢复信念读牌引导的弃牌/偷牌/揭示抉择）。
                        actFeats[af + 0] = (int)ent.Zone / 8f;
                        actDst[a] = (byte)(entityIdToToken.TryGetValue(cid, out int hidTok) ? hidTok : 0);
                        continue;
                    }

                    if (!entityIdToToken.TryGetValue(cid, out dstTok))
                    {
                        var dedupKey = (ent.Def?.CardId ?? 0, s.EffectiveCost(ent), ent.Attack, ent.Life,
                            s.ReadEntityCounter(ent, ids.SpellboostCounter), s.ReadEntityCounter(ent, ids.XCounter));
                        if (dedupKey.Item1 > 0 && dedupTargetTokens.TryGetValue(dedupKey, out int sharedTok))
                        {
                            dstTok = sharedTok;
                            entityIdToToken[cid] = dstTok;
                        }
                        else if (cursor < MaxEntityTokens)
                        {
                            WriteVisibleEntityToken(s, ent, viewer, cursor, zoneCode: 15f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats);
                            dstTok = cursor++;
                            entityIdToToken[cid] = dstTok;
                            if (dedupKey.Item1 > 0) dedupTargetTokens[dedupKey] = dstTok;
                        }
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
                        actFeats[af + 4] = has(ent, ids.WardKeyword) ? 0.7f : 0f;
                    }
                    else if (ent.PlayerId == viewer && ent.Zone == ZoneRef.Hand && srcRoles.HasFlag(TacticalRole.SpellboostDriver))
                    {
                        actFeats[af + 5] = tRoles.HasFlag(TacticalRole.SpellboostPayoff) ? 1.1f : -0.2f;
                    }

                    // 墓地/牌库/消失区检索或超出 64 槽上限的目标：补充完整属性与角色边特征（不覆写已写入的敌方威胁分）
                    if (dstTok == 0 || ent.Zone is not (ZoneRef.Board or ZoneRef.Hand))
                    {
                        actFeats[af + 0] = (int)ent.Zone / 8f;
                        actFeats[af + 1] = s.EffectiveCost(ent) / 10f;
                        if (actFeats[af + 2] == 0f) actFeats[af + 2] = ent.Attack / 10f;
                        actFeats[af + 3] = ent.Life / 10f;
                        actFeats[af + 4] = has(ent, ids.WardKeyword) ? 0.7f : 0f;
                        actFeats[af + 6] = (tRoles & (TacticalRole.HasStorm | TacticalRole.TerminalBoss | TacticalRole.SetsEnemyLeaderLowLife)) != 0 ? 1f : 0f;
                        WriteRoleFlags(actFeats, af, tRoles);
                    }
                }
                actDst[a] = (byte)dstTok;
                actFeats[af + ExplicitDestinationFeature] = cid == own.Leader.EntityId ? 1f : 0f;
            }
        }

        return new EncodedObservation(
            cardIndices, padMask, feats, ownDeckBag, obsOppBag, (byte)foeClanIdx,
            actCount, actKind, actSrc, actDst, actFeats, actValid);
    }

    /// <summary>
    /// 预选阶段（PreAction）没有 VM 帧可查，改为按卡面 AST 定位本次操作会命中的模式分支：[0]
    /// 与 PreChoiceInspector.Walk 的判据保持一致（只认自身能力、只认 Choose 型模式派发），
    /// 保证编码器看到的分支列表和玩家真正会看到的选项一一对应。
    /// </summary>
    /// <remarks>internal 而非 private：BootstrapBeamTeacher 在挂起态给模式候选排序时
    /// 必须复用**同一套**分支解析，否则两份实现会各自漂移（曾导致教师看不到分支、
    /// 三个模式候选同分而恒选第 0 项）。</remarks>
    internal static IReadOnlyList<IReadOnlyList<EffectNode>> ResolvePreActionModeOptions(
        MatchRunner runner, RuntimeEntity sourceEntity, ChoiceKind kind)
    {
        if (kind != ChoiceKind.SelectMode || runner.PreAction is not { } pre) return null;
        if (sourceEntity?.Def == null) return null;

        // 预选阶段卡片仍持有本体定义；若这次是以激奏 / 结晶 / PlayVariant 形态打出，
        // 模式分支写在**替代定义**里，必须按同一套选形逻辑取到真正会被结算的那份 def。
        var def = ResolvePreActionEffectiveDef(runner, sourceEntity, pre);
        if (def?.Abilities == null) return null;

        foreach (var ab in def.Abilities)
        {
            if (ab?.Trigger == null || ab.Body == null) continue;
            bool trigMatch = pre.ActionKind switch
            {
                PlayerActionKind.Evolve => ab.Trigger.Event == CoreEvent.OnEvolve,
                PlayerActionKind.SuperEvolve => ab.Trigger.Event == CoreEvent.OnEvolve || ab.Trigger.Event == CoreEvent.OnSuperEvolve,
                PlayerActionKind.EngageAmulet => ab.Trigger.Event == CoreEvent.OnEngage,
                _ => ab.Trigger.Event == CoreEvent.OnPlay,
            };
            if (!trigMatch) continue;
            if (!EvalPreActionCondition(runner, sourceEntity, ab.Condition)) continue;
            var found = FindFirstChooseMode(runner, sourceEntity, ab.Body, 0);
            if (found != null) return found.Options;
        }
        return null;
    }

    /// <summary>按 PreAction 的实际打法（本体 / 变体 / 激奏 / 结晶）取到真正会被结算的卡面定义。</summary>
    private static CardDef ResolvePreActionEffectiveDef(MatchRunner runner, RuntimeEntity card, PreActionSession pre)
    {
        if (pre.PlayVariantId > 0 && runner.State.CardDefOf(pre.PlayVariantId) is { } variantDef)
            return variantDef;
        if (pre.ActionKind != PlayerActionKind.PlayCard) return card.Def;
        var state = runner.State;
        var turns = new TurnRunner(state, state.Schema);
        try
        {
            var quote = turns.PlayCost(card.PlayerId, card);
            int ppNow = state.ReadCounter(card.PlayerId, state.Schema.Counter("pp"))
                        + state.Players[card.PlayerId].BonusPp;
            bool boardFull = state.Players[card.PlayerId].Board.Count >= state.Rules.MaxBoardSize;
            var alt = turns.SelectAlternatePlayForm(card, ppNow, quote.Cost, boardFull);
            return alt ?? card.Def;
        }
        catch { return card.Def; }
    }

    /// <summary>保守求值能力级条件：无法判定时按「成立」处理，宁可多给分支特征也不凭空丢整段。</summary>
    private static bool EvalPreActionCondition(MatchRunner runner, RuntimeEntity card, BoolExpr cond)
    {
        if (cond == null) return true;
        try
        {
            var scope = new VmScope
            {
                Owner = ZoneScope.Self,
                Controller = card.PlayerId,
                Source = EntityRef.From(card),
                Trigger = EntityRef.From(card),
            };
            return new VmEval(runner.State).EvalBool(cond, scope);
        }
        catch { return true; }
    }

    private static BranchModeNode FindFirstChooseMode(
        MatchRunner runner, RuntimeEntity card, IReadOnlyList<EffectNode> body, int depth)
    {
        if (body == null || depth > 6) return null;
        foreach (var node in body)
        {
            switch (node)
            {
                case BranchModeNode bm when bm.Kind == ModeDispatchKind.Choose && bm.Options is { Count: > 0 }:
                    return bm;
                case BranchModeNode bm2 when bm2.Options != null:
                    foreach (var opt in bm2.Options)
                        if (FindFirstChooseMode(runner, card, opt, depth + 1) is { } nested) return nested;
                    break;
                case ConditionalNode cond:
                {
                    // 必须按当前局面真实求值：爆能强化 / 连击 / 奥义等条件下 Then 与 Else 的
                    // 抉择语义完全不同，静态取 Then 会把特征张冠李戴。
                    bool takeThen = EvalPreActionCondition(runner, card, cond.Condition);
                    var branch = takeThen ? cond.Then : cond.Else;
                    if (FindFirstChooseMode(runner, card, branch, depth + 1) is { } sub) return sub;
                    // 另一支也找一遍：条件在预选期可能不可判（例如依赖本次打出才写入的计数器）。
                    var other = takeThen ? cond.Else : cond.Then;
                    if (FindFirstChooseMode(runner, card, other, depth + 1) is { } fb) return fb;
                    break;
                }
                case LoopNode lp when lp.Body != null:
                    if (FindFirstChooseMode(runner, card, lp.Body, depth + 1) is { } loopSub) return loopSub;
                    break;
            }
        }
        return null;
    }

    private (double Aid, double Harm, int AoeDmg, int SingleDmg, int HealAmt, int SpawnCardId) AnalyzeModeBranch(
        BattleState s, int viewer, RuntimeEntity source, IEnumerable<EffectNode> nodes)
    {
        var ids = Symbols(s.Schema);
        double aid = 0, harm = 0;
        int aoeDmg = 0, singleDmg = 0, healAmt = 0, spawnCardId = 0;

        var scope = new VmScope
        {
            Owner = ZoneScope.Self,
            Controller = viewer,
            Source = source != null ? EntityRef.From(source) : default,
            Trigger = source != null ? EntityRef.From(source) : default,
        };
        var own = s.Players[viewer];

        bool ResourcePayable(ModifyCounterNode mc)
        {
            // 只处理「消耗类」计数器：不足即整支不可行。
            string name = mc.Counter.Name ?? "";
            if (mc.Op is not (CounterOp.SpendEarthRite or CounterOp.SpendNecromancy
                or CounterOp.SpendPlayPoints or CounterOp.SpendEvolutionPoints)) return true;
            int need = mc.Delta is { Op: NumOp.Const } d ? Math.Max(0, d.Value) : 1;
            int have = name switch
            {
                "earth_sigil" => s.ReadCounter(viewer, ids.EarthSigilCounter),
                "shadow" => s.ReadCounter(viewer, ids.ShadowCounter),
                "pp" => s.ReadCounter(viewer, ids.PpCounter) + own.BonusPp,
                "ep" => s.ReadCounter(viewer, ids.EpCounter),
                "sep" => s.ReadCounter(viewer, ids.SepCounter),
                _ => int.MaxValue,
            };
            return have >= need;
        }

        foreach (var n in nodes ?? Enumerable.Empty<EffectNode>())
        {
            if (n == null) continue;
            // 条件不成立的分支不产生收益（不可判时保守按成立，与 FindFirstChooseMode 同策）。
            if (n.If != null && !EvalBoolSafe(s, scope, n.If)) continue;

            switch (n)
            {
                case ModifyCounterNode mc:
                    if (!ResourcePayable(mc))
                        return (aid, harm, aoeDmg, singleDmg, healAmt, spawnCardId);   // 支付失败：后续效果全不生效
                    if (mc.Delta is not { Op: NumOp.Const, Value: < 0 })
                        aid += 1.4;
                    break;

                case DealDamageNode d:
                {
                    int dv = EvalNumSafe(s, scope, d.Amount, fallback: 3);
                    harm += dv * 0.8;
                    bool hitsFoeBoard = d.Target == null
                        || (d.Target.Owner != ZoneScope.Self && d.Target.Zone == ZoneRef.Board);
                    if (!hitsFoeBoard) break;      // 打主战者 / 打自己：不算解场
                    bool isAll = d.Target?.Mode == SelectMode.All && !d.IsSplit;
                    if (isAll) aoeDmg = Math.Max(aoeDmg, dv);
                    else singleDmg = Math.Max(singleDmg, dv);
                    break;
                }

                case RestoreLifeNode r:
                {
                    int rv = EvalNumSafe(s, scope, r.Amount, fallback: 3);
                    aid += rv * 0.6;
                    // 只有能落到主战者身上的回血才算苟活线；给随从回血只计入 aid。
                    bool healsLeader = r.Target == null
                        || (r.Target.Owner != ZoneScope.Opponent
                            && (r.Target.Zone == ZoneRef.Leader || r.Target.IncludeLeader));
                    if (healsLeader) healAmt += rv;
                    break;
                }

                case MoveZoneNode m when m.IsDestroy || m.ToZone == ZoneRef.Banished:
                    harm += 3.0;
                    break;
                case MoveZoneNode m when m.ToZone == ZoneRef.Hand:
                    if (m.Target?.Owner == ZoneScope.Opponent)
                        harm += 2.2;
                    else
                        aid += 2.2;
                    break;
                case MoveZoneNode m when m.ToZone == ZoneRef.Board:
                    aid += 2.2;
                    break;
                case SpawnCardNode spNode:
                    aid += 2.0;
                    if (spawnCardId == 0 && spNode.CardId > 0) spawnCardId = spNode.CardId;
                    break;
                case ModifyStatsNode ms:
                    if (ms.Target?.Owner == ZoneScope.Opponent) harm += 1.8;
                    else aid += 1.8;
                    break;
                case ModifyKeywordNode mk:
                    if (mk.Target?.Owner == ZoneScope.Opponent) harm += 1.6;
                    else aid += 1.6;
                    break;
                case EvolveNode:
                    aid += 2.4;
                    break;
                case TransformNode tf:
                    if (tf.Target?.Owner == ZoneScope.Opponent)
                        harm += 2.8;
                    else
                        aid += 2.0;
                    break;
                case ModifyCostNode mc:
                    if (mc.Value is { Op: NumOp.Const, Value: > 0 } && mc.Op == CostModOp.Add)
                        harm += 1.4;
                    else
                        aid += 1.6;
                    break;

                case ConditionalNode cond:
                {
                    // 按当前真实局面求值，只递归真正会走到的那一支。
                    bool takeThen = EvalBoolSafe(s, scope, cond.Condition);
                    var sub = AnalyzeModeBranch(s, viewer, source, takeThen ? cond.Then : cond.Else);
                    aid += sub.Aid;
                    harm += sub.Harm;
                    aoeDmg = Math.Max(aoeDmg, sub.AoeDmg);
                    singleDmg = Math.Max(singleDmg, sub.SingleDmg);
                    healAmt += sub.HealAmt;
                    if (spawnCardId == 0 && sub.SpawnCardId > 0) spawnCardId = sub.SpawnCardId;
                    break;
                }

                case LoopNode lp when lp.Count is { Op: NumOp.Const, Value: > 0 and <= 10 } lc:
                {
                    for (int k = 0; k < lc.Value; k++)
                    {
                        var sub = AnalyzeModeBranch(s, viewer, source, lp.Body);
                        aid += sub.Aid;
                        harm += sub.Harm;
                        aoeDmg = Math.Max(aoeDmg, sub.AoeDmg);
                        singleDmg = Math.Max(singleDmg, sub.SingleDmg);
                        healAmt += sub.HealAmt;
                        if (spawnCardId == 0 && sub.SpawnCardId > 0) spawnCardId = sub.SpawnCardId;
                    }
                    break;
                }
            }
        }
        return (aid, harm, aoeDmg, singleDmg, healAmt, spawnCardId);
    }

    /// <summary>条件求值：不可判（缺上下文/求值异常）时保守按成立，避免误删整段特征。</summary>
    private static bool EvalBoolSafe(BattleState s, VmScope scope, BoolExpr cond)
    {
        if (cond == null) return true;
        try { return new VmEval(s).EvalBool(cond, scope); }
        catch { return true; }
    }

    /// <summary>267.md P1-3：数值表达式安全求值，常量直接返回，动态表达式走 VmEval 并在异常时回退。</summary>
    private static int EvalNumSafe(BattleState s, VmScope scope, NumExpr expr, int fallback)
    {
        if (expr == null) return fallback;
        if (expr.Op == NumOp.Const) return expr.Value;
        try { return new VmEval(s).EvalNum(expr, scope); }
        catch { return fallback; }
    }

    private static float Symlog(float v) => MathF.Sign(v) * MathF.Log(1f + MathF.Abs(v)) / 3.5f;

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
            HashSet<int> maskedZeroShotCardIds,
            int reserveSlots = 0,
            (TurnRunner.HandPlayMode Mode, int Cost)[] handPresentation = null,
            (int VisibleDamage, int MinFaceDamage, int WardLife, int DamageIgnoringWard, bool HasCombatImmuneWard)? boardThreat = null)
    {
        var ids = Symbols(s.Schema);
        var own = s.Players[viewer];
        var foe = s.Players[1 - viewer];

        var cardIndices = new short[MaxEntityTokens];
        Array.Fill(cardIndices, (short)-1);
        var padMask = new bool[MaxEntityTokens];
        Array.Fill(padMask, true);
        var feats = new float[MaxEntityTokens * EntityFeatureDim];
        var entityIdToToken = new Dictionary<int, int>(36);

        string ownClanName = own.Leader?.Def?.Clan.Name ?? "中立";
        int ownClanIdx = Math.Max(0, Array.FindIndex(CanonicalClans, x => string.Equals(x, ownClanName, StringComparison.OrdinalIgnoreCase)));

        // Token 0: [CLS_GLOBAL]
        padMask[0] = false;
        feats[0] = 1f;
        feats[1] = Math.Min(20, s.PlayerTurnNumber(viewer)) / 10f;
        feats[2] = s.FirstPlayer == viewer ? 1f : 0f;
        feats[3] = own.Leader.Life / 20f;
        feats[4] = foe.Leader.Life / 20f;
        feats[5] = (s.ReadCounter(viewer, ids.PpCounter) + own.BonusPp) / 10f;
        feats[6] = s.ReadCounter(viewer, ids.MaxPpCounter) / 10f;
        feats[7] = s.ReadCounter(1 - viewer, ids.MaxPpCounter) / 10f;
        feats[8] = s.ReadCounter(viewer, ids.EpCounter) / 2f;
        feats[9] = s.ReadCounter(viewer, ids.SepCounter) / 2f;
        feats[10] = s.ReadCounter(1 - viewer, ids.EpCounter) / 2f;
        feats[11] = s.ReadCounter(1 - viewer, ids.SepCounter) / 2f;
        feats[12] = Symlog(s.ReadCounter(viewer, ids.ComboCounter));
        feats[13] = Symlog(s.ReadCounter(viewer, ids.ShadowCounter));
        feats[14] = Symlog(s.ReadCounter(viewer, ids.RallyCounter));
        feats[15] = Symlog(s.ReadCounter(viewer, ids.EarthSigilCounter));
        feats[16] = own.Deck.Count / 40f;
        feats[17] = foe.Deck.Count / 40f;
        feats[18] = own.Hand.Count / 9f;
        feats[19] = foe.Hand.Count / 9f;
        feats[20] = s.IsEvolveUnlocked(viewer) && !own.ManualEvolvedThisTurn && s.ReadCounter(viewer, ids.EpCounter) > 0 ? 1f : 0f;
        feats[21] = s.IsSuperEvolveUnlocked(viewer) && !own.ManualEvolvedThisTurn && s.ReadCounter(viewer, ids.SepCounter) > 0 ? 1f : 0f;
        feats[22] = s.HasEffectiveKeyword(foe.Leader, ids.BarrierKeyword) ? 1f : 0f;
        bool canUseExtraPp = s.ActivePlayer == viewer && s.Rules.EnableExtraPpForSecondPlayer
            && viewer != s.FirstPlayer
            && !own.UsedExtraPpThisTurn
            && (s.PlayerTurnNumber(viewer) <= s.Rules.ExtraPpEarlyPhaseLastTurn ? !own.UsedEarlyExtraPp : !own.UsedLateExtraPp);
        feats[23] = canUseExtraPp ? 1f : 0f;
        feats[24] = phaseCode / 2f;
        feats[25] = ownClanIdx / 7f;
        // V3 扩展全局特征（槽 30..37）：敌方核心资源计数（symlog 防截断）、双方上限血量、己方主战者圣盾与敌方进化解锁
        feats[30] = Symlog(s.ReadCounter(1 - viewer, ids.ShadowCounter));
        feats[31] = Symlog(s.ReadCounter(1 - viewer, ids.RallyCounter));
        feats[32] = Symlog(s.ReadCounter(1 - viewer, ids.EarthSigilCounter));
        feats[33] = Symlog(s.ReadCounter(1 - viewer, ids.ComboCounter));
        feats[34] = own.Leader.MaxLife / 20f;
        feats[35] = foe.Leader.MaxLife / 20f;
        feats[36] = s.HasEffectiveKeyword(own.Leader, ids.BarrierKeyword) ? 1f : 0f;
        if (runner != null)
        {
            bool foeImmuneCombatFace = s.HasEffectiveKeyword(foe.Leader, ids.ImmuneDamageKeyword)
                || s.HasEffectiveKeyword(foe.Leader, ids.ImmuneCombatDamageKeyword);
            bool foeImmuneAbilityFace = s.HasEffectiveKeyword(foe.Leader, ids.ImmuneDamageKeyword);
            bool hasFoeDamageCap = foe.Leader.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int fCap);
            bool foeBlocked = foeImmuneCombatFace || (hasFoeDamageCap && fCap <= 0);
            (int VisibleDamage, int MinFaceDamage, int WardLife, int DamageIgnoringWard, bool HasCombatImmuneWard) threat;
            if (boardThreat.HasValue)
            {
                threat = boardThreat.Value;
            }
            else
            {
                // 267.md P1-3：EncodeStateOnly 路径同样计算 EffectiveFaceDamage，与主阶段 feats[38] 口径完全对齐
                var foeMods = s.QueryDamageModifiers(foe.Leader).ToList();
                int EvalEffectiveFaceDamage(int rawDmg, DamageSourceMask srcMask)
                {
                    if (rawDmg <= 0) return 0;
                    bool immune = (srcMask & DamageSourceMask.Combat) != 0 ? foeImmuneCombatFace : foeImmuneAbilityFace;
                    if (immune) return 0;
                    int dealt = rawDmg;
                    if (foeMods.Count > 0)
                    {
                        var eval = new VmEval(s);
                        for (int mi = 0; mi < foeMods.Count; mi++)
                        {
                            var (dm, scope) = foeMods[mi];
                            if (dm.Kind != DamageAuraKind.TakenDelta || (dm.SourceMask & srcMask) == 0) continue;
                            int x;
                            try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }
                            dealt = dm.IsReduction ? dealt - x : dealt + x;
                        }
                        if (dealt <= 0) return 0;
                        for (int mi = 0; mi < foeMods.Count; mi++)
                        {
                            var (dm, scope) = foeMods[mi];
                            if (dm.Kind != DamageAuraKind.TakenCap || (dm.SourceMask & srcMask) == 0) continue;
                            int x;
                            try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }
                            if (x >= 0 && dealt > x) dealt = x;
                        }
                    }
                    if (hasFoeDamageCap) dealt = Math.Min(dealt, Math.Max(0, fCap));
                    return Math.Max(0, dealt);
                }
                threat = EvaluateFaceThreat(s, runner, viewer, effectiveFaceDamage: EvalEffectiveFaceDamage, foeDamageBlocked: foeBlocked);
            }
            bool foeBarrier = s.HasEffectiveKeyword(foe.Leader, ids.BarrierKeyword);
            int minPop = threat.MinFaceDamage != int.MaxValue ? threat.MinFaceDamage : 0;
            int throughWardDmg = threat.HasCombatImmuneWard ? 0 : (threat.DamageIgnoringWard - threat.WardLife - (foeBarrier ? minPop : 0));
            feats[38] = foeBlocked ? 0f : Math.Clamp((float)Math.Max(threat.VisibleDamage, throughWardDmg)
                / Math.Max(1, foe.Leader.Life), 0f, 1.5f);
        }
        feats[37] = s.IsEvolveUnlocked(1 - viewer) ? 1f : 0f;

        // V4.1 公开对局历史与全局计数器（复用 Token 0 空闲槽 26..29, 39..51；零增维、严格遵守战争迷雾）
        static int CountKind(List<EntitySnapshot> list, CardKind kind)
        {
            int n = 0;
            for (int i = 0; i < list.Count; i++)
                if (list[i].Kind == kind) n++;
            return n;
        }
        // 267.md P1-3：将主战者减伤/伤害上限从 1 bit 细化为连续强度 [0, 1]（免伤=1.0、交战免伤=0.75、上限/减伤按强度分级）
        float LeaderDamageProtectionStrength(RuntimeEntity leader)
        {
            if (leader == null) return 0f;
            if (s.HasEffectiveKeyword(leader, ids.ImmuneDamageKeyword)) return 1.0f;
            float best = s.HasEffectiveKeyword(leader, ids.ImmuneCombatDamageKeyword) ? 0.75f : 0f;
            if (leader.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int cap))
            {
                if (cap <= 0) return 1.0f;
                best = Math.Max(best, Math.Clamp(0.70f / (1f + 0.25f * cap), 0.15f, 0.70f));
            }
            foreach (var (dm, scope) in s.QueryDamageModifiers(leader))
            {
                if (dm.Kind == DamageAuraKind.TakenCap)
                {
                    int cVal = EvalNumSafe(s, scope, dm.Amount, fallback: 3);
                    if (cVal <= 0) return 1.0f;
                    best = Math.Max(best, Math.Clamp(0.70f / (1f + 0.25f * cVal), 0.15f, 0.70f));
                }
                else if (dm.Kind == DamageAuraKind.TakenDelta && dm.IsReduction)
                {
                    int rVal = EvalNumSafe(s, scope, dm.Amount, fallback: 1);
                    best = Math.Max(best, Math.Clamp(0.15f + 0.10f * Math.Min(rVal, 5), 0.15f, 0.65f));
                }
            }
            return best;
        }

        feats[26] = Symlog(s.ReadCounter(viewer, ids.EvolveCountCounter));
        feats[27] = Symlog(s.ReadCounter(1 - viewer, ids.EvolveCountCounter));
        feats[28] = Symlog(own.PlayedSnapshotsThisTurn.Count);
        feats[29] = Symlog(own.DestroyedThisMatch.Count);
        feats[39] = Symlog(foe.DestroyedThisMatch.Count);
        feats[40] = Symlog(own.EnteredThisMatch.Count);
        feats[41] = Symlog(foe.EnteredThisMatch.Count);
        feats[42] = Symlog(own.LeftThisMatch.Count);
        feats[43] = Symlog(foe.LeftThisMatch.Count);
        feats[44] = Symlog(own.Banished.Count);
        feats[45] = Symlog(foe.Banished.Count);
        feats[46] = Symlog(CountKind(own.PlayedSnapshotsThisMatch, CardKind.Spell));
        feats[47] = Symlog(CountKind(foe.PlayedSnapshotsThisMatch, CardKind.Spell));
        feats[48] = Symlog(own.DestroyedThisTurn.Count);
        feats[49] = Symlog(own.DestroyedLastOpponentTurn.Count);
        feats[50] = LeaderDamageProtectionStrength(own.Leader);
        feats[51] = LeaderDamageProtectionStrength(foe.Leader);
        entityIdToToken[own.Leader.EntityId] = 0;

        // 统计双方 DestroyedThisMatch 随从费用桶 (1..8+)，精确支持 Reanimate(X) 与破坏轴决策
        Span<int> ownReanimateBuckets = stackalloc int[8];
        int ownDestroyedFollowers = 0, ownDestroyedAmulets = 0;
        for (int i = 0; i < own.DestroyedThisMatch.Count; i++)
        {
            var snap = own.DestroyedThisMatch[i];
            if (snap.Kind == CardKind.Follower)
            {
                ownDestroyedFollowers++;
                int cost = snap.Def != null ? snap.Def.BaseCost : snap.Cost;
                ownReanimateBuckets[Math.Clamp(cost, 0, 7)]++;
            }
            else if (snap.Kind == CardKind.Amulet)
                ownDestroyedAmulets++;
        }
        Span<int> foeReanimateBuckets = stackalloc int[8];
        int foeDestroyedFollowers = 0, foeDestroyedAmulets = 0;
        for (int i = 0; i < foe.DestroyedThisMatch.Count; i++)
        {
            var snap = foe.DestroyedThisMatch[i];
            if (snap.Kind == CardKind.Follower)
            {
                foeDestroyedFollowers++;
                int cost = snap.Def != null ? snap.Def.BaseCost : snap.Cost;
                foeReanimateBuckets[Math.Clamp(cost, 0, 7)]++;
            }
            else if (snap.Kind == CardKind.Amulet)
                foeDestroyedAmulets++;
        }

        // Token 1: [FOE_LEADER_TARGET_TOKEN]（复用空闲槽 5..21, 23..30 编码敌方公开历史细分、唤灵费用桶与专项计数器）
        padMask[1] = false;
        int o1 = EntityFeatureDim;
        feats[o1 + 0] = 2f;
        feats[o1 + 3] = foe.Leader.Life / 20f;
        feats[o1 + 4] = own.Leader.Life / 20f;
        for (int b = 0; b < 8; b++) feats[o1 + 5 + b] = Symlog(foeReanimateBuckets[b]);
        feats[o1 + 13] = Symlog(foe.PlayedSnapshotsThisMatch.Count);
        feats[o1 + 14] = Symlog(foeDestroyedFollowers);
        feats[o1 + 15] = Symlog(foeDestroyedAmulets);
        feats[o1 + 16] = Symlog(foe.Cemetery.Count);
        feats[o1 + 17] = Symlog(s.ReadCounter(1 - viewer, ids.EvolutionsThisTurnCounter));
        feats[o1 + 18] = Symlog(s.ReadCounter(1 - viewer, ids.EarthRiteCountCounter));
        feats[o1 + 19] = Symlog(s.ReadCounter(1 - viewer, ids.NecromancyTotalCounter));
        feats[o1 + 20] = Symlog(s.ReadCounter(1 - viewer, ids.BurialRiteCounter));
        feats[o1 + 21] = Symlog(s.ReadCounter(1 - viewer, ids.FaithCounter));
        feats[o1 + 22] = s.HasEffectiveKeyword(foe.Leader, ids.BarrierKeyword) ? 1f : 0f;
        feats[o1 + 23] = Symlog(s.ReadCounter(1 - viewer, ids.WrathCounter));
        feats[o1 + 24] = Symlog(s.ReadCounter(1 - viewer, ids.BounceCountCounter));
        feats[o1 + 25] = Symlog(s.ReadCounter(1 - viewer, ids.CardsDiscardedByAbilityCounter) + foe.DiscardedThisTurn.Count);
        feats[o1 + 26] = Symlog(s.ReadCounter(1 - viewer, ids.LeaderDamagedThisTurnCounter));
        feats[o1 + 27] = Symlog(s.ReadCounter(1 - viewer, ids.LeaderHealedThisTurnCounter));
        feats[o1 + 28] = Symlog(s.ReadCounter(1 - viewer, ids.SpentPpThisMatchCounter));
        feats[o1 + 29] = (foe.Deck.Count % 2 == 0) ? 1f : 0f;
        feats[o1 + 30] = Symlog(foe.FusedSnapshotsThisMatch.Count);
        // V5 补齐核心全局胜负信号：是否己方回合、对手当前可用 PP、对手超进化解锁
        feats[o1 + 31] = s.ActivePlayer == viewer ? 1f : 0f;
        feats[o1 + 32] = (s.ReadCounter(1 - viewer, ids.PpCounter) + foe.BonusPp) / 10f;
        feats[o1 + 33] = s.IsSuperEvolveUnlocked(1 - viewer) ? 1f : 0f;
        // 补齐敌方暗置 ExArea 总张数与敌方剩余场面空位（公开信息，零新增实体槽）
        feats[o1 + 35] = Math.Clamp(foe.ExArea.Count / 5f, 0f, 1.5f);
        feats[o1 + 36] = Math.Max(0, 5 - foe.Board.Count) / 5f;
        WriteExtraPp(1 - viewer, o1);
        entityIdToToken[foe.Leader.EntityId] = 1;

        // Token 2: [MY_DECK_CTX]（复用空闲槽 1..25 编码己方公开历史细分、唤灵费用桶与专项计数器）
        padMask[2] = false;
        int o2 = 2 * EntityFeatureDim;
        feats[o2 + 0] = 3f;
        for (int b = 0; b < 8; b++) feats[o2 + 1 + b] = Symlog(ownReanimateBuckets[b]);
        feats[o2 + 9] = Symlog(own.PlayedSnapshotsThisMatch.Count);
        feats[o2 + 10] = Symlog(ownDestroyedFollowers);
        feats[o2 + 11] = Symlog(ownDestroyedAmulets);
        feats[o2 + 12] = Symlog(own.Cemetery.Count);
        feats[o2 + 13] = Symlog(s.ReadCounter(viewer, ids.EvolutionsThisTurnCounter));
        feats[o2 + 14] = Symlog(s.ReadCounter(viewer, ids.EarthRiteCountCounter));
        feats[o2 + 15] = Symlog(s.ReadCounter(viewer, ids.NecromancyTotalCounter));
        feats[o2 + 16] = Symlog(s.ReadCounter(viewer, ids.BurialRiteCounter));
        feats[o2 + 17] = Symlog(s.ReadCounter(viewer, ids.FaithCounter));
        feats[o2 + 18] = Symlog(s.ReadCounter(viewer, ids.WrathCounter));
        feats[o2 + 19] = Symlog(s.ReadCounter(viewer, ids.BounceCountCounter));
        feats[o2 + 20] = Symlog(s.ReadCounter(viewer, ids.CardsDiscardedByAbilityCounter) + own.DiscardedThisTurn.Count);
        feats[o2 + 21] = Symlog(s.ReadCounter(viewer, ids.LeaderDamagedThisTurnCounter));
        feats[o2 + 22] = Symlog(s.ReadCounter(viewer, ids.LeaderHealedThisTurnCounter));
        feats[o2 + 23] = Symlog(s.ReadCounter(viewer, ids.SpentPpThisMatchCounter));
        feats[o2 + 24] = (own.Deck.Count % 2 == 0) ? 1f : 0f;
        feats[o2 + 25] = Symlog(own.FusedSnapshotsThisMatch.Count);
        feats[o2 + 29] = s.ActivePlayer == viewer ? 1f : 0f;
        feats[o2 + 30] = Math.Max(0, 5 - own.Board.Count) / 5f;
        WriteExtraPp(viewer, o2);

        void WriteExtraPp(int player, int offset)
        {
            if (!s.Rules.EnableExtraPpForSecondPlayer || player == s.FirstPlayer) return;
            var p = s.Players[player];
            bool earlyTurn = s.PlayerTurnNumber(player) <= s.Rules.ExtraPpEarlyPhaseLastTurn;
            bool earlyAvailable = earlyTurn && !p.UsedEarlyExtraPp;
            bool lateRemaining = !p.UsedLateExtraPp;
            feats[offset + EarlyExtraPpFeature] = earlyAvailable ? 1f : 0f;
            feats[offset + LateExtraPpFeature] = lateRemaining ? 1f : 0f;
            feats[offset + AvailableExtraPpFeature] = s.ActivePlayer == player && !p.UsedExtraPpThisTurn
                && (earlyTurn ? earlyAvailable : lateRemaining) ? 1f : 0f;
        }

        int cursor = 3;
        int availPp = s.ReadCounter(viewer, ids.PpCounter) + own.BonusPp;
        WriteCemeterySummary(own, CemeteryFeatureStart);
        WriteCemeterySummary(foe, CemeteryFeatureStart + 2);

        void WriteCemeterySummary(PlayerState player, int offset)
        {
            // 按真实唤灵池 DestroyedThisMatch（与上方唤灵费用桶口径严格一致）挑最高费的 2 张随从；
            // 墓地摘要在 Python/SIMD 中仅查纯 ast_only_emb，无 ID 残差泄露风险，保留零样本留出卡的 AST 语义。
            int firstCardId = 0, secondCardId = 0;
            int firstCost = -1, secondCost = -1;
            foreach (var snap in player.DestroyedThisMatch)
            {
                if (snap.Kind != CardKind.Follower) continue;
                int cid = snap.BaseCardId > 0 ? snap.BaseCardId : snap.CardId;
                int cost = snap.Def != null ? snap.Def.BaseCost : snap.Cost;
                if (cid <= 0) continue;
                if (cost > firstCost || (cost == firstCost && cid < firstCardId))
                {
                    if (cid != firstCardId)
                    {
                        secondCardId = firstCardId;
                        secondCost = firstCost;
                    }
                    firstCardId = cid;
                    firstCost = cost;
                }
                else if (cid != firstCardId && (cost > secondCost || (cost == secondCost && cid < secondCardId)))
                {
                    secondCardId = cid;
                    secondCost = cost;
                }
            }
            if (firstCardId > 0 && _cardIdToIdx.TryGetValue(firstCardId, out int idx1))
                feats[offset] = idx1 + 1;
            if (secondCardId > 0 && _cardIdToIdx.TryGetValue(secondCardId, out int idx2))
                feats[offset + 1] = idx2 + 1;
        }

        for (int handIndex = 0; handIndex < own.Hand.Count; handIndex++)
        {
            var h = own.Hand[handIndex];
            if (cursor >= MaxEntityTokens) break;
            WriteVisibleEntityToken(s, h, viewer, cursor, zoneCode: 4f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats, runner, handPresentation?[handIndex]);
            entityIdToToken[h.EntityId] = cursor++;
        }

        var foeSlots = handTracker?.SnapshotHandViews(s, runner?.IsWaitingForInput == true && runner.PreAction == null);
        for (int i = 0; i < foe.Hand.Count && cursor < MaxEntityTokens; i++)
        {
            var fh = foe.Hand[i];
            padMask[cursor] = false;
            int off = cursor * EntityFeatureDim;
            feats[off + 0] = 5f;
            feats[off + 1] = -1f;
            var sv = foeSlots != null && i < foeSlots.Length ? foeSlots[i] : null;
            int knownDefIdx = -1;
            if (fh.IsRevealed && fh.Def != null && _cardIdToIdx.TryGetValue(fh.Def.CardId, out int rIdx))
            {
                cardIndices[cursor] = MapCardIdx(fh.Def.CardId, rIdx, maskedZeroShotCardIds);
                knownDefIdx = rIdx;
            }
            else if (sv?.KnownCardId is { } knownCid && _cardIdToIdx.TryGetValue(knownCid, out int kIdx))
            {
                cardIndices[cursor] = MapCardIdx(knownCid, kIdx, maskedZeroShotCardIds);
                knownDefIdx = kIdx;
            }
            else
                cardIndices[cursor] = -1;

            if (fh.IsRevealed && fh.Def != null)
            {
                int effCost = Math.Clamp(s.EffectiveCost(fh), 0, 20);
                feats[off + 2] = effCost / 10f;
                feats[off + 3] = Math.Clamp((fh.Def.BaseCost - effCost) / 10f, -1f, 2f);
                feats[off + 4] = Math.Clamp(fh.Attack / 10f, 0f, 3f);
                feats[off + 5] = Math.Clamp(fh.Life / 10f, 0f, 3f);
                feats[off + 6] = Math.Clamp(fh.MaxLife / 10f, 0f, 3f);
                feats[off + 7] = fh.Def.Kind == CardKind.Follower ? 1f : 0f;
                feats[off + 8] = fh.Def.Kind == CardKind.Spell ? 1f : 0f;
                feats[off + 9] = fh.Def.Kind == CardKind.Amulet ? 1f : 0f;
                feats[off + 20] = Symlog(s.ReadEntityCounter(fh, ids.SpellboostCounter));
                feats[off + 21] = Math.Min(6, s.ReadEntityCounter(fh, ids.FuseCountCounter)) / 4f;
                feats[off + 48] = Symlog(s.ReadEntityCounter(fh, ids.XCounter));
            }
            else if (knownDefIdx >= 0 && knownDefIdx < _idxToDef.Length)
            {
                // V5: 公开追踪已知卡号（回手/检索/衍生）补齐基础费/攻/血/卡种（严格不读隐藏动态状态）
                var kDef = _idxToDef[knownDefIdx];
                feats[off + 2] = Math.Clamp(kDef.BaseCost, 0, 20) / 10f;
                feats[off + 4] = Math.Clamp(kDef.BaseAttack / 10f, 0f, 3f);
                feats[off + 5] = Math.Clamp(kDef.BaseLife / 10f, 0f, 3f);
                feats[off + 6] = Math.Clamp(kDef.BaseLife / 10f, 0f, 3f);
                feats[off + 7] = kDef.Kind == CardKind.Follower ? 1f : 0f;
                feats[off + 8] = kDef.Kind == CardKind.Spell ? 1f : 0f;
                feats[off + 9] = kDef.Kind == CardKind.Amulet ? 1f : 0f;
            }

            feats[off + 24] = Math.Min(10, sv?.TurnsHeld ?? 0) / 8f;
            feats[off + 25] = (sv?.KeptInMulligan ?? false) ? 1f : 0f;
            feats[off + 26] = Symlog(sv?.SpellboostCountReceived ?? 0);
            feats[off + 27] = Math.Min(6, sv?.FuseCountOnSlot ?? 0) / 4f;
            // 264.md §3.2.5：利用空闲槽 28/29 拆分衍生牌(非牌库)与牌库检索，避免与回手混在槽 32
            feats[off + 28] = (sv?.Origin == HandSlotOrigin.Generated) ? 1f : 0f;
            feats[off + 29] = (sv?.Origin == HandSlotOrigin.TutoredFromDeck) ? 1f : 0f;
            // V3 暗手槽位扩展读牌信号（槽 30..33，自动进入 OpponentBeliefNet bel_slot_feat）
            feats[off + 30] = Math.Clamp(handTracker?.LastOpponentUnspentPp ?? 0, 0, 10) / 10f;
            feats[off + 31] = (sv?.Origin == HandSlotOrigin.MulliganDrawn) ? 1f : 0f;
            feats[off + 32] = sv?.Origin is HandSlotOrigin.Generated or HandSlotOrigin.TutoredFromDeck or HandSlotOrigin.BouncedKnown ? 1f : 0f;
            feats[off + 33] = Symlog(foe.Cemetery.Count);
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
        // 232.md 维度1 修复：显式编入己方 ExArea 与敌方已明牌 ExArea，避免 ExArea 出牌源退化为 [CLS_GLOBAL]
        foreach (var ex in own.ExArea)
        {
            if (cursor >= MaxEntityTokens) break;
            WriteVisibleEntityToken(s, ex, viewer, cursor, zoneCode: 10f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats, runner);
            entityIdToToken[ex.EntityId] = cursor++;
        }
        foreach (var ex in foe.ExArea)
        {
            if (cursor >= MaxEntityTokens) break;
            if (!ex.IsRevealed) continue;
            WriteVisibleEntityToken(s, ex, viewer, cursor, zoneCode: 13f, availPp, maskedZeroShotCardIds, cardIndices, padMask, feats, runner);
            entityIdToToken[ex.EntityId] = cursor++;
        }

        // V3 公开动作历史事件 Token（最近 4 张己方出牌 + 最近 4 张敌方出牌，严格仅读公开 PlayedSnapshotsThisMatch）
        void WriteHistoryTokens(PlayerState ps, bool isOwn, float zoneCode, int maxCount)
        {
            var snaps = ps.PlayedSnapshotsThisMatch;
            if (snaps == null || snaps.Count == 0) return;
            var thisTurnSet = new HashSet<int>();
            if (ps.PlayedSnapshotsThisTurn != null)
            {
                for (int t = 0; t < ps.PlayedSnapshotsThisTurn.Count; t++)
                    thisTurnSet.Add(ps.PlayedSnapshotsThisTurn[t].EntityId);
            }
            int written = 0;
            for (int i = snaps.Count - 1; i >= 0 && written < maxCount && cursor < MaxEntityTokens; i--)
            {
                var snap = snaps[i];
                if (snap == null) continue;
                int baseCid = snap.BaseCardId > 0 ? snap.BaseCardId : snap.CardId;
                int off = cursor * EntityFeatureDim;
                padMask[cursor] = false;
                if (_cardIdToIdx.TryGetValue(baseCid, out int cIdx))
                    cardIndices[cursor] = MapCardIdx(baseCid, cIdx, maskedZeroShotCardIds);
                else if (_cardIdToIdx.TryGetValue(snap.CardId, out int sIdx))
                    cardIndices[cursor] = MapCardIdx(snap.CardId, sIdx, maskedZeroShotCardIds);
                else
                    cardIndices[cursor] = -1;

                feats[off + 0] = zoneCode;
                feats[off + 1] = isOwn ? 1f : -1f;
                feats[off + 2] = Math.Clamp(snap.Cost, 0, 12) / 10f;
                feats[off + 3] = Math.Clamp(snap.Attack, 0, 15) / 10f;
                feats[off + 4] = Math.Clamp(snap.Life, 0, 15) / 10f;
                feats[off + 5] = (float)snap.Kind / 4f;
                feats[off + 6] = snap.PlayedWithEnhance ? 1f : 0f;
                feats[off + 7] = snap.IsEvolved ? 1f : 0f;
                feats[off + 8] = snap.IsSuperEvolved ? 1f : 0f;
                feats[off + 9] = (written + 1f) / 4f;
                feats[off + 10] = thisTurnSet.Contains(snap.EntityId) ? 1f : 0f;
                feats[off + 11] = snap.IsOriginFromDeck ? 1f : 0f;
                cursor++;
                written++;
            }
        }
        // 保底至少保留最近 2+2 槽公开出牌历史，避免 PendingChoice 预留把历史读牌线索彻底挤成 0
        int historyLimit = Math.Min(MaxEntityTokens, Math.Max(cursor + 4, MaxEntityTokens - Math.Clamp(reserveSlots, 0, 20)));
        int ownHistCap = Math.Min(4, Math.Max(0, (historyLimit - cursor + 1) / 2));
        WriteHistoryTokens(own, isOwn: true, zoneCode: 11f, maxCount: ownHistCap);
        WriteHistoryTokens(foe, isOwn: false, zoneCode: 12f, maxCount: Math.Min(4, Math.Max(0, historyLimit - cursor)));

        var ownDeckBag = new byte[NumCards];
        foreach (var d in own.Deck)
            if (d.Def != null && _cardIdToIdx.TryGetValue(d.Def.CardId, out int idx) && ownDeckBag[idx] < 250)
                ownDeckBag[idx]++;

        var obsOppBag = new byte[NumCards];
        int maxCopyCap = Math.Clamp(s.Rules?.MaxCopiesPerCard ?? 3, 1, 3);
        // 235.md P0 战争迷雾修复：严格仅从己方区域与敌方公开区域推断 hasDeckOriginInfo，绝不探测隐藏的 foe.Deck 或暗牌 foe.Hand！
        bool hasDeckOriginInfo = own.Deck.Any(x => x != null && x.IsOriginFromDeck)
            || own.Hand.Any(x => x != null && x.IsOriginFromDeck)
            || foe.Board.Any(x => x != null && x.IsOriginFromDeck)
            || foe.Cemetery.Any(x => x != null && x.IsOriginFromDeck)
            || foe.Banished.Any(x => x != null && x.IsOriginFromDeck)
            || foe.PlayedSnapshotsThisMatch.Any(x => x != null && x.IsOriginFromDeck);
        var seenFoeEntityIds = new HashSet<int>(32);
        for (int i = 0; i < foe.Hand.Count; i++)
        {
            var fh = foe.Hand[i];
            var sv = foeSlots != null && i < foeSlots.Length ? foeSlots[i] : null;
            int? knownDeckCard = sv?.OriginalDeckCardId;
            if (fh.IsRevealed && (!hasDeckOriginInfo || fh.IsOriginFromDeck))
                knownDeckCard = (fh.OriginalDef ?? fh.Def)?.CardId;
            if (knownDeckCard is { } card && _cardIdToIdx.TryGetValue(card, out int idx)
                && !_idxToDef[idx].IsToken && seenFoeEntityIds.Add(fh.EntityId) && obsOppBag[idx] < maxCopyCap)
                obsOppBag[idx]++;
        }

        void CountPublicZone(List<RuntimeEntity> zone, bool requireRevealed = false, bool skipCrestAndFaith = false)
        {
            for (int i = 0; i < zone.Count; i++)
            {
                var e = zone[i];
                if (e == null || (requireRevealed && !e.IsRevealed)) continue;
                if (hasDeckOriginInfo && !e.IsOriginFromDeck) continue;
                // 纹章 / 信仰不是构筑卡，不能计入「对手已消耗的构筑副本数」。
                //
                // 纹章实体的 CardId 与**主人卡相同**（GainCrest 刻意复用主人卡号），
                // 所以一旦把它扫进来，同一张卡会被记两遍：打出本体算 1 次、
                // 它生成的纹章又算 1 次。3 张同名卡很快被记满 3，信念后验里
                // 「还剩几张」直接归零，决定化采样再也补不出第 2、3 张。
                // 信仰走 900000+卡号 的独立号段，本来查不到卡表，这里一并排除以免后续改号段时复发。
                if (skipCrestAndFaith && (e.IsFaith || e.Def?.Kind is CardKind.Crest or CardKind.Faith)) continue;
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
        CountPublicZone(foe.CrestArea, skipCrestAndFaith: true);

        for (int i = 0; i < foe.PlayedSnapshotsThisMatch.Count; i++)
        {
            var snap = foe.PlayedSnapshotsThisMatch[i];
            // 262.md P1-4：PlayedSnapshotsThisMatch 中已公开打出的牌即使被回手且 handTracker==null 仍属公开情报，不得剔除
            if (snap == null) continue;
            if (hasDeckOriginInfo && !snap.IsOriginFromDeck) continue;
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
        MatchRunner runner = null, (TurnRunner.HandPlayMode Mode, int Cost)? handPresentation = null)
    {
        var ids = Symbols(s.Schema);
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
        if ((e.Zone == ZoneRef.Hand || e.Zone == ZoneRef.ExArea) && e.PlayerId == viewer && runner != null)
        {
            var (playMode, dispCost) = handPresentation ?? runner.EvaluateHandCardPresentation(viewer, e, isMyActiveTurn: s.ActivePlayer == viewer);
            isPlayableNow = playMode != TurnRunner.HandPlayMode.Unplayable;
            effCost = isPlayableNow ? dispCost : s.EffectiveCost(e);
            feats[o + 40] = (int)playMode / 4f;
        }
        else
        {
            effCost = (e.Zone == ZoneRef.Hand || e.Zone == ZoneRef.ExArea) ? s.EffectiveCost(e) : (e.Def?.BaseCost ?? 0);
            int ownerPp = e.PlayerId == viewer
                ? availPp
                : s.ReadCounter(1 - viewer, ids.PpCounter) + s.Players[1 - viewer].BonusPp;
            isPlayableNow = (e.Zone == ZoneRef.Hand || e.Zone == ZoneRef.ExArea) && effCost <= ownerPp;
        }
        int baseRefCost = e.OriginalDef?.BaseCost ?? e.Def?.BaseCost ?? 0;
        bool has(SymbolId<KeywordTag> key) => s.HasEffectiveKeyword(e, key);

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
        feats[o + 12] = has(ids.WardKeyword) ? 1f : 0f;
        feats[o + 13] = has(ids.StormKeyword) ? 1f : 0f;
        feats[o + 14] = has(ids.RushKeyword) ? 1f : 0f;
        feats[o + 15] = has(ids.BaneKeyword) ? 1f : 0f;
        feats[o + 16] = has(ids.BarrierKeyword) ? 1f : 0f;
        feats[o + 17] = has(ids.DrainKeyword) ? 1f : 0f;
        feats[o + 18] = (has(ids.AmbushKeyword) || has(ids.IntimidateKeyword)) ? 1f : 0f;
        feats[o + 41] = has(ids.AmbushKeyword) ? 1f : 0f;
        feats[o + 42] = has(ids.IntimidateKeyword) ? 1f : 0f;
        feats[o + 43] = has(ids.ImmuneDamageKeyword) ? 1f : 0f;
        feats[o + 44] = has(ids.ImmuneCombatDamageKeyword) ? 1f : 0f;
        feats[o + 45] = has(ids.UntargetableKeyword) ? 1f : 0f;
        feats[o + 46] = has(ids.CannotBeDestroyedKeyword) ? 1f : 0f;
        // 267.md P1-3：补齐 free_super_evolve 编码（1.0=免费超进化，0.5=免费进化，0.0=无）
        feats[o + 47] = has(ids.FreeSuperEvolveKeyword) ? 1.0f : (has(ids.FreeEvolveKeyword) ? 0.5f : 0.0f);
        feats[o + 48] = Symlog(s.ReadEntityCounter(e, ids.XCounter));
        if (e.Def?.Kind == CardKind.Follower && e.Zone == ZoneRef.Board)
        {
            int maxAttacks = e.KeywordValues.TryGetValue(ids.MaxAttacksPerTurnKeyword, out int count) ? count : 1;
            feats[o + 49] = maxAttacks / 4f;
            feats[o + 50] = Math.Max(0, maxAttacks - e.AttacksThisTurn) / 4f;
            feats[o + 51] = e.EnteredTurn >= s.PlayerTurnNumber(e.PlayerId) ? 1f : 0f;
            feats[o + CannotAttackNextTurnFeature] = has(ids.CannotAttackNextTurnKeyword) ? 1f : 0f;
            if (e.KeywordValues.TryGetValue(ids.DamageCapKeyword, out int damageCap))
                feats[o + DamageCapFeature] = Symlog(Math.Max(0, damageCap) + 1f);
        }
        feats[o + 19] = isPlayableNow ? 1f : 0f;
        feats[o + 20] = Symlog(s.ReadEntityCounter(e, ids.SpellboostCounter));
        feats[o + 21] = Math.Min(6, s.ReadEntityCounter(e, ids.FuseCountCounter)) / 4f;
        feats[o + 22] = Math.Min(10, s.ReadEntityCounter(e, ids.CountdownCounter)) / 5f;
        if (runner != null && e.Def?.Kind == CardKind.Follower && e.Zone == ZoneRef.Board)
        {
            if (e.PlayerId == viewer)
            {
                var foeP = s.Players[1 - e.PlayerId];
                bool canHitFace = runner.Combat.CanAttack(e, foeP.Leader, out _);
                bool canHitAny = canHitFace;
                if (!canHitAny)
                {
                    var fBoard = foeP.Board;
                    for (int fi = 0; fi < fBoard.Count; fi++)
                    {
                        var foeEnt = fBoard[fi];
                        if (foeEnt.Def?.Kind == CardKind.Follower && runner.Combat.CanAttack(e, foeEnt, out _))
                        {
                            canHitAny = true;
                            break;
                        }
                    }
                }
                feats[o + 23] = canHitAny ? 1f : 0f;
                // 263.md 3.5：复用原冗余墓地槽 o+36 拆分“可打脸 (Storm/已就绪)”与“仅可突进解场”
                feats[o + 36] = canHitFace ? 1f : 0f;
            }
            else
            {
                // Predict whether this enemy follower will be able to attack on the opponent's upcoming turn.
                bool canAttackNextTurn = e.Life > 0 && !has(ids.CannotAttackKeyword) && !has(ids.CannotAttackNextTurnKeyword);
                feats[o + 52] = canAttackNextTurn ? 1f : 0f;
            }
        }

        // 槽 28/29：纹章区的面板资源（信仰值 / 纹章层数），以及信仰与纹章的区分位。
        //
        // 为什么必须单独给：信仰与纹章都住在纹章区、有各自的计数与能力，
        // 但在槽 0..27 里它们只能通过 zoneCode 表现为「纹章区的一个实体」，
        // 既不暴露自身当前值（信仰值满 10 才能 pay faith(10)，纹章层数决定效果强度），
        // 也与普通纹章完全同形 —— 网络无法判断对手手牌里那些 pay faith 的卡是否已具备条件。
        if (e.Zone == ZoneRef.CrestArea)
        {
            feats[o + FeatCrestIsFaith] = e.IsFaith || e.Def?.Kind == CardKind.Faith ? 1f : 0f;
            // 信仰：取信仰实体自身的 faith 计数；纹章：取吟唱/层数计数。
            // 两者都是公开信息（纹章与信仰实体在纹章区对双方可见）。
            int panel = e.IsFaith || e.Def?.Kind == CardKind.Faith
                ? s.ReadEntityCounter(e, ids.FaithCounter)
                : s.ReadEntityCounter(e, ids.CountdownCounter);
            feats[o + FeatCrestPanelValue] = Math.Clamp(panel, 0, 20) / 20f;
        }
        // V3 实体扩展状态（槽 30..37）：不能攻击、免伤、按血量交战、沉默、已攻击次数、ExArea、墓地规模与进化态
        feats[o + 30] = has(ids.CannotAttackKeyword) ? 1f : 0f;
        feats[o + 31] = (has(ids.ImmuneDamageKeyword) || has(ids.ImmuneCombatDamageKeyword)) ? 1f : 0f;
        feats[o + 32] = has(ids.CombatDamageByLifeKeyword) ? 1f : 0f;
        feats[o + 33] = has(ids.SilencedKeyword) ? 1f : 0f;
        feats[o + 34] = Math.Clamp(e.AttacksThisTurn, 0, 3) / 2f;
        feats[o + 35] = e.Zone == ZoneRef.ExArea ? 1f : 0f;
        feats[o + 37] = e.IsSuperEvolved ? 1f : (e.IsEvolved ? 0.5f : 0f);
        // 262.md P1-4：补齐护符本回合启动冷却与手牌本回合融合冷却，消除纯价值叶估值节奏盲区
        feats[o + 38] = e.EngagedThisTurn ? 1f : 0f;
        feats[o + 39] = e.FusedThisTurn ? 1f : 0f;
    }

    private static short MapCardIdx(int cardId, int normalIdx, HashSet<int> maskedIds)
        => maskedIds != null && maskedIds.Contains(cardId) ? (short)(-2 - normalIdx) : (short)normalIdx;

    private static void WriteRoleFlags(float[] features, int offset, TacticalRole roles)
    {
        int bits = 0;
        if ((roles & (TacticalRole.HasWard | TacticalRole.HealsLeader)) != 0) bits |= 1;
        if ((roles & (TacticalRole.DrawsCards | TacticalRole.SpawnsCheapTokens)) != 0) bits |= 2;
        if ((roles & (TacticalRole.ComboScaling | TacticalRole.SpellboostPayoff | TacticalRole.RefillsPlayPoints)) != 0) bits |= 4;
        if ((roles & (TacticalRole.BoardAoeClear | TacticalRole.SingleRemoval | TacticalRole.HasSuperEvolveSkill)) != 0) bits |= 8;
        features[offset + 7] = bits / 15f;
        for (int bit = 0; bit < 4; bit++)
            features[offset + 20 + bit] = (bits >> bit) & 1;
    }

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
    bool[] LegalActionMask,
    float[] OverrideDeckPosterior = null);
