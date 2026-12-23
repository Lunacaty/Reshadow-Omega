using System.Collections;
using System.Globalization;
using System.Reflection;
using System.Text;
using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Core;

namespace ShadowverseFan.DeckSearch.V9;

/// A structural sidecar, never a second game interpreter or an input to old weights.
/// Children precede parents: a consumer folds each subtree once, not N message-passing hops.
/// Rule links share an opaque ref, never recursively expand the referenced card. IDs, names,
/// source text and runtime state are not policy tokens. Edges keep field role and list order.
internal sealed class V9TypedRuleShadow
{
    internal const string Schema = "reshadow.v9.rule-tree/2";
    internal sealed record Edge(string Role, int Ordinal, int Child);
    internal sealed record Node(string Type, string Scalar, Edge[] Children);
    internal sealed record OperatorTree(int Rule, int DefinitionRef, int VariantRef,
        int Expanded, int Filter, int Dependencies, int Trigger, int Quota);
    internal sealed record Definition(int Ref, int Abilities, int Filter, int Condition, int Variants, int Names,
        int Traits, int Clan, int Kind, int BaseStats, int EvoStats, int Keywords, int Counters,
        int Crest, int Faith, int AlternateForms, int IsToken);
    internal sealed record Document(string Schema, string RulesDigest, Node[] Nodes, OperatorTree[] Operators,
        Definition[] Definitions, Dictionary<string,int> Counts, string[] Unknown,
        int UnresolvedCardReferences, bool StructurallyComplete);

    private readonly List<Node> _nodes = new();
    private readonly Dictionary<string,int> _counts = new(StringComparer.Ordinal);
    private readonly HashSet<string> _unknown = new(StringComparer.Ordinal);
    private readonly Dictionary<int,int> _references = new();
    private readonly Dictionary<string,int> _byName = new(StringComparer.Ordinal);
    private readonly Dictionary<string,int> _otherNames = new(StringComparer.Ordinal);
    private readonly Dictionary<int,CardDef> _definitions = new();
    private readonly HashSet<object> _active = new(ReferenceEqualityComparer.Instance);
    private readonly Dictionary<object,int> _objects = new(ReferenceEqualityComparer.Instance);
    private readonly Dictionary<(string Kind, string Value),int> _scalars = new();
    private readonly Dictionary<Type, PropertyInfo[]> _props = new();
    // Deliberately fail closed when the kernel adds a new semantic family. New properties
    // of a known node are visited, not hand-picked. No .Take(), depth clamp or bool bit.
    private static readonly HashSet<string> Known = new((
        "AbilityDef TriggerSpec CostSpec NumExpr TargetSpec PlayVariant EvolutionStats V9DependencyEdge V9StateVar " +
        "ConstBoolExpr AndExpr OrExpr NotExpr CompareExpr ExistsExpr HasKeywordExpr GainedKeywordExpr " +
        "HasAccelerateExpr HasFanfareExpr HasStateExpr HasTraitExpr HasClanExpr DeckRuleExpr HasKindExpr " +
        "NotSameEntityExpr SameEntityExpr IsPreviousExpr HasCardNameExpr HasPackExpr SharesTraitExpr " +
        "SelectTargetNode DealDamageNode RestoreLifeNode AdjustLifeNode ResetAttackNode ModifyStatsNode " +
        "ModifyCostNode ModifyKeywordNode GrantAbilityNode GrantCounterAbilityNode SpawnCardNode MoveZoneNode " +
        "MarkVictoryCardNode GrantExtraTurnNode WinMatchNode LoseThisAbilityNode MergeBoardNode BurialRiteNode " +
        "MountPilotNode ChangeAffiliationNode CopyTriggeredAbilitiesNode DuplicateHandAdditionsNode TransformNode " +
        "EvolveNode ModifyCounterNode InvokeAbilityNode ConditionalNode LoopNode DamageModifierNode RevealCardNode " +
        "BranchModeNode ReplaceDeckNode MacroNode").Split(' '), StringComparer.Ordinal);

    private int Push(string kind, string value, params Edge[] children)
    {
        int id = _nodes.Count;
        _nodes.Add(new Node(kind, value, children));
        _counts[kind] = _counts.GetValueOrDefault(kind) + 1;
        return id;
    }

    private int Atom(string kind, string value = "")
    {
        var key = (kind, value);
        if (!_scalars.TryGetValue(key, out int n)) _scalars[key] = n = Push(kind, value);
        return n;
    }

    private int Unknown(string why)
    {
        _unknown.Add(why);
        return Atom("Unknown", why);
    }

