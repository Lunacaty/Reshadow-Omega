using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Packs;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// Epochs are projected from observed receipts: 1=known replacement draw,
// 0=other entry, -1=unknown after a hidden departure. The interval is the
// remaining possible number, never the kernel's true surviving count.
internal sealed record V9PublicHand(PublicSlotView[] Entries,int[] Epochs,int Low,int High)
{
    internal PublicSlotView this[int at]=>Entries[at];
    internal int Length=>Entries.Length;
}
/// Public/card-owner facts only. A reference in these rows is a semantic operator,
/// never a deck slot or a raw entity/card number. Context rows have no physical local ref.
internal static class V9PublicState
{
    internal readonly record struct PromptSource(RuntimeEntity Live, CardDef Face,
        PlayerActionKind? Action, CoreEvent? Trigger)
    {
        internal static PromptSource Of(MatchRunner runner)
        {
            if (runner.PreAction is { } pre)
            {
                var card=pre.Subject;
                if (pre.ActionKind!=PlayerActionKind.PlayCard || pre.AwaitingPlayVariant || card==null)
                    return new(card,card?.Def,pre.ActionKind,null) {
                        Grant=pre.ActionKind==PlayerActionKind.EngageAmulet ?
                            V9LiveEvidence.EngageGrant(card,runner.State.GrantedAbilities) : null };
                var state=runner.State;
                int a=pre.PlayerId;
                var side=state.Players[a];
                var variant=pre.PlayVariantId==0 ? null : state.CardDefOf(pre.PlayVariantId);
                int pp=state.ReadCounter(a,state.Schema.Counter("pp"))+side.BonusPp;
                var quote=runner.Turns.PlayCost(a,card);
                var alt=variant==null ? runner.Turns.SelectAlternatePlayForm(card,pp,quote.Cost,
                    side.Board.Count>=state.Rules.MaxBoardSize) : null;
                return new(card,alt??variant??card.Def,pre.ActionKind,null) { AlternateOwner=alt==null ? 0 : card.Def.CardId };
            }
            var frame = runner.Vm?.Frames.LastOrDefault();
            if (frame?.Scope?.Source is not { } src) return default;
            // A source can leave play while its trigger is still asking the player.
            // The client gets the original snapshot, not a lookup into a hidden zone.
            var live = runner.State.GetLive(src.EntityId,src.EntrySerial);
            return new(live,src.Snapshot?.Def ?? live?.Def,null,frame.Ability?.Trigger?.Event)
                { Grant=frame.Ability };
        }

        internal bool Ordered { get; init; }
        internal int AlternateOwner { get; init; }
        internal AbilityDef Grant { get; init; }
        internal int Operator(V9RuleGraphIndex index)
        {
            if (Face==null) return -1;
            int attached=index.GetGrantRule(Grant);
            if(attached>=0) return attached;
            if (AlternateOwner>0)
            {
                int exact=index.Alternate(Face);
                return exact>=0?exact:index.GetAltPlayRule(AlternateOwner,Face.Kind,Face.BaseCost,Face.CardId);
            }
            if (Face.Kind is CardKind.Crest or CardKind.Faith || Live?.Zone == ZoneRef.CrestArea)
            {
                int passive = Face.Kind == CardKind.Faith || Live?.IsFaith == true
                    ? index.GetFaithRule(Face.CardId, Face.ArtCardId)
                    : index.GetCrestRule(Face.CardId, Face.ArtCardId);
                if (passive >= 0) return passive;
            }
            if (Action==PlayerActionKind.EngageAmulet || Trigger==CoreEvent.OnEngage)
                return index.Engage(Face,Action==PlayerActionKind.EngageAmulet?Grant:null);
            if (Action==PlayerActionKind.FuseCards || Trigger==CoreEvent.OnFuse)
                return index.GetFuseRule(Face.CardId);
            return PlayRule(index,Face);
        }
    }

    internal static int PlayRule(V9RuleGraphIndex index, CardDef def)
    {
        if(def==null) return -1;
        int alt=index.Alternate(def);
        if(alt>=0) return alt;
        int r=index.GetPlayRule(def.CardId);
        return r<0 && def.ArtCardId>0 ? index.GetPlayRule(def.ArtCardId) : r;
    }

