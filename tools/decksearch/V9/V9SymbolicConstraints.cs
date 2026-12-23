using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// ============================================================================
// Reshadow V9 — Symbolic Expressions, SSA Entity Versions, Interval Bounds &
// Knapsack Material Pruning (Section 3.1 & Section 3.2)
//
// Zero card-name, zero CardId, zero deck-archetype hardcoding.
// ============================================================================

public enum SymExprKind
{
    Const = 0,
    Var,
    BinOp,
    Clamp,
    Extreme,
    Cond,
}

public enum SymBinOpKind
{
    Add = 0,
    Sub,
    Mul,
    Div,
    Mod,
}

public enum SymRelOp
{
    Eq = 0,
    Ne,
    Lt,
    Le,
    Gt,
    Ge,
}

public readonly record struct IntInterval(int Min, int Max)
{
    public static readonly IntInterval Unbounded = new(-1_000_000, 1_000_000);
    public bool IsEmpty => Min > Max;
    public bool IsSingleton => Min == Max;

    public IntInterval Intersect(IntInterval other)
        => new(Math.Max(Min, other.Min), Math.Min(Max, other.Max));

    public static IntInterval operator +(IntInterval a, IntInterval b)
        => new(SaturatingAdd(a.Min, b.Min), SaturatingAdd(a.Max, b.Max));

    public static IntInterval operator -(IntInterval a, IntInterval b)
        => new(SaturatingAdd(a.Min, -b.Max), SaturatingAdd(a.Max, -b.Min));

    private static int SaturatingAdd(int x, int y)
    {
        long sum = (long)x + y;
        return sum > 1_000_000 ? 1_000_000 : sum < -1_000_000 ? -1_000_000 : (int)sum;
    }
}

public sealed record SymVarId(ZoneScope Scope, string Key, string Slot, int TurnOffset)
{
    public override string ToString() => $"{Scope}.{Key}[{Slot}]@t+{TurnOffset}";
}

public sealed record SymExpr
{
    public SymExprKind Kind { get; init; }
    public int ConstValue { get; init; }
    public SymVarId Variable { get; init; }
    public SymBinOpKind BinOp { get; init; }
    public SymExpr Left { get; init; }
    public SymExpr Right { get; init; }
    public SymExpr Third { get; init; }
    public bool TakeMax { get; init; }
    public SymConstraint Condition { get; init; }

    public static SymExpr Const(int v) => new() { Kind = SymExprKind.Const, ConstValue = v };
    public static SymExpr Var(ZoneScope scope, string key, string slot = "$self", int turnOffset = 0)
        => new() { Kind = SymExprKind.Var, Variable = new SymVarId(scope, key, slot, turnOffset) };
    public static SymExpr Binary(SymBinOpKind op, SymExpr l, SymExpr r)
        => new() { Kind = SymExprKind.BinOp, BinOp = op, Left = l, Right = r };
    public static SymExpr Clamp(SymExpr v, SymExpr lo, SymExpr hi)
        => new() { Kind = SymExprKind.Clamp, Left = v, Right = lo, Third = hi };
    public static SymExpr Extreme(bool takeMax, SymExpr l, SymExpr r)
        => new() { Kind = SymExprKind.Extreme, TakeMax = takeMax, Left = l, Right = r };
    public static SymExpr Cond(SymConstraint cond, SymExpr thenExpr, SymExpr elseExpr)
        => new() { Kind = SymExprKind.Cond, Condition = cond, Left = thenExpr, Right = elseExpr };
}

public sealed record SymConstraint(
    SymExpr Left,
    SymRelOp Op,
    SymExpr Right,
    string Reason = "");

/// <summary>
/// SSA entity version handle tracking lifecycle boundaries:
/// bounce-to-hand resets counters/discounts, transform resets identity,
/// read-only copy preserves original in hand while spawning a fresh version,
/// and per-entity cost modifiers remain strictly bound to the target EntityVersionId.
/// </summary>
public readonly record struct EntityVersionId(int EntityId, int Version, int EntrySerial)
{
    public EntityVersionId NextVersion(int newEntrySerial = -1)
        => new(EntityId, Version + 1, newEntrySerial >= 0 ? newEntrySerial : EntrySerial);

    public override string ToString() => $"e{EntityId}.v{Version}(s{EntrySerial})";
}

