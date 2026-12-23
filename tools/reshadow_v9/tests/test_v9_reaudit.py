"""Read-only V9.2 regression tests. No optimization, no teacher examples in training."""
import copy
from pathlib import Path
import json
import torch
import numpy as np

from tools.reshadow_v9.acceptance import paired, report
from tools.reshadow_v9.paired_evidence import read_history
from tools.reshadow_v9.scheduler import compute_backward_k_weights, summarize_four_cell
from tools.reshadow_v9.model import V9ModelConfig, ReshadowV9Model
from tools.reshadow_v9.rule_tree import RuleProgram
from tools.reshadow_v9.wave_client import run_v9_wave, save_three_part_records
from tools.reshadow_v9.train_v9 import _build_balanced_pair_value_batches, _proposal_gate
from types import SimpleNamespace


def test_receipt_math():
    x=paired([(1.,None,0),(None,.5,1),(0.,1.,2),(None,None,3)],11)
    assert x["resolved"]==1 and x["unknown"]==3 and x["bounds"]==[-.375,.625]
    stats=summarize_four_cell([dict(parent_id=0,arm_role=r,score=1.) for r in [2,9]])
    assert stats["n_unresolved"]==1 and not stats["n_complete"]
    partial={0:{1:0.,2:1.},1:{1:1.},2:{1:0.,2:1.}}
    _,w,i=compute_backward_k_weights([1,2],{}, {},partial)
    assert w==[1.,0.] and all(x.n_paired==1 for x in i)
    assert i[0].signed_diff==1 and i[1].signed_diff==-1
    proof=SimpleNamespace(cost={"cross_locked_nominated":[0,1],"cross_locked_reached":[1]},
                          finished=[dict(parent_id=0,arm_role=r,score=0.) for r in (1,2,3,4)]
                                   +[dict(parent_id=1,arm_role=r,score=1.) for r in (1,2,3)])
    assert not _proposal_gate(proof)["proceed"]  # the reached plan's fourth arm is missing
    proof.finished.append(dict(parent_id=1,arm_role=4,score=0.))
    gate=_proposal_gate(proof)
    assert gate["proceed"] and gate["matched"]==2 and gate["matched_rebound"]==1
    assert gate["four_cell"]["D_minus_C"]==-0.5  # losing nominee still counts


def _mutation(raw, kind):
    data=copy.deepcopy(raw)
    nodes=data["Nodes"]
    node=next(n for n in nodes if n["Type"]==kind)
    if kind=="ConditionalNode":
        edges={e["Role"]:e for e in node["Children"]}
        x,y=edges["Then"],edges["Else"]
        x["Child"],y["Child"]=y["Child"],x["Child"]
        assert x["Child"]!=y["Child"]
    else:
        role = {"CompareExpr":"Op","TargetSpec":"Owner"}[kind]
        # Redirect ONE operand on ONE node. Never mutate a globally shared enum.
        for i,node in enumerate(nodes):
            if node["Type"]!=kind:
                continue
            edge=next(e for e in node["Children"] if e["Role"]==role)
            old=nodes[edge["Child"]]
            replacement=next((j for j,n in enumerate(nodes[:i]) if n["Type"]==old["Type"]
                              and n["Scalar"]!=old["Scalar"]),None)
            if replacement is not None:
                edge["Child"]=replacement
                break
        else:
            raise AssertionError("no same-type single-field control for "+kind)
    return data


