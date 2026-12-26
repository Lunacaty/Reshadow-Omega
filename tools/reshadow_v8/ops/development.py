"""Compare actions and their executable continuations on shared public priors."""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import game_stream,inputs,direct,save,sha,V8RuleBank,semantics,verify_rule_compatibility,load_v8_checkpoint
from chance_arms import Integrator
from producer import Producer,project_public
from turn_value import Temporal
from open_league import ci
from appointment import Apprentice,projection,estimate

def situation(g,entity,ep,move):
    row=torch.arange(len(g),device=g.device)
    selfcard=entity[:,:,0]>0
    selfhand=selfcard&(entity[:,:,1]>0)&~ep
    scene=[g[:,1]*20,g[:,2]*20,g[:,3]*10,g[:,4]*10,g[:,8]*10,g[:,5]*2,
           move[:,8]*10,selfhand.float().sum(1)]
    for own in (True,False):
        mask=((entity[:,:,2]>0)&(selfcard==own)&~ep).float()
        scene.extend([mask.sum(1),*(10*(mask*entity[:,:,k]).sum(1) for k in (7,8)),
                      (mask*entity[:,:,13]).sum(1)])
    return move[:,36:68],entity[:,:,20:52],selfhand,torch.stack(scene,1)



class Survey:
    def __init__(self,c,bank,tab,seats,active,start):
        self.actor,self.meta=load_v8_checkpoint(c.init,"cuda");self.actor.eval()
        self.apprentice=None
        if c.apprentice:
            self.apprentice,receipt=load_v8_checkpoint(c.apprentice,"cuda")
            self.apprentice.eval()
            verify_rule_compatibility(bank,None,ckpt_meta=receipt)
            if receipt.get("mentor_base")!=sha(c.init) or receipt.get("mentor_generation")!=c.generation:
                raise ValueError("mismatched behavior parent")
            if any(not torch.equal(v,self.apprentice.state_encoder.state_dict()[k])
                   for k,v in self.actor.state_encoder.state_dict().items()):
                raise ValueError("changed recurrent state")
        self.initial=Integrator(c,bank,tab)
        w=torch.load(c.critic,map_location="cuda",weights_only=True)
        if w["life"]!=sha(c.life) or w["rules"]!=bank.rules_hash:raise ValueError("timing model mismatch")
        self.value=Temporal(self.initial.life,w["width"]).cuda().eval();self.value.load_state_dict(w["state"])
        n=len(seats)
        self.seats=torch.as_tensor(seats,device="cuda")
        self.active=torch.as_tensor(active,device="cuda")
        self.start=torch.as_tensor(start,device="cuda")
        self.arms=6 if c.portfolio else 4 if c.route else 3
        self.stride=1+3*self.arms
        self.portfolio=c.portfolio
        self.rivals=[]
        if getattr(c,"rivals",None):
            if not c.portfolio or len(c.rivals)!=3 or c.count%4:
                raise ValueError("exactly three role-agnostic reference rivals")
            generations=set()
            for path in c.rivals:
                model,descriptor=load_v8_checkpoint(path,"cuda")
                verify_rule_compatibility(bank,None,ckpt_meta=descriptor)
                if (descriptor.get("mentor_base")!=sha(c.init) or
                    any(not torch.equal(v,model.state_encoder.state_dict()[k])
                        for k,v in self.actor.state_encoder.state_dict().items())):
                    raise ValueError("incompatible rival")
                generations.add(descriptor["mentor_generation"])
                self.rivals.append(model.eval())
            if len(generations)!=3:raise ValueError("duplicate rival")
            # Physical rivals are assigned independently of policy, hands,
            # actor, decks and hidden draws. Both branches share the rival.
            # Hypothetical opponents do NOT receive the drawn rival index.
            grid=np.random.default_rng(c.seed+723023).permutation(c.count)%4
            self.opponent=torch.as_tensor(grid.repeat(2),device="cuda")
        self.program=None
        if getattr(c,"program",None):
            from recurrent_plan import ForkedProgram
            self.program=ForkedProgram(c,bank,n,self.stride)
        self.terminal=None
        if getattr(c,"sequence",None):
            from planning_sequence import SharedClosing
            self.terminal=SharedClosing(c,self.program)
        self.route=None
        self.route_trace=[]
        self.bridge=c.bridge
        self.demand=c.demand
        self.exchange=c.exchange
        self.harvest=bool(getattr(c,"harvest",None))
        self.merge=c.merge and not self.harvest
        self.order=bool(getattr(c,"ordered",None))
        self.compare=c.compare or getattr(c,'field','off')=='paired' or bool(getattr(c,"opposed",False))
        self.student=None
        if c.learn_live:
            from playbook import Playbook
            self.student=Playbook()
        self.pacts=[]
        self.recorder=None
        if c.evidence:
            from program_evidence import Recorder
            self.recorder=Recorder()
        self.expiry=torch.zeros(n,dtype=torch.long,device="cuda")
        if self.bridge:
            from bridge_controller import Controller
            if self.harvest:
                if self.order:
                    from ordered_controller import Joint
                    self.route=Joint(c,bank,self.stride*n,self.active)
                else:
                    from harvest_policy import Harvest
                    self.route=Harvest(c,bank,self.stride*n)
            elif getattr(c,"motif",False):
                from motif_controller import Ensemble
                self.route=Ensemble(c,bank,self.stride*n)
            else:self.route=Controller(c,bank,self.stride*n)
        elif c.route:
            from route_control import Executor
            self.route=Executor(c,bank,self.stride*n)
        self.mem=torch.zeros(2*self.stride*n,self.actor.cfg.d_model,device="cuda")
        self.hist=torch.zeros(self.stride*n,w["width"],device="cuda")
        self.pending=torch.zeros(n,2,w["width"],device="cuda")
        self.trigger=torch.zeros(n,dtype=torch.bool,device="cuda")
        self.turn=torch.zeros(n*self.stride,dtype=torch.long,device="cuda")
        self.at=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.starts=torch.full((n,3),-1,dtype=torch.long,device="cuda")
        self.slots=torch.arange(1,self.stride,device="cuda")
        self.queries=[];self.trace=[];self.discovery=[];self.visits=[]
        self.combine=c.combine
        self.openings={}
        self.opening_roundoff=0
        if not c.bridge:
            p=torch.load(c.producer,map_location="cuda",weights_only=True)
            if p["rules"]!=bank.rules_hash or p["reference"]!=sha(c.init) or p["architecture"]!="producer-v1":
                raise ValueError("unmatched proposed object vocabulary")
            self.minimum=float(p["stats"]["future_joint"]["observed"])
            self.creator=Producer(p["width"]).cuda().eval();self.creator.load_state_dict(p["state"])
        if c.combine:
            self.state=w=torch.load(c.alloc,map_location="cuda",weights_only=True)
            if (w["kind"]!="turn-credit-priority-v1" or w["source"]!=sha(Path(__file__).with_name("appointment.py"))
                or w["life"]!=sha(c.life) or w["bank"]!=bank.rules_hash):raise ValueError("incompatible allocator")
            self.voters=[]
            for h in w["models"]:
                model=Apprentice(w["width"]).cuda().eval();model.load_state_dict(h);self.voters.append(model)

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();actor=q[:,1].long();t=q[:,4].long()
        slot=q[:,8].long();resolution=q[:,9].long()
        u=self.stride*j+slot;k=2*u+actor
        real=slot==0;own=actor==self.seats[j]
        live=own&real
        active=self.active[j]
        opening=live&(self.starts[j,0]<0)
        rows=torch.arange(len(j),device="cuda")
        update=real&self.trigger[j]&(resolution>0)
        r=j[update]
        decision=resolution[update]
        first_changed=(decision==1)|(decision==(4 if self.route else 3))|(decision==6)
        self.hist[self.stride*r]=self.pending[r,first_changed.long()]
        self.trigger[r]=False
        if self.program is not None and len(r):
            self.program.resolve(r,first_changed)
        if getattr(self,"coach",None) is not None and len(r):
            self.coach.resolve(r,first_changed)
        if self.route:
            # The real anchor is initialized before the forks. Only activate
            # it on a continuation vote. Nothing from a child's GRU leaks.
            self.route.stopped[self.stride*r]=decision<3
            # The sibling and the physical player construct the same
            # contract from the proposal, prior to any simulated actions.
            if self.bridge and self.route.revision is not None:
                self.route.confirm(self.stride*r,first_changed)
            if self.harvest:self.route.activate(self.stride*r,decision,first_changed)
            if getattr(self,"amendment",None) is not None:
                self.amendment.resolve(self,r,decision)
            if self.merge:
                chosen=r[decision>=5]
                self.route.goal[self.stride*chosen]=4+self.expiry[chosen]
        scores,m,actor_view=direct(self.actor,g,x,y,ep,pad,self.mem[k]);self.mem[k]=m
        # Both physical siblings and all of their hypotheses start with
        # the same student. Only one sibling receives the strategy planner.
        # Opening and opponent remain fixed. Context is still computed by
        # the original, byte-identical encoder on the actual public history.
        if self.apprentice is not None:
            use=torch.where(own&(t>0)&(q[:,3]>1))[0]
            if len(use):
                child,_=self.apprentice.public_actions(actor_view[use],y[use],legal_pad_mask=pad[use],
                           with_pairs=False,global_vec=g[use],entity_feats=x[use],entity_pad_mask=ep[use])
                scores[use]=child.to(scores.dtype)
        if self.rivals:
            # Each price comparison considers the same three public response
            # policies, one per resampled hidden world. Fork memory is reset
            # for the rival, never copied from actual private observations.
            rival=torch.where(real,self.opponent[j],1+(slot-1)//self.arms)
            for ix,model in enumerate(self.rivals,1):
                rr=torch.where(~own&(t>0)&(q[:,3]>1)&(rival==ix))[0]
                if len(rr):
                    qv,_=model.public_actions(actor_view[rr],y[rr],legal_pad_mask=pad[rr],
                              with_pairs=False,global_vec=g[rr],entity_feats=x[rr],entity_pad_mask=ep[rr])
                    scores[rr]=qv.to(scores.dtype)
        if self.program is not None:
            public=slab[:,end:end+24*(e+a)].view(len(j),e+a,24).to("cuda")
            scores,stage=self.program.rank(u,t,g,x,y,public,pad,ep,own,(slot>0)&(q[:,6]==2),scores)
        # A learned close is shared by the reference, the candidate and
        # every simulated controller. Never import a future action or a
        # score from a sampled child into the live policy's memory.
        close_claim=torch.zeros_like(own)
        if self.terminal is not None:
            close_claim=self.terminal.apply(g,x,y,actor_view,ep,pad,scores,stage,real)
        # V8C1: the policy correction sees only the acting side's public
        # history, before assignment of imaginary futures or their votes.
        coach=getattr(self,"coach",None)
        if coach is not None:
            scores,extra_stage=coach.rank(u,t,g,x,y,actor_view,public,pad,ep,own,
                          (slot>0)&(q[:,6]==2),real,scores,close_claim)
        logits=scores.masked_fill(pad,-torch.inf);base=logits.argmax(1)
        picked=base.clone();other=torch.full_like(j,-1)
        if self.terminal is not None and opening.any():
            # Identical public opening to the sealed deployment controller.
            z=j[opening];orig=base[opening]
            self.starts[z]=torch.stack((orig,orig,torch.zeros_like(orig)),1)
        elif opening.any():
            ix=torch.where(opening)[0];z=j[ix]
            if not (q[ix,3]==16).all() or (t[ix]!=0).any():raise ValueError("unexpected first choice")
            ex=slab[:,end:end+24*(e+a)].to("cuda").view(len(j),e+a,24)
            hand=torch.cat((x[ix],ex[ix,:e]),2);actions=torch.cat((y[ix,:16],ex[ix,e:e+16]),2)
            mean,agree,adjust,ok=self.initial.plans(hand,actions,slab[:,-96:].to("cuda")[ix],base[ix])
            robust=agree.clamp_max(.5).minimum(adjust)
            best,choice=robust.max(1)
            # Identical visible copies can yield equivalent menus. Use
            # the lowest menu index under score differences below 1e-6.
            tie=(robust>=best[:,None]-1e-6)&(robust>0)
            choice=tie.long().argmax(1)
            picked[ix]=torch.where(ok&(best>0),choice,base[ix])
            self.starts[z]=torch.stack((base[ix],picked[ix],ok.long()),1)
            # Same visible hand, public draw law, reference and offer list
            # imply the same decision. Cache by observable bytes only. Avoid
            # cross-batch rounding in the 16 x 72 quadrature. No pairing
            # identity, hidden card order or result can enter the cache key.
            initial=self.starts[z].cpu().numpy()
            visible=hand.cpu().numpy()
            options=actions.cpu().numpy()
            for offset,row in enumerate(ix.cpu().tolist()):
                n=int(head[row,2])
                key=(int(initial[offset,0]),slab[row,:16].numpy().tobytes(),
                     visible[offset,:n].tobytes(),options[offset].tobytes(),
                     slab[row,-96:].numpy().tobytes())
                index=int(initial[offset,1])
                same=self.openings.setdefault(key,index)
                if index!=same:
                    self.opening_roundoff+=1
                    picked[row]=same
                    self.starts[z[offset],1]=same

        def observe(ix,finish):
            h=x[ix];gl=g[ix];isboard=(h[:,:,2]>0)&~ep[ix];selfside=h[:,:,0]>0
            hand=(h[:,:,1]>0)&selfside&~ep[ix]
            # Same physical observable ordering and axis scaling as E166.
            gv=torch.stack((t[ix].float()/12,torch.full_like(gl[:,0],float(finish)),gl[:,1],gl[:,2],gl[:,3],
                  gl[:,4],gl[:,5],gl[:,8],hand.sum(1)/9,isboard.sum(1)/10),1)
            props=torch.stack((selfside.float(),h[:,:,7],h[:,:,8],h[:,:,13]),2)
            z=self.value.token(h[:,:,20:52])
            args=(gv,z,h[:,:,6],hand,z,props,isboard)
            val,_,nxt,_=self.value(*[r.unsqueeze(1) for r in args],prior=self.hist[u[ix]][None])
            return val[:,0].softmax(-1)[:,4:].sum(1),nxt[0]

        main=own&(t>0)&(y[:,0,0]>=0)
        # Menus for choices are separately represented by a negative kind.
        first=main&(self.turn[u]!=t)
        leaf=(slot>0)&(q[:,6]==2)
        ix=torch.where(first|leaf)[0]
        if len(ix):
            val,nxt=observe(ix,False);self.hist[u[ix]]=nxt;self.turn[u[ix]]=t[ix]
            priced=leaf[ix]
            other[ix[priced]]=-2-(val[priced]*1000000).round().long()
        info=slab[:,end+24*(e+a):-96].to("cuda").reshape(len(j),a,2).long()
        uses=info[:,:,0];held=info[:,:,1]
        original=uses[rows,base]
        age=t-self.at[j]
        duration=torch.where(real,(resolution==1).long()+2*(resolution==3).long(),(slot-1)%3)
        protected=main&~leaf&(self.at[j]>=0)&(age>=0)&(age<duration)&(self.route is None)
        locked=(held>0)&protected[:,None]
        if locked.any():
            free=(~locked)&~pad
            picked=torch.where(protected&free.any(1),logits.masked_fill(~free,-torch.inf).argmax(1),picked)
        # A hypothetical public finishing line is usable by both real
        # policies and by all coupled continuations on equal terms. A projected
        # win takes precedence over any reservation; log any broken plan.
        advice=own&(q[:,7]==1)&(q[:,5]>=0)
        chosen=q[:,5].long().clamp_min(0)
        if advice.any():
            closed=advice&locked[rows,chosen]
            self.visits.append(torch.stack((j[advice],slot[advice],t[advice],picked[advice],
                  chosen[advice],closed[advice]),1).int().cpu().numpy())
            picked=torch.where(advice,chosen,picked)
        possible=live&(active|self.compare)&~advice&~close_claim&main&(q[:,6]==1)&(t>=self.start[j])
        defer=torch.zeros_like(j)
        if self.route:
            route=self.route
            # No continuation past the last turn priced by the engine.
            dt=t-route.clock[u]
            bound=(route.clock[u]>=0)&~route.stopped[u]&(dt>=0)&(dt<=2)&(route.used[u]<route.span)
            if self.bridge:bound&=(dt<=route.goal[u]-4)
            reserved=self.expiry[j]>0
            if self.portfolio:
                reserved&=torch.where(real,resolution>=5,(slot-1)%self.arms>=4)
            if self.harvest:reserved=torch.zeros_like(reserved)
            elif self.demand or self.exchange:
                # Retain a *set* taken from the same complete line, not a
                # repeat of independent hold votes. Expiry is a hard limit.
                if self.merge:
                    # A carrying controller does not vanish on its release
                    # turn. Switch from preserving the exchange to actually
                    # executing the learned endpoint, in the now-visible state.
                    in_contract=bound&reserved&own
                    reserved=reserved&(dt<self.expiry[j])
                else:
                    bound&=(~reserved)|(dt<self.expiry[j])
                free=(held==0)&~pad
                avoid=logits.masked_fill(~free,-torch.inf).argmax(1)
                conflict=main&~advice&(held[rows,base]>0)&free.any(1)
                execute=bound&reserved&conflict
                ed=torch.where(execute)[0]
                if len(ed):
                    self.route_trace.append(torch.stack((j[ed],slot[ed],t[ed],dt[ed],picked[ed],
                        avoid[ed],route.stopped[u[ed]],advice[ed]),1).int().cpu().numpy())
                    picked[ed]=avoid[ed]
            possible&=~bound
            f=slab[:,end:end+24*(e+a)].view(len(j),e+a,24).to("cuda")
            fi=torch.where(own&bound&~reserved&(t>0)&(q[:,3]>1))[0]
            if len(fi):
                ent=torch.cat((x[fi],f[fi,:e]),2).half().float()
                acts=torch.cat((y[fi],f[fi,e:]),2).half().float()
                state,menu=route.view(g[fi].half().float(),ent,ep[fi],acts)
                before=picked[fi]
                if self.harvest:
                    packet=(u[fi],t[fi],state,menu,pad[fi],ent,ep[fi],uses[fi],held[fi],
                                         before,logits[fi],advice[fi]|close_claim[fi])
                    if self.order:
                        chosen=route.follow_intent(*packet,(g[fi],x[fi],y[fi],actor_view[fi],leaf[fi]))
                    else:chosen=route.realise(*packet)
                else:chosen,diag=route.follow(u[fi],t[fi],state,menu,pad[fi],before,advice[fi])
                picked[fi]=chosen
                self.route_trace.append(torch.stack((j[fi],slot[fi],t[fi],dt[fi],
                        before,chosen,route.stopped[u[fi]],advice[fi]),1).int().cpu().numpy())
            if self.merge:
                touched=torch.where(real&in_contract&(q[:,3]>1))[0]
                if len(touched):
                    p=touched
                    self.pacts.append(torch.stack((j[p],self.at[j[p]],t[p],self.expiry[j[p]],
                        reserved[p],held[p,base[p]]>0,base[p],picked[p],resolution[p],route.stopped[u[p]]),
                        1).int().cpu().numpy())
        ix=torch.where(possible)[0]
        proposal=torch.full_like(j,-1)
        develop=torch.zeros_like(possible)
        endpoint=torch.zeros_like(j)
        if len(ix):
            # Learned ranking of first appearance -> later joint exercise.
            # This ranks which alternatives deserve simulation, not whether
            # to play them. A new object is not a reward.
            if not self.route:f=slab[:,end:end+24*(e+a)].view(len(j),e+a,24).to("cuda")
            ent=torch.cat((x[ix],f[ix,:e]),2).half().float()
            acts=torch.cat((y[ix],f[ix,e:]),2).half().float()
            if self.bridge:
                state,menu=route.view(g[ix].half().float(),ent,ep[ix],acts)
                index,has,goals,prev,strength=route.propose(state,menu,pad[ix],base[ix],uses[ix])
                if self.harvest:
                    index,has=route.offer(uses[ix],base[ix],pad[ix],logits[ix],index,has)
                    goals=torch.full_like(goals,6)
                if self.exchange:
                    # Multiple public successor roles for the same source
                    # compete even if the baseline prefers one unconditionally.
                    # Column 12 is a transient visible slot, never a card ID.
                    row=torch.arange(len(ix),device=base.device)
                    role=acts[:,:,172:]
                    now=role[row,base[ix]]
                    subject=acts[row,base[ix],12]
                    alternatives=((subject[:,None]>0)&(subject[:,None]==acts[:,:,12])
                        &(now[:,19,None]>0)&(role[:,:,19]>0)&~pad[ix]
                        &(role!=now[:,None]).any(2))
                    replace=alternatives.any(1)
                    rival=logits[ix].masked_fill(~alternatives,-torch.inf).argmax(1)
                    index=torch.where(replace,rival,index)
                    goals=torch.where(replace&~has,torch.full_like(goals,5),goals)
                    has|=replace
                if self.order:
                    index,has=route.suggest(j[ix],t[ix],g[ix],x[ix],y[ix],actor_view[ix],ep[ix],pad[ix],
                                            uses[ix],base[ix],logits[ix],index,has)
                endpoint[ix]=6 if self.harvest else goals
            else:
                scene=project_public(g[ix].half().float(),ent,ep[ix])
                prediction,conditional=self.creator(scene,acts)
                probability=prediction.softmax(2)
                joint=probability[:,:,4].masked_fill(pad[ix]|(acts[:,:,7]>0),0.)
                rs=torch.arange(len(ix),device=base.device)
                prev=joint[rs,base[ix]]
                # Prefer demonstrated future co-use. Break near ties among
                # equivalent acquisitions by the actor's own preferences.
                uplift=joint-prev[:,None]
                okay=(uplift>self.minimum)&~pad[ix]&(acts[:,:,7]<=0)
                peak=uplift.masked_fill(~okay,-1.).max(1).values
                shortlist=okay&(uplift>=(peak-.1*self.minimum)[:,None])
                index=logits[ix].masked_fill(~shortlist,-torch.inf).argmax(1)
                has=shortlist.any(1)
                strength=joint[rs,index]
            proposal[ix[has]]=index[has]
            develop[ix[has]]=True
            self.discovery.append(torch.stack((j[ix],t[ix],base[ix],index,has,prev,strength,
                                       y[ix,base[ix],7],y[ix,index,7]),1).float().cpu().numpy())
        if self.demand:
            if self.demand=="only":
                proposal.fill_(-1)
                develop.zero_()
            issue=possible&conflict
            proposal[issue]=avoid[issue]
            defer[issue]=held[issue,base[issue]]
            develop|=issue
        legal=((uses&original[:,None])==0)&~pad
        ballot=possible&~develop&(original>0)&(y[rows,base,0]>0)&legal.any(1)&self.combine
        ix=torch.where(ballot)[0]
        if len(ix):
            best=logits[ix].masked_fill(~legal[ix],-torch.inf).argmax(1)
            f=situation(g[ix],x[ix],ep[ix],y[ix,base[ix]])
            ender=y[ix,best,7]>0
            view=projection(self.initial.life,*f,ender)
            labels=estimate(view,self.state,self.voters)
            keep=labels[:,3]>=self.state["cut"]
            proposal[ix[keep]]=best[keep]
        schedule=getattr(self,"offer_window",None)
        if schedule is not None:
            proposal=schedule.filter(j,t,proposal,real)
        timing=getattr(self,"timing_trial",None)
        if timing is not None:
            proposal=timing.schedule(j,t,base,proposal,g,actor_view,x,y,f,ep,pad,logits)
        amendment=getattr(self,"amendment",None)
        if amendment is not None:
            if not self.harvest or self.order or self.merge or self.demand or self.student is not None:
                raise ValueError("reschedule needs frozen public execution")
            # A real intervention may only be proposed when the old release
            # is due. Its incumbent is the action of the actual contract,
            # not an actor retroactively substituted before that contract.
            window=live&main&bound&(q[:,6]==1)&~advice&~close_claim
            base=amendment.offer(self,window,j,u,t,base,picked,proposal,develop,endpoint)
        ask=proposal>=0
        ix=torch.where(ask)[0]
        if len(ix):
            alt=proposal[ix];z=j[ix]
            other[ix]=alt+4096*develop[ix].long();self.at[z]=t[ix]
            # R42. Keep the original offer, route binding and pre-action
            # snapshots. Only the source of the chosen program changes.
            selector=getattr(self,"direct_program",None)
            if selector is not None:
                if self.student is not None or not self.harvest or not self.portfolio or self.order:
                    raise ValueError("direct program requires the frozen inference executor")
                pair=torch.stack((base[ix],alt),1)
                packet=(g[ix],actor_view[ix],x[ix],y[ix],f[ix],ep[ix],pad[ix],logits[ix],pair)
                decision=(selector.intervene(z,t[ix],*packet) if hasattr(selector,"intervene")
                          else selector(*packet))
                if ((decision<0)|(decision>=6)|(alt>=4096)).any():raise ValueError("program wire")
                other[ix]=alt+4096*(decision+2)
            h=self.hist[u[ix]]
            self.pending[z]=h[:,None].expand(-1,2,-1)
            self.trigger[z]=True
            for col,selected in enumerate((base[ix],alt)):
                instant=y[ix,selected,7]>0
                if instant.any():
                    _,last=observe(ix[instant],True)
                    self.pending[z[instant],col]=last
            child=u[ix,None]+self.slots[None]
            # A free intervention gets two arms per sampled world (six
            # children); an explicit reservation uses the original nine.
            if self.route:
                self.expiry[z]=endpoint[ix]-4 if self.exchange else defer[ix]
                if self.merge:
                    # The execution-now proposal competes against carrying
                    # one turn. The latter must pay the price of waiting.
                    self.expiry[z]=self.expiry[z].clamp(min=1,max=2)
                world_arm=(self.slots-1)%self.arms
                pick=(world_arm&1)[None]
                # The engine has applied the chosen first move by the next
                # packet. E185 represents it in the anchor, never twice.
                root=u[ix]
                if self.bridge:
                    route.open(root,child,t[ix],endpoint[ix])
                    if self.harvest:
                        obj=torch.cat((x[ix],f[ix,:e]),2).half().float()
                        full=torch.cat((y[ix],f[ix,e:]),2).half().float()
                        anchor,menu=route.view(g[ix].half().float(),obj,ep[ix],full)
                        pair=torch.stack((base[ix],alt),1)
                        route.bind_contract(root,child,pick,world_arm,anchor,menu,pad[ix],obj,ep[ix],uses[ix],pair)
                        if self.order:route.bind_order(root,child,world_arm,g[ix],actor_view[ix],obj,ep[ix],uses[ix],pair)
                    if route.revision is not None:
                        obj=torch.cat((x[ix],f[ix,:e]),2).half().float()
                        pair=torch.stack((base[ix],alt),1)
                        selected=torch.cat((y[ix[:,None],pair],f[ix[:,None],e+pair]),2).half().float()
                        anchor,initial=route.view(g[ix].half().float(),obj,ep[ix],selected)
                        if hasattr(route,"bind_menu"):
                            full=torch.cat((y[ix],f[ix,e:]),2).half().float()
                            anchor,menu=route.view(g[ix].half().float(),obj,ep[ix],full)
                            route.bind_menu(root,child,pick,anchor,menu,pad[ix],pair,active[ix])
                        else:route.bind(root,child,pick,anchor,initial,active[ix])
                    if self.merge:
                        route.goal[child[:,world_arm>=4]]=4+self.expiry[z,None]
                else:
                    obj=torch.cat((x[ix],f[ix,:e]),2).half().float()
                    act=torch.cat((y[ix,alt],f[ix,e+alt]),1).half().float()
                    state,move=route.view(g[ix].half().float(),obj,ep[ix],act)
                    route.begin(root,t[ix],state,move)
                    route.memory[child]=route.anchor[root,None]
                    route.anchor[child]=route.anchor[root,None]
                route.clock[child]=t[ix,None]
                route.used[child]=0
                route.stopped[child]=(world_arm<2)[None]
                if amendment is not None:
                    amendment.inherit(self,z,child,world_arm)
            else:
                size=torch.where(develop[ix],2,3)
                pick=(((self.slots-1)[None]%size[:,None])!=0).long()
            self.hist[child]=self.pending[z[:,None],pick]
            self.turn[child]=t[ix,None]
            self.mem[child*2+actor[ix,None]]=m[ix,None]
            self.mem[child*2+1-actor[ix,None]]=0
            kind=endpoint[ix] if self.bridge else torch.where(defer[ix]>0,-defer[ix],develop[ix].long())
            self.queries.append(torch.stack((z,t[ix],base[ix],alt,kind),1).int().cpu().numpy())
        sequence_trial=getattr(self,"sequence_trial",None)
        if sequence_trial is not None:
            if ask.any() or not real.all():raise ValueError("order trial only supports physical games")
            picked=sequence_trial.play(j,t,main,advice|close_claim,g,actor_view,y,f[:,e:],pad,logits,picked)
        if self.program is not None:
            self.program.advance(stage,ask,picked,proposal,base,self.slots,self.arms)
        if coach is not None:
            coach.advance(extra_stage,ask,picked,proposal,base,self.slots,self.arms)
        close=main&~leaf&~ask&(y[rows,picked,7]>0)
        ix=torch.where(close)[0]
        if len(ix):
            settled,nxt=observe(ix,True);self.hist[u[ix]]=nxt
            quote=(q[ix,6]==3)&(slot[ix]>0)
            other[ix[quote]]=-2-(settled[quote]*1000000).round().long()
        if self.student is not None:
            self.student.collect(j,t,live,ask,bound,route.clock[u],route.goal[u],base,picked,proposal,
                g,x,y,ep,pad,actor_view,scores,advice,f if self.harvest else None)
        if self.recorder:
            self.recorder.capture(j,t,slot,self.at[j],own,ask,g,x,y,ep,pad,f,base,picked,proposal,advice)
        self.trace.append(torch.stack((j[live],t[live],base[live],picked[live],other[live],resolution[live],protected[live]),1).int().cpu().numpy())
        return torch.stack((picked,other),1).int().cpu().numpy()
def run(c):
    torch.set_num_threads(1)
    field=getattr(c,"field","off")
    opposed=bool(getattr(c,"opposed",False))
    ordered=getattr(c,"ordered",None)
    if (opposed and not ordered) or (ordered and (not c.harvest or not c.sequence or c.compare or field!="off" or c.credit or c.evidence or c.lines)):
        raise ValueError("ordered plan comparison requires the shared direct base")
    if field!="off" and (not c.harvest or c.compare or c.credit or c.evidence or
        (field=="paired" and c.learn_live)):
        raise ValueError("paired prior ablations cannot provide teacher demonstrations")
    if c.learn_live and (c.test or not c.bridge or c.evidence or bool(c.lines)!=c.teach_finish):
        raise ValueError("live training groups only")
    # A frozen actor may be observed by both siblings during a separate
    # planning evaluation. This exception never creates a training archive
    # and cannot activate teacher traces, credits, or terminal hints.
    frozen_eval=(c.test and c.harvest and c.apprentice and not c.learn_live and
                 not c.teach_finish and not c.compare and not c.credit and not c.evidence and not c.lines)
    if (c.apprentice or c.teach_finish) and (not c.learn_live or c.compare or c.test) and not frozen_eval:
        raise ValueError("on-policy streams are train-only")
    if c.revision and (not c.bridge or c.exchange or c.portfolio or not c.renew or not c.exercise or c.lines):
        raise ValueError("revision requires aligned four-way exercise")
    if c.harvest and (not (c.merge and c.portfolio) or c.revision or c.compare or c.evidence or not 0<c.blend<1):
        raise ValueError("harvest contract: six arms with independent memory")
    if getattr(c,"program",None) and (not c.harvest or not c.apprentice or c.combine or c.compare):
        raise ValueError("joint public program requires the same execution parent")
    if c.motif and not c.revision:raise ValueError("latent model needed")
    if c.compare and not c.revision:raise ValueError("challenger required")
    if c.bridge and not c.route:raise ValueError("bridge weights required")
    if c.demand and (not c.route or c.bridge):raise ValueError("use a route with future demand")
    if c.exchange and not c.bridge:raise ValueError("resource exchange requires an endpoint")
    if c.merge and not (c.exchange and c.portfolio and c.bridge and c.exercise and c.renew):
        raise ValueError("carry and release requires six competing renewal arms")
    if c.portfolio and (not c.exchange or (c.exercise and not c.merge)):
        raise ValueError("paired portfolio requires a nonzero exchange horizon")
    if c.exercise and not c.bridge:raise ValueError("learned release requires bridge")
    if c.renew and not c.route:raise ValueError("renewal requires an executable plan")
    if c.credit and (not c.evidence or c.test):raise ValueError("outcome extensions are excluded from evaluation")
    if c.evidence and (c.test or not c.route):raise ValueError("training programs only")
    if (not c.bridge and not c.producer) or (c.combine and not c.alloc):raise ValueError("missing active proposal model")
    if c.route and c.combine:raise ValueError("program and reservation protocols differ")
    grid=392 if c.test else 272
    if c.count%(2*grid) or c.count<2*grid:raise ValueError("full conditioned grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat
    ctrl=play^1
    owner=np.repeat(seat,2)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.full(len(owner),c.lines),
               np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),field=field,
        engine=sha("bin/DeckSearch.dll"),weights=sha(c.init),life=sha(c.life),hand=sha(c.hand),samples=c.samples,proposal=sha(Path(__file__).with_name("chance_arms.py")),
        solver=c.lines,begin=5,bank=bank.rules_hash,split="evaluation only" if c.test else "train",critic=sha(c.critic),allocator=sha(c.alloc) if c.combine else None,assignment=sha(root/"assignment.json"),
        guide=sha(guide),count=c.count,producer=sha(c.producer) if not c.bridge else None,combine=c.combine,demand=c.demand,exchange=c.exchange,
        renew=c.renew,exercise=c.exercise,lanes=c.lanes,workers=c.workers,portfolio=c.portfolio,evidence=c.evidence,credit=c.credit,merge=c.merge,
        revision=sha(c.revision) if c.revision else None,compare=c.compare or opposed,learn_live=c.learn_live,opposed=opposed,
        ordered=sha(ordered) if ordered else None,order_driver=sha(Path(__file__).with_name("ordered_controller.py")) if ordered else None,
        public_response_pool=[sha(p) for p in c.rivals] if getattr(c,"rivals",None) else None,
        program=sha(c.program) if getattr(c,"program",None) else None,
        joint=sha(Path(__file__).with_name("recurrent_plan.py")) if getattr(c,"program",None) else None,
        terminal_policy=sha(c.sequence) if getattr(c,"sequence",None) else None,
        terminal_source=sha(Path(__file__).with_name("planning_sequence.py")) if getattr(c,"sequence",None) else None,
        motif=sha(Path(__file__).with_name("motif_controller.py")) if c.motif else None,
        harvest=sha(c.harvest) if c.harvest else None,harvest_code=sha(Path(__file__).with_name("harvest_policy.py")) if c.harvest else None,blend=c.blend if c.harvest else None,
        apprentice=sha(c.apprentice) if c.apprentice else None,teach_finish=c.teach_finish,generation=c.generation,
        route=sha(c.route) if c.route else None,bridge_goal=c.bridge,executor=sha(Path(__file__).with_name("bridge_controller.py" if c.bridge else "route_control.py")) if c.route else None,
        scope="G81 + R28 + equal public tactical forecasts with paired first move x continuation" if c.route else "G81 + R28 + free continuation and optional reservation gate"))
    mask=np.zeros(len(owner),bool);mask[play]=True
    starts=np.ones(len(owner),dtype=int)
    student=Survey(c,bank,tab,owner,mask,starts)
    verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1]
        known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        if phase=="eval" and not c.test:phase="collect"
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("COUPLED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
              student,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
              turn_critic=True,critic_train=not c.test,turn_options=True,turn_settle=True,turn_develop=True,
              turn_program=bool(c.route),turn_demand=bool(c.demand),turn_exchange=c.exchange,turn_renew=c.renew,
              turn_portfolio=c.portfolio,turn_evidence=c.evidence,turn_credit=c.credit,turn_common_prior=c.compare or opposed or field!='off',
              **(dict(turn_list_posterior=True,turn_list_paired=field=='paired') if field!='off' else {}))
    tape=np.concatenate(student.trace)
    panel=student.starts.cpu().numpy()
    asks=np.concatenate(student.queries) if student.queries else np.empty((0,5))
    started=panel[:,0]>=0
    changed=np.concatenate(student.visits) if student.visits else np.zeros((0,6),dtype=int)
    follow=np.concatenate(student.route_trace) if student.route_trace else np.empty((0,8),dtype=int)
    pacts=np.concatenate(student.pacts) if student.pacts else np.empty((0,10),dtype=np.int32)
    deltas=np.concatenate(student.route.deltas) if c.revision and student.route.deltas else np.empty((0,6),dtype=np.int32)
    np.savez_compressed(root/"moves.npz",deltas=deltas,pacts=pacts,advice=changed,tape=tape,draw=panel,inquiry=asks,start=starts,events=np.concatenate(student.discovery) if student.discovery else np.empty((0,9)),continuation=follow)
    identical=(panel[play]==panel[ctrl]).all(1)
    raw=[json.loads(line) for line in (root/"arena/games.jsonl").open()]
    runs={r["id"]:r for r in raw}
    summaries=[runs[i]["ballot"]["reviews"] for i in range(len(owner))]
    hits=np.array([sum(a["accept"] for a in row) for row in summaries])
    listed=[a for row in summaries for a in row]
    missing=sum(a["coverage"]!=3 for a in listed)
    if not student.compare and (hits[ctrl].any() or any(summaries[k] for k in ctrl)):raise ValueError("control drift")
    if len(asks)!=len(listed):raise ValueError("missing review")
    cells=set()
    for i in ids:
        x=runs[play[i]];y=runs[ctrl[i]]
        if x["lseat"]!=seat[i] or y["lseat"]!=seat[i] or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first")):
            raise ValueError("nonmatching opening")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=2*grid:raise ValueError("missing orientation")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)&identical&started[play]&started[ctrl]
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    same=(hits[play]==0)&(hits[ctrl]==0)
    price=(valid&same&(delta!=0))
    if price.any():print("UNCONTROLLED",int(price.sum()),flush=True)
    def stats(mask):
        use=mask&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
               control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
               control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
               losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    ci95=ci(delta[valid].tolist())
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(np.ones(len(seat),bool)),active_effect=stats(~same),
        unchanged_mismatch=int(price.sum()),score_gain=float(delta[valid].mean()),gain_ci95=ci95,
        edits=int(hits.sum()),touched=int((hits>0).sum()),offered=len(asks),extended=sum(v["duration"]==2 for v in listed),incomplete=int(missing),terminal=sum(a["terminal"] for a in listed),adopted=int(hits[play].sum()),aligned=int(identical.sum()),
        proactive=dict(offers=sum(int(a['unbound']) for a in listed),used=sum(int(a['unbound'] and a["accept"]) for a in listed),other=sum(int(not a['unbound'] and a["accept"]) for a in listed)),
        tactical=dict(active=int(((changed[:,1]==0)&mask[changed[:,0]]).sum()),control=int(((changed[:,1]==0)&~mask[changed[:,0]]).sum()),shadow=int((changed[:,1]>0).sum()),override=int(((changed[:,1]==0)&(changed[:,5]>0)).sum())),timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    if c.route:
        if c.demand:
            by_time={}
            for row in asks:
                gid,turn,base_id,alt_id,kind=map(int,row)
                if kind>=0:continue
                review,=[a for a in summaries[gid] if a["turn"]==turn]
                if (review["initial"]!=base_id or review["alternative"]!=alt_id or
                    review["due"]!=turn-kind or review["demand"]<1):raise ValueError("different proof")
                metrics=by_time.setdefault(-kind,dict(offers=0,accepted=0,sets=0))
                metrics["offers"]+=1
                metrics["accepted"]+=int(review["accept"])
                metrics["sets"]+=int(review["demand"]>1)
            s["demand"]=by_time
        real=follow[follow[:,1]==0]
        edits=real[real[:,4]!=real[:,5]]
        if len(real) and ((not student.compare and not mask[real[:,0]].all()) or (real[:,3]>2).any()):raise ValueError("continuation outside scope")
        s["route"]=dict(programs=np.bincount([a["program"] for a in listed],minlength=student.arms).tolist(),
            real_steps=len(real),edits=len(edits),games=len(np.unique(edits[:,0])),
            by_age=np.bincount(edits[:,3],minlength=3).tolist(),shadow_steps=len(follow)-len(real))
    if field!='off':
        belief=[runs[i]["ballot"]["belief"] for i in range(len(owner))]
        for i,row in enumerate(belief):
            enabled=(field=="on") or bool(mask[i])
            if row["conditioned"]!=enabled or row['votes']!=(len(summaries[i]) if enabled else 0):
                raise ValueError("prior outside designated information set")
        s["field"]={k:sum(r[k] for r in belief) for k in ("votes","plays","diverse","fallback","peak_sum")}
        s["field"]["control_votes"]=sum(len(summaries[i]) for i in ctrl)
        s["field"]["control_adopted"]=int(hits[ctrl].sum())
        s["field"]["policy_changed"]=int(sum(
            [v["program"] for v in summaries[a]]!=[v["program"] for v in summaries[b]] for a,b in zip(play,ctrl)))
    if student.rivals:
        members=student.opponent.cpu().numpy()
        if not np.array_equal(members[play],members[ctrl]):raise ValueError("unmatched physical opponent")
        s["against"]=[stats(members[play]==i) for i in range(4)]
        save(root/"opposing_public_policies.json",dict(indices=members[play].tolist()))
        s["pool_assignment"]=sha(root/"opposing_public_policies.json")
    if c.harvest:s["harvest"]=student.route.seal(root)
    if ordered:
        s["joint"]=student.route.seal_order(root)
        s["joint"]["reviewed_by_control"]=sum(len(summaries[k]) for k in ctrl)
        s["joint"]["accepted_by_control"]=int(hits[ctrl].sum())
        s["joint"]["accepted_by_actor"]=int(hits[play].sum())
        s["joint"]["budget"]="same prior, all six continuations per proposal and same opponent policy distribution" if opposed else "direct control"
    if c.merge and not c.harvest:
        a=pacts
        phase=(a[:,2]-a[:,1])<a[:,3]
        if (~mask[a[:,0]]).any() or (a[:,4]!=phase).any() or (a[:,8]<5).any():raise ValueError("contract escaped")
        def keys(x):return set(map(tuple,a[x,:2].tolist()))
        carry=keys(phase&(a[:,5]>0)&(a[:,6]!=a[:,7]))
        execute=keys(~phase&(a[:,6]!=a[:,7]))
        s["combined"]=dict(reached=len(keys(~phase)),enforced=len(carry),payoff_edits=len(execute),
            both=len(carry&execute),attempted=len(keys(phase)),active_deals=len(np.unique(a[:,0])))
    if c.revision:
        s["proposal_revisions"]=dict(physical=int((deltas[:,1]==0).sum()),projected=int((deltas[:,1]!=0).sum()),
           affected_games=len(np.unique(deltas[:,0])),active_votes=int(hits[play].sum()),control_votes=int(hits[ctrl].sum()))
    if c.motif:
        rec=student.route.changes
        altered=np.concatenate(rec) if rec else np.empty((0,6),dtype=np.int32)
        np.savez_compressed(root/"causal_motif.npz",prefix_effects=altered)
        s["motif"]=dict(physical=int((altered[:,1]==0).sum()),simulated=int((altered[:,1]!=0).sum()),
                     across_turn=int(((altered[:,1]==0)&(altered[:,3]>0)).sum()),file=sha(root/"causal_motif.npz"))
    if c.learn_live:
        s["teacher"]=student.student.seal(root,runs,owner,ctrl)
    if student.terminal is not None:
        s["shared_close"]=student.terminal.seal()
    s["opening_roundoff"]=student.opening_roundoff
    if c.evidence:
        s["experience"]=student.recorder.seal(root,json.loads((root/"protocol.json").read_text()),summaries,owner,student.arms)
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"timing",t["seconds"],s["offered"],s["adopted"],s["edits"],s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","life","hand","bank","critic"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","samples","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--lines",type=int,choices=range(0,33),required=True)
    p.add_argument("--producer",type=Path)
    p.add_argument("--alloc",type=Path)
    p.add_argument("--combine",action="store_true")
    p.add_argument("--route",type=Path)
    p.add_argument("--bridge",action="store_true")
    p.add_argument("--demand",choices=["only","mixed"])
    p.add_argument("--exchange",action="store_true")
    p.add_argument("--renew",action="store_true")
    p.add_argument("--exercise",action="store_true")
    p.add_argument("--portfolio",action="store_true")
    p.add_argument("--evidence",action="store_true")
    p.add_argument("--credit",action="store_true")
    p.add_argument("--merge",action="store_true")
    p.add_argument("--compare",action="store_true")
    p.add_argument("--learn-live",action="store_true")
    p.add_argument("--revision",type=Path)
    p.add_argument("--motif",action="store_true")
    p.add_argument("--program",type=Path)
    p.add_argument("--sequence",type=Path)
    p.add_argument("--ordered",type=Path)
    p.add_argument("--opposed",action="store_true")
    p.add_argument("--rivals",type=Path,nargs=3)
    p.add_argument("--field",choices=["off","on","paired"],default="off")
    p.add_argument("--harvest",type=Path)
    p.add_argument("--blend",type=float,default=.35)
    p.add_argument("--apprentice",type=Path)
    p.add_argument("--generation",type=int,default=81)
    p.add_argument("--teach-finish",action="store_true")
    p.add_argument("--test",action="store_true")
    run(p.parse_args())