public sealed class SymbolicEntityState
{
    public EntityVersionId Id { get; init; }
    public int CardId { get; init; }
    public CardKind Kind { get; init; }
    public ZoneScope Owner { get; init; }
    public ZoneRef Zone { get; set; }
    public int BaseCost { get; init; }
    public int EffectiveCost { get; set; }
    public int? StoredCost { get; set; }
    internal bool HandPriceSuppressed { get; init; }
    public int MaterialCost => StoredCost ?? BaseCost; // engine TurnRunner.FuseCards uses .Cost
    public int Attack { get; set; }
    public int Life { get; set; }
    public bool CanAttackFollower { get; set; }
    public bool CanAttackLeader { get; set; }
    public bool HasWard { get; set; }
    public bool HasStorm { get; set; }
    public bool HasRush { get; set; }
    public bool IsEvolved { get; set; }
    public bool IsSuperEvolved { get; set; }
    public bool FusedThisTurn { get; set; }
    public bool EngagedThisTurn { get; set; }
    public int AttacksThisTurn { get; set; }
    public int MaxAttacksPerTurn { get; set; } = 1;
    public int FuseCount { get; set; }
    public int FuseCost { get; set; }
    public HashSet<int> FusedKinds { get; } = new();
    public int Spellboost { get; set; }
    public IReadOnlyList<string> Traits { get; init; } = Array.Empty<string>();
    public IReadOnlyList<int> EnhanceTiers { get; init; } = Array.Empty<int>();
    internal bool HasLiveActivationBinding { get; init; }
    internal V9RuleOperator LiveActivation { get; init; }

    public SymbolicEntityState Clone()
    {
        var copy = new SymbolicEntityState
        {
            Id = Id,
            CardId = CardId,
            Kind = Kind,
            Owner = Owner,
            Zone = Zone,
            BaseCost = BaseCost,
            EffectiveCost = EffectiveCost, StoredCost = StoredCost, HandPriceSuppressed = HandPriceSuppressed,
            Attack = Attack,
            Life = Life,
            CanAttackFollower = CanAttackFollower,
            CanAttackLeader = CanAttackLeader,
            HasWard = HasWard,
            HasStorm = HasStorm,
            HasRush = HasRush,
            IsEvolved = IsEvolved,
            IsSuperEvolved = IsSuperEvolved,
            FusedThisTurn = FusedThisTurn,
            EngagedThisTurn = EngagedThisTurn,
            AttacksThisTurn = AttacksThisTurn,
            HasLiveActivationBinding=HasLiveActivationBinding, LiveActivation=LiveActivation,
            MaxAttacksPerTurn = MaxAttacksPerTurn,
            FuseCount = FuseCount,
            FuseCost = FuseCost,
            Spellboost = Spellboost,
            Traits = Traits,
            EnhanceTiers = EnhanceTiers,
        };
        foreach (int k in FusedKinds) copy.FusedKinds.Add(k);
        return copy;
    }

    public SymbolicEntityState ResetOnBounce(int newEntrySerial, int printedCost, int printedAttack, int printedLife)
    {
        return new SymbolicEntityState
        {
            Id = Id.NextVersion(newEntrySerial),
            CardId = CardId,
            Kind = Kind,
            Owner = Owner,
            Zone = ZoneRef.Hand,
            BaseCost = printedCost,
            EffectiveCost = printedCost,
            Attack = printedAttack,
            Life = printedLife,
            CanAttackFollower = false,
            CanAttackLeader = false,
            HasWard = HasWard,
            HasStorm = HasStorm,
            HasRush = HasRush,
            IsEvolved = false,
            IsSuperEvolved = false,
            FusedThisTurn = false,
            EngagedThisTurn = false,
            AttacksThisTurn = 0,
            MaxAttacksPerTurn = 1,
            FuseCount = 0,
            FuseCost = 0,
            Spellboost = 0,
            Traits = Traits,
            EnhanceTiers = EnhanceTiers,
        };
    }

    public SymbolicEntityState TransformInto(CardDef newDef, IReadOnlyList<int> newEnhanceTiers)
    {
        var kw = newDef.InnateKeywords ?? Array.Empty<SymbolId<KeywordTag>>();
        var tr = (newDef.Traits ?? Array.Empty<SymbolId<TraitTag>>()).Select(t => t.Name ?? "").ToArray();
        return new SymbolicEntityState
        {
            Id = Id.NextVersion(),
            CardId = newDef.CardId,
            Kind = newDef.Kind,
            Owner = Owner,
            Zone = Zone,
            BaseCost = newDef.BaseCost,
            EffectiveCost = newDef.BaseCost,
            Attack = newDef.BaseAttack,
            Life = newDef.BaseLife,
            CanAttackFollower = false,
            CanAttackLeader = false,
            HasWard = kw.Any(k => string.Equals(k.Name, "ward", StringComparison.OrdinalIgnoreCase)),
            HasStorm = kw.Any(k => string.Equals(k.Name, "storm", StringComparison.OrdinalIgnoreCase)),
            HasRush = kw.Any(k => string.Equals(k.Name, "rush", StringComparison.OrdinalIgnoreCase)),
            IsEvolved = false,
            IsSuperEvolved = false,
            FusedThisTurn = FusedThisTurn,
            EngagedThisTurn = false,
            AttacksThisTurn = 0,
            MaxAttacksPerTurn = 1,
            FuseCount = 0,
            FuseCost = 0,
            Spellboost = 0,
            Traits = tr,
            EnhanceTiers = newEnhanceTiers ?? Array.Empty<int>(),
        };
    }

