using System.Threading;

namespace ShadowverseFan.DeckSearch.V9;

// One wave per process. All parallel workers charge before executing a public hypothetical
// or real player transition. Internal engine triggers and policy *batch* count are not steps.
internal sealed class V9LimitReached(string reason) : Exception(reason);

internal static class V9WorkMeter
{
    [ThreadStatic] internal static int Bucket;
    [ThreadStatic] internal static bool IsProposal;
    internal static readonly long[] BySource = new long[3];
    internal static long Total, Proposal, Replay, Forward, ForwardCap, EngineCap;
    internal static void Init(long engine, long forward)
    {
        if (engine < 0 || forward < 0) throw new ArgumentOutOfRangeException(nameof(engine));
        EngineCap = engine; ForwardCap = forward;
        Total = Proposal = Replay = Forward = 0;
        Array.Clear(BySource);
    }

    internal static void Query(int rows)
    {
        if (ForwardCap > 0 && rows > ForwardCap - Forward) throw new V9LimitReached("network_rows");
        Forward += rows;
    }

    internal static void Tick(bool replay = false, bool speculative = false)
    {
        if (EngineCap == 0) Interlocked.Increment(ref Total);
        else
        {
            while (true)
            {
                long before = Interlocked.Read(ref Total);
                if (before >= EngineCap) throw new V9LimitReached("engine_transitions");
                if (Interlocked.CompareExchange(ref Total, before + 1, before) == before) break;
            }
        }
        Interlocked.Increment(ref BySource[Bucket]);
        if (replay) Interlocked.Increment(ref Replay);
        else if (speculative || IsProposal) Interlocked.Increment(ref Proposal);
    }

    internal static bool IsLimit(Exception ex) => ex is V9LimitReached ||
        ex is AggregateException a && a.Flatten().InnerExceptions.All(e => e is V9LimitReached);
}
