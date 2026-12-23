using System.Numerics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// A proposal distribution distilled ONLY from the actor-visible prefixes
// of terminal turns of natural self-play. Inference is a small ReLU MLP;
// no recognizer for a card, deck, cost, game phase or damage pattern.
internal sealed class V8TerminalPrior
{
    internal readonly float Threshold;
    private readonly float[] _input,_ib,_gate,_gb,_clue,_cb,_action,_ab,_read,_rb;
    private readonly float[] _axes;
    internal bool HasIntent=>_axes!=null;
    private const int C=144,H=48,A=168,K=32;
    internal V8TerminalPrior(string path,string semantics)
    {
        using var f=new BinaryReader(File.OpenRead(path));
        if(Encoding.ASCII.GetString(f.ReadBytes(8))!="V8NAV001")
            throw new InvalidDataException("Terminal prior signature");
        Threshold=f.ReadSingle();
        if(!float.IsFinite(Threshold)||!f.ReadBytes(32).SequenceEqual(SHA256.HashData(File.ReadAllBytes(semantics))))
            throw new InvalidDataException("Terminal prior vocabulary");
        float[] Get(int n)
        {
            var a=new float[n];
            f.BaseStream.ReadExactly(MemoryMarshal.AsBytes(a.AsSpan()));
            if(!a.All(float.IsFinite))throw new InvalidDataException("Terminal prior weights");
            return a;
        }
        _input=Get(C*H);_ib=Get(H);_gate=Get(H);_gb=Get(1);
        _clue=Get(K*H);_cb=Get(K);_action=Get(K*A);_ab=Get(K);_read=Get(K);_rb=Get(1);
        var xs=Get(5*C);var ys=Get(15*A);var p=Get(5);var q=Get(15);
        // R55 appends four learned signed pairs of action-space directions.
        // Old priors are byte compatible. The first and second vectors of
        // a mode cover this player's preparation and next own turn.
        if(f.BaseStream.Position<f.BaseStream.Length)
        {
            if(Encoding.ASCII.GetString(f.ReadBytes(8))!="V8CMD055")
                throw new InvalidDataException("Unknown plan signature");
            _axes=Get(16*(A+K));var witness=Get(2*(A+K));var expected=Get(16);
            for(int i=0;i<16;i++)
            {
                var check=Dot(_axes.AsSpan(i*(A+K),A+K),witness.AsSpan(i%2*(A+K),A+K));
                if(Math.Abs(check-expected[i])>.001f+.00001f*Math.Abs(expected[i]))
                    throw new InvalidDataException("Temporal direction parity");
            }
        }
        if(f.BaseStream.Position!=f.BaseStream.Length)throw new InvalidDataException("Terminal prior footer");
        Span<float> clue=stackalloc float[K];
        for(int i=0;i<5;i++)
        {
            if(Math.Abs(Context(xs.AsSpan(i*C,C),clue)-p[i])>.0004f)
                throw new InvalidDataException("Terminal prior state parity");
            for(int j=i*3;j<i*3+3;j++)
                if(Math.Abs(Rank(ys.AsSpan(j*A,A),clue)-q[j])>.0004f)
                    throw new InvalidDataException("Terminal prior menu parity");
        }
    }
    internal static float Dot(ReadOnlySpan<float> a,ReadOnlySpan<float> b)
    {
        int k=Vector<float>.Count,i=0;
        var acc=Vector<float>.Zero;
        for(;i+k<=a.Length;i+=k)
            acc+=new Vector<float>(a.Slice(i,k))*new Vector<float>(b.Slice(i,k));
        float z=Vector.Sum(acc);
        for(;i<a.Length;i++)z+=a[i]*b[i];
        return z;
    }
    private float Context(ReadOnlySpan<float> scene,Span<float> clue)
    {
        Span<float> h=stackalloc float[H];
        for(int i=0;i<H;i++)h[i]=MathF.Max(0,Dot(_input.AsSpan(i*C,C),scene)+_ib[i]);
        for(int i=0;i<K;i++)clue[i]=Dot(_clue.AsSpan(i*H,H),h)+_cb[i];
        return Dot(h,_gate)+_gb[0];
    }
    private float Rank(ReadOnlySpan<float> action,ReadOnlySpan<float> clue,int channel=-1)
    {
        float z=_rb[0];
        if(channel<0)
        {
            for(int i=0;i<K;i++)z+=_read[i]*MathF.Max(0,Dot(_action.AsSpan(i*A,A),action)+_ab[i]+clue[i]);
            return z;
        }
        var axis=_axes.AsSpan(channel*(A+K),A+K);
        float correction=Dot(action,axis[..A]);
        for(int i=0;i<K;i++)
        {
            float h=MathF.Max(0,Dot(_action.AsSpan(i*A,A),action)+_ab[i]+clue[i]);
            z+=_read[i]*h;correction+=axis[A+i]*h;
        }
        return z+Math.Clamp(correction,-5f,5f);
    }
    internal float Score(ReadOnlySpan<float> wire,int entities,int n,Span<float> values,int channel=-1)
    {
        Span<float> x=stackalloc float[C];
        x.Clear();wire[..15].CopyTo(x);
        x.Slice(66,51).Fill(-float.MaxValue);
        x.Slice(129,12).Fill(-float.MaxValue);
        // Pool unordered public entities. Slot 17 and all action ordinals
        // are absent from the neural model, just as in terminal_navigator.py.
        for(int i=0;i<entities;i++)
        {
            var row=wire.Slice(16+i*52,52);
            for(int j=0;j<51;j++)
            {
                float v=row[j+(j>=17?1:0)];
                x[15+j]+=v/entities;x[66+j]=MathF.Max(x[66+j],v);
            }
        }
        var table=wire[(16+52*entities)..];
        for(int i=0;i<n;i++)
        {
            var row=table.Slice(172*i,172);
            for(int j=0;j<12;j++)
            {
                x[117+j]+=row[j]/n;x[129+j]=MathF.Max(x[129+j],row[j]);
            }
        }
        x[141]=MathF.Log(entities+1);x[142]=MathF.Log(n+1);
        Span<float> clue=stackalloc float[K];
        float gate=Context(x,clue);
        if(values.IsEmpty)return gate;
        Span<float> a=stackalloc float[A];a.Clear();
        for(int i=0;i<n;i++)
        {
            var y=table.Slice(172*i,172);
            y[..12].CopyTo(a);
            y[15..33].CopyTo(a[12..]);
            y[34..85].CopyTo(a[30..]);
            y[86..137].CopyTo(a[81..]);
            y[138..].CopyTo(a[132..]);
            values[i]=Rank(a,clue,channel);
        }
        return gate;
    }
}