    public SymbolicEntityState SpawnReadOnlyCopy(int freshEntityId, ZoneRef targetZone, bool exact)
    {
        return new SymbolicEntityState
        {
            Id = new EntityVersionId(freshEntityId, 1, 1),
            CardId = CardId,
            Kind = Kind,
            Owner = Owner,
            Zone = targetZone,
            BaseCost = BaseCost,
            EffectiveCost = exact ? EffectiveCost : BaseCost, StoredCost = exact ? MaterialCost : BaseCost, HandPriceSuppressed = exact && HandPriceSuppressed,
            Attack = Attack,
            Life = Life,
            CanAttackFollower = targetZone == ZoneRef.Board && Kind == CardKind.Follower && (HasStorm || HasRush),
            CanAttackLeader = targetZone == ZoneRef.Board && Kind == CardKind.Follower && HasStorm,
            HasWard = HasWard,
            HasStorm = HasStorm,
            HasRush = HasRush,
            IsEvolved = exact && IsEvolved,
            IsSuperEvolved = exact && IsSuperEvolved,
            FusedThisTurn = false,
            EngagedThisTurn = false,
            AttacksThisTurn = 0,
            MaxAttacksPerTurn = exact ? MaxAttacksPerTurn : 1,
            HasLiveActivationBinding=exact && HasLiveActivationBinding, LiveActivation=exact ? LiveActivation : null,
            FuseCount = 0,
            FuseCost = 0,
            Spellboost = exact ? Spellboost : 0,
            Traits = Traits,
            EnhanceTiers = EnhanceTiers,
        };
    }

    public string SymmetrySignature()
        => $"{Zone}|{CardId}|c={EffectiveCost}|mat={MaterialCost}|costOff={HandPriceSuppressed}|a={Attack}|l={Life}|af={(CanAttackFollower ? 1 : 0)}|al={(CanAttackLeader ? 1 : 0)}|ev={(IsSuperEvolved ? 2 : IsEvolved ? 1 : 0)}|fc={FuseCost}|fk={string.Join(",", FusedKinds.Order())}|fn={FuseCount}|att={AttacksThisTurn}/{MaxAttacksPerTurn}|ward={HasWard}|storm={HasStorm}|rush={HasRush}|sb={Spellboost}|ft={(FusedThisTurn ? 1 : 0)}|act={HasLiveActivationBinding}:{LiveActivation?.OperatorId}";
}

public sealed class SymbolicWorldState
{
    public MatchRules Rules { get; init; } = MatchRules.CreateStandard();
    public int TurnOffset { get; set; }
    public int CurrentPlayerTurn { get; set; }
    public int Pp { get; set; }
    public int MaxPp { get; set; }
    public int BonusPp { get; set; }
    public bool IsSecondPlayer { get; set; }
    public bool UsedEarlyExtraPp { get; set; }
    public bool UsedLateExtraPp { get; set; }
    public bool CanActivateExtraPp { get; set; }
    public bool UsedExtraPpThisTurn { get; set; }
    public bool ManualEvolvedThisTurn { get; set; }
    public int Ep { get; set; }
    public int Sep { get; set; }
    public int Combo { get; set; }
    public int Shadow { get; set; }
    public int Rally { get; set; }
    public int EarthSigil { get; set; }
    public int ModeBonus { get; set; }
    public int SelfLeaderLife { get; set; } = 20;
    public int EnemyLeaderLife { get; set; } = 20;
    public int EnemyLeaderEntityId { get; set; } = -1;
    public int SelfDeckCount { get; set; }
    public int EnemyDeckCount { get; set; }
    public bool SelfHasVictoryCard { get; set; }
    public bool SelfEffectWin { get; set; }
    public bool SelfGrantedExtraTurn { get; set; }
    public string SelfReplacedDeckName { get; set; }
    public int NextSyntheticEntityId { get; set; } = 900_000;
    public List<SymbolicEntityState> Entities { get; } = new();

    public int TotalAvailablePp => Pp + BonusPp;

    public int BoardCount(ZoneScope owner) => Entities.Count(e => e.Owner == owner && e.Zone == ZoneRef.Board);
    public int HandCount(ZoneScope owner) => Entities.Count(e => e.Owner == owner && e.Zone == ZoneRef.Hand);
    public int EnemyWardCount => Entities.Count(e => e.Owner == ZoneScope.Opponent && e.Zone == ZoneRef.Board && e.HasWard);

