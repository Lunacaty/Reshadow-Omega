using System.Buffers.Binary;
using System.Runtime.InteropServices;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V10;

// First production correctness path. Framed ragged native packets preserve all
// observation and action rows; replacing pipes with a shared-memory carrier
// must not change this schema or model-visible semantics.
internal static class V10Live
{
    private const int Ongoing=-2, Invalid=-3, Draw=-1;
    internal const int MaxTurnActions = 48;
    internal const int MaxEpisodeSteps = 280;
    internal const int EpTelemetryDim = 24;
    internal const int OperatingTelemetryDim = 19;

    // Offline only. Count one continuous hand spell per physical entity; a bounce
    // back to hand starts a new spell. "Option" means an actual legal PlayCard,
    // not proven benefit. "Used" means OnPlay, not necessarily combo contribution.
    internal sealed class ZeroOpportunityAudit
    {
        private readonly Dictionary<(int Seat,int Entity),(int Turn,int Card)> _open = new();
        private readonly int[][] _totals = { new int[8], new int[8] };
        internal void Reset() { _open.Clear(); foreach (var row in _totals) Array.Clear(row); }
        internal void Observe(int seat, int entity, int turn, int card)
        {
            if (_open.TryAdd((seat,entity),(turn,card))) _totals[seat][0]++;
        }
        internal void Played(int seat,int entity,int turn,int damage,int healing)
        {
            if (!_open.Remove((seat,entity),out var start)) return;
            int age=turn-start.Turn;
            var row=_totals[seat];
            if(age==0) { row[3]++; if(healing>0) row[6]++; }
            else if(age>=2) { row[2]++; row[4]+=damage; if(healing>0) row[7]++; }
            else row[5]++;
        }
        internal void Close(int seat,int entity) => _open.Remove((seat,entity));
        internal void EndedTurn(int seat, int turn, Func<int,int,bool> stillHeld)
        {
            foreach(var entry in _open)
                if(entry.Key.Seat==seat && entry.Value.Turn==turn && stillHeld(entry.Key.Entity,entry.Value.Card))
                    _totals[seat][1]++;
        }
        internal void Reconcile(Func<int,int,int,bool> stillHeld)
        {
            // Hand size bounds the live records; do not accumulate per-game identities.
            foreach(var pair in _open.ToArray())
                if(!stillHeld(pair.Key.Seat,pair.Key.Entity,pair.Value.Card)) _open.Remove(pair.Key);
        }
        internal void WriteTo(Span<int> dst)
        { _totals[0].AsSpan().CopyTo(dst); _totals[1].AsSpan().CopyTo(dst[8..]); }
    }
    internal sealed class EpTelemetryTracker
    {
        private bool _hitStepLimit;
        private int _autoEndTurns;
        private int _maxCombo;
        private int _curTurnSeat = -1, _curTurnNum = -1, _curTurnFaceDmg, _maxTurnFaceDmg;
        private long _zeroCostSumHeldTurns;
        private int _zeroCostPlayedCount;
        private int _zeroCostHeldGe2Count;
        private int _fuseCount;
        private int _fuseMaterialsTotal;
        private int _normalEvolves;
        private int _superEvolves;
        private int _spellsPlayed;
        private int _followersPlayed;
        private int _amuletsPlayed;
        private int _fuseTransformCount;
        private int _maxOptionWidth;
        private int _mulliganTossedCount;

        internal void Reset()
        {
            _hitStepLimit = false;
            _autoEndTurns = 0;
            _maxCombo = 0;
            _curTurnSeat = -1;
            _curTurnNum = -1;
            _curTurnFaceDmg = 0;
            _maxTurnFaceDmg = 0;
            _zeroCostSumHeldTurns = 0;
            _zeroCostPlayedCount = 0;
            _zeroCostHeldGe2Count = 0;
            _fuseCount = 0;
            _fuseMaterialsTotal = 0;
            _normalEvolves = 0;
            _superEvolves = 0;
            _spellsPlayed = 0;
            _followersPlayed = 0;
            _amuletsPlayed = 0;
            _fuseTransformCount = 0;
            _maxOptionWidth = 0;
            _mulliganTossedCount = 0;
        }

        internal void ObserveOptionWidth(int width)
        {
            if (width > _maxOptionWidth) _maxOptionWidth = width;
        }

        internal void RecordAutoEndTurn() => _autoEndTurns++;

        internal void RecordStepLimitTruncation() => _hitStepLimit = true;

        internal void RecordPreAction(V9MatchWorld world, V10OwnHandClock clock, int menuIndex, PlayerAction overrideFuse, int[] overrideChoice)
        {
            var state = world.State;
            int actor = world.CurrentActor;
            if (world.CurrentIsMulligan)
            {
                var ids = overrideChoice ?? world.CurrentPromptMenu.Choices[menuIndex];
                _mulliganTossedCount += ids.Length;
                return;
            }
            if (world.CurrentPrompt != null) return;
            var act = overrideFuse ?? world.CurrentLegal[menuIndex];
            if (act.Kind == PlayerActionKind.PlayCard && act.Subject != null)
            {
                int effCost = state.EffectiveCost(act.Subject);
                if (effCost == 0)
                {
                    int held = clock.GetHeldTurns(state, actor, act.Subject);
                    if (held >= 0)
                    {
                        _zeroCostSumHeldTurns += held;
                        _zeroCostPlayedCount++;
                        if (held >= 2) _zeroCostHeldGe2Count++;
                    }
                }
            }
        }

