using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V9;

// Train-only option probe. All three treatments start with the SAME proposal.
// 1 continues the resource certificate, 2 attempts early execution, 3 calls
// for execution only with two non-conflicting public rollouts. No sampled
// card ID, rival hand or unrevealed order is exported to the actor.
internal sealed class V9Settlement
{
    private readonly V9Debt.Atlas _map;
    private readonly int _mode;
    private int _commit=-1,_last=-1,_tries,_released,_strict,_edge,_stale,_bad,_work;
    private int _steps,_returns,_targets,_target=-1,_targetTurn=-1,_called;
    internal V9Settlement(V9Debt.Atlas atlas,int mode) { _map=atlas;_mode=mode; }
    internal bool NeedsChoice=>_target>=0;
    internal object Report()=>new {mode=_mode,attempts=_tries,on=_released,edge=_strict,safe=_edge,
        unclear=_stale,bad=_bad,ticks=_work,steps=_steps,targets=_targets,returned=_returns};
    private bool Ramp(RuntimeEntity e)=>e?.Def!=null &&
        _map.Faces.TryGetValue(e.Def.CardId,out var f) && f.Strike>=0;
    private static int Cost(BattleState s,RuntimeEntity h)=>Math.Max(0,s.EffectiveCost(h));
    private static int Budget(BattleState s,int us)=>s.ReadCounter(us,s.Schema.Counter("pp"))+s.Players[us].BonusPp;
    private V9Debt.Atlas.Quote Quote(BattleState s,int us)
    {
        var me=s.Players[us];var hand=new List<V9Debt.Atlas.Unit>();
        for(int i=0;i<me.Hand.Count;i++)
        {
            var h=me.Hand[i];
            if(h.Def!=null && _map.Faces.TryGetValue(h.Def.CardId,out var f))
                hand.Add(new V9Debt.Atlas.Unit(f,Cost(s,h),i));
        }
        return V9Debt.Atlas.Capacity(hand,Budget(s,us),s.Rules.MaxBoardSize-me.Board.Count,
                          s.ReadCounter(us,s.Schema.Counter("combo")),null);
    }
    // Rebind at every individual choice. Never prescribe a forecast-only
    // action when it is absent from the real legal menu.
    private int Drive(MatchRunner sim,List<PlayerAction> legal,out int target)
    {
        target=-1;
        int seat=sim.ActivePlayer;
        var st=sim.State;var me=st.Players[seat];var foe=st.Players[1-seat];
        bool Face(PlayerAction a)=>a.Kind==PlayerActionKind.Attack &&
            (a.Target==null || a.Target.Zone==ZoneRef.Leader) && a.Subject!=null;
        int lethal=legal.FindIndex(a=>Face(a)&&a.Subject.Attack>=foe.Leader.Life);
        if(lethal>=0)return lethal;
        int hit=legal.FindIndex(a=>Face(a)&&Ramp(a.Subject));
        if(hit>=0)
        {
            var x=legal[hit].Subject;
            int evo=legal.FindIndex(a=>a.Subject==x && a.Kind==PlayerActionKind.SuperEvolve);
            if(evo<0)evo=legal.FindIndex(a=>a.Subject==x&&a.Kind==PlayerActionKind.Evolve);
            return evo>=0?evo:hit;
        }
        int pp=Budget(st,seat);
        foreach(var h in me.Board.Where(x=>Ramp(x)&&x.AttacksThisTurn>0))
        {
            if(_map.Faces[h.Def.CardId].Cost>pp || me.Hand.Count>=st.Rules.MaxHandSize)continue;
            int best=-1,price=int.MaxValue;
            for(int k=0;k<legal.Count;k++)
            {
                var a=legal[k];var e=a.Subject;
                if(e?.Def==null || e==h)continue;
                int cost;
                if(a.Kind==PlayerActionKind.PlayCard && _map.Faces.TryGetValue(e.Def.CardId,out var f) && f.Recycle)
                    cost=Cost(st,e);
                else if(a.Kind==PlayerActionKind.EngageAmulet && _map.EngageReturns.Contains(e.Def.CardId) &&
                      sim.Turns.CanEngageAmulet(seat,e,out int act))cost=act;
                else continue;
                if(cost+_map.Faces[h.Def.CardId].Cost<=pp && cost<price){best=k;price=cost;}
            }
            if(best>=0){target=h.EntityId;return best;}
        }
        var quote=Quote(st,seat);
        if(quote.Strikes<=0 && !me.Board.Any(Ramp))return -1;
        if(foe.Board.Any(e=>st.HasEffectiveKeyword(e,st.Schema.Keyword("ward"))))
        {
            int clear=legal.FindIndex(a=>a.Kind==PlayerActionKind.Attack && a.Target?.Zone==ZoneRef.Board &&
                     !Ramp(a.Subject) && a.Subject.Attack>=a.Target.Life &&
                     st.HasEffectiveKeyword(a.Target,st.Schema.Keyword("ward")));
            return clear;
        }
        if(quote.First<0 || st.HasEffectiveKeyword(foe.Leader,st.Schema.Keyword("immune_damage")))return -1;
        int first=legal.FindIndex(a=>a.Kind==PlayerActionKind.PlayCard && a.Subject==me.Hand[quote.First]);
        if(first>=0)return first;
        if(quote.Final<0)return -1;
        return legal.FindIndex(a=>a.Kind==PlayerActionKind.PlayCard && a.Subject==me.Hand[quote.Final]);
    }
    private static int Select(PendingChoice prompt,V8PromptMenu menu,int id)
    {
        if(id<0 || prompt?.Kind!=ChoiceKind.SelectTarget)return -1;
        return V9MatchWorld.FindChoice(menu,new[]{id});
    }
    // A nonterminal margin is only a nomination signal; its wins/losses are
    // reported separately from actual terminal witnesses and never trained.
    private readonly record struct View(int Result,int Harm,int Loss);
    private View? Roll(V9MatchWorld w,int seed,int normal,int start,bool release)
    {
        int us=w.CurrentActor;
        var st=V9Guide.DeterminizePublicState(w,us,seed);
        var sim=MatchRunner.AttachPlaying(st,w.Runner);
        var me=st.Players[us];var foe=st.Players[1-us];
        int pre=foe.Leader.Life,own=me.Leader.Life;
        bool Ok()=>!sim.Vm.StateCorrupted && sim.Vm.Status!=VmStatus.Faulted && st.UnresolvedSpawnCount==0;
        bool Turn(bool initial)
        {
            int target=-1;
            for(int j=0;j<34;j++)
            {
                if(!Ok())return false;
                if(sim.Phase==MatchPhase.Finished)return true;
                if(sim.Phase!=MatchPhase.Playing)return false;
                if(sim.PendingChoice is {} pc)
                {
                    var menu=V9MatchWorld.FullMenu(pc,sim);
                    int i=pc.PlayerId==us?Select(pc,menu,target):-1;
                    if(i<0)i=V9Guide.SelectPublicPendingChoiceIndex(pc,menu,st,pc.PlayerId,sim);
                    target=-1;
                    if((uint)i>=menu.Choices.Count)return false;
                    _work++;V9WorkMeter.Tick(speculative:true);
                    if(!V8PromptMenu.Submit(sim,pc,menu.Choices[i]) && sim.Phase!=MatchPhase.Finished)return false;
                    continue;
                }
                if(sim.ActivePlayer!=us)return true;
                var legal=Arena.LegalActions(sim);
                if(legal.Count==0)return false;
                target=-1;
                int pick=!initial || release?Drive(sim,legal,out target):-1;
                if(initial && j==0)
                {
                    int wanted=V9Guide.RebindPublicAction(legal,w.CurrentLegal[release?start:normal]);
                    if(wanted<0 || release && wanted!=pick)return false;
                    pick=wanted;
                }
                if(pick<0)
                {
                    // Keep a deliberate temporal alternative: for the rest
                    // of the waiting turn don't greedily cash the entire stock.
                    if(initial && !release)
                    {
                        var choices=legal.Where(a=>a.Kind==PlayerActionKind.EndTurn ||
                            a.Kind==PlayerActionKind.Attack || a.Kind==PlayerActionKind.Evolve ||
                            a.Kind==PlayerActionKind.SuperEvolve ||
                            a.Kind==PlayerActionKind.PlayCard && !Ramp(a.Subject) && Cost(st,a.Subject)>0 &&
                            a.Subject.Def!=null && _map.Faces.TryGetValue(a.Subject.Def.CardId,out var f) && !f.Recycle)
                            .ToList();
                        if(choices.Count==0)return false;
                        pick=legal.IndexOf(choices[V9Guide.PickGreedyPublicAction(sim,choices)]);
                    }
                    else pick=V9Guide.PickGreedyPublicAction(sim,legal);
                }
                _work++;V9WorkMeter.Tick(speculative:true);
                if(!sim.Execute(legal[pick]) && sim.Phase!=MatchPhase.Finished)return false;
            }
            return false;
        }
        if(!Turn(true))return null;
        if(sim.Phase==MatchPhase.Playing)
        {
            if(sim.ActivePlayer!=1-us || sim.PendingChoice!=null)return null;
            int n=0;
            V9Guide.PlaySinglePublicTurnFor(sim,1-us,ref n);
            _work+=n;
            if(n<1 || !Ok())return null;
            if(sim.Phase==MatchPhase.Playing && (sim.ActivePlayer!=us || !Turn(false)))return null;
        }
        if(!Ok())return null;
        int result=0;
        if(sim.Phase==MatchPhase.Finished)
        {
            int win=sim.Winner();
            if(win==-1)return null;
            result=win==us?2:win==-2?1:-2;
        }
        else if(sim.Phase!=MatchPhase.Playing || sim.ActivePlayer==us || sim.PendingChoice!=null)return null;
        return new View(result,pre-foe.Leader.Life,own-me.Leader.Life);
    }
    private static int Compare(View a,View b)
    {
        if(a.Result!=b.Result)
        {
            // A drawn terminal and a still-open game are incomparable.
            if(a.Result is 1 or 0 && b.Result is 1 or 0)return 0;
            return a.Result>b.Result?2:-2;
        }
        if(a.Result!=0)return 0;
        if(a.Harm>b.Harm && a.Loss<=b.Loss)return 1;
        if(a.Harm<b.Harm || a.Loss>b.Loss)return -1;
        return 0;
    }
    private bool Vote(V9MatchWorld w,int turn,int normal,int start)
    {
        if(w.OwnVisibleLedger().Any(x=>!x.Known)){_bad++;return false;}
        int wins=0,better=0;
        for(int k=0;k<2;k++)
        {
            int seed=unchecked(0x46951a5b+turn*21563+k*32603);
            var now=Roll(w,seed,normal,start,true);
            var wait=Roll(w,seed,normal,start,false);
            if(now==null || wait==null){_bad++;return false;}
            int v=Compare(now.Value,wait.Value);
            if(v<0){_stale++;return false;}
            if(v==2)wins++;
            if(v==1)better++;
        }
        if(wins>0){_strict++;return true;}
        if(better==2){_edge++;return true;}
        _stale++;return false;
    }
    internal int Maybe(V9MatchWorld w,int normal,out string reason)
    {
        int us=w.CurrentActor,turn=w.State.PlayerTurnNumber(us);
        reason=null;
        if(_mode<2)return -1;
        int prev=_target;_target=-1;
        if(w.CurrentPrompt!=null)
        {
            int pick=_targetTurn==turn?Select(w.CurrentPrompt,w.CurrentPromptMenu,prev):-1;
            if(pick>=0){_targets++;reason="rebind";}
            return pick;
        }
        if(_commit!=turn)
        {
            if(_last==turn || _tries>=8)return -1;
            var me=w.State.Players[us];
            if(!me.Hand.Any(Ramp)&&!me.Board.Any(Ramp))return -1;
            var q=Quote(w.State,us);
            if(q.Damage<=1 && !me.Board.Any(Ramp))return -1;
        }
        int start=Drive(w.Runner,w.CurrentLegal,out int target);
        if(start<0 || _commit!=turn && start==normal)return -1;
        if(_commit!=turn)
        {
            _last=turn;_tries++;
            if(_mode==3 && !Vote(w,turn,normal,start))return -1;
            _released++;_commit=turn;_called=0;
        }
        if(++_called>16)return -1;
        _target=target;_targetTurn=turn;
        if(target>=0)_returns++;
        _steps++;reason="execute";return start;
    }
}
