"""Structural witness tests (no engine replay, no card fixtures)."""
from ..plan_witness import paths

def row(t, move="EndTurn",src=0,hand=(),field=(),after=(),board=(),mats=None,choice=None,
        foe=20,end=20,raw=0,pick=0,epoch=0,new_epoch=0):
    return dict(b=dict(turn=t,epoch=epoch,raw=raw,pick=pick,move=move,src=src,pp=5,foe=foe,
                       hand=hand,field=field,mats=mats,choice=choice),
                next=after,field=board,epoch=new_epoch,pp=4,foe=end)

def main():
    seq=[row(0,"Mulligan"),
         row(1,"PlayCard",1,hand=[1,4,1],after=[2,5,1,3,6,1],raw=2),
         row(2,"FuseCards",3,hand=[2,5,1,3,6,1],after=[3,7,1],mats=[2]),
         row(3,"SelectTarget",hand=[3,7,1],after=[3,7,1],board=[9,7,1,1],choice=[3]),
         row(4,"Attack",9,hand=[3,7,1],after=[3,7,1],field=[9,7,1,1],board=[9,7,1,1],foe=3,end=-1)]
    result={r["kind"]:r for r in paths(seq)}
    assert sorted(result["conversion"]["edges"])==[[1,2,2,"material",1],[1,2,3,"host",1]]
    assert result["copy-with-original"]["span"]==2
    assert result["terminal-pressure"]["steps"]==[1,2,3,4]
    seq[3]["b"]["choice"]=[]
    result={r["kind"]:r for r in paths(seq)}
    assert "copy-with-original" not in result and result["terminal-pressure"]["steps"]==[3,4]
    # Same face acquired in a later turn is not the same bound resource.
    seq[4]["b"]["field"]=[10,7,1,1]
    seq[4]["b"]["src"]=10
    result={r["kind"]:r for r in paths(seq)}
    assert "terminal-pressure" not in result
    print("bound DAG: consumption, copy-preservation, lineage, new instance rejection")
if __name__=="__main__":main()