        internal void RecordPostAction(BattleState state, int eventStart, int oppSeat, int oppLifeBefore, RuntimeEntity fuseHostBefore, int fuseHostCardIdBefore)
        {
            var sc = state.Schema;
            int c0 = state.ReadCounter(0, sc.Counter("combo"));
            int c1 = state.ReadCounter(1, sc.Counter("combo"));
            if (c0 > _maxCombo) _maxCombo = c0;
            if (c1 > _maxCombo) _maxCombo = c1;

            int active = state.ActivePlayer;
            if (active is 0 or 1)
            {
                int tNum = state.PlayerTurnNumber(active);
                if (active != _curTurnSeat || tNum != _curTurnNum)
                {
                    _curTurnSeat = active;
                    _curTurnNum = tNum;
                    _curTurnFaceDmg = 0;
                }
                int oppLifeAfter = state.Players[oppSeat].Leader?.Life ?? 0;
                int faceDmg = Math.Max(0, oppLifeBefore - oppLifeAfter);
                if (faceDmg > 0)
                {
                    _curTurnFaceDmg += faceDmg;
                    if (_curTurnFaceDmg > _maxTurnFaceDmg) _maxTurnFaceDmg = _curTurnFaceDmg;
                }
            }

            int evCount = state.EventLog.Count;
            int stepNormalEvos = 0;
            int stepSuperEvos = 0;
            bool sawFuseTransform = false;
            for (int i = eventStart; i < evCount; i++)
            {
                var ev = state.EventLog[i];
                if (ev == null) continue;
                switch (ev.Kind)
                {
                    case CoreEvent.OnSuperEvolve:
                        stepSuperEvos++;
                        break;
                    case CoreEvent.OnEvolve:
                        stepNormalEvos++;
                        break;
                    case CoreEvent.OnFuse:
                        _fuseCount++;
                        _fuseMaterialsTotal += Math.Max(0, ev.Amount);
                        break;
                    case CoreEvent.OnTransform:
                        if (fuseHostBefore != null && ev.Subject is { } sr && sr.EntityId == fuseHostBefore.EntityId)
                            sawFuseTransform = true;
                        break;
                    case CoreEvent.OnPlay:
                        var kind = ev.Subject?.Snapshot?.Def?.Kind;
                        if (kind == CardKind.Spell) _spellsPlayed++;
                        else if (kind == CardKind.Follower) _followersPlayed++;
                        else if (kind == CardKind.Amulet) _amuletsPlayed++;
                        break;
                }
            }
            // SuperEvolve emits both OnEvolve and OnSuperEvolve in KernelV3.
            _superEvolves += stepSuperEvos;
            _normalEvolves += Math.Max(0, stepNormalEvos - stepSuperEvos);
            if (fuseHostBefore != null && (sawFuseTransform || (fuseHostBefore.Def?.CardId ?? -1) != fuseHostCardIdBefore))
                _fuseTransformCount++;
        }

        internal void FinalizeTo(V9MatchWorld world, int outcome, Span<float> dst)
        {
            dst.Clear();
            if (world?.State == null) return;
            var s = world.State;
            int turns = Math.Max(s.PlayerTurnNumber(0), s.PlayerTurnNumber(1));
            dst[0] = turns;
            dst[1] = world.StepsTaken;
            dst[2] = _hitStepLimit ? 1f : 0f;
            dst[3] = _autoEndTurns;
            dst[4] = _maxCombo;
            dst[5] = _maxTurnFaceDmg;
            dst[6] = _zeroCostPlayedCount > 0 ? (float)_zeroCostSumHeldTurns / _zeroCostPlayedCount : 0f;
            dst[7] = _zeroCostHeldGe2Count;
            dst[8] = _fuseCount;
            dst[9] = _fuseMaterialsTotal;
            dst[10] = _normalEvolves;
            dst[11] = _superEvolves;
            dst[12] = s.Players[0].Leader?.Life ?? 0;
            dst[13] = s.Players[1].Leader?.Life ?? 0;
            dst[14] = s.Players[0].Deck.Count;
            dst[15] = s.Players[0].Cemetery.Count;
            dst[16] = s.Players[0].Banished.Count;
            dst[17] = _spellsPlayed;
            dst[18] = _followersPlayed;
            dst[19] = _amuletsPlayed;
            dst[20] = _fuseTransformCount;
            dst[21] = outcome is 0 or 1 ? turns : 0f;
            dst[22] = _maxOptionWidth;
            dst[23] = _mulliganTossedCount;
        }
    }

