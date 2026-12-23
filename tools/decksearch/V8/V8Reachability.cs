using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
using static ShadowverseFan.DeckSearch.V8.V8EffectChannel;

namespace ShadowverseFan.DeckSearch.V8;

// Public, receding-horizon reachability. A search result is just a candidate;
// only the independent engine game determines a training comparison.
internal sealed class V8Reachability
{
    internal sealed record Profile(bool Threat, bool Scaling, bool Return, bool Refill,
        bool Replace, bool Alter, bool Destroy, bool Spawn, bool Ramp, bool Buff, int Gate,
        bool Heal=false, bool Repeated=false, bool Copy=false, bool Guard=false, bool Fusable=false,
        bool Storm=false,bool Reset=false,bool Token=false,bool Discount=false);

    internal static Dictionary<int,Profile> Profiles(IEnumerable<CardDef> cards, V8RuleIndex index)
    {
        var result=new Dictionary<int,Profile>();
        foreach (var def in cards)
        {
            if (!index.ByCardId.TryGetValue(def.CardId,out var ops)) continue;
            var op=ops.FirstOrDefault(x=>x.ActionKind==PlayerActionKind.PlayCard);
            if (op==null) continue;
            bool Emits(V8EffectChannel k) => op.WriteChannels.Contains(k);
            bool returns=false, alter=false,scale=false,copy=false,repeat=false,reset=false;
            int gate=0;
            void Condition(BoolExpr cond)
            {
                if (cond is CompareExpr {Left:{Op:NumOp.Counter} left,Right:{Op:NumOp.Const} right}
                    && left.Counter.Name=="combo") gate=Math.Max(gate,right.Value);
            }
            void Inspect(IEnumerable<EffectNode> nodes)
            {
                foreach (var node in nodes)
                {
                    Condition(node.If);
                    switch (node)
                    {
                        case SpawnCardNode s when s.SourceKind==CardSourceKind.CopyOfTarget || s.IsExactCopy:
                            copy=true;break;
                        case MoveZoneNode m when m.ToZone==ZoneRef.Deck && m.Target?.Zone==ZoneRef.Hand:
                            reset=true;break;
                        case MoveZoneNode m when m.ToZone==ZoneRef.Hand && m.Target?.Zone!=ZoneRef.Deck:
                            returns=true;break;
                        case ModifyStatsNode m:
                            scale |= m.Attack?.Op==NumOp.Counter;
                            alter |= m.Target?.Owner==ZoneScope.Opponent && m.Target.Zone==ZoneRef.Leader && m.Life!=null;
                            break;
                        case DealDamageNode d:scale |= d.Amount?.Op==NumOp.Counter;break;
                        case ConditionalNode c:Condition(c.Condition);Inspect(c.Then);Inspect(c.Else);break;
                        case LoopNode l: Inspect(l.Body);break;
                        case BranchModeNode b:foreach(var opt in b.Options) Inspect(opt);break;
                        case GrantAbilityNode a when a.Granted!=null:Inspect(a.Granted.Body);break;
                    }
                }
            }
            foreach (var ab in def.Abilities)
            {
                repeat |= ab.Trigger?.Event is CoreEvent.TurnStart or CoreEvent.TurnEnd;
                Condition(ab.Condition);
                foreach (var cost in ab.Costs)
                    if (cost.Kind==CostKind.TurnPlayCount && cost.Amount?.Op==NumOp.Const)
                        gate=Math.Max(gate,cost.Amount.Value);
                Inspect(ab.Body);
            }
            bool threat=Emits(EnemyLeaderDamage)||Emits(DirectWinMatch)||alter;
            result[def.CardId]=new(threat,scale,returns||Emits(ReturnToHand),Emits(DrawCards),
                Emits(DeckReplace),alter,Emits(BoardDamageOrDestroy),Emits(SpawnTokenOrCopy),
                Emits(PpRampOrRecover),Emits(StatBuff),gate,Emits(OwnLeaderHeal),repeat,copy,
                Emits(DamageShieldOrWard),def.HasFuse,def.InnateKeywords.Any(k=>k.Name=="storm"),
                reset,def.IsToken,Emits(CostReduction));
        }
        return result;
    }

