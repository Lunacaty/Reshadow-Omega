using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ShadowverseFan.DeckSearch.Omega;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch;
internal static class V6ValueTerminal {
 const string Pin="b4ea74f0036de0a68c5c064ab2e2ada590369373001f2b7a1c7af36260fb1451";
 const string Contract="reshadow.v6a.strict_public_action_capture.v1";
 static CardPoolRuntime pool; static CardPool view; static OmegaEncoder enc; static Candidate[] decks;
 static readonly JsonSerializerOptions J = new(){ PropertyNamingPolicy=JsonNamingPolicy.CamelCase };
 static string H(object o)=>V6Beam.H(JsonSerializer.Serialize(o,J));
 static object Obs(EncodedObservation o){int n=o.ActionCount;return new{card_idx=o.CardIndices.Select(x=>(int)x).ToArray(),pad_mask=o.PadMask,feats=o.EntityFeatures,own_bag=o.OwnDeckBag.Select(x=>(int)x).ToArray(),opp_bag=o.ObservedOppBag.Select(x=>(int)x).ToArray(),opp_clan=(int)o.OpponentClanIdx,act_kind=o.ActionKinds.Take(n).Select(x=>(int)x).ToArray(),act_src=o.ActionSrcTokens.Take(n).Select(x=>(int)x).ToArray(),act_dst=o.ActionDstTokens.Take(n).Select(x=>(int)x).ToArray(),act_feats=o.ActionFeatures.Take(n*28).ToArray(),legal_mask=o.LegalActionMask.Take(n).ToArray()};}
 sealed record Run(bool terminal,int? winner,int steps,int rootStep,string rootVisibleHash,string rootLegalHash,string[] rootLegalKeys,object obs,string traceSha256,string error);
 static Run Play(int seed,int viewer,int first,StrictNet net) {
   var trace=new List<string>(); int steps=0, rootStep=-1;string vh=null,lh=null;string[] keys=null;object ob=null;
   var pair=(seed%2==0)?new[]{decks[0],decks[1]}:new[]{decks[1],decks[0]};
   var state=pool.CreateBattleState(seed,view,loadInstalledContent:false,captureBattleLogs:false);var r=new MatchRunner(state);
   var ht=new[]{new PublicHandTracker(0),new PublicHandTracker(1)};
   var pilot=new[]{0,1}.Select(_=>new OmegaHistoryPilot(enc,net,simulationBudget:0,sampleFromVisitDistribution:true,temperature:1f,useGumbelNoise:false,exactLethalNodeLimit:0)).ToArray();
   void Add(object x)=>trace.Add(H(x));
   r.StartWithProfiles(first,pair[0].Deck,pair[0].Profile,pair[1].Deck,pair[1].Profile);
   int k=0;while(r.PendingChoice is {} opening){if(++k>32)throw new InvalidOperationException("opening cap"); int p=opening.PlayerId;var a=pilot[p].ChoosePending(r,opening,null,Seeds.Combine(seed,100+k));Add(new{kind="opening",p,ctx=V6Beam.PH(opening),answer=a});if(!r.SubmitChoice(opening.ChoiceId,a))throw new Exception("opening rejected");}
   foreach(var t in ht)t.RecordPreMulliganHand(state);
   for(int p=0;p<2;p++){var ans=pilot[p].SampleMulligan(state,p,Seeds.Combine(seed,200+p),ht[p]).ToHashSet();Add(new{kind="mulligan",p,answer=ans.Order().ToArray()});r.Mulligan(p,state.Players[p].Hand.Where(z=>ans.Contains(z.EntityId)).ToArray());}
   r.ConfirmMulligan();foreach(var t in ht)t.RecordPostMulliganHand(state);
   while(r.Phase!=MatchPhase.Finished && steps<900){
     steps++; int p=r.PendingChoice?.PlayerId??r.ActivePlayer; int actionSeed=Seeds.Combine(seed,1000+steps);
     if(r.PendingChoice is {} pending){
       PublicHandTracker.SyncAndTrimEventLog(r.State,ht[0],ht[1],64,midAbilityPending:r.PreAction==null);
       var ans=pilot[p].ChoosePending(r,pending,ht[p],actionSeed);
       Add(new{kind="pending",p,v=V6Beam.VH(r,p),ctx=V6Beam.PH(pending),answer=ans,actionSeed});
       if(!r.SubmitChoice(pending.ChoiceId,ans))throw new Exception("pending rejected");
     }else{
       PublicHandTracker.SyncAndTrimEventLog(r.State,ht[0],ht[1],64);var legal=Arena.SmartLegalActions(r,false);
       if(legal.Count==0)throw new Exception("empty action support");
       string vis=V6Beam.VH(r,p), ctx=V6Beam.LH(legal);
       if(ob==null && p==viewer && legal.Count>=2){
         var o=StrictNet.Project(enc.EncodeFullMainPhase(r,legal,p,ht[p]));if(o.ActionCount!=legal.Count)throw new Exception("catalog mismatch");
         rootStep=steps;vh=vis;lh=ctx;keys=legal.Select(V6Beam.Key).ToArray();ob=Obs(o);
       }
       int i=pilot[p].ChooseActionIndex(r,legal,actionSeed,ht[p]);
       if(i<0||i>=legal.Count)throw new Exception("invalid action"); Add(new{kind="action",p,v=vis,ctx,chosen=V6Beam.Key(legal[i]),actionSeed});
       if(!r.Execute(legal[i]))throw new Exception("action rejected");
     }
   }
   var w=r.Winner();bool ok=r.Phase==MatchPhase.Finished && (w is 0 or 1 or -2) && r.Vm.Status!=VmStatus.Faulted && state.UnresolvedSpawnCount==0;
   Add(new{phase=r.Phase.ToString(),w,steps,terminal=ok});
   return new(ok,ok?w:null,steps,rootStep,vh,lh,keys,ob,H(trace),ok?(ob==null?"no eligible main root":""):"nonterminal or invalid settlement");
 }
 public static int Main(string[] args){
    if(args.Length!=0)throw new ArgumentException("fixed 8 preregistered games; no overrides");
    if(Environment.GetEnvironmentVariables().Keys.Cast<string>().Any(k=>k.StartsWith("OMEGA_")))throw new Exception("unexpected OMEGA settings");
    var proc=Process.GetCurrentProcess();long m=proc.ProcessorAffinity.ToInt64();proc.ProcessorAffinity=(IntPtr)(m&-m);proc.PriorityClass=ProcessPriorityClass.BelowNormal;
    var root=Stage1SelfTest.FindGameRoot();var settings=OmegaTrainingPipeline.CreateStandardSubsetSettings(root);pool=settings.LoadPool(root);view=pool.ToCardPoolView();enc=new(pool);
    var ladder=OmegaTrainingPipeline.LoadCuratedLadderDecks(root,pool,view,settings);decks=new[]{"虫妖","造物鱼"}.Select(s=>ladder.Single(z=>z.Deck.Name==s)).ToArray();
    var path=Path.GetFullPath("game/.omega-work/v6-research-dot-20261209-02/c/candidate.rnet");
    if(Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(path))).ToLowerInvariant()!=Pin)throw new Exception("actor identity mismatch");
    using var owned=new NativeSimdInferencer(path); using var net=new StrictNet(owned);
    var bytes=new List<string>();foreach(int seed in Enumerable.Range(2026121201,8)){
      int first=(seed/2)&1,viewer=(seed&1)^first;
      var x=Play(seed,viewer,first,net);var y=Play(seed,viewer,first,net);
      bool repeat=x.traceSha256==y.traceSha256 && x.winner==y.winner && x.terminal==y.terminal && x.rootStep==y.rootStep&&x.steps==y.steps&&x.error==y.error&&x.rootVisibleHash==y.rootVisibleHash && x.rootLegalHash==y.rootLegalHash && H(x.obs)==H(y.obs);
      if(!repeat)throw new Exception("independent replay identity mismatch, seed "+seed);
      var row=new{schema="reshadow.v6.value_terminal_capture.v1",source="autonomous-selfplay",split="value-holdout",episodeSeed=seed,firstPlayer=first,viewer,rootStep=x.rootStep,rootSelection="first main decision for preregistered viewer with 2+ legal moves",rootVisibleHash=x.rootVisibleHash,rootLegalHash=x.rootLegalHash,rootLegalKeys=x.rootLegalKeys,obs=x.obs,terminal=x.terminal,winner=x.winner,replayWinner=y.winner,replayVerified=repeat,traceSha256=x.traceSha256,replayTraceSha256=y.traceSha256,behaviorRnetSha256=Pin,observationContract=Contract,behaviorProjection=Contract,steps=x.steps,error=x.error,seatDecks=(seed%2==0)?new[]{"虫妖","造物鱼"}:new[]{"造物鱼","虫妖"},forwardPolicy="native-pure-zero-search-T1",netRowsReplayed=net.ActualRows};
      bytes.Add(JsonSerializer.Serialize(row,J));Console.Error.WriteLine($"completed {seed}: {x.steps} decisions; repeat={repeat}; terminal={x.terminal}; root={x.rootStep}");
    }
    string dest=Path.GetFullPath("tools/reshadow_omega/v6_value_capture/holdout_terminal_1201_1208.jsonl"),tmp=dest+".partial-"+Guid.NewGuid().ToString("N");
    if(File.Exists(dest))throw new IOException("already published; do not overwrite");
    File.WriteAllLines(tmp,bytes,new UTF8Encoding(false));File.Move(tmp,dest,false);return 0;
 }
}
