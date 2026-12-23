"""Counterfactual credit boundaries; no optimizer or game."""
from types import SimpleNamespace as Row
from ..trace_trial import sweep,joint

def reject(f):
    try:f()
    except ValueError:return
    raise AssertionError("invalid trace was accepted")

def run():
    assert sweep([(0,0),(1,0)],.75)==[.75,1.]
    assert sweep([(1,1),(0,1)],.75)==[.25,0.]
    assert sweep([(0.,1.),(1.,0.)],.75)==[.75,1.]
    assert sweep([(1.,0.),(0.,1.),(.5,0.)],0)==[1.,0.,.5]
    assert sweep([(1.,0.),(0.,1.),(.5,0.)],1)==[.5,.5,.5]
    reject(lambda:sweep([(1,0),(0,0)],.75))
    reject(lambda:sweep([(float("nan"),1)],.75))
    rows=[Row(training_eligible=True,parent_id=2_000_000,visible_row=i,old_logits=[0.,1.],
              version=2,is_handoff=True,a=0,b=1,arm_role=0,legal=[1,2],k=i+1,turn=3+i,za=float(i),zb=0.)for i in range(2)]
    m=dict(parent=[0,0],visible_row=[0,1],baseline_role=[2,3],proposal_role=[3,1])
    schedule=[dict(at=[1,2],turns=[3,4],shared=[])]
    out,stats=joint(rows,m,set(),schedule,.75)
    assert rows[0].za==0 and rows[0].parent_id==2_000_000 and out[0].za==.75 and out[0].zb==0 and stats["later_plus"]==1
    reject(lambda:joint(rows,m,{0},schedule,.75))
    reject(lambda:joint(rows,{**m,"baseline_role":[2,4]},set(),schedule,.75))
    print("trace contract OK")
if __name__=="__main__":run()
