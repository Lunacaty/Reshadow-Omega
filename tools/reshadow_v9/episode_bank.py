"""Linear, actor-visible episode records for learning option continuity.
Each frame has an action label and a position within its trajectory, but no
private opponent, future outcome, card ID signal or plan code in the tensors.
Labels and terminal scores always remain on the side, never in the forward.
"""
from collections import Counter,defaultdict
import gzip,struct,hashlib,json
import numpy as np
from .paired_evidence import FIELDS
from .wave_client import HandoffSample
MAGIC=b"V9EP1"
HEADER=struct.Struct("<9i")
COLUMNS=(*FIELDS,"old_logits")
def schema(e,t,a,m):
    if not (0<=e<8192 and 0<=t<32768 and 1<a<32768 and 0<=m<1048576):
        raise ValueError("invalid frame sizes")
    return [("f",(98,)),("f",(e,128)),("i",(e,)),("f",(t,32)),("i",(t,)),("i",(t,)),
            ("f",(a,36)),("i",(a,)),("i",(a,)),("i",(a,)),("i",(a,)),
            ("i",(a+1,)),("i",(m,)),("f",(a,))]
def valid(arrays,raw):
    x=arrays[-1];p=arrays[-3]
    if (not np.isfinite(x).all()or x.argmax()!=raw or p[0] or
        (np.diff(p)<0).any() or p[-1]!=len(arrays[-2])):raise ValueError("damaged menu")

class Episodes:
    syllabus=True
    def __init__(self,folder):
        self.f=gzip.open(folder/"episodes.v9.gz","xb",compresslevel=2)
        self.f.write(MAGIC);self.index=[]
    def __enter__(self):return self
    def __exit__(self,*exc):self.f.close()
    def observe(self,p,t,raw,role,pick,arrays):
        n=len(arrays[6]);sizes=len(arrays[1]),len(arrays[3]),n,len(arrays[-2])
        slate=getattr(self,"slate",False)
        if (p<0 or t<0 or (abs(role) not in (5,6,7,8) if slate else role not in (5,6,-6)) or
            min(raw,pick)<0 or max(raw,pick)>=n or role==5 and raw!=pick):
            raise ValueError("invalid action")
        valid(arrays,raw)
        ct=(p,role,t,raw,pick,*sizes)
        self.f.write(HEADER.pack(*ct))
        blob=bytearray()
        for (dt,shape),v in zip(schema(*sizes),arrays,strict=True):
            if v.shape!=shape:raise ValueError("wrong public field")
            blob.extend(np.asarray(v,dtype="<"+dt,order="C").tobytes())
        self.f.write(blob)
        # Used for pre-intervention identity only; omit old logits, whose
        # final low bits can depend on permissible inference batching.
        self.index.append((p,role,t,raw,pick,n,hashlib.sha256(blob[:-4*n]).hexdigest()))

def frames(file):
    with gzip.open(file,"rb")as z:
        if z.read(len(MAGIC))!=MAGIC:raise ValueError("wrong episode file")
        k=0
        while True:
            blob=z.read(HEADER.size)
            if not blob:break
            if len(blob)!=HEADER.size:raise ValueError("short header")
            p,r,t,raw,pick,*dims=HEADER.unpack(blob)
            arr=[]
            for dt,shape in schema(*dims):
                n=4*int(np.prod(shape))
                x=z.read(n)
                if len(x)!=n:raise ValueError("short data frame")
                arr.append(np.frombuffer(x,dtype="<"+dt).reshape(shape).copy())
            valid(arr,raw)
            s=HandoffSample(parent_id=p,version=0,k=t,arm_role=abs(r),seat=0,turn=t,
                    a=pick,b=raw,is_handoff=False,is_natural_student=False,**dict(zip(COLUMNS,arr,strict=True)))
            s.step=k;s.proof=r<0;k+=1
            yield s

