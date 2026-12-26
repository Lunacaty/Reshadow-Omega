"""R55. Discover two-stage, revisable policies from self-play.

For each legal action use only the same anonymised vector and contextual
embedding as the frozen fast policy. The score function (chosen minus
policy expectation) captures the direction a whole turn departed from
this policy. Learn paired early/late directions from adjacent own turns.
The discovery prior is NOT an outcome label: the exact game still has
to improve paired terminal outcomes in new worlds to authorise control.

The temporal prediction check compares the same mixtures, with and
without conditioning on a preceding public turn. It is not a strength
claim. No hand-authored move types, card ids or deck tests are used.
"""
from pathlib import Path
import argparse,struct,math
import numpy as np
import torch
from wave import V8RuleBank,semantics,save,sha,ROSTER
from remaining_turn import samples
from terminal_navigator import Prior,read

MODES=8
D=200
def centred(data,net):
    # Streaming, bounded to one original self-play batch. No ranking
    # information from the row order or from the sampled future is input.
    length=data["size"]
    base=np.r_[0,length.cumsum()]
    points=[];diagonal=[]
    z=data["state"][data["index"]]
    with torch.inference_mode():
        for start in range(0,len(length),1536):
            stop=min(start+1536,len(length));take=slice(start,stop)
            alphabet=data["event"][base[start]:base[stop]]
            sizes=length[take]; offsets=base[start:stop]-base[start]
            ix=np.repeat(np.arange(len(sizes)),sizes)
            x=torch.from_numpy(z[take]).cuda()
            actions=torch.from_numpy(alphabet).cuda().float()
            latent=net.clue(net.input(x).relu())[torch.from_numpy(ix).cuda()]
            h=(net.embedding(actions)+latent).relu()
            scores=net.emit(h).flatten().cpu().numpy()
            f=torch.cat((actions,h),1).cpu().numpy()
            assert f.shape==(len(scores),D)
            w=np.exp(scores-np.maximum.reduceat(scores,offsets)[ix])
            p=w/np.add.reduceat(w,offsets)[ix]
            mu=np.add.reduceat(p[:,None]*f,offsets,axis=0)
            a=f[offsets+data["selected"][take]]-mu
            points.append(a)
            # Expected local curvature for tying exploration to one
            # comparable logit budget per phase.
            diagonal.append(np.einsum("i,ij,ij->j",p,f,f)-np.einsum("ij,ij->j",mu,mu))
    g=data["first"][data["index"]]
    t=data["turn"][data["index"]]
    codes=g*256+t
    unique,order,counts=np.unique(codes,return_inverse=True,return_counts=True)
    if t.max()>=255:raise ValueError("window")
    turn=np.zeros((len(unique),D),np.float64)
    np.add.at(turn,order,np.concatenate(points))
    turn/=np.sqrt(counts[:,None])
    both=np.flatnonzero(np.diff(unique)==1)
    # Under a normal deal both arms give correlated windows. Split by
    # entire collection, and never let either arm cross the split.
    m=np.asarray(both)
    return turn[m],turn[m+1],np.sum(diagonal,axis=0),len(codes),counts[m],counts[m+1]

def fit(x,y,curve):
    # Ridge-whitened cross-covariance, not single-step PCA.
    dx=x.mean(0);dy=y.mean(0)
    cx=x-dx;cy=y-dy
    def whiten(points):
        u,v=np.linalg.eigh((points.T@points)/len(points)+.05*np.diag(curve)+np.eye(D)*.00032)
        return (v/np.sqrt(u)[None])@v.T
    wx,wy=whiten(cx),whiten(cy)
    u,s,vt=np.linalg.svd(wx@(cx.T@cy/len(cx))@wy)
    k=MODES//2
    raw=np.stack((wx@u[:,:k],wy@vt.T[:,:k]),axis=1).transpose(2,1,0)
    factors=np.stack([raw[i]*sign for i in range(k) for sign in (1.,-1.)])
    # Normalise for the measured variance of real turn residuals, not a
    # card-dependent value or a handcrafted preference.
    for j,data in enumerate((cx,cy)):
        factors[:,j]/=np.maximum((data@factors[:,j].T).std(0),1.e-6)[:,None]
    return factors,dx,dy,s[:k]

