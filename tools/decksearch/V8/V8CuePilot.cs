using System.Runtime.InteropServices;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// R124. Bring back conditional *offers* from the winning forecasts rather
// than losing the whole suffix after adopting just their first move.
// Never follow an old projected index after the real opponent has acted.
internal sealed partial class V8TerminalNavigator
{
    internal bool CuePilot;
    private readonly record struct Cue(int Age,ulong Action);
    private static ulong CueKey(ReadOnlySpan<float> encoded,int e,int action)
    {
        // Remove absolute slot/ordinal/material hashes. A collision or two
        // indistinguishable live choices is a reason to abstain.
        ulong h=14695981039346656037UL;
        var a=MemoryMarshal.Cast<float,uint>(encoded.Slice(16+52*e+172*action,172));
        for(int i=0;i<172;i++)
            if(i is not(12 or 13 or 14 or 33 or 85 or 137))
                h=unchecked((h^a[i])*1099511628211UL);
        return h;
    }
    private readonly Dictionary<Cue,int> _cues=new();
    private int _cueTurn=-1,_cueTries;
    private int _sourced,_phrases,_offered,_cueTested,_released,_agreed,_cueUnseen,_skipped,_elapsed,_nudged;
    internal object CueStats=>!CuePilot?null:new
    {
        anchors=_sourced,phrases=_phrases,recognized=_offered,questions=_cueTested,
        corroborated=_released,already=_agreed,skipped=_skipped,samples=_cueUnseen,
        changed=_nudged,across=_elapsed
    };
    private void InstallCues(int origin,List<HashSet<Cue>> wins)
    {
        _cues.Clear();_cueTurn=origin;_cueTries=0;_sourced++;
        foreach(var lane in wins)foreach(var cue in lane)
            _cues[cue]=_cues.GetValueOrDefault(cue)+1;
        _phrases+=_cues.Count(q=>q.Value>=2);
    }
    // This is a second decision AFTER the complete R105 player declined.
    // It can never veto a verified win, active core reservation or prompt.
    internal int CheckCues(V8Wave.Lane lane,int direct)
    {
        if(!CuePilot || _cues.Count==0 || Pick>=0 || lane.Actor!=_seat ||
           lane.P!=null || lane.PerspectiveSlot!=0 || lane.Runner.ActivePlayer!=_seat ||
           lane.Runner.Phase!=MatchPhase.Playing || lane.Runner.IsWaitingForInput ||
           _patientItem.Id!=0 || _defer.Id!=0 || _cueTries>=4)return -1;
        int now=lane.Runner.State.PlayerTurnNumber(_seat),age=now-_cueTurn;
        if(age<0 || age>3 || (uint)direct>=(uint)lane.Actions.Count)return -1;
        var wire=Encode(lane);
        int e=Math.Max(1,lane.View.VisibleEntities.Count),n=lane.Actions.Count;
        int proposed=-1,high=1;bool tied=false;
        for(int j=0;j<n;j++)
        {
            int votes=_cues.GetValueOrDefault(new(age,CueKey(wire,e,j)));
            if(votes>high){high=votes;proposed=j;tied=false;}
            else if(votes==high)tied=true;
        }
        if(proposed<0)return -1;
        _offered++;
        if(tied){_skipped++;return -1;}
        if(direct==proposed){_agreed++;return -1;}
        // The old evidence nominates only. Compare again from this *new*
        // actual observation against today's policy, in four fresh worlds.
        _cueTries++;_cueTested++;
        var first=new Move(direct,Mark(wire,e,direct));
        var second=new Move(proposed,Mark(wire,e,proposed));
        int seed=V8Seeds.Mix(_key,now,lane.Main,124141);
        int gains=0;
        for(int w=0;w<4;w++)
        {
            var belief=V8Prospect.Project(lane.Runner,_seat,_pool,V8Seeds.Mix(seed,124147,w));
            int key=V8Seeds.Mix(seed,124153,w),style=w==3?2:w%2;
            int a=BridgeOutcome(belief,now,first,key,style,Math.Max(1,3-age));
            int b=BridgeOutcome(belief,now,second,key,style,Math.Max(1,3-age));
            _cueUnseen+=2;
            if(a< -1 || b< -1 || a==0 || (a>0 && b<0))return -1;
            if(a<0 && b>=0)gains++;
            if(w==1 && gains==0)return -1;
        }
        if(gains<2)return -1;
        _released++;_nudged++;
        if(age>0)_elapsed++;
        _cues.Remove(new(age,CueKey(wire,e,proposed)));
        Pick=proposed;Remember(lane,direct,proposed);return proposed;
    }
}
