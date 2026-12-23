using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.IO.Compression;
using ShadowverseFan.KernelV3.Ast;
using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;
namespace ShadowverseFan.DeckSearch.V9;

// Audit-only, owner perspective. No deck order, engine-entity ids, hidden zone,
// opponent hand identity, hidden prompts, true RNG or learner inputs here.
internal sealed class V9PublicPlaybook
{
    public static StreamWriter Open(string folder)=>new StreamWriter(
        new GZipStream(new FileStream(Path.Combine(folder,"public_lines.jsonl.gz"),FileMode.CreateNew,
            FileAccess.Write,FileShare.None),CompressionLevel.Fastest),new UTF8Encoding(false));
    private readonly Dictionary<(int,int),int> _refs=new();
    private readonly List<object> _rows=new();
    private int _life,_hp,_pp,_epoch,_t;
    private object _before;
    private int Pointer(RuntimeEntity e)
    {
        if(e==null)return 0;
        var key=(e.EntityId,e.EntrySerial);
        if(!_refs.TryGetValue(key,out var id))_refs[key]=id=_refs.Count+1;
        return id;
    }
    private int[] Hand(BattleState s,int u)=>s.Players[u].Hand.SelectMany(x=>
        new[]{Pointer(x),x.Def?.CardId??0,s.EffectiveCost(x)}).ToArray();
    private int[] Board(BattleState s,int u)=>s.Players[u].Board.SelectMany(x=>
        new[]{Pointer(x),x.Def?.CardId??0,x.Attack,x.Life}).ToArray();
    internal void Begin(V9MatchWorld w,int raw,int pick,string why,int calls)
    {
        int u=w.CurrentActor;var s=w.State;var me=s.Players[u];var enemy=s.Players[1-u];
        var a=w.CurrentLegal?[pick];
        var choice=w.CurrentPrompt!=null?w.CurrentPromptMenu.Choices[pick]:null;
        int[] reveal=choice==null?null:me.Hand.Concat(me.Board).Concat(enemy.Board)
            .Where(x=>choice.Contains(x.EntityId)).Select(Pointer).ToArray();
        _life=me.Leader?.Life??0;_hp=enemy.Leader?.Life??0;_pp=s.ReadCounter(u,s.Schema.Counter("pp"))+me.BonusPp;
        _epoch=me.ReplacedDeckEpoch;_t=w.CurrentIsMulligan?0:s.PlayerTurnNumber(u);
        _before=new{turn=_t,raw,pick,why,calls,legal=w.ActionCount,pp=_pp,hp=_life,foe=_hp,epoch=_epoch,
            move=w.CurrentIsMulligan?"Mulligan":a?.Kind.ToString()??w.CurrentPrompt.Kind.ToString(),
            src=Pointer(a?.Subject),card=a?.Subject?.Def?.CardId??0,target=Pointer(a?.Target),
            face=a?.Kind==PlayerActionKind.Attack&&(a.Target==null||a.Target.Zone==ZoneRef.Leader),
            mats=a?.Materials?.Select(Pointer).ToArray(),choice=reveal,
            hand=Hand(s,u),field=Board(s,u),opposing=Board(s,1-u)};
    }
    internal void End(V9MatchWorld w,int u)
    {
        var s=w.State;var me=s.Players[u];var enemy=s.Players[1-u];
        if(_before==null)throw new InvalidDataException("lost visible transition");
        _rows.Add(new{b=_before,foe=enemy.Leader?.Life??0,hp=me.Leader?.Life??0,
           pp=s.ReadCounter(u,s.Schema.Counter("pp"))+me.BonusPp,epoch=me.ReplacedDeckEpoch,
           next=Hand(s,u),field=Board(s,u)});
        _before=null;
    }
    public void Save(StreamWriter tape,int parent,int role,int seat=-1)
    {
        if(_before!=null)throw new InvalidDataException("open decision");
        tape.WriteLine(JsonSerializer.Serialize(new{parent,role,seat,rows=_rows}));
    }
}