    private sealed class Lane
    {
        internal V12Coverage Coverage;
        internal int Cell, Seed, LegacySeat=-1, Episode, Outcome=Ongoing, TurnActions, EpisodeSubsteps, TurnSeat=-1, Turn=-1;
        internal int ExtraPpTogglesThisTurn, CancelsThisTurn;
        internal readonly V10OwnHandClock Clock=new();
        internal readonly EpTelemetryTracker Telemetry=new();
        internal readonly ZeroOpportunityAudit OperatingAudit=new();
        internal readonly float[] CompletedTelemetry=new float[EpTelemetryDim];
        internal readonly int[] CompletedOperating=new int[OperatingTelemetryDim];
        internal V106OtkAudit.LaneTracker OtkAudit;
        internal void FinalizeEpisode()
        {
            Telemetry.FinalizeTo(World,Outcome,CompletedTelemetry);
            CompletedOperating[0]=World.Deck0Index; CompletedOperating[1]=World.Deck1Index;
            CompletedOperating[2]=World.FirstPlayer;
            OperatingAudit.WriteTo(CompletedOperating.AsSpan(3));
            OtkAudit?.FinalizeAndWrite(World,Outcome,OperatingAudit);
        }
        internal readonly int[] AgeScratch=new int[16];
        internal readonly MemoryStream WireBuf=new(4096);
        internal readonly BinaryWriter WireWriter;
        internal V10FullObservation Packet,SentPacket;
        internal V106ConditionProbe.ProbeResult Probe;
        internal readonly float[] Prior=new float[15];
        internal V9MatchWorld World;
        internal V10ActionAdapter Menu;

        internal Lane()
        {
            WireWriter = new BinaryWriter(WireBuf, System.Text.Encoding.UTF8, leaveOpen: true);
        }
    }