    public SymbolicWorldState Clone()
    {
        var copy = new SymbolicWorldState
        {
            Rules = Rules,
            TurnOffset = TurnOffset,
            CurrentPlayerTurn = CurrentPlayerTurn,
            Pp = Pp,
            MaxPp = MaxPp,
            BonusPp = BonusPp,
            IsSecondPlayer = IsSecondPlayer,
            UsedEarlyExtraPp = UsedEarlyExtraPp,
            UsedLateExtraPp = UsedLateExtraPp,
            CanActivateExtraPp = CanActivateExtraPp,
            UsedExtraPpThisTurn = UsedExtraPpThisTurn,
            ManualEvolvedThisTurn = ManualEvolvedThisTurn,
            Ep = Ep,
            Sep = Sep,
            Combo = Combo,
            Shadow = Shadow,
            Rally = Rally,
            EarthSigil = EarthSigil,
            ModeBonus = ModeBonus,
            SelfLeaderLife = SelfLeaderLife,
            EnemyLeaderLife = EnemyLeaderLife,
            EnemyLeaderEntityId = EnemyLeaderEntityId,
            SelfDeckCount = SelfDeckCount,
            EnemyDeckCount = EnemyDeckCount,
            SelfHasVictoryCard = SelfHasVictoryCard,
            SelfEffectWin = SelfEffectWin,
            SelfGrantedExtraTurn = SelfGrantedExtraTurn,
            SelfReplacedDeckName = SelfReplacedDeckName,
            NextSyntheticEntityId = NextSyntheticEntityId,
        };
        foreach (var e in Entities) copy.Entities.Add(e.Clone());
        return copy;
    }

