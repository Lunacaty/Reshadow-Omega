using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

public sealed partial class V8ConstraintSolver
{
    private record Link(V8RuleOp Writer, V8ResourceTag Resource, V8RuleOp Reader);
    private IEnumerable<V8PolicyGraph> RegressRoutes(V8WinMode mode, V8RuleOp goal, int magnitude)
    {
        // Breadth layers, then most constrained open read. A single writer may discharge
        // several compatible reads; consumptions always require distinct instances.
        var layer = new List<List<Link>> { new() };
        for (int depth = 2; depth <= _maxDepth && layer.Count != 0; depth++)
        {
            var next = new List<List<Link>>();
            foreach (var chain in layer)
            {
                var tail = chain.Select(x => x.Writer).Append(goal).ToList();
                foreach (var reader in tail)
                foreach (var (tag, providers) in SelectMostConstrainedNeeds(reader))
                {
                    if (chain.Any(x => x.Reader == reader && x.Resource == tag)) continue;
                    foreach (var writer in providers.Where(op => !tail.Contains(op)).Take(3))
                    {
                        if (next.Count >= 24) break;
                        var expanded = new List<Link> { new(writer, tag, reader) };
                        expanded.AddRange(chain);
                        var result = CompileRoute(mode, expanded, goal, magnitude);
                        if (result == null) continue;
                        next.Add(expanded);
                    }
                }
            }
            foreach (var chain in next.Take(2)) yield return CompileRoute(mode, chain, goal, magnitude);
            layer = next;
        }
    }

    private V8PolicyGraph CompileRoute(V8WinMode mode, List<Link> chain, V8RuleOp goal, int magnitude)
    {
        var plan = new V8PolicyGraph
        {
            RulesHash = _index.RulesHash, WinMode = mode, DependencyDepth = chain.Count + 1,
            FallbackMode = V8FallbackMode.Replan,
            SymbolicInequality = string.Join(" & ", chain.Select(x =>
                $"{x.Writer.AstSignature}->{x.Resource.Kind}:{x.Resource.Key}->{x.Reader.AstSignature}")) + $" >= {magnitude}",
        };
        plan.Nodes.Add(new() { NodeId = 0, Kind = V8NodeKind.Root, OperatorAstSignature = "ROOT" });
        int offset = 0, pp = 0, previous = 0;
        var bound = new Dictionary<string, V8PolicyNode>();
        void Add(V8RuleOp op)
        {
            int id = plan.Nodes.Count;
            var node = new V8PolicyNode
            {
                NodeId = id, OperatorId = op.OpId, OperatorAstSignature = op.AstSignature,
                ActionKind = op.ActionKind, TargetCardId = op.CardId, TurnOffset = offset,
                EstimatedPpCost = op.BaseCost, EstimatedProgress = op.StaticNumericMagnitude,
                Guards = BuildObservableGuardsFor(op, 0), // actual legal menu checks dynamic cost
            };
            plan.Nodes.Add(node);
            bool cross = previous > 0 && plan.Nodes[previous].ActionKind == PlayerActionKind.EndTurn;
            plan.OrderEdges.Add(new() { FromNodeId = previous, ToNodeId = id, Kind = previous == 0
                ? V8OrderKind.MustPrecede : cross ? V8OrderKind.CrossTurnPreserve : V8OrderKind.SameTurn });
            if (previous != 0)
            {
                plan.ObsBranches.Add(new()
                {
                    FromNodeId = previous, ToNodeId = id,
                    ObservationKind = cross ? "next_turn_draw_and_opponent_action" : "same_turn_post_trigger",
                    Condition = new() { Op = V8GuardOp.Always },
                });
            }
            previous = id;
            plan.RequiredPpTotal += op.BaseCost;
            plan.RequiredTurns = Math.Max(plan.RequiredTurns, offset + 1);
            bound[op.OpId] = node;
            pp += op.BaseCost;
            if (op.ActionKind == PlayerActionKind.EndTurn) { offset++; pp = 0; }
        }
        foreach (var op in chain.Select(x => x.Writer).Append(goal))
        {
            if (pp > 0 && pp + op.BaseCost > _index.MaxPpCap && op.ActionKind != PlayerActionKind.EndTurn
                && !chain.Any(x => x.Writer.WriteChannels.Contains(V8EffectChannel.PpRampOrRecover)
                    || x.Writer.WriteChannels.Contains(V8EffectChannel.CostReduction)))
                Add(_index.Operators.First(x => x.ActionKind == PlayerActionKind.EndTurn));
            Add(op);
        }
        foreach (var link in chain)
        {
            var from = bound[link.Writer.OpId];
            var to = bound[link.Reader.OpId];
            bool reset = link.Resource.ResetsAtTurnEnd;
            int produced = from.TurnOffset + (from.ActionKind == PlayerActionKind.EndTurn ? 1 : 0);
            if (reset && produced != to.TurnOffset) return null;
            plan.ResourceDeps.Add(new()
            {
                ResourceKey = $"{link.Resource.Kind}:{link.Resource.Key}",
                Role = produced < to.TurnOffset ? V8ResourceRole.Preserve : V8ResourceRole.Create,
                ProducerNodeId = from.NodeId, ConsumerNodeId = to.NodeId,
                ResetsAtTurnEnd = reset, EntityBoundDiscount = link.Writer.WriteChannels.Contains(V8EffectChannel.CostReduction),
            });
        }
        plan.Nodes.Add(new() { NodeId = plan.Nodes.Count, Kind = V8NodeKind.TerminalGoal,
            OperatorAstSignature = $"GOAL:{mode}", TurnOffset = plan.RequiredTurns - 1 });
        plan.OrderEdges.Add(new() { FromNodeId = previous, ToNodeId = plan.Nodes.Count - 1 });
        return plan;
    }

