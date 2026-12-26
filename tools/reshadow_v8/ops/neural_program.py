"""R76: an action-contingent recurrent student. No native engine imports.
A judgement at t can see the current visible menu and previous commitments
but never the instruction or outcome at t, even while fitting a sequence.
"""
import torch
from torch import nn
import torch.nn.functional as F
REV="causal-program-student-76"

def block(inp,width,out):
    return nn.Sequential(nn.Linear(inp,width),nn.LayerNorm(width),nn.SiLU(),nn.Linear(width,out))

class Program(nn.Module):
    def __init__(self,d=64):
        super().__init__()
        self.width=d
        self.anchor=nn.LayerNorm(192)
        self.scene=block(209,d*2,d)
        self.entities=block(51,d,d)
        self.menu=block(168,d,d)
        self.bind=block(4*d,d,d)
        self.readout=block(d*6,2*d,d)
        self.event=block(d*3,d,d)
        self.memory=nn.GRU(d,d,batch_first=True)
        self.decision=block(3*d,d,d)
        self.gate=nn.Sequential(nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.08),nn.Linear(d,3))
        self.plan_head=nn.Sequential(block(5*d,2*d,d),nn.SiLU(),nn.Linear(d,2))
        self.next_observation=block(2*d,d,15)
        self.continue_head=block(2*d,d,4)
        self.after=block(2*d,d,166)

    @staticmethod
    def clean(y):
        return torch.cat((y[...,:12],y[...,15:33],y[...,34:85],y[...,86:137],y[...,138:]),-1)

    @staticmethod
    def pool(x,mask):
        return (x.masked_fill(mask.unsqueeze(-1),0.).sum(1)/(~mask).sum(1,keepdim=True).clamp_min(1),
                x.masked_fill(mask.unsqueeze(-1),-1e4).amax(1))

    def encode(self,ctx,x,y,ep,pad,base,logp):
        # 15 public globals, a frozen 192-D state from the current direct
        # actor, and two probabilities from its own neural finish head.
        scene=self.scene(torch.cat((ctx[:,:15],self.anchor(ctx[:,16:208]),ctx[:,208:210]),1))
        ent=self.entities(torch.cat((x[...,:17],x[...,18:]),-1))
        public=F.pad(ent,(0,0,1,0))
        def selected(i):
            j=(y[:,:,i]*32).round().long().masked_fill(pad,0)
            return torch.gather(public,1,j[...,None].expand(-1,-1,self.width))
        # Subject and target indices are pointers only, never numeric features.
        rank=logp.clamp(-12,0)*.125
        primary=(torch.arange(y.shape[1],device=x.device)[None]==base[:,None]).float()
        action=self.menu(torch.cat((self.clean(y),rank[...,None],primary[...,None]),2))
        move=self.bind(torch.cat((action,selected(12),selected(13),action*scene[:,None]),2))
        origin=move[torch.arange(len(base),device=x.device),base]
        state=self.readout(torch.cat((scene,origin,*self.pool(ent,ep),*self.pool(move,pad)),1))
        return state,move,origin

    def trace(self,state,move,origin,chosen):
        x=move[torch.arange(len(chosen),device=state.device),chosen]
        return self.event(torch.cat((state,x,x-origin),1))

    def evaluate(self,state,move,origin,prior,pad):
        q=self.decision(torch.cat((state,prior,state*prior),1))
        v=q[:,None].expand_as(move)
        b=origin[:,None].expand_as(move)
        prefs=self.plan_head(torch.cat((move,v,move*v,b,move-b),2))
        return self.gate(q),prefs.masked_fill(pad[...,None],-1e4),q

    def learn_sequence(self,signals,selected,rows,times,batch,horizon):
        state,move,origin=self.encode(*signals)
        event=self.trace(state,move,origin,selected)
        seq=event.new_zeros((batch,horizon,self.width))
        seq[rows,times]=event
        # Shift the recurrent OUTPUT. The first judgement gets an exact
        # zero state; no padding or sampled first action can condition it.
        memory,_=self.memory(seq)
        old=F.pad(memory[:,:-1],(0,0,1,0))[rows,times]
        gate,choice,decode=self.evaluate(state,move,origin,old,signals[4])
        # Post-action targets never enter either policy head.
        a=torch.cat((decode,event),-1)
        return gate,choice,self.continue_head(a),self.next_observation(a),self.after(a)

    @staticmethod
    def select(gate,choice,base):
        p=gate.softmax(-1)
        a=choice.softmax(1)
        weight=p[:,None,1:]*a
        action=weight.sum(-1).scatter(1,base[:,None],-1.).argmax(1)
        pair=weight[torch.arange(len(base),device=base.device),action]
        mass=pair.sum(1)
        return action,mass,pair.argmax(1)+1

    def tick(self,signals,previous,cut):
        state,move,origin=self.encode(*signals)
        gate,policy,_=self.evaluate(state,move,origin,previous,signals[4])
        chosen,confidence,role=self.select(gate,policy,signals[5])
        play=torch.where(confidence>=cut,chosen,signals[5])
        token=self.trace(state,move,origin,play)
        _,now=self.memory(token[:,None],previous[None].contiguous())
        return play,now[0],role,confidence
