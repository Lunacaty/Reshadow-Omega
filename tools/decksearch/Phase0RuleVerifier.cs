using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch;

internal static class Phase0RuleVerifier
{
    public static int Run()
    {
        var results = new List<(string Name, bool Passed, string Detail)>
        {
            VerifyCrossTurnSummoningSickness(),
            VerifyCrestCountdownOnlyOnOwnerTurn(),
            VerifySecondPlayerExtraPpNoRefund(),
            VerifyEightHandAmuletCountdownAndPendingChoice(),
        };

        int failed = 0;
        foreach (var (name, passed, detail) in results)
        {
            Console.WriteLine($"[{(passed ? "PASS" : "FAIL")}] {name}: {detail}");
            if (!passed) failed++;
        }

        Console.WriteLine(failed == 0
            ? "Phase 0 rules verification: ALL 4 PASS."
            : $"Phase 0 rules verification: {failed} FAILED.");
        return failed == 0 ? 0 : 1;
    }

    private static (string, bool, string) VerifyCrossTurnSummoningSickness()
    {
        var st = new BattleState(seed: 9001);
        st.FirstPlayer = 0;
        var tr = new TurnRunner(st, st.Schema);
        var vm = new CardVm(st);
        var cr = new CombatResolver(st, st.Schema);

        st.RegisterCard(new CardDef { CardId = 91000, Name = "Leader", Kind = CardKind.Leader, BaseLife = 20 });
        st.RegisterCard(new CardDef { CardId = 91001, Name = "Filler", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 2, BaseLife = 2 });
        st.Players[0].Leader = st.CreateEntity(91000, ZoneRef.Leader, 0);
        st.Players[1].Leader = st.CreateEntity(91000, ZoneRef.Leader, 1);
        for (int i = 0; i < 10; i++)
        {
            st.CreateEntity(91001, ZoneRef.Deck, 0);
            st.CreateEntity(91001, ZoneRef.Deck, 1);
        }

        tr.StartTurn(0, vm);
        var giftedToSecond = st.SpawnCard(91001, ZoneRef.Board, 1);
        int enteredWhenGifted = giftedToSecond.EnteredTurn;
        tr.EndTurn(0, vm);

        tr.StartTurn(1, vm);
        bool giftedCanFace = cr.CanAttack(giftedToSecond, st.Players[0].Leader, out var giftedReason);

        var ownSummoned = st.SpawnCard(91001, ZoneRef.Board, 1);
        bool ownBlockedFace = !cr.CanAttack(ownSummoned, st.Players[0].Leader, out _);

        bool ok = enteredWhenGifted < st.PlayerTurnNumber(1) && giftedCanFace && ownBlockedFace;
        return ("a. 跨回合召唤失调（先手给后手召怪，后手可直接打脸；己方当回合召怪仍失调）", ok,
            $"entered={enteredWhenGifted}, p1Turn={st.PlayerTurnNumber(1)}, giftedCanFace={giftedCanFace}({giftedReason}), ownBlockedFace={ownBlockedFace}");
    }

    private static (string, bool, string) VerifyCrestCountdownOnlyOnOwnerTurn()
    {
        var st = new BattleState(seed: 9002);
        st.FirstPlayer = 0;
        var tr = new TurnRunner(st, st.Schema);
        var vm = new CardVm(st);

        st.RegisterCard(new CardDef { CardId = 91002, Name = "Filler", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 });
        st.RegisterCard(new CardDef { CardId = 91003, Name = "TestCrest", Kind = CardKind.Crest, BaseCost = 0 });
        for (int i = 0; i < 10; i++)
        {
            st.CreateEntity(91002, ZoneRef.Deck, 0);
            st.CreateEntity(91002, ZoneRef.Deck, 1);
        }

        var cdKey = st.Schema.Counter("countdown");
        tr.StartTurn(0, vm);
        var crest = st.CreateEntity(91003, ZoneRef.CrestArea, 0);
        crest.Counters[cdKey] = 2;
        tr.EndTurn(0, vm);

        tr.StartTurn(1, vm);
        int cdAfterOpponentStart = crest.Counters[cdKey];
        tr.EndTurn(1, vm);

        tr.StartTurn(0, vm);
        int cdAfterOwnerStart = crest.Counters[cdKey];

        bool ok = cdAfterOpponentStart == 2 && cdAfterOwnerStart == 1;
        return ("b. 纹章吟唱仅在拥有者回合开始减 1", ok,
            $"afterOpponentStart={cdAfterOpponentStart}, afterOwnerStart={cdAfterOwnerStart}");
    }