    public static int Run(string[] args)
    {
        if(args is ["--v10-v12-coverage-contract"]) return V12Coverage.Contract(WriteOption);
        if(args is ["--v10-fog-test"]) return V10ContractTests.RunFog();
        if(args is ["--v10-v106-probe-test"]) return V106ConditionProbe.RunContractTests();
        if(args.Length>=1 && args[0]=="--v10-v107-scan") return V107Step0.Scan(args);
        if(args.Length>=1 && args[0]=="--v10-v106-build-takeover-bank") return V106Takeover.BuildBank(args);
        if(args.Length>=1 && args[0]=="--v10-v106-takeover") return V106Takeover.RunLiveTakeover(args);
        if(args.Length>=1 && args[0]=="--v10-teacher-probe") return V10TeacherProbe.Run(args);
        if(args.Length>=1 && args[0]=="--v10-export-bc") return V10BcExporter.Run(args);
        if(args is ["--v10-operating-audit-test"])
        {
            var audit=new ZeroOpportunityAudit();
            audit.Observe(0,11,2,32); audit.Observe(0,11,2,32);
            audit.EndedTurn(0,2,(id,card)=>id==11 && card==32);
            audit.Played(0,11,4,7,0);
            audit.Observe(0,12,3,32); audit.Played(0,12,3,0,3);
            audit.Observe(1,13,1,33); audit.Close(1,13);
            audit.Played(1,13,5,19,0); // same id after return, no fresh legal opportunity
            audit.Observe(1,14,4,34); audit.Played(1,14,5,0,0);
            audit.Observe(1,15,4,35); audit.Reconcile((_,_,_)=>false);
            audit.Played(1,15,9,99,99);
            Span<int> receipt=stackalloc int[16];
            audit.WriteTo(receipt);
            if(!receipt.SequenceEqual(new int[] {2,1,1,1,7,0,1,0,3,0,0,0,0,1,0,0}))
                throw new InvalidDataException("V10 operating audit identity, aging, or seat accounting failed.");
            audit.Reset(); audit.WriteTo(receipt);
            if(receipt.ToArray().Any(v=>v!=0)) throw new InvalidDataException("V10 operating audit retained old episode records.");
            Console.WriteLine("V10 operating audit identity / carry / play / reset: PASS");
            return 0;
        }
        if(args is ["--v10-contract-test"]) return V10ContractTests.Run();
        if(args is ["--v10-export-rules", var graphPath, var treePath]) return ExportRules(graphPath,treePath,null);
        if(args is ["--v10-export-rules", var graphPath2, var treePath2, var rolesPath2]) return ExportRules(graphPath2,treePath2,rolesPath2);
        bool coverage=args.Length>0 && args[^1]=="--v12-coverage";
        if(coverage) args=args[..^1];
        int[][] pricing=null;
        const string tailFlag="--v12-opening-tails=";
        if(args.Length>0 && args[^1].StartsWith(tailFlag,StringComparison.Ordinal))
        {
            pricing=args[^1][tailFlag.Length..].Split(',').Select(x=>x.Split('.')
                .Select(y=>int.Parse(y,System.Globalization.CultureInfo.InvariantCulture)).ToArray()).ToArray();
            args=args[..^1];
        }
        bool useShm=args.Length==5 && args[0]=="--v10-shm";
        bool usePipe=args.Length==2 && args[0]=="--v10-live";
        if(!(useShm||usePipe) || !int.TryParse(args[1],out int count) || count is <1 or >1024)
            throw new ArgumentException("Expected --v10-live LANES or --v10-shm LANES FILE SOCKET BYTES");
        var outStream=Console.OpenStandardOutput();
        Console.SetOut(Console.Error);
        using var shm=useShm ? V10Shm.Accept(args[2],args[3],long.Parse(args[4],System.Globalization.CultureInfo.InvariantCulture)) : null;
        using var w=new BinaryWriter(shm?.Output ?? new BufferedStream(outStream,1<<20));
        using var r=new BinaryReader(new BufferedStream(shm?.Input ?? Console.OpenStandardInput(),1<<16));
        var root=Stage1SelfTest.FindGameRoot();
        var pool=V9WaveServer.LoadStandardPool(root);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster=V9WaveServer.Load14DeckRoster(pool,root,Path.Combine(root,"build","decks","ladder-sv2-01"));
        if(roster.Count!=14) throw new InvalidDataException("Invalid V10 benchmark roster");
        var publicClans=roster.Select(x=>x.Deck.LeaderClan).ToArray();
        var graph=V9RuleGraphCompiler.Compile(pool,roster.SelectMany(x=>x.Deck.Cards.Select(c=>c.cardId)).Distinct().ToArray(),permuteSeed:0);
        var index=V9RuleGraphExporter.BuildIndexOnly(graph);
        bool fixedDecks=string.Equals(Environment.GetEnvironmentVariable("RESHADOW_V10_FIXED_DECKS"),"1",StringComparison.Ordinal);
        if(pricing!=null && (coverage || !fixedDecks || pricing.Length!=count || pricing.Any(x=>x.Length!=3)))
            throw new InvalidDataException("Expected one offline suffix per fixed matchup");
        bool emitV106Probes=string.Equals(Environment.GetEnvironmentVariable("RESHADOW_V106_PROBES"),"1",StringComparison.Ordinal);
        var probeAtlas=emitV106Probes ? new V9Debt.Atlas(graph) : null;
        if(coverage && (!fixedDecks || !emitV106Probes))
            throw new InvalidDataException("Coverage requires fixed decks and public probes.");
        string otkAuditPath=Environment.GetEnvironmentVariable("RESHADOW_V106_OTK_AUDIT_JSONL");
        int otkAuditBudget=int.TryParse(Environment.GetEnvironmentVariable("RESHADOW_V106_OTK_BUDGET"),out int reqBudget) ? reqBudget : 240;
        bool otkForensicDetail=string.Equals(Environment.GetEnvironmentVariable("RESHADOW_V106_OTK_FORENSIC_DETAIL"),"1",StringComparison.Ordinal);
        using var otkAuditCtx=!string.IsNullOrWhiteSpace(otkAuditPath)
            ? new V106OtkAudit.Context(graph,otkAuditPath.Trim(),V106OtkAudit.DefaultTargetDeck,otkAuditBudget,otkForensicDetail)
            : null;
        int workers=int.TryParse(Environment.GetEnvironmentVariable("RESHADOW_V10_WORKERS"),out int requestedWorkers)
            ? Math.Clamp(requestedWorkers,1,count)
            : Math.Max(1,Math.Min(count,Environment.ProcessorCount));
        // Per-worker CardPoolRuntime & CardPoolView avoid non-concurrent GameSchema/pool dictionary races;
        // roster, rule graph and lookup index remain read-only shared across all workers.
        var workerPools=new CardPoolRuntime[workers];
        var workerViews=new CardPool[workers];
        workerPools[0]=pool;
        workerViews[0]=pool.ToCardPoolView();
        for(int wIdx=1;wIdx<workers;wIdx++)
        {
            var wp=V9WaveServer.LoadStandardPool(root);
            V9ObservationEncoder.PrewarmSchema(wp.Schema);
            workerPools[wIdx]=wp;
            workerViews[wIdx]=wp.ToCardPoolView();
        }
        Func<int,int,int,int,V9MatchWorld> createWorld=(worker,cell,seed,legacySeat)=>
            new V9MatchWorld(workerPools[worker],roster,graph,index,cell,seed,extended:true,cachedPoolView:workerViews[worker],legacyObserverSeat:legacySeat);
        void ForLanes(Action<int,int> act)
        {
            if(workers==1) { for(int i=0;i<count;i++) act(i,0); return; }
            Parallel.For(0,workers,new ParallelOptions{MaxDegreeOfParallelism=workers},worker=>{
                for(int i=worker;i<count;i+=workers) act(i,worker);
            });
        }
        var lanes=new Lane[count];
        var coverageKb=coverage ? Enumerable.Range(0,workers)
            .Select(_=>new V10SymbolicTeacher.AstKnowledge(graph,new V9AxisCatalog(graph))).ToArray() : null;

        void Reset(int i,int worker)
        {
            var l=lanes[i];
            // Explicit first-episode seed is frozen by the evaluator. Future
            // seeds are independently derived and never serialized to policy.
            int episode=l.Episode;
            // Only the explicitly paired episode. Auto-reset filler is never scored.
            l.Coverage=coverage && episode==0 ? new V12Coverage(coverageKb[worker]) : null;
            int seed=episode==0 ? l.Seed : (int)(unchecked((uint)l.Seed+(uint)episode*2654435761u+(uint)i*2246822519u)&0x7fffffff);
            if(episode>0 && l.LegacySeat==-1 && !fixedDecks)
                l.Cell=(l.Cell+131)%(2*roster.Count*roster.Count);
            l.World=createWorld(worker,l.Cell,seed==0 ? 1 : seed,l.LegacySeat);
            if(pricing!=null && episode==0)
                l.World.SetOpeningTailForPricing(pricing[i][0],pricing[i][1],pricing[i][2]);
            l.Episode=checked(episode+1);
            l.TurnActions=0;l.EpisodeSubsteps=0;l.TurnSeat=-1;l.Turn=-1;
            l.ExtraPpTogglesThisTurn=0;l.CancelsThisTurn=0;
            l.Clock.Reset(l.World.State);
            l.Telemetry.Reset();
            l.OperatingAudit.Reset();
            l.OtkAudit?.Reset(l.World,seed==0 ? 1 : seed,l.Cell);
            if(!Prepare(l,publicClans,probeAtlas)) throw new InvalidDataException($"V10 failed to prepare fresh lane {i}: {l.World.Reason}");

        }

        void SerializeLane(Lane l)
        {
            l.WireBuf.SetLength(0);
            Write(l.WireWriter, l, emitV106Probes);
            l.WireWriter.Flush();
        }

        w.Write(emitV106Probes ? "RV10LIV5"u8 : "RV10LIV4"u8); w.Write(count); w.Flush();
        for(int i=0;i<count;i++)
        {
            int cell=r.ReadInt32(),seed=r.ReadInt32(),legacySeat=r.ReadInt32();
            if(cell==-1&&seed==-1)
            {
                cell=i%(2*roster.Count*roster.Count);
                seed=(int)(unchecked(20261217u+(uint)i*2246822519u)&0x7fffffff);
            }
            if((uint)cell>=(2*roster.Count*roster.Count) || seed<=0 || legacySeat is < -1 or > 1)
                throw new InvalidDataException($"Invalid V10 evaluation assignment for lane {i}.");
            lanes[i]=new Lane{Cell=cell,Seed=seed,LegacySeat=legacySeat,OtkAudit=otkAuditCtx!=null ? new V106OtkAudit.LaneTracker(otkAuditCtx) : null};
        }
        ForLanes((i,worker)=>{ Reset(i,worker); SerializeLane(lanes[i]); });

        var requested=new int[count];
        while(true)
        {
            w.Write(count);
            for(int i=0;i<count;i++)
            {
                var buf=lanes[i].WireBuf;
                w.Write(buf.GetBuffer(),0,(int)buf.Length);
            }
            w.Flush();
            int close=0;
            for(int i=0;i<count;i++)
            {
                try { requested[i]=r.ReadInt32(); }
                catch(EndOfStreamException) when(i==0) { return 0; }
                if(requested[i]==-1) close++;
            }
            if(close==count) return 0;
            ForLanes((i,worker)=>
            {
                var l=lanes[i];
                l.Outcome=Ongoing;
                if((uint)requested[i]>=(uint)l.Menu.Options.Count)
                {
                    Console.Error.WriteLine($"V10 lane={i} episode={l.Episode} illegal option={requested[i]} count={l.Menu.Options.Count}");
                    l.Outcome=Invalid;
                    l.FinalizeEpisode();
                    Reset(i,worker);
                    SerializeLane(l);
                    return;
                }
                try
                {
                    l.TurnActions++;
                    l.EpisodeSubsteps++;
                    var leaf=l.Menu.Pick(requested[i]);
                    if(l.Menu.CommittedCancel)
                    {
                        l.CancelsThisTurn++;
                        if(!l.World.ApplyPendingCancel())
                            throw new InvalidOperationException("Native pending cancellation was rejected.");
                        if(l.EpisodeSubsteps>=MaxEpisodeSteps)
                        {
                            l.Telemetry.RecordStepLimitTruncation();
                            l.Outcome=Invalid;
                        }
                        else if(!Prepare(l,publicClans,probeAtlas)) l.Outcome=Invalid;
                        else if(l.TurnActions>=MaxTurnActions)
                        {
                            l.Telemetry.RecordStepLimitTruncation();
                            l.Outcome=Invalid;
                        }
                        if(l.Outcome!=Ongoing)
                        {
                            l.FinalizeEpisode();
                            Reset(i,worker);
                        }
                        SerializeLane(l);
                        return;
                    }
                    if(!leaf.HasValue)
                    {
                        if(l.TurnActions>=MaxTurnActions || l.EpisodeSubsteps>=MaxEpisodeSteps)
                        {
                            l.Telemetry.RecordStepLimitTruncation();
                            l.Outcome=Invalid;
                            l.FinalizeEpisode();
                            Reset(i,worker);
                        }
                        SerializeLane(l);
                        return;
                    }
                    int oppSeat=1-l.World.CurrentActor;
                    int oppLifeBefore=l.World.State.Players[oppSeat].Leader?.Life ?? 0;
                    int evStart=l.World.State.EventLog.Count;
                    var fuseHost=l.Menu.CommittedFuse?.Subject;
                    int fuseHostCid=fuseHost?.Def?.CardId ?? -1;
                    var operatingState=l.World.State;
                    int auditActor=l.World.CurrentActor;
                    int auditTurn=operatingState.PlayerTurnNumber(auditActor);
                    int auditLife=operatingState.Players[auditActor].Leader?.Life ?? 0;
                    var auditMain=l.World.CurrentPrompt==null && !l.World.CurrentIsMulligan
                        ? l.Menu.CommittedFuse ?? l.World.CurrentLegal[leaf.Value] : null;
                    if(auditMain?.Kind==PlayerActionKind.UseExtraPp)
                        l.ExtraPpTogglesThisTurn++;
                    if(auditMain != null)
                        foreach(var option in l.World.CurrentLegal)
                            if(option.Kind==PlayerActionKind.PlayCard && option.Subject is { } card &&
                               card.PlayerId==auditActor && operatingState.EffectiveCost(card)==0 &&
                               operatingState.Players[auditActor].Hand.Contains(card))
                                l.OperatingAudit.Observe(auditActor,card.EntityId,auditTurn,card.Def?.CardId ?? -1);
                    l.Telemetry.RecordPreAction(l.World,l.Clock,leaf.Value,l.Menu.CommittedFuse,l.Menu.CommittedChoice);
                    l.OtkAudit?.OnPreAction(l.World,auditActor,auditTurn,leaf.Value,l.Menu.CommittedFuse,l.Menu.CommittedChoice);
                    if(!l.World.Apply(leaf.Value,replay:false,l.Menu.CommittedFuse,l.Menu.CommittedChoice))
                        throw new InvalidOperationException($"native reason={l.World.Reason}");
                    if(l.World.Runner.Vm.Status==KernelV3.Vm.VmStatus.Faulted || l.World.Runner.Vm.StateCorrupted || l.World.State.UnresolvedSpawnCount!=0)
                        throw new InvalidOperationException("native VM state invalid");
                    l.Telemetry.RecordPostAction(l.World.State,evStart,oppSeat,oppLifeBefore,fuseHost,fuseHostCid);
                    l.OtkAudit?.OnPostAction(l.World,auditActor,auditTurn,oppSeat,oppLifeBefore);
                    var auditHand=operatingState.Players[auditActor].Hand;
                    int auditDamage=Math.Max(0,oppLifeBefore-(operatingState.Players[oppSeat].Leader?.Life ?? 0));
                    int auditHealing=Math.Max(0,(operatingState.Players[auditActor].Leader?.Life ?? 0)-auditLife);
                    for(int evIndex=evStart;evIndex<operatingState.EventLog.Count;evIndex++)
                    {
                        var ev=operatingState.EventLog[evIndex];
                        if(ev?.Subject is not { } subject) continue;
                        if(ev.Kind==CoreEvent.OnPlay && ev.PlayerId==auditActor)
                        {
                            bool chosen=auditMain?.Kind==PlayerActionKind.PlayCard &&
                                auditMain.Subject?.EntityId==subject.EntityId;
                            l.OperatingAudit.Played(auditActor,subject.EntityId,auditTurn,
                                chosen ? auditDamage : 0,chosen ? auditHealing : 0);
                        }
                        else if(ev.Kind is CoreEvent.OnReturnToHand or CoreEvent.OnAddToHand or
                            CoreEvent.OnDiscard or CoreEvent.OnTransform or CoreEvent.OnBanish)
                        {
                            l.OperatingAudit.Close(0,subject.EntityId);
                            l.OperatingAudit.Close(1,subject.EntityId);
                        }
                    }
                    if(auditMain?.Kind==PlayerActionKind.EndTurn)
                        l.OperatingAudit.EndedTurn(auditActor,auditTurn,
                            (entity,cid)=>auditHand.Any(c=>c.EntityId==entity && c.Def?.CardId==cid));
                    l.OperatingAudit.Reconcile((seat,entity,cid)=>
                        operatingState.Players[seat].Hand.Any(c=>c.EntityId==entity && c.Def?.CardId==cid));
                    l.Clock.Observe(l.World.State);
                    if(l.World.Stopped)
                        l.Outcome=l.World.Score(0) switch { 1 => 0, 0 => 1, .5 => Draw, _ => Invalid };
                    else if(l.EpisodeSubsteps>=MaxEpisodeSteps)
                    {
                        l.Telemetry.RecordStepLimitTruncation();
                        l.Outcome=Invalid;
                    }
                    else if(!Prepare(l,publicClans,probeAtlas))
                        l.Outcome=Invalid;
                    else if(l.TurnActions>=MaxTurnActions)
                    {
                        l.Telemetry.RecordStepLimitTruncation();
                        l.Outcome=Invalid;
                    }
                    else
                    {
                        SerializeLane(l);
                        return;
                    }
                }
                catch(Exception fault) when(fault is InvalidOperationException or ArgumentException or
                    ArithmeticException or IndexOutOfRangeException or InvalidDataException)
                {
                    Console.Error.WriteLine($"V10 lane={i} episode={l.Episode} invalid: {fault.GetType().Name} {fault.Message}");
                    l.Outcome=Invalid;
                }
                if(l.Outcome!=Ongoing)
                {
                    l.FinalizeEpisode();
                    Reset(i,worker);
                }
                SerializeLane(l);
            });
        }
    }