    public static SymbolicWorldState FromObservableState(BattleState state, int actor, V9RuleGraph graph)
    {
        var schema = state.Schema;
        var me = state.Players[actor];
        var foe = state.Players[1 - actor];
        int turnNum = state.PlayerTurnNumber(actor);
        bool earlyTurn = turnNum <= state.Rules.ExtraPpEarlyPhaseLastTurn;
        bool canExtra = state.Rules.EnableExtraPpForSecondPlayer
            && actor != state.FirstPlayer
            && !me.UsedExtraPpThisTurn
            && (earlyTurn ? !me.UsedEarlyExtraPp : !me.UsedLateExtraPp);

        // ReadCounter already resolves the live stack via FindEarthSigil. A second
        // +1 per amulet both double-counts it and allocates a bogus shared key.
        int earthSigil = state.ReadCounter(actor, schema.Counter("earth_sigil"));

        var sym = new SymbolicWorldState
        {
            Rules = state.Rules,
            TurnOffset = 0,
            CurrentPlayerTurn = turnNum,
            Pp = state.ReadCounter(actor, schema.Counter("pp")),
            MaxPp = state.ReadCounter(actor, schema.Counter("max_pp")),
            BonusPp = me.BonusPp,
            IsSecondPlayer = actor != state.FirstPlayer,
            UsedEarlyExtraPp = me.UsedEarlyExtraPp,
            UsedLateExtraPp = me.UsedLateExtraPp,
            CanActivateExtraPp = canExtra,
            UsedExtraPpThisTurn = me.UsedExtraPpThisTurn,
            ManualEvolvedThisTurn = me.ManualEvolvedThisTurn,
            Ep = state.ReadCounter(actor, schema.Counter("ep")),
            Sep = state.ReadCounter(actor, schema.Counter("sep")),
            Combo = state.ReadCounter(actor, schema.Counter("combo")),
            Shadow = state.ReadCounter(actor, schema.Counter("shadow")),
            Rally = state.ReadCounter(actor, schema.Counter("rally")),
            EarthSigil = earthSigil,
            ModeBonus = state.ReadCounter(actor, schema.Counter("mode_count")),
            SelfLeaderLife = me.Leader?.Life ?? 0,
            EnemyLeaderLife = foe.Leader?.Life ?? 0,
            EnemyLeaderEntityId = foe.Leader?.EntityId ?? -1,
            SelfDeckCount = me.Deck.Count,
            EnemyDeckCount = foe.Deck.Count,
            SelfHasVictoryCard = me.HasVictoryCard,
            SelfGrantedExtraTurn = me.PendingExtraTurns > 0,
            SelfReplacedDeckName = me.ReplacedDeckName,
            NextSyntheticEntityId = 900_000,
        };

        var programs=V9SolverPrograms.For(graph);
        void AddVisibleEntity(RuntimeEntity re, ZoneScope scope)
        {
            if (re?.Def == null) return;
            var def = !programs.IsAlternate(re.Def) && graph.CompiledCards.TryGetValue(re.Def.CardId, out var cdef) ? cdef : re.Def;
            var playOp = graph.OperatorsByCardId.TryGetValue(def.CardId, out var ops)
                ? ops.FirstOrDefault(o => o.ActionKind == PlayerActionKind.PlayCard && !o.IsAlternateForm)
                : null;
            bool hasStorm = state.HasEffectiveKeyword(re, schema.Keyword("storm"));
            bool hasRush = state.HasEffectiveKeyword(re, schema.Keyword("rush"));
            bool hasWard = state.HasEffectiveKeyword(re, schema.Keyword("ward"));
            int maxAtk = re.KeywordValues.TryGetValue(schema.Keyword("max_attacks_per_turn"), out int ma) && ma > 0 ? ma : 1;
            bool canAttackBase = re.Zone == ZoneRef.Board && def.Kind == CardKind.Follower
                && re.AttacksThisTurn < maxAtk && !state.HasEffectiveKeyword(re, schema.Keyword("cannot_attack"))
                && (!state.HasEffectiveKeyword(re, schema.Keyword("maneuver")) || re.IsManeuvering);
            bool isVeteran = re.EnteredTurn < state.PlayerTurnNumber(re.PlayerId);
            bool canHitFollower = canAttackBase && (isVeteran || hasStorm || hasRush || re.IsEvolved || re.IsSuperEvolved)
                && !state.HasEffectiveKeyword(re, schema.Keyword("cannot_attack_followers"));
            bool canHitLeader = canAttackBase && (isVeteran || hasStorm)
                && !state.HasEffectiveKeyword(re, schema.Keyword("cannot_attack_leaders"));

            var se = new SymbolicEntityState
            {
                Id = new EntityVersionId(re.EntityId, 1, re.EntrySerial),
                CardId = def.CardId,
                Kind = def.Kind,
                Owner = scope,
                Zone = re.Zone,
                BaseCost = def.BaseCost, StoredCost = re.Cost,
                HandPriceSuppressed = scope==ZoneScope.Self && re.Zone==ZoneRef.Hand && programs.TracksHandPrice(def.CardId)
                    && (re.IsSilenced || re.NetHandCost.HasValue || (re.Def.Abilities?.Any(a=>
                        a.Trigger?.Event is CoreEvent.OnLeaveField or CoreEvent.OnSpellboost && re.IsAbilityLost(a))??false)),
                EffectiveCost = re.Zone == ZoneRef.Hand ? state.EffectiveCost(re) : re.Cost,
                Attack = re.Attack,
                Life = re.Life,
                CanAttackFollower = canHitFollower,
                CanAttackLeader = canHitLeader,
                HasWard = hasWard,
                HasStorm = hasStorm,
                HasRush = hasRush,
                IsEvolved = re.IsEvolved,
                IsSuperEvolved = re.IsSuperEvolved,
                FusedThisTurn = re.FusedThisTurn,
                EngagedThisTurn = re.EngagedThisTurn,
                HasLiveActivationBinding=scope==ZoneScope.Self,
                LiveActivation=scope==ZoneScope.Self?programs.Bind(state,re):null,
                AttacksThisTurn = re.AttacksThisTurn,
                MaxAttacksPerTurn = maxAtk,
                FuseCount = re.Counters.GetValueOrDefault(schema.Counter("fuse_count")),
                FuseCost = re.Counters.GetValueOrDefault(schema.Counter("fuse_cost")),
                Spellboost = re.Counters.GetValueOrDefault(schema.Counter("spellboost")),
                Traits = re.Traits.Select(t => t.Name ?? "").ToArray(),
                EnhanceTiers = playOp?.EnhanceTiers ?? Array.Empty<int>(),
            };
            foreach (int fk in re.FusedKinds) se.FusedKinds.Add(fk);
            sym.Entities.Add(se);
        }

        foreach (var e in me.Hand) AddVisibleEntity(e, ZoneScope.Self);
        foreach (var e in me.Board) AddVisibleEntity(e, ZoneScope.Self);
        foreach (var e in foe.Board) AddVisibleEntity(e, ZoneScope.Opponent);
        foreach (var e in foe.Hand)
            if (e.IsRevealed) AddVisibleEntity(e, ZoneScope.Opponent);

        return sym;
    }
}

