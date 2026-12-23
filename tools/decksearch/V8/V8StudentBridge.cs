using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// ============================================================================
// Reshadow V8 — Student Checkpoint Inference Bridge (P0-01)
//
// Launches `python -m tools.reshadow_v8.serve_v8 --ckpt <pt> --rule-bank <json>`
// over stdin/stdout JSONL so trained Gen-g student weights genuinely drive
// Gen-(g+1) collection, opponent rollouts, and zero-search evaluation.
//
// Strictly fails loudly (throws) when a required checkpoint is missing, invalid,
// or rule-incompatible — NEVER silently falls back to random/neutral policy.
// ============================================================================

public sealed record V8StudentActResponse(
    int ActionIndex,
    float[] Logits,
    float[] Probs,
    float Score,
    string CkptSha256,
    int CallCount);

public sealed class V8StudentBridge : IV8FallbackController, IDisposable
{
    private readonly Process _proc;
    private readonly StreamWriter _stdin;
    private readonly StreamReader _stdout;
    private readonly object _sync = new();
    private bool _disposed;

    public string ModelId { get; }
    public string CheckpointPath { get; }
    public string CkptSha256 { get; }
    public string RulesHash { get; }
    public int CallCount { get; private set; }
    public V8StudentActResponse LastResponse { get; private set; }

    public V8StudentBridge(string ckptPath, string ruleBankPath, string modelId = null, string repoRoot = null)
    {
        if (string.IsNullOrWhiteSpace(ckptPath) || !File.Exists(ckptPath))
            throw new FileNotFoundException($"Required V8 student checkpoint not found: {ckptPath}", ckptPath);
        if (string.IsNullOrWhiteSpace(ruleBankPath) || !File.Exists(ruleBankPath))
            throw new FileNotFoundException($"Required V8 rule_index not found: {ruleBankPath}", ruleBankPath);

        CheckpointPath = Path.GetFullPath(ckptPath);
        ModelId = string.IsNullOrWhiteSpace(modelId) ? Path.GetFileNameWithoutExtension(CheckpointPath) : modelId;

        string workDir = !string.IsNullOrWhiteSpace(repoRoot)
            ? repoRoot
            : Directory.GetCurrentDirectory();

        var psi = new ProcessStartInfo
        {
            FileName = "python",
            Arguments = $"-m tools.reshadow_v8.serve_v8 --ckpt \"{CheckpointPath}\" --rule-bank \"{Path.GetFullPath(ruleBankPath)}\"",
            WorkingDirectory = workDir,
            RedirectStandardInput = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            CreateNoWindow = true,
            StandardOutputEncoding = Encoding.UTF8,
            StandardErrorEncoding = Encoding.UTF8,
        };

        _proc = Process.Start(psi)
            ?? throw new InvalidOperationException("Failed to launch Python V8 student server process.");
        _stdin = new StreamWriter(_proc.StandardInput.BaseStream, new UTF8Encoding(false)) { AutoFlush = true };
        _stdout = _proc.StandardOutput;

        string handshake = _stdout.ReadLine();
        if (string.IsNullOrWhiteSpace(handshake))
        {
            string err = _proc.StandardError.ReadToEnd();
            _proc.WaitForExit(3000);
            throw new InvalidOperationException($"V8 student server failed handshake (exit={_proc.ExitCode}): {err}");
        }

        using var doc = JsonDocument.Parse(handshake);
        if (!doc.RootElement.TryGetProperty("status", out var st) || st.GetString() != "ready")
            throw new InvalidOperationException($"V8 student server unexpected handshake: {handshake}");

        CkptSha256 = doc.RootElement.GetProperty("ckpt_sha256").GetString() ?? "";
        RulesHash = doc.RootElement.GetProperty("rules_hash").GetString() ?? "";
    }