    private static int ExportRules(string graphPath,string treePath,string rolesPath=null)
    {
        if(File.Exists(graphPath)||File.Exists(treePath)||(rolesPath!=null&&File.Exists(rolesPath)))
            throw new IOException("Refusing to overwrite a rule export.");
        var root=Stage1SelfTest.FindGameRoot();
        var pool=V9WaveServer.LoadStandardPool(root);
        V9ObservationEncoder.PrewarmSchema(pool.Schema);
        var roster=V9WaveServer.Load14DeckRoster(pool,root,Path.Combine(root,"build","decks","ladder-sv2-01"));
        if(roster.Count!=14) throw new InvalidDataException("Invalid V10 rule export roster.");
        var graph=V9RuleGraphCompiler.Compile(pool,roster.SelectMany(x=>x.Deck.Cards.Select(c=>c.cardId)).Distinct().ToArray(),permuteSeed:0);
        V9TypedRuleShadow.Export(graph,treePath,strict:true);
        var index=V9RuleGraphExporter.BuildIndexAndExportJson(graph,graphPath);
        if(rolesPath!=null)
        {
            var atlas=new V9Debt.Atlas(graph);
            int nRules=index.RuleCount;
            var isFin=new bool[nRules];
            var isRec=new bool[nRules];
            foreach(var (cid,face) in atlas.Faces)
            {
                int r=index.GetPlayRule(cid);
                if(r>=0 && r<nRules)
                {
                    if(V106ConditionProbe.IsFinisher(face)) isFin[r]=true;
                    if(V106ConditionProbe.IsRecycler(face)) isRec[r]=true;
                }
            }
            var payload=new { rule_count=nRules, rule_is_finisher=isFin, rule_is_recycler=isRec };
            File.WriteAllText(rolesPath,System.Text.Json.JsonSerializer.Serialize(payload));
        }
        return 0;
    }

