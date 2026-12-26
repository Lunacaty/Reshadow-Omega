import unittest
import torch
from tools.reshadow_v8.model import ReshadowV8Model,V8ModelConfig
from tools.reshadow_v8.schema import ENTITY_FEAT_DIM,GLOBAL_STATE_DIM,LEGAL_ACTION_FEAT_DIM


class TestInteraction(unittest.TestCase):
    def inputs(self):
        torch.manual_seed(14)
        m=ReshadowV8Model(V8ModelConfig(d_model=24,n_heads=3,interaction_width=32))
        m.eval()
        return (m,torch.randn(3,24),torch.randn(3,5,LEGAL_ACTION_FEAT_DIM),
                torch.randn(3,GLOBAL_STATE_DIM),torch.randn(3,8,ENTITY_FEAT_DIM))

    def test_start_exact_identity(self):
        m,x,l,g,e=self.inputs()
        expected=torch.einsum("bd,bad->ba",m.opening_query(x),m.action_proj(l))/(24**.5)
        actual=m.public_actions(x,l,global_vec=g,entity_feats=e)[0]
        self.assertTrue(torch.equal(actual,expected))
        with self.assertRaises(ValueError):m.public_actions(x,l)

    def test_visible_and_menu_padding_invariance(self):
        m,x,l,g,e=self.inputs()
        p=m.interaction
        torch.nn.init.normal_(p.residual[-1].weight,std=.075)
        s=m.public_actions(x,l,global_vec=g,entity_feats=e)[0]
        l2=torch.cat((l,1000*torch.randn_like(l)),dim=1)
        e2=torch.cat((e,1000*torch.randn_like(e)),dim=1)
        u=m.public_actions(x,l2,torch.arange(10)[None,:].expand(3,-1)>=5,
            global_vec=g,entity_feats=e2,entity_pad_mask=torch.arange(16)[None,:].expand(3,-1)>=8)[0]
        self.assertTrue(torch.allclose(s,u[:,:5],atol=1e-5,rtol=1e-5))
        self.assertTrue((u[:,5:]<-9900).all())

    def test_equivariant_and_context_sensitive(self):
        m,x,l,g,e=self.inputs()
        torch.nn.init.normal_(m.interaction.residual[-1].weight,std=.075)
        e.requires_grad_(True)
        a=m.public_actions(x,l,global_vec=g,entity_feats=e)[0]
        perm=[2,4,0,3,1]
        b=m.public_actions(x,l[:,perm],global_vec=g,entity_feats=e)[0]
        self.assertTrue(torch.allclose(a[:,perm],b,atol=1e-5,rtol=1e-5))
        (a[:,0]-a[:,1]).sum().backward()
        self.assertGreater(float(e.grad.abs().sum()),0.)