    // See FogOfWarSanitizer.BuildForViewer. Cemetery/banished counts are public;
    // the engine lists in those zones are NOT the public played/destroyed histories.
    // The kernel's standard belief sampler counts those lists when drawing a world.
    // Give it private scratch data, not an unrevealed burn (or covert copy counts).
    private static readonly CardDef Unseen = new() { IsToken=true, Kind=CardKind.Spell };
    internal static BattleState Sample(BattleState state, int actor, int seed, V9PublicHand slots=null,
        IReadOnlyList<(CardDef Card,double ExpectedCopies)> posterior=null)
    {
        var foe=state.Players[1-actor];
        if (slots!=null && foe.Hand.Count!=slots.Length) throw new InvalidDataException("Stale V9 public hand.");
        if (foe.Cemetery.Count+foe.Banished.Count>0 || foe.ReplacedDeckEpoch>0)
        {
            state=state.CloneFastExact(seed);
            foe=state.Players[1-actor];
            // Do not match an unknown formerly hidden card by its internal id.
            // Trusted facts about plays/deaths stay in their separate public snapshots.
            foreach (var e in foe.Cemetery.Concat(foe.Banished))
            {
                state.ClearGrantedAbilities(e);
                e.OriginalDef=null;
                e.Def=Unseen;
                e.ResetToPrintedValues();
                e.LastFieldDef=null;
                e.IsOriginFromDeck=false;
                e.IsRevealed=false;
            }
            if (foe.ReplacedDeckEpoch>0)
            {
                // The kernel conditions its sampled worlds on the true private
                // draw epoch. Rebuild that field from PUBLIC evidence first.
                // An unknown count is a prior, not another hidden observation.
                var rng=new Random(unchecked(seed^0x1312D751));
                var uncertain=new List<int>();
                int confirmed=0;
                for(int i=0;i<foe.Hand.Count;i++)
                {
                    int receipt=slots?.Epochs?[i]??-1;
                    foe.Hand[i].DrawnFromReplacedDeckEpoch=receipt>0 ? foe.ReplacedDeckEpoch : 0;
                    if(receipt>0) confirmed++;
                    else if(receipt<0 && !foe.Hand[i].IsRevealed) uncertain.Add(i);
                }
                int low=Math.Clamp((slots?.Low??0)-confirmed,0,uncertain.Count);
                int high=Math.Clamp((slots?.High??Math.Max(0,foe.ReplacedDeckBaseCardIds.Count-foe.Deck.Count))
                                    -confirmed,low,uncertain.Count);
                int take=rng.Next(low,high+1);
                for(int i=0;i<take;i++)
                {
                    int j=rng.Next(i,uncertain.Count);
                    (uncertain[i],uncertain[j])=(uncertain[j],uncertain[i]);
                    foe.Hand[uncertain[i]].DrawnFromReplacedDeckEpoch=foe.ReplacedDeckEpoch;
                }
            }
        }
        // A publicly returned/revealed card is not an unknown card. Use the
        // observer's history, never the live definition of a concealed slot.
        HiddenSlotBelief[] pins=null;
        if (slots != null)
        {

            pins = new HiddenSlotBelief[slots.Length];
            for (int i=0;i<slots.Length;i++)
            {
                var slot=slots[i]; var entity=foe.Hand[i];
                if (slot.SlotIndex!=i || slot.EntityId!=entity.EntityId || slot.EntrySerial!=entity.EntrySerial)
                    throw new InvalidDataException("Mismatched V9 public slot.");
                var face=slot.KnownCardId is int id && id>0 ? state.CardDefOf(id) : null;
                pins[i]=new HiddenSlotBelief(i,slot.SpellboostCountReceived,Array.Empty<(CardDef,double)>(),
                    face,slot.IsCurrentlyRevealed ? slot.FuseCountOnSlot : 0);
            }
        }
        var sample = state.CloneDeterminized(actor,seed,opponentDeckPosterior:posterior??Array.Empty<(CardDef,double)>(),
            opponentSlotBeliefs:pins);
        // Assigning a hypothetical card face resets printed card fields, but
        // the engine stores grants separately. A grant attached to an actual
        // private card is not evidence about the replacement in this world.
        var other=sample.Players[1-actor];
        foreach (var h in other.Hand) if (!h.IsRevealed) sample.ClearGrantedAbilities(h);
        foreach (var h in other.Deck) sample.ClearGrantedAbilities(h);
        foreach (var h in other.ExArea) if (!h.IsRevealed) sample.ClearGrantedAbilities(h);
        return sample;
    }

