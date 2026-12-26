"""V6-A: two fresh true-engine games -> signed continuous deltas + same-entity card outcome.
CPU research only. No reward shaping/imitation. See docs/V6A_PUBLIC_TRANSITIONS_20261209.md.
"""
import argparse, base64, collections, hashlib, json, math, re
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
import omega_core as core

GATE = "reshadow.v6a.strict_public_action_capture.v1"
ENGINE = "637872c1e4f2d6cb676b9efe5f73a087cbc3e083ddab239720d615ab51cb14bb"
ROSTER = "b8a4e55fd14e095bd75b9c1edb690456bc2fa0f83373aedf0cc174e897167ba1"
BANK = "d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b"
CORE = "700d046c856513d22978e069e63aa215d1422ded69d92ce67098e24065487fe8"
SCALARS = ("pp","combo","ownHp","foeHp")
NAMES = ("CardIndices","PadMask","EntityFeatures","OwnDeckBag","ObservedOppBag","ActionKinds","ActionSrcTokens","ActionDstTokens","ActionFeatures","LegalActionMask")
TYPES = ("<i2","?","<f4","u1","u1","u1","u1","u1","<f4","?")
def need(ok, msg):
    if not ok: raise ValueError(msg)
def pin(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def keys(x, names):
    need(type(x) is dict and set(x) == set(names), "unexpected schema keys")
def view(x, vocab):
    keys(x, (*SCALARS,"actor","hand"))
    need(type(x["actor"]) is int and x["actor"] in (0,1), "actor")
    need(all(type(x[k]) is int for k in SCALARS), "scalar")
    need(type(x["hand"]) is list and len(x["hand"]) <= 32, "hand size")
    for c in x["hand"]:
        keys(c,("entity","card"))
        need(type(c["entity"]) is int and c["entity"]>0 and type(c["card"]) is int and c["card"] in vocab, "unknown hand identity")
    need(len({c["entity"] for c in x["hand"]}) == len(x["hand"]),"ambiguous hand entity")
def labels(status, before, after, vocab):
    view(before,vocab)
    if status in ("pending","turn_boundary","unknown"):
        need(after is None, "masked row has successor")
        return None
    need(status in ("resolved","terminal"), "unsupported status")
    view(after,vocab); need(before["actor"]==after["actor"], "POV mismatch")
    post={c["entity"]: c["card"] for c in after["hand"]}
    # -100: disappeared (cannot infer transform); 0: retained unchanged; n+1 categorical new card.
    cats=[-100 if c["entity"] not in post else 0 if post[c["entity"]]==c["card"]
          else vocab[post[c["entity"]]]+1 for c in before["hand"]]
    return [after[k]-before[k] for k in SCALARS], cats

def decode(raw, count, chosen, before, vocab):
    keys(raw,(*NAMES,"OpponentClanIdx"))
    arr={k:np.frombuffer(base64.b64decode(raw[k],validate=True),dtype=t).copy() for k,t in zip(NAMES,TYPES)}
    w=len(arr["ActionKinds"]); S=core.MAX_TOKENS; D=core.FEAT_DIM; A=core.ACT_FEAT_DIM
    need(w>=count>chosen>=0 and count>0 and w<2048,"action width")
    for k,n in zip(NAMES,(S,S,S*D,len(vocab),len(vocab),w,w,w,w*A,w)): need(len(arr[k])==n, "bad input width")
    ent=arr["EntityFeatures"].reshape(S,D); af=arr["ActionFeatures"].reshape(w,A)
    ci=arr["CardIndices"]; pad=arr["PadMask"]; zones=ent[:,0].astype(int)
    need(np.isfinite(ent).all() and np.isfinite(af).all() and np.array_equal(zones,ent[:,0]),"invalid features")
    need(np.array_equal(arr["LegalActionMask"],np.arange(w)<count),"catalog mask")
    need(not arr["OwnDeckBag"].any() and not arr["ObservedOppBag"].any(),"private bag")
    need(not af[:,[k for k in range(A) if k not in (19,24,25,26)]].any(),"unapproved action field")
    need(np.isin(zones,[0,1,2,3,4,6,7]).all() and np.array_equal(zones[:3],[1,2,3]),"private zone")
    need(np.array_equal(pad,zones==0) and np.all(ci[pad]==-1) and np.all(ci[:3]==-1),"pad leak")
    need(not ent[pad].any() and not ent[1:3,1:].any() and not ent[3:,10:].any(),"private entity field")
    need(not ent[0,[k for k in range(D) if k not in (0,1,2,3,4,5,6,7,12,18)]].any(),"private global")
    hand=np.flatnonzero(zones==4).tolist()
    need([int(ci[t]) for t in hand]==[vocab[c["card"]] for c in before["hand"]],"pre-hand misaligned")
    need(0 <= raw["OpponentClanIdx"] <= 10,"public clan")
    # Re-evaluate public observable before-state equality; PP feature can include bonus PP.
    for feature,v in ((3,before["ownHp"]/20),(4,before["foeHp"]/20),(12,math.copysign(math.log1p(abs(before["combo"]))/3.5,before["combo"]))):
        need(abs(float(ent[0,feature])-v)<1e-4,"public snapshot/encoded state mismatch")
    args=[ci,pad,ent,arr["OwnDeckBag"],arr["ObservedOppBag"],np.asarray(raw["OpponentClanIdx"]),arr["ActionKinds"],arr["ActionSrcTokens"],arr["ActionDstTokens"],af,arr["LegalActionMask"]]
    typ=[torch.long,torch.bool,torch.float32,torch.float32,torch.float32,torch.long,torch.long,torch.long,torch.long,torch.float32,torch.bool]
    return [torch.as_tensor(x,dtype=t).unsqueeze(0) for x,t in zip(args,typ)],hand

class Aux(nn.Module):
    def __init__(self, dim, nc):
        super().__init__()
        self.scalars=nn.Sequential(nn.Linear(dim,dim),nn.SiLU(),nn.Linear(dim,4))
        self.cards=nn.Sequential(nn.Linear(2*dim,dim),nn.SiLU(),nn.Linear(dim,nc+1))
    def forward(self,joint,slots):
        return self.scalars(joint), self.cards(torch.cat((joint.expand(slots.shape[0],-1),slots),-1))

def run(args):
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
    head=Aux(32,len(vocab));opt=torch.optim.SGD(list(model.act_in_norm.parameters())+list(head.parameters()),lr=0.001)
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
    args.out.mkdir(parents=False,exist_ok=False)
    base_out=args.out/"v6a_base.pt";head_out=args.out/"v6a_head.pt"
    torch.save(fitted,base_out);torch.save({"schema":"v6a-head.v1","state_dict":head.state_dict(),"dim":32,"cardIndexPlusOne":True,"fields":list(SCALARS)},head_out)
    report={"schema":"v6a-train-smoke.v1","inputs":{"base":pin(args.base),"nativeActor":args.actor_sha.lower(),"capture":pin(args.data),"bank":BANK,"omega_core":CORE,"trainer":pin(__file__),"projectionProducer":producer_sha,"projectionSchema":GATE},"seeds":args.seeds,"episodes":2,"statuses":dict(statuses),"optimizerSteps":1,"sampledRows":len(rows),"categorical":{"unchanged":all_targets[0],"removedMasked":all_targets[-100],"changed":{str(k):all_targets[i+1] for k,i in vocab.items() if all_targets[i+1]}},"loss":gradloss,"signedScalarLoss":scalar_total,"categoricalLoss":ce_total,"nativeParityMaxAbs":maxerr,"gradientNorm":grad,"changedBaseKeys":changed,"probeLogitAfter":new_policy,"baseOutput":pin(base_out),"auxOutput":pin(head_out),"deployed":False,"nativeExportProduced":False,"skillClaim":False}
    (args.out/"receipt.json").write_text(json.dumps(report,indent=2),encoding="utf8");print(json.dumps(report))
def main():
    p=argparse.ArgumentParser()
    for k in ("data","base","bank","actor","out"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("data-sha","base-sha","actor-sha"):p.add_argument("--"+k,required=True)
    p.add_argument("--seeds",nargs=2,type=int,required=True);run(p.parse_args())
if __name__=="__main__":main()
