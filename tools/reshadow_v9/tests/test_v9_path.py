import unittest
import torch
import numpy as np
from tools.reshadow_v9.path_policy import route_edges,score_features,design


class TestPath(unittest.TestCase):
    def test_same_public_prefix_cancels(self):
        rows=[(1,0,101,0,0,2,2),(2,0,101,0,1,4,1),(3,2,102,101,0,2,2),
              (4,0,101,0,0,1,1),(5,0,101,0,1,2,0),(6,3,103,101,0,1,1),(7,1,101,0,0,2,2)]
        bound=dict(route_edges(rows,[(2,4,1),(5,2,0)]))
        self.assertNotIn(1,bound)
        self.assertEqual(bound[2],[(0,1),(1,4),(2,4)])
        self.assertEqual(bound[4],[(1,None),(2,None)])
        self.assertEqual(bound[5],[(1,0),(2,2)])
        self.assertEqual(bound[6],[(1,None)])
        self.assertEqual(bound[7],[(2,None)])
        rows[2]=(3,2,102,102,0,2,2)
        with self.assertRaises(ValueError):list(route_edges(rows,[(2,4,1),(5,2,0)]))

    def test_no_grade_on_common_prefix(self):
        x,y,w,p=design({0:[0.,1.,0.]},{0:np.array([[1.],[20.],[22.]])},
                       {0:np.array([1,3,3])},{0:np.array([0,2])})
        np.testing.assert_allclose(x[:,0],[10.5,9.5,2/np.sqrt(2)])
        np.testing.assert_allclose(y,[0.,1.,-1.])
        np.testing.assert_allclose(w,[.5,.25,.25])

    def test_action_score_chain_rule(self):
        h=torch.arange(36,dtype=torch.double).reshape(2,3,6)/10
        valid=torch.tensor([[1,1,0],[1,1,1]],dtype=torch.bool)
        p=torch.tensor([.1,.4,-.2,-.1,.2,.22],dtype=torch.double)
        r=h@p
        cap=.5
        # Directional finite difference for two realized choices, no optimizer.
        v=torch.arange(6,dtype=torch.double)/6
        def evaluate(w):
            out=cap*((h@w)/cap).tanh()
            return out.masked_fill(~valid,-torch.inf).log_softmax(-1)
        direction=score_features(h,r,valid,cap)@v
        eps=1.e-6
        actual=(evaluate(p+eps*v)-evaluate(p-eps*v))/(2*eps)
        torch.testing.assert_close(direction[valid],actual[valid],atol=1.e-8,rtol=1.e-7)
