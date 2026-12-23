using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;

namespace ShadowverseFan.DeckSearch.V9;

// Import only an engine-generated TRAIN capsule. It reconstructs a prefix;
// the recorded continuation is never run or passed to an evaluator/learner.
internal static class V9BackplayReset
{
    internal sealed record Restored(int Parent,int Cell,int GameSeed,int Seat,int Turn,int Scenario,
                                    string Opening,V9MatchWorld World,V9IsolatedMechanismTracker PrefixObserver);
    internal static Restored[] Restore(string input,string output,CardPoolRuntime pool,
        List<(string DeckKey,ConstructedDeck Deck,EffectiveDeckProfile Profile)> roster,
        V9RuleGraph graph,V9RuleGraphIndex index,int[] trainCells,string fingerprint)
    {
        using var readers=JsonDocument.Parse(File.ReadAllBytes(input));
        var r=readers.RootElement;
        if(r.GetProperty("type").GetString()!="train-engine-prefix/1" || r.GetProperty("seed_domain").GetInt32()!=0 ||
           !string.Equals(r.GetProperty("roster").GetString(),fingerprint,StringComparison.OrdinalIgnoreCase) ||
           r.GetProperty("rules").GetString()!=index.RulesDigest)
            throw new InvalidDataException("curriculum source schema/roster/rules does not match");
        var cases=r.GetProperty("cases").EnumerateArray().ToArray();
        if(cases.Length is <1 or >6)throw new InvalidDataException("reset-only check, no training rollout");
        var receipts=new List<object>();var restored=new List<Restored>();
        foreach(var x in cases)
        {
            int cell=x.GetProperty("cell").GetInt32(),p=x.GetProperty("parent").GetInt32();
            int seed=x.GetProperty("source_seed").GetInt32(),seat=x.GetProperty("seat").GetInt32();
            int turn=x.GetProperty("turn").GetInt32(),cut=x.GetProperty("ordinal").GetInt32();
            if(!trainCells.Contains(cell)||seat is not (0 or 1)||p<0||cut<=0||turn<2||turn>12)
                throw new InvalidDataException("not an existing legal post-mulligan training root");
            int actualSeed=V9WaveServer.ParentSeed(0,seed,p);
            var w=new V9MatchWorld(pool,roster,graph,index,cell,actualSeed,V9MatchWorld.DefaultStepLimit,true);
            bool lateChance=x.TryGetProperty("real_shuffle_cut",out var late) && late.GetBoolean();
            int chanceBatch=x.TryGetProperty("chance_batch",out var cb)?cb.GetInt32():0;
            if(chanceBatch is <0 or >8 || chanceBatch!=0&&!lateChance)
                throw new InvalidDataException("nonstandard chance batch requires an isolated real shuffle");
            if(lateChance) w.TraceBackplayDeckChance();
            var observer=new V9IsolatedMechanismTracker(seat,seat==0?w.Deck0Index:w.Deck1Index);
            var open=V9WaveServer.OpeningCommitment(w,actualSeed);
            if(!string.Equals(open,x.GetProperty("opening_sha").GetString(),StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("source has a different natural opening");
            var tapes=x.GetProperty("tapes").EnumerateArray().Select(z=>z.EnumerateArray().ToArray()).ToArray();
            if(tapes.Length!=2||tapes[seat].Length!=cut+1||tapes.Any(a=>a.Length>220))
                throw new InvalidDataException("prefix contains unknown or future continuation steps");
            var cursor=new int[2];
            while(w.PrepareDecision())
            {
                int u=w.CurrentActor;
                if((u is not (0 or 1))||(uint)cursor[u]>=(uint)tapes[u].Length)
                    throw new InvalidDataException("seat tape ended before the planned cut");
                var e=tapes[u][cursor[u]];
                bool atCut=u==seat&&cursor[u]==cut;
                int take=atCut?-1:e.GetProperty("pick").GetInt32();
                if(!atCut&&(uint)take>=w.ActionCount)throw new InvalidDataException("recorded action is out of range");
                if(atCut&&e.TryGetProperty("pick",out _))
                    throw new InvalidDataException("future action present at the cut");
                string kind=atCut?null:w.CurrentIsMulligan?"Mulligan":
                    w.CurrentPrompt!=null?w.CurrentPrompt.Kind.ToString():w.CurrentLegal?[take].Kind.ToString();
                int t=w.CurrentIsMulligan?0:w.State.PlayerTurnNumber(u);
                var a=e.GetProperty("own_hand_faces_and_costs").EnumerateArray().Select(y=>y.GetInt32()).ToArray();
                var current=w.State.Players[u].Hand.SelectMany(q=>new[]{q.Def.CardId,w.State.EffectiveCost(q)}).ToArray();
                // At the actual cut no recorded action is accepted at all.
                // Prior atoms are validated against the same actor's view.
                if(t!=e.GetProperty("turn").GetInt32()||!atCut&&kind!=e.GetProperty("move").GetString()||
                   e.GetProperty("legal").GetInt32()!=w.ActionCount||!a.SequenceEqual(current))
                    throw new InvalidDataException("prefix action/own-visible state changed at step "+w.StepsTaken);
                if(atCut)
                {
                    if(t!=turn||w.MulliganCount!=2)throw new InvalidDataException("wrong own-turn anchor");
                    if(lateChance && w.State.OfflineDeckChanceCount<=0)
                        throw new InvalidDataException("selected anchor has no witnessed in-game shuffle");
                    string view=V9LiveCampaign.Key(w);string unseen=UnseenCommitment(w);
                    int found=0,changed=0;var worlds=new HashSet<string>{unseen};
                    // Reserve accepted orderings of earlier batches by
                    // reconstructing prefixes only; never replay those games.
                    for(int b=0;b<=chanceBatch;b++)
                    for(int k=0;k<4;k++)
                    {
                        int suffix=V9WaveServer.ParentSeed(0,unchecked(seed^(0x5b0b9f6d+b*0x3d5f23)),p*7+k,fork:true);
                        var exact=w.ReplayTogether(suffix,out var sibling,preferLateDeckChance:lateChance);
                        if(V9LiveCampaign.Key(exact)!=view)throw new InvalidDataException("exact replay altered public root");
                        if(sibling==null)continue;
                        if(V9LiveCampaign.Key(sibling)!=view)throw new InvalidDataException("randomized run altered observed history");
                        if(b==chanceBatch) found++;
                        if(worlds.Add(UnseenCommitment(sibling)) && b==chanceBatch)
                        {
                            restored.Add(new(p,cell,actualSeed,seat,t,k,open,sibling,observer.Clone()));
                            changed++;
                        }
                    }
                    receipts.Add(new {parent=p,seat,turn=t,steps=w.StepsTaken,scope="train",validated_alternatives=found,
                        distinct_new_unseen_suffixes=changed,same_public_root=true,
                        chance_scope=lateChance?"verified_actual_shuffle":"opening_tail",chance_batch=chanceBatch,
                        exact_game_outcome_not_consumed=true,after_cut_actions=0});
                    break;
                }
                cursor[u]++;
                // This is an evidence-only tally of the legally replayed prefix.
                // It is copied to the file-3 observer, never into policy input,
                // program selection, training, or any action label.
                if(u==seat) observer.ObserveBeforeOwnerAction(w,take);
                if(!w.Apply(take))throw new InvalidDataException("recorded atom no longer legal");
                if(u==seat) observer.ObserveAfterOwnerAction(w);
            }
        }
        if(receipts.Count!=cases.Length)throw new InvalidDataException("original episode ended before curriculum reset");
        string q=JsonSerializer.Serialize(new{cases=receipts,kind="reset-only, no games replayed past cuts"},
                                          new JsonSerializerOptions{WriteIndented=true});
        File.WriteAllText(Path.Combine(output,"backplay_reset_receipt.json"),q);
        return restored.ToArray();
    }

    private static string UnseenCommitment(V9MatchWorld w)
    {
        using var m=new MemoryStream();
        using var b=new BinaryWriter(m);
        foreach(var u in w.State.Players)
        {
            b.Write(u.Deck.Count);
            foreach(var e in u.Deck)b.Write(e.Def.CardId);
        }
        // Not returned, logged, or included in any policy-visible tensor.
        return Convert.ToHexString(SHA256.HashData(m.GetBuffer().AsSpan(0,(int)m.Length)));
    }
}