    private static (string, bool, string) VerifySecondPlayerExtraPpNoRefund()
    {
        var st = new BattleState(seed: 9003);
        st.FirstPlayer = 0;
        var tr = new TurnRunner(st, st.Schema);
        var vm = new CardVm(st);

        st.RegisterCard(new CardDef { CardId = 91004, Name = "Filler", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 });
        for (int i = 0; i < 10; i++)
        {
            st.CreateEntity(91004, ZoneRef.Deck, 0);
            st.CreateEntity(91004, ZoneRef.Deck, 1);
        }

        tr.StartTurn(0, vm);
        tr.EndTurn(0, vm);

        tr.StartTurn(1, vm);
        bool activated = tr.UseExtraPp(1);
        bool usedEarlyImmediately = st.Players[1].UsedEarlyExtraPp;
        bool spentNormalOnly = tr.SpendPp(1, 1);
        int bonusLeftBeforeEnd = st.Players[1].BonusPp;
        bool cancelled = tr.CanCancelExtraPp(1) && tr.UseExtraPp(1);
        bool cleanCancel = st.Players[1].BonusPp == 0 && !st.Players[1].UsedExtraPpThisTurn
            && !st.Players[1].UsedEarlyExtraPp && st.ReadCounter(1, st.Schema.Counter("pp")) == 0;
        bool reactivated = tr.UseExtraPp(1);
        tr.EndTurn(1, vm);

        tr.StartTurn(0, vm);
        tr.EndTurn(0, vm);

        tr.StartTurn(1, vm);
        // SV:WB 官方规则：上回合激活 Extra PP 但未花到 BonusPp 时返还次数，本回合仍可激活；一旦花到 BonusPp 则消耗且不可复用
        bool canReuseAfterRefund = tr.CanUseExtraPp(1);
        bool reuseAttempt = tr.UseExtraPp(1);
        bool spentIntoBonus = tr.SpendPp(1, 3); // 2 普通 PP + 1 BonusPp
        bool usedEarlyAfterSpend = st.Players[1].UsedEarlyExtraPp;
        st.WriteCounter(1, st.Schema.Counter("pp"), 1); // 模拟支付后牌效回 1 PP
        bool cannotCancelAfterSpend = !tr.CanCancelExtraPp(1) && !tr.UseExtraPp(1);
        tr.EndTurn(1, vm);

        tr.StartTurn(0, vm);
        tr.EndTurn(0, vm);
        tr.StartTurn(1, vm);
        bool canReuseAfterConsume = tr.CanUseExtraPp(1);

        bool ok = activated && !usedEarlyImmediately && spentNormalOnly && bonusLeftBeforeEnd == 1
                  && cancelled && cleanCancel && reactivated && canReuseAfterRefund && reuseAttempt
                  && spentIntoBonus && usedEarlyAfterSpend && cannotCancelAfterSpend && !canReuseAfterConsume;
        return ("c. 后手 Extra PP 同回合撤销和重新激活、未花返还、花掉即消耗", ok,
            $"cancelled={cancelled}, cleanCancel={cleanCancel}, reactivated={reactivated}, refunded={canReuseAfterRefund}, spentBonus={spentIntoBonus}, cannotCancelAfterSpend={cannotCancelAfterSpend}, canReuseAfterConsume={canReuseAfterConsume}");
    }