    internal static int EntityRule(V9RuleGraphIndex index, RuntimeEntity ent)
    {
        if (ent?.Def == null) return -1;
        var def = ent.Def;
        if (ent.Zone == ZoneRef.CrestArea || ent.IsFaith || def.Kind is CardKind.Crest or CardKind.Faith)
        {
            int cr = (ent.IsFaith || def.Kind == CardKind.Faith)
                ? index.GetFaithRule(def.CardId, def.ArtCardId)
                : index.GetCrestRule(def.CardId, def.ArtCardId);
            if (cr >= 0) return cr;
        }
        return PlayRule(index, def);
    }

    internal static void Live(
        BattleState state,
        RuntimeEntity e,
        Span<float> x,
        IReadOnlyList<(RuntimeEntity e, AbilityDef ab)> activeGrants = null,
        VmEval vmEval = null)
    {
        var sc=state.Schema;
        float Has(string name) => state.HasEffectiveKeyword(e,sc.Keyword(name))?1f:0f;
        x[48]=state.ReadEntityCounter(e,sc.Counter("x"))/10f;
        x[49]=state.ReadEntityCounter(e,sc.Counter("faith"))/10f;
        if (e.KeywordValues.TryGetValue(sc.Keyword("damage_cap"),out var cap)) x[50]=(cap+1)/10f;
        x[51]=Has("cannot_attack"); x[52]=Has("cannot_attack_next_turn");
        x[53]=Has("cannot_attack_leaders"); x[54]=Has("cannot_attack_followers");
        x[55]=Has("cannot_destroy"); x[56]=Has("immune_damage"); x[57]=Has("immune_combat_damage");
        x[58]=Has("free_evolve"); x[59]=Has("free_super_evolve");
        x[60]=e.Zone==ZoneRef.Leader?1f:0f;
        if (e.Zone==ZoneRef.Leader) x[95]=Has("redirect_damage_to_enemy_leader");
        x[71]=e.Cost/10f; // distinct from printed and current play cost

        // P0-4 & P1: Granted abilities (hoisted list), lost abilities, temp modifiers, damage-modifier auras (Board/Leader only!)
        int grantedCnt = 0;
        bool grantedLastWordsDmg = false;
        bool grantedTurnEndSelfDestroy = false;
        var grants = activeGrants ?? state.GrantedAbilities;
        for (int gi = 0; gi < grants.Count; gi++)
        {
            var (ge, gab) = grants[gi];
            if (!ReferenceEquals(ge, e) || gab == null || e.IsAbilityLost(gab)) continue;
            grantedCnt++;
            if (gab.Trigger?.Event == CoreEvent.OnDestroy && gab.Body != null && gab.Body.Any(n => n is DealDamageNode))
                grantedLastWordsDmg = true;
            if (gab.Trigger?.Event == CoreEvent.TurnEnd && gab.Body != null && gab.Body.Any(n => n is MoveZoneNode mv && mv.IsDestroy))
                grantedTurnEndSelfDestroy = true;
        }
        // Count and semantics can co-occur and cannot share one additive scalar.
        x[72] = Math.Clamp(grantedCnt / 4f, 0f, 2f);
        x[84] = grantedLastWordsDmg ? 1f : 0f;
        x[85] = grantedTurnEndSelfDestroy ? 1f : 0f;
        x[73] = (e.LastWordsRemoved || (e.LostAbilities != null && e.LostAbilities.Count > 0)) ? 1f : 0f;
        x[74] = e.TempModifiers != null && e.TempModifiers.Count > 0 ? Math.Clamp(e.TempModifiers.Count / 4f, 0f, 2f) : 0f;

        if (e.Zone is ZoneRef.Board or ZoneRef.Leader)
        {
            int takenDelta = 0, dealtDelta = 0, takenCap = -1, dealtCap = -1;
            vmEval ??= new VmEval(state);
            foreach (var (dm, scope) in state.QueryDamageModifiers(e))
            {
                int amt;
                try { amt = vmEval.EvalNum(dm.Amount, scope); } catch { continue; }
                if (dm.Kind == DamageAuraKind.TakenDelta) takenDelta += dm.IsReduction ? -amt : amt;
                else if (dm.Kind == DamageAuraKind.DealtDelta) dealtDelta += dm.IsReduction ? -amt : amt;
                else if (dm.Kind == DamageAuraKind.TakenCap) takenCap = takenCap < 0 ? Math.Max(0, amt) : Math.Min(takenCap, Math.Max(0, amt));
                else if (dm.Kind == DamageAuraKind.DealtCap) dealtCap = dealtCap < 0 ? Math.Max(0, amt) : Math.Min(dealtCap, Math.Max(0, amt));
            }
            x[75] = Math.Clamp(takenDelta / 5f, -2f, 2f);
            x[76] = takenCap >= 0 ? Math.Clamp((takenCap + 1f) / 10f, 0f, 2f) : 0f;
            x[77] = Math.Clamp(dealtDelta / 5f, -2f, 2f);
            x[86] = dealtCap >= 0 ? Math.Clamp((dealtCap + 1f) / 10f, 0f, 2f) : 0f;
        }
        x[78] = Math.Clamp(state.ReadEntityCounter(e, sc.Counter("crest")) / 10f, 0f, 2f);
    }