    private static readonly Profile Empty=new(false,false,false,false,false,false,false,false,false,false,0);
    private readonly Dictionary<int,Profile> _profiles;
    private readonly int _seat,_start,_budget,_floor;
    private readonly Queue<(int choice,string key)> _plan=new();
    private int _turn=-1,_searched,_effect,_calls,_failures,_lines,_forks,_rejected;
    private readonly HashSet<(int,int,int)> _seen=new();
    private bool _kill;
    internal int Pick {get;private set;}=-1;
    internal int Pressure => Pick<0 ? 0 : _effect;
    internal int Win => Pick>=0 && _kill ? 1 : 0;
    // Optional trace on a separate prospect only. Never scored.
    internal HashSet<int> Consumed {get;init;}
    internal object Info => new {seat=_seat,attempts=_calls,lines=_lines,diverged=_failures,alternativePrefixes=_forks,rejectedPrefixes=_rejected};
    internal V8Reachability(Dictionary<int,Profile> profiles,byte[] config,int id)
    {
        _profiles=profiles;
        _seat=config[4*id];_start=config[4*id+1];_budget=config[4*id+2];_floor=config[4*id+3];
    }
    private Profile Op(RuntimeEntity card) => _profiles.GetValueOrDefault(card?.Def?.CardId??-1,Empty);
    internal const int Width=24;
    internal int[] Products {get;private set;}
    internal int[] ProductTokens {get;private set;}

    // Optional public rule features. For a fusion the legal index is represented
    // by the *resulting* public card. Never consult the live shuffled future.
    internal void Describe(V8Wave.Lane l, Span<float> output,int entities)
    {
        output.Clear();
        Products=null;ProductTokens=null;
        if (l.Actor!=_seat) return;
        Dictionary<int,int> local=null;
        HashSet<int> outcomes=null;
        for(int i=0;i<l.View.VisibleEntities.Count;i++)
        {
            var e=l.View.VisibleEntities[i];
            Encode(output.Slice(i*Width,Width),e.CardId,e.Cost,e.Attack,e.Life,false);
        }
        MatchRunner sample=null;
        for(int i=0;i<l.Actions.Count;i++)
        {
            int id=l.Actions[i].SubjectCardId;
            var a=l.Legal?[i];
            var c=a?.Subject;
            bool transformed=false;
            if(a?.Kind==PlayerActionKind.FuseCards)
            {
                sample ??= V8PairedEvaluator.SampleUnseenFutureWorld(l.Runner,_seat,
                    V8Seeds.Mix(8112,_seat,l.Runner.TurnNumber)).WorldRunner;
                var fork=MatchRunner.AttachPlaying(sample.State.CloneFastExact(39161),sample);
                var hand=fork.State.Players[_seat].Hand;
                var copy=hand.Single(z=>z.EntityId==a.Subject.EntityId);
                var materials=a.Materials.Select(m=>hand.Single(z=>z.EntityId==m.EntityId)).ToArray();
                if(fork.Execute(new PlayerAction{Kind=a.Kind,Subject=copy,Materials=materials}) &&
                    fork.PendingChoice==null && hand.Contains(copy))
                {
                    c=copy;
                    transformed=id!=copy.Def.CardId;
                    id=copy.Def.CardId;
                    if (transformed)
                    {
                        (outcomes??=new()).Add(id);
                        if(l.Tokenize)
                        {
                            ProductTokens??=new int[l.Actions.Count];
                            local??=new Dictionary<int,int>();
                            if(!local.ContainsKey(id))local[id]=local.Count+1;
                            ProductTokens[i]=local[id];
                        }
                    }
                }
            }
            Encode(output.Slice((entities+i)*Width,Width),id,c?.Def?.BaseCost??0,
                c?.Attack??0,c?.Life??0,transformed);
        }
        if (outcomes!=null)Products=outcomes.Order().ToArray();
        if(l.SameOrigin && ProductTokens!=null)
        {
            // A choice between different predecessors is not evidence
            // of a choice about the future of the same visible object.
            // Measure available alternatives per current entity and keep
            // the widest menu. Ties follow public legal order, not value.
            var eligible=Enumerable.Range(0,ProductTokens.Length).Where(k=>ProductTokens[k]>0)
                .GroupBy(k=>l.Legal[k].Subject.EntityId)
                .OrderByDescending(group=>group.Select(k=>ProductTokens[k]).Distinct().Count())
                .ThenBy(group=>group.Min()).First().ToArray();
            var names=new Dictionary<int,int>();
            var next=new int[ProductTokens.Length];
            foreach(int k in eligible)
            {
                int token=ProductTokens[k];
                if(!names.ContainsKey(token))names[token]=names.Count+1;
                next[k]=names[token];
            }
            ProductTokens=names.Count>1?next:null;
        }
    }