    private static bool Prepare(Lane lane,string[] publicClans,V9Debt.Atlas probeAtlas=null)
    {
        var l=lane.World;
        var runner=l.Runner;
        int observer=runner.PendingChoice?.PlayerId ?? (runner.Phase==KernelV3.Battle.MatchPhase.Mulligan ? l.MulliganCount : runner.ActivePlayer);
        bool incrementalAr=observer!=lane.LegacySeat;
        var forced=lane.Coverage?.TryFinish(l,observer);
        if(forced==null && !l.PrepareDecision(emitLegacyOpponentRows:observer==lane.LegacySeat,incrementalAr:incrementalAr)) return false;
        if(observer!=l.CurrentActor) throw new InvalidDataException("V10 acting seat preparation mismatch.");
        int currentSeat=l.State.ActivePlayer;
        int currentTurn=l.State.PlayerTurnNumber(currentSeat);
        if(currentSeat!=lane.TurnSeat || currentTurn!=lane.Turn)
        {
            lane.TurnActions=0; lane.TurnSeat=currentSeat; lane.Turn=currentTurn;
            lane.ExtraPpTogglesThisTurn=0; lane.CancelsThisTurn=0;
        }
        lane.Menu=forced ?? new V10ActionAdapter(l,
            enableCancel:observer!=lane.LegacySeat && lane.CancelsThisTurn<2,
            forbidExtraPp:lane.ExtraPpTogglesThisTurn>=2);
        lane.Telemetry.ObserveOptionWidth(lane.Menu.Options.Count);
        int handCount=l.State.Players[l.CurrentActor].Hand.Count;
        var ageSpan=handCount<=lane.AgeScratch.Length ? lane.AgeScratch.AsSpan(0,handCount) : new int[handCount].AsSpan();
        lane.Clock.CaptureAges(l.State,l.CurrentActor,ageSpan);
        lane.Packet=V10FullObservation.Capture(l.CurrentObs,ageSpan);
        lane.Probe=(probeAtlas!=null && l.CurrentPrompt==null && !l.CurrentIsMulligan)
            ? V106ConditionProbe.Evaluate(probeAtlas,l,lane.Packet.OwnHandRows)
            : null;
        if(lane.Coverage!=null && lane.Probe!=null)
            V12Coverage.MarkProducers(probeAtlas,l,lane.Probe);
        var clan=l.State.Players[1-l.CurrentActor].Leader?.Def?.Clan;
        WritePublicPrior(clan is { IsValid:true } c ? c.Name : null,l.CurrentObs.GlobalVec[30]>0,publicClans,lane.Prior);
        lane.OtkAudit?.OnDecisionPrepared(l);
        return true;
    }

