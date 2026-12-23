using ShadowverseFan.KernelV3.Battle;
using ShadowverseFan.KernelV3.Core;
using ShadowverseFan.KernelV3.Vm;

namespace ShadowverseFan.DeckSearch.V8;

// R92, training only. From a genuine current menu, assign every
// nominated first action an identical continuation budget and projection
// stream. Hand back AT MOST ONE physical move over the whole match.
// Proof lengths are observer labels only. Zero = no proof at this cost,
// never evidence that a win was impossible. -1 = untested alternative.
internal sealed partial class V8TerminalNavigator
{
    internal List<int[]> ChoiceProof;
    private int _proofTurn=-1,_proofSlots;
    private bool _borrowed;
    internal void ClearBorrow(){Pick=-1;}
    // R96: the neural proposal is already committed. The solver has no
    // influence on this game. Use the same random projection stream for
    // both prefixes, then measure the unassisted continuation of each in
    // its own game. Probe other choices as extra supervision only.
    internal int AuditNomination(V8Wave.Lane l,int direct,int alternate,out int trace)
    {
        trace=0;
        int n=l.Actions.Count;
        if(ChoiceProof==null || l.PerspectiveSlot!=0 || l.Actor!=_seat || (uint)direct>=(uint)n ||
           (uint)alternate>=(uint)n || direct==alternate || Pick>=0)
            throw new InvalidDataException("Unpaired student nomination");
        if(_borrowed || l.P!=null || l.Runner.Phase!=MatchPhase.Playing ||
           l.Runner.ActivePlayer!=_seat || l.Runner.IsWaitingForInput)return -1;
        _turn=l.Runner.TurnNumber;
        _borrowed=true;
        Pick=alternate;
        int seed=V8Seeds.Mix(_key,_turn,l.Main,96511);
        var others=Enumerable.Range(0,n).Where(a=>a!=direct && a!=alternate).ToArray();
        new Random(V8Seeds.Mix(seed,96521)).Shuffle(others.AsSpan());
        var options=others.Take(10).Prepend(alternate).Prepend(direct).ToArray();
        var leads=new Move[options.Length];
        int e=Math.Max(1,l.View.VisibleEntities.Count);
        var visible=Encode(l);
        for(int k=0;k<options.Length;k++)leads[k]=new(options[k],Mark(visible,e,options[k]));
        var row=new int[8+n];Array.Fill(row,-1);
        row[0]=l.Main;row[1]=l.View.TurnNumber;row[2]=direct;row[3]=alternate;
        row[4]=0;row[5]=Pick;row[6]=leads.Length;row[7]=n;
        foreach(var lead in leads)
        {
            var path=Solve(l,seed,lead);
            if(path!=null && path[0]!=lead)throw new InvalidDataException("Nomination bypassed");
            row[8+lead.Number]=path?.Length??0;
            if(path!=null)row[4]++;
        }
        ChoiceProof.Add(row);
        trace=ChoiceProof.Count;
        return Pick;
    }
    internal int BorrowOne(V8Wave.Lane l,int direct,out int trace)
    {
        trace=0;
        if(ChoiceProof==null || l.PerspectiveSlot!=0 || l.Actor!=_seat || (uint)direct>=l.Actions.Count || Pick>=0)
            throw new InvalidDataException("Unpaired forced-action certificate");
        if(_borrowed || ChoiceProof.Count>=7 || l.P!=null || l.Runner.Phase!=MatchPhase.Playing ||
           l.Runner.ActivePlayer!=_seat || l.Actions.Count<2 || l.Runner.IsWaitingForInput)return -1;
        _turn=l.Runner.TurnNumber;
        if(_proofTurn!=_turn){_proofTurn=_turn;_proofSlots=0;}
        if(_proofSlots>=3)return -1;
        int seed=V8Seeds.Mix(_key,_turn,l.Main,91811);
        int e=Math.Max(1,l.View.VisibleEntities.Count),n=l.Actions.Count;
        var observed=Encode(l);
        float p=TimePolicy.CloseNow(observed,e,n);
        if(p<.020f && seed%53!=0)return -1;
        _proofSlots++;
        // Store all root marks before opening any clone: Encode uses
        // thread-local scratch storage shared across branches.
        var starts=new Move[n];
        for(int i=0;i<n;i++)starts[i]=new(i,Mark(observed,e,i));
        var permitted=Enumerable.Range(0,n).Where(j=>j!=direct).ToArray();
        new Random(V8Seeds.Mix(seed,20297)).Shuffle(permitted.AsSpan());
        var answers=new int[8+n];Array.Fill(answers,-1);
        int probed=0,best=-1;
        Move[] nominee=null;
        foreach(int j in permitted.Take(11).Prepend(direct))
        {
            probed++;
            var program=Solve(l,V8Seeds.Mix(seed,91813),starts[j]);
            answers[8+j]=program?.Length??0;
            if(program==null)continue;
            if(program[0]!=starts[j])throw new InvalidDataException("Lead not executed");
            if(nominee==null || (best!=direct && program.Length<nominee.Length))
                {best=j;nominee=program;}
        }
        // Candidate selection is finished. Require three additional deals
        // to support this exact prefix; no runner-up after a rejection.
        int checks=0;
        if(best>=0 && best!=direct)
        {
            for(int w=0;w<3;w++)
                if(Replay(l,V8Seeds.Mix(seed,91823,w),nominee))checks++;
            if(checks==3){_borrowed=true;Pick=best;}
        }
        answers[0]=l.Main;answers[1]=l.View.TurnNumber;answers[2]=direct;answers[3]=best;
        answers[4]=checks;answers[5]=Pick;answers[6]=probed;answers[7]=n;
        ChoiceProof.Add(answers);
        trace=ChoiceProof.Count;
        return Pick;
    }
}