    private void Encode(Span<float> f,int id,int cost,int attack,int life,bool changed)
    {
        if (!_profiles.TryGetValue(id,out var p))return;
        f[0]=p.Threat?1:0; f[1]=p.Scaling?1:0; f[2]=p.Return?1:0; f[3]=p.Refill?1:0;
        f[4]=p.Replace?1:0; f[5]=p.Alter?1:0; f[6]=p.Destroy?1:0; f[7]=p.Spawn?1:0;
        f[8]=p.Ramp?1:0; f[9]=p.Buff?1:0; f[10]=p.Gate/10f; f[11]=p.Heal?1:0;
        f[12]=p.Repeated?1:0; f[13]=p.Copy?1:0; f[14]=p.Guard?1:0; f[15]=p.Fusable?1:0;
        f[16]=cost/10f; f[17]=attack/10f; f[18]=life/10f; f[19]=changed?1:0;
        f[20]=p.Storm?1:0; f[21]=p.Reset?1:0; f[22]=p.Token?1:0; f[23]=p.Discount?1:0;
    }
    private static string Key(PlayerAction a) => V8PlanExecutor.FormatActionKey(a);
    private static string Key(PendingChoice p,int[] ids) => p.Kind+"@"+string.Join(",",ids);

    internal void Propose(V8Wave.Lane l)
    {
        Pick=-1;
        if (_budget==0 || l.Actor!=_seat || l.Runner.Phase!=MatchPhase.Playing ||
            l.Runner.ActivePlayer!=_seat) return;
        int turn=l.Runner.TurnNumber;
        if (turn<_start) return;
        if (_turn!=turn)
        {
            _turn=turn; _searched=0; _plan.Clear(); _seen.Clear();
        }
        if (_plan.Count>0)
        {
            var next=_plan.Peek();
            if (next.choice<l.Actions.Count &&
                next.key==(l.P==null ? Key(l.Legal[next.choice]) : Key(l.P,l.Prompt.Choices[next.choice])))
            {
                Pick=_plan.Dequeue().choice;
                return;
            }
            _plan.Clear();
            _failures++;
        }
        if (l.P!=null || _searched>=3) return;
        var me=l.Runner.State.Players[_seat];
        // An actual new hand (e.g. after drawing) can reopen a search. No
        // repeated calls for the same idle window after a failed attempt.
        // Discounts or a transformation can open a previously unavailable
        // continuation even if the object identities remain unchanged.
        (int,int,int) Hint(RuntimeEntity c) => (c.EntityId,c.Def.CardId,l.Runner.State.EffectiveCost(c));
        if (_searched!=0 && me.Hand.All(c=>_seen.Contains(Hint(c)))) return;
        int visibleAttack=0;
        bool reach=false,engine=false;
        foreach(var a in l.Legal)
        {
            if (a.Kind==PlayerActionKind.Attack && a.Target.Zone==ZoneRef.Leader)
                visibleAttack+=Math.Max(0,a.Subject.Attack);
            if (a.Kind==PlayerActionKind.PlayCard)
            {
                var p=Op(a.Subject);
                reach|=p.Threat;
                engine|=p.Replace || (p.Ramp && p.Refill);
            }
        }
        if (!reach && !engine && (visibleAttack==0 || visibleAttack+5<l.View.EnemyLeaderLife)) return;
        _searched++;_calls++;
        foreach(var c in me.Hand)_seen.Add(Hint(c));
        var path=Search(l.Runner,l.View.EnemyLeaderLife);
        if (path==null || (!_kill && _effect<_floor)) return;
        foreach(var entry in path)_plan.Enqueue(entry);
        if (_plan.Count!=0)
        {
            var first=_plan.Dequeue();
            if (first.choice<l.Actions.Count && Key(l.Legal[first.choice])==first.key)Pick=first.choice;
            else {_failures++;_plan.Clear();}
        }
    }

