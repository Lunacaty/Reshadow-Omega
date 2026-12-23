using System;
using System.Linq;
using System.IO;
using System.Collections.Generic;
using ShadowverseFan.KernelV3.Battle;
namespace ShadowverseFan.DeckSearch.V9;

// Six separately-dealt lanes share model, matchup, seat, seed and game rules.
// Neither the guidance nor these audit records become model inputs.
internal sealed class V9ColdWorkshop
{
    private readonly V9AtlasProfiles _book;
    private V9AtlasProfiles.Axis[] _roles;
    private readonly int _arm;
    private readonly bool _solver,_axis,_pressure;
    private readonly V9RouteProgram _program;
    private readonly V9Requirement _gate;
    private readonly V9Portfolio _portfolio;
    private readonly int _onset;
    private readonly bool _slate,_readySlate,_longQuote;
    private readonly V9RouteQuote _quote;
    private int _firstAction=-1;
    // Matched access to the same verified suffix. 5: no preparation;
    // 6: optional multi-stage plan; 7: its first change only; 8: ready-use.
    // No midgame teacher Qs, alternative decks or pressure search in any arm.
    public bool Ready(V9MatchWorld world)=>_onset==0 ||
        !world.CurrentIsMulligan && world.State.PlayerTurnNumber(world.CurrentActor)>=_onset;
    private readonly V9PublicPlaybook _tape=new();
    private int _asks,_overrides,_forced,_mullCompare,_mullKnown,_solverMenus,_earliest=999,_latest=-1,
        _proofMenus,_proofOverrides,_publicCalls,_ast,_profile,_plain,_threat,_mulligan,_trials;
    private readonly Dictionary<string,int> _why=new();
    private string _basis;
    private int _prior;
    internal V9ColdWorkshop(V9AtlasProfiles book,V9AxisCatalog catalog,int arm,bool contract=false,bool syllabus=false,bool portfolio=false,int onset=0,bool assembly=false,bool slate=false,bool quote=false,bool longQuote=false,bool isolateQuote=false)
    {
        _book=book;_arm=arm;_onset=onset;
        if(onset<0 || onset>7 || onset>0 && !syllabus)throw new ArgumentException("bad paired onset");
        _slate=slate;_longQuote=longQuote;
        if(longQuote&&!quote)throw new ArgumentException("long horizon without a quote");
        if(quote&&!slate)throw new ArgumentException("quote without paired slate");
        _readySlate=slate&&!quote&&arm==8;
        if(isolateQuote&&!longQuote)throw new ArgumentException("four-cell isolation without matched horizon");
        if(quote&&(arm is 6 or 7||isolateQuote&&arm==8))
            _quote=new V9RouteQuote(catalog,book,longQuote&&(arm==6||isolateQuote&&arm==7),isolateQuote&&arm==6);
        if(slate)
        {
            if(!syllabus || contract || portfolio || assembly || onset!=0 || arm is <5 or >8)
                throw new ArgumentException("isolated AST slate");
            _solver=true;_axis=arm!=5;_pressure=false;
            if(_axis)
            {
                _portfolio=new V9Portfolio(catalog,_readySlate?7:9,true);
                _program=new V9RouteProgram(catalog,!_readySlate,true,_readySlate);
                if(!_readySlate)_gate=new V9Requirement(catalog,book,true);
            }
            return;
        }
        if(portfolio)
        {
            if(!contract || syllabus || arm is not (5 or 7 or 8 or 9))throw new ArgumentException("portfolio arm");
            _solver=_axis=_pressure=true;
            _portfolio=new V9Portfolio(catalog,arm,assembly);
        }
        else if(contract)
        {
            if(arm is not (5 or 7 or 8 or 9))throw new ArgumentOutOfRangeException(nameof(arm));
            _solver=_axis=true;_pressure=arm is 8 or 9;
            _gate=new V9Requirement(catalog,book,arm is 7 or 9);
        }
        else {_solver=arm is 7 or 9 or 4 or 6;_axis=arm is 8 or 9 or 6;_pressure=arm is 4 or 6;}
        if(syllabus)
        {
            if(contract || arm is not (5 or 6))throw new ArgumentException("episode arm");
            if(arm==6)_gate=new V9Requirement(catalog,book,true);
        }
        if(_axis)_program=new V9RouteProgram(catalog,true,true);
    }
    internal int Choose(V9MatchWorld w,V9Guide gd,int raw,int proposal,int proof,int attempts)
    {
        _asks++;
        if(!Ready(w))
        {
            if(w.CurrentIsMulligan){_roles=_book.Opening(w);_mulligan++;}
            if(attempts!=0 || proof>=0 || proposal!=raw)throw new InvalidDataException("teacher before onset");
            _prior=0;_basis="shared-owner";_plain++;_why[_basis]=_why.GetValueOrDefault(_basis)+1;return raw;
        }
        _prior=attempts;_publicCalls+=attempts;
        if(attempts>0)
        {
            int t=w.State.PlayerTurnNumber(w.CurrentActor);
            _solverMenus++;_earliest=Math.Min(t,_earliest);_latest=Math.Max(t,_latest);
        }
        // Return after the first genuinely changed decision, not the first
        // recommendation. Verified terminal moves are the common controller.
        if(_slate && !_longQuote && _arm==7 && _firstAction>=0 && proof<0)
        {
            if(proposal!=raw)throw new InvalidDataException("unexpected immediate fallback");
            _basis="returned";_plain++;_why[_basis]=_why.GetValueOrDefault(_basis)+1;
            return raw;
        }
        int result=Decide();
        if(_gate?.Enabled==true && !w.CurrentIsMulligan && proof<0)
        {
            int changed=_gate.Check(w,result,_basis,out string because);
            if(changed!=result){result=changed;_basis=because;}
        }
        if(_portfolio!=null && !w.CurrentIsMulligan)
        {
            int preferred=_portfolio.Choose(w,gd,result,proof,out string overrideReason);
            if(preferred!=result){result=preferred;_basis="portfolio-"+overrideReason;}
        }
        if(result<0 || result>=w.ActionCount)throw new InvalidDataException("choice outside the real menu");
        if(_quote!=null && proof<0 && !w.CurrentIsMulligan && !_quote.Allow(w,gd,raw,result,_basis,_roles))
        {
            _program?.Decline(w.State.PlayerTurnNumber(w.CurrentActor));
            _portfolio?.DiscardProposal();
            _basis="quote-veto";result=raw;
        }
        if(result!=raw)
        {
            _overrides++;
            if(_slate && proof<0 && _firstAction<0)_firstAction=_asks-1;
        }
        _why[_basis]=_why.GetValueOrDefault(_basis)+1;
        return result;

        int Decide()
        {
            _basis="actor";
            if(w.CurrentIsMulligan)
            {
                _roles=_book.Opening(w);
                _mulligan++;
                if(_slate || !_solver && !_axis)return raw;
                var expected=new Dictionary<int,float>();
                if(_solver)
                {
                    // Evaluate all subsets in chunks, reusing the same two public
                    // redraw worlds. This is NOT a symbolic proof of an opener.
                    foreach(var batch in Enumerable.Range(0,w.ActionCount).Chunk(6))
                    {
                        var q=gd.EstimateActionQValues(w,batch,worldsPerAction:2);
                        for(int i=0;i<q.QValues.Length;i++)expected.Add(q.ComparedIndices[i],q.QValues[i]);
                    }
                    _mullCompare=w.ActionCount;_mullKnown=expected.Count;
                }
                var o=_book.OpeningChoice(w,raw,_roles,expected,_axis);
                _basis=o.motive;
                return o.pick;
            }
            if(_roles==null)throw new InvalidDataException("no opening profile");
            if(proof>=0)
            {
                if(!_solver||proposal!=proof)throw new InvalidDataException("wrong proof arm");
                _program?.Suggest(w,raw,proof);
                _proofMenus++;if(proof!=raw)_proofOverrides++;
                _basis="verified-solver";return proof;
            }
            if(!_pressure && proposal!=raw)throw new InvalidDataException("foreign pressure");
            if(_axis && w.CurrentActor==w.Runner.ActivePlayer)
            {
                _trials++;
                // A concrete typed solution or a mandatory continuation takes
                // precedence over loose profile evidence and tempo proposals.
                var typed=_program.Suggest(w,proposal,-1);
                if(typed!=proposal || _program.Justified!=null)
                {
                    _basis="bound-"+(_program.Justified??"target");_ast++;
                    return typed;
                }
                if(w.CurrentPrompt==null)
                {
                    var f=_book.Step(w,_roles,proposal,_slate,_readySlate);
                    if(f.reason!=null)
                    {
                        _basis=f.reason;_profile++;
                        return f.index;
                    }
                }
            }
            if(proposal!=raw){_basis="pressure";_threat++;}
            else _plain++;
            return proposal;
        }
    }
    internal void Begin(V9MatchWorld w,int raw,int chosen)
    {
        if(w.ActionCount==1){_basis="forced";_prior=0;_forced++;}
        _gate?.Before(w,chosen);
        _tape.Begin(w,raw,chosen,_basis,_prior);
    }
    internal void End(V9MatchWorld w,int seat){_tape.End(w,seat);_gate?.After(w,seat);}
    internal object Save(StreamWriter stream,int parent)
    {
        _tape.Save(stream,parent,_arm);
        return new{parent,role=_arm,solver=_solver,axis=_axis,pressure=_pressure,
           asked=_asks,forced=_forced,edits=_overrides,mull=_mulligan,subsets=_mullCompare,eligible=_mullKnown,
           runs=_solverMenus,attempts=_publicCalls,first=_earliest==999?-1:_earliest,last=_latest,
           proofs=_proofMenus,proof_edits=_proofOverrides,considered=_trials,typed=_ast,profile=_profile,
           plain=_plain,board=_threat,initial_change=_firstAction,reasons=_why,onset=_onset,gate=_gate?.Trace(),portfolio=_portfolio?.Trace(),program=_program?.Report(parent,_arm),quote=_quote?.Receipt()};
    }
}
