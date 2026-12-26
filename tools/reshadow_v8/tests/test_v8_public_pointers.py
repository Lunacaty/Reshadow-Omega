import copy
import unittest

import torch

from tools.reshadow_v8.model import ReshadowV8Model, V8ModelConfig
from tools.reshadow_v8.schema import encode_legal_actions, encode_actor_state,witnessed_pair, LEGAL_ACTION_FEAT_DIM
from tools.reshadow_v8.tests.test_v8_suite import _make_dummy_rule_bank,_make_sample


class DistinctPublicPointers(unittest.TestCase):
    def test_pair_ignores_plan_and_masks_same_and_padding(self):
        m=ReshadowV8Model(V8ModelConfig(d_model=24,n_heads=3,state_layers=1,plan_layers=1))
        a=torch.randn(1,4,LEGAL_ACTION_FEAT_DIM)
        s=torch.randn(1,24)
        op,logits=m.public_actions(s,a,torch.tensor([[False,False,False,True]]))
        self.assertTrue((logits[0].diag()<-9900).all())
        self.assertTrue((logits[0,3]<-9900).all() and (logits[0,:,3]<-9900).all())
        self.assertTrue((logits[0,0,1:3]>-9900).all())
        self.assertEqual(op.shape,(1,4))

    def test_unknown_and_post_root_pointer_masked(self):
        s=_make_sample()
        s.comparison_kind="whole_plan"
        s.full_plan_completed=s.exec_label_valid=True
        s.used_fallback=False
        s.status="verified"
        s.chosen=0
        s.legal_set=[dict(kind="playcard",subject_entity_id=5),dict(kind="endturn")]
        s.exec_trace=[dict(player_id=s.actor_state.get("actor"),plan_id=s.plan_graph.get("plan_id"),engine_accepted=True,
                           legal_before=copy.deepcopy(s.legal_set),chosen_legal_index=i) for i in range(2)]
        self.assertEqual(witnessed_pair(s),(0,1))
        s.exec_trace[1]["legal_before"][1]["subject_entity_id"]=11
        self.assertEqual(witnessed_pair(s),(-1,-1))
        s.status="unknown"
        self.assertEqual(witnessed_pair(s),(-1,-1))

    def test_ids_never_enter_visible_entity_features(self):
        bank=_make_dummy_rule_bank()
        state={"visible_entities":[dict(entity_id=2,entry_serial=7,zone="hand",is_self=True,card_id=101)]}
        xs=encode_actor_state(state,bank)[1]
        a=encode_legal_actions([dict(kind="playcard",subject_entity_id=2,subject_card_id=101)],state,bank)
        state["visible_entities"][0].update(entity_id=88,entry_serial=101)
        ys=encode_actor_state(state,bank)[1]
        b=encode_legal_actions([dict(kind="playcard",subject_entity_id=88,subject_card_id=101)],state,bank)
        self.assertTrue(torch.equal(xs,ys) and torch.equal(a,b))
        self.assertTrue((xs[0,20:]!=0).any())

    def test_visible_target_and_material_semantics(self):
        st={"visible_entities":[dict(entity_id=10,zone="board",attack=2),dict(entity_id=11,zone="board",attack=7)]}
        x=encode_legal_actions([dict(kind="attack",target_entity_id=10),dict(kind="attack",target_entity_id=11),
                          dict(kind="fusecards",material_entity_ids=[10]),dict(kind="fusecards",material_entity_ids=[11])],st)
        self.assertFalse(torch.equal(x[0,16:],x[1,16:]))
        self.assertFalse(torch.equal(x[2,16:],x[3,16:]))


if __name__=="__main__":
    unittest.main()

