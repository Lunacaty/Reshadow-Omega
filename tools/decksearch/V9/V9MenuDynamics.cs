using System;
using System.Collections.Generic;
using System.Linq;
using ShadowverseFan.DeckSearch.V8;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

// Isolated training data. Do not rank these outcomes or control either player.
// Process ALL legal actions at an admitted decision in exactly the same pair
// of public worlds. Terminal and incomplete continuations have their own masks.
internal sealed class V9MenuDynamics
{
    internal const int Width=30;
    private int _turn=-1,_offered;
    internal int Large,Unknown,Invalid,Seen,Offered;
    internal int Tested,Linked,Delayed,Challenge,Verified;
    private int _lastTurn,_opportunities;
    internal bool TryRoot(int turn)
    {
        if(turn!=_lastTurn){_lastTurn=turn;_opportunities=0;}
        return ++_opportunities<=2;
    }
    private static float[] Read(BattleState s,int us)
    {
        var a=s.Players[us];var b=s.Players[1-us];
        int pp=s.ReadCounter(us,s.Schema.Counter("pp"))+a.BonusPp;
        int power=0,available=0,free=0,ready=0;
        foreach(var h in a.Hand)
        {
            int price=s.EffectiveCost(h);
            if(price<=0)free++;
            if(price<=pp)available++;
        }
        var combat=new CombatResolver(s,s.Schema);
        foreach(var h in a.Board)
        {
            if(s.ActivePlayer!=us || h.Def?.Kind!=CardKind.Follower || !combat.CanAttack(h,b.Leader,out _))continue;
            ready++;power+=Math.Max(0,h.Attack);
        }
        static int Force(IEnumerable<RuntimeEntity> row)=>row.Sum(h=>Math.Clamp(h.Attack,0,100));
        static int Flesh(IEnumerable<RuntimeEntity> row)=>row.Sum(h=>Math.Clamp(h.Life,0,100));
        // Affordable is not the same as legal (e.g. no targets), and face
        // capacity doesn't guarantee contact. These are supervised readings.
        return new float[]{a.Leader.Life,b.Leader.Life,a.Hand.Count,b.Hand.Count,
            a.Board.Count,b.Board.Count,Force(a.Board),Force(b.Board),
            Flesh(a.Board),Flesh(b.Board),pp,free,available,ready,power,s.ReadCounter(us,s.Schema.Counter("combo"))};
    }
    private static bool Run(V9MatchWorld w,int us,int i,int seed,float[] pre,float[] values,int off,bool advance,
                           V9Opportunity.Option plan=null,V9Opportunity.Item omit=null,Action<int,BattleState> inspect=null)
    {
        var st=V9Guide.DeterminizePublicState(w,us,seed);
        var sim=MatchRunner.AttachPlaying(st,w.Runner);
        var actions=Arena.LegalActions(sim);
        int k=V9Guide.RebindPublicAction(actions,w.CurrentLegal[i]);
        if(k<0 || actions.Count!=w.ActionCount)return false;
        bool Ok()=>!sim.Vm.StateCorrupted && sim.Vm.Status!=VmStatus.Faulted && st.UnresolvedSpawnCount==0;
        V9WorkMeter.Tick(speculative:true);
        if(!sim.Execute(actions[k]) && sim.Phase!=MatchPhase.Finished)return false;
        for(int j=0;sim.Phase==MatchPhase.Playing && sim.PendingChoice is { } pc;j++)
        {
            if(j>=16 || !Ok())return false;
            var menu=V9MatchWorld.FullMenu(pc,sim);
            int move=V9Guide.SelectPublicPendingChoiceIndex(pc,menu,st,pc.PlayerId,sim);
            if((uint)move>=menu.Choices.Count)return false;
            V9WorkMeter.Tick(speculative:true);
            if(!V8PromptMenu.Submit(sim,pc,menu.Choices[move]) && sim.Phase!=MatchPhase.Finished)return false;
        }
        if(!Ok())return false;
        var post=Read(st,us);
        for(int j=0;j<16;j++)values[off+j]=Math.Clamp(post[j]-pre[j],-200f,200f);
        int Result()
        {
            if(sim.Phase!=MatchPhase.Finished)return 0;
            int z=sim.Winner();return z==us?2:z==-2?1:z==1-us?-2:-1;
        }
        values[off+26]=Result();
        if(values[off+26]==-1)return false;
        int ticks=0;
        int rootTurn=w.State.PlayerTurnNumber(us);
        // Stop before making ANY decision at the next own turn; an extra
        // turn does not include a fabricated opponent response.
        if(sim.Phase==MatchPhase.Playing && sim.ActivePlayer==us && st.PlayerTurnNumber(us)==rootTurn)
            V9Guide.PlaySinglePublicTurnFor(sim,us,ref ticks,rootTurn,plan==null?null:plan.Allows);
        if(sim.Phase==MatchPhase.Playing && sim.ActivePlayer==1-us)
        {
            int n=0;
            V9Guide.PlaySinglePublicTurnFor(sim,1-us,ref n,st.PlayerTurnNumber(1-us));
            if(n<1)return false;
            ticks+=n;
        }
        if(!Ok() || Result()==-1)return false;
        values[off+27]=Result();values[off+29]=advance?Result():ticks;
        if(sim.Phase==MatchPhase.Finished)return true;
        if(sim.Phase!=MatchPhase.Playing||sim.PendingChoice!=null||sim.ActivePlayer!=us||
           st.PlayerTurnNumber(us)<=rootTurn)return false;
        if(advance)
        {
            // For a longer proposal only (never serialized as passive labels):
            // 29 records winner BEFORE the next own turn, 27 after it.
            // Play the next turn with its actual legal menu and visible state.
            int nextTurn=st.PlayerTurnNumber(us),more=0;
            // Asset use is recorded only if an actual legal play or fusion
            // uses that exact retained instance, not a newly drawn namesake.
            int used=0;
            void SeenUse(PlayerAction a)
            {
                for(int m=0;m<plan.Count;m++)
                    if(plan.Tracked[m].Uses(a))used|=1<<m;
            }
            V9Guide.PlaySinglePublicTurnFor(sim,us,ref more,nextTurn,
                omit==null?null:a=>!omit.Uses(a),plan==null?null:SeenUse);
            if(plan!=null)values[off+28]=used;
            if(more==0 || !Ok() || Result()==-1)return false;
            if(sim.Phase!=MatchPhase.Finished && (sim.PendingChoice!=null ||
               sim.ActivePlayer==us && st.PlayerTurnNumber(us)==nextTurn))return false;
            values[off+27]=Result();
            return true;
        }
        post=Read(st,us);
        inspect?.Invoke(off/Width,st);
        values[off+28]=1;
        for(int j=0;j<10;j++)values[off+16+j]=Math.Clamp(post[j]-pre[j],-200f,200f);
        return true;
    }
    internal float[] Estimate(V9MatchWorld w,int salt=0,int perTurn=2,bool advance=false,V9Opportunity.Option plan=null,Action<int,BattleState> inspect=null)
    {
        int us=w.CurrentActor;
        if(plan!=null && (!advance || !plan.Intact(w)))return null;
        if(w.CurrentPrompt!=null || w.MulliganCount!=2 || w.Runner.ActivePlayer!=us ||
           w.ActionCount<2 || w.CurrentLegal==null)return null;
        int turn=w.State.PlayerTurnNumber(us);
        if(_turn!=turn){_turn=turn;_offered=0;}
        // Budget is independent of deck, eventual outcome, and private RNG.
        if(++_offered>perTurn || turn>12)return null;
        Seen++;
        if(w.ActionCount>32){Large++;return null;}
        if(w.OwnVisibleLedger().Any(x=>!x.Known)){Unknown++;return null;}
        float[] pre=Read(w.State,us);
        float[] row=new float[2*Width*w.ActionCount];
        for(int k=0;k<2;k++)
        {
            int seed=unchecked(0x34e3129+salt+turn*1048583+k*53047+_offered*193);
            for(int i=0;i<w.ActionCount;i++)
                if(!Run(w,us,i,seed,pre,row,(i*2+k)*Width,advance,plan,inspect:inspect)){Invalid++;return null;}
        }
        Offered++;
        return row;
    }
    internal bool Depends(V9MatchWorld w,V9Opportunity.Option plan,int alt,int salt)
    {
        // Same release move and same random world. The intervention is ONLY
        // in the future turn. The continuation may choose substitutes; no
        // card is deleted or reordered in engine state.
        int us=w.CurrentActor,turn=w.State.PlayerTurnNumber(w.CurrentActor);
        var pre=Read(w.State,us);var outp=new float[Width];
        if(_turn!=turn || _offered==0 || !plan.Intact(w))throw new InvalidOperationException("stale witness");
        foreach(var x in plan.Tracked)
        for(int k=0;k<2;k++)
        {
            Array.Clear(outp);
            int seed=unchecked(0x34e3129+salt+turn*1048583+k*53047+_offered*193);
            if(!Run(w,us,alt,seed,pre,outp,0,true,plan,x) || outp[27]==2)return false;
        }
        return true;
    }
}