def check(x,y,F,center,alpha):
    # Paired predictive transfer: does turn t tell us anything about t+1?
    early=(x-center[0])@F[:,0].T
    late=(y-center[1])@F[:,1].T
    winner=early.argmax(1)
    rank=((late>late[np.arange(len(x)),winner,None]).sum(1)+1)
    def lse(a):
        return np.logaddexp.reduce(a,axis=1)
    marginal=lse(late*alpha)-math.log(MODES)
    cond=lse((late+early)*alpha)-lse(early*alpha)
    shift=cond-marginal
    shuffled=np.roll(early,177,axis=0)
    null=lse((late+shuffled)*alpha)-lse(shuffled*alpha)-marginal
    cov=[float(np.corrcoef(early[:,2*k],late[:,2*k])[0,1]) for k in range(MODES//2)]
    return dict(windows=len(x),scale=alpha,studentized_lift=float(shift.mean()),shuffled=float(null.mean()),
            matched=float((rank==1).mean()),top2=float((rank<=2).mean()),modes=np.bincount(winner,minlength=MODES).tolist(),corr=cov)

def run(c):
    torch.manual_seed(c.seed);torch.set_num_threads(1)
    c.out.mkdir();bank=V8RuleBank.from_json(c.bank)
    tab=c.out/"semantics.bin";semantics(tab,bank)
    before=read(c.fast/"summary.json")
    if not before["trial"] or sha(tab)!=sha(c.fast/"semantics.bin") or sha(c.fast/"prior.pt")!=before["sha"] or sha(c.fast/"prior.bin")!=before["binary"]:
        raise ValueError("unlocked base")
    base=Prior()
    base.load_state_dict(torch.load(c.fast/"prior.pt",map_location="cpu",weights_only=False)["model"])
    base.cuda().eval()
    protocol=dict(version="paired-axes-55",split="train",roster=ROSTER,rules=bank.rules_hash,
        seed=c.seed,fit=list(range(2,15)),tune=[15],hold=[16,17],ops=sha(__file__),parent=before["sha"],
        search="pair directions; online improvement judged against same deal, after opponent replies")
    save(c.out/"protocol.json",protocol)
    def update(done,phase):
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,
          roots=done,requested=16,steps=done,snapshots=0))
    records=[];sets=[]
    for group in (protocol["fit"],protocol["tune"],protocol["hold"]):
        rows=[]
        for i in group:
            data=samples(c.streams,i,bank)
            p=centred(data,base)
            rows.append(p);records.append(data["proof"])
            print("PAIR",i,len(p[0]),p[3],flush=True)
            del data;update(i-1,"learn")
        x,y,cur,n,_,_=zip(*rows)
        sets.append((np.vstack(x),np.vstack(y),np.sum(cur,axis=0)/sum(n)))
    if len({r["seed"] for r in records})!=len(records):raise ValueError("repeated seeds")
    F,m,n,spectrum=fit(*sets[0])
    tune=[check(*sets[1][:2],F,(m,n),a) for a in (.2,.35,.5,.8,1.2)]
    cal=max(tune,key=lambda q:q["studentized_lift"])
    diag=check(*sets[2][:2],F,(m,n),cal["scale"])
    eligible=bool(diag["studentized_lift"]>max(.001,diag["shuffled"]) and
                  diag["matched"]>1/MODES and all(x>0 for x in diag["corr"][:2]))
    # V8NAV001 unmodified base, then an optional signed latent footer.
    # Explicit parity witnesses at loading guard vector order and scales.
    factors=(F*cal["scale"]).astype("<f4")
    data=c.out/"intent.bin";b=(c.fast/"prior.bin").read_bytes()
    rng=np.random.default_rng(c.seed)
    sample=rng.normal(size=(2,D)).astype("<f4")*.1
    lookup=np.einsum("mpd,pd->mp",factors,sample).astype("<f4")
    assert np.isfinite(factors).all()
    with data.open("xb") as fp:
        fp.write(b);fp.write(b"V8CMD055")
        fp.write(factors.tobytes());fp.write(sample.tobytes());fp.write(lookup.tobytes())
    torch.save(dict(format=protocol["version"],base=before["sha"],vectors=torch.from_numpy(factors),
            spectrum=torch.from_numpy(spectrum),centers=torch.from_numpy(np.stack((m,n))),
            training=len(sets[0][0]),diagnostic=diag,one_pass=True),c.out/"intent.pt")
    out=dict(trial=eligible,records=records,rows=sum(r["events"] for r in records),
            training=len(sets[0][0]),spectrum=spectrum.tolist(),calibration=cal,diagnostic=diag,
            tune=tune,binary=sha(data),sha=sha(c.out/"intent.pt"),parent=before["binary"])
    print("DIAG",diag,eligible,flush=True)
    save(c.out/"summary.json",out);update(16,"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","streams","bank","fast"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