@torch.no_grad()
def check_rule_reader(wave, graph, net, folder):
    # Same base graph/weights and same question; only change the structural side.
    raw=json.loads((wave.out_dir/"rule_tree.json").read_text(encoding="utf-8"))
    assert not raw["Unknown"] and raw["UnresolvedCardReferences"]==0
    n=wave.rule_count
    ids=torch.arange(n)[None,:]
    act=torch.randn((1,n,net.cfg.state_dim))
    state=torch.randn((1,net.cfg.state_dim))
    base=net.rule_encoder(graph)
    def query(program):
        _,memory=net.interpreter.compile(program,base)
        return net.interpreter.read(act,state,ids,-torch.ones_like(ids),memory)
    expected=query(graph.program)
    alt=folder/"semantic-control.json"
    changes={}
    for k in ("ConditionalNode","CompareExpr","TargetSpec"):
        alt.write_text(json.dumps(_mutation(raw,k)),encoding="utf-8")
        observed=query(RuleProgram.read(alt,wave.rules_digest,n))
        diff=float((observed-expected).abs().max())
        assert diff>1e-7,(k,diff)
        changes[k]=diff
    raw["Unknown"]=["UnknownFixture"]
    alt.write_text(json.dumps(raw),encoding="utf-8")
    try:
        RuleProgram.read(alt,wave.rules_digest,n)
    except ValueError:
        pass
    else:
        raise AssertionError("a structurally incomplete rule reached the network")
    return dict(changes=changes,levels=len(graph.program.levels),rules=n,nodes=len(raw["Nodes"]))


@torch.no_grad()
def check_real_rule_batch(net,graph):
    from tools.reshadow_v9.tests.test_v9_redteam_regressions import _make_sample,_collate
    def sample(e,t,a,seed):
        row=_make_sample(net.spec,e,t,a,seed)
        row["entity"][:,15]=(np.arange(e)+1)/32
        return row
    wide=sample(14,200,29,13)
    worst=0.
    for t in (0,10,63,64,65,192):
        short=sample(8,t,7,t+3)
        solo=net(graph,_collate([short],net.spec),use_rule_cache=True)
        pair=net(graph,_collate([wide,short],net.spec),use_rule_cache=True)
        for key in ("logits","wdl","event_pred","next_memory"):
            left=solo[key][0]
            right=pair[key][1,:len(left)]
            torch.testing.assert_close(left,right,atol=1e-4,rtol=0)
            worst=max(worst,float((left-right).abs().max()))
        assert int(solo["logits"][0].argmax())==int(pair["logits"][1,:7].argmax())
    rng=np.random.default_rng(8013)
    large=sample(9,12,2296,777)
    p=rng.permutation(len(large["legal"]))
    flipped=dict(large)
    for k in ("legal","subject","target","action_rule","product_rule"):
        flipped[k]=large[k][p].copy()
    def score(row,order):
        b=_collate([row],net.spec)
        # Exercise all variable-size CSR bindings as well as different chunk boundaries.
        lengths=order%4
        b.material_ptr=torch.from_numpy(np.r_[0,np.cumsum(lengths)]).long()
        b.material_idx=torch.tensor([int((ix+j)%9) for ix in order for j in range(ix%4)])
        return net(graph,b,use_rule_cache=True)["logits"][0]
    old=net.action_scorer.chunk_size
    try:
        net.action_scorer.chunk_size=73
        ref=score(large,np.arange(len(p)))
        net.action_scorer.chunk_size=211
        new=score(flipped,p)[np.argsort(p)]
    finally:
        net.action_scorer.chunk_size=old
    torch.testing.assert_close(ref,new,atol=1e-4,rtol=0)
    assert ref.argmax()==new.argmax()
    print(f"tree-v1 ragged 0/10/63/64/65/192 vs 200 max={worst:.3g}, "
          f"2296-action CSR permutation and 73/211 chunks max={float((new-ref).abs().max()):.3g}",flush=True)