// A learned query gate, best-first prefix expansion, then three out-of-
// sample determinizations. Only an actual terminal on all four boards
// earns an instruction. There is no score for an "almost" won board.
// Live control is still checked action by action and is relinquished on
// a changed public action menu, never spliced back from a virtual state.
internal sealed partial class V8TerminalNavigator
{
    private readonly V8TerminalPrior _model;
    private readonly V8WaveEncoder _encoder;
    private readonly (CardDef Card,double ExpectedCopies)[] _pool;
    private readonly int _seat,_budget,_key;
    private readonly record struct Move(int Number,ulong Mark);
    private readonly Queue<Move> _saved=new();
    private int _turn=-1,_queries,_spent,_considered,_nodes,_paths,_matches,_calls,_checking,_unseen,_applied,_drops,_explore;
    internal int Pick {get;private set;}=-1;
    internal int Win=>Pick<0?0:(_basketAction?3:_planned?2:1);
    internal object Report=>new {considered=_considered,attempts=_calls,explored=_explore,paths=_paths,
        nodes=_nodes,heldChecks=_checking,found=_matches,abstained=_unseen,issued=_applied,aborted=_drops};
    internal V8TerminalNavigator(V8TerminalPrior model,V8WaveEncoder encoder,
               (CardDef Card,double ExpectedCopies)[] pool,int seat,int attempts,int key)
    {
        _model=model;_encoder=encoder;_pool=pool;_seat=seat;_budget=attempts;_key=key;
    }

    [ThreadStatic] private static float[] _workspace;
    private ReadOnlySpan<float> Encode(V8Wave.Lane l)
    {
        int e=Math.Max(1,l.View.VisibleEntities.Count),n=l.Actions.Count;
        int size=16+52*e+172*n;
        if(_workspace==null || _workspace.Length<size)_workspace=new float[size];
        var buf=_workspace.AsSpan(0,size);
        _encoder.Encode(l.View,l.Actions,buf,e);
        return buf;
    }
    // Match a public action, not a physical id, hidden drawing order or
    // opponent hand. Confirm the entire normalized legal action vector.
    private static ulong Mark(ReadOnlySpan<float> wire,int e,int choice)
    {
        ReadOnlySpan<float> view=wire.Slice(16+e*52+172*choice,172);
        ulong v=14695981039346656037UL;
        foreach(uint field in MemoryMarshal.Cast<float,uint>(view))
            v=unchecked((v^field)*1099511628211UL);
        return v;
    }
    private bool Accept(V8Wave.Lane l)
    {
        if(!_saved.TryPeek(out var m))return false;
        if((uint)m.Number<(uint)l.Actions.Count &&
           Mark(Encode(l),Math.Max(1,l.View.VisibleEntities.Count),m.Number)==m.Mark)
        {
            Pick=m.Number;_saved.Dequeue();_applied++;return true;
        }
        _drops++;_saved.Clear();return false;
    }
    internal void Foresee(V8Wave.Lane shadow,long[] counters)
    {
        if(shadow.PerspectiveSlot<1)throw new InvalidOperationException("Not a projection");
        int before=_calls, checks=_checking, found=_matches, paths=_paths, nodes=_nodes, issued=_applied, missed=_drops;
        Propose(shadow);
        counters[0]+=_calls-before;counters[1]+=_checking-checks;
        counters[2]+=_matches-found;counters[3]+=_paths-paths;
        counters[4]+=_nodes-nodes;counters[5]+=_applied-issued;counters[6]+=_drops-missed;
    }

    internal void Propose(V8Wave.Lane real)
    {
        Pick=-1;_planned=false;_basketAction=false;
        if(real.Runner.Phase!=MatchPhase.Playing || real.Runner.ActivePlayer!=_seat || real.Actor!=_seat)
        {
            if(_saved.Count>0){_saved.Clear();_drops++;}
            return;
        }
        if(_turn!=real.Runner.TurnNumber)
        {
            _turn=real.Runner.TurnNumber;
            _saved.Clear();_spent=0;
            _liveContinuation=null;
        }
        if(_liveContinuation!=null && ContinueAdaptive(real))return;
        if(Accept(real))return;
        if(_spent>=2 || _calls>=7 || real.P!=null || real.Actions.Count<2)return;
        int seed=V8Seeds.Mix(_key,_turn,++_queries,107347);
        _considered++;
        int ne=Math.Max(1,real.View.VisibleEntities.Count);
        if(_model.Score(Encode(real),ne,real.Actions.Count,Span<float>.Empty)<_model.Threshold)
        {
            // A small, unconditioned exploration component also reaches
            // rare positions the learned query gate has never encountered.
            if((seed%32)!=0)return;
            _explore++;
        }
        _spent++;_calls++;
        var path=Solve(real,seed);
        if(path==null)return;
        foreach(var s in path)_saved.Enqueue(s);
        _matches++;
        Accept(real);
    }

