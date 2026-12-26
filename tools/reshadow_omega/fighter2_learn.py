"""Phase-complete control learner: seat-perspective multi-step + terminal advantage; no shaped reward."""
import collections,gzip,json,math,torch
from pathlib import Path
import torch.nn.functional as F
import overnight_fighter_train as old
from v6a_train_once import decode,view
PHS=('main','mulligan','prompt')
def ck(v,m):
    if not v:raise ValueError(m)
def mixed_adv(values,y,lam=.94):
    # Same seat only, terminal +/-1/0, gamma=1 (no reward for speed or an action type).
    # GAE includes changes in a pre-update, causal state-value estimate; half exact terminal MC anchors distant plays.
    tail=0.;out=[0.]*len(values)
    for i in range(len(values)-1,-1,-1):
        delta=(y if i==len(values)-1 else values[i+1])-values[i]
        tail=delta+lam*tail;out[i]=.5*(y-values[i])+.5*tail
    return out
def trim_actions(ins,n):
    # Trim only invalid trailing slots (decode has already verified contiguous mask). Bucket for batching.
    width=min(ins[6].shape[1],1<<(n-1).bit_length());return [*ins[:6],*[x[:,:width] for x in ins[6:]]]
def strata_key(deck,starts):return str(deck)+':'+str(int(starts))
def strata_base(stats,key):
    n,s=stats.get(key,[0,0]);return s/(n+4)
