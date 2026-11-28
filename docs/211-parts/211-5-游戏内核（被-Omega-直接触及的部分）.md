# 第 5 册 · 游戏内核（被 Omega 直接触及的部分）

> game/src/KernelV3/ —— 决定化克隆、战争迷雾脱敏、对局推进、VM 求值。这一册体积最大，只在与搜索正确性相关时才需要逐行读。

> 摘自 `211-ReshadowOmega-全代码审查包.md` 第 5 册 / 共 7 册。

## `game/src/KernelV3/Battle/BattleState.Clone.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

public sealed record HiddenSlotBelief(
    int HandIndex,
    int SpellboostReceived,
    IReadOnlyList<(CardDef Card, double Weight)> Candidates,
    CardDef PinnedKnownCard = null,
    int FuseReceived = 0);

public sealed partial class BattleState
{
    /// <summary>
    /// 在主阶段空闲边界生成不泄露未知牌序与暗牌身份的决定化克隆状态。
    /// 若提供 opponentCandidatePool / slotBeliefs，则按贝叶斯信念后验采样重构对手未知区域，彻底杜绝透视对手真实构筑。
    /// </summary>
    private BattleState(BattleState src, int rolloutSeed)
    {
        _loadInstalledContent = false;
        CaptureBattleLogs = false;
        Schema = src.Schema;
        Rules = src.Rules;
        Rng = rolloutSeed == 0 ? new Random() : new Random(rolloutSeed);
        Players[0] = new PlayerState { PlayerId = 0 };
        Players[1] = new PlayerState { PlayerId = 1 };
        ActivePlayer = src.ActivePlayer;
        TurnNumber = src.TurnNumber;
        FirstPlayer = src.FirstPlayer;
        DeckDefs = src.DeckDefs;
        PoolCounterDefs = src.PoolCounterDefs;
        Pool = src.Pool;
        UnresolvedSpawnCount = src.UnresolvedSpawnCount;
    }

    public BattleState CloneFastExact(int rolloutSeed)
        => CloneInternal(0, rolloutSeed, reDeterminizeHiddenZones: false, null, null);

    public BattleState CloneDeterminized(
        int viewerPlayerId,
        int rolloutSeed,
        IReadOnlyList<(CardDef Card, double ExpectedCopies)> opponentDeckPosterior = null,
        IReadOnlyList<HiddenSlotBelief> opponentSlotBeliefs = null)
        => CloneInternal(viewerPlayerId, rolloutSeed, reDeterminizeHiddenZones: true, opponentDeckPosterior, opponentSlotBeliefs);

    private BattleState CloneInternal(
        int viewerPlayerId,
        int rolloutSeed,
        bool reDeterminizeHiddenZones,
        IReadOnlyList<(CardDef Card, double ExpectedCopies)> opponentDeckPosterior,
        IReadOnlyList<HiddenSlotBelief> opponentSlotBeliefs)
    {
        if (CurrentCombatAttacker != null || CurrentCombatDefender != null || CurrentCombat != null)
            throw new InvalidOperationException("禁止在战斗结算中途克隆 BattleState。");

        var clone = new BattleState(this, rolloutSeed);
        clone._winnerByEffect = _winnerByEffect;
        clone._nextEntityId = _nextEntityId;
        clone._nextBoardEntryOrder = _nextBoardEntryOrder;

        foreach (var kv in _cardPool) clone._cardPool[kv.Key] = kv.Value;
        foreach (var kv in _crestNameToCardId) clone._crestNameToCardId[kv.Key] = kv.Value;
        foreach (var id in _deferRallyFor) clone._deferRallyFor.Add(id);

        var entityMap = new Dictionary<int, RuntimeEntity>(_all.Count);
        for (int i = 0; i < _all.Count; i++)
        {
            var dst = _all[i].CloneDetached();
            clone._all.Add(dst);
            entityMap[dst.EntityId] = dst;
        }

        for (int pid = 0; pid < 2; pid++)
        {
            var sp = Players[pid];
            var dp = clone.Players[pid];
            dp.CopyMetadataAndSnapshotsFrom(sp);
            dp.Leader = sp.Leader != null ? entityMap[sp.Leader.EntityId] : null;
            CopyZoneEntities(sp.Board, dp.Board, entityMap);
            CopyZoneEntities(sp.Hand, dp.Hand, entityMap);
            CopyZoneEntities(sp.Deck, dp.Deck, entityMap);
            CopyZoneEntities(sp.Cemetery, dp.Cemetery, entityMap);
            CopyZoneEntities(sp.Banished, dp.Banished, entityMap);
            CopyZoneEntities(sp.ExArea, dp.ExArea, entityMap);
            CopyZoneEntities(sp.CrestArea, dp.CrestArea, entityMap);
            CopyZoneEntities(sp.FuseMaterial, dp.FuseMaterial, entityMap);
        }

        foreach (var (k, v) in _maneuvers)
        {
            if (v.Pilot == null) continue;
            var pEnt = entityMap.TryGetValue(v.Pilot.EntityId, out var existingPilot)
                ? existingPilot
                : v.Pilot.CloneDetached();
            clone._maneuvers[k] = (pEnt, v.PreserveState);
        }

        for (int i = 0; i < _granted.Count; i++)
        {
            var g = _granted[i];
            if (g.e != null && entityMap.TryGetValue(g.e.EntityId, out var gEnt))
                clone._granted.Add((gEnt, CloneGrantedAbility(g.ab), g.dur, g.casterPid));
        }
        for (int i = 0; i < _grantedCounters.Count; i++)
        {
            var gc = _grantedCounters[i];
            clone._grantedCounters.Add((gc.playerId, gc.ctr, CloneGrantedAbility(gc.ab)));
        }

        if (!reDeterminizeHiddenZones)
            return clone;

        // 1. 己方未知牌序：保留真实剩余卡集合（合法记牌器信息），用 rolloutSeed 重新洗牌消除牌序透视
        ShuffleZoneInPlace(clone.Players[viewerPlayerId].Deck, clone.Rng);

        // 2. 对手隐藏区域（未明牌手牌 + 牌库）：先剥离未公开融合素材与隐藏历史快照，再按信念后验或洗牌重构未知实体
        var foe = clone.Players[1 - viewerPlayerId];
        StripOpponentHiddenFuseMaterials(clone, foe);
        if (opponentDeckPosterior is { Count: > 0 })
            SampleOpponentFromBelief(clone, foe, opponentDeckPosterior, opponentSlotBeliefs, clone.Rng);
        else
            DeterminizeShuffleOpponent(clone, foe, clone.Rng, opponentSlotBeliefs);
        ReconcileOpponentHiddenHistory(foe);

        return clone;
    }

    private static void StripOpponentHiddenFuseMaterials(BattleState clone, PlayerState foe)
    {
        for (int i = foe.FuseMaterial.Count - 1; i >= 0; i--)
        {
            var m = foe.FuseMaterial[i];
            foe.FuseMaterial.RemoveAt(i);
            if (m != null)
            {
                m.Zone = ZoneRef.None;
                clone._all.Remove(m);
            }
        }
        // 融合素材始终来自手牌暗牌，绝不可在决定化推演中保留真实隐藏素材快照
        foe.FusedSnapshotsThisMatch.Clear();
    }

    private static void ReconcileOpponentHiddenHistory(PlayerState foe)
    {
        if (foe.AddedToDeckThisMatch.Count == 0) return;
        var hiddenByEntity = new Dictionary<int, RuntimeEntity>(foe.Deck.Count + foe.Hand.Count);
        foreach (var d in foe.Deck)
            if (d != null) hiddenByEntity[d.EntityId] = d;
        foreach (var h in foe.Hand)
            if (h is { IsRevealed: false }) hiddenByEntity[h.EntityId] = h;

        for (int i = 0; i < foe.AddedToDeckThisMatch.Count; i++)
        {
            var snap = foe.AddedToDeckThisMatch[i];
            if (snap != null && hiddenByEntity.TryGetValue(snap.EntityId, out var detEnt))
                foe.AddedToDeckThisMatch[i] = detEnt.TakeSnapshot();
        }
    }

    private static AbilityDef CloneGrantedAbility(AbilityDef ab)
        => ab?.NewGrantedInstance();

    private static void CopyZoneEntities(List<RuntimeEntity> src, List<RuntimeEntity> dst, Dictionary<int, RuntimeEntity> map)
    {
        if (src.Count == 0) return;
        dst.Capacity = Math.Max(dst.Capacity, src.Count);
        for (int i = 0; i < src.Count; i++)
            dst.Add(map[src[i].EntityId]);
    }

    private static void DeterminizeShuffleOpponent(
        BattleState clone,
        PlayerState foe,
        Random rng,
        IReadOnlyList<HiddenSlotBelief> slotBeliefs = null)
    {
        var slotMap = slotBeliefs?
            .GroupBy(s => s.HandIndex)
            .ToDictionary(g => g.Key, g => g.First());
        bool hasReplacedDeck = foe.ReplacedDeckEpoch > 0 && foe.ReplacedDeckBaseCardIds.Count > 0;
        var preRepHandIndices = new List<int>(foe.Hand.Count);
        var preRepEntities = new List<RuntimeEntity>(foe.Hand.Count);
        var preRepDefs = new List<CardDef>(foe.Hand.Count);
        var hiddenHandIndices = new List<int>(foe.Hand.Count);
        var mixedEntities = new List<RuntimeEntity>(foe.Deck.Count + foe.Hand.Count);
        var mixedDefs = new List<CardDef>(foe.Deck.Count + foe.Hand.Count);

        foreach (var d in foe.Deck)
        {
            mixedEntities.Add(d);
            mixedDefs.Add(d.OriginalDef ?? d.Def);
        }

        for (int i = 0; i < foe.Hand.Count; i++)
        {
            if (foe.Hand[i].IsRevealed) continue;
            if (slotMap != null && slotMap.TryGetValue(i, out var pinned) && pinned.PinnedKnownCard != null)
            {
                RebindHiddenEntity(clone, foe.Hand[i], pinned.PinnedKnownCard, ZoneRef.Hand, pinned.SpellboostReceived, pinned.FuseReceived);
                continue;
            }
            if (hasReplacedDeck && foe.Hand[i].DrawnFromReplacedDeckEpoch < foe.ReplacedDeckEpoch)
            {
                preRepHandIndices.Add(i);
                preRepEntities.Add(foe.Hand[i]);
                preRepDefs.Add(foe.Hand[i].OriginalDef ?? foe.Hand[i].Def);
            }
            else
            {
                hiddenHandIndices.Add(i);
                mixedEntities.Add(foe.Hand[i]);
                mixedDefs.Add(foe.Hand[i].OriginalDef ?? foe.Hand[i].Def);
            }
        }

        if (preRepEntities.Count > 0)
        {
            ShuffleZoneInPlace(preRepDefs, rng);
            for (int i = 0; i < preRepHandIndices.Count; i++)
            {
                int hIdx = preRepHandIndices[i];
                var ent = preRepEntities[i];
                int sb = slotMap != null && slotMap.TryGetValue(hIdx, out var sbSlot) ? sbSlot.SpellboostReceived : 0;
                int fc = slotMap != null && slotMap.TryGetValue(hIdx, out var fbSlot) ? fbSlot.FuseReceived : 0;
                RebindHiddenEntity(clone, ent, preRepDefs[i], ZoneRef.Hand, sb, fc);
                foe.Hand[hIdx] = ent;
            }
        }

        ShuffleZoneInPlace(mixedDefs, rng);
        int cursor = 0;
        for (int i = 0; i < hiddenHandIndices.Count; i++)
        {
            int hIdx = hiddenHandIndices[i];
            var ent = mixedEntities[cursor];
            var chosenDef = mixedDefs[cursor++];
            int sb = slotMap != null && slotMap.TryGetValue(hIdx, out var sbSlot) ? sbSlot.SpellboostReceived : 0;
            int fc = slotMap != null && slotMap.TryGetValue(hIdx, out var fbSlot) ? fbSlot.FuseReceived : 0;
            RebindHiddenEntity(clone, ent, chosenDef, ZoneRef.Hand, sb, fc);
            foe.Hand[hIdx] = ent;
        }
        foe.Deck.Clear();
        while (cursor < mixedEntities.Count)
        {
            var ent = mixedEntities[cursor];
            var chosenDef = mixedDefs[cursor++];
            RebindHiddenEntity(clone, ent, chosenDef, ZoneRef.Deck, spellboosts: 0);
            foe.Deck.Add(ent);
        }
    }

    private static void SampleOpponentFromBelief(
        BattleState clone,
        PlayerState foe,
        IReadOnlyList<(CardDef Card, double ExpectedCopies)> deckPosterior,
        IReadOnlyList<HiddenSlotBelief> slotBeliefs,
        Random rng)
    {
        var slotMap = slotBeliefs?
            .GroupBy(s => s.HandIndex)
            .ToDictionary(g => g.Key, g => g.First());

        int maxCopies = Math.Max(1, clone.Rules.MaxCopiesPerCard);
        var observedCopies = new Dictionary<int, int>(32);
        var seenPublicEntityIds = new HashSet<int>(32);
        var untrackedHandEntityIds = new HashSet<int>(foe.Hand.Count);

        void RecordObservedCard(int entityId, CardDef def)
        {
            if (def == null || def.IsToken || !seenPublicEntityIds.Add(entityId)) return;
            observedCopies[def.CardId] = Math.Min(maxCopies, observedCopies.GetValueOrDefault(def.CardId) + 1);
        }

        bool hasReplacedDeck = foe.ReplacedDeckEpoch > 0 && foe.ReplacedDeckBaseCardIds.Count > 0;
        var replacedObsCounts = hasReplacedDeck ? new Dictionary<int, int>(16) : null;
        var seenReplacedEntityIds = hasReplacedDeck ? new HashSet<int>(16) : null;
        void RecordReplacedPublic(int entityId, CardDef def)
        {
            if (!hasReplacedDeck || def == null || entityId < foe.ReplacedDeckMinEntityId || !seenReplacedEntityIds!.Add(entityId))
                return;
            replacedObsCounts![def.CardId] = replacedObsCounts.GetValueOrDefault(def.CardId) + 1;
        }

        var preRepHiddenSlots = new List<int>(foe.Hand.Count);
        var postRepHiddenSlots = new List<int>(foe.Hand.Count);
        var preRepUnknownEntities = new List<RuntimeEntity>(foe.Deck.Count + foe.Hand.Count);
        var postRepUnknownEntities = new List<RuntimeEntity>(foe.Deck.Count + foe.Hand.Count);

        for (int i = 0; i < foe.Hand.Count; i++)
        {
            if (foe.Hand[i].IsRevealed)
            {
                var revDef = foe.Hand[i].OriginalDef ?? foe.Hand[i].Def;
                RecordObservedCard(foe.Hand[i].EntityId, revDef);
                RecordReplacedPublic(foe.Hand[i].EntityId, revDef);
                continue;
            }
            if (slotMap != null && slotMap.TryGetValue(i, out var pinned) && pinned.PinnedKnownCard != null)
            {
                // 公开回手或公开衍生入手法术/随从属于 100% 合法公开记忆，严格锚定原卡定义与增幅状态
                RecordObservedCard(foe.Hand[i].EntityId, pinned.PinnedKnownCard);
                RecordReplacedPublic(foe.Hand[i].EntityId, pinned.PinnedKnownCard);
                RebindHiddenEntity(clone, foe.Hand[i], pinned.PinnedKnownCard, ZoneRef.Hand, pinned.SpellboostReceived, pinned.FuseReceived);
                continue;
            }
            untrackedHandEntityIds.Add(foe.Hand[i].EntityId);
            if (hasReplacedDeck && foe.Hand[i].DrawnFromReplacedDeckEpoch >= foe.ReplacedDeckEpoch)
            {
                postRepHiddenSlots.Add(i);
                postRepUnknownEntities.Add(foe.Hand[i]);
            }
            else
            {
                preRepHiddenSlots.Add(i);
                preRepUnknownEntities.Add(foe.Hand[i]);
            }
        }

        if (hasReplacedDeck)
            postRepUnknownEntities.AddRange(foe.Deck);
        else
            preRepUnknownEntities.AddRange(foe.Deck);

        if (preRepUnknownEntities.Count == 0 && postRepUnknownEntities.Count == 0) return;

        void CountPublicZone(List<RuntimeEntity> zone, bool requireRevealed = false)
        {
            for (int i = 0; i < zone.Count; i++)
            {
                var ent = zone[i];
                if (ent == null || (requireRevealed && !ent.IsRevealed)) continue;
                var baseDef = ent.OriginalDef ?? ent.Def;
                RecordObservedCard(ent.EntityId, baseDef);
                RecordReplacedPublic(ent.EntityId, baseDef);
            }
        }
        CountPublicZone(foe.Board);
        CountPublicZone(foe.Cemetery);
        CountPublicZone(foe.Banished);
        CountPublicZone(foe.CrestArea);
        CountPublicZone(foe.ExArea, requireRevealed: true);

        for (int i = 0; i < foe.PlayedSnapshotsThisMatch.Count; i++)
        {
            var snap = foe.PlayedSnapshotsThisMatch[i];
            if (snap != null && !untrackedHandEntityIds.Contains(snap.EntityId))
            {
                var snapBaseDef = snap.BaseCardId > 0 && (snap.Def == null || snap.Def.CardId != snap.BaseCardId)
                    ? clone.CardDefOf(snap.BaseCardId) ?? snap.Def
                    : snap.Def;
                RecordObservedCard(snap.EntityId, snapBaseDef);
                RecordReplacedPublic(snap.EntityId, snapBaseDef);
            }
        }

        List<CardDef> remNamedDefs = null;
        int postRepNormalShortfall = 0;
        if (hasReplacedDeck && postRepUnknownEntities.Count > 0)
        {
            remNamedDefs = new List<CardDef>(foe.ReplacedDeckBaseCardIds.Count);
            var deduct = new Dictionary<int, int>(replacedObsCounts!);
            foreach (int cid in foe.ReplacedDeckBaseCardIds)
            {
                if (deduct.TryGetValue(cid, out int used) && used > 0)
                {
                    deduct[cid] = used - 1;
                    continue;
                }
                if (clone.CardDefOf(cid) is { } rDef)
                    remNamedDefs.Add(rDef);
            }
            postRepNormalShortfall = Math.Max(0, postRepUnknownEntities.Count - remNamedDefs.Count);
        }

        int totalNormalNeeded = preRepUnknownEntities.Count + postRepNormalShortfall;
        var sampledDefs = new List<CardDef>(totalNormalNeeded);
        if (totalNormalNeeded > 0)
        {
            // 按期望张数展开加权无放回签池（严格遵守 maxCopies - observedCopies 上限，杜绝有放回造出第 4 张同名卡）
            var ticketPool = new List<(CardDef Card, double Weight)>(deckPosterior.Count * 3);
            var ticketCounts = new Dictionary<int, int>(deckPosterior.Count);
            void AddTicketsUpToCap(CardDef card, double expectedOrWeight, bool decayCopies)
            {
                if (card == null || card.IsToken) return;
                int cardMax = card.DeckModifiers?.FirstOrDefault(m => m.Kind == DeckModKind.OverrideSelfCopyLimit)?.Value ?? maxCopies;
                int remCap = Math.Max(0, cardMax - observedCopies.GetValueOrDefault(card.CardId) - ticketCounts.GetValueOrDefault(card.CardId));
                if (remCap <= 0) return;
                for (int c = 0; c < remCap; c++)
                {
                    double w = decayCopies
                        ? Math.Clamp(expectedOrWeight - c * 0.45, 0.005, 3.0)
                        : Math.Clamp(expectedOrWeight * Math.Pow(0.6, c), 0.002, 3.0);
                    ticketPool.Add((card, w));
                    ticketCounts[card.CardId] = ticketCounts.GetValueOrDefault(card.CardId) + 1;
                }
            }

            foreach (var (card, expected) in deckPosterior)
                if (expected > 1e-4)
                    AddTicketsUpToCap(card, expected, decayCopies: true);

            if (slotBeliefs != null)
            {
                foreach (var sb in slotBeliefs)
                    foreach (var (card, weight) in sb.Candidates ?? Array.Empty<(CardDef, double)>())
                        if (weight > 1e-4)
                            AddTicketsUpToCap(card, weight, decayCopies: false);
            }

            // 若稀疏后验签池仍不足未知实体数，从对手职业+中立合法构筑卡池中按低先验无放回补齐，绝不突破单卡上限
            if (ticketPool.Count < totalNormalNeeded)
            {
                string foeClan = foe.Leader?.Def?.Clan.IsValid == true ? foe.Leader.Def.Clan.Name : null;
                IEnumerable<CardDef> allKnown = clone._cardPool.Values;
                foreach (var c in allKnown)
                {
                    if (c == null || c.IsToken || c.Kind is not (CardKind.Follower or CardKind.Spell or CardKind.Amulet)) continue;
                    string cClan = c.Clan.IsValid ? c.Clan.Name : "中立";
                    if (!string.IsNullOrEmpty(foeClan) && cClan != "中立" && !string.Equals(cClan, foeClan, StringComparison.OrdinalIgnoreCase))
                        continue;
                    AddTicketsUpToCap(c, 0.002, decayCopies: false);
                }
            }

            if (ticketPool.Count == 0 && !hasReplacedDeck)
            {
                DeterminizeShuffleOpponent(clone, foe, rng, slotBeliefs);
                return;
            }

            if (ticketPool.Count > 0)
            {
                sampledDefs = ticketPool
                    .OrderByDescending(t => Math.Log(Math.Max(1e-9, t.Weight)) - Math.Log(-Math.Log(Math.Clamp(rng.NextDouble(), 1e-9, 1.0 - 1e-9))))
                    .Take(totalNormalNeeded)
                    .Select(t => t.Card)
                    .ToList();

                // 极端微型测试夹具（全卡池总容量 < 未知张数）下仅复用原未知实体自身定义兜底
                var fallbackEntities = preRepUnknownEntities.Count > 0 ? preRepUnknownEntities : postRepUnknownEntities;
                for (int fallbackIdx = 0; sampledDefs.Count < totalNormalNeeded; fallbackIdx++)
                    sampledDefs.Add(fallbackEntities[fallbackIdx % fallbackEntities.Count].Def ?? ticketPool[fallbackIdx % ticketPool.Count].Card);
            }
        }

        // A. 若对手已公开替换牌库（如《深渊之主》替换为启示录牌组），基于公开具名牌组扣减已暴露张数；
        //    若换牌库后又将普通暗牌洗回牌库（如深渊后开《超越次元》），缺口从普通信念池无放回补齐后混合洗匀，杜绝凭空复制第 2 张宣判！
        if (hasReplacedDeck && postRepUnknownEntities.Count > 0 && remNamedDefs != null)
        {
            while (remNamedDefs.Count < postRepUnknownEntities.Count && sampledDefs.Count > 0)
            {
                int takeIdx = sampledDefs.Count - 1;
                remNamedDefs.Add(sampledDefs[takeIdx]);
                sampledDefs.RemoveAt(takeIdx);
            }
            ShuffleZoneInPlace(remNamedDefs, rng);
            int repCursor = 0;
            foreach (int hIdx in postRepHiddenSlots)
            {
                var ent = postRepUnknownEntities[repCursor];
                var chosen = repCursor < remNamedDefs.Count ? remNamedDefs[repCursor] : ent.Def;
                repCursor++;
                int sbCount = slotMap != null && slotMap.TryGetValue(hIdx, out var sb) ? sb.SpellboostReceived : 0;
                int fuseCount = slotMap != null && slotMap.TryGetValue(hIdx, out var fb) ? fb.FuseReceived : 0;
                RebindHiddenEntity(clone, ent, chosen, ZoneRef.Hand, sbCount, fuseCount);
                foe.Hand[hIdx] = ent;
            }
            foe.Deck.Clear();
            while (repCursor < postRepUnknownEntities.Count)
            {
                var ent = postRepUnknownEntities[repCursor];
                var chosen = repCursor < remNamedDefs.Count ? remNamedDefs[repCursor] : ent.Def;
                repCursor++;
                RebindHiddenEntity(clone, ent, chosen, ZoneRef.Deck, spellboosts: 0);
                foe.Deck.Add(ent);
            }
        }

        if (preRepUnknownEntities.Count == 0 || sampledDefs.Count == 0) return;

        int entCursor = 0;
        foreach (int hIdx in preRepHiddenSlots)
        {
            var ent = preRepUnknownEntities[entCursor++];
            CardDef chosenDef;
            int spellboosts = slotMap != null && slotMap.TryGetValue(hIdx, out var rawSb) ? rawSb.SpellboostReceived : 0;
            int fuseCount = slotMap != null && slotMap.TryGetValue(hIdx, out var rawFb) ? rawFb.FuseReceived : 0;
            if (slotMap != null && slotMap.TryGetValue(hIdx, out var sb) && sb.Candidates is { Count: > 0 })
            {
                var affinity = sb.Candidates.ToDictionary(x => x.Card.CardId, x => x.Weight);
                int bestPoolIdx = 0;
                double bestScore = double.NegativeInfinity;
                for (int k = 0; k < sampledDefs.Count; k++)
                {
                    double w = affinity.GetValueOrDefault(sampledDefs[k].CardId, 0.01);
                    double g = Math.Log(Math.Max(1e-9, w)) - Math.Log(-Math.Log(Math.Clamp(rng.NextDouble(), 1e-9, 1.0 - 1e-9)));
                    if (g > bestScore) { bestScore = g; bestPoolIdx = k; }
                }
                chosenDef = sampledDefs[bestPoolIdx];
                sampledDefs.RemoveAt(bestPoolIdx);
            }
            else
            {
                int pick = rng.Next(sampledDefs.Count);
                chosenDef = sampledDefs[pick];
                sampledDefs.RemoveAt(pick);
            }

            RebindHiddenEntity(clone, ent, chosenDef, ZoneRef.Hand, spellboosts, fuseCount);
            foe.Hand[hIdx] = ent;
        }

        if (!hasReplacedDeck)
        {
            foe.Deck.Clear();
            for (int i = 0; i < sampledDefs.Count && entCursor < preRepUnknownEntities.Count; i++)
            {
                var ent = preRepUnknownEntities[entCursor++];
                RebindHiddenEntity(clone, ent, sampledDefs[i], ZoneRef.Deck, spellboosts: 0);
                foe.Deck.Add(ent);
            }
        }
    }

    private static void RebindHiddenEntity(BattleState state, RuntimeEntity ent, CardDef newDef, ZoneRef zone, int spellboosts, int fuseCount = 0)
    {
        if (newDef == null) return;
        state.ClearFuseMaterials(ent);
        ent.OriginalDef = null;
        ent.NetHandCost = null;
        ent.Def = newDef;
        ent.ResetToPrintedValues();
        ent.Zone = zone;
        ent.IsRevealed = false;
        // 统一走内核唯一属性挂载点：完整还原 PassiveAura 常驻初始计数器（如暴风破 X=2）、常驻关键词、护符倒计时、兵种与印刷属性
        state.MountInnateProperties(ent);

        if (zone == ZoneRef.Hand && fuseCount > 0 && (newDef.HasFuse || (newDef.Abilities?.Any(a => a?.Trigger?.Event == CoreEvent.OnFuse) ?? false)))
        {
            var fuseCntKey = state.Schema.Counter("fuse_count");
            var fuseCostKey = state.Schema.Counter("fuse_cost");
            var fuseKindsKey = state.Schema.Counter("fuse_kinds");
            var fEval = new VmEval(state);

            static bool FuseTargetsSelf(TargetSpec t)
                => t == null || (t.SourceKind == TargetSourceKind.Slot && t.Slot == TargetSpec.SlotSelf);

            void ReplayFuseBody(IReadOnlyList<EffectNode> body, VmScope scope, ref bool transformed)
            {
                if (body == null || transformed) return;
                for (int nIdx = 0; nIdx < body.Count && !transformed; nIdx++)
                {
                    var node = body[nIdx];
                    if (node == null) continue;
                    if (node.If != null && !fEval.EvalBool(node.If, scope)) continue;
                    switch (node)
                    {
                        case TransformNode tn when FuseTargetsSelf(tn.Target) && tn.IntoCardId > 0:
                        {
                            if (state.CardDefOf(tn.IntoCardId) is { } intoDef)
                            {
                                ent.OriginalDef = null;
                                ent.Def = intoDef;
                                ent.ResetToPrintedValues();
                                ent.Zone = zone;
                                ent.IsRevealed = false;
                                state.MountInnateProperties(ent);
                                transformed = true;
                            }
                            break;
                        }
                        case ModifyKeywordNode kwMod when FuseTargetsSelf(kwMod.Target) && kwMod.Keyword.IsValid:
                        {
                            if (kwMod.Op == KeywordOp.Grant) ent.Keywords.Add(kwMod.Keyword);
                            else if (kwMod.Op == KeywordOp.Remove) ent.Keywords.Remove(kwMod.Keyword);
                            break;
                        }
                        case ModifyStatsNode ms when FuseTargetsSelf(ms.Target) && ms.Op == StatModOp.Add:
                        {
                            if (ms.Attack != null && !ms.MaxLifeOnly) ent.Attack = Math.Max(0, ent.Attack + fEval.EvalNum(ms.Attack, scope));
                            if (ms.Life != null)
                            {
                                int dl = fEval.EvalNum(ms.Life, scope);
                                ent.MaxLife = Math.Max(1, ent.MaxLife + dl);
                                if (!ms.MaxLifeOnly) ent.Life = Math.Max(1, ent.Life + dl);
                            }
                            break;
                        }
                        case ConditionalNode cn:
                        {
                            var branch = fEval.EvalBool(cn.Condition, scope) ? cn.Then : cn.Else;
                            ReplayFuseBody(branch, scope, ref transformed);
                            break;
                        }
                    }
                }
            }

            for (int f = 1; f <= fuseCount && (ent.Def.HasFuse || (ent.Def.Abilities?.Any(a => a?.Trigger?.Event == CoreEvent.OnFuse) ?? false)); f++)
            {
                ent.Counters[fuseCntKey] = ent.Counters.GetValueOrDefault(fuseCntKey) + 1;
                ent.Counters[fuseCostKey] = ent.Counters.GetValueOrDefault(fuseCostKey) + 1;
                if (ent.FusedKinds.Count < 3)
                    ent.FusedKinds.Add(-f);
                ent.Counters[fuseKindsKey] = ent.FusedKinds.Count;

                if (ent.Def.Abilities == null) continue;
                bool transformed = false;
                foreach (var ab in ent.Def.Abilities)
                {
                    if (ab?.Trigger?.Event != CoreEvent.OnFuse || ab.Body == null) continue;
                    var scope = new VmScope { Owner = ZoneScope.Self, Controller = ent.PlayerId, Source = EntityRef.From(ent) };
                    if (ab.Condition != null && !fEval.EvalBool(ab.Condition, scope)) continue;
                    ReplayFuseBody(ab.Body, scope, ref transformed);
                    if (transformed) break;
                }
            }
        }

        if (zone == ZoneRef.Hand && spellboosts > 0 && TurnRunner.ReadsSpellboost(newDef))
        {
            var sbKey = state.Schema.Counter("spellboost");
            var eval = new VmEval(state);

            static bool TargetsSelf(TargetSpec t)
                => t == null || (t.SourceKind == TargetSourceKind.Slot && t.Slot == TargetSpec.SlotSelf);

            void ReplaySpellboostBody(IReadOnlyList<EffectNode> body, VmScope scope, ref bool transformed)
            {
                if (body == null || transformed) return;
                for (int nIdx = 0; nIdx < body.Count && !transformed; nIdx++)
                {
                    var node = body[nIdx];
                    if (node == null) continue;
                    if (node.If != null && !eval.EvalBool(node.If, scope)) continue;

                    switch (node)
                    {
                        case ModifyCostNode mc when TargetsSelf(mc.Target):
                        {
                            int val = mc.Value != null ? eval.EvalNum(mc.Value, scope) : -1;
                            ent.Cost = mc.Op switch
                            {
                                CostModOp.Add => Math.Max(0, ent.Cost + val),
                                CostModOp.Set => Math.Max(0, val),
                                CostModOp.Halve => (ent.Cost + 1) / 2,
                                _ => ent.Cost,
                            };
                            break;
                        }
                        case ModifyCounterNode mctr when mctr.Target != null && TargetsSelf(mctr.Target) && mctr.Counter.IsValid:
                        {
                            int delta = mctr.Delta != null ? eval.EvalNum(mctr.Delta, scope) : 1;
                            int cur = ent.Counters.GetValueOrDefault(mctr.Counter);
                            ent.Counters[mctr.Counter] = mctr.Op switch
                            {
                                CounterOp.Add => cur + delta,
                                CounterOp.Set => delta,
                                _ => cur,
                            };
                            break;
                        }
                        case ModifyStatsNode ms when TargetsSelf(ms.Target):
                        {
                            if (ms.Op == StatModOp.Add)
                            {
                                if (ms.Attack != null && !ms.MaxLifeOnly) ent.Attack = Math.Max(0, ent.Attack + eval.EvalNum(ms.Attack, scope));
                                if (ms.Life != null)
                                {
                                    int dl = eval.EvalNum(ms.Life, scope);
                                    ent.MaxLife = Math.Max(1, ent.MaxLife + dl);
                                    if (!ms.MaxLifeOnly) ent.Life = Math.Max(1, ent.Life + dl);
                                }
                            }
                            else if (ms.Op == StatModOp.Set)
                            {
                                if (ms.Attack != null && !ms.MaxLifeOnly) ent.Attack = Math.Max(0, eval.EvalNum(ms.Attack, scope));
                                if (ms.Life != null)
                                {
                                    int nl = Math.Max(1, eval.EvalNum(ms.Life, scope));
                                    ent.MaxLife = nl;
                                    if (!ms.MaxLifeOnly) ent.Life = nl;
                                }
                            }
                            break;
                        }
                        case TransformNode tn when TargetsSelf(tn.Target) && tn.IntoCardId > 0:
                        {
                            if (state.CardDefOf(tn.IntoCardId) is { } intoDef)
                            {
                                ent.OriginalDef = null;
                                ent.Def = intoDef;
                                ent.ResetToPrintedValues();
                                ent.Zone = zone;
                                ent.IsRevealed = false;
                                state.MountInnateProperties(ent);
                                transformed = true;
                            }
                            break;
                        }
                        case ConditionalNode cn:
                        {
                            var branch = eval.EvalBool(cn.Condition, scope) ? cn.Then : cn.Else;
                            ReplaySpellboostBody(branch, scope, ref transformed);
                            break;
                        }
                    }
                }
            }

            for (int s = 0; s < spellboosts && TurnRunner.ReadsSpellboost(ent.Def); s++)
            {
                ent.Counters[sbKey] = ent.Counters.GetValueOrDefault(sbKey) + 1;
                if (ent.Def.Abilities == null) continue;
                bool transformed = false;
                foreach (var ab in ent.Def.Abilities)
                {
                    if (ab?.Trigger?.Event != CoreEvent.OnSpellboost || ab.Body == null) continue;
                    var scope = new VmScope { Owner = ZoneScope.Self, Controller = ent.PlayerId, Source = EntityRef.From(ent) };
                    if (ab.Condition != null && !eval.EvalBool(ab.Condition, scope)) continue;
                    ReplaySpellboostBody(ab.Body, scope, ref transformed);
                    if (transformed) break;
                }
            }
        }
    }

    private static void ShuffleZoneInPlace<T>(List<T> list, Random rng)
    {
        for (int i = list.Count - 1; i > 0; i--)
        {
            int j = rng.Next(i + 1);
            (list[i], list[j]) = (list[j], list[i]);
        }
    }
}
````

## `game/src/KernelV3/Battle/BattleState.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

// ============================================================================
// 战斗状态 —— IVmWorld 的真实实现
//
// 它持有两个绝对对等的 PlayerState，是唯一的规则权威。
// MemoryWorld 只是自测用的假世界，这个才是真正跑对局的世界。
//
// 三条不变量（写死在代码里，不是文档）：
//   1. 任何操作只影响 PlayerId 指定的那个玩家，绝不「顺带」改对手
//   2. 区域容量在进入时检查，超限直接去墓地/消失，不触发入场事件
//   3. 只有被「破坏」才触发 OnDestroy 并让 shadow+1；放逐/回手/变形都不算
// ============================================================================

public sealed partial class BattleState : IVmWorld
{
    public PlayerState[] Players { get; } = new PlayerState[2];

    /// <summary>当前回合玩家（0 或 1）。</summary>
    public int ActivePlayer { get; set; }

    /// <summary>
    /// 当前交战对：超进化溢出 1 点伤害必须抢在谢幕曲之前结算
    /// （76-c 3.2 第 4 / 10 步）。
    ///
    /// 由 CombatResolver 在战斗开始时写入、结束时清空。置上之后，
    /// DestroyEntity / DestroyByState 一旦破坏这个防守方，就在发出
    /// OnDestroy **之前**立即结算那 1 点飞脸伤害并锁存胜负 ——
    /// 否则 Strike:/Clash: 的能力击杀会让谢幕曲先把主战者奶回来，
    /// 斩杀就逃走了（179 号文档 P0-4）。
    /// </summary>
    public RuntimeEntity CurrentCombatAttacker { get; set; }
    public RuntimeEntity CurrentCombatDefender { get; set; }

    /// <summary>
    /// 当前交战使用的 CombatResolver。
    ///
    /// 超进化溢出 1 点必须走**统一伤害管线**（屏障 / 减伤 / 伤害上限 /
    /// OnDamaged / Wrath 计数 / 本回合伤害累计），而不是在 BattleState 里
    /// 裸扣 Life。裸扣会直接穿透主战者身上的屏障与减伤护盾
    /// （180 号文档 A1）。
    /// </summary>
    public CombatResolver CurrentCombat { get; set; }

    /// <summary>回合数，先手第 1 回合开始计。</summary>
    public int TurnNumber { get; set; }

    public int PlayerTurnNumber(int playerId) => TurnNumber + Players[playerId].ExtraTurnsStarted;

    private int _winnerByEffect = -1;

    public void WinMatch(int playerId)
    {
        if (playerId is (0 or 1) && Winner() == -1)
            _winnerByEffect = playerId;
    }

    public int Winner()
    {
        if (_winnerByEffect != -1) return _winnerByEffect;

        var p0 = Players[0];
        var p1 = Players[1];
        bool p0Lose = IsLoser(p0) || p1.WonByVictoryCard;
        bool p1Lose = IsLoser(p1) || p0.WonByVictoryCard;
        if (p0Lose && p1Lose) return -2;
        if (p1Lose) return 0;
        if (p0Lose) return 1;
        return -1;
    }

    private static bool IsLoser(PlayerState p)
        => p.LostByLifeOut || p.Leader is { Life: <= 0 } || p.LostByDeckOut;

    public void GrantExtraTurns(int playerId, int count)
    {
        if (playerId is not (0 or 1) || count <= 0) return;
        var player = Players[playerId];
        player.PendingExtraTurns = (int)Math.Min(int.MaxValue, (long)player.PendingExtraTurns + count);
    }

    internal void ResetTurnProgress()
    {
        TurnNumber = 0;
        _winnerByEffect = -1;
        foreach (var player in Players)
        {
            player.PendingExtraTurns = 0;
            player.ExtraTurnsStarted = 0;
            player.ReplacedDeckName = null;
            player.ReplacedDeckMinEntityId = 0;
            player.ReplacedDeckEpoch = 0;
            player.ReplacedDeckBaseCardIds.Clear();
        }
    }

    public GameSchema Schema { get; }
    public DeckDefTable DeckDefs { get; internal set; } = DeckDefTable.CreateDefault();
    public Random Rng { get; }

    /// <summary>
    /// 卡池级主战者计数器定义（含回合生命周期）。
    /// 由 CardPoolRuntime 在创建 BattleState 时注入；
    /// TurnRunner.StartTurn 按 Lifecycle 驱动它们。
    /// </summary>
    public IReadOnlyList<ShadowverseFan.KernelV3.Packs.PoolCounterDef> PoolCounterDefs { get; set; }
        = Array.Empty<ShadowverseFan.KernelV3.Packs.PoolCounterDef>();

    private readonly Dictionary<int, CardDef> _cardPool = new();
    private readonly List<RuntimeEntity> _all = new();
    private readonly Dictionary<int, (RuntimeEntity Pilot, bool PreserveState)> _maneuvers = new();
    // 第三个字段是期限：授予能力也支持「直到回合结束」，
    // 没有它，本回合授予的能力到了下回合依然生效。
    private readonly List<(RuntimeEntity e, AbilityDef ab, DurationKind dur, int casterPid)> _granted = new();
    private readonly List<(int playerId, SymbolId<CounterTag> ctr, AbilityDef ab)> _grantedCounters = new();
    private int _nextEntityId = 1;
    private long _nextBoardEntryOrder = 1;

    private readonly bool _loadInstalledContent;
    public bool CaptureBattleLogs { get; init; } = true;

    public BattleState(GameSchema schema = null, int seed = 0, MatchRules rules = null,
        bool loadInstalledContent = true)
    {
        _loadInstalledContent = loadInstalledContent;
        Schema = schema ?? GameSchema.CreateDefault();
        // 默认标准规则：所有现有测试不传 rules，行为与改造前完全一致。
        Rules = rules ?? MatchRules.CreateStandard();
        // 编译器要读阈值，而它只拿得到 Schema —— 这里把规则同步过去。
        Schema.Rules = Rules;
        Rng = seed == 0 ? new Random() : new Random(seed);
        Players[0] = new PlayerState { PlayerId = 0 };
        Players[1] = new PlayerState { PlayerId = 1 };

        // 规则里声明的上限必须落到 Schema.CounterLimits，
        // 否则 WriteCounter 的钳制仍按内置值走 —— 改了规则却不生效。
        Schema.CounterLimits["pp"] = (0, Math.Max(Rules.MaxPpCap, Rules.InitialMaxPp));
        Schema.CounterLimits["max_pp"] = (0, Math.Max(Rules.MaxPpCap, Rules.InitialMaxPp));
        Schema.CounterLimits["ep"] = (0, Rules.MaxEpCap);
        Schema.CounterLimits["sep"] = (0, Rules.MaxSepCap);

        // 具名牌组优先从 data/packs 加载（与内置回落表合并：同名时卡包覆盖）。
        // 少了这一步，卡包里定义的「自定义牌组」在换牌库时仍然查不到。
        try
        {
            var packsRoot = _loadInstalledContent ? Packs.CardPackLoader.ResolvePacksRoot() : null;
            if (packsRoot != null)
            {
                var all = Packs.CardPackLoader.LoadAll(packsRoot);

                // 牌组成员通常按**卡名**写（跨包引用必须如此），
                // 所以要先建一张「卡名 → 卡号」表再解析。
                // 只认 CardId 会让按名写的牌组整个丢掉，表现为
                // 「未定义的具名牌组: [a deck of 40 cards]」。
                var nameToId = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
                foreach (var pk in all)
                    foreach (var c in pk.Cards)
                        if (c.CardId > 0 && !string.IsNullOrEmpty(c.NameEng))
                            nameToId[c.NameEng] = c.CardId;

                var packed = new DeckDefTable();
                foreach (var pk in all)
                {
                    foreach (var nd in pk.NamedDecks)
                    {
                        var entries = new List<DeckEntry>();
                        foreach (var e in nd.Entries)
                        {
                            int id = e.CardId;
                            if (id <= 0 && !string.IsNullOrEmpty(e.CardName)
                                && nameToId.TryGetValue(e.CardName, out var resolved))
                                id = resolved;
                            if (id > 0) entries.Add(new DeckEntry(id, e.Copies));
                        }
                        if (entries.Count > 0) packed.Register(nd.DeckName, entries);
                    }
                }
                // 卡包里的定义合并进回落表：卡包优先，但回落里独有的（如占位牌组）保留。
                var merged = DeckDefTable.CreateDefault();
                foreach (var name in packed.Names())
                    merged.Register(name, packed.TryGet(name));
                DeckDefs = merged;
            }
        }
        catch
        {
            // 读不到卡包就用回落表：卡包是可选内容，不是运行前提。
        }

        // 可堆叠资源规格在**构造时就注册**，不等到 RegisterBuiltinTokens。
        // 规格描述的是「计数器怎么绑定护符」，属于规则而非卡；
        // 放在注册卡时才做，会让只用 SpawnCard 布置的测试拿不到规格，
        // 表现为「土之印不合并、也不受保护」。
        RegisterCoreStackSpecs();
    }

    /// <summary>
    /// 本局的规则集。
    ///
    /// 20 血、5 格、7 觉醒、10 费上限、第 5 回合解锁进化……
    /// 这些常数过去散落在引擎各处写死；现在统一从这里读，
    /// DIY 卡池才能真正做到「不改引擎就改规则」。
    /// </summary>
    public MatchRules Rules { get; }

    /// <summary>
    /// 本局的先手玩家（0/1）。
    /// TurnNumber 的递增靠它判断「这是不是本局第一个回合」——
    /// 写死 playerId == 0 会让「玩家 1 先手」的开局把 TurnNumber 卡在 0。
    /// </summary>
    public int FirstPlayer { get; set; } = 0;

    /// <summary>
    /// 本局所属的卡池视图（发现与随机生成要查它）。
    ///
    /// 可以为 null —— 那时发现类效果会直接报「本局未绑定卡池」，
    /// 而不是静默生成一张白卡。宁可炸得清楚，也不要悄悄错。
    /// </summary>
    public Packs.CardPool Pool { get; set; }

    /// <summary>本局可发现的候选卡（标准发现查 Pool，混沌发现查 Catalog）。</summary>
    /// <summary>
    /// 某区域的容量上限。
    ///
    /// 之前到处直接调静态的 PlayerState.Capacity(zone)/MaxBoard/MaxHand，
    /// 那些是写死的 5/9/5 —— MatchRules 里改了参数毫无作用。
    /// </summary>
    public int CapacityOf(ZoneRef z) => z switch
    {
        ZoneRef.Board => Rules.MaxBoardSize,
        ZoneRef.Hand => Rules.MaxHandSize,
        ZoneRef.CrestArea => Rules.MaxCrestSize,
        _ => PlayerState.Capacity(z),
    };

    /// <summary>
    /// 发现候选池。
    ///
    /// 126 轮起**放弃跨卡池「混沌发现」**：无论 chaos 参数为何，
    /// 一律只从当前对局启用的卡池取候选。
    /// 理由：混沌发现会引入未启用卡包的外部卡，既难维护，又会在联机中
    /// 破坏赛制纯净性（对手没有这张卡，防作弊快照也对不上）。
    /// chaos 参数保留以兼容既有调用点，但不再产生任何分支差异。
    /// </summary>
    public IEnumerable<Ast.CardDef> EnumerateDiscoverPool(bool chaos, bool includeTokens = false)
    {
        if (Pool == null) yield break;
        foreach (var c in Pool.EnumerateCurrentPoolDiscover(includeTokens)) yield return c;
    }

    /// <summary>
    /// 开局扫描信仰（R-1.2 / c-2.1 第 2 步）。
    /// 牌组里每张「带信仰能力」的卡，在开局就在纹章区生成一个对应信仰实体，
    /// 初始信仰值 = 0。同名信仰只生成一个。
    /// 只有开局就在牌组里的卡才会生成信仰，对战中途加入的不算。
    /// </summary>
    public void SetupFaith()
    {
        var faithKey = Schema.Counter("faith");
        for (int pid = 0; pid < 2; pid++)
        {
            var p = Players[pid];
            var seen = new HashSet<int>();
            foreach (var card in p.Deck)
            {
                if (card.Def == null) continue;
                if (!DefinesFaith(card.Def)) continue;
                if (!seen.Add(card.Def.CardId)) continue;

                // 信仰实体用 Faith 卡种（不是 Crest），
                // 这样「纹章相关效果」会自然排除它。
                int fid = FaithEntityIdBase + card.Def.CardId;
                if (!_cardPool.ContainsKey(fid))
                {
                    // 优先用主人卡内嵌的定义（带 Abilities）：
                    // 卡面正文只写「信仰」，它的效果文本在主人卡的 alt_modes 里。
                    // 不接这条，开局生成的信仰就是个没有能力的空壳。
                    var fd = card.Def.FaithDef;
                    int artId = card.Def.ArtCardId > 0 ? card.Def.ArtCardId : card.Def.CardId;
                    _cardPool[fid] = fd != null
                        ? new CardDef
                        {
                            CardId = fid,
                            ArtCardId = artId,
                            Name = fd.Name ?? card.Def.Name,
                            Kind = CardKind.Faith,
                            BaseCost = fd.BaseCost,
                            Abilities = fd.Abilities,
                            InnateKeywords = fd.InnateKeywords,
                            InnateCounters = fd.InnateCounters,
                            SourceText = fd.SourceText,
                        }
                        : new CardDef
                        {
                            CardId = fid,
                            ArtCardId = artId,
                            Name = card.Def.Name,
                            Kind = CardKind.Faith,
                            BaseCost = 0,
                        };
                }
                var fe = CreateEntity(fid, ZoneRef.CrestArea, pid);
                if (fe == null) continue;
                fe.IsFaith = true;
                fe.FaithOwner = pid;
                // 信仰是整局永驻面板资源，没有吟唱倒计时。
                // MountInnateProperties 可能按 FaithDef 的 CostSpec 挂上 countdown，
                // 那会让它在 StepCrestArea 里逐回合递减并最终消失。先剔掉。
                fe.Counters.Remove(Schema.Counter("countdown"));
                fe.Counters[faithKey] = 0;
            }
        }
    }

    /// <summary>该卡是否定义了信仰（卡面提到 faith）。</summary>
    private static bool DefinesFaith(CardDef def)
    {
        if (def == null) return false;

        // 铁律：只要卡片挂了 FaithDef（来自 alt_modes 或 DIY 关联信仰），就定义了信仰。
        // 《古旧天晶》的正文一个 faith 都没提——信仰完整写在它的 alt_modes 里，
        // 只扫 Abilities 会漏掉它，开局连信仰图标都不生成。
        if (def.FaithDef != null) return true;

        if (def.Abilities == null) return false;
        foreach (var ab in def.Abilities)
        {
            if (ab == null) continue;
            if (MentionsFaith(ab.Condition)) return true;
            foreach (var n in ab.Body ?? Array.Empty<EffectNode>())
                if (MentionsFaithNode(n)) return true;
        }
        return false;
    }

    private static bool MentionsFaithNode(EffectNode n)
    {
        if (n == null) return false;
        if (MentionsFaithNum(ReflectNum(n))) return true;
        // 必须递归进复合节点：「Reduce your faith's value by 10 to ...」
        // 现在整段被包在 ConditionalNode 里（资源不足时不许白嫖），
        // 只看顶层节点会把这张卡判成「不用信仰」，SetupFaith 于是不生成信仰实体。
        if (n is ConditionalNode c)
            return MentionsFaithBool(c.Condition)
                || (c.Then ?? Array.Empty<EffectNode>()).Any(MentionsFaithNode)
                || (c.Else ?? Array.Empty<EffectNode>()).Any(MentionsFaithNode);
        return false;
    }

    /// <summary>条件表达式里是否引用了 faith 计数器。</summary>
    private static bool MentionsFaithBool(BoolExpr b) => b switch
    {
        null => false,
        CompareExpr cmp => MentionsFaithNum(cmp.Left) || MentionsFaithNum(cmp.Right),
        AndExpr and => (and.Items ?? Array.Empty<BoolExpr>()).Any(MentionsFaithBool),
        OrExpr or => (or.Items ?? Array.Empty<BoolExpr>()).Any(MentionsFaithBool),
        _ => false,
    };

    private static NumExpr ReflectNum(EffectNode n) => n switch
    {
        // ModifyCounterNode 的 Counter 就是目标计数器：指向 faith 就说明该卡用到信仰。
        // 不能去 Delta 里找 —— "Reduce your faith's value by 10" 的 Delta 是算术式。
        ModifyCounterNode mc => mc.Counter.Name == "faith"
            ? NumExpr.Ctr(mc.Counter)
            : mc.Delta,
        RestoreLifeNode r => r.Amount,
        AdjustLifeNode a => a.Value,
        _ => null,
    };

    private static bool MentionsFaithNum(NumExpr e)
    {
        if (e == null) return false;
        if (e.Op == NumOp.Counter && e.Counter.Name == "faith") return true;
        if (e.Args != null) foreach (var a in e.Args) if (MentionsFaithNum(a)) return true;
        return false;
    }

    private static bool MentionsFaith(BoolExpr b)
    {
        if (b is CompareExpr c) return MentionsFaithNum(c.Left) || MentionsFaithNum(c.Right);
        if (b is AndExpr a) return a.Items.Any(MentionsFaith);
        if (b is OrExpr o) return o.Items.Any(MentionsFaith);
        return false;
    }

    // ---------- 卡池 ----------    // ---------- 卡池 ----------

    /// <summary>
    /// 效果召唤时「卡池里找不到定义」的次数。
    ///
    /// 正常对局必须恒为 0。它非零说明有衍生卡没注册 ——
    /// 这类失败本身不会抛异常，只会静默生成空壳实体，
    /// 所以必须有一个可断言的计数把它暴露出来。
    /// </summary>
    public int UnresolvedSpawnCount { get; private set; }

    public void RegisterCard(CardDef def)
    {
        if (def != null) _cardPool[def.CardId] = def;
    }

    /// <summary>
    /// 注册引擎内置的衍生卡与官方具名牌组卡。
    ///
    /// 这些都是「效果会生成、但玩家牌组里没有」的卡：
    /// 召唤出来的 Fairy / Bat / 神器分档卡、土之印与线索护符、
    /// 以及 Apocalypse Deck 的四张。不注册的话：
    ///   · SpawnCard 拿不到 CardDef，造出 Def == null 的空壳实体
    ///   · 换牌库后抽上来的卡打不出去
    ///   · 召唤出的 Fairy 没有 Pixie 兵种，纹章监听不到
    ///
    /// 幂等：重复调用只会覆盖成同一份定义。
    /// </summary>
    /// <summary>
    /// 衍生卡的真实卡面文本。为空表示它本来就没有效果。
    ///
    /// 不挂这些文本，衍生法术就是白板：打出去什么都不发生，
    /// 而「什么都没发生」与「效果生效了但没观测到」在测试里长得一模一样，
    /// 是最容易蒙混过关的一类空白。
    /// </summary>

    public void RegisterBuiltinTokens(Lang.Lexicon lex = null)
    {
        if (!_loadInstalledContent) return;

        void Token(int id, string name, CardKind kind, int cost, int atk, int life,
                   string[] traits, string packText, params string[] keywords)
        {
            if (_cardPool.ContainsKey(id)) return;
            var trs = new List<SymbolId<TraitTag>>();
            foreach (var t in traits ?? Array.Empty<string>()) trs.Add(Schema.Trait(t));
            var kws = new List<SymbolId<KeywordTag>>();
            foreach (var k in keywords ?? Array.Empty<string>()) kws.Add(Schema.Keyword(k));

            // 有卡面文本的衍生卡必须真的编译出能力 —— 否则它是个白板，
            // 而「白板」与「效果已生效但没观测到」在测试里无法区分。
            //
            // 文本只取卡包里写的：衍生卡与普通卡同源，没有内置回落表。
            IReadOnlyList<Ast.AbilityDef> abilities = Array.Empty<Ast.AbilityDef>();
            string text = null;
            // 文本只从卡包取：衍生卡与普通卡同源，没有内置回落表。
            string src = string.IsNullOrWhiteSpace(packText) ? null : packText;
            if (lex != null && !string.IsNullOrWhiteSpace(src))
            {
                text = src;
                var r = new Lang.EnglishCompiler(lex).Compile(src, null, name, id);
                if (r.Errors.Count == 0) abilities = r.Abilities;
            }

            RegisterCard(new CardDef
            {
                CardId = id, Name = name, Kind = kind,
                BaseCost = cost, BaseAttack = atk, BaseLife = life,
                Traits = trs, InnateKeywords = kws,
                Abilities = abilities, SourceText = text,
            });
        }

        // 从 packs/*/pack.json 加载衍生卡（引擎零硬编码卡牌）。
        // 读不到就是没有卡：衍生卡与普通卡同源，不存在内置定义。
        var tokens = LoadTokenEntriesFromPacks();
        foreach (var t in tokens)
        {
            // params string[] 必须用展开语法传，直接丢数组会被当成单个参数。
            Token(t.id, t.name, t.kind, t.cost, t.atk, t.life, t.traits,
                  t.text, t.keywords ?? Array.Empty<string>());
        }
    }

    /// <summary>
    /// 从 packs 目录读取全部卡包，取出衍生卡条目。
    ///
    /// 读不到就回落到内置表 —— 但回落不是「无所谓」：
    /// 它意味着「引擎又退回硬编码」，只是不至于让测试挂掉。
    /// </summary>
    private List<(int id, string name, CardKind kind, int cost, int atk, int life,
                  string[] traits, string[] keywords, string text)> LoadTokenEntriesFromPacks()
    {
        var list = new List<(int, string, CardKind, int, int, int, string[], string[], string)>();
        try
        {
            var root = Packs.CardPackLoader.ResolvePacksRoot();
            if (root != null)
            {
                foreach (var pack in Packs.CardPackLoader.LoadAll(root))
                {
                    // 卡包里的可堆叠资源规格一并注册（核心包声明 earth_sigil / clues）。
                    foreach (var spec in pack.StackableAmulets)
                        Schema.StackableAmulets[spec.CounterName] = spec;

                    foreach (var c in pack.Cards)
                    {
                        if (!c.IsToken) continue;
                        // 关键词必须从卡包读出来。之前这里是一个空列表 + 一句
                        // 「关键词字段单独存在」的注释，结果守护魔像丢了【守护】、
                        // 寂静骑士丢了【疾驰】—— 卡面中文完全正常，查不出来。
                        list.Add((c.CardId, c.NameEng, c.Kind, c.Cost, c.Attack, c.Life,
                                  c.Traits.ToArray(), c.Keywords.ToArray(), c.Text));
                    }
                }
            }
        }
        catch
        {
            // 读卡包失败时静默回落到内置表：卡包是可选内容，不是运行前提。
        }

        // 没有任何回落表：衍生卡与其他卡一样，只能来自卡包。
        // 读不到 data/packs 就是真的没有卡，而不是「退回一套内置定义」。
        return list;
    }

    /// <summary>注册核心包的两条可堆叠护符规格（幂等）。</summary>
    private void RegisterCoreStackSpecs()
    {
        if (Schema.StackableAmulets.ContainsKey("earth_sigil")) return;

        Schema.StackableAmulets["earth_sigil"] = new StackableAmuletSpec(
            CounterName: "earth_sigil",
            DefaultTokenCardId: MagicSedimentCardId,
            MatchTraitName: "土之印",          // 补齐土之印兵种匹配（178 号文档 8.2）
            MergePolicy: StackMergePolicy.AbsorbQuietly,
            ProtectedFromAbilities: true);

        Schema.StackableAmulets["clues"] = new StackableAmuletSpec(
            CounterName: "clues",
            DefaultTokenCardId: ClueDefaultCardId,
            MatchTraitName: "证据",            // 线索按兵种认同类（换过卡面也算）
            MergePolicy: StackMergePolicy.BanishOld,
            ProtectedFromAbilities: true);
    }

    public CardDef CardDefOf(int cardId)
    {
        if (_cardPool.TryGetValue(cardId, out var d)) return d;

        // 回退到全量宇宙总表：混沌发现可能选中「未启用卡包」里的卡，
        // 那只查本局的 _cardPool 会拿到 null —— 于是造出 Def == null 的白板空壳
        // 并让 UnresolvedSpawnCount 递增。
        var fromCatalog = Pool?.Catalog?.TryGetCard(cardId);
        if (fromCatalog != null)
        {
            _cardPool[cardId] = fromCatalog;      // 顺手登记，后续不再回退
            return fromCatalog;
        }
        return null;
    }

    // ---------- 计数器：一律按绝对玩家编号 ----------

    /// <summary>
    /// 检查并触发该玩家的进化 / 超进化解锁。
    ///
    /// 解锁前 EP / SEP 恒为 0，且任何能力都无法给予或回复 ——
    /// 否则「若已解锁超进化」这类条件在第 1 回合就判真，
    /// 而「回复 1 点进化点」也能提前把豆加上去。
    ///
    /// 在 StartTurn 里主动调一次；ReadCounter / WriteCounter 里再惰性调一次，
    /// 兼容单元测试直接改 TurnNumber 而不走 StartTurn 的场景。
    /// </summary>
    public void CheckAndUnlockEvolution(int playerId)
    {
        if (playerId is < 0 or > 1) return;
        var p = Players[playerId];

        int playerTurn = PlayerTurnNumber(playerId);
        int epTurn = Rules.EvolveUnlockTurn(playerId, FirstPlayer);
        if (!p.EpUnlocked && (playerTurn > epTurn
            || (playerTurn == epTurn && ActivePlayer == playerId)))
        {
            p.EpUnlocked = true;
            var epKey = Schema.Counter("ep");
            p.Counters[epKey.Id] = Schema.ClampCounter(epKey, p.InitialEpToGrant);
        }

        int sepTurn = Rules.SuperEvolveUnlockTurn(playerId, FirstPlayer);
        if (Rules.SuperEvolutionEnabled && !p.SepUnlocked && (playerTurn > sepTurn
            || (playerTurn == sepTurn && ActivePlayer == playerId)))
        {
            p.SepUnlocked = true;
            var sepKey = Schema.Counter("sep");
            p.Counters[sepKey.Id] = Schema.ClampCounter(sepKey, p.InitialSepToGrant);
        }
    }

    /// <summary>该玩家本局是否已到达进化解禁时点（与当前剩余 EP 无关）。</summary>
    public bool IsEvolveUnlocked(int playerId)
    {
        if (playerId is < 0 or > 1) return false;
        CheckAndUnlockEvolution(playerId);
        return Players[playerId].EpUnlocked;
    }

    /// <summary>该玩家本局是否已到达超进化解禁时点（与当前剩余 SEP 无关）。</summary>
    public bool IsSuperEvolveUnlocked(int playerId)
    {
        if (playerId is < 0 or > 1 || !Rules.SuperEvolutionEnabled) return false;
        CheckAndUnlockEvolution(playerId);
        return Players[playerId].SepUnlocked;
    }

    public int ReadCounter(int playerId, SymbolId<CounterTag> counter)
    {
        if (playerId < 0 || playerId > 1) return 0;

        // Rally (N) 的计数器名在两侧不一致：
        //   编译期（EnglishCompiler）写的是 "match_play"
        //   运行期（TurnRunner / MatchRunner / 本类）累加的是 "rally"
        // 于是全卡池所有 Rally (N) 条件在运行时永远读到 0、永不满足。
        // 这里做别名转发，而不是去改 AST 打印字符串（那会打翻一批文档验收断言）。
        if (counter.IsValid && string.Equals(counter.Name, "match_play", StringComparison.Ordinal))
            counter = Schema.Counter("rally");

        // 解锁前一律读成 0：条件判定不该看到未解锁的点数。
        if (counter.IsValid && counter.Name == "ep")
        {
            CheckAndUnlockEvolution(playerId);
            if (!Players[playerId].EpUnlocked) return 0;
        }
        else if (counter.IsValid && counter.Name == "sep")
        {
            if (!Rules.SuperEvolutionEnabled) return 0;
            CheckAndUnlockEvolution(playerId);
            if (!Players[playerId].SepUnlocked) return 0;
        }

        // 信仰值住在信仰实体身上，不在玩家身上。
        // 这样做的好处：信仰占纹章区一格、同名唯一、而且可以单独被授予能力，
        // 同时不会被「纹章造成伤害」这类效果误伤。
        var faith = FindFaith(playerId);
        if (faith != null && counter.Name == "faith")
            return faith.Counters.TryGetValue(counter, out var fv) ? fv : 0;

        if (counter.Name == "earth_sigil")
        {
            var sigil = FindEarthSigil(playerId);
            return sigil != null && sigil.Counters.TryGetValue(counter, out var sv) ? sv : 0;
        }
        if (counter.Name == "clues")
        {
            var clue = FindClue(playerId);
            return clue != null && clue.Counters.TryGetValue(counter, out var cv) ? cv : 0;
        }
        // crest 作为玩家级读取时，语义是「你有几个纹章」——
        // 以纹章区里的实体个数为准，不读那个镜像计数器。
        //
        // **必须排除信仰**：信仰与纹章共用纹章区（两者都占一格、都同名唯一），
        // 但 76-c 第一章明写「在卡牌文本判定中，纹章不包括信仰」。
        // 不排除的话，3 纹章 + 1 信仰会读成 4，所有「你有 N 个纹章」都偏大。
        if (counter.Name == "crest")
            return Players[playerId].CrestArea.Count(e => e != null && !e.IsFaith);

        return Players[playerId].Counters.TryGetValue(counter.Id, out var v) ? v : 0;
    }

    public void WriteCounter(int playerId, SymbolId<CounterTag> counter, int value)
    {
        if (playerId < 0 || playerId > 1) return;

        if (counter.Name == "max_pp" && value < ReadCounter(playerId, counter)
            && HasEffectiveKeyword(Players[playerId].Leader, Schema.Keyword("cannot_reduce_pp"))) return;

        // 解锁前无论谁想加 EP / SEP 都拦下并清零 ——
        // 只把开局点数设成 0 是不够的，「回复 1 点进化点」照样能加上去。
        if (counter.IsValid && counter.Name == "ep")
        {
            CheckAndUnlockEvolution(playerId);
            if (!Players[playerId].EpUnlocked)
            {
                Players[playerId].Counters[counter.Id] = 0;
                return;
            }
        }
        else if (counter.IsValid && counter.Name == "sep")
        {
            CheckAndUnlockEvolution(playerId);
            if (!Rules.SuperEvolutionEnabled || !Players[playerId].SepUnlocked)
            {
                Players[playerId].Counters[counter.Id] = 0;
                return;
            }
        }
        var faith = FindFaith(playerId);
        if (faith != null && counter.Name == "faith")
        {
            faith.Counters[counter] = Schema.ClampCounter(counter, value);
            return;
        }

        // 土之印 / 线索的层数都住在场上的护符实体上（R-6.2）。
        // 写入时若没有护符且值 > 0，先召唤一个。
        if (counter.Name == "earth_sigil" || counter.Name == "clues")
        {
            bool isSigil = counter.Name == "earth_sigil";
            var holder = isSigil ? FindEarthSigil(playerId) : FindClue(playerId);
            int clamped = Schema.ClampCounter(counter, value);

            if (holder == null)
            {
                if (clamped <= 0) { Players[playerId].Counters[counter.Id] = 0; return; }
                holder = isSigil ? SummonEarthSigil(playerId) : SummonClue(playerId);
                if (holder == null || holder.Zone != ZoneRef.Board)
                {
                    Players[playerId].Counters[counter.Id] = 0;
                    return;
                }
            }

            holder.Counters[counter] = clamped;
            Players[playerId].Counters[counter.Id] = clamped;

            // 层数归 0：护符立即破坏
            if (clamped <= 0) DestroyEntity(holder, byRule: true);
            return;
        }

        // 钳制到该计数器自己的范围（pp 0..10 / ep 0..2 …）
        Players[playerId].Counters[counter.Id] = Schema.ClampCounter(counter, value);
    }

    /// <summary>Magic Sediment（土之印衍生护符，90031210）。
    /// 场上最多只存在 1 个；Gain N earth sigils 若场上已有，直接给它加层；
    /// 若没有，召唤一个层数为 N 的 Magic Sediment。</summary>
    public const int MagicSedimentCardId = 90031210;

    /// <summary>默认 Clue 护符：Divine Evidence（90001210）。</summary>
    public const int ClueDefaultCardId = 90001210;

    /// <summary>信仰实体的卡 ID 偏移量，避免与真实卡冲突。</summary>
    public const int FaithEntityIdBase = 900000;

    /// <summary>
    /// <summary>
    /// 用给定的 CardDef 直接造一个纹章实体（不查卡池）。
    ///
    /// 纹章与主人卡共用卡号时，卡池里存的是主人卡的随从定义；
    /// 走 CreateEntity(cardId) 会把随从当纹章。这里显式用传入的 def。
    /// </summary>
    private RuntimeEntity CreateCrestEntity(int cardId, CardDef def, ZoneRef zone, int playerId)
    {
        if (def == null) return null;
        var e = new RuntimeEntity
        {
            EntityId = AllocateEntityId(),
            EntrySerial = 1,
            Def = def,
            PlayerId = playerId,
            Zone = zone,
            Attack = def.BaseAttack,
            Life = def.BaseLife,
            Cost = def.BaseCost,
        };
        e.MaxLife = e.Life;
        // 与 CreateEntity 保持一致：装配卡面常驻属性（兵种/关键词/初始计数器/
        // PassiveAura/Countdown），并登记进 _all 活体。
        // 漏了 MountInnateProperties 纹章就没有自己的兵种与关键词；
        // 漏了 _all.Add 则 GetLive 找不到它，按区域解析全部落空。
        MountInnateProperties(e);
        _all.Add(e);
        PlaceInZone(e, zone, playerId);
        if (zone == ZoneRef.Deck && _deckBatchDepth[playerId] == 0)
            SyncResonanceBaseline(playerId);
        return e;
    }

    /// <summary>
    /// 获得一个纹章（R-6.2）。
    /// 纹章不是普通召唤：它自有同名唯一与区域上限两道门槛，
    /// 而且两道都是「安静失败」——不进墓地、不触发任何事件。
    /// </summary>
    public RuntimeEntity GainCrest(int cardId, string cardName, int playerId, CardDef crestDef = null)
    {
        if (playerId is < 0 or > 1) return null;

        CardDef def = null;

        // 优先用主人卡内嵌的定义：那是唯一带 Abilities 的来源。
        // 没有它才会退到卡池按名字查 —— 而那一步有两个已知陷阱：
        //   1. 查到的多半是空壳，纹章拿得到但没有能力；
        //   2. 若卡池里存在**同名随从**（Aria, Lady of the Woods 就是），
        //      会把随从本体当成纹章塞进纹章区，卡种、身材全错。
        if (crestDef != null)
        {
            // 树章必须有自己的号段 id，**绝不能沿用主人卡的 CardId**：
            // Aria 的随从卡与她的纹章同名不同物，共用 id 会让 CreateEntity
            // 从卡池取到随从定义 —— 纹章的 Abilities 直接变成空。
            // 一律走 ResolveCrestCardId 合成（它在同一卡名下是幂等的）。
            // 纹章与主人卡**同 ID**：两者本就同名，且纹章定义只存在于
            // 主人卡的 CrestDef 里，不参与卡池编号，因此不存在号冲突。
            // 卡号是唯一真相，不再拿名字做哈希反推。
            //
            // 前提：绝不能用 _cardPool[主人的号] = 纹章定义 去覆盖随从定义，
            // 否则之后召唤该随从会拿到纹章。实体在这里直接构造，不查卡池。
            int synth = crestDef.CardId > 0 ? crestDef.CardId : cardId;
            if (synth <= 0)
                synth = ResolveCrestCardId(crestDef.Name ?? cardName ?? CrestFallbackName);
            if (synth <= 0) return null;
            def = crestDef.CardId == synth
                ? crestDef
                : new CardDef
                {
                    CardId = synth,
                    Name = crestDef.Name,
                    Kind = crestDef.Kind,
                    BaseCost = crestDef.BaseCost,
                    BaseAttack = crestDef.BaseAttack,
                    BaseLife = crestDef.BaseLife,
                    Abilities = crestDef.Abilities,
                    InnateKeywords = crestDef.InnateKeywords,
                    InnateCounters = crestDef.InnateCounters,
                    // 兵种必须一并搬过来：重建 CardDef 时漏掉它，
                    // 纹章自己的兵种判定（以及任何按兵种筛选的效果）全部失明。
                    Traits = crestDef.Traits,
                    Clan = crestDef.Clan,
                    HasFuse = crestDef.HasFuse,
                    FuseMaterialFilter = crestDef.FuseMaterialFilter,
                    SourceText = crestDef.SourceText,
                    // 纹章是合成号段，没有自己的立绘文件；
                    // 溯源面板要回到主人卡的图，否则条目全是空底色。
                    ArtCardId = crestDef.ArtCardId > 0
                        ? crestDef.ArtCardId
                        : (crestDef.CardId > 0 && crestDef.CardId < CrestSynthCardIdBase ? crestDef.CardId : cardId),
                };
            cardId = synth;
            // 注意：这里**不能**写 _cardPool[cardId] = def。
            // 纹章与主人卡共用卡号时，那会把随从定义覆盖成纹章定义。
            // 实体在下方直接构造（见 CreateCrestEntityFromDef）。
        }

        if (def == null && cardId > 0) _cardPool.TryGetValue(cardId, out def);
        if (def == null && !string.IsNullOrEmpty(cardName))
        {
            // 按名字兜底时**只认 Crest 卡种**：绝不能把同名随从当纹章。
            foreach (var kv in _cardPool)
            {
                if (kv.Value == null || kv.Value.Name != cardName) continue;
                if (kv.Value.Kind != CardKind.Crest && kv.Value.Kind != CardKind.Faith) continue;
                def = kv.Value; cardId = kv.Key; break;
            }
        }
        if (def == null)
        {
            // 卡池里没有这张纹章：按卡名合成一个 cardId，保证同名唯一能生效。
            // 绝不能用 string.GetHashCode()：.NET 默认开启字符串哈希随机化
            // （UseRandomizedStringHashAlgorithm），同一个卡名在两个进程里会得到
            // 不同的值，于是「同名唯一」「存档 / 回放 / 网络同步」全部失配。
            //
            // 旧实现另有两处隐患，这里一并收口：
            //   · '%' 在 C# 里可以为负，取负号之后基址丢失，id 会掉出保留号段；
            //   · 撞车时 if (!ContainsKey) 静默跳过写入，两个不同卡名共用同一 cardId。
            int synthId = ResolveCrestCardId(cardName ?? CrestFallbackName);
            if (synthId <= 0) return null;   // 号段耗尽：安静失败，绝不覆盖已有卡
            cardId = synthId;
            _cardPool.TryGetValue(cardId, out def);
        }
        if (def == null) return null;

        // 纹章必须以 Crest 卡种进入纹章区。
        //
        // 这里**直接构造实体**，不走 CreateEntity(cardId) —— 纹章与主人卡共用
        // 卡号时，CreateEntity 会从 _cardPool 取到主人卡的随从定义，
        // 造出来的「纹章」卡种、身材、能力全错。def 已经在上面备好。
        var e = CreateCrestEntity(cardId, def, ZoneRef.CrestArea, playerId);
        if (e == null) return null;
        if (e.Zone != ZoneRef.CrestArea) return null;   // 同名或满员：安静失败

        // 纹章带自己的计数器（初始 1）。
        // "Delay the counts of all your crests by 1" 改的就是它，
        // 而不是玩家级的 crest 计数器（那个是「你有几个纹章」）。
        var crestKey = Schema.Counter("crest");
        e.Counters[crestKey] = 1;

        // 「When you gain this crest」的触发点：纹章进入纹章区就算获得。
        // 不能走 NotifySummoned —— 它第一行就是 `if (e.Zone != Board) return;`，
        // 而纹章的 Zone 是 CrestArea，会被直接退回，事件永远发不出去。
        EmitEvent(new VmEvent { Kind = CoreEvent.OnEnterField, Subject = EntityRef.From(e) });
        return e;
    }

    /// <summary>纹章实体的卡 ID 偏移量（旧号段，已废弃：只覆盖 1e5 个槽位，且原实现
    /// 依赖随机化的 string.GetHashCode）。仅为兼容既有引用保留；
    /// 新的合成走 <see cref="CrestSynthCardIdBase"/>。</summary>
    public const int CrestEntityIdBase = 970000;

    /// <summary>按卡名合成纹章 cardId 的保留号段起点，区间 [400000000, 499999999]。
    ///
    /// 号段选择依据（实测）：真实 card_id 只落在 [10001110, 90074320]；
    /// 既有保留常量是 FaithEntityIdBase = 900000、LeaderCardIdBase = 990000、
    /// MagicSedimentCardId = 90031210、ClueDefaultCardId = 90001210 —— 全都远低于 4 亿。
    /// 因此这个区间既不与真实卡号重叠，也不与任何既有保留号段重叠。</summary>
    public const int CrestSynthCardIdBase = 400000000;

    /// <summary>合成号段容量。1e8 个槽位下 FNV-1a 的碰撞概率可忽略，
    /// 但仍必须线性探测兜底（见 <see cref="ResolveCrestCardId"/>）。</summary>
    public const int CrestSynthSlots = 100000000;

    private const string CrestFallbackName = "Crest";

    /// <summary>卡名 → 纹章 cardId 的**确定性**映射。
    ///
    /// 哈希是自实现的 FNV-1a-64（按 UTF-16 码元逐字节），只依赖卡名本身，
    /// 与进程、平台、.NET 的字符串哈希随机化无关 —— 同一卡名在任何进程、
    /// 任何调用顺序下都得到同一个 id。
    ///
    /// 防碰撞：算出的槽位若已被**另一个**卡名占用，按 probe = 1, 2, … 换偏移基
    /// 重算，直到找到空槽或命中同名。全程绝不覆盖卡池里已有的定义，
    /// 也不会静默返回一个撞车的 id。
    ///
    /// 返回 0 表示号段探尽，调用方按安静失败处理。</summary>
    private int ResolveCrestCardId(string cardName)
    {
        if (string.IsNullOrEmpty(cardName)) cardName = CrestFallbackName;

        // 同一个卡名在本进程内已分配过：直接复用。
        if (_crestNameToCardId.TryGetValue(cardName, out int known)) return known;

        string ownerName = null;
        for (int probe = 0; probe < CrestSynthSlots; probe++)
        {
            int id = CrestSynthCardIdBase + (int)(CrestNameHash(cardName, probe) % (ulong)CrestSynthSlots);

            if (!_cardPool.TryGetValue(id, out var occupant))
            {
                _cardPool[id] = new CardDef { CardId = id, Name = cardName, Kind = CardKind.Crest };
                _crestNameToCardId[cardName] = id;
                return id;
            }

            // 槽位被占：同名则复用（可能是别处注册进来的定义），异名则继续探测。
            if (occupant != null && occupant.Name == cardName)
            {
                _crestNameToCardId[cardName] = id;
                return id;
            }
            ownerName = occupant?.Name;
        }

        // 号段探尽：不覆盖任何已有卡，交给调用方安静失败。
        LastCrestIdCollision = ownerName;
        return 0;
    }

    /// <summary>FNV-1a-64，按 UTF-16 码元（低字节在前）逐字节喂入。
    /// probe &gt; 0 时换一个偏移基，用于碰撞后的线性探测。
    /// 全程 ulong 运算，不依赖 string.GetHashCode()，因此跨进程稳定。</summary>
    private static ulong CrestNameHash(string name, int probe)
    {
        const ulong FnvOffsetBasis = 14695981039346656037UL;
        const ulong FnvPrime = 1099511628211UL;
        const ulong GoldenGamma = 0x9E3779B97F4A7C15UL;

        ulong h = FnvOffsetBasis ^ (unchecked((ulong)(uint)probe) * GoldenGamma);
        foreach (char c in name)
        {
            h = (h ^ (byte)(c & 0xFF)) * FnvPrime;
            h = (h ^ (byte)((c >> 8) & 0xFF)) * FnvPrime;
        }
        return h;
    }

    /// <summary>卡名 → 合成 cardId 的记忆（同一进程内复用，避免重复探测）。
    /// 跨进程不复用：跨进程靠的仍然是上面的确定性哈希。</summary>
    private readonly Dictionary<string, int> _crestNameToCardId = new();

    /// <summary>最近一次号段探尽时占住槽位的卡名，仅用于诊断。</summary>
    public string LastCrestIdCollision { get; private set; }

    /// <summary>
    /// 这张卡是不是某个「可堆叠资源」的护符。
    ///
    /// 判定依据来自 Schema.StackableAmulets —— 引擎不再写死任何具体卡号；
    /// 核心卡包注册 earth_sigil / clues 两条规格，
    /// DIY 卡包可以注册自己的（例如「血之契约」这种自定义资源）。
    /// </summary>
    public StackableAmuletSpec FindStackSpec(RuntimeEntity e)
    {
        if (e?.Def == null) return null;
        foreach (var spec in Schema.StackableAmulets.Values)
        {
            if (e.Def.CardId == spec.DefaultTokenCardId) return spec;
            if (!string.IsNullOrEmpty(spec.MatchTraitName))
            {
                var tr = Schema.Trait(spec.MatchTraitName);
                if (e.Traits.Contains(tr) || (e.Def.Traits != null && e.Def.Traits.Contains(tr)))
                    return spec;
            }
        }
        return null;
    }

    /// <summary>
    /// 可堆叠护符的保护（R-6.2）：不能被能力选中，也不能被能力破坏。
    /// 只有层数归 0 的规则性破坏能结束它们。
    /// </summary>
    public bool IsProtectedAmulet(RuntimeEntity e)
    {
        var spec = FindStackSpec(e);
        return spec != null && spec.ProtectedFromAbilities;
    }

    /// <summary>取该玩家场上的 Clue 护符（最多 1 个）。</summary>
    public RuntimeEntity FindClue(int playerId)
    {
        if (playerId < 0 || playerId > 1) return null;
        var clueTrait = Schema.Trait("证据");
        foreach (var e in Players[playerId].Board)
            if (e.Def != null && (e.Traits.Contains(clueTrait)
                                  || (e.Def.Traits != null && e.Def.Traits.Contains(clueTrait))))
                return e;
        return null;
    }

    /// <summary>
    /// 召唤一个 Clue 护符（默认 Divine Evidence）。
    /// 若场上已有 Clue：旧的那张被【消失 Banish】（会触发它自己的
    /// "When this card is banished from the field" 能力），层数累加到新的上面。
    /// </summary>
    private RuntimeEntity SummonClue(int playerId)
    {
        var oldClue = FindClue(playerId);
        int carried = 0;
        if (oldClue != null)
        {
            var key = Schema.Counter("clues");
            oldClue.Counters.TryGetValue(key, out carried);

            // Clue 的旧护符是被 Banish，不是被破坏 —— 必须走权威管线 BanishEntity。
            //
            // 早先这里手写「改 Zone + 塞进 Banished 列表」而**忘了 Detach**：
            // 旧护符于是同时留在 Board 列表里，白占一个战场格子，
            // 而且活在两个区域（区域唯一不变量当场被打破）。
            // BanishEntity 内部会 Detach + 移区 + 发 OnBanish，一步不缺。
            BanishEntity(oldClue);
        }

        int tokenId = Schema.StackableAmulets.TryGetValue("clues", out var clueSpec)
            ? clueSpec.DefaultTokenCardId : ClueDefaultCardId;
        var e = SpawnCard(tokenId, ZoneRef.Board, playerId);
        if (e != null && carried > 0)
        {
            var key = Schema.Counter("clues");
            e.Counters[key] = carried;
        }
        return e;
    }

    /// <summary>取该玩家场上的土之印护符（最多 1 个）。</summary>
    public RuntimeEntity FindEarthSigil(int playerId)
    {
        if (playerId < 0 || playerId > 1) return null;
        foreach (var e in Players[playerId].Board)
        {
            var spec = FindStackSpec(e);
            if (spec != null && string.Equals(spec.CounterName, "earth_sigil", StringComparison.OrdinalIgnoreCase))
                return e;
        }
        return null;
    }

    /// <summary>
    /// 召唤一个 Magic Sediment。
    /// 若场上已有另一个土之印，把它的层数合并过来后破坏它（场上始终只留 1 个）。
    /// </summary>
    private RuntimeEntity SummonEarthSigil(int playerId)
    {
        var oldSigil = FindEarthSigil(playerId);
        int carried = 0;
        if (oldSigil != null)
        {
            var key = Schema.Counter("earth_sigil");
            oldSigil.Counters.TryGetValue(key, out carried);
            RemoveQuietly(oldSigil);
        }

        int tokenId = Schema.StackableAmulets.TryGetValue("earth_sigil", out var sigSpec)
            ? sigSpec.DefaultTokenCardId : MagicSedimentCardId;
        var e = SpawnCard(tokenId, ZoneRef.Board, playerId);
        if (e != null && carried > 0)
        {
            var key = Schema.Counter("earth_sigil");
            e.Counters[key] = carried;
        }
        return e;
    }

    /// <summary>
    /// 可堆叠护符进场时的合并：土之印与 Clue 场上只保留 1 个，
    /// 新进场的那个继承旧的全部层数，旧的无声明移除。
    /// </summary>
    private void MergeStackableAmulet(RuntimeEntity fresh)
    {
        if (fresh?.Def == null) return;

        // 全部判定查 Schema.StackableAmulets：引擎不再认识任何具体卡号。
        // 一个计数器对应一条规格，规格里写明「怎么认同类」与「旧护符怎么处理」。
        var spec = FindStackSpec(fresh);
        if (spec == null) return;

        var key = Schema.Counter(spec.CounterName);
        int carried = 0;
        foreach (var old in Players[fresh.PlayerId].Board.ToList())
        {
            if (ReferenceEquals(old, fresh) || old.Def == null) continue;

            // 同类判定同样走规格：卡号相同，或兵种相同（兵种来自规格的 MatchTraitName）。
            var oldSpec = FindStackSpec(old);
            if (oldSpec == null
                || !string.Equals(oldSpec.CounterName, spec.CounterName, StringComparison.OrdinalIgnoreCase))
                continue;

            int oldValue = ReadEntityCounter(old, key);
            // 一代的土之印由新护符使旧护符消失，因此会触发离场时能力。
            if (Rules.EarthSigilStackBanishes && key.Name == "earth_sigil")
            {
                BanishEntity(old);
                if (old.Zone == ZoneRef.Banished) carried += Math.Max(1, oldValue);
                continue;
            }

            carried += oldValue;
            if (spec.MergePolicy == StackMergePolicy.BanishOld) BanishEntity(old);
            else RemoveQuietly(old);
        }
        // 192 号文档 问题 2：护符进场必须自带 1 层。
        //
        // 走 PlaceInZone → MergeStackableAmulet 进来的护符（从手牌打出、
        // 或效果直接 summon），卡面只有 Traits=[土之印/证据]，
        // InnateCounters 里没有初始值 —— 于是 fresh.Counters[key] 根本没被初始化。
        // 结果：第一张打出的土之印层数是 0，UI 角标不显示，
        // 打第二张时 old 读出来也是 0，合并完还是 0，【土之秘术】永远发不动。
        if (!fresh.Counters.TryGetValue(key, out int own) || own <= 0)
            own = 1;

        int total = Schema.ClampCounter(key, own + carried);
        fresh.Counters[key] = total;
        // 玩家级计数器同步：土之秘术按玩家持有的 earth_sigil 扣除，
        // 只写实体的那份会让代价检查始终认为「一层都没有」。
        Players[fresh.PlayerId].Counters[key.Id] = total;
    }

    /// <summary>无声移除：不触发谢幕曲、不加墓场（用于合并）。</summary>
    private void RemoveQuietly(RuntimeEntity e)
    {
        foreach (var p in Players) { }
        Detach(e);
        e.EntrySerial++;
        e.Zone = ZoneRef.None;
        _all.Remove(e);
    }

    /// <summary>取该玩家的信仰实体（纹章区里带 IsFaith 的那个）。</summary>
    public RuntimeEntity FindFaith(int playerId)
    {
        if (playerId < 0 || playerId > 1) return null;
        foreach (var e in Players[playerId].CrestArea)
            if (e.IsFaith) return e;
        return null;
    }

    public int ReadEntityCounter(RuntimeEntity e, SymbolId<CounterTag> counter)
        => e != null && e.Counters.TryGetValue(counter, out var v) ? v : 0;

    public void WriteEntityCounter(RuntimeEntity e, SymbolId<CounterTag> counter, int value)
    {
        if (e != null) e.Counters[counter] = value;
    }

    // ---------- 区域查询 ----------

    public IEnumerable<RuntimeEntity> EnumerateZone(ZoneRef zone, int playerId)
    {
        if (zone == ZoneRef.Leader)
        {
            if (playerId < 0) return Players.Select(p => p.Leader).Where(x => x != null);
            return playerId is 0 or 1 && Players[playerId].Leader != null
                ? new[] { Players[playerId].Leader }
                : Array.Empty<RuntimeEntity>();
        }

        if (playerId < 0)
            return Players.SelectMany(p => p.Zone(zone) ?? new List<RuntimeEntity>()).ToList();

        if (playerId > 1) return Array.Empty<RuntimeEntity>();
        return Players[playerId].Zone(zone) ?? (IEnumerable<RuntimeEntity>)Array.Empty<RuntimeEntity>();
    }

    /// <summary>
    /// 历史池查询。BattleState 维护的是快照列表（PlayerState 里的 DestroyedThisMatch 等），
    /// 不是当前的 Cemetery —— 被复活或消失的卡不应该再算进去。
    /// </summary>
    public IEnumerable<EntitySnapshot> EnumerateHistory(HistoryScope scope, int playerId)
    {
        IEnumerable<PlayerState> ps = playerId < 0 ? Players : new[] { Players[playerId] };
        return scope switch
        {
            HistoryScope.DestroyedThisTurn => ps.SelectMany(p => p.DestroyedThisTurn).ToList(),
            HistoryScope.DestroyedThisMatch => ps.SelectMany(p => p.DestroyedThisMatch).ToList(),
            HistoryScope.EnteredThisMatch => ps.SelectMany(p => p.EnteredThisMatch).ToList(),
            HistoryScope.LeftThisMatch => ps.SelectMany(p => p.LeftThisMatch).ToList(),
            HistoryScope.DestroyedLastOpponentTurn => ps.SelectMany(p => p.DestroyedLastOpponentTurn).ToList(),
            HistoryScope.PlayedThisTurn => ps.SelectMany(p => p.PlayedSnapshotsThisTurn).ToList(),
            HistoryScope.PlayedLastOwnTurn => ps.SelectMany(p => p.PlayedSnapshotsLastOwnTurn).ToList(),
            HistoryScope.PlayedThisMatch => ps.SelectMany(p => p.PlayedSnapshotsThisMatch).ToList(),
            HistoryScope.FusedThisMatch => ps.SelectMany(p => p.FusedSnapshotsThisMatch).ToList(),
            HistoryScope.DiscardedThisTurn => ps.SelectMany(p => p.DiscardedThisTurn).ToList(),
            HistoryScope.AddedToDeckThisMatch => ps.SelectMany(p => p.AddedToDeckThisMatch).ToList(),
            _ => Array.Empty<EntitySnapshot>(),
        };
    }

    private void NotifyAddedToDeck(RuntimeEntity e, int toPlayerId)
    {
        if (e == null || e.Zone != ZoneRef.Deck || TurnNumber <= 0) return;
        if (toPlayerId is 0 or 1)
        {
            Players[toPlayerId].AddedToDeckThisMatch.Add(e.TakeSnapshot());
            if (e.Def?.Kind == Ast.CardKind.Follower && e.Traits.Contains(Schema.Trait("创造物")))
            {
                var artDeckKey = Schema.Counter("artifacts_added_to_deck");
                WriteCounter(toPlayerId, artDeckKey, ReadCounter(toPlayerId, artDeckKey) + 1);
            }
        }
        EmitEvent(new VmEvent { Kind = CoreEvent.OnAddToDeck, Subject = EntityRef.From(e), PlayerId = toPlayerId, Amount = 1 });
    }

    /// <summary>
    /// 按卡号找实体。纹章在生成时 CardId 会被改写成 400xxxxxx 的合成哈希，
    /// 原卡号存进 ArtCardId —— 只比 CardId 的话「named #10444110」永远找不到（174 号文档 五.1.2）。
    /// </summary>
    public IEnumerable<RuntimeEntity> FindByCardId(ZoneRef zone, int playerId, int cardId)
        => EnumerateZone(zone, playerId).Where(e =>
            (e.Def?.CardId ?? 0) == cardId || (e.Def?.ArtCardId ?? 0) == cardId);

    public RuntimeEntity GetLive(int entityId, int entrySerial)
    {
        var e = _all.FirstOrDefault(x => x.EntityId == entityId);
        if (e == null) return null;
        if (e.EntrySerial != entrySerial) return null;   // 换过区，旧引用失效
        return e;
    }

    public int AllocateEntityId() => _nextEntityId++;

    public bool CheckDeckRule(int playerId, DeckRule rule)
    {
        if (playerId is < 0 or > 1) return true;
        var deck = Players[playerId].Deck;
        return rule switch
        {
            DeckRule.NoDuplicates => deck.Select(e => e.Def?.CardId ?? 0).Distinct().Count() == deck.Count,
            DeckRule.EvenCostOnly => deck.All(e => e.Cost % 2 == 0),
            DeckRule.OddCostOnly => deck.All(e => e.Cost % 2 == 1),
            _ => true,
        };
    }

    // ---------- 事件 ----------

    /// <summary>事件出口。VM 会把事件转成触发器，真正的入队由 CardVm 负责。</summary>
    public List<VmEvent> EventLog { get; } = new();

    /// <summary>
    /// 事件转发出口（IVmWorld.TriggerSink），由 CardVm 构造时注册。
    ///
    /// 之前这里只写 EventLog，VM 侧完全收不到 ——
    /// 回合初抽牌的 OnDraw、能力伤害的 OnDamaged、能力破坏的 OnDestroy
    /// 全都止步于日志，触发器一次都不会响应。
    /// 转发只负责入队，结算顺序仍由 CardVm.StepUntilBlocked 独占。
    /// </summary>
    public Action<VmEvent> TriggerSink { get; set; }

    public void EmitEvent(VmEvent ev)
    {
        if (ev == null) return;
        if (ev.Kind is CoreEvent.OnEvolve or CoreEvent.OnSuperEvolve
            && ev.Subject?.Snapshot?.PlayerId is 0 or 1)
        {
            int player = ev.Subject.Value.Snapshot.PlayerId;
            var count = Schema.Counter("evolutions_this_turn");
            WriteCounter(player, count, ReadCounter(player, count) + 1);
        }
        EventLog.Add(ev);
        if (CaptureBattleLogs) AppendBattleLog(ev);

        // OnAbilityActivated / OnCardBurned 是**纯演出与日志事件**：
        // 只进 EventLog 给前端消费，绝不转发给 TriggerSink ——
        // 否则「每当一个能力发动时」这类监听会被自己的记录行为再触发一次，
        // 形成无限递归。
        if (ev.Kind == CoreEvent.OnAbilityActivated || ev.Kind == CoreEvent.OnCardBurned)
            return;

        TriggerSink?.Invoke(ev);
    }

    public void ClearEvents() => EventLog.Clear();

    /// <summary>本局对局日志（中文可读），书页统计的「日志」页签直接读它。</summary>
    public List<string> BattleLogs { get; } = new();

    public void AppendBattleLog(VmEvent ev)
    {
        if (ev == null) return;
        string Side(int pid) => pid == 0 ? "【我方】" : pid == 1 ? "【敌方】" : "";
        string NameOf(EntityRef? r)
        {
            if (r?.Snapshot == null) return "目标";
            if (r.Value.Snapshot.Zone == ZoneRef.Leader)
                return r.Value.Snapshot.PlayerId == 0 ? "我方主战者" : "敌方主战者";
            var d = r.Value.Snapshot.Def ?? CardDefOf(r.Value.Snapshot.CardId);
            string nm = d != null && !string.IsNullOrWhiteSpace(d.NameChs) ? d.NameChs : r.Value.Snapshot.Name;
            return "《" + nm + "》";
        }
        int pid = ev.PlayerId >= 0 ? ev.PlayerId : (ev.Subject?.Snapshot?.PlayerId ?? ActivePlayer);

        switch (ev.Kind)
        {
            case CoreEvent.TurnStart:
                BattleLogs.Add("\u2014\u2014 第 " + PlayerTurnNumber(pid) + " 回合 " + Side(pid) + " 开始 \u2014\u2014");
                break;
            case CoreEvent.OnDraw:
                BattleLogs.Add(Side(pid) + " 抽取了 " + (pid == 0 ? NameOf(ev.Subject) : "1 张卡牌"));
                break;
            case CoreEvent.OnCardBurned:
                BattleLogs.Add(Side(pid) + " 手牌已满，烧毁了 " + NameOf(ev.Subject));
                break;
            case CoreEvent.OnDiscard:
                BattleLogs.Add(Side(pid) + " 舍弃了 " + NameOf(ev.Subject));
                break;
            case CoreEvent.OnPlay:
                BattleLogs.Add(Side(pid) + " 使用了 " + NameOf(ev.Subject));
                break;
            case CoreEvent.OnAttack:
                BattleLogs.Add(Side(pid) + " " + NameOf(ev.Subject) + " 攻击了 " + NameOf(ev.Object));
                break;
            case CoreEvent.OnResonance:
                BattleLogs.Add(Side(pid) + " 进入共鸣状态");
                break;
            case CoreEvent.OnAbilityActivated:
            {
                string line = ev.ActivatedAbility != null
                    ? new Lang.ChineseCardPrinter().PrintAbility(ev.ActivatedAbility) : "";
                BattleLogs.Add(Side(pid) + " " + NameOf(ev.Subject) + " 发动效果：" + line);
                break;
            }
            case CoreEvent.OnDamaged:
                BattleLogs.Add(NameOf(ev.Subject) + " 受到 " + ev.Amount + " 点伤害");
                break;
            case CoreEvent.OnHealed:
                BattleLogs.Add(NameOf(ev.Subject) + " 回复了 " + ev.Amount + " 点生命值");
                break;
            case CoreEvent.OnStatsModified:
            {
                string sa = (ev.Amount >= 0 ? "+" : "") + ev.Amount;
                string sl2 = (ev.SecondaryAmount >= 0 ? "+" : "") + ev.SecondaryAmount;
                BattleLogs.Add(NameOf(ev.Subject) + " 身材变更：" + sa + "/" + sl2);
                break;
            }
            case CoreEvent.OnKeywordModified:
            {
                // 关键词要显示中文：ev.CounterName 是内部词条名（ward / bane），
                // 直接印进对局日志玩家看不懂。走 Glossary 翻译，
                // 没登记的也原样回落，不会印出空白。
                string kwZh = new Lang.ChineseCardPrinter(Pool?.Catalog?.Glossary)
                    .KeywordZh(ev.CounterName);
                BattleLogs.Add(ev.Amount == -99
                    ? NameOf(ev.Subject) + " 受到沉默（失去全部能力）"
                    : NameOf(ev.Subject) + (ev.Amount > 0 ? " 获得" : " 失去")
                      + "关键词【" + kwZh + "】");
                break;
            }
            case CoreEvent.OnEvolve:
                BattleLogs.Add(Side(pid) + " " + NameOf(ev.Subject) + " 进行了【进化】");
                break;
            case CoreEvent.OnSuperEvolve:
                BattleLogs.Add(Side(pid) + " " + NameOf(ev.Subject) + " 进行了【超进化】");
                break;
            case CoreEvent.OnDestroy:
                BattleLogs.Add(Side(pid) + " " + NameOf(ev.Subject) + " 被破坏");
                break;
            case CoreEvent.OnBanish:
                BattleLogs.Add(Side(pid) + " " + NameOf(ev.Subject) + " 消失");
                break;
            case CoreEvent.OnInvoke:
                BattleLogs.Add(Side(pid) + " 【瞬念召唤】了 " + NameOf(ev.Subject));
                break;
        }
    }

    // ---------- 实体生命周期 ----------

    /// <summary>造一个实体放进指定区域。这是所有实体的唯一出生点。</summary>
    public RuntimeEntity CreateEntity(int cardId, ZoneRef zone, int playerId, int atk = 0, int life = 0, int cost = -1)
    {
        if (playerId is < 0 or > 1) throw new ArgumentException("playerId 必须是 0 或 1");

        // 走 CardDefOf 而不是直接查字典：换牌库 / 复制 / 变身都会经过这里，
        // 跨包卡只查本局的 _cardPool 会拿到 null，造出白板空壳。
        var def = CardDefOf(cardId);


        var e = new RuntimeEntity
        {
            EntityId = AllocateEntityId(),
            EntrySerial = 1,
            Def = def,
            PlayerId = playerId,
            Zone = zone,
            Attack = atk != 0 ? atk : (def?.BaseAttack ?? 0),
            Life = life != 0 ? life : (def?.BaseLife ?? 0),
            Cost = cost >= 0 ? cost : (def?.BaseCost ?? 0),
        };
        e.MaxLife = e.Life;

        MountInnateProperties(e);

        _all.Add(e);
        PlaceInZone(e, zone, playerId);
        if (zone == ZoneRef.Deck && _deckBatchDepth[playerId] == 0)
            SyncResonanceBaseline(playerId);
        return e;
    }

    private readonly int[] _deckBatchDepth = new int[2];

    /// <summary>将当前牌库张数的奇偶性静默同步为共鸣基线（不计数、不发事件）。</summary>
    public void SyncResonanceBaseline(int playerId)
    {
        if (playerId is < 0 or > 1) return;
        Players[playerId].WasInResonance = Players[playerId].Deck.Count % 2 == 0;
    }

    /// <summary>开启一次原子牌库变更批处理（例如 draw 2、一次洗入多张卡、整副换牌库）。</summary>
    public void BeginDeckBatch(int playerId)
    {
        if (playerId is < 0 or > 1) return;
        _deckBatchDepth[playerId]++;
    }

    /// <summary>结束一次原子牌库变更批处理；仅在最外层批结束时检查是否由非共鸣转为共鸣。</summary>
    public void EndDeckBatch(int playerId)
    {
        if (playerId is < 0 or > 1) return;
        if (_deckBatchDepth[playerId] > 0) _deckBatchDepth[playerId]--;
        if (_deckBatchDepth[playerId] == 0) CheckResonanceTransition(playerId);
    }

    private void CheckResonanceTransition(int playerId)
    {
        if (playerId is < 0 or > 1) return;
        var p = Players[playerId];
        bool nowInResonance = p.Deck.Count % 2 == 0;
        bool wasInResonance = p.WasInResonance;
        p.WasInResonance = nowInResonance;
        if (TurnNumber <= 0 || wasInResonance || !nowInResonance) return;

        var key = Schema.Counter("resonance_count");
        int next = ReadCounter(playerId, key) + 1;
        WriteCounter(playerId, key, next);
        EmitEvent(new VmEvent
        {
            Kind = CoreEvent.OnResonance,
            Subject = p.Leader != null ? EntityRef.From(p.Leader) : null,
            PlayerId = playerId,
            Amount = next,
        });
    }

    /// <summary>
    /// 把卡面自带的常驻属性装配到实体上：兵种、裸关键词、初始计数器、
    /// PassiveAura 里的关键词 / 计数器 / 常驻攻防、Countdown (N)。
    ///
    /// 必须是**唯一**装配点：CreateEntity 与 TransformEntity 都要调。
    /// 早先只有 CreateEntity 里内联了一份，于是 Transform 变身之后新卡的
    /// Rush / Storm / Ward / Countdown 全丢 —— 变成一张纯白板。
    /// </summary>
    public void MountInnateProperties(RuntimeEntity e)
    {
        e.ClanOverride = SymbolId<ClanTag>.Invalid;
        var def = e?.Def;
        if (def == null) return;

        // 兵种：CardDef.Traits 之前从未被拷贝，印在卡面上的兵种全部失效。
        if (def.Traits != null)
            foreach (var tr in def.Traits) e.Traits.Add(tr);

        foreach (var ab in def.Abilities ?? Array.Empty<Ast.AbilityDef>())
        {
            if (ab?.Trigger == null) continue;
            if (ab.Trigger.Event != Core.CoreEvent.PassiveAura) continue;

            foreach (var n in ab.Body ?? Array.Empty<Ast.EffectNode>())
            {
                switch (n)
                {
                    case Ast.ModifyKeywordNode mk when mk.Op == Ast.KeywordOp.Grant
                        && mk.Target is { SourceKind: Ast.TargetSourceKind.Slot, Slot: Ast.TargetSpec.SlotSelf }
                        && (mk.Target.Where == null || mk.Target.Where is ConstBoolExpr { Value: true })
                        && (ab.Condition == null || ab.Condition is ConstBoolExpr { Value: true })
                        && (mk.If == null || mk.If is ConstBoolExpr { Value: true })
                        && ab.Trigger.DuringTurn == TurnOwnerScope.Any:
                        if (!e.Keywords.Contains(mk.Keyword)) e.Keywords.Add(mk.Keyword);
                        if (mk.Value?.Op == Ast.NumOp.Const) e.KeywordValues[mk.Keyword] = mk.Value.Value;
                        break;

                    case Ast.ModifyCounterNode mc
                        when mc.Op == Ast.CounterOp.Set && mc.Delta?.Op == Ast.NumOp.Const:
                        e.Counters[mc.Counter] = mc.Delta.Value;
                        break;

                }
            }

            foreach (var c in ab.Costs ?? Array.Empty<Ast.CostSpec>())
            {
                if (c.Kind != Ast.CostKind.Countdown) continue;
                if (c.Amount?.Op != Ast.NumOp.Const) continue;
                e.Counters[Schema.Counter("countdown")] = c.Amount.Value;
            }
        }

        if (def.InnateKeywords != null)
            foreach (var k in def.InnateKeywords) if (!e.Keywords.Contains(k)) e.Keywords.Add(k);
        if (def.InnateCounters != null)
            foreach (var kv in def.InnateCounters) e.Counters[kv.Key] = kv.Value;
    }

    /// <summary>把实体放进区域，并执行容量铁律。</summary>
    private void PlaceInZone(RuntimeEntity e, ZoneRef zone, int playerId)
    {
        var p = Players[playerId];
        var list = p.Zone(zone);
        if (list == null) return;

        // 纹章唯一铁律：同名纹章不可重复持有。
        // 已有纹章 A 时再获得 A，直接忽略（连倒计时也不刷新）。
        if (zone == ZoneRef.CrestArea && e.Def != null && !e.IsFaith)
        {
            bool exists = p.CrestArea.Any(c => c.Def != null && !c.IsFaith && c.Def.CardId == e.Def.CardId);
            if (exists) { e.Zone = ZoneRef.None; _all.Remove(e); return; }
        }

        int cap = CapacityOf(zone);
        if (cap >= 0 && list.Count >= cap)
        {
            // 两条溢出铁律完全不同，不能合并处理：
            //
            // · 满场（Board ≥ 5）：新卡**直接凭空消失**。
            //   不进墓地、shadow 不变、不进 DestroyedThisMatch、
            //   不触发入场与消失时能力，也不能被亡者召还。
            //
            // · 爆牌（Hand ≥ 9）：第 10 张**进墓地**，shadow +1，
            //   但不触发谢幕曲、不触发 OnDiscard、不进 DestroyedThisMatch。
            //   之前把爆牌也当成凭空消失，墓场数就少加了。
            if (zone == ZoneRef.Board)
            {
                e.Zone = ZoneRef.None;
                _all.Remove(e);
                return;
            }
            if (zone == ZoneRef.Hand)
            {
                e.Zone = ZoneRef.Cemetery;
                e.EntrySerial++;
                p.Cemetery.Add(e);
                var shadowKey = Schema.Counter("shadow");
                var pid = playerId;
                Players[pid].Counters[shadowKey.Id] =
                    Schema.ClampCounter(shadowKey, ReadCounter(pid, shadowKey) + 1);
                return;
            }

            // 纹章区满 5 个：新纹章直接失效忽略，
            // 不顶替旧纹章、不进墓地、不触发任何事件（R-6.2）。
            // 之前这里没有 CrestArea 分支，两个 if 都不匹配，
            // 代码直接往下走执行 list.Add(e)，纹章可以无限塞入。
            if (zone == ZoneRef.CrestArea)
            {
                e.Zone = ZoneRef.None;
                _all.Remove(e);
                return;
            }
        }

        e.Zone = zone;
        e.PlayerId = playerId;
        list.Add(e);

        // 土之印 / Clue 进场即合并：场上永远只留 1 个，层数累加。
        // 合并逻辑原先只写在 SummonEarthSigil 里，于是「从手牌打出」
        // 与「能力直接 SpawnCard」这两条路径都绕过了它，场上堆出多个同类护符。
        // 放在这里是因为它是**所有**进场路径的唯一汇合点。
        if (zone == ZoneRef.Board) MergeStackableAmulet(e);

        if (zone == ZoneRef.Board)
        {
            // 召唤失调的唯一写入点。
            //
            // 此前只有 TurnRunner.PlayCard 会写 EnteredTurn，于是 Summon / Reanimate /
            // Invoke / 复制等**所有能力召唤路径**造出来的实体 EnteredTurn 恒为 0，
            // 而 TurnNumber 已经涨到 5+，CombatResolver.CanAttack 的
            // 「EnteredTurn >= TurnNumber」恒假 —— 召唤出来的随从当回合就能打脸。
            //
            // 进战场的路径不止一条（MoveEntity / CreateEntity 都经过这里），
            // 额外回合只推进该玩家的入场时钟。
            e.EnteredTurn = PlayerTurnNumber(e.PlayerId);
            e.BoardEntryOrder = _nextBoardEntryOrder++;
            p.EnteredThisMatch.Add(e.TakeSnapshot());
        }
    }

    /// <summary>
    /// 清空某张卡名下停放的融合材料实体。
    /// 只清实体，卡上的 fuse_count / fuse_cost / fuse_kinds 全部保留。
    /// </summary>
    internal void ClearFuseMaterials(RuntimeEntity baseCard)
    {
        if (baseCard == null) return;
        foreach (var p in Players)
        {
            for (int i = p.FuseMaterial.Count - 1; i >= 0; i--)
            {
                var m = p.FuseMaterial[i];
                if (m == null) { p.FuseMaterial.RemoveAt(i); continue; }
                if (m.FusedIntoId != baseCard.EntityId) continue;
                p.FuseMaterial.RemoveAt(i);
                m.Zone = ZoneRef.None;
                _all.Remove(m);
            }
        }
    }

    /// <summary>把实体从当前区域移除。</summary>
    private void Detach(RuntimeEntity e)
    {
        foreach (var p in Players)
        {
            if (p.Zone(e.Zone)?.Remove(e) == true) return;
            if (p.Leader == e) { p.Leader = null; return; }
        }
    }

    /// <summary>
    /// 换区。EntrySerial++ 让旧引用失效（回手再打出的识别依据）。
    /// 离开场上只发 OnLeaveField；是否发 OnDestroy 由 DestroyEntity 决定。
    /// </summary>
    public void MoveEntity(RuntimeEntity e, ZoneRef toZone, int toPlayerId)
        => MoveEntity(e, toZone, toPlayerId, null);

    internal void MoveEntity(RuntimeEntity e, ZoneRef toZone, int toPlayerId, ICollection<RuntimeEntity> extraCards,
        bool played = false)
    {
        if (e == null) return;
        if (e.Zone == toZone && e.PlayerId == toPlayerId) return;

        // 满场拦截必须是「移动之前」的判定：
        // 卡片效果召唤（"summon a X" / "move this card to the board"）都走这里，
        // 一旦交给 PlaceInZone 去处理，牌库/手牌里的那张已经被 Detach 出来了，
        // PlaceInZone 只能把它置 None —— 卡就从牌库消失了。
        if (toZone == ZoneRef.Board && RejectBoardMoveIfFull(e, toPlayerId)) return;

        // 「离场时改为放逐」对**一切离场路径**生效，不只是破坏。
        // 回手、回牌库、弃牌这些非破坏移动同样算「离场」——
        // 之前只有 DestroyEntity 判这一条，于是场上的 Ghost 被能力弹回手牌时
        // 会老老实实进手牌，与它自己的卡面矛盾。
        if (e.Zone == ZoneRef.Board && toZone != ZoneRef.Board && toZone != ZoneRef.Banished
            && ShouldBanishOnLeave(e))
        {
            BanishEntity(e);
            return;
        }

        var fromZone = e.Zone;                                  // 移出前记下来源区域
        int fromPlayerId = e.PlayerId;
        bool leftBoard = fromZone == ZoneRef.Board && toZone != ZoneRef.Board;
        var departure = leftBoard ? e.TakeSnapshot() : null;
        bool fromDeck = fromZone == ZoneRef.Deck;
        bool toDeck = toZone == ZoneRef.Deck;
        bool fromCemetery = fromZone == ZoneRef.Cemetery;
        bool fromExArea = fromZone == ZoneRef.ExArea;
        bool fromBanished = fromZone == ZoneRef.Banished;

        bool trackFrom = fromDeck;
        bool trackTo = toDeck && (!fromDeck || toPlayerId != fromPlayerId);
        if (trackFrom) BeginDeckBatch(fromPlayerId);
        if (trackTo) BeginDeckBatch(toPlayerId);
        try
        {
            Detach(e);
            e.EntrySerial++;
            PlaceInZone(e, toZone, toPlayerId);

            if (leftBoard)
            {
                Players[fromPlayerId].LeftThisMatch.Add(departure);
                EmitEvent(new VmEvent { Kind = CoreEvent.OnLeaveField, Subject = EntityRef.From(e) });
                RestoreOriginalDef(e);
            }

            if ((leftBoard && toZone == ZoneRef.Hand)
                || (toZone == ZoneRef.Deck && Rules.ResetCardsReturnedToDeck))
            {
                e.ResetToPrintedValues();
                ClearGrantedAbilities(e);
                MountInnateProperties(e);
            }

            if (toZone == ZoneRef.Deck)
            {
                e.DrawnFromReplacedDeckEpoch = 0;
                ShuffleZone(ZoneRef.Deck, toPlayerId);
                if (fromZone != ZoneRef.Deck && TurnNumber > 0)
                    NotifyAddedToDeck(e, toPlayerId);
            }
            if (leftBoard) ReleasePilot(TakePilot(e));

            // 迁入战场的路径不止 SpawnCard：能力把牌库/手牌/墓地的卡搬上场也走这里。
            // 不在这里通知，「进入战场时」与连携对这条路径一律失明。
            if (!leftBoard && toZone == ZoneRef.Board) NotifySummoned(e, played);

            if (fromDeck && toZone == ZoneRef.Hand && fromPlayerId is 0 or 1)
                e.DrawnFromReplacedDeckEpoch = Players[fromPlayerId].ReplacedDeckEpoch;

            // 渴望沿用牌库取牌批次的计数，其中也包括超出手牌上限而入墓的牌。
            if (fromDeck && toZone == ZoneRef.Hand && TurnNumber > 0)
            {
                var deckToHand = Schema.Counter("deck_cards_added_to_hand_this_turn");
                WriteCounter(toPlayerId, deckToHand, ReadCounter(toPlayerId, deckToHand) + 1);
                var deckToHandMatch = Schema.Counter("deck_cards_added_to_hand_this_match");
                WriteCounter(toPlayerId, deckToHandMatch, ReadCounter(toPlayerId, deckToHandMatch) + 1);
                if (e.Zone == ZoneRef.Hand)
                    EmitEvent(new VmEvent { Kind = CoreEvent.OnDeckToHand, Subject = EntityRef.From(e), PlayerId = toPlayerId, Amount = 1 });
            }
            if (toZone == ZoneRef.Hand)
            {
                // 回手也产生加手牌事件，另保留专门监听回手的时机。爆牌由实际落点过滤。
                bool mayDuplicate = leftBoard || fromCemetery || fromExArea || fromBanished;
                NotifyHandAddition(e, toPlayerId, extraCards, mayDuplicate
                    ? () => SpawnCard(e.Def.CardId, ZoneRef.Hand, toPlayerId, null, false) : null);
                if (leftBoard && e.Zone == ZoneRef.Hand)
                    EmitEvent(new VmEvent { Kind = CoreEvent.OnReturnToHand, Subject = EntityRef.From(e), PlayerId = toPlayerId });
            }

            // 融合素材区在卡离开手牌（打出 / 被变化 / 被烧毁 / 被弃牌）时清空。
            // 清的是**实体**，fuse_count / fuse_cost / fuse_kinds 三个计数器留在卡上 ——
            // 否则 Sinciro 打出时 Fanfare 读到 fuse_kinds = 0，整条逻辑断掉。
            if (toZone != ZoneRef.FuseMaterial && (toZone == ZoneRef.Board
                || toZone == ZoneRef.Cemetery || toZone == ZoneRef.Banished
                || toZone == ZoneRef.None || toZone == ZoneRef.Deck))
                ClearFuseMaterials(e);
        }
        finally
        {
            if (trackTo) EndDeckBatch(toPlayerId);
            if (trackFrom) EndDeckBatch(fromPlayerId);
        }
    }

    /// <summary>
    /// 满场（Board ≥ 5）时的召唤铁律：**新卡凭空消失** ——
    /// 不进墓地、shadow 不变、不进 DestroyedThisMatch、不触发入场与消失时能力。
    ///
    /// 唯一的例外是「牌库 → 战场」：卡面写「回合开始时从牌组上场」的 Invoke（瞬念召唤）
    /// 在 R-6.2-8 是「满场时不发动」，也就是**留在牌库**，而不是消失。
    /// 把这条留在这里而不是调用方，是因为召唤路径太多（能力 / 直接召唤 / 复制），
    /// 每漏一条就是一张卡永久失踪。
    /// </summary>
    /// <returns>true 表示这次移动已被拦下，调用方不得再执行移动。</returns>
    private bool RejectBoardMoveIfFull(RuntimeEntity e, int toPlayerId)
    {
        var board = Players[toPlayerId].Board;
        if (board.Count < Rules.MaxBoardSize) return false;

        // 从牌库来的：不移动，原地不动（保留自己的区域与流水号）。
        if (e.Zone == ZoneRef.Deck) return true;

        // 从其它区域（无来源的 token / 手牌 / 墓地复活）：凭空消失。
        Detach(e);
        e.EntrySerial++;
        e.Zone = ZoneRef.None;
        _all.Remove(e);
        return true;
    }

    /// <summary>
    /// 洗某玩家的一个区域（Fisher-Yates，用世界随机源）。
    /// 与 MatchRunner.ShuffleDeck 同一算法；洗牌点不止开局与换牌，所以放在这里。
    /// </summary>
    public void ShuffleZone(ZoneRef zone, int playerId)
    {
        var list = Players[playerId].Zone(zone);
        if (list == null || list.Count < 2) return;
        for (int i = list.Count - 1; i > 0; i--)
        {
            int j = Rng.Next(i + 1);
            (list[i], list[j]) = (list[j], list[i]);
        }
    }

    /// <summary>
    /// 破坏（Destroy）：进墓地 + 触发 OnDestroy + shadow+1。
    /// 只有真正的「被破坏」才调用它；放逐 / 回手 / 变形一律不要用。
    /// </summary>
    /// <summary>
    /// 统一伤害管线。能力伤害必须走这里，
    /// 否则屏障、超进化免伤、伤害上限全部被绕过。
    /// </summary>
    /// <summary>
    /// 该实体是否免疫「来自某个来源的能力效果」。
    ///
    /// 统一判定入口，取代各处手写的 Keywords.Contains：
    ///   · 走 HasEffectiveKeyword，光环授予的免疫词条同样生效
    ///   · sourceRef 与 target 相同时放行 —— 自身能力改自己的攻防
    ///     不该被自己的「不受能力影响」挡住，否则卡面自相矛盾
    ///   · isStatMod = true 时，immune_effects_except_stats 放行
    /// </summary>
    public bool IsImmuneToEffectFrom(RuntimeEntity target, Vm.EntityRef? sourceRef = null,
                                     bool isStatMod = false)
    {
        if (target == null) return false;

        var kwAll = Schema.Keyword("immune_effects");
        var kwXs = Schema.Keyword("immune_effects_except_stats");

        bool immune = HasEffectiveKeyword(target, kwAll)
                   || (!isStatMod && HasEffectiveKeyword(target, kwXs));
        // 这是**只读查询**函数，绝不能改状态。
        // 致死锁存放在真正的扣血点（CombatResolver.ApplyDamage / DoModifyStats）——
        // 塞在这里既不会被调用，又污染语义（175 号第二部分 1）。
        if (!immune) return false;

        // 自身能力作用于自身：放行。
        if (sourceRef != null && sourceRef.Value.EntityId == target.EntityId) return false;
        return true;
    }

    /// <summary>
    /// 该实体此刻是否**有效持有**某个关键词。
    ///
    /// 三个来源按顺序判定：
    ///   1. 自身印制/已授予的词条
    ///   2. 场上或纹章区的 PassiveAura 里 ModifyKeywordNode(Grant) 给他的
    ///      —— 「当本卡在场时，我方其他随从获得【守护】」必须实时生效，
    ///         光环源离场或被沉默后立刻失效
    /// <summary>读取当前费用，手牌的常驻修正按查询时的局面计算。</summary>
    public int EffectiveCost(RuntimeEntity card)
    {
        if (card == null) return 0;
        int storedCost = Math.Max(0, card.Cost);
        if (card.Zone != ZoneRef.Hand) return storedCost;
        if (card.NetHandCost is int synced) return synced;
        if (card.IsSilenced || card.Def == null) return storedCost;

        var abilities = (card.Def.Abilities ?? Array.Empty<AbilityDef>())
            .Concat(ActiveGrants().Where(x => x.e == card).Select(x => x.ab));
        Vm.VmEval eval = null;
        Vm.VmScope scope = null;
        long cost = storedCost;
        foreach (var ability in abilities)
        {
            if (ability?.Trigger is not { Event: CoreEvent.PassiveAura, ActiveZone: ActiveZoneScope.Hand } trigger
                || (trigger.DuringTurn == TurnOwnerScope.Self && card.PlayerId != ActivePlayer)
                || (trigger.DuringTurn == TurnOwnerScope.Opponent && card.PlayerId == ActivePlayer)
                || ability.Body?.Any(ModifyCostNode.IsHandCostRule) != true) continue;

            // 条件中的费用属性读取现存费用，避免常驻公式递归引用报价。
            eval ??= new Vm.VmEval(this, useStoredCosts: true);
            scope ??= new Vm.VmScope { Controller = card.PlayerId, Owner = ZoneScope.Self, Source = Vm.EntityRef.From(card) };
            scope.SourceAbility = ability;
            try
            {
                if (eval.EvalBool(ability.Condition, scope)) cost += HandCostDelta(ability.Body, eval, scope);
            }
            catch (Vm.VmFaultException)
            {
                // 无法确定的公式不参与这次报价，也不改变对局随机序列。
            }
        }
        return (int)Math.Clamp(cost, 0L, int.MaxValue);
    }

    private static long HandCostDelta(IReadOnlyList<EffectNode> body, Vm.VmEval eval, Vm.VmScope scope)
    {
        if (body == null) return 0;
        long delta = 0;
        foreach (var node in body)
        {
            if (!ModifyCostNode.IsHandCostRule(node) || !eval.EvalBool(node.If, scope)) continue;
            if (node is ModifyCostNode modifier) delta += eval.EvalNum(modifier.Value, scope);
            else if (node is ConditionalNode condition)
                delta += HandCostDelta(eval.EvalBool(condition.Condition, scope) ? condition.Then : condition.Else, eval, scope);
        }
        return delta;
    }

    /// <summary>
    /// 该实体当前享有的常驻光环攻防修正。按当时局面求值条件、回合限定与目标范围。
    /// </summary>
    /// <summary>
    /// 展开常驻光环体中的条件节点（ConditionalNode / node.If），只产出当前条件成立的叶子动作节点。
    /// 这样 `aura: if overflow: ...` 与 `aura if overflow: ...` 在攻防 / 关键词 / 伤害修正 / 授予能力 / 双倍入手五条路径上完全等价。
    /// </summary>
    private static IEnumerable<Ast.EffectNode> ExpandAuraNodes(
        IReadOnlyList<Ast.EffectNode> body, Vm.VmEval eval, Vm.VmScope scope)
    {
        if (body == null) yield break;
        foreach (var n in body)
        {
            if (n == null) continue;
            bool ifOk;
            try { ifOk = n.If == null || eval.EvalBool(n.If, scope); }
            catch { ifOk = false; }
            if (!ifOk) continue;

            if (n is Ast.ConditionalNode cn)
            {
                bool condOk;
                try { condOk = cn.Condition == null || eval.EvalBool(cn.Condition, scope); }
                catch { condOk = false; }
                var branch = condOk ? cn.Then : cn.Else;
                if (branch != null)
                    foreach (var child in ExpandAuraNodes(branch, eval, scope))
                        yield return child;
                continue;
            }
            yield return n;
        }
    }

    public (int Atk, int Life) AuraStatBonus(RuntimeEntity target)
    {
        int atk = 0, life = 0;
        if (target == null) return (0, 0);
        var eval = new Vm.VmEval(this);
        for (int pid = 0; pid < 2; pid++)
        {
            var sources = new List<RuntimeEntity>();
            sources.AddRange(Players[pid].Board);
            sources.AddRange(Players[pid].CrestArea);

            foreach (var src in sources)
            {
                if (src?.Def?.Abilities == null || src.IsSilenced) continue;

                var scope = new Vm.VmScope
                {
                    Owner = ZoneScope.Self,
                    Controller = src.PlayerId,
                    Source = Vm.EntityRef.From(src),
                };

                foreach (var ab in src.Def.Abilities)
                {
                    if (ab?.Trigger == null || ab.Trigger.Event != CoreEvent.PassiveAura) continue;
                    if (ab.Body == null) continue;
                    scope.SourceAbility = ab;

                    bool condOk;
                    try { condOk = ab.Condition == null || eval.EvalBool(ab.Condition, scope); }
                    catch { condOk = true; }
                    if (!condOk) continue;

                    // 回合限定（"在你的回合中，本随从 +2/+0"）
                    if (ab.Trigger.DuringTurn == Core.TurnOwnerScope.Self && src.PlayerId != ActivePlayer) continue;
                    if (ab.Trigger.DuringTurn == Core.TurnOwnerScope.Opponent && src.PlayerId == ActivePlayer) continue;

                    foreach (var n in ExpandAuraNodes(ab.Body, eval, scope))
                    {
                        if (n is not Ast.ModifyStatsNode ms || ms.Op != Ast.StatModOp.Add) continue;
                        if (ms.Attack == null && ms.Life == null) continue;
                        if (!AuraTargets(eval, ms.Target, scope, target)) continue;
                        // 必须用 EvalNum 而不是只认 Const：
                        // 「本随从获得 +X/+0，X 为我方墓场数」这类动态光环
                        // 在只认常量时加成恒为 0（175 号第二部分 3-2）。
                        if (ms.Attack != null)
                        {
                            try { atk += eval.EvalNum(ms.Attack, scope); } catch { }
                        }
                        if (ms.Life != null)
                        {
                            try { life += eval.EvalNum(ms.Life, scope); } catch { }
                        }
                    }
                }
            }
        }

        // ── 运行时授予的常驻攻防光环（181 号文档 2）──
        //
        // HasEffectiveKeyword 与 QueryDamageModifiers 都在末尾扫了 _granted，
        // 唯独这里只扫 src.Def.Abilities。于是「赋予随从：在你的回合中 +2/+0」
        // 这类通过 GrantAbilityNode 授予的光环完全不生效。
        foreach (var (ge, gab, _, _) in ActiveGrants().ToList())
        {
            // 与 HasEffectiveKeyword / QueryDamageModifiers 口径完全一致：
            // 纹章区里的实体同样能承载授予的常驻光环（182 号文档问题 1）。
            if (ge == null || ge.IsSilenced) continue;
            if (ge.Zone is not (ZoneRef.Board or ZoneRef.CrestArea or ZoneRef.Leader)) continue;
            if (gab?.Trigger == null || gab.Trigger.Event != CoreEvent.PassiveAura || gab.Body == null) continue;
            if (gab.Trigger.DuringTurn == Core.TurnOwnerScope.Self && ge.PlayerId != ActivePlayer) continue;
            if (gab.Trigger.DuringTurn == Core.TurnOwnerScope.Opponent && ge.PlayerId == ActivePlayer) continue;

            var gscope = new Vm.VmScope
            {
                Owner = ZoneScope.Self,
                Controller = ge.PlayerId,
                Source = Vm.EntityRef.From(ge),
                SourceAbility = gab,
            };
            bool gcondOk;
            try { gcondOk = gab.Condition == null || eval.EvalBool(gab.Condition, gscope); }
            catch { gcondOk = true; }
            if (!gcondOk) continue;

            foreach (var n in ExpandAuraNodes(gab.Body, eval, gscope))
            {
                if (n is not Ast.ModifyStatsNode ms || ms.Op != Ast.StatModOp.Add) continue;
                if (!AuraTargets(eval, ms.Target, gscope, target)) continue;
                if (ms.Attack != null) { try { atk += eval.EvalNum(ms.Attack, gscope); } catch { } }
                if (ms.Life != null) { try { life += eval.EvalNum(ms.Life, gscope); } catch { } }
            }
        }

        return (atk, life);
    }

    ///
    /// 不能只信 MountInnateProperties：它只在出生那一刻跑一次，
    /// 既不会随光环源离场而撤销，也不会随光环源入场而补上。
    /// </summary>
    private readonly HashSet<(int EntityId, int KeywordId)> _keywordQueries = new();

    internal bool IsFanfareSuppressed(RuntimeEntity card, CardKind kind)
    {
        if (card == null || kind is not (CardKind.Follower or CardKind.Amulet)) return false;
        var keyword = Schema.Keyword("suppress_fanfare");
        return (kind == CardKind.Follower && HasEffectiveKeyword(card, keyword))
            || HasEffectiveKeyword(Players[card.PlayerId].Leader, keyword);
    }

    public bool HasEffectiveKeyword(RuntimeEntity target, SymbolId<KeywordTag> kw)
        => MatchesEffectiveKeyword(target, kw, null);

    internal bool HasEffectiveKeywordValue(RuntimeEntity target, SymbolId<KeywordTag> kw, int expected, int fallback)
        => MatchesEffectiveKeyword(target, kw, value => (value ?? fallback) == expected);

    private bool MatchesEffectiveKeyword(RuntimeEntity target, SymbolId<KeywordTag> kw, Func<int?, bool> matchesValue)
    {
        if (target == null || !kw.IsValid) return false;
        if (target.Keywords.Contains(kw)
            && (matchesValue == null || matchesValue(target.KeywordValues.TryGetValue(kw, out var value) ? value : null)))
            return true;
        if (target.IsSilenced) return false;
        var key = (target.EntityId, kw.Id);
        if (!_keywordQueries.Add(key)) return false;
        try { return HasKeywordAura(target, kw, matchesValue); }
        finally { _keywordQueries.Remove(key); }
    }

    internal List<RuntimeEntity> FilterEffectChoiceTargets(IEnumerable<RuntimeEntity> candidates, int controller)
    {
        var ambush = Schema.Keyword("ambush");
        var aura = Schema.Keyword("aura");
        var legal = candidates.Where(target => target != null && (target.Zone != ZoneRef.Board
            || (!IsProtectedAmulet(target) && (target.PlayerId == controller
                || (!HasEffectiveKeyword(target, ambush) && !HasEffectiveKeyword(target, aura)))))).ToList();

        var forceTarget = Schema.Keyword("taunt_only_me");
        var forced = legal.Where(target => target.Zone == ZoneRef.Board && target.PlayerId != controller
            && HasEffectiveKeyword(target, forceTarget)).ToList();
        return forced.Count > 0 ? forced : legal;
    }

    private bool HasKeywordAura(RuntimeEntity target, SymbolId<KeywordTag> kw, Func<int?, bool> matchesValue)
    {
        var eval = new Vm.VmEval(this);
        for (int pid = 0; pid < 2; pid++)
        {
            var sources = new List<RuntimeEntity>();
            sources.AddRange(Players[pid].Board);
            sources.AddRange(Players[pid].CrestArea);

            foreach (var src in sources)
            {
                if (src?.Def?.Abilities == null || src.IsSilenced) continue;
                var scope = new Vm.VmScope
                {
                    Owner = ZoneScope.Self,
                    Controller = src.PlayerId,
                    Source = Vm.EntityRef.From(src),
                };

                foreach (var ab in src.Def.Abilities)
                {
                    if (ab?.Trigger == null || ab.Trigger.Event != CoreEvent.PassiveAura) continue;
                    if (ab.Body == null) continue;
                    // 带上来源能力：左上角点开这条光环时要能高亮对应的那句话。
                    scope.SourceAbility = ab;

                    if (ab.Trigger.DuringTurn == TurnOwnerScope.Self && src.PlayerId != ActivePlayer) continue;
                    if (ab.Trigger.DuringTurn == TurnOwnerScope.Opponent && src.PlayerId == ActivePlayer) continue;

                    if (ab.Condition != null && !eval.EvalBool(ab.Condition, scope)) continue;
                    foreach (var n in ExpandAuraNodes(ab.Body, eval, scope))
                    {
                        if (n is not Ast.ModifyKeywordNode mk) continue;
                        if (mk.Op != Ast.KeywordOp.Grant || !mk.Keyword.Equals(kw)) continue;
                        if (AuraTargets(eval, mk.Target, scope, target, allowHandFollowerFallback: kw.Name != "cannot_be_played")
                            && (matchesValue == null || matchesValue(mk.Value != null ? eval.EvalNum(mk.Value, scope) : null)))
                            return true;
                    }
                }
            }
        }

        // 运行时被授予的常驻关键词光环。
        //
        // 口径与 AuraStatBonus / QueryDamageModifiers 完全统一（182 号文档问题 1）：
        //   · 宿主必须存活、未被沉默、且在战场或纹章区；
        //   · 必须满足 DuringTurn 回合限制与 gab.Condition；
        //   · 目标是否受光环影响交给 AuraTargets 判定，
        //     **不能**写死「只能作用于宿主自己」—— 否则
        //     「赋予 A 一条：使你的其他随从获得守护」永远不生效。
        foreach (var (ge, gab, _, _) in ActiveGrants().ToList())
        {
            if (ge == null || ge.IsSilenced) continue;
            if (ge.Zone is not (ZoneRef.Board or ZoneRef.CrestArea or ZoneRef.Leader)) continue;
            if (gab?.Trigger == null || gab.Trigger.Event != CoreEvent.PassiveAura) continue;
            if (gab.Body == null) continue;
            if (gab.Trigger.DuringTurn == Core.TurnOwnerScope.Self && ge.PlayerId != ActivePlayer) continue;
            if (gab.Trigger.DuringTurn == Core.TurnOwnerScope.Opponent && ge.PlayerId == ActivePlayer) continue;

            var gscope = new Vm.VmScope
            {
                Owner = ZoneScope.Self,
                Controller = ge.PlayerId,
                Source = Vm.EntityRef.From(ge),
                SourceAbility = gab,
            };
            if (gab.Condition != null && !eval.EvalBool(gab.Condition, gscope)) continue;
            foreach (var n in ExpandAuraNodes(gab.Body, eval, gscope))
                if (n is Ast.ModifyKeywordNode mk2
                    && mk2.Op == Ast.KeywordOp.Grant && mk2.Keyword.Equals(kw))
                {
                    if (AuraTargets(eval, mk2.Target, gscope, target, allowHandFollowerFallback: kw.Name != "cannot_be_played")
                        && (matchesValue == null || matchesValue(mk2.Value != null ? eval.EvalNum(mk2.Value, gscope) : null)))
                        return true;
                }
        }

        return false;
    }

    /// <summary>
    /// 实时枚举对 target 生效的所有伤害修正。
    ///
    /// **绝不缓存成死数字**：光环要「在则有、离场或被沉默立刻无」。
    /// 每次结算伤害都重新扫全场的 PassiveAura，并按当时的局面求值 X。
    /// </summary>
    public IEnumerable<(Ast.DamageModifierNode Node, Vm.VmScope Scope)> QueryDamageModifiers(
        RuntimeEntity target)
    {
        if (target == null) yield break;
        var eval = new Vm.VmEval(this);

        for (int pid = 0; pid < 2; pid++)
        {
            var sources = new List<RuntimeEntity>();
            sources.AddRange(Players[pid].Board);
            sources.AddRange(Players[pid].CrestArea);

            foreach (var src in sources)
            {
                if (src?.Def?.Abilities == null || src.IsSilenced) continue;

                var scope = new Vm.VmScope
                {
                    Owner = ZoneScope.Self,
                    Controller = src.PlayerId,
                    Source = Vm.EntityRef.From(src),
                };

                foreach (var ab in src.Def.Abilities)
                {
                    if (ab?.Trigger == null || ab.Trigger.Event != CoreEvent.PassiveAura) continue;
                    if (ab.Body == null) continue;
                    // 带上来源能力：左上角点开这条光环时要能高亮对应的那句话。
                    scope.SourceAbility = ab;

                    bool condOk;
                    try { condOk = ab.Condition == null || eval.EvalBool(ab.Condition, scope); }
                    catch { condOk = true; }
                    if (!condOk) continue;

                    foreach (var n in ExpandAuraNodes(ab.Body, eval, scope))
                    {
                        if (n is not Ast.DamageModifierNode dm) continue;
                        if (AuraTargets(eval, dm.Target, scope, target)) yield return (dm, scope);
                    }
                }
            }
        }

        // 运行时被授予的伤害修正光环。
        //
        // 口径与 AuraStatBonus / HasEffectiveKeyword 完全统一（182 号文档问题 1）：
        //   · 宿主存活 / 未沉默 / 在战场或纹章区；
        //   · 满足 DuringTurn 与 gab.Condition；
        //   · 目标由 AuraTargets 判定，去掉「只能作用于宿主自己」的死限制 ——
        //     否则「赋予 A：使你的主战者受到的伤害 -1」永远不生效。
        // scope 的 Source/Controller 也必须指向**宿主 ge**，
        // 早先写成 target 会让条件里的 $self 读错实体。
        foreach (var (ge, gab, _, _) in ActiveGrants().ToList())
        {
            if (ge == null || ge.IsSilenced) continue;
            if (ge.Zone is not (ZoneRef.Board or ZoneRef.CrestArea or ZoneRef.Leader)) continue;
            if (gab?.Trigger == null || gab.Trigger.Event != CoreEvent.PassiveAura) continue;
            if (gab.Body == null) continue;
            if (gab.Trigger.DuringTurn == Core.TurnOwnerScope.Self && ge.PlayerId != ActivePlayer) continue;
            if (gab.Trigger.DuringTurn == Core.TurnOwnerScope.Opponent && ge.PlayerId == ActivePlayer) continue;

            var gscope = new Vm.VmScope
            {
                Owner = ZoneScope.Self,
                Controller = ge.PlayerId,
                Source = Vm.EntityRef.From(ge),
                SourceAbility = gab,
            };
            bool condOk;
            try { condOk = gab.Condition == null || eval.EvalBool(gab.Condition, gscope); }
            catch { condOk = true; }
            if (!condOk) continue;

            foreach (var n in ExpandAuraNodes(gab.Body, eval, gscope))
                if (n is Ast.DamageModifierNode dm2 && AuraTargets(eval, dm2.Target, gscope, target))
                    yield return (dm2, gscope);
        }
    }

    private bool AuraTargets(Vm.VmEval eval, Ast.TargetSpec spec, Vm.VmScope scope, RuntimeEntity target,
        bool allowHandFollowerFallback = true)
    {
        if (spec == null || target == null) return false;
        var norm = Vm.CardVm.NormalizeZoneWhere(spec);
        try
        {
            foreach (var r in eval.ResolveRef(norm, scope))
                if (r.EntityId == target.EntityId) return true;
        }
        catch { return false; }

        // 手牌中的随从不在 Board 上，按区域解析永远匹配不到。
        // 但「我方随从的爆能强化无法发动」这类光环必须对**手牌**生效 ——
        // 爆能档位是在出牌前算的，那时卡还在手里。
        //
        // 两个必须同时满足的前提（179 号文档 P1-5）：
        //   1. 选择器必须是**区域查询**。$self 这类槽位选择器的 Owner 默认是 Any，
        //      若也走这条兜底，场上任何一张带 Target=$self 光环的卡都会把手牌
        //      全部传染成「受光环影响」（EnhanceTiers 查 suppress_enhance 时踩到）。
        //   2. 归属方要比的是**光环持有者**（scope.Controller），
        //      早先比 ActivePlayer，对手的光环会错误地套到我方手牌上。
        // 另外必须真的核对 Where，否则「友方随从」这类限定被整段跳过。
        if (allowHandFollowerFallback && norm.SourceKind == Ast.TargetSourceKind.Zone
            && target.Zone == ZoneRef.Hand && target.Def?.Kind == CardKind.Follower)
        {
            int auraOwner = scope.Controller;
            bool ownerOk = norm.Owner == ZoneScope.Any
                           || (norm.Owner == ZoneScope.Self && target.PlayerId == auraOwner)
                           || (norm.Owner == ZoneScope.Opponent && target.PlayerId != auraOwner);
            if (!ownerOk) return false;

            if (norm.Where == null || (norm.Where is Ast.ConstBoolExpr cb && cb.Value)) return true;

            var sub = scope.Derive();
            sub.BindRefs(Ast.TargetSpec.SlotItem, new[] { Vm.EntityRef.From(target) });
            try { return eval.EvalBool(Vm.CardVm.NormalizeWhereForItem(norm.Where), sub); }
            catch { return false; }
        }

        return false;
    }

    internal IEnumerable<(AuraGrantSource Source, AbilityDef Ability)> AuraGrantedAbilities(RuntimeEntity target, CoreEvent moment)
    {
        if (target == null || target.IsSilenced || target.Zone is not (ZoneRef.Board or ZoneRef.Leader or ZoneRef.CrestArea)) yield break;

        var printed = Players.SelectMany(p => p.Board.Concat(p.CrestArea))
            .SelectMany(e => (e.Def?.Abilities ?? Array.Empty<AbilityDef>()).Select(a => (Source: e, Aura: a)));
        var granted = ActiveGrants().Select(g => (Source: g.e, Aura: g.ab));
        var eval = new VmEval(this);
        foreach (var (source, aura) in printed.Concat(granted))
        {
            if (source == null || source.IsSilenced || source.Zone is not (ZoneRef.Board or ZoneRef.CrestArea or ZoneRef.Leader)) continue;
            if (aura?.Trigger is not { Event: CoreEvent.PassiveAura, ActiveZone: ActiveZoneScope.Board } || aura.Body == null) continue;
            if (aura.Trigger.DuringTurn == TurnOwnerScope.Self && source.PlayerId != ActivePlayer) continue;
            if (aura.Trigger.DuringTurn == TurnOwnerScope.Opponent && source.PlayerId == ActivePlayer) continue;

            var sourceRef = EntityRef.From(source);
            var scope = new VmScope { Controller = source.PlayerId, Source = sourceRef, SourceAbility = aura };
            if (!eval.EvalBool(aura.Condition, scope)) continue;
            foreach (var grant in ExpandAuraNodes(aura.Body, eval, scope).OfType<GrantAbilityNode>())
            {
                var trigger = grant.Granted?.Trigger;
                if (trigger == null || (trigger.Event != moment && trigger.SecondaryEvent != moment)) continue;
                if (AuraTargets(eval, grant.Target, scope, target, allowHandFollowerFallback: false))
                {
                    var origin = new AuraGrantSource(source.EntityId, source.EntrySerial, aura);
                    if (!target.IsAbilityLost(grant.Granted, origin)) yield return (origin, grant.Granted);
                }
            }
        }
    }

    /// <summary>
    /// 结算「受到伤害」侧的**增减**（76-c 4.2 第 2 步）。
    ///
    /// 拆开来是因为文档要求：先汇总全部增减、再汇总全部上限。
    /// 早先这个方法内部把 TakenCap 也一起算了，于是 CombatResolver 在它之后
    /// 才加的 damage_taken_bonus（易伤）直接突破了上限（179 号文档 P1-11）。
    /// </summary>
    public int ApplyTakenDelta(RuntimeEntity target, int amount, Ast.DamageSourceMask source)
    {
        // 只拦 target 为空，**不能**拦 amount <= 0（181/182 号文档问题 2）：
        // 上一阶段 ApplyDealtDelta 可能已把伤害减成 -1 或 0，
        // 若在这里直接返回，目标身上的「受到的伤害 +3」永远加不回来。
        // 原始伤害 <= 0 的情况在 CombatResolver.ApplyDamage 入口就已拦截。
        if (target == null) return amount;
        var eval = new Vm.VmEval(this);
        int dealt = amount;

        foreach (var (dm, scope) in QueryDamageModifiers(target).ToList())
        {
            if (dm.Kind != Ast.DamageAuraKind.TakenDelta) continue;
            if ((dm.SourceMask & source) == 0) continue;
            if (!MatchesIncoming(dm, scope, amount, eval)) continue;
            int x;
            try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }
            if (dm.Charges > 0 && (dealt <= 0 || x == 0)) continue;
            dealt = dm.IsReduction ? dealt - x : dealt + x;
            ConsumeDamageCharge(dm, scope);
            // 绝不能在这里提前 return 0（181 号文档 1）：
            // 同一目标可能同时挂着「受到 -1」和「受到 +1」两条修正，
            // 第一轮算到 0 就退出的话，后面的 +1 增伤被整个吞掉；
            // 也可能 1-2=-1 被提前钳成 0，再加 1 变成 1 伤而不是 0 伤。
            // 统一让循环跑完，最后交给 CombatResolver.ApplyDamage
            // 在「全部增减汇总完毕」之后做一次 <= 0 截断。
        }
        // 保留带符号值（可能为负），由调用方在加减伤全部汇总后统一截断。
        return dealt;
    }

    /// <summary>结算「受到伤害」侧的**上限**（76-c 4.2 第 3 步，取最严格的那个）。</summary>
    public int ApplyTakenCap(RuntimeEntity target, int amount, Ast.DamageSourceMask source)
    {
        if (target == null || amount <= 0) return amount;
        var eval = new Vm.VmEval(this);
        int dealt = amount;

        foreach (var (dm, scope) in QueryDamageModifiers(target).ToList())
        {
            if (dm.Kind != Ast.DamageAuraKind.TakenCap) continue;
            if ((dm.SourceMask & source) == 0) continue;
            if (!MatchesIncoming(dm, scope, amount, eval)) continue;
            int x;
            try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }
            if (x < 0) x = 0;
            if (dealt <= x) continue;
            dealt = x;
            ConsumeDamageCharge(dm, scope);
        }
        return Math.Max(0, dealt);
    }

    private static bool MatchesIncoming(DamageModifierNode modifier, VmScope scope, int amount, VmEval eval)
        => (modifier.Charges == 0 || scope.SourceAbility?.DamageChargesRemaining > 0)
            && (modifier.MaxIncoming == null || (amount > 0 && amount <= eval.EvalNum(modifier.MaxIncoming, scope)));

    private void ConsumeDamageCharge(DamageModifierNode modifier, VmScope scope)
    {
        if (modifier.Charges == 0 || scope.SourceAbility is not { } ability) return;
        if (--ability.DamageChargesRemaining == 0) _granted.RemoveAll(g => g.ab == ability);
    }

    /// <summary>
    /// 兼容包装：先增减、再上限，一次算完「受到伤害」侧。
    ///
    /// 注意：它把两阶段压成一步，不符合 76-c 4.2「先汇总全部增减、
    /// 再汇总全部上限」的要求 —— 若目标同时有易伤和上限，
    /// 易伤会先被上限截掉。统一伤害管线 CombatResolver.ApplyDamage
    /// 已经改用 ApplyTakenDelta / ApplyTakenCap 两段式，
    /// 这个包装只留给尚未拆分的旧路径，新代码不要用。
    /// </summary>
    public int ApplyTakenModifiers(RuntimeEntity target, int amount, Ast.DamageSourceMask source)
        => ApplyTakenCap(target, ApplyTakenDelta(target, amount, source), source);

    /// <summary>结算「造成伤害」侧的修正。currentTarget 用于找出伤害来源实体。</summary>
    public void ApplyDamage(RuntimeEntity target, int amount, int sourcePlayerId,
                            Ast.DamageSourceMask source = Ast.DamageSourceMask.Ability,
                            RuntimeEntity sourceEntity = null)
    {
        // OnDamaged 由 CombatResolver.ApplyDamage 内部统一通过 EmitOrEnqueue 发出，
        // 这里**绝不能再发一次**。
        //
        // 早先这里补发过一条，理由是「CombatResolver 的 vm 参数为 null，
        // 能力伤害既不进 EventLog 也不进触发队列」。但那个问题真正的修法
        // 是让 CombatResolver 改走 _state.EmitEvent —— 已经做了。
        // 之后再补发就是双发：界面上叠两个伤害数字，
        // 所有「受到伤害时」的能力也会触发两次。
        new CombatResolver(this, Schema).ApplyDamage(target, amount, sourcePlayerId, source: source, sourceEntity: sourceEntity);
    }

    /// <summary>
    /// 兼容包装：一次算完「造成伤害」侧（含增减与上限）。
    ///
    /// 注意：同 ApplyTakenModifiers，两阶段压成一步不符合 76-c 4.2。
    /// 统一管线已改用 ApplyDealtDelta / ApplyDealtCap，新代码不要用。
    /// </summary>
    public int ApplyDealtModifiers(int sourcePlayerId, RuntimeEntity sourceEntity,
                                   int amount, Ast.DamageSourceMask source)
    {
        if (amount <= 0) return amount;
        var eval = new Vm.VmEval(this);
        int dealt = amount;

        // 直接复用 QueryDamageModifiers(sourceEntity)：
        // 它已经实现了「全场 PassiveAura + 运行时授予 + AuraTargets 匹配」。
        // 之前这里手写了一遍扫描，既没扫 _granted（单选赋予某随从
        // 「造成的伤害 -3」无效），又只按 src.PlayerId 匹配玩家
        // （随从 A 自己的「造成伤害上限 1」会把队友随从 B 的伤害也锁成 1）。
        // 伤害源实体与**它所属的主战者**都要查：主战者身上的
        // 「我方造成的伤害 +1」光环此前完全没被扫到（174 号文档 二.4）。
        var mods = new List<(Ast.DamageModifierNode Node, Vm.VmScope Scope)>();
        if (sourceEntity != null) mods.AddRange(QueryDamageModifiers(sourceEntity));
        if (sourcePlayerId is 0 or 1 && Players[sourcePlayerId].Leader != null
            && !ReferenceEquals(Players[sourcePlayerId].Leader, sourceEntity))
            mods.AddRange(QueryDamageModifiers(Players[sourcePlayerId].Leader));

        foreach (var (dm, scope) in mods)
        {
            if ((dm.SourceMask & source) == 0) continue;
            int x;
            try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }

            if (dm.Kind == Ast.DamageAuraKind.DealtDelta)
            {
                dealt = dm.IsReduction ? dealt - x : dealt + x;
                // 同 ApplyTakenDelta：绝不在这里提前截断（181 号文档 1）。
                // 「造成 -1」与「造成 +1」并存时，第一轮算到 0 就 return
                // 会把后面的 +1 吞掉；1-2=-1 被提前钳成 0 再加 1 又会变成
                // 1 伤而不是 0 伤。全部汇总完再统一截断。
            }
            else if (dm.Kind == Ast.DamageAuraKind.DealtCap)
            {
                if (x < 0) x = 0;
                if (dealt > x) dealt = x;
            }
        }

        // 增减阶段保留带符号值（可能为负），上限阶段才钳到 0。
        // 最终的统一截断由 CombatResolver.ApplyDamage 负责。
        return Math.Max(0, dealt);
    }

    /// <summary>「造成伤害」侧只算增减（76-c 4.2 第 2 步）。</summary>
    public int ApplyDealtDelta(int sourcePlayerId, RuntimeEntity sourceEntity,
                               int amount, Ast.DamageSourceMask source)
        => ApplyDealtFiltered(sourcePlayerId, sourceEntity, amount, source, capPhase: false);

    /// <summary>「造成伤害」侧只算上限（76-c 4.2 第 3 步）。</summary>
    public int ApplyDealtCap(int sourcePlayerId, RuntimeEntity sourceEntity,
                             int amount, Ast.DamageSourceMask source)
        => ApplyDealtFiltered(sourcePlayerId, sourceEntity, amount, source, capPhase: true);

    private int ApplyDealtFiltered(int sourcePlayerId, RuntimeEntity sourceEntity,
                                   int amount, Ast.DamageSourceMask source, bool capPhase)
    {
        if (amount <= 0) return amount;
        var eval = new Vm.VmEval(this);
        int dealt = amount;

        var mods = new List<(Ast.DamageModifierNode Node, Vm.VmScope Scope)>();
        if (sourceEntity != null) mods.AddRange(QueryDamageModifiers(sourceEntity));
        if (sourcePlayerId is 0 or 1 && Players[sourcePlayerId].Leader != null
            && !ReferenceEquals(Players[sourcePlayerId].Leader, sourceEntity))
            mods.AddRange(QueryDamageModifiers(Players[sourcePlayerId].Leader));

        foreach (var (dm, scope) in mods)
        {
            if ((dm.SourceMask & source) == 0) continue;
            int x;
            try { x = eval.EvalNum(dm.Amount, scope); } catch { continue; }

            if (!capPhase && dm.Kind == Ast.DamageAuraKind.DealtDelta)
            {
                dealt = dm.IsReduction ? dealt - x : dealt + x;
                // 同 ApplyTakenDelta：不提前截断，让全部增减汇总完再截断
                // （181 号文档 1）。
            }
            else if (capPhase && dm.Kind == Ast.DamageAuraKind.DealtCap)
            {
                if (x < 0) x = 0;
                if (dealt > x) dealt = x;
            }
        }
        // 增减阶段保留带符号值；上限阶段才钳到 0（181 号文档 1）。
        return capPhase ? Math.Max(0, dealt) : dealt;
    }
    /// <summary>IVmWorld 接口实现：能力破坏，受保护拦截。</summary>
    void IVmWorld.DestroyEntity(RuntimeEntity e) => DestroyEntity(e);

    public void DestroyEntity(RuntimeEntity e, bool byRule = false, bool bySuperEvolved = false,
        EntityRef? effectSource = null, bool fromFanfare = false)
        => DestroyByEffect(e, byRule, bySuperEvolved, allowLeaveReplacement: true, effectSource, fromFanfare);

    private void DestroyByEffect(RuntimeEntity e, bool byRule, bool bySuperEvolved, bool allowLeaveReplacement,
        EntityRef? effectSource = null, bool fromFanfare = false)
    {
        if (e == null) return;
        if (e.Zone != ZoneRef.Board) return;

        // 超进化铁律：自己的回合内，超进化随从不能被任何能力或效果破坏。
        // 这条规则之前完全没有实现，法术可以直接炸死刚超进化的随从。
        if (e.IsSuperEvolved && e.PlayerId == ActivePlayer) return;

        // 土之印或线索层数归零由规则破坏，能力破坏需要通过保护判定。
        if (!byRule && (IsProtectedAmulet(e)
            || HasEffectiveKeyword(e, Schema.Keyword("cannot_destroy"))
            || IsImmuneToEffectFrom(e))) return;

        // 已由消失改为破坏时直接结算，避免两个替代效果反复改写同一次离场。
        if (allowLeaveReplacement && ShouldBanishOnLeave(e))
        {
            BanishResolved(e, bySuperEvolved: bySuperEvolved);
            return;
        }

        int owner = e.PlayerId;
        if (e.Life > 0) e.LifeBeforeDestruction = e.Life;
        var snap = e.TakeSnapshot();

        // 必须在**移到墓地之前**拍快照：EntityRef.From(e) 会当场取一份 Snapshot，
        // 而 PlaceInZone 之后 Snapshot.Zone 已经变成 Cemetery。
        // 前端靠 Snapshot.Zone == Board 判断「要不要生成阵亡替身」，
        // 晚了这一步那条判断永远为假 —— 攻击动画就对着已经被删掉的控件播。
        var boardRef = EntityRef.From(e);

        // 但 EntrySerial 必须跟着自增走：
        // 触发扫描用 (EntityId, EntrySerial) 锁定「这具尸体正是本次事件的主体」，
        // 用自增前的旧号会让谢幕曲 / 离场时能力全部匹配失败。
        // 所以快照用旧的（Zone 还停在 Board），身份用新的。
        EntityRef WithNewSerial(EntityRef r) => new EntityRef(r.EntityId, e.EntrySerial, r.Snapshot);

        Detach(e);
        e.EntrySerial++;
        PlaceInZone(e, ZoneRef.Cemetery, owner);

        Players[owner].DestroyedThisMatch.Add(snap);
        Players[owner].LeftThisMatch.Add(snap);
        Players[owner].DestroyedThisTurn.Add(snap);
        if (ActivePlayer == 1 - owner) Players[owner].DestroyedDuringOpponentTurn.Add(snap);

        var shadow = Schema.Counter("shadow");
        WriteCounter(owner, shadow, ReadCounter(owner, shadow) + 1);

        // 快照已拍（记的是死亡那一刻的护符卡种），现在才还原本体卡面。
        // 旧定义留在 LastFieldDef，稍后 FlushNextTrigger 扫描时靠它找到谢幕曲。
        RestoreOriginalDef(e);

        // ── 超进化溢出 1 点必须在谢幕曲入列**之前**落地（76-c 3.2 第 4 / 10 步）──
        //
        // 这条路径覆盖「Strike:/Clash: 能力击杀」与「交战扣血致死」两种情形：
        // 破坏一旦发生就立刻结算飞脸伤害，等 OnDestroy 送达时主战者已经掉血。
        // 早先只在 CombatResolver 里、StepUntilBlocked 返回**之后**才判断，
        // 而 StepUntilBlocked 内部就会把 OnDestroy 跑完 ——
        // 谢幕曲先奶回来，1 点斩杀永远逃掉（179 号文档 P0-4）。
        SettleSuperEvolveOverflowOnDestroy(e);

        EmitEvent(new VmEvent { Kind = CoreEvent.OnLeaveField, Subject = WithNewSerial(boardRef), PlayerId = owner });
        EmitEvent(new VmEvent
        {
            Kind = CoreEvent.OnDestroy,
            Subject = WithNewSerial(boardRef),
            Object = effectSource,
            SecondaryAmount = fromFanfare ? 1 : 0,
            PlayerId = owner,
            KnockedBackBySuperEvolve = bySuperEvolved,
        });
        ReleasePilot(TakePilot(e));
    }

    /// <summary>
    /// 若被破坏的正是当前交战中的防守方，且攻击方处于超进化，
    /// 立即对敌方主战者结算溢出伤害并锁存致死 —— 必须早于 OnDestroy。
    ///
    /// 每场交战只结算一次：结算后清空 CurrentCombatDefender，
    /// 后续的 CombatResolver 判据（defender.Zone == Cemetery）自然不再重复扣。
    /// </summary>
    private void SettleSuperEvolveOverflowOnDestroy(RuntimeEntity dead)
    {
        if (dead == null) return;
        var attacker = CurrentCombatAttacker;
        var defender = CurrentCombatDefender;
        if (attacker == null || defender == null) return;
        if (defender.EntityId != dead.EntityId) return;
        // 只在「随从打随从」时飞脸；打主战者没有溢出。
        // 注意：此处 dead 已被 PlaceInZone 搬到墓地，不能再用 defender.Zone 判断 ——
        // 用卡种判断「它原本是不是随从」。
        if (dead.Def?.Kind == CardKind.Leader) return;

        // 先清上下文，防止溢出伤害本身再次触发破坏时递归重入。
        CurrentCombatDefender = null;

        if (!attacker.IsSuperEvolved) return;
        if (attacker.Zone != ZoneRef.Board) return;
        int dmg = Rules.SuperEvolveOverflowDamage;
        if (dmg <= 0) return;

        var foeLeader = Players[defender.PlayerId].Leader;
        if (foeLeader == null || foeLeader.Life <= 0) return;
        if (Players[defender.PlayerId].LostByLifeOut) return;

        // 必须走统一伤害管线（屏障 / 减伤 / 上限 / OnDamaged / Wrath / 累计）。
        // 早先这里裸写 Life -= dmg，等于无视主战者的屏障与减伤护盾
        // （180 号文档 A1）。
        // 管线由 CombatResolver 提供；没有挂载时（纯 BattleState 单测）
        // 才退回最朴素的扣血，保证行为不会「什么都不做」。
        if (CurrentCombat != null)
        {
            CurrentCombat.ApplyDamage(foeLeader, dmg, attacker.PlayerId, null,
                                      Ast.DamageSourceMask.Ability, attacker);
        }
        else
        {
            foeLeader.Life -= dmg;
            if (foeLeader.Life <= 0) Players[defender.PlayerId].LostByLifeOut = true;
            EmitEvent(new VmEvent
            {
                Kind = CoreEvent.OnDamaged,
                Subject = EntityRef.From(foeLeader),
                Amount = dmg,
                PlayerId = defender.PlayerId,
                KnockedBackBySuperEvolve = true,
            });
        }
    }

    /// <summary>
    /// 该实体是否声明了「离场时改为放逐」（"When this card leaves the field, banish it."）。
    ///
    /// 判据是卡面能力本身，不是卡名：任何写成这句话的卡都适用，
    /// Ghost 只是其中一张（它同时还有回合末自我放逐）。
    /// 被沉默的实体没有能力，所以不享受这条替换。
    /// </summary>
    /// <summary>
    /// 激奏 / 结晶打出的卡离开战场时还原本体卡面。
    ///
    /// 三条离场路径（能力破坏 / SBA 死亡 / 回手回牌库）都必须调它 ——
    /// 只在 MoveEntity 里还原的话，被破坏的结晶护符会带着护符卡面进墓地：
    /// 抽回手牌显示成护符、亡者召还把它当护符数、按卡号检索也认不出。
    ///
    /// 还原前把旧定义记进 LastFieldDef：谢幕曲挂在结晶护符上，
    /// 而事件是**先入队、稍后才扫**的 —— 现在就把 Def 换掉，
    /// 等 FlushNextTrigger 去读时已经读不到了。
    /// </summary>
    private static void RestoreOriginalDef(RuntimeEntity e)
    {
        if (e == null) return;
        if (e.OriginalDef == null)
        {
            // 192 号文档 1-B：普通形态离场必须清掉上一次生命周期残留的 LastFieldDef。
            // 否则一张结晶死过一次、又被能力直接拉回战场当随从再死时，
            // RestoreOriginalDef 因 OriginalDef==null 直接 return，
            // 于是它作为**随从**死掉却仍用上辈子的结晶谢幕曲。
            e.LastFieldDef = null;
            return;
        }
        e.LastFieldDef = e.Def;
        e.Def = e.OriginalDef;
        e.OriginalDef = null;
    }

    private static bool ShouldBanishOnLeave(RuntimeEntity e)
        => !e.IsSilenced && e.Def?.Abilities?.Any(IsLegacyBanishOnLeave) == true;

    // 旧卡以单条自体离场监听声明离场替代。运行时由移区入口统一处理。
    internal static bool IsLegacyBanishOnLeave(AbilityDef ability)
        => ability?.Trigger is { Event: CoreEvent.OnLeaveField, ActiveZone: ActiveZoneScope.Board,
            DuringTurn: TurnOwnerScope.Any, SecondaryEvent: null, MaxTriggersPerTurn: 0 } trigger
            && (trigger.SubjectFilter == null || trigger.SubjectFilter is { SourceKind: TargetSourceKind.Slot, Slot: TargetSpec.SlotSelf })
            && ability.Condition is null or ConstBoolExpr { Value: true }
            && (ability.Costs == null || ability.Costs.Count == 0)
            && ability.Body is { Count: 1 }
            && ability.Body[0] is MoveZoneNode { ToZone: ZoneRef.Banished, If: null or ConstBoolExpr { Value: true },
                Target: { SourceKind: TargetSourceKind.Slot, Slot: TargetSpec.SlotSelf or TargetSpec.SlotTrigger } };

    /// <summary>
    /// 放逐前检查移区替代。真正放逐时由 MoveEntity 发离场事件，再发 OnBanish。
    /// </summary>
    public void BanishEntity(RuntimeEntity e)
    {
        if (e == null || e.Zone == ZoneRef.Banished) return;

        // 「不受能力影响」：能力消失无效。
        if (IsImmuneToEffectFrom(e)) return;
        BanishResolved(e);
    }

    private void BanishResolved(RuntimeEntity e, bool allowDestroyReplacement = true, bool bySuperEvolved = false)
    {
        if (allowDestroyReplacement && e.Zone == ZoneRef.Board && !e.IsSilenced
            && HasEffectiveKeyword(e, Schema.Keyword("destroy_instead_of_banish")))
        {
            DestroyByEffect(e, byRule: false, bySuperEvolved: bySuperEvolved, allowLeaveReplacement: false);
            return;
        }
        // OnLeaveField 由 MoveEntity 统一发一次（它只在「离开战场」时发）。
        // 这里手发会与之叠加成两次，而 OnBanish 反倒一次都没有。
        var origin = e.Zone;
        MoveEntity(e, ZoneRef.Banished, e.PlayerId);
        if (e.Zone == ZoneRef.Banished)
            EmitEvent(new VmEvent { Kind = CoreEvent.OnBanish, Subject = EntityRef.From(e), SecondaryAmount = (int)origin });
    }

    internal bool MountPilot(RuntimeEntity vehicle, RuntimeEntity pilot, bool preserveState)
    {
        if (vehicle?.Zone != ZoneRef.Board || pilot?.Zone != ZoneRef.Board || vehicle == pilot
            || vehicle.PlayerId != pilot.PlayerId || pilot.Def?.Kind != CardKind.Follower
            || vehicle.Def?.Kind != CardKind.Follower || vehicle.IsSilenced || vehicle.IsManeuvering || pilot.IsManeuvering
            || !HasEffectiveKeyword(vehicle, Schema.Keyword("maneuver")) || IsImmuneToEffectFrom(pilot, EntityRef.From(vehicle))) return false;

        Detach(pilot);
        pilot.EntrySerial++;
        pilot.Zone = ZoneRef.None;
        _all.Remove(pilot);
        _maneuvers.Add(vehicle.EntityId, (pilot, preserveState));
        vehicle.IsManeuvering = true;
        EmitEvent(new VmEvent { Kind = CoreEvent.OnManeuver, PlayerId = vehicle.PlayerId,
            Subject = EntityRef.From(vehicle), Object = EntityRef.From(pilot) });
        return true;
    }

    private (RuntimeEntity Pilot, bool PreserveState) TakePilot(RuntimeEntity vehicle)
    {
        if (!_maneuvers.Remove(vehicle.EntityId, out var pending)) return default;
        vehicle.IsManeuvering = false;
        return pending;
    }

    private void ReleasePilot((RuntimeEntity Pilot, bool PreserveState) pending)
    {
        var pilot = pending.Pilot;
        if (pilot == null) return;
        int owner = pilot.PlayerId;
        var board = Players[owner].Board;
        if (board.Count >= Rules.MaxBoardSize)
        {
            RemovePilot(pilot);
            return;
        }

        if (!pending.PreserveState)
        {
            int cardId = pilot.Def.CardId;
            RemovePilot(pilot);
            pilot = CreateEntity(cardId, ZoneRef.None, owner);
        }
        else _all.Add(pilot);
        pilot.EntrySerial++;
        pilot.Zone = ZoneRef.Board;
        pilot.EnteredTurn = PlayerTurnNumber(owner);
        pilot.BoardEntryOrder = _nextBoardEntryOrder++;
        board.Add(pilot);
        EmitEvent(new VmEvent { Kind = CoreEvent.OnDismount, PlayerId = owner, Subject = EntityRef.From(pilot) });
    }

    internal void CancelManeuver(RuntimeEntity vehicle)
    {
        var pending = TakePilot(vehicle);
        if (pending.Pilot != null) RemovePilot(pending.Pilot);
    }

    private void RemovePilot(RuntimeEntity pilot)
    {
        ClearGrantedAbilities(pilot);
        ClearFuseMaterials(pilot);
        _all.Remove(pilot);
    }

    internal RuntimeEntity MergeBoard(RuntimeEntity source, RuntimeEntity partner, int resultCardId,
        MergeRemoval removal, EntityRef? effectSource = null)
    {
        if (source?.Zone != ZoneRef.Board || partner?.Zone != ZoneRef.Board || source.EntityId == partner.EntityId
            || source.PlayerId != partner.PlayerId || IsImmuneToEffectFrom(partner, effectSource ?? EntityRef.From(source)))
            return null;
        if (CardDefOf(resultCardId)?.Kind is not (CardKind.Follower or CardKind.Amulet)) return null;
        int playerId = source.PlayerId;
        var board = Players[playerId].Board;
        if (!board.Contains(source) || !board.Contains(partner) || board.Count - 2 >= Rules.MaxBoardSize) return null;

        var sourcePilot = TakePilot(source);
        var partnerPilot = TakePilot(partner);
        if (removal == MergeRemoval.Banish)
        {
            BanishResolved(source);
            BanishResolved(partner);
        }
        else
        {
            RemoveBoardMaterial(source);
            RemoveBoardMaterial(partner);
        }
        var result = SpawnCard(resultCardId, ZoneRef.Board, playerId);
        if (result?.Zone == ZoneRef.Board)
            EmitEvent(new VmEvent { Kind = CoreEvent.OnBoardMerge, PlayerId = playerId, Subject = EntityRef.From(result) });
        ReleasePilot(sourcePilot);
        ReleasePilot(partnerPilot);
        return result?.Zone == ZoneRef.Board ? result : null;
    }

    private void RemoveBoardMaterial(RuntimeEntity entity)
    {
        Detach(entity);
        entity.EntrySerial++;
        entity.Zone = ZoneRef.None;
        _all.Remove(entity);
        RestoreOriginalDef(entity);
        ClearFuseMaterials(entity);
        ClearGrantedAbilities(entity);
    }

    internal bool CanBury(int playerId, int count)
        => count > 0 && Players[playerId].Board.Count <= Rules.MaxBoardSize - count;

    internal bool BuryFollowers(int playerId, IReadOnlyList<RuntimeEntity> followers)
    {
        var hand = Players[playerId].Hand;
        if (!CanBury(playerId, followers.Count) || followers.Distinct().Count() != followers.Count
            || followers.Any(f => f?.Def?.Kind != CardKind.Follower || !hand.Contains(f))) return false;

        foreach (var follower in followers)
        {
            follower.Keywords.Clear();
            follower.KeywordValues.Clear();
            follower.IsSilenced = true;
            ClearGrantedAbilities(follower);
            MoveEntity(follower, ZoneRef.Board, playerId);
        }
        var matchCount = Schema.Counter("burial_rite");
        var turnCount = Schema.Counter("burial_rite_this_turn");
        foreach (var follower in followers)
        {
            DestroyByState(follower);
            WriteCounter(playerId, matchCount, ReadCounter(playerId, matchCount) + 1);
            WriteCounter(playerId, turnCount, ReadCounter(playerId, turnCount) + 1);
            EmitEvent(new VmEvent { Kind = CoreEvent.OnBurialRite, PlayerId = playerId, Subject = EntityRef.From(follower), Amount = 1 });
        }
        return true;
    }

    public void RemoveEntity(RuntimeEntity e) => _all.Remove(e);

    /// <summary>
    /// 按当前各区域的内容重建 _all 活体索引。
    ///
    /// 客机 ApplyRemoteSnapshot 用 MaterializeEntity 直接 new RuntimeEntity
    /// 铺进 Board / Hand / CrestArea，从不经过 CreateEntity —— 于是 _all 里
    /// 没有任何实体，GetLive() 恒返回 null。
    /// 后果：客机端所有指向性法术都被判成「场上无合法目标」（Unplayable），
    /// 既不亮绿圈也打不出去（179 号文档 D1）。
    /// 快照还原完成后必须调一次。
    /// </summary>
    public void RebuildLiveIndexFromZones()
    {
        _all.Clear();
        for (int pid = 0; pid < 2; pid++)
        {
            var p = Players[pid];
            if (p == null) continue;
            if (p.Leader != null) _all.Add(p.Leader);
            _all.AddRange(p.Board);
            _all.AddRange(p.Hand);
            _all.AddRange(p.CrestArea);
            _all.AddRange(p.Cemetery);
            _all.AddRange(p.Banished);
        }
    }

    /// <summary>
    /// 吟唱归 0 的纹章到期：移出纹章区，并让它的「谢幕曲」照常触发。
    ///
    /// 不能复用 DestroyEntity —— 它第一行就是 `if (e.Zone != Board) return;`，
    /// 纹章在 CrestArea，会被静默跳过（实测：纹章永远卡在纹章区，
    /// Octrice 的 Last Words 一次都不触发）。
    /// 也不能把它塞进墓地：纹章到期限不属于「被破坏」，不该污染墓地与 shadow。
    ///
    /// 做法：先移出纹章区（落点 Banished，与「失去纹章」语义一致），
    /// 再发 OnLeaveField / OnDestroy 让谢幕曲有机会响应；
    /// 实体本身留在放逐区可查，GetLive 仍能取到。
    /// </summary>
    public void ExpireCrest(RuntimeEntity e)
    {
        if (e == null || e.Zone != ZoneRef.CrestArea) return;

        // 信仰绝不到期移除：它是整局永驻资源，即使值被消耗到 0 也要留在纹章区。
        if (e.IsFaith || e.Def?.Kind == CardKind.Faith) return;

        // 到期 ≠ 被放逐。放进 Banished 会触发全场「每当有卡被放逐」
        // 并把 BanishedCount 永久抬高（76-c 1.2 的计数是可被卡面读取的事实）。
        // 正确做法是让它**离场但不落在任何区域**：Detach 摘出容器，
        // Zone 置 None（仍可被 GetLive 按 EntityId 找回，谢幕曲读得到）。
        Detach(e);
        e.EntrySerial++;
        e.Zone = ZoneRef.None;

        EmitEvent(new VmEvent { Kind = CoreEvent.OnLeaveField, Subject = EntityRef.From(e) });
        EmitEvent(new VmEvent { Kind = CoreEvent.OnDestroy, Subject = EntityRef.From(e) });
    }

    // ---------- 状态结算 SBA ----------

    /// <summary>
    /// 把 Life &lt;= 0 的场上实体破坏掉。
    /// 必须在每条原子指令后调用，否则死亡随从会留在场上继续挨刀。
    /// </summary>
    /// <summary>
    /// 状态基础行为：生命值 ≤ 0 的场上实体破坏。
    ///
    /// 注意与能力破坏的区别：
    /// 这里是「已经死了」的收尾，不是「能否破坏」的判定。
    /// 超进化免破坏只拦能力破坏，拦不住生命归零——
    /// 否则 Give -0/-3 这类属性修正把超进化随从打到 0 血也死不了。
    /// </summary>
    public int ProcessStateBasedActions() => ProcessStateBasedActions(false);

    public int ProcessStateBasedActions(bool bySuperEvolved)
    {
        int n = 0;
        foreach (var p in Players)
        {
            foreach (var e in p.Board.ToList())
            {
                // 常驻光环攻防：每步重算（条件 / 回合 / 目标范围都会变）。
                var (aAtk, aLife) = AuraStatBonus(e);
                if (aAtk != e.AppliedAuraAtk || aLife != e.AppliedAuraLife)
                {
                    int oldLife = e.Life;
                    e.Attack = Math.Max(0, e.Attack - e.AppliedAuraAtk + aAtk);
                    e.Life = Math.Max(0, e.Life - e.AppliedAuraLife + aLife);
                    e.MaxLife = Math.Max(0, e.MaxLife - e.AppliedAuraLife + aLife);
                    if (oldLife > 0 && e.Life <= 0) e.LifeBeforeDestruction = oldLife;
                    e.AppliedAuraAtk = aAtk;
                    e.AppliedAuraLife = aLife;
                }

                // 「生命归零即破坏」只对**随从**成立。
                //
                // 护符没有生命值这个概念：它的 Life 恒为 0（BaseLife 没写就是 0），
                // 而这条判定原来对场上所有实体一视同仁 —— 于是任何护符一拍下来
                // 就被判成「已经死了」，第一个 SBA 就把它送进墓地。
                // 实测：Fanfare 打出普通护符后 ProcessStateBasedActions 立即
                // 把它变成 zone=Cemetery，全卡池的护符等于都不存在。
                //
                // 护符的死亡条件只有两条，都不在这里：
                //   · Countdown 归 0 —— TurnRunner.StepBoardCountdown
                //   · 土之印 / Clue 层数归 0 —— WriteCounter(byRule: true)
                // 卡面效果明确破坏走 DestroyEntity，受护符保护规则约束。
                //
                // 超进化随从的 Life<=0 仍然要在这里破坏：本方法不是「能否破坏」的
                // 判定，而是「已经死了」的收尾，所以它不经过 DestroyEntity 的
                // 超进化免破坏 / 护符保护拦截（见 DestroyByState）。
                if (e.Def?.Kind != Ast.CardKind.Follower) continue;
                if (e.Life > 0) continue;
                DestroyByState(e, bySuperEvolved);
                n++;
            }
        }
        return n;
    }

    /// <summary>生命归零的破坏：不受超进化免破坏保护。</summary>
    private void DestroyByState(RuntimeEntity e, bool bySuperEvolved = false)
    {
        if (e == null || e.Zone != ZoneRef.Board) return;

        // 「离场时改为放逐」在**生命归 0 这条路径**上同样生效。
        // 之前这条替代只写在 DestroyEntity（能力破坏）里，于是 Ghost 战死时
        // 照样进墓地、shadow +1、还进了 DestroyedThisMatch —— 与它自己的卡面相反。
        if (ShouldBanishOnLeave(e) && !IsImmuneToEffectFrom(e))
        {
            BanishResolved(e, allowDestroyReplacement: false);
            return;
        }

        int owner = e.PlayerId;
        if (e.Life > 0) e.LifeBeforeDestruction = e.Life;
        var snap = e.TakeSnapshot();

        // 必须**在移到墓地之前**拍 EntityRef：
        // EntityRef.From(e) 会当场取一份 Snapshot，而 PlaceInZone 之后
        // Snapshot.Zone 已经变成 Cemetery。前端靠 Snapshot.Zone == Board
        // 判断「要不要生成阵亡替身」，晚了这一步那条判断永远为假 ——
        // 于是攻击动画对着一个已经被删掉的控件播，看起来就是「没动画」。
        var boardRef = EntityRef.From(e);

        Detach(e);
        e.EntrySerial++;
        PlaceInZone(e, ZoneRef.Cemetery, owner);

        Players[owner].DestroyedThisMatch.Add(snap);
        Players[owner].LeftThisMatch.Add(snap);
        Players[owner].DestroyedThisTurn.Add(snap);
        if (ActivePlayer == 1 - owner) Players[owner].DestroyedDuringOpponentTurn.Add(snap);

        var shadow = Schema.Counter("shadow");
        WriteCounter(owner, shadow, ReadCounter(owner, shadow) + 1);

        // 与 DestroyEntity 同一条规矩：快照已拍（记的是护符卡种），才开始还原。
        RestoreOriginalDef(e);

        // 生命归零这条路径同样要在谢幕曲入列**之前**结算超进化溢出
        // （76-c 3.2 第 10 步）。实测：防守方 5 血被 -10 打到 -5，
        // 若不在这里结算，谢幕曲先把它自己主战者奶回来，1 点斩杀就逃走了。
        SettleSuperEvolveOverflowOnDestroy(e);

        // 与 DestroyEntity 完全同构：快照取旧的（Zone 停在 Board），
        // 身份取自增后的 serial —— 触发扫描靠 (EntityId, EntrySerial) 锁身份，
        // 用旧号会让这条路径下的谢幕曲全部匹配失败。
        EntityRef WithNewSerial(EntityRef r) => new EntityRef(r.EntityId, e.EntrySerial, r.Snapshot);

        EmitEvent(new VmEvent
        {
            Kind = CoreEvent.OnLeaveField,
            Subject = WithNewSerial(boardRef),
            PlayerId = owner,
        });
        EmitEvent(new VmEvent
        {
            Kind = CoreEvent.OnDestroy,
            Subject = WithNewSerial(boardRef),
            PlayerId = owner,
            // 生命归零这条路径同样要带超击飞标记。
            // 超进化随从把敌方随从打到 <=0 时走的就是
            // ProcessStateBasedActions(bySuperEvolved) -> DestroyByState。
            KnockedBackBySuperEvolve = bySuperEvolved,
        });
        ReleasePilot(TakePilot(e));
    }

    // ---------- 生成 / 变形 / 授予 ----------

    public RuntimeEntity SpawnCard(int cardId, ZoneRef toZone, int toPlayerId)
        => SpawnCard(cardId, toZone, toPlayerId, null);

    internal RuntimeEntity SpawnCard(int cardId, ZoneRef toZone, int toPlayerId,
        ICollection<RuntimeEntity> extraCards, bool allowDuplicate = true)
    {
        // 效果召唤应当命中真实卡定义。命中不了就会造出 Def == null 的空壳，
        // 后续一切按 Kind / Name / Abilities 的判定全部静默失效 ——
        // 场上凭空多出一张「看不见、动不了、也不报错」的卡。
        //
        // 这里不抛异常（底层构造与测试布置会合法地造裸实体），
        // 而是把失败记录成可观测的计数：回归门禁断言它必须为 0。
        // 先走一次 CardDefOf：它会从全量宇宙总表回退并顺手登记进 _cardPool。
        // 不这么做的话，混沌发现选中「未启用卡包」的卡时会直接造出空壳 ——
        // 明明总表里有完整定义，只是还没登记进本局。
        if (CardDefOf(cardId) == null) UnresolvedSpawnCount++;

        bool trackDeck = toZone == ZoneRef.Deck;
        if (trackDeck) BeginDeckBatch(toPlayerId);
        try
        {
            var e = CreateEntity(cardId, toZone, toPlayerId);
            // 凭空生成进手牌的卡（召唤 / 复制 / 发现 / 加入手牌）也要发 OnAddToHand：
            // 否则「每当卡牌加入你的手牌时」这类监听对衍生卡 100% 失明（174 号文档 三.7）。
            if (toZone == ZoneRef.Hand)
                NotifyHandAddition(e, toPlayerId, extraCards, allowDuplicate
                    ? () => SpawnCard(cardId, ZoneRef.Hand, toPlayerId, null, false) : null);
            if (toZone == ZoneRef.Deck && e != null && e.Zone == ZoneRef.Deck && TurnNumber > 0)
                NotifyAddedToDeck(e, toPlayerId);
            // 召唤进场的随从同样要发「进入战场时」并加连携。
            // 早期只在 TurnRunner.PlayCard 里手写发事件，于是 Summon / Reanimate /
            // Invoke / 复制这几条路径造出来的实体对「进入战场时」完全失明。
            NotifySummoned(e);
            return e;
        }
        finally
        {
            if (trackDeck) EndDeckBatch(toPlayerId);
        }
    }

    private void NotifyHandAddition(RuntimeEntity entity, int playerId, ICollection<RuntimeEntity> extraCards,
        Func<RuntimeEntity> createExtra)
    {
        if (entity == null) return;
        if (entity.Zone == ZoneRef.Hand)
            EmitEvent(new VmEvent { Kind = CoreEvent.OnAddToHand, Subject = EntityRef.From(entity),
                PlayerId = playerId, Amount = Players[playerId].Hand.Count });
        if (createExtra == null || entity.Def == null || !ShouldDuplicateHandAddition(entity.Def.CardId, playerId)) return;
        var extra = createExtra();
        if (extra?.Zone == ZoneRef.Hand) extraCards?.Add(extra);
    }

    private bool ShouldDuplicateHandAddition(int cardId, int playerId)
    {
        var eval = new VmEval(this);
        bool Matches(RuntimeEntity host, AbilityDef ability)
        {
            if (host.IsSilenced || ability?.Trigger?.Event != CoreEvent.PassiveAura || ability.Body == null) return false;
            if (ability.Trigger.DuringTurn == TurnOwnerScope.Self && ActivePlayer != host.PlayerId) return false;
            if (ability.Trigger.DuringTurn == TurnOwnerScope.Opponent && ActivePlayer == host.PlayerId) return false;
            var scope = new VmScope { Owner = ZoneScope.Self, Controller = host.PlayerId, Source = EntityRef.From(host) };
            return eval.EvalBool(ability.Condition, scope)
                && ExpandAuraNodes(ability.Body, eval, scope).OfType<DuplicateHandAdditionsNode>()
                    .Any(node => node.CardId == cardId && scope.ResolvePlayer(node.Owner) == playerId);
        }

        foreach (var player in Players)
        foreach (var host in player.Board.Concat(player.CrestArea))
            if (host.Def?.Abilities?.Any(ability => Matches(host, ability)) == true) return true;
        return ActiveGrants().Any(g => g.e != null && g.e.Zone is ZoneRef.Board or ZoneRef.CrestArea && Matches(g.e, g.ab));
    }

    /// <summary>
    /// 通知「一个实体刚刚进入战场」：连携 +1（仅随从），再发 OnEnterField / OnSummon。
    /// 幂等：e 不在战场时直接返回，所以可以在多条进场路径上重复调用。
    /// </summary>
    public void NotifySummoned(RuntimeEntity e) => NotifySummoned(e, played: false);

    private void NotifySummoned(RuntimeEntity e, bool played)
    {
        if (e == null || e.Zone != ZoneRef.Board) return;
        if (e.Def?.Kind == Ast.CardKind.Follower)
        {
            // 打出路径（PlayCard）要延迟到入场曲结算完才计数：
            // 见 NotifySummonedDeferredRally。其余进场路径当场 +1。
            if (!_deferRallyFor.Contains(e.EntityId))
            {
                var rallyKey = Schema.Counter("rally");
                WriteCounter(e.PlayerId, rallyKey, ReadCounter(e.PlayerId, rallyKey) + 1);
            }
        }
        EmitEvent(new VmEvent { Kind = CoreEvent.OnEnterField, Subject = EntityRef.From(e) });
        EmitEvent(new VmEvent { Kind = CoreEvent.OnSummon, Subject = EntityRef.From(e), SecondaryAmount = played ? 0 : 1 });
    }

    /// <summary>本回合被「打出」的随从 —— 它们的协作计数推迟到入场曲之后。</summary>
    private readonly HashSet<int> _deferRallyFor = new();

    /// <summary>标记这张卡走的是「打出」路径，协作计数要延迟。</summary>
    public void DeferRallyFor(RuntimeEntity e)
    {
        if (e != null) _deferRallyFor.Add(e.EntityId);
    }

    /// <summary>
    /// 结算被延迟的协作计数：把 rally +1 并入后续的 OnEnterField 广播里。
    ///
    /// 这是给 TurnRunner.PlayCard 用的 —— 入场曲（OnPlay，优先级 10）结算完毕、
    /// 旁观者的「进入战场时」（OnEnterField，优先级 20）广播之前，
    /// 必须让 rally 已经 +1，否则旁观者看到的是少一个的旧值（174 号文档 一.3）。
    /// </summary>
    /// <summary>按实体编号结算延迟计数（实体已离场时的兜底）。</summary>
    public void FlushDeferredRallyById(int entityId)
    {
        if (!_deferRallyFor.Remove(entityId)) return;
        var e = _all.FirstOrDefault(x => x.EntityId == entityId);
        // 只要它是随从就算「进入过战场」—— 入场曲把自己破坏 / 弹回手牌的随从
        // 同样要让 rally +1，不能因为结算完已不在战场上就跳过（175 号第二部分 4-3）。
        if (e == null || e.Def?.Kind != Ast.CardKind.Follower) return;
        var rallyKey = Schema.Counter("rally");
        WriteCounter(e.PlayerId, rallyKey, ReadCounter(e.PlayerId, rallyKey) + 1);
    }

    public void FlushDeferredRally(RuntimeEntity e)
    {
        if (e == null) return;
        _deferRallyFor.Remove(e.EntityId);
        // 同上：不检查 Zone，入场曲自毁/自回手的随从照样计数。
        if (e.Def?.Kind != Ast.CardKind.Follower) return;
        var rallyKey = Schema.Counter("rally");
        WriteCounter(e.PlayerId, rallyKey, ReadCounter(e.PlayerId, rallyKey) + 1);
    }

    public void ReplaceDeck(int playerId, string deckName, IReadOnlyList<int> cardIds)
    {
        var p = Players[playerId];
        BeginDeckBatch(playerId);
        try
        {
            // 旧牌库直接离场：既不进 Banished 也不进 Cemetery，
            // 否则 BanishedCount / CemeteryCount 会被一次性打爆。
            p.Deck.Clear();
            p.ReplacedDeckName = string.IsNullOrWhiteSpace(deckName) ? "replaced" : deckName;
            p.ReplacedDeckMinEntityId = _nextEntityId;
            p.ReplacedDeckEpoch++;
            p.ReplacedDeckBaseCardIds.Clear();
            if (cardIds != null)
                p.ReplacedDeckBaseCardIds.AddRange(cardIds.OrderBy(x => x));
            foreach (var id in cardIds ?? Array.Empty<int>()) CreateEntity(id, ZoneRef.Deck, playerId);
        }
        finally
        {
            EndDeckBatch(playerId);
        }
    }

    /// <summary>IVmWorld 接口实现：默认完整复制。</summary>
    RuntimeEntity IVmWorld.SpawnCopy(EntityRef source, ZoneRef toZone, int toPlayerId,
                                     bool exact, bool addDepartedTrait)
        => SpawnCopy(source, toZone, toPlayerId, exact, addDepartedTrait);

    /// <summary>
    /// 复制一个实体。
    ///
    /// 官方术语表把「复制」拆成两种，语义不是程度差别而是完全不同：
    ///   exact = true  （an exact copy of X）
    ///       继承源目标**当前**的攻击力 / 当前生命 / 生命上限 / 当前费用 /
    ///       已获得的关键词与授予能力 / 已进化与超进化状态。
    ///   exact = false （a copy of X）
    ///       只是把那张卡的**印刷白板**再拿出来一份。
    ///
    /// 两者都**不继承**「本回合已攻击 / 已启动」：复制体是一次全新入场，
    /// EnteredTurn 由 PlaceInZone 盖成当前回合，召唤失调照常生效。
    /// </summary>

    /// <summary>
    /// 给实体贴上「亡者（Departed）」兵种。
    ///
    /// 被亡者召还的随从**同时拥有原兵种与亡者**（多兵种），不是替换。
    /// 贴完后必须回头修正 <c>EnteredThisMatch</c> 里已拍下的那份快照 ——
    /// PlaceInZone 在 CreateEntity 时就拍了快照，那时还没贴亡者，
    /// 任何「本局进入战场的亡者随从数」统计都会漏数。
    /// </summary>
    public void TagDeparted(RuntimeEntity e)
    {
        if (e == null) return;
        var departed = Schema.Trait("亡者");
        if (!e.Traits.Contains(departed)) e.Traits.Add(departed);

        // 同步历史快照：EnteredThisMatch 的快照在 CreateEntity 内部就拍下了，
        // 那时还没贴亡者。不修这份快照，任何「本局进入战场的亡者随从数」都会漏数。
        var p = e.PlayerId >= 0 && e.PlayerId < Players.Length ? Players[e.PlayerId] : null;
        if (p?.EnteredThisMatch == null) return;

        for (int i = p.EnteredThisMatch.Count - 1; i >= 0; i--)
        {
            var snap = p.EnteredThisMatch[i];
            if (snap.EntityId != e.EntityId) continue;
            if (snap.Traits.Contains(departed)) return;

            // EntitySnapshot 是带 init 属性的 class（不是 record），不能 with，
            // 用 TakeSnapshot 重拍一份即可 —— 此刻实体已带亡者兵种。
            p.EnteredThisMatch[i] = e.TakeSnapshot();
            return;
        }
    }

    public RuntimeEntity SpawnCopy(EntityRef source, ZoneRef toZone, int toPlayerId,
                                   bool exact = true, bool addDepartedTrait = false)
        => SpawnCopy(source, toZone, toPlayerId, exact, addDepartedTrait, null);

    internal RuntimeEntity SpawnCopy(EntityRef source, ZoneRef toZone, int toPlayerId,
        bool exact, bool addDepartedTrait, ICollection<RuntimeEntity> extraCards, bool allowDuplicate = true)
    {
        var s = source.Snapshot;
        if (s == null) return null;

        // 白板复制：只用卡号生成，CreateEntity 按卡面印刷值装配。
        if (!exact)
        {
            bool trackPlainDeck = toZone == ZoneRef.Deck;
            if (trackPlainDeck) BeginDeckBatch(toPlayerId);
            try
            {
                var plain = CreateEntity(s.CardId, toZone, toPlayerId);
                if (plain != null && addDepartedTrait) TagDeparted(plain);
                if (toZone == ZoneRef.Hand)
                    NotifyHandAddition(plain, toPlayerId, extraCards, allowDuplicate
                        ? () => SpawnCopy(source, toZone, toPlayerId, exact, addDepartedTrait, null, false) : null);
                if (toZone == ZoneRef.Deck && plain != null && plain.Zone == ZoneRef.Deck && TurnNumber > 0)
                    NotifyAddedToDeck(plain, toPlayerId);
                if (plain != null) NotifySummoned(plain);
                return plain;
            }
            finally
            {
                if (trackPlainDeck) EndDeckBatch(toPlayerId);
            }
        }

        bool trackExactDeck = toZone == ZoneRef.Deck;
        if (trackExactDeck) BeginDeckBatch(toPlayerId);
        try
        {
            var e = CreateEntity(s.CardId, toZone, toPlayerId);
            if (e == null) return null;

            // 状态必须**逐字段覆盖**，不能借 CreateEntity 的 atk/life/cost 形参：
            // 那里 0 表示「用印刷值」，一个 0 攻随从会被复制成它的印刷攻击力。
            e.Attack = s.Attack;
            e.Life = s.Life;
            // 上限单独搬 —— 之前只搬了 Life，CreateEntity 把 MaxLife 写成 Life，
            // 于是 7/6（上限 9）的复制体上限也变成 6，治疗量被永久吃掉。
            e.MaxLife = s.MaxLife;
            e.Cost = s.Cost;
            e.IsEvolved = s.IsEvolved;
            e.IsSuperEvolved = s.IsSuperEvolved;
            e.ClanOverride = s.ClanOverride;
            e.LastWordsRemoved = s.LastWordsRemoved;
            e.LostAbilities.UnionWith(s.LostAbilities);
            e.IsSilenced = s.IsSilenced;
            e.HasAbilityBuff = s.IsBuffed;

            // 关键词与特性：CreateEntity 装的是**卡面印的**，exact 要的是**现在有的**。
            e.Keywords.Clear();
            foreach (var k in s.Keywords) e.Keywords.Add(k);
            e.Traits.Clear();
            foreach (var t in s.Traits) e.Traits.Add(t);

            // 带参关键词的数值：max_attacks_per_turn 的次数、damage_cap 的上限
            // 全在这张表里，只拷 Keywords 等于「有这个关键词但值是 0」。
            if (s.KeywordValues != null)
            {
                e.KeywordValues.Clear();
                foreach (var kv in s.KeywordValues) e.KeywordValues[kv.Key] = kv.Value;
            }

            // 单卡计数器（吟唱 / 魔力增幅 / 自定义）
            if (s.Counters != null)
            {
                e.Counters.Clear();
                foreach (var kv in s.Counters) e.Counters[kv.Key] = kv.Value;
            }

            // 限时修正：exact copy 要的是此刻的实际状态
            if (s.TempModifiers != null)
            {
                e.TempModifiers.Clear();
                foreach (var tm in s.TempModifiers) e.TempModifiers.Add(tm);
            }

            // 能力影响历史：复制体继承它，溯源面板才能说清「这个复制品被谁改过」。
            if (s.EffectHistory != null)
            {
                e.EffectHistory.Clear();
                foreach (var eh in s.EffectHistory) e.EffectHistory.Add(eh);
            }

            // 授予能力不写在 CardDef 里（GrantAbility 单独记账），必须按实体逐条搬。
            foreach (var (ge, gab, gdur, gcaster) in _granted.ToList())
                if (ge != null && ge.EntityId == s.EntityId) _granted.Add((e, gab, gdur, gcaster));

            // 「本回合已攻击 / 已启动」显式清掉：新实体即使默认值正确，
            // 也不该依赖默认值来表达一条规则。
            e.AttackedThisTurn = false;
            e.AttacksThisTurn = 0;
            e.EngagedThisTurn = false;

            // 亡者召还：贴上「亡者」兵种，保留原兵种，构成多兵种。
            // PlaceInZone 在 CreateEntity 内部就拍了 EnteredThisMatch 快照，
            // 那时还没有亡者，由 TagDeparted 内部回头补正那一份。
            if (addDepartedTrait) TagDeparted(e);

            if (toZone == ZoneRef.Hand)
                NotifyHandAddition(e, toPlayerId, extraCards, allowDuplicate
                    ? () => SpawnCopy(source, toZone, toPlayerId, exact, addDepartedTrait, null, false) : null);
            if (toZone == ZoneRef.Deck && e.Zone == ZoneRef.Deck && TurnNumber > 0)
                NotifyAddedToDeck(e, toPlayerId);

            // 仅当目标区域是战场时才触发进入战场通知，防止手牌复制误触入场（178 号文档 9.3）
            if (toZone == ZoneRef.Board)
                NotifySummoned(e);

            return e;
        }
        finally
        {
            if (trackExactDeck) EndDeckBatch(toPlayerId);
        }
    }

    /// <summary>
    /// 变身：把实体换成另一张卡。
    ///
    /// 官方术语表有独立的「变身」条目，语义是**变成另一张卡**，
    /// 而不只是换个名字 —— 旧卡的关键词、计数器、进化状态、
    /// 临时修正都必须清掉，否则新卡会带着旧卡的全部状态。
    ///
    /// 变形不算破坏：不触发 OnDestroy，不加 shadow。
    /// </summary>
    public void TransformEntity(RuntimeEntity e, int intoCardId)
    {
        if (e == null) return;

        // 「不受能力影响」：变身无效。
        if (IsImmuneToEffectFrom(e)) return;
        var d = CardDefOf(intoCardId);
        if (d == null) return;

        ApplyCardDefinition(e, d);

        // 变身不触发进出场，只发布变身事件。
        EmitEvent(new VmEvent { Kind = CoreEvent.OnTransform, Subject = EntityRef.From(e) });
    }

    internal void ApplyCardDefinition(RuntimeEntity e, CardDef d)
    {
        CancelManeuver(e);

        e.Def = d;
        e.Attack = d.BaseAttack;
        e.Life = d.BaseLife;
        e.MaxLife = d.BaseLife;
        e.Cost = d.BaseCost;

        // 旧卡的状态一律不继承
        e.Keywords.Clear();
        e.KeywordValues.Clear();
        e.Counters.Clear();
        e.TempModifiers.Clear();
        // 变身成另一张卡后，旧卡的影响历史不该继续挂在它身上。
        e.EffectHistory.Clear();
        e.LastCreatedRefs.Clear();
        e.IsEvolved = false;
        e.IsSuperEvolved = false;
        e.IsSilenced = false;
        e.AttacksThisTurn = 0;
        e.AttackedThisTurn = false;
        e.CurrentAttackHitLeader = false;
        // 光环加成已随面板一起重算，记录必须清零，否则下一轮 SBA
        // 会按旧值倒扣，变身后的随从面板被多减一次（175 号第二部分 3-2）。
        e.AppliedAuraAtk = 0;
        e.AppliedAuraLife = 0;
        e.LifeBeforeDestruction = 0;
        e.HasAbilityBuff = false;

        // 变身清空一切已获得的授予能力与「谢幕曲已移除」标记（76-c 第 5 章）。
        // 只清 Keywords 不清 _granted，会让授予的 Ward 在变身之后依然生效。
        ClearGrantedAbilities(e);
        e.LastWordsRemoved = false;
        e.LostAbilities.Clear();

        // 融合记录归零：变身后这是**一张新卡**，
        // 旧卡吃过的材料种类不该算到新卡头上（否则 fuse_kinds 会虚高）。
        e.FusedKinds.Clear();
        e.FusedThisTurn = false;

        // 清空旧状态之后必须**重新装配新卡的常驻属性**。
        // 不调这一步，任何卡变身成带 Rush / Storm / Ward / Countdown 的卡之后
        // 都是一张纯白板（实测 Gear of Ambition → Striker Artifact 丢了 Rush）。
        MountInnateProperties(e);

    }

    public void GrantAbility(RuntimeEntity e, AbilityDef ability,
                             DurationKind duration = DurationKind.Permanent)
        => GrantAbility(e, ability, duration, -1);

    /// <summary>带施法者的授予：UntilEndOfOpponentTurn 的「对手」要相对施法者算。</summary>
    public void GrantAbility(RuntimeEntity e, AbilityDef ability,
                             DurationKind duration, int casterPid)
    {
        if (e == null || ability == null) return;
        var instance = ability.NewGrantedInstance();
        if (duration is DurationKind.UntilEndOfNextOwnTurn or DurationKind.NextOwnTurnOnly)
            instance.ExpiresAtOwnTurn = NextOwnTurn(casterPid is 0 or 1 ? casterPid : e.PlayerId);
        _granted.Add((e, instance, duration, casterPid));
    }

    /// <summary>IVmWorld 的两参版本：永久。</summary>
    void IVmWorld.GrantAbility(RuntimeEntity e, AbilityDef ability)
        => GrantAbility(e, ability, DurationKind.Permanent);

    /// <summary>
    /// 清掉挂在某个实体身上的全部授予能力。
    ///
    /// 变身 / 回手 / 沉默都必须调它 —— 76-c 第 5 章：「回手与变身清空
    /// 一切已获得的能力」。只清 Keywords 不清 _granted，
    /// 会让「在本回合获得 Ward」这类授予在变身之后依然生效。
    /// </summary>
    public void ClearGrantedAbilities(RuntimeEntity e)
    {
        if (e == null) return;
        _granted.RemoveAll(x => x.e != null && x.e.EntityId == e.EntityId);
    }

    internal void RemoveLastWords(RuntimeEntity entity)
    {
        entity.LastWordsRemoved = true;
        _granted.RemoveAll(g => g.e == entity && g.ab?.Trigger?.Event == CoreEvent.OnDestroy);
    }

    public IReadOnlyList<(RuntimeEntity e, AbilityDef ab)> GrantedAbilities
        => ActiveGrants().Select(x => (x.e, x.ab)).ToList();

    internal bool HasGrantKey(RuntimeEntity entity, string key)
        => _granted.Any(g => g.e == entity && string.Equals(g.ab?.GrantKey, key, StringComparison.OrdinalIgnoreCase)
            && !entity.IsAbilityLost(g.ab));

    private bool InGrantWindow(RuntimeEntity entity, AbilityDef ability, DurationKind duration, int casterPid)
    {
        if (duration != DurationKind.NextOwnTurnOnly) return true;
        int player = casterPid is 0 or 1 ? casterPid : entity.PlayerId;
        return ActivePlayer == player && Players[player].OwnTurnsStarted == ability.ExpiresAtOwnTurn;
    }

    private IEnumerable<(RuntimeEntity e, AbilityDef ab, DurationKind dur, int casterPid)> ActiveGrants()
        => _granted.Where(g => InGrantWindow(g.e, g.ab, g.dur, g.casterPid));

    /// <summary>
    /// 消耗掉「授予型」的一次性关键词（屏障用）。
    ///
    /// 环或 GrantAbilityNode 授予的 barrier 不在 target.Keywords 里，
    /// 早先只写 Keywords.Remove，于是被授予的屏障永远删不掉 —— 无限屏障。
    /// 这里从 _granted 里摘掉授予该关键词的能力，并同步清掉 Keywords 上的副本。
    /// 返回是否真的消耗到了东西。
    /// </summary>
    public bool ConsumeGrantedKeyword(RuntimeEntity target, SymbolId<KeywordTag> keyword)
    {
        if (target == null || !keyword.IsValid) return false;
        bool removed = false;
        for (int i = _granted.Count - 1; i >= 0; i--)
        {
            var (ge, gab, duration, caster) = _granted[i];
            if (!InGrantWindow(ge, gab, duration, caster)) continue;
            if (ge == null || ge.EntityId != target.EntityId) continue;
            if (gab?.Body == null) continue;
            bool grantsIt = false;
            foreach (var n in gab.Body)
                if (n is Ast.ModifyKeywordNode mk
                    && mk.Op == Ast.KeywordOp.Grant
                    && mk.Keyword.Equals(keyword))
                { grantsIt = true; break; }
            if (!grantsIt) continue;
            _granted.RemoveAt(i);
            removed = true;
        }
        if (removed) target.Keywords.Remove(keyword);
        return removed;
    }

    /// <summary>
    /// 移除「限时授予」的关键词（TempModifiers.IsKeywordGrant）。
    /// 屏障可能是「本回合获得」这类限时授予，同样要能消耗掉。
    /// 返回是否真的移除了一条。
    /// </summary>
    public bool RemoveTemporaryKeywordGrants(RuntimeEntity target, SymbolId<KeywordTag> keyword)
    {
        if (target?.TempModifiers == null || !keyword.IsValid) return false;
        int before = target.TempModifiers.Count;
        target.TempModifiers.RemoveAll(
            m => m.IsKeywordGrant && m.Keyword.Equals(keyword));
        return target.TempModifiers.Count != before;
    }

    public void GrantCounterAbility(int playerId, SymbolId<CounterTag> counter, AbilityDef ability)
        => _grantedCounters.Add((playerId, counter, ability?.NewGrantedInstance()));

    internal void GrantPoolCounterRule(int playerId, SymbolId<CounterTag> counter, AbilityDef ability)
    {
        var rule = ability.NewGrantedInstance();
        var trigger = rule.Trigger;
        rule.IsImmediatePoolCounterRule = trigger is { ActiveZone: ActiveZoneScope.Board }
            && trigger.Event is not (CoreEvent.PassiveAura or CoreEvent.OnCounterChange)
            && trigger.SecondaryEvent is not CoreEvent.OnCounterChange
            && rule.Costs is not { Count: > 0 } && rule.Body is { Count: > 0 }
            && rule.Body.All(node => node is ModifyCounterNode { Target: null, Op: CounterOp.Add or CounterOp.Set or CounterOp.Fill } m
                && !GameSchema.BuiltinCounterDefs.Any(d => string.Equals(d.name, m.Counter.Name, StringComparison.OrdinalIgnoreCase))
                && PoolCounterDefs?.Any(d => d != null && !d.IsBuiltin && string.Equals(d.Name, m.Counter.Name, StringComparison.OrdinalIgnoreCase)) == true);
        _grantedCounters.Add((playerId, counter, rule));
    }

    public IReadOnlyList<(int playerId, SymbolId<CounterTag> ctr, AbilityDef ab)> GrantedCounterAbilities => _grantedCounters;

    /// <summary>
    /// 机制宏展开。返回空表示未实现 —— VM 会因此报错，
    /// 而不是让效果凭空消失。
    /// </summary>
    /// <summary>
    /// 展开机制宏。
    ///
    /// 当前全仓唯一的宏是 <c>instead_marker</c>，它是**编译期的结构性标记**：
    /// 由 InsteadWeaver 在编译末尾识别并合并进替代句，**不进运行时**。
    /// 所以「展开为空」在这里是正确结果，不是缺陷 —— 真有标记漏到运行时，
    /// 让 CardVm 抛 VmFault 比静默返回空更安全（已由 DoMacro 保证）。
    /// 将来要加「宏」这类可复用效果块时，在这里按 macro.Name 分发即可。
    /// </summary>
    public IReadOnlyList<EffectNode> ExpandMacro(SymbolId<MacroTag> macro, IReadOnlyList<int> args, VmScope scope)
        => Array.Empty<EffectNode>();

    // ---------- 抽牌 ----------

    /// <summary>
    /// 抽牌。
    ///
    /// 官方规则：牌组为 0 张时抽牌即失败 ——
    /// 但若自己牌组底部已有「胜利的卡牌」，则改为胜利。
    /// 之前这里只是 continue，抽空牌组不会有任何后果。
    /// </summary>
    public void DrawCards(int playerId, int count)
    {
        var p = Players[playerId];
        BeginDeckBatch(playerId);
        try
        {
            for (int i = 0; i < count; i++)
            {
                if (p.Deck.Count == 0)
                {
                    if (p.HasVictoryCard)
                        p.WonByVictoryCard = true;
                    else
                        p.LostByDeckOut = true;
                    EmitEvent(new VmEvent { Kind = CoreEvent.OnDeckOut });
                    return;
                }

                // 爆牌判定必须在移动之前取：手牌已满 9 张时，
                // MoveEntity 会把这张牌按容量铁律直接送进墓地 + shadow+1。
                bool handFull = p.Hand.Count >= Rules.MaxHandSize;
                var card = p.Deck[0];
                // 烧牌事件必须在移动之前发：MoveEntity 之后这张牌的 Zone 已经变墓地，
                // 日志里就分不清「被烧掉的」和「正常进墓地的」了。
                if (handFull)
                    EmitEvent(new VmEvent
                    {
                        Kind = CoreEvent.OnCardBurned,
                        Subject = EntityRef.From(card),
                        PlayerId = playerId,
                    });
                MoveEntity(card, ZoneRef.Hand, playerId);

                // 官方规则：爆掉的那张**不是抽到的牌** —— 它没进手牌，
                // 所以不发 OnDraw（也不发 OnDiscard / 谢幕曲，那两条由 PlaceInZone 的
                // 手牌溢出分支天然保证：它只 MoveEntity，不产生任何事件）。
                // 之前这里无条件发 OnDraw，「每当抽牌时」会被一张爆掉的牌骗到。
                if (handFull) continue;

                // PlayerId 必须带上：它**不参与触发判定**（OnDraw 的触发判据是
                // 「抽到的这张牌就是本卡」，见 CardVm 的 SubjectFilter == null 分支），
                // 但前端要靠它区分这是我方还是敌方抽牌。
                // 早先不带 PlayerId，UI 只能按「永远是我方」播动画 ——
                // 对手每抽一张，玩家都会看到自己右下角飞出去一张牌。
                EmitEvent(new VmEvent
                {
                    Kind = CoreEvent.OnDraw,
                    Subject = EntityRef.From(card),
                    PlayerId = playerId,
                });
            }
        }
        finally
        {
            EndDeckBatch(playerId);
        }
    }

    /// <summary>
    /// 撤销到期的临时修正。
    ///
    /// 官方术语表: until the end of the turn = 本回合结束撤销;
    /// until the end of your opponents turn = 到对手回合结束才撤销。
    ///
    /// 之前 Duration 只写进 AST, 运行时从不处理, 所有限时效果都永久生效。
    /// </summary>
    public int ExpireTemporaryModifiers(int endingPlayer) => ExpireTemporaryModifiers(endingPlayer, atTurnStart: false);

    internal int ExpireTemporaryModifiers(int playerId, bool atTurnStart)
    {
        int n = 0;
        foreach (var pending in _maneuvers.Values)
            if (pending.PreserveState) n += ExpireOn(pending.Pilot, playerId, atTurnStart);
        foreach (var p in Players)
        {
            // 主战者是独立字段，不在那 4 个列表里 —— 漏掉它会让贴在
            // 主战者身上的所有限时效果（如 damage_cap）永久生效（174 号文档 BUG3）。
            if (p.Leader != null) n += ExpireOn(p.Leader, playerId, atTurnStart);
            foreach (var list in new[] { p.Board, p.Hand, p.CrestArea, p.ExArea })
            {
                foreach (var e in list) n += ExpireOn(e, playerId, atTurnStart);
            }
            // 撤销限时属性可能把主战者扣到 0 以下 —— 当场锁存致死（174 号文档 BUG5 第 3 条）。
            if (p.Leader != null && p.Leader.Life <= 0) p.LostByLifeOut = true;
        }

        // 到期的「授予能力」也要撤：_granted 是独立账本，
        // ExpireOn 只管 TempModifiers，不处理它的话限时授予永不失效。
        n += _granted.RemoveAll(g =>
        {
            if (g.e == null) return true;
            int gRef = g.casterPid >= 0 ? g.casterPid : g.e.PlayerId;
            return IsDurationDue(g.dur, gRef, playerId, atTurnStart, g.ab?.ExpiresAtOwnTurn ?? 0);
        });

        return n;
    }

    internal int NextOwnTurn(int playerId) => Players[playerId].OwnTurnsStarted + 1;

    private bool IsDurationDue(DurationKind duration, int caster, int playerId, bool atTurnStart, int expiresAtOwnTurn)
        => atTurnStart
            ? duration == DurationKind.UntilStartOfOwnTurn && caster == playerId
            : duration == DurationKind.ThisTurn || (duration == DurationKind.UntilEndOfOpponentTurn && caster != playerId)
                || ((duration is DurationKind.UntilEndOfNextOwnTurn or DurationKind.NextOwnTurnOnly) && caster == playerId
                    && expiresAtOwnTurn > 0 && Players[playerId].OwnTurnsStarted >= expiresAtOwnTurn);

    private int ExpireOn(RuntimeEntity e, int playerId, bool atTurnStart)
    {
        int n = 0;
        for (int i = e.TempModifiers.Count - 1; i >= 0; i--)
        {
            var m = e.TempModifiers[i];
            // 「对手回合结束」是相对**施法者**而言的。贴在敌方随从身上的 debuff
            // 若按目标自己的 PlayerId 判，会在我方回合结束时被立刻消掉（174 号文档 BUG3）。
            int refOwner = m.CasterPlayerId >= 0 ? m.CasterPlayerId : e.PlayerId;
            if (!IsDurationDue(m.Duration, refOwner, playerId, atTurnStart, m.ExpiresAtOwnTurn)) continue;

            if (m.IsKeywordGrant)
            {
                // 只撤销「这次限时授予」的那一份。
                // 若同一词条还有别的限时授予在生效，或它本来就是卡面常驻词条
                // （InnateKeywords），一律保留 —— 否则「本回合获得守护」到期时
                // 会把随从自带的【守护】一起删掉（179 号文档 P1-6）。
                bool stillGranted = false;
                for (int j = 0; j < e.TempModifiers.Count; j++)
                {
                    if (j == i) continue;
                    var o = e.TempModifiers[j];
                    if (o.IsKeywordGrant && o.Keyword.Equals(m.Keyword)) { stillGranted = true; break; }
                }
                bool innate = !e.IsSilenced
                              && e.Def?.InnateKeywords != null
                              && e.Def.InnateKeywords.Contains(m.Keyword);
                if (!stillGranted && !innate)
                {
                    e.Keywords.Remove(m.Keyword);
                    e.KeywordValues.Remove(m.Keyword);
                }
            }
            else if (m.IsCostMod)
            {
                // 限时改费必须按增量撤销。
                // 之前 Duration 只写进 AST、运行时从不处理，
                // 于是「本回合费用 -1」会永久减费 —— 而卡面中文完全正常。
                e.Cost = Math.Max(0, e.Cost - m.Cost);
            }
            else if (!m.IsCounterMod)
            {
                if (m.IsStatSet)
                {
                    e.RestoreTemporaryStatSet(m, Rules);
                }
                else
                {
                    e.Attack -= m.Attack;
                    e.Life -= m.Life;
                    // 上限必须同步还原，**正负都要**：DoModifyStats 改临时
                    // +2/+2 时 MaxLife 也 +2，改临时 -0/-2 时 MaxLife 也 -2。
                    // 早先只写 m.Life > 0，负生命修正到期只把 Life 加回来、
                    // MaxLife 不加回，留下 Life > MaxLife 的畸形状态
                    // （179 号文档 P1-6）。
                    if (m.Life != 0) e.MaxLife = Math.Max(e.Life, e.MaxLife - m.Life);
                }

                // 撤销修正后，主战者的致死状态由 ExpireTemporaryModifiers 统一锁存。
            }

            e.TempModifiers.RemoveAt(i);
            n++;
        }
        return n;
    }

    /// <summary>把牌组底部的卡变成「胜利的卡牌」（官方「胜利的卡牌」机制）。</summary>
    public void SetVictoryCard(int playerId)
    {
        if (playerId is < 0 or > 1) return;
        Players[playerId].HasVictoryCard = true;
    }
}
````

## `game/src/KernelV3/Battle/PlayerState.cs`

````csharp
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

// ============================================================================
// 单个玩家的绝对状态
//
// 七大区域严格分开：Board / Hand / Deck / Cemetery / Banished / ExArea / CrestArea
// 每个玩家一份，绝不共享。这是「敌方回合涨我方 PP」这类错误的根本防线。
// ============================================================================

public sealed class PlayerState
{
    /// <summary>0 = 先手，1 = 后手。绝对身份，不随视角变化。</summary>
    public int PlayerId { get; init; }

    internal int PendingExtraTurns { get; set; }
    internal int ExtraTurnsStarted { get; set; }

    /// <summary>
    /// 后手补偿用的额外能量点。
    /// 一局两次：第 1~5 回合可用 1 次（Early），第 6 回合起可用 1 次（Late）。
    /// 前 5 回合没用不会累加到第 6 回合，且每回合最多按 1 次。
    /// </summary>
    /// <summary>本局该玩家解锁进化时应获得的初始 EP（标准 2 + 构筑修正）。</summary>
    public int InitialEpToGrant { get; set; } = 2;

    /// <summary>本局该玩家解锁超进化时应获得的初始 SEP（标准 2 + 构筑修正）。</summary>
    public int InitialSepToGrant { get; set; } = 2;

    /// <summary>
    /// 是否已到达该玩家的进化解锁时点并发放过初始 EP。
    ///
    /// 解锁前 EP 恒为 0，且任何「回复进化点」的效果都无效 ——
    /// 光把开局点数改成 0 不够，能力回复照样能加进去。
    /// </summary>
    public bool EpUnlocked { get; set; }

    /// <summary>是否已到达该玩家的超进化解锁时点并发放过初始 SEP。</summary>
    public bool SepUnlocked { get; set; }

    /// <summary>已「真正动用过」额外槽位：前半段（第 1~5 回合）的次数已用掉。</summary>
    public bool UsedEarlyExtraPp { get; set; }

    /// <summary>已「真正动用过」额外槽位：后半段（第 6 回合起）的次数已用掉。</summary>
    public bool UsedLateExtraPp { get; set; }

    /// <summary>本回合是否已「激活」过额外槽位（每回合最多激活 1 次）。</summary>
    public bool UsedExtraPpThisTurn { get; set; }

    /// <summary>
    /// 后手额外能量点的**独立槽位**（0/1），与 pp / max_pp 计数器完全分开。
    /// 激活只写这里；扣费时普通 PP 优先，只有普通 PP 不够支付时才动用本槽位。
    /// 真正动用过的那一刻才把 UsedEarly/UsedLateExtraPp 记为已消耗；
    /// 此后卡牌效果恢复的 PP 不会退还本槽位。
    /// 若本回合激活后从未动用，回合切换时清零，次数仍保留（后续回合可再激活）。
    /// </summary>
    public int BonusPp { get; set; }

    /// <summary>主战者实体（生命值、最大生命值、状态）。</summary>
    public RuntimeEntity Leader { get; set; }

    /// <summary>场上：随从 + 护符，上限 5。</summary>
    public List<RuntimeEntity> Board { get; } = new();

    /// <summary>手牌，上限 9。</summary>
    public List<RuntimeEntity> Hand { get; } = new();

    /// <summary>牌库。</summary>
    public List<RuntimeEntity> Deck { get; } = new();

    /// <summary>墓地。</summary>
    public List<RuntimeEntity> Cemetery { get; } = new();

    /// <summary>放逐区（不算「被破坏」，不触发谢幕曲）。</summary>
    public List<RuntimeEntity> Banished { get; } = new();

    /// <summary>EX 区（暂存 / 消耗区）。</summary>
    public List<RuntimeEntity> ExArea { get; } = new();

    /// <summary>纹章区，上限 5，独立于 Board，不占用场上格子。</summary>
    public List<RuntimeEntity> CrestArea { get; } = new();

    /// <summary>
    /// 融合素材区：被融合吞掉的材料实体停在这里，**不销毁**。
    /// 材料进这里不算离场（不进墓场、不加 shadow、不触发谢幕曲）。
    /// </summary>
    public List<RuntimeEntity> FuseMaterial { get; } = new();

    /// <summary>本局该玩家已使用（打出）过的卡牌定义列表，按打出顺序记录。</summary>
    public List<Ast.CardDef> PlayedThisMatch { get; } = new();

    /// <summary>玩家级计数器：pp / max_pp / ep / sep / shadow / combo / rally / faith / clues …</summary>
    public Dictionary<int, int> Counters { get; } = new();

    /// <summary>本局被破坏的卡快照（供 Reanimate 与「本局被破坏」统计）。</summary>
    public List<EntitySnapshot> DestroyedThisMatch { get; } = new();
    public List<EntitySnapshot> LeftThisMatch { get; } = new();
    internal List<EntitySnapshot> DestroyedDuringOpponentTurn { get; } = new();
    internal List<EntitySnapshot> DestroyedLastOpponentTurn { get; } = new();
    internal int OwnTurnsStarted { get; set; }

    /// <summary>本回合被破坏的卡快照。</summary>
    public List<EntitySnapshot> DestroyedThisTurn { get; } = new();

    /// <summary>本局入场过的卡快照（「本局入场过的随从」类效果）。</summary>
    public List<EntitySnapshot> EnteredThisMatch { get; } = new();

    /// <summary>本局已打出过的卡快照（供按兵种/卡种/卡号/费用统计已使用卡数）。</summary>
    public List<EntitySnapshot> PlayedSnapshotsThisMatch { get; } = new();

    /// <summary>本回合已打出过的卡快照。</summary>
    public List<EntitySnapshot> PlayedSnapshotsThisTurn { get; } = new();

    /// <summary>上个己方回合已打出过的卡快照。</summary>
    public List<EntitySnapshot> PlayedSnapshotsLastOwnTurn { get; } = new();

    /// <summary>本局作为融合素材被融合掉的卡快照。</summary>
    public List<EntitySnapshot> FusedSnapshotsThisMatch { get; } = new();

    /// <summary>本回合被舍弃的手牌快照。</summary>
    public List<EntitySnapshot> DiscardedThisTurn { get; } = new();

    /// <summary>本局被加入牌堆的卡快照。</summary>
    public List<EntitySnapshot> AddedToDeckThisMatch { get; } = new();

    // ---------- 回合内限额 ----------

    /// <summary>本回合是否已手动进化过（每回合限 1 次）。</summary>
    /// <summary>牌组抽空判负。官方：牌组为 0 张时抽牌即失败。</summary>
    public bool LostByDeckOut { get; set; }

    /// <summary>
    /// 主战者血量归零的**不可逆锁存**。一旦置真，后续任何治疗都不能把它奶回来。
    /// 与 LostByDeckOut 同性质：只靠实时判断 Life &lt;= 0 会被效果链里的回血复活（174 号文档 BUG5）。
    /// </summary>
    public bool LostByLifeOut { get; set; }

    /// <summary>牌组底部已有「胜利的卡牌」。</summary>
    public bool HasVictoryCard { get; set; }

    /// <summary>抽空牌组时持有胜利的卡牌 —— 改为胜利。</summary>
    public bool WonByVictoryCard { get; set; }

    /// <summary>公开牌库替换记录（如《深渊之主》替换为启示录牌组）：仅记录公开牌组名、起始 EntityId 与无序定义多重集，绝不暴露洗牌顺序。</summary>
    public string ReplacedDeckName { get; set; }
    public int ReplacedDeckMinEntityId { get; set; }
    public int ReplacedDeckEpoch { get; set; }
    public List<int> ReplacedDeckBaseCardIds { get; } = new();

    /// <summary>上一次观察到的共鸣状态（牌库剩余张数为偶数即为共鸣）。用于判定「由非共鸣转变为共鸣」。</summary>
    public bool WasInResonance { get; set; } = true;

    public bool ManualEvolvedThisTurn { get; set; }

    /// <summary>本回合已启动过的护符（Engage 每回合限 1 次）。</summary>
    public HashSet<int> EngagedEntityIdsThisTurn { get; } = new();

    /// <summary>本回合已融合过的卡。</summary>
    public HashSet<int> FusedEntityIdsThisTurn { get; } = new();

    // ---------- 区域容量 ----------

    internal void CopyMetadataAndSnapshotsFrom(PlayerState src)
    {
        PendingExtraTurns = src.PendingExtraTurns;
        ExtraTurnsStarted = src.ExtraTurnsStarted;
        InitialEpToGrant = src.InitialEpToGrant;
        InitialSepToGrant = src.InitialSepToGrant;
        EpUnlocked = src.EpUnlocked;
        SepUnlocked = src.SepUnlocked;
        UsedEarlyExtraPp = src.UsedEarlyExtraPp;
        UsedLateExtraPp = src.UsedLateExtraPp;
        UsedExtraPpThisTurn = src.UsedExtraPpThisTurn;
        BonusPp = src.BonusPp;
        OwnTurnsStarted = src.OwnTurnsStarted;
        LostByDeckOut = src.LostByDeckOut;
        LostByLifeOut = src.LostByLifeOut;
        HasVictoryCard = src.HasVictoryCard;
        WonByVictoryCard = src.WonByVictoryCard;
        ReplacedDeckName = src.ReplacedDeckName;
        ReplacedDeckMinEntityId = src.ReplacedDeckMinEntityId;
        ReplacedDeckEpoch = src.ReplacedDeckEpoch;
        ReplacedDeckBaseCardIds.Clear();
        ReplacedDeckBaseCardIds.AddRange(src.ReplacedDeckBaseCardIds);
        WasInResonance = src.WasInResonance;
        ManualEvolvedThisTurn = src.ManualEvolvedThisTurn;

        Counters.Clear();
        foreach (var kv in src.Counters) Counters[kv.Key] = kv.Value;

        PlayedThisMatch.Clear();
        PlayedThisMatch.AddRange(src.PlayedThisMatch);

        DestroyedThisMatch.Clear();
        DestroyedThisMatch.AddRange(src.DestroyedThisMatch);
        LeftThisMatch.Clear();
        LeftThisMatch.AddRange(src.LeftThisMatch);
        DestroyedDuringOpponentTurn.Clear();
        DestroyedDuringOpponentTurn.AddRange(src.DestroyedDuringOpponentTurn);
        DestroyedLastOpponentTurn.Clear();
        DestroyedLastOpponentTurn.AddRange(src.DestroyedLastOpponentTurn);
        DestroyedThisTurn.Clear();
        DestroyedThisTurn.AddRange(src.DestroyedThisTurn);
        EnteredThisMatch.Clear();
        EnteredThisMatch.AddRange(src.EnteredThisMatch);
        PlayedSnapshotsThisMatch.Clear();
        PlayedSnapshotsThisMatch.AddRange(src.PlayedSnapshotsThisMatch);
        PlayedSnapshotsThisTurn.Clear();
        PlayedSnapshotsThisTurn.AddRange(src.PlayedSnapshotsThisTurn);
        PlayedSnapshotsLastOwnTurn.Clear();
        PlayedSnapshotsLastOwnTurn.AddRange(src.PlayedSnapshotsLastOwnTurn);
        FusedSnapshotsThisMatch.Clear();
        FusedSnapshotsThisMatch.AddRange(src.FusedSnapshotsThisMatch);
        DiscardedThisTurn.Clear();
        DiscardedThisTurn.AddRange(src.DiscardedThisTurn);
        AddedToDeckThisMatch.Clear();
        AddedToDeckThisMatch.AddRange(src.AddedToDeckThisMatch);

        EngagedEntityIdsThisTurn.Clear();
        foreach (var id in src.EngagedEntityIdsThisTurn) EngagedEntityIdsThisTurn.Add(id);
        FusedEntityIdsThisTurn.Clear();
        foreach (var id in src.FusedEntityIdsThisTurn) FusedEntityIdsThisTurn.Add(id);
    }

    public const int MaxBoard = 5;
    public const int MaxHand = 9;
    public const int MaxCrest = 5;

    /// <summary>按区域取容器。ZoneRef 与容器的唯一映射点。</summary>
    public List<RuntimeEntity> Zone(ZoneRef z) => z switch
    {
        ZoneRef.Board => Board,
        ZoneRef.Hand => Hand,
        ZoneRef.Deck => Deck,
        ZoneRef.Cemetery => Cemetery,
        ZoneRef.Banished => Banished,
        ZoneRef.ExArea => ExArea,
        ZoneRef.CrestArea => CrestArea,
        ZoneRef.FuseMaterial => FuseMaterial,
        _ => null,
    };

    /// <summary>该区域的容量上限（-1 表示不限）。</summary>
    public static int Capacity(ZoneRef z) => z switch
    {
        ZoneRef.Board => MaxBoard,
        ZoneRef.Hand => MaxHand,
        ZoneRef.CrestArea => MaxCrest,
        _ => -1,
    };
}
````

## `game/src/KernelV3/Battle/MatchRunner.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

// ============================================================================
// 对局流程（Match Runner）—— 76-c 第 2.1 节。
//
// 之前只有零组件：BattleState / TurnRunner / CombatResolver。
// 没有东西负责「开局 → 换牌 → 回合循环 → 胜负」，后果是：
//   · 主战者从来没被创建，Leader 一直是 null，
//     Winner() 的「主战者生命归零判负」永远不触发
//   · 牌组从来没被初始化，SetupFaith() 扫不到任何东西
//   · 先后手、起手 4 张、换牌、洗牌 全部缺失
// ============================================================================

public enum MatchPhase
{
    NotStarted = 0,
    Mulligan,
    Playing,
    Finished,
}

public sealed partial class MatchRunner
{
    /// <summary>主战者卡 ID 偏移量，避免与真实卡冲突。</summary>
    public const int LeaderCardIdBase = 990000;

    private readonly BattleState _state;
    private readonly GameSchema _schema;
    private readonly TurnRunner _turns;
    private readonly CardVm _vm;

    /// <summary>发动前预选会话；null 表示不在预选中。</summary>
    private PreActionSession _preAction;
    private int _preActionChoiceId = int.MinValue;
    private readonly CombatResolver _combat;

    public MatchRunner(BattleState state, GameSchema schema = null)
    {
        _state = state ?? throw new ArgumentNullException(nameof(state));
        _schema = schema ?? state.Schema;
        _turns = new TurnRunner(_state, _schema);
        _combat = new CombatResolver(_state, _schema);
        _vm = new CardVm(_state);
    }

    public MatchPhase Phase { get; private set; } = MatchPhase.NotStarted;

    /// <summary>
    /// 在主阶段空闲克隆状态上附着全新的 MatchRunner（同步复制本回合已消耗的触发限次计数）。
    /// 严禁在 sourceRunner.IsWaitingForInput 为真时调用。
    /// </summary>
    public static MatchRunner AttachPlaying(BattleState clonedState, MatchRunner sourceRunner = null)
    {
        if (sourceRunner != null && sourceRunner.IsWaitingForInput)
            throw new InvalidOperationException("禁止在存在未决选择（IsWaitingForInput）的挂起态附着克隆运行器。");
        var runner = new MatchRunner(clonedState) { Phase = MatchPhase.Playing };
        if (sourceRunner != null)
            runner._vm.CopyIdleStateFrom(sourceRunner._vm);
        else
            runner._vm.CurrentTurnOwner = clonedState.ActivePlayer;
        return runner;
    }
    public int ActivePlayer => _state.ActivePlayer;
    public int TurnNumber => _state.PlayerTurnNumber(_state.ActivePlayer);

    /// <summary>胜负：0/1 胜方，-1 未结束，-2 平局。</summary>
    public int Winner() => _turns.Winner();

    // ---------------------------------------------------------------- 开局

    /// <summary>
    /// 开局（R-2.1）：
    ///   1. 双方主战者 Life = MaxLife = 20，pp = max_pp = 0，ep = sep = 2
    ///   2. 建牌组并洗牌
    ///   3. 扫描信仰（拥有信仰能力的卡 → 纹章区生成信仰实体）
    ///   4. 双方各抽 4 张起手
    /// 完成后停在 Mulligan 阶段，等待 ConfirmMulligan()。
    /// </summary>
    /// <summary>
    /// 用「双方各自的生效规则」开局 —— 支持非对称（如一方带 +10 血构筑卡）。
    ///
    /// 与 Start 的区别：主战者生命、起手抽牌、初始进化点都按**每一方自己**的
    /// EffectiveDeckProfile 设置，而不是共用一份全局规则。
    /// </summary>
    public void StartWithProfiles(
        int firstPlayer,
        Packs.ConstructedDeck deck0, Packs.EffectiveDeckProfile prof0,
        Packs.ConstructedDeck deck1, Packs.EffectiveDeckProfile prof1)
    {
        if (firstPlayer is not (0 or 1))
            throw new ArgumentOutOfRangeException(nameof(firstPlayer));
        if (deck0 == null || deck1 == null)
            throw new ArgumentNullException("构筑不能为空");
        if (prof0 == null || prof1 == null)
            throw new ArgumentNullException("生效规则不能为空");
        if (!prof0.IsValid)
            throw new InvalidOperationException("玩家 0 构筑不合法：" + string.Join("; ", prof0.Errors));
        if (!prof1.IsValid)
            throw new InvalidOperationException("玩家 1 构筑不合法：" + string.Join("; ", prof1.Errors));

        _state.FirstPlayer = firstPlayer;
        _state.ActivePlayer = firstPlayer;
        _state.ResetTurnProgress();

        // 内置衍生卡必须先就位，否则效果召唤 Fairy / 神器会造出 Def == null 的空壳。
        _state.RegisterBuiltinTokens();

        CreateLeader(0, prof0.LeaderInitialLife, prof0.LeaderMaxLife, deck0.LeaderClan);
        CreateLeader(1, prof1.LeaderInitialLife, prof1.LeaderMaxLife, deck1.LeaderClan);

        InitCountersWithBonus(0, prof0, _schema);
        InitCountersWithBonus(1, prof1, _schema);

        FillDeck(0, deck0.ExpandToCardIds());
        FillDeck(1, deck1.ExpandToCardIds());
        ShuffleDeck(0);
        ShuffleDeck(1);

        _state.SetupFaith();

        _state.DrawCards(0, Math.Max(0, prof0.StartingHandSize));
        _state.DrawCards(1, Math.Max(0, prof1.StartingHandSize));

        Phase = MatchPhase.Mulligan;

        _state.EmitEvent(new VmEvent { Kind = CoreEvent.BattleStart });
        _vm?.StepUntilBlocked();
    }

    /// <summary>按某一方的生效规则初始化计数器（含 EP/SEP 增量）。</summary>
    private void InitCountersWithBonus(int playerId, Packs.EffectiveDeckProfile prof, GameSchema schema)
    {
        var rules = _state.Rules;
        _state.WriteCounter(playerId, schema.Counter("pp"), 0);
        _state.WriteCounter(playerId, schema.Counter("max_pp"), rules.InitialMaxPp);
        int targetEp = Math.Max(0, rules.InitialEp(playerId, _state.FirstPlayer) + prof.InitialEpBonus);
        int targetSep = rules.SuperEvolutionEnabled
            ? Math.Max(0, rules.InitialSep(playerId, _state.FirstPlayer) + prof.InitialSepBonus) : 0;

        // 先拓宽上限再写：WriteCounter 会按 CounterLimits 钳制，
        // 而 BattleState 构造时把 ep/sep 上限设成了 MaxEpCap(=2)。
        // 不拓宽的话 deck_mod ep(+1) 写进去当场被钳回 2 —— 构筑卡 100% 失效。
        if (schema.CounterLimits.TryGetValue("ep", out var epLim) && targetEp > epLim.max)
            schema.CounterLimits["ep"] = (epLim.min, targetEp);
        if (schema.CounterLimits.TryGetValue("sep", out var sepLim) && targetSep > sepLim.max)
            schema.CounterLimits["sep"] = (sepLim.min, targetSep);

        // 记下「解锁时该发多少」，但开局一律置 0：
        // 原版规则里解锁前 EP/SEP 恒为 0，任何能力都无法提前获得。
        var p0 = _state.Players[playerId];
        p0.InitialEpToGrant = targetEp;
        p0.InitialSepToGrant = targetSep;
        p0.EpUnlocked = false;
        p0.SepUnlocked = false;
        _state.Players[playerId].Counters[schema.Counter("ep").Id] = 0;
        _state.Players[playerId].Counters[schema.Counter("sep").Id] = 0;
        _state.WriteCounter(playerId, schema.Counter("shadow"), 0);
        _state.WriteCounter(playerId, schema.Counter("combo"), 0);
        _state.WriteCounter(playerId, schema.Counter("rally"), 0);
        _state.WriteCounter(playerId, schema.Counter("evolve_count"), 0);
        InitPoolCounters(playerId, schema);
    }

    /// <summary>
    /// 用「局外构筑 + 卡池环境」开局。
    ///
    /// 构筑在这里被**展开**成卡号序列，再由 FillDeck 生成局内的 40 个实体 ——
    /// 此后无论洗牌、塞衍生卡、换整副牌库，改的都是 PlayerState.Deck，
    /// 局外那份构筑一字不动。
    /// </summary>
    public void StartWithConstructedDecks(
        Packs.CardPoolRuntime pool, int firstPlayer,
        Packs.ConstructedDeck deck0, Packs.ConstructedDeck deck1)
    {
        if (pool == null) throw new ArgumentNullException(nameof(pool));

        // 必须走 DeckRuleResolver 算出各自的生效规则 ——
        // 直接用 pool.Rules 会忽略牌组里的 DeckBuildModifier，
        // 「扩容 +20」「主战者生命 +10」「额外职业」全部不生效。
        var view = pool.ToCardPoolView();
        var prof0 = Packs.DeckRuleResolver.ResolveAndValidate(deck0, view);
        var prof1 = Packs.DeckRuleResolver.ResolveAndValidate(deck1, view);

        if (!prof0.IsValid || !prof1.IsValid)
        {
            var all = new List<string>(prof0.Errors);
            all.AddRange(prof1.Errors);
            throw new InvalidOperationException("构筑不合法：" + string.Join("; ", all));
        }

        // 本卡池的具名牌组表必须挂上，否则「替换为启示录牌组」会找不到定义。
        // 外部可能用裸 new BattleState() 建 runner —— 这里补挂卡池视图与卡片，
        // 否则发现类效果会因为 state.Pool == null 而恒为空。
        _state.Pool ??= view;
        foreach (var c in pool.AllCards.Values) _state.RegisterCard(c);

        _state.DeckDefs = pool.DeckDefs ?? _state.DeckDefs;
        // 转发给 StartWithProfiles：两个入口共用同一条开局路径才不会漂移。
        StartWithProfiles(firstPlayer, deck0, prof0, deck1, prof1);
    }

    public void Start(int firstPlayer, IReadOnlyList<int> deck0, IReadOnlyList<int> deck1,
                      int leaderLife = 20)
    {
        if (firstPlayer is not (0 or 1))
            throw new ArgumentOutOfRangeException(nameof(firstPlayer));

        _state.FirstPlayer = firstPlayer;
        _state.ActivePlayer = firstPlayer;
        _state.ResetTurnProgress();

        // 内置衍生卡必须先就位：效果召唤 Fairy / 神器、换 Apocalypse 牌库、
        // 生成土之印与线索护符都要读 CardDef，缺一个就会造出 Def == null 的空壳。
        _state.RegisterBuiltinTokens();

        // 主战者初始生命：显式传入的 leaderLife 优先，否则用规则里的值。
        int life = leaderLife > 0 ? leaderLife : _state.Rules.LeaderInitialLife;
        int maxLife = Math.Max(life, _state.Rules.LeaderMaxLife);
        CreateLeader(0, life, maxLife);
        CreateLeader(1, life, maxLife);

        InitCounters(0);
        InitCounters(1);

        FillDeck(0, deck0);
        FillDeck(1, deck1);
        ShuffleDeck(0);
        ShuffleDeck(1);

        // 信仰必须在抽牌之前生成（它扫牌组内容）
        _state.SetupFaith();

        _state.DrawCards(0, _state.Rules.StartingHandSize);
        _state.DrawCards(1, _state.Rules.StartingHandSize);

        Phase = MatchPhase.Mulligan;

        // 对局开始事件。「At the start of the match」类能力靠它。
        // 放在最后发：此时双方主战者、计数器、牌库、信仰都已就位，
        // 监听方读到的是一副完整的开局状态。
        _state.EmitEvent(new VmEvent { Kind = CoreEvent.BattleStart });
        _vm?.StepUntilBlocked();
    }

    private void CreateLeader(int playerId, int life) => CreateLeader(playerId, life, life);

    /// <summary>建主战者：初始生命与生命上限分开指定（构筑卡可以只加其一）。</summary>
    private void CreateLeader(int playerId, int life, int maxLife, string leaderClan = null)
    {
        int cardId = LeaderCardIdBase + playerId;
        if (_state.CardDefOf(cardId) == null)
        {
            _state.RegisterCard(new CardDef
            {
                CardId = cardId,
                Name = "Leader" + playerId,
                Kind = CardKind.Leader,
                BaseLife = life,
                BaseAttack = 0,
                BaseCost = 0,
                // 主战者的职业要写进 Def：『发现本职业卡牌』(clan: self)
                // 是靠读我方主战者的 Clan 来判定的。
                Clan = string.IsNullOrEmpty(leaderClan)
                    ? SymbolId<ClanTag>.Invalid : _schema.Clan(leaderClan),
            });
        }
        var e = _state.CreateEntity(cardId, ZoneRef.Leader, playerId);
        e.Life = life;
        // 上限必须取 maxLife：只写 life 会把「初始 20、上限 30」的自定义规则压成 20。
        e.MaxLife = Math.Max(life, maxLife);
        _state.Players[playerId].Leader = e;
    }

    private void InitCounters(int playerId)
    {
        // 初始各项走规则集：DIY 卡池可以给不同的起始能量/进化点。
        var rules = _state.Rules;
        _state.WriteCounter(playerId, _schema.Counter("pp"), 0);
        _state.WriteCounter(playerId, _schema.Counter("max_pp"), rules.InitialMaxPp);
        // 同上：记下解锁时的发放量，开局置 0。
        var p1 = _state.Players[playerId];
        p1.InitialEpToGrant = rules.InitialEp(playerId, _state.FirstPlayer);
        p1.InitialSepToGrant = rules.InitialSep(playerId, _state.FirstPlayer);
        p1.EpUnlocked = false;
        p1.SepUnlocked = false;
        _state.Players[playerId].Counters[_schema.Counter("ep").Id] = 0;
        _state.Players[playerId].Counters[_schema.Counter("sep").Id] = 0;
        _state.WriteCounter(playerId, _schema.Counter("shadow"), 0);
        _state.WriteCounter(playerId, _schema.Counter("combo"), 0);
        _state.WriteCounter(playerId, _schema.Counter("rally"), 0);
        _state.WriteCounter(playerId, _schema.Counter("evolve_count"), 0);
        InitPoolCounters(playerId, _schema);
    }


    /// <summary>
    /// 按卡池配置写入自定义主战者计数器的初始值（165 续·专题二）。
    ///
    /// 少了这一步，卡池里定义的计数器开局是 0 而不是 Initial，
    /// 玩家在卡池管理器里填的初值永远不生效，且没有任何提示。
    /// 内置计数器由上面几行逐个写死，这里只处理卡池自定义的那批。
    /// </summary>
    private void InitPoolCounters(int playerId, GameSchema schema)
    {
        var defs = _state.PoolCounterDefs;
        if (defs == null || defs.Count == 0) return;
        foreach (var ctrDef in defs)
        {
            if (ctrDef == null || ctrDef.IsBuiltin || string.IsNullOrWhiteSpace(ctrDef.Name)) continue;
            var key = schema.Counter(ctrDef.Name);
            if (!key.IsValid) continue;
            _state.WriteCounter(playerId, key, ctrDef.Initial);

            // 把自定义计数器的事件驱动规则挂到该玩家名下（179 号文档 C6 环节 2）。
            // CardVm.FlushNextTrigger 会直接扫双方 Leader 承载的计数器能力，
            // 因此玩家空场时这些规则同样生效。
            foreach (var ab in ctrDef.RulesAbilities ?? Array.Empty<Ast.AbilityDef>())
                if (ab != null) _state.GrantPoolCounterRule(playerId, key, ab);
        }
    }

    private void FillDeck(int playerId, IReadOnlyList<int> cardIds)
    {
        if (cardIds == null) return;
        foreach (var id in cardIds)
            _state.SpawnCard(id, ZoneRef.Deck, playerId);
    }

    /// <summary>Fisher-Yates：用世界随机源，联机时由服务端播种保证可复现。</summary>
    private void ShuffleDeck(int playerId)
    {
        var deck = _state.Players[playerId].Deck;
        for (int i = deck.Count - 1; i > 0; i--)
        {
            int j = _state.Rng.Next(i + 1);
            (deck[i], deck[j]) = (deck[j], deck[i]);
        }
    }

    // ---------------------------------------------------------------- 换牌

    /// <summary>
    /// 换牌（R-2.1 第 3 步）：先抽等量新牌，再把换掉的牌洗回牌组。
    /// 两人都换完后调 ConfirmMulligan()。
    /// </summary>
    public void Mulligan(int playerId, IReadOnlyList<RuntimeEntity> returning)
    {
        if (Phase != MatchPhase.Mulligan) return;
        if (returning == null || returning.Count == 0) return;

        var p = _state.Players[playerId];
        var back = new List<RuntimeEntity>();

        foreach (var e in returning)
        {
            if (e == null || !p.Hand.Contains(e)) continue;
            p.Hand.Remove(e);
            back.Add(e);
        }
        if (back.Count == 0) return;

        // 若牌库张数不足换牌数，先洗回再抽，避免手牌被换空。
        if (p.Deck.Count < back.Count)
        {
            foreach (var e in back)
            {
                e.Zone = ZoneRef.Deck;
                e.EntrySerial++;
                p.Deck.Add(e);
            }
            ShuffleDeck(playerId);
            _state.DrawCards(playerId, back.Count);
            return;
        }

        _state.DrawCards(playerId, back.Count);

        foreach (var e in back)
        {
            e.Zone = ZoneRef.Deck;
            e.EntrySerial++;
            p.Deck.Add(e);
        }
        ShuffleDeck(playerId);
    }

    /// <summary>两人换牌均完成后进入对局，并执行先手的第 1 回合。</summary>
    public void ConfirmMulligan()
    {
        if (Phase != MatchPhase.Mulligan) return;
        Phase = MatchPhase.Playing;
        _turns.StartTurn(_state.ActivePlayer, _vm);
        DrainVm();
        CheckFinished();
    }

    // ---------------------------------------------------------------- 对局循环

    /// <summary>
    /// 结算当前回合结束后，开启额外回合或交给对手。
    ///
    /// 关键：回合末能力可能弹出手选目标（TurnEnd 挂起）。此时**绝不能**
    /// 同步往下开对手回合 —— 那会在玩家的选择还没消解时就把 ActivePlayer
    /// 改掉、给对手涨费、把对手的回合初触发器塞进队列。
    /// 开下一回合的动作必须排进续体，等这批事件彻底结算完再执行。
    /// </summary>
    public void EndTurn()
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return;


        int cur = _state.ActivePlayer;
        _turns.EndTurn(cur, _vm);
        if (CheckFinished()) return;

        _vm.EnqueueContinuation(() =>
        {
            if (CheckFinished()) return;
            _turns.StartNextTurn(_vm);
        });
        DrainVm();
        CheckFinished();
    }

    private bool CheckFinished()
    {
        if (_turns.Winner() == -1) return false;
        Phase = MatchPhase.Finished;
        return true;
    }

    // ---------------------------------------------------------------- 交互状态

    public BattleState State => _state;
    public CardVm Vm => _vm;
    public TurnRunner Turns => _turns;
    public CombatResolver Combat => _combat;

    /// <summary>当前挂起的选择（无挂起时为 null）。</summary>
    /// <summary>当前挂起的选择：预选优先，其次才是 VM 结算中的挂起。</summary>
    public PendingChoice PendingChoice => _preAction?.CurrentPrompt ?? _vm?.Pending;

    /// <summary>
    /// 是否在等玩家输入。
    ///
    /// 预选阶段由 MatchRunner 自己持有会话，**完全不碰 _vm.Pending** ——
    /// 因为 Block() 会重建 PendingChoice，外部设进去的值会被覆盖。
    /// </summary>
    public bool IsWaitingForInput
        => _preAction != null || (_vm != null && _vm.Pending != null);

    /// <summary>当前的发动前预选会话；null 表示不在预选中。</summary>
    public PreActionSession PreAction => _preAction;

    /// <summary>
    /// 取消发动前预选：卡退回手牌，PP/EP 零消耗。
    /// 结算中必选（已抽牌/已发现）不允许取消。
    /// </summary>
    public bool CancelPendingChoice()
    {
        if (_preAction == null) return false;
        _preAction = null;
        return true;
    }

    /// <summary>
    /// 自动选择策略。
    ///
    /// 为 null（默认）时，挂起后必须由外部调用 SubmitChoice —— UI 走这条路径。
    /// 非 null 时 DrainVm 会自己完成选择并继续推进，供自动化回归与 Bot 对战使用。
    /// </summary>
    public IChoicePolicy AutoChoicePolicy { get; set; }

    /// <summary>把 VM 推到「完成」或「需要外部输入」为止；有策略时自动消解挂起。</summary>
    private void DrainVm()
    {
        int guard = 0;
        while (true)
        {
            // 发动前预选阶段：没有自动策略就停下等 UI；
            // 有策略（Bot / 回归）就自动答完并提交，否则整局会卡死在预选上。
            if (_preAction != null && _preAction.CurrentPrompt != null)
            {
                if (AutoChoicePolicy == null) return;
                if (++guard > 500) throw new InvalidOperationException("自动预选死循环");
                var autoChosen = AutoChoicePolicy.Select(_state, _preAction.CurrentPrompt);
                SubmitPreActionChoice(autoChosen);
                continue;
            }

            var status = _vm.StepUntilBlocked();
            if (CheckFinished()) return;
            if (status != VmStatus.WaitingForInput || _vm.Pending == null) return;
            if (AutoChoicePolicy == null) return;   // 交给外部
            if (++guard > 500) throw new InvalidOperationException("自动选择死循环");
            var chosen = AutoChoicePolicy.Select(_state, _vm.Pending);
            _vm.SubmitChoice(_vm.Pending.ChoiceId, chosen);
        }
    }

    /// <summary>外部提交一次选择，然后继续推进。</summary>
    public bool SubmitChoice(int choiceId, IReadOnlyList<int> selectedIds)
    {
        // 发动前预选：答案交给会话，卡还没上场、VM 还没开始跑。
        if (_preAction != null)
        {
            if (_preAction.CurrentPrompt?.ChoiceId != choiceId) return false;
            return SubmitPreActionChoice(selectedIds) && !CheckFinished();
        }

        if (_vm.Pending == null || _vm.Pending.ChoiceId != choiceId) return false;
        _vm.SubmitChoice(choiceId, selectedIds);
        DrainVm();
        return !CheckFinished();
    }

    // ---------------------------------------------------------------- 操作代理

    // 所有主动操作都先过一道「有挂起就不许动」的闸门。
    // 缺这道闸门，调用方可以在选择框还没消解时插入别的动作，
    // 于是同一个玩家的两个动作交错执行，状态机彻底乱掉。

    public bool PlayCard(RuntimeEntity card)
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return false;

        // 先校验这次出牌本身合法，再做预选 ——
        // 否则只有 1 费时把 8 费带指向入场曲的随从拖出来，
        // 也会进入瞄准预选，选完目标才因费用不足打不出。
        if (!_turns.CanPlayCard(_state.ActivePlayer, card, out _)) return false;

        var variants = _turns.LegalPlayVariants(_state.ActivePlayer, card);
        if (variants is { Count: > 0 })
        {
            _preAction = new PreActionSession
            {
                ActionKind = PlayerActionKind.PlayCard, PlayerId = card.PlayerId, Subject = card, AwaitingPlayVariant = true,
                CurrentPrompt = new PendingChoice
                {
                    ChoiceId = NextPreActionChoiceId(), Kind = ChoiceKind.PlayVariant, Player = ZoneScope.Self, PlayerId = card.PlayerId,
                    Candidates = variants.Select(v => v.CardId).ToArray(),
                    CanCancel = true, Prompt = "选择这张牌要打出的形态",
                },
            };
        }
        else if (!TryStartPreAction(PlayerActionKind.PlayCard, card)) return false;
        if (_preAction != null)
        {
            // 已挂起等预选。Bot / 回归设了自动策略时，这里要顺手把它答完，
            // 否则调用方看到「有挂起」就停手，整局卡死在预选上。
            DrainVm();
            return true;
        }

        bool ok = _turns.PlayCard(_state.ActivePlayer, card, _vm);
        DrainVm();
        return ok;
    }

    /// <summary>
    /// 尝试为一次主动操作发起预选。
    ///
    /// 返回 false 表示这张卡根本没有前置必选，调用方按常规流程继续；
    /// 返回 true 表示答案已备齐（或没有必选），可以提交。
    /// 发起后若 _preAction 非空，说明正在等玩家选，本次操作挂起。
    /// </summary>
    private bool TryStartPreAction(PlayerActionKind kind, RuntimeEntity subject)
    {
        if (subject?.Def?.Abilities == null) return true;

        var probe = PreChoiceInspector.Inspect(_state, subject, kind,
                                               Array.Empty<IReadOnlyList<int>>());
        if (probe.Prompt == null) return true;   // 没有前置必选

        _preAction = new PreActionSession
        {
            ActionKind = kind,
            PlayerId = subject.PlayerId,
            Subject = subject,
            CurrentPrompt = probe.Prompt with { ChoiceId = NextPreActionChoiceId() },
        };
        return true;
    }

    /// <summary>
    /// 提交一次预选答案。
    ///
    /// 答完的答案写进**发起操作那张卡**的 PreCommittedChoices，
    /// 再真正执行出牌/进化；CardVm 在 StepUntilBlocked 里遇到挂起时会
    /// 从作用域上的同一队列里取值当场消解，不再二次弹窗。
    /// </summary>
    public bool SubmitPreActionChoice(IReadOnlyList<int> chosen)
    {
        if (_preAction?.CurrentPrompt is not { } prompt) return false;
        int count = chosen?.Count ?? 0;
        if (count < prompt.MinSelect || count > prompt.MaxSelect
            || (count > 0 && (chosen.Distinct().Count() != count || chosen.Any(id => !prompt.Candidates.Contains(id))))) return false;
        var session = _preAction;
        if (session.AwaitingPlayVariant)
        {
            session.PlayVariantId = chosen[0];
            session.AwaitingPlayVariant = false;
        }
        else session.Answers.Add(chosen ?? Array.Empty<int>());

        var variant = session.PlayVariantId == 0 ? null : _state.CardDefOf(session.PlayVariantId);
        var quote = variant == null ? ((int Cost, int EnhanceTier)?)null
            : _turns.PlayCost(session.PlayerId, session.Subject);
        var again = TurnRunner.PreviewPlayVariant(session.Subject, variant,
            () => PreChoiceInspector.Inspect(_state, session.Subject, session.ActionKind, session.Answers, quote));
        if (again.Prompt != null)
        {
            session.CurrentPrompt = again.Prompt with { ChoiceId = NextPreActionChoiceId() };
            return true;   // 还有下一处必选
        }

        _preAction = null;

        // 答案交给发起操作的那张卡
        session.Subject.PreCommittedChoices = new Queue<IReadOnlyList<int>>();
        foreach (var a in session.Answers)
            session.Subject.PreCommittedChoices.Enqueue(a);

        bool ok;
        switch (session.ActionKind)
        {
            case PlayerActionKind.Evolve:
                ok = _turns.Evolve(session.PlayerId, session.Subject, false, _vm);
                break;
            case PlayerActionKind.SuperEvolve:
                ok = _turns.Evolve(session.PlayerId, session.Subject, true, _vm);
                break;
            case PlayerActionKind.EngageAmulet:
                ok = _turns.EngageAmulet(session.PlayerId, session.Subject, _vm);
                break;
            default:
                ok = _turns.PlayCard(session.PlayerId, session.Subject, _vm, session.PlayVariantId);
                break;
        }
        DrainVm();
        return ok;
    }

    private int NextPreActionChoiceId() => _preActionChoiceId++;

    public bool Evolve(RuntimeEntity e, bool super)
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return false;

        // 先校验这次进化本身合法，再做预选 ——
        // 否则 EP 不够的随从也会弹预选框。
        bool can = super ? _turns.CanSuperEvolve(_state.ActivePlayer, e)
                         : _turns.CanEvolve(_state.ActivePlayer, e);
        if (!can || e == null || e.Zone != ZoneRef.Board
            || e.PlayerId != _state.ActivePlayer || e.IsEvolved) return false;

        // 「进化时：选择 1 个随从破坏」也要先选后进化，与出牌同理。
        var actKind = super ? PlayerActionKind.SuperEvolve : PlayerActionKind.Evolve;
        if (!TryStartPreAction(actKind, e)) return false;
        if (_preAction != null) { DrainVm(); return true; }

        bool ok = _turns.Evolve(_state.ActivePlayer, e, super, _vm);
        DrainVm();
        return ok;
    }

    public bool EngageAmulet(RuntimeEntity a, int cost)
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return false;
        bool ok = _turns.EngageAmulet(_state.ActivePlayer, a, cost, _vm);
        DrainVm();
        return ok;
    }

    /// <summary>以卡面声明的启动费启动护符。</summary>
    public bool EngageAmulet(RuntimeEntity a)
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return false;

        // 费用不够就不该弹预选框。
        if (_turns.CanEngageAmulet(_state.ActivePlayer, a, out _) == false) return false;

        // 启动式能力的指向性同样要「先选后启动」。
        if (!TryStartPreAction(PlayerActionKind.EngageAmulet, a)) return false;
        if (_preAction != null) { DrainVm(); return true; }

        bool ok = _turns.EngageAmulet(_state.ActivePlayer, a, _vm);
        DrainVm();
        return ok;
    }

    public bool FuseCards(RuntimeEntity b, IReadOnlyList<RuntimeEntity> m)
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return false;
        bool ok = _turns.FuseCards(_state.ActivePlayer, b, m, _vm);
        DrainVm();
        return ok;
    }


    // ---------------------------------------------------------------- 手牌呈现状态（转发 TurnRunner）

    /// <summary>计算一张手牌在当前 PP 下的显示费用与可打出模式（决定手牌光圈）。</summary>
    public (TurnRunner.HandPlayMode Mode, int DisplayCost) EvaluateHandCardPresentation(
        int playerId, Vm.RuntimeEntity card, bool isMyActiveTurn)
        => _turns.EvaluateHandCardPresentation(playerId, card, isMyActiveTurn);

    public bool UseExtraPp()
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return false;
        bool ok = _turns.UseExtraPp(_state.ActivePlayer);
        DrainVm();
        return ok;
    }

    public void Attack(RuntimeEntity attacker, RuntimeEntity defender)
    {
        if (Phase != MatchPhase.Playing || IsWaitingForInput) return;
        _combat.ExecuteCombat(attacker, defender, _vm);
        DrainVm();
    }

    // ---------------------------------------------------------------- 合法动作枚举

    /// <summary>
    /// 枚举当前回合玩家的全部合法操作（76-c 2.3 的六类主阶段动作）。
    ///
    /// 有挂起选择时返回空列表：必须先消解选择，才谈得上「下一步能做什么」。
    /// 这是后端能自己跑完整对局的前提 —— 没有它，Bot 无处下手。
    /// </summary>
    public List<PlayerAction> GetLegalActions()
    {
        var list = new List<PlayerAction>();
        if (Phase != MatchPhase.Playing) return list;
        if (IsWaitingForInput) return list;

        int p = _state.ActivePlayer;
        var me = _state.Players[p];
        var foe = _state.Players[1 - p];

        // 1. 出牌
        foreach (var card in me.Hand.ToList())
        {
            if (card?.Def == null) continue;
            if (_turns.CanPlayCard(p, card, out _))
                list.Add(new PlayerAction { Kind = PlayerActionKind.PlayCard, Subject = card });
        }

        // 2. 启动护符
        foreach (var a in me.Board.ToList())
        {
            if (a?.Def == null) continue;
            if (_turns.CanEngageAmulet(p, a, out _))
                list.Add(new PlayerAction { Kind = PlayerActionKind.EngageAmulet, Subject = a });
        }

        // 3. 融合：主体 × 每张可用材料各产出一条（单选材料，够覆盖绝大多数卡）
        foreach (var b in me.Hand.ToList())
        {
            if (b?.Def == null || !b.Def.HasFuse) continue;
            foreach (var m in me.Hand.ToList())
            {
                if (ReferenceEquals(m, b)) continue;
                if (!_turns.CanFuseCards(p, b, new[] { m }, out _)) continue;
                list.Add(new PlayerAction
                {
                    Kind = PlayerActionKind.FuseCards,
                    Subject = b,
                    Materials = new[] { m },
                });
            }
        }

        // 4. 进化 / 超进化
        // 必须**逐个随从**调用带 unit 的重载。
        // 用无参版做外层开关的话，玩家 EP = 0 时整块被跳过 ——
        // 哪怕随从拿到了 free_evolve，界面上也不会出现进化按钮。
        foreach (var e in me.Board.ToList())
        {
            if (e?.Def == null || e.Def.Kind != Ast.CardKind.Follower) continue;
            if (e.IsEvolved) continue;
            if (_turns.CanEvolve(p, e))
                list.Add(new PlayerAction { Kind = PlayerActionKind.Evolve, Subject = e });
            if (_turns.CanSuperEvolve(p, e))
                list.Add(new PlayerAction { Kind = PlayerActionKind.SuperEvolve, Subject = e });
        }

        // 5. 额外能量点
        if (_turns.CanUseExtraPp(p))
            list.Add(new PlayerAction { Kind = PlayerActionKind.UseExtraPp });

        // 6. 攻击
        foreach (var atk in me.Board.ToList())
        {
            if (atk?.Def == null || atk.Def.Kind != Ast.CardKind.Follower) continue;
            foreach (var def in foe.Board.ToList())
            {
                if (def?.Def == null) continue;
                if (_combat.CanAttack(atk, def, out _))
                    list.Add(new PlayerAction { Kind = PlayerActionKind.Attack, Subject = atk, Target = def });
            }
            if (foe.Leader != null && _combat.CanAttack(atk, foe.Leader, out _))
                list.Add(new PlayerAction { Kind = PlayerActionKind.Attack, Subject = atk, Target = foe.Leader });
        }

        // 7. 结束回合永远合法
        list.Add(new PlayerAction { Kind = PlayerActionKind.EndTurn });
        return list;
    }

    /// <summary>执行一个枚举出来的动作。</summary>
    public bool Execute(PlayerAction a)
    {
        if (a == null) return false;
        switch (a.Kind)
        {
            case PlayerActionKind.PlayCard: return PlayCard(a.Subject);
            case PlayerActionKind.EngageAmulet: return EngageAmulet(a.Subject);
            case PlayerActionKind.FuseCards: return FuseCards(a.Subject, a.Materials);
            case PlayerActionKind.Evolve: return Evolve(a.Subject, false);
            case PlayerActionKind.SuperEvolve: return Evolve(a.Subject, true);
            case PlayerActionKind.UseExtraPp: return UseExtraPp();
            case PlayerActionKind.Attack: Attack(a.Subject, a.Target); return true;
            case PlayerActionKind.EndTurn: EndTurn(); return true;
            default: return false;
        }
    }
}
````

## `game/src/KernelV3/Battle/TurnRunner.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

// ============================================================================
// 回合流转控制器
//
// 最要紧的一条不变量：StartTurn 只操作 ActivePlayer 的状态。
// 「敌方回合给自己涨 PP」就是从这里漏出去的 —— 一旦写错，
// 整局对局的经济系统就全乱了。
// ============================================================================

public sealed class TurnRunner
{
    private readonly BattleState _state;
    private readonly GameSchema _schema;

    public TurnRunner(BattleState state, GameSchema schema = null)
    {
        _state = state;
        _schema = schema ?? state.Schema;
    }

    /// <summary>
    /// 开始某玩家的回合。
    /// 只碰 Players[playerId]，绝不触碰 Players[1 - playerId]。
    /// </summary>
    /// <summary>
    /// 回合开始，严格 8 步（R-3.1）。
    /// 关键：抽牌在第 8 步，不是第 1 步 ——
    /// 这意味着回合初效果造成的加手牌发生在抽牌之前，
    /// 手牌 8 张时回合初先加 1 张变 9，随后的抽牌会爆掉。
    /// </summary>

    /// <summary>
    /// 驱动卡池级主战者计数器的回合生命周期。
    ///
    /// 这些计数器属于**赛制**而非某张卡：连击每回合归零、某些自定义资源
    /// 每回合自动 +1 —— 在能力节点里写不出来，因为那时候还没有实体承载它们。
    /// </summary>
    private void DrivePoolCounters(int playerId)
    {
        var defs = _state.PoolCounterDefs;
        if (defs == null || defs.Count == 0) return;

        foreach (var def in defs)
        {
            if (def == null || string.IsNullOrWhiteSpace(def.Name)) continue;
            var key = _state.Schema.Counter(def.Name);
            if (!key.IsValid) continue;

            switch (def.Lifecycle)
            {
                case ShadowverseFan.KernelV3.Packs.CounterLifecycle.ResetToMinOnTurnStart:
                    _state.WriteCounter(playerId, key, def.Min);
                    break;
                case ShadowverseFan.KernelV3.Packs.CounterLifecycle.ResetBothToMinOnTurnStart:
                    _state.WriteCounter(0, key, def.Min);
                    _state.WriteCounter(1, key, def.Min);
                    break;
                case ShadowverseFan.KernelV3.Packs.CounterLifecycle.IncrementOnTurnStart:
                    _state.WriteCounter(playerId, key, _state.ReadCounter(playerId, key) + 1);
                    break;
                default:
                    break;
            }
        }
    }

    internal void StartNextTurn(CardVm vm)
    {
        var endingPlayer = _state.Players[_state.ActivePlayer];
        if (endingPlayer.PendingExtraTurns > 0)
        {
            endingPlayer.PendingExtraTurns--;
            StartTurn(_state.ActivePlayer, vm, isExtraTurn: true);
            return;
        }

        StartTurn(1 - _state.ActivePlayer, vm);
    }

    public void StartTurn(int playerId, CardVm vm) => StartTurn(playerId, vm, isExtraTurn: false);

    private void StartTurn(int playerId, CardVm vm, bool isExtraTurn)
    {
        if (playerId is not (0 or 1))
            throw new ArgumentOutOfRangeException(nameof(playerId), "回合玩家必须是 0 或 1");

        _state.ActivePlayer = playerId;
        _state.Players[playerId].OwnTurnsStarted++;
        var receivedDamage = _schema.Counter("leader_damage_this_turn");
        var evolvedCount = _schema.Counter("evolutions_this_turn");
        for (int side = 0; side < 2; side++)
        {
            _state.WriteCounter(side, receivedDamage, 0);
            _state.WriteCounter(side, evolvedCount, 0);
        }
        if (_state.ExpireTemporaryModifiers(playerId, atTurnStart: true) > 0)
            _state.ProcessStateBasedActions();
        // 首次进入对局回合前，将双方牌库的当前奇偶性同步为共鸣基线（起手与换牌阶段不计入转变次数）。
        if (_state.TurnNumber == 0)
        {
            _state.SyncResonanceBaseline(0);
            _state.SyncResonanceBaseline(1);
        }
        // 用 FirstPlayer 而不是写死 0：玩家 1 先手时，他的第 1 回合也该让 TurnNumber 前进。
        if (isExtraTurn) _state.Players[playerId].ExtraTurnsStarted++;
        else if (_state.TurnNumber == 0 || playerId == _state.FirstPlayer) _state.TurnNumber++;

        var deckToHand = _schema.Counter("deck_cards_added_to_hand_this_turn");
        _state.WriteCounter(0, deckToHand, 0);
        _state.WriteCounter(1, deckToHand, 0);

        // 回合数推进后立刻判一次解锁：解锁前该玩家的 EP/SEP 恒为 0。
        _state.CheckAndUnlockEvolution(playerId);

        // 卡池级主战者计数器的回合生命周期（164 专题二）。
        // 放在 EP/SEP 解锁之后：解锁本身会写 ep/sep，
        // 先跑计数器再解锁会把刚重置的值覆盖掉。
        DrivePoolCounters(playerId);

        vm?.CurrentTurnOwner = playerId;
        vm?.ResetTriggerCounts();

        var p = _state.Players[playerId];

        // ── 第 1 步：涨费与回费、重置本回合计数、奥义槽 +1 ──
        var maxPpKey = _schema.Counter("max_pp");
        var ppKey = _schema.Counter("pp");
        // 涨费量与上限都走规则：DIY 卡池可以设「每回合 +2、上限 12」。
        var rules = _state.Rules;
        bool growthSuppressed = _state.HasEffectiveKeyword(p.Leader, _schema.Keyword("suppress_turn_start_pp_growth"));
        int growth = growthSuppressed ? 0 : rules.PpGainPerTurn;
        int maxPp = Math.Min(rules.MaxPpCap, _state.ReadCounter(playerId, maxPpKey) + growth);
        _state.WriteCounter(playerId, maxPpKey, maxPp);
        _state.WriteCounter(playerId, ppKey, maxPp);

        var comboKey = _schema.Counter("combo");
        _state.WriteCounter(playerId, comboKey, 0);
        _state.WriteCounter(playerId, _schema.Counter("burial_rite_this_turn"), 0);
        // 本回合伤害与「本回合启动过线索护符」计数（条件计数器，每回合清零）。
        _state.WriteCounter(playerId, _schema.Counter("damage_dealt_this_turn"), 0);
        _state.WriteCounter(playerId, _schema.Counter("ced_engage"), 0);
        _state.WriteCounter(playerId, _schema.Counter("leader_damaged_this_turn"), 0);
        _state.WriteCounter(playerId, _schema.Counter("discard_this_turn"), 0);
        _state.WriteCounter(playerId, _schema.Counter("leader_healed_this_turn"), 0);
        _state.WriteCounter(playerId, _schema.Counter("accelerate_this_turn"), 0);
        _state.WriteCounter(playerId, _schema.Counter("crystallize_this_turn"), 0);
        _state.WriteCounter(playerId, _schema.Counter("bounce_this_turn"), 0);
        _state.WriteCounter(playerId, _schema.Counter("reanimate_this_turn"), 0);

        // 本回合我方随从攻击次数清零 —— 「本回合我方随从没攻击过」的判据。
        _state.WriteCounter(playerId, _schema.Counter("turn_ally_attacks"), 0);

        // 「我方上回合是否有随从攻击过主战者」（《利牙》的替代条件）：
        // 把上一回合的 this 转存进 last，再清零 this。
        var attackedThis = _schema.Counter("ally_attacked_leader_this_turn");
        _state.WriteCounter(playerId, _schema.Counter("ally_attacked_leader_last_turn"),
                            _state.ReadCounter(playerId, attackedThis));
        _state.WriteCounter(playerId, attackedThis, 0);

        p.ManualEvolvedThisTurn = false;
        p.UsedExtraPpThisTurn = false;
        // 额外槽位是**本回合**的临时资源；激活后未动用就清零，
        // 但 Early/Late 次数未消耗，后续回合仍可再激活。
        p.BonusPp = 0;
        p.EngagedEntityIdsThisTurn.Clear();
        p.FusedEntityIdsThisTurn.Clear();
        p.DestroyedThisTurn.Clear();
        p.DiscardedThisTurn.Clear();
        _state.Players[1 - playerId].DiscardedThisTurn.Clear();
        p.PlayedSnapshotsLastOwnTurn.Clear();
        p.PlayedSnapshotsLastOwnTurn.AddRange(p.PlayedSnapshotsThisTurn);
        p.PlayedSnapshotsThisTurn.Clear();

        foreach (var e in _state.EnumerateZone(ZoneRef.Board, -1))
        {
            e.EngagedThisTurn = false;
            e.FusedThisTurn = false;
        }
        foreach (var e in _state.EnumerateZone(ZoneRef.Hand, -1))
            e.FusedThisTurn = false;

        foreach (var e in p.Board)
        {
            e.AttacksThisTurn = 0;
            e.AttackedThisTurn = false;
        }

        // 奥义槽不再在回合开始手动 +1：槽位总量 = TurnNumber + 手牌期间进化次数，
        // 由 VmEval 读取时动态合成（76-c 6.2.5 / 179 号文档 P1-7）。
        // 这里只把「手牌期间进化次数」清零 —— 该计数的生命周期是「本卡在手牌期间」，
        // 回合开始不重置（它记录的是累计进化次数，不是每回合增量）。

        // ── 第 2 步：先触发本回合开始的 TurnStart 能力 ──
        // 必须排在吟唱递减**之前**：Countdown=1 的护符/纹章在最后一回合的
        // 「回合开始时」能力要还能触发，然后才归零进场（174 号文档 二.6）。
        // 早先把 TurnStart 放在递减之后，等于先把卡送进墓地再广播事件。
        // ── 第 2 步：触发回合开始 TurnStart 能力 ──
        EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.TurnStart, PlayerId = playerId, Priority = 15 });

        void PostTurnStartSteps()
        {
            StepCrestArea(playerId, vm, ownTurn: true);
            StepBoardCountdown(playerId, vm);
            StepCrestArea(1 - playerId, vm, ownTurn: false);
            vm?.StepUntilBlocked();

            int drawCount = rules.TurnStartDrawCount(_state.PlayerTurnNumber(playerId), playerId, _state.FirstPlayer);
            if (drawCount > 0)
            {
                _state.DrawCards(playerId, drawCount);
                vm?.StepUntilBlocked();
            }
            _state.ProcessStateBasedActions();
        }

        if (vm != null)
        {
            vm.EnqueueContinuation(() => { PostTurnStartSteps(); vm.StepUntilBlocked(); });
            vm.StepUntilBlocked();
        }
        else PostTurnStartSteps();

        // 回合易主后立即刷新常驻光环面板：
        // 「在你的回合中，本随从 +2/+0」这类 aura 的条件随 ActivePlayer 变化，
        // 不在这里重算就会一直停在上一个回合的数值（175 号第二部分 3-2）。
        _state.ProcessStateBasedActions();
    }

    /// <summary>纹章区：回合初能力排入队列 + 吟唱推进。</summary>
    private void StepCrestArea(int playerId, CardVm vm, bool ownTurn)
    {
        var cdKey = _schema.Counter("countdown");
        foreach (var e in _state.Players[playerId].CrestArea.ToList())
        {
            // 铁律：信仰（Faith）是整局永驻资源，没有吟唱倒计时，
            // 不随回合递减，也绝不到期消失 —— 哪怕信仰值被消耗回 0 也要留在纹章区。
            if (e == null || e.IsFaith || e.Def?.Kind == Ast.CardKind.Faith) continue;

            if (!e.Counters.TryGetValue(cdKey, out int cd) || cd <= 0) continue;
            if (!ownTurn) continue;          // 吟唱只在持有者回合推进
            cd--;
            e.Counters[cdKey] = cd;
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnCountdownChange,
                Subject = EntityRef.From(e),
                Amount = -1,
                SecondaryAmount = 0,
                PlayerId = playerId,
            });
            if (cd == 0)
            {
                EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnCountdownExpire, Subject = EntityRef.From(e) });
                // 吟唱归 0 的纹章**必须离开纹章区**（76-c 2.2 第 2 步）。
                // 之前只发了个事件，纹章永远留在场上，纹章区越堆越多。
                //
                // 「失去纹章」与「被破坏」不同：不进墓场、不加 shadow，
                // 但若它带谢幕曲，仍要在墓地收到 OnDestroy —— 所以走
                // DestroyEntity(byRule) 而不是静默移除。
                _state.ExpireCrest(e);
            }
        }
    }

    /// <summary>战场：护符吟唱推进，归零被破坏（会触发谢幕曲）。</summary>
    private void StepBoardCountdown(int playerId, CardVm vm)
    {
        var cdKey = _schema.Counter("countdown");
        foreach (var e in _state.Players[playerId].Board.ToList())
        {
            if (!e.Counters.TryGetValue(cdKey, out int cd) || cd <= 0) continue;
            cd--;
            e.Counters[cdKey] = cd;
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnCountdownChange,
                Subject = EntityRef.From(e),
                Amount = -1,
                SecondaryAmount = 0,
                PlayerId = playerId,
            });
            if (cd == 0)
            {
                EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnCountdownExpire, Subject = EntityRef.From(e) });
                _state.DestroyEntity(e);
            }
        }
    }

    /// <summary>
    /// 回合结束，严格 7 步（R-3.2） + 收尾清理。
    /// 清理阶段必须放在所有触发之后 ——
    /// “直到回合结束”的效果在回合结束时仍然要生效。
    /// </summary>

    /// <summary>
    /// 回合结束时的卡池级计数器生命周期。
    ///
    /// 目前只有 ResetToMinOnTurnEnd 一种（连击类的镜像场景）。
    /// 与 StartTurn 的驱动分开写：两边触发时机和顺序都不同，
    /// 合在一起会让「回合开始归零」和「回合结束归零」互相覆盖。
    /// </summary>
    private void DrivePoolCountersOnTurnEnd(int playerId)
    {
        var defs = _state.PoolCounterDefs;
        if (defs == null || defs.Count == 0) return;

        foreach (var def in defs)
        {
            if (def == null || string.IsNullOrWhiteSpace(def.Name)) continue;
            if (def.Lifecycle != ShadowverseFan.KernelV3.Packs.CounterLifecycle.ResetToMinOnTurnEnd) continue;
            var key = _state.Schema.Counter(def.Name);
            if (!key.IsValid) continue;
            _state.WriteCounter(playerId, key, def.Min);
        }
    }

    public void EndTurn(int playerId, CardVm vm)
    {
        if (_state.ReadCounter(playerId, _schema.Counter("combo")) >= 4)
        {
            var c4 = _schema.Counter("turns_played_4_cards");
            _state.WriteCounter(playerId, c4, _state.ReadCounter(playerId, c4) + 1);
        }
        if (playerId != _state.ActivePlayer)
            throw new InvalidOperationException("只能结束当前回合玩家的回合");

        // 卡池级计数器的「回合结束」生命周期（164 专题二）。
        // 放在能力结算之前：这些是赛制级资源，不该被本回合最后一条能力影响。
        DrivePoolCountersOnTurnEnd(playerId);

        // 额外能量点独立槽位只在本回合有效；回合末能力结算前就撤掉，
        // 免得「回合结束时」的效果白嫖到这一格。次数是否消耗已在借用时记账。
        _state.Players[playerId].BonusPp = 0;

        // ── 第 1〜6 步：三类“回合结束时”能力（自己纹章 / 自己战场 / 对手纹章 / 对手战场）──
        // 实现上统一由 TurnEnd 事件驱动，VM 会按触发器的 DuringTurn 限定逐个对号入座。
        // 不再手写四次循环 —— 那样反而会把同一条能力反复排队。
        EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.TurnEnd, PlayerId = playerId });

        // ── 第 7 步：清空待机队列 → 收尾撤销限时修正 ──
        // 撤销必须排在本回合增益真正用完之后：若回合末能力挂起等选择，
        // 这时候把 Buff 清掉，玩家选完才发现「加成已经没了」。
        // ThisTurn 一律到期；UntilEndOfOpponentTurn 要等到对手回合结束才撤。
        if (vm != null)
        {
            vm.EnqueueContinuation(() =>
            {
                _state.ExpireTemporaryModifiers(playerId);
                // 在己方回合彻底结束时把本回合主战者受伤次数转存为「上个自己的回合受伤次数」，
                // 这样紧接着的「敌方回合开始时」监听就能准确读到刚刚结束的己方回合结果。
                _state.WriteCounter(playerId, _schema.Counter("leader_damaged_last_turn"),
                    _state.ReadCounter(playerId, _schema.Counter("leader_damaged_this_turn")));
                CaptureCompletedTurn(playerId);
            });
            vm.StepUntilBlocked();
        }
        else
        {
            _state.ExpireTemporaryModifiers(playerId);
            _state.WriteCounter(playerId, _schema.Counter("leader_damaged_last_turn"),
                _state.ReadCounter(playerId, _schema.Counter("leader_damaged_this_turn")));
            CaptureCompletedTurn(playerId);
        }

        // 限时属性撤销后重算常驻光环面板（175 号第二部分 3-2）。
        _state.ProcessStateBasedActions();
    }

    private void CaptureCompletedTurn(int playerId)
    {
        int opponent = 1 - playerId;
        _state.WriteCounter(opponent, _schema.Counter("leader_damage_last_opponent_turn"),
            _state.ReadCounter(opponent, _schema.Counter("leader_damage_this_turn")));
        _state.WriteCounter(playerId, _schema.Counter("evolutions_last_own_turn"),
            _state.ReadCounter(playerId, _schema.Counter("evolutions_this_turn")));
        var affected = _state.Players[opponent];
        affected.DestroyedLastOpponentTurn.Clear();
        affected.DestroyedLastOpponentTurn.AddRange(affected.DestroyedDuringOpponentTurn);
        affected.DestroyedDuringOpponentTurn.Clear();
    }

    // ---------- 能量点支付（普通 PP 优先，额外槽位兜底）----------

    /// <summary>
    /// 当前可用于支付费用的能量点总数 = 普通 pp + 独立额外槽位 BonusPp。
    /// 只用于「够不够付 / 爆能档位」的判定；真实扣费必须走 SpendPp。
    /// </summary>
    public int AvailablePp(int playerId)
        => _state.ReadCounter(playerId, _schema.Counter("pp"))
           + _state.Players[playerId].BonusPp;

    /// <summary>
    /// 扣费：普通 PP 优先，只有普通 PP 不够时才动用额外槽位。
    /// 一旦真正借用了额外槽位，立刻把该次（Early/Late）标记为已消耗；
    /// 之后即使卡牌效果恢复 PP，也不会把这次消耗退还（判定点是扣费那一刻）。
    /// </summary>
    public bool SpendPp(int playerId, int cost)
        => CostExecutor.TrySpendPp(_state, playerId, Math.Max(0, cost), allowBonus: true);

    // ---------- 出牌 ----------

    /// <summary>
    /// 从手牌打出一张卡。
    /// Fanfare(OnPlay) 只有这条路径才触发 —— 召唤/复活拉进来的随从不会触发。
    /// </summary>
    /// <summary>
    /// 从手牌打出一张牌（R-2.3 操作 A）。
    /// </summary>
    /// <summary>
    /// 这张牌现在能不能打出。纯查询，不改状态。
    ///
    /// 供 GetLegalActions 枚举与 UI 置灰使用。它与 PlayCard 的前置判定
    /// 必须逐条对齐 —— 否则「界面显示可打」和「实际打不出去」会打架。
    /// </summary>
    public bool CanPlayCard(int playerId, RuntimeEntity card, out string reason)
    {
        reason = "";
        if (playerId != _state.ActivePlayer) { reason = "不是你的回合"; return false; }
        if (card == null || card.Def == null) { reason = "卡面缺失"; return false; }
        var pp0 = _state.Players[playerId];
        if (!pp0.Hand.Contains(card)) { reason = "不在手牌"; return false; }
        if (_state.HasEffectiveKeyword(card, _schema.Keyword("cannot_be_played")))
        { reason = "这张卡不能打出"; return false; }

        var variants = LegalPlayVariants(playerId, card);
        if (variants != null)
        {
            if (variants.Count != 0) return true;
            reason = "没有可以打出的抉择形态";
            return false;
        }

        bool full = pp0.Board.Count >= _state.Rules.MaxBoardSize;

        int pp = AvailablePp(playerId);
        int pay = PlayCost(playerId, card).Cost;

        if (!CanUseNormalPlayForm(card.Def, pp, pay, full))
        {
            var alternative = SelectAlternatePlayForm(card, pp, pay, full);
            if (alternative != null)
            {
                if (IsPlayFormSuppressed(playerId, alternative.Kind)) { reason = "该出牌形态被封锁"; return false; }
                if (alternative.Kind != Ast.CardKind.Spell || CheckAltSpellTarget(card, alternative)) return true;
                reason = "没有合法目标";
                return false;
            }
            reason = pp < pay ? "费用不足" : "战场已满";
            return false;
        }
        if (IsPlayFormSuppressed(playerId, card.Def.Kind)) { reason = "该出牌形态被封锁"; return false; }
        if (card.Def.Kind == Ast.CardKind.Spell && !HasLegalTargetForSpell(card))
        { reason = "没有合法目标"; return false; }
        return true;
    }

    internal static bool CanUseNormalPlayForm(Ast.CardDef card, int pp, int cost, bool boardFull)
        => pp >= cost && !(boardFull && card.Kind is Ast.CardKind.Follower or Ast.CardKind.Amulet);

    internal bool IsPlayFormSuppressed(int playerId, Ast.CardKind kind)
    {
        var leader = _state.Players[playerId].Leader;
        return kind switch
        {
            Ast.CardKind.Spell => _state.HasEffectiveKeyword(leader, _schema.Keyword("suppress_spell")),
            Ast.CardKind.Amulet => _state.HasEffectiveKeyword(leader, _schema.Keyword("suppress_amulet")),
            _ => false,
        };
    }

    internal Ast.CardDef SelectAlternatePlayForm(RuntimeEntity card, int pp, int cost, bool boardFull)
    {
        if (CanUseNormalPlayForm(card.Def, pp, cost, boardFull)) return null;
        var eval = new VmEval(_state);
        var scope = new VmScope { Controller = card.PlayerId, Source = EntityRef.From(card) };
        bool Eligible(Ast.CardDef tier) => tier != null && tier.BaseCost <= pp
            && (tier.AlternatePlayCondition == null || eval.EvalBool(tier.AlternatePlayCondition, scope));

        var accelerate = card.Def.AccelerateDefs.Where(Eligible).MaxBy(tier => tier.BaseCost);
        if (accelerate != null) return accelerate;
        var crystallize = card.Def.CrystallizeDef;
        return !boardFull && Eligible(crystallize) ? crystallize : null;
    }

    internal (int Cost, int EnhanceTier) PlayCost(int playerId, RuntimeEntity card, int? handCost = null)
    {
        int pp = AvailablePp(playerId);
        int cost = handCost ?? _state.EffectiveCost(card);
        int tier = 0;
        foreach (var available in EnhanceTiers(card))
            if (pp >= available && available >= cost && available > tier) tier = available;
        return (tier == 0 ? cost : tier, tier);
    }

    internal IReadOnlyList<Ast.CardDef> LegalPlayVariants(int playerId, RuntimeEntity card)
    {
        if (card?.Def?.PlayVariants is not { Count: > 0 } rules) return null;
        var quote = PlayCost(playerId, card);
        if (AvailablePp(playerId) < quote.Cost) return null;

        var eval = new VmEval(_state);
        var scope = new VmScope { Controller = playerId, Owner = ZoneScope.Self, Source = EntityRef.From(card) };
        var candidates = rules.Where(v => eval.EvalBool(v.Condition, scope)).ToList();
        if (candidates.Count == 0) return null;

        var result = new List<Ast.CardDef>();
        bool full = _state.Players[playerId].Board.Count >= _state.Rules.MaxBoardSize;
        foreach (var rule in candidates)
        {
            var variant = _state.CardDefOf(rule.CardId);
            if (variant == null || variant.CardId == card.Def.CardId || IsPlayFormSuppressed(playerId, variant.Kind)) continue;
            if (variant.Kind is Ast.CardKind.Follower or Ast.CardKind.Amulet)
            {
                if (!full) result.Add(variant);
            }
            else if (variant.Kind == Ast.CardKind.Spell
                && PreviewPlayVariant(card, variant, () => HasLegalTargetForSpell(card, quote.EnhanceTier))) result.Add(variant);
        }
        return result;
    }

    internal static T PreviewPlayVariant<T>(RuntimeEntity card, Ast.CardDef variant, Func<T> inspect)
    {
        if (variant == null) return inspect();
        var before = (card.Def, card.Attack, card.Life, card.MaxLife);
        try
        {
            card.Def = variant;
            card.Attack = variant.BaseAttack;
            card.Life = card.MaxLife = variant.BaseLife;
            return inspect();
        }
        finally { (card.Def, card.Attack, card.Life, card.MaxLife) = before; }
    }

    public bool PlayCard(int playerId, RuntimeEntity card, CardVm vm, int variantId = 0)
    {
        if (playerId != _state.ActivePlayer || card?.Def == null || !_state.Players[playerId].Hand.Contains(card)
            || _state.HasEffectiveKeyword(card, _schema.Keyword("cannot_be_played"))) return false;
        var variants = LegalPlayVariants(playerId, card);
        if (variants == null) return variantId == 0 && PlayCardCore(playerId, card, vm);

        var variant = variantId == 0 && variants.Count == 1 ? variants[0] : variants.FirstOrDefault(v => v.CardId == variantId);
        if (variant == null) return false;
        var playCost = PlayCost(playerId, card);
        int originalCost = card.Cost;
        _state.ApplyCardDefinition(card, variant);
        card.Cost = originalCost;
        return PlayCardCore(playerId, card, vm, playCost);
    }

    private bool PlayCardCore(int playerId, RuntimeEntity card, CardVm vm, (int Cost, int EnhanceTier)? variantCost = null)
    {
        if (playerId != _state.ActivePlayer) return false;
        if (card == null || card.Def == null) return false;

        var p = _state.Players[playerId];
        if (!p.Hand.Contains(card)) return false;

        // ── 1. 限制与费用 ──
        // "Can't be played"（融合专用配件卡）禁止打出
        if (variantCost == null && _state.HasEffectiveKeyword(card, _schema.Keyword("cannot_be_played"))) return false;

        // 随从与护符：战场已满 5 张时禁止按**本体**打出。
        // 但「满场」不该拦住激奏 —— 激奏按法术结算，根本不占格子。
        // 所以这里只记下事实，真正的拦截放到确认走本体路径之后再判。
        bool isFollowerOrAmulet = card.Def.Kind == Ast.CardKind.Follower
                                  || card.Def.Kind == Ast.CardKind.Amulet;
        bool boardFull = p.Board.Count >= _state.Rules.MaxBoardSize;

        int pp = AvailablePp(playerId);

        // ── 爆能强化强制铁律 ──
        // pp >= N 时必须按最高可支付档付费，不能选择只付原费。
        var (pay, bestTier) = variantCost ?? PlayCost(playerId, card);
        bool isEnhanced = bestTier > 0;

        if (!CanUseNormalPlayForm(card.Def, pp, pay, boardFull))
        {
            var alternative = SelectAlternatePlayForm(card, pp, pay, boardFull);
            return alternative != null && PlayAsAltMode(playerId, card, alternative, vm);
        }

        if (IsPlayFormSuppressed(playerId, card.Def.Kind)) return false;

        // ── 2. 法术的手选目标预检（随从/护符不受限）──
        bool wasEnhanced = card.PlayedWithEnhance;
        card.PlayedWithEnhance = isEnhanced;
        if (variantCost == null && card.Def.Kind == Ast.CardKind.Spell && !HasLegalTargetForSpell(card))
        {
            card.PlayedWithEnhance = wasEnhanced;
            return false;
        }

        // ── 扣费──
        // pp_at_play 是**本次生效的爆能档位**，不是玩家当前 PP。
        //
        // 旧实现无条件写 pp：4 费卡在手握 7 PP 时打出（正常出，没有爆能），
        // pp_at_play 也被写成 7，VM 里的 `if pp_at_play >= 7` 分支被白嫖执行；
        // 场上有《米路缇欧》封印爆能时更是直接绕过封印。
        // 未发动爆能就必须写 0，让所有爆能分支走 else。
        _state.WriteCounter(playerId, _schema.Counter("pp_at_play"), isEnhanced ? bestTier : 0);
        SpendPp(playerId, pay);

        // 记入本局已使用卡牌（书页「使用」页签按它统计）。
        _state.Players[playerId].PlayedThisMatch.Add(card.Def);
        var playedSnap = card.TakeSnapshot();
        _state.Players[playerId].PlayedSnapshotsThisMatch.Add(playedSnap);
        _state.Players[playerId].PlayedSnapshotsThisTurn.Add(playedSnap);
        // distinct_base_costs_played 是 ConditionCompiler 生成的条件计数器，
        // 但从来没人写过它 —— 「本局打出过 N 种不同基准费用的卡」永远为 0（174 号文档 四.9）。
        int distinctCosts = _state.Players[playerId].PlayedThisMatch
            .Where(d => d != null && d.BaseCost >= 1 && d.BaseCost <= 8)
            .Select(d => d.BaseCost).Distinct().Count();
        _state.WriteCounter(playerId, _schema.Counter("distinct_base_costs_played"), distinctCosts);
        card.EnteredTurn = _state.PlayerTurnNumber(playerId);

        // ── 3. 连击 +1（包含当前这张）──
        var comboKey = _schema.Counter("combo");
        _state.WriteCounter(playerId, comboKey, _state.ReadCounter(playerId, comboKey) + 1);

        // ── 4. 入场 ──
        if (isFollowerOrAmulet)
        {
            // 打出的随从走「延迟协作」：MoveEntity → NotifySummoned 看到标记就跳过 +1，
            // 改由紧接着入队的 OnRallyCount（优先级 15）在入场曲(10)之后、
            // 旁观者 OnEnterField(20) 之前落账（174 号文档 一.3）。
            // 早先用「先 -1、等续体再 +1」绕弯，续体要等整个触发队列清空才跑，
            // 于是入场曲后立刻触发的旁观能力读到的还是少 1 的旧值。
            bool isFollower = card.Def.Kind == Ast.CardKind.Follower;
            if (isFollower) _state.DeferRallyFor(card);
            _state.MoveEntity(card, ZoneRef.Board, playerId, null, played: true);

            // 自身【入场曲】（优先级 10）
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnPlay,
                Subject = EntityRef.From(card),
                // PlayerId 必须带上：它不参与触发判定（OnPlay 的判据是
                // 「打出的这张牌就是本卡」），但前端要靠它区分敌我，
                // 敌方出牌才播「从敌方手牌飞出一张」的动画。
                PlayerId = playerId,
            });

            // 协作（Rally）：入队一个优先级 15 的时点事件。
            // 它排在 OnPlay(10) 之后、OnEnterField(20) 之前，
            // 于是「入场曲里看不到自己」与「旁观者一定看到已计入」同时成立。
            if (isFollower)
            {
                EmitOrEnqueue(vm, new VmEvent
                {
                    Kind = CoreEvent.OnRallyCount,
                    Subject = EntityRef.From(card),
                    PlayerId = playerId,
                });
            }
            if (isEnhanced) NotifyPlayModeAfterResolution(vm, CoreEvent.OnEnhance, EntityRef.From(card), playerId, bestTier);
            vm?.StepUntilBlocked();
            // 没有 VM 时事件走 EmitEvent 直接丢弃（无监听者），这里补一次落账。
            if (isFollower && vm == null) _state.FlushDeferredRally(card);
        }
        else
        {
            // 法术：魔力增幅（效果生效前）→ 结算效果 → 进墓场 → shadow +1。
            //
            // 魔力增幅必须在**效果生效前**发动，所以排在 OnPlay 之前。
            // 效果若含 Select 或选模式，VM 会挂起等玩家输入；进墓地与 shadow 仍排在
            // 效果彻底结算完之后，避免「玩家还没选，法术已经进墓地」。
            BumpSpellboost(playerId, card, vm);

            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnPlay,
                Subject = EntityRef.From(card),
                // PlayerId 必须带上：它不参与触发判定（OnPlay 的判据是
                // 「打出的这张牌就是本卡」），但前端要靠它区分敌我，
                // 敌方出牌才播「从敌方手牌飞出一张」的动画。
                PlayerId = playerId,
            });

            if (vm != null)
            {
                vm.EnqueueContinuation(() =>
                {
                    _state.MoveEntity(card, ZoneRef.Cemetery, playerId);
                    var shadowKey = _schema.Counter("shadow");
                    _state.WriteCounter(playerId, shadowKey, _state.ReadCounter(playerId, shadowKey) + 1);
                });
            }
            else
            {
                _state.MoveEntity(card, ZoneRef.Cemetery, playerId);
                var shadowKey = _schema.Counter("shadow");
                _state.WriteCounter(playerId, shadowKey, _state.ReadCounter(playerId, shadowKey) + 1);
            }
            if (isEnhanced) NotifyPlayModeAfterResolution(vm, CoreEvent.OnEnhance, EntityRef.From(card), playerId, bestTier);
            vm?.StepUntilBlocked();
        }

        return true;
    }

    /// <summary>
    /// 以激奏（法术）或结晶（护符）模式打出一张本体费用不够的卡。
    ///
    /// 两者都是「同一张卡的另一张脸」：临时把实体 Def 换成模式定义，
    /// 走各自的结算路径，结算完把 Def 还原 —— 这张卡若之后被回手，
    /// 手牌里仍然应当是本体卡面。
    /// </summary>

    // ---------------------------------------------------------------- 手牌呈现状态

    /// <summary>手牌在当前 PP 下的可打出形态（决定手牌光圈颜色与显示费用）。</summary>
    public enum HandPlayMode
    {
        Unplayable = 0,
        Normal = 1,      // 可按本体打出：翠绿光圈
        Enhance = 2,     // PP 已达爆能档位：灿金黄光圈，费用球显示爆能费
        Accelerate = 3,  // 本体费不够但可激奏：天青蓝光圈
        Crystallize = 4, // 本体费不够但可结晶：天青蓝光圈
    }

    /// <summary>
    /// 计算一张手牌在当前 PP 下的显示费用与可打出模式。
    /// PP 变化时由前端逐张调用，刷新费用球颜色与光圈。
    /// </summary>
    public (HandPlayMode Mode, int DisplayCost) EvaluateHandCardPresentation(
        int playerId, RuntimeEntity card, bool isMyActiveTurn)
    {
        if (card?.Def == null) return (HandPlayMode.Unplayable, 0);

        var p = _state.Players[playerId];
        int pp = AvailablePp(playerId);
        bool boardFull = p.Board.Count >= _state.Rules.MaxBoardSize;

        int handCost = _state.EffectiveCost(card);
        var (bodyPay, enhanceTier) = PlayCost(playerId, card, handCost);
        bool isEnhancedHand = enhanceTier > 0;
        bool canPlayNow = isMyActiveTurn && p.Hand.Contains(card)
                          && !_state.HasEffectiveKeyword(card, _schema.Keyword("cannot_be_played"));

        var variants = LegalPlayVariants(playerId, card);
        if (variants != null)
            return (canPlayNow && variants.Count > 0
                ? (isEnhancedHand ? HandPlayMode.Enhance : HandPlayMode.Normal)
                : HandPlayMode.Unplayable, bodyPay);

        if (CanUseNormalPlayForm(card.Def, pp, bodyPay, boardFull))
        {
            if (!canPlayNow || IsPlayFormSuppressed(playerId, card.Def.Kind)
                || (card.Def.Kind == Ast.CardKind.Spell && !HasLegalTargetForSpell(card)))
                return (HandPlayMode.Unplayable, bodyPay);

            return (isEnhancedHand ? HandPlayMode.Enhance : HandPlayMode.Normal, bodyPay);
        }

        var alternative = SelectAlternatePlayForm(card, pp, bodyPay, boardFull);
        if (alternative == null) return (HandPlayMode.Unplayable, pp >= bodyPay ? bodyPay : handCost);
        var mode = alternative.Kind == Ast.CardKind.Spell ? HandPlayMode.Accelerate : HandPlayMode.Crystallize;
        bool legal = canPlayNow && !IsPlayFormSuppressed(playerId, alternative.Kind)
            && (mode != HandPlayMode.Accelerate || CheckAltSpellTarget(card, alternative));
        return (legal ? mode : HandPlayMode.Unplayable, alternative.BaseCost);
    }

    private bool CheckAltSpellTarget(RuntimeEntity card, Ast.CardDef altDef)
    {
        var saved = (card.Def, card.Cost, card.PlayedWithEnhance);
        try
        {
            card.Def = altDef;
            card.Cost = altDef.BaseCost;
            card.PlayedWithEnhance = false;
            return HasLegalTargetForSpell(card, AvailablePp(card.PlayerId));
        }
        finally { (card.Def, card.Cost, card.PlayedWithEnhance) = saved; }
    }

    private bool PlayAsAltMode(int playerId, RuntimeEntity card, Ast.CardDef altDef, CardVm vm)
    {
        if (IsPlayFormSuppressed(playerId, altDef.Kind)) return false;
        var p = _state.Players[playerId];
        int pp = AvailablePp(playerId);
        int cost = altDef.BaseCost;
        if (pp < cost) return false;

        var original = card.Def;

        // 激奏按法术结算，必须先在**法术形态下**做目标预检 ——
        // 否则一张需要指定目标的激奏在没有合法目标时照样能打出去。
        bool isAccelerate = altDef.Kind == Ast.CardKind.Spell;
        if (isAccelerate && !CheckAltSpellTarget(card, altDef)) return false;

        card.PlayedWithEnhance = false;
        _state.WriteCounter(playerId, _schema.Counter("pp_at_play"), pp);
        SpendPp(playerId, cost);

        // 激奏/结晶同样算「使用过这张卡」，记的仍是本体定义 ——
        // 统计页要显示「你打了几张 X」，而不是「几张激奏版 X」。
        p.PlayedThisMatch.Add(card.Def);
        _state.WriteCounter(playerId, _schema.Counter("combo"),
            _state.ReadCounter(playerId, _schema.Counter("combo")) + 1);

        card.OriginalDef = original;
        card.Def = altDef;
        card.Cost = cost;
        if (!isAccelerate)
        {
            // 结晶作为独立护符形态，上场记录也只包含这个形态的固有属性。
            card.Attack = 0;
            card.Life = 0;
            card.MaxLife = 0;
            card.Keywords.Clear();
            card.KeywordValues.Clear();
            card.Traits.Clear();
            card.Counters.Clear();
            card.TempModifiers.Clear();
            card.LostAbilities.Clear();
            card.LifeBeforeDestruction = 0;
            card.HasAbilityBuff = false;
            _state.MountInnateProperties(card);
        }
        var altPlayedSnap = card.TakeSnapshot();
        p.PlayedSnapshotsThisMatch.Add(altPlayedSnap);
        p.PlayedSnapshotsThisTurn.Add(altPlayedSnap);
        if (isAccelerate)
        {
            var acKey = _schema.Counter("accelerate_count");
            _state.WriteCounter(playerId, acKey, _state.ReadCounter(playerId, acKey) + 1);
            var acTurnKey = _schema.Counter("accelerate_this_turn");
            _state.WriteCounter(playerId, acTurnKey, _state.ReadCounter(playerId, acTurnKey) + 1);
        }
        else
        {
            var crKey = _schema.Counter("crystallize_count");
            _state.WriteCounter(playerId, crKey, _state.ReadCounter(playerId, crKey) + 1);
            var crTurnKey = _schema.Counter("crystallize_this_turn");
            _state.WriteCounter(playerId, crTurnKey, _state.ReadCounter(playerId, crTurnKey) + 1);
        }

        if (isAccelerate)
        {
            var playedForm = EntityRef.From(card);
            // 激奏：魔力增幅（效果生效前）→ 按法术结算 → 进墓地 → shadow +1 → 还原。
            // 与普通法术同理：增幅排在 OnPlay 之前；效果挂了起等选择时，
            // 卡不该提前进墓地，也不该提前把 Def 还原成本体随从 ——
            // 那会让后续的「这张卡是什么」读错。
            BumpSpellboost(playerId, card, vm);

            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnPlay,
                Subject = EntityRef.From(card),
                // PlayerId 必须带上：它不参与触发判定（OnPlay 的判据是
                // 「打出的这张牌就是本卡」），但前端要靠它区分敌我，
                // 敌方出牌才播「从敌方手牌飞出一张」的动画。
                PlayerId = playerId,
            });

            if (vm != null)
            {
                vm.EnqueueContinuation(() =>
                {
                    _state.MoveEntity(card, ZoneRef.Cemetery, playerId);
                    var shadowKey = _schema.Counter("shadow");
                    _state.WriteCounter(playerId, shadowKey, _state.ReadCounter(playerId, shadowKey) + 1);
                    // 进墓地后还原：手牌 / 墓地里的这张卡必须显示本体卡面。
                    card.Def = original;
                    card.OriginalDef = null;
                });
            }
            else
            {
                _state.MoveEntity(card, ZoneRef.Cemetery, playerId);
                var shadowKey = _schema.Counter("shadow");
                _state.WriteCounter(playerId, shadowKey, _state.ReadCounter(playerId, shadowKey) + 1);
                card.Def = original;
                card.OriginalDef = null;
            }
            NotifyPlayModeAfterResolution(vm, CoreEvent.OnAccelerate, playedForm, playerId, cost);
            vm?.StepUntilBlocked();
        }
        else
        {
            // MoveEntity 内部已通过 NotifySummoned 发过 OnEnterField，这里只补 OnPlay。
            _state.MoveEntity(card, ZoneRef.Board, playerId, null, played: true);
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnPlay,
                Subject = EntityRef.From(card),
                // PlayerId 必须带上：它不参与触发判定（OnPlay 的判据是
                // 「打出的这张牌就是本卡」），但前端要靠它区分敌我，
                // 敌方出牌才播「从敌方手牌飞出一张」的动画。
                PlayerId = playerId,
            });
            NotifyPlayModeAfterResolution(vm, CoreEvent.OnCrystallize, EntityRef.From(card), playerId, cost);
            vm?.StepUntilBlocked();
        }

        // 结晶路径**不能**在这里还原本体 Def —— 它现在是一张场上的护符，
        // 吟唱与谢幕曲都挂在 CrystallizeDef 上，还原等于把它变回随从，
        // 吟唱到期时也找不到谢幕曲了。
        // 还原交给 ResetToPrintedValues（回手 / 回收时读 OriginalDef）。
        return true;
    }

    private void NotifyPlayModeAfterResolution(CardVm vm, CoreEvent kind, EntityRef playedForm, int playerId, int paid)
    {
        var notification = new VmEvent { Kind = kind, Subject = playedForm, PlayerId = playerId, Amount = paid };
        if (vm == null) EmitOrEnqueue(null, notification);
        else vm.EnqueueContinuation(() => EmitOrEnqueue(vm, notification));
    }

    /// <summary>
    /// 法术是否有合法目标。
    /// 只检查「需要玩家手选（Choose）」的目标：
    /// 自动取（All / Random）永远合法，只有 Choose 在池子为空时才会卡住。
    /// </summary>
    private bool HasLegalTargetForSpell(RuntimeEntity card, int? enhanceTier = null)
    {
        if (card.Def?.Abilities == null) return true;

        // 预检发生在 CanPlayCard / EvaluateHandCardPresentation / PlayCard 扣费**之前**，
        // 此时玩家身上的 pp_at_play 还是上一张卡的残留值、combo 也还没 +1。
        // 带【爆能强化】或【连击】分支的法术会走到错误的分支：
        //   · 基础效果要指定敌方随从、爆能后改成全体 AOE（不需要目标）
        //   · 或反过来基础不需目标、爆能后必须指定目标
        // 读错分支就会得出「空场打不出去」或「违规打出」的结论（179 号文档 P1-12）。
        // 与 PreChoiceInspector 同口径：临时写入再严格还原。
        var ppAtPlayKey = _schema.Counter("pp_at_play");
        var comboKey0 = _schema.Counter("combo");
        int savedPpAtPlay = _state.ReadCounter(card.PlayerId, ppAtPlayKey);
        int savedCombo = _state.ReadCounter(card.PlayerId, comboKey0);
        try
        {
            int tier = enhanceTier ?? PlayCost(card.PlayerId, card).EnhanceTier;
            _state.WriteCounter(card.PlayerId, ppAtPlayKey, tier);
            _state.WriteCounter(card.PlayerId, comboKey0, savedCombo + 1);

            return HasLegalTargetForSpellCore(card);
        }
        finally
        {
            _state.Players[card.PlayerId].Counters[ppAtPlayKey.Id] = savedPpAtPlay;
            _state.Players[card.PlayerId].Counters[comboKey0.Id] = savedCombo;
        }
    }

    private bool HasLegalTargetForSpellCore(RuntimeEntity card)
    {
        if (card.Def?.Abilities == null) return true;

        // 关键：「没有 Choose 目标」与「Choose 目标全部无效」必须区分开。
        // 之前循环结束后无条件 return true，
        // 于是敌方空场时「Select an enemy follower」的法术照样能打出。
        // 语义：**每一个**顶层必选 Choose 目标都必须有候选，法术才能打出。
        //
        // 两处曾经写错：
        //   · 只匹配 5 种节点，漏了 RestoreLife / Transform / Evolve /
        //     ModifyCost / GrantAbility —— 「Restore 2 defense to an allied
        //     follower」在己方空场时也能空放。
        //   · 写成「任意一个 > 0 就 true」，于是一张要连选两个目标
        //     （先友方再敌方）的法术，只要友方有候选就能打出，敌方空场也放。
        // 带爆能 / 连击替代的指向性法术，Body 在编织后是顶层 ConditionalNode。
        // 只遍历顶层会让它绕过目标合法性预检 —— 敌方空场也能空放出去。
        // 必须按当前 PP / 连击走进**实际会走**的那个分支。
        // 出牌瞬间这张法术仍留在手牌；法术本体的能力在结算完才进墓地。
        // 预检必须把 $self 明确绑成这张卡，否则 other-than-itself 类目标
        // 会因为 $self 槽位为空而退化成「不排除任何人」。
        var eval = new Vm.VmEval(_state);
        var scope = new Vm.VmScope
        {
            Owner = Core.ZoneScope.Self,
            Controller = card.PlayerId,
            Source = Vm.EntityRef.From(card),
        };
        scope.Bind(Ast.TargetSpec.SlotSelf, new[] { card });

        bool sawChoose = false;
        bool CheckNodes(IReadOnlyList<Ast.EffectNode> nodes)
        {
            if (nodes == null) return true;
            foreach (var node in nodes)
            {
                if (node is Ast.ConditionalNode cond)
                {
                    bool take = true;
                    try { take = cond.Condition == null || eval.EvalBool(cond.Condition, scope); }
                    catch { take = true; }
                    if (!CheckNodes(take ? cond.Then : cond.Else)) return false;
                    continue;
                }

                var spec0 = GetChooseTarget(node);
                if (spec0 == null || spec0.Mode != SelectMode.Choose) continue;
                if (spec0.SourceKind == Ast.TargetSourceKind.Slot) continue;

                sawChoose = true;
                var cands = LegalTargetsOf(spec0, card, scope);
                if (spec0.Zone == Core.ZoneRef.Hand)
                    cands = cands.Where(e => e.EntityId != card.EntityId).ToList();
                if (cands.Count <= 0) return false;

                // 把本次的选择结果推进作用域，供后面的 Select 引用：
                //   "选择 1 个敌方随从，再选择另 1 个不同于第 1 个所选随从的敌方随从"
                // 敌方只有 1 个随从时，第 2 个 Select 带着 other than $choose1，
                // 候选池应当为空，法术因此不可打出。
                // 每次都新建空 scope 会让 $choose1 永远是空的，
                // 那个唯一随从会被误判成「第 2 个目标也能选中」。
                //
                // 只 bind 一次：BindSelection 每调一次都会 ++SelectSequence，
                // 连调两次会把编号推到 2，$choose1 与 $choose2 双双错位。
                // 真实打出时玩家只选 1 个，这里取第一个候选作为代表。
                scope.BindSelection(Ast.TargetSpec.SlotSelected,
                                    new[] { Vm.EntityRef.From(cands[0]) }, append: false);
            }
            return true;
        }

        foreach (var ab in card.Def.Abilities)
        {
            if (ab?.Body == null || card.IsAbilityLost(ab)) continue;
            if (!CheckNodes(ab.Body)) return false;
        }

        // 走到这里说明「所有 Choose 目标都至少有一个合法候选」。
        // 这里必须返回 true ——
        // 早先写的是 return !sawChoose，于是只要卡带手选目标就恒返回 false，
        // 全游戏的点杀/指定法术一张都打不出去（而单卡测试只测 Choose 不合法的那一面，测不出来）。
        return true;
    }

    /// <summary>
    /// 该节点作用的目标。
    ///
    /// 必须覆盖**全部**带目标的节点：漏一种，那类法术就永远被判成
    /// 「没有必选目标」，空场也能放出去。早先只列了 5 种，
    /// Restore / Transform / Evolve / ModifyCost / GrantAbility 全在漏网之列。
    /// </summary>
    private static Ast.TargetSpec GetChooseTarget(Ast.EffectNode n) => n switch
    {
        Ast.SelectTargetNode st => st.Target,
        Ast.DealDamageNode d => d.Target,
        Ast.RestoreLifeNode r => r.Target,
        Ast.AdjustLifeNode a => a.Target,
        Ast.ResetAttackNode reset => reset.Target,
        Ast.MoveZoneNode m => m.Target,
        Ast.ModifyStatsNode ms => ms.Target,
        Ast.ModifyKeywordNode mk => mk.Target,
        Ast.ModifyCostNode mc => mc.Target,
        Ast.GrantAbilityNode ga => ga.Target,
        Ast.TransformNode tn => tn.Target,
        Ast.EvolveNode ev => ev.Target,
        // 与 PreChoiceInspector.ChooseTargetOf 保持一致：
        // 漏掉这三类会让「进化：给目标加减伤/改计数器/复刻能力」的
        // Choose 判定失效，预选阶段被跳过（191 号文档 问题 4）。
        Ast.DamageModifierNode dm => dm.Target,
        Ast.ChangeAffiliationNode affiliation => affiliation.Target,
        Ast.CopyTriggeredAbilitiesNode copyAbilities => copyAbilities.Donor,
        Ast.ModifyCounterNode mc2 => mc2.Target,
        Ast.InvokeAbilityNode iv => iv.Target,
        _ => null,
    };

    private int CountLegalTargets(Ast.TargetSpec spec, RuntimeEntity source)
        => LegalTargetsOf(spec, source, null).Count;

    /// <summary>
    /// 该目标声明的**全部**合法候选实体。
    ///
    /// 与 CountLegalTargets 的区别是多带一个可累加的作用域：
    /// HasLegalTargetForSpell 要在检查过程中把前一次 Select 的结果写进 $chooseK，
    /// 好让「other than $choose1」这类排除条件有对象可比。
    /// </summary>
    private List<RuntimeEntity> LegalTargetsOf(Ast.TargetSpec spec, RuntimeEntity source, Vm.VmScope outer)
    {
        // 与 CardVm 执行时同一套归一化：PyAST 把 <Follower> / other 提权成区域修饰词，
        // 解析回来的 Where 默认主语是 $self；不归一化会让「敌方随从」候选恒空。
        spec = Vm.CardVm.NormalizeZoneWhere(spec);
        int playerId = source?.PlayerId ?? _state.ActivePlayer;
        if (spec == null || spec.Mode != SelectMode.Choose) return new List<RuntimeEntity>();
        int owner = spec.Owner switch
        {
            ZoneScope.Self => playerId,
            ZoneScope.Opponent => 1 - playerId,
            _ => -1,
        };
        // 必须走 VmEval.ResolveRef 而不是裸 EnumerateZone：
        // spec.Where（「带 Fuse」「攻击力 3 以上」等）与历史池都在那里生效，
        // 只按区域枚举会把所有不符合条件的卡也算成合法目标，
        // 于是「没有合法目标就不能打出」这道预检形同虚设。
        var eval = new Vm.VmEval(_state);
        // Source 必须绑定：像「Select another card in your hand and discard it」
        // 这类带 other-than-itself 的目标，靠 Source 才能排除法术卡自身；
        // 不绑的话，手里只剩这一张法术也会被判成「有合法目标」。
        // 有外层作用域就沿用它，把此前 Select 已经写入的 $selected / $chooseK 带过来；
        // 没有才新建。这样多目标法术的第 2 个 Select 才能看见第 1 个选了什么。
        var sc = outer ?? new Vm.VmScope
        {
            Owner = spec.Owner,
            Controller = playerId,
            Source = source != null ? Vm.EntityRef.From(source) : null,
        };
        return _state.FilterEffectChoiceTargets(eval.Resolve(spec, sc), playerId);
    }

    /// <summary>该卡声明了哪些 Enhance (N) 档位。</summary>
    private IEnumerable<int> EnhanceTiers(RuntimeEntity card)
    {
        if (card.Def?.Abilities == null) yield break;

        // 被「爆能强化无法发动」光环覆盖时，一档都不给 ——
        // 于是调用方算出来的 bestTier 等于基础费用，不会进入爆能分支。
        if (_state != null && _state.HasEffectiveKeyword(card, _schema.Keyword("suppress_enhance")))
            yield break;
        foreach (var ab in card.Def.Abilities)
        {
            if (ab?.Costs == null || card.IsAbilityLost(ab)) continue;
            foreach (var c in ab.Costs)
            {
                if (c.Kind != Ast.CostKind.UsePp) continue;
                if (c.Label == null || !c.Label.Equals("enhance", StringComparison.OrdinalIgnoreCase)) continue;
                if (c.Amount?.Op == Ast.NumOp.Const) yield return c.Amount.Value;
            }
        }
    }

    /// <summary>
    /// 打出法术时：**默认发动一次魔力增幅**，且必须发生在该法术效果生效之前。
    ///
    /// 规则：打出任何法术都会发动一次魔力增幅，与该法术自身是否写了增幅无关；
    /// 但「不包括给自己」—— 正在打出的这张法术不获得增幅。
    ///
    /// 手牌里所有带【魔力增幅时】能力的卡 +1；事件带 PlayerId 供能力按归属过滤。
    /// </summary>
    private void BumpSpellboost(int playerId, RuntimeEntity spellCard, CardVm vm)
    {
        var sbKey = _schema.Counter("spellboost");
        var boosted = new List<(RuntimeEntity Entity, int NewCount)>();
        foreach (var e in _state.Players[playerId].Hand)
        {
            if (ReferenceEquals(e, spellCard) || e == null) continue;   // 不包括给自己
            if (e.Def?.Abilities == null) continue;
            // 判据是「这张卡是否读 spellboost 计数器」，不是「有没有 OnSpellboost 触发器」。
            // 「造成 X 点伤害，X 为本卡魔力增幅次数」这类卡的触发器是 OnPlay，
            // 只在 Body 里用 NumOp.Counter(spellboost)，早先按触发器筛会 100% 漏掉
            // （179 号文档 P1-8）。
            if (!ReadsSpellboost(e.Def)) continue;

            e.Counters.TryGetValue(sbKey, out var cur);
            int next = cur + 1;
            e.Counters[sbKey] = next;
            boosted.Add((e, next));
        }
        // 只对实际被魔力增幅的手牌逐张发出带 Subject 的事件，既不触发正在打出的法术自身，也不影响战场上的随从/护符。
        foreach (var (e, next) in boosted)
        {
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnSpellboost,
                Subject = EntityRef.From(e),
                PlayerId = playerId,
                Amount = 1,
                SecondaryAmount = next,
            });
        }
    }


    /// <summary>
    /// 这张卡是否有任何能力读 spellboost 计数器（含 Body 内的条件与嵌套分支）。
    /// </summary>
    internal static bool ReadsSpellboost(Ast.CardDef def)
    {
        if (def?.Abilities == null) return false;
        static bool InBool(Ast.BoolExpr b)
        {
            if (b == null) return false;
            if (b is Ast.CompareExpr c)
            {
                if (c.Left != null && c.Left.Op is Ast.NumOp.Counter or Ast.NumOp.SplitOf
                    && c.Left.Counter.Name == "spellboost") return true;
                if (c.Right != null && c.Right.Op is Ast.NumOp.Counter or Ast.NumOp.SplitOf
                    && c.Right.Counter.Name == "spellboost") return true;
            }
            if (b is Ast.AndExpr a2) foreach (var x in a2.Items) if (InBool(x)) return true;
            if (b is Ast.OrExpr o2) foreach (var x in o2.Items) if (InBool(x)) return true;
            if (b is Ast.NotExpr n2) return InBool(n2.Inner);
            return false;
        }
        static bool InNum(Ast.NumExpr n)
        {
            if (n == null) return false;
            if (n.Op is Ast.NumOp.Counter or Ast.NumOp.SplitOf && n.Counter.Name == "spellboost") return true;
            if (n.Args != null) foreach (var x in n.Args) if (InNum(x)) return true;
            return false;
        }
        static bool InBody(IReadOnlyList<Ast.EffectNode> body)
        {
            if (body == null) return false;
            foreach (var n in body)
            {
                if (n == null) continue;
                if (n.If != null && InBool(n.If)) return true;
                switch (n)
                {
                    case Ast.ConditionalNode cn:
                        if (InBool(cn.Condition) || InBody(cn.Then) || InBody(cn.Else)) return true;
                        break;
                    case Ast.LoopNode lp:
                        if (InBody(lp.Body)) return true;
                        break;
                    case Ast.BranchModeNode bm3:
                        if (bm3.Options != null)
                            foreach (var opt in bm3.Options) if (InBody(opt)) return true;
                        break;
                    case Ast.DealDamageNode dd:
                        if (InNum(dd.Amount)) return true;
                        break;
                    case Ast.ModifyStatsNode ms2:
                        if (InNum(ms2.Attack) || InNum(ms2.Life)) return true;
                        break;
                    case Ast.ModifyCounterNode mc2:
                        if (mc2.Counter.Name == "spellboost") return true;
                        if (InNum(mc2.Delta)) return true;
                        break;
                    // 180 号文档 B3：这五类节点的数值同样可能引用 spellboost，
                    // 例如「抽 X 张牌，X 为魔力增幅次数」「召唤 X 个随从」
                    // 「对 1 个随从造成 X 点伤害」「使费用 -X」「返回 X 张」.
                    // 漏掉它们会让这些卡在手牌里永远拿不到 +1。
                    case Ast.ModifyCostNode mc3:
                        if (InNum(mc3.Value)) return true;
                        break;
                    case Ast.SpawnCardNode sp3:
                        if (InNum(sp3.Count)) return true;
                        break;
                    case Ast.RestoreLifeNode rl3:
                        if (InNum(rl3.Amount)) return true;
                        break;
                    case Ast.AdjustLifeNode adjust:
                        if (InNum(adjust.Value)) return true;
                        break;
                    case Ast.MoveZoneNode mz3:
                        if (mz3.Target != null && InNum(mz3.Target.Count)) return true;
                        break;
                    case Ast.SelectTargetNode st3:
                        if (st3.Target != null && InNum(st3.Target.Count)) return true;
                        break;
                }
            }
            return false;
        }

        foreach (var ab in def.Abilities)
        {
            if (ab == null) continue;
            bool hasTrigger = ab.Trigger != null && ab.Trigger.Event == CoreEvent.OnSpellboost;
            if (hasTrigger) return true;
            if (InBool(ab.Condition) || InBody(ab.Body)) return true;
        }
        return false;
    }

    /// <summary>一次己方随从进化为当时在手牌中的奥义或连结爆发提供一回合进度。</summary>
    internal static void BumpEvolutionGauges(IVmWorld world, RuntimeEntity follower)
    {
        if (follower.Zone != ZoneRef.Board || follower.Def?.Kind != Ast.CardKind.Follower) return;
        var skybound = world.Schema.Counter("skybound_gauge");
        var unionBurst = world.Schema.Counter("union_burst_gauge");
        foreach (var e in world.EnumerateZone(ZoneRef.Hand, follower.PlayerId))
        {
            if (UsesGauge(e.Def, skybound.Name))
                e.Counters[skybound] = e.Counters.GetValueOrDefault(skybound) + 1;
            if (UsesGauge(e.Def, unionBurst.Name)
                || e.Def?.PlayVariants?.Any(v => world is BattleState state
                    && UsesGauge(state.CardDefOf(v.CardId), unionBurst.Name)) == true)
                world.WriteEntityCounter(e, unionBurst, world.ReadEntityCounter(e, unionBurst) + 1);
        }
    }

    private static bool UsesGauge(Ast.CardDef def, string name)
        => (def?.Abilities?.Any(a => a != null && (UsesGauge(a.Condition, name) || UsesGauge(a.Body, name))) ?? false)
            || (def?.PlayVariants?.Any(v => UsesGauge(v.Condition, name)) ?? false);

    private static bool UsesGauge(Ast.BoolExpr condition, string name) => condition switch
    {
        Ast.CompareExpr c => UsesGauge(c.Left, name) || UsesGauge(c.Right, name),
        Ast.AndExpr a => a.Items.Any(x => UsesGauge(x, name)),
        Ast.OrExpr o => o.Items.Any(x => UsesGauge(x, name)),
        Ast.NotExpr n => UsesGauge(n.Inner, name),
        _ => false,
    };

    private static bool UsesGauge(Ast.NumExpr number, string name)
        => number != null && ((number.Op == Ast.NumOp.Counter && number.Counter.Name == name)
            || number.Args?.Any(n => UsesGauge(n, name)) == true || UsesGauge(number.Cond, name)
            || UsesGauge(number.Then, name) || UsesGauge(number.Else, name));

    private static bool UsesGauge(IReadOnlyList<Ast.EffectNode> body, string name)
        => body?.Any(n => UsesGauge(n?.If, name) || (n switch
        {
            Ast.ConditionalNode c => UsesGauge(c.Condition, name) || UsesGauge(c.Then, name) || UsesGauge(c.Else, name),
            Ast.LoopNode l => UsesGauge(l.Until, name) || UsesGauge(l.Body, name),
            Ast.BranchModeNode b => b.Options?.Any(o => UsesGauge(o, name)) == true,
            Ast.ModifyCounterNode c => c.Counter.Name == name,
            _ => false,
        })) == true;

    // ---------- 启动护符 / 融合 ----------

    /// <summary>
    /// 启动护符（Engage）：支付 Engage (N) 的 PP，发 OnEngage。
    /// 每回合每个护符只能启动 1 次。
    /// </summary>
    /// <summary>
    /// 这个护符现在能不能启动。纯查询，供 UI 与 GetLegalActions 使用。
    ///
    /// 早先没有这道检查：任何白板护符都能被启动，被沉默的也能，
    /// 而且费用要外部手填 —— 卡面上印的启动费完全没被读过。
    /// </summary>
    public bool CanEngageAmulet(int playerId, RuntimeEntity amulet, out int engageCost)
    {
        engageCost = 0;
        if (playerId != _state.ActivePlayer) return false;
        if (amulet == null || amulet.Zone != ZoneRef.Board || amulet.PlayerId != playerId) return false;
        if (amulet.EngagedThisTurn) return false;
        // 被沉默的实体没有能力，自然也不能启动。
        if (amulet.IsSilenced) return false;

        // 必须真的声明了 Engage —— 没有启动能力的护符是白板。
        var engage = FindEngageAbility(amulet);
        if (engage == null) return false;

        // 启动费写在能力的 Costs 里（CostKind.UsePp + label=engage）。
        foreach (var c in engage.Costs ?? Array.Empty<Ast.CostSpec>())
        {
            if (c.Kind != Ast.CostKind.UsePp) continue;
            if (c.Amount?.Op == Ast.NumOp.Const) engageCost = c.Amount.Value;
        }

        return AvailablePp(playerId) >= engageCost;
    }

    /// <summary>实体（含运行时授予）身上声明的 OnEngage 能力。</summary>
    private Ast.AbilityDef FindEngageAbility(RuntimeEntity e)
    {
        if (e?.Def?.Abilities != null)
            foreach (var ab in e.Def.Abilities)
                if (ab?.Trigger != null && ab.Trigger.Event == CoreEvent.OnEngage && !e.IsAbilityLost(ab)) return ab;
        foreach (var (ge, gab) in _state.GrantedAbilities)
            if (ge != null && ge.EntityId == e?.EntityId
                && gab?.Trigger != null && gab.Trigger.Event == CoreEvent.OnEngage && !e.IsAbilityLost(gab)) return gab;
        return null;
    }

    /// <summary>以卡面声明的启动费启动护符。</summary>
    public bool EngageAmulet(int playerId, RuntimeEntity amulet, CardVm vm)
    {
        if (!CanEngageAmulet(playerId, amulet, out int autoCost)) return false;
        return EngageAmuletCore(playerId, amulet, autoCost, vm);
    }

    public bool EngageAmulet(int playerId, RuntimeEntity amulet, int cost, CardVm vm)
    {
        // 显式传费用时也要过能力检查：能启动的前提是「它真有 Engage 能力」。
        if (!CanEngageAmulet(playerId, amulet, out int cardCost)) return false;
        // 卡面写了启动费就以卡面为准；卡面没写（0）才采用调用方给的值。
        int pay = cardCost > 0 ? cardCost : Math.Max(0, cost);
        return EngageAmuletCore(playerId, amulet, pay, vm);
    }

    private bool EngageAmuletCore(int playerId, RuntimeEntity amulet, int cost, CardVm vm)
    {
        if (!SpendPp(playerId, cost)) return false;

        amulet.EngagedThisTurn = true;
        // ced_engage 同样是编译器生成却从未写入的条件计数器（174 号文档 四.9）。
        var engKey = _schema.Counter("ced_engage");
        _state.WriteCounter(playerId, engKey, _state.ReadCounter(playerId, engKey) + 1);
        EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnEngage, Subject = EntityRef.From(amulet) });
        vm?.StepUntilBlocked();
        return true;
    }

    /// <summary>
    /// 融合（Fuse）：把关卡作为材料融合进 baseCard，累计 fuse_count / fuse_cost，发 OnFuse。
    /// 每个融合目标每回合只能融合 1 次。
    /// </summary>
    /// <summary>
    /// 这组卡能不能融合。纯查询，不改状态 —— 供 UI 判定与 GetLegalActions 枚举。
    ///
    /// 四条必须同时成立：主体可融合、材料在手、材料不是主体、材料满足声明条件。
    /// 早先 FuseCards 只检查了「都在手牌」，于是任意手牌都能喂进任意一张卡。
    /// </summary>
    public bool CanFuseCards(int playerId, RuntimeEntity baseCard,
                             IReadOnlyList<RuntimeEntity> materials, out string reason)
    {
        reason = "";
        if (playerId != _state.ActivePlayer) { reason = "不是你的回合"; return false; }
        if (baseCard == null || baseCard.Zone != ZoneRef.Hand || baseCard.PlayerId != playerId)
        { reason = "主体卡不在你的手牌"; return false; }
        if (baseCard.FusedThisTurn) { reason = "本回合已经融合过"; return false; }

        // 主体必须能融合 —— 否则任何一张手牌都能当融合台。
        // 两个判据任一成立即可：
        //   · HasFuse：卡面有 `Fuse: <材料>` 声明（编译器置位）
        //   · 存在 OnFuse 能力：手工构造的 CardDef 可能只写了能力
        if (baseCard.Def == null) { reason = "这张卡不能融合"; return false; }
        bool canFuse = baseCard.Def.HasFuse;
        if (!canFuse && baseCard.Def.Abilities != null)
            foreach (var ab in baseCard.Def.Abilities)
                if (ab?.Trigger != null && ab.Trigger.Event == CoreEvent.OnFuse) { canFuse = true; break; }
        if (!canFuse) { reason = "这张卡不能融合"; return false; }

        if (materials == null || materials.Count == 0)
        { reason = "没有融合材料"; return false; }

        var eval = new Vm.VmEval(_state);
        var seen = new HashSet<int>();
        foreach (var m in materials)
        {
            if (m == null || m.Zone != ZoneRef.Hand || m.PlayerId != playerId)
            { reason = "材料不在你的手牌"; return false; }
            if (m.EntityId == baseCard.EntityId)
            { reason = "不能把主体自己当材料"; return false; }
            if (!seen.Add(m.EntityId))
            { reason = "同一张材料出现了两次"; return false; }

            // `Fuse: Loot cards` / `Fuse: Artifact amulets` 的材料条件。
            var filter = baseCard.Def.FuseMaterialFilter;
            if (filter != null && filter.Where != null
                && !(filter.Where is Ast.ConstBoolExpr cb && cb.Value))
            {
                var sc = new Vm.VmScope { Owner = Core.ZoneScope.Self, Controller = playerId, Source = EntityRef.From(baseCard) };
                sc.BindRefs(Ast.TargetSpec.SlotItem, new[] { Vm.EntityRef.From(m) });
                // 必须归一化：Where 里的 HasKindExpr / HasTraitExpr 默认读 $self
                // （主体卡自己），而这里要判的是材料 m。
                // 不归一化时 Fuse: Loot cards / Fuse: Artifact amulets
                // 的条件恒为 false，材料一张都放不进去（180 号文档 B1）。
                if (!eval.EvalBool(Vm.CardVm.NormalizeWhereForItem(filter.Where), sc))
                { reason = "材料不满足融合条件"; return false; }
            }
        }
        return true;
    }

    public bool FuseCards(int playerId, RuntimeEntity baseCard,
                          IReadOnlyList<RuntimeEntity> materials, CardVm vm)
    {
        if (!CanFuseCards(playerId, baseCard, materials, out _)) return false;

        int totalCost = 0;
        foreach (var m in materials) totalCost += m.Cost;

        // 三个计数器全部挂在**这张卡**上，不是玩家级 —— 卡面写的是
        // 「Fused to **this card**」，是这张卡各自的累计。
        //   fuse_count：融合了几次
        //   fuse_cost ：材料总费用（Striker / Fortifier 的分档判据）
        //   fuse_kinds：不同卡号的数量（Ominous Artifact α 的 both / Sinciro 的 X）
        var fuseCountKey = _schema.Counter("fuse_count");
        var fuseCostKey = _schema.Counter("fuse_cost");
        var fuseKindsKey = _schema.Counter("fuse_kinds");

        baseCard.Counters.TryGetValue(fuseCountKey, out int fc);
        baseCard.Counters.TryGetValue(fuseCostKey, out int fcost);
        // 《76-c》2.3-C：fuse_count += **材料张数**（不是「融合了几次」）。
        // 单选材料时 +1 与 +N 无区别，但 UI 一次勾选多张、或联机同批下发的
        // 多材料融合只会 +1，导致 Sinciro 的 X（= fuse_kinds）与
        // 「已融合 N 张」类判据全部偏小（181 号文档 3）。
        baseCard.Counters[fuseCountKey] = fc + materials.Count;
        baseCard.Counters[fuseCostKey] = fcost + totalCost;

        // 种类数按「这张卡历史融合过的不同卡号」计。
        // 记录放在 FusedKinds 集合里而不是只留一个整数，
        // 否则同名材料重复喂会把 kinds 也算上去。
        var fusedRefs = new List<EntityRef>(materials.Count);
        foreach (var m in materials)
        {
            int mid = m.Def?.CardId ?? 0;
            if (mid != 0) baseCard.FusedKinds.Add(mid);
        }
        baseCard.Counters[fuseKindsKey] = baseCard.FusedKinds.Count;

        // 被融合吞掉的材料卡「离场但不在任何区域」（76-c 2.3-C）：
        // 不进墓场、不加 shadow、不触发 OnDiscard / OnLeaveField / 谢幕曲。
        // 之前走 Cemetery，于是融合反而给亡者召还喂了肥料，
        // 还顺带把墓场计数与 shadow 数都算高了。
        foreach (var m in materials)
        {
            // 材料进**融合素材区**，实体保留（不再销毁）。
            //
            // 之前是 MoveEntity(None) + RemoveEntity，材料彻底消失：
            // 既没法按卡号去重数 fuse_kinds，UI 也展示不了这张卡吃了什么。
            // 迁移仍走 MoveEntity，但目标区是 FuseMaterial —— 那里不在
            // 「离开战场」的判定范围内（材料本来就在手牌），所以不会误发
            // OnLeaveField；下方再显式挡掉 OnDiscard。
            bool wasInHand = m.Zone == ZoneRef.Hand;
            _state.Players[playerId].FusedSnapshotsThisMatch.Add(m.TakeSnapshot());
            m.FusedIntoId = baseCard.EntityId;
            _state.MoveEntity(m, ZoneRef.FuseMaterial, playerId);
            if (m.Zone == ZoneRef.FuseMaterial)
            {
                var material = EntityRef.From(m);
                fusedRefs.Add(material);
                EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnFusedMaterial, Subject = material,
                    Object = EntityRef.From(baseCard), PlayerId = playerId });
            }
            if (wasInHand && m.Zone != ZoneRef.FuseMaterial)
            {
                // 极端兜底：迁移被拒时至少别让它留在手牌里当双份材料。
                m.Zone = ZoneRef.None;
                _state.RemoveEntity(m);
            }
        }

        baseCard.FusedThisTurn = true;
        EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnFuse, Subject = EntityRef.From(baseCard),
            PlayerId = playerId, Amount = fusedRefs.Count, RelatedCards = fusedRefs });
        vm?.StepUntilBlocked();
        return true;
    }

    // ---------- 后手额外能量点 ----------

    /// <summary>
    /// 后手玩家「激活」额外能量点：只写独立槽位 BonusPp，不改 pp / max_pp。
    /// 一局两次，第 1~5 回合一次、第 6 回合起一次，每回合最多激活一次。
    /// 是否算用掉，取决于扣费那一刻有没有真正借用到这个槽位。
    /// </summary>
    /// <summary>现在能不能按额外能量点。纯查询，与 UseExtraPp 的前置判定对齐。</summary>
    public bool CanUseExtraPp(int playerId)
    {
        if (!_state.Rules.EnableExtraPpForSecondPlayer) return false;
        if (playerId == _state.FirstPlayer) return false;      // 只有后手有（先手由本局决定）
        if (playerId != _state.ActivePlayer) return false;      // 只能在自己回合
        var pl = _state.Players[playerId];
        if (pl.UsedExtraPpThisTurn) return false;
        bool earlyTurn = _state.PlayerTurnNumber(playerId) <= _state.Rules.ExtraPpEarlyPhaseLastTurn;
        return earlyTurn ? !pl.UsedEarlyExtraPp : !pl.UsedLateExtraPp;
    }

    public bool UseExtraPp(int playerId)
    {
        // 直接复用 CanUseExtraPp：两份判定各写一遍必然漂移 ——
        // 早先 CanUseExtraPp 读了规则，UseExtraPp 却写死 5 且不检查开关，
        // 于是关掉 EnableExtraPpForSecondPlayer 后仍能直接调用加成。
        if (!CanUseExtraPp(playerId)) return false;
        var p = _state.Players[playerId];
        // 这里只记「本回合已激活」，绝不记 Early/Late 已消耗。
        // Early/Late 的消耗发生在 SpendPp 真正借用槽位的那一刻。
        p.UsedExtraPpThisTurn = true;
        p.BonusPp = 1;
        return true;
    }

    // ---------- 进化 ----------

    /// <summary>普通进化。先手第 5 回合 / 后手第 4 回合解锁，消耗 1 ep。</summary>
    public bool CanEvolve(int playerId) => CanEvolve(playerId, null);

    /// <summary>
    /// 能否手动进化。
    ///
    /// 传入 unit 时会检查「无需进化点即可进化」：持有该关键词的随从
    /// 即使 EP 为 0 也能进化，且进化时不扣点。
    /// </summary>
    public bool CanEvolve(int playerId, RuntimeEntity unit)
    {
        if (playerId != _state.ActivePlayer) return false;
        var p = _state.Players[playerId];
        if (p.ManualEvolvedThisTurn) return false;

        if (_state.PlayerTurnNumber(playerId) < _state.Rules.EvolveUnlockTurn(playerId, _state.FirstPlayer)) return false;

        if (unit != null && _state.HasEffectiveKeyword(unit, _schema.Keyword("cannot_evolve_with_ep"))) return false;

        // 走 HasEffectiveKeyword：光环授予的「无需进化点进化」同样要生效。
        if (unit != null && _state.HasEffectiveKeyword(unit, _schema.Keyword("free_evolve")))
            return true;

        var epKey = _schema.Counter("ep");
        return _state.ReadCounter(playerId, epKey) > 0;
    }

    /// <summary>超进化。先手第 7 回合 / 后手第 6 回合解锁，消耗 1 sep。</summary>
    public bool CanSuperEvolve(int playerId) => CanSuperEvolve(playerId, null);

    /// <summary>能否手动超进化；持有 free_super_evolve 时即使是 0 点也允许。</summary>
    public bool CanSuperEvolve(int playerId, RuntimeEntity unit)
    {
        if (!_state.Rules.SuperEvolutionEnabled) return false;
        if (playerId != _state.ActivePlayer) return false;
        var p = _state.Players[playerId];
        if (p.ManualEvolvedThisTurn) return false;

        if (_state.PlayerTurnNumber(playerId) < _state.Rules.SuperEvolveUnlockTurn(playerId, _state.FirstPlayer)) return false;

        if (unit != null && _state.HasEffectiveKeyword(unit, _schema.Keyword("free_super_evolve")))
            return true;

        var sepKey = _schema.Counter("sep");
        return _state.ReadCounter(playerId, sepKey) > 0;
    }

    /// <summary>
    /// 事件出口：优先走 _state.EmitEvent（会同时写入 EventLog 并转发给 VM），
    /// 只有在没有 TriggerSink 且有 vm 时才退化为直接入列。
    ///
    /// 早先这里直接 vm?.EnqueueEvent —— 绕过了 EventLog，
    /// 前端 ConsumeNewEventsToVfx 读不到任何记录，
    /// 于是「手动进化」「回合开始/结束」的演出全是空气。
    /// </summary>
    private void EmitOrEnqueue(CardVm vm, VmEvent ev)
    {
        if (ev == null) return;
        if (_state.TriggerSink != null || vm == null) _state.EmitEvent(ev);
        else { _state.EventLog.Add(ev); vm.EnqueueEvent(ev); }
    }

    public bool Evolve(int playerId, RuntimeEntity e, bool super, CardVm vm)
    {
        // 必须把 e 传进去：否则持有 free_evolve / free_super_evolve 的随从
        // 在 EP/SEP 为 0 时会被这道守卫挡掉，关键词形同虚设。
        bool ok = super ? CanSuperEvolve(playerId, e) : CanEvolve(playerId, e);
        if (!ok) return false;
        if (e == null || e.Zone != ZoneRef.Board || e.PlayerId != playerId) return false;
        if (e.IsEvolved) return false;

        if (!super && !_state.HasEffectiveKeyword(e, _schema.Keyword("free_evolve"))
            && !CostExecutor.TrySpendEp(_state, playerId, 1))
            return false;
        var p = _state.Players[playerId];
        p.ManualEvolvedThisTurn = true;

        if (super)
        {
            // 「无需超进化点即可超进化」：不扣点，其余流程完全不变。
            if (!_state.HasEffectiveKeyword(e, _schema.Keyword("free_super_evolve")))
            {
                var sepKey = _schema.Counter("sep");
                _state.WriteCounter(playerId, sepKey, _state.ReadCounter(playerId, sepKey) - 1);
            }
        }
        e.ApplyEvolution(_state.Rules, super);

        // 超进化同时触发 Evolve 与 Super-Evolve 两种能力（官方铁律）。
        // 之前无论普通还是超进化都只发 OnEvolve，
        // 导致所有「Super-Evolve:」能力在手动超进化时永远不触发。
        var evoKey = _schema.Counter("evolve_count");
        _state.WriteCounter(playerId, evoKey, _state.ReadCounter(playerId, evoKey) + 1);

        BumpEvolutionGauges(_state, e);

        EmitOrEnqueue(vm, new VmEvent
        {
            Kind = CoreEvent.OnEvolve,
            Subject = EntityRef.From(e),
            PlayerId = playerId,
            IsManualEvolve = true,
        });
        if (super)
        {
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnSuperEvolve,
                Subject = EntityRef.From(e),
                PlayerId = playerId,
                IsManualEvolve = true,
            });
        }
        if (e.Life <= 0) _state.ProcessStateBasedActions();
        vm?.StepUntilBlocked();
        return true;
    }

    // ---------- 胜负 ----------

    /// <summary>返回获胜方，-1 表示未结束，-2 表示平局（双方同时到 0）。</summary>
    /// <summary>
    /// 胜负判定：返回获胜方（0/1），-1 未结束，-2 平局。
    ///
    /// 三条判负来源：
    ///   1. 主战者生命归零
    ///   2. 牌组抽空（且牌组底部没有「胜利的卡牌」）
    ///   3. 抽空时持有「胜利的卡牌」-> 反而获胜
    /// </summary>
    public int Winner() => _state.Winner();
}
````

## `game/src/KernelV3/Battle/CombatResolver.cs`

````csharp
using ShadowverseFan.KernelV3.Ast;
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

// ============================================================================
// 攻击合法性校验 + 战斗五步时序
//
// 这一层把「随从乱打人」的错误挡在门外：
//   · 召唤失调的随从不能攻击
//   · 突进/进化只能打随从，不能打脸
//   · 有守护时只能打守护
//   · 潜伏/威慑永远不能被选为目标
// ============================================================================

public sealed class CombatResolver
{
    private readonly BattleState _state;
    private readonly GameSchema _schema;

    public CombatResolver(BattleState state, GameSchema schema)
    {
        _state = state;
        _schema = schema ?? state.Schema;
    }

    /// <summary>
    /// 该实体此刻是否有效持有某个关键词。
    ///
    /// 必须走 BattleState.HasEffectiveKeyword 而不是直接查 Keywords：
    /// 「当本卡在场时，我方所有其他随从获得【守护】」这类光环授予的词条
    /// 根本不在目标实体的 Keywords 里，直接查会让守护彻底失效。
    /// </summary>
    private bool Has(RuntimeEntity e, string keyword)
        => _state.HasEffectiveKeyword(e, _schema.Keyword(keyword));

    /// <summary>攻击是否合法。返回 false 时 reason 说明原因。</summary>
    public bool CanAttack(RuntimeEntity attacker, RuntimeEntity defender, out string reason)
        => CanAttack(attacker, defender, skipWard: false, out reason);

    public bool CanAttackIgnoringWard(RuntimeEntity attacker, RuntimeEntity defender)
        => CanAttack(attacker, defender, skipWard: true, out _);

    private bool CanAttack(RuntimeEntity attacker, RuntimeEntity defender, bool skipWard, out string reason)
    {
        reason = null;
        if (attacker == null) { reason = "攻击者为空"; return false; }
        if (attacker.Zone != ZoneRef.Board) { reason = "攻击者不在场上"; return false; }
        if (!_state.Rules.AllowZeroDamageAttacks && CombatDamage(attacker) <= 0)
        { reason = "战斗伤害为 0"; return false; }

        // 「不能攻击」关键词（cannot_attack）。
        // 卡面写 Can't attack 的随从之前照样能打人。
        if (Has(attacker, "cannot_attack")) { reason = "该随从不能攻击"; return false; }
        if (Has(attacker, "maneuver") && !attacker.IsManeuvering) { reason = "操控随从需要驾驶者"; return false; }
        if (defender == null) { reason = "目标为空"; return false; }

        bool isLeaderTarget = defender.Zone == ZoneRef.Leader;
        if (!isLeaderTarget && defender.Zone != ZoneRef.Board) { reason = "目标不在场上"; return false; }
        if (defender.PlayerId == attacker.PlayerId) { reason = "不能攻击自己方的目标"; return false; }

        // 护符没有攻击力和生命值，不能被攻击，也不会被打（76-c 1.1）。
        // 少了这道守卫，护符的 Life 会被打成负数并永久留在场上：
        // ProcessStateBasedActions 按 Kind 跳过非随从，没人回收它。
        if (!isLeaderTarget && defender.Def != null && defender.Def.Kind != Ast.CardKind.Follower)
        { reason = "护符不能被攻击"; return false; }

        // 「Can't attack leaders」只封主战者；随从照打（76-c 3.1 第 1 条）。
        // 「Can't attack followers」是对称的另一半。
        if (isLeaderTarget && Has(attacker, "cannot_attack_leaders"))
        { reason = "该随从不能攻击主战者"; return false; }
        if (!isLeaderTarget && Has(attacker, "cannot_attack_followers"))
        { reason = "该随从不能攻击随从"; return false; }
        if (!isLeaderTarget && Has(attacker, "cannot_attack_followers_without_ward") && !Has(defender, "ward"))
        { reason = "该随从只能攻击有守护的随从或主战者"; return false; }

        // 攻击次数上限
        int maxAttacks = 1;
        var maxKey = _schema.Keyword("max_attacks_per_turn");
        if (attacker.KeywordValues.TryGetValue(maxKey, out var mv)) maxAttacks = mv;
        if (attacker.AttacksThisTurn >= maxAttacks) { reason = "本回合攻击次数已用尽"; return false; }

        // 召唤失调
        if (attacker.EnteredTurn >= _state.PlayerTurnNumber(attacker.PlayerId))
        {
            bool storm = Has(attacker, "storm");
            bool rush = Has(attacker, "rush") || attacker.IsEvolved || attacker.IsSuperEvolved;
            if (!storm && !rush) { reason = "召唤失调，且没有疾走或突进"; return false; }
            if (!storm && isLeaderTarget) { reason = "突进/进化当回合不能攻击主战者"; return false; }
        }

        // 目标过滤（官方术语表：潜行 / 威慑 / 灵气）
        if (!isLeaderTarget)
        {
            if (Has(defender, "ambush"))    { reason = "潜行(Ambush)的随从不能被攻击"; return false; }
            if (Has(defender, "intimidate")){ reason = "威慑(Intimidate)的随从不能被随从攻击"; return false; }
            if (AttackValueBlocksTarget(attacker, defender))
            { reason = "该目标不能被此攻击力的随从攻击"; return false; }
            // 灵气(aura) 不在这里：它只阻止被对手能力选中，
            // 随从仍然可以正常攻击它。写在这里会让灵气随从无法被打。
        }

        // 守护
        bool ignoresWard = skipWard || Has(attacker, "ignores ward");
        if (!ignoresWard)
        {
            // 守护与威慑同时拥有时「守护失效」（76-c 3.1 / 76-d Phase 5 第 5 条）：
            // 威慑随从本来就不能被随从攻击，若它还参与守护过滤，
            // 就会出现「只能打守护」与「守护不能被打」同时成立 —— 玩家一手都打不出。
            var guards = _state.EnumerateZone(ZoneRef.Board, defender.PlayerId)
                .Where(e => Has(e, "ward") && !Has(e, "ambush") && !Has(e, "intimidate") && !AttackValueBlocksTarget(attacker, e))
                .ToList();
            if (guards.Count > 0)
            {
                if (isLeaderTarget) { reason = "敌方有守护随从，不能攻击主战者"; return false; }
                if (!guards.Any(g => g.EntityId == defender.EntityId))
                { reason = "敌方有守护随从，只能攻击守护"; return false; }
            }
        }

        return true;
    }

    private bool AttackValueBlocksTarget(RuntimeEntity attacker, RuntimeEntity defender)
    {
        var keyword = _schema.Keyword("cannot_be_attacked_by_attack");
        return _state.HasEffectiveKeywordValue(defender, keyword, Math.Max(0, attacker.Attack), fallback: 1);
    }

    /// <summary>战斗五步时序：宣告 -> OnAttack -> 伤害 -> OnDamaged -> SBA。</summary>
    /// <summary>
    /// 攻击结算 12 步（R-5.2）。
    /// 每一步都要先检查双方是否还在场，离场则跳过后续的交战与伤害交换。
    /// </summary>
    public void ExecuteCombat(RuntimeEntity attacker, RuntimeEntity defender, CardVm vm)
    {
        if (!CanAttack(attacker, defender, out var reason))
            throw new InvalidOperationException("非法攻击：" + reason);

        // 交战上下文：超进化溢出 1 点要绑定到「破坏防守方的那一瞬间」，
        // 由 BattleState.DestroyEntity 在发出 OnDestroy 之前结算，
        // 保证飞脸伤害永远先于谢幕曲（179 号文档 P0-4）。
        var prevAttacker = _state.CurrentCombatAttacker;
        var prevDefender = _state.CurrentCombatDefender;
        var prevCombat = _state.CurrentCombat;
        int attackEntry = attacker.EntrySerial;
        var attackTarget = EntityRef.From(defender);
        _state.CurrentCombatAttacker = attacker;
        _state.CurrentCombatDefender = defender;
        // 超进化溢出由 DestroyEntity/DestroyByState 在破坏瞬间唯一结算，
        // 且必须复用本 resolver 的统一伤害管线（180 号文档 A1）。
        _state.CurrentCombat = this;

        // 1. 攻击宣言：计数与潜行解除
        attacker.AttacksThisTurn++;
        attacker.AttackedThisTurn = true;

        // 我方随从本回合攻击次数 +1。
        // 用计数器而不是「遍历战场数 AttackedThisTurn」：
        // 随从可能在这一击之后就被消灭，遍历会漏掉它已经攻击过的事实。
        var allyAtkKey = _schema.Counter("turn_ally_attacks");
        _state.WriteCounter(attacker.PlayerId, allyAtkKey,
                            _state.ReadCounter(attacker.PlayerId, allyAtkKey) + 1);
        attacker.CurrentAttackHitLeader = defender.Zone == ZoneRef.Leader;

        // 玩家级历史记录：本回合是否有我方随从打过主战者。
        // 与上面的 attacker.CurrentAttackHitLeader 是**两件事**：
        // 前者描述「这一个随从这一击打的是谁」，后者是「我方上回合有没有打过脸」，
        // 供《利牙》这类法术读取（法术自身永远不会有 CurrentAttackHitLeader）。
        if (defender.Zone == ZoneRef.Leader)
            _state.WriteCounter(attacker.PlayerId,
                                _schema.Counter("ally_attacked_leader_this_turn"), 1);
        var ambushKw = _schema.Keyword("ambush");
        if (attacker.Keywords.Contains(ambushKw)) attacker.Keywords.Remove(ambushKw);

        // 2. 攻击方【攻撃時】/【交戦時】
        // Object 必须带上被攻击方：「每当 X 攻击随从/主战者时」
        // 的 SecondaryFilter 就是靠它判断目标类型的，缺了它谓词恒假。
        EmitOrEnqueue(vm, new VmEvent
        {
            Kind = CoreEvent.OnAttack,
            Subject = EntityRef.From(attacker),
            Object = EntityRef.From(defender),
        });

        bool isFollowerTarget = defender.Zone == ZoneRef.Board;
        EmitOrEnqueue(vm, new VmEvent
        {
            Kind = CoreEvent.OnAttacked,
            Subject = EntityRef.From(defender),
            Object = EntityRef.From(attacker),
        });

        // 3. 交战（Clash）——**双方各触发一次**。
        // 事件主体永远是「这张卡自己」，Object 永远是对面的那一方，
        // 于是 $self 指自己、$opposing 指对面，两侧的 Clash: 都写得通。
        if (isFollowerTarget)
        {
            // 攻击方的交戦時
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnClash,
                Subject = EntityRef.From(attacker),
                Object = EntityRef.From(defender),
            });
            vm?.StepUntilBlocked();
            _state.ProcessStateBasedActions(attacker != null && attacker.IsSuperEvolved);

            // 被攻击方的交戦時。只有双方都还在场才触发：
            // 若攻击方在第 2 步就用能力破坏了对方，对方已经不在场，跳过。
            //
            // 这一步**也必须进续体**：攻击方的 Strike:/Clash: 可能弹出手选目标，
            // 上面那次 StepUntilBlocked 会挂起。此时玩家还没选、防守方还活着，
            // 直接往下走就会把防守方的 Clash 提前塞进队列 —— 等玩家选完把防守方
            // 打死后，它的 Clash 依然会诈尸执行。
            if (vm != null)
            {
                vm.EnqueueContinuation(() =>
                {
                    if (attacker.Zone != ZoneRef.Board || defender.Zone != ZoneRef.Board) return;
                    // 必须走 EmitOrEnqueue：这条是**被攻击方**的交战事件。
                    // 漏改会绕过 EventLog，前端读不到防守方的 Clash，
                    // 「交战时」的防守方演出与能力触发全都不响应。
                    EmitOrEnqueue(vm, new VmEvent
                    {
                        Kind = CoreEvent.OnClash,
                        Subject = EntityRef.From(defender),
                        Object = EntityRef.From(attacker),
                        PlayerId = defender.PlayerId,
                    });
                });
            }
            else if (attacker.Zone == ZoneRef.Board && defender.Zone == ZoneRef.Board)
            {
                EmitOrEnqueue(vm, new VmEvent
                {
                    Kind = CoreEvent.OnClash,
                    Subject = EntityRef.From(defender),
                    Object = EntityRef.From(attacker),
                });
            }
        }

        _state.ProcessStateBasedActions(attacker != null && attacker.IsSuperEvolved);

        // 超进化溢出 1 点**不在这里**结算（180 号文档 A1）。
        //
        // 它已由 BattleState.DestroyEntity / DestroyByState 在「破坏防守方的那一瞬间」
        // 唯一结算（SettleSuperEvolveOverflowOnDestroy），从而保证飞脸伤害
        // 永远先于谢幕曲入列（174 号文档 二.5 / 76-c 3.2 第 4、10 步）。
        // 这里再判一次 defender.Zone == Cemetery 会与破坏瞬间重复结算，
        // 实测每次超进化击杀打敌方主战者 **2 血**。
        bool overflowPaid = true;

        // ── 第 4～12 步：战斗结算主体 ──
        //
        // 必须排进宿主续体：第 2/3 步的【攻撃時】/【交戦時】能力可能弹出手选目标，
        // VM 会挂起等玩家输入。若这之后仍写成同步代码，玩家还没选，
        // 双方伤害就已经交换、Bane 就已经判死 —— 战斗时序被整个跳过。
        if (vm != null)
        {
            vm.EnqueueContinuation(() =>
            {
                ResolveCombatBody(attacker, defender, vm, isFollowerTarget, overflowPaid);
                // 交战结束：清掉上下文，避免下一次不相干的破坏被误判成溢出。
                _state.CurrentCombatAttacker = prevAttacker;
                _state.CurrentCombatDefender = prevDefender;
                _state.CurrentCombat = prevCombat;
                vm.EnqueueContinuation(EmitAfterAttack);
            });
            vm.StepUntilBlocked();
        }
        else
        {
            ResolveCombatBody(attacker, defender, vm, isFollowerTarget, overflowPaid);
            _state.CurrentCombatAttacker = prevAttacker;
            _state.CurrentCombatDefender = prevDefender;
            _state.CurrentCombat = prevCombat;
            EmitAfterAttack();
        }

        void EmitAfterAttack()
        {
            if (attacker.Zone != ZoneRef.Board || attacker.EntrySerial != attackEntry) return;
            EmitOrEnqueue(vm, new VmEvent
            {
                Kind = CoreEvent.OnAfterAttack, PlayerId = attacker.PlayerId,
                Subject = EntityRef.From(attacker), Object = attackTarget,
            });
        }
    }

    /// <summary>战斗第 4～12 步：能力溢出伤害 → 伤害交换 → Bane 判死 → 谢幕曲。</summary>
    private void ResolveCombatBody(RuntimeEntity attacker, RuntimeEntity defender, CardVm vm,
                                   bool isFollowerTarget, bool overflowPaid = false)
    {
        if (attacker == null) return;

        // 第 2～3 步的能力可能已经把某一方带走，主体结算前必须重新确认。
        if (attacker.Zone != ZoneRef.Board) { _state.ProcessStateBasedActions(); return; }

        // 超进化溢出已由破坏瞬间唯一结算（180 号文档 A1），此处不再判、不再扣。

        // 5/6. 双方因【攻撃時】/【交戦時】诱发的效果
        vm?.StepUntilBlocked();

        if (attacker.Zone != ZoneRef.Board) { _state.ProcessStateBasedActions(); return; }

        int atk = CombatDamage(attacker);
        bool defenderHasBane = isFollowerTarget && Has(defender, "bane");
        bool attackerHasBane = Has(attacker, "bane");
        bool exchangedWithFollower = false;
        int attackDamage = 0;

        // 7. 攻击方造成伤害
        if (defender.Zone == ZoneRef.Leader)
        {
            // 必须标成 Combat：否则主战者的「不受战斗伤害 / 战斗减伤 / 上限」
            // 对随从平 A 完全失效，反而被「不受能力伤害」莫名挡住。
            int dealt = ApplyDamage(defender, atk, attacker.PlayerId, vm,
                                    Ast.DamageSourceMask.Combat, attacker);
            attackDamage = dealt;
            ApplyDrain(attacker, dealt, vm);
        }
        else if (defender.Zone == ZoneRef.Board)
        {
            exchangedWithFollower = true;
            // 双方在交换伤害前取值，避免本次受伤先降低了反击伤害。
            int retaliation = CombatDamage(defender);
            // 屏障必须在伤害管线之前取快照：ApplyDamage 命中屏障时会当场把
            // barrier 关键词删掉，之后再 Has() 永远为 false，
            // 于是「被屏障抵消」与「真的造成 0 点伤害」无从区分，Bane 直接破坏对方。
            bool defenderHadBarrier = Has(defender, "barrier");
            // 攻击方的屏障同样要取快照：反击伤害打进来时它会被当场删掉。
            bool attackerHadBarrier = Has(attacker, "barrier");

            // 8. 被攻击方反击
            int dealtToDefender = ApplyDamage(defender, atk, attacker.PlayerId, vm,
                                               Ast.DamageSourceMask.Combat, attacker);
            attackDamage = dealtToDefender;
            ApplyDrain(attacker, dealtToDefender, vm);
            int dealtToAttacker = ApplyDamage(attacker, retaliation, defender.PlayerId, vm,
                                               Ast.DamageSourceMask.Combat, defender);
            // 【虹吸 Drain】只在「主动发动攻击造成伤害」时回血。
            // 被攻击方的反击不触发它自己的 Drain（官方定义）。
            // 之前这里也调了 ApplyDrain(defender, ...)，
            // 于是带 Drain 的随从被打时也会回血。

            // 9. 双方体力 <= 0 的破坏；必杀（Bane）即使 0 伤害也破坏。
            // 例外：伤害被屏障 Barrier 抵消时， Bane 不生效（R-6.1）。
            bool blockedByBarrier = dealtToDefender == 0 && defenderHadBarrier;
            if (attackerHasBane && !blockedByBarrier && defender.Zone == ZoneRef.Board)
                _state.DestroyEntity(defender, byRule: false, bySuperEvolved: attacker.IsSuperEvolved);
            // 反击的 Bane 同样被屏障抵消（R-6.1 对称适用）。
            bool blockedAttackerByBarrier = dealtToAttacker == 0 && attackerHadBarrier;
            if (defenderHasBane && !blockedAttackerByBarrier && attacker.Zone == ZoneRef.Board)
                _state.DestroyEntity(attacker, byRule: false, bySuperEvolved: false);
        }

        _state.ProcessStateBasedActions(attacker != null && attacker.IsSuperEvolved);

        if (attackDamage > 0)
            EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnAttackDamage,
                Subject = EntityRef.From(attacker), Object = EntityRef.From(defender), Amount = attackDamage });
        if (exchangedWithFollower && attacker.Zone == ZoneRef.Board && defender.Zone == ZoneRef.Cemetery)
            EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnAttackDestroy,
                Subject = EntityRef.From(attacker), Object = EntityRef.From(defender) });

        // 10. 超进化溢出 1 点（交战破坏对方随从时）——
        // 同样已由破坏瞬间唯一结算（180 号文档 A1），这里不再重复扣。

        // 11/12. 被破坏随从的谢幕曲等诱发效果
        // 顺序铁律（R-3.2 第 11/12 步）：
        //   先结算攻击方（当前回合玩家）在第 9 步入列的谢幕曲，
        //   再结算被攻击方（非当前回合玩家）的同类能力。
        // 既然队列已按「主客场 + 旧→新」排序，这里只需在
        // 每个待机能力结算前确保它仍在正确的主客场序上。
        vm?.StepUntilBlocked();
        _state.ProcessStateBasedActions(attacker != null && attacker.IsSuperEvolved);

        // 两轮收尾：第一轮解决破坏时新产生的待机能力，
        // 第二轮解决那些能力再次引发的破坏（例如谢幕曲再造成伤害）。
        // 不做无限循环：最多两轮，避免互相触发无休止。
        vm?.StepUntilBlocked();
        _state.ProcessStateBasedActions(attacker != null && attacker.IsSuperEvolved);
    }

    /// <summary>
    /// 统一伤害管线：超进化免伤 -> 易伤 -> 伤害上限 -> 屏障 -> 扣血 -> OnDamaged。
    /// </summary>
    /// <summary>统一伤害管线。返回本次**实际扣减**的生命值（被屏障抵消时为 0）。</summary>
    /// <summary>
    /// 事件出口：优先走 _state.EmitEvent（同时写入 EventLog 并转发给 VM）。
    ///
    /// 早先这里全是 vm?.EnqueueEvent —— 绕过了 EventLog，
    /// 前端读不到任何战斗事件，所以「伤害飘字、攻击冲撞、
    /// 吸血回复」全部是空气。
    /// </summary>
    private void EmitOrEnqueue(CardVm vm, VmEvent ev)
    {
        if (ev == null) return;
        if (_state.TriggerSink != null || vm == null) _state.EmitEvent(ev);
        else { _state.EventLog.Add(ev); vm.EnqueueEvent(ev); }
    }

    private int CombatDamage(RuntimeEntity unit)
        => Has(unit, "combat_damage_by_life") ? unit.Life : unit.Attack;

    public int ApplyDamage(RuntimeEntity target, int amount, int sourcePlayerId,
                           CardVm vm = null,
                           DamageSourceMask source = DamageSourceMask.Ability,
                           RuntimeEntity sourceEntity = null)
    {
        bool resolveZero = _state.Rules.ResolveZeroDamageEvents;
        if (target == null || amount < 0 || (amount == 0 && !resolveZero)) return 0;

        if (target.Zone == ZoneRef.Leader && Has(target, "redirect_damage_to_enemy_leader"))
        {
            // 每次伤害最多改向一次，避免双方同时拥有改向能力时来回跳转。
            target = _state.Players[1 - target.PlayerId].Leader ?? target;
        }

        if (target.IsSuperEvolved && _state.ActivePlayer == target.PlayerId) return 0;

        // ---- 绝对免疫：按伤害来源精确拦截 ----
        //
        // 「不受任何伤害」永远生效；
        // 「不受战斗伤害」「不受能力伤害」只拦对应来源。
        // immune_effects 蕴含免疫能力伤害，但战斗伤害照常。
        var kwImmuneAll = _schema.Keyword("immune_damage");
        var kwImmuneCombat = _schema.Keyword("immune_combat_damage");
        var kwImmuneAbility = _schema.Keyword("immune_ability_damage");
        var kwImmuneEffects = _schema.Keyword("immune_effects");
        var kwImmuneEffectsXS = _schema.Keyword("immune_effects_except_stats");

        if (_state.HasEffectiveKeyword(target, kwImmuneAll)) return 0;
        if ((source & DamageSourceMask.Combat) != 0
            && _state.HasEffectiveKeyword(target, kwImmuneCombat)) return 0;
        if ((source & DamageSourceMask.Ability) != 0
            && (_state.HasEffectiveKeyword(target, kwImmuneAbility)
                || _state.HasEffectiveKeyword(target, kwImmuneEffects)
                || _state.HasEffectiveKeyword(target, kwImmuneEffectsXS))) return 0;

        // ---- 动态伤害修正：严格按 76-c 4.2 的两阶段顺序 ----
        //
        // 第 2 步：先汇总**全部增减**（造成侧 + 受到侧 + 易伤）。
        // 第 3 步：再汇总**全部上限**（造成侧 + 受到侧 + damage_cap）。
        //
        // 早先把易伤加在 ApplyTakenModifiers（内部已含 TakenCap）之后，
        // 于是 +1 易伤能突破「受到伤害上限」；而且基础伤害被减伤扣到 0 时
        // 提前 return 0，把易伤整个吞掉（179 号文档 P1-11）。
        amount = _state.ApplyDealtDelta(sourcePlayerId, sourceEntity, amount, source);
        amount = _state.ApplyTakenDelta(target, amount, source);

        var bonusKey = _schema.Keyword("damage_taken_bonus");
        if (target.KeywordValues.TryGetValue(bonusKey, out var bonus)) amount += bonus;
        if (amount <= 0 && !resolveZero) return 0;
        amount = Math.Max(0, amount);
        // 记录上限截断前的伤害量（供疫病假面等「免伤并按原伤害减倒数」能力通过 event_secondary_amount 读取）。
        int preCapAmount = amount;

        amount = _state.ApplyDealtCap(sourcePlayerId, sourceEntity, amount, source);
        amount = _state.ApplyTakenCap(target, amount, source);

        var capKey = _schema.Keyword("damage_cap");
        if (target.KeywordValues.TryGetValue(capKey, out var cap)) amount = Math.Min(amount, cap);
        if (amount <= 0 && !resolveZero) return 0;
        amount = Math.Max(0, amount);

        var barrierKey = _schema.Keyword("barrier");
        // 必须走 HasEffectiveKeyword：光环授予的屏障同样要拦。
        if (amount > 0 && _state.HasEffectiveKeyword(target, barrierKey))
        {
            // 移除要覆盖**三种来源**：实体 Keywords、限时授予的 TempModifiers、
            // 以及 GrantAbilityNode 的 _granted。早先只写 Keywords.Remove，
            // 于是被授予的屏障永远删不掉，变成无限屏障（179 号文档 P1-11）。
            target.Keywords.Remove(barrierKey);
            _state.ConsumeGrantedKeyword(target, barrierKey);
            _state.RemoveTemporaryKeywordGrants(target, barrierKey);
            // 屏障把本次伤害抵消为 0 —— 规则上**没有造成过伤害**，
            // 绝不能发 OnDamaged，否则「受到伤害时」能力会被误触发（174 号文档 三.8）。
            return 0;
        }

        if (target.Life > 0 && target.Life - amount <= 0)
            target.LifeBeforeDestruction = target.Life;
        target.Life -= amount;

        // 主战者血量归零当场锁死：之后效果链里的回血不能再把它奶回来
        // （174 号文档 BUG5；锁存必须写在真正的扣血点）。
        if (target.Zone == ZoneRef.Leader && target.Life <= 0)
            _state.Players[target.PlayerId].LostByLifeOut = true;

        if (target.Zone == ZoneRef.Leader && amount > 0)
        {
            var received = _schema.Counter("leader_damage_this_turn");
            _state.WriteCounter(target.PlayerId, received,
                _state.ReadCounter(target.PlayerId, received) + amount);
        }

        // 本回合造成的伤害累加：StatKey.DamageDealtThisTurn 读的就是它。
        // 漏了这行，该属性恒为 0（175 号第二部分 4-1）。
        if (sourcePlayerId is 0 or 1 && amount > 0)
        {
            var dmgKey = _schema.Counter("damage_dealt_this_turn");
            _state.WriteCounter(sourcePlayerId, dmgKey,
                _state.ReadCounter(sourcePlayerId, dmgKey) + amount);
        }

        // 狂乱（Wrath）：**自己回合内**我方主战者每受到一次伤害就 +1。
        //
        // 两个前提缺一不可（《影之诗WB完全攻略》12.4 与 76-c 4.2.5）：
        //   1. target 必须是主战者（随从受伤不计）；
        //   2. 必须发生在**该主战者自己的回合** —— 对手回合挨打不加狂乱。
        // 早先只判了 1，任何回合受伤都 +1，狂乱会提前 2~3 回合达成。
        if (target.Zone == ZoneRef.Leader && _state.ActivePlayer == target.PlayerId)
        {
            var wrathKey = _schema.Counter("wrath");
            _state.WriteCounter(target.PlayerId, wrathKey,
                _state.ReadCounter(target.PlayerId, wrathKey) + 1);
            if (amount > 0)
            {
                var turnDmgKey = _schema.Counter("leader_damaged_this_turn");
                _state.WriteCounter(target.PlayerId, turnDmgKey,
                    _state.ReadCounter(target.PlayerId, turnDmgKey) + 1);
            }
        }

        // 同上：入队由 vm 通道走，日志由 BattleState.ApplyDamage 补。
        // 两边都发会让「当受到伤害时」触发两次（实测 hand+2 而不是 +1）。
        EmitOrEnqueue(vm, new VmEvent
        {
            Kind = CoreEvent.OnDamaged,
            Subject = EntityRef.From(target),
            Amount = amount,
            SecondaryAmount = preCapAmount,
        });
        return amount;
    }

    /// <summary>
    /// 虹吸(Drain)：通过攻击造成伤害时，主战者回复等量生命。
    /// 官方术语表原文：通过攻击造成伤害时，将回复主战者与该伤害等量的生命值。
    /// </summary>
    private void ApplyDrain(RuntimeEntity source, int amount, CardVm vm)
    {
        if (!Has(source, "drain") || amount <= 0) return;
        var leader = _state.Players[source.PlayerId].Leader;
        // 已阵亡的主战者不能再被虹吸奶回来（174 号文档 BUG5）。
        if (leader == null || leader.Life <= 0 || _state.Players[source.PlayerId].LostByLifeOut) return;
        int healed = Healing.Apply(_state, leader, amount);
        if (healed > 0)
        {
            EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnHealed, Subject = EntityRef.From(leader), Amount = healed });
            EmitOrEnqueue(vm, new VmEvent { Kind = CoreEvent.OnHealGroup, Subject = EntityRef.From(leader), PlayerId = source.PlayerId, Amount = healed });
        }
    }
}
````

## `game/src/KernelV3/Battle/PreChoiceInspector.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

/// <summary>
/// 发动前预扫描器：把一张卡的自身能力 Body 从头走一遍，
/// 找出「在扣费之前就必须问玩家」的目标与模式。
///
/// 它**只读**：不修改 BattleState，不执行任何效果，
/// 只回答一个问题 —— 这次操作还需要玩家选什么。
///
/// 必须与运行时的挂起点严格对齐：
///   运行时走 Block() 的地方（DoSelect / ResolveOrBlock / DoBranch），
///   这里就要产出对应 Prompt；少了会让预选卡住，多了会让答案错位。
/// </summary>
public static class PreChoiceInspector
{
    public sealed class Result
    {
        /// <summary>需要玩家先做的选择；null 表示没有前置必选，可直接提交。</summary>
        public PendingChoice Prompt { get; init; }

        /// <summary>本次已消费掉的答案个数。</summary>
        public int Consumed { get; init; }
    }

    public static Result Inspect(
        BattleState state,
        RuntimeEntity card,
        PlayerActionKind kind,
        IReadOnlyList<IReadOnlyList<int>> answers,
        (int Cost, int EnhanceTier)? quotedPlayCost = null)
    {
        if (state == null || card?.Def?.Abilities == null) return new Result();
        answers ??= Array.Empty<IReadOnlyList<int>>();

        // 模拟出牌 / 进化**那一刻**的上下文，否则条件分支一律判错：
        //   · PlayCard：pp_at_play 尚未写入、combo 尚未 +1
        //     → Enhance / Combo 分支预扫时恒为假，该问的不问
        //   · Evolve / SuperEvolve：随从的 IsEvolved 还是 false
        //     → HasStateExpr(Evolved, Self) 恒假，进化分支被整段跳过
        // try/finally 严格还原，保证本方法只读、无副作用。
        var ppKey = state.Schema.Counter("pp");
        var ppAtPlayKey = state.Schema.Counter("pp_at_play");
        var comboKey = state.Schema.Counter("combo");
        int savedPpAtPlay = state.ReadCounter(card.PlayerId, ppAtPlayKey);
        int savedCombo = state.ReadCounter(card.PlayerId, comboKey);
        bool savedEv = card.IsEvolved, savedSep = card.IsSuperEvolved;
        var savedForm = (card.Def, card.Cost, card.PlayedWithEnhance);

        // 192 号文档 问题 4：进化加成与 evolve_count 也必须在预扫时模拟。
        //
        // 只设 IsEvolved 是不够的：像「进化时：选择 1 个生命值不超过本随从攻击力的
        // 敌方随从」或「若本局已进化至少 N 次」这类能力，
        // 预扫时攻击力没 +2、evolve_count 没 +1，条件算出 false / 候选为空，
        // Inspect 直接返回 null → 退化成「先进化，再弹窗选择」。
        var evoCountKey = state.Schema.Counter("evolve_count");
        int savedEvoCount = state.ReadCounter(card.PlayerId, evoCountKey);
        int savedAtk = card.Attack, savedLife = card.Life, savedMaxLife = card.MaxLife;

        try
        {
            if (kind is PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve)
            {
                card.ApplyEvolution(state.Rules, kind == PlayerActionKind.SuperEvolve);
                state.WriteCounter(card.PlayerId, evoCountKey, savedEvoCount + 1);
            }

            var scope = ScopeOf(card);
            int consumed = 0;

            // 激奏 / 结晶：当前 PP 不够本体费用时，运行时走的是子卡定义。
            // 预扫必须跟着切，否则会按本体入场曲去问目标 ——
            // 玩家被问了、选了，真正打出的却是激奏版，答案全错位。
            var defToScan = card.Def;
            if (kind == PlayerActionKind.PlayCard && defToScan != null)
            {
                var turns = new TurnRunner(state, state.Schema);
                var quote = quotedPlayCost ?? turns.PlayCost(card.PlayerId, card);
                // 必须包含后手已激活的 BonusPp，否则用额外能量点凑够本体费用时
                // 仍会误切进激奏/结晶预扫（179 号文档 P0-3-1）。
                int ppNow = state.ReadCounter(card.PlayerId, ppKey)
                            + state.Players[card.PlayerId].BonusPp;
                bool boardFull = state.Players[card.PlayerId].Board.Count >= state.Rules.MaxBoardSize;
                var alternative = turns.SelectAlternatePlayForm(card, ppNow, quote.Cost, boardFull);
                if (turns.IsPlayFormSuppressed(card.PlayerId, (alternative ?? defToScan).Kind)) return new Result { Consumed = 0 };
                if (alternative != null)
                {
                    defToScan = card.Def = alternative;
                    card.Cost = alternative.BaseCost;
                    card.PlayedWithEnhance = false;
                    scope.Source = EntityRef.From(card);
                }
                int ppAtPlay = alternative == null ? quote.EnhanceTier : ppNow;
                state.WriteCounter(card.PlayerId, ppAtPlayKey, ppAtPlay);
                state.WriteCounter(card.PlayerId, comboKey, savedCombo + 1);
            }

            foreach (var ab in defToScan.Abilities)
            {
                if (ab?.Trigger == null || ab.Body == null || card.IsAbilityLost(ab)) continue;

                // 只认**自身能力**：SubjectFilter 非空的是旁观监听
                // （「每当你打出战利品卡时…」的 Trigger.Event 也是 OnPlay），
                // 把它当自身入场曲预扫会凭空多问一次。
                if (ab.Trigger.SubjectFilter != null
                    && !(ab.Trigger.SubjectFilter.SourceKind == TargetSourceKind.Slot
                         && ab.Trigger.SubjectFilter.Slot == TargetSpec.SlotSelf))
                    continue;

                bool trigMatch = kind switch
                {
                    PlayerActionKind.Evolve => ab.Trigger.Event == CoreEvent.OnEvolve,
                    // 超进化同时触发 OnEvolve 与 OnSuperEvolve
                    PlayerActionKind.SuperEvolve => ab.Trigger.Event == CoreEvent.OnEvolve
                                                 || ab.Trigger.Event == CoreEvent.OnSuperEvolve,
                    PlayerActionKind.EngageAmulet => ab.Trigger.Event == CoreEvent.OnEngage,
                    _ => ab.Trigger.Event == CoreEvent.OnPlay,
                };
                if (!trigMatch) continue;
                if (kind == PlayerActionKind.PlayCard && ab.Trigger.IsFanfare
                    && state.IsFanfareSuppressed(card, defToScan.Kind)) continue;

                // 能力级条件也要用同一个作用域 —— 它可能引用 $selected / $chooseK。
                if (!EvalCond(state, card, ab.Condition, scope)) continue;

                // 192 号文档 问题 4：预扫同样要过代价检查。
                // 唤灵/土之秘术/连击不足时运行时整块跳过，
                // 预选若照常弹窗，玩家选完目标、真进化后却发现什么都没发生。
                if (!Vm.CostExecutor.CanPay(state, card.PlayerId, card, ab.Costs,
                                            state.Schema.Counter("pp"),
                                            state.Schema.Counter("shadow"),
                                            state.Schema.Counter("earth_sigil"),
                                            ab.Body))
                    continue;

                var prompt = Walk(state, card, scope, ab.Body, answers, ref consumed);
                if (prompt != null) return new Result { Prompt = prompt, Consumed = consumed };
            }

            return new Result { Consumed = consumed };
        }
        finally
        {
            (card.Def, card.Cost, card.PlayedWithEnhance) = savedForm;
            state.Players[card.PlayerId].Counters[ppAtPlayKey.Id] = savedPpAtPlay;
            state.Players[card.PlayerId].Counters[comboKey.Id] = savedCombo;
            state.Players[card.PlayerId].Counters[evoCountKey.Id] = savedEvoCount;
            card.IsEvolved = savedEv;
            card.IsSuperEvolved = savedSep;
            card.Attack = savedAtk;
            card.Life = savedLife;
            card.MaxLife = savedMaxLife;
        }
    }

    private static PendingChoice Walk(
        BattleState state, RuntimeEntity card, VmScope scope,
        IReadOnlyList<EffectNode> body,
        IReadOnlyList<IReadOnlyList<int>> answers,
        ref int consumed,
        bool afterIrreversible = false)
    {
        foreach (var node in body)
        {
            // 不可逆节点（抽牌 / 发现 / 随机 / 循环）之后能不能预选，要分两种：
            //
            //   · 模式抉择（BranchModeNode Choose）—— **可以**跨越。
            //     选项列表与前置动作的结果无关，玩家在声明打出/进化时就该先选好
            //     （174 号文档 BUG 4 要的正是这一点：不能因为前面有抽牌就放弃预选）。
            //
            //   · 目标选择（Select / Choose 目标）—— **不可以**跨越。
            //     候选池取决于抽到了什么、随机打死了谁；越过前置节点替他选等于盲选。
            //
            // 这里**不能**提前截胡返回提示：SubmitPreActionChoice 每收一个答案都会
            // 从头重跑 Inspect，提前返回的分支若不消费 answers / 不递增 consumed，
            // 就会把同一个弹窗无限重弹（UI 点一次弹一次，自动预选跑满 500 次抛异常）。
            // 正确做法是打标记继续往后走，让模式分支自己走正常的答案消费逻辑。
            if (IsIrreversible(node))
            {
                if (node is LoopNode) return null;   // 循环体内外无法在预选期静态展开
                afterIrreversible = true;
                continue;
            }

            switch (node)
            {
                case ConditionalNode cond:
                {
                    bool take = EvalCond(state, card, cond.Condition, scope);
                    var branch = take ? cond.Then : cond.Else;
                    if (branch == null || branch.Count == 0) continue;
                    var sub = Walk(state, card, scope, branch, answers, ref consumed, afterIrreversible);
                    if (sub != null) return sub;
                    continue;
                }

                case BranchModeNode bm when bm.Kind == ModeDispatchKind.Choose:
                {
                    int n = bm.Options?.Count ?? 0;
                    if (n == 0) continue;

                    if (consumed < answers.Count)
                    {
                        consumed++;
                        // 必须与 CardVm.SubmitChoice 的执行顺序严格一致：
                        // 那里用 OrderBy(x => x) 升序压栈执行，这里若按玩家点击
                        // 顺序（如 [2, 0]）提问，两个模式选中的目标就会张冠李戴
                        // 甚至直接抛异常熔断（179 号文档 P0-3-2）。
                        var picked = answers[consumed - 1].OrderBy(x => x).ToList();
                        foreach (var idx in picked)
                        {
                            if (idx < 0 || idx >= n) continue;
                            var sub = Walk(state, card, scope, bm.Options[idx], answers, ref consumed, afterIrreversible);
                            if (sub != null) return sub;
                        }
                        continue;
                    }

                    return NewModePrompt(state, card, bm);
                }

                default:
                {
                    // 与运行时完全对齐：所有带 Choose 目标的动作节点都要问。
                    // 只认 SelectTargetNode 会漏掉「对 1 个敌方随从造成 2 点伤害」
                    // 这类 —— 它们编译成单条 DealDamageNode，走 ResolveOrBlock。
                    var spec = ChooseTargetOf(node);
                    if (spec == null || spec.Mode != SelectMode.Choose) continue;
                    if (spec.SourceKind == TargetSourceKind.Slot) continue;

                    // 抽牌 / 随机伤害之后的选目标不能预选：候选池取决于
                    // 前置动作的结果，必须留到运行期结算完再弹窗。
                    if (afterIrreversible) return null;

                    // SelectTargetNode 的槽位在 OutSlot 上，不在 spec.Slot 上；
                    // 最大可选数量取 spec.Count（钳到实际候选数），不能写死 1。
                    string slotName = node is SelectTargetNode stn && !string.IsNullOrEmpty(stn.OutSlot)
                        ? stn.OutSlot
                        : spec.Slot;
                    bool appendSelection = node is SelectTargetNode { AppendToSlot: true };
                    var ids = ResolveCands(state, card, spec, scope);
                    // 打出中的卡牌自身即将离手，绝不能作为「选择手牌」的候选（如《阳光耳饰》手牌仅剩自身时应无目标直接入场）。
                    if (spec.Zone == ZoneRef.Hand)
                        ids.RemoveAll(id => id == card.EntityId);
                    if (ids.Count == 0)
                    {
                        scope.BindSelection(slotName, Array.Empty<EntityRef>(), appendSelection);
                        continue;
                    }
                    int maxPick = 1;
                    if (spec.Count != null)
                    {
                        try { maxPick = new VmEval(state).EvalNum(spec.Count, scope); }
                        catch { maxPick = 1; }
                    }
                    maxPick = Math.Clamp(maxPick, 1, ids.Count);

                    if (consumed < answers.Count)
                    {
                        consumed++;
                        BindAnswer(state, scope, slotName, answers[consumed - 1], appendSelection);
                        continue;
                    }

                    return NewPrompt(card, ChoiceKind.SelectTarget, ids, 1, maxPick,
                                     slotName, "选择目标");
                }
            }
        }

        return null;
    }

    /// <summary>构造模式抉择的预选提示（含「可选模式数 +1」光环）。</summary>
    private static PendingChoice NewModePrompt(BattleState state, RuntimeEntity card, BranchModeNode bm)
    {
        int n = bm.Options?.Count ?? 0;
        if (n == 0) return null;
        var cands = Enumerable.Range(0, n).ToList();

        int pick = 1;
        if (bm.PickCount != null)
        {
            try { pick = new VmEval(state).EvalNum(bm.PickCount, ScopeOf(card)); }
            catch { pick = 1; }
        }

        // 加上「Increase the number of Modes you can select by 1」的玩家光环值。
        // 漏了它，获得该增益后预选弹窗的 MaxSelect 仍是 1，玩家根本没法选第 2 个模式。
        int bonus = 0;
        try { bonus = state.ReadCounter(card.PlayerId, state.Schema.Counter("mode_count")); }
        catch { bonus = 0; }
        int actualPick = Math.Clamp(pick + Math.Max(0, bonus), 1, n);

        // MinSelect 必须等于 MaxSelect：要求选 N 个模式时玩家必须选满 N 个。
        return NewPrompt(card, ChoiceKind.SelectMode, cands, actualPick,
                         actualPick, "$mode", "选择模式");
    }

    /// <summary>把玩家选好的实体 id 绑定进探针作用域，供后续条件求值使用。</summary>
    private static void BindAnswer(BattleState state, VmScope scope, string slot,
                                   IReadOnlyList<int> picked, bool append = false)
    {
        if (scope == null || picked == null || picked.Count == 0) return;
        var list = new List<EntityRef>();
        foreach (var id in picked)
        {
            var live = state.GetLive(id, 0);
            if (live == null)
            {
                // EntrySerial 可能不匹配，按 id 扫一遍在场实体
                foreach (var p in new[] { state.Players[0], state.Players[1] })
                {
                    live = p.Board.FirstOrDefault(x => x.EntityId == id)
                        ?? p.Hand.FirstOrDefault(x => x.EntityId == id);
                    if (live != null) break;
                }
            }
            if (live != null) list.Add(EntityRef.From(live));
        }
        if (list.Count > 0)
        {
            // 预选阶段同样要写序数槽位：
            //   后续动作引用 "the second selected follower" 时，
            //   预选阶段就必须已经知道它是第几次选择，
            //   否则预选与实跑会算出不同的目标集合。
            // BindSelection 内部同时维护 $selected（追加语义由 append 决定）。
            // append 必须跟着节点走：
            //   "Select an allied and enemy follower" 连选两次，第二次要追加，
            //   写死 false 会让 $selected 只剩最后一次的结果。
            scope.BindSelection(slot ?? TargetSpec.SlotSelected, list, append);
        }
    }

    private static VmScope ScopeOf(RuntimeEntity card) => new()
    {
        Owner = ZoneScope.Self,
        Controller = card.PlayerId,
        Source = EntityRef.From(card),
        // 进化 / 入场能力里的 $trigger 指向本卡自己。
        // 少了它，带 $trigger 的分支条件在预选阶段全部误判为 false（174 号文档 BUG4）。
        Trigger = EntityRef.From(card),
    };

    private static PendingChoice NewPrompt(
        RuntimeEntity card, ChoiceKind kind,
        IReadOnlyList<int> cands, int min, int max, string slot, string text)
        => new()
        {
            Player = ZoneScope.Self,
            PlayerId = card.PlayerId,
            Kind = kind,
            Candidates = cands,
            MinSelect = min,
            MaxSelect = max,
            Slot = slot ?? TargetSpec.SlotSelected,
            CanCancel = true,
            Prompt = text,
        };

    /// <summary>该节点是否会让玩家看到不可逆信息。</summary>
    private static bool IsIrreversible(EffectNode node)
    {
        switch (node)
        {
            case LoopNode:
            case MergeBoardNode:
            case BurialRiteNode:
            case MountPilotNode:
                return true;

            // 随机选模式：玩家看不到具体选了哪些，之后的选择不能反悔
            case BranchModeNode bm:
                return bm.Kind == ModeDispatchKind.Random
                    || bm.Kind == ModeDispatchKind.RandomUnused;

            // 抽牌是「牌库 → 手牌」的移区，不是 MacroNode("draw")
            case MoveZoneNode mv:
                return mv.ToZone == ZoneRef.Hand && mv.Target != null
                       && mv.Target.SourceKind == TargetSourceKind.Zone
                       && mv.Target.Zone == ZoneRef.Deck;

            // 「发现」是带 PoolQuery 的生成，玩家已看到候选
            case SpawnCardNode sp:
                return sp.SourceKind == CardSourceKind.PoolQuery;

            default:
                // 随机目标（"deal 3 damage to a random enemy follower"）
                // 也是不可逆信息：结果一旦定下就不能装作没问过。
                var t = ChooseTargetOf(node);
                if (t != null && t.Mode == SelectMode.Random) return true;
                return false;
        }
    }

    /// <summary>取出该节点作用的目标（与 TurnRunner.GetChooseTarget 保持一致）。</summary>
    internal static TargetSpec ChooseTargetOf(EffectNode n) => n switch
    {
        SelectTargetNode st => st.Target,
        DealDamageNode d => d.Target,
        RestoreLifeNode r => r.Target,
        AdjustLifeNode a => a.Target,
        ResetAttackNode reset => reset.Target,
        MoveZoneNode m => m.Target,
        ModifyStatsNode s => s.Target,
        ModifyKeywordNode k => k.Target,
        ModifyCostNode c => c.Target,
        TransformNode t => t.Target,
        EvolveNode e => e.Target,
        GrantAbilityNode g => g.Target,
        // 191 号文档 问题 4：这三类节点也能承载 Choose 目标。
        // 漏掉它们时，「进化：选一个随从获得减伤 / 改其计数器 / 复刻其能力」
        // 的预选会直接跳过，退化成「先进化，再弹窗选择」。
        DamageModifierNode dm => dm.Target,
        ChangeAffiliationNode affiliation => affiliation.Target,
        CopyTriggeredAbilitiesNode copyAbilities => copyAbilities.Donor,
        ModifyCounterNode mc => mc.Target,
        InvokeAbilityNode iv => iv.Target,
        _ => null,
    };

    private static List<int> ResolveCands(BattleState state, RuntimeEntity card, TargetSpec spec,
                                          VmScope scope = null)
    {
        var eval = new VmEval(state);
        // 必须沿用 Walk 传下来的作用域：
        // 预选第 2 个目标时，spec.Where 里可能带着 "other than $choose1"，
        // 每次都新建空作用域会让第 1 个已选目标不被排除出候选列表。
        var sc = scope ?? ScopeOf(card);

        // 必须走完整归一化：Where 里的 prop:Attack <= 3 这类比较
        // 默认锚点是 $self（手里这张法术，读到的攻击力是 0，0 <= 3 恒真），
        // 于是预选会把全场敌方随从（哪怕 10 攻大哥）全抓进候选池；
        // 打出后运行时再次校验又不合法，出牌流程直接卡死
        // （179 号文档 深水区 4）。
        var normalizedSpec = CardVm.NormalizeZoneWhere(spec);

        var candidates = eval.Resolve(normalizedSpec, sc);
        return state.FilterEffectChoiceTargets(candidates, card.PlayerId).Select(target => target.EntityId).ToList();
    }

    private static bool EvalCond(BattleState state, RuntimeEntity card, BoolExpr cond,
                                 VmScope scope = null)
    {
        if (cond == null) return true;
        // 同样要沿用 Walk 的作用域：
        //   "Select an allied follower or amulet. If you selected an allied amulet,
        //    select an enemy follower ..."
        // 在空作用域上查 $selected 恒为 false，分支内的第 2 个预选框根本弹不出来。
        try { return new VmEval(state).EvalBool(cond, scope ?? ScopeOf(card)); }
        catch { return true; }
    }
}

````

## `game/src/KernelV3/Battle/ChoicePolicy.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

/// <summary>
/// 玩家做选择时的决策策略。
///
/// 引擎本身不知道「该选哪个」——那是 UI 或 Bot 的事。
/// 把决策抽成接口，后端才能在**没有界面**的情况下跑完整对局：
/// 自动化回归用确定性策略，UI 用一个把选择抛给界面的实现。
/// </summary>
public interface IChoicePolicy
{
    /// <summary>
    /// 为一次挂起的选择给出答案。
    /// 返回值语义与 <c>PendingChoice</c> 一致：
    ///   SelectTarget / Discard / …  → 实体 Id 列表
    ///   SelectMode                  → 模式下标列表
    /// </summary>
    IReadOnlyList<int> Select(BattleState state, PendingChoice pending);
}

/// <summary>
/// 确定性策略：永远按候选顺序取前 MinSelect 个。
///
/// 用于自动化回归与快速模拟 —— 同一副牌 + 同一个种子必须得到同一局，
/// 所以这里不允许任何随机性。
/// </summary>
public sealed class FirstLegalChoicePolicy : IChoicePolicy
{
    public static readonly FirstLegalChoicePolicy Instance = new();

    public IReadOnlyList<int> Select(BattleState state, PendingChoice p)
    {
        if (p == null) return Array.Empty<int>();
        int take = Math.Max(1, p.MinSelect);
        if (p.Candidates == null || p.Candidates.Count == 0) return Array.Empty<int>();
        if (take > p.Candidates.Count) take = p.Candidates.Count;
        return p.Candidates.Take(take).ToList();
    }
}

/// <summary>
/// 脚本化策略：按预设队列依次喂入选择，队列空时回退到确定性策略。
///
/// 用于「我想让这张卡选第 2 个模式」这类精确用例 ——
/// 单卡效用测试需要能指定选择，而不是碰运气。
/// </summary>
public sealed class ScriptedChoicePolicy : IChoicePolicy
{
    private readonly Queue<IReadOnlyList<int>> _script = new();

    public ScriptedChoicePolicy Enqueue(params int[] choices)
    {
        _script.Enqueue(choices ?? Array.Empty<int>());
        return this;
    }

    public int Remaining => _script.Count;

    public IReadOnlyList<int> Select(BattleState state, PendingChoice p)
        => _script.Count > 0
           ? _script.Dequeue()
           : FirstLegalChoicePolicy.Instance.Select(state, p);
}
````

## `game/src/KernelV3/Battle/PlayerAction.cs`

````csharp
using System;
using System.Collections.Generic;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Battle;

/// <summary>主阶段可以主动执行的操作种类（76-c 2.3）。</summary>
public enum PlayerActionKind
{
    PlayCard,       // 打出手牌
    EngageAmulet,   // 启动护符
    FuseCards,      // 手牌融合
    Evolve,         // 手动普通进化
    SuperEvolve,    // 手动超进化
    UseExtraPp,     // 后手按额外能量点
    Attack,         // 随从攻击
    EndTurn,        // 结束回合
}

/// <summary>
/// 一个合法操作。
///
/// 之所以做成数据而不是「直接执行的方法」，是因为后端要能**枚举**再挑选：
/// Bot 对战、随机探索、以及「这一步能做哪些事」的 UI 提示，
/// 都需要在不改变状态的前提下把候选列出来。
/// </summary>
public sealed class PlayerAction
{
    public PlayerActionKind Kind { get; init; }

    /// <summary>主体：要打出的手牌 / 要启动的护符 / 要融合的主体卡 / 要进化的随从。</summary>
    public RuntimeEntity Subject { get; init; }

    /// <summary>目标：攻击目标、融合材料等。</summary>
    public RuntimeEntity Target { get; init; }

    /// <summary>融合材料（FuseCards 专用）。</summary>
    public IReadOnlyList<RuntimeEntity> Materials { get; init; }

    public override string ToString()
    {
        string subj = Subject?.Def?.Name ?? "-";
        string tgt = Target?.Def?.Name ?? "-";
        return Kind switch
        {
            PlayerActionKind.Attack => $"Attack({subj} -> {tgt})",
            PlayerActionKind.FuseCards => $"Fuse({subj} <- {Materials?.Count ?? 0})",
            PlayerActionKind.EndTurn => "EndTurn",
            _ => $"{Kind}({subj})",
        };
    }
}
````

## `game/src/KernelV3/Net/FogOfWarSanitizer.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.KernelV3.Net;

/// <summary>
/// 防作弊核心 2：战争迷雾状态裁剪器（防读牌 / 防透视）。
///
/// 权威端绝不把完整 BattleState 发给客户端，而是针对每个观察者
/// 生成一份脱敏快照：
///   · 牌库只发剩余张数，客户端内存里根本不存在牌序 —— 「算牌器」无从下手；
///   · 对手未公开的手牌 CardId 抹成 -1，抓包/内存读取都看不到；
///   · 对手正在做的选择（如发现三选一）候选列表抹空。
/// </summary>
public static class FogOfWarSanitizer
{
    public static NetStateSnapshot BuildForViewer(
        BattleState state, MatchRunner runner, int viewerPlayerId, int eventLogFromIdx)
    {
        var snap = new NetStateSnapshot
        {
            ViewerPlayerId = viewerPlayerId,
            ActivePlayer = state.ActivePlayer,
            FirstPlayer = state.FirstPlayer,
            TurnNumber = state.TurnNumber,
            Phase = runner.Phase.ToString(),
            Winner = runner.Winner(),
            EventStartIndex = eventLogFromIdx,
        };

        for (int pid = 0; pid < 2; pid++)
        {
            // 打包前先行检查解锁进化，确保 EpUnlocked 与最新回合数同步（178 号文档 2.3）
            state.CheckAndUnlockEvolution(pid);
            bool isSelf = pid == viewerPlayerId;
            var p = state.Players[pid];
            var dto = new NetPlayerDto
            {
                PlayerId = pid,
                ExtraTurnsStarted = p.ExtraTurnsStarted,
                // 只发张数，绝不暴露牌库内容。
                DeckCount = p.Deck.Count,
                CemeteryCount = p.Cemetery.Count,
                BanishedCount = p.Banished.Count,
                EpUnlocked = p.EpUnlocked,
                SepUnlocked = p.SepUnlocked,
                ManualEvolvedThisTurn = p.ManualEvolvedThisTurn,
                UsedEarlyExtraPp = p.UsedEarlyExtraPp,
                UsedLateExtraPp = p.UsedLateExtraPp,
                UsedExtraPpThisTurn = p.UsedExtraPpThisTurn,
                // 后手额外能量点独立槽位：客机镜像必须收到，否则界面显示与实际可用 PP 不符。
                BonusPp = p.BonusPp,
                Leader = ToDto(p.Leader, true),
            };

            foreach (var (name, _, _) in GameSchema.BuiltinCounterDefs)
                dto.Counters[name] = state.ReadCounter(pid, state.Schema.Counter(name));
            foreach (var pc in state.PoolCounterDefs ?? Array.Empty<Packs.PoolCounterDef>())
                if (!string.IsNullOrWhiteSpace(pc?.Name))
                    dto.Counters[pc.Name] = state.ReadCounter(pid, state.Schema.Counter(pc.Name));

            foreach (var e in p.Board) dto.Board.Add(ToDto(e, true));
            foreach (var e in p.CrestArea) dto.Crests.Add(ToDto(e, true));

            // 手牌：己方或已被效果公开才下发真实 CardId；未公开敌方手牌同时掩码 EntityId，防止洗回牌库重抽后按旧 EntityId 透视来源。
            for (int hIdx = 0; hIdx < p.Hand.Count; hIdx++)
            {
                var e = p.Hand[hIdx];
                bool visible = isSelf || e.IsRevealed;
                dto.Hand.Add(ToDto(e, visible, visible ? state.EffectiveCost(e) : null, hiddenEntityId: -100 - hIdx));
            }

            // 对局信息统计页签数据：同步使用与破坏历史（177 号文档 二.2）
            dto.PlayedCardIds = p.PlayedThisMatch.Where(d => d != null).Select(d => d.CardId).ToList();
            dto.DestroyedCardIds = p.DestroyedThisMatch.Where(d => d != null).Select(d => d.CardId).ToList();

            snap.Players[pid] = dto;
        }

        // 增量事件日志同样脱敏：对手抽牌/洗回牌库事件抹去具体卡号与暗抽实体 ID。
        for (int i = eventLogFromIdx; i < state.EventLog.Count; i++)
        {
            var ev = state.EventLog[i];
            bool subjRevealed = ev.Subject != null
                && state.GetLive(ev.Subject.Value.EntityId, ev.Subject.Value.EntrySerial)?.IsRevealed == true;
            // 对手抽牌、洗回牌库、魔力增幅或融合未公开手牌素材/基座时，脱敏抹去具体卡号与暗牌 EntityId，严防通过增量事件抓包透视暗牌身份或天启牌库混洗来源。
            bool hideSubj = ev.Kind is CoreEvent.OnDraw or CoreEvent.OnDeckToHand or CoreEvent.OnAddToHand or CoreEvent.OnAddToDeck
                                or CoreEvent.OnFuse or CoreEvent.OnFusedMaterial or CoreEvent.OnSpellboost
                            && ev.PlayerId >= 0
                            && ev.PlayerId != viewerPlayerId
                            && !subjRevealed;
            snap.NewEvents.Add(new NetEventDto
            {
                Kind = ev.Kind.ToString(),
                PlayerId = ev.PlayerId,
                SubjectEntityId = hideSubj ? -1 : (ev.Subject?.EntityId ?? -1),
                SubjectCardId = hideSubj ? -1 : (ev.Subject?.Snapshot?.CardId ?? 0),
                SubjectPlayerId = ev.Subject?.Snapshot?.PlayerId ?? -1,
                SubjectZone = ev.Subject?.Snapshot?.Zone.ToString() ?? "",
                AbilityIndex = (!hideSubj && ev.ActivatedAbility != null && ev.Subject?.Snapshot?.Def?.Abilities != null)
                    ? GetAbilityIndex(ev.Subject.Value.Snapshot.Def.Abilities, ev.ActivatedAbility)
                    : -1,
                ObjectEntityId = ev.Object?.EntityId ?? -1,
                Amount = ev.Amount,
                SecondaryAmount = ev.SecondaryAmount,
                CounterName = ev.CounterName ?? "",
                KnockedBackBySuperEvolve = ev.KnockedBackBySuperEvolve,
            });
        }

        // 挂起选择：对手正在选（例如发现三选一或出牌前预选目标/形态）时，候选列表抹空，且严禁暴露未公开源实体身份与提示文本。
        var pending = runner.PendingChoice;
        if (pending != null && runner.IsWaitingForInput)
        {
            bool isMyChoice = pending.PlayerId == viewerPlayerId;
            int rawSrcEntityId = runner.PreAction?.Subject?.EntityId
                ?? runner.Vm?.Frames?.LastOrDefault()?.Scope?.Source?.EntityId ?? -1;
            int rawSrcCardId = runner.PreAction?.Subject?.Def?.CardId
                ?? runner.Vm?.Frames?.LastOrDefault()?.Scope?.Source?.Snapshot?.CardId ?? 0;

            bool hidePendingSource = false;
            if (!isMyChoice)
            {
                if (runner.PreAction != null)
                {
                    // PreAction 属于尚未扣费提交的本地预选会话（随时可无损取消），绝不可向对手广播手牌卡号或预选提示
                    hidePendingSource = true;
                }
                else if (runner.Vm?.Frames?.LastOrDefault()?.Scope?.Source is { } vmSrc)
                {
                    var liveSrc = state.GetLive(vmSrc.EntityId, vmSrc.EntrySerial);
                    var srcZone = liveSrc?.Zone ?? vmSrc.Snapshot?.Zone ?? ZoneRef.None;
                    bool srcRevealed = liveSrc?.IsRevealed == true || vmSrc.Snapshot?.Zone is ZoneRef.Board or ZoneRef.Leader or ZoneRef.CrestArea or ZoneRef.Cemetery or ZoneRef.Banished;
                    if (srcZone is ZoneRef.Hand or ZoneRef.Deck or ZoneRef.FuseMaterial or ZoneRef.ExArea && !srcRevealed)
                        hidePendingSource = true;
                }
            }

            snap.Pending = new NetPendingChoiceDto
            {
                ChoiceId = pending.ChoiceId,
                PlayerId = pending.PlayerId,
                SourceEntityId = hidePendingSource ? -1 : rawSrcEntityId,
                SourceCardId = hidePendingSource ? -1 : rawSrcCardId,
                Kind = pending.Kind.ToString(),
                MinSelect = pending.MinSelect,
                MaxSelect = pending.MaxSelect,
                CanCancel = isMyChoice && pending.CanCancel,
                Prompt = (isMyChoice || !hidePendingSource) ? (pending.Prompt ?? "") : "",
                Candidates = isMyChoice ? pending.Candidates.ToList() : new List<int>(),
            };
        }

        return snap;
    }

    private static int GetAbilityIndex(IReadOnlyList<AbilityDef> list, AbilityDef item)
    {
        if (list == null || item == null) return -1;
        for (int i = 0; i < list.Count; i++)
            if (ReferenceEquals(list[i], item)) return i;
        return -1;
    }

    private static NetEntityDto ToDto(RuntimeEntity e, bool revealSecret, int? handCost = null, int? hiddenEntityId = null)
    {
        if (e == null) return null;

        if (!revealSecret)
        {
            // 战争迷雾暗牌：只给区域与槽位匿名标识，其余全部隐藏。
            return new NetEntityDto
            {
                EntityId = hiddenEntityId ?? -1,
                EntrySerial = 0,
                PlayerId = e.PlayerId,
                Zone = e.Zone.ToString(),
                CardId = -1,
                IsHidden = true,
            };
        }

        bool accelerating = e.Def?.Kind == CardKind.Spell
            && e.OriginalDef?.AccelerateDefs.Any(tier => ReferenceEquals(tier, e.Def)) == true;
        return new NetEntityDto
        {
            EntityId = e.EntityId,
            EntrySerial = e.EntrySerial,
            PlayerId = e.PlayerId,
            Zone = e.Zone.ToString(),
            CardId = (accelerating ? e.OriginalDef.CardId : e.Def?.CardId > 0 ? e.Def.CardId : e.OriginalDef?.CardId) ?? 0,
            Kind = e.Def?.Kind.ToString() ?? "",
            ArtCardId = (e.Def?.ArtCardId > 0 ? e.Def.ArtCardId : e.OriginalDef?.ArtCardId) ?? 0,
            Cost = e.Cost,
            AccelerateCost = accelerating ? e.Def.BaseCost : null,
            EffectiveHandCost = handCost,
            Attack = e.Attack,
            Life = e.Life,
            MaxLife = e.MaxLife,
            IsEvolved = e.IsEvolved,
            IsSuperEvolved = e.IsSuperEvolved,
            IsSilenced = e.IsSilenced,
            IsManeuvering = e.IsManeuvering,
            ClanOverride = e.ClanOverride.IsValid ? e.ClanOverride.Name : null,
            LastWordsRemoved = e.LastWordsRemoved,
            IsRevealed = e.IsRevealed,
            EnteredTurn = e.EnteredTurn,
            BoardEntryOrder = e.Zone == ZoneRef.Board ? e.BoardEntryOrder : 0,
            AttacksThisTurn = e.AttacksThisTurn,
            AttackedThisTurn = e.AttackedThisTurn,
            EngagedThisTurn = e.EngagedThisTurn,
            FusedThisTurn = e.FusedThisTurn,
            IsFaith = e.IsFaith,
            Keywords = e.Keywords.Select(k => k.Name).ToList(),
            KeywordValues = e.KeywordValues.ToDictionary(kv => kv.Key.Name, kv => kv.Value),
            Traits = e.Traits.Select(t => t.Name).ToList(),
            Counters = e.Counters.ToDictionary(kv => kv.Key.Name, kv => kv.Value),
        };
    }
}
````

## `game/src/KernelV3/Vm/CardVm.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.KernelV3.Vm;

// ============================================================================
// 卡牌虚拟机 —— 帧栈 + 挂起 + 原子性
//
// 主循环 StepUntilBlocked() 的四个退出点：
//   1. 帧栈空 && 触发队列空  → Completed
//   2. 需要玩家输入          → WaitingForInput（此时 Pending 非空）
//   3. 游戏结束              → GameOver
//   4. 步数超限              → Faulted（防玩家 DIY 出无限循环）
//
// 关键不变量：Pending 非空时，任何推进都不会发生。
// 这保证了效果结算的原子性 —— 不会出现「效果执行了一半」的状态。
// ============================================================================

public sealed partial class CardVm
{
    private readonly IVmWorld _world;
    private readonly VmEval _eval;
    private readonly List<VmFrame> _frames = new();
    // 待机列（R-3.3）：同一时机触发的多个能力必须按固定优先级排序，
    // 而不是简单先进先出。否则「入场曲」和「场上出现时」会按无关顺序结算。
    // 入列会记住合格监听者；轮到发动时还会确认能力仍然有效。
    private readonly List<(VmEvent Event, HashSet<(int EntityId, int EntrySerial, Ast.AbilityDef Ability, AuraGrantSource? Aura)> HandListeners)> _triggerQueue = new();

    /// <summary>
    /// 宿主续体队列：TurnRunner / CombatResolver 的「收尾动作」。
    ///
    /// 外层流程（回合推进、战斗结算）与 VM 是两套时序：外层的 C# 代码是同步的，
    /// 而 VM 遇到 Select / 选模式会挂起等玩家输入。把收尾动作直接写在
    /// StepUntilBlocked() 后面，等于「玩家还没选，法术已进墓地、rally 已 +1、
    /// 战斗伤害已交换」—— 时序撕裂。
    ///
    /// 正确做法：收尾动作压进这个队列，由主循环在**帧栈与触发队列都空之后**
    /// 才依次取出执行；一旦终局立即清空。
    /// </summary>
    private readonly Queue<Action> _hostContinuations = new();

    private int _nextChoiceId = 1;
    private int _faultBudget = 5000;

    /// <summary>
    /// 具名牌组表。卡面 "Replace your deck with the Apocalypse Deck"
    /// 按名字在这里解析成整套卡；未注册的名字会在结算时抛错。
    /// </summary>
    public static DeckDefTable DeckDefs { get; set; } = DeckDefTable.CreateDefault();

    /// <summary>
    /// 用卡包里定义的具名牌组覆盖内置回落表。
    /// 同名时卡包优先 —— 卡包才是真相源，回落表只是「读不到卡包时别崩」。
    /// </summary>
    public static void BindDeckDefs(DeckDefTable fromPacks)
    {
        if (fromPacks == null) return;
        DeckDefs = fromPacks;
    }

    /// <summary>旧测试入口保留的符号表。运行时使用 IVmWorld.Schema。</summary>
    public static GameSchema Schema { get; set; } = GameSchema.CreateDefault();

    public CardVm(IVmWorld world)
    {
        _world = world ?? throw new ArgumentNullException(nameof(world));
        _eval = new VmEval(world);

        // 世界发出的事件必须进得了触发队列，否则「每当抽牌时」这类能力
        // 只对显式 EnqueueEvent 的几处（入场曲 / 攻撃时 / 回合头）有效。
        // 这里注册的是**唯一的**转发通道：世界先记账再调它，
        // 而它只入队不推进 —— 结算时机仍由 StepUntilBlocked 独占。
        _world.TriggerSink = OnWorldEvent;
    }

    /// <summary>
    /// 世界事件的转发落点。
    ///
    /// 将事件排入能力队列，并同步更新纯计数器规则。能力推进仍由 StepUntilBlocked 独占。
    /// 转发只发生在世界的 EmitEvent 里，而 EnqueueEvent 的显式调用点
    /// （入场曲 / 攻撃时 / 回合头 / 进化）走的是另一条路，两者没有交集，
    /// 所以同一条事件不会被既转发又入队两次。
    ///
    /// 递归由 StepUntilBlocked 的步数上限兜住：事件触发出的能力再发事件时
    /// 仍然排进同一个队列，由同一层主循环取用，不会增加调用栈深度。
    /// </summary>
    private void OnWorldEvent(VmEvent ev)
    {
        EnqueueEvent(ev);
        // 规则脚本的纯计数步骤在原事件发生时落账。抽牌或破坏本身可能在一条能力的中间。
        if (ev.Kind == CoreEvent.OnCounterChange) return;
        var rules = _world.GrantedCounterAbilities;
        for (int i = 0; i < rules.Count; i++)
        {
            var (pid, _, ability) = rules[i];
            if (ability?.IsImmediatePoolCounterRule != true) continue;
            var trigger = ability.Trigger;
            if (trigger.Event != ev.Kind && trigger.SecondaryEvent != ev.Kind) continue;
            var leader = _world.EnumerateZone(ZoneRef.Leader, pid).FirstOrDefault();
            if (leader == null || !MatchesTrigger(trigger, ev, leader, ability)) continue;
            var scope = TriggerScope(ev, leader, ability, null);
            if (!_eval.EvalBool(ability.Condition, scope)) continue;
            ConsumeTriggerQuota(leader, ability);
            var frame = new VmFrame { Scope = scope, Ability = ability };
            foreach (ModifyCounterNode counter in ability.Body)
                if (_eval.EvalBool(counter.If, scope)) DoModifyCounter(counter, frame);
        }
    }

    public VmStatus Status { get; private set; } = VmStatus.Idle;
    public PendingChoice Pending { get; private set; }
    public string FaultMessage { get; private set; }
    public int StepsExecuted { get; private set; }

    public IReadOnlyList<VmFrame> Frames => _frames;
    public int PendingTriggerCount => _triggerQueue.Count;

    /// <summary>
    /// 注册一个宿主收尾动作：只有当当前所有帧与待触发事件全部结算完毕
    /// （含玩家完成中途所有选择）且对局未结束时，才按入队顺序执行。
    /// </summary>
    public void EnqueueContinuation(Action action)
    {
        if (action != null) _hostContinuations.Enqueue(action);
    }

    // ---------- 压入能力 ----------

    /// <summary>把一个能力的 Body 压入帧栈，开始执行。</summary>
    public void PushAbility(AbilityDef ability, VmScope scope)
    {
        if (ability?.Body == null || ability.Body.Count == 0) return;
        scope ??= new VmScope { Owner = ZoneScope.Self };
        _frames.Add(new VmFrame
        {
            Scope = scope,
            Code = ability.Body,
            Ability = ability,
        });
    }

    /// <summary>压入一段动作序列（用于替代同步递归）。</summary>
    public void PushBody(IReadOnlyList<EffectNode> body, VmScope scope,
                          RuntimeEntity owner = null, AbilityDef ability = null,
                          bool pendingActivation = false, bool requiresGrantedAbility = false, AuraGrantSource? auraSource = null)
    {
        if (body == null || body.Count == 0) return;
        _frames.Add(new VmFrame
        {
            Scope = scope ?? new VmScope { Owner = ZoneScope.Self },
            Code = body,
            OwnerEntity = owner,
            Ability = ability,
            PendingActivation = pendingActivation,
            RequiresGrantedAbility = requiresGrantedAbility,
            AuraSource = auraSource,
        });
    }

    /// <summary>把事件放进触发队列。</summary>
    /// <summary>新回合开始：清空每回合触发计数。</summary>
    public void ResetTriggerCounts() => _triggerCounts.Clear();

    /// <summary>
    /// 仅在 VM 完全空闲（无挂起帧、无触发队列、无宿主闭包续体）时复制回合内触发限次表。
    /// </summary>
    public void CopyIdleStateFrom(CardVm other)
    {
        if (other == null) return;
        if (other.Pending != null || other._frames.Count != 0 || other._triggerQueue.Count != 0 || other._hostContinuations.Count != 0)
            throw new InvalidOperationException("禁止从非空闲态 CardVm 复制状态（存在闭包续体或挂起帧）。");
        _triggerCounts.Clear();
        foreach (var kv in other._triggerCounts)
            _triggerCounts[kv.Key] = kv.Value;
        _currentTurnOwner = other._currentTurnOwner;
        _nextChoiceId = other._nextChoiceId;
    }

    public void EnqueueEvent(VmEvent ev)
    {
        if (ev == null) return;

        // 只让事件发生时已经持有监听能力的对象响应。
        var listeners = ev.Kind is CoreEvent.OnAddToHand or CoreEvent.OnDeckToHand or CoreEvent.OnAddToDeck
            or CoreEvent.OnBuff or CoreEvent.OnResonance or CoreEvent.OnKeywordModified
            ? CollectTriggerCandidates(ev).Values.SelectMany(abilities => abilities)
                .Where(x => !x.e.IsSilenced && x.ab.Trigger != null
                    && (x.ab.Trigger.Event == ev.Kind || x.ab.Trigger.SecondaryEvent == ev.Kind)
                    && MatchesTrigger(x.ab.Trigger, ev, x.e, x.ab))
                .Select(x => (x.e.EntityId, x.e.EntrySerial, x.ab, x.auraSource)).ToHashSet()
            : null;

        // 按优先级有序插入（稳定：同优先级保持入列顺序）
        int i = _triggerQueue.Count;
        while (i > 0 && _triggerQueue[i - 1].Event.EffectivePriority > ev.EffectivePriority) i--;
        _triggerQueue.Insert(i, (ev, listeners));
    }

    // ---------- 主循环 ----------

    /// <summary>
    /// 推进到「需要外部输入」或「完成」为止。
    /// 这是整个战斗引擎唯一的推进点 —— 没有别的地方会偷偷执行动作。
    /// </summary>
    public VmStatus StepUntilBlocked()
    {
        StepsExecuted = 0;

        try
        {
            while (true)
            {
                // 不变量：有挂起选择时绝不推进
                if (Pending != null) { Status = VmStatus.WaitingForInput; return Status; }

                // 终局铁律：主战者生命归 0 之后，任何后续结算都必须停止。
                // 少了这一步，主战者归 0 后仍会继续跑谢幕曲 ——
                // 实测「击杀后谢幕曲把主战者奶回 2 点」，对局永远结束不了。
                if (_world is Battle.BattleState bsNow && bsNow.Winner() != -1)
                {
                    _frames.Clear();
                    _triggerQueue.Clear();
                    // 终局后一切收尾动作都必须丢弃：法术不该再进墓地，
                    // rally 不该再 +1，对手回合也不该被开起来。
                    _hostContinuations.Clear();
                    Pending = null;
                    Status = VmStatus.GameOver;
                    return Status;
                }

                // 帧栈空：把下一个事件转成帧
                if (_frames.Count == 0)
                {
                    if (_triggerQueue.Count > 0)
                    {
                        if (++StepsExecuted > _faultBudget) return Fault("触发链超过步数上限");
                        FlushNextTrigger();
                        continue;
                    }
                    // 帧与事件都清空了，才轮到宿主收尾动作。
                    // 收尾动作本身可能再次入队事件或压帧（例如法术进墓地会触发
                    // 「每当一张卡进入墓地」），所以执行完必须 continue 重新判空。
                    if (_hostContinuations.Count > 0)
                    {
                        if (++StepsExecuted > _faultBudget) return Fault("宿主续体超过步数上限");
                        var next = _hostContinuations.Dequeue();
                        next();
                        continue;
                    }
                    // 帧栈、触发队列、宿主续体全空：本次结算正常收尾。
                    // 用 Completed 而不是 Idle 区分「还没开始」与「刚跑完」。
                    // 第一次调用且什么都没执行时仍然算 Completed —— 语义是
                    // 「此刻没有待办」，调用方读结果即可。
                    Status = VmStatus.Completed;
                    return Status;
                }

                if (++StepsExecuted > _faultBudget) return Fault("执行步数超过上限");

                var frame = _frames[^1];

                // 当前帧执行完毕
                if (frame.IsDone)
                {
                    _frames.RemoveAt(_frames.Count - 1);
                    continue;
                }

                // 惰性激活：轮到这条能力执行的那一刻才判在场存活、条件与代价。
                // 同事件的多条能力是批量入队的，A 可能把 B 炸死或改变场面；
                // 提前判完会让已离场的 B 诈尸执行（174 号文档 一.2）。
                if (frame.PendingActivation && frame.Ip == 0)
                {
                    frame.PendingActivation = false;
                    var owner = frame.OwnerEntity;
                    var ab = frame.Ability;
                    if (frame.Scope.Event is { IsDirectInvocation: true } invocation
                        && (owner == null || owner.IsSilenced || owner.Zone != ZoneRef.Board
                            || owner.EntrySerial != frame.Scope.Source?.EntrySerial
                            || !MatchesTrigger(ab.Trigger, invocation, owner, ab)
                            || (frame.AuraSource == null && !frame.RequiresGrantedAbility && owner.LastWordsRemoved)))
                    {
                        _frames.RemoveAt(_frames.Count - 1);
                        continue;
                    }
                    if (owner?.IsAbilityLost(ab, frame.AuraSource) == true)
                    {
                        _frames.RemoveAt(_frames.Count - 1);
                        continue;
                    }
                    if (owner != null && !IsStillInValidZone(ab?.Trigger, frame.Scope, owner))
                    {
                        _frames.RemoveAt(_frames.Count - 1);
                        continue;
                    }
                    if (frame.RequiresGrantedAbility && (owner == null || owner.IsSilenced
                        || !_world.GrantedAbilities.Any(g => g.e == owner && ReferenceEquals(g.ab, ab))))
                    {
                        _frames.RemoveAt(_frames.Count - 1);
                        continue;
                    }
                    if (frame.AuraSource is { } auraSource && _world is Battle.BattleState battle
                        && !battle.AuraGrantedAbilities(owner, frame.Scope.Event.Kind).Any(g => g.Source == auraSource && ReferenceEquals(g.Ability, ab)))
                    {
                        _frames.RemoveAt(_frames.Count - 1);
                        continue;
                    }
                    if (ab != null && owner != null)
                    {
                        if (IsFanfareSuppressed(owner, ab))
                        { _frames.RemoveAt(_frames.Count - 1); continue; }
                        if (_eval.EvalBool(ab.Condition, frame.Scope) == false)
                        { _frames.RemoveAt(_frames.Count - 1); continue; }
                        int pid = owner.PlayerId;
                        var ppKey = _world.Schema.Counter("pp");
                        var shadowKey = _world.Schema.Counter("shadow");
                        var earthKey = _world.Schema.Counter("earth_sigil");
                        Dictionary<CostSpec, int> resolvedCosts = null;
                        foreach (var cost in ab.Costs ?? Array.Empty<CostSpec>())
                            if (cost.Amount is { Op: not NumOp.Const })
                                (resolvedCosts ??= new())[cost] = _eval.EvalNum(cost.Amount, frame.Scope);
                        if (!CostExecutor.CanPay(_world, pid, owner, ab.Costs, ppKey, shadowKey, earthKey, ab.Body, resolvedCosts))
                        { _frames.RemoveAt(_frames.Count - 1); continue; }
                        // 必须把 ab.Body 传下去：Body 自带 ConditionalNode 时
                        // 条件判定与扣减都由体内负责，入口提前抢扣会吞掉墓场、
                        // 让唤灵效果判假（180 号文档 A2）。
                        CostExecutor.Pay(_world, pid, owner, ab.Costs, ppKey, shadowKey, earthKey, ab.Body, resolvedCosts);
                        if (owner != null) ConsumeTriggerQuota(owner, ab);
                        QueueRepeatedLastWords(frame, owner, ab);
                        _world.EmitEvent(new VmEvent
                        {
                            Kind = CoreEvent.OnAbilityActivated,
                            Subject = owner != null ? EntityRef.From(owner) : null,
                            PlayerId = pid,
                            ActivatedAbility = ab,
                        });
                    }
                }

                if (frame.Ability != null && frame.OwnerEntity == null)
                {
                    frame.Scope.SourceAbility = frame.Ability;
                    frame.Scope.SourceAura = null;
                }

                var node = frame.Code[frame.Ip];

                // 节点级前置条件
                if (node.If != null && !_eval.EvalBool(node.If, frame.Scope))
                {
                    frame.Ip++;
                    continue;
                }

                // 执行一个原子节点。返回 true 表示已挂起等输入。
                bool blocked = ExecNode(node, frame);
                if (blocked)
                {
                    // 发动前预选：当前作用域带着玩家已经选好的答案，
                    // 当场调 SubmitChoice 原地消解，绝不二次弹窗。
                    //
                    // 关键：**不改 DoSelect / ResolveOrBlock / DoBranch 的任何一行**。
                    // 它们需要玩家输入时全都走 Block()，恢复时全都走 SubmitChoice()。
                    // 在这里当场 Submit 一次，等同于玩家刚刚立刻点选 ——
                    // frame.ResolvedChoiceIp、目标绑定、模式分支压栈全部由现成逻辑完成。
                    if (Pending != null
                        && frame.Scope?.PreCommittedChoices != null
                        && frame.Scope.PreCommittedChoices.Count > 0)
                    {
                        var preAnswer = frame.Scope.PreCommittedChoices.Dequeue();
                        SubmitChoice(Pending.ChoiceId, preAnswer);
                        continue;
                    }

                    Status = VmStatus.WaitingForInput;
                    return Status;
                }

                // 节点执行成功才推进 Ip（挂起时不推进，恢复后重跑本节点）
                frame.Ip++;

                // 状态结算：把 Life <= 0 的场上实体移入墓地并触发 OnDestroy。
                // 不循环到底是为了让每次只处理一层，避免事件风暴。
                if (_world.ProcessStateBasedActions() > 0)
                {
                    if (++StepsExecuted > _faultBudget) return Fault("状态结算次数超过上限");
                }
            }
        }
        catch (VmFaultException ex)
        {
            return Fault(ex.Message);
        }
    }

    /// <summary>
    /// 状态已因熔断而不可信。
    ///
    /// 熔断发生在任意一个原子节点中途（超步数 / 未知循环 / 宏缺失）：
    /// 此前已经扣的血、抽的牌、加的计数**都已经落到 BattleState 上**，
    /// 无法撤销 —— 完整回滚需要对整个对局做深拷贝，代价远超收益。
    ///
    /// 所以这里不做假回滚，而是把这个事实显式暴露出去：
    /// 调用方看到 true 就必须重建 BattleState，不能继续用当前这局。
    /// 沉默地继续才是真正危险的（分数、胜负都建立在半截状态上）。
    /// </summary>
    public bool StateCorrupted { get; private set; }

    private VmStatus Fault(string msg)
    {
        FaultMessage = msg;
        Status = VmStatus.Faulted;
        StateCorrupted = true;
        _frames.Clear();
        _triggerQueue.Clear();
        _hostContinuations.Clear();
        Pending = null;
        return Status;
    }

    /// <summary>
    /// 丢弃尚未结算的触发队列。
    ///
    /// 供测试的布置阶段使用：SpawnCard 现在会真的发出 OnEnterField（召唤进场的
    /// 随从否则不计连携、不触发「进入战场时」），但布置用的 SpawnCard 不该在
    /// 测试正式开始前就把监听者的能力跑掉。布置完成后调用一次即可。
    /// </summary>
    public void DropPendingTriggers() => _triggerQueue.Clear();

    /// <summary>丢弃全部未执行的宿主收尾动作（布置阶段 / 回滚时使用）。</summary>
    public void DropPendingContinuations() => _hostContinuations.Clear();

    // ---------- 挂起与恢复 ----------

    /// <summary>设置挂起状态。返回 true（表示已阻塞）。</summary>
    private bool Block(PendingChoice choice)
    {
        // PlayerId 由相对视角换算出绝对玩家编号：
        // 接上 UI 或双人对战时，外层必须知道该弹给玩家 0 还是 1。
        int pid = _frames.Count > 0
            ? _frames[^1].Scope.ResolvePlayer(choice.Player)
            : _currentTurnOwner;

        choice = new PendingChoice
        {
            ChoiceId = _nextChoiceId++,
            Player = choice.Player,
            PlayerId = pid,
            Kind = choice.Kind,
            Candidates = choice.Candidates,
            MinSelect = choice.MinSelect,
            MaxSelect = choice.MaxSelect,
            Slot = choice.Slot,
            Prompt = choice.Prompt,
        };
        Pending = choice;
        return true;
    }

    /// <summary>
    /// 玩家做出选择，把结果写回槽位并清除挂起。
    /// 调用后需要再次 StepUntilBlocked()。
    /// </summary>
    public void SubmitChoice(int choiceId, IReadOnlyList<int> selectedEntityIds)
    {
        if (Pending == null) throw new VmFaultException("当前没有挂起的选择");
        if (Pending.ChoiceId != choiceId)
            throw new VmFaultException($"选择 id 不匹配：期望 {Pending.ChoiceId}，收到 {choiceId}");

        int count = selectedEntityIds?.Count ?? 0;
        if (count < Pending.MinSelect || count > Pending.MaxSelect)
            throw new VmFaultException($"选择数量非法：允许 {Pending.MinSelect}~{Pending.MaxSelect}，收到 {count}");

        foreach (var id in selectedEntityIds ?? Array.Empty<int>())
            if (!Pending.Candidates.Contains(id))
                throw new VmFaultException($"实体 {id} 不在候选列表中");

        // 同一个实体重复提交会让下游把一张卡当成两张用（例如「+2/+2」叠两次）。
        // 数量校验只看 count，看不出重复，必须显式拦（179 号文档 P0-3-4）。
        if (count > 0)
        {
            int distinct = selectedEntityIds.Distinct().Count();
            if (distinct != count)
                throw new VmFaultException(
                    $"选择包含重复实体：提交 {count} 项，去重后 {distinct} 项");
        }

        var frame = _frames.Count > 0 ? _frames[^1] : null;
        if (frame == null) throw new VmFaultException("没有可恢复的帧");

        // ---- 发现：候选是 CardId（不是实体 id），选完要真的把卡造出来 ----
        if (Pending.Kind == ChoiceKind.DiscoverCard)
        {
            // Prompt 里带着 "discover|<zone>|<owner>"。
            var zone = ZoneRef.Hand;
            int owner = frame.Scope.ResolvePlayer(frame.Scope.Owner);
            var parts = (Pending.Prompt ?? "").Split('|');
            if (parts.Length == 3)
            {
                if (int.TryParse(parts[1], out var z)) zone = (ZoneRef)z;
                if (int.TryParse(parts[2], out var o)) owner = o;
            }

            // 必须遍历**全部**选中的卡：X 选 Y 时 Y 可能 > 1，
            // 早先写死 selectedEntityIds[0]，第二个选择被整个丢掉。
            var madeCards = new List<RuntimeEntity>();
            foreach (var cid in selectedEntityIds ?? Array.Empty<int>())
            {
                var made = SpawnAndCollect(cid, zone, owner, madeCards);
                if (made == null) continue;
                frame.Scope.LastSpawnedCardId = cid;
            }
            var madeRefs = madeCards.Select(EntityRef.From).ToList();
            frame.Scope.BindRefs(Pending.Slot, madeRefs);
            frame.Scope.Chosen = madeRefs.Count > 0 ? madeRefs[0] : null;

            // 卡已经在这里造好了，不需要重跑 DoSpawn（重跑会再造一张）。
            // 必须显式前进指令指针，与 SelectMode 分支的步进契约一致：
            // 只清 Pending 不推 Ip，下一次 StepUntilBlocked 会再执行一遍本条指令。
            frame.Ip++;
            Pending = null;
            Status = VmStatus.Running;
            return;
        }

        // ---- 模式抉择：候选是模式下标，不是实体 ID ----
        if (Pending.Kind == ChoiceKind.SelectMode)
        {
            var branchNode = frame.Ip < frame.Code.Count ? frame.Code[frame.Ip] as Ast.BranchModeNode : null;
            frame.Ip++;
            var chosenModes = selectedEntityIds ?? Array.Empty<int>();
            Pending = null;
            Status = VmStatus.Running;

            // 顺序铁律：**先压栈，再发事件，最后交还调用方统一推进**。
            //
            // 早先的写法是先 EmitEvent + StepUntilBlocked()，再 PushBody ——
            // 那次 StepUntilBlocked 会在选项还没压栈时就跑完整个触发链，
            // 于是「Do this 2 times: Select a Mode...」的第二轮循环、
            // 以及模式之后的后续动作，全都抢在玩家选中的模式之前执行。
            if (branchNode != null)
            {
                // 多选模式按**选项编号升序**执行，与玩家点选顺序无关（76-c 6.2-7）。
                // 先升序排一遍，再倒序压栈 —— 帧栈后进先出，倒序压入才正序执行。
                var ordered = chosenModes.Where(x => x >= 0 && x < branchNode.Options.Count)
                                         .OrderBy(x => x).ToList();
                for (int i = ordered.Count - 1; i >= 0; i--)
                    // 用 DeriveForBranch 而不是裸 Derive：「Give <目标> N 个模式」
                    // 的受予者要从 branchNode.GrantTarget 继承进子作用域，
                    // 否则选项里的 $selected 指不到正确对象。
                    PushBody(branchNode.Options[ordered[i]], DeriveForBranch(branchNode, frame.Scope));
            }

            // 「Whenever you select Modes, ...」的触发点：玩家确认选择之后、
            // 选项执行之前。信仰靠它每次 +1。
            // 只入列事件，不在这里推进 —— 由调用方统一 StepUntilBlocked()，
            // 与 SelectTarget 分支保持同一契约（谁 SubmitChoice 谁推进）。
            _world.EmitEvent(new VmEvent
            {
                Kind = CoreEvent.OnSelectMode,
                PlayerId = frame.Scope.ResolvePlayer(frame.Scope.Owner),
            });
            return;
        }

        var refs = new List<EntityRef>();
        foreach (var id in selectedEntityIds ?? Array.Empty<int>())
        {
            // 必须搜全部 8 个区域。
            // 早先只搜 Board/Hand/Deck/Cemetery，于是「选主战者」永远找不到实体，
            // 槽位被写成空列表 → 重跑指令时又弹一次同样的选择 →
            // AutoChoicePolicy 连续 500 次后抛「自动选择死循环」崩掉整局。
            var live = _world.EnumerateZone(ZoneRef.Board, -1)
                .Concat(_world.EnumerateZone(ZoneRef.Leader, -1))
                .Concat(_world.EnumerateZone(ZoneRef.Hand, -1))
                .Concat(_world.EnumerateZone(ZoneRef.CrestArea, -1))
                .Concat(_world.EnumerateZone(ZoneRef.ExArea, -1))
                .Concat(_world.EnumerateZone(ZoneRef.Deck, -1))
                .Concat(_world.EnumerateZone(ZoneRef.Cemetery, -1))
                .Concat(_world.EnumerateZone(ZoneRef.Banished, -1))
                .FirstOrDefault(e => e.EntityId == id);
            if (live != null) refs.Add(EntityRef.From(live));
        }
        // AppendToSlot 时累加而不是覆盖：
        //   "Select an allied and enemy follower" 连选两次，第二次要把敌方
        //   追加到第一次选中的己方后面，后续的 them 才能同时作用于两张。
        var selectNode = frame.Ip < frame.Code.Count ? frame.Code[frame.Ip] as SelectTargetNode : null;

        // 双写：$choose{K} 单独记本次结果，$selected 按 AppendToSlot 决定覆盖或追加。
        frame.Scope.BindSelection(Pending.Slot, refs, selectNode != null && selectNode.AppendToSlot);
        frame.Scope.Chosen = frame.Scope.Read(Pending.Slot).FirstOrDefault();

        // 同步到源实体：跨时机的「同名副本」查询要靠它回指。
        //   "Evolve: Select ... Super-Evolve: Banish all enemy copies of it"（10334110）
        // 超进化是另一条能力，作用域里 $selected 已经空了。
        if (frame.Scope.Source != null && Pending.Slot == TargetSpec.SlotSelected)
        {
            var srcRef = frame.Scope.Source.Value;
            var carrier = _world.GetLive(srcRef.EntityId, srcRef.EntrySerial);
            if (carrier != null)
            {
                carrier.LastSelectedRefs.Clear();
                carrier.LastSelectedRefs.AddRange(frame.Scope.Read(Pending.Slot));
                // 序数槽位同样要跨时机存活：
                //   "Evolve: Select ... Super-Evolve: deal damage equal to
                //    the attack of the second selected follower"
                // 超进化是另一条能力，作用域里 $chooseK 已经空了。
                carrier.LastChooseRefs.Clear();
                for (int k = 1; k <= frame.Scope.SelectSequence; k++)
                    carrier.LastChooseRefs.Add(frame.Scope.Read(TargetSpec.SlotChoose(k)).ToList());
            }
        }

        // 记下「本条指令刚被选完」，重入时节点据此放行。
    // 不能只看槽位非空 —— 同一条能力里的下一条 Select 会误判成「已选过」。
        frame.ResolvedChoiceIp = frame.Ip;

        // 不推进 Ip：挂起时主循环没有前进，恢复后必须**重跑本节点**。
        // 节点靠「槽位已绑定」判断玩家已经选过，从而继续执行而不是再次挂起。
        // （DoSelect 同样依赖这一点：它检查槽位非空后直接放行）
        Pending = null;
        Status = VmStatus.Running;
    }

    // ---------- 事件转帧 ----------

    /// <summary>从触发队列取一个事件，转成执行帧。</summary>
    /// <summary>
    /// 从触发队列取一个事件，扫描所有在场能力的 TriggerSpec，匹配上的压入执行帧。
    ///
    /// 之前这里只是把事件重新 Emit 一次，什么也不匹配 ——
    /// 「每当 X 时，Y」类能力永远不会触发。
    /// </summary>
    private void FlushNextTrigger()
    {
        if (_triggerQueue.Count == 0) return;
        var (ev, listeners) = _triggerQueue[0];
        _triggerQueue.RemoveAt(0);
        if (listeners is { Count: 0 }) return;

        // 协作计数事件是引擎内部的「时点标记」，不对应任何卡面能力：
        // 轮到它出队时把延迟的 rally +1 落账即可（174 号文档 一.3）。
        if (ev.Kind == CoreEvent.OnRallyCount)
        {
            if (_world is Battle.BattleState bsRally && ev.Subject != null)
            {
                var subjR = bsRally.GetLive(ev.Subject.Value.EntityId, ev.Subject.Value.EntrySerial);
                if (subjR != null) bsRally.FlushDeferredRally(subjR);
                else bsRally.FlushDeferredRallyById(ev.Subject.Value.EntityId);
            }
            return;
        }

        var byEntity = CollectTriggerCandidates(ev);

        // 待压栈的能力：必须先「按主客场+旧新顺序」正向判完条件与代价，
        // 再倒序压进 LIFO 帧栈（倒序压栈才能正序执行）。
        // 不能把外层循环直接倒过来 —— 那样排在后面的能力会先扣掉 necromancy 的墓场
        // 与 earth rite 的土之印，前面的能力反而没资源可用。
        // 分两个梯队收集，最后再拼接：
        //   梯队 1（自身能力，优先级 10）—— 事件主体自己的 Fanfare: / Evolve: /
        //           Engage: / Fuse: / 谢幕曲。规则要求它先于任何旁观监听结算。
        //   梯队 2（旁观监听，优先级 20+）—— 场上的「每当有随从进化时」之类。
        // 之前只有一个队列、按进场先后扫 Board，于是被动进化时后进场的随从
        // 自己的 Evolve: 会排在老随从的监听之后，与优先级定义相反。
        var selfTier = new List<(RuntimeEntity owner, AbilityDef ability, VmScope scope, bool granted, AuraGrantSource? auraSource)>();
        var watchTier = new List<(RuntimeEntity owner, AbilityDef ability, VmScope scope, bool granted, AuraGrantSource? auraSource)>();

        // 同一时机里同名卡只发动 1 张（76-c 6.2-8 瞬念召唤铁律）。
        // 牌组里的两张同名 Invoke 卡都会收到 TurnStart，
        // 各自的能力体都是「把自己移到战场」，不去重就会两张一起上场。
        // 按 (CardId, 事件种类) 去重，键在本次入列内有效。
        var firedOnce = new HashSet<(int CardId, Core.CoreEvent Ev)>();

        foreach (var kv in byEntity)
        {
            var e = kv.Value[0].e;
            // 沉默：被剥夺能力的实体不再响应任何印制能力或已授予能力。
            if (e.IsSilenced) continue;
            foreach (var (_, ab, granted, auraSource) in kv.Value)
            {
                if (ab.Trigger == null) continue;
                if (listeners != null && !listeners.Contains((e.EntityId, e.EntrySerial, ab, auraSource))) continue;
                // 并列事件："Whenever you play or Fuse a Loot card" 两个都要能触发。
                if (ab.Trigger.Event != ev.Kind && ab.Trigger.SecondaryEvent != ev.Kind) continue;

                // Evolve: / Super-Evolve: 冒号头只认玩家手动花费 EP/SEP 的进化。
                // 能力效果自动进化（"Evolve this follower"）不触发这两类头，
                // 只会触发 When/Whenever ... evolves 这类事件从句。
                if (ab.Trigger.ManualEvolveOnly && !ev.IsManualEvolve) continue;

                if (!MatchesTrigger(ab.Trigger, ev, e, ab)) continue;

                // 条件与效果体必须共用同一个完整作用域。
                // 条件里出现的「本卡」「被破坏的那个随从」全部落到 Source / Trigger 上：
                //   <ev>: HasState(Evolved, Self)      → Source 未绑定时 Resolve 恒空，条件恒假
                //   Skybound Art: ctr:skybound_gauge   → 计数器挂在手牌实体上，没有 Source 就读成 0
                // 之前条件用的是只有 Controller 的空 scope，这些条件在判定阶段全部失明。
                var scope = TriggerScope(ev, e, ab, auraSource);

                // 条件 / 代价 / 触发额度 / 发动浮窗**全部不在**这里做：
                // 同事件的多条能力是批量入队的，A 的能力可能把 B 炸死或改变场面，
                // 提前判完会让已离场的 B 诈尸执行、或让 B 吃不到 A 产生的墓场（174 号文档 一.2）。
                // 改由 StepUntilBlocked 在 frame.Ip == 0 时惰性激活。

                // 只有「在自己卡上监听的牌库能力」(Invoke) 走同名去重。
                // 场上两个同名随从的 Whenever 必须各触发一次，不能被这条吃掉。
                if (ab.Trigger.ActiveZone == Core.ActiveZoneScope.Deck)
                {
                    // 满场时不触发牌组瞬念召唤（Invoke），避免白白消耗每回合1次的限额（178 号文档 1.2）
                    int maxBoard = (_world as Battle.BattleState)?.Rules.MaxBoardSize ?? Battle.PlayerState.MaxBoard;
                    if (_world.EnumerateZone(ZoneRef.Board, e.PlayerId).Count() >= maxBoard)
                        continue;

                    int cid = e.Def?.CardId ?? 0;
                    if (cid != 0 && !firedOnce.Add((cid, ev.Kind))) continue;
                }

                // 判据只看「这一条能力属不属于事件主体自己」，与卡名、事件种类无关。
                bool isSelfAbility = ev.Subject != null
                                     && ev.Subject.Value.EntityId == e.EntityId;

                // 只有「事件主体自身的主动能力」才挂载预选答案。
                // 旁观卡（isSelfAbility == false）与初始化事件绝不触碰，
                // 否则开场那批 TurnStart 会把答案提前吃光。
                bool isPrimaryEvent = ev.Kind == CoreEvent.OnPlay
                                   || ev.Kind == CoreEvent.OnEvolve
                                   || ev.Kind == CoreEvent.OnSuperEvolve
                                   || ev.Kind == CoreEvent.OnEngage;

                if (isSelfAbility && isPrimaryEvent && e.PreCommittedChoices != null)
                {
                    scope.PreCommittedChoices = e.PreCommittedChoices;
                }

                (isSelfAbility ? selfTier : watchTier).Add((e, ab, scope, granted, auraSource));
            }
        }

        // 先自身、后旁观。
        var orderedToPush = new List<(RuntimeEntity owner, AbilityDef ability, VmScope scope, bool granted, AuraGrantSource? auraSource)>();
        orderedToPush.AddRange(selfTier);
        if (ev.Kind == CoreEvent.OnPlay && ev.Subject?.Snapshot?.Def?.Kind == CardKind.Follower)
        {
            var eligible = selfTier.Where(x => x.ability.Trigger is { Event: CoreEvent.OnPlay, IsFanfare: true }
                && x.ability.Body is { Count: > 0 } && !IsFanfareSuppressed(x.owner, x.ability)).ToList();
            if (eligible.Count > 0 && ConsumeLeaderKeyword(eligible[0].owner.PlayerId, _world.Schema.Keyword("double_fanfare_once")))
                foreach (var (owner, ability, scope, granted, auraSource) in eligible)
                {
                    if (ability.Costs?.Any(c => c.Kind == CostKind.UsePp
                        && string.Equals(c.Label, "enhance", StringComparison.OrdinalIgnoreCase)) == true) continue;

                    scope.PromptForSingleTarget = true;
                    var repeat = RepeatScope(scope);
                    repeat.PromptForSingleTarget = true;
                    repeat.AllowSelectionHistoryFallback = false;
                    orderedToPush.Add((owner, ability, repeat, granted, auraSource));
                }
        }
        orderedToPush.AddRange(watchTier);

        // 倒序压栈 = 正序执行（_frames 是后进先出）。
        // 正序压栈会让整批能力的执行顺序反转，违反 76-c 4.1 铁律 2。
        for (int i = orderedToPush.Count - 1; i >= 0; i--)
        {
            var (owner, ability, scope, granted, auraSource) = orderedToPush[i];
            PushBody(ability.Body, scope, owner, ability, pendingActivation: true, requiresGrantedAbility: granted, auraSource: auraSource);
        }
    }

    private void QueueRepeatedLastWords(VmFrame frame, RuntimeEntity owner, AbilityDef ability)
    {
        var ev = frame.Scope.Event;
        if (frame.IsRepeatedActivation || ev is not { Kind: CoreEvent.OnDestroy, IsDirectInvocation: false }
            || !ability.IsOwnLastWords
            || ev.Subject is not { } subject || subject.EntityId != owner.EntityId
            || subject.Snapshot?.Def?.Kind != CardKind.Follower
            || !ConsumeLeaderKeyword(owner.PlayerId, _world.Schema.Keyword("double_last_words_once"))) return;

        // 留在本次破坏事件内。只重新结算能力，破坏及旁观触发仍只有一次。
        _frames.Insert(_frames.Count - 1, new VmFrame
        {
            Scope = RepeatScope(frame.Scope),
            Code = ability.Body,
            OwnerEntity = owner,
            Ability = ability,
            PendingActivation = true,
            RequiresGrantedAbility = frame.RequiresGrantedAbility,
            AuraSource = frame.AuraSource,
            IsRepeatedActivation = true,
        });
    }

    private bool ConsumeLeaderKeyword(int player, SymbolId<KeywordTag> keyword)
    {
        var leader = _world.EnumerateZone(ZoneRef.Leader, player).FirstOrDefault();
        if (leader == null || !leader.Keywords.Remove(keyword)) return false;
        leader.KeywordValues.Remove(keyword);
        leader.TempModifiers.RemoveAll(m => m.IsKeywordGrant && m.Keyword == keyword);
        _world.EmitEvent(new VmEvent
        {
            Kind = CoreEvent.OnKeywordModified, Subject = EntityRef.From(leader),
            Amount = -1, CounterName = keyword.Name, PlayerId = player,
        });
        return true;
    }

    private static VmScope RepeatScope(VmScope original)
    {
        var scope = new VmScope
        {
            Owner = original.Owner, Controller = original.Controller, Source = original.Source,
            Trigger = original.Trigger, Event = original.Event, SourceAbility = original.SourceAbility,
            SourceAura = original.SourceAura,
        };
        if (original.Event?.Object is { } other) scope.BindRefs(TargetSpec.SlotOpposing, new[] { other });
        return scope;
    }

    private bool IsFanfareSuppressed(RuntimeEntity card, AbilityDef ability)
        => ability?.Trigger is { Event: CoreEvent.OnPlay, IsFanfare: true }
            && card?.Def != null
            && (_world is Battle.BattleState battle
                ? battle.IsFanfareSuppressed(card, card.Def.Kind)
                : card.Def.Kind == CardKind.Follower && _world.HasEffectiveKeyword(card, _world.Schema.Keyword("suppress_fanfare")));

    private Dictionary<int, List<(RuntimeEntity e, Ast.AbilityDef ab, bool granted, AuraGrantSource? auraSource)>> CollectTriggerCandidates(VmEvent ev)
    {
        // 候选能力 = 印制在卡上的 + 运行时授予的
        var byEntity = new Dictionary<int, List<(RuntimeEntity e, Ast.AbilityDef ab, bool granted, AuraGrantSource? auraSource)>>();

        // 必须扫描所有「能力可能生效」的区域：
        //   场上、EX 区、手牌（魔力增幅）、牌库（瞬念召唤）、纹章区、墓地（部分谢幕曲）
        // 只扫 Board + ExArea 会让 ActiveZone=Hand 的能力永远收不到事件。
        // 同时诱发多个能力时的入列排序（R-4.1 第 2 条）：
        //   当前回合玩家的纹章（旧->新） -> 当前回合玩家的场上卡（旧->新）
        //   -> 对手的纹章（旧->新） -> 对手的场上卡（旧->新）
        // 另外手牌 / 牌组 / 额外区里的监听卡也要扫，放在最后。
        int curP = _currentTurnOwner;
        int othP = 1 - curP;
        var candidates = new System.Collections.Generic.List<RuntimeEntity>();
        void AddZone(ZoneRef z, int pid)
        {
            foreach (var x in _world.EnumerateZone(z, pid)) candidates.Add(x);
        }
        AddZone(ZoneRef.CrestArea, curP);
        AddZone(ZoneRef.Board, curP);
        AddZone(ZoneRef.CrestArea, othP);
        AddZone(ZoneRef.Board, othP);
        AddZone(ZoneRef.ExArea, curP);
        AddZone(ZoneRef.ExArea, othP);
        AddZone(ZoneRef.Hand, curP);
        AddZone(ZoneRef.Hand, othP);
        AddZone(ZoneRef.Deck, curP);
        AddZone(ZoneRef.Deck, othP);
        // 墓地也必须扫：DestroyEntity 的顺序是「移区 -> 发事件」，
        // 谢幕曲卡收到 OnDestroy 时**已经在墓地**，不在场上。
        // 不扫墓地，全卡池的谢幕曲都是白板。
        // 放宽只在 MatchesTrigger 里按「事件主体就是它自己」逐条判定，
        // 墓地里的卡不会因为这条扫描而响应别人的死亡。
        AddZone(ZoneRef.Cemetery, curP);
        AddZone(ZoneRef.Cemetery, othP);
        // 放逐区同样要扫：「When this card leaves the field, banish it.」的卡
        // 在事件送达时**已经在放逐区**，不扫这里它的离场时能力永远不会触发
        // （实测：被放逐的卡「离场时打 3 点」打 0 点）。
        AddZone(ZoneRef.Banished, curP);
        AddZone(ZoneRef.Banished, othP);

        // 到期的纹章停在 ZoneRef.None（离场但不进任何区域）。
        // 它们也在这条事件上监听自己的谢幕曲，必须进候选池；
        // MatchesTrigger 的 graveSelf 会按 EntityId + EntrySerial 精确限定范围。
        if (ev.Subject != null)
        {
            var subj = _world.GetLive(ev.Subject.Value.EntityId, ev.Subject.Value.EntrySerial);
            if (subj != null && ((subj.Zone == ZoneRef.None && subj.Def?.Kind == CardKind.Crest)
                    || (ev.Kind == CoreEvent.OnFusedMaterial && subj.Zone == ZoneRef.FuseMaterial))
                && !candidates.Contains(subj))
                candidates.Add(subj);
        }

        foreach (var e in candidates)
        {
            if (e.Def == null) { }
            // 「Remove Last Words」移除的是 OnDestroy 能力本身，
            // 而谢幕曲不是关键词，从关键词表删「last words」拦不住它 ——
            // 必须在候选阶段就整条跳过。
            bool lastWordsRemoved = e.LastWordsRemoved;

            // 191 号文档 问题 1：排他性形态读取。
            //
            // 结晶护符被破坏时，DestroyEntity 会先把 e.Def 还原成随从本体，
            // 再发 OnDestroy。若这里照常扫 e.Def，下面又扫 e.LastFieldDef，
            // 就会把「本体谢幕曲」与「结晶形态谢幕曲」同时放进候选池 → 双触发。
            //
            // 正确语义：实体以替代形态离场时，本次离场事件只认离场瞬间的形态。
            bool useLastFieldDef = e.LastFieldDef != null && ev.Subject != null
                && ev.Subject.Value.EntityId == e.EntityId
                && (ev.Kind == CoreEvent.OnDestroy || ev.Kind == CoreEvent.OnLeaveField
                    || ev.Kind == CoreEvent.OnBanish || ev.Kind == CoreEvent.OnDiscard
                    // 192 号文档 1-A：吟唱归零也是「以替代形态离场」。
                    // StepBoardCountdown 先 EmitOrEnqueue(OnCountdownExpire)，
                    // 紧接着同步 DestroyEntity → RestoreOriginalDef 把 Def 还原成本体；
                    // 等 VM 出队处理时若不认这个事件，
                    // 带「吟唱归零时」能力的结晶护符就会去读随从本体而失效。
                    || ev.Kind == CoreEvent.OnCountdownExpire);

            var activeDef = useLastFieldDef ? e.LastFieldDef : e.Def;
            if (activeDef != null)
            {
                foreach (var ab in activeDef.Abilities)
                {
                    if (lastWordsRemoved && ab?.Trigger != null
                        && ab.Trigger.Event == CoreEvent.OnDestroy) continue;
                    if (_world is Battle.BattleState && Battle.BattleState.IsLegacyBanishOnLeave(ab)) continue;
                    AddCandidate(byEntity, e, ab);
                }
            }

            // 运行时授予的能力（GrantAbility）不写在 CardDef 里，必须单独扫
            foreach (var (ge, gab) in _world.GrantedAbilities)
            {
                if (ge == null || ge.EntityId != e.EntityId) continue;
                AddCandidate(byEntity, ge, gab, granted: true);
            }
            AddAuraCandidates(e);

            // 注意：**不要**在这里清空 LastFieldDef。
            // DestroyEntity 会先后发 OnLeaveField 与 OnDestroy 两条事件，
            // 若在第一条处理完就清掉，第二条的谢幕曲就扫不到结晶形态了
            // （实测 81000004 的「结晶谢幕曲召唤本体」直接哑火）。
            // 清理交给回手路径（CardVm.Nodes.cs 的 LastFieldDef = null）。

            // 挂在资源计数器上的能力（信仰、线索等）。
            // 例："give your faith 'Whenever an allied follower evolves, deal 1 damage'"。
            // 它们不属于任何卡，之前没有扫描，所以挂上的被动永远不触发。
            //
            // 按计数器名匹配，不再硬编码 faith：挂在线索（clues）等其它计数器上的
            // 能力原本永远收不到触发。持有者可能是信仰实体（IsFaith，归属 FaithOwner）
            // 或普通计数器实体（如线索护符，归属 PlayerId）。
            int holderPid = e.IsFaith ? e.FaithOwner : e.PlayerId;
            if (holderPid >= 0)
            {
                foreach (var (pid, ctr, cab) in _world.GrantedCounterAbilities)
                {
                    if (pid != holderPid) continue;
                    // 信仰实体按定义持有 faith（哪怕还没写过值，Counters 里可能还没有它）；
                    // 其它计数器实体（线索护符等）按自身 Counters 匹配。
                    bool holds = e.IsFaith ? ctr.Name == "faith"
                                             : e.Counters.ContainsKey(ctr);
                    if (!holds) continue;
                    AddCandidate(byEntity, e, cab);
                }
            }
        }

        // 玩家级计数器规则的承载者：**双方主战者**（179 号文档 C6 环节 2）。
        //
        // 上面的候选池只扫纹章区 / 战场 / 手牌的实体，而主战者计数器
        // （sword_intent 剑意等）住在 PlayerState.Counters 里，不属于任何随从。
        // 玩家空场时这些规则一次都不会触发；挂到随从身上又会在它死掉后消失。
        // 主战者从 BattleStart 到终局一直在场、有明确 PlayerId、不会被沉默 ——
        // 所以规则能力挂在 Leader 实体上，这里补一次扫描。
        foreach (int pidL in new[] { curP, othP })
        {
            if (pidL < 0) continue;
            var leader = _world.EnumerateZone(ZoneRef.Leader, pidL).FirstOrDefault();
            if (leader == null) continue;
            foreach (var (holder, ability) in _world.GrantedAbilities)
                if (holder == leader) AddCandidate(byEntity, leader, ability, granted: true);
            AddAuraCandidates(leader);
            foreach (var (gPid, ctr, cab) in _world.GrantedCounterAbilities)
            {
                if (gPid != pidL) continue;
                // 信仰若已有纹章区里的 Faith 实体承载，跳过以免重复触发
                if (ctr.Name == "faith"
                    && _world.EnumerateZone(ZoneRef.CrestArea, pidL).Any(x => x.IsFaith))
                    continue;
                // 该计数器若已由场上的实体承载（线索护符 / 土之印），同样跳过
                if (_world.EnumerateZone(ZoneRef.Board, pidL).Any(x => x != null && x.Counters.ContainsKey(ctr)))
                    continue;
                AddCandidate(byEntity, leader, cab);
            }
        }

        return byEntity;

        void AddAuraCandidates(RuntimeEntity target)
        {
            if (_world is not Battle.BattleState battle) return;
            foreach (var (source, ability) in battle.AuraGrantedAbilities(target, ev.Kind))
                AddCandidate(byEntity, target, ability, auraSource: source);
        }
    }

    private static VmScope TriggerScope(VmEvent ev, RuntimeEntity owner, AbilityDef ability, AuraGrantSource? auraSource)
    {
        var scope = new VmScope
        {
            Owner = ZoneScope.Self, Controller = owner.PlayerId, Source = EntityRef.From(owner),
            Trigger = ev.Subject, Event = ev, SourceAbility = ability, SourceAura = auraSource,
        };
        if (ev.Object is { } target) scope.BindRefs(TargetSpec.SlotOpposing, new[] { target });
        if (ev.RelatedCards != null) scope.BindRefs("$event_cards", ev.RelatedCards);
        return scope;
    }

    private static void AddCandidate(
        Dictionary<int, List<(RuntimeEntity e, Ast.AbilityDef ab, bool granted, AuraGrantSource? auraSource)>> map,
        RuntimeEntity e, Ast.AbilityDef ab, bool granted = false, AuraGrantSource? auraSource = null)
    {
        if (ab == null || ab.IsImmediatePoolCounterRule || e.IsAbilityLost(ab, auraSource)) return;
        if (!map.TryGetValue(e.EntityId, out var list))
        {
            list = new List<(RuntimeEntity, Ast.AbilityDef, bool, AuraGrantSource?)>();
            map[e.EntityId] = list;
        }
        list.Add((e, ab, granted, auraSource));
    }

    /// <summary>
    /// 事件主体此刻被视同「在场」的依据。
    ///
    /// 打出法术时它还在手牌区（结算完才进墓地），
    /// 而它自己印的 Fanfare: 编译成 ActiveZone=Board。
    /// 只按区域判定的话，这一条 OnPlay 会被直接丢掉 —— 法术一次效果都不跑。
    ///
    /// 豁免只对事件主体自身生效，且只对「它被打出」这一条 OnPlay：
    /// 手牌 / 牌组里**其它**卡的监听语义一字不改。
    /// </summary>
    /// <summary>
    /// 「离场不发」铁律：轮到这条能力结算时，源实体是否还留在它的监听区域。
    /// 谢幕曲 / 离场时 / 放逐 / 弃牌 这四类必然以「已离场」为前提，直接放行。
    /// </summary>
    private static bool IsStillInValidZone(Ast.TriggerSpec trig, VmScope scope, RuntimeEntity owner)
    {
        if (trig == null || owner == null) return false;
        var ev = scope?.Event;

        // 流水号校验：实体若在等待期间换过区又回来，旧生命周期的能力必须作废。
        // 离场/谢幕曲四类本来就以「已换区」为前提，跳过这条。
        if (scope?.Source != null && scope.Source.Value.EntrySerial != owner.EntrySerial
            && trig.Event is not (CoreEvent.OnDestroy or CoreEvent.OnLeaveField
                               or CoreEvent.OnBanish or CoreEvent.OnDiscard
                               or CoreEvent.OnCountdownExpire))
            return false;

        if (trig.Event is CoreEvent.OnDestroy or CoreEvent.OnLeaveField
            or CoreEvent.OnBanish or CoreEvent.OnDiscard
            or CoreEvent.OnCountdownExpire)
            return true;
        if (ev != null && ActsAsOnField(ev, owner)) return true;
        // 【魔力增幅】只对手牌中的卡生效（ActiveZone 默认可能写成 Board），
        // 已打出到战场上的随从/护符绝不能响应自身 on_spellboost。
        if (trig.Event == CoreEvent.OnSpellboost && trig.SubjectFilter == null)
            return owner.Zone == ZoneRef.Hand;
        if (trig.Event == CoreEvent.OnFusedMaterial && owner.Zone == ZoneRef.FuseMaterial) return true;
        // 与 MatchesTrigger 的判据保持一致：信仰 / 纹章住在纹章区，
        // 它们的 ActiveZone 默认写 Board，但必须按 CrestArea 判。
        var need = trig.ActiveZone switch
        {
            Core.ActiveZoneScope.Hand => ZoneRef.Hand,
            Core.ActiveZoneScope.Deck => ZoneRef.Deck,
            Core.ActiveZoneScope.ExArea => ZoneRef.ExArea,
            // 主战者承载玩家级计数器规则（179 号文档 C6），必须与 MatchesTrigger 同口径。
            _ => owner.Zone is ZoneRef.CrestArea or ZoneRef.Leader
                     ? owner.Zone : ZoneRef.Board,
        };
        return owner.Zone == need;
    }

    private static bool ActsAsOnField(VmEvent ev, RuntimeEntity owner)
    {
        if (ev.Subject == null) return false;
        if (ev.Subject.Value.EntityId != owner.EntityId) return false;
        if (ev.Subject.Value.EntrySerial != owner.EntrySerial) return false;
        // OnPlay：法术/随从打出时它还不在场上（结算完才进墓地）。
        // OnFuse：融合时主体卡在**手牌**里，而「When you Fuse to this card」
        // 编译出的 ActiveZone 默认是 Board —— 不放行的话手牌融合永不触发。
        return ev.Kind == CoreEvent.OnPlay || ev.Kind == CoreEvent.OnFuse;
    }

    /// <summary>判断一次事件是否满足某个触发器的过滤条件。</summary>
    /// <summary>
    /// 判断一次事件是否满足某个触发器。
    ///
    /// 四个过滤维度都必须生效：
    ///   ActiveZone          —— 只有卡在监听区域时才响应（手牌里的卡不该响应场面事件）
    ///   DuringTurn          —— 只在指定回合归属时生效
    ///   SubjectFilter       —— 事件主体过滤
    ///   SecondaryFilter     —— 事件副体过滤（Follower Strike 要求攻击目标是随从）
    ///   MaxTriggersPerTurn  —— 每回合触发上限
    /// </summary>
    /// <summary>
    /// 触发计数的键：同一实体上的**不同能力各自计数**。
    ///
    /// 只用 EntityId 会让两条限次能力互相抢额度 ——
    /// 「每回合限一次」的两条不同能力，发一条就把另一条也堵死。
    /// </summary>
    private static int TriggerKey(RuntimeEntity owner, AbilityDef ab, TriggerSpec trig)
    {
        int baseId = owner?.EntityId ?? 0;
        int abHash = ab?.GetHashCode() ?? (trig?.GetHashCode() ?? 0);
        unchecked { return baseId * 397 ^ abHash; }
    }

    /// <summary>能力确认发动后累加触发次数。</summary>
    private void ConsumeTriggerQuota(RuntimeEntity owner, AbilityDef ab)
    {
        if (ab?.Trigger == null || ab.Trigger.MaxTriggersPerTurn <= 0) return;
        int key = TriggerKey(owner, ab, ab.Trigger);
        _triggerCounts[key] = _triggerCounts.GetValueOrDefault(key) + 1;
    }

    private bool MatchesTrigger(TriggerSpec trig, VmEvent ev, RuntimeEntity owner, AbilityDef ability = null)
    {
        // 1. 区域：卡必须位于它声明的监听区域
        // 魔力增幅：按影之诗规则，魔力增幅只对手牌中的卡生效；
        // 旧编译产物（pack.json）把 on_spellboost 的 ActiveZone 设成默认 Board，
        // 若按 Board 放行会让已上场的随从/护符继续吃增幅，此处强制限定为 Hand。
        var need = trig.Event == CoreEvent.OnSpellboost && trig.SubjectFilter == null
            ? ZoneRef.Hand
            : trig.ActiveZone switch
            {
                ActiveZoneScope.Hand => ZoneRef.Hand,
                ActiveZoneScope.Deck => ZoneRef.Deck,
                ActiveZoneScope.ExArea => ZoneRef.ExArea,
                // 信仰与纹章住在纹章区，不在战场。
                // 若按默认 Board 判定，挂在信仰上的被动永远不会触发。
                // 主战者承载玩家级计数器规则，同样要放行 Leader（179 号文档 C6）。
                _ => owner.Zone is ZoneRef.CrestArea or ZoneRef.Leader
                         ? owner.Zone : ZoneRef.Board,
            };
        // 豁免一：本卡自己的入场曲 —— 法术正在结算，它还没进墓地，此刻必须被当作在场。
        // 豁免二：本卡自己的谢幕曲 —— 破坏是「先移区、再发事件」，
        //   等 OnDestroy / OnLeaveField 送达时卡已经在墓地，按 Board 判定必然落空。
        //
        // 豁免二的两个限定缺一不可：
        //   · 只对 OnDestroy / OnLeaveField 这两类离场语义生效 —— 墓地里的卡
        //     仍然收不到 Fanfare / Strike / Evolve，非谢幕曲能力不会跟着复活；
        //   · 只对「事件主体就是这张卡」生效，且用 EntrySerial 锁定身份 ——
        //     EntityId 永不复用，EntrySerial 在移区时 +1，两者同时相等才说明
        //     这具尸体正是本次事件的主体，而不是另一张同名卡。
        // 「离场时」与「谢幕曲」都发生在实体**已经离开战场之后**：
        //   · OnDestroy    → 事件在移入墓地后发出
        //   · OnLeaveField → 事件在移出后发出（Banish 的落点是放逐区）
        // 只认墓地的豁免会让被放逐的卡完全收不到自己的离场时能力 ——
        // 实测「When this card leaves the field, deal 3 damage」在 Banish 路径下打 0 点。
        // 到期的纹章停在 ZoneRef.None（既不在场也不进任何区域），
        // 但它同样要能收到自己的「离场时 / 谢幕曲」。
        bool graveSelf = need == ZoneRef.Board
                         && (owner.Zone == ZoneRef.Cemetery
                             || owner.Zone == ZoneRef.Banished
                             || (owner.Zone == ZoneRef.None && owner.Def?.Kind == CardKind.Crest))
                         // 「当这张卡被弃掉 / 被放逐时」的触发点是**离场之后**，
                         // 事件到达时这张卡已经在墓地 / 放逐区，光看 Zone 会被挡下。
                         // 只放行 OnDestroy / OnLeaveField 会让这两类卡 100% 永不触发。
                         && (ev.Kind == CoreEvent.OnDestroy
                             || ev.Kind == CoreEvent.OnLeaveField
                             || ev.Kind == CoreEvent.OnBanish
                             || ev.Kind == CoreEvent.OnDiscard
                             || ev.Kind == CoreEvent.OnCountdownExpire)
                         && ev.Subject != null
                         && ev.Subject.Value.EntityId == owner.EntityId
                         && ev.Subject.Value.EntrySerial == owner.EntrySerial;
        bool fusedMaterialSelf = ev.Kind == CoreEvent.OnFusedMaterial && owner.Zone == ZoneRef.FuseMaterial
            && ev.Subject is { } material && material.EntityId == owner.EntityId && material.EntrySerial == owner.EntrySerial;
        if (owner.Zone != need && !graveSelf && !fusedMaterialSelf
            && !(need == ZoneRef.Board && ActsAsOnField(ev, owner)))
        {
            if (ev.Kind == CoreEvent.OnDestroy && (_world is not Battle.BattleState battle || battle.CaptureBattleLogs))
                Console.WriteLine("[DEBUG MATCH] rejected zone: need=" + need + " owner.Zone=" + owner.Zone + " graveSelf=" + graveSelf);
            return false;
        }

        // 禁止瞬念召唤（suppress_invoke，如《闪耀天使》）：
        // 主战者持有 suppress_invoke 时，牌库内含 invoke_self 的瞬念召唤能力一律无法发动。
        if (owner.Zone == ZoneRef.Deck && ability != null && ContainsInvokeSelf(ability.Body)
            && IsInvokeSuppressed(owner.PlayerId))
            return false;

        // 2. 回合归属
        if (trig.DuringTurn != TurnOwnerScope.Any)
        {
            bool isMyTurn = _currentTurnOwner == owner.PlayerId;
            if (trig.DuringTurn == TurnOwnerScope.Self && !isMyTurn) return false;
            if (trig.DuringTurn == TurnOwnerScope.Opponent && isMyTurn) return false;
        }

        // 3. 主体过滤：null 表示「本卡自己」
        // 没有主体的全局事件（TurnStart / TurnEnd）视为「本卡」，
        // 否则「At the start of your turn, ...」这类能力永远收不到。
        if (trig.SubjectFilter == null)
        {
            // 「你（玩家）做了某件事」类事件：OnSelectMode / OnEarthRite /
            // OnSpellboost 等，事件主体是玩家而不是某张卡。
            //
            // 必须先按 PlayerId 过一遍归属，否则**对手**选模式也会给我方
            // Sham-Nacha 的信仰 +1；对手发动土之秘术也会触发我方监听。
            bool explicitOpponentTurn = trig.DuringTurn == TurnOwnerScope.Opponent
                && ev.Kind is CoreEvent.TurnStart or CoreEvent.TurnEnd;
            if (!explicitOpponentTurn && ev.PlayerId >= 0 && ev.PlayerId != owner.PlayerId) return false;

            // TurnStart / TurnEnd / BattleStart 的 Subject 恒为 null，
            // 早已通过上面的 `ev.Subject != null` 短路放行，**不能**列进这里 ——
            // 列进来等于给它们开一条「不校验主体」的后门，
            // 而 TurnStart 必须只让「事件主体就是自己」的能力触发，
            // 否则所有同名卡的未激活进度会被共享（实测 seq-7 的 mask 串成一串）。
            // 「你做了某件事」类事件：主体是**玩家**，不是某张卡。
            //
            // OnFuse 属此类：「Whenever you Fuse,」没有宾语，说的是「你每次融合」，
            // 而事件的 Subject 是融合主体卡 —— 拿它跟监听者比必然不等，
            // 于是 Ancient Cannon 这类「你融合我就打 2」永远不会触发。
            // 注意带宾语的写法（"Whenever you Fuse a Loot card"）有 SubjectFilter，
            // 走的是上面的 else 分支，不受这里影响。
            if ((ev.Kind == CoreEvent.OnSpellboost || !IsPlayerLevelEvent(ev.Kind))
                && ev.Subject != null && ev.Subject.Value.EntityId != owner.EntityId) return false;
        }
        else
        {
            var subject = ev.Subject;
            if (trig.SubjectFilter is { SourceKind: TargetSourceKind.Zone, Zone: ZoneRef.Leader }
                && (IsPlayerLevelEvent(ev.Kind) || ev.Kind == CoreEvent.OnPlay || ev.Kind == CoreEvent.OnDraw))
            {
                // 场上随从/护符的「每当我方打出卡牌时」(on_play on(self:leader)) 不应由自身入场的那次 OnPlay 触发。
                if (ev.Kind == CoreEvent.OnPlay && ev.Subject != null && ev.Subject.Value.EntityId == owner.EntityId)
                    return false;
                int evPid = ev.PlayerId >= 0 ? ev.PlayerId : (ev.Subject?.Snapshot?.PlayerId ?? -1);
                if (evPid >= 0)
                {
                    var leader = _world.EnumerateZone(ZoneRef.Leader, evPid).FirstOrDefault();
                    subject = leader == null ? null : EntityRef.From(leader);
                }
            }
            if (subject == null || !SubjectMatches(trig.SubjectFilter, subject.Value, owner,
                includeFuseMaterial: ev.Kind == CoreEvent.OnFuse)) return false;
        }

        // 4. 副体过滤：Follower Strike 要求「攻击目标是随从」
        //
        // 副目标过滤与主目标过滤完全同构，必须直接复用 SubjectMatches：
        // 早先在这里新建了一个只带 Controller 的空作用域去 ResolveRef，
        // 而 SecondaryFilter 里的 HasKindExpr(Follower, Of=$self) 需要
        // scope.Source 才能解析 $self —— Source 为 null 时解析成空集，
        // pool 永远为空列表，于是**所有带 SecondaryFilter 的能力
        // （Follower Strike 等）100% 触发失败**（179 号文档 P0-2）。
        // 复用 SubjectMatches 还能天然支持副目标在事件瞬间已离场的快照判定。
        if (trig.SecondaryFilter != null)
        {
            if (ev.Object == null) return false;
            if (!SubjectMatches(trig.SecondaryFilter, ev.Object.Value, owner)) return false;
        }

        // 5. 每回合触发上限：**只判断、不扣次数**。
        //
        // 这里不能累加：条件判定失败或代价付不起时能力根本没发动，
        // 先扣次数等于白白消耗一次额度。真正的累加在调用方
        // 确认条件与代价都通过之后做（ConsumeTriggerQuota）。
        if (trig.MaxTriggersPerTurn > 0)
        {
            // 必须与 ConsumeTriggerQuota 用同一个 ability 计键，
            // 否则「判额度」与「扣额度」落在两个不同的桶里，永远对不上。
            int used = _triggerCounts.GetValueOrDefault(TriggerKey(owner, ability, trig));
            if (used >= trig.MaxTriggersPerTurn) return false;
        }

        return true;
    }

    /// <summary>
    /// 把主体过滤表达式套到事件主体上求值。
    ///
    /// 判据的顺序很要紧：**通用「一张牌」过滤器先按归属判，其余一律按区域解析**。
    ///
    /// 为什么需要第一条：编译器为 "a card" 兜底出来的是一个
    /// 「Self 场上任取一个」的选择器 —— 区域是 Board、无条件、不具名。
    /// 而这类句子的主体在事件发生的那一刻根本不在场上：
    ///   · "Whenever you play a card" —— 法术打出时它还在手牌区结算
    ///   · "Whenever you draw a card" —— 抽到的牌在牌库/手牌之间移动
    /// 按区域解析必然找不到它，于是手牌监听卡对法术永远失明（实测 15 / 20）。
    ///
    /// 这条豁免**只对「不具名、无附加条件」的过滤器生效**，而且仍然要求
    /// 归属对得上（Self / Opponent / Any）。具名卡（CardId / CardName）、
    /// 带条件（is Follower / 费用 / 攻击力）、限定历史池或排序的过滤器
    /// 一律走原来的区域解析 —— 那才是它们真正的语义。
    /// 它也不是 ActsAsOnField 的放宽：那条只对「事件主体自身 · OnPlay」生效，
    /// 这里是「别的卡在监听」时的主体解析，两者的作用面互不重叠。
    /// </summary>
    private static bool IsPlayerLevelEvent(CoreEvent kind) => kind is CoreEvent.OnSelectMode or CoreEvent.OnEarthRite
        or CoreEvent.OnBurialRite or CoreEvent.OnNecromancy or CoreEvent.OnBoardMerge or CoreEvent.OnSpellboost
        or CoreEvent.OnFuse or CoreEvent.OnAccelerate or CoreEvent.OnCrystallize or CoreEvent.OnEnhance or CoreEvent.OnDeckToHand
        or CoreEvent.OnAddToDeck or CoreEvent.OnResonance or CoreEvent.OnSpendPp or CoreEvent.OnSpendEp
        or CoreEvent.OnDiscardAbility or CoreEvent.OnHealGroup;

    private static bool IsInvokeSelfTarget(TargetSpec t)
        => t != null && t.SourceKind == TargetSourceKind.Slot && t.Slot == TargetSpec.SlotSelf;

    private static bool ContainsInvokeSelf(IReadOnlyList<EffectNode> body)
    {
        if (body == null) return false;
        foreach (var node in body)
        {
            switch (node)
            {
                case MoveZoneNode mv when mv.ToZone == ZoneRef.Board && IsInvokeSelfTarget(mv.Target):
                    return true;
                case ConditionalNode c:
                    if (ContainsInvokeSelf(c.Then) || ContainsInvokeSelf(c.Else)) return true;
                    break;
                case LoopNode l:
                    if (ContainsInvokeSelf(l.Body)) return true;
                    break;
                case BranchModeNode b when b.Options != null:
                    foreach (var opt in b.Options)
                        if (ContainsInvokeSelf(opt)) return true;
                    break;
            }
        }
        return false;
    }

    private bool IsInvokeSuppressed(int playerId)
    {
        var leader = _world.EnumerateZone(ZoneRef.Leader, playerId).FirstOrDefault();
        return leader != null && _world.HasEffectiveKeyword(leader, _world.Schema.Keyword("suppress_invoke"));
    }

    private bool SubjectMatches(TargetSpec filter, EntityRef subject, RuntimeEntity owner, bool includeFuseMaterial = false)
    {
        if (IsGenericCardFilter(filter) && SubjectBelongsTo(filter.Owner, owner.PlayerId, subject))
            return true;

        // 判定作用域必须带上 Source / Trigger 两枚锚点。
        //
        // 编译器为「本卡自己」写出的主体过滤器是一个 **槽位** 目标
        // （SourceKind=Slot, Slot=$self），「事件主体」同理是 $trigger。
        // 槽位解析读的是 Registers，而 VmEval.ResolveRef 对 $self / $trigger
        // 的兜底回退分别指向 scope.Source / scope.Trigger。
        //
        // 此前这里只塞了 Controller，两个锚点都是 null，于是
        //   "Whenever this follower takes damage, give this follower +1/+0"
        // 这类「本卡自身」监听器的 SubjectFilter 恒解析为空池 —— 条件永远不成立，
        // 能力一次都不会触发（实测：伤害 2 点后 attack 仍是 2，能力静默空转）。
        // 这不是把 $trigger 泛化到所有场景：谁的锚点对应哪个槽位由 ResolveRef
        // 已有的分支决定，$self 仍然只指向本卡。
        var scope0 = new VmScope
        {
            Owner = ZoneScope.Self,
            Controller = owner.PlayerId,
            Source = EntityRef.From(owner),
            Trigger = subject,
        };
        // 槽位型过滤器（$self / $trigger）仍按槽位解析。
        if (filter.SourceKind == TargetSourceKind.Slot)
        {
            var pool0 = _eval.ResolveRef(filter, scope0);
            return pool0.Any(r => r.EntityId == subject.EntityId);
        }

    // 非槽位过滤器不能拿去「把 subject 扔进区域里捞」——事件主体此刻往往
    // 根本不在 filter 声明的区域里：
    //   打出一张 Loot 法术时它在 Hand；被融合的 Loot 在 FuseMaterial；
    //   被破坏的随从在 Cemetery；被放逐的在 Banished；被弃的在 Cemetery。
    // 去 Board 捞必然空池，于是「Whenever you play or Fuse a Loot card」
    // 「Whenever an allied amulet is destroyed」这类触发器在实战中全部哑火。
    // 正确做法：直接检验 subject 这个**候选**是否满足 filter 的归属/卡号/Where。
    bool MatchOne(EntityRef cand)
    {
        // filter 是**判定**（这张卡符不符合），不是「从池子里挑几张」。
        // 编译器给触发器主语留下的 Mode 可能是 Choose（沿用了动作语义），
        // 但主体判定里 Choose 毫无意义 —— 候选只有一个，谈不上挑。
        if (!SubjectBelongsTo(filter.Owner, owner.PlayerId, cand)) return false;
        if (filter.Zone == ZoneRef.Leader && cand.Snapshot?.Zone != ZoneRef.Leader) return false;
        if (filter.CardId > 0 && (cand.Snapshot?.CardId ?? 0) != filter.CardId) return false;
        if (!string.IsNullOrEmpty(filter.CardName)
            && !string.Equals(cand.Snapshot?.Name, filter.CardName, StringComparison.OrdinalIgnoreCase)
            && !string.Equals(cand.Snapshot?.Def?.NameChs, filter.CardName, StringComparison.OrdinalIgnoreCase))
            return false;
        if (filter.Where == null || (filter.Where is Ast.ConstBoolExpr cb && cb.Value)) return true;
        var sub = scope0.Derive();
        sub.BindRefs(TargetSpec.SlotItem, new[] { cand });
        // 触发器主语里的 `other` 排除的是**监听者自己**（$self），不是事件主体（$trigger）。
        // 沿用 scope0.Trigger（= subject）会让「其他随从」把正在进场的那个自己排除掉，
        // 于是「每当其他友方随从进场/被破坏」全卡池 8 张 100% 哑火（174 号文档 三.1）。
        sub.Trigger = null;
        // 护符/纹章监听随从事件时，Where 里的 HasKindExpr(Follower) 默认读 $self
        // ——也就是护符自己，恒假。必须归一化成 $item 指向被检验的候选
        // （179 号文档 P0-1：此前全游戏护符与纹章的随从监听 100% 哑火）。
        return _eval.EvalBool(NormalizeWhereForItem(filter.Where), sub);
    }

    if (MatchOne(subject)) return true;
    if (!includeFuseMaterial) return false;

    // 融合事件的 Subject 是融合**主体**，材料停在 FuseMaterial 区。
    // 「Whenever you play or Fuse a Loot card」要检验的是被喂进去的那张。
    foreach (var m in _world.EnumerateZone(ZoneRef.FuseMaterial, owner.PlayerId))
    {
        if (m != null && m.FusedIntoId == subject.EntityId && MatchOne(EntityRef.From(m)))
            return true;
    }
    return false;
    }

    /// <summary>
    /// 「一张牌」的兜底选择器：场上、不具名、不筛条件、不排序、不查历史。
    ///
    /// 区域必须是 Board —— 编译器给 "a card" 兜底的就是 Board，
    /// 而 "your leader"（Leader）、"your hand"（Hand）这类选择器**不能**
    /// 被当成泛化主体，否则「主战者受到伤害」会被一张随从的伤害满足。
    /// </summary>
    private static bool IsGenericCardFilter(TargetSpec t)
    {
        if (t == null) return false;
        if (t.SourceKind != TargetSourceKind.Zone) return false;
        if (t.Zone != ZoneRef.Board) return false;
        if (t.CardId != 0 || !string.IsNullOrEmpty(t.CardName)) return false;
        if (t.Slot is { Length: > 0 }) return false;
        if (t.History != HistoryScope.None) return false;
        if (t.DistinctByName) return false;
        if (t.Sort != SortKey.None || t.SortDescending || t.TopN != 0) return false;
        if (t.Where != null && !(t.Where is ConstBoolExpr cb && cb.Value)) return false;
        return true;
    }

    /// <summary>事件主体是不是过滤表达式要求的归属方发出的。</summary>
    private static bool SubjectBelongsTo(ZoneScope wanted, int watcherPlayer, EntityRef subject)
    {
        int ownerId = subject.Snapshot?.PlayerId ?? -1;
        if (ownerId is < 0 or > 1) return false;
        return wanted switch
        {
            ZoneScope.Self => ownerId == watcherPlayer,
            ZoneScope.Opponent => ownerId == 1 - watcherPlayer,
            ZoneScope.Any => true,
            _ => false,
        };
    }


    /// <summary>用快照判断已离场实体是否满足过滤（谢幕曲读 LKI 时用）。</summary>

    private readonly Dictionary<int, int> _triggerCounts = new();

    /// <summary>当前回合归属的玩家编号，由 Battle 层每回合设置。</summary>
    public int CurrentTurnOwner
    {
        get => _currentTurnOwner;
        set => _currentTurnOwner = value;
    }

    private int _currentTurnOwner;

    public VmEval Eval => _eval;
}
````

## `game/src/KernelV3/Vm/CardVm.Nodes.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.KernelV3.Vm;

// ============================================================================
// 原子节点执行器
//
// 每个节点的执行分两种结局：
//   · 立即完成 → 返回 false，主循环推进 Ip
//   · 需要玩家选 → 返回 true，主循环挂起；玩家选完后 Ip 不动，节点重跑
//
// 「重跑」之所以安全，是因为 Choose 型节点在挂起前不产生任何副作用 ——
// 它只是解析出候选列表然后返回 true。
// ============================================================================

public sealed partial class CardVm
{
    /// <summary>
    /// 登记「本实体受到了来自 scope.Source 这条能力的某次影响」。
    ///
    /// 只写进 EffectHistory 供左上角弹窗溯源，不参与任何规则判定。
    /// 同一来源卡的同一段能力对同一目标重复命中时只保留最早一条，
    /// 避免「每回合 +2/+2」把列表刷成几百条。
    /// </summary>
    private void RecordEffect(RuntimeEntity target, VmScope scope, string tag)
    {
        if (target == null || scope?.Source == null) return;

        var srcSnap = scope.Source.Value.Snapshot;
        var srcDef = srcSnap?.Def ?? (_world as Battle.BattleState)?.CardDefOf(srcSnap?.CardId ?? 0);
        if (srcDef == null) return;

        foreach (var old in target.EffectHistory)
            if (ReferenceEquals(old.SourceCard, srcDef)
                && ReferenceEquals(old.SourceAbility, scope.SourceAbility))
                return;

        target.EffectHistory.Add(new AppliedEffectRecord
        {
            SourceCard = srcDef,
            SourceAbility = scope.SourceAbility,
            Tag = tag ?? "",
        });
    }

    /// <summary>执行一个原子节点。返回 true 表示已挂起等输入。</summary>
    private bool ExecNode(EffectNode node, VmFrame frame)
    {
        var scope = frame.Scope;

        switch (node)
        {
            case RevealCardNode n: return DoReveal(n, scope);
            case DamageModifierNode n: return DoDamageModifier(n, frame);
            case SelectTargetNode n: return DoSelect(n, frame);
            case DealDamageNode n: return DoDamage(n, frame);
            case RestoreLifeNode n: return DoRestore(n, frame);
            case AdjustLifeNode n: return DoAdjustLife(n, frame);
            case ResetAttackNode n:
            {
                bool r = DoResetAttack(n, frame);
                if (!r)
                    _world.EmitEvent(new VmEvent
                    {
                        Kind = CoreEvent.OnCounterChange, Subject = scope.Source,
                        CounterName = "reset_attack", Amount = 1, PlayerId = scope.Controller,
                    });
                return r;
            }
            case ModifyStatsNode n: return DoModifyStats(n, frame);
            case ModifyCostNode n:
            {
                bool r = DoModifyCost(n, frame);
                if (!r)
                    _world.EmitEvent(new VmEvent
                    {
                        Kind = CoreEvent.OnCounterChange, Subject = scope.Source,
                        CounterName = "cost_mod", Amount = n.Op == CostModOp.Add ? _eval.EvalNum(n.Value, scope) : -1,
                        PlayerId = scope.Controller,
                    });
                return r;
            }
            case ModifyKeywordNode n: return DoModifyKeyword(n, frame);
            case ModifyCounterNode n: return DoModifyCounter(n, frame);
            case MoveZoneNode n: return DoMoveZone(n, frame);
            case SpawnCardNode n: return DoSpawn(n, scope);
            case ReplaceDeckNode n:
            {
                bool r = DoReplaceDeck(n, scope);
                _world.EmitEvent(new VmEvent
                {
                    Kind = CoreEvent.OnCounterChange, Subject = scope.Source,
                    CounterName = "replace_deck", Amount = 1, PlayerId = scope.Controller,
                });
                return r;
            }
            case EvolveNode n: return DoEvolve(n, frame);
            case TransformNode n: return DoTransform(n, frame);
            case MarkVictoryCardNode n: return DoMarkVictoryCard(n, scope);
            case GrantExtraTurnNode n:
            {
                int tp = scope.ResolvePlayer(n.Owner);
                int cnt = _eval.EvalNum(n.Count, scope);
                _world.GrantExtraTurns(tp, cnt);
                if (cnt > 0)
                    _world.EmitEvent(new VmEvent
                    {
                        Kind = CoreEvent.OnCounterChange,
                        Subject = scope.Source,
                        CounterName = "extra_turn",
                        Amount = cnt,
                        PlayerId = tp,
                    });
                return false;
            }
            case WinMatchNode n:
            {
                int wp = scope.ResolvePlayer(n.Owner);
                _world.EmitEvent(new VmEvent
                {
                    Kind = CoreEvent.OnCounterChange, Subject = scope.Source,
                    CounterName = "special_win", Amount = 1, PlayerId = wp,
                });
                _world.WinMatch(wp);
                return false;
            }
            case MergeBoardNode n: return DoMergeBoard(n, frame);
            case BurialRiteNode n: return DoBurialRite(n, frame);
            case MountPilotNode n: return DoMountPilot(n, frame);
            case ChangeAffiliationNode n: return DoChangeAffiliation(n, frame);
            case LoseThisAbilityNode: return DoLoseThisAbility(scope);
            case CopyTriggeredAbilitiesNode n: return DoCopyTriggeredAbilities(n, frame);
            case DuplicateHandAdditionsNode _: return false;
            case ConditionalNode n: return DoConditional(n, scope);
            case LoopNode n: return DoLoop(n, frame);
            case BranchModeNode n: return DoBranch(n, frame);
            case GrantAbilityNode n: return DoGrant(n, frame);
            case GrantCounterAbilityNode n: return DoGrantCounter(n, scope);
            case InvokeAbilityNode n: return DoInvoke(n, scope, frame);
            case MacroNode n: return DoMacro(n, scope);
            default:
                throw new VmFaultException("未知的动作节点: " + node.GetType().Name);
        }
    }

    /// <summary>
    /// 解析目标，若 Mode == Choose 则挂起等玩家选。
    /// 返回 null 表示已挂起（调用方必须直接 return true，不要执行后续动作）。
    /// </summary>
    private List<RuntimeEntity> ResolveOrBlock(TargetSpec spec, VmScope scope, string slot, VmFrame frame, int exactCount = 0)
    {
        if (spec == null) return new List<RuntimeEntity>();

        var normalized = NormalizeZoneWhere(spec);
        if (normalized.Mode == SelectMode.Choose)
        {
            // 只有「**本条指令**刚被玩家选完」才复用槽位。
            // 用「槽位非空」判断会串槽：同一能力里第二处 Choose 会拿到第一处的选择。
            bool justResolved = frame != null && frame.ResolvedChoiceIp == frame.Ip;
            if (justResolved)
            {
                if (frame != null) frame.ResolvedChoiceIp = -1;
                var chosenBefore = scope.Read(slot);
                if (chosenBefore.Count > 0)
                {
                    var liveChosen = new List<RuntimeEntity>();
                    foreach (var cr in chosenBefore)
                    {
                        var lv = _world.GetLive(cr.EntityId, cr.EntrySerial);
                        if (lv != null) liveChosen.Add(lv);
                    }
                    if (liveChosen.Count > 0) return liveChosen;
                }
            }
            // 新一轮选择：清掉上一次留下的同槽位结果。
            scope.Clear(slot);

            var pool = FilterEffectChoiceTargets(_eval.Resolve(normalized, scope), scope.ResolvePlayer(ZoneScope.Self));
            if (pool.Count == 0 || exactCount > pool.Count)
            {
                scope.BindSelection(slot, Array.Empty<EntityRef>(), append: false);
                return new List<RuntimeEntity>();
            }

            int min = 1;
            int max = spec.Count != null ? _eval.EvalNum(spec.Count, scope) : 1;
            if (max <= 0) max = 1;
            if (max > pool.Count) max = pool.Count;
            if (min > max) min = max;
            if (exactCount > 0) min = max = exactCount;

            // 只有一个候选且只选一个：直接确定，不必打扰玩家
            // 有预选答案排队时**不能**走「单候选自动绑定」：
            // 预扫描阶段是按当时的局面问的（可能有多个候选），
            // 这里若自动绑定就跳过了 Block，答案永远不会被消费，
            // 后续节点会拿到错位的答案。
            // 让它照常 Block 一次，由 StepUntilBlocked 用预选答案当场消解。
            bool hasPreCommit = scope.PreCommittedChoices != null
                                && scope.PreCommittedChoices.Count > 0;

            if (!scope.PromptForSingleTarget && !hasPreCommit && pool.Count == 1 && max == 1)
            {
                var only = pool[0];
                scope.BindSelection(slot, new[] { EntityRef.From(only) }, append: false);
                return new List<RuntimeEntity> { only };
            }

            Block(new PendingChoice
            {
                Player = scope.Owner,
                Kind = ChoiceKind.SelectTarget,
                Candidates = pool.Select(x => x.EntityId).ToList(),
                MinSelect = min,
                MaxSelect = max,
                Slot = slot,
            });
            return null;   // 已挂起
        }

        return _eval.Resolve(normalized, scope);
    }

    private bool DoMergeBoard(MergeBoardNode node, VmFrame frame)
    {
        var scope = frame.Scope;
        if (frame.ResolvedChoiceIp != frame.Ip) scope.Clear(node.OutSlot);
        if (_world is not Battle.BattleState battle || battle.CardDefOf(node.ResultCardId) == null) return false;
        if (node.UseSelectedMaterials)
        {
            var materials = ResolveOrBlock(node.Partner, scope, TargetSpec.SlotSelected, frame, exactCount: 2);
            if (materials == null) return true;
            var pair = materials.Where(m => m.Zone == ZoneRef.Board && m.PlayerId == scope.Controller).Take(2).ToArray();
            if (pair.Length == 2 && !battle.IsImmuneToEffectFrom(pair[0], scope.Source))
            {
                var merged = battle.MergeBoard(pair[0], pair[1], node.ResultCardId, node.Removal, scope.Source);
                if (merged != null) scope.Bind(node.OutSlot, new[] { merged });
            }
            return false;
        }
        if (scope.Source is not { } sourceRef) return false;
        var source = _world.GetLive(sourceRef.EntityId, sourceRef.EntrySerial);
        if (source?.Zone != ZoneRef.Board) return false;
        var spec = node.Partner?.WithWhere(new NotSameEntityExpr { Of = TargetSpec.Item });
        var partners = ResolveOrBlock(spec, scope, TargetSpec.SlotSelected, frame);
        if (partners == null) return true;
        var partner = partners.FirstOrDefault(p => p.Zone == ZoneRef.Board && p.PlayerId == source.PlayerId);
        var result = battle.MergeBoard(source, partner, node.ResultCardId, node.Removal);
        if (result != null) scope.Bind(node.OutSlot, new[] { result });
        return false;
    }

    private bool DoBurialRite(BurialRiteNode node, VmFrame frame)
    {
        var scope = frame.Scope;
        // 失败同样写入本次结果，覆盖父作用域和实体上残留的旧选择。
        if (frame.ResolvedChoiceIp != frame.Ip) scope.BindRefs(node.OutSlot, Array.Empty<EntityRef>());
        if (_world is not Battle.BattleState battle) return false;
        int count = _eval.EvalNum(node.Count, scope);
        if (!battle.CanBury(scope.Controller, count)) return false;

        var select = TargetSpec.ChooseInZone(ZoneRef.Hand, ZoneScope.Self, count)
            .WithWhere(new HasKindExpr { Kind = CardKind.Follower, Of = TargetSpec.Item });
        const string materialSlot = "burial_material";
        var materials = ResolveOrBlock(select, scope, materialSlot, frame, exactCount: count);
        if (materials == null) return true;
        if (materials.Count == count && battle.BuryFollowers(scope.Controller, materials))
            scope.Bind(node.OutSlot, materials);
        return false;
    }

    private bool DoMountPilot(MountPilotNode node, VmFrame frame)
    {
        var scope = frame.Scope;
        if (_world is not Battle.BattleState battle || scope.Source is not { } sourceRef) return false;
        var vehicle = _world.GetLive(sourceRef.EntityId, sourceRef.EntrySerial);
        if (vehicle?.Zone != ZoneRef.Board || vehicle.IsManeuvering) return false;
        var pilots = ResolveOrBlock(node.Pilot, scope, TargetSpec.SlotSelected, frame);
        if (pilots == null) return true;
        foreach (var pilot in pilots)
            if (battle.MountPilot(vehicle, pilot, node.PreserveState)) break;
        return false;
    }

    private bool DoChangeAffiliation(ChangeAffiliationNode node, VmFrame frame)
    {
        var targets = ResolveOrBlock(node.Target, frame.Scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        foreach (var target in targets)
        {
            if (_world is Battle.BattleState battle && battle.IsImmuneToEffectFrom(target, frame.Scope.Source)) continue;
            bool changeTraits = !node.FromTrait.IsValid || target.Traits.Remove(node.FromTrait);
            if (!changeTraits && !node.Clan.IsValid) continue;
            if (node.Clan.IsValid) target.ClanOverride = node.Clan;
            if (changeTraits)
            {
                if (node.ReplaceTraits) target.Traits.Clear();
                if (node.Trait.IsValid) target.Traits.Add(node.Trait);
            }
            RecordEffect(target, frame.Scope, "改变职业或兵种");
        }
        return false;
    }

    private bool DoLoseThisAbility(VmScope scope)
    {
        if (scope.SourceAbility != null && scope.Source is { } source)
        {
            var owner = _world.GetLive(source.EntityId, source.EntrySerial);
            if (owner != null && owner.LostAbilities.Add(new AbilityInstance(scope.SourceAbility, scope.SourceAura)))
                RecordEffect(owner, scope, "失去此能力");
        }
        return false;
    }

    private bool DoCopyTriggeredAbilities(CopyTriggeredAbilitiesNode node, VmFrame frame)
    {
        var scope = frame.Scope;
        if (scope.Source is not { } sourceRef) return false;
        var recipient = _world.GetLive(sourceRef.EntityId, sourceRef.EntrySerial);
        if (recipient?.Zone != ZoneRef.Board || (node.Steal && node.Event != CoreEvent.OnDestroy)) return false;
        var recipients = ResolveOrBlock(node.Donor, scope, TargetSpec.SlotSelected, frame);
        if (recipients == null) return true;
        foreach (var donor in recipients)
        {
            if (donor == recipient || donor.IsSilenced || donor.Zone != ZoneRef.Board) continue;
            if (node.Steal && _world is Battle.BattleState battle && battle.IsImmuneToEffectFrom(donor, sourceRef)) continue;
            var copied = SelfTriggeredAbilities(donor, node.Event).ToList();
            if (node.Steal && _world is Battle.BattleState state) state.RemoveLastWords(donor);
            foreach (var ability in copied) _world.GrantAbility(recipient, ability);
            if (copied.Count > 0) RecordEffect(recipient, scope, node.Steal ? "夺取谢幕曲" : "复制触发能力");
        }
        return false;
    }

    private IEnumerable<AbilityDef> SelfTriggeredAbilities(RuntimeEntity entity, CoreEvent moment)
    {
        bool Matches(AbilityDef ability) => ability != null && !entity.IsAbilityLost(ability)
            && (moment == CoreEvent.OnDestroy ? ability.IsOwnLastWords
                : ability.Trigger is { SubjectFilter: null } trigger && trigger.Event == moment);
        if (!entity.IsSilenced && !(moment == CoreEvent.OnDestroy && entity.LastWordsRemoved))
            foreach (var ability in entity.Def?.Abilities ?? Array.Empty<AbilityDef>())
                if (Matches(ability)) yield return ability;
        if (entity.IsSilenced) yield break;
        foreach (var (host, ability) in _world.GrantedAbilities)
            if (host == entity && Matches(ability)) yield return ability;
    }

    // ---------- 选择 ----------

    /// <summary>公开一张牌：只标记可见性，不改数值与区域。</summary>
    /// <summary>
    /// 主动能力里的伤害修正：把这条规则包装成一个挂在目标身上的
    /// PassiveAura 授予能力，由 QueryDamageModifiers 统一扫描。
    ///
    /// 这样「入场曲：直到对手回合结束，使 1 个友方随从受到的伤害 -2」
    /// 与「当本卡在场时，我方主战者受到的伤害 -2」走同一条求值路径，
    /// 不需要在伤害管线里为两种来源各写一遍。
    /// </summary>
    private bool DoDamageModifier(DamageModifierNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;   // 已挂起等玩家选

        foreach (var t in targets)
        {
            RecordEffect(t, scope, n.Kind + " " + n.Amount?.Op);
            var auraAb = new AbilityDef
            {
                DamageChargesRemaining = n.Charges,
                Trigger = new TriggerSpec { Event = CoreEvent.PassiveAura },
                Condition = BoolExpr.True,
                Body = new EffectNode[]
                {
                    new DamageModifierNode
                    {
                        Target = TargetSpec.Self,
                        Kind = n.Kind,
                        SourceMask = n.SourceMask,
                        Amount = n.Amount,
                        MaxIncoming = n.MaxIncoming,
                        Charges = n.Charges,
                        IsReduction = n.IsReduction,
                        Duration = n.Duration,
                    },
                },
            };
            // 必须带上施法者：否则「直到敌方回合结束伤害 -2」贴到敌方单位后，
            // UntilEndOfOpponentTurn 会按目标自己的回合算，我方回合结束就被消掉（175 号第二部分 3-1）。
            _world.GrantAbility(t, auraAb, n.Duration, scope.Controller);
        }
        return false;
    }

    private bool DoReveal(RevealCardNode n, VmScope scope)
    {
        foreach (var t in _eval.Resolve(NormalizeZoneWhere(n.Target), scope))
        {
            t.IsRevealed = true;
            // 公开手牌：UI 据此在手牌区播提示光。
            _world.EmitEvent(new VmEvent
            {
                Kind = CoreEvent.OnCardRevealed,
                Subject = EntityRef.From(t),
                PlayerId = t.PlayerId,
            });
        }
        return false;
    }

    /// <summary>
    /// 从卡包 PyAST 读进来的「区域目标」过滤条件，主语必须落在被筛的 $item 上。
    /// 打印器把 &lt;Follower&gt; / other 提权成区域修饰词，解析端用 DefaultSubject
    /// 还原 Where 时以 $self 为默认主语；执行端若照单全收，
    /// 「opponent:board&lt;Follower&gt;」会被解释成「本卡自己是随从」而恒假，
    /// 候选池静默变空。英文编译器在 TargetParser 里写的正是 $item，
    /// 这里在**执行时归一化**，只改本次解析所用的 spec，不写回 AST、不改卡面文本。
    /// </summary>
    internal static Ast.TargetSpec NormalizeZoneWhere(Ast.TargetSpec spec)
    {
        // Zone 与 CardId 都要归一化：`card:#10931110@self:board other history=...`
        // 的 SourceKind 是 CardId，漏掉它整段补丁失效（174 号文档 BUG1 第二重断链）。
        if (spec == null || (spec.SourceKind != Ast.TargetSourceKind.Zone
                          && spec.SourceKind != Ast.TargetSourceKind.CardId)) return spec;
        var w = NormalizeWhereForItem(spec.Where);
        if (ReferenceEquals(w, spec.Where)) return spec;
        return new Ast.TargetSpec
        {
            SourceKind = spec.SourceKind, Owner = spec.Owner, Zone = spec.Zone,
            Slot = spec.Slot, CardId = spec.CardId, CardName = spec.CardName,
            Where = w, Sort = spec.Sort, SortDescending = spec.SortDescending,
            TopN = spec.TopN, DistinctByName = spec.DistinctByName,
            DuplicatesOnly = spec.DuplicatesOnly, Mode = spec.Mode, Count = spec.Count,
            History = spec.History, IncludeLeader = spec.IncludeLeader,
            OmittedFields = spec.OmittedFields,
        };
    }

    /// <summary>
    /// 把 Where 树里「隐式指向本卡」的主语改写成候选实体 $item。
    ///
    /// 过滤语境下候选池里的每个实体都被绑成 $item，但 HasTrait / HasKeyword /
    /// HasState / HasClan / CompareExpr(prop:…) 的 Of 默认是 null 或 $self ——
    /// 求值时于是去读**施法者自己**的属性：
    ///   · Reanimate (2) 的 BaseCost &lt;= 2 读到 5 费施法者，恒假，什么都召不出来
    ///   · 护符/纹章监听「友方随从进场」时检查护符自己是不是随从，恒假，
    ///     全游戏所有护符和纹章的随从监听触发器 100% 哑火
    /// （179 号文档 P0-1）
    ///
    /// 只改「隐式自身」（null 或 $self）。显式写了别的锚点（$trigger / @opp）
    /// 一律保留；HasCardNameExpr 的 $self 表示「与本卡同名」，是另一种语义，不动。
    /// </summary>
    internal static Ast.BoolExpr NormalizeWhereForItem(Ast.BoolExpr w)
    {
        if (w == null || w is Ast.ConstBoolExpr) return w;

        static bool IsImplicitSelf(Ast.TargetSpec of)
            => of == null
               || (of.SourceKind == Ast.TargetSourceKind.Slot && of.Slot == Ast.TargetSpec.SlotSelf);

        switch (w)
        {
            case Ast.AndExpr and:
            {
                bool changed = false;
                var items = new List<Ast.BoolExpr>(and.Items.Count);
                foreach (var it in and.Items)
                {
                    var n = NormalizeWhereForItem(it);
                    changed |= !ReferenceEquals(n, it);
                    items.Add(n);
                }
                return changed ? new Ast.AndExpr(items) : w;
            }
            case Ast.OrExpr or:
            {
                bool changed = false;
                var items = new List<Ast.BoolExpr>(or.Items.Count);
                foreach (var it in or.Items)
                {
                    var n = NormalizeWhereForItem(it);
                    changed |= !ReferenceEquals(n, it);
                    items.Add(n);
                }
                return changed ? new Ast.OrExpr(items) : w;
            }
            case Ast.NotExpr not:
            {
                var inner = NormalizeWhereForItem(not.Inner);
                return ReferenceEquals(inner, not.Inner) ? w : new Ast.NotExpr(inner);
            }
            case Ast.CompareExpr cmp:
            {
                // 左侧是「候选实体的某属性」，右侧通常是与本卡/主战者比较，
                // 所以只归一化左侧（179 号文档的原始设计如此）。
                var left = NormalizeNumForItem(cmp.Left);
                return ReferenceEquals(left, cmp.Left)
                    ? w
                    : new Ast.CompareExpr { Left = left, Op = cmp.Op, Right = cmp.Right };
            }
            case Ast.HasKindExpr hk when IsImplicitSelf(hk.Of):
                return new Ast.HasKindExpr { Kind = hk.Kind, Of = Ast.TargetSpec.Item };
            case Ast.HasTraitExpr ht when IsImplicitSelf(ht.Of):
                return new Ast.HasTraitExpr { Trait = ht.Trait, Of = Ast.TargetSpec.Item };
            case Ast.HasKeywordExpr hkw when IsImplicitSelf(hkw.Of):
                return new Ast.HasKeywordExpr { Keyword = hkw.Keyword, Of = Ast.TargetSpec.Item };
            case Ast.HasStateExpr hs when IsImplicitSelf(hs.Of):
                return new Ast.HasStateExpr { State = hs.State, Of = Ast.TargetSpec.Item };
            case Ast.HasClanExpr hc when IsImplicitSelf(hc.Of):
                return new Ast.HasClanExpr
                {
                    Clan = hc.Clan, Clans = hc.Clans, IsSelfClan = hc.IsSelfClan,
                    Of = Ast.TargetSpec.Item,
                };
            case Ast.NotSameEntityExpr ns when IsImplicitSelf(ns.Of):
                return new Ast.NotSameEntityExpr
                {
                    ExcludeSlot = ns.ExcludeSlot, Of = Ast.TargetSpec.Item,
                };
            case Ast.SameEntityExpr same when IsImplicitSelf(same.Of):
                return new Ast.SameEntityExpr { Slot = same.Slot, Of = Ast.TargetSpec.Item };
            case Ast.SharesTraitExpr st when IsImplicitSelf(st.Of):
                return new Ast.SharesTraitExpr
                {
                    Reference = st.Reference, Of = Ast.TargetSpec.Item,
                };
            default:
                return w;
        }
    }

    /// <summary>Where 树里数值子表达式的同伴重写：prop:… 的隐式自身 → $item。</summary>
    internal static Ast.NumExpr NormalizeNumForItem(Ast.NumExpr n)
    {
        if (n == null) return null;
        static bool IsImplicitSelf(Ast.TargetSpec of)
            => of == null
               || (of.SourceKind == Ast.TargetSourceKind.Slot && of.Slot == Ast.TargetSpec.SlotSelf);

        if (n.Op == Ast.NumOp.Property && IsImplicitSelf(n.Of))
            return Ast.NumExpr.Prop(n.Stat, Ast.TargetSpec.Item);

        if (n.Op == Ast.NumOp.Arith && n.Args != null && n.Args.Count > 0)
        {
            bool changed = false;
            var args = new List<Ast.NumExpr>(n.Args.Count);
            foreach (var a in n.Args)
            {
                var na = NormalizeNumForItem(a);
                changed |= !ReferenceEquals(na, a);
                args.Add(na);
            }
            return changed
                ? new Ast.NumExpr { Op = n.Op, Arith = n.Arith, Args = args, Of = n.Of, Stat = n.Stat }
                : n;
        }
        return n;
    }

    private bool DoSelect(SelectTargetNode n, VmFrame frame)
    {
        // 只有「**本条指令**刚被玩家选完」才放行。
        // 用「槽位非空」判断会串槽：同一能力里第二句 Select 看到第一句留下的
        // $selected 非空，就跳过玩家选择，把第二个效果打在第一个目标上。
        if (frame.ResolvedChoiceIp == frame.Ip)
        {
            frame.ResolvedChoiceIp = -1;
            return false;
        }
        // AppendToSlot 时不清空："Select an allied and enemy follower" 需要连选两次，
        // 第二次必须累加到第一次的结果上，否则只剩最后一个目标。
        if (!n.AppendToSlot) frame.Scope.Clear(n.OutSlot);

        var candidates = _eval.Resolve(NormalizeZoneWhere(n.Target), frame.Scope);

        if (n.Target.Mode == SelectMode.Choose)
            candidates = FilterEffectChoiceTargets(candidates, frame.Scope.ResolvePlayer(ZoneScope.Self));

        if (candidates.Count == 0)
        {
            frame.Scope.BindSelection(n.OutSlot, Array.Empty<EntityRef>(), n.AppendToSlot);
            return false;
        }

        if (n.Target.Mode == SelectMode.Choose)
        {
            int min = 1;
            int max = n.Target.Count != null ? _eval.EvalNum(n.Target.Count, frame.Scope) : 1;
            if (max <= 0) max = candidates.Count;
            // 候选不足时必须钳制，否则 PendingChoice 会要求选 3 个而只有 2 个可选。
            if (max > candidates.Count) max = candidates.Count;
            return Block(new PendingChoice
            {
                Player = frame.Scope.Owner,
                Kind = ChoiceKind.SelectTarget,
                Candidates = candidates.Select(c => c.EntityId).ToList(),
                MinSelect = min,
                MaxSelect = max,
                Slot = n.OutSlot,
                Prompt = "请选择目标",
            });
        }

        // 双写：$choose{K} 单独记本次，$selected 按 AppendToSlot 决定覆盖还是追加。
        frame.Scope.BindSelection(n.OutSlot, candidates.Select(EntityRef.From), n.AppendToSlot);
        return false;
    }

    private List<RuntimeEntity> FilterEffectChoiceTargets(List<RuntimeEntity> candidates, int controller)
    {
        if (_world is Battle.BattleState battle) return battle.FilterEffectChoiceTargets(candidates, controller);
        var ambush = _world.Schema.Keyword("ambush");
        var aura = _world.Schema.Keyword("aura");
        return candidates.Where(e => e.Zone != ZoneRef.Board || e.PlayerId == controller
            || (!_world.HasEffectiveKeyword(e, ambush) && !_world.HasEffectiveKeyword(e, aura))).ToList();
    }

    // ---------- 伤害 / 恢复 ----------

    private bool DoDamage(DealDamageNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), frame.Scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;   // 已挂起
        if (targets.Count == 0) return false;
        if (n.OrderedAmounts is { } amounts)
        {
            int count = Math.Min(targets.Count, amounts.Count);
            for (int i = 0; i < count; i++) ApplyDamage(targets[i], amounts[i], n.IsAbility, scope);
            return false;
        }
        int total = _eval.EvalNum(n.Amount, scope);

        // -1 是编译期的「原文省略了数值」哨兵（"Deal damage to X instead"）。
        // 正常情况下 InsteadWeaver.ApplyLens 已经把它换成前一句的伤害量；
        // 未替换的哨兵跳过伤害结算，避免在支持零点伤害的规则中产生误触发。
        if (total < 0) return false;

        if (n.IsSplit && targets.Count > 0)
        {
            // 分伤按进场顺序依次分配 min(剩余伤害, 目标当前生命)，直到伤害分完
            // （76-c 第 5 章第 12 条）。
            // 之前用整除平均分：7 点分给 2 个 5 血随从只掉 6 点，
            // 分给 8 个随从则每份 0 点 —— 伤害凭空蒸发。
            // 主战者不是「有生命的随从」，直接吃下全部剩余伤害；
            // 屏障随从照样按分配额度扣减 —— 抵消的是伤害，不是分配。
            int remaining = total;
            foreach (var t in targets)
            {
                if (remaining <= 0) break;
                int share = t.Zone == ZoneRef.Board ? Math.Min(remaining, Math.Max(0, t.Life)) : remaining;
                if (share <= 0) continue;
                remaining -= share;
                ApplyDamage(t, share, n.IsAbility, scope);
            }
        }
        else
        {
            foreach (var t in targets) ApplyDamage(t, total, n.IsAbility, scope);
        }
        // 注意：不写 $selected —— 槽位只能由 SelectTargetNode / SpawnCardNode 显式写入。
        // 否则 `Select X, deal 4 to it, boost self, banish it` 的最后一个 it 会指向 self。
        return false;
    }

    /// <summary>
    /// 能力造成的伤害，必须走世界的统一管线（屏障 / 超进化免伤 / 伤害上限）。
    /// </summary>
    private void ApplyDamage(RuntimeEntity t, int amount, bool isAbility, VmScope scope = null)
    {
        var rules = (_world as Battle.BattleState)?.Rules ?? _world.Schema.Rules;
        if (amount < 0 || (amount == 0 && !rules.ResolveZeroDamageEvents)) return;

        // 潜行（Ambush）铁律：造成伤害的那个随从立即失去潜行。
        // 攻击宣言时已在 ExecuteCombat 里处理；这里补「能力造成伤害」的情形。
        var ambushKw = _world.Schema.Keyword("ambush");
        RuntimeEntity self = null;
        if (scope?.Source != null)
        {
            self = _world.GetLive(scope.Source.Value.EntityId, scope.Source.Value.EntrySerial);
            if (self != null && self.Keywords.Contains(ambushKw)) self.Keywords.Remove(ambushKw);
        }

        // 伤害来源玩家：优先取作用域里的施放者。
        // 硬猜「目标的对手」在 2v2 / 自伤 / 队友增益时全错，
        // 而 scope.Controller 就是这一次能力结算的真正发起方。
        int srcPlayer = scope?.Controller ?? (t.PlayerId == 0 ? 1 : 0);
        // IsAbility 必须贯通到伤害管线："不受战斗伤害" / "不受能力伤害" 等免疫
        // 按来源精确拦截，丢掉它会让两种伤害被同等对待。
        // sourceEntity 必须传：否则 DealtDelta / DealtCap 修正全被
        // QueryDamageModifiers(null) 直接 yield break 吃掉（174 号文档 二.4）。
        var dmgMask = isAbility ? Ast.DamageSourceMask.Ability : Ast.DamageSourceMask.Combat;
        if (isAbility)
        {
            if (srcPlayer == t.PlayerId) dmgMask |= Ast.DamageSourceMask.OwnAbility;
            if (self == null || self.Zone == ZoneRef.Leader || self.Def?.Kind == CardKind.Spell)
                dmgMask |= Ast.DamageSourceMask.SpellAndLeader;
        }
        _world.ApplyDamage(t, amount, srcPlayer, dmgMask, sourceEntity: self);
    }

    private bool DoRestore(RestoreLifeNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), frame.Scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;   // 已挂起
        int totalHealed = 0;
        var healedByPlayer = new int[2];
        var touchedByPlayer = new bool[2];
        foreach (var t in targets)
        {
            if (IsDefeatedLeader(t)) continue;
            int amt = n.FullRestore ? t.MaxLife : _eval.EvalNum(n.Amount, scope);
            int healed = ApplyRestore(t, amt);
            totalHealed += healed;
            if (t.PlayerId is 0 or 1)
            {
                healedByPlayer[t.PlayerId] += healed;
                touchedByPlayer[t.PlayerId] = true;
            }
        }
        int pid = scope.ResolvePlayer(ZoneScope.Self);
        _world.WriteCounter(pid, _world.Schema.Counter("last_healed_amount"), totalHealed);
        for (int p = 0; p < 2; p++)
        {
            if (touchedByPlayer[p])
                _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnHealGroup, PlayerId = p, Subject = scope.Source, Amount = healedByPlayer[p] });
        }

        return false;
    }

    private bool DoAdjustLife(AdjustLifeNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        if (targets.Count == 0) return false;

        int desired = Math.Max(0, _eval.EvalNum(n.Value, scope));
        var healedByPlayer = new int[2];
        var touchedByPlayer = new bool[2];
        foreach (var target in targets)
        {
            if (IsDefeatedLeader(target)) continue;
            int restoredLife = Math.Min(desired, target.MaxLife);
            if (target.Life > desired)
                ApplyDamage(target, target.Life - desired, isAbility: true, scope: scope);
            else if (target.Life < restoredLife)
            {
                int healed = ApplyRestore(target, restoredLife - target.Life);
                if (target.PlayerId is 0 or 1)
                {
                    healedByPlayer[target.PlayerId] += healed;
                    touchedByPlayer[target.PlayerId] = true;
                }
            }
        }
        for (int p = 0; p < 2; p++)
        {
            if (touchedByPlayer[p])
                _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnHealGroup, PlayerId = p, Subject = scope.Source, Amount = healedByPlayer[p] });
        }
        return false;
    }

    private bool IsDefeatedLeader(RuntimeEntity entity)
        => entity.Zone == ZoneRef.Leader && (entity.Life <= 0
            || (_world is Battle.BattleState battle && battle.Players[entity.PlayerId].LostByLifeOut));

    private int ApplyRestore(RuntimeEntity target, int amount)
    {
        int healed = Healing.Apply(_world, target, amount);
        _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnHealed, Subject = EntityRef.From(target), Amount = healed });
        return healed;
    }

    // ---------- 属性 / 费用 ----------

    private bool DoResetAttack(ResetAttackNode n, VmFrame frame)
    {
        var targets = ResolveOrBlock(n.Target, frame.Scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        foreach (var target in targets)
        {
            if (target.Zone != ZoneRef.Board || target.Def?.Kind != CardKind.Follower) continue;
            if (_world is Battle.BattleState battle && battle.IsImmuneToEffectFrom(target, frame.Scope.Source)) continue;
            target.AttacksThisTurn = 0;
            target.AttackedThisTurn = false;
            RecordEffect(target, frame.Scope, "重置攻击状态");
        }
        return false;
    }

    private bool DoModifyStats(ModifyStatsNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), frame.Scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;   // 已挂起

        var changes = new List<(RuntimeEntity Target, int Attack, int Life)>(targets.Count);
        bool hadItem = scope.Registers.TryGetValue(TargetSpec.SlotItem, out var previousItem);
        try
        {
            foreach (var t in targets)
            {
                if (_world is Battle.BattleState battle && battle.IsImmuneToEffectFrom(t, scope.Source, isStatMod: true)) continue;
                // 保留当前能力的随机缓存，同时让 $item 读取这一项修改前的属性。
                scope.Bind(TargetSpec.SlotItem, new[] { t });
                changes.Add((t, _eval.EvalNum(n.Attack, scope), _eval.EvalNum(n.Life, scope)));
            }
        }
        finally
        {
            if (hadItem) scope.Registers[TargetSpec.SlotItem] = previousItem;
            else scope.Clear(TargetSpec.SlotItem);
        }

        foreach (var (t, atk, life) in changes)
        {
            RecordEffect(t, scope, n.Op + " " + (n.Attack != null ? "攻" : "") + (n.Life != null ? "血" : ""));
            // 准确计算针对该实体的身材变化量，再发事件
            bool multiply = n.Op == StatModOp.Multiply;
            int nextAttack = multiply ? ScaleStat(t.Attack, atk) : atk;
            int nextLife = multiply ? ScaleStat(t.Life, life) : life;
            int oldAttack = t.Attack;
            int oldLife = t.Life;

            // Set 型必须在改之前抓原值快照 —— 撤销时是按原值还原，不是减增量。
            bool isSet = n.Op is StatModOp.Set or StatModOp.Multiply;
            int prevAtk = isSet && n.Attack != null ? t.Attack : 0;
            int prevLife = isSet && n.Life != null ? t.Life : 0;
            int prevMax = isSet && n.Life != null ? t.MaxLife : 0;

            switch (n.Op)
            {
                case StatModOp.Add:
                    if (n.MaxLifeOnly)
                    {
                        if (life != 0) t.MaxLife = Math.Max(1, t.MaxLife + life);
                        break;
                    }
                    if (n.Attack != null) t.Attack += atk;
                    if (n.Life != null)
                    {
                        t.Life += life;
                        // 身材增减（+X/+Y 或 -X/-Y）**总是**同步增减上限。
                        //
                        // 旧实现在 life < 0 时写 `if (t.Life < t.MaxLife) t.MaxLife = t.Life;`，
                        // 把「受伤」与「减上限」混成一件事：
                        // 5/5 受过 2 点伤变成 3/5，再吃 -0/-1 → 生命 2，
                        // 判定 `2 < 5` 成立 → MaxLife 被砍成 2，
                        // 等于额外多扣了 2 点上限，还抹掉了它的「已受伤」状态。
                        t.MaxLife += life;
                    }
                    break;

                case StatModOp.Set:
                    if (n.Attack != null) t.Attack = atk;
                    if (n.Life != null) { t.Life = life; t.MaxLife = life; }
                    break;

                case StatModOp.Multiply:
                    if (n.Attack != null) t.Attack = nextAttack;
                    if (n.Life != null)
                    {
                        t.Life = nextLife;
                        t.MaxLife = ScaleStat(t.MaxLife, life);
                    }
                    break;

                case StatModOp.Swap:
                    (t.Attack, t.Life) = (t.Life, t.Attack);
                    t.MaxLife = t.Life;
                    break;
            }

            int da = t.Attack - oldAttack;
            int dl = t.Life - oldLife;
            if (oldLife > 0 && t.Life <= 0) t.LifeBeforeDestruction = oldLife;
            if (n.Op == StatModOp.Add && (da > 0 || dl > 0) && n.Duration == DurationKind.Permanent)
                t.HasAbilityBuff = true;
            var subject = EntityRef.From(t);
            _world.EmitEvent(new VmEvent
            {
                Kind = CoreEvent.OnStatsModified, Subject = subject, Object = scope.Source,
                Amount = da, SecondaryAmount = dl, PlayerId = t.PlayerId,
            });
            if (n.Op == StatModOp.Add && (da > 0 || dl > 0))
                _world.EmitEvent(new VmEvent
                {
                    Kind = CoreEvent.OnBuff, Subject = subject, Object = scope.Source,
                    Amount = da, SecondaryAmount = dl, PlayerId = t.PlayerId,
                });

            // 主战者被属性修改扣到 0 以下同样要当场锁存致死：
            // 否则效果链里后续的一句「回复 2 点」就能把它奶回来（174 号文档 BUG5 第 3 条）。
            if (t.Zone == ZoneRef.Leader && t.Life <= 0 && _world is Battle.BattleState bsLead)
                bsLead.Players[t.PlayerId].LostByLifeOut = true;

            // 限时修正必须登记，否则回合结束时无从撤销（会永久生效）。
            // Set 型登记原值快照（到期还原），Add 型登记增量（到期减回去）。
            if (n.Duration != DurationKind.Permanent)
                t.TempModifiers.Add(new TemporaryModifier
                {
                    Duration = n.Duration,
                    Attack = isSet ? prevAtk : atk,
                    Life = isSet ? prevLife : life,
                    IsStatSet = isSet,
                    SetAttack = isSet && n.Attack != null,
                    SetLife = isSet && n.Life != null,
                    PrevMaxLife = prevMax,
                    WasEvolved = t.IsEvolved,
                    CasterPlayerId = scope.Controller,
                    ExpiresAtOwnTurn = NextOwnExpiry(n.Duration, scope.Controller),
                });
        }
        return false;
    }

    private static int ScaleStat(int value, int factor) => (int)Math.Clamp((long)value * factor, int.MinValue, int.MaxValue);

    private bool DoModifyCost(ModifyCostNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        // 必须走 ResolveOrBlock：否则带 Choose 的目标会绕过玩家手选，
        // 直接把全场候选都改一遍（174 号文档 2.1）。
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        int v = _eval.EvalNum(n.Value, scope);
        foreach (var t in targets)
        {
            RecordEffect(t, scope, n.Op + " 费用");
            int before = t.Cost;
            t.Cost = n.Op switch
            {
                CostModOp.Add => Math.Max(0, t.Cost + v),
                CostModOp.Set => Math.Max(0, v),
                // 费用减半向上取整（76-c 第 5 章第 11 条）：3 费 → 2 费，1 费 → 1 费。
                CostModOp.Halve => Math.Max(0, t.Cost / 2 + t.Cost % 2),
                _ => t.Cost,
            };

            // 限时改费必须登记到临时修正里，否则到期无从撤销：
            // 之前 Duration 只写进 AST、运行时从不处理，
            // 于是「本回合费用 -1」永久生效，而卡面中文完全正常。
            if (n.Duration != DurationKind.Permanent && t.Cost != before)
            {
                t.TempModifiers.Add(new TemporaryModifier
                {
                    Duration = n.Duration,
                    IsCostMod = true,
                    Cost = t.Cost - before,
                    CasterPlayerId = scope.Controller,
                    ExpiresAtOwnTurn = NextOwnExpiry(n.Duration, scope.Controller),
                });
            }
        }
        return false;
    }

    private bool DoModifyKeyword(ModifyKeywordNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        foreach (var t in targets)
        {
            RecordEffect(t, scope, n.Op + " " + n.Keyword.Name);
            bool gainsKeyword = n.Op == KeywordOp.Grant && !HasKeyword(t);
            switch (n.Op)
            {
                case KeywordOp.Grant:
                {
                    bool hadKeyword = !t.Keywords.Add(n.Keyword);
                    // 永久授予覆盖旧授予。给已有的永久无参词条再授予一份限时效果时，无需登记到期删除。
                    if (n.Duration == DurationKind.Permanent)
                        t.TempModifiers.RemoveAll(m => m.IsKeywordGrant && m.Keyword == n.Keyword);
                    else if (!hadKeyword || n.Value != null || t.KeywordValues.ContainsKey(n.Keyword)
                        || t.TempModifiers.Exists(m => m.IsKeywordGrant && m.Keyword == n.Keyword))
                        t.TempModifiers.Add(new TemporaryModifier
                        {
                            Duration = n.Duration,
                            Keyword = n.Keyword,
                            IsKeywordGrant = true,
                            CasterPlayerId = scope.Controller,
                            ExpiresAtOwnTurn = NextOwnExpiry(n.Duration, scope.Controller),
                        });

                    // 带参关键词把数值一并存下来，否则运行时不知道上限是多少
                    if (n.Value != null) t.KeywordValues[n.Keyword] = _eval.EvalNum(n.Value, scope);
                    else t.KeywordValues.Remove(n.Keyword);
                    break;
                }
                case KeywordOp.Remove:
                    // 与 SilenceAll 同一道免疫闸门：
                    // 少了这一行，「移除守护 / 移除谢幕曲」可以绕过
                    // SilenceAll 的拦截，把免疫随从的词条一个个剥光。
                    if (_world is Battle.BattleState bsRm
                        && bsRm.IsImmuneToEffectFrom(t, scope?.Source)) continue;
                    t.Keywords.Remove(n.Keyword);
                    t.KeywordValues.Remove(n.Keyword);
                    t.TempModifiers.RemoveAll(m => m.IsKeywordGrant && m.Keyword == n.Keyword);
                    // 谢幕曲是一条 AbilityDef（OnDestroy），不是关键词 ——
                    // 光从关键词表里删掉「last words」拦不住它照常触发。
                    if (string.Equals(n.Keyword.Name, "last words", StringComparison.OrdinalIgnoreCase))
                    {
                        if (_world is Battle.BattleState bsWords) bsWords.RemoveLastWords(t);
                        else t.LastWordsRemoved = true;
                    }
                    if (n.Keyword.Name == "maneuver" && _world is Battle.BattleState bsPilot
                        && !bsPilot.HasEffectiveKeyword(t, n.Keyword)) bsPilot.CancelManeuver(t);
                    break;
                case KeywordOp.SilenceAll:
                    // 「不受能力影响」与「（攻防变化除外）」都免疫沉默。
                    // 不拦的话，一张沉默就能把免疫词条本身剥掉 —— 自相矛盾。
                    if (_world is Battle.BattleState bsKw
                        && bsKw.IsImmuneToEffectFrom(t, scope?.Source)) continue;
                    t.Keywords.Clear();
                    t.KeywordValues.Clear();
                    t.TempModifiers.RemoveAll(m => m.IsKeywordGrant);
                    t.IsSilenced = true;
                    t.HasAbilityBuff = false;
                    // 沉默同样要清掉挂上去的授予能力，否则它们还能继续触发。
                    if (_world is Battle.BattleState bsS)
                    {
                        bsS.ClearGrantedAbilities(t);
                        bsS.CancelManeuver(t);
                    }
                    break;
            }
            _world.EmitEvent(new VmEvent
            {
                Kind = CoreEvent.OnKeywordModified, Subject = EntityRef.From(t),
                Object = scope.Source, PlayerId = t.PlayerId, CounterName = n.Keyword.Name,
                Amount = n.Op == KeywordOp.Remove ? -1 : n.Op == KeywordOp.SilenceAll ? -99 : 1,
                SecondaryAmount = gainsKeyword && HasKeyword(t) ? 1 : 0,
            });
        }
        return false;

        bool HasKeyword(RuntimeEntity entity) => _world is Battle.BattleState battle
            ? battle.HasEffectiveKeyword(entity, n.Keyword) : entity.Keywords.Contains(n.Keyword);
    }

    private int NextOwnExpiry(DurationKind duration, int player)
        => duration == DurationKind.UntilEndOfNextOwnTurn && player is 0 or 1 && _world is Battle.BattleState battle
            ? battle.NextOwnTurn(player) : 0;

    private bool DoModifyCounter(ModifyCounterNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        if (n.Op is CounterOp.SpendNecromancy or CounterOp.SpendPlayPoints or CounterOp.SpendEvolutionPoints or CounterOp.SpendEarthRite)
        {
            ExecuteCounterPayment(n, scope);
            return false;
        }
        int delta = _eval.EvalNum(n.Delta, scope);

        // 显式目标是主战者时，玩家资源仍由玩家资源管线结算。
        if (n.Target != null)
        {
            var ents = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
            if (ents == null) return true;
            foreach (var e in ents)
            {
                if (n.Counter.Name == "spellboost")
                {
                    // 按影之诗规则，魔力增幅只对手牌中的卡生效；已打出到战场或其他区域的卡不受影响。
                    if (e.Zone != ZoneRef.Hand) continue;
                    // 正在结算中的法术本身仍在手牌区，群体「对手牌发动魔力增幅」不包括该法术自身。
                    if (n.Target.SourceKind != TargetSourceKind.Slot && scope.Source.HasValue
                        && e.EntityId == scope.Source.Value.EntityId && e.Def?.Kind == CardKind.Spell)
                        continue;
                    if (n.Op is CounterOp.Add or CounterOp.Fill && !Battle.TurnRunner.ReadsSpellboost(e.Def))
                        continue;
                }
                bool playerCounter = e.Zone == ZoneRef.Leader && n.Counter.Name is "shadow" or "pp" or "max_pp" or "ep" or "sep";
                int curE = playerCounter ? _world.ReadCounter(e.PlayerId, n.Counter) : _world.ReadEntityCounter(e, n.Counter);
                int nextE = n.Op switch
                {
                    CounterOp.Add => curE + delta,
                    CounterOp.Set => delta,
                    // Fill = 填到至少 delta（不足才补，已超过不动），不是 Set。
                    CounterOp.Fill => Math.Max(curE, delta),
                    _ => curE,
                };
                if (playerCounter) _world.WriteCounter(e.PlayerId, n.Counter, nextE);
                else _world.WriteEntityCounter(e, n.Counter, nextE);
                bool reportsActualChange = playerCounter && n.Counter.Name != "shadow";
                int changed = reportsActualChange
                    ? _world.ReadCounter(e.PlayerId, n.Counter) - curE : delta;
                if (reportsActualChange && changed == 0) continue;
                _world.EmitEvent(new VmEvent
                {
                    Kind = CoreEvent.OnCounterChange,
                    Amount = changed,
                    CounterName = n.Counter.Name,
                    PlayerId = e.PlayerId,
                });
                if (!playerCounter && n.Counter.Name == "spellboost" && nextE > curE)
                {
                    for (int stepVal = curE + 1; stepVal <= nextE; stepVal++)
                    {
                        _world.EmitEvent(new VmEvent
                        {
                            Kind = CoreEvent.OnSpellboost,
                            Subject = EntityRef.From(e),
                            PlayerId = e.PlayerId,
                            Amount = 1,
                            SecondaryAmount = stepVal,
                        });
                    }
                }

                if (n.Counter.Name == "countdown" && curE != nextE)
                {
                    _world.EmitEvent(new VmEvent
                    {
                        Kind = CoreEvent.OnCountdownChange,
                        Subject = EntityRef.From(e),
                        Amount = nextE - curE,
                        SecondaryAmount = 1,
                        PlayerId = e.PlayerId,
                    });
                }

                // 吟唱被能力推进到 0：**当场**到期。
                //
                // 否则会变成不死钉子户：回合初的 StepCrestArea / StepBoardCountdown
                // 第一行是 `if (... cd <= 0) continue;`，已经归 0 的实体
                // 会被直接跳过 —— 既不当场触发谢幕曲，下回合也不会被回收。
                // curE 可能本来就是 0（这张护符没有吟唱），推进后变负；
                // 只有「从正数跨到 <= 0」才算真的到期，否则无吟唱的护符会被误杀。
                if (n.Counter.Name == "countdown" && curE > 0 && nextE <= 0)
                {
                    _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnCountdownExpire, Subject = EntityRef.From(e) });
                    if (e.Zone == ZoneRef.Board) _world.DestroyEntity(e);
                    else if (e.Zone == ZoneRef.CrestArea && _world is Battle.BattleState bsCrest)
                        bsCrest.ExpireCrest(e);
                }
            }
            return false;
        }

        // Target == null：默认修改主战者级计数器。
        //
        // 例外：X/Y/Z 是「单卡变量」—— 初值由 MountInnateProperties 写在实体上，
        // 读取侧（VmEval.NumOp.Counter）也优先读实体计数器。写侧必须与读侧对称，
        // 否则增量写进玩家级、能力永远读不到（7 张 ctr:X 卡因此全废）。
        // 旧编译产物（pack.json）把这两个节点编译成 Target=null，这里兜底。
        if (n.Counter.Name is "X" or "Y" or "Z")
        {
            var srcLive = scope.Source.HasValue
                ? _world.GetLive(scope.Source.Value.EntityId, scope.Source.Value.EntrySerial)
                : null;
            if (srcLive != null)
            {
                int curE = srcLive.Counters.TryGetValue(n.Counter, out var cv) ? cv : 0;
                int nextE = n.Op switch
                {
                    CounterOp.Add => curE + delta,
                    CounterOp.Set => delta,
                    // Fill = 填到至少 delta（不足才补，已超过不动），不是 Set。
                    CounterOp.Fill => Math.Max(curE, delta),
                    _ => curE,
                };
                srcLive.Counters[n.Counter] = nextE;
                _world.EmitEvent(new VmEvent
                {
                    Kind = CoreEvent.OnCounterChange,
                    Amount = delta,
                    CounterName = n.Counter.Name,
                    PlayerId = srcLive.PlayerId,
                });
                return false;
            }
        }

        int cur = _world.ReadCounter(scope.ResolvePlayer(n.Owner), n.Counter);
        int next = n.Op switch
        {
            CounterOp.Add => cur + delta,
            CounterOp.Set => delta,
            // Fill = 填到至少 delta，不是 Set。
            CounterOp.Fill => Math.Max(cur, delta),
            _ => cur,
        };
        int owner = scope.ResolvePlayer(n.Owner);
        _world.WriteCounter(owner, n.Counter, next);
        if (n.Counter.Name == "max_pp")
        {
            delta = _world.ReadCounter(owner, n.Counter) - cur;
            if (delta == 0) return false;
        }
        _world.EmitEvent(new VmEvent
        {
            Kind = CoreEvent.OnCounterChange,
            Amount = delta,
            CounterName = n.Counter.Name,
            PlayerId = owner,
        });

        // 土之秘术的「消耗土之印」是独立的规则事件，
        // 与「吟唱归零」完全是两件事：
        //   · 前者是玩家主动消耗，要触发 OnEarthRite；
        //   · 后者是护符倒计时自然归零，触发 OnCountdownExpire。
        // 不在这里发的话，「每当发动土之秘术时」这类能力永远不会响应。
        int earthSpent = n.Counter.Name == "earth_sigil" ? cur - _world.ReadCounter(owner, n.Counter) : 0;
        if (earthSpent > 0)
        {
            var srcLive = scope.Source.HasValue
                ? _world.GetLive(scope.Source.Value.EntityId, scope.Source.Value.EntrySerial)
                : null;
            _world.EmitEvent(new VmEvent
            {
                Kind = CoreEvent.OnEarthRite,
                PlayerId = owner,
                Amount = earthSpent,
                Subject = srcLive != null ? EntityRef.From(srcLive) : scope.Source,
            });
        }
        return false;
    }

    /// <summary>
    /// 这个 MoveZone 是不是「普通抽牌」（牌库顶 → 手牌）。
    ///
    /// 判据必须全部成立，缺一条就不是抽牌：
    ///   · 目标来自区域枚举（不是槽位 / 具名卡）
    ///   · 来源区 = Deck、目的地 = Hand
    ///   · Mode = First（牌库顶那一张；Random / Choose / All 都是「检索」）
    ///   · 没有 Where 过滤、没有排序、没有历史池、没有 TopN / 同名校验
    ///
    /// 带过滤的「从牌库搜索一张牌加手牌」卡面同样被编译成
    /// MoveZone(Deck → Hand)，但它**不是**抽牌：不能发 OnDraw，
    /// 更不能因为牌库里没搜到就判 DECK_OUT 负。
    /// </summary>
    private static bool IsPlainDraw(MoveZoneNode n)
    {
        var t = n.Target;
        if (t == null) return false;
        if (t.SourceKind != TargetSourceKind.Zone) return false;
        if (t.Zone != ZoneRef.Deck || n.ToZone != ZoneRef.Hand) return false;
        if (t.Mode != SelectMode.First) return false;
        if (t.History != HistoryScope.None) return false;
        if (t.Sort != SortKey.None || t.SortDescending || t.TopN != 0) return false;
        if (t.DistinctByName || t.CardId != 0 || !string.IsNullOrEmpty(t.CardName)) return false;
        if (t.Where != null && !(t.Where is ConstBoolExpr cb && cb.Value)) return false;
        return true;
    }

    /// <summary>
    /// 抽牌走世界的统一管线（OnDraw / 牌库抽空 / 爆牌全部由实现层负责）。
    /// 返回抽到的实体，供 $created 使用。
    /// </summary>
    private List<RuntimeEntity> DrawThroughPipeline(MoveZoneNode n, VmScope scope)
    {
        int count = Math.Max(0, _eval.EvalNum(n.Target.Count, scope));
        // owner 为 Any 时无法落到单一玩家：只能按施放者抽，绝不猜成「双方各抽」。
        int playerId = scope.ResolvePlayer(n.Target.Owner);
        if (playerId is < 0 or > 1) playerId = scope.Controller;

        // 记录抽牌前的牌库，抽完后留在手牌且原本在牌库里的实体就是「这次真的抽到了哪些」。
        // 不能读事件：OnDraw 只进 EventLog，VM 侧拿不到本次的抽牌结果。
        var beforeDeck = new HashSet<int>(_world.EnumerateZone(ZoneRef.Deck, playerId)
                                                .Select(e => e.EntityId));
        if (count > 0) _world.DrawCards(playerId, count);
        int burned = _world.EnumerateZone(ZoneRef.Cemetery, playerId).Count(e => beforeDeck.Contains(e.EntityId));
        _world.WriteCounter(scope.Controller, _world.Schema.Counter("cards_burned_by_draw"), burned);
        return _world.EnumerateZone(ZoneRef.Hand, playerId)
                     .Where(e => beforeDeck.Contains(e.EntityId))
                     .ToList();
    }

    private bool DoMoveZone(MoveZoneNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        bool canDiscard = n.ToZone == ZoneRef.Cemetery && !n.IsDestroy;
        bool captureDeparture = n.OutSlot is not (null or "" or TargetSpec.SlotCreated)
            && n.ToZone is ZoneRef.Cemetery or ZoneRef.Banished;
        var departures = captureDeparture ? new List<EntityRef>() : null;

        // 需要点选且所有候选均免疫时可以略过询问。自动选择只在执行时抽选一次。
        if (n.Target?.Mode == SelectMode.Choose && _world is Battle.BattleState battle)
        {
            var candidates = _eval.Resolve(NormalizeZoneWhere(n.Target), scope);
            if (candidates.Count > 0 && candidates.All(t => battle.IsImmuneToEffectFrom(t, scope.Source)))
            {
                if (departures != null) scope.BindRefs(n.OutSlot, departures);
                if (canDiscard)
                    _world.WriteCounter(scope.ResolvePlayer(ZoneScope.Self),
                        _world.Schema.Counter("cards_discarded_by_ability"), 0);
                return false;
            }
        }
        // 能力抽牌必须走统一管线：自己 MoveEntity 会绕开 OnDraw 与抽空判负。
        if (IsPlainDraw(n))
        {
            scope.Bind(n.OutSlot, DrawThroughPipeline(n, scope));
            return false;
        }

        var targets = ResolveOrBlock(n.Target, frame.Scope, n.OutSlot, frame);
        if (targets == null) return true;   // 已挂起等玩家选

        // 免疫目标在这里真正剔除 —— 上面的计数器只是「全免疫就整句跳过」的短路。
        {
            var bsTgt = _world as Battle.BattleState;
            if (bsTgt != null)
                targets = targets.Where(x => !bsTgt.IsImmuneToEffectFrom(x, scope?.Source)).ToList();
        }

        var moved = new List<RuntimeEntity>();
        int discardedCount = 0;
        int ownDiscarded = 0;
        int bouncedFromBoard = 0;
        var extraHandCards = n.ToZone == ZoneRef.Hand && _world is Battle.BattleState ? new List<RuntimeEntity>() : null;
        var bsDeckMove = _world is Battle.BattleState bsM && (n.ToZone == ZoneRef.Deck || targets.Any(x => x.Zone == ZoneRef.Deck))
            ? bsM : null;
        if (bsDeckMove != null) { bsDeckMove.BeginDeckBatch(0); bsDeckMove.BeginDeckBatch(1); }
        try
        {
            foreach (var t in targets)
            {
                if (t.Zone == n.ToZone) continue;
                var from = t.Zone;
                var before = captureDeparture ? EntityRef.From(t) : default;
                // 禁止瞬念召唤双保险：牌库自身直接跳场时若主战者带有 suppress_invoke 则拦截。
                if (t.Zone == ZoneRef.Deck && n.ToZone == ZoneRef.Board && IsInvokeSelfTarget(n.Target)
                    && IsInvokeSuppressed(t.PlayerId))
                    continue;

                // 破坏走 DestroyEntity（它会发 OnDestroy、加墓场、记入破坏池）；
                // 弃牌 / 流放 / 回手走 MoveEntity（只移动）。
                // 之前一律用 MoveEntity，所以法术破坏不触发谢幕曲、
                // 也不加墓场，导致 Reanimate 找不到被法术解掉的随从。
                if (n.IsDestroy && t.Zone == ZoneRef.Board && n.ToZone == ZoneRef.Cemetery)
                {
                    if (_world is Battle.BattleState destroyWorld)
                        destroyWorld.DestroyEntity(t, effectSource: scope.Source,
                            fromFanfare: scope.SourceAbility?.Trigger is { Event: CoreEvent.OnPlay, IsFanfare: true });
                    else _world.DestroyEntity(t);
                }
                else
                {
                    bool fromHand = t.Zone == ZoneRef.Hand;
                    bool fromBoard = t.Zone == ZoneRef.Board;
                    var discSnap = (fromHand && canDiscard) ? (before.Snapshot ?? t.TakeSnapshot()) : null;

                    // 「X is the number of cards you returned」的计数写入点。
                    // cards_returned_to_hand 的写入点在循环**之后**统一做（见下），
                    // 这里不再逐个累加：
                    //   "Do this 2 times: 'Return your hand to deck. Draw X cards.
                    //    X is the number of cards you returned.'"
                    // 累加会让第二轮读到第一轮的余数（5 → 10），一次抽 10 张。
                    bool isBanish = n.ToZone == ZoneRef.Banished;
                    var bsBanish = _world as Battle.BattleState;

                    if (isBanish && bsBanish != null)
                    {
                        // 放逐必须走 BanishEntity：它内部统一 MoveEntity + 发 OnBanish。
                        // 之前这里只调 MoveEntity，于是「当这张卡被放逐时」永远不触发，
                        // 「每当有卡被放逐」也全场失明。
                        bsBanish.BanishEntity(t);
                    }
                    else
                    {
                        // OnLeaveField 由 BattleState.MoveEntity 在 leftBoard 时统一发出。
                        // 这里再手发一次会让每次能力移区都触发两遍「离场时」。
                        // 只有 MemoryWorld（自测桩）不替我们发，才由这里补。
                        if (fromBoard && n.ToZone != ZoneRef.Board && bsBanish == null)
                            _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnLeaveField, Subject = EntityRef.From(t) });

                        if (extraHandCards != null && bsBanish != null) bsBanish.MoveEntity(t, n.ToZone, t.PlayerId, extraHandCards);
                        else _world.MoveEntity(t, n.ToZone, t.PlayerId);

                        // 牌库自身直接跳场（invoke_self）且实际进入战场时，发出 OnInvoke 事件（《天司长的继承者·圣德芬》等「被【瞬念召唤】时」）。
                        if (from == ZoneRef.Deck && n.ToZone == ZoneRef.Board && t.Zone == ZoneRef.Board && IsInvokeSelfTarget(n.Target))
                            _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnInvoke, Subject = EntityRef.From(t), PlayerId = t.PlayerId });

                        // MemoryWorld 没有 BanishEntity，放逐事件在这里补发。
                        if (isBanish && bsBanish == null)
                            _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnBanish, Subject = EntityRef.From(t), SecondaryAmount = (int)from });
                    }

                    // 弃牌（Hand → Cemetery，且不是 Destroy）要发 OnDiscard 并加墓场。
                    // 官方：弃牌不触发谢幕曲、不进 DestroyedThisMatch，但 shadow +1。
                    // 之前这里只做了 MoveEntity，所以所有「弃一张牌」法术
                    // 既不会触发 Whenever you discard，也不加墓场。
                    if (fromHand && canDiscard && t.Zone == ZoneRef.Cemetery)
                    {
                        var shadowKey = _world.Schema.Counter("shadow");
                        var owner = t.PlayerId;
                        _world.WriteCounter(owner, shadowKey, _world.ReadCounter(owner, shadowKey) + 1);
                        var discKey = _world.Schema.Counter("discard_this_turn");
                        _world.WriteCounter(owner, discKey, _world.ReadCounter(owner, discKey) + 1);
                        if (_world is Battle.BattleState bsDisc && owner is 0 or 1 && discSnap != null)
                            bsDisc.Players[owner].DiscardedThisTurn.Add(discSnap);
                        _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnDiscard, Subject = EntityRef.From(t) });
                        discardedCount++;
                        if (owner == scope.Controller) ownDiscarded++;
                    }
                    // 战场回手计数：统计因本次「返回手牌」能力而实际离开战场的卡片张数。
                    if (fromBoard && n.ToZone == ZoneRef.Hand && !n.IsDestroy && t.Zone != ZoneRef.Board)
                        bouncedFromBoard++;
                }
                // 仅当实体真正落入目标区域时才记入 moved 寄存器，防止爆牌进墓污染 $created（178 号文档 9.1）
                if (t.Zone == n.ToZone)
                {
                    moved.Add(t);
                    if (captureDeparture && (n.ToZone == ZoneRef.Banished || n.IsDestroy || from == ZoneRef.Hand))
                        departures.Add(before);
                }
            }
        }
        finally
        {
            if (bsDeckMove != null) { bsDeckMove.EndDeckBatch(1); bsDeckMove.EndDeckBatch(0); }
        }

        if (bouncedFromBoard > 0)
        {
            int bounceCaster = scope.ResolvePlayer(ZoneScope.Self);
            var bcKey = _world.Schema.Counter("bounce_count");
            _world.WriteCounter(bounceCaster, bcKey, _world.ReadCounter(bounceCaster, bcKey) + 1);
            var btKey = _world.Schema.Counter("bounce_this_turn");
            _world.WriteCounter(bounceCaster, btKey, _world.ReadCounter(bounceCaster, btKey) + bouncedFromBoard);
        }

        // 「X is the number of cards you returned」的计数：**按本次实际移动数覆写**。
        //
        // 必须覆写而非累加：Do this N times 里每一轮都要重新统计本轮退回的张数，
        // 累加会让第二轮读到第一轮的余数（5 → 10），一次抽 10 张。
        // 覆盖两条去向：回牌库（Shakdoh）与回手牌（"…return them to your hand"）。
        if (n.ToZone == ZoneRef.Deck
            || (n.ToZone == ZoneRef.Hand && !IsPlainDraw(n)))
        {
            var retKey = _world.Schema.Counter("cards_returned_to_hand");
            _world.WriteCounter(scope.ResolvePlayer(ZoneScope.Self), retKey, moved.Count);
        }

        // 「X is the number of ... destroyed/banished/discarded **by this ability**」
        // 这类变量读的是**本次动作实际移动的张数**，不是全局累计。
        // 三个计数器分开写：一张卡可能既放逐又丢弃，共用一个槽会互相覆盖。
        {
            int pid = scope.ResolvePlayer(ZoneScope.Self);
            var byAbility = _world.Schema.Counter("last_moved_count");
            _world.WriteCounter(pid, byAbility, moved.Count);

            if (n.ToZone == ZoneRef.Cemetery && n.IsDestroy)
                _world.WriteCounter(pid, _world.Schema.Counter("cards_destroyed_by_ability"), moved.Count);
            else if (canDiscard)
                _world.WriteCounter(pid, _world.Schema.Counter("cards_discarded_by_ability"), discardedCount);
            if (n.ToZone == ZoneRef.Banished)
                _world.WriteCounter(pid, _world.Schema.Counter("cards_banished_by_ability"), moved.Count);
        }

        // $created 只应记录「进入场上/手牌」的新对象。
        // 送去墓地或放逐时若也写入，后续的 "it" 会指向一具尸体，
        // 导致 "destroy it, then banish it" 里第二句指向错误。
        if (n.ToZone == ZoneRef.Board || n.ToZone == ZoneRef.Hand || n.ToZone == ZoneRef.ExArea)
        {
            if (extraHandCards != null) moved.AddRange(extraHandCards);
            scope.Bind(n.OutSlot, moved);
        }
        if (departures != null)
            scope.BindRefs(n.OutSlot, departures);
        else if (n.ToZone == ZoneRef.Deck && n.OutSlot is not (null or "" or TargetSpec.SlotCreated))
            scope.Bind(n.OutSlot, moved);
        if (ownDiscarded > 0)
        {
            var discAbilKey = _world.Schema.Counter("discard_ability_count");
            _world.WriteCounter(scope.Controller, discAbilKey, _world.ReadCounter(scope.Controller, discAbilKey) + 1);
            _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnDiscardAbility, PlayerId = scope.Controller,
                Subject = scope.Source, Amount = ownDiscarded });
        }
        return false;
    }

    /// <summary>
    /// 第 5 步：亡者召还上场的随从**额外附加 Departed（死者）兵种标签**。
    ///
    /// GameSchema.Trait 是 GetOrRegister，首次调用即完成注册，
    /// 所以不需要在 Lexicon / GameSchema 里预先声明这个兵种。
    /// </summary>
    private void TagDeparted(RuntimeEntity e)
    {
        var schema = _world.Schema;
        var departed = schema.Trait("亡者");
        if (!e.Traits.Contains(departed)) e.Traits.Add(departed);
    }

    private bool DoSpawn(SpawnCardNode n, VmScope scope)
    {
        // 只有 Count == null 才默认 1；写了动态表达式算出 0 就是 0 个，
        // 不能被 Math.Max(1, …) 强行变成 1 个（174 号文档 四.9）。
        int count = n.Count != null ? _eval.EvalNum(n.Count, scope) : 1;
        if (count <= 0) return false;
        var created = new List<RuntimeEntity>();

        // 卡池检索 / 发现必须在循环外一次性处理：
        // 放进 for 里会变成「先挂起选 1 张」，Y>1 时第二张永远轮不到。
        if (n.SourceKind == CardSourceKind.PoolQuery)
        {
            SpawnFromPool(n, scope, count, created);
            if (Pending != null) return true;      // 已挂起等玩家从 X 张里选 Y 张
            scope.Bind(n.OutSlot, created);
            return false;
        }

        var bsDeckSpawn = n.ToZone == ZoneRef.Deck && _world is Battle.BattleState bsS ? bsS : null;
        int deckSpawnOwner = bsDeckSpawn != null ? scope.ResolvePlayer(n.ToOwner) : -1;
        if (bsDeckSpawn != null) bsDeckSpawn.BeginDeckBatch(deckSpawnOwner);
        try
        {
            for (int i = 0; i < count; i++)
            {
                RuntimeEntity e = null;
                if (n.SourceKind == CardSourceKind.CopyOfTarget)
                {
                    var refs = _eval.ResolveRef(n.CopyFrom, scope);
                    if (refs.Count == 0) break;

                    // "summon an exact copy of each" —— 必须遍历 refs 全部复制，
                    // 只取 refs[0] 会让「各自复制一份」变成「只复制第一个」。
                    int owner2 = scope.ResolvePlayer(n.ToOwner);
                    int times = n.Count != null ? _eval.EvalNum(n.Count, scope) : 1;
                    var rules = (_world as Battle.BattleState)?.Rules ?? _world.Schema.Rules;
                    bool isReanimate = Diy.ReanimateHelper.TryExtractCostCap(n, out var reanimateCapExpr);
                    bool addDeparted = n.AddDepartedTrait
                        && (rules.ReanimateGrantsDepartedTrait || !isReanimate);
                    int reanimateCap = isReanimate ? _eval.EvalNum(reanimateCapExpr, scope) : 0;

                    // "an exact copy of each" 在编译期把 Count 设为 1，靠遍历 refs
                    // 每个生成 1 份；"summon 2 exact copies of this card" 的 Count=2、
                    // refs.Count=1，则复制 2 份。所以直接按 times 即可（174 号文档 2.4）。
                    int perRef = times;
                    var made = new List<RuntimeEntity>();
                    foreach (var r in refs)
                    {
                        for (int k = 0; k < perRef; k++)
                        {
                            var extras = n.ToZone == ZoneRef.Hand && _world is Battle.BattleState ? new List<RuntimeEntity>() : null;
                            var one = _world is Battle.BattleState bs2
                                // 直接传 addDepartedTrait：让 SpawnCopy 在拍 EnteredThisMatch 快照**之前**
                                // 就带上亡者兵种，而不是等返回后再补 —— 补的话快照里永远没有亡者。
                                ? bs2.SpawnCopy(r, n.ToZone, owner2, n.IsExactCopy, addDeparted, extras)
                                : _world.SpawnCopy(r, n.ToZone, owner2, n.IsExactCopy, addDeparted);
                            // 满场/满手时 SpawnCopy 造出的实体会落在 ZoneRef.None
                            // 或爆进墓地。只有真正落进目标区域的才记入 $created，
                            // 否则后续「给予其疾驰 / 使其费用 -2」会改到虚空里的卡上
                            // （180 号文档 B2）。
                            if (one != null && one.Zone == n.ToZone)
                            {
                                made.Add(one);
                                if (isReanimate && one.Zone == ZoneRef.Board)
                                {
                                    var reanKey = _world.Schema.Counter("reanimate_this_turn");
                                    _world.WriteCounter(one.PlayerId, reanKey, _world.ReadCounter(one.PlayerId, reanKey) + 1);
                                    _world.EmitEvent(new VmEvent
                                    {
                                        Kind = CoreEvent.OnReanimate,
                                        Subject = EntityRef.From(one),
                                        PlayerId = one.PlayerId,
                                        Amount = reanimateCap,
                                    });
                                }
                            }
                            if (extras != null) made.AddRange(extras);
                        }
                    }
                    // 内层的 perRef 已经把「该复制几份」全部处理完了，
                    // 外层这个 for (i < count) 必须立刻跳出：
                    //   10333110 "summon 2 exact copies of $self"（count=2, refs.Count=1）
                    //   若继续跑外层，就是 2 次 × 2 份 = 4 个复制体。
                    // 同时必须直接 break —— 不能再落到底部的 created.Add(e)，
                    // 否则 made[0] 会被加第 2 次（B 组 10172320 会给第 1 个复制体贴两遍谢幕曲）。
                    foreach (var m in made) created.Add(m);
                    e = null;
                    break;
                }
                else if (n.SourceKind == CardSourceKind.CopyOfPrevious)
                {
                    // "Summon a Megalorca. If you're in Overflow, summon 2 instead."
                    // 这句没有卡名，宾语就是上一句召唤的那张卡。
                    // 之前这里没有任何分支，SpawnCard 收到 CardId=0，产出空实体。
                    int prevId = scope.LastSpawnedCardId;
                    // scope 里没有时回退到实体上的持久记录（跨时机第二句跑在新 scope 里）。
                    if (prevId <= 0 && scope.Source.HasValue)
                    {
                        var srcLive0 = _world.GetLive(scope.Source.Value.EntityId, scope.Source.Value.EntrySerial);
                        if (srcLive0 != null) prevId = srcLive0.LastSpawnedCardId;
                    }
                    if (prevId <= 0) break;
                    SpawnAndCollect(prevId, n.ToZone, scope.ResolvePlayer(n.ToOwner), created);
                }
                else if (n.IsCrest)
                {
                    // 纹章走自己的集成点：同名唯一与区域上限都在 GainCrest 里处理，
                    // 而且失败时安静返回 null（不进墓地、不触发事件）。
                    //
                    // 必须把主人卡内嵌的 CrestDef 一并传下去：那才是带 Abilities 的定义。
                    // 只传名字的话，GainCrest 只能现造空壳，纹章于是「拿得到但没有能力」。
                    if (_world is Battle.BattleState bsc)
                    {
                        // "Give yourself and your opponent Crest: Corruption"（10453310）
                        // 解析出的 ToOwner 是 Any —— 必须给**双方各**发一次。
                        // 早先只按 ResolvePlayer(Any) 发一次（落到自己），对手拿不到纹章。
                        if (n.ToOwner == ZoneScope.Any)
                        {
                            for (int pid = 0; pid < 2; pid++)
                            {
                                var one = bsc.GainCrest(n.CardId, n.CardName, pid, n.CrestDef);
                                if (one != null) created.Add(one);
                            }
                            e = created.Count > 0 ? created[^1] : null;
                        }
                        else
                        {
                            e = bsc.GainCrest(n.CardId, n.CardName, scope.ResolvePlayer(n.ToOwner), n.CrestDef);
                        }
                    }
                    else e = null;
                }
                else
                {
                    if (SpawnAndCollect(n.CardId, n.ToZone, scope.ResolvePlayer(n.ToOwner), created) != null)
                    {
                        scope.LastSpawnedCardId = n.CardId;
                        if (scope.Source.HasValue)
                        {
                            var srcLive1 = _world.GetLive(scope.Source.Value.EntityId, scope.Source.Value.EntrySerial);
                            if (srcLive1 != null) srcLive1.LastSpawnedCardId = n.CardId;
                        }
                    }
                }
                // 仅当实体真正落入目标区域时才记入 created，防止满场销毁卡被赋予疾驰/守护（178 号文档 9.1）
                if (e != null && e.Zone == n.ToZone) created.Add(e);
            }
        }
        finally
        {
            if (bsDeckSpawn != null) bsDeckSpawn.EndDeckBatch(deckSpawnOwner);
        }
        // ---- $created 的写入策略 ----
        //
        // 连续两个 SpawnCardNode 来自同一个句子：
        //   "Summon an Enhanced Puppet and Puppet."
        //   "Enhance (7): Give them Storm."
        // 第二个会覆盖第一个的 $created，于是 Give them 只作用到第二只。
        //
        // 判据：上一条指令也是 SpawnCardNode。此时**追加**而不是覆盖。
        var frame = _frames?.Count > 0 ? _frames[^1] : null;
        bool consecutive = frame != null && frame.Ip > 0
                           && frame.Ip - 1 < frame.Code.Count
                           && frame.Code[frame.Ip - 1] is SpawnCardNode;

        if (consecutive)
        {
            var merged = new List<RuntimeEntity>(scope.Read(n.OutSlot).Count);
            foreach (var r in scope.Read(n.OutSlot))
            {
                var prev = _world.GetLive(r.EntityId, r.EntrySerial);
                if (prev != null) merged.Add(prev);
            }
            merged.AddRange(created);
            scope.Bind(n.OutSlot, merged);
        }
        else
        {
            scope.Bind(n.OutSlot, created);
        }

        // 无论单次还是连续召唤，都把当前 $created 槽位同步到源实体上。
        //
        // 早先这段只写在 else 分支里，于是「Summon A and B」的第二只
        // 不会进 LastCreatedRefs —— 后续 "Give them Storm" 少喂一只。
        // 跨能力域的 them/it 回指（Evolve 召唤 -> Super-Evolve 强化）也依赖它。
        if (scope.Source != null && n.OutSlot == TargetSpec.SlotCreated)
        {
            var srcRef = scope.Source.Value;
            var carrier = _world.GetLive(srcRef.EntityId, srcRef.EntrySerial);
            if (carrier != null)
            {
                carrier.LastCreatedRefs.Clear();
                carrier.LastCreatedRefs.AddRange(scope.Read(n.OutSlot));
            }
        }

        // 往牌组生成卡牌后必须洗牌：
        // 「时空掌握者」进化时往牌组洗入 10 张，不洗就全垫在牌库底端。
        if (n.ToZone == ZoneRef.Deck && created.Count > 0 && _world is Battle.BattleState bsDeck)
            bsDeck.ShuffleZone(ZoneRef.Deck, scope.ResolvePlayer(n.ToOwner));

        return false;
    }

    private RuntimeEntity SpawnAndCollect(int cardId, ZoneRef zone, int owner, List<RuntimeEntity> results)
    {
        var extras = zone == ZoneRef.Hand && _world is Battle.BattleState ? new List<RuntimeEntity>() : null;
        var main = extras != null && _world is Battle.BattleState state
            ? state.SpawnCard(cardId, zone, owner, extras)
            : _world.SpawnCard(cardId, zone, owner);
        if (main?.Zone == zone) results.Add(main);
        if (extras != null) results.AddRange(extras);
        return main;
    }

    /// <summary>
    /// 整副牌库替换："Replace your deck with the Apocalypse Deck"。
    ///
    /// 牌组名必须能在 DeckDefTable 里解析；解析不到就抛错。
    /// 这里不静默装空牌库 —— 空牌库会让玩家下一回合直接 DECK_OUT 判负，
    /// 一个"看起来成功"的失败比报错危险得多。
    /// </summary>
    /// <summary>
    /// 把目标的牌库标记为「含胜利的卡牌」。
    ///
    /// 影之诗规则：牌库抽空时判负；若牌库里是胜利的卡牌，该次抽牌改判胜利。
    /// 这不是「把某张卡改成另一张真实卡牌」——胜利卡没有卡号也没有卡面，
    /// 它只是玩家身上的一个状态位，所以不能走 DoTransform。
    /// </summary>
    private bool DoMarkVictoryCard(MarkVictoryCardNode n, VmScope scope)
    {
        int pid = scope.ResolvePlayer(n.Owner);
        _world.SetVictoryCard(pid);
        return false;
    }

    private bool DoReplaceDeck(ReplaceDeckNode n, VmScope scope)
    {
        int pid = scope.ResolvePlayer(n.Owner);
        var cardIds = ((_world as Battle.BattleState)?.DeckDefs ?? DeckDefs).Expand(n.DeckName);
        if (cardIds == null)
            throw new VmFaultException("未定义的具名牌组: [" + n.DeckName + "]");

        _world.ReplaceDeck(pid, n.DeckName, cardIds);
        return false;
    }

    private bool DoEvolve(EvolveNode n, VmFrame frame)
    {
        var rules = (_world as Battle.BattleState)?.Rules ?? _world.Schema.Rules;
        if (n.IsSuperEvolve && !rules.SuperEvolutionEnabled) return false;
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        foreach (var t in targets)
        {
            RecordEffect(t, scope, "进化");
            // 已经进化过的随从不再进化：重复执行 "Evolve this follower"
            // 会无限叠属性（+2/+2 每跑一遍加一次）。
            if (t.IsEvolved) continue;

            t.ApplyEvolution(rules, n.IsSuperEvolve);

            Battle.TurnRunner.BumpEvolutionGauges(_world, t);

            // 超进化同时触发 Evolve 与 Super-Evolve。
            // 且超进化必须把 IsEvolved 也置位——否则「if this follower is evolved」
            // 这类条件在自动超进化后仍然为假。
            // 这是「能力效果自动进化」，不是玩家花 EP/SEP 手动进化。
            // IsManualEvolve = false 让 FlushNextTrigger 跳过 Evolve: / Super-Evolve: 冒号头，
            // 只让 When/Whenever ... evolves 这类事件从句收到事件。
            // 奥义槽依赖「自己随从进化/超进化的次数」，自动进化同样计入。
            var evoKey = _world.Schema.Counter("evolve_count");
            var owner = t.PlayerId;
            _world.WriteCounter(owner, evoKey, _world.ReadCounter(owner, evoKey) + 1);

            _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnEvolve, Subject = EntityRef.From(t), IsManualEvolve = false });
            if (n.IsSuperEvolve)
                _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnSuperEvolve, Subject = EntityRef.From(t), IsManualEvolve = false });
        }

        // 非槽位来源的进化目标要把实际进化到的实体写进 $selected，
        // 后续 "... and give it +1/+1" 才接得上（10564110 索菲娜）。
        // 槽位来源的目标（"evolve them"）不写 —— 那是消费者，不是生产者。
        //
        // 这段曾误粘在 DoRestore 末尾：那会把 $selected 覆写成主战者，
        // 让「先选敌方随从 → 回血 → 对它造成伤害」反手打自己脸上。
        if (n.Target != null && n.Target.SourceKind != TargetSourceKind.Slot && targets.Count > 0)
            scope.Bind(TargetSpec.SlotSelected, targets);

        return false;
    }

    private bool DoTransform(TransformNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        if (targets.Count == 0) return false;

        // 变形源是具体卡名：直接变成该卡
        if (n.IntoCardId > 0)
        {
            foreach (var t in targets) _world.TransformEntity(t, n.IntoCardId);
            int caster = scope.ResolvePlayer(ZoneScope.Self);
            var trKey = _world.Schema.Counter("transform_count");
            _world.WriteCounter(caster, trKey, _world.ReadCounter(caster, trKey) + 1);
            return false;
        }

        // 变形源是目标集合（"into exact copies of random followers in your deck"）
        if (n.CopySource != null)
        {
            var refs = _eval.ResolveRef(n.CopySource, scope);
            if (refs.Count == 0) return false;
            bool anyTransformed = false;
            for (int i = 0; i < targets.Count; i++)
            {
                var src = refs[Math.Min(i, refs.Count - 1)];
                int intoId = src.Snapshot?.CardId ?? 0;
                if (intoId > 0)
                {
                    _world.TransformEntity(targets[i], intoId);
                    anyTransformed = true;
                    // 变身成「复制集合」时要连实时状态一起拷：攻防、进化、关键词。
                    // 只换卡号会变成白板印刷属性（174 号文档 2.3）。
                    var srcLive = _world.GetLive(src.EntityId, src.EntrySerial);
                    if (srcLive != null)
                    {
                        targets[i].Attack = srcLive.Attack;
                        targets[i].Life = srcLive.Life;
                        targets[i].MaxLife = srcLive.MaxLife;
                        targets[i].IsEvolved = srcLive.IsEvolved;
                        targets[i].IsSuperEvolved = srcLive.IsSuperEvolved;
                        targets[i].Keywords.Clear();
                        foreach (var k in srcLive.Keywords) targets[i].Keywords.Add(k);
                    }
                }
            }
            if (anyTransformed)
            {
                int caster = scope.ResolvePlayer(ZoneScope.Self);
                var trKey = _world.Schema.Counter("transform_count");
                _world.WriteCounter(caster, trKey, _world.ReadCounter(caster, trKey) + 1);
            }
            return false;
        }

        // 都没有：交给 Battle 层按 CardName 解析
        return false;
    }

    // ---------- 控制流 ----------

    /// <summary>
    /// 模式分支的子作用域。
    /// "give this follower 3 random abilities from the following" 会把目标写进 GrantTarget，
    /// 每个分支都应看到这个目标，因此先把它绑定到子作用域。
    /// </summary>
    /// <summary>
    /// "未激活" 状态位掩码的计数器键。
    /// 位 i 置位 = 选项 i 已被**这个源实体**激活过。
    /// 放在实体计数器上（不是玩家级计数器）是刻意的：
    /// 场上同时有两张 Slaus 时，各自的激活进度互不干扰。
    /// </summary>
    /// 注意：**不能**存成 static readonly 缓存 —— SymbolId 的 Id 由 GameSchema 分配，
    /// 而世界侧的 GameSchema 与编译期 Lexicon 的 Schema 是两个实例，
    /// 缓存下来的 Id 到了世界里会指到别的计数器上（实测写进去的位掩码读不回来）。
    /// 运行时每次从当前对局的符号表查询。
    private SymbolId<CounterTag> ActivationMaskKey => _world.Schema.Counter("mode_activated_mask");

    /// <summary>
    /// 解析「未激活」状态的持有者 —— 即发动这条能力的那个实体。
    ///
    /// 取 Source 优先、Trigger 兜底：能力由卡自己印制，Source 就是它；
    /// 而 "Whenever an allied amulet is destroyed" 这类事件里 Trigger 是那个护符，
    /// 不能拿它当持有者，否则进度会记到别人的头上。
    /// 两者都没有实体（纯玩家级效果）时返回 null，调用方退化为「每次都算未激活」。
    /// </summary>
    private RuntimeEntity ResolveActivationOwner(VmScope scope)
    {
        var s = scope?.Source;
        var live = s.HasValue ? _world.GetLive(s.Value.EntityId, s.Value.EntrySerial) : null;
        if (live != null) return live;
        var t = scope?.Trigger;
        return t.HasValue ? _world.GetLive(t.Value.EntityId, t.Value.EntrySerial) : null;
    }

    private VmScope DeriveForBranch(BranchModeNode n, VmScope parent)
    {
        var sub = parent.Derive();
        if (n.GrantTarget != null)
        {
            var ents = _eval.Resolve(n.GrantTarget, parent);
            if (ents.Count > 0) sub.Bind(TargetSpec.SlotSelected, ents);
        }
        return sub;
    }

    private bool DoConditional(ConditionalNode n, VmScope scope)
    {
        bool matches = _eval.EvalBool(n.Condition, scope);
        var branch = matches ? n.Then : n.Else;
        // 付款块先完成守卫和扣费，再执行效果。两者共用作用域中的随机值。
        if (matches && branch?.FirstOrDefault() is ModifyCounterNode
            { Op: CounterOp.SpendNecromancy or CounterOp.SpendPlayPoints or CounterOp.SpendEvolutionPoints
                or CounterOp.SpendEarthRite, If: null } payment)
            branch = ExecuteCounterPayment(payment, scope) ? branch.Skip(1).ToArray() : n.Else;
        if (branch != null && branch.Count > 0) PushBody(branch, scope.Derive());
        return false;
    }

    private bool ExecuteCounterPayment(ModifyCounterNode payment, VmScope scope)
    {
        int amount = _eval.EvalNum(payment.Delta, scope);
        int player = scope.ResolvePlayer(payment.Owner);
        var source = scope.Source is { } r ? _world.GetLive(r.EntityId, r.EntrySerial) : null;
        bool paid = payment.Op switch
        {
            CounterOp.SpendPlayPoints => CostExecutor.TrySpendPp(_world, player, amount),
            CounterOp.SpendEvolutionPoints => CostExecutor.TrySpendEp(_world, player, amount),
            CounterOp.SpendEarthRite => CostExecutor.TrySpendEarthRite(_world, player, source, payment.Counter, amount),
            _ => CostExecutor.TrySpendNecromancy(_world, player, source, amount),
        };
        if (!paid) return false;
        _world.EmitEvent(new VmEvent { Kind = CoreEvent.OnCounterChange, Amount = -amount, CounterName = payment.Counter.Name, PlayerId = player });
        return true;
    }

    private bool DoLoop(LoopNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        if (n.Body == null || n.Body.Count == 0) return false;

        // 防死循环：每层循环都有硬上限
        int max = Math.Clamp(n.MaxIterations, 1, 100);

        switch (n.Kind)
        {
            case LoopKind.Times:
            {
                int cnt = Math.Clamp(_eval.EvalNum(n.Count, scope), 0, max);
                for (int i = 0; i < cnt; i++) PushBody(n.Body, scope.Derive());
                return false;
            }
            case LoopKind.ForEach:
            {
                var items = _eval.ResolveRef(n.Collection, scope);
                // 帧栈是后进先出，必须倒序压入才能按「从旧到新」正序结算（174 号文档 四.10）。
                var list = items.Take(max).ToList();
                for (int i = list.Count - 1; i >= 0; i--)
                {
                    var s = scope.Derive();
                    s.BindRefs(TargetSpec.SlotItem, new[] { list[i] });
                    PushBody(n.Body, s);
                }
                return false;
            }
            case LoopKind.RepeatUntil:
            {
                // "Repeat until <条件>"：先跑一次，条件不成立就再跑。
                //
                // 用「条件节点 + 自引用」表达，而不是在这里写 C# 循环：
                // 循环体里的每个原子节点都可能挂起等玩家输入（Choose 目标），
                // 一旦挂起就必须能从中途恢复 —— 那是帧栈的职责，
                // 在 C# 里 for/while 一圈圈跑会把挂起状态丢掉。
                //
                // 终止性由 max（MaxIterations 的夹取值）保证：
                // 每进入一次就少一次机会，到 0 就不再递归。
                int budget = _repeatBudgets.TryGetValue(n, out var b) ? b : max;
                if (budget <= 0) { _repeatBudgets.Remove(n); return false; }

                // 条件已成立：停，并清掉本节点的预算记录。
                if (_eval.EvalBool(n.Until, scope)) { _repeatBudgets.Remove(n); return false; }

                _repeatBudgets[n] = budget - 1;

                // 跑一轮 Body，**并把 n 自己接在末尾** —— 这才构成帧栈级的尾递归。
                //
                // 只压 n.Body 是不够的：DoLoop 返回后主循环会 frame.Ip++ 跨过当前
                // LoopNode，而栈顶的 body 跑完就再也不会回到这里 ——
                // 结果是 Body 只执行 1 次循环就结束，且 _repeatBudgets 永久残留。
                var pass = new List<EffectNode>(n.Body) { n };
                PushBody(pass, scope.Derive());
                return false;
            }
            default:
                throw new VmFaultException("未知循环类型：" + n.Kind);
        }
    }

    /// <summary>RepeatUntil 的剩余次数（按节点实例记账，跨挂起可恢复）。</summary>
    private readonly Dictionary<LoopNode, int> _repeatBudgets = new();

    private bool DoBranch(BranchModeNode n, VmFrame frame)
    {
        var opts = n.Options;
        if (opts == null || opts.Count == 0) return false;
        // 下限允许 0：PickCount 可能是动态值（"发动 Y 个，Y 为此卡费用"），
        // 0 费时钳到 1 会凭空多发动一个能力。
        int pickRaw = _eval.EvalNum(n.PickCount, frame.Scope);
        int pick = Math.Clamp(pickRaw, 0, opts.Count);
        if (pick <= 0) return false;

        // 「Increase the number of Modes you can select by 1」的光环。
        // mode_count 早就在卡面上编译出来了（ActionParser:177），但运行时从没人读。
        // 只对 Choose 生效：Random / Sequence 的取数由卡面自己写死，不是玩家可选数。
        if (n.Kind == ModeDispatchKind.Choose)
        {
            var bonusKey = _world.Schema.Counter("mode_count");
            int bonus = _world.ReadCounter(frame.Scope.ResolvePlayer(frame.Scope.Owner), bonusKey);
            if (bonus > 0) pick = Math.Clamp(pick + bonus, 1, opts.Count);
        }

        switch (n.Kind)
        {
            case ModeDispatchKind.Random:
            {
                var idx = Enumerable.Range(0, opts.Count)
                    .OrderBy(_ => _world.Rng.Next()).Take(pick).ToList();
                // 帧栈后进先出 —— 随机选项同样要倒序压栈
                for (int k = idx.Count - 1; k >= 0; k--)
                    PushBody(opts[idx[k]], DeriveForBranch(n, frame.Scope));
                return false;
            }
            case ModeDispatchKind.Sequence:
                // 「按顺序发动以下 N 个能力」：只取前 N 项按顺序执行。
                // pick == 选项总数时即「Activate all of them instead」，此时全部执行；
                // pick < 总数时（官方卡面「按顺序发动以下1个能力」）只执行前 pick 项。
                // 早先无条件压入全部选项，导致 pick=1 的卡把 3 项全跑了。
                for (int i = pick - 1; i >= 0; i--)
                    PushBody(opts[i], DeriveForBranch(n, frame.Scope));
                return false;

            case ModeDispatchKind.RandomUnused:
            case ModeDispatchKind.SequenceUnused:
            {
                // 「随机 / 按序取一个**尚未激活过**的」。
                // 候选池 = 还没被这个源实体激活过的选项下标。
                // 全部激活过时**什么也不做**（不崩、不重来），这是卡面语义：
                // Slaus 只有 3 项，第 4 个回合没有可激活的了。
                var live = ResolveActivationOwner(frame.Scope);
                var unused = new List<int>();
                for (int i = 0; i < opts.Count; i++)
                {
                    int bit = 1 << i;
                    if (live != null && (_world.ReadEntityCounter(live, ActivationMaskKey) & bit) != 0) continue;
                    unused.Add(i);
                }
                if (unused.Count == 0) return false;

                var chosen = n.Kind == ModeDispatchKind.RandomUnused
                    ? unused.OrderBy(_ => _world.Rng.Next()).Take(pick).ToList()
                    : unused.Take(pick).ToList();

                // 先记账再执行：选项本身可能再触发同一能力（"Destroy this crest"），
                // 后置记账会让它从头再来一遍。
                if (live != null)
                {
                    int mask = _world.ReadEntityCounter(live, ActivationMaskKey);
                    foreach (var i in chosen) mask |= 1 << i;
                    _world.WriteEntityCounter(live, ActivationMaskKey, mask);
                }

                for (int k = chosen.Count - 1; k >= 0; k--)
                    PushBody(opts[chosen[k]], DeriveForBranch(n, frame.Scope));
                return false;
            }

            default:
            {
                // Choose：挂起等玩家。
                //
                // MinSelect 必须等于 MaxSelect：
                //   「Select 2 Modes to activate」要求选满 2 个，
                //   写死 1 会让默认策略只选 1 个，第 2 个模式永远不生效。
                //
                // mode_count 光环已经在上面统一并进 pick 了（本方法开头的 Choose 分支），
                // 这里**绝不能**再读一次 —— 重复累加会让杉那查的 +1 变成 +2。
                // MinSelect 必须等于 MaxSelect：「Select 2 Modes」要求选满 2 个。
                return Block(new PendingChoice
                {
                    Player = frame.Scope.Owner,
                    Kind = ChoiceKind.SelectMode,
                    Candidates = Enumerable.Range(0, opts.Count).ToList(),
                    MinSelect = pick,
                    MaxSelect = pick,
                    Slot = "$mode",
                    Prompt = "请选择模式",
                });
            }
        }
    }

    // ---------- 授予 / 复刻 / 宏 ----------

    private bool DoGrant(GrantAbilityNode n, VmFrame frame)
    {
        var scope = frame.Scope;
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;
        // Duration 必须一起传：不传就等于永久授予，
        // 「本回合赋予某能力」到了下回合依然生效。
        if (n.Granted == null) return false;
        var granted = n.Granted.NewGrantedInstance();
        granted.GrantKey = n.UniqueKey;
        foreach (var t in targets)
        {
            if (!string.IsNullOrWhiteSpace(n.UniqueKey) && (_world is Battle.BattleState battle
                ? battle.HasGrantKey(t, n.UniqueKey)
                : _world.GrantedAbilities.Any(g => g.e == t
                    && string.Equals(g.ab?.GrantKey, n.UniqueKey, StringComparison.OrdinalIgnoreCase)
                    && !t.IsAbilityLost(g.ab)))) continue;
            RecordEffect(t, scope, "赋予能力");
            _world.GrantAbility(t, granted, n.Duration, scope.Controller);
        }
        return false;
    }

    /// <summary>
    /// 从外部卡池检索并生成。
    ///
    /// 关键点：**复用现成的布尔求值器**。候选卡的属性（费用/攻击/兵种/职业/关键词）
    /// 用一个临时探针实体喂给 EvalBool，于是「发现一张费用 ≤3 的机械随从」
    /// 这类条件不需要任何新语法、任何新求值逻辑。
    /// </summary>
    private void SpawnFromPool(SpawnCardNode n, VmScope scope, int pickCount, List<RuntimeEntity> created)
    {
        // 若 Where 里显式指定了 HasPackExpr（具体卡包范围），自动从全量总表取底座 ——
        // 这样哪怕指定的卡包没勾进当前卡池，只要装在硬盘上就能发现出来。
        bool chaos = (n.CopyFrom != null && n.CopyFrom.Zone == ZoneRef.GlobalPool)
                     || ContainsPackFilter(n.CopyFrom?.Where);
        var owner = scope.ResolvePlayer(n.ToOwner);

        var candidates = new List<CardDef>();
        if (_world is Battle.BattleState bst)
        {
            // 126 轮起 EnumerateDiscoverPool 已不再走混沌发现（放弃跨池）。
            // 但 **显式 pack: 点名**是另一回事：创作者明确写了 "pack.b:..."，
            // 该卡只要装在硬盘上就应该能被发现 —— 这不是混沌随机，是有意引用。
            IEnumerable<CardDef> pool = chaos && bst.Pool?.Catalog != null
                ? bst.Pool.Catalog.EnumerateChaosDiscoverPool(includeTokens: false)
                : bst.EnumerateDiscoverPool(chaos, includeTokens: false);
            foreach (var def in pool)
            {
                if (def == null) continue;
                if (def.Kind is not (CardKind.Follower or CardKind.Spell or CardKind.Amulet)) continue;
                candidates.Add(def);
            }
        }

        // 条件过滤：纯内存探针，$item 与 $self 都绑到它身上。
        if (n.CopyFrom?.Where != null
            && !(n.CopyFrom.Where is ConstBoolExpr cbTrue && cbTrue.Value)
            && candidates.Count > 0)
        {
            var filtered = new List<CardDef>();
            foreach (var def in candidates)
            {
                var probe = new RuntimeEntity
                {
                    EntityId = -1, EntrySerial = 1, Def = def, PlayerId = owner,
                    Zone = ZoneRef.None,
                    Attack = def.BaseAttack, Life = def.BaseLife, MaxLife = def.BaseLife,
                    Cost = def.BaseCost,
                };
                foreach (var tr in def.Traits ?? Array.Empty<SymbolId<TraitTag>>()) probe.Traits.Add(tr);
                if (_world is Battle.BattleState bsMount) bsMount.MountInnateProperties(probe);

                var sub = scope.Derive();
                var probeRef = new[] { EntityRef.From(probe) };
                sub.BindRefs(TargetSpec.SlotItem, probeRef);
                sub.BindRefs(TargetSpec.SlotSelf, probeRef);
                if (_eval.EvalBool(n.CopyFrom.Where, sub)) filtered.Add(def);
            }
            candidates = filtered;
        }

        if (candidates.Count == 0) return;

        bool chooseMode = n.CopyFrom != null && n.CopyFrom.Mode == SelectMode.Choose;
        if (!chooseMode)
        {
            // 随机生成 Y 张
            for (int i = 0; i < pickCount; i++)
            {
                var pick = candidates[_world.Rng.Next(candidates.Count)];
                var made = SpawnAndCollect(pick.CardId, n.ToZone, owner, created);
                if (made != null && made.Zone == n.ToZone)
                    scope.LastSpawnedCardId = pick.CardId;
            }
            return;
        }

        // 发现模式：不放回抽样 X 张（1~5），玩家从中选 Y 张。
        int rawOffer = n.OfferCountExpr != null ? _eval.EvalNum(n.OfferCountExpr, scope) : n.OfferCount;
        int offerX = Math.Clamp(rawOffer > 0 ? rawOffer : 3, 1, 5);
        int actualOffer = Math.Min(offerX, candidates.Count);
        int actualPick = Math.Clamp(pickCount, 1, Math.Max(1, actualOffer));

        var shuffled = candidates.OrderBy(_ => _world.Rng.Next()).Take(actualOffer).ToList();
        var ids = shuffled.Select(c => c.CardId).ToList();

        var slot = string.IsNullOrEmpty(n.OutSlot) ? TargetSpec.SlotCreated : n.OutSlot;
        Block(new PendingChoice
        {
            Kind = ChoiceKind.DiscoverCard,
            Player = scope.Owner,
            Candidates = ids,
            MinSelect = actualPick,
            MaxSelect = actualPick,
            Slot = slot,
            Prompt = "discover|" + (int)n.ToZone + "|" + owner,
        });
    }

    /// <summary>Where 里是否显式指定了卡包范围。</summary>
    private static bool ContainsPackFilter(BoolExpr e) => e switch
    {
        HasPackExpr => true,
        AndExpr a => a.Items.Any(ContainsPackFilter),
        OrExpr o => o.Items.Any(ContainsPackFilter),
        NotExpr nt => ContainsPackFilter(nt.Inner),
        _ => false,
    };

    /// <summary>给资源计数器挂载能力（faith 等）。</summary>
    private bool DoGrantCounter(GrantCounterAbilityNode n, VmScope scope)
    {
        _world.GrantCounterAbility(scope.ResolvePlayer(n.Owner), n.Counter, n.Granted);

        // 挂上去的是**常驻修正**（如 "Increase the number of Modes you can select by 1."）时，
        // 它不会再有第二次触发机会 —— 只登记进表就永远不会执行。
        // 常驻修正的语义就是「立刻生效并一直生效」，所以这里当场跑一遍它的 Body。
        //
        // 例：Sham-Nacha 扣 10 信仰后给信仰挂这条，玩家的 mode_count 应当立即 +1，
        // 否则「信仰满 10 之后可以多选一个模式」永远不成立。
        if (n.Granted?.Trigger != null
            && n.Granted.Trigger.Event == CoreEvent.PassiveAura
            && n.Granted.Body != null && n.Granted.Body.Count > 0)
            PushBody(n.Granted.Body, scope.Derive());
        return false;
    }

    private bool DoInvoke(InvokeAbilityNode n, VmScope scope, VmFrame frame)
    {
        // 必须走 ResolveOrBlock：目标的选法可能是 Choose（「启动 1 个己方护符」），
        // 直接调 _eval.Resolve 在 Choose 模式下返回空列表 ——
        // 既不弹选择框、也不复刻任何东西，表现为「这张卡什么都没做」。
        var targets = ResolveOrBlock(NormalizeZoneWhere(n.Target), scope, TargetSpec.SlotSelected, frame);
        if (targets == null) return true;      // 已挂起，等待玩家选目标
        if (n.Event == CoreEvent.OnDestroy)
        {
            foreach (var target in targets.AsEnumerable().Reverse()) InvokeLastWords(target, scope);
            return false;
        }
        foreach (var t in targets.AsEnumerable().Reverse())
        {
            bool isOtherTargetFanfare = n.Event == CoreEvent.OnPlay
                && scope.Source is { } callerRef && callerRef.EntityId != t.EntityId;
            if (isOtherTargetFanfare && t.Def?.PlayVariants?.Count > 0) continue;

            // 与复制和夺取共用有效能力的查询，包含运行时授予并尊重沉默。
            foreach (var ab in SelfTriggeredAbilities(t, n.Event).Reverse())
            {
                // 防自递归：复刻同卡号的自身能力会无限压栈直到熔断。
                if (ReferenceEquals(ab, frame?.Ability) || IsFanfareSuppressed(t, ab)) continue;
                if (isOtherTargetFanfare)
                {
                    if (ab.Costs?.Any(c => c.Kind == CostKind.UsePp
                        && string.Equals(c.Label, "enhance", StringComparison.OrdinalIgnoreCase)) == true) continue;
                    if (ContainsManualChoiceForInvoke(ab.Body)) continue;
                    var invocation = new VmEvent
                    {
                        Kind = CoreEvent.OnPlay, PlayerId = t.PlayerId,
                        Subject = EntityRef.From(t), IsDirectInvocation = true,
                    };
                    var activation = TriggerScope(invocation, t, ab, null);
                    activation.AllowSelectionHistoryFallback = false;
                    bool granted = _world.GrantedAbilities.Any(g => g.e == t && ReferenceEquals(g.ab, ab));
                    PushBody(ab.Body, activation, t, ab, pendingActivation: true, requiresGrantedAbility: granted);
                    continue;
                }

                // 子作用域必须把 Source 与 $self 指向**被复刻的那个实体**：
                // 「启动 $selected 里的护符」时，护符能力里的 $self 应当是护符自己，
                // 而不是施法的那张卡。
                var sub = scope.Derive(t.PlayerId);
                sub.Source = sub.Trigger = EntityRef.From(t);
                sub.SourceAbility = ab;
                sub.SourceAura = null;
                sub.Bind(TargetSpec.SlotSelf, new[] { t });
                if (ab.Condition != null && ab.Condition is not ConstBoolExpr { Value: true } && !_eval.EvalBool(ab.Condition, sub))
                    continue;
                PushBody(ab.Body, sub, t, ab);
            }
        }
        return false;
    }

    private static bool ContainsManualChoiceForInvoke(IReadOnlyList<EffectNode> body)
    {
        if (body == null) return false;
        foreach (var node in body)
        {
            if (Battle.PreChoiceInspector.ChooseTargetOf(node)?.Mode == SelectMode.Choose) return true;
            switch (node)
            {
                case BranchModeNode bm when bm.Kind == ModeDispatchKind.Choose || bm.Options?.Any(ContainsManualChoiceForInvoke) == true:
                case SpawnCardNode sp when sp.CopyFrom?.Mode == SelectMode.Choose
                    || sp.SourceKind == CardSourceKind.PoolQuery && (sp.OfferCountExpr != null || sp.OfferCount > 1):
                case BurialRiteNode:
                case MergeBoardNode { Partner.Mode: SelectMode.Choose }:
                case MountPilotNode { Pilot.Mode: SelectMode.Choose }:
                    return true;
                case ConditionalNode c when ContainsManualChoiceForInvoke(c.Then) || ContainsManualChoiceForInvoke(c.Else):
                    return true;
                case LoopNode l when ContainsManualChoiceForInvoke(l.Body):
                    return true;
            }
        }
        return false;
    }

    private void InvokeLastWords(RuntimeEntity target, VmScope caller)
    {
        if (target.Zone != ZoneRef.Board || target.IsSilenced) return;
        var battle = _world as Battle.BattleState;
        if (battle?.IsImmuneToEffectFrom(target, caller.Source) == true) return;

        var local = new VmEvent
        {
            Kind = CoreEvent.OnDestroy,
            Subject = EntityRef.From(target),
            PlayerId = target.PlayerId,
            IsDirectInvocation = true,
        };
        var printed = target.LastWordsRemoved ? Array.Empty<AbilityDef>() : target.Def?.Abilities ?? Array.Empty<AbilityDef>();
        var candidates = printed.Select(a => (Ability: a, Granted: false, Aura: (AuraGrantSource?)null))
            .Concat(_world.GrantedAbilities.Where(g => g.e == target)
                .Select(g => (Ability: g.ab, Granted: true, Aura: (AuraGrantSource?)null)));
        if (battle != null)
            candidates = candidates.Concat(battle.AuraGrantedAbilities(target, CoreEvent.OnDestroy)
                .Select(g => (Ability: g.Ability, Granted: false, Aura: (AuraGrantSource?)g.Source)));

        foreach (var (ability, granted, aura) in candidates.Reverse())
        {
            if (ability?.IsOwnLastWords != true || target.IsAbilityLost(ability, aura)) continue;
            if (_frames.Any(f => !f.PendingActivation && f.OwnerEntity == target && ReferenceEquals(f.Ability, ability)
                                 && f.AuraSource == aura)) continue;
            var activation = TriggerScope(local, target, ability, aura);
            activation.AllowSelectionHistoryFallback = false;
            PushBody(ability.Body, activation, target, ability, pendingActivation: true,
                requiresGrantedAbility: granted, auraSource: aura);
        }
    }

    /// <summary>
    /// 宏展开。
    ///
    /// 未实现的宏必须报错，不能静默跳过 ——
    /// 静默跳过意味着一张卡的能力在实战中凭空消失，而且没有任何痕迹。
    /// </summary>
    private bool DoMacro(MacroNode n, VmScope scope)
    {
        var args = n.Args?.Select(a => _eval.EvalNum(a, scope)).ToList() ?? new List<int>();
        var body = _world.ExpandMacro(n.Macro, args, scope);

        if (body == null || body.Count == 0)
            throw new VmFaultException("机制宏未实现：" + n.Macro.Name + "（展开结果为空，效果会凭空消失）");

        PushBody(body, scope.Derive());
        return false;
    }
}
````

## `game/src/KernelV3/Vm/VmEval.cs`

````csharp
using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.KernelV3.Vm;

// ============================================================================
// 求值器 —— 把 AST 的表达式树跑成具体值
//
// 三个求值入口：
//   EvalNum   : NumExpr  → int
//   EvalBool  : BoolExpr → bool
//   Resolve   : TargetSpec → List<RuntimeEntity>（活体）
//   ResolveRef: TargetSpec → List<EntityRef>（含快照，用于复制/读属性）
// ============================================================================

public sealed class VmEval
{
    private readonly IVmWorld _world;

    private readonly bool _useStoredCosts;

    public VmEval(IVmWorld world, bool useStoredCosts = false)
    {
        _world = world;
        _useStoredCosts = useStoredCosts;
    }

    private int CostOf(RuntimeEntity entity) => _useStoredCosts ? Math.Max(0, entity.Cost) : _world.EffectiveCost(entity);
    private Random Rng => _useStoredCosts ? throw new VmFaultException("常驻费用修正不能使用随机取值") : _world.Rng;

    // ---------- 数值求值 ----------

    public int EvalNum(NumExpr e, VmScope scope)
    {
        if (e == null) return 0;
        switch (e.Op)
        {
            case NumOp.Const:
                return e.Value;

            case NumOp.EventAmount:
                return scope?.Event?.Amount ?? 0;
            case NumOp.EventSecondaryAmount:
                return scope?.Event?.SecondaryAmount ?? 0;

            case NumOp.RandomRange:
            {
                // 同一次结算内锁定：X 被引用三次也只掷一次骰。
                // 缓存键是 (scope, RollId) —— scope 对应「这一次能力结算」，
                // RollId 区分 X / Y / Z。
                int min = e.Value;
                int max = e.Args != null && e.Args.Count > 0 ? EvalNum(e.Args[0], scope) : min;
                if (max < min) max = min;

                if (!_rolls.TryGetValue(scope, out var bag))
                {
                    bag = new Dictionary<int, int>();
                    _rolls[scope] = bag;
                }
                if (!bag.TryGetValue(e.RollId, out int rolled))
                {
                    rolled = Rng.Next(min, max + 1);
                    bag[e.RollId] = rolled;
                }
                return rolled;
            }

            case NumOp.Property:
            {
                var t = e.Of ?? TargetSpec.Self;
                // 活体优先：刚被 +0/+1 的随从要读到**当前**生命值，而不是绑定时的快照；
                // 实体已离场/死亡时才回落快照（LKI）。与 RefStat 的口径保持一致。
                var refsP = ResolveRef(t, scope);
                if (refsP.Count > 0) return RefStat(refsP[0], e.Stat);
                var ents = Resolve(t, scope);
                if (ents.Count == 0) return 0;
                return ReadStat(ents[0], e.Stat);
            }

            case NumOp.Count:
            {
                var t = e.Of ?? TargetSpec.Self;
                // 必须用 ResolveRef（含历史快照），不能用 Resolve（只认当前活体）：
                // 「本局入场过的 N 张同名卡」「本局被破坏的 N 张」这些候选
                // 在事件到达时早已离场或死亡，GetLive 必然返回 null，
                // 用 Resolve 计数会恒为 0 —— 条件永久为假。
                // <Kind> 修饰词必须归一化成 $item：编译期会把它提权成 HasKindExpr(Of=$self)，
                // 不归一化它读的是事件源/施法者的卡种（对 Spell/Amulet 恒 false）→ 计数恒 0。
                return ResolveRef(CardVm.NormalizeZoneWhere(t), scope).Count;
            }

            case NumOp.Sum:
            case NumOp.ExtremeOf:
            {
                var t = e.Of ?? TargetSpec.Self;
                // 必须走 ResolveRef（= 引用池），不能用 Resolve（= 活体池）。
                //
                // Resolve 只返回当前在场的活体（GetLive），而
                // "... destroyed this turn" 这类历史快照里的实体早已离场，
                // GetLive 一律返回 null —— 求和恒为 0（90034120 式神·贵人）。
                // 同 Count：<Kind> 修饰词要归一化成 $item，否则卡种过滤读的是事件源。
                var pool = ResolveRef(CardVm.NormalizeZoneWhere(t), scope);

                // "the sum of the 3 highest base costs"：先按 Sort 排好，再取前 TopN 项。
                // ResolveRef 已经应用过 Sort / SortDescending，这里只需要截断。
                if (t.TopN > 0 && pool.Count > t.TopN)
                    pool = pool.Take(t.TopN).ToList();

                var values = pool.Select(r => RefStat(r, e.Stat));
                if (e.Op == NumOp.Sum) return values.Sum();
                return pool.Count == 0 ? 0 : e.TakeMax ? values.Max() : values.Min();
            }

            case NumOp.Arith:
            {
                if (e.Args == null || e.Args.Count == 0) return 0;
                int acc = EvalNum(e.Args[0], scope);
                for (int i = 1; i < e.Args.Count; i++)
                {
                    int v = EvalNum(e.Args[i], scope);
                    acc = e.Arith switch
                    {
                        ArithOp.Add => acc + v,
                        ArithOp.Sub => acc - v,
                        ArithOp.Mul => acc * v,
                        ArithOp.Div => v == 0
                            ? throw new VmFaultException("表达式除以 0")
                            : acc / v,
                        ArithOp.Mod => v == 0
                            ? throw new VmFaultException("表达式对 0 取模")
                            : acc % v,
                        _ => acc,
                    };
                }
                return acc;
            }

            case NumOp.Cond:
                return EvalBool(e.Cond, scope)
                    ? EvalNum(e.Then, scope)
                    : EvalNum(e.Else, scope);

            case NumOp.Extreme:
            {
                if (e.Args == null || e.Args.Count == 0) return 0;
                var vals = e.Args.Select(a => EvalNum(a, scope)).ToList();
                return e.TakeMax ? vals.Max() : vals.Min();
            }

            case NumOp.Clamp:
            {
                if (e.Args == null || e.Args.Count < 3) return 0;
                int v = EvalNum(e.Args[0], scope);
                int lo = EvalNum(e.Args[1], scope);
                int hi = EvalNum(e.Args[2], scope);
                return Math.Clamp(v, lo, hi);
            }

            case NumOp.Counter:
                if (e.Of != null)
                {
                    if (e.Of.SourceKind == TargetSourceKind.Slot)
                    {
                        var slotRefs = ResolveRef(e.Of, scope);
                        if (slotRefs.Count == 0) return 0;
                        var r0 = slotRefs[0];
                        var live0 = RefLive(r0);
                        if (live0 != null && live0.Zone != ZoneRef.Leader)
                            return _world.ReadEntityCounter(live0, e.Counter);
                        if (r0.Snapshot?.Counters != null && r0.Snapshot.Counters.TryGetValue(e.Counter, out var snapCtr))
                            return snapCtr;
                        if (live0 != null && live0.Zone == ZoneRef.Leader)
                            return _world.ReadCounter(live0.PlayerId, e.Counter);
                        return 0;
                    }
                    if (e.Of.Owner != ZoneScope.Self && e.Of.Owner != ZoneScope.Opponent)
                        throw new VmFaultException(
                            "计数器读取的取值玩家必须是 Self 或 Opponent，实际 " + e.Of.Owner);
                    return _world.ReadCounter(scope.ResolvePlayer(e.Of.Owner), e.Counter);
                }
                if (e.Counter.Name == "spellboost"
                    && scope?.Event is { Kind: CoreEvent.OnSpellboost, SecondaryAmount: > 0 } sbEv
                    && sbEv.Subject is { } sbSubj && scope.Source is { } srcForSb && sbSubj.EntityId == srcForSb.EntityId)
                {
                    return sbEv.SecondaryAmount;
                }
                // 奥义和连结爆发各自保存卡片提前的回合数，读取时再加上当前的己方回合数。
                if (e.Counter.Name is "skybound_gauge" or "union_burst_gauge")
                {
                    var source = scope.Source is { } reference ? _world.GetLive(reference.EntityId, reference.EntrySerial) : null;
                    int bonus = _world.ReadEntityCounter(source, e.Counter);
                    int turnNum = (_world as Battle.BattleState)?.PlayerTurnNumber(scope.Controller) ?? 0;
                    return turnNum + bonus;
                }
                if (e.Counter.Name is "spellboost" or "countdown" or "fuse_count" or "fuse_cost" or "fuse_kinds")
                {
                    var itemRefs = scope.Read(TargetSpec.SlotItem);
                    if (itemRefs.Count > 0)
                    {
                        var ir = itemRefs[0];
                        var liveItem = RefLive(ir);
                        if (liveItem != null) return _world.ReadEntityCounter(liveItem, e.Counter);
                        if (ir.Snapshot?.Counters != null && ir.Snapshot.Counters.TryGetValue(e.Counter, out var icv))
                            return icv;
                        return 0;
                    }
                }
                // 奥义槽以外的计数器：先查事件源实体自己身上的，没有才退回玩家级。
                if (scope.Source != null)
                {
                    var src = _world.GetLive(scope.Source.Value.EntityId, scope.Source.Value.EntrySerial);
                    if (src != null && src.Counters.TryGetValue(e.Counter, out var ev2))
                        return ev2;
                    if (scope.Source.Value.Snapshot?.Counters != null
                        && scope.Source.Value.Snapshot.Counters.TryGetValue(e.Counter, out var snapEv2))
                        return snapEv2;
                }
                return _world.ReadCounter(scope.ResolvePlayer(scope.Owner), e.Counter);

            case NumOp.DistinctCount:
            {
                var t = e.Of ?? TargetSpec.Self;
                // 同 NumOp.Count：历史池里的候选没有活体，必须走引用池。
                // 同 Count：先归一化 <Kind>，否则卡种过滤读的是事件源。
                var refsD = ResolveRef(CardVm.NormalizeZoneWhere(t), scope);
                if (e.Stat != StatKey.None)
                    return refsD.Select(r => RefStat(r, e.Stat)).Distinct().Count();
                return refsD
                    .Select(r =>
                    {
                        var def = RefDef(r);
                        var name = (def?.Name ?? r.Snapshot?.Name)?.Trim();
                        var id = def?.CardId ?? r.Snapshot?.CardId ?? 0;
                        return string.IsNullOrEmpty(name) ? (Name: "", CardId: id) : (Name: name, CardId: 0);
                    })
                    .Where(key => key.Name.Length != 0 || key.CardId != 0)
                    .Distinct()
                    .Count();
            }

            case NumOp.MaxGroupSize:
            {
                var t = e.Of ?? TargetSpec.Self;
                // 同 Count：先归一化 <Kind>，否则卡种过滤读的是事件源。
                // 并且走引用池（含已离场的历史卡），与 Count/Sum 口径一致；
                // 早先走活体池，跨回合的「同费卡分组」统计会漏掉已离场的卡。
                var refs = ResolveRef(CardVm.NormalizeZoneWhere(t), scope);
                var groups = refs.GroupBy(r => RefStat(r, StatKey.Cost)).Select(g => g.Count()).ToList();
                return groups.Count > 0 ? groups.Max() : 0;
            }

            case NumOp.SplitOf:
                return GetSplitPart(scope, e.Counter, e.Value, e.SplitCount);

            default:
                throw new VmFaultException("未知的数值运算: " + e.Op);
        }
    }

    // ---------- 布尔求值 ----------

    public bool EvalBool(BoolExpr e, VmScope scope)
    {
        if (e == null) return true;
        switch (e)
        {
            case ConstBoolExpr c: return c.Value;
            case AndExpr a: return a.Items.All(x => EvalBool(x, scope));
            case OrExpr o: return o.Items.Any(x => EvalBool(x, scope));
            case NotExpr n: return !EvalBool(n.Inner, scope);

            case CompareExpr c:
            {
                if (c.Left is NumExpr { Op: NumOp.Property, Stat: StatKey.BaseCardId } bp
                    && (c.Op == CompareOp.Eq || c.Op == CompareOp.Ne))
                {
                    int wantId = EvalNum(c.Right, scope);
                    var refs = ResolveRef(bp.Of ?? TargetSpec.Item, scope);
                    bool matched = refs.Any(r =>
                    {
                        var d = RefDef(r);
                        return d != null && d.IsTreatedAs(wantId);
                    });
                    return c.Op == CompareOp.Eq ? matched : !matched;
                }
                int l = EvalNum(c.Left, scope);
                int r = EvalNum(c.Right, scope);
                return Compare(l, c.Op, r);
            }

            case ExistsExpr ex:
            {
                // 存在性判断同样要看得见历史池。
                int n = ResolveRef(ex.Target, scope).Count;
                return Compare(n, ex.Op, EvalNum(ex.Count, scope));
            }

            // 属性谓词一律走引用池而不是活体池：
            // 历史池（墓地 / 本局被破坏）里的候选没有活体，只查活体会让
            // 「被破坏的随从里攻击力最高的那个」这类条件全部恒假。
            // 取值规则：活体优先，离场退回快照。
            case HasKeywordExpr hk:
            {
                var t = hk.Of ?? TargetSpec.Self;
                return ResolveRef(t, scope).Any(r => RefHasKeyword(r, hk.Keyword));
            }

            case GainedKeywordExpr gain:
                return scope.Event is { Kind: CoreEvent.OnKeywordModified, SecondaryAmount: 1 } change
                    && string.Equals(change.CounterName, gain.Keyword.Name, StringComparison.OrdinalIgnoreCase);
            case HasAccelerateExpr ha:
                return ResolveRef(ha.Of ?? TargetSpec.Self, scope).Any(r => RefDef(r)?.AccelerateDefs.Count > 0);

            case HasFanfareExpr hf:
                return ResolveRef(hf.Of ?? TargetSpec.Self, scope).Any(r =>
                    RefDef(r)?.Abilities?.Any(a => a?.Trigger is { Event: CoreEvent.OnPlay, IsFanfare: true }) == true);

            case HasStateExpr hs:
            {
                var t = hs.Of ?? TargetSpec.Self;
                return ResolveRef(t, scope).Any(r => RefMatchState(r, hs.State));
            }

            case HasTraitExpr ht:
            {
                var t = ht.Of ?? TargetSpec.Self;
                return ResolveRef(t, scope).Any(r => RefHasTrait(r, ht.Trait));
            }

            case HasCardNameExpr hcn:
            {
                // CardId == 0 且 CardName 为空时，Of 是「参照槽位」——
                // 判断 $item 是否与那个槽位里的实体**同名**。
                //   "Banish all enemy copies of it from the field"（10334110）
                if (hcn.CardId == 0 && string.IsNullOrEmpty(hcn.CardName) && hcn.Of != null)
                {
                    var refTargets = ResolveRef(hcn.Of, scope);
                    if (refTargets.Count == 0) return false;
                    int wantId = RefDef(refTargets[0])?.CardId ?? (refTargets[0].Snapshot?.CardId ?? 0);
                    if (wantId <= 0) return false;
                    return ResolveRef(TargetSpec.Item, scope).Any(r =>
                        (RefDef(r)?.CardId ?? (r.Snapshot?.CardId ?? 0)) == wantId);
                }

                var t = hcn.Of ?? TargetSpec.Item;
                return ResolveRef(t, scope).Any(r =>
                {
                    var d = RefDef(r);
                    if (d == null) return false;
                    // 纹章生成时 CardId 被改写成 400xxxxxx 合成号，原卡号存在 ArtCardId 里，
                    // 只比 CardId 会让 `where named #10444110` 查不到纹章（175 号第二部分 4-2）。
                    if (hcn.CardId > 0 && d.IsTreatedAs(hcn.CardId)) return true;
                    // 中英文名都要比：编译产物里 CardName 可能是英文，
                    // 而 CardDef.Name 走的是本地化名 / NameChs 是简中（174 号文档 12）。
                    return !string.IsNullOrEmpty(hcn.CardName)
                           && (string.Equals(d.Name, hcn.CardName, StringComparison.OrdinalIgnoreCase)
                               || string.Equals(d.NameChs, hcn.CardName, StringComparison.OrdinalIgnoreCase));
                });
            }
            case HasPackExpr hp:
            {
                var t = hp.Of ?? TargetSpec.Self;
                // PackId 允许用 '|' 分隔多个卡包（"official-sv|diy-mecha"）。
                var allowed = (hp.PackId ?? "").Split('|', StringSplitOptions.RemoveEmptyEntries);
                return ResolveRef(t, scope).Any(r =>
                {
                    var pack = RefDef(r)?.PackId ?? "";
                    return allowed.Any(x => string.Equals(pack, x.Trim(), StringComparison.OrdinalIgnoreCase));
                });
            }

            case SharesTraitExpr st:
            {
                var refTargets = ResolveRef(st.Reference ?? TargetSpec.Previous, scope);
                if (refTargets.Count == 0) return false;
                var refTraits = new HashSet<SymbolId<TraitTag>>();
                foreach (var rr in refTargets)
                {
                    var liveR = RefLive(rr);
                    if (liveR != null) refTraits.UnionWith(liveR.Traits);
                    else if (rr.Snapshot?.Traits != null) refTraits.UnionWith(rr.Snapshot.Traits);
                    else if (rr.Snapshot?.Def?.Traits != null) refTraits.UnionWith(rr.Snapshot.Def.Traits);
                }
                if (refTraits.Count == 0) return false;
                var subjectSpec = st.Of ?? TargetSpec.Item;
                return ResolveRef(subjectSpec, scope).Any(r => refTraits.Any(tr => RefHasTrait(r, tr)));
            }

            case HasClanExpr hc:
            {
                var t = hc.Of ?? TargetSpec.Self;

                // ① 「本职业」：读我方主战者的职业，未设则回退到来源卡。
                if (hc.IsSelfClan)
                {
                    int myPid = scope.ResolvePlayer(Core.ZoneScope.Self);
                    var leader = _world.EnumerateZone(Core.ZoneRef.Leader, myPid).FirstOrDefault();
                    var myClan = (leader != null && leader.Clan.IsValid)
                        ? leader.Clan
                        : (scope.Source != null
                            ? RefClan(scope.Source.Value)
                            : Core.SymbolId<Core.ClanTag>.Invalid);
                    if (!myClan.IsValid) return false;
                    return ResolveRef(t, scope).Any(r => RefClan(r).Id == myClan.Id);
                }

                // ② 多职业区间（"Swordcraft|Runecraft"）
                if (hc.Clans != null && hc.Clans.Count > 0)
                {
                    var want = hc.Clans;
                    return ResolveRef(t, scope).Any(r =>
                    {
                        var c = RefClan(r);
                        return c.IsValid && want.Any(x => x.Id == c.Id);
                    });
                }

                // ③ 单一固定职业
                return hc.Clan.IsValid && ResolveRef(t, scope).Any(r => RefClan(r).Id == hc.Clan.Id);
            }

            case HasKindExpr hk:
            {
                var t = hk.Of ?? TargetSpec.Self;
                return ResolveRef(t, scope).Any(r => RefKind(r) == hk.Kind);
            }

            case SameEntityExpr same:
            {
                var reference = new TargetSpec { SourceKind = TargetSourceKind.Slot, Slot = same.Slot };
                var ids = ResolveRef(reference, scope).Select(r => r.EntityId).ToHashSet();
                return ids.Count > 0 && ResolveRef(same.Of ?? TargetSpec.Item, scope).Any(r => ids.Contains(r.EntityId));
            }

            case NotSameEntityExpr ne:
            {
                var t = ne.Of ?? TargetSpec.Item;
                // 同样必须用引用池：这句 other 通常就是在过滤历史池里的候选
                // （"... copies of X have entered the field this match"），
                // 用活体池会把已经离场的候选全部算成「不存在」，过滤恒 true。
                var ents = ResolveRef(t, scope);
                // 排除槽位可能是「待定」的（见 TargetSpec.SlotExcludeTriggerOrSelf）：
                // 编译期说不出这句 other 落在触发上下文还是普通动作上下文，
                // 只有执行时才知道。判据是本次作用域有没有绑定事件主体。
                //   触发上下文（scope.Trigger 非空）→ 排除事件主体；
                //   普通动作上下文（scope.Trigger 为空）→ 退回 $self。
                // 为什么不在编译期定死：同一条效果文本在两种上下文里都会被用到，
                // 而 TargetParser 拿到 DefaultPronounSlot=$trigger 只说明「本句位于触发器从句下」，
                // 真正的事件主体属于运行期事实。
                var slot = ne.ExcludeSlot == TargetSpec.SlotExcludeTriggerOrSelf
                    ? (scope.Trigger != null ? TargetSpec.SlotTrigger : TargetSpec.SlotSelf)
                    : ne.ExcludeSlot;
                // 必须走 ResolveRef 而不是 scope.Read：寄存器里通常没有这两枚锚点
                // （CardVm 只设了 scope.Source / scope.Trigger 两个属性），
                // ResolveRef 的槽位分支才带「$self 回退 Source / $trigger 回退 Trigger」
                // —— 直接 Read 会拿到空集合，于是 "other" 静默退化成「不排除任何人」。
                var excluded = ResolveRef(new TargetSpec
                {
                    SourceKind = TargetSourceKind.Slot,
                    Slot = slot,
                    Mode = Core.SelectMode.All,
                }, scope);
                if (excluded.Count == 0) return ents.Count > 0;
                // 入场历史以一次进场为单位，只排除当前入场，保留同一张牌之前的入场记录。
                return ents.Any(x => !excluded.Any(ex => ex.EntityId == x.EntityId
                    && (!x.IsBoardEntrySnapshot || ex.EntrySerial == x.EntrySerial)));
            }

            case DeckRuleExpr dr:
                return _world.CheckDeckRule(scope.ResolvePlayer(dr.Owner), dr.Rule);

            case IsPreviousExpr ip:
                return scope.Read(ip.Slot).Count > 0;

            default:
                throw new VmFaultException("未知的布尔运算: " + e.GetType().Name);
        }
    }

    private static bool Compare(int l, CompareOp op, int r) => op switch
    {
        CompareOp.Eq => l == r,
        CompareOp.Ne => l != r,
        CompareOp.Gt => l > r,
        CompareOp.Ge => l >= r,
        CompareOp.Lt => l < r,
        CompareOp.Le => l <= r,
        _ => false,
    };

    /// <summary>
    /// 每个 VmScope 缓存一次拆分结果，保证同一次结算中 X+Y+Z 恒定。
    /// key = 计数器 Id，value = [x, y, z]。
    /// </summary>
    private int GetSplitPart(VmScope scope, SymbolId<CounterTag> counter, int index, int count)
    {
        if (count is < 2 or > 16 || index < 0 || index >= count) throw new VmFaultException("无效的随机拆分份数或索引");
        var map = scope.SplitResults;
        var key = (counter.Id, count);
        if (!map.TryGetValue(key, out var parts))
        {
            int total;
            // 与 NumOp.Counter 同口径：优先读事件源实体自身的计数器（例如 spellboost / X），没有才退回玩家级计数器（例如 faith）。
            if (scope.Source != null
                && _world.GetLive(scope.Source.Value.EntityId, scope.Source.Value.EntrySerial) is { } srcLive
                && srcLive.Counters.TryGetValue(counter, out var entityTotal))
            {
                total = entityTotal;
            }
            else if (scope.Source?.Snapshot?.Counters != null
                     && scope.Source.Value.Snapshot.Counters.TryGetValue(counter, out var snapTotal))
            {
                total = snapTotal;
            }
            else
            {
                total = _world.ReadCounter(scope.ResolvePlayer(scope.Owner), counter);
            }
            total = Math.Max(0, total);
            parts = new int[count];
            if (total > 0 && count == 3)
            {
                // 旧三份拆分的随机取值顺序保留给已录入的能力。
                int a = Cut(), b = Cut();
                parts[0] = Math.Min(a, b);
                parts[1] = Math.Abs(a - b);
                parts[2] = total - Math.Max(a, b);

                int Cut() => total == int.MaxValue ? (int)Rng.NextInt64((long)total + 1) : Rng.Next(0, total + 1);
            }
            else if (total > 0)
            {
                // 在 total + count - 1 个位置中不放回抽取 count - 1 个分隔点。
                long end = (long)total + count - 1;
                var bars = new HashSet<long>();
                for (long pos = end - count + 1; pos < end; pos++)
                {
                    long pick = Rng.NextInt64(pos + 1);
                    if (!bars.Add(pick)) bars.Add(pos);
                }
                long previous = -1;
                int part = 0;
                foreach (long bar in bars.OrderBy(x => x))
                {
                    parts[part++] = (int)(bar - previous - 1);
                    previous = bar;
                }
                parts[part] = (int)(end - previous - 1);
            }
            map[key] = parts;
        }
        return parts[index];
    }


    /// <summary>同一次结算内锁定的随机数：scope → (RollId → 值)。</summary>
    private readonly Dictionary<VmScope, Dictionary<int, int>> _rolls = new();

    private bool MatchState(RuntimeEntity e, UnitState s) => s switch
    {
        UnitState.Damaged => e.Life < e.MaxLife,
        UnitState.Evolved => e.IsEvolved,
        UnitState.SuperEvolved => e.IsSuperEvolved,
        UnitState.Silenced => e.IsSilenced,
        // "Whenever you play an Enhanced card"：本卡以爆能强化档位打出。
        // 必须写在这个**活体**重载里 —— RefMatchState 是活体优先，
        // 打出瞬间（随从在战场 / 法术在结算栈里）走的都是这一支，
        // 只写快照重载等于让这个谓词永远返回 false。
        UnitState.Enhanced => e.PlayedWithEnhance,
        UnitState.AttackedThisTurn => e.AttackedThisTurn,
        // 「本次攻击打的是主战者」。
        // CombatResolver 在发起 OnAttack **之前**就写定这个字段，
        // 因此它是「攻击目标是不是随从」在触发阶段唯一可读的判据；
        // 缺了它，「Whenever X attacks a follower」只能退化成恒假谓词。
        UnitState.CurrentAttackHitLeader => e.CurrentAttackHitLeader,

        // 「whose cost has been changed」/「with Fuse」/「with Last Words」/
        // 「with On Spellboost」—— 这四种谓词 TargetParser 都会产出，
        // 但这里一直没有分支，一律落进 default 的 false。
        // 于是卡面上写着「取一张带 Fuse 的随从」时永远取不到任何东西。
        UnitState.CostModified => e.Def != null && CostOf(e) != e.Def.BaseCost,
        // 「with Fuse」问的是「这张卡能不能融合」（有没有 Fuse: 材料声明），
        // 不是「有没有 OnFuse 触发器」—— 材料声明段本身不产出能力。
        // 「with Fuse」问的是「这张卡能不能融合」（有没有 Fuse: 材料声明），
        // 不是「有没有 OnFuse 触发器」—— 材料声明段本身不产出能力。
        UnitState.HasFuse => e.Def?.HasFuse == true
                         || (e.Def?.Abilities != null && e.Def.Abilities.Any(a => a != null && a.HasFuse))
                         || HasAbilityOf(e, Core.CoreEvent.OnFuse),
        UnitState.HasLastWords => HasAbilityOf(e, Core.CoreEvent.OnDestroy),
        UnitState.HasOnSpellboost => HasAbilityOf(e, Core.CoreEvent.OnSpellboost) || (!e.IsSilenced && Battle.TurnRunner.ReadsSpellboost(e.Def)),
        UnitState.Vengeance => IsVengeanceActive(e.PlayerId),
        UnitState.Wrath => IsWrathActive(e.PlayerId),
        UnitState.Avarice => IsAvariceActive(e.PlayerId),
        UnitState.HasCountdown => ReadCountdown(e.Counters) > 0 || HasPrintedCountdown(e.Def),
        UnitState.Buffed => e.HasEffectiveAbilityBuff(),
        UnitState.EvolveUnlocked => IsEvolveUnlocked(e.PlayerId),
        UnitState.SuperEvolveUnlocked => IsSuperEvolveUnlocked(e.PlayerId),
        UnitState.HasNecromancy => !e.IsSilenced && HasNecromancyDef(e.Def),
        UnitState.HasCrystallize => e.Def?.CrystallizeDef != null,
                UnitState.HasUnionBurst => e.Def?.Abilities?.Any(a => a?.Trigger != null && Lang.AstCanonicalPrinter.PrintAbilityDef(a).Contains("union_burst")) == true,
                UnitState.HasBurialRiteFanfare => e.Def?.Abilities?.Any(a => a?.Trigger is { Event: CoreEvent.OnPlay, IsFanfare: true } && Lang.AstCanonicalPrinter.PrintAbilityDef(a).Contains("burial_rite")) == true,
        UnitState.HasEarthRite => !e.IsSilenced && HasEarthRiteDef(e.Def),
        UnitState.HasEnhance => !e.IsSilenced && HasEnhanceDef(e.Def),
        UnitState.HasSkyboundArt => !e.IsSilenced && HasSkyboundArtDef(e.Def, 10),
        UnitState.HasSuperSkyboundArt => !e.IsSilenced && HasSuperSkyboundArtDef(e.Def),
        UnitState.HasPrintedAbility => HasPrintedAbility(e.Def),
        UnitState.HasAnyTrait => e.Traits.Count != 0,
        _ => false,
    };

    private bool IsEvolveUnlocked(int playerId)
    {
        if (_world is Battle.BattleState battle) return battle.IsEvolveUnlocked(playerId);
        return _world.ReadCounter(playerId, _world.Schema.Counter("ep")) > 0;
    }

    private bool IsSuperEvolveUnlocked(int playerId)
    {
        if (_world is Battle.BattleState battle) return battle.IsSuperEvolveUnlocked(playerId);
        return _world.ReadCounter(playerId, _world.Schema.Counter("sep")) > 0;
    }

    private bool IsVengeanceActive(int playerId)
    {
        var leader = _world.EnumerateZone(ZoneRef.Leader, playerId).FirstOrDefault();
        return leader != null && (leader.Life <= 10
            || _world.HasEffectiveKeyword(leader, _world.Schema.Keyword("enable_vengeance")));
    }

    private bool IsWrathActive(int playerId)
        => IsCounterStateActive(playerId, "wrath", 7, _world.Schema.Keyword("enable_wrath"));

    private bool IsAvariceActive(int playerId)
        => IsCounterStateActive(playerId, "deck_cards_added_to_hand_this_turn", 2, _world.Schema.Keyword("enable_avarice"));

    private bool IsCounterStateActive(int playerId, string counter, int threshold, SymbolId<KeywordTag> enablingKeyword)
    {
        if (_world.ReadCounter(playerId, _world.Schema.Counter(counter)) >= threshold) return true;
        var leader = _world.EnumerateZone(ZoneRef.Leader, playerId).FirstOrDefault();
        return leader != null && _world.HasEffectiveKeyword(leader, enablingKeyword);
    }

    /// <summary>
    /// 实体（或它身上挂的授予能力）是否声明了指定事件的能力。
    /// 「with Fuse」这类谓词问的是「它有没有这条能力」，不是「关键词表里有没有」。
    /// </summary>
    private bool HasAbilityOf(RuntimeEntity e, Core.CoreEvent ev)
    {
        if (e == null || e.IsSilenced) return false;
        bool Matches(AbilityDef ab) => ev == CoreEvent.OnDestroy
            ? ab?.IsOwnLastWords == true : ab?.Trigger?.Event == ev;
        if (e.Def?.Abilities != null && !(e.LastWordsRemoved && ev == CoreEvent.OnDestroy))
            foreach (var ab in e.Def.Abilities)
                if (Matches(ab) && !e.IsAbilityLost(ab)) return true;
        // 运行时授予的能力在 IVmWorld.GrantedAbilities 里，不在实体上。
        if (e != null)
            foreach (var (ge, gab) in _world.GrantedAbilities)
                if (ge != null && ge.EntityId == e.EntityId
                    && Matches(gab) && !e.IsAbilityLost(gab)) return true;
        return false;
    }

    /// <summary>
    /// 从快照判状态。历史池（墓地/本局被破坏）里的条目只能落到这里 ——
    /// 它们的活体早已不存在，只凭活体判定会让所有「离场后的属性判定」恒假。
    /// AttackedThisTurn 不在快照里，快照一律判否。
    /// </summary>
    private bool MatchState(EntitySnapshot sn, UnitState s) => s switch
    {
        UnitState.Damaged => sn.Life < sn.MaxLife,
        UnitState.Evolved => sn.IsEvolved,
        UnitState.SuperEvolved => sn.IsSuperEvolved,
        UnitState.Silenced => sn.IsSilenced,
        // "Whenever you play an Enhanced card"：本卡以爆能强化档位打出。
        UnitState.Enhanced => sn.PlayedWithEnhance,
        UnitState.Vengeance => IsVengeanceActive(sn.PlayerId),
        UnitState.Wrath => IsWrathActive(sn.PlayerId),
        UnitState.Avarice => IsAvariceActive(sn.PlayerId),
        UnitState.HasCountdown => ReadCountdown(sn.Counters) > 0 || HasPrintedCountdown(sn.Def),
        UnitState.Buffed => sn.IsBuffed,
        UnitState.EvolveUnlocked => IsEvolveUnlocked(sn.PlayerId),
        UnitState.SuperEvolveUnlocked => IsSuperEvolveUnlocked(sn.PlayerId),
        UnitState.HasNecromancy => !sn.IsSilenced && HasNecromancyDef(sn.Def),
        UnitState.HasCrystallize => sn.Def?.CrystallizeDef != null,
                UnitState.HasUnionBurst => sn.Def?.Abilities?.Any(a => a?.Trigger != null && Lang.AstCanonicalPrinter.PrintAbilityDef(a).Contains("union_burst")) == true,
                UnitState.HasBurialRiteFanfare => sn.Def?.Abilities?.Any(a => a?.Trigger is { Event: CoreEvent.OnPlay, IsFanfare: true } && Lang.AstCanonicalPrinter.PrintAbilityDef(a).Contains("burial_rite")) == true,
        UnitState.HasEarthRite => !sn.IsSilenced && HasEarthRiteDef(sn.Def),
        UnitState.HasEnhance => !sn.IsSilenced && HasEnhanceDef(sn.Def),
        UnitState.HasSkyboundArt => !sn.IsSilenced && HasSkyboundArtDef(sn.Def, 10),
        UnitState.HasSuperSkyboundArt => !sn.IsSilenced && HasSuperSkyboundArtDef(sn.Def),
        UnitState.HasPrintedAbility => HasPrintedAbility(sn.Def),
        UnitState.HasAnyTrait => sn.Traits.Count != 0,
        UnitState.HasOnSpellboost => !sn.IsSilenced &&
            (CheckAbilitiesFor(sn.Def?.Abilities, a => a.Trigger?.Event == CoreEvent.OnSpellboost)
             || Battle.TurnRunner.ReadsSpellboost(sn.Def)),
        _ => false,
    };

    private static bool HasPrintedAbility(CardDef def)
        => def != null && (def.InnateKeywords.Count > 0 || def.Abilities.Any(a => a.Body?.Count > 0)
            || def.HasFuse || def.AccelerateDefs.Count > 0 || def.CrystallizeDef != null
            || def.PlayVariants.Count > 0);

    private static bool HasEnhanceDef(CardDef def)
        => CheckAbilitiesFor(def?.Abilities, a => a.Costs.Any(c =>
            c.Kind == CostKind.UsePp && string.Equals(c.Label, "enhance", StringComparison.OrdinalIgnoreCase)));

    private static bool HasSkyboundArtDef(CardDef def, int minGauge)
        => CheckAbilitiesFor(def?.Abilities, a => HasSkyboundCondition(a.Condition, minGauge) || HasSkyboundBody(a.Body, minGauge));

    private static bool HasSuperSkyboundArtDef(CardDef def) => HasSkyboundArtDef(def, 15);

    private static bool HasSkyboundCondition(BoolExpr condition, int minGauge) => condition switch
    {
        CompareExpr { Left.Counter.Name: "skybound_gauge", Op: CompareOp.Ge,
            Right: { Op: NumOp.Const } r } when r.Value >= minGauge => true,
        AndExpr a => a.Items.Any(x => HasSkyboundCondition(x, minGauge)),
        OrExpr o => o.Items.Any(x => HasSkyboundCondition(x, minGauge)),
        _ => false,
    };

    private static bool HasSkyboundBody(IReadOnlyList<EffectNode> body, int minGauge) => body?.Any(node => node switch
    {
        ConditionalNode c => HasSkyboundCondition(c.Condition, minGauge)
            || HasSkyboundBody(c.Then, minGauge) || HasSkyboundBody(c.Else, minGauge),
        LoopNode l => HasSkyboundBody(l.Body, minGauge),
        BranchModeNode b => b.Options.Any(opt => HasSkyboundBody(opt, minGauge)),
        _ => false,
    }) == true;

    private static bool HasNecromancyDef(CardDef def)
    {
        if (def == null) return false;
        if (CheckAbilitiesFor(def.Abilities, IsNecromancyAbility)) return true;
        if (def.AccelerateDef != null && HasNecromancyDef(def.AccelerateDef)) return true;
        if (def.CrystallizeDef != null && HasNecromancyDef(def.CrystallizeDef)) return true;
        return false;
    }

    private static bool HasEarthRiteDef(CardDef def)
    {
        if (def == null) return false;
        if (CheckAbilitiesFor(def.Abilities, IsEarthRiteAbility)) return true;
        if (def.AccelerateDef != null && HasEarthRiteDef(def.AccelerateDef)) return true;
        if (def.CrystallizeDef != null && HasEarthRiteDef(def.CrystallizeDef)) return true;
        return false;
    }

    private static bool CheckAbilitiesFor(IReadOnlyList<AbilityDef> abilities, Func<AbilityDef, bool> pred)
    {
        if (abilities == null) return false;
        foreach (var ab in abilities)
            if (ab != null && pred(ab)) return true;
        return false;
    }

    private static bool IsNecromancyAbility(AbilityDef ab)
        => ab.Costs?.Any(c => c.Kind == CostKind.Necromance) == true
           || ContainsEffect(ab.Body, n => n is ModifyCounterNode { Op: CounterOp.SpendNecromancy });

    private static bool IsEarthRiteAbility(AbilityDef ab)
        => ab.Costs?.Any(c => c.Kind == CostKind.DestroyAlly) == true
           || ContainsEffect(ab.Body, n => n is ModifyCounterNode mc
               && string.Equals(mc.Counter.Name, "earth_sigil", StringComparison.OrdinalIgnoreCase)
               && (mc.Op == CounterOp.SpendEarthRite || IsNegativeCounterDelta(mc.Delta)));

    private static bool IsNegativeCounterDelta(NumExpr delta) => delta switch
    {
        { Op: NumOp.Const, Value: < 0 } => true,
        { Op: NumOp.Arith, Arith: ArithOp.Sub, Args.Count: 2 } sub => sub.Args[0] is { Op: NumOp.Const, Value: 0 },
        _ => false,
    };

    private static bool ContainsEffect(IReadOnlyList<EffectNode> body, Func<EffectNode, bool> pred)
    {
        if (body == null) return false;
        foreach (var node in body)
        {
            if (node == null) continue;
            if (pred(node)) return true;
            switch (node)
            {
                case ConditionalNode c:
                    if (ContainsEffect(c.Then, pred) || ContainsEffect(c.Else, pred)) return true;
                    break;
                case LoopNode l:
                    if (ContainsEffect(l.Body, pred)) return true;
                    break;
                case BranchModeNode b when b.Options != null:
                    foreach (var opt in b.Options)
                        if (ContainsEffect(opt, pred)) return true;
                    break;
            }
        }
        return false;
    }

    private static bool HasPrintedCountdown(CardDef def)
        => def?.Abilities?.Any(a => a.Trigger?.Event == CoreEvent.PassiveAura
            && a.Costs?.Any(c => c.Kind == CostKind.Countdown) == true) == true;

    /// <summary>从快照读属性（实体已死后仍有效）。</summary>
    private static int ReadStatFromSnapshot(EntitySnapshot sn, StatKey k)
    {
        if (sn == null) return 0;
        // 活体读取 ReadStat 对攻击/费用做了 Math.Max(0, …) 钳制，
        // 快照读取必须同口径 —— 否则一个 1 攻随从吃了 -2/-0（内部 Attack=-1）
        // 后被破坏，快照留下 -1，之后「破坏攻击力最低的随从」「召唤墓地中
        // 攻击力最高的随从」以及 SortKey.Attack 的极值分组全被这个 -1 带偏
        // （179 号文档 深水区 3）。
        return k switch
        {
            StatKey.Attack => Math.Max(0, sn.Attack),
            StatKey.Life => sn.Life,
            StatKey.MaxLife => sn.MaxLife,
            StatKey.LastLife => sn.LifeBeforeDestruction > 0 ? sn.LifeBeforeDestruction : sn.Life,
            StatKey.Cost => Math.Max(0, sn.Cost),
            StatKey.BaseAttack => Math.Max(0, sn.BaseAttack),
            StatKey.BaseLife => sn.BaseLife,
            StatKey.BaseCost => Math.Max(0, sn.BaseCost),
            StatKey.EntryOrder => (int)Math.Min(sn.BoardEntryOrder, int.MaxValue),
            StatKey.BaseCardId => sn.BaseCardId > 0 ? sn.BaseCardId : sn.CardId,
            StatKey.Countdown => ReadCountdown(sn.Counters),
            StatKey.ChantCount => ReadCountdown(sn.Counters),
            _ => 0,
        };
    }

    /// <summary>
    /// 从计数器字典里取「剩余吟唱」。
    /// 吟唱不是实体字段，它住在 Counters 里，名字固定为 countdown。
    /// </summary>
    private static int ReadCountdown(IReadOnlyDictionary<SymbolId<CounterTag>, int> ctrs)
    {
        if (ctrs == null) return 0;
        foreach (var kv in ctrs)
            if (string.Equals(kv.Key.Name, "countdown", StringComparison.OrdinalIgnoreCase))
                return kv.Value;
        return 0;
    }

    private int ReadStat(RuntimeEntity e, StatKey k) => k switch
    {
        StatKey.Attack => Math.Max(0, e.Attack),
        StatKey.Life => e.Life,
        StatKey.MaxLife => e.MaxLife,
        StatKey.LastLife => e.LifeBeforeDestruction > 0 ? e.LifeBeforeDestruction : e.Life,
        StatKey.Cost => CostOf(e),
        StatKey.BaseAttack => e.Def?.BaseAttack ?? 0,
        StatKey.BaseLife => e.Def?.BaseLife ?? 0,
        StatKey.BaseCost => e.Def?.BaseCost ?? 0,
        StatKey.EntryOrder => (int)Math.Min(e.BoardEntryOrder, int.MaxValue),
                StatKey.SpellboostCount => _world.ReadEntityCounter(e, _world.Schema.Counter("spellboost")),
        StatKey.BaseCardId => e.OriginalDef?.CardId ?? e.Def?.CardId ?? 0,
        // 吟唱住在 Counters 里，不是实体字段。漏掉这条分支的话
        // 「if countdown is at least 2」永远读到 0，条件恒假。
        StatKey.Countdown => ReadCountdown(e.Counters),
        StatKey.ChantCount => ReadCountdown(e.Counters),

        // 玩家与区域级计数。这些键由 ConditionCompiler 生产、NaturalPrinter 打印，
        // 但 ReadStat 一直没有分支 —— 「你的手牌有几张」读出来恒为 0。
        // 属性求值的锚点决定问的是谁：$self / $trigger 取该实体的控制者，
        // 其余（含主战者）取 owner 侧的玩家。
        StatKey.HandCount => _world.EnumerateZone(ZoneRef.Hand, StatPlayer(e)).Count(),
        StatKey.DeckCount => _world.EnumerateZone(ZoneRef.Deck, StatPlayer(e)).Count(),
        StatKey.BoardCount => _world.EnumerateZone(ZoneRef.Board, StatPlayer(e)).Count(),
        StatKey.BoardSpace => Math.Max(0, ((_world as Battle.BattleState)?.CapacityOf(ZoneRef.Board) ?? _world.Schema.Rules.MaxBoardSize)
            - _world.EnumerateZone(ZoneRef.Board, StatPlayer(e)).Count()),
        StatKey.CemeteryCount => _world.EnumerateZone(ZoneRef.Cemetery, StatPlayer(e)).Count(),
        StatKey.BanishedCount => _world.EnumerateZone(ZoneRef.Banished, StatPlayer(e)).Count(),
        StatKey.PlayPoint => _world.ReadCounter(StatPlayer(e), _world.Schema.Counter("pp")),
        StatKey.MaxPlayPoint => _world.ReadCounter(StatPlayer(e), _world.Schema.Counter("max_pp")),
        StatKey.EvolvePoint => _world.ReadCounter(StatPlayer(e), _world.Schema.Counter("ep")),
        StatKey.MaxEvolvePoint => _world.ReadCounter(StatPlayer(e), _world.Schema.Counter("sep")),
        // 这四个键原先读的是从未被写入的幽灵计数器，恒为 0（174 号文档 四.8）。
        // 直接对接真实数据源：回合数在 TurnNumber，本回合打出张数在 combo，
        // 本局打出张数在 PlayedThisMatch。
        StatKey.TurnIndex => (_world as Battle.BattleState)?.PlayerTurnNumber(StatPlayer(e)) ?? 0,
        StatKey.DamageDealtThisTurn => _world.ReadCounter(StatPlayer(e), _world.Schema.Counter("damage_dealt_this_turn")),
        StatKey.CardsPlayedThisTurn => _world.ReadCounter(StatPlayer(e), _world.Schema.Counter("combo")),
        StatKey.CardsPlayedThisMatch => (_world as Battle.BattleState)?.Players[StatPlayer(e)].PlayedThisMatch.Count ?? 0,
        _ => 0,
    };

    /// <summary>属性求值问的是哪个玩家的计数：卡牌看它的控制者，主战者看它自己。</summary>
    private static int StatPlayer(RuntimeEntity e) => e?.PlayerId ?? 0;

    // ---------- 引用级读取：活体优先，离场退回快照 ----------
    //
    // 历史池里的引用没有活体，但快照里带着离场那一刻的全部数值。
    // 所有「读属性 / 判状态」的点都必须经过这里，
    // 否则墓地里的候选在条件与排序里全部读成 0 / false。

    private RuntimeEntity RefLive(EntityRef r) => r.IsBoardEntrySnapshot ? null : _world.GetLive(r.EntityId, r.EntrySerial);

    /// <summary>
    /// 找引用的「当前载体」：活体优先；流水号已变（离场 / 回手）时按 EntityId 在任意区域找回。
    /// EntityId 永不复用，所以这一步不会串到别的卡上。
    /// 载体只用于读 CardDef（卡号 / 兵种 / 职业），数值与状态仍以快照为准。
    /// </summary>
    private RuntimeEntity RefCarrier(EntityRef r)
    {
        var live = RefLive(r);
        if (live != null) return live;
        foreach (var zone in CarrierZones)
        {
            foreach (var e in _world.EnumerateZone(zone, -1))
                if (e != null && e.EntityId == r.EntityId) return e;
        }
        return null;
    }

    private static readonly ZoneRef[] CarrierZones =
    {
        ZoneRef.Cemetery, ZoneRef.Banished, ZoneRef.Hand, ZoneRef.Deck,
        ZoneRef.Board, ZoneRef.ExArea, ZoneRef.CrestArea, ZoneRef.Leader,
    };

    // 回退到快照：纯内存探针（发现的候选筛选）不在 _world 里，
    // 只查世界会拿到 null，职业/兵种/关键词条件于是全部判假。
    private CardDef RefDef(EntityRef r) => RefCarrier(r)?.Def ?? r.Snapshot?.Def;
    private Core.SymbolId<Core.ClanTag> RefClan(EntityRef r)
        => RefCarrier(r)?.Clan ?? r.Snapshot?.Clan ?? Core.SymbolId<Core.ClanTag>.Invalid;

    private int RefStat(EntityRef r, StatKey k)
    {
        var live = RefLive(r);
        if (live != null) return ReadStat(live, k);
        return ReadStatFromSnapshot(r.Snapshot, k);
    }

    private bool RefHasKeyword(EntityRef r, SymbolId<KeywordTag> kw)
    {
        var live = RefLive(r);
        // 必须走世界统一光环查询：直接查 HashSet 会漏掉 PassiveAura 授予的关键词，
        // 于是 "where has ward" 对光环赋予的守护随从全部判 false（174 号文档 三.6）。
        if (live != null) return _world.HasEffectiveKeyword(live, kw);
        return r.Snapshot != null && r.Snapshot.Keywords.Contains(kw);
    }

    /// <summary>
    /// 引用的**卡种**：活体优先，离场后退回快照。
    ///
    /// 不能退回 RefCarrier 去读它现在的 Def —— 结晶护符死进墓地时
    /// Def 已被还原成随从本体，「死掉的护符」于是变成「死掉的随从」，
    /// 亡者召还就会把它当随从复活。快照记的是死亡那一刻的卡种。
    /// </summary>
    private Ast.CardKind RefKind(EntityRef r)
    {
        var live = RefLive(r);
        if (live?.Def != null) return live.Def.Kind;
        if (r.Snapshot != null) return r.Snapshot.Kind;
        return RefCarrier(r)?.Def?.Kind ?? Ast.CardKind.Follower;
    }

    private bool RefHasTrait(EntityRef r, SymbolId<TraitTag> trait)
    {
        // 当前实体的兵种已包含印刷值和运行时修改。离场后按该生命周期的快照判定。
        var live = RefLive(r);
        if (live != null) return live.Traits.Contains(trait);
        return r.Snapshot?.Traits?.Contains(trait) ?? r.Snapshot?.Def?.Traits?.Contains(trait) ?? false;
    }

    private bool RefMatchState(EntityRef r, UnitState s)
    {
        var live = RefLive(r);
        if (live != null) return MatchState(live, s);
        return r.Snapshot != null && MatchState(r.Snapshot, s);
    }

    // ---------- 目标解析 ----------

    /// <summary>解析目标为活体实体（用于改变状态）。已离场的会被过滤掉。</summary>
    public List<RuntimeEntity> Resolve(TargetSpec t, VmScope scope)
    {
        var refs = ResolveRef(t, scope);
        var result = new List<RuntimeEntity>();
        foreach (var r in refs)
        {
            var live = _world.GetLive(r.EntityId, r.EntrySerial);
            if (live != null) result.Add(live);
        }
        return result;
    }

    /// <summary>解析目标为引用（含快照，用于复制 / 读属性）。</summary>
    public List<EntityRef> ResolveRef(TargetSpec t, VmScope scope)
    {
        if (t == null) return new List<EntityRef>();

        List<EntityRef> pool;
        switch (t.SourceKind)
        {
            case TargetSourceKind.Slot:
                pool = new List<EntityRef>(scope.Read(t.Slot));

                // $created 跨能力域回退：
                //   "<ev>Evolve: Summon 2 Ghosts.</ev>" -> "<sev>Super-Evolve: Give them Drain.</sev>"
                // 两条能力各有独立 VmScope，前者的 $created 在后者里是空的。
                // 仅在本次能力尚未写槽时读旧结果。已写入空结果向后续动作明确表示本批无目标。
                if (t.Slot == TargetSpec.SlotCreated && scope.Source != null && !scope.Registers.ContainsKey(t.Slot))
                {
                    var srcRef = scope.Source.Value;
                    var carrier = _world.GetLive(srcRef.EntityId, srcRef.EntrySerial);
                    if (carrier != null && carrier.LastCreatedRefs.Count > 0)
                        pool.AddRange(carrier.LastCreatedRefs);
                }

                // $selected 跨能力域回退（与 $created 完全对称）：
                //   "Evolve: Select an enemy follower and banish it."
                //   "Super-Evolve: Banish all enemy copies of it from the field."（10334110）
                // 超进化是另一条能力，作用域里的 $selected 是空的，
                // 只能回到源实体身上取它上一次选了什么。
                if (t.Slot == TargetSpec.SlotSelected && scope.AllowSelectionHistoryFallback
                    && scope.Source != null && !scope.Registers.ContainsKey(t.Slot))
                {
                    var srcSel = scope.Source.Value;
                    var carrierSel = _world.GetLive(srcSel.EntityId, srcSel.EntrySerial);
                    if (carrierSel != null && carrierSel.LastSelectedRefs.Count > 0)
                        pool.AddRange(carrierSel.LastSelectedRefs);
                }
                // $chooseK 的跨能力域回退，与 $selected 完全对称。
                if (scope.AllowSelectionHistoryFallback && scope.Source != null && !scope.Registers.ContainsKey(t.Slot)
                    && TargetSpec.TryParseChooseSlotIndex(t.Slot, out int chIdx))
                {
                    var srcCh = scope.Source.Value;
                    var carrierCh = _world.GetLive(srcCh.EntityId, srcCh.EntrySerial);
                    if (carrierCh != null && chIdx >= 1 && chIdx <= carrierCh.LastChooseRefs.Count)
                        pool.AddRange(carrierCh.LastChooseRefs[chIdx - 1]);
                }
                // $self 未显式绑定时回退到 Source —— 引擎自动语义
                if (pool.Count == 0 && t.Slot == TargetSpec.SlotSelf && scope.Source != null)
                    pool.Add(scope.Source.Value);
                // $trigger 同理回退到 Trigger。
                // 它此前**从未被写进槽位表**：CardVm 只设了 scope.Trigger 这个属性，
                // 而槽位解析读的是 Registers —— 于是任何以 $trigger 表达的条件
                // （"not is CurrentAttackHitLeader" / "prop:Life($trigger) > 0"）
                // 都在空池上求值，恒为 false，触发器下的 "give it ..." 也一律空转。
                if (pool.Count == 0 && t.Slot == TargetSpec.SlotTrigger && scope.Trigger != null)
                    pool.Add(scope.Trigger.Value);
                // $opposing 未绑定 → 回退到事件的另一方（ev.Object）。
                // CardVm 已在构造 scope 时显式绑定；这条兜底用于
                // 没有走那条路径的求值场景（条件求值、测试直调等）。
                if (pool.Count == 0 && t.Slot == TargetSpec.SlotOpposing
                    && scope.Event?.Object != null)
                    pool.Add(scope.Event.Object.Value);
                break;

            case TargetSourceKind.CardId when t.History != HistoryScope.None:
                // 「本局入场过的 N 张同名卡」这类：池子来自历史记录，不是当前区域。
                // 不接这一条的话，"if at least 5 other allied copies of X have
                // entered the field this match" 会退化成「当前场上有 5 张 X」，
                // 已死亡/已离场的副本全部不计 —— 条件永久为假。
                pool = _world.EnumerateHistory(t.History, scope.ResolvePlayer(t.Owner))
                             .Where(sn => t.CardId == 0 || sn.CardId == t.CardId)
                             .Select(sn => new EntityRef(sn.EntityId, sn.EntrySerial, sn)
                                 { IsBoardEntrySnapshot = t.History == HistoryScope.EnteredThisMatch })
                             .ToList();
                break;

            case TargetSourceKind.CardId:
                pool = _world.FindByCardId(t.Zone, scope.ResolvePlayer(t.Owner), t.CardId)
                             .Select(EntityRef.From).ToList();
                break;

            default:
                if (t.History != HistoryScope.None)
                {
                    // 历史池：候选来自「本局/本回合被破坏」的记录，不是当前区域
                    pool = _world.EnumerateHistory(t.History, scope.ResolvePlayer(t.Owner))
                                 .Select(sn => new EntityRef(sn.EntityId, sn.EntrySerial, sn)
                                     { IsBoardEntrySnapshot = t.History == HistoryScope.EnteredThisMatch })
                                 .ToList();
                }
                else
                {
                    pool = _world.EnumerateZone(t.Zone, scope.ResolvePlayer(t.Owner))
                                 .Select(EntityRef.From).ToList();
                }
                break;
        }

        // Where 过滤（槽位来源同样适用 —— 这是「对刚抽到的牌再筛」的关键）
        if (t.Where != null && !(t.Where is ConstBoolExpr cb && cb.Value))
        {
            // 统一在这里把隐式 $self 归一化成 $item（179 号文档 P0-1）。
            // 放在 ResolveRef 入口而不是各个调用方：DoSpawn、AuraTargets、
            // PreChoiceInspector 等所有路径都自动受惠，不会漏。
            var where = CardVm.NormalizeWhereForItem(t.Where);
            var filtered = new List<EntityRef>();
            foreach (var r in pool)
            {
                // 只有「既没有活体、又没有快照」的引用才是废引用。
                // 历史池（墓地 / 本局被破坏）的 EntrySerial 在 DestroyEntity 时已 +1，
                // GetLive 必然返回 null —— 之前在这里直接 continue，
                // 于是 Reanimate 的候选池永远是空的，召回来的是施放者自己。
                if (_world.GetLive(r.EntityId, r.EntrySerial) == null && r.Snapshot == null) continue;
                var sub = scope.Derive();
                sub.BindRefs(TargetSpec.SlotItem, new[] { r });
                if (EvalBool(where, sub)) filtered.Add(r);
            }
            pool = filtered;
        }

        // IncludeLeader："all enemies" / "all allies" 要同时覆盖随从与主战者。
        //
        // 以前这条展开写在 ActionParser.ParseDeal 里（手工补一条打主战者的节点），
        // 只对「造成伤害」生效，而且会让主战者被打两次（原 Target 自己已带标记）。
        // 放到求值层后，伤害 / 回复 / 修属性等一切按 Target 结算的动作都自动正确，
        // 且 AST 上只有**一个**节点。
        if (t.IncludeLeader && t.Zone == ZoneRef.Board && t.SourceKind == TargetSourceKind.Zone)
        {
            // 场上的护符没有生命值，不该被「全体随从+主战者」类效果选中。
            pool = pool.Where(r => RefDef(r)?.Kind == Ast.CardKind.Follower).ToList();
            foreach (var ld in _world.EnumerateZone(ZoneRef.Leader, scope.ResolvePlayer(t.Owner)))
                pool.Add(EntityRef.From(ld));
        }

        // 名称去重
        if (t.DistinctByName)
        {
            var seen = new HashSet<int>();
            pool = pool.Where(r => seen.Add(r.Snapshot?.CardId ?? 0)).ToList();
        }

        // 「只要重复的那些」：每张卡的第一张留在池外（保留在牌库），
        // 从第二张起全部取出。与 DistinctByName 正好互补 ——
        // 执行完之后牌库里恰好只剩每种一张，宇宙条件随即成立。
        if (t.DuplicatesOnly)
        {
            var seenOnce = new HashSet<int>();
            pool = pool.Where(r => !seenOnce.Add(r.Snapshot?.CardId ?? 0)).ToList();
        }

        // 排序 —— 同样活体优先、离场退回快照（Reanimate 挑最高费时池子里全是快照）
        Func<EntityRef, long> sortKey = r => t.Sort switch
        {
            SortKey.Attack => RefStat(r, StatKey.Attack),
            SortKey.Life => RefStat(r, StatKey.Life),
            SortKey.Cost => RefStat(r, StatKey.Cost),
            SortKey.BaseCost => RefStat(r, StatKey.BaseCost),
            SortKey.AttackDiff => RefStat(r, StatKey.Attack) - RefStat(r, StatKey.BaseAttack),
            SortKey.EnterOrder => RefLive(r)?.BoardEntryOrder ?? r.Snapshot?.BoardEntryOrder ?? 0,
            _ => 0,
        };

        if (t.Sort != SortKey.None)
        {
            pool = t.SortDescending ? pool.OrderByDescending(sortKey).ToList() : pool.OrderBy(sortKey).ToList();
        }

        // 数量与模式
        int n = t.Count != null ? EvalNum(t.Count, scope) : 1;
        switch (t.Mode)
        {
            case SelectMode.All:
                // 「all leaders with the lowest defense」（10552310）：
                // All 只是「全取」，但排序键存在时还要先收缩到极值并列子集。
                // 不收缩会变成「打双方主战者各 3 点」，与卡面写的最低价完全相反。
                if (t.Sort is not (SortKey.None or SortKey.EnterOrder) && t.TopN == 0 && pool.Count > 1)
                {
                    long bestAll = t.SortDescending ? pool.Max(sortKey) : pool.Min(sortKey);
                    pool = pool.Where(r => sortKey(r) == bestAll).ToList();
                }
                return pool;
            // n 已经在上方按 Count 求值并钳到 >= 0，这里不能再 Math.Max(1, n)：
            // 动态数量算出 0 时应当取 0 个，不是强取 1 个（175 号对照表 四.9~11 备注）。
            case SelectMode.First: return pool.Take(n).ToList();
            case SelectMode.Last: return pool.Skip(Math.Max(0, pool.Count - n)).ToList();
            case SelectMode.Random:
                if (n <= 0) return new List<EntityRef>();
                // 带 Sort 时按极值分组依次取满 n 个，只在跨过 n 的那一组内部随机。
                // 早先只收缩到「并列极值」再随机，n>1 时会把次高组全部踢掉 ——
                // 「随机破坏 2 个攻击力最高的随从」少破坏 1 个（174 号文档 四.10）。
                if (t.Sort != SortKey.None && t.TopN == 0 && pool.Count > 1)
                {
                    var result = new List<EntityRef>();
                    var groups = t.SortDescending
                        ? pool.GroupBy(sortKey).OrderByDescending(g => g.Key)
                        : pool.GroupBy(sortKey).OrderBy(g => g.Key);
                    foreach (var g in groups)
                    {
                        int need = n - result.Count;
                        if (need <= 0) break;
                        var list = g.ToList();
                        if (list.Count <= need) result.AddRange(list);
                        else result.AddRange(list.OrderBy(_ => Rng.Next()).Take(need));
                    }
                    return result;
                }
                return pool.OrderBy(_ => Rng.Next()).Take(n).ToList();
            case SelectMode.RandomDistinctCost:
            {
                if (n <= 0) return new List<EntityRef>();
                if (t.Sort != SortKey.None)
                {
                    var result = new List<EntityRef>();
                    var costStat = t.Sort == SortKey.BaseCost ? StatKey.BaseCost : StatKey.Cost;
                    var groups = pool.GroupBy(r => RefStat(r, costStat));
                    foreach (var g in t.SortDescending ? groups.OrderByDescending(g => g.Key) : groups.OrderBy(g => g.Key))
                    {
                        if (result.Count >= n) break;
                        var list = g.ToList();
                        result.Add(list[Rng.Next(0, list.Count)]);
                    }
                    return result;
                }
                var selected = new List<EntityRef>();
                var usedCosts = new HashSet<int>();
                // 边洗边取，费用第一次出现时才选中，保留实际抽选顺序。
                for (int i = 0; i < pool.Count && selected.Count < n; i++)
                {
                    int index = Rng.Next(i, pool.Count);
                    (pool[i], pool[index]) = (pool[index], pool[i]);
                    var card = pool[i];
                    if (usedCosts.Add(RefStat(card, StatKey.Cost))) selected.Add(card);
                }
                return selected;
            }
            case SelectMode.Distinct:
                // 同名各取 1 张，最多 n 张；n=0 时取 0 张。
                if (n <= 0) return new List<EntityRef>();
                return pool.GroupBy(r => RefDef(r)?.CardId ?? (r.Snapshot?.CardId ?? 0))
                           .Select(g => g.First()).Take(n).ToList();
            case SelectMode.Choose: return pool;   // ← 由调用方挂起等玩家
            default: return pool;
        }
    }
}
````

## `game/src/KernelV3/Vm/RuntimeEntity.cs`

````csharp
using System;
using System.Collections.Generic;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.KernelV3.Vm;

// ============================================================================
// 运行时实体与快照
//
// 关键设计（来自 SVLab 的 entry_serial，Bloodymoon 没有的东西）：
//   EntityId    实体身份（同一张卡的逻辑 id）
//   EntrySerial 入场流水号 —— 每次改变区域立即 +1
//
// 为什么需要 EntrySerial：
//   玩家把随从回手再打出，EntityId 可能复用，但它已经不是「当初那个」了。
//   没有流水号，「每当这个随从入场时」会在回手再打出时误触发。
//
// 为什么需要快照：
//   `Select an enemy, destroy it, add a copy of it to your hand`
//   读到「它」时它可能已经死了 —— 必须从快照里读 CardId / Attack，而不是活体。
// ============================================================================

/// <summary>一份拷下来的实体状态。</summary>
public readonly record struct AuraGrantSource(int EntityId, int EntrySerial, Ast.AbilityDef Aura);

internal readonly record struct AbilityInstance(Ast.AbilityDef Definition, AuraGrantSource? AuraSource);

public sealed class EntitySnapshot
{
    public SymbolId<ClanTag> ClanOverride { get; init; } = SymbolId<ClanTag>.Invalid;
    public SymbolId<ClanTag> Clan => ClanOverride.IsValid ? ClanOverride : Def?.Clan ?? SymbolId<ClanTag>.Invalid;
    public bool LastWordsRemoved { get; init; }
    internal IReadOnlyCollection<AbilityInstance> LostAbilities { get; init; } = Array.Empty<AbilityInstance>();
    public int EntityId { get; init; }
    public int EntrySerial { get; init; }
    public long BoardEntryOrder { get; init; }
    public int CardId { get; init; }
    public int BaseCardId { get; init; }
    public string Name { get; init; } = "";

    /// <summary>
    /// 拍快照那一刻的**卡种**。
    ///
    /// 必须存下来，不能靠「回查墓地里那个实体的 Def」：
    /// 结晶护符死进墓地后 Def 会还原成随从本体，
    /// 于是「死掉的护符」在回查时变成了「死掉的随从」，
    /// 亡者召还就会把一张护符当随从复活上场。
    /// 快照是那一瞬间的事实，卡种同理。
    /// </summary>
    public Ast.CardKind Kind { get; init; }

    /// <summary>
    /// 快照时的卡定义。
    ///
    /// 存在的理由：纯内存探针（发现的候选筛选）不在 _world 里，
    /// 靠 EntityId 回查拿不到 Def，于是职业/兵种/关键词条件全部失效。
    /// 把定义直接挂进快照，探针不碰世界也能跑完整的条件求值。
    /// </summary>
    public Ast.CardDef Def { get; init; }

    public ZoneRef Zone { get; init; }
    /// <summary>绝对玩家编号（0 = 先手，1 = 后手）。AST 的 ZoneScope 是相对视角，绝不能混用。</summary>
    public int PlayerId { get; init; }
    public int Attack { get; init; }
    public int Life { get; init; }
    public int MaxLife { get; init; }
    public int LifeBeforeDestruction { get; init; }
    public int Cost { get; init; }
    public int BaseAttack { get; init; }
    public int BaseLife { get; init; }
    public int BaseCost { get; init; }
    public bool IsEvolved { get; init; }
    public bool IsSuperEvolved { get; init; }
    public bool IsSilenced { get; init; }
    public bool IsBuffed { get; init; }
    public bool PlayedWithEnhance { get; init; }
    public IReadOnlyCollection<SymbolId<KeywordTag>> Keywords { get; init; }
        = Array.Empty<SymbolId<KeywordTag>>();
    public IReadOnlyCollection<SymbolId<TraitTag>> Traits { get; init; }
        = Array.Empty<SymbolId<TraitTag>>();
    public IReadOnlyDictionary<SymbolId<CounterTag>, int> Counters { get; init; }
        = new Dictionary<SymbolId<CounterTag>, int>();

    /// <summary>
    /// 带参关键词的数值（max_attacks_per_turn=3 / damage_cap=2 / damage_taken_bonus=1 …）。
    ///
    /// 复制必须带上它：关键词本身在 Keywords 里只说明「有这回事」，
    /// 具体几次、上限多少全在这张表。漏了的话，
    /// 从对手场上复制一个「可攻击 3 次」的随从，复制体退化回 1 次。
    /// </summary>
    public IReadOnlyDictionary<SymbolId<KeywordTag>, int> KeywordValues { get; init; }
        = new Dictionary<SymbolId<KeywordTag>, int>();

    /// <summary>
    /// 限时修正（本回合 +2/+2、「到下回合结束前获得疾驰」等）。
    ///
    /// exact copy 继承的是**此刻的实际状态**，这些修正必须一起带走。
    /// </summary>
    public IReadOnlyList<TemporaryModifier> TempModifiers { get; init; }
        = Array.Empty<TemporaryModifier>();

    /// <summary>快照时刻的能力影响历史（复制体继承它，便于溯源）。</summary>
    public IReadOnlyList<AppliedEffectRecord> EffectHistory { get; init; }
        = Array.Empty<AppliedEffectRecord>();
}

/// <summary>
/// 本实体曾受到的一条能力影响记录（供战斗左上角详情窗溯源展示）。
/// </summary>
public sealed record AppliedEffectRecord
{
    /// <summary>施加该效果的来源卡定义（提供立绘 CardId、卡名与完整效果文本）。</summary>
    public Ast.CardDef SourceCard { get; init; }

    /// <summary>来源卡上具体生效的那条能力（用于在二级弹窗里精准高亮那一段）。</summary>
    public Ast.AbilityDef SourceAbility { get; init; }

    /// <summary>简短标签，如 "+2/+2"、"费用-1"、"【疾驰】"。</summary>
    public string Tag { get; init; } = "";
}

/// <summary>运行时实体。</summary>
public sealed class RuntimeEntity
{
    public SymbolId<ClanTag> ClanOverride { get; set; } = SymbolId<ClanTag>.Invalid;
    public SymbolId<ClanTag> Clan => ClanOverride.IsValid ? ClanOverride : Def?.Clan ?? SymbolId<ClanTag>.Invalid;
    /// <summary>
    /// 本实体最近一次通过 SpawnCard 生成的实体引用。
    ///
    /// 用途：同一张卡跨能力域的 them/it 回指。
    ///   "&lt;ev&gt;Evolve: Summon 2 copies of Ghost.&lt;/ev&gt;"
    ///   "&lt;sev&gt;Super-Evolve: Give them Drain.&lt;/sev&gt;"
    /// 超进化时 OnEvolve 与 OnSuperEvolve 是两个事件、各自新建 VmScope，
    /// 前者的 $created 在后者里是空的 —— 幽灵拿不到 Drain。
    /// 把召唤结果留一份在源实体上，VmEval 解析 $created 时回退到这里。
    ///
    /// 同时解决「Summon A and B」时后一个覆盖前一个的问题：
    /// 连续 SpawnCardNode 要**追加**而不是覆盖。
    /// </summary>
    public List<EntityRef> LastCreatedRefs { get; } = new();

    /// <summary>
    /// 本实体最近一次通过 Select 选中的实体引用。
    ///
    /// 供跨时机回指："Evolve: Select an enemy follower and banish it.
    /// Super-Evolve: Banish all enemy copies of it from the field."（10334110）
    /// 超级进化是另一条能力，$selected 在那个作用域里已经空了，
    /// 只能回到**源实体**身上取它上一次选了什么。
    /// </summary>
    public List<EntityRef> LastSelectedRefs { get; } = new();

    /// <summary>
    /// 跨时机的序数选择记录：LastChooseRefs[k-1] 就是 $chooseK 的内容。
    /// 与 LastSelectedRefs 同源，供超进化 / 谢幕曲这类另起能力的作用域回指。
    /// </summary>
    public List<List<EntityRef>> LastChooseRefs { get; } = new();

    /// <summary>
    /// 实体号。
    ///
    /// 193 号文档 BUG1：必须是 set 而非 init ——
    /// 客机收到首个快照时要**原位对齐**房主端的真实 EntityId，
    /// 否则主战者受伤飘字与瞄准高亮都因 EntityId 对不上而失效。
    /// </summary>
    public int EntityId { get; set; }
    public int EntrySerial { get; set; }
    /// <summary>本次进入战场的顺序，变身保留，重新进场时重新分配。</summary>
    public long BoardEntryOrder { get; set; }
    public Ast.CardDef Def { get; set; }
    /// <summary>绝对玩家编号（0 = 先手，1 = 后手）。</summary>
    public int PlayerId { get; set; }
    public ZoneRef Zone { get; set; }

    public int Attack { get; set; }
    public int Life { get; set; }
    public int MaxLife { get; set; }
    /// <summary>被破坏或生命归零瞬间的破坏前生命值快照。</summary>
    public int LifeBeforeDestruction { get; set; }
    /// <summary>是否曾因永久能力获得正向攻防加成。</summary>
    public bool HasAbilityBuff { get; set; }

    /// <summary>当前是否因能力（永久增益 / 限时增益 / 光环）获得正向攻防加成。</summary>
    public bool HasEffectiveAbilityBuff()
    {
        if (HasAbilityBuff || AppliedAuraAtk > 0 || AppliedAuraLife > 0) return true;
        foreach (var m in TempModifiers)
            if (!m.IsKeywordGrant && !m.IsCostMod && !m.IsCounterMod && !m.IsStatSet
                && (m.Attack > 0 || m.Life > 0))
                return true;
        return false;
    }
    public int Cost { get; set; }
    internal int? NetHandCost { get; set; }

    public bool IsEvolved { get; set; }
    public bool IsSuperEvolved { get; set; }
    public bool IsSilenced { get; set; }

    public bool IsManeuvering { get; internal set; }

    internal void ApplyEvolution(MatchRules rules, bool super)
    {
        var delta = rules.EvolutionDelta(Def, super);
        IsEvolved = true;
        IsSuperEvolved = super;
        Attack += delta.Attack;
        Life += delta.Life;
        MaxLife += delta.Life;
    }

    internal void RestoreTemporaryStatSet(TemporaryModifier modifier, MatchRules rules)
    {
        // The saved values already include evolution if the modifier was applied afterward.
        var delta = IsEvolved && !modifier.WasEvolved ? rules.EvolutionDelta(Def, IsSuperEvolved) : default;
        if (modifier.SetAttack) Attack = modifier.Attack + delta.Attack;
        if (modifier.SetLife)
        {
            Life = modifier.Life + delta.Life;
            MaxLife = modifier.PrevMaxLife + delta.Life;
        }
    }

    internal void ResetToPrintedValues()
    {
        Def = OriginalDef ?? Def;
        OriginalDef = null;
        Attack = Def?.BaseAttack ?? Attack;
        Life = Def?.BaseLife ?? Life;
        MaxLife = Life;
        Cost = Def?.BaseCost ?? Cost;
        IsEvolved = IsSuperEvolved = IsSilenced = LastWordsRemoved = false;
        LostAbilities.Clear();
        ClanOverride = SymbolId<ClanTag>.Invalid;
        AppliedAuraAtk = AppliedAuraLife = 0;
        AttacksThisTurn = 0;
        AttackedThisTurn = CurrentAttackHitLeader = PlayedWithEnhance = false;
        EngagedThisTurn = FusedThisTurn = false;
        LastSpawnedCardId = 0;
        LastCreatedRefs.Clear();
        LastSelectedRefs.Clear();
        LastChooseRefs.Clear();
        EffectHistory.Clear();
        TempModifiers.Clear();
        Traits.Clear();
        Keywords.Clear();
        KeywordValues.Clear();
        Counters.Clear();
        FusedKinds.Clear();
        LifeBeforeDestruction = 0;
        HasAbilityBuff = false;
    }

    public bool AttackedThisTurn { get; set; }

    /// <summary>
    /// 本卡最近一次召唤出的卡 ID（跨时机 CopyOfPrevious 用）。
    /// 必须存在实体上："入场曲召唤 X，超进化时改为召唤 2 个" 的第二句
    /// 跑在几回合后的新 VmScope 里，只存 scope 就永远是 0（174 号文档 四.11）。
    /// </summary>
    public int LastSpawnedCardId { get; set; }

    /// <summary>当前已计入 Attack 的常驻光环攻防（PassiveAura）。</summary>
    public int AppliedAuraAtk { get; set; }
    /// <summary>当前已计入 Life / MaxLife 的常驻光环生命。</summary>
    public int AppliedAuraLife { get; set; }

    /// <summary>本回合已攻击次数（受 max_attacks_per_turn 限制）。</summary>
    public int AttacksThisTurn { get; set; }

    /// <summary>上一次攻击是否打的是主战者（部分卡牌以此为条件）。</summary>
    public bool CurrentAttackHitLeader { get; set; }

    /// <summary>本卡本次是以【爆能强化】打出的。用于 "Whenever you play an Enhanced card" 这类条件。</summary>
    public bool PlayedWithEnhance { get; set; }
    public int EnteredTurn { get; set; }

    /// <summary>本回合是否已启动过（护符 Engage）。每回合上限 1 次。</summary>
    public bool EngagedThisTurn { get; set; }

    /// <summary>本回合是否已被融合（Fuse）。每个融合目标每回合上限 1 次。</summary>
    public bool FusedThisTurn { get; set; }

    /// <summary>
    /// 这张卡历史上融合过的**材料卡号**集合（同卡号只记一次）。
    ///
    /// 对应卡面「the number of differently named cards Fused to this card」
    /// 与「When you've Fused both to this card」。
    /// 必须存集合而不是只留计数：喂两张同名材料算 1 种，不是 2 种。
    /// 实体进出区域时清空（与 fuse_count / fuse_cost / fuse_kinds 一起），
    /// 但三个计数器本身保留在卡上，供入场曲读取。
    /// </summary>
    public HashSet<int> FusedKinds { get; } = new();

    /// <summary>
    /// 这块材料是被哪张卡吞掉的（融合主体的 EntityId，0 表示不是融合材料）。
    /// 用于在主体离场时精确清空它名下的素材，而不误伤别的卡的材料。
    /// </summary>
    public int FusedIntoId { get; set; }

    /// <summary>
    /// 激奏 / 结晶打出前的本体卡面定义。
    ///
    /// 结晶护符在场上必须**保持** CrystallizeDef —— 那是它有吟唱与谢幕曲的依据。
    /// 只有回到手牌（洗白为印刷值）时才还原成本体，手牌里必须显示本体卡面。
    /// </summary>
    public Ast.CardDef OriginalDef { get; set; }

    /// <summary>
    /// 离场那一刻的卡面定义（激奏/结晶卡专用）。
    ///
    /// 结晶护符的谢幕曲挂在 CrystallizeDef 上，而它一离场就要把 Def 还原成随从本体
    /// （否则墓地/牌库里那张卡认不出自己是谁、亡者召还会把护符当随从复活）。
    /// 还原之后，稍后才执行的 FlushNextTrigger 就再也读不到它的谢幕曲了。
    /// 把离场时的定义留在这里，让触发扫描仍有据可查。
    /// </summary>
    public Ast.CardDef LastFieldDef { get; set; }

    /// <summary>
    /// 「Remove Last Words」是否已生效。
    /// 谢幕曲是一条 AbilityDef（OnDestroy），不是关键词，
    /// 单纯 Keywords.Remove("last words") 拦不住它 —— 必须单独记一个事实位。
    /// </summary>
    public bool LastWordsRemoved { get; set; }

    internal HashSet<AbilityInstance> LostAbilities { get; } = new();

    internal bool IsAbilityLost(Ast.AbilityDef ability, AuraGrantSource? auraSource = null)
        => LostAbilities.Contains(new AbilityInstance(ability, auraSource));

    /// <summary>
    /// 这是否是一个信仰实体（住在纹章区，但不算纹章）。
    /// 纹章相关的效果必须按这个标志排除信仰。
    /// </summary>
    public bool IsFaith { get; set; }

    /// <summary>信仰的持有者（绝对玩家编号）。</summary>
    public int FaithOwner { get; set; } = -1;

    public HashSet<SymbolId<KeywordTag>> Keywords { get; } = new();

    /// <summary>带参关键词的数值（max_attacks_per_turn=2 / damage_cap=0 …）。</summary>
    public Dictionary<SymbolId<KeywordTag>, int> KeywordValues { get; } = new();
    public HashSet<SymbolId<TraitTag>> Traits { get; } = new();
    public Dictionary<SymbolId<CounterTag>, int> Counters { get; } = new();

    /// <summary>
    /// 临时修正登记（官方术语表：until the end of the turn）。
    /// 每条记录一份「加了多少」，回合结束或对手回合结束时按 DurationKind 撤销。
    /// 没有这个列表，所有限时效果都会永久生效。
    /// </summary>
    public List<TemporaryModifier> TempModifiers { get; } = new();

    /// <summary>
    /// 玩家在发动前预选阶段已选好的答案队列。
    ///
    /// 暂存在**发起操作的那张卡**身上，由 FlushNextTrigger 只交给
    /// 「事件主体自身的主动能力」那一帧。这样旁观卡与入场初始化事件
    /// 永远不可能偷吃答案。
    /// </summary>
    public Queue<IReadOnlyList<int>> PreCommittedChoices { get; set; }

    /// <summary>
    /// 本实体曾受到的能力影响历史，按发生顺序追加。
    /// 只用于 UI 溯源展示，不参与任何规则判定。
    /// </summary>
    public List<AppliedEffectRecord> EffectHistory { get; } = new();

    /// <summary>
    /// 这张牌是否被公开（手牌里显示「👁 公开」标识）。
    ///
    /// 纯可见性标记，不参与任何数值或区域判定。
    /// </summary>
    public bool IsRevealed { get; set; }

    /// <summary>记录该实体从已被替换的牌库中抽上手时的牌库替换代数（0 表示从未自替换牌库抽出，或已重新洗回牌库）。</summary>
    public int DrawnFromReplacedDeckEpoch { get; set; }

    internal RuntimeEntity CloneDetached()
    {
        var copy = new RuntimeEntity
        {
            ClanOverride = ClanOverride,
            EntityId = EntityId,
            EntrySerial = EntrySerial,
            BoardEntryOrder = BoardEntryOrder,
            Def = Def,
            PlayerId = PlayerId,
            Zone = Zone,
            Attack = Attack,
            Life = Life,
            MaxLife = MaxLife,
            LifeBeforeDestruction = LifeBeforeDestruction,
            HasAbilityBuff = HasAbilityBuff,
            Cost = Cost,
            NetHandCost = NetHandCost,
            IsEvolved = IsEvolved,
            IsSuperEvolved = IsSuperEvolved,
            IsSilenced = IsSilenced,
            IsManeuvering = IsManeuvering,
            AttackedThisTurn = AttackedThisTurn,
            LastSpawnedCardId = LastSpawnedCardId,
            AppliedAuraAtk = AppliedAuraAtk,
            AppliedAuraLife = AppliedAuraLife,
            AttacksThisTurn = AttacksThisTurn,
            CurrentAttackHitLeader = CurrentAttackHitLeader,
            PlayedWithEnhance = PlayedWithEnhance,
            EnteredTurn = EnteredTurn,
            EngagedThisTurn = EngagedThisTurn,
            FusedThisTurn = FusedThisTurn,
            FusedIntoId = FusedIntoId,
            OriginalDef = OriginalDef,
            LastFieldDef = LastFieldDef,
            LastWordsRemoved = LastWordsRemoved,
            IsFaith = IsFaith,
            FaithOwner = FaithOwner,
            IsRevealed = IsRevealed,
            DrawnFromReplacedDeckEpoch = DrawnFromReplacedDeckEpoch,
        };
        copy.LastCreatedRefs.AddRange(LastCreatedRefs);
        copy.LastSelectedRefs.AddRange(LastSelectedRefs);
        foreach (var list in LastChooseRefs)
            copy.LastChooseRefs.Add(new List<EntityRef>(list));
        foreach (var k in FusedKinds) copy.FusedKinds.Add(k);
        foreach (var la in LostAbilities) copy.LostAbilities.Add(la);
        foreach (var kw in Keywords) copy.Keywords.Add(kw);
        foreach (var kv in KeywordValues) copy.KeywordValues[kv.Key] = kv.Value;
        foreach (var tr in Traits) copy.Traits.Add(tr);
        foreach (var ct in Counters) copy.Counters[ct.Key] = ct.Value;
        copy.TempModifiers.AddRange(TempModifiers);
        if (PreCommittedChoices is { Count: > 0 })
            copy.PreCommittedChoices = new Queue<IReadOnlyList<int>>(PreCommittedChoices);
        return copy;
    }

    /// <summary>
    /// 拍快照。<paramref name="extraTraits"/> 用于「先贴兵种再拍快照」的场景 ——
    /// 亡者召还要在 CreateEntity 之后才能确定「亡者」兵种，
    /// 但 EnteredThisMatch 的快照在 CreateEntity 中间就拍下了。
    /// 与其事后重拍整份快照，不如让调用方在拍的那一刻就把附加兵种带上。
    /// </summary>
    public EntitySnapshot TakeSnapshot(params SymbolId<TraitTag>[] extraTraits)
    {
        var traits = new List<SymbolId<TraitTag>>(Traits);
        if (extraTraits != null)
            foreach (var t in extraTraits)
                if (!traits.Contains(t)) traits.Add(t);

        return new EntitySnapshot
        {
            ClanOverride = ClanOverride,
            LastWordsRemoved = LastWordsRemoved,
            LostAbilities = new List<AbilityInstance>(LostAbilities),
            EntityId = EntityId,
            EntrySerial = EntrySerial,
            BoardEntryOrder = BoardEntryOrder,
            CardId = Def?.CardId ?? 0,
            BaseCardId = OriginalDef?.CardId ?? Def?.CardId ?? 0,
            Def = Def,
            Name = Def?.Name ?? "",
            Kind = Def?.Kind ?? Ast.CardKind.Follower,
            Zone = Zone,
            PlayerId = PlayerId,
            Attack = Attack,
            Life = Life,
            MaxLife = MaxLife,
            LifeBeforeDestruction = LifeBeforeDestruction,
            Cost = Cost,
            BaseAttack = Def?.BaseAttack ?? 0,
            BaseLife = Def?.BaseLife ?? 0,
            BaseCost = Def?.BaseCost ?? 0,
            IsEvolved = IsEvolved,
            IsSuperEvolved = IsSuperEvolved,
            IsSilenced = IsSilenced,
            IsBuffed = HasEffectiveAbilityBuff(),
            PlayedWithEnhance = PlayedWithEnhance,
            Keywords = new List<SymbolId<KeywordTag>>(Keywords),
            Traits = traits,
            Counters = new Dictionary<SymbolId<CounterTag>, int>(Counters),
            KeywordValues = new Dictionary<SymbolId<KeywordTag>, int>(KeywordValues),
            TempModifiers = new List<TemporaryModifier>(TempModifiers),
            EffectHistory = new List<AppliedEffectRecord>(EffectHistory),
        };
    }
}

/// <summary>
/// 槽位里存的引用 —— 不是活体对象，而是「身份 + 当时的快照」。
/// </summary>
public readonly record struct EntityRef(int EntityId, int EntrySerial, EntitySnapshot Snapshot)
{
    internal bool IsBoardEntrySnapshot { get; init; }
    public static EntityRef From(RuntimeEntity e) => new(e.EntityId, e.EntrySerial, e.TakeSnapshot());
}

/// <summary>一条可撤销的临时修正。</summary>
public sealed class TemporaryModifier
{
    public Ast.DurationKind Duration { get; init; }
    public int ExpiresAtOwnTurn { get; init; }
    public int Attack { get; init; }
    public int Life { get; init; }
    public Core.SymbolId<Core.KeywordTag> Keyword { get; init; }
    public bool IsKeywordGrant { get; init; }
    /// <summary>临时费用变化的增量（到期时按 -Cost 撤销）。</summary>
    public int Cost { get; init; }
    /// <summary>这条记录是费用变化而不是攻防变化。</summary>
    public bool IsCostMod { get; init; }
    public Core.SymbolId<Core.CounterTag> Counter { get; init; }
    public int CounterDelta { get; init; }
    public bool IsCounterMod { get; init; }

    // ---- 以下只用于「设为某值」型的限时攻防修正 ----
    // Add 型存增量（到期减回去）；Set 型存改之前的原值（到期还原）。
    // 混用会让限时 Set 在回合结束时被减 0 = 永久生效。
    /// <summary>这条修正是 Set 型（到期还原原值，而不是减增量）。</summary>
    public bool IsStatSet { get; init; }
    /// <summary>Set 型：攻击是否被改过（false = 没改，到期不还原）。</summary>
    public bool SetAttack { get; init; }
    /// <summary>Set 型：生命是否被改过。</summary>
    public bool SetLife { get; init; }
    /// <summary>Set 型：改之前的生命上限（Life 被改时同步还原）。</summary>
    public int PrevMaxLife { get; init; }
    public bool WasEvolved { get; init; }
    /// <summary>施法者编号。UntilEndOfOpponentTurn 的「对手」是相对施法者而言的。</summary>
    public int CasterPlayerId { get; init; } = -1;
}
````