    private static void Write(BinaryWriter w,Lane l,bool emitV106Probes=false)
    {
        var world=l.World;
        int actor=world.CurrentActor;
        Span<int> hdr=stackalloc int[8];
        hdr[0]=actor; hdr[1]=actor==0?world.Deck0Index:world.Deck1Index;
        hdr[2]=l.Outcome; hdr[3]=l.Episode; hdr[4]=l.Menu.Options.Count;
        hdr[5]=world.CurrentPrompt?.MinSelect ?? 0; hdr[6]=world.CurrentPrompt?.MaxSelect ?? 0; hdr[7]=l.TurnActions;
        if(BitConverter.IsLittleEndian) w.Write(MemoryMarshal.AsBytes(hdr));
        else foreach(int v in hdr) w.Write(v);

        if(BitConverter.IsLittleEndian) w.Write(MemoryMarshal.AsBytes(l.Prior.AsSpan()));
        else foreach(float p in l.Prior) w.Write(p);

        bool fresh = !ReferenceEquals(l.Packet,l.SentPacket);
        w.Write(fresh);
        if(fresh)
        {
            l.Packet.WriteTo(w); l.SentPacket=l.Packet;
            if(emitV106Probes) WriteProbeBlock(w, l.Probe);
        }
        for(int i=0;i<l.Menu.Options.Count;i++)
        {
            var o=l.Menu.Options[i]; WriteOption(w,o);
            var compatible=l.Menu.NativeIndicesAt(i);
            w.Write(compatible.Length);
            if(BitConverter.IsLittleEndian) w.Write(MemoryMarshal.AsBytes(compatible));
            else foreach(int index in compatible) w.Write(index);
        }
        w.Write(l.Menu.Prefix.Count);
        foreach(var o in l.Menu.Prefix) WriteOption(w,o);
        if(l.Outcome!=Ongoing)
        {
            if(BitConverter.IsLittleEndian) w.Write(MemoryMarshal.AsBytes(l.CompletedTelemetry.AsSpan()));
            else foreach(float tv in l.CompletedTelemetry) w.Write(tv);
            if(BitConverter.IsLittleEndian) w.Write(MemoryMarshal.AsBytes(l.CompletedOperating.AsSpan()));
            else foreach(int value in l.CompletedOperating) w.Write(value);
        }
    }

