using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace ShadowverseFan.DeckSearch.V9;

// TRAIN ONLY. Continue a precommitted 2x2 from the same public root to true
// terminals, while the real actor still uses the ordinary short quote. A
// leaf estimate is never a label. Real lanes never read this ledger.
internal sealed class V9FullRouteFeedback
{
    internal const int TailLimit=208;
    internal sealed record Step(int StepIndex,int Turn,int Raw,int Pick,int Legal);
    internal sealed class Arm
    {
        internal int World,Side;
        internal bool Tailing,AlreadyPrepared,Ended;
        internal double? End;
        internal string Closure;
        internal List<Step> Steps=new();
        internal V9FullRouteFeedback Group;
        internal void Finish(double? real,string why)
        {
            if(Ended || real.HasValue && real is not (0 or .5 or 1) ||
               (real.HasValue != (why=="terminal")))
                throw new InvalidDataException("unfounded terminal feedback");
            Ended=true;End=real;Closure=why;
        }
    }
    internal readonly int Index,Parent,Seat,Menu,Turn,Original;
    internal readonly string PublicRoot;
    internal readonly float[][] Cues;
    internal readonly V9LiveCampaign.Move[] Options;
    internal readonly Arm[,] Arms;
    internal bool Portfolio=>Options.Length==2;
    internal V9FullRouteFeedback(int j,int p,int seat,int menu,int turn,string root,
        int baseline,V9LiveCampaign.Move[] options,float[][] cues)
    {
        if(j<0||p<0||seat is not (0 or 1)||menu<0||turn<0||root.Length!=64||baseline<0||
           options.Length is <1 or >2 || options.Any(x=>x?.Axis==null||x.Pick<0) ||
           options.Select(x=>(x.Axis,x.Focus,x.Pick)).Distinct().Count()!=options.Length||
           cues.Length!=options.Length+1)
            throw new InvalidDataException("invalid counterfactual route portfolio");
        Index=j;Parent=p;Seat=seat;Menu=menu;Turn=turn;PublicRoot=root;Original=baseline;Options=options;Cues=cues;
        int n=options.Length+1;
        Arms=new Arm[n,n];
        for(int u=0;u<n;u++)for(int d=0;d<n;d++)Arms[u,d]=new Arm{Group=this,World=u,Side=d};
    }
    internal object Receipt()
    {
        if(Arms.Cast<Arm>().Any(a=>!a.Ended))
            throw new InvalidDataException("unfinished paired terminal ledger");
        return new {index=Index,parent=Parent,seat=Seat,menu=Menu,turn=Turn,public_root=PublicRoot,
                    kind=Options[0].Axis,original=Original,alternative=Options[0].Pick,cues=Cues,
                    portfolio=Portfolio,alternatives=Options.Select(o=>new {kind=o.Axis,first=o.Pick}).ToArray(),
                    trials=Enumerable.Range(0,Arms.GetLength(0)).Select(w=>Enumerable.Range(0,Arms.GetLength(1))
                       .Select(s=>new {dealing=w,side=s,score=Arms[w,s].End,reason=Arms[w,s].Closure,
                                       steps=Arms[w,s].Steps.Select(t=>new[]{t.StepIndex,t.Turn,t.Raw,t.Pick,t.Legal}).ToArray()})
                       .ToArray()).ToArray()};
    }
}
