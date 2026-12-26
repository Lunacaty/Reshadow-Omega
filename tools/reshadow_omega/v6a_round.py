"""Isolated V6-A next-round adapter. Default is verify-only. No holdout or production path."""
import argparse, json, math, re
from pathlib import Path
import torch
import torch.nn.functional as F
import omega_core as core
from v6a_train_once import (Aux, SCALARS, need, keys, pin, labels, decode, BANK, GATE, ENGINE, ROSTER, CORE)
import v6a_train_once as first
import collections

FIRST_COMPOSE="f747504841a9ab876eaf66817d92e3f246f4907c4f1f0e98c4fa2bd2c015a570"
FIRST_TRAINER="b3f88470b5f94e87c692c5d847bcdeaf82d3c5cc3b6784e17bdd9af42b113870"
FIRST_ADMIT="d37ff46c2fd02a27a08771c5e4c46f0eb3fd9b9cc5836155abf9e56069b580e7"
FIRST_HEAD="b4d901bf9ff441ca3d2386114164f79ddb85bcaf38e284834b5096fb3b4cd3ad"
FIRST_ROOT=Path(__file__).resolve().parents[2]/"game/.omega-work/v6-research-dot-20261209-02"
POLICY_KEYS={"pol_hid.bias","pol_hid.weight","pol_out.bias","pol_out.weight"}
def js(p):return json.loads(p.read_bytes())
def same_path(root, sub):
    root=Path(root).resolve(strict=True);path=root/sub;resolved=path.resolve(strict=False)
    need(resolved.is_relative_to(root) and not any(p.is_symlink() or getattr(p,"is_junction",lambda:False)() for p in [path,*path.parents] if p.is_relative_to(root)),"path escapes isolated root")
    return resolved
def pinned(p,h):
    need(isinstance(h,str) and len(h)==64 and pin(p)==h,"parent SHA mismatch: "+p.name);return h
def load_t(p):return torch.load(p,map_location="cpu",weights_only=True)
def check_head(packet, card_count):
    keys(packet,("schema","dim","cardIndexPlusOne","fields","state_dict"))
    need(packet["schema"]=="v6a-head.v1" and type(packet["dim"]) is int and packet["dim"]==32 and packet["cardIndexPlusOne"] is True and packet["fields"]==list(SCALARS),"wrong A head contract")
    h=Aux(32,card_count); ref=h.state_dict(); x=packet["state_dict"]
    need(isinstance(x,dict) and set(x)==set(ref),"A head keys")
    for k,t in x.items():
        need(type(t) is torch.Tensor and t.dtype==torch.float32 and t.shape==ref[k].shape and torch.isfinite(t).all().item(),"A head tensor mismatch: "+k)
    h.load_state_dict(x,strict=True)
    need(all(torch.equal(v,x[k]) for k,v in h.state_dict().items()),"A head strict round-trip")
    return h