    private static (string, bool, string) VerifyEightHandAmuletCountdownAndPendingChoice()
    {
        var st1 = new BattleState(seed: 9004);
        st1.FirstPlayer = 0;
        var tr1 = new TurnRunner(st1, st1.Schema);
        var vm1 = new CardVm(st1);

        st1.RegisterCard(new CardDef { CardId = 91010, Name = "DeckCard", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 });
        st1.RegisterCard(new CardDef { CardId = 91011, Name = "TokenCard", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 });
        st1.RegisterCard(new CardDef
        {
            CardId = 91012,
            Name = "CountdownAddHandAmulet",
            Kind = CardKind.Amulet,
            BaseCost = 1,
            Abilities = new[]
            {
                new AbilityDef
                {
                    Trigger = TriggerSpec.Of(CoreEvent.OnDestroy),
                    Body = new EffectNode[]
                    {
                        new SpawnCardNode { CardId = 91011, ToZone = ZoneRef.Hand, ToOwner = ZoneScope.Self, Count = NumExpr.Const(1) },
                    },
                },
            },
        });

        for (int i = 0; i < 8; i++) st1.CreateEntity(91010, ZoneRef.Hand, 0);
        for (int i = 0; i < 5; i++) st1.CreateEntity(91010, ZoneRef.Deck, 0);
        for (int i = 0; i < 5; i++) st1.CreateEntity(91010, ZoneRef.Deck, 1);

        var am1 = st1.CreateEntity(91012, ZoneRef.Board, 0);
        am1.Counters[st1.Schema.Counter("countdown")] = 1;
        int deckBefore1 = st1.Players[0].Deck.Count;

        tr1.StartTurn(0, vm1);
        bool tokenInHand1 = st1.Players[0].Hand.Any(c => c.Def?.CardId == 91011);
        int handAfter1 = st1.Players[0].Hand.Count;
        int deckAfter1 = st1.Players[0].Deck.Count;
        bool sub1Ok = tokenInHand1 && handAfter1 == 9 && deckAfter1 == deckBefore1 - 1;

        var st2 = new BattleState(seed: 9005);
        st2.FirstPlayer = 0;
        var tr2 = new TurnRunner(st2, st2.Schema);
        var vm2 = new CardVm(st2);

        st2.RegisterCard(new CardDef { CardId = 91020, Name = "DeckCard2", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 });
        st2.RegisterCard(new CardDef { CardId = 91021, Name = "ChoiceTokenA", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 });
        st2.RegisterCard(new CardDef { CardId = 91022, Name = "ChoiceTokenB", Kind = CardKind.Follower, BaseCost = 1, BaseAttack = 1, BaseLife = 1 });
        st2.RegisterCard(new CardDef
        {
            CardId = 91023,
            Name = "CountdownChoiceAmulet",
            Kind = CardKind.Amulet,
            BaseCost = 1,
            Abilities = new[]
            {
                new AbilityDef
                {
                    Trigger = TriggerSpec.Of(CoreEvent.OnDestroy),
                    Body = new EffectNode[]
                    {
                        new BranchModeNode
                        {
                            Kind = ModeDispatchKind.Choose,
                            PickCount = NumExpr.Const(1),
                            Options = new IReadOnlyList<EffectNode>[]
                            {
                                new EffectNode[] { new SpawnCardNode { CardId = 91021, ToZone = ZoneRef.Hand, ToOwner = ZoneScope.Self, Count = NumExpr.Const(1) } },
                                new EffectNode[] { new SpawnCardNode { CardId = 91022, ToZone = ZoneRef.Hand, ToOwner = ZoneScope.Self, Count = NumExpr.Const(1) } },
                            },
                        },
                    },
                },
            },
        });

        for (int i = 0; i < 8; i++) st2.CreateEntity(91020, ZoneRef.Hand, 0);
        for (int i = 0; i < 5; i++) st2.CreateEntity(91020, ZoneRef.Deck, 0);
        for (int i = 0; i < 5; i++) st2.CreateEntity(91020, ZoneRef.Deck, 1);

        var am2 = st2.CreateEntity(91023, ZoneRef.Board, 0);
        am2.Counters[st2.Schema.Counter("countdown")] = 1;
        int deckBefore2 = st2.Players[0].Deck.Count;

        tr2.StartTurn(0, vm2);
        bool hasPending = vm2.Pending != null;
        int handWhilePending = st2.Players[0].Hand.Count;
        int deckWhilePending = st2.Players[0].Deck.Count;

        bool submitted = false;
        if (hasPending)
        {
            vm2.SubmitChoice(vm2.Pending.ChoiceId, new[] { 0 });
            submitted = true;
        }
        vm2.StepUntilBlocked();
        bool pendingCleared = vm2.Pending == null;
        bool choiceTokenInHand = st2.Players[0].Hand.Any(c => c.Def?.CardId == 91021);
        int handAfter2 = st2.Players[0].Hand.Count;
        int deckAfter2 = st2.Players[0].Deck.Count;

        bool sub2Ok = hasPending && handWhilePending == 8 && deckWhilePending == deckBefore2
                      && submitted && pendingCleared && choiceTokenInHand && handAfter2 == 9 && deckAfter2 == deckBefore2 - 1;

        bool ok = sub1Ok && sub2Ok;
        return ("d. 8 手牌护符倒计时先加牌到 9 再回合抽牌爆牌，且挂起抉择不会提前抽牌", ok,
            $"sub1(token={tokenInHand1},hand={handAfter1},deck={deckBefore1}->{deckAfter1}), sub2(pending={hasPending},handPending={handWhilePending},deckPending={deckWhilePending},choiceToken={choiceTokenInHand},handAfter={handAfter2},deckAfter={deckAfter2})");
    }
}