    // Start regression from providers present in this information set, rather
    // than letting expensive absent cards occupy the entire offline shortlist.
    internal IEnumerable<V8PolicyGraph> RegressVisibleSources(BattleState state, int actor)
    {
        var own = state.Players[actor];
        var seen = new HashSet<string>();
        foreach (var subject in own.Hand.OrderBy(x => state.EffectiveCost(x)))
        {
            if (!_index.ByCardId.TryGetValue(subject.Def.CardId, out var ops)) continue;
            foreach (var op in ops.Where(x => x.ActionKind == PlayerActionKind.PlayCard))
            {
                var mode = op.WriteChannels.Contains(V8EffectChannel.EnemyLeaderDamage) ? V8WinMode.EnemyLeaderZero
                    : op.WriteChannels.Contains(V8EffectChannel.OwnLeaderHeal) ? V8WinMode.SurvivalDefense
                    : V8WinMode.ResourceSetup;
                int magnitude = mode == V8WinMode.EnemyLeaderZero ? state.Players[1-actor].Leader.Life : 1;
                foreach (var plan in RegressRoutes(mode, op, magnitude))
                {
                    if (plan.Nodes.Any(n => n.TargetCardId > 0 && !own.Hand.Any(e => e.Def.CardId == n.TargetCardId)))
                        continue;
                    string key = plan.ComputeStructuralHash();
                    if (!seen.Add(key)) continue;
                    plan.PlanId = $"ast_visible_{key}";
                    yield return plan;
                    if (seen.Count == 16) yield break;
                }
            }
        }
    }

    private static V8EntityBinding BindEntity(RuntimeEntity e, string slot, BattleState state)
        => new() { Slot = slot, EntityId = e.EntityId, EntrySerial = e.EntrySerial, CardId = e.Def?.CardId ?? -1,
            Zone = e.Zone, EffectiveCost = slot == "target" ? 0 : state.EffectiveCost(e) };

    private static bool BindRemainingVisible(V8PolicyGraph graph, PlayerAction first, BattleState state, int actor)
    {
        var consumed = first.Materials?.Select(x => x.EntityId).ToHashSet() ?? new();
        if (first.Kind == PlayerActionKind.PlayCard) consumed.Add(first.Subject.EntityId);
        foreach (var n in graph.Nodes.Where(n => n.ActionKind == PlayerActionKind.PlayCard && n.TargetCardId > 0))
        {
            if (n.Kind == V8NodeKind.LoopUnroll && n.LoopCount > 1)
            {
                // Never bind several plays to the same stale object. Rebind from each observed legal menu.
                if (state.Players[actor].Hand.Count(e => e.Def.CardId == n.TargetCardId) < n.LoopCount) return false;
                n.Bindings.Clear();
                continue;
            }
            if (n.Bindings.Count != 0) continue;
            var subject = state.Players[actor].Hand.FirstOrDefault(e => e.Def.CardId == n.TargetCardId && !consumed.Contains(e.EntityId));
            if (subject == null)
            {
                // A genuinely created/drawn entity may be bound later, never by inspecting the deck.
                if (n.TurnOffset == 0 && graph.Nodes.TakeWhile(x => x != n).All(x => x.TargetCardId <= 0)) return false;
                continue;
            }
            consumed.Add(subject.EntityId);
            n.Bindings.Add(BindEntity(subject, "subject", state));
        }
        return true;
    }