    private int Ref(int id)
    {
        if (id <= 0) return -1;
        if (!_references.TryGetValue(id, out int r)) _references[id] = r = _references.Count;
        return r;
    }

    private void Register(CardDef d)
    {
        if (d == null || d.CardId <= 0) return;
        if (!_definitions.TryAdd(d.CardId, d) && !ReferenceEquals(_definitions[d.CardId], d))
            throw new InvalidDataException("Multiple canonical card bodies for one rule reference.");
        int r = Ref(d.CardId);
        foreach (var name in new[] {d.Name, d.NameChs})
        {
            if (string.IsNullOrEmpty(name)) continue;
            if (!_byName.TryAdd(name, r) && _byName[name] != r) _byName[name] = -1;
        }
    }

    private int Visit(object x, string role = "")
    {
        if (x == null) return Atom("Null");
        var t = x.GetType();
        if (x is CardDef embedded)
        {
            // A crest / faith / alternate face can share the owner's printed number.
            // It is NOT a link to the root; keep its fields inside its role, never replace the root.
            if (embedded.CardId > 0 && _definitions.TryGetValue(embedded.CardId, out var canonical)
                && ReferenceEquals(canonical, embedded))
                return Atom("CardRef", Ref(embedded.CardId).ToString(CultureInfo.InvariantCulture));
            if (_objects.TryGetValue(embedded, out int prior)) return prior;
            if (!_active.Add(embedded)) return Unknown("structural cycle:EmbeddedCardDef");
            try
            {
                var d = Describe(embedded, -1);
                var fields = typeof(Definition).GetProperties(BindingFlags.Instance | BindingFlags.Public)
                    .Where(p => p.Name != nameof(Definition.Ref)).OrderBy(p => p.Name, StringComparer.Ordinal)
                    .Select(p => new Edge(p.Name, 0, (int)p.GetValue(d)!)).ToArray();
                return _objects[embedded] = Push("EmbeddedCard", "", fields);
            }
            finally { _active.Remove(embedded); }
        }
        if (x is int card && role is "CardId" or "IntoCardId" or "ResultCardId" or "TreatedAsCardIds")
            return Atom("CardRef", Ref(card).ToString(CultureInfo.InvariantCulture));
        if (x is string s && role is "CardName" or "IntoCardName" or "ResultCardName")
        {
            if (s.Length == 0) return Atom("EmptyName");
            if (_byName.TryGetValue(s, out int r) && r >= 0) return Atom("CardRef", r.ToString(CultureInfo.InvariantCulture));
            if (!_otherNames.TryGetValue(s, out int a)) _otherNames[s] = a = _otherNames.Count;
            return Atom("UnresolvedName", a.ToString(CultureInfo.InvariantCulture));
        }
        // Compiler diagnostics sometimes contain a numeric card id (e.g. transform:900...).
        // Convert to the same semantic reference as the AST, never feed the literal string.
        if (x is string path && role == "FieldPath" && path.StartsWith("transform:", StringComparison.Ordinal)
            && int.TryParse(path.AsSpan("transform:".Length), out var target))
            return Push("TransformRef", "", new Edge("Target",0,Visit(target,"CardId")));
        if (x is string raw && System.Text.RegularExpressions.Regex.IsMatch(raw, @"[0-9]{7,}"))
            return Unknown("unbound numeric identifier:" + role);
        if (t.IsEnum) return Atom("Enum:" + t.Name, x.ToString());
        if (t.IsPrimitive || x is string || x is decimal)
            return Atom(t.Name, Convert.ToString(x, CultureInfo.InvariantCulture));
        if (t.IsGenericType && t.GetGenericTypeDefinition() == typeof(SymbolId<>))
            return Atom("Symbol:" + t.GenericTypeArguments[0].Name,
                (string)t.GetProperty("Name")!.GetValue(x) ?? "");
        if (_objects.TryGetValue(x, out int existing)) return existing;
        if (!_active.Add(x)) return Unknown("structural cycle:" + t.Name);
        try
        {
            var children = new List<Edge>();
            string kind = t.Name;
            if (x is IEnumerable sequence)
            {
                kind = "Sequence";
                foreach (var child in sequence)
                    children.Add(new Edge("Item", children.Count, Visit(child, role)));
            }
            else
            {
                if (!Known.Contains(kind)) return Unknown("unsupported:" + kind);
                if (!_props.TryGetValue(t, out var props))
                    _props[t] = props = t.GetProperties(BindingFlags.Instance | BindingFlags.Public)
                        .Where(p => p.CanRead && p.GetIndexParameters().Length == 0)
                        .OrderBy(p => p.Name, StringComparer.Ordinal).ToArray();
                foreach (var prop in props)
                {
                    // Parent already supplies the writer/reader operator identity by construction.
                    if (x is V9DependencyEdge && prop.Name == "OperatorId") continue;
                    children.Add(new Edge(prop.Name, 0, Visit(prop.GetValue(x), prop.Name)));
                }
                foreach (var field in t.GetFields(BindingFlags.Public | BindingFlags.Instance).OrderBy(f=>f.Name))
                    children.Add(new Edge(field.Name, 0, Visit(field.GetValue(x), field.Name)));
            }
            return _objects[x] = Push(kind, "", children.ToArray());
        }
        finally { _active.Remove(x); }
    }