public static class V9SymbolicConstraints
{
    public static IntInterval EvaluateInterval(
        SymExpr expr,
        IReadOnlyDictionary<SymVarId, IntInterval> domains)
    {
        if (expr == null) return new IntInterval(0, 0);
        switch (expr.Kind)
        {
            case SymExprKind.Const:
                return new IntInterval(expr.ConstValue, expr.ConstValue);
            case SymExprKind.Var:
                return expr.Variable != null && domains.TryGetValue(expr.Variable, out var dom)
                    ? dom : IntInterval.Unbounded;
            case SymExprKind.BinOp:
            {
                var l = EvaluateInterval(expr.Left, domains);
                var r = EvaluateInterval(expr.Right, domains);
                if (l.IsEmpty || r.IsEmpty) return new IntInterval(1, 0);
                return expr.BinOp switch
                {
                    SymBinOpKind.Add => l + r,
                    SymBinOpKind.Sub => l - r,
                    SymBinOpKind.Mul => MultiplyIntervals(l, r),
                    SymBinOpKind.Div => r.Min <= 0 && r.Max >= 0 ? IntInterval.Unbounded : DivideIntervals(l, r),
                    SymBinOpKind.Mod => r.Max <= 0 ? IntInterval.Unbounded : new IntInterval(0, Math.Max(0, r.Max - 1)),
                    _ => IntInterval.Unbounded,
                };
            }
            case SymExprKind.Clamp:
            {
                var v = EvaluateInterval(expr.Left, domains);
                var lo = EvaluateInterval(expr.Right, domains);
                var hi = EvaluateInterval(expr.Third, domains);
                if (v.IsEmpty || lo.IsEmpty || hi.IsEmpty || lo.Min > hi.Max)
                    return new IntInterval(1, 0);
                return new IntInterval(Math.Clamp(v.Min, lo.Min, hi.Max), Math.Clamp(v.Max, lo.Min, hi.Max));
            }
            case SymExprKind.Extreme:
            {
                var l = EvaluateInterval(expr.Left, domains);
                var r = EvaluateInterval(expr.Right, domains);
                return expr.TakeMax
                    ? new IntInterval(Math.Max(l.Min, r.Min), Math.Max(l.Max, r.Max))
                    : new IntInterval(Math.Min(l.Min, r.Min), Math.Min(l.Max, r.Max));
            }
            case SymExprKind.Cond:
            {
                var t = EvaluateInterval(expr.Left, domains);
                var f = EvaluateInterval(expr.Right, domains);
                return new IntInterval(Math.Min(t.Min, f.Min), Math.Max(t.Max, f.Max));
            }
            default:
                return IntInterval.Unbounded;
        }
    }

    private static IntInterval MultiplyIntervals(IntInterval a, IntInterval b)
    {
        long p1 = (long)a.Min * b.Min;
        long p2 = (long)a.Min * b.Max;
        long p3 = (long)a.Max * b.Min;
        long p4 = (long)a.Max * b.Max;
        int min = (int)Math.Clamp(Math.Min(Math.Min(p1, p2), Math.Min(p3, p4)), -1_000_000, 1_000_000);
        int max = (int)Math.Clamp(Math.Max(Math.Max(p1, p2), Math.Max(p3, p4)), -1_000_000, 1_000_000);
        return new IntInterval(min, max);
    }

    private static IntInterval DivideIntervals(IntInterval a, IntInterval b)
    {
        int[] cands = { a.Min / b.Min, a.Min / b.Max, a.Max / b.Min, a.Max / b.Max };
        return new IntInterval(cands.Min(), cands.Max());
    }

    public static bool PropagateBounds(
        IEnumerable<SymConstraint> constraints,
        Dictionary<SymVarId, IntInterval> domains,
        out string conflictReason)
    {
        conflictReason = "";
        var list = constraints.ToList();
        bool changed = true;
        int iter = 0;
        while (changed && iter++ < 16)
        {
            changed = false;
            foreach (var c in list)
            {
                var lDom = EvaluateInterval(c.Left, domains);
                var rDom = EvaluateInterval(c.Right, domains);
                if (lDom.IsEmpty || rDom.IsEmpty)
                {
                    conflictReason = string.IsNullOrEmpty(c.Reason) ? "empty_domain" : c.Reason;
                    return false;
                }

                bool satPossible = c.Op switch
                {
                    SymRelOp.Eq => !lDom.Intersect(rDom).IsEmpty,
                    SymRelOp.Ne => !(lDom.IsSingleton && rDom.IsSingleton && lDom.Min == rDom.Min),
                    SymRelOp.Lt => lDom.Min < rDom.Max,
                    SymRelOp.Le => lDom.Min <= rDom.Max,
                    SymRelOp.Gt => lDom.Max > rDom.Min,
                    SymRelOp.Ge => lDom.Max >= rDom.Min,
                    _ => true,
                };
                if (!satPossible)
                {
                    conflictReason = string.IsNullOrEmpty(c.Reason)
                        ? $"interval_conflict:{lDom.Min}..{lDom.Max} {c.Op} {rDom.Min}..{rDom.Max}"
                        : c.Reason;
                    return false;
                }

                if (c.Left.Kind == SymExprKind.Var && c.Left.Variable is { } lv)
                {
                    var cur = domains.TryGetValue(lv, out var existing) ? existing : IntInterval.Unbounded;
                    var narrowed = c.Op switch
                    {
                        SymRelOp.Eq => cur.Intersect(rDom),
                        SymRelOp.Le => cur.Intersect(new IntInterval(cur.Min, rDom.Max)),
                        SymRelOp.Lt => cur.Intersect(new IntInterval(cur.Min, rDom.Max - 1)),
                        SymRelOp.Ge => cur.Intersect(new IntInterval(rDom.Min, cur.Max)),
                        SymRelOp.Gt => cur.Intersect(new IntInterval(rDom.Min + 1, cur.Max)),
                        _ => cur,
                    };
                    if (narrowed.IsEmpty)
                    {
                        conflictReason = string.IsNullOrEmpty(c.Reason) ? $"narrowed_empty:{lv}" : c.Reason;
                        return false;
                    }
                    if (narrowed != cur)
                    {
                        domains[lv] = narrowed;
                        changed = true;
                    }
                }
            }
        }
        return true;
    }