def close(root,bank,r,roster):
    if not bank.f.closed:raise ValueError("tainted book")
    n=r.cost["complete_prefix"]
    def idx(q):
        data={(z["parent"],z["role"]):z for z in q}
        if set(data)!={(p,k)for k in (5,6)for p in range(n)}or len(data)!=len(q):raise ValueError("incomplete pairs")
        return data
    if r.samples or r.cost["fork_fallbacks"]or r.cost["scheduled_transitions"]or r.cost["uniform_transitions"]:
        raise ValueError("mixed protocol")
    arm=idx(roster)
    facts=idx(r.cost["axis_rows"])
    ends=idx([dict(parent=a["parent_id"],role=a["arm_role"],score=a["score"]if a["score"]in(0,.5,1)else None) for a in r.finished])
    keys=defaultdict(list)
    for i,(p,role,*_) in enumerate(bank.index):keys[p,abs(role)].append(i)
    found=set()
    stat=Counter()
    with gzip.open(root/"wave/public_lines.jsonl.gz","rt",encoding="utf8")as f:
        for line in f:
            z=json.loads(line);k=z["parent"],z["role"];act=k[1]==6
            a=facts[k]
            if k in found or not (
                a["axis"]==a["solver"]==a["pressure"]==act and a["mull"]==1 and
                a["eligible"]==a["subsets"] and bool(a["subsets"])==(act and not getattr(bank,"stagger",False)) and
                bool((a["gate"] or {}).get("enabled"))==act and
                a["asked"]==len(keys[k]) and a["forced"]+a["asked"]==len(z["rows"]) and
                z["rows"][0]["b"]["move"]=="Mulligan" and
                sum(x["b"]["pick"]!=x["b"]["raw"]for x in z["rows"])==a["edits"] and
                (act or not (a["edits"] or a["attempts"]))):
                raise ValueError("inconsistent teacher coverage")
            if getattr(bank,"stagger",False):
                if (not 1<=a["onset"]<=7 or a["onset"]!=facts[k[0],5]["onset"] or
                      any((v["b"]["raw"]!=v["b"]["pick"] or v["b"]["calls"]!=0)
                          for v in z["rows"] if v["b"]["turn"]<a["onset"])):
                    raise ValueError("unpaired prefix")
            elif a.get("onset",0):raise ValueError("stale prefix")
            found.add(k)
            if act:
                for col in ("attempts","eligible","proofs","edits","asked","forced","proof_edits","typed","profile"):
                    stat[col]+=a[col]
                stat["events"]+=len(z["rows"])
                stat["guard"]+=len(a["gate"]["changes"])
                stat["fifty"]+=len(z["rows"])>=50
            for i,x in zip(keys[k],(x["b"]for x in z["rows"]if x["b"]["legal"]>1),strict=True):
                sign=-1 if x["why"]=="verified-solver"else 1
                if bank.index[i][:6]!=(k[0],k[1]*sign,x["turn"],x["raw"],x["pick"],x["legal"]):
                    raise ValueError("wrong sequence")
    if keys.keys()!=arm.keys()or found!=arm.keys():raise ValueError("missing trace")
    pairs=[]
    for p in range(n):
        left,right=[keys[p,r]for r in (5,6)]
        if arm[p,5]["opening_sha256"]!=arm[p,6]["opening_sha256"]:raise ValueError("not paired")
        before,after=[ends[p,r]["score"]for r in (5,6)]
        j=0;identical=True
        for i,k in zip(left,right):
            u,v=bank.index[i],bank.index[k]
            if u[-1]!=v[-1]or u[3]!=v[3]:identical=False
            if u[4]!=v[4]:break
            j+=1
        else:
            if len(left)!=len(right) or before!=after:raise ValueError("no decision changed but result diverged")
            j=-1
        stat["different"]+=j>=0
        stat["identity_failure"]+=not identical
        if before is None or after is None:stat["unknown"]+=1
        else:
            stat["resolved"]+=1;stat["before"]+=before;stat["after"]+=after
            stat["better"]+=after>before;stat["worse"]+=after<before;stat["net"]+=after-before
        pairs.append(dict(parent=p,first=j,same_inputs=identical,old=before,new=after,flat=left,guided=right))
    return pairs,dict(stat)