    internal static V8PolicyNode BoundAction(PlayerAction act, BattleState state, int id, int offset)
    {
        int cid = act.Subject?.Def?.CardId ?? -1;
        var node = new V8PolicyNode
        {
            NodeId = id, ActionKind = act.Kind, TargetCardId = cid, TurnOffset = offset,
            OperatorId = act.Kind switch
            {
                PlayerActionKind.PlayCard => $"card:{cid}:play",
                PlayerActionKind.FuseCards => $"card:{cid}:fuse",
                PlayerActionKind.EngageAmulet => $"card:{cid}:engage",
                PlayerActionKind.Attack => act.Target?.Zone == ZoneRef.Leader ? "core:attack_leader" : "core:attack_follower",
                PlayerActionKind.EndTurn => "core:end_turn_advance",
                PlayerActionKind.UseExtraPp => "core:use_extra_pp",
                PlayerActionKind.SuperEvolve => "core:super_evolve",
                _ => $"core:{act.Kind.ToString().ToLowerInvariant()}",
            },
            OperatorAstSignature = $"VISIBLE:{act.Kind}",
            EstimatedPpCost = act.Kind == PlayerActionKind.PlayCard ? state.EffectiveCost(act.Subject) : 0,
        };
        if (act.Subject != null) node.Bindings.Add(BindEntity(act.Subject, "subject", state));
        if (act.Target != null) node.Bindings.Add(BindEntity(act.Target, "target", state));
        if (act.Materials != null)
            foreach (var m in act.Materials) node.Bindings.Add(BindEntity(m, "material", state));
        return node;
    }

    // Turn a learned pair of legal, already-observable pointers into a program
    // outside the cached proposals. Semantic links come only from rule ASTs.
    // This is not a guarantee that the second action will remain possible.
    internal V8BindingResult BindDecodedPair(MatchRunner runner, PlayerAction a, PlayerAction b,bool verify)
    {
        var s=runner.State;
        int seat=runner.ActivePlayer;
        var removed=a.Materials?.Select(m=>m.EntityId).ToHashSet()??new();
        if (a.Kind==PlayerActionKind.PlayCard && a.Subject!=null) removed.Add(a.Subject.EntityId);
        if ((b.Subject!=null && removed.Contains(b.Subject.EntityId))
            || (b.Target!=null && removed.Contains(b.Target.EntityId))
            || (b.Materials?.Any(m=>removed.Contains(m.EntityId))??false)) return null;
        bool next=a.Kind==PlayerActionKind.EndTurn;
        var one=BoundAction(a,s,1,0);
        var two=BoundAction(b,s,2,next?1:0);
        var first=_index.Operators.FirstOrDefault(x=>x.OpId==one.OperatorId);
        var second=_index.Operators.FirstOrDefault(x=>x.OpId==two.OperatorId);
        if (first==null || second==null) return null;
        var g=new V8PolicyGraph {
            RulesHash=_index.RulesHash, WinMode=V8WinMode.ResourceSetup, DependencyDepth=2,
            RequiredTurns=next?2:1,RequiredPpTotal=one.EstimatedPpCost+two.EstimatedPpCost,
            Nodes=new(){new(){NodeId=0,Kind=V8NodeKind.Root},one with {OperatorAstSignature=first.AstSignature},
                two with{OperatorAstSignature=second.AstSignature}},
            OrderEdges=new(){new(){FromNodeId=0,ToNodeId=1},new(){FromNodeId=1,ToNodeId=2,
                Kind=next?V8OrderKind.CrossTurnPreserve:V8OrderKind.SameTurn}},
            ObsBranches=new(){new(){FromNodeId=1,ToNodeId=2,
                ObservationKind=next?"after_opponent_and_draw_legal":"post_resolution_legal",
                Condition=new(){Op=V8GuardOp.TurnGe,Threshold=s.PlayerTurnNumber(seat)+(next?1:0)}}},
        };
        foreach(var w in first.Writes)
        foreach(var r in second.Reads.Concat(second.Consumes).Distinct())
        {
            if (w.Kind!=r.Kind || w.Key!=r.Key || w.Scope!=r.Scope ||
                (next&&(w.ResetsAtTurnEnd||r.ResetsAtTurnEnd))) continue;
            g.ResourceDeps.Add(new(){ProducerNodeId=1,ConsumerNodeId=2,ResourceKey=w.Kind+":"+w.Key,
                Role=second.Consumes.Contains(r)?V8ResourceRole.Consume:V8ResourceRole.Read,
                ResetsAtTurnEnd=w.ResetsAtTurnEnd||r.ResetsAtTurnEnd});
        }
        g.PlanId="neural_pair_"+g.ComputeStructuralHash();
        return BindPrepared(runner,g,a,verify);
    }

