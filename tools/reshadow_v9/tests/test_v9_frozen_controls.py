"""V9: simulate crossed receipts and malformed states without any optimizer step."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json
import sys

import numpy as np
import torch

from tools.reshadow_v9 import train_v9 as t
from tools.reshadow_v9.wave_client import _pin_engine, run_v9_wave
from tools.reshadow_v9.acceptance import _matched_fusions, report


def rejects(call, text):
    try:
        call()
    except ValueError as exc:
        assert text in str(exc), exc
    else:
        raise AssertionError("did not reject " + text)


def model():
    return t.ReshadowV9Model(t.V9ModelConfig(
        rule_dim=16, state_dim=16, state_layers=1, rule_layers=1,
        dropout=0., rule_format="tree-v1")).eval()


def test_invalid_state(directory=None):
    a,b=model(),model()
    before=t.weights_sha256(b)
    oa=torch.optim.AdamW(a.parameters(),lr=.001)
    ob=torch.optim.AdamW(b.parameters(),lr=.001)
    p=next(a.parameters())
    oa.state[p]=dict(step=torch.tensor(3.),exp_avg=torch.zeros_like(p),exp_avg_sq=torch.ones_like(p))
    with TemporaryDirectory(dir=directory,prefix="ck-test-") as tmp:
        path=Path(tmp)/"good.pt"
        bad=Path(tmp)/"bad.pt"
        t._save_checkpoint(path,a,oa,{})
        for fault, why in (("truncated","tensor set"),("dtype","dtype"),("nan","non-finite"),
                           ("negative","moments"),("moment","moments"),("step","step"),
                           ("lr","optimizer scalar"),("order","parameter IDs")):
            state=torch.load(path,map_location="cpu",weights_only=True)
            weights=state["state_dict"]
            moments=state["optimizer"]["state"][0]
            if fault=="truncated": weights.pop(next(reversed(weights)))
            if fault=="dtype": weights[next(iter(weights))]=next(iter(weights.values())).half()
            if fault=="nan": next(iter(weights.values())).fill_(float("nan"))
            if fault=="negative": moments["exp_avg_sq"].fill_(-1.)
            if fault=="moment": moments["exp_avg"].fill_(float("inf"))
            if fault=="step": moments["step"].fill_(-3.)
            if fault=="lr": state["optimizer"]["param_groups"][0]["lr"]=float("nan")
            if fault=="order": state["optimizer"]["param_groups"][0]["params"].reverse()
            torch.save(state,bad)
            rejects(lambda:t.load_checkpoint(bad,"cpu",b,ob),why)
            assert before==t.weights_sha256(b) and not ob.state
        # A caller can supply an already bound model. Assert the deserialization
        # device even on a host without CUDA; do not allocate or train on a GPU.
        with patch.object(torch, "load", wraps=torch.load) as reader:
            t.load_checkpoint(path,"cuda:0",b,ob)
        assert reader.call_args.kwargs == {"map_location":"cpu", "weights_only":True}
        assert t.weights_sha256(b)==t.weights_sha256(a) and ob.state
        assert len(ob.state)==1 and next(iter(ob.state.values()))["step"].device.type=="cpu"
        oa.state[p]["exp_avg_sq"].fill_(-1.)
        rejects(lambda:t._save_checkpoint(path,a,oa,{}),"moments")
        t.load_checkpoint(path,"cpu",b,ob)


def test_menu_budget():
    rows=[SimpleNamespace(parent_id=0,is_handoff=i==0,legal=np.zeros((n,0)))
          for i,n in enumerate((2296,23))]
    for cap,size in [(3000,1),(4592,2),(32,1)]:
        groups=t._build_balanced_pair_value_batches(rows,4,cap,np.random.default_rng(0),"C")
        assert len(groups)==1 and len(groups[0])==size and groups[0][0] is rows[0]
    assert len(rows[0].legal)==2296


def test_fusion_identity():
    def arm(choice, key="A", options=(0,1,2)):
        point=dict(prefix=key*64, options=list(options), turn=4, selected=choice)
        return dict(mechanism=dict(multi_choices=[point]))
    assert _matched_fusions(arm(0),arm(2))==(1,(0,2))
    assert _matched_fusions(arm(0),arm(1,"B"))==(0,None)
    assert _matched_fusions(arm(0),arm(0))==(1,None)
    rejects(lambda:_matched_fusions(arm(0),arm(2,options=(1,2))),"artifact menu")


def probe_campaign(root):
    # Real --phase diag71 and a random checkpoint. No optimizer or wall-time claims.
    target=root/"campaign"
    start=root/"untrained.pt"
    if target.exists() or start.exists():
        raise FileExistsError("use a new scratch path")
    t._save_checkpoint(start,model(),None,{})
    cli=["train_v9","--phase","diag71","--out",str(target),"--device","cpu",
         "--init-checkpoint",str(start),"--decksearch-cmd",f'dotnet "{root / "bin/DeckSearch.dll"}"',
         "--workers","1","--lanes","2","--k-schedule","1","--diag-parents","1",
         "--max-action-budget","512","--solver-budget","0","--roster-dir","game/build/decks"]
    with patch.object(sys,"argv",cli), patch.object(t,"train_epoch_on_samples",side_effect=AssertionError("no training")):
        t.run_campaign(t.parse_args())
        path=target/"diag71/summary.json"
        current=json.loads(path.read_text(encoding="utf-8"))
        def rerun(): t.run_campaign(t.parse_args())
        with patch.object(t,"run_v9_wave",side_effect=AssertionError("do not replay for resume")):
            rerun()
            wrong=dict(current,cross_turn_gate={"proceed":True})
            original=Path.read_text
            def mutated(use):
                def alternate(self,*args,**kwargs):
                    return json.dumps(use) if self==path else original(self,*args,**kwargs)
                with patch.object(Path,"read_text",alternate):
                    rerun()
            rejects(lambda:mutated(wrong),"diagnostic outcome")
            rejects(lambda:mutated(dict(cross_turn_gate={"proceed":True})),"unbound diagnostic")
            protocol=target/"diag71/four_cell/protocol.json"
            data=json.loads(protocol.read_text(encoding="utf-8-sig"))
            rejects(lambda:_pin_engine(target/"runtime_v9.json",dict(data,rule_tree_sha256="0"*64)),"runtime rules")
    print("diag71: reused genuine receipt; refused old approval, edited gate and rule drift")


def probe_acceptance(root):
    net=model()
    def run(name,mode="natural",lanes=2,split="eval",**options):
        with torch.inference_mode():
            return run_v9_wave(["dotnet",str(root/"bin/DeckSearch.dll")],root/"deals"/name,
                net,"cpu",mode=mode,split=split,count=2,workers=1,lanes=lanes,seed=1924812509,
                solver_budget=0,step_limit=2,k_schedule="1",max_turn_span=0,
                roster_dir="game/build/decks",record_natural_steps=split=="train",**options)[0]
    if (root/"deals").exists():
        raise FileExistsError("use a new scratch path")
    x,y,z=run("left"),run("right",lanes=1),run("exit","exit_curve")
    assert x.cost["openings_sha256"]==y.cost["openings_sha256"]==z.cost["openings_sha256"]
    def pair(other=y): return report([x,other],2,1924812509,allow_partial_grid=True)
    assert pair()["all_grid"]["unknown"]==2 and pair()["all_grid"]["paired_change"] is None
    rejects(lambda:report([x,y],2,1924812509),"9,408")
    rejects(lambda:pair(z),"conditions")
    rejects(lambda:run("held","handoff",split="val"),"evaluation")
    original=Path.read_text
    for key,val,why in (("opening_sha256","B"*64,"commitment"),("score",.5,"outcome"),
                        ("first",1,"grid"),("role",4,"outcome")):
        def modified(self,*args,**kwargs):
            raw=original(self,*args,**kwargs)
            if self==y.out_dir/"isolated_arms.json":
                data=json.loads(raw)
                data["rows"][0][key]=val
                return json.dumps(data)
            return raw
        with patch.object(Path,"read_text",modified): rejects(pair,why)
    print("paired pre-mulligan deals: 3 matched schedules; 4 mismatched controls rejected")


def test_requested_device():
    # Target the CLI before any model/file creation. Never touch the real GPU.
    cli=["train_v9","--out","unreachable","--decksearch-cmd","not-called"]
    with patch.object(sys,"argv",cli),patch.object(torch.cuda,"is_available",return_value=False), \
            patch.object(t,"Path",side_effect=AssertionError("opened a campaign before checking CUDA")):
        rejects(lambda:t.run_campaign(t.parse_args()),"implicit CPU fallback")
    args=SimpleNamespace(device="cpu",amp_bf16=False)
    assert str(t._campaign_device(args))=="cpu"
    args.amp_bf16=True
    rejects(lambda:t._campaign_device(args),"--amp-bf16")
    with patch.object(torch.cuda,"is_available",return_value=True), \
            patch.object(torch.cuda,"device_count",return_value=1):
        args.device="cuda:1"
        rejects(lambda:t._campaign_device(args),"device index")
        args.device="cuda:0"
        assert str(t._campaign_device(args))=="cuda:0"


def test_incomplete_loss_evidence():
    # Different real menu sizes batched together: an in-range padded slot is not a choice.
    from tools.reshadow_v9.losses import (compute_group_a_distill_loss, compute_v9_loss,
                                           unbiased_truncated_diff)
    f = torch.tensor
    unknown = float("nan")
    estimate = unbiased_truncated_diff(f([.6,.3]), f([unknown,1.]), f([0.,1.]), .5)
    torch.testing.assert_close(estimate, f([.6,1.7]))
    rejects(lambda:unbiased_truncated_diff(f([.6]), f([1.]), f([.2]), .5), "Bernoulli")
    for pad in (-1.e4, -float("inf"), unknown):
        logits=f([[0.,.1,pad]], requires_grad=True)
        old=logits.detach().clone()
        valid=f([[True,True,False]])
        wdl=torch.zeros((1,3))
        z=f([.5])
        i=f([0])
        pair=compute_v9_loss(logits,old,valid,wdl,i,f([2]),f([1.]),z,i)
        one=compute_group_a_distill_loss(logits,old,valid,valid,f([[.5,unknown,0.]]),wdl,z,i)
        for res in (pair,one):
            assert int(res["pair_count"])==0 and res["l_pair"].item()==0
            assert torch.isfinite(res["loss"]) and int(res["value_count"])==1
            derivative=torch.autograd.grad(res["loss"],logits)[0]
            assert torch.isfinite(derivative).all() and derivative[0,2].item()==0
        two=compute_group_a_distill_loss(logits,old,valid,valid,f([[.5,.9,unknown]]),wdl,z,i)
        live=compute_v9_loss(logits,old,valid,wdl,i,f([1]),f([1.]),z,i)
        assert int(two["pair_count"])==1 and torch.isfinite(two["loss"])
        assert live["l_pair"].item()==1 and int(live["pair_count"])==1


if __name__=="__main__":
    torch.manual_seed(99)
    torch.set_num_threads(1)
    root=Path(sys.argv[1])
    test_invalid_state(root)
    test_menu_budget()
    test_fusion_identity()
    test_incomplete_loss_evidence()
    test_requested_device()
    print("8 malformed checkpoints rejected atomically; 2296-action packing: OK")
    probe_campaign(root)
    if "--paired" in sys.argv:
        probe_acceptance(root)
