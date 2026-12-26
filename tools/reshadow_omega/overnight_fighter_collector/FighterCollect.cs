using System.IO.Compression;
using System.Numerics;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;
using ShadowverseFan.DeckSearch.Omega;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch;
internal static class FighterCollect{
 static string Sha(string p)=>Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(p))).ToLowerInvariant();
 static string B64(Array v){byte[] b=new byte[Buffer.ByteLength(v)]; Buffer.BlockCopy(v,0,b,0,b.Length);return Convert.ToBase64String(b);}
 static EncodedObservation Visible(EncodedObservation o){
   var ci=(short[])o.CardIndices.Clone();var pm=(bool[])o.PadMask.Clone();var es=new float[o.EntityFeatures.Length];var af=new float[o.ActionFeatures.Length];
   for(int i=0;i<pm.Length;i++){int b=56*i,zone=(int)o.EntityFeatures[b];if(i<3){pm[i]=false;ci[i]=-1;es[b]=i+1;if(i==0)foreach(int k in new[]{1,2,3,4,5,6,7,12,18})es[k]=o.EntityFeatures[k];}
      else if(!pm[i]&&(zone==4||zone==6||zone==7)) Array.Copy(o.EntityFeatures,b,es,b,10);
      else{pm[i]=true;ci[i]=-1;}}
   for(int i=0;i<o.ActionCount;i++)foreach(int k in new[]{19,24,25,26})af[i*28+k]=o.ActionFeatures[i*28+k];
   return o with{CardIndices=ci,PadMask=pm,EntityFeatures=es,ActionFeatures=af,OwnDeckBag=new byte[o.OwnDeckBag.Length],ObservedOppBag=new byte[o.ObservedOppBag.Length],OverrideDeckPosterior=null};
 }
 static object Pack(EncodedObservation o)=>new{CardIndices=B64(o.CardIndices),PadMask=B64(o.PadMask),EntityFeatures=B64(o.EntityFeatures),OwnDeckBag=B64(o.OwnDeckBag),ObservedOppBag=B64(o.ObservedOppBag),ActionKinds=B64(o.ActionKinds),ActionSrcTokens=B64(o.ActionSrcTokens),ActionDstTokens=B64(o.ActionDstTokens),ActionFeatures=B64(o.ActionFeatures),LegalActionMask=B64(o.LegalActionMask),OpponentClanIdx=(int)o.OpponentClanIdx};
 static string Bucket(string k){uint h=2166136261;foreach(char v in k)h=unchecked((h^(byte)v)*16777619);return (h&65535u).ToString(System.Globalization.CultureInfo.InvariantCulture);}
 static double U(double[] st){double n=st[0],w=st[1],a=1+w,b=1+n-w;return Math.Sqrt(a*b/((a+b)*(a+b)*(a+b+1)))+0.25/Math.Sqrt(n+1);}
 static string[] Signatures(EncodedObservation o,int viewerTurn,int pp,int combo,int hand,int myBoard,int otherBoard,int deckId){
   int[] tokenCard=o.CardIndices.Select(x=>(int)x).ToArray();int n=o.ActionCount;
   string ctx=$"{deckId}:{Math.Min(5,viewerTurn/2)}:{Math.Min(5,pp/2)}:{Math.Min(4,combo)}:{Math.Min(4,hand/2)}:{Math.Min(3,myBoard)}:{Math.Min(3,otherBoard)}";
   string IdAt(byte i)=>i<tokenCard.Length&&!o.PadMask[i]?tokenCard[i].ToString():"-1";
   return Enumerable.Range(0,n).Select(i=>{int mat=0;for(int f=24;f<27;f++)mat+=BitOperations.PopCount((uint)o.ActionFeatures[i*28+f]);
      return $"{ctx}|{o.ActionKinds[i]}:{IdAt(o.ActionSrcTokens[i])}:{IdAt(o.ActionDstTokens[i])}:{mat}";}).ToArray();
 }
 public static int Main(string[] args){
   if(args.Length==2 && args[0]=="assets-probe"){
      string game=Stage1SelfTest.FindGameRoot();var ss=OmegaTrainingPipeline.CreateStandardSubsetSettings(game);var pp=ss.LoadPool(game);var vv=pp.ToCardPoolView();var ee=new OmegaEncoder(pp);
      using var jj=JsonDocument.Parse(File.ReadAllBytes(args[1]));var recorded=jj.RootElement.GetProperty("cards").EnumerateArray().OrderBy(x=>x.GetProperty("index").GetInt32()).ToArray();
      var current=ee.BuildAstBank().Cards;int differences=0;if(current.Length!=recorded.Length)throw new Exception("rule count drift");
      for(int i=0;i<current.Length;i++){var a=current[i];var b=recorded[i];if(a.CardId!=b.GetProperty("cardId").GetInt32()||a.BaseCost!=b.GetProperty("baseCost").GetInt32()||a.BaseAtk!=b.GetProperty("baseAtk").GetInt32()||a.BaseLife!=b.GetProperty("baseLife").GetInt32()||a.KindIdx!=b.GetProperty("kindIdx").GetInt32()||a.ClanIdx!=b.GetProperty("clanIdx").GetInt32()||a.IsToken!=b.GetProperty("isToken").GetBoolean()||a.OrderedRules!=b.GetProperty("orderedRules").GetString())differences++;}
      var roster=OmegaTrainingPipeline.LoadCuratedLadderDecks(game,pp,vv,ss);
      var sizes=new[]{"虫妖","造物鱼"}.Select(n=>roster.Single(z=>z.Deck.Name==n).Deck.Cards.Sum(v=>v.Item2)).ToArray();
      Console.WriteLine(JsonSerializer.Serialize(new{schema="fighter-assets/v1",ruleBank=Sha(args[1]),cards=current.Length,orderedRuleMismatches=differences,deckSizes=sizes}));
      if(differences!=0||!sizes.SequenceEqual(new[]{40,40}))throw new Exception("rule/deck preflight failed");return 0;}
   if(args.SequenceEqual(new[]{"host-only"})){Console.WriteLine(JsonSerializer.Serialize(new{schema="fighter-host-only/v1",entrySha=Sha(typeof(FighterCollect).Assembly.Location),runtime=Environment.Version.ToString()}));return 0;}
   if(args.Length==3&&args[0]=="probe-network"){if(Sha(args[1])!=args[2])throw new Exception("native probe pin");using var native=new NativeSimdInferencer(args[1]);int c=native.NumCards;if(c!=293)throw new Exception("wrong card count");var ci=Enumerable.Repeat((short)-1,64).ToArray();var pm=Enumerable.Repeat(true,64).ToArray();for(int k=0;k<3;k++)pm[k]=false;var f=new float[64*56];f[0]=1;f[56]=2;f[112]=3;var obs=new EncodedObservation(ci,pm,f,new byte[c],new byte[c],0,1,new byte[1],new byte[1],new byte[1],new float[28],new[]{true});var q=native.Evaluate(obs);if(q.PolicyLogits.Length!=1||!float.IsFinite(q.PolicyLogits[0])||!float.IsFinite(q.WinScore))throw new Exception("native load/forward failure");Console.WriteLine(JsonSerializer.Serialize(new{schema="fighter-native-reload/v1",sha=args[2],cards=c,logit=q.PolicyLogits[0],winScore=q.WinScore}));return 0;}
   if(args.Length!=8||args[0]!="collect")throw new ArgumentException("collect actor.rnet actorSHA ast-bank.json counts.json countsSHA seedsCSV newOutput.gz");
   string actor=args[1],bankPath=args[3],countsPath=args[4],dest=args[7];int[] seeds=args[6].Split(',').Select(int.Parse).ToArray();
   if(!BitConverter.IsLittleEndian||seeds.Length<2||seeds.Length>16||seeds.Length%2!=0||seeds.Distinct().Count()!=seeds.Length||seeds.Any(s=>s<1)||Sha(actor)!=args[2]||Sha(countsPath)!=args[5])throw new Exception("invalid collection scope or pins");
   using var bank=JsonDocument.Parse(File.ReadAllBytes(bankPath));var counts=JsonSerializer.Deserialize<Dictionary<string,double[]>>(File.ReadAllBytes(countsPath));
   if(counts==null||counts.Count>100000||counts.Values.Any(s=>s.Length!=2||!double.IsFinite(s[0]+s[1])||s[0]<0||s[1]<0||s[1]>s[0]))throw new Exception("bad exploration archive");
   string gr=Stage1SelfTest.FindGameRoot();var settings=OmegaTrainingPipeline.CreateStandardSubsetSettings(gr);var pool=settings.LoadPool(gr);var vw=pool.ToCardPoolView();var encoder=new OmegaEncoder(pool);
   if(!bank.RootElement.GetProperty("cards").EnumerateArray().OrderBy(c=>c.GetProperty("index").GetInt32()).Select(c=>c.GetProperty("cardId").GetInt32()).SequenceEqual(encoder.IndexToCardId))throw new Exception("wrong rule vocabulary");
   var ladder=OmegaTrainingPipeline.LoadCuratedLadderDecks(gr,pool,vw,settings);
   var ds=new[]{"虫妖","造物鱼"}.Select(n=>ladder.Single(d=>d.Deck.Name==n)).ToArray();
   using var net=new NativeSimdInferencer(actor);using var file=new FileStream(dest,FileMode.CreateNew);using var gz=new GZipStream(file,CompressionLevel.Fastest);using var writer=new StreamWriter(gz,new UTF8Encoding(false));
   for(int episode=0;episode<seeds.Length;episode++){
     int seed=seeds[episode],first=(episode/2+seeds[0]%2)%2;int d0=episode%2,d1=1-d0;var state=pool.CreateBattleState(seed,vw,loadInstalledContent:false,captureBattleLogs:false);var r=new MatchRunner(state);
     var rng=new Random(Seeds.Combine(seed,161701));r.StartWithProfiles(first,ds[d0].Deck,ds[d0].Profile,ds[d1].Deck,ds[d1].Profile);
     var rows=new List<object>();int promptCount=0;
     while(r.Phase!=MatchPhase.Finished){
       if(rows.Count+promptCount>=900||state.UnresolvedSpawnCount!=0||r.Vm.Status==VmStatus.Faulted)throw new Exception("incomplete game; no accepted output");
       if(r.PendingChoice is {} prompt){promptCount++;var ids=prompt.Candidates.Distinct().ToArray();rng.Shuffle(ids);int n=rng.Next(prompt.MinSelect,1+Math.Min(prompt.MaxSelect,ids.Length));if(!r.SubmitChoice(prompt.ChoiceId,ids.Take(n).ToArray())&&r.Phase!=MatchPhase.Finished)throw new Exception("prompt rejected");continue;}
       if(r.Phase==MatchPhase.Mulligan){r.ConfirmMulligan();continue;}
       if(r.Phase!=MatchPhase.Playing||r.IsWaitingForInput)throw new Exception("unknown phase");
       int seat=r.ActivePlayer;var p=state.Players[seat];var foe=state.Players[1-seat];var legal=Arena.LegalActions(r);if(legal.Count==0)throw new Exception("empty catalog");var obs=Visible(encoder.EncodeFullMainPhase(r,legal,seat));var pred=net.Evaluate(obs);int nAct=legal.Count;
       var pLog=pred.PolicyLogits;if(obs.ActionCount!=nAct||pLog.Length!=nAct||pLog.Any(x=>!float.IsFinite(x)))throw new Exception("policy mismatch");
       int pp=state.ReadCounter(seat,state.Schema.Counter("pp")),combo=state.ReadCounter(seat,state.Schema.Counter("combo"));int turn=state.PlayerTurnNumber(seat),myDeck=seat==0?d0:d1;
       var sig=Signatures(obs,turn,pp,combo,p.Hand.Count,p.Board.Count,foe.Board.Count,myDeck);var scores=sig.Select(k=>U(counts.TryGetValue(Bucket(k),out var v)?v:[0,0])).ToArray();var sumU=scores.Sum();var mx=pLog.Max();var pi=pLog.Select(x=>Math.Exp((double)x-mx)).ToArray();double sum=pi.Sum();var q=Enumerable.Range(0,nAct).Select(i=>.8*pi[i]/sum+.2*scores[i]/sumU).ToArray();
       int ix=0;double roll=rng.NextDouble(),cum=q[0];while(ix<nAct-1&&cum<=roll){ix++;cum+=q[ix];}
       var before=new{actor=seat,pp,combo,ownHp=p.Leader.Life,foeHp=foe.Leader.Life,hand=p.Hand.Select(c=>new{entity=c.EntityId,card=c.Def.CardId}).ToArray()};
       rows.Add(new{ordinal=rows.Count+1,seat,turn,deck=myDeck,index=ix,legalCount=nAct,logQ=Math.Log(q[ix]),priorChosen=scores[ix]/sumU,signatures=sig,nativeChosen=(double)pLog[ix],before,input=Pack(obs)});
       if(!r.Execute(legal[ix])&&r.Phase!=MatchPhase.Finished)throw new Exception("chosen action rejected");
     }
     int winner=r.Winner();if((winner!=0&&winner!=1&&winner!=-2)||r.Vm.Status==VmStatus.Faulted||state.UnresolvedSpawnCount!=0||rows.Count==0)throw new Exception("invalid terminal");
     writer.WriteLine(JsonSerializer.Serialize(new{schema="fighter-selfplay-v1",seed,first,decks=new[]{d0,d1},winner,promptCount,complete=true,actorSha=args[2],archiveSha=args[5],rows}));writer.Flush();
   }return 0;
 }
}