    internal static string OpeningKey(V8PolicyGraph graph, List<PlayerAction> legal)
    {
        var node = graph.Nodes.FirstOrDefault(n => n.ActionKind != null);
        if (node == null) return "";
        int idx = V8PlanExecutor.FindAllMatchingActionIndices(node, legal).FirstOrDefault(-1);
        return idx < 0 ? "" : V8PlanExecutor.FormatActionKey(legal[idx]);
    }

    private IEnumerable<(V8PolicyGraph Plan, PlayerAction Action, List<string> Conflicts)> BuildObservableAlternatives(
        List<PlayerAction> legal, BattleState state, int actor, int limit)
    {
        var openings = legal.GroupBy(a => a.Kind).Select(g => g.First())
            .Concat(legal).DistinctBy(V8PlanExecutor.FormatActionKey).Take(limit);
        int index = 0;
        foreach (var act in openings)
        {
            var first = BoundAction(act, state, 1, 0);
            bool wait = act.Kind == PlayerActionKind.EndTurn;
            int turn = wait ? 1 : 0;
            var graph = new V8PolicyGraph
            {
                PlanId = $"visible_{index++}_{act.Kind}", RulesHash = _index.RulesHash, WinMode = V8WinMode.ResourceSetup,
                DependencyDepth = 2, RequiredTurns = turn + 1, RequiredPpTotal = first.EstimatedPpCost,
                Nodes = new() { new() { NodeId = 0, Kind = V8NodeKind.Root }, first,
                    new() { NodeId = 2, Kind = V8NodeKind.ObservationBranch, TurnOffset = turn,
                        OperatorAstSignature = "OBS:LEGAL_AFTER_RESOLUTION" } },
                OrderEdges = new() { new() { FromNodeId = 0, ToNodeId = 1 }, new() { FromNodeId = 1, ToNodeId = 2,
                    Kind = wait ? V8OrderKind.CrossTurnPreserve : V8OrderKind.SameTurn } },
            };
            // No simulator lookahead: test visible alternatives only AFTER the first
            // effect, pending choices, and (for EndTurn) opponent response and draw.
            void Alternative(V8PolicyNode action)
            {
                graph.Nodes.Add(action);
                graph.ObsBranches.Add(new() { FromNodeId = 2, ToNodeId = action.NodeId,
                    ObservationKind = wait ? "after_opponent_and_draw_legal" : "post_resolution_legal",
                    Condition = new() { Op = V8GuardOp.TurnGe, Threshold = state.PlayerTurnNumber(actor) + turn } });
            }
            foreach (var alt in legal.Where(a => a != act && a.Kind != PlayerActionKind.EndTurn).Take(3))
                Alternative(BoundAction(alt, state, graph.Nodes.Count, turn));
            foreach (var kind in Enum.GetValues<PlayerActionKind>())
            {
                if (kind == PlayerActionKind.EndTurn) continue;
                Alternative(new() { NodeId = graph.Nodes.Count, TurnOffset = turn, ActionKind = kind,
                    OperatorAstSignature = $"OBSERVED:{kind}", OperatorId = $"legal:{kind}" });
            }
            if (!wait)
                Alternative(new() { NodeId = graph.Nodes.Count, TurnOffset = turn, ActionKind = PlayerActionKind.EndTurn,
                    OperatorAstSignature = "CORE:EndTurnAdvance", OperatorId = "core:end_turn_advance" });
            yield return (graph, act, new());
        }
    }
}
