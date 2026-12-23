using ShadowverseFan.KernelV3.Battle;

namespace ShadowverseFan.DeckSearch.V8;

// Independent factorial intervention (training roots only). All four arms
// change the same first move. One factor is protection of up to two
// objects. The other is the quality of the common continuation after the
// release date. Nothing depends on a deck name, card name or target HP.
internal sealed partial class V8TerminalNavigator
{
    internal bool Settlement;
    private Claim _otherAsset;
    private int _moment=-1,_protectedSecond,_both,_rightSpent=-1,_newProbes,_provenProgram,
        _settleIssued,_settleProof,_settleFound,_settleNodes,_settlePaths,_boundAt=-1;
    private bool _otherGone;
    internal object SettlementAudit=>!Settlement?null:new{
        bound=_boundAt,second=_protectedSecond,both=_both,spent=_rightSpent,
        probed=_newProbes,discovered=_settleFound,accepted=_provenProgram,proof=_settleProof,
        issued=_settleIssued,nodes=_settleNodes,paths=_settlePaths
    };
    private int Joint(V8Wave.Lane l,int selected,int backup,int own)
    {
        if(Panel<2 || _resourceGone || own>=_panelTurn+2)return -1;
        var extra=_otherAsset;
        if(extra.Id!=0 && !Present(l,extra))_otherGone=true;
        if(_otherGone)extra=default;
        // Bind the second line only when the *current* policy would
        // spend it. Its identity need not be known when the pair starts.
        if(_otherAsset.Id==0)
            foreach(var x in l.Runner.State.Players[_seat].Hand)
            {
                var c=new Claim(x.EntityId,x.Def.CardId);
                if(c.Id!=_target.Id && Uses(l.Legal[selected],c)){extra=c;break;}
            }
        bool a=Uses(l.Legal[selected],_target);
        bool b=extra.Id!=0 && Uses(l.Legal[selected],extra);
        if(!a && !b)return -1;
        bool Allowed(int i)=>!Uses(l.Legal[i],_target) && !Uses(l.Legal[i],extra);
        int other=Allowed(backup)?backup:-1;
        if(other<0)
        {
            int n=l.Actions.Count;
            Span<float> rank=n<=128?stackalloc float[n]:new float[n];
            TimePolicy.Choose(Encode(l),Math.Max(1,l.View.VisibleEntities.Count),n,default,rank,out _,out _);
            for(int j=0;j<n;j++)if(Allowed(j) && (other<0 || rank[j]>rank[other]))other=j;
        }
        if(other<0)return -1;
        if(_otherAsset.Id==0 && extra.Id!=0){_otherAsset=extra;_boundAt=own;}
        if(b)_protectedSecond++;
        if(a && b)_both++;
        _lastSkip=own;_panelExtras++;if(own>_panelTurn)_renewedExtra++;
        Pick=other;_planned=true;return other;
    }
    private void Settle(V8Wave.Lane l)
    {
        if(!Settlement || Panel%2==0 || Pick>=0 || _panelStep<0 ||
           l.P!=null || l.Actor!=_seat || l.Runner.ActivePlayer!=_seat ||
           l.Actions.Count<2 || _moment==_turn || _newProbes>=2)return;
        int horizon=l.Runner.State.PlayerTurnNumber(_seat)-_panelTurn;
        if(horizon<2 || horizon>3)return;
        _moment=_turn;_newProbes++;
        // Unconditioned on the existing model's estimate of a finish.
        int root=V8Seeds.Mix(_key,_turn,99029);
        int nodes=_adaptNodes,paths=_adaptPaths;
        var program=Explore(l,root,_budget*2,2) ?? Explore(l,V8Seeds.Mix(root,10189),_budget*2,3);
        if(program!=null)
        {
            _settleFound++;
            int saved=_adaptChecked,key=V8Seeds.Mix(root,92357),won=0;
            for(int j=0;j<3;j++)
                if(Validate(l,program,key,V8Seeds.Mix(root,92377,j),out _))won++;
            _adaptChecked=saved;_settleProof+=won;
            if(won==3)
            {
                _provenProgram++;
                _liveContinuation=new(program,key);
                if(ContinueAdaptive(l))_settleIssued++;
            }
        }
        _settleNodes+=_adaptNodes-nodes;_settlePaths+=_adaptPaths-paths;
    }
}