    internal static void Counters(BattleState s, int pid, Span<float> g)
    {
        int Count(string name) => s.ReadCounter(pid,s.Schema.Counter(name));
        g[0]=Count("evolve_count")/10f;
        g[1]=Count("evolutions_this_turn")/5f;
        g[2]=Count("faith")/10f;
        g[3]=Count("leader_damaged_this_turn")/10f;
        g[4]=Count("leader_healed_this_turn")/10f;
        g[5]=s.Players[pid].PlayedThisMatch.Count(c=>c?.Kind==CardKind.Spell)/20f;
    }

    internal enum Role { List, Play, Destroy, Mode, OppHandSlot, OppMeta, Cohort, Option, GraveSummary }
    internal readonly record struct Fact(Role Kind, int Rule, bool Own=true, int N=0,
        int Remaining=0, bool Known=false, bool Replaced=false,
        float F0=0f, float F1=0f, float F2=0f, float F3=0f, float F4=0f,
        float F5=0f, float F6=0f, float F7=0f)
    {
        internal void Write(Span<float> x)
        {
            x[7]=Own?1:-1;
            if (Kind==Role.List)
            {
                x[61]=1; x[62]=N/4f; x[63]=Remaining/4f;
                x[64]=Known?1:-1; x[70]=Replaced?1:0;
                if (F0 > 0f) x[126] = Math.Clamp(F0 / 4f, 0f, 2f);
                if (F1 > 0f) x[127] = Math.Clamp(F1 / 4f, 0f, 2f);
            }
            else if (Kind==Role.GraveSummary)
            {
                x[125] = 1f;
                int kindIdx = (int)F3;
                if (kindIdx is >= 0 and < 4) x[8 + kindIdx] = 1f;
                x[13] = F0;
                x[14] = F0;
                x[16] = F1;
                x[18] = F2;
                x[126] = Math.Clamp(F4 / 4f, 0f, 2f);
                x[127] = Math.Clamp(F5 / 4f, 0f, 2f);
            }
            else if (Kind==Role.Mode) { x[68]=1; x[69]=(N+1)/8f; }
            else if (Kind==Role.OppHandSlot)
            {
                // Strictly public enemy hand slot (never reads hidden card face!)
                x[4] = 1f; // opp hand zone
                x[79] = 1f; // is_opp_hand_slot
                // No hidden slot positions: these tokens form an unordered bag.
                x[80] = F0; // TurnsHeld / 8f
                x[81] = F1; // KeptInMulligan (0/1)
                x[82] = F2; // Origin / 6f (1=Kept,2=MullDraw,3=NatDraw,4=Generated,5=Bounced,6=Tutored)
                x[40] = F3; // SpellboostCountReceived / 15f
                // x[37] is a live, visible card counter only. A private host
                // cannot be identified by the public OnFuse amount.
                if (Rule >= 0)
                {
                    x[13] = F5; // BaseCost / 10f (only when publicly known via bounce/spawn!)
                    x[14] = F5;
                    x[16] = F6; // BaseAttack / 10f
                    x[18] = F7; // BaseLife / 10f
                }
            }
            else if(Kind==Role.Cohort)
            {
                x[118]=1; x[82]=N/6f; x[80]=F0; x[81]=F1;
                x[119]=F2; x[120]=F3; // elapsed turns & public spells, NOT actual private boost
            }
            else if(Kind==Role.Option)
            {
                x[121]=1; x[13]=F0; x[16]=F1; x[18]=F2; x[122]=F3; x[123]=Rule<0?1:0;
            }
            else if (Kind==Role.OppMeta)
            {
                // Roster estimate conditioned on visible faces, not membership in a hidden list.
                x[83]=1;
                if(Replaced){x[70]=1;x[62]=N/4f;x[64]=Known?1:-1;}
                x[80] = F0; // expected_remaining_copies / 4f
                x[81] = F1; // prob_at_least_one_copy_in_deck
                x[82] = F2; // roster_posterior_entropy_norm
            }
            else { x[Kind==Role.Play ? 65 : 66]=1; x[67]=(N+1)/32f; }
        }
    }

