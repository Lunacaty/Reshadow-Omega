using System.Text.Json;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch;

// Offline rule regression, never a gameplay controller or training fixture.
internal static class NamedDeckShuffleRegression
{
    private const int FirstSeed=2105701, Trials=128;
    private const int Filler=10031310;
    private static void Require(bool ok,string claim)
    { if (!ok) throw new InvalidDataException(claim); }

    private static int[] DrawFive(CardPoolRuntime pool,int seed,int leftovers)
    {
        var (state,run,_)=TacticalBenchmarkSuite.CreateScenario(pool,pool.ToCardPoolView(),"巫师","皇家护卫",
            turn:10,pp:10,maxPp:10,ownLife:18,foeLife:20,ep:0,sep:1,seed:seed);
        var p=state.Players[0];
        var boss=state.CreateEntity(TacticalBenchmarkSuite.CardCocytus,ZoneRef.Hand,0);
        var spell=state.CreateEntity(TacticalBenchmarkSuite.CardDimensionClimb,ZoneRef.Hand,0,cost:0);
        for(int i=0;i<leftovers;i++)state.CreateEntity(Filler,ZoneRef.Hand,0);
        void Play(int entity)
        {
            var action=Arena.LegalActions(run).First(a=>a.Kind==PlayerActionKind.PlayCard && a.Subject?.EntityId==entity);
            Require(run.Execute(action) && !run.IsWaitingForInput,"card sequence failed");
        }
        Play(boss.EntityId);
        var members=state.DeckDefs.Expand("Apocalypse Deck");
        Require(p.Hand.Count==1+leftovers && p.Hand.Contains(spell) && state.EffectiveCost(spell)==0,"incorrect remaining hand");
        Require(p.Deck.Select(x=>x.Def.CardId).Order().SequenceEqual(members.Order()),"wrong named deck");
        Require(p.ReplacedDeckEpoch==1 && p.ReplacedDeckBaseCardIds.SequenceEqual(members.Order()),"public replacement record");
        Play(spell.EntityId);
        var cards=p.Hand.Select(x=>x.Def.CardId).ToArray();
        Require(cards.Length==5 && p.Deck.Count==members.Count+leftovers-5,"real five-card draw");
        Require(cards.Concat(p.Deck.Select(x=>x.Def.CardId)).Order().SequenceEqual(
            members.Concat(Enumerable.Repeat(Filler,leftovers)).Order()),"composition changed");
        return cards;
    }

    private static int TestWorld(bool memory)
    {
        int checks=0;
        foreach(int seat in new[]{0,1})
        foreach(int seed in new[]{1,37,73219})
        foreach(string label in new[]{"A generic test deck","","   "})
        foreach(int count in new[]{0,1,2,13})
        {
            var world=memory?(IVmWorld)new MemoryWorld(seed):new BattleState(seed:seed);
            if(world is BattleState live)live.TurnNumber=5;
            var ids=Enumerable.Range(0,count).Select(i=>912100+i).ToArray();
            var baseline=ids.ToArray();
            var rng=new Random(seed);
            if(!string.IsNullOrWhiteSpace(label))
                for(int i=baseline.Length-1;i>0;i--)
                {
                    int j=rng.Next(i+1);
                    (baseline[i],baseline[j])=(baseline[j],baseline[i]);
                }
            foreach(int id in ids.Append(912199))
            {
                var d=new CardDef{CardId=id,Name="test_"+id,Kind=CardKind.Spell};
                if(world is MemoryWorld mem)mem.RegisterCard(d);else ((BattleState)world).RegisterCard(d);
            }
            if(world is MemoryWorld m)
            {
                m.Create(912199,ZoneRef.Deck,seat);m.Create(912199,ZoneRef.Deck,1-seat);
            }
            else
            {
                var b=(BattleState)world;
                b.CreateEntity(912199,ZoneRef.Deck,seat);b.CreateEntity(912199,ZoneRef.Deck,1-seat);
            }
            world.ReplaceDeck(seat,label,ids);
            var d0=world.EnumerateZone(ZoneRef.Deck,seat).Select(e=>e.Def.CardId).ToArray();
            if(!d0.SequenceEqual(baseline))continue;
            Require(world.EnumerateZone(ZoneRef.Deck,1-seat).Single().Def.CardId==912199,"other deck changed");
            Require(!world.EnumerateZone(ZoneRef.Banished,seat).Any() && !world.EnumerateZone(ZoneRef.Cemetery,seat).Any(),"discard polluted");
            Require(ids.SequenceEqual(Enumerable.Range(912100,count)),"mutated definition");
            if(world.Rng.Next()!=rng.Next())continue; // catches even an accidental second shuffle
            if (world is BattleState b0)
            {
                Require(b0.EventLog.Count(x=>x.Kind==CoreEvent.OnDeckReplaced)==1,"replacement event");
                Require(!b0.EventLog.Any(x=>x.Kind==CoreEvent.OnDeckShuffled),"extra shuffle event");
            }
            checks++;
        }
        return checks;
    }

    internal static int Run(string gameRoot)
    {
        var pool=V8.V8BlindBenchHarness.LoadStandardPool(gameRoot);
        var results=new List<object>();bool pass=true;
        for(int m=0;m<=2;m++)
        {
            int hits=0,repeats=0;var orders=new HashSet<string>();int? firstHit=null,firstMiss=null;
            for(int seed=FirstSeed;seed<FirstSeed+Trials;seed++)
            {
                var cards=DrawFive(pool,seed,m);
                if(cards.Contains(TacticalBenchmarkSuite.CardAstaroth)){hits++;firstHit??=seed;}
                else firstMiss??=seed;
                orders.Add(string.Join(",",cards));
                if(cards.SequenceEqual(DrawFive(pool,seed,m)))repeats++;
            }
            results.Add(new {remaining=m,hits,orders=orders.Count,repeats,firstHit,firstMiss});
            pass &= repeats==Trials && hits>0 && hits<Trials && orders.Count>1;
        }
        int battle=TestWorld(false), memory=TestWorld(true);
        pass &= battle==72 && memory==72;
        Console.WriteLine(JsonSerializer.Serialize(new {
            contract="named-replacement-shuffle-v1",first=FirstSeed,last=FirstSeed+Trials-1,trials=Trials,results,
            worldCases=72,battle,memory,pass}));
        return pass?0:1;
    }
}

