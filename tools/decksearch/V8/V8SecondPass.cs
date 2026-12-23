namespace ShadowverseFan.DeckSearch.V8;

// R73. Retain both the first assay and the prespecified second opinion.
// Charged once per nominee, never swap to a different arm or keep drawing
// worlds until a favourable vote appears. Both sides of both branches get
// the same bounded public continuation solver and common initial random bits.
internal sealed partial class V8TerminalNavigator
{
    internal bool SecondPass;
    private bool _checkingMargin;
    private int _mPlus,_mMinus,_mMissing,_mPlainPlus,_mPlainMinus,_mPlainMissing,
        _mixed,_narrow,_mJoint,_mApprovedWins;
    private List<int[]> _marks;
    internal object MarginStats=>!SecondPass?null:new
    {
        positive=_mPlus,negative=_mMinus,unknown=_mMissing,by_one=_narrow,
        mixed=_mixed,plain_good=_mPlainPlus,plain_bad=_mPlainMinus,
        plain_unknown=_mPlainMissing,wait_questions=_mJoint,approved_votes=_mApprovedWins
    };
    internal List<int[]> MarginRecords=>_marks;
    private bool SecondOpinion(V8Wave.Lane l,int seed,Experiment current,Move initial,
        Experiment proposed,Move option,int good,int bad,bool isolate,out int votes)
    {
        votes=0;
        if(!SecondPass || !((good==1 && bad==0) || (good>=2 && bad==1)))return false;
        _relevant++;
        if(_contractCalls>=2){_narrowed++;return false;}
        _contractCalls++;if(isolate)_mJoint++;
        if(bad==1)_mixed++;else _narrow++;
        int before=_tRolls;
        int ups=0,down=0,absent=0,margin=0,plainUp=0,plainDown=0,plainMissing=0;
        int[] log=Experiments!=null?new int[16]:null;
        _checkingMargin=true;
        try
        {
            for(int j=0;j<4;j++)
            {
                var deal=V8Prospect.Project(l.Runner,_seat,_pool,V8Seeds.Mix(seed,256579,j));
                int stream=V8Seeds.Mix(seed,256583,j);
                int a=FinishTrial(deal,stream,proposed,option,j);
                int b=FinishTrial(deal,stream,current,initial,j);
                int c=-2;
                if(isolate)
                {
                    c=FinishTrial(deal,stream,new(proposed.Index,default,0),option,j);
                    if(c<0 || a<0)plainMissing++;
                    else if(a>c)plainUp++;
                    else if(a<c)plainDown++;
                }
                if(log!=null){log[4+j*3]=a;log[5+j*3]=b;log[6+j*3]=c;}
                if(a<0 || b<0){absent++;continue;}
                if(a>b)ups++;
                if(a<b)down++;
                margin+=a-b;
            }
        }
        finally
        {
            _checkingMargin=false;
            _extraInference+=_tRolls-before;
        }
        _mPlus+=ups;_mMinus+=down;_mMissing+=absent;
        _mPlainPlus+=plainUp;_mPlainMinus+=plainDown;_mPlainMissing+=plainMissing;
        bool pass=absent==0 && down==0 && ups>=2 && margin>=4 &&
            (!isolate || (plainDown==0 && plainUp>0 && plainMissing==0));
        if(log!=null)
        {
            log[0]=Experiments.Count+1;log[1]=l.Main;log[2]=isolate?1:0;log[3]=pass?1:0;
            (_marks??=new()).Add(log);
        }
        if(!pass)return false;
        votes=ups;_mApprovedWins+=ups;
        _extraApproved++;
        if(_extraFirst<0){_extraFirst=l.Main;_extraOnset=l.Runner.State.PlayerTurnNumber(_seat);}
        if(isolate)_extraReserved++;
        return true;
    }
}