    // Optional V10 fast path, cache only a pure numeric function of two
    // public counts. No game/seat/roster state or guessed value is stored.
    private const int BinomialCacheLimit=64;
    private static readonly double[,] BinomialTable =
        Environment.GetEnvironmentVariable("RESHADOW_V10_BINOM_CACHE") == "1" ? BuildBinomialTable() : null;

    private static double[,] BuildBinomialTable()
    {
        var table=new double[BinomialCacheLimit+1,BinomialCacheLimit+1];
        for(int n=0;n<=BinomialCacheLimit;n++)
            for(int k=0;k<=n;k++) table[n,k]=RawLogBinom(n,k);
        return table;
    }

    private static double LogBinom(int n,int k) =>
        BinomialTable!=null && (uint)n<=BinomialCacheLimit && (uint)k<=(uint)n
            ? BinomialTable[n,k] : RawLogBinom(n,k);

    internal static int CheckLogBinomCache()
    {
        if(BinomialTable==null) throw new InvalidOperationException("Enable the V10 binomial cache to verify it.");
        int count=0;
        for(int n=-1;n<=BinomialCacheLimit+1;n++)
            for(int k=-1;k<=BinomialCacheLimit+1;k++)
            {
                if(BitConverter.DoubleToInt64Bits(LogBinom(n,k))!=BitConverter.DoubleToInt64Bits(RawLogBinom(n,k)))
                    throw new InvalidDataException($"V10 binomial cache mismatched {n}/{k}");
                count++;
            }
        return count;
    }

    private static double RawLogBinom(int n, int k)
    {
        if (k < 0 || k > n) return double.NegativeInfinity;
        if (k == 0 || k == n) return 0.0;
        if (k > n - k) k = n - k;
        double acc = 0.0;
        for (int i = 1; i <= k; i++)
            acc += Math.Log(n - k + i) - Math.Log(i);
        return acc;
    }

    /// <summary>
    /// Public roster estimate, NOT omniscient deck membership. Only exposed faces
    /// count. A generated copy and a printed copy are indistinguishable unless the
    /// public history says otherwise. Never consult private ancestry or hidden zones.
    /// </summary>
    internal static void AppendOppMetaPosterior(
        List<Fact> rows,
        BattleState state,
        int actor,
        IReadOnlyList<(ConstructedDeck Deck, double PriorWeight)> metaRoster,
        PublicSlotView[] oppHandSlots,
        V9RuleGraphIndex index, V9HandEvidence receipts)
    {
        var foe=state.Players[1-actor];
        // Uniform unknown subset of the publicly named list. No access to the
        // original instance list, hidden draws' identities, or actual order.
        static double Has(int n,int copies,int drawn) => n<=0 || drawn<=0 ? 0 :
            drawn>n-copies ? 1 : 1-Math.Exp(LogBinom(n-copies,drawn)-LogBinom(n,drawn));
        if(foe.ReplacedDeckEpoch>0)
        {
            if(state.DeckDefs?.TryGet(foe.ReplacedDeckName)==null) return;
            var named=state.DeckDefs.Expand(foe.ReplacedDeckName).ToArray();
            int left=foe.Deck.Count;
            bool reliable=!receipts.Inserted && left<=named.Length;
            foreach(var group in named.GroupBy(id=>id).OrderBy(g=>g.Key))
            {
                int n=group.Count();
                rows.Add(new(Role.OppMeta,index.GetPlayRule(group.Key),false,N:n,Replaced:true,Known:reliable,
                    F0:reliable ? n*left/(4f*named.Length) : 0f,
                    F1:reliable ? (float)Has(named.Length,n,left) : 0f));
            }
            return;
        }
        var fall=InferOpponent(state,actor,metaRoster,oppHandSlots,receipts);
        if(fall==null)return;
        var (matched, reveals)=fall.Value;
        int exposedCount=reveals.Values.Sum();
        double entropy=0;
        var expRem=new Dictionary<int,double>();
        var probHas=new Dictionary<int,double>();
        foreach(var profile in matched)
        {
            double p=profile.Weight;
            if(p>1e-12)entropy-=p*Math.Log(p);
            if(p<=1e-7)continue;
            int unlocated=profile.Cards.Values.Sum()-exposedCount;
            int inDeck=Math.Min(foe.Deck.Count,unlocated);
            if(unlocated<=0||inDeck<=0)continue;
            foreach(var (cid,copies) in profile.Cards)
            {
                int rem=copies-reveals.GetValueOrDefault(cid);
                if(rem<=0)continue;
                expRem[cid]=expRem.GetValueOrDefault(cid)+p*rem*inDeck/unlocated;
                probHas[cid]=probHas.GetValueOrDefault(cid)+p*Has(unlocated,rem,inDeck);
            }
        }
        float normEnt=matched.Length>1?(float)Math.Clamp(entropy/Math.Log(matched.Length),0.0,1.0):0f;
        foreach(int cid in expRem.Keys.Order())
        {
            double er=expRem[cid];
            int rIdx=index.GetPlayRule(cid);
            if(er<.02||rIdx<0)continue;
            rows.Add(new Fact(Role.OppMeta,rIdx,Own:false,
                F0:(float)Math.Clamp(er/4.0,0.0,2.0),F1:(float)Math.Clamp(probHas[cid],0.0,1.0),F2:normEnt));
        }
    }