    private static void WritePublicPrior(string clan,bool replaced,string[] rosterClans,Span<float> prior)
    {
        prior.Clear();
        int count=0;
        if(!replaced && !string.IsNullOrWhiteSpace(clan))
            foreach(var c in rosterClans) if(string.Equals(c,clan,StringComparison.Ordinal)) count++;
        prior[14]=count==0 ? 1f : .5f;
        if(count==0) return;
        for(int i=0;i<14;i++) if(string.Equals(rosterClans[i],clan,StringComparison.Ordinal)) prior[i]=.5f/count;
    }

    private static void WriteOption(BinaryWriter w,V10ActionOption o)
    {
        if(BitConverter.IsLittleEndian)
        {
            Span<byte> buf=stackalloc byte[108];
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(0,4),(int)o.Step);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(4,4),o.ActionKind);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(8,4),o.EntityIndex);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(12,4),o.ModeId);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(16,4),o.NativeIndex);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(20,4),o.SourceRule);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(24,4),o.TargetRule);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(28,4),o.ProductRule);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(32,4),o.OperatorRule);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(36,4),o.Multiplicity);
            BinaryPrimitives.WriteInt32LittleEndian(buf.Slice(40,4),o.IsChosen ? 1 : 0);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(44,4),o.Opt0);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(48,4),o.Opt1);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(52,4),o.Opt2);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(56,4),o.Opt3);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(60,4),o.Opt4);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(64,4),o.Opt5);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(68,4),o.Opt6);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(72,4),o.Opt7);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(76,4),o.Opt8);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(80,4),o.Opt9);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(84,4),o.Opt10);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(88,4),o.Opt11);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(92,4),o.Opt12);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(96,4),o.Opt13);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(100,4),o.Opt14);
            BinaryPrimitives.WriteSingleLittleEndian(buf.Slice(104,4),o.Opt15);
            w.Write(buf);
            return;
        }
        w.Write((int)o.Step);w.Write(o.ActionKind);w.Write(o.EntityIndex);w.Write(o.ModeId);w.Write(o.NativeIndex);
        w.Write(o.SourceRule);w.Write(o.TargetRule);w.Write(o.ProductRule);w.Write(o.OperatorRule);
        w.Write(o.Multiplicity);
        w.Write(o.IsChosen ? 1 : 0);
        w.Write(o.Opt0);w.Write(o.Opt1);w.Write(o.Opt2);w.Write(o.Opt3);
        w.Write(o.Opt4);w.Write(o.Opt5);w.Write(o.Opt6);w.Write(o.Opt7);
        w.Write(o.Opt8);w.Write(o.Opt9);w.Write(o.Opt10);w.Write(o.Opt11);
        w.Write(o.Opt12);w.Write(o.Opt13);w.Write(o.Opt14);w.Write(o.Opt15);
    }

    private static void WriteProbeBlock(BinaryWriter w, V106ConditionProbe.ProbeResult p)
    {
        if (p == null) { w.Write((byte)0); return; }
        w.Write((byte)1);
        Span<int> meta = stackalloc int[9];
        meta[0] = p.HandCount;
        meta[1] = p.IsCriticalZero;
        meta[2] = p.HandHasFinisher;
        meta[3] = p.LegalZeroPlayCount;
        meta[4] = p.LedgerRemFinisher;
        meta[5] = p.LedgerRemRecycler;
        meta[6] = p.MaxPp;
        meta[7] = p.Room;
        meta[8] = p.NegativeDeltaCount;
        if (BitConverter.IsLittleEndian) w.Write(MemoryMarshal.AsBytes(meta));
        else foreach (int v in meta) w.Write(v);

        if (p.HandCount > 0)
        {
            if (BitConverter.IsLittleEndian)
            {
                w.Write(MemoryMarshal.AsBytes(p.HandRows.AsSpan()));
                w.Write(MemoryMarshal.AsBytes(p.HandAstRole.AsSpan()));
                w.Write(MemoryMarshal.AsBytes(p.HandEffCost.AsSpan()));
                w.Write(MemoryMarshal.AsBytes(p.RawDelta.AsSpan()));
            }
            else
            {
                foreach (int v in p.HandRows) w.Write(v);
                foreach (int v in p.HandAstRole) w.Write(v);
                foreach (int v in p.HandEffCost) w.Write(v);
                foreach (float v in p.RawDelta) w.Write(v);
            }
            w.Write(p.Valid);
        }
        if (BitConverter.IsLittleEndian) w.Write(MemoryMarshal.AsBytes(p.BaseCapacity.AsSpan()));
        else foreach (float v in p.BaseCapacity) w.Write(v);
        w.Write(p.CondValid);
    }

    internal static void WritePublicPriorPublic(string clan, bool replaced, string[] rosterClans, Span<float> prior)
        => WritePublicPrior(clan, replaced, rosterClans, prior);

    internal static void WriteOptionPublic(BinaryWriter w, V10ActionOption o)
        => WriteOption(w, o);
}