    public static int ComputeEffectivePlayPpCost(SymbolicWorldState state, SymbolicEntityState card)
    {
        int avail = state.TotalAvailablePp;
        int basePay = Math.Max(0, card.EffectiveCost);
        int tier = 0;
        foreach (int t in card.EnhanceTiers)
            if (avail >= t && t >= basePay && t > tier)
                tier = t;
        return tier > 0 ? tier : basePay;
    }

    public static bool ValidateActionPreconditions(
        SymbolicWorldState state,
        V9RuleOperator op,
        SymbolicEntityState subject,
        IReadOnlyList<SymbolicEntityState> materials,
        out string failReason)
    {
        failReason = "";
        if (op.ActionKind == PlayerActionKind.PlayCard)
        {
            if (subject == null || subject.Zone != ZoneRef.Hand || subject.Owner != ZoneScope.Self)
            {
                failReason = "subject_not_in_hand";
                return false;
            }
            int cost = ComputeEffectivePlayPpCost(state, subject);
            if (state.TotalAvailablePp < cost)
            {
                failReason = $"pp_shortfall:need={cost},avail={state.TotalAvailablePp}";
                return false;
            }
            if (subject.Kind is CardKind.Follower or CardKind.Amulet
                && state.BoardCount(ZoneScope.Self) >= state.Rules.MaxBoardSize)
            {
                failReason = $"board_full:{state.BoardCount(ZoneScope.Self)}>={state.Rules.MaxBoardSize}";
                return false;
            }
            return true;
        }

        if (op.ActionKind == PlayerActionKind.FuseCards)
        {
            if (subject == null || subject.Zone != ZoneRef.Hand || subject.Owner != ZoneScope.Self)
            {
                failReason = "fuse_base_not_in_hand";
                return false;
            }
            if (subject.FusedThisTurn)
            {
                failReason = "already_fused_this_turn";
                return false;
            }
            if (materials == null || materials.Count == 0)
            {
                failReason = "no_fuse_materials";
                return false;
            }
            var seen = new HashSet<EntityVersionId>();
            foreach (var m in materials)
            {
                if (m == null || m.Zone != ZoneRef.Hand || m.Owner != ZoneScope.Self || m.Id == subject.Id)
                {
                    failReason = "invalid_fuse_material";
                    return false;
                }
                if (!seen.Add(m.Id))
                {
                    failReason = "duplicate_fuse_material";
                    return false;
                }
            }
            return true;
        }

        if (op.ActionKind == PlayerActionKind.EngageAmulet)
        {
            if (subject == null || subject.Owner!=ZoneScope.Self || subject.Zone != ZoneRef.Board || subject.EngagedThisTurn ||
                (subject.HasLiveActivationBinding && subject.LiveActivation!=op) ||
                V9SolverPrograms.Fee(op)>state.TotalAvailablePp)
            {
                failReason = "cannot_engage_amulet";
                return false;
            }
            return true;
        }

        if (op.ActionKind is PlayerActionKind.Evolve or PlayerActionKind.SuperEvolve)
        {
            if (state.ManualEvolvedThisTurn)
            {
                failReason = "already_evolved_this_turn";
                return false;
            }
            bool isSuper = op.ActionKind == PlayerActionKind.SuperEvolve;
            int unlockTurn = isSuper
                ? (state.IsSecondPlayer ? state.Rules.SuperEvolveUnlockTurnSecondPlayer : state.Rules.SuperEvolveUnlockTurnFirstPlayer)
                : (state.IsSecondPlayer ? state.Rules.EvolveUnlockTurnSecondPlayer : state.Rules.EvolveUnlockTurnFirstPlayer);
            if (state.CurrentPlayerTurn < unlockTurn)
            {
                failReason = isSuper ? "super_evolve_locked" : "evolve_locked";
                return false;
            }
            int pts = isSuper ? state.Sep : state.Ep;
            if (pts <= 0)
            {
                failReason = "no_evolution_points";
                return false;
            }
            if (subject == null || subject.Zone != ZoneRef.Board || subject.IsEvolved || subject.Kind != CardKind.Follower)
            {
                failReason = "invalid_evolve_target";
                return false;
            }
            return true;
        }

        if (op.ActionKind == PlayerActionKind.UseExtraPp)
        {
            if (!state.CanActivateExtraPp || state.UsedExtraPpThisTurn)
            {
                failReason = "extra_pp_unavailable";
                return false;
            }
            return true;
        }

        if (op.ActionKind == PlayerActionKind.Attack)
        {
            bool wantsLeader = op.OperatorId == "core:attack_leader";
            if (subject == null || subject.Zone != ZoneRef.Board || subject.Kind != CardKind.Follower
                || subject.AttacksThisTurn >= subject.MaxAttacksPerTurn
                || (wantsLeader ? !subject.CanAttackLeader : !subject.CanAttackFollower))
            {
                failReason = wantsLeader ? "attacker_cannot_attack_leader" : "attacker_not_ready";
                return false;
            }
            if (wantsLeader && state.EnemyWardCount > 0)
            {
                failReason = "blocked_by_enemy_ward";
                return false;
            }
            return true;
        }

        return true;
    }

