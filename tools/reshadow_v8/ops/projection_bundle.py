"""A deployable *policy*, not a dump of a training directory.

Pack from the public protocol before the independent games finish. Only
read the protocol, the explicit weights, and the decision code. Store the
G81 tensor set once, the public delta of each player and every module used
by the planner. No optimizer, sample, opponent order or test trace.

unpack(path, work) writes a temporary collection of weights in the stock
loader's layout. The derived references are recomputed in dependency order
rather than comparing new bytes with a hash of a training container.
"""
import argparse,json,tempfile
from pathlib import Path
from types import SimpleNamespace
import torch
from public_bundle import load
from wave import sha,save,ROSTER,V8RuleBank

VERSION="closed-loop-public-policy-1"
KEYS=("init","life","hand","critic","route","harvest","apprentice","program","sequence")
ORIGINAL=dict(init="weights",sequence="terminal_policy")
MODULES=("wave","chance_arms","inventory_value","bridge_policy","latent_program",
         "initial_value","finish_sequence","planning_sequence","recurrent_plan","public_bundle",
         "harvest_policy","bridge_controller","episode_memory","route_preference","turn_value",
         "future_response","rolling_options")
def identify():
    return {k:sha(Path(__file__).with_name(k+".py")) for k in MODULES}

def player(q,anchor,version,reference):
    if q["config"]!=anchor["config"] or q["meta"]["mentor_base"]!=reference:
        raise ValueError("unrelated player")
    if q["meta"]["mentor_generation"]!=version:raise ValueError("generation")
    state=q["model_state"];base=anchor["model_state"]
    if set(state)!=set(base):raise ValueError("changed modules")
    delta={k:v for k,v in state.items() if not torch.equal(v,base[k])}
    if not delta or any(not k.startswith(("interaction.","action_proj.","opening_query.")) for k in delta):
        raise ValueError("unexpected shared encoder update")
    return delta

def subset(d,keys):
    return {k:d[k] for k in keys.split()}

def assemble(c):
    torch.set_num_threads(1)
    c.out.mkdir()
    spec=json.loads(c.contract.read_text())
    source={key:sha(getattr(c,key)) for key in KEYS}
    external=[sha(p) for p in c.rivals]
    if (spec["split"]!="evaluation only" or spec["solver"] or spec["generation"]!=6
        or spec["blend"]!=.35 or spec["field"]!="off" or spec["samples"]!=72
        or spec["public_response_pool"]!=external or any(source[k]!=spec[ORIGINAL.get(k,k)] for k in KEYS)
        or any(spec[k] for k in ("learn_live","evidence","credit","compare","teach_finish"))
        or not all(spec[k] for k in ("portfolio","exercise","merge","renew","exchange","bridge_goal"))
        or spec["script"]!=sha(Path(__file__).with_name("development.py"))
        or spec["engine"]!=sha("bin/DeckSearch.dll")):
        raise ValueError("ineligible public contract")
    bank=V8RuleBank.from_json(c.bank)
    if bank.rules_hash!=spec["bank"]:raise ValueError("rule boundary")
    v={k:load(getattr(c,k),"cpu") for k in KEYS}
    program=v["program"];base=v["init"]
    assert program["roster"]==ROSTER and program["rules"]==bank.rules_hash
    assert (program["provenance"]["init"]==source["init"] and
            program["provenance"]["actor"]==source["apprentice"] and
            program["provenance"]["motif"]==source["harvest"])
    def equal(a,b):
        if set(a)!=set(b) or not all(torch.equal(a[k],b[k]) for k in a):
            raise ValueError("tensor identity failed")
    equal(program["anchor"],base["model_state"])
    equal(program["student_delta"],player(v["apprentice"],base,6,source["init"]))
    equal(program["motif"]["state"],v["harvest"]["state"])
    for key in ("weight","scale"):
        assert torch.equal(program["motif"][key],v["harvest"][key])
    deltas=[player(load(p,"cpu"),base,i,source["init"]) for p,i in zip(c.rivals,(12,23,34),strict=True)]
    states=dict(program=program,rivals=deltas,
        actor_meta=subset(base["meta"],"parent_rules_hash rule_namespace rules_hash"),
        hand=subset(v["hand"],"kind source width models rules"),
        life=subset(v["life"],"schema source width rules state"),
        critic=subset(v["critic"],"schema source width rules state"),
        route=subset(v["route"],"kind state scale weight width bank source"),
        harvest=subset(v["harvest"],"kind bank source"),
        sequence=subset(v["sequence"],"kind source width state"))
    bundle=dict(version=VERSION,recipe=sha(c.contract),components=source,external=external,
           behavior=identify(),runtime=spec["engine"],rules=bank.rules_hash,
           opening="G81",generation=6,roster=ROSTER,states=states)
    dst=c.out/"planner.pt"
    torch.save(bundle,dst)
    # Tensor parity, not a replay of the held-out study.
    with tempfile.TemporaryDirectory(dir=c.out) as tmp:
        args=unpack(dst,Path(tmp),bank)
        checks=[("init",base),("apprentice",v["apprentice"])]
        for k,s in checks:equal(s["model_state"],load(getattr(args,k),"cpu")["model_state"])
        for name in ("life","critic","route","harvest","sequence"):
            equal(v[name]["state"],load(getattr(args,name),"cpu")["state"])
        for left,right in zip(args.rivals,c.rivals,strict=True):
            equal(load(left,"cpu")["model_state"],load(right,"cpu")["model_state"])
        for left,right in zip(load(args.hand,"cpu")["models"],v["hand"]["models"],strict=True):
            equal(left,right)
        clean=load(args.program,"cpu")
        for k in ("motif","response","preference"):
            equal(program[k]["state"],clean[k]["state"])
        equal(program["student_delta"],clean["student_delta"])
    sizes=sum(p.stat().st_size for p in [*c.rivals,*[getattr(c,k) for k in KEYS]])
    report=dict(version=VERSION,sha=sha(dst),bytes=dst.stat().st_size,input_bytes=sizes,
           generation=6,actors=5,elapsed_games=0,program=source["program"],
           components=source,opponents=external,source=bundle["recipe"],all_tensors_equal=True)
    save(c.out/"summary.json",report)
    print("SEALED",report["sha"],report["bytes"],sizes,flush=True)
    save(c.job/"public.json",dict(phase="done",generation=6,roots=1,requested=1,steps=1))

