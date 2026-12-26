import copy
import hashlib
import unittest
from unittest.mock import patch
import torch
from . import v107_step06 as s

def fake_node(source="a",frame="f",result="closed_no_cancel"):
    e=dict(source=source,frame=frame,result=result,excluded_cancel=0,
           verified_options=[0] if result!="rescued" else [0,1],
           no_win_without_cancel=[1] if result=="closed_no_cancel" else [],stage="return")
    return s.Node(e,torch.arange(6,dtype=torch.float32).reshape(3,2),torch.tensor([0.,1.,2.]),
                  0,1,"Main","test",{})
class Step06Tests(unittest.TestCase):
    def test_alt_preserves_both(self):
        z=torch.tensor([3.,-2.,1.])
        self.assertAlmostEqual(float(s.alt_loss(z,[0,1])),float(s.alt_loss(z[[1,0,2]],[0,1])),places=6)
    def test_rank_third_gradient(self):
        z=torch.tensor([0.,2.,50.],requires_grad=True)
        s.ranking_loss(z,0,1).backward()
        self.assertEqual(float(z.grad[2]),0.)
        self.assertLess(float(z.grad[0]),0.)
        self.assertGreater(float(z.grad[1]),0.)
    def test_unresolved_never_loss(self):
        ns=[fake_node("a","f1","closed_no_cancel"),fake_node("a","f2","chance_unresolved"),
            fake_node("b","f3","rescued"),fake_node("b","f4","same"),fake_node("c","f5","budget_unresolved")]
        selected,x,w=s.pack(ns)
        self.assertEqual([n.e["frame"] for n in selected],["f1","f3","f4"])
        self.assertEqual(len(x),9)
        self.assertEqual(w,[1.,1.,1.])
    def test_group_source_weight(self):
        ns=[fake_node("a","f1"),fake_node("a","f2"),fake_node("b","f3")]
        selected,x,w=s.pack(ns)
        self.assertEqual(w,[.25,.25,.5])
        self.assertEqual(s.mean_game([("a",1.),("a",3.),("b",10.)]),6.)
    def test_fold_source_group_and_digest(self):
        ns=[fake_node("first","f1","same"),fake_node("first","f2","same"),fake_node("second","f3","same")]
        keys=sorted(["first","second"],key=lambda x:(hashlib.sha256(("10706|"+x).encode()).hexdigest(),x))
        dig=hashlib.sha256(("\n".join(keys)+"\n").encode()).hexdigest()
        exp=[(1,0,0,0,0,2 if keys[f]=="first" else 1) if f<2 else (0,0,0,0,0,0) for f in range(5)]
        with patch.object(s,"EXPECTED_FOLDS",exp),patch.object(s,"DIGEST",dig):
            r=s.make_folds(ns)
        self.assertNotEqual(r["source_to_fold"]["first"],r["source_to_fold"]["second"])
        self.assertEqual(r["source_to_fold"]["first"],keys.index("first"))
    def test_absolute_index_binding(self):
        row=dict(width=2,pick=0,hash="validhash",step="Main",action="test",nativeMove=0)
        c=dict(ordinal=1,arT0=1,ar=[dict(row,width=1),dict(row,width=1),row],moves=[dict(action="test")])
        x=torch.ones(2,2);z=torch.tensor([0.,1.])
        p=dict(rows=[(x,z,{0},"Main","test")])
        mp=s.eligible_map(c,p)
        self.assertEqual(set(mp),{2})
        e=dict(arIndex=1)
        with self.assertRaises(s.Blocked):
            s.match_node(e,dict(arIndex=1),c,mp,{"arIndex":"1"})
        with self.assertRaises(s.Blocked):
            s.eligible_map(c,dict(rows=[(x,z,{1},"Main","test")]))
    def test_unknown_not_correction(self):
        n=fake_node()
        self.assertEqual(s.correction(n.e,2),"unknown")
        self.assertEqual(s.correction(n.e,1),"old_wrong")
        self.assertEqual(s.correction(n.e,0),"corrected")
if __name__=="__main__":unittest.main()
