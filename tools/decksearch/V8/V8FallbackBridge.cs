namespace ShadowverseFan.DeckSearch.V8;

// Re-open a previously unclaimed decision, not a commitment. Both seats
// run the complete R65 first. A tactical answer or a verified commitment
// pre-empts this proposal (including a conflicting old reservation).
internal sealed partial class V8TerminalNavigator
{
    internal bool FallbackBridge;
    private int _fallbackAsked, _fallbackChanged, _fallbackRenewed, _fallbackHeld, _fallbackReviewed;
    private int _fallbackChecked,_fallbackWorlds,_fallbackDropped;
    internal object FallbackStats=>!FallbackBridge?null:new {
        queries=_fallbackAsked,changed=_fallbackChanged,continued=_fallbackRenewed,
        held=_fallbackHeld,reviewed=_fallbackReviewed,opportunities=_fallbackChecked,
        branches=_fallbackWorlds,dropped=_fallbackDropped,
        reply_windows=_raceTurns,reply_probes=_raceProbes,reply_paths=_racePaths,
        reply_witnesses=_raceWitnesses,reply_drift=_raceDrift
    };
    internal int Fallback(V8Wave.Lane l,int direct,int second,int prior,out int trace)
    {
        trace=0;
        if(!FallbackBridge || ChoiceProof==null || _budget!=12)
            throw new InvalidDataException("Mismatched rescue controller");
        if(prior>=0 || _defer.Id!=0 || Pick>=0)
        {
            if(_patientItem.Id!=0){_patientItem=default;_fallbackDropped++;}
            return prior;
        }
        _fallbackChecked++;
        // Every question compares a real legal action with alternatives,
        // across two discovery worlds and two fresh veto worlds. The
        // future solver is deliberately small. Current play still has
        // the full, identical 12-prefix budget on both seats.
        int output=PatientBridge(l,direct,second,out trace);
        if(trace==0)return output;
        var proof=ChoiceProof[^1];
        if(proof[9]==1)_fallbackRenewed++;
        else
        {
            _fallbackAsked++;
            if(proof[9]==2)_fallbackReviewed++;
            if(output>=0 && proof[8]>=0 && proof[3]==proof[6]-1)_fallbackHeld++;
            for(int i=0;i<proof[6];i++)for(int w=0;w<4;w++)
                if(proof[14+6*i+w]>-3)_fallbackWorlds++;
        }
        if(output>=0)
        {
            if(output==direct)throw new InvalidDataException("Duplicate rescue");
            _fallbackChanged++; Remember(l,direct,output);
        }
        return output;
    }
}