    // R52. A separate policy learns all natural turns and the probability
    // of a win on the *next* turn. It controls only where to look, never
    // the comparison itself. A plan stores only a revisable prefix of the
    // current turn. Opponent replies and all future actions are recomputed
    // in every sampled world, and never copied to the real player.
    // R54: ask for a *change* in the projected result. Only an
    // independently profitable continuation may issue a real action.
    // The root and every held world use the same unobserved deal for
    // both policies. The alternative's next-turn actions are NEVER
    // copied out. Carry a time window, then replan on the real reply.
    internal bool Relay;
    private int _laterPlans,_vetoEasy,_vetoShared,_recheck,_renewed,_due=-1,_confirmed;
    private Move[] Counterplan(V8Wave.Lane root,int seed,bool resuming)
    {
        int start=root.Runner.State.PlayerTurnNumber(_seat);
        int horizon=resuming?1:2;
        int arrival=0;
        var prototype=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,608));
        MatchRunner Copy(MatchRunner r,int key)=>MatchRunner.AttachPlaying(r.State.CloneFastExact(key),r);
        var scores=Array.Empty<float>();
        // Choice noise for the two respondents is tied by local decision
        // number, not by how many random numbers the proposer consumed.
        bool Sim(MatchRunner r,List<Move> prefix,bool fixedPrefix,int branch,int world)
        {
            _planRolls++;
            var lane=new V8Wave.Lane(r);int consumed=0,opponent=0;
            int offset=0;bool afterReply=false;
            var generate=new Random(V8Seeds.Mix(seed,7869,branch));
            for(int k=0;k<100 && r.Phase==MatchPhase.Playing && lane.Ready();k++)
            {
                offset=r.State.PlayerTurnNumber(_seat)-start;
                if(offset>horizon)break;
                if(r.ActivePlayer!=_seat)afterReply=true;
                bool building=r.TurnNumber==_planTurn && lane.Actor==_seat;
                bool response=lane.Actor!=_seat;
                int n=lane.Actions.Count,e=Math.Max(1,lane.View.VisibleEntities.Count);
                var wire=Encode(lane);_planVisited++;
                int chosen=-1;
                if(building && fixedPrefix)
                {
                    if(consumed>=prefix.Count)return false;
                    var step=prefix[consumed++];
                    if((uint)step.Number>=(uint)n || Mark(wire,e,step.Number)!=step.Mark)return false;
                    chosen=step.Number;
                }
                else
                {
                    if(fixedPrefix && consumed!=prefix.Count)return false;
                    if(scores.Length<n)scores=new float[n];
                    var rank=scores.AsSpan(0,n);
                    bool finish=!building && !response && offset==horizon;
                    if(finish || (!building && _model.Score(wire,e,n,Span<float>.Empty)>=_model.Threshold))
                        _model.Score(wire,e,n,rank);
                    else Transit.Score(wire,e,n,rank);
                    double scale=0;
                    Random lottery=generate;
                    if(building && branch>0)scale=.30+.17*branch;
                    if(response && world>0)
                    {
                        lottery=new Random(V8Seeds.Mix(seed,1006+world,++opponent));
                        scale=world*.25;
                    }
                    double best=double.NegativeInfinity;
                    for(int j=0;j<n;j++)
                    {
                        if(finish && lane.P==null && lane.Legal[j].Kind==PlayerActionKind.EndTurn)continue;
                        double value=rank[j];
                        if(scale>0)value-=scale*Math.Log(-Math.Log(Math.Max(1e-9,lottery.NextDouble())));
                        if(value>best){best=value;chosen=j;}
                    }
                    if(chosen<0)return false;
                    if(building)prefix.Add(new Move(chosen,Mark(wire,e,chosen)));
                }
                lane.Apply(chosen);
                if(lane.Reason!=0)return false;
            }
            arrival=offset;
            bool won=r.Phase==MatchPhase.Finished && r.Winner()==_seat;
            if(branch==0 && !fixedPrefix)return won;
            return won && afterReply && offset>0 && prefix.Count>0 && (!fixedPrefix || consumed==prefix.Count);
        }
        var anchor=new List<Move>();
        int firstKey=V8Seeds.Mix(seed,613);
        if(Sim(Copy(prototype,firstKey),anchor,false,0,0)){_vetoEasy++;return null;}
        for(int branch=1;branch<=9;branch++)
        {
            var moves=new List<Move>(16);
            if(!Sim(Copy(prototype,firstKey),moves,false,branch,0))continue;
            if(moves.SequenceEqual(anchor))continue;
            _proposalFound++;
            int later=0,gain=0;
            // The independent worlds validate only one discovery. No
            // recycling marked failures to choose another hopeful route.
            for(int w=0;w<3;w++)
            {
                _tested++;
                var world=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,621,w));
                int key=V8Seeds.Mix(seed,623,w);
                if(!Sim(Copy(world,key),moves,true,branch,w))return null;
                if(arrival==2)later++;
                if(!Sim(Copy(world,key),new List<Move>(),false,0,w))gain++;
            }
            if(gain<2){_vetoShared++;return null;}
            _confirmed+=gain;
            if(later>=2){_due=start+2;_laterPlans++;}
            if(resuming)_renewed++;
            return moves.ToArray();
        }
        return null;
    }

    // R55. A plan is a shared preference vector, not the list of moves
    // produced by a lucky draw. It has separate initiation and response
    // parameters and is evaluated on every fresh public menu. No hidden
    // card or action sequence from the sampled paths is retained.
    private int _intent=-1,_entered,_responded,_departed,_delivered,_unfit;
    private static int Best(ReadOnlySpan<float> rank)
    {
        int chosen=0;
        for(int i=1;i<rank.Length;i++)if(rank[i]>rank[chosen])chosen=i;
        return chosen;
    }
    private int TestPolicy(V8Wave.Lane at,int mode,int seed,bool nextStage)
    {
        int begin=at.Runner.State.PlayerTurnNumber(_seat),width=nextStage?1:2;
        var scores=Array.Empty<float>();
        MatchRunner Copy(MatchRunner q,int key)=>MatchRunner.AttachPlaying(q.State.CloneFastExact(key),q);
        // A fixed policy plays both stages. In each world the two rival
        // controllers use identical noise indexed by their decision count.
        bool Sim(MatchRunner r,int variant,int world,out bool changed,out bool late)
        {
            changed=late=false;_planRolls++;
            var l=new V8Wave.Lane(r);int opposition=0;
            for(int k=0;k<107 && r.Phase==MatchPhase.Playing && l.Ready();k++)
            {
                int offset=r.State.PlayerTurnNumber(_seat)-begin;
                if(offset>width || (offset==width && r.ActivePlayer!=_seat))break;
                int n=l.Actions.Count,e=Math.Max(1,l.View.VisibleEntities.Count);
                if(scores.Length<n)scores=new float[n];
                var rank=scores.AsSpan(0,n);
                var wire=Encode(l);_planVisited++;
                int action;
                if(l.Actor!=_seat)
                {
                    Transit.Score(wire,e,n,rank);
                    if(world!=0)
                    {
                        var rng=new Random(V8Seeds.Mix(seed,4907+world,++opposition));
                        for(int i=0;i<n;i++)
                            rank[i]-=(float)(.21*world*Math.Log(-Math.Log(Math.Max(1e-9,rng.NextDouble()))));
                    }
                    action=Best(rank);
                }
                else if(offset==width || (offset>0 && _model.Score(wire,e,n,Span<float>.Empty)>=_model.Threshold))
                {
                    _model.Score(wire,e,n,rank);
                    if(l.P==null)
                        for(int i=0;i<n;i++)if(l.Legal[i].Kind==PlayerActionKind.EndTurn)rank[i]=float.NegativeInfinity;
                    action=Best(rank);if(!float.IsFinite(rank[action]))return false;
                }
                else
                {
                    Transit.Score(wire,e,n,rank);
                    int plain=Best(rank);action=plain;
                    if(variant>=0)
                    {
                        Transit.Score(wire,e,n,rank,2*variant+(nextStage?1:offset));
                        action=Best(rank);
                        if(offset==0 && action!=plain)changed=true;
                    }
                }
                l.Apply(action);if(l.Reason!=0)return false;
            }
            int elapsed=r.State.PlayerTurnNumber(_seat)-begin;
            late=elapsed>=2;
            bool won=r.Phase==MatchPhase.Finished && r.Winner()==_seat;
            return won && (variant<0 || nextStage || elapsed>0);
        }
        int chosen=mode;
        if(chosen<0)
        {
            var source=V8Prospect.Project(at.Runner,_seat,_pool,V8Seeds.Mix(seed,3047));
            int key=V8Seeds.Mix(seed,4951);
            if(Sim(Copy(source,key),-1,0,out _,out _)){_vetoEasy++;return -1;}
            for(int i=0;i<8;i++)
            {
                int z=(seed+3*i)&7;
                if(!Sim(Copy(source,key),z,0,out var moved,out _) || !moved)continue;
                chosen=z;_proposalFound++;break;
            }
            if(chosen<0)return -1;
        }
        // Select once on the discovery world. New worlds can only veto;
        // they cannot be used to tune a direction. Revalidation at the
        // next turn sees only the real reply and new hypothetical deals.
        int saves=0,wins=0,losses=0,far=0;
        for(int i=1;i<=3;i++)
        {
            var sample=V8Prospect.Project(at.Runner,_seat,_pool,V8Seeds.Mix(seed,7879,i));
            int key=V8Seeds.Mix(seed,9967,i);_tested++;
            bool active=Sim(Copy(sample,key),chosen,i,out var changed,out var later);
            bool control=Sim(Copy(sample,key),-1,i,out _,out _);
            if(active)wins++;
            if(active && !control && changed)saves++;
            if(!active && control)losses++;
            if(active && later)far++;
            if(losses>0 || (!nextStage && saves+3-i<2))return -1;
        }
        if(nextStage)return wins>0 && losses==0 ? chosen : -1;
        if(saves<2 || losses>0){_vetoShared++;return -1;}
        if(far>=2)_laterPlans++;
        _confirmed+=saves;
        return chosen;
    }
    private void ExecutePolicy(V8Wave.Lane l)
    {
        if(l.Runner.Phase!=MatchPhase.Playing || l.Actor!=_seat || l.Runner.ActivePlayer!=_seat)return;
        int now=l.Runner.State.PlayerTurnNumber(_seat);
        if(Pick>=0)
        {
            if(_intent>=0){_replaced++;_intent=-1;}
            return;
        }
        if(_intent>=0 && now>_entered+1)_intent=-1;
        int seed=V8Seeds.Mix(_key,l.Runner.TurnNumber,l.Main,62591);
        if(_intent>=0 && now==_entered+1 && _responded!=now)
        {
            _recheck++;_responded=now;_planTurn=l.Runner.TurnNumber;
            _intent=TestPolicy(l,_intent,seed,true);
            if(_intent<0){_unfit++;return;}
            _renewed++;
        }
        int n=l.Actions.Count,e=Math.Max(1,l.View.VisibleEntities.Count);
        if(_intent<0)
        {
            if(_planTries>=3 || _planTurn==l.Runner.TurnNumber || l.P!=null || n<2)return;
            if(Transit.Score(Encode(l),e,n,Span<float>.Empty)<Transit.Threshold)
            {
                if(seed%17!=0)return;
                _exploratory++;
            }
            _planTurn=l.Runner.TurnNumber;_planTries++;
            _intent=TestPolicy(l,-1,seed,false);
            if(_intent<0)return;
            _entered=now;_proven++;
        }
        // Decide again at the actual public state. We never read hypothetical
        // menu indexes at execution time, even on the very first action.
        Span<float> rank=n<=256?stackalloc float[n]:new float[n];
        Transit.Score(Encode(l),e,n,rank,2*_intent+(now-_entered));
        Pick=Best(rank);_planned=true;_played++;
        if(now==_entered)_departed++;else _delivered++;
    }

    // R58: a temporary resource option is only a proposal, never a reward.
    // Mine a resource from the actor-visible spending frontier, defer its
    // use in a sampled continuation, and require the *same object* to be
    // reclaimed in a winning future. Three other deals compare the same
    // option with and without deferral; all real moves are chosen anew.
    internal bool Demand;
    private readonly record struct Claim(int Id,int Card);
    private sealed record Bundle(Claim One,Claim Two,int Clock,int Mode);
    private int _basketAt=-1,_basketQueries,_basketExams,_basketPlans,_basketTests,
        _basketAdopt,_basketHits,_basketDelayed,_basketSteps,_basketDiscard,_basketR50,
        _basketPairs,_basketRetest,_basketContinue,_basketLate,_basketValue,_basketReceipt;
    private bool _basketAction;
    private Bundle _basket;
    internal object DemandStats=>!Demand?null:new{queries=_basketQueries,simulations=_basketExams,
        found=_basketPlans,checks=_basketTests,issued=_basketAdopt,released=_basketHits,
        blocked=_basketDelayed,actions=_basketSteps,cancelled=_basketDiscard,superseded=_basketR50,
        pairs=_basketPairs,reviews=_basketRetest,continued=_basketContinue,far=_basketLate,
        saved=_basketValue,confirmed=_basketReceipt};
    private bool Present(V8Wave.Lane at,Claim c)
    {
        if(c.Id==0)return false;
        foreach(var x in at.Runner.State.Players[_seat].Hand)
            if(x.EntityId==c.Id && x.Def.CardId==c.Card)return true;
        return false;
    }
    private static bool Uses(PlayerAction a,Claim c)
    {
        if(c.Id==0)return false;
        if(a.Subject!=null && a.Subject.EntityId==c.Id && a.Subject.Def.CardId==c.Card)return true;
        if(a.Materials!=null)foreach(var x in a.Materials)
            if(x.EntityId==c.Id && x.Def.CardId==c.Card)return true;
        return false;
    }
    private static bool Uses(PlayerAction a,Bundle p)=>Uses(a,p.One)||Uses(a,p.Two);
    private int BundleChoice(V8Wave.Lane at,Bundle p,bool hold,Span<float> rank,out bool changed)
    {
        int left=p.Clock-at.Runner.State.PlayerTurnNumber(_seat);
        int e=Math.Max(1,at.View.VisibleEntities.Count);
        var wire=Encode(at);
        int mode=p.Mode<0?-1:2*p.Mode+(left>0?0:1);
        if(left<=0 && _model.Score(wire,e,rank.Length,Span<float>.Empty)>=_model.Threshold)
            _model.Score(wire,e,rank.Length,rank);
        else Transit.Score(wire,e,rank.Length,rank,mode);
        int i=Best(rank);
        changed=false;
        if(!hold || left<=0 || at.P!=null || !Uses(at.Legal[i],p))return i;
        int alt=-1;
        for(int j=0;j<rank.Length;j++)
            if(!Uses(at.Legal[j],p) && (alt<0 || rank[j]>rank[alt]))alt=j;
        if(alt<0)return i;
        changed=true;return alt;
    }
    private Bundle Bind(V8Wave.Lane root,Bundle old,int seed)
    {
        int start=root.Runner.State.PlayerTurnNumber(_seat);
        var scores=Array.Empty<float>();
        bool Sim(MatchRunner source,int key,Bundle p,bool hold,int world,out bool link)
        {
            _basketExams++;
            var q=MatchRunner.AttachPlaying(source.State.CloneFastExact(key),source);
            var at=new V8Wave.Lane(q);
            int opponent=0;bool changed=old!=null,claimed=false;
            for(int step=0;step<110 && q.Phase==MatchPhase.Playing && at.Ready();step++)
            {
                int turn=q.State.PlayerTurnNumber(_seat),n=at.Actions.Count;
                if(turn>p.Clock+1 || (turn==p.Clock+1 && q.ActivePlayer!=_seat))break;
                if(scores.Length<n)scores=new float[n];
                var rank=scores.AsSpan(0,n);
                int action=-1;
                if(at.Actor==_seat && q.ActivePlayer==_seat)
                {
                    if(turn==p.Clock+1)
                    {
                        _model.Score(Encode(at),Math.Max(1,at.View.VisibleEntities.Count),n,rank);
                        for(int j=0;j<n;j++)
                        {
                            if(at.P==null && at.Legal[j].Kind==PlayerActionKind.EndTurn)continue;
                            if(action<0||rank[j]>rank[action])action=j;
                        }
                        if(action<0)break;
                    }
                    else
                    {
                        action=BundleChoice(at,p,hold,rank,out bool masked);
                        if(turn==start && masked)changed=true;
                    }
                    if(at.P==null && turn>=p.Clock &&
                       ((Present(at,p.One)&&Uses(at.Legal[action],p.One)) ||
                        (Present(at,p.Two)&&Uses(at.Legal[action],p.Two))))claimed=true;
                }
                else
                {
                    Transit.Score(Encode(at),Math.Max(1,at.View.VisibleEntities.Count),n,rank);
                    if(world>0)
                    {
                        var rng=new Random(V8Seeds.Mix(seed,34297+world,++opponent));
                        for(int j=0;j<n;j++)
                            rank[j]-=(float)(world*.215*Math.Log(-Math.Log(Math.Max(1e-9,rng.NextDouble()))));
                    }
                    action=Best(rank);
                }
                at.Apply(action);if(at.Reason!=0)break;
            }
            link=changed&&claimed;
            return q.Phase==MatchPhase.Finished && q.Winner()==_seat && at.Reason==0;
        }
        Bundle candidate=old;
        if(old==null)
        {
            var hands=root.Runner.State.Players[_seat].Hand;
            var visible=new List<Claim>();
            var rank=new float[root.Actions.Count];
            Transit.Score(Encode(root),Math.Max(1,root.View.VisibleEntities.Count),rank.Length,rank);
            // The first choice is a plausible expenditure. Other root
            // objects provide optional coordinated alternatives. No tags,
            // names, life cutoffs or heuristic conversion prices.
            foreach(int j in Enumerable.Range(0,rank.Length).OrderByDescending(i=>rank[i]))
            {
                var action=root.Legal[j];
                foreach(var item in hands)
                {
                    var c=new Claim(item.EntityId,item.Def.CardId);
                    if(!visible.Contains(c) && Uses(action,c))visible.Add(c);
                }
            }
            if(visible.Count==0)return null;
            _basketQueries++;
            var scene=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,4289));
            int key=V8Seeds.Mix(seed,35801);
            for(int j=0;j<8 && candidate==null;j++)
            {
                int span=1+(j&1);
                int k=j<4?-1:(seed+j*5)&7;
                Claim second=visible.Count>1 && (j&2)>0 ? visible[1+((seed&int.MaxValue)%(visible.Count-1))] : default;
                var trial=new Bundle(visible[0],second,start+span,k);
                if(!Sim(scene,key,trial,true,0,out var link)||!link)continue;
                if(Sim(scene,key,trial,false,0,out _))continue;
                candidate=trial;_basketPlans++;
            }
            if(candidate==null)return null;
        }
        int saves=0,links=0,real=0;
        for(int j=1;j<=3;j++)
        {
            _basketTests++;
            var world=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,36433,j));
            int key=V8Seeds.Mix(seed,51991,j);
            bool active=Sim(world,key,candidate,true,j,out var link);
            bool plain=Sim(world,key,candidate,false,j,out _);
            if(active&&link)links++;
            if(active&&link&&!plain)saves++;
            if(active)real++;
            if(!active&&plain)return null;
            if(old==null && saves+3-j<2)return null;
        }
        if(old!=null)return links>=1 && real>=2?candidate:null;
        if(saves<2)return null;
        _basketValue+=saves;_basketReceipt+=links;
        if(candidate.Two.Id!=0)_basketPairs++;
        if(candidate.Clock>=start+2)_basketLate++;
        return candidate;
    }
    private void ExecuteBundle(V8Wave.Lane at)
    {
        if(Pick>=0)
        {
            if(_basket!=null){_basketR50++;_basket=null;}
            return;
        }
        if(at.Actor!=_seat || at.Runner.ActivePlayer!=_seat || at.Runner.Phase!=MatchPhase.Playing)return;
        int now=at.Runner.State.PlayerTurnNumber(_seat);
        int seed=V8Seeds.Mix(_key,now,at.Main,341013);
        if(_basket!=null)
        {
            if(now>_basket.Clock || (!Present(at,_basket.One)&&!Present(at,_basket.Two)))
            {_basketDiscard++;_basket=null;return;}
            if(_basketAt!=now)
            {
                _basketAt=now;_basketRetest++;
                _basket=Bind(at,_basket,seed);
                if(_basket==null){_basketDiscard++;return;}
                _basketContinue++;
            }
        }
        else
        {
            if(_basketQueries>=2 || at.P!=null || _basketAt==now || at.Actions.Count<2)return;
            // Allocate a bounded fraction of one query before the penultimate
            // turn gate. Selection is independent of card names and outcomes.
            int e=Math.Max(1,at.View.VisibleEntities.Count);
            float reach=Transit.Score(Encode(at),e,at.Actions.Count,Span<float>.Empty);
            if(reach<Transit.Threshold-.8f && seed%29!=0)return;
            _basketAt=now;
            _basket=Bind(at,null,seed);
            if(_basket==null)return;
            _basketAdopt++;
        }
        int n=at.Actions.Count;Span<float> rank=n<=256?stackalloc float[n]:new float[n];
        Pick=BundleChoice(at,_basket,true,rank,out bool changed);
        if(changed)_basketDelayed++;
        if(at.P==null && now>=_basket.Clock && Uses(at.Legal[Pick],_basket))
        {_basketHits++;_basket=null;}
        _basketSteps++;_basketAction=true;
    }

    internal V8TerminalPrior Transit;
    private readonly Queue<Move> _plan=new();
    private bool _planned;
    private int _planTries,_planTurn=-1,_planRolls,_planVisited,_proposalFound,
        _proven,_played,_failed,_tested,_exploratory,_replaced;
    internal object Forecast=>Transit==null?null:new {attempts=_planTries,simulations=_planRolls,
        nodes=_planVisited,discovered=_proposalFound,accepted=_proven,applied=_played,
        dropped=_failed,checks=_tested,blind=_exploratory,displaced=_replaced,
        far=_laterPlans,sameWin=_vetoEasy,shared=_vetoShared,checkAgain=_recheck,renew=_renewed,gainWorlds=_confirmed,early=_departed,late=_delivered,vetoNew=_unfit};

    internal void Prepare(V8Wave.Lane src)
    {
        if(Transit==null && !Adaptive)return;
        if(Panel>=0)
        {
            SnapshotWindow(src);
            TryAdaptive(src);
            if(Settlement)Settle(src);
            return;
        }
        if(Treatment)
        {
            if(Revisable)
            {
                if(ContestedWindow || QueryMap!=null)SnapshotWindow(src);
                Observe(src);
                TryAdaptive(src);
                ReleaseOnTerminal();
                if(Futures)ExpireFuture(src);
            }
            if(MenuExperiment && _defer.Id!=0 && (!Present(src,_defer) ||
               src.Runner.State.PlayerTurnNumber(_seat)>=_releaseAt))_defer=default;
            if(Pick>=0 && (MenuExperiment || _deferTurn==_turn) && _defer.Id!=0)
            {
                _tDisplaced++;_defer=default;
            }
            return;
        }
        if(TimePolicy!=null)
        {
            if(Adaptive)TryAdaptive(src);
            else ExecuteTimePolicy(src);
            return;
        }
        if(Transit.HasIntent)
        {
            ExecutePolicy(src);
            if(Demand)ExecuteBundle(src);
            return;
        }
        if(Pick>=0 || src.Runner.ActivePlayer!=_seat || src.Actor!=_seat ||
            src.Runner.Phase!=MatchPhase.Playing || _planTurn!=src.Runner.TurnNumber)
        {
            if(_plan.Count>0){if(Pick>=0)_replaced++;else _failed++;_plan.Clear();}
            if(Pick>=0 || src.Runner.ActivePlayer!=_seat || src.Actor!=_seat ||
                src.Runner.Phase!=MatchPhase.Playing)return;
        }
        if(_plan.TryPeek(out var token))
        {
            if((uint)token.Number<(uint)src.Actions.Count &&
                Mark(Encode(src),Math.Max(1,src.View.VisibleEntities.Count),token.Number)==token.Mark)
            {
                Pick=token.Number;_plan.Dequeue();_planned=true;_played++;
            }
            else{_plan.Clear();_failed++;}
            return;
        }
        if(src.P!=null || src.Actions.Count<2 || _planTurn==src.Runner.TurnNumber)return;
        bool continuing=Relay && src.Runner.State.PlayerTurnNumber(_seat)+1==_due;
        if(!continuing && _planTries>=3)return;
        if(continuing){_recheck++;_due=-1;}
        int seed=V8Seeds.Mix(_key,src.Runner.TurnNumber,src.Main,384171);
        int ne=Math.Max(1,src.View.VisibleEntities.Count);
        if(!continuing && Transit.Score(Encode(src),ne,src.Actions.Count,Span<float>.Empty)<Transit.Threshold)
        {
            if(seed%(Relay?22:64)!=0)return;
            _exploratory++;
        }
        _planTurn=src.Runner.TurnNumber;_planTries++;
        var prefix=Relay?Counterplan(src,seed,continuing):Discover(src,seed);
        if(prefix==null)return;
        foreach(var token2 in prefix)_plan.Enqueue(token2);
        _proven++;
        Prepare(src);
    }

    private Move[] Discover(V8Wave.Lane root,int seed)
    {
        var first=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,501));
        var random=new Random(V8Seeds.Mix(seed,507));
        var scores=Array.Empty<float>();
        int at=root.Runner.State.PlayerTurnNumber(_seat);
        // A prefix earns a label only after a full opposing turn. In
        // particular, an immediate tactical finish is not counted as a
        // discovered preparation. The real R50 navigator retains priority.
        bool Try(MatchRunner r,List<Move> plan,bool fixedPlan,int branch)
        {
            _planRolls++;
            int retained=0;
            var l=new V8Wave.Lane(r);
            bool responded=false,continued=false;
            for(int k=0;k<70 && r.Phase==MatchPhase.Playing && l.Ready();k++)
            {
                int ownTurn=r.State.PlayerTurnNumber(_seat);
                if(ownTurn>at+1)break;
                bool building=r.TurnNumber==_planTurn && l.Actor==_seat;
                if(r.ActivePlayer!=_seat)responded=true;
                if(ownTurn==at+1 && r.ActivePlayer==_seat && l.Actor==_seat)continued=true;
                var wire=Encode(l);_planVisited++;
                int n=l.Actions.Count,e=Math.Max(1,l.View.VisibleEntities.Count);
                int chosen=-1;
                if(building && fixedPlan)
                {
                    if(retained>=plan.Count)return false;
                    var step=plan[retained++];
                    if((uint)step.Number>=(uint)n || Mark(wire,e,step.Number)!=step.Mark)return false;
                    chosen=step.Number;
                }
                else
                {
                    if(!building && fixedPlan && retained!=plan.Count)return false;
                    if(scores.Length<n)scores=new float[n];
                    var rank=scores.AsSpan(0,n);
                    bool final=continued && l.Actor==_seat;
                    if(final)_model.Score(wire,e,n,rank);
                    else
                    {
                        Transit.Score(wire,e,n,rank);
                        if(!building && l.Actor!=_seat &&
                            _model.Score(wire,e,n,Span<float>.Empty)>=_model.Threshold)
                            _model.Score(wire,e,n,rank);
                    }
                    double best=double.NegativeInfinity;
                    double scale=building?(branch==0 ? 0.0 : .4+.2*branch):
                            (!continued && fixedPlan && branch>0 ? .22*branch:0.0);
                    for(int j=0;j<n;j++)
                    {
                        if(final && l.P==null && l.Legal[j].Kind==PlayerActionKind.EndTurn)continue;
                        double value=rank[j];
                        if(scale>0.0)value-=scale*Math.Log(-Math.Log(Math.Max(1e-9,random.NextDouble())));
                        if(value>best){chosen=j;best=value;}
                    }
                    if(chosen<0)return false;
                    if(building)plan.Add(new Move(chosen,Mark(wire,e,chosen)));
                }
                l.Apply(chosen);
                if(l.Reason!=0)return false;
            }
            return continued && responded && plan.Count!=0 && (!fixedPlan||retained==plan.Count) &&
                   r.Phase==MatchPhase.Finished && r.Winner()==_seat;
        }
        for(int branch=0;branch<6;branch++)
        {
            var program=new List<Move>(16);
            var proposal=MatchRunner.AttachPlaying(first.State.CloneFastExact(V8Seeds.Mix(seed,509)),first);
            if(!Try(proposal,program,false,branch))continue;
            _proposalFound++;
            for(int w=0;w<3;w++)
            {
                _tested++;
                var world=V8Prospect.Project(root.Runner,_seat,_pool,V8Seeds.Mix(seed,596,w));
                random=new Random(V8Seeds.Mix(seed,598,w));
                if(!Try(world,program,true,w))return null;
            }
            return program.ToArray();
        }
        return null;
    }

    private bool Replay(V8Wave.Lane real,int key,Move[] program)
    {
        _checking++;
        var r=V8Prospect.Project(real.Runner,_seat,_pool,key);
        var l=new V8Wave.Lane(r);
        foreach(var m in program)
        {
            if(r.Phase!=MatchPhase.Playing || r.ActivePlayer!=_seat || r.TurnNumber!=_turn ||
               !l.Ready() || l.Actor!=_seat || (uint)m.Number>=(uint)l.Actions.Count)return false;
            var packet=Encode(l);_nodes++;
            if(Mark(packet,Math.Max(1,l.View.VisibleEntities.Count),m.Number)!=m.Mark)return false;
            l.Apply(m.Number);
            if(l.Reason!=0)return false;
        }
        return r.Phase==MatchPhase.Finished && r.Winner()==_seat;
    }
    // R59. Post-decision evidence only. Reopen both nominated first
    // actions on a fresh public projection with the same downstream
    // solver and the same three confirmation deals. A non-result means
    // unproved within budget, NOT that no winning continuation exists.
    // Never put a suffix in the live queue or feed evidence to the actor.
    internal List<int[]> Alternatives;
    internal void CompareFrozen(V8Wave.Lane l,int reference)
    {
        if(Alternatives==null || l.Actor!=_seat || l.PerspectiveSlot!=0 ||
           Pick<0 || Win!=1 || reference==Pick || (uint)reference>=(uint)l.Actions.Count)
            throw new InvalidDataException("Unmatched comparison");
        // MatchRunner cannot clone a suspended callback. Preserve its
        // action in the supervised trajectory and explicitly censor BOTH
        // comparator outcomes; never impute "unproved" or change the move.
        if(l.P!=null || l.Runner.IsWaitingForInput)
        {
            Alternatives.Add([_applied,Pick,reference,-1,-1,0,0,0]);
            return;
        }
        var data=Encode(l);int n=Math.Max(1,l.View.VisibleEntities.Count);
        var first=new Move(Pick,Mark(data,n,Pick));
        var second=new Move(reference,Mark(data,n,reference));
        int seed=V8Seeds.Mix(_key,_turn,_applied,270051);
        int oldChecks=_checking,oldPaths=_paths,oldNodes=_nodes,oldUnseen=_unseen;
        var newPath=Solve(l,seed,first);
        var oldPath=Solve(l,seed,second);
        Alternatives.Add([_applied,Pick,reference,newPath?.Length??0,oldPath?.Length??0,
            _paths-oldPaths,_nodes-oldNodes,_checking-oldChecks]);
        _checking=oldChecks;_paths=oldPaths;_nodes=oldNodes;_unseen=oldUnseen;
    }
    private Move[] Solve(V8Wave.Lane real,int seed,Move? force=null)
    {
        var source=V8Prospect.Project(real.Runner,_seat,_pool,V8Seeds.Mix(seed,311));
        var todo=new PriorityQueue<Move[],double>();
        if(force.HasValue)todo.Enqueue([force.Value],0);else todo.Enqueue([],0);
        var path=new List<Move>(32);
        var random=new Random(V8Seeds.Mix(seed,601));
        var scores=Array.Empty<float>();
        for(int attempt=0;attempt<_budget && todo.TryDequeue(out var stem,out double priority);attempt++)
        {
            _paths++;
            var r=MatchRunner.AttachPlaying(source.State.CloneFastExact(V8Seeds.Mix(seed,313)),source);
            var l=new V8Wave.Lane(r);
            path.Clear();
            for(int k=0;k<32 && r.Phase==MatchPhase.Playing && r.ActivePlayer==_seat &&
                r.TurnNumber==_turn && l.Ready() && l.Actor==_seat;k++)
            {
                var packet=Encode(l);_nodes++;
                int e=Math.Max(1,l.View.VisibleEntities.Count),n=l.Actions.Count;
                int next=-1;
                if(k<stem.Length)
                {
                    next=stem[k].Number;
                    if((uint)next>=(uint)n || Mark(packet,e,next)!=stem[k].Mark)break;
                }
                else
                {
                    if(scores.Length<n)scores=new float[n];
                    var rank=scores.AsSpan(0,n);
                    _model.Score(packet,e,n,rank);
                    // A pass cannot be an own-turn terminal prefix. All
                    // other actions, including choices, remain candidates.
                    for(int a=0;a<n;a++)
                    {
                        if(l.P==null && l.Legal[a].Kind==PlayerActionKind.EndTurn)
                        {rank[a]=float.NegativeInfinity;continue;}
                        if(next<0 || rank[a]>rank[next])next=a;
                    }
                    if(next<0)break;
                    float best=rank[next];rank[next]=float.NegativeInfinity;
                    for(int alt=0;alt<3 && attempt+1<_budget;alt++)
                    {
                        int j=-1;
                        for(int a=0;a<n;a++)if(float.IsFinite(rank[a])&&(j<0||rank[a]>rank[j]))j=a;
                        if(j<0)break;
                        var prefix=new Move[k+1];
                        path.CopyTo(prefix);
                        prefix[k]=new Move(j,Mark(packet,e,j));
                        // Penalize deviations, not any type of action. The
                        // queue retains the next best alternatives globally.
                        todo.Enqueue(prefix,priority+.15+best-rank[j]+.20*random.NextDouble());
                        rank[j]=float.NegativeInfinity;
                    }
                }
                path.Add(new Move(next,Mark(packet,e,next)));
                l.Apply(next);
                if(l.Reason!=0)break;
            }
            if(r.Phase!=MatchPhase.Finished || r.Winner()!=_seat || path.Count==0 || l.Reason!=0)continue;
            var proposed=path.ToArray();
            // Only the first discovered path gets held draws. Re-selecting
            // after reading those draws would bias that check.
            for(int w=0;w<3;w++)
                if(!Replay(real,V8Seeds.Mix(seed,941,w),proposed))
                { _unseen++;return null; }
            return proposed;
        }
        return null;
    }
}