@torch.no_grad()
def run(dll,folder):
    test_receipt_math()
    torch.set_num_threads(1)
    torch.manual_seed(20261214)
    cfg=V9ModelConfig(rule_dim=32,state_dim=32,state_layers=1,rule_layers=2,dropout=0,rule_format="tree-v1")
    net=ReshadowV9Model(cfg).eval()
    anchor=copy.deepcopy(net)
    def wave(name,mode,count=1,k=1,**options):
        return run_v9_wave(["dotnet",str(dll)],folder/name,net,"cpu",mode=mode,count=count,
            workers=options.pop("workers",1),lanes=4,seed=options.pop("seed",215117),solver_budget=4,max_turn_span=1,
                           roster_dir="game/build/decks",k_schedule=str(k),**options)
    r,g=wave("locked","four_cell",2,early_model=anchor,max_action_budget=7,workers=2)
    assert r.locked["complete"]==2 and r.locked["paired_change"]==0 and not r.cost["fork_fallbacks"]
    assert not _proposal_gate(r)["proceed"]  # mulligan-only forks are never cross-turn proof
    assert r.locked["cross_turn"]["nominated"]==0 and r.locked["cross_turn"]["paired_change"] is None
    print("locked:",r.locked,flush=True)
    print("rule controls:",check_rule_reader(r,g,net,folder),flush=True)
    check_real_rule_batch(net,g)
    for mode in ("handoff","search_distill"):
        q,_=wave(mode,mode,k=3)
        paths=save_three_part_records(folder/(mode+"-meta"),q.samples,q.finished,q.out_dir)
        assert all(Path(p).exists() for p in paths.values())
        history=list(read_history(q.out_dir/"visible.v9.gz",net.spec))
        assert q.samples and q.cost["complete_prefix"]==1 and not q.cost["fork_fallbacks"]
        for sample in q.samples:
            assert sample.visible_row>=0 and (not sample.is_handoff or sample.nominated_ns>0)
            original=history[sample.visible_row][2]
            for field,v in original.items():
                assert np.array_equal(getattr(sample,field),v),field
        batches=_build_balanced_pair_value_batches(q.samples,32,4096,np.random.default_rng(11),
                                                   "A" if mode=="search_distill" else "C")
        assert len(batches)==1 and len(batches[0])<=2
        if mode=="search_distill":
            for x in q.samples:
                comp=x.group_a_compared[x.group_a_compared>=0]
                assert not len(comp) or x.b in comp
            with np.load(paths["meta"]) as meta:
                np.testing.assert_array_equal(meta["group_a_compared"][0],q.samples[0].group_a_compared)
                np.testing.assert_array_equal(meta["group_a_q"][0],q.samples[0].group_a_q)
        print(mode,"rows",len(history),"samples",len(q.samples),"transitions",q.cost["total_engine_transitions"],flush=True)
    a,_=wave("first_q","search_distill")
    choice=a.samples[0]
    assert len(choice.legal)>6 and choice.b in choice.group_a_compared and choice.a in choice.group_a_compared
    assert (choice.group_a_compared>=0).sum()==6
    cut,_=wave("cut_q","search_distill",engine_cap=1)
    assert cut.cost["complete_prefix"]==0 and not cut.samples and cut.cost["total_engine_transitions"]==1
    capped,_=wave("prefork_cap","handoff",k=4,coverage_grid="4",seed=215119,max_natural_samples_per_game=1)
    free=[s for s in capped.samples if s.is_natural_student]
    assert len(free)==1 and free[0].arm_role==0 and any(s.is_handoff for s in capped.samples)
    assert capped.cost["natural_share"]==1
    print("search_distill contains student+teacher, Q interrupted safely, prefix+suffix cap=1 OK",flush=True)
    for label in ("engine_cap","forward_cap"):
        q,_=wave(label,"handoff",**{label:2})
        assert q.cost["complete_prefix"]==0 and not q.samples and not q.finished
        assert q.cost["total_engine_transitions" if label=="engine_cap" else "network_rows"]<=2
    print("independent cap stops OK",flush=True)
    baseline,_=wave("free","natural",split="eval",record_natural_steps=False)
    common,_=wave("common","natural",split="eval",common_mulligan=True,record_natural_steps=False)
    search,_=wave("budget","natural",split="eval",budget_search=True,record_natural_steps=False)
    assert report([baseline,baseline],1,215117,allow_partial_grid=True)["all_grid"]["paired_change"]==0
    assert baseline.cost["proposal_transitions"]==0 and common.cost["proposal_transitions"]==0
    assert search.cost["proposal_transitions"]>0
    print("independent paired runner, common mulligan, fixed search OK",flush=True)


if __name__=="__main__":
    import sys
    folder=Path(sys.argv[2])
    folder.mkdir(parents=True,exist_ok=False)
    run(Path(sys.argv[1]),folder)