    internal sealed record DeckHypothesis(Dictionary<int,int> Cards,double Weight);
    internal static (DeckHypothesis[] Profiles,Dictionary<int,int> Reveals)? InferOpponent(
        BattleState state,int actor,IReadOnlyList<(ConstructedDeck Deck,double PriorWeight)> metaRoster,
        PublicSlotView[] oppHandSlots,V9HandEvidence receipts)
    {
        var foe=state.Players[1-actor];
        if(metaRoster==null||metaRoster.Count==0)return null;
        string clan = foe.Leader?.Def?.Clan.IsValid == true ? foe.Leader.Def.Clan.Name : null;
        if(string.IsNullOrEmpty(clan))return null;

        // Condition on public play counts, allowing a bounce followed by a
        // replay. Generated copies are not provably printed: this is a prior,
        // not an exact deck ledger or a private identity join.
        var reveals = new Dictionary<int, int>();
        void VisibleCopy(CardDef face)
        {
            if (face == null || face.CardId <= 0 || face.IsToken) return;
            reveals[face.CardId] = reveals.GetValueOrDefault(face.CardId) + 1;
        }
        foreach (var e in foe.Board) VisibleCopy(e.Def);
        foreach (var e in foe.ExArea) if (e.IsRevealed) VisibleCopy(e.Def);
        for (int i = 0; i < foe.Hand.Count; i++)
        {
            var e = foe.Hand[i];
            if (e.IsRevealed) VisibleCopy(e.Def);
            else if (oppHandSlots != null && i < oppHandSlots.Length &&
                     oppHandSlots[i].KnownCardId is int publicFace && publicFace > 0)
                VisibleCopy(state.CardDefOf(publicFace));
        }
        foreach(var group in foe.PlayedThisMatch.Where(f=>f!=null && f.CardId>0 && !f.IsToken)
                    .GroupBy(f=>f.CardId))
        {
            int n=group.Count();
            reveals[group.Key]=Math.Max(reveals.GetValueOrDefault(group.Key),n-Math.Min(n-1,receipts.ReplayCredit(group.Key)));
        }

        var clanDecks = new List<(Dictionary<int, int> Cards, int TotalDeck, double PriorWeight)>();
        var clanKnownCards = new HashSet<int>();
        foreach (var (deck, priorWeight) in metaRoster)
        {
            if (deck == null || priorWeight <= 0 || !string.Equals(deck.LeaderClan, clan, StringComparison.Ordinal))
                continue;
            var counts = new Dictionary<int, int>();
            int totalDeck = 0;
            foreach (var (cid, cnt) in deck.Cards)
            {
                if (cnt <= 0) continue;
                counts[cid] = counts.GetValueOrDefault(cid) + cnt;
                clanKnownCards.Add(cid);
                totalDeck += cnt;
            }
            clanDecks.Add((counts, totalDeck, priorWeight));
        }
        if (clanDecks.Count == 0) return null;

        List<(Dictionary<int, int> Cards, double LogW)> MatchDecks(Dictionary<int, int> rev)
        {
            int totRev = rev.Values.Sum();
            var res = new List<(Dictionary<int, int> Cards, double LogW)>();
            foreach (var (counts, totalDeck, priorWeight) in clanDecks)
            {
                if (totRev > totalDeck) continue;
                bool ok = true;
                double hyperLogLik = -LogBinom(totalDeck, totRev);
                foreach (var (cid, exposed) in rev)
                {
                    int copies = counts.GetValueOrDefault(cid);
                    if (copies < exposed) { ok = false; break; }
                    hyperLogLik += LogBinom(copies, exposed);
                }
                if (ok) res.Add((counts, Math.Log(priorWeight) + hyperLogLik));
            }
            return res;
        }

        var matched = MatchDecks(reveals);
        if (matched.Count == 0 && reveals.Count > 0)
        {
            var filtered = reveals.Where(kv => clanKnownCards.Contains(kv.Key)).ToDictionary(kv => kv.Key, kv => kv.Value);
            matched = MatchDecks(filtered);
            if (matched.Count > 0) reveals = filtered;
        }
        if(matched.Count==0)
        {
            // Publicly generated copies can contradict every printed list.
            // Retain only feasible per-face evidence; otherwise abstain.
            var feasible=reveals.Where(kv=>clanKnownCards.Contains(kv.Key))
                .ToDictionary(kv=>kv.Key,kv=>Math.Min(kv.Value,clanDecks.Max(d=>d.Cards.GetValueOrDefault(kv.Key))));
            reveals=feasible; matched=MatchDecks(reveals);
            if(matched.Count==0) return null;
        }
        double maxLog = matched.Max(m => m.LogW);
        var probs = new double[matched.Count];
        double sumW = 0.0;
        for (int i = 0; i < matched.Count; i++)
        {
            probs[i] = Math.Exp(matched[i].LogW - maxLog);
            sumW += probs[i];
        }
        if(sumW<=0.0||!double.IsFinite(sumW))return null;
        return (matched.Select((m,i)=>new DeckHypothesis(m.Cards,probs[i]/sumW)).ToArray(),reveals);
    }