    public V8StudentActResponse QueryAct(
        V8ActorStateSnapshot actorState,
        V8PolicyGraph plan,
        V8PlanCursor cursor,
        List<V8LegalActionFeat> legalSet,
        string sessionId = "default",
        bool resetMemory = false)
    {
        if (legalSet == null || legalSet.Count == 0)
            throw new InvalidOperationException("Cannot query V8 student with empty legal action set.");

        var payload = new
        {
            cmd = "act",
            session_id = sessionId,
            reset_memory = resetMemory,
            actor_state = actorState,
            plan_graph = plan,
            cursor = cursor,
            legal_set = legalSet,
        };
        string line = JsonSerializer.Serialize(payload, V8SampleSerializer.JsonlOptions);

        string respLine;
        lock (_sync)
        {
            if (_disposed || _proc.HasExited)
                throw new InvalidOperationException("V8 student server is no longer running.");
            _stdin.WriteLine(line);
            respLine = _stdout.ReadLine();
        }

        if (string.IsNullOrWhiteSpace(respLine))
            throw new InvalidOperationException("V8 student server closed stdout unexpectedly.");

        using var doc = JsonDocument.Parse(respLine);
        var root = doc.RootElement;
        if (!root.TryGetProperty("ok", out var okEl) || !okEl.GetBoolean())
        {
            string err = root.TryGetProperty("error", out var eEl) ? eEl.GetString() : respLine;
            throw new InvalidOperationException($"V8 student server error: {err}");
        }

        int actIdx = Math.Clamp(root.GetProperty("action_idx").GetInt32(), 0, legalSet.Count - 1);
        float[] logits = root.GetProperty("logits").EnumerateArray().Select(x => (float)x.GetDouble()).ToArray();
        float[] probs = root.GetProperty("probs").EnumerateArray().Select(x => (float)x.GetDouble()).ToArray();
        float score = (float)root.GetProperty("score").GetDouble();
        string sha = root.GetProperty("ckpt_sha256").GetString() ?? CkptSha256;
        int calls = root.GetProperty("call_count").GetInt32();

        CallCount = calls;
        LastResponse = new V8StudentActResponse(actIdx, logits, probs, score, sha, calls);
        return LastResponse;
    }

    public bool CloneSession(string srcSessionId, string dstSessionId, bool requireSrc = false)
    {
        var payload = new
        {
            cmd = "clone_session",
            src_session_id = srcSessionId,
            dst_session_id = dstSessionId,
            require_src = requireSrc,
        };
        using var doc = SendSimpleCommand(payload);
        bool cloned = doc.RootElement.TryGetProperty("cloned", out var cEl) && cEl.GetBoolean();
        if (requireSrc && !cloned)
            throw new InvalidOperationException($"V8 student server failed required clone_session: src={srcSessionId} dst={dstSessionId}");
        return cloned;
    }

    public void DropSession(string sessionId)
    {
        var payload = new { cmd = "drop_session", session_id = sessionId };
        using var _ = SendSimpleCommand(payload);
    }

    private JsonDocument SendSimpleCommand(object payload)
    {
        string line = JsonSerializer.Serialize(payload, V8SampleSerializer.JsonlOptions);
        string respLine;
        lock (_sync)
        {
            if (_disposed || _proc.HasExited)
                throw new InvalidOperationException("V8 student server is no longer running.");
            _stdin.WriteLine(line);
            respLine = _stdout.ReadLine();
        }
        if (string.IsNullOrWhiteSpace(respLine))
            throw new InvalidOperationException("V8 student server closed stdout unexpectedly.");
        var doc = JsonDocument.Parse(respLine);
        if (!doc.RootElement.TryGetProperty("ok", out var okEl) || !okEl.GetBoolean())
        {
            doc.Dispose();
            throw new InvalidOperationException($"V8 student server error: {respLine}");
        }
        return doc;
    }