    // All proposals branch off a public prior, never the live hidden world.
    // A fresh full rollout keeps the engine's own random stream across prompts.
    private List<(int,string)> Search(MatchRunner root,int life)
    {
        _kill=false;_effect=0;
        int salt=V8Seeds.Mix(240198,_seat,_turn,_searched);
        var (world,_,_)=V8PairedEvaluator.SampleUnseenFutureWorld(root,_seat,salt);
        var deck=world.State.Players[_seat].Deck;
        // Canonicalize the unseen own multiset before the independent permutation.
        var ordered=deck.OrderBy(c=>c.Def.CardId).ThenBy(c=>c.EntityId).ToArray();
        var shuffle=new Random(V8Seeds.Mix(salt,921));
        shuffle.Shuffle(ordered);
        for(int i=0;i<ordered.Length;i++)deck[i]=ordered[i];
        List<(int,string)> best=null;
        var random=new Random(salt);
        var path=new List<(int,string)>();
        int bestLength=int.MaxValue;
        // Alternative prefixes are selected *inside* this independent
        // public world only. Replaying the prefix from the idle root
        // preserves pending-choice callbacks and the simulated RNG.
        var candidates=new PriorityQueue<(int choice,string key)[],double>();
        var covered=new HashSet<ulong>();
        static ulong Advance(ulong prev,int action) =>
            unchecked((prev ^ (uint)(action+1))*1099511628211UL);
        void Branch(int index,string key,ulong prev,double gap,double preference)
        {
            if(index<0 || candidates.Count>=_budget*8)return;
            var signature=Advance(prev,index);
            if(!covered.Add(signature))return;
            var prefix=new (int choice,string key)[path.Count+1];
            path.CopyTo(prefix);
            prefix[^1]=(index,key);
            candidates.Enqueue(prefix,Math.Max(0.0,gap)*.15+preference+.035*path.Count+random.NextDouble()*.65);
        }
        for(int arm=0;arm<_budget;arm++)
        {
            _lines++;
            Consumed?.Clear();
            var r=MatchRunner.AttachPlaying(world.State.CloneFastExact(V8Seeds.Mix(salt,81)),world);
            path.Clear();
            var prev=14695981039346656037UL;
            // Keep independent continuations alongside targeted deviations.
            // A priority queue is not a proof of exhaustive coverage.
            (int choice,string key)[] forced=null;
            if(arm>0 && arm%3!=1 && candidates.TryDequeue(out forced,out _))_forks++;
            var me=r.State.Players[_seat];
            var foe=r.State.Players[1-_seat];
            int peak=0,peakLength=0;
            // Sample target ordering / scarcity tradeoffs; keep each proposal
            // consistent through the turn instead of drawing a new style per act.
            double noise=arm==0?0:1+8*random.NextDouble();
            double preserve=arm%4==0?1:random.NextDouble();
            bool develop=arm%3==2;
            bool recycle=arm%2==0;
            for(int step=0;step<32;step++)
            {
                if(r.Phase!=MatchPhase.Playing || r.ActivePlayer!=_seat || r.TurnNumber!=_turn)break;
                if (r.PendingChoice is {} p)
                {
                    if (p.PlayerId!=_seat) break;
                    var menu=V8PromptMenu.Create(p,r.State);
                    int which=0,alternate=-1;
                    double value=double.NegativeInfinity,other=double.NegativeInfinity;
                    for(int j=0;j<menu.Choices.Count;j++)
                    {
                        double score=random.NextDouble()*noise;
                        foreach(int t in menu.Choices[j])
                        {
                            var enemy=foe.Board.FirstOrDefault(c=>c.EntityId==t);
                            var own=me.Board.FirstOrDefault(c=>c.EntityId==t);
                            if(enemy!=null)score+=Ward(r.State,enemy)?20:enemy.Attack;
                            if(own!=null)score+=Op(own).Threat?(recycle?24:5):-own.Attack;
                        }
                        if(score>value)
                        {
                            if(!double.IsNegativeInfinity(value)){alternate=which;other=value;}
                            value=score;which=j;
                        }
                        else if(score>other){alternate=j;other=score;}
                    }
                    if(forced!=null && step<forced.Length)
                    {
                        which=forced[step].choice;
                        if((uint)which>=menu.Choices.Count || Key(p,menu.Choices[which])!=forced[step].key)
                        {_rejected++;break;}
                    }
                    else if(alternate>=0 && arm+1<_budget)
                        Branch(alternate,Key(p,menu.Choices[alternate]),prev,value-other,-.3);
                    var ids=menu.Choices[which];
                    prev=Advance(prev,which);covered.Add(prev);
                    path.Add((which,Key(p,ids)));
                    if(!V8PromptMenu.Submit(r,p,ids))break;
                }
                else
                {
                    var actions=Arena.LegalActions(r);
                    int pick;
                    if(forced!=null && step<forced.Length)
                    {
                        pick=forced[step].choice;
                        if((uint)pick>=actions.Count || Key(actions[pick])!=forced[step].key)
                        {_rejected++;break;}
                    }
                    else
                    {
                        pick=Choose(r,actions,noise,preserve,develop,recycle,random,out int alt,out double gap);
                        if(pick<0)break;
                        if(alt>=0 && arm+1<_budget)
                        {
                            // Prefer an actual change of resource use to a
                            // cosmetic change of target or duplicate slot.
                            bool distinct=actions[alt].Kind!=actions[pick].Kind ||
                                actions[alt].Subject?.Def.CardId!=actions[pick].Subject?.Def.CardId;
                            Branch(alt,Key(actions[alt]),prev,gap,distinct?0.0:.65);
                        }
                    }
                    prev=Advance(prev,pick);covered.Add(prev);
                    path.Add((pick,Key(actions[pick])));
                    if(Consumed!=null)
                    {
                        var a=actions[pick];
                        if(a.Subject!=null && me.Hand.Contains(a.Subject))Consumed.Add(a.Subject.EntityId);
                        if(a.Materials!=null)foreach(var item in a.Materials)Consumed.Add(item.EntityId);
                    }
                    if(!r.Execute(actions[pick]))break;
                }
                if (r.Phase==MatchPhase.Finished)
                {
                    if (r.Winner()==_seat)
                    {
                        _kill=true;_effect=life;
                        return path;
                    }
                    break;
                }
                int change=life-foe.Leader.Life;
                if (change>peak && r.PendingChoice==null)
                {
                    peak=change;peakLength=path.Count;
                }
            }
            if (peak>0 && (peak>_effect || peak==_effect && peakLength<bestLength))
            {
                best=path.GetRange(0,peakLength);
                _effect=peak;bestLength=peakLength;
            }
        }
        return best;
    }