    private Definition Describe(CardDef d, int reference)
    {
        var counterEdges = (d.InnateCounters ?? new Dictionary<SymbolId<CounterTag>, int>())
            .OrderBy(kv => kv.Key.Name ?? "", StringComparer.Ordinal)
            .Select((kv, idx) => new Edge("Entry", idx,
                Push("CounterInit", "", new Edge("Key", 0, Visit(kv.Key)), new Edge("Value", 0, Visit(kv.Value)))))
            .ToArray();
        int baseStats = Push("BaseStats", "",
            new Edge("Cost", 0, Visit(d.BaseCost)),
            new Edge("Attack", 0, Visit(d.BaseAttack)),
            new Edge("Life", 0, Visit(d.BaseLife)));
        int evoStats = Push("EvoPair", "",
            new Edge("Evolved", 0, Visit(d.EvolvedStats)),
            new Edge("SuperEvolved", 0, Visit(d.SuperEvolvedStats)));
        int altForms = Push("AltForms", "",
            new Edge("Accelerate", 0, Visit(d.AccelerateDefs)),
            new Edge("Crystallize", 0, Visit(d.CrystallizeDef)));
        return new Definition(reference, Visit(d.Abilities), Visit(d.FuseMaterialFilter),
            Visit(d.AlternatePlayCondition), Visit(d.PlayVariants), Visit(d.TreatedAsCardIds, "TreatedAsCardIds"),
            Visit(d.Traits), Visit(d.Clan), Visit(d.Kind), baseStats, evoStats,
            Visit(d.InnateKeywords), Push("CounterMap", "", counterEdges),
            Visit(d.CrestDef), Visit(d.FaithDef), altForms, Visit(d.IsToken));
    }

    internal Document Capture(V9RuleGraph graph)
    {
        var ops = graph.Operators.OrderBy(o => o.IsCoreEngineRule ? 0 : 1)
            .ThenBy(o => o.CanonicalAstSignature, StringComparer.Ordinal)
            .ThenBy(o => o.ActionKind).ThenBy(o => o.IsAlternateForm ? 1 : 0).ToArray();
        foreach (var o in ops) if (graph.CompiledCards.TryGetValue(o.CardId, out var card)) Register(card);
        foreach (var card in graph.CompiledCards.Values) Register(card);
        var operators = ops.Select((o,i) => new OperatorTree(i, Ref(o.CardId), Ref(o.PlayVariantCardId),
            Visit(o.ExpandedAbilities), Visit(o.FuseMaterialFilter), Visit(o.Edges),
            Visit(o.TriggerEvent), Visit(o.MaxTriggersPerTurn))).ToArray();
        var defs = _definitions.Values.Select(d => Describe(d, Ref(d.CardId))).ToArray();
        int unresolved = _references.Keys.Count(k => !_definitions.ContainsKey(k)) + _otherNames.Count;
        return new Document(Schema,graph.RulesDigest,_nodes.ToArray(),operators,defs,_counts,
            _unknown.OrderBy(x => x).ToArray(),unresolved, _unknown.Count == 0 && unresolved == 0);
    }

