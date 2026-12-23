#if V9_FORECAST_PROBE
// Standalone harness linked against the exact candidate DLL; never compiled
// into the gameplay/collector project. Exercise legal menus, not prior games.
using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.Json;
using ShadowverseFan.DeckSearch.V9;
using ShadowverseFan.KernelV3.Battle;

var pool=V9WaveServer.LoadStandardPool(args[0]);
var decks=V9WaveServer.Load14DeckRoster(pool,args[0],"");
var ids=decks.SelectMany(r=>r.Deck.Cards.Select(e=>e.cardId)).Distinct().ToArray();
var graph=V9RuleGraphCompiler.Compile(pool,ids,permuteSeed:0);
var idx=V9RuleGraphExporter.BuildIndexOnly(graph);
V9ObservationEncoder.PrewarmSchema(pool.Schema);
var ty=typeof(V9MatchWorld);
const BindingFlags inst=BindingFlags.Instance | BindingFlags.NonPublic;
var masked=ty.GetMethod("CloneWithAltHiddenWorld",inst);
var after=ty.GetMethod("ForecastAfter",inst);
var parity=ty.GetMethod("VerifyForkParity",BindingFlags.Static | BindingFlags.NonPublic);
void Same(V9MatchWorld a,V9MatchWorld b)=>parity.Invoke(null,new object[]{a,b});
int roots=0,branches=0,checks=0,replies=0,masks=0;
for(int j=0;j<14;j++)
{
    var w=new V9MatchWorld(pool,decks,graph,idx,(j*31+17)%392,221431184+733*j,extended:true);
    var rng=new Random(2213351+j);
    for(int i=0;i<95&&w.PrepareDecision();i++)
    {
        if(w.ActionCount<2 || w.CurrentPrompt!=null || w.State.PlayerTurnNumber(w.CurrentActor)<2+j%5)
        {
            if(!w.Apply(rng.Next(w.ActionCount)))throw new InvalidDataException("natural prefix");
            continue;
        }
        var alt=(V9MatchWorld)masked.Invoke(w,new object[]{4128800+j});
        Same(w,alt);
        int them=1-w.CurrentActor;
        int[] Hand(V9MatchWorld game)=>game.State.Players[them].Hand.Select(e=>e.Def.CardId).ToArray();
        if(!Hand(w).SequenceEqual(Hand(alt)))masks++;
        // Purposely replace the other seat's private history and perturb the
        // unobservable kernel clock. Forecast must discard both of them.
        var tracks=(V9SeatTracker[])ty.GetField("_trackers",inst).GetValue(alt);
        tracks[them]=new V9SeatTracker(them,null,extended:true);
        ty.GetProperty("StepsTaken").SetValue(alt,alt.StepsTaken+37);
        roots++;
        foreach(int a in new[]{0,w.ActionCount-1})
        {
            var pair=new object[]{a,1741007+11*j};
            var l=(V9MatchWorld)after.Invoke(w,pair);
            var r=(V9MatchWorld)after.Invoke(alt,pair);
            if (l==null||r==null) throw new InvalidDataException("unbound main action");
            branches++;
            for(int s=0;s<9;s++)
            {
                var ok=l.PrepareDecision();
                if(ok!=r.PrepareDecision())throw new InvalidDataException("outcome-dependent clock");
                if(!ok)
                {
                    if(l.Score(w.CurrentActor)!=r.Score(w.CurrentActor)) throw new InvalidDataException("unequal return");
                    break;
                }
                Same(l,r); checks++;
                if(l.CurrentActor==them)replies++;
                int pick=rng.Next(l.ActionCount);
                if(!l.Apply(pick)||!r.Apply(pick))throw new InvalidDataException("execution");
            }
        }
        break;
    }
}
if(masks<6 || roots<10 || checks<80 || replies<30)throw new InvalidDataException("insufficient coverage");
Console.WriteLine(JsonSerializer.Serialize(new{roots,branches,checks,replies,masks}));
#endif