    private static bool Ward(BattleState s,RuntimeEntity c) => s.HasEffectiveKeyword(c,s.Schema.Keyword("ward"));
    private int Choose(MatchRunner r,List<PlayerAction> options,double noise,double preserve,
        bool develop,bool recycle,Random random,out int alternative,out double gap)
    {
        var state=r.State;
        var me=state.Players[_seat];
        var foe=state.Players[1-_seat];
        int pp=state.ReadCounter(_seat,state.Schema.Counter("pp"));
        int spent=state.ReadCounter(_seat,state.Schema.Counter("combo"));
        bool blocked=foe.Board.Any(c=>Ward(state,c));
        bool canAlter=false,changeSource=false,reset=false;
        var sources=new HashSet<int>();
        var direct=new HashSet<int>();
        int nextCost=int.MaxValue;
        foreach(var opt in options)
        {
            if(opt.Kind==PlayerActionKind.Attack && opt.Target.Zone==ZoneRef.Leader)
                sources.Add(opt.Subject.EntityId);
            if(opt.Kind!=PlayerActionKind.PlayCard)continue;
            var p=Op(opt.Subject);
            int cost=state.EffectiveCost(opt.Subject);
            canAlter|=p.Alter;
            changeSource|=p.Replace;
            reset|=p.Reset || p.Refill && p.Ramp;
            if(p.Threat)
            {
                direct.Add(opt.Subject.EntityId);
                nextCost=Math.Min(nextCost,cost);
            }
        }
        bool canReturn=me.Board.Any(c=>Op(c).Threat && !sources.Contains(c.EntityId));
        int room=state.Rules.MaxBoardSize-me.Board.Count;
        double best=double.NegativeInfinity;
        int pick=-1;
        alternative=-1;double second=double.NegativeInfinity;
        for(int i=0;i<options.Count;i++)
        {
            var a=options[i];var op=Op(a.Subject);
            double rank;
            switch(a.Kind)
            {
                case PlayerActionKind.EndTurn: continue;
                case PlayerActionKind.UseExtraPp: rank=27;break;
                case PlayerActionKind.Attack:
                    if(a.Target.Zone==ZoneRef.Leader)
                        rank=canAlter || develop && reset?3:32;
                    else if(Ward(state,a.Target))rank=26-Math.Max(0,a.Subject.Attack-a.Target.Life);
                    else rank=room<=direct.Count && a.Target.Attack>=a.Subject.Life?19:0;
                    break;
                case PlayerActionKind.SuperEvolve:
                case PlayerActionKind.Evolve:
                    bool super=a.Kind==PlayerActionKind.SuperEvolve;
                    if(super && op.Ramp)rank=38;
                    else if(sources.Contains(a.Subject.EntityId))
                        rank=(super?36:34)-(op.Threat && recycle && canReturn?8:0);
                    else rank=blocked && (op.Destroy || super)?23:op.Spawn && develop?19:1;
                    break;
                case PlayerActionKind.EngageAmulet:
                    rank=op.Return?(canReturn?30:2):sources.Count!=0?35:room<=1?15:6;
                    break;
                case PlayerActionKind.FuseCards:
                    rank=blocked && op.Destroy?16:develop?11:2;
                    break;
                default:
                    int cost=state.EffectiveCost(a.Subject);
                    int cap=pp-cost;
                    if (op.Alter)rank=50;
                    else if(op.Replace)rank=develop?41:13;
                    else if(op.Ramp && op.Refill)rank=develop && changeSource?1:pp>cost+1?4:25;
                    else if(op.Threat)rank=(op.Scaling?15:19)+(blocked?-6:0);
                    else if(op.Return && canReturn)rank=recycle?29:17;
                    else if(op.Destroy && blocked)rank=23;
                    else
                    {
                        rank=12-2*cost+(op.Buff && sources.Count>0?15:0);
                        if (cost<=1)rank+=8;
                        if (op.Ramp)rank+=7;
                        if (op.Refill || op.Spawn)rank+=develop?8:0;
                        if (op.Gate>0 && spent+1<op.Gate)rank-=9;
                        if (op.Return && !canReturn)rank-=6;
                        if (room<=direct.Count && a.Subject.Def.Kind!=CardKind.Spell)rank-=14;
                        if (direct.Count>0 && cap<nextCost*Math.Min(3,direct.Count))
                            rank-=preserve*22;
                    }
                    break;
            }
            rank+=noise*random.NextDouble();
            if(rank>best){alternative=pick;second=best;pick=i;best=rank;}
            else if(rank>second){alternative=i;second=rank;}
        }
        gap=alternative<0?0.0:best-second;
        return pick;
    }
}
