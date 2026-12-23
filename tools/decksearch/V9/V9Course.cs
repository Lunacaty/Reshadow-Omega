using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using ShadowverseFan.KernelV3.Battle;
namespace ShadowverseFan.DeckSearch.V9;

// Isolated TRAIN-domain experiment. Controls both the nomination mechanism
// and suffix access. Neither policy, state features nor rewards are edited.
internal sealed class V9Course
{
    private readonly int _policy,_salt;
    private readonly bool _proof,_handoff,_pressureOnly,_all;
    private static readonly int[] Exits={7,8,9,4,6,2};
    internal int Cut(bool proof)
    {
        if(!_handoff)throw new InvalidDataException("not a train prefix");
        if(proof)return _proofChanges==1?-3:-1;
        if(_proofChanges>0 || _moves<1 || _moves>Exits.Length)throw new InvalidDataException("mixed release");
        return Exits[_moves-1];
    }
    internal int Baseline=>_moves>0?Exits[0]:_proofChanges>0?3:5;
    private readonly V9Opportunity _links;
    private readonly V9MenuDynamics _meter=new();
    private readonly List<object> _actions=new();
    private int _moves,_proofChanges,_proofProposals,_proofSteps,_plans,_names,_repeated,_switch,_drop,_first=-1;
    private int _oldEpoch=-1;
    private string _path;
    internal V9Course(int policy,bool proof,int salt,V9Opportunity links,bool handoff=false,bool pressureOnly=false,bool all=false)
    { _all=all;_pressureOnly=pressureOnly;_handoff=handoff;_policy=policy;_proof=proof;_salt=salt;_links=links; }
    internal static readonly int[] Arms={5,7,8,9,4,6,2,3};
    internal int Finish(V9MatchWorld w,V9Guide gd)
    {
        if(!_proof || w.MulliganCount!=2 || !_all && w.State.PlayerTurnNumber(w.CurrentActor)<5 ||
            w.Runner.ActivePlayer!=w.CurrentActor)return -1;
        int q=gd.ProposalsAttempted;
        int n=gd.SuggestAction(w,-1,proofOnly:true);
        if(gd.ConsultedTactical || n>=w.ActionCount)throw new InvalidDataException("unproved correction");
        _proofProposals+=gd.ProposalsAttempted-q;
        return n;
    }
    private sealed record Choice(int Move,string Reason,int Gain);
    private static readonly string[] Routes={"scalable-strike","reads-write","new-pool","copy-source","stat-source"};
    private static List<Choice> Options(int pick,int count,float[] table,string[][] links)
    {
        var result=new List<Choice>();
        int X(int i,int k,int j)=>(int)table[(i*2+k)*V9MenuDynamics.Width+j];
        bool Both(Func<int,bool> f)=>f(0)&&f(1);
        // If the incumbent is already a win on these two continuations,
        // exploration has no comparative claim.
        if(Both(k=>X(pick,k,27)==2))return result;
        for(int i=0;i<count;i++)
        {
            if(i==pick)continue;
            void Add(string name,int gain){if(gain>0)result.Add(new Choice(i,name,gain));}
            if(Both(k=>X(i,k,27)==2)){Add("win",1);continue;}
            if(!Both(k=>X(i,k,28)>0 && X(pick,k,27)!=2))continue;
            if(Both(k=>X(pick,k,27)==-2)){Add("survive",1);continue;}
            if(!Both(k=>X(pick,k,28)>0))continue;
            int Gain(Func<int,int,int> f)=>Math.Min(f(i,0)-f(pick,0),f(i,1)-f(pick,1));
            // Do not pursue material while conceding a faster open clock.
            // Board attack is a threat proxy, not guaranteed damage.
            int Safety(int j,int k)=>X(j,k,16)-X(j,k,23);
            int Threat(int j,int k)=>X(j,k,22)-X(j,k,17);
            bool safer=Gain(Safety)>=0, pressure=Gain(Threat)>=0;
            if(safer)
            {
                Add("contact",Gain((j,k)=>-X(j,k,17)));
                if(pressure)
                {
                    Add("board-clock",Gain((j,k)=>X(j,k,22)));
                    foreach(string name in Routes)
                        Add(name,Gain((j,k)=>links[j*2+k]?.Count(a=>a==name)??0));
                }
            }
            if(pressure)Add("protect",Gain(Safety));
        }
        return result;
    }
    internal int Choose(V9MatchWorld w,int pick,int finish)
    {
        if(finish>=0){_proofSteps++;if(finish!=pick)_proofChanges++;return finish;}
        if(_handoff && _proofSteps>0)return pick; // proof suffix never supplies an early-action label
        if(_policy==0 || !_all && _moves>=(_pressureOnly?12:_policy==2?1:6) ||
            w.MulliganCount!=2 || w.CurrentPrompt!=null || w.Runner.ActivePlayer!=w.CurrentActor)return pick;
        int us=w.CurrentActor,t=w.State.PlayerTurnNumber(us);
        if(!_all && (t<2 || t>(_pressureOnly?12:8)) || w.ActionCount<2 || w.CurrentLegal==null)return pick;
        int epoch=w.State.Players[us].ReplacedDeckEpoch;
        if(_oldEpoch>=0 && _oldEpoch!=epoch){_drop++;_path=null;}
        _oldEpoch=epoch;
        var links=new string[w.ActionCount*2][];
        var table=_meter.Estimate(w,_salt,perTurn:2,inspect:(i,st)=>links[i]=_links.Account(st,us));
        if(table==null)return pick;
        var rows=Options(pick,w.ActionCount,table,links);
        if(_pressureOnly)rows.RemoveAll(x=>x.Reason is not ("win" or "survive" or "contact" or "board-clock" or "protect"));
        if(rows.Count==0){if(_path!=null)_drop++;_path=null;return pick;}
        _plans++;_names+=rows.Select(x=>x.Move).Distinct().Count();
        // Compare only like gains, never add a price to the game reward.
        // Reuse a direction only while *fresh* evidence supports it.
        int Priority(string why)=>why switch{
            "win"=>0,"survive"=>1,_ when why==_path=>2,
            "scalable-strike" or "reads-write" or "new-pool" or "copy-source" or "stat-source"=>3,
            "contact"=>4,"board-clock"=>5,_=>6};
        var winner=rows.OrderBy(x=>Priority(x.Reason)).ThenBy(x=>x.Reason,StringComparer.Ordinal)
                       .ThenByDescending(x=>x.Gain).ThenBy(x=>x.Move).First();
        int action=winner.Move;
        if(_policy==1)
        {
            // Same eligibility test, no preferential choice of the alternative.
            int j=new Random(unchecked(_salt+104729*t+_plans*7919)).Next(w.ActionCount-1);
            action=j>=pick?j+1:j;
        }
        if(_path!=null){if(_path==winner.Reason)_repeated++;else _switch++;}
        _path=winner.Reason;
        if(_first<0)_first=t;
        _moves++;
        _actions.Add(new{turn=t,legal=w.ActionCount,raw=pick,index=action,proposed=winner.Move,
            candidates=_handoff?rows.Select(x=>new{index=x.Move,why=x.Reason,gain=x.Gain}).ToArray():null,
            epoch,why=winner.Reason,gain=winner.Gain,alternatives=rows.Select(x=>x.Move).Distinct().Count(),
            paths=rows.Select(x=>x.Reason).Distinct().ToArray(),same=rows.Count(x=>x.Reason==winner.Reason),
            selected=(int)w.CurrentLegal[action].Kind,original=(int)w.CurrentLegal[pick].Kind});
        return action;
    }
    internal object Receipt(int parent,int role)=>new{parent,role,policy=_policy,proof=_proof,
        first=_first,nominated=_names,offers=_plans,asked=_meter.Seen,ranked=_meter.Offered,
        invalid=_meter.Invalid,large=_meter.Large,unknown=_meter.Unknown,edits=_moves,
        repeats=_repeated,switched=_switch,dropped=_drop,actions=_actions,
        suffix=_proofSteps,overrides=_proofChanges,proposals=_proofProposals};
}