def unpack(path,work,bank,*,revision=None):
    """Expand the pure state package only inside a fresh private workdir."""
    if not work.is_dir() or any(work.iterdir()):raise ValueError("new weight directory required")
    payload=load(path,"cpu")
    engine=sha("bin/DeckSearch.dll")
    observed=identify()
    expected=payload["behavior"].copy()
    architecture=payload["runtime"]
    if revision is not None:
        # R51 augments the native decision engine and the process bridge only.
        # Both old and new ABI endpoints must be pinned. No in-place migration.
        revisions={
            "r50b":("d17a06b9a5e49499fa9039a6bdc48901cb0eeadd2fe35b345803be5443a43f73",
                    "1727b708e995fdc9cdd2c66bc68128ea97584e921a2783634d3101799dc9982a"),
            "r63":("3f2e3ecf019da2ceceaee3255c1f61cdf09ca24fc357eb484a40803603383402",
                   "f8d1fe2944a2a2d79efdc869c63327e7e6b47807478df3eb08bbc06ccf3874b7")
        }
        if (revision not in revisions or
            sha(path)!="a3f89dedc764796e2591a31d8739f524d7a16e03f285757d34e195a4ea4d472e" or
            architecture!="2ed51eeb62237407852c2015d5c42bc855716c1d055ce6c61c1aa85eed2b6bfa" or
            expected["wave"]!="a79866e7a7a397c17122a13fc28d71ad95196fff041aee965c97380237e74660"):
            raise ValueError("unknown extension or source ABI")
        expected["wave"],architecture=revisions[revision]
    if (payload["version"]!=VERSION or observed!=expected or payload["roster"]!=ROSTER or
        architecture!=engine or payload["rules"]!=bank.rules_hash):
        raise ValueError("policy transport changed")
    v=payload["states"];q=v["program"]
    def put(name,state):
        file=work/(name+".pt")
        with file.open("xb") as stream:torch.save(state,stream)
        return file
    ref=dict(model_state=q["anchor"],config=q["config"],meta=v["actor_meta"])
    init=put("anchor",ref)
    parent=sha(init)
    def variant(data,generation):
        return put("actor_"+str(generation),dict(config=q["config"],model_state={**q["anchor"],**data},
                 meta=dict(**ref["meta"],mentor_base=parent,mentor_generation=generation)))
    actor=variant(q["student_delta"],6)
    pool=[variant(a,g) for a,g in zip(v["rivals"],(12,23,34),strict=True)]
    life=put("life",v["life"])
    hand=put("hand",dict(**v["hand"],life=sha(life)))
    critic=put("timeline",dict(**v["critic"],life=sha(life)))
    route=put("projected",dict(**v["route"],actor=parent))
    harvest=put("harvest",dict(**v["harvest"],actor=parent,**q["motif"]))
    seq=put("finish",dict(**v["sequence"],base=parent))
    origins={**q["provenance"],"init":parent,"actor":sha(actor),"motif":sha(harvest)}
    program=put("public",{**q,"provenance":origins})
    return SimpleNamespace(init=init,apprentice=actor,rivals=pool,life=life,hand=hand,critic=critic,
         route=route,harvest=harvest,sequence=seq,program=program,field="off",revision=None,producer=None,
         demand=None,alloc=None,combine=False,merge=True,bridge=True,exercise=True,exchange=True,renew=True,
         portfolio=True,compare=False,credit=False,blend=.35,lines=0,samples=72,learn_live=False,
         test=True,generation=6,teach_finish=False,evidence=False,motif=False)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in (*KEYS,"bank","job","out","contract"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    assemble(p.parse_args())