def inspect_parent(root=FIRST_ROOT, expected=FIRST_COMPOSE):
    root=Path(root).resolve(strict=True); P=lambda sub:same_path(root,sub)
    pinned(Path(first.__file__),FIRST_TRAINER)
    pinned(P("compose-receipt.json"),expected)
    compose=js(P("compose-receipt.json")); admission=js(P("a-admitted-for-c.json")); a=js(P("a/update/receipt.json")); c=js(P("c/step.json"))
    a_hash=pinned(P("a/update/receipt.json"),admission["aReceiptSha256"]); pinned(P("a-admitted-for-c.json"),compose["aAdmittedSha256"])
    c_hash=pin(P("c/step.json"))
    need(compose["schema"]=="reshadow-v6-compose/v1" and compose["c"]["step"]==c and compose["c"]["checkpointWritten"] is True and compose["c"]["optimizerSteps"]==1 and compose["c"]["heldoutInputs"]==0,"C completion/lineage")
    need(admission["schema"]=="reshadow-v6c-admitted-parent/v1" and admission["heldoutInputs"]==0 and admission["source"]=="autonomous-selfplay","unexpected admission source")
    need(a["optimizerSteps"]==1 and a["deployed"] is False and a["seeds"]==admission["trainSeeds"] and a["baseOutput"]==admission["basePtSha256"]==compose["aBaseSha256"]==c["baseSha256"],"wrong A->C transition")
    need(a["inputs"]["capture"]==admission["aCaptureSha256"] and a["inputs"]["bank"]==admission["bankSha256"]==c["bankSha256"]==BANK and a["inputs"]["projectionSchema"]==GATE,"wrong A vocabulary or provenance")
    need(c["schema"]=="reshadow-v6c-omega-step/v1" and c["auxiliarySteps"]==1 and c["ppoSteps"]==0 and c["checkpointRoundtrip"] is True and set(c["changedKeys"])==POLICY_KEYS,"C step contract")
    root1=(a["schema"]=="v6a-train-smoke.v1")
    if root1:
        need(expected==FIRST_COMPOSE and compose["aAdmittedSha256"]==FIRST_ADMIT and a["auxOutput"]==FIRST_HEAD,"unapproved genesis cycle")
    else:
        need(a["schema"]=="v6a-round-carry.v1" and a["headInitialization"]=="strict-load-parent-A" and a["round"]>=2 and len(a["parentCompose"])==64 and len(a["priorHead"])==64,"unaccepted later A cycle")
    complete_path=P("cycle-completed.json")
    completion=pin(complete_path);need(js(complete_path)["composeReceiptSha256"]==expected,"cycle-completion does not bind compose")
    if root1:need(completion=="fcd5c3c9491b2d3583c9a7fd4be6de4543ae58e2f52a957c62adf9ce00042190","incorrect first completion")
    base_path=P("c/candidate.pt"); native=P("c/candidate.rnet"); a_pt=P("a/update/v6a_base.pt"); a_head=P("a/update/v6a_head.pt")
    pt_hash=pinned(base_path,compose["candidatePtSha256"]); rn_hash=pinned(native,compose["candidateRnetSha256"])
    need(pt_hash==c["candidatePtSha256"] and rn_hash==c["candidateRnetSha256"],"C export mismatch")
    pinned(a_pt,a["baseOutput"]);head_hash=pinned(a_head,a["auxOutput"])
    old=load_t(a_pt);new=load_t(base_path)
    need(set(old)==set(new) and {k for k in old if not torch.equal(old[k],new[k])}==POLICY_KEYS,"unexpected between A/C tensor changes")
    for k in POLICY_KEYS: need(torch.isfinite(new[k]).all().item() and new[k].shape==old[k].shape,"invalid C tensor")
    bank=P("genesis/genesis_ast_bank.json") if root1 else Path(first.__file__).resolve().parents[2]/"game/.omega-work/v6-research-dot-20261209-02/genesis/genesis_ast_bank.json"
    pinned(bank,BANK); cards=js(bank)["cards"]
    need(sorted(c["index"] for c in cards)==list(range(len(cards))) and len({c["cardId"] for c in cards})==len(cards),"vocabulary ordering")
    head=check_head(load_t(a_head),len(cards))
    return {"head":head,"parent":expected,"completion":completion,"aReceipt":a_hash,"cStep":c_hash,"headSha":head_hash,"round":1 if root1 else a["round"],"base":base_path,"actor":native,"bank":bank,"baseSha":pt_hash,"actorSha":rn_hash,"used":set(a["seeds"])|set(compose["bSeeds"])}