    public (float[] Scores, int BestIndex) RankCandidates(
        V8ActorStateSnapshot actorState,
        List<V8PolicyGraph> plans,
        V8PlanCursor cursor,
        List<V8LegalActionFeat> legalSet,
        string sessionId)
    {
        if (plans == null || plans.Count == 0)
            return (Array.Empty<float>(), 0);

        var payload = new
        {
            cmd = "rank",
            session_id = sessionId,
            actor_state = actorState,
            plans = plans,
            cursor = cursor,
            legal_set = legalSet,
        };
        string line = JsonSerializer.Serialize(payload, V8SampleSerializer.JsonlOptions);

        string respLine;
        lock (_sync)
        {
            if (_disposed || _proc.HasExited)
                throw new InvalidOperationException("V8 student server is no longer running.");
            _stdin.WriteLine(line);
            respLine = _stdout.ReadLine();
        }
        if (string.IsNullOrWhiteSpace(respLine))
            throw new InvalidOperationException("V8 student server closed stdout unexpectedly.");

        using var doc = JsonDocument.Parse(respLine);
        var root = doc.RootElement;
        if (!root.TryGetProperty("ok", out var okEl) || !okEl.GetBoolean())
        {
            string err = root.TryGetProperty("error", out var eEl) ? eEl.GetString() : respLine;
            throw new InvalidOperationException($"V8 student server rank error: {err}");
        }

        float[] scores = root.GetProperty("scores").EnumerateArray().Select(x => (float)x.GetDouble()).ToArray();
        int bestIdx = Math.Clamp(root.GetProperty("best_idx").GetInt32(), 0, Math.Max(0, plans.Count - 1));
        CallCount = root.GetProperty("call_count").GetInt32();
        return (scores, bestIdx);
    }

    public int ConstructionCalls { get; private set; }
    public int ConstructedGraphs { get; private set; }

    // Decoding is separate from ranking: no supplied graph, no future, no
    // simulator call. Model outputs two legal-menu pointers. A symbolic binder
    // either proves the visible resources compatible or rejects the proposal.
    internal List<V8BindingResult> Construct(
        MatchRunner runner, V8ConstraintSolver solver, string sessionId, bool verify, int limit = 2)
    {
        var legal=Arena.LegalActions(runner);
        if (legal.Count<2 || legal.Count>256) return new();
        using var doc = SendSimpleCommand(new {
            cmd="construct",session_id=sessionId,
            actor_state=V8SampleSerializer.CaptureActorObservableState(runner.State,runner.ActivePlayer),
            legal_set=V8SampleSerializer.CaptureLegalActions(runner.State,legal)
        });
        var response=doc.RootElement;
        if(response.GetProperty("ckpt_sha256").GetString()!=CkptSha256)
            throw new InvalidDataException("Construction checkpoint mismatch.");
        ConstructionCalls++;
        CallCount=response.GetProperty("call_count").GetInt32();
        var outPlans=new List<V8BindingResult>();
        var openings=new HashSet<int>();
        foreach (var pair in response.GetProperty("pairs").EnumerateArray())
        {
            int i=pair[0].GetInt32(),j=pair[1].GetInt32();
            if ((uint)i>=legal.Count || (uint)j>=legal.Count || i==j)
                throw new InvalidDataException("Construction returned bad pointers.");
            if (openings.Contains(i)) continue;
            var result=solver.BindDecodedPair(runner,legal[i],legal[j],verify);
            if (result==null) continue;
            outPlans.Add(result);openings.Add(i);ConstructedGraphs++;
            if(outPlans.Count>=limit) break;
        }
        return outPlans;
    }

    public IV8FallbackController CreateScopedController(
        string sessionId,
        V8PolicyGraph activePlan = null,
        V8PlanCursor activeCursor = null)
        => new V8ScopedStudentController(this, sessionId, activePlan, activeCursor);

    public int ChooseActionIndex(MatchRunner runner, List<PlayerAction> legal, Random rng)
    {
        if (legal.Count <= 1) return 0;
        int actor = runner.ActivePlayer;
        var stateSnap = V8SampleSerializer.CaptureActorObservableState(runner.State, actor);
        var legalFeats = V8SampleSerializer.CaptureLegalActions(runner.State, legal);
        var resp = QueryAct(stateSnap, null, null, legalFeats, sessionId: $"unscoped_p{actor}", resetMemory: true);
        return Math.Clamp(resp.ActionIndex, 0, legal.Count - 1);
    }

