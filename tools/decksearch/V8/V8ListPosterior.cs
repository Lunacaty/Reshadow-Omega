using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// A hypothesis is an entire public format list, never an opponent's actual
// list or hand. Only the leader and faces played in front of both players
// condition the posterior. The nonzero contamination term covers generated
// cards and transformations. Multiplicity is capped by visible distinct plays.
internal sealed class V8ListPosterior
{
    private sealed record Candidate(string Clan, Dictionary<int,int> Stock,
        (CardDef Card,double ExpectedCopies)[] Tickets);
    private readonly Candidate[] _pool;

    internal V8ListPosterior(IEnumerable<(string Clan, (CardDef Card,int Copies)[] Entries)> lists)
    {
        _pool=lists.Select(row=>new Candidate(row.Clan,
            row.Entries.ToDictionary(k=>k.Card.CardId,k=>k.Copies),
            row.Entries.OrderBy(x=>x.Card.CardId).Select(x=>(x.Card,(double)x.Copies)).ToArray())).ToArray();
        if(_pool.Length<2 || _pool.Any(c=>c.Stock.Count==0))throw new InvalidDataException("Empty public field");
    }

    internal (CardDef Card,double ExpectedCopies)[][] Sample(MatchRunner runner,int observer,int seed,int worlds,
        (CardDef Card,double ExpectedCopies)[] fallback,out int faces,out int distinct,out double maxWeight)
    {
        var publicPlayer=runner.State.Players[1-observer];
        string visibleClan=publicPlayer.Leader?.Def?.Clan.Name;
        var cohort=_pool.Where(c=>String.Equals(c.Clan,visibleClan,StringComparison.Ordinal)).ToArray();
        faces=distinct=0;maxWeight=0;
        if(cohort.Length==0)return Enumerable.Repeat(fallback,worlds).ToArray();
        var plays=new Dictionary<int,int>();
        var seen=new HashSet<int>();
        foreach(var snap in publicPlayer.PlayedSnapshotsThisMatch)
        {
            var face=snap?.Def;
            if(face==null || face.IsToken || !seen.Add(snap.EntityId))continue;
            plays[face.CardId]=plays.GetValueOrDefault(face.CardId)+1;
        }
        faces=seen.Count;
        var log=new double[cohort.Length];
        for(int j=0;j<cohort.Length;j++)
        {
            foreach(var (id,n) in plays)
            {
                int copies=cohort[j].Stock.GetValueOrDefault(id);
                for(int k=0;k<n;k++)log[j]+=Math.Log(.15+Math.Max(0,copies-k));
            }
        }
        double peak=log.Max();
        var mass=log.Select(v=>Math.Exp(v-peak)).ToArray();
        double total=mass.Sum();
        maxWeight=1/total;
        // Systematic stratification, randomized slot assignment: no correlation
        // between a hypothesized list and its simulated opponent's controller.
        var rng=new Random(seed);
        var selected=new int[worlds];
        double first=rng.NextDouble();int i=0;double right=mass[0];
        for(int k=0;k<worlds;k++)
        {
            double point=(first+k)*total/worlds;
            while(i+1<mass.Length && point>=right)right+=mass[++i];
            selected[k]=i;
        }
        rng.Shuffle(selected);
        distinct=selected.Distinct().Count();
        return selected.Select(j=>cohort[j].Tickets).ToArray();
    }

    // Re-sample an information set once, then make independently mutable
    // forks of the same hypothetical state. The 6 plans within one world
    // share a game RNG stream, not mutable entity state or policy memory.
    internal static V8Wave.Lane[] Fork(V8Wave.Lane root,int observer,int opening,int turn,int id,int arms,
        int worlds,int initial,int alternative,(CardDef Card,double ExpectedCopies)[][] tickets,
        V8Ballot ballot,Dictionary<int,V8Reachability.Profile> profiles,byte[] guide,bool exchange)
    {
        var result=new V8Wave.Lane[worlds*arms];
        int salt=V8Seeds.Mix(812905,turn,719);
        var labels=new[]{V8PlanExecutor.FormatActionKey(root.Legal[initial]),V8PlanExecutor.FormatActionKey(root.Legal[alternative])};
        for(int w=0;w<worlds;w++)
        {
            int key=V8Seeds.Mix(salt,opening,w+391);
            int stream=V8Seeds.Mix(key,479);
            if(stream==0)throw new InvalidDataException("Unseeded world");
            var belief=V8Prospect.Sample(root.Runner,observer,tickets[w],key);
            for(int a=0;a<arms;a++)
            {
                int k=w*arms+a;
                var trial=MatchRunner.AttachPlaying(belief.CloneFastExact(stream),root.Runner);
                var child=new V8Wave.Lane(trial,id){PerspectiveSlot=k+1,Ballot=ballot,
                   Advisor=new V8Reachability(profiles,guide,id),Owner=observer,Reserve=root.Reserve};
                if(!exchange)child.Deferred=root.Deferred?.Fork();
                result[k]=child;
                if(!child.Ready() || child.Actor!=observer || child.P!=null){child.Reason=9;continue;}
                int selected=Resolve(a&1);
                if(selected<0){child.Reason=9;continue;}
                if(exchange && a>=(arms==6?4:2))
                {
                    int alt=Resolve(1-(a&1));
                    if(alt<0){child.Reason=9;continue;}
                    child.Deferred=V8DeferredLine.Exchange(child,child.Legal[alt]);
                }
                child.Apply(selected);
                int Resolve(int arm)
                {
                    int expected=arm==0?initial:alternative;
                    string label=labels[arm];
                    if((uint)expected<child.Legal.Count && V8PlanExecutor.FormatActionKey(child.Legal[expected])==label)return expected;
                    return child.Legal.FindIndex(x=>V8PlanExecutor.FormatActionKey(x)==label);
                }
            }
        }
        return result;
    }
}