def run(args, ctx):
    producer=Path(__file__).with_name("v6a_capture_strict.ps1")
    producer_sha="1aaa99d216d4dc2be099d446fe11a6ac3fc347324216c7662300919b911b26f6"
    for path,sha in [(producer,producer_sha),(args.actor,args.actor_sha),(args.data,args.data_sha),(args.base,args.base_sha),(args.bank,BANK),(Path(core.__file__),CORE)]:
        need(pin(path)==sha.lower(),f"sha256 mismatch {path.name}")
    need(len(set(args.seeds))==2 and all(i>0 for i in args.seeds),"seed set")
    need(not args.out.exists(),"output exists")
    bank=json.loads(args.bank.read_bytes());core.use_checkpoint_semantics(bank,args.base)
    vocab={c["cardId"]:c["index"] for c in bank["cards"]}
    torch.set_num_threads(1);torch.manual_seed(20261209);torch.use_deterministic_algorithms(True)
    base_state=torch.load(args.base,weights_only=True,map_location='cpu')
    model=core.ReshadowOmegaModel(bank,32,4,1,5).eval()
    model.load_state_dict(base_state,strict=True);model.requires_grad_(False)
    need(set(dict(model.act_in_norm.named_parameters()))=={"weight"},"unexpected base RMSNorm layout")
    model.act_in_norm.requires_grad_(True)  # solely the assembled candidate action embedding norm.
    head=ctx["head"]
    initial_head={k:v.detach().clone() for k,v in head.state_dict().items()}
    opt=torch.optim.SGD(list(model.act_in_norm.parameters())+list(head.parameters()),lr=0.001)
    captures=[json.loads(s) for s in args.data.read_bytes().splitlines()]
    need([g["seed"] for g in captures]==args.seeds,"wrong seeds or count")
    rows=[];statuses=collections.Counter();all_targets=collections.Counter(); dst=collections.Counter()
    for g in captures:
        keys(g,("schema","seed","first","actor","actorSha","deckNames","engine","roster","prompts","complete","rows"))
        need(g["complete"] is True and g["schema"]==GATE and g["actor"]=="native-v5-strict-public-softmax-temp1-both-seats" and g["actorSha"].lower()==args.actor_sha.lower() and g["engine"].lower()==ENGINE and g["roster"].lower()==ROSTER,"untrusted actor or data")
        need(len(g["rows"])<=900,"game cap")
        for ordinal,r in enumerate(g["rows"],1):
            keys(r,("ordinal","catalog","index","legalCount","kind","nativeLogit","input","status","before","after"))
            need(r["ordinal"]==ordinal and re.fullmatch("[0-9a-fA-F]{64}",r["catalog"]),"invalid decision binding")
            t=labels(r["status"],r["before"],r["after"],vocab);statuses[r["status"]]+=1
            if t is None:
                need(r["input"] is None,"masked input");continue
            encoded,slots=decode(r["input"],r["legalCount"],r["index"],r["before"],vocab)
            all_targets.update(t[1]);rows.append((encoded,slots,r["index"],r["nativeLogit"],*t))
    need(rows and sum(cnt for k,cnt in all_targets.items() if k>0)>0,"no genuine observed transform; reject this update")
    nslots=sum(n for k,n in all_targets.items() if k>=0)
    if not args.execute:
        return {"schema":"v6a-round-preflight.v1","verifiedParent":ctx["parent"],"seeds":args.seeds,"verifiedRows":len(rows),"optimizerSteps":0,"dataSha":args.data_sha,"writes":False}
    # Atomically claim after all lineage, row and visibility checks; partial claims fail closed.
    with (args.out.parent/"a-update-intent.json").open("x",encoding="utf8") as f:
        json.dump({"parent":ctx["parent"],"head":ctx["headSha"],"seeds":args.seeds,"data":args.data_sha,"registration":args.registration_sha},f)
    gradloss=0.; scalar_total=0.; ce_total=0.; maxerr=0.
    # exact native->Python parity over every scored row; predecessor-only features passed to model.
    taps={}
    h1=model.pol_hid.register_forward_pre_hook(lambda m,aa: taps.update(joint=aa[0]))
    h2=model.src_proj.register_forward_pre_hook(lambda m,aa: taps.update(slots=aa[0]))
    try:
        for inputs,positions,idx,native,scalars,cats in rows:
            logits=model(*inputs,training_mode=False,compute_aux=False)[0]
            maxerr=max(maxerr,abs(float(logits[0,idx].detach())-native))
            need(maxerr<0.003,"native/Python policy parity failed")
            scal,cat=head(taps["joint"][0,idx:idx+1],taps["slots"][0,positions])
            # Regression on signed PP, combo, own HP, foe HP; raw target data retained.
            target=torch.tensor(scalars,dtype=torch.float32)/torch.tensor([10.,10.,20.,20.])
            smooth=F.smooth_l1_loss(scal[0],target,reduction="sum")/(4*len(rows))
            ctar=torch.tensor(cats,dtype=torch.long)
            ce=F.cross_entropy(cat,ctar,ignore_index=-100,reduction="sum")/nslots if ctar.numel() and (ctar>=0).any() else scal.sum()*0
            loss=smooth+ce;need(torch.isfinite(loss).item(),"nonfinite loss");loss.backward()
            gradloss+=float(loss.detach());scalar_total+=float(smooth.detach());ce_total+=float(ce.detach())
    finally:
        h1.remove();h2.remove()
    def norm(params):
        return math.sqrt(sum(float(p.grad.detach().double().square().sum()) for p in params if p.grad is not None))
    grad={"trunk":norm(model.act_in_norm.parameters()),"scalar":norm(head.scalars.parameters()),"categorical":norm(head.cards.parameters())}
    need(all(math.isfinite(v) and v>0 for v in grad.values()),"zero/nonfinite branch gradient")
    opt.step()
    fitted=model.state_dict()
    changed=[k for k,v in fitted.items() if not torch.equal(v,base_state[k])]
    need(set(changed)=={"act_in_norm.weight"},"unexpected tensor change")
    check=core.ReshadowOmegaModel(bank,32,4,1,5).eval();check.load_state_dict(fitted,strict=True)
    with torch.no_grad():
        probe=rows[0];new_policy=check(*probe[0],compute_aux=False)[0][0,probe[2]].item()
    need(math.isfinite(new_policy),"nonfinite post-update inference")
    head_changed=[k for k,v in head.state_dict().items() if not torch.equal(v,initial_head[k])]
    need(any(k.startswith("scalars.") for k in head_changed) and any(k.startswith("cards.") for k in head_changed),"carry head unchanged")
    args.out.mkdir(parents=False,exist_ok=False)
    base_out=args.out/"v6a_base.pt";head_out=args.out/"v6a_head.pt"
    torch.save(fitted,base_out);torch.save({"schema":"v6a-head.v1","state_dict":head.state_dict(),"dim":32,"cardIndexPlusOne":True,"fields":list(SCALARS)},head_out)
    report={"schema":"v6a-round-carry.v1","inputs":{"base":pin(args.base),"nativeActor":args.actor_sha.lower(),"capture":pin(args.data),"bank":BANK,"omega_core":CORE,"trainer":pin(__file__),"projectionProducer":producer_sha,"projectionSchema":GATE},"seeds":args.seeds,"episodes":2,"statuses":dict(statuses),"optimizerSteps":1,"sampledRows":len(rows),"categorical":{"unchanged":all_targets[0],"removedMasked":all_targets[-100],"changed":{str(k):all_targets[i+1] for k,i in vocab.items() if all_targets[i+1]}},"loss":gradloss,"signedScalarLoss":scalar_total,"categoricalLoss":ce_total,"nativeParityMaxAbs":maxerr,"gradientNorm":grad,"changedBaseKeys":changed,"probeLogitAfter":new_policy,"baseOutput":pin(base_out),"auxOutput":pin(head_out),"deployed":False,"nativeExportProduced":False,"skillClaim":False}
    report.update({"parentCompletion":ctx["completion"],"parentCompose":ctx["parent"],"parentAReceipt":ctx["aReceipt"],"parentCStep":ctx["cStep"],"priorHead":ctx["headSha"],"registration":args.registration_sha,"changedHeadKeys":head_changed,"headInitialization":"strict-load-parent-A","round":ctx["round"]+1})
    (args.out/"receipt.json").write_text(json.dumps(report,indent=2),encoding="utf8");return report