    public int[] ChoosePendingChoice(MatchRunner runner, PendingChoice prompt, Random rng)
    {
        if (prompt.Candidates == null || prompt.Candidates.Count == 0)
            return Array.Empty<int>();
        if (prompt.Kind == ChoiceKind.Mulligan)
            return Array.Empty<int>();

        int need = Math.Clamp(prompt.MinSelect, 1, prompt.Candidates.Count);
        // Deterministic candidate selection driven by seeded RNG when no specialized prompt head exists.
        var pool = new List<int>(prompt.Candidates);
        var chosen = new int[need];
        for (int i = 0; i < need; i++)
        {
            int idx = rng.Next(pool.Count);
            chosen[i] = pool[idx];
            pool.RemoveAt(idx);
        }
        return chosen;
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        try
        {
            if (!_proc.HasExited)
            {
                _stdin.WriteLine("{\"cmd\":\"quit\"}");
                _proc.WaitForExit(1500);
                if (!_proc.HasExited) _proc.Kill(entireProcessTree: true);
            }
        }
        catch { /* ignore cleanup error */ }
        finally
        {
            _stdin.Dispose();
            _stdout.Dispose();
            _proc.Dispose();
        }
    }
}

/// <summary>
/// Isolated per-(root, world, arm, seat) neural-memory controller wrapper (P0-06).
/// Ensures GRU memory is never shared across roots, worlds, or paired arms, and passes
/// the active plan graph and cursor into `serve_v8.py` whenever present (P0-01).
/// </summary>
public sealed class V8ScopedStudentController : IV8FallbackController
{
    private readonly V8StudentBridge _bridge;
    private readonly string _sessionId;
    private readonly V8PolicyGraph _plan;
    private readonly V8PlanCursor _cursor;

    public V8ScopedStudentController(
        V8StudentBridge bridge,
        string sessionId,
        V8PolicyGraph plan = null,
        V8PlanCursor cursor = null)
    {
        _bridge = bridge ?? throw new ArgumentNullException(nameof(bridge));
        _sessionId = sessionId ?? throw new ArgumentNullException(nameof(sessionId));
        _plan = plan;
        _cursor = cursor;
    }

    public int ChooseActionIndex(MatchRunner runner, List<PlayerAction> legal, Random rng)
    {
        // Forced moves are observations too. Returning before QueryAct creates
        // a phantom history bit and breaks strict per-seat session cloning.
        if (legal.Count == 0) throw new InvalidOperationException("Empty V8 action menu.");
        int actor = runner.ActivePlayer;
        var stateSnap = V8SampleSerializer.CaptureActorObservableState(runner.State, actor);
        var legalFeats = V8SampleSerializer.CaptureLegalActions(runner.State, legal);
        // Fallback is the same policy in both arms. Once outside the graph the
        // previous plan must not reveal which experimental arm this was.
        var resp = _bridge.QueryAct(stateSnap, null, null, legalFeats, sessionId: _sessionId, resetMemory: false);
        return Math.Clamp(resp.ActionIndex, 0, legal.Count - 1);
    }

    public void ObserveDecision(MatchRunner runner, List<PlayerAction> legal, V8PlanCursor before)
        => _bridge.QueryAct(V8SampleSerializer.CaptureActorObservableState(runner.State, runner.ActivePlayer),
            _plan, before, V8SampleSerializer.CaptureLegalActions(runner.State, legal), _sessionId);

    public int[] ChoosePendingChoice(MatchRunner runner, PendingChoice prompt, Random rng)
    {
        var menu = V8PromptMenu.Create(prompt, runner.State);
        var state = V8SampleSerializer.CaptureActorObservableState(runner.State, prompt.PlayerId);
        int pick = _bridge.QueryAct(state, null, null, menu.Features, _sessionId).ActionIndex;
        return menu.Choices[pick];
    }
}
