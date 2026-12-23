using System;
using System.Collections.Generic;
using System.Linq;

namespace ShadowverseFan.DeckSearch.V9;

// Additional proposal only. These rule-derived branches never execute on
// authority of a structural heuristic. The same paired public forecast as
// the unmodified controller can reject them completely.
internal sealed class V9LookNomination
{
    private readonly V9AxisCatalog _rules;
    private readonly V9AtlasProfiles _profiles;
    private readonly V9Assembly _assembly;
    internal V9LookNomination(V9AxisCatalog rules,V9AtlasProfiles profiles)
    {
        _rules=rules;_profiles=profiles;_assembly=new V9Assembly(rules,9);
    }

    internal (int index,string basis) Propose(V9MatchWorld w,int raw,int[] prior)
    {
        if(w.CurrentLegal==null || w.CurrentPrompt!=null || w.MulliganCount!=2 ||
           w.Runner.ActivePlayer!=w.CurrentActor || w.ActionCount<=prior.Length)
            return (-1,null);
        if(prior.Length<2||prior[0]!=raw||prior.Any(i=>(uint)i>=w.ActionCount))
            throw new InvalidOperationException("unbound public proposal slate");
        var seen=prior.ToHashSet();
        bool Distinct(int a)=>a>=0 &&(uint)a<w.ActionCount&&!seen.Contains(a);
        // Each hypothesis is rebuilt from this actual publicly visible state.
        // No assignment is carried forward unless the real controller acts.
        var req=new V9Requirement(_rules,_profiles,true);
        int p=req.Check(w,raw,"actor",out string why);
        if(Distinct(p)&&why!=null)return (p,why);
        p=_assembly.Suggest(w,raw,out why);
        if(Distinct(p)&&why!=null)return (p,why);
        var route=new V9RouteProgram(_rules,false,true);
        p=route.Suggest(w,raw,-1);
        if(Distinct(p)&&route.Justified!=null)return(p,route.Justified);
        return(-1,null);
    }
}