    internal static void Export(V9RuleGraph graph, string path, bool strict)
    {
        var doc = new V9TypedRuleShadow().Capture(graph);
        var options = new JsonSerializerOptions { MaxDepth = 64 };
        var bytes = JsonSerializer.SerializeToUtf8Bytes(doc, options);
        var roundtrip = JsonSerializer.Deserialize<Document>(bytes, options)!;
        if (roundtrip.Schema != Schema || roundtrip.Nodes.Length != doc.Nodes.Length ||
            !roundtrip.Operators.SequenceEqual(doc.Operators) || !roundtrip.Definitions.SequenceEqual(doc.Definitions))
            throw new InvalidDataException("IR root or schema mismatch.");
        for (int i = 0; i < doc.Nodes.Length; i++)
        {
            Node a = doc.Nodes[i], b = roundtrip.Nodes[i];
            if (a.Type != b.Type || a.Scalar != b.Scalar || !a.Children.SequenceEqual(b.Children) ||
                b.Children.Any(e => e.Child < 0 || e.Child >= i))
                throw new InvalidDataException($"IR roundtrip lost a field or violated child order at {i}.");
        }
        var dir = Path.GetDirectoryName(Path.GetFullPath(path))!;
        Directory.CreateDirectory(dir);
        if (File.Exists(path))
        {
            if (!File.ReadAllBytes(path).SequenceEqual(bytes))
                throw new InvalidDataException("Refusing a different rule program in the same wave.");
        }
        else
        {
            using var stream = new FileStream(path, FileMode.CreateNew, FileAccess.Write);
            stream.Write(bytes);
        }
        Console.WriteLine($"[V9-RuleTree] schema={Schema} rules={doc.Operators.Length} cards={doc.Definitions.Length} nodes={doc.Nodes.Length} " +
            $"unknown={string.Join(',',doc.Unknown)} unresolved={doc.UnresolvedCardReferences} complete={doc.StructurallyComplete}");
        if (strict && !doc.StructurallyComplete) throw new InvalidDataException("Incomplete rule tree; see sidecar coverage.");
    }

    internal static void CheckSemanticKernel(ShadowverseFan.KernelV3.Battle.BattleState state)
    {
        var scope = new ShadowverseFan.KernelV3.Vm.VmScope { Controller=0, Owner=ZoneScope.Self };
        var vm = new ShadowverseFan.KernelV3.Vm.VmEval(state);
        bool Check(ZoneScope who, int threshold)
        {
            var t = new TargetSpec {Owner=who, Zone=ZoneRef.Hand, Mode=SelectMode.All};
            return vm.EvalBool(new ExistsExpr { Target=t, Op=CompareOp.Ge, Count=NumExpr.Const(threshold) }, scope);
        }
        int n = state.Players[0].Hand.Count;
        if (n == 0 || !Check(ZoneScope.Self,n) || Check(ZoneScope.Self,n+1))
            throw new InvalidDataException("Real kernel Exists/hand count mismatch");
        Console.WriteLine("[V9-RuleTree] kernel positive/negative Exists threshold passed");
    }

    internal static void CheckSmallPairs()
    {
        string Key(object x)
        {
            var cap = new V9TypedRuleShadow();
            cap.Visit(x);
            return JsonSerializer.Serialize(cap._nodes);
        }
        static TargetSpec T(ZoneScope scope, int n = 1) => new() {
            Owner = scope, Zone = ZoneRef.Board, Mode = SelectMode.Choose, Count = NumExpr.Const(n)
        };
        static EffectNode D(ZoneScope who) => new DealDamageNode { Amount = NumExpr.Const(3), Target = T(who) };
        static ConditionalNode C(CompareOp op, bool swap) => new() {
            Condition = new CompareExpr { Left=NumExpr.Const(1), Right=NumExpr.Const(2), Op=op },
            Then = new[] {D(swap?ZoneScope.Self:ZoneScope.Opponent)},
            Else = new[] {D(swap?ZoneScope.Opponent:ZoneScope.Self)}
        };
        var stress = new[] { Key(C(CompareOp.Le, false)), Key(C(CompareOp.Gt,false)), Key(C(CompareOp.Le,true)),
            Key(T(ZoneScope.Self)), Key(T(ZoneScope.Opponent)), Key(T(ZoneScope.Self,2)),
            Key(new TargetSpec()), Key(new TargetSpec { OmittedFields=(TargetField)1 }),
            Key(new TargetSpec { Where = new NotExpr(BoolExpr.True) }),
            Key(new TargetSpec { Where = new ExistsExpr { Target=T(ZoneScope.Opponent) }}),
            Key(new TargetSpec { Mode = SelectMode.Random }), Key(new TargetSpec { IncludeLeader=true }),
            Key(new EffectNode[] {D(ZoneScope.Self),D(ZoneScope.Opponent)}),
            Key(new EffectNode[] {D(ZoneScope.Opponent),D(ZoneScope.Self)}) };
        if (stress.Distinct().Count() != stress.Length || !Key(new object()).Contains("Unknown"))
            throw new InvalidDataException("Rule tree semantic collision / unknown fallback.");
        Console.WriteLine($"[V9-RuleTree] structural pairs and unsupported-type gate passed ({stress.Length} distinct).");
    }
}
