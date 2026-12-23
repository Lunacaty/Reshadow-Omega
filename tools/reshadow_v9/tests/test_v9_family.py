"""Only checks the new public two-stage actor. No game or training."""
import unittest
import torch
from tools.reshadow_v9.family_trial import within_family


class FamilyTest(unittest.TestCase):
    def test_rerank_public_siblings_not_another_kind_or_padding(self):
        l=torch.nn.functional.one_hot(torch.tensor([[0,3,3,1],[1,1,1,7],[8,8,8,0]]),9).float()
        v=torch.tensor([[1,1,1,0],[1,1,1,1],[1,1,0,0]],dtype=torch.bool)
        a=torch.tensor([[1.,4.,2.,-1.],[1.,2.,3.,4.],[1.,0.,-5.,-1.]])
        b=torch.tensor([[9.,0.,3.,99.],[1.,9.,3.,2.],[1.,5.,9.,3.]])
        r=within_family(a,b,l,v)
        self.assertEqual(r.masked_fill(~v,-torch.inf).argmax(-1).tolist(),[2,3,1])
        self.assertTrue(torch.equal(a[1],r[1]))
        self.assertEqual(a[0,2],2)
        perm=torch.tensor([2,3,0,1])
        self.assertTrue(torch.equal(r[:,perm],within_family(a[:,perm],b[:,perm],l[:,perm],v[:,perm])))

    def test_malformed_kind_abstains_and_bad_scores_reject(self):
        l=torch.zeros(1,3,9);v=torch.tensor([[True,True,False]])
        a=torch.tensor([[.1,.2,-100.]])
        b=torch.tensor([[.2,.1,float("nan")]])
        self.assertTrue(torch.equal(within_family(a,b,l,v),a))
        b[0,0]=float("nan")
        self.assertFalse(torch.isfinite(within_family(a,b,l,v)[v]).all())