def learn(j,archive_path,cap,meta,dest):
    old.runtime();torch.manual_seed(j['initSeed']);p=Path(j['parentDir']);bank=old.js(j['rulesPath']);vocab={c['cardId']:c['index'] for c in bank['cards']}
    m=old.model(bank,64,2);m.load_state_dict(torch.load(p/'network.pt',map_location='cpu',weights_only=True),strict=True)
    a=old.FighterAux(64);ss=torch.load(p/'trainer.pt',weights_only=True,map_location='cpu');source=j['sourceGeneration'];ck(ss['step']==source and ss['schema'] in ('fighter-trainer-v1','fighter2-trainer/v1'),'trainer ancestry')
    a.load_state_dict(ss['aux'],strict=True);opt=old.optimizer(m,a);opt.load_state_dict(ss['opt'])
    # No initialization/reset of optimizer, its momentum, archive, auxiliary nets, or actor after cutover.
    stats=ss.get('strata',{});ck(set(stats)<=set(strata_key(d,f) for d in (0,1) for f in (0,1)) and all(type(n)==int and n>=0 and abs(s)<=n for n,s in stats.values()),'invalid strata')
    newstr={k:list(v) for k,v in stats.items()};arc=old.js(archive_path);newarc={k:list(v) for k,v in arc.items()}
    ck(len(arc)<=65536 and all(k.isdecimal() and str(int(k))==k and int(k)<65536 and len(z)==2 and 0<=z[1]<=z[0] for k,z in arc.items()),'unexpected archive')
    prevpol=m.pol_out.weight.detach().clone();prevval=m.wdl_out.weight.detach().clone();prevk=m.kind_emb.weight.detach().clone()
    groups=collections.defaultdict(list);counts=collections.Counter();seeds=[];deckwins=[0,0];draws=unsupported=all_prompts=visits=0;statsum=collections.Counter();spans=[]
    with gzip.open(cap,'rb') as fd:
        for l in iter(lambda:fd.readline(50_000_001),b''):
            ck(len(l)<=50_000_000,'episode cap');g=json.loads(l);e=len(seeds);ck(g['schema']=='fighter2-selfplay/v1' and g['complete'] is True and g['winner'] in (-2,0,1),'not real terminal')
            ck(e<len(j['seeds']) and g['seed']==j['seeds'][e] and g['actorSha']==j['parentFiles']['network.rnet'] and g['archiveSha']==j['parentFiles']['archive.json'] and g['decks']==[e%2,1-e%2],'episode provenance')
            ck(g['first'] in (0,1) and 0<len(g['rows'])<=1000 and 0<=g['unhandledPrompts']<=g['promptCount']<=900,'phase bounds')
            seeds.append(g['seed']);unsupported+=g['unhandledPrompts'];all_prompts+=g['promptCount'];phase=collections.Counter();rr=[[],[]]
            if g['winner']==-2:draws+=1
            else:deckwins[g['decks'][g['winner']]]+=1
            for ii,r in enumerate(g['rows'],1):
                pz=r['phase'];seat=r['seat'];ix=r['index'];n=r['legalCount'];b=r['before'];ck(pz in PHS and seat in (0,1) and r['ordinal']==ii and r['deck']==g['decks'][seat] and b['actor']==seat and 0<=r['turn']<1000,'phase POV')
                view(b,vocab);ins,_=decode(r['input'],n,ix,b,vocab);k=int(ins[6][0,ix]);sig=None
                if pz=='main':
                    ck(0<=k<8,'main kind');sigs=old.signature(ins,b,r['deck'],r['turn'],n);ck(sigs==r['signatures'],'main signature');bins=[old.bucket(s) for s in sigs];us=[old.u(arc.get(z,(0,0))) for z in bins];prior=us[ix]/sum(us);sig=bins[ix];visits+=sig in arc
                else:
                    kinds=ins[6][0,:n].tolist();ck(n>=2 and r['signatures']==[],'unobservable/forced control')
                    if pz=='mulligan':ck(n==2 and kinds==[10,11] and int(ins[7][0,0])==int(ins[7][0,1]) and int(ins[2][0,int(ins[7][0,0]),0])==4,'mulligan menu')
                    else:ck(all(i in (8,9,12) for i in kinds),'prompt menu')
                    prior=1./n
                ck(abs(prior-r['priorChosen'])<1.e-8,'behavior exploration mismatch')
                y=0 if g['winner']==-2 else (1 if g['winner']==seat else -1)
                ins=trim_actions(ins,n);x=dict(i=ins,n=n,k=k,ix=ix,prior=prior,qlog=r['logQ'],native=r['nativeChosen'],y=y,phase=pz,sig=sig,turn=r['turn'],sfeat=ins[2][0,0,[3,4,5,6,12,18,1,2]])
                counts[pz]+=1;phase[pz]+=1;rr[seat].append(x);groups[ins[6].shape[1]].append(x)
            ck(phase['prompt']==g['promptDecisions'] and phase['mulligan']>0,'missing policy phase')
            for seat,sr in enumerate(rr):
                ck(sr and sr[0]['phase']=='mulligan','no initial control');turns=[r['turn'] for r in sr if r['phase']=='main'];ck(turns,'no main turn');spans.append(max(turns)-min(turns))
                y=sr[0]['y'];key=strata_key(g['decks'][seat],seat==g['first']);bn=strata_base(stats,key);v=a.causal_value([r['sfeat'] for r in sr],[r['k'] for r in sr])
                base=[.75*z+.25*bn for z in v.detach().tolist()];ad=mixed_adv(base,y)
                for r,adv in zip(sr,ad):r['adv']=adv
                x=F.smooth_l1_loss(v,torch.full_like(v,float(y)),reduction='sum');statsum['causalValue']+=float(x.detach());(.15*x).backward()
                z=newstr.setdefault(key,[0,0]);z[0]+=1;z[1]+=y
                for k in {r['sig'] for r in sr if r['sig'] is not None}:
                    z=newarc.setdefault(k,[0,0.]);z[0]+=1;z[1]+=(y+1)/2
    N=sum(counts.values());ck(seeds==j['seeds'] and counts['main'] and counts['mulligan'] and len(newarc)<=65536 and (N,counts['prompt'],counts['mulligan'])==(meta['childRows'],meta['promptRows'],meta['mulliganRows']),'incomplete admitted control batch')
    tap={};h=m.pol_hid.register_forward_pre_hook(lambda _,xs:tap.update(joint=xs[0]));par=qerr=0.
    try:
        for group in groups.values():
            for k in range(0,len(group),16):
                rs=group[k:k+16];xx=[torch.cat([r['i'][z] for r in rs]) for z in range(11)];logits,wdl,_,*rest=m(*xx,training_mode=False,compute_aux=False);s=torch.arange(len(rs));ix=torch.tensor([r['ix'] for r in rs]);chosen=logits[s,ix];p=logits.softmax(1);lq=(.8*p[s,ix]+.2*torch.tensor([r['prior'] for r in rs])).log()
                par=max(par,float((chosen.detach()-torch.tensor([r['native'] for r in rs])).abs().max()));qerr=max(qerr,float((lq.detach()-torch.tensor([r['qlog'] for r in rs])).abs().max()));ck(par<.003 and qerr<.002,'native likelihood differs')
                y=torch.tensor([r['y'] for r in rs],dtype=torch.float);adv=torch.tensor([r['adv'] for r in rs]);pg=-(adv*lq).sum();vl=F.cross_entropy(wdl,y.long()+1,reduction='sum');ql=F.smooth_l1_loss(a.q(tap['joint'][s,ix]).squeeze(-1),y,reduction='sum');loss=pg+.35*vl+.25*ql;ck(bool(loss.isfinite()),'nonfinite loss');loss.backward()
                for name,vv in [('actor',pg),('wdl',vl),('branch',ql)]:statsum[name]+=float(vv.detach())
    finally:h.remove()
    pp=[*m.parameters(),*a.parameters()]
    for z in pp:
        if z.grad is not None:z.grad.div_(N)
    def norm(mod):return math.sqrt(sum(float(v.grad.detach().double().square().sum()) for v in mod.parameters() if v.grad is not None))
    ns={k:norm(m_) for k,m_ in [('policy',m.pol_out),('value',m.wdl_out),('causalMemory',a.memory),('actionReturn',a.q)]};ck(all(math.isfinite(z) and z>0 for z in ns.values()),'lost branch')
    torch.nn.utils.clip_grad_norm_(pp,1.,error_if_nonfinite=True);opt.step()
    changes={k:float((m.kind_emb.weight[k]-prevk[k]).detach().abs().max()) for k in range(8,13)}
    ck(not torch.equal(prevpol,m.pol_out.weight) and not torch.equal(prevval,m.wdl_out.weight) and max(changes[10],changes[11])>0 and not m.card_threat.any(),'gated parameters unchanged')
    dest=Path(dest);dest.mkdir(exist_ok=False);torch.save(m.state_dict(),dest/'network.pt');torch.save(dict(schema='fighter2-trainer/v1',step=source+1,aux=a.state_dict(),opt=opt.state_dict(),strata=newstr),dest/'trainer.pt')
    with torch.no_grad():m.export_rnet(str(dest/'network.rnet'))
    old.emit(dest/'archive.json',newarc)
    old.emit(dest/'metrics.json',dict(schema='fighter2-update/v1',generation=j['generation'],sourceGeneration=source,totalSteps=source+1,optimizerSteps=1,seeds=seeds,episodes=len(seeds),rows=N,cardThreatSum=0,actorDeckWins=deckwins,draws=draws,parentPt=j['parentFiles']['network.pt'],parentNative=j['parentFiles']['network.rnet'],parentTrainer=j['parentFiles']['trainer.pt'],dataSha=meta['dataSha'],phaseRows={p:counts[p] for p in PHS},unhandledPrompts=unsupported,promptCount=all_prompts,kindMaxDelta=changes,rowsWithPriorVisits=visits,archiveEntriesAfter=len(newarc),turnSpanPerSeat=spans,gradients=ns,lossPerRow={k:v/N for k,v in statsum.items()},maxNativeChosenError=par,maxLogBehaviorError=qerr,terminalMCWeight=.5,gaeLambda=.94,moveTypeReward=False,skillClaim=False))

