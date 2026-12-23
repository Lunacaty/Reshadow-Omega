"""The clock, parent weighting and visibility-only line must not silently drift."""
from ..signal_trial import align,summarize


def run():
    c={"ladder_rows":[dict(at=[2,3],turns=[2,4],shared=[])]}
    results=[dict(parent=0,role=r,score=z)for r,z in [(0,1),(2,0),(3,0)]]
    links=[[11,0,0,2,1,2,2,1,2,0],[19,0,0,2,1,4,3,1,3,4]]
    good=align(c,results,links,{0},"reserve")
    assert [(t["one"],t["full"],t["later"])for t in good]==[(0,1,True),(1,1,False)]
    for res,idx in [(results[:-1],links),(results+results[:1],links),(results,links[::-1]),
                    (results,links[:1]),(results,links+links)]:
        try:align(c,res,idx,{0},"reserve")
        except ValueError:continue
        raise AssertionError("incompatible fork edges accepted")
    c["order_rows"]=[dict(changed=1,hold_changes=1)]
    assert [t["kind"]for t in align(c,results,links,{0},"release")]==["order","wait"]
    for t in good:t.update(alias=False,reference=(-1,"b",.5),live=(1,"a",.5))
    good.append({**good[0],"p":1,"live":(-3,"b",.5)})
    summary=summarize(good,["reference","live"])["reserve"]
    full=summary["contrast"]["full"]["live"]
    assert full["roots"]==2 and full["n"]==3 and full["right"]==2 and full["avg"]==0
    assert summary["contrast"]["one"]["live"]["n"]==1
    print("signal contract OK")


if __name__=="__main__":run()