    internal static List<Fact> Context(BattleState state,int actor,V9SeatTracker tracker,
        V9RuleGraph graph, V9RuleGraphIndex index,PendingChoice prompt, int physicallyVisible,
        PublicSlotView[] oppHandSlots,
        IReadOnlyList<(ConstructedDeck Deck, double PriorWeight)> metaRoster,
        out Dictionary<int,int> modeRows,
        bool compactOwnGraveyard = false)
    {
        var rows=new List<Fact>();
        bool replaced=state.Players[actor].ReplacedDeckEpoch>0;
        Dictionary<int, int> ownCemCounts = null;
        Dictionary<int, int> ownBanCounts = null;
        HashSet<int> deckLedgerCards = null;
        if (compactOwnGraveyard)
        {
            var me = state.Players[actor];
            ownCemCounts = new Dictionary<int, int>();
            ownBanCounts = new Dictionary<int, int>();
            deckLedgerCards = new HashSet<int>();
            foreach (var c in me.Cemetery)
            {
                int cid = c?.Def?.CardId ?? 0;
                if (cid > 0) ownCemCounts[cid] = ownCemCounts.GetValueOrDefault(cid) + 1;
            }
            foreach (var c in me.Banished)
            {
                int cid = c?.Def?.CardId ?? 0;
                if (cid > 0) ownBanCounts[cid] = ownBanCounts.GetValueOrDefault(cid) + 1;
            }
        }
        foreach (var (card,start,remaining,known) in tracker.DeckView(state))
        {
            if (compactOwnGraveyard)
            {
                deckLedgerCards.Add(card);
                rows.Add(new(Role.List,index.GetPlayRule(card),true,start,remaining,known,replaced,
                    F0: ownCemCounts.GetValueOrDefault(card),
                    F1: ownBanCounts.GetValueOrDefault(card)));
            }
            else
            {
                rows.Add(new(Role.List,index.GetPlayRule(card),true,start,remaining,known,replaced));
            }
        }
        if (compactOwnGraveyard)
        {
            foreach (int cid in ownCemCounts.Keys.Union(ownBanCounts.Keys).Where(c => c > 0 && !deckLedgerCards.Contains(c)).Order())
            {
                int cemCnt = ownCemCounts.GetValueOrDefault(cid);
                int banCnt = ownBanCounts.GetValueOrDefault(cid);
                if (cemCnt <= 0 && banCnt <= 0) continue;
                CardDef def = state.CardDefOf(cid);
                if (def == null && graph != null && graph.CompiledCards.TryGetValue(cid, out var gdef))
                    def = gdef;
                int rule = def != null ? PlayRule(index, def) : index.GetPlayRule(cid);
                int kindIdx = def != null ? Math.Clamp((int)def.Kind, 0, 3) : 0;
                rows.Add(new Fact(Role.GraveSummary, rule, Own: true,
                    F0: Math.Clamp((def?.BaseCost ?? 0) / 10f, 0f, 2f),
                    F1: Math.Clamp((def?.BaseAttack ?? 0) / 10f, 0f, 2f),
                    F2: Math.Clamp((def?.BaseLife ?? 0) / 10f, 0f, 2f),
                    F3: kindIdx,
                    F4: cemCnt,
                    F5: banCnt));
            }
        }
        int startSide = compactOwnGraveyard ? 1 : 0;
        for (int i=startSide;i<2;i++)
        {
            var p=state.Players[actor^i];
            int n=0;
            foreach(var d in p.PlayedThisMatch)
                if(d!=null) rows.Add(new(Role.Play,PlayRule(index,d),i==0,n++));
            n=0;
            foreach(var d in p.DestroyedThisMatch)
                if(d!=null) rows.Add(new(Role.Destroy,PlayRule(index,d.Def),i==0,n++));
        }
        // P0-2: Public opponent hand slot tokens (for every unrevealed enemy hand card — revealed cards already in visibleList!)
        if (oppHandSlots != null)
        {
            foreach (var sl in oppHandSlots.Where(s=>!s.IsCurrentlyRevealed)
                .OrderBy(s=>s.KnownCardId).ThenBy(s=>s.Origin).ThenBy(s=>s.TurnsHeld)
                .ThenBy(s=>s.KeptInMulligan).ThenBy(s=>s.SpellboostCountReceived))
            {
                int knownRule = -1;
                float bCost = 0f, bAtk = 0f, bLife = 0f;
                if (sl.KnownCardId is { } kcid && kcid > 0)
                {
                    knownRule = index.GetPlayRule(kcid);
                    if (graph != null && graph.CompiledCards.TryGetValue(kcid, out var kdef))
                    {
                        bCost = Math.Clamp(kdef.BaseCost / 10f, 0f, 2f);
                        bAtk = Math.Clamp(kdef.BaseAttack / 10f, 0f, 2f);
                        bLife = Math.Clamp(kdef.BaseLife / 10f, 0f, 2f);
                    }
                }
                rows.Add(new Fact(Role.OppHandSlot, knownRule, Own: false,
                    F0: Math.Clamp(sl.TurnsHeld / 8f, 0f, 2f),
                    F1: sl.KeptInMulligan ? 1f : 0f,
                    F2: ((int)sl.Origin) / 6f,
                    F3: Math.Clamp(sl.SpellboostCountReceived / 15f, 0f, 2f),
                    F4: 0f,
                    F5: bCost, F6: bAtk, F7: bLife));
            }
        }
        // P0-3: Public environment meta-prior Bayesian posterior over opponent remaining deck!
        if(metaRoster is not { Count: 0 })
            AppendOppMetaPosterior(rows,state,actor,metaRoster,oppHandSlots,index,tracker.Receipts);
        if(oppHandSlots!=null) tracker.Receipts.Append(rows,state.PlayerTurnNumber(1-actor));

        modeRows=null;
        if (prompt?.Kind==ChoiceKind.SelectMode)
        {
            modeRows=new();
            foreach(int m in prompt.Candidates.Distinct().Order())
            {
                modeRows.Add(m,physicallyVisible+rows.Count);
                rows.Add(new(Role.Mode,-1,N:m));
            }
        }
        else if(prompt?.Kind is ChoiceKind.DiscoverCard or ChoiceKind.PlayVariant)
        {
            modeRows=new();
            foreach(int id in prompt.Candidates.Distinct())
            {
                var def=state.CardDefOf(id);
                modeRows[id]=physicallyVisible+rows.Count;
                rows.Add(new(Role.Option,index.GetPlayRule(id),F0:(def?.BaseCost??0)/10f,
                    F1:(def?.BaseAttack??0)/10f,F2:(def?.BaseLife??0)/10f,F3:def==null?0:((int)def.Kind+1)/10f));
            }
        }
        return rows;
    }
}
