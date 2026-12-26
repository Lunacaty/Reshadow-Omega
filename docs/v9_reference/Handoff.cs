// .NET 10 file-based app. This is a contract fixture, not a game engine.
using System.Text.Json;
using System.Text.Json.Serialization;

for (int stage = 0; stage < 4; ++stage)
for (int parent = 0; parent < 10; ++parent)
for (int k = 1; k <= 3; ++k)
{
    // The hidden bit goes only into the simulator. Policy sees the reveal event later.
    int Guide(View v) => v.Turn == 1 ? 1 : v.Events[^1].Value;
    int Student(View v) => v.Turn == 1 ? (stage == 3 ? 1 : 0) :
        (stage >= (Guide(v) == 1 ? 1 : 2) ? Guide(v) : 1 - Guide(v));
    var row = Handoff.Measure(new ExampleWorld(parent < 4), 0, k, parent, stage,
                              Guide, Student, _ => 0);
    Console.WriteLine(JsonSerializer.Serialize(row, Wire.Default.Pair));
}

// All references are actor-local. -1 means absent. The full event history includes
// the seat's actual choices. Mutable engine objects must never occur here.
record Entity(int Ref, int Version, int Rule, int Zone, int Cost, int Atk, int Hp);
record Seen(string Op, int Subject, int Target, int Value);
record Move(string Op, int Subject = -1, int Target = -1, int[]? Materials = null,
            int ProductRule = -1, int Cost = 0);
record View(int Seat, int Turn, Entity[] Entities, Seen[] Events, Move[] Menu);
record Pair(int Parent, int Version, int K, View? Obs, int A, int B,
            double? Za, double? Zb);
[JsonSourceGenerationOptions(PropertyNamingPolicy = JsonKnownNamingPolicy.SnakeCaseLower)]
[JsonSerializable(typeof(Pair))]
[JsonSerializable(typeof(View))]
partial class Wire : JsonSerializerContext {}
interface IWorld
{
    bool Stopped { get; }
    View Observe();                  // Fresh, detached view for the current decision maker.
    void Apply(int menuIndex);       // Must append actual visible events for BOTH seats.
    IWorld Fork();                   // Same decision, independent mutable state.
    double? Score(int owner);        // Only after stop. null means unresolved.
}
static class Handoff
{
    static int Pick(View v, Func<View,int> policy)
    {
        int i = v.Menu.Length == 1 ? 0 : policy(v);
        return (uint)i < (uint)v.Menu.Length ? i : throw new InvalidDataException("menu index");
    }

    // Use stateless functions of full observable histories here. A cached policy
    // must instead fork its recurrent and sampling state, and consume actual actions.
    public static Pair Measure(IWorld root, int owner, int k, int parent, int version,
        Func<View,int> guide, Func<View,int> student, Func<View,int> opponent)
    {
        if (k < 1) throw new ArgumentOutOfRangeException(nameof(k));
        int n = 0;
        while (!root.Stopped)
        {
            View v = root.Observe();
            if (v.Seat != owner || v.Menu.Length == 1)
            {
                root.Apply(Pick(v, opponent)); // Pick skips the callback for forced actions.
                continue;
            }
            if (++n < k) { root.Apply(Pick(v, guide)); continue; }
            int a = Pick(v, guide), b = Pick(v, student); // Nominate before fork/outcomes.
            string expected = JsonSerializer.Serialize(v, Wire.Default.View);
            double? Finish(int index)
            {
                var w = root.Fork();
                if (JsonSerializer.Serialize(w.Observe(), Wire.Default.View) != expected)
                    throw new InvalidDataException("fork changed observation/menu");
                w.Apply(index);
                while (!w.Stopped)
                {
                    var u = w.Observe();
                    w.Apply(Pick(u, u.Seat == owner ? student : opponent));
                }
                return w.Score(owner);
            }
            double? za = Finish(a), zb = a == b ? za : Finish(b);
            return new(parent, version, k, v, a, b, za, zb);
        }
        // Earlier termination contributes zero to the curve but no action label.
        var z = root.Score(owner);
        return new(parent, version, k, null, -1, -1, z, z);
    }
}

// Two decisions with an opponent action and a forced action between them.
// No action or outcome from this toy may enter game training.
sealed class ExampleWorld(bool favorable) : IWorld
{
    int phase;
    double? z;
    readonly List<Seen> history = new();
    public bool Stopped => z.HasValue;
    public View Observe() => new(phase == 1 ? 1 : 0, phase < 3 ? 1 : 2,
        [], history.ToArray(), phase switch {
            0 => [new("now"), new("prepare")],
            1 => [new("reply"), new("other")],
            2 => [new("forced")],
            3 => [new("fallback"), new("convert")],
            _ => throw new InvalidOperationException()
        });
    public void Apply(int index)
    {
        if (Stopped) throw new InvalidOperationException();
        history.Add(new(Observe().Menu[index].Op, -1, -1, 0));
        if (phase == 0 && index == 0) z = .5;
        if (phase == 2) history.Add(new("reveal", -1, -1, favorable ? 1 : 0));
        if (phase == 3) z = index != (favorable ? 1 : 0) ? 0 : favorable ? 1 : .5;
        phase++;
    }
    public IWorld Fork()
    {
        var w = new ExampleWorld(favorable) { phase = this.phase, z = this.z };
        w.history.AddRange(history);
        return w;
    }
    public double? Score(int owner) => owner == 0 ? z : 1 - z;
}