def validate_registration(plan, ctx):
    need(plan["schema"] in ("reshadow-v6-round2-plan/v1","reshadow-v6-round-plan/v1"),"unrecognized registration")
    need(plan["parentPtSha256"]==ctx["baseSha"] and plan["parentRnetSha256"]==ctx["actorSha"] and plan["parentCompletionSha256"]==ctx["completion"] and plan["priorAuxSha256"]==ctx["headSha"] and plan["bankSha256"]==BANK,"registered parent or prior aux mismatch")
    need(plan["allowedTensorChanges"]["action"]==["act_in_norm.weight"],"cross-lane tensor conflict")
    s=plan["seeds"]
    need(set(s)=={"action","value","turnSearchTrain","turnSearchHoldout","valueHoldout"},"unknown seed family")
    flat=[i for cohort in s.values() for i in cohort]
    need(len(s["action"])==2 and all(type(i) is int and 0<i<=2**31-1 for i in flat) and len(flat)==len(set(flat)),"overlapping/invalid registered seed")
    need(not ctx["used"].intersection(s["action"]),"reused training seed")
    if ctx["round"]==1:
        need(not set(s["action"]).intersection(range(2026120901,2026120965)) and s["action"]==[2026120975,2026120976],"wrong round-two A seeds")
    return s["action"]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--parent",type=Path,default=FIRST_ROOT);p.add_argument("--parent-sha",default=FIRST_COMPOSE)
    p.add_argument("--registration",type=Path);p.add_argument("--registration-sha");p.add_argument("--data-sha");p.add_argument("--execute",action="store_true")
    args=p.parse_args();torch.set_num_threads(1);ctx=inspect_parent(args.parent,args.parent_sha)
    meta={k:(str(v) if isinstance(v,Path) else v) for k,v in ctx.items() if k not in ("head","used")}
    if not args.registration:
        need(not args.execute and not args.registration_sha and not args.data_sha,"registration required")
        print(json.dumps({"schema":"v6a-round-parent-check.v1","verified":meta,"optimizerSteps":0,"writes":False}));return
    reg=args.registration.resolve(strict=True);need(reg.name=="plan.json" and reg.parent.is_relative_to(FIRST_ROOT.resolve()),"registration path not isolated")
    if ctx["round"]==1:need(reg==same_path(FIRST_ROOT,"round2/plan.json"),"unexpected R2 registration path")
    pinned(reg,args.registration_sha);args.seeds=validate_registration(js(reg),ctx)
    if not args.data_sha:
        need(not args.execute,"pinned new data required")
        print(json.dumps({"schema":"v6a-round-registered.v1","verified":meta,"seeds":args.seeds,"optimizerSteps":0,"writes":False}));return
    args.data=same_path(reg.parent,"a/fresh-public.jsonl");args.out=same_path(reg.parent,"a/update")
    args.base=ctx["base"];args.actor=ctx["actor"];args.bank=ctx["bank"];args.base_sha=ctx["baseSha"];args.actor_sha=ctx["actorSha"]
    need(not args.out.exists() and not (args.out.parent/"a-update-intent.json").exists(),"candidate or intent already present; never replay")
    print(json.dumps(run(args,ctx)))
if __name__=="__main__":main()