    public static void AdvanceAcrossOwnTurnBoundary(SymbolicWorldState state)
    {
        state.TurnOffset++;
        state.CurrentPlayerTurn++;
        state.Combo = 0;
        state.BonusPp = 0;
        state.UsedExtraPpThisTurn = false;
        state.ManualEvolvedThisTurn = false;
        state.MaxPp = Math.Min(state.Rules.MaxPpCap, state.MaxPp + state.Rules.PpGainPerTurn);
        state.Pp = state.MaxPp;
        if (state.Rules.EnableExtraPpForSecondPlayer && state.IsSecondPlayer)
        {
            bool early = state.CurrentPlayerTurn <= state.Rules.ExtraPpEarlyPhaseLastTurn;
            state.CanActivateExtraPp = early ? !state.UsedEarlyExtraPp : !state.UsedLateExtraPp;
        }
        else
        {
            state.CanActivateExtraPp = false;
        }

        foreach (var e in state.Entities)
        {
            e.FusedThisTurn = false;
            e.EngagedThisTurn = false;
            e.AttacksThisTurn = 0;
            if (e.Zone == ZoneRef.Board && e.Owner == ZoneScope.Self && e.Kind == CardKind.Follower)
            {
                e.CanAttackFollower = true;
                e.CanAttackLeader = true;
            }
        }
    }

    public static List<List<SymbolicEntityState>> SelectKnapsackFusionMaterialSets(
        SymbolicEntityState baseCard,
        IReadOnlyList<SymbolicEntityState> eligibleMaterials,
        int minFuseCost,
        int minFuseCount,
        int minFuseKinds,
        int maxSets = 8)
    {
        var results = new List<List<SymbolicEntityState>>();
        if (eligibleMaterials == null || eligibleMaterials.Count == 0) return results;

        var buckets = eligibleMaterials
            .Where(m => m.Id != baseCard.Id && m.Zone == ZoneRef.Hand)
            .GroupBy(m => $"{m.CardId}:{m.MaterialCost}:{m.EffectiveCost}")
            .Select(g => g.OrderBy(x => x.Id.EntityId).ToList())
            .OrderByDescending(g => g[0].MaterialCost)
            .ThenBy(g => g[0].CardId)
            .ToList();

        var chosen = new List<SymbolicEntityState>();
        var seenSignatures = new HashSet<string>(StringComparer.Ordinal);

        void Search(int bucketIdx, int curCost, int curCount, HashSet<int> curKinds)
        {
            if (results.Count >= maxSets) return;
            if (curCount > 0
                && baseCard.FuseCost + curCost >= minFuseCost
                && baseCard.FuseCount + curCount >= minFuseCount
                && curKinds.Count >= minFuseKinds)
            {
                string sig = string.Join(",", chosen.Select(x => $"{x.CardId}:{x.MaterialCost}:{x.EffectiveCost}").OrderBy(s => s, StringComparer.Ordinal));
                if (seenSignatures.Add(sig))
                    results.Add(new List<SymbolicEntityState>(chosen));
                return;
            }
            if (bucketIdx >= buckets.Count) return;

            int remMaxCost = 0, remMaxCount = 0;
            for (int b = bucketIdx; b < buckets.Count; b++)
            {
                remMaxCount += buckets[b].Count;
                remMaxCost += buckets[b].Count * Math.Max(0, buckets[b][0].MaterialCost);
            }
            if (baseCard.FuseCost + curCost + remMaxCost < minFuseCost) return;
            if (baseCard.FuseCount + curCount + remMaxCount < minFuseCount) return;

            var bucket = buckets[bucketIdx];
            int maxTake = Math.Min(bucket.Count, Math.Max(1, Math.Max(minFuseCount - (baseCard.FuseCount + curCount), 4)));
            for (int take = maxTake; take >= 0; take--)
            {
                for (int k = 0; k < take; k++) chosen.Add(bucket[k]);
                bool addedKind = take > 0 && curKinds.Add(bucket[0].CardId);
                Search(bucketIdx + 1, curCost + take * bucket[0].MaterialCost, curCount + take, curKinds);
                if (addedKind) curKinds.Remove(bucket[0].CardId);
                for (int k = 0; k < take; k++) chosen.RemoveAt(chosen.Count - 1);
            }
        }

        Search(0, 0, 0, new HashSet<int>(baseCard.FusedKinds));
        return results;
    }
}
