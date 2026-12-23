"""All-move opportunity ledger for one end-to-end network (not a move filter).

Only actor-visible, predecision V9Batch tensors enter here. The columns express
different sorts of opportunity cost. No total, sign, recommendation, oracle
payoff or card-specific priority is assigned. The scorer learns their signs.
The engine decides actual legality, trigger timing, buffs and damage: these
comparisons are observable prospects, not a replacement engine.
"""
import torch

COLUMNS=tuple("""
pp_cost pp_left expires_pp expires_actions action_credit
play_affordable_after priced_out spend_hand spend_material
live_substitute slimmer_substitute next_affordable other_uses
deck_still_known deck_possible deck_unknown preserved_hand
held_discount surrendered_discount keeps_cheapest loss_of_free
current_attacks passes_face face_ceiling trades_face
striker_last hit_size recipient_size hit_margin trade_margin
recipient_ward recipient_guard striker_guard striker_drain
recipient_reply striker_value striker_risk
uses_evo uses_sevo source_activation chosen_count choice_remaining
choice_overlap known_product product_cost product_attack product_life
same_product menu_family competing_sources source_alternatives target_alternatives
unknown_replacement can_use_extra extra_turn current_pressure
""".split())
WIDTH=len(COLUMNS)

@torch.no_grad()
def ledger(b,rule_count):
    # O(A E + M + E^2); no square in legal count, including multi-select.
    l=b.legal.float();v=b.legal_valid.bool();x=b.entity.float()
    g=b.global_vec.float();B,A=l.shape[:2];E=x.shape[1]
    dev=x.device
    if not E or not A:return x.new_zeros((B,A,WIDTH))
    batch=torch.arange(B,device=dev)[:,None]
    def take(i,u):return u[batch,i.clamp(0,E-1)]*((i>=0)&(i<E))[...,None]
    sb,tg=b.subject.long(),b.target.long()
    src=take(sb,x);dst=take(tg,x)
    main=l[...,9]<.5
    play,engage,fuse,evo,sevo,extra,attack,end,choice=(l[...,k]>.5 for k in range(9))
    end=end&main
    material=torch.zeros((B*A,E),dtype=torch.bool,device=dev)
    if b.material_idx.numel():
        ptr=b.material_ptr
        ix=torch.repeat_interleave(torch.arange(B*A,device=dev),ptr[1:]-ptr[:-1],
                                   output_size=b.material_idx.numel())
        material[ix,b.material_idx.long()]=True
    material=material.view(B,A,E)&v[...,None]
    entities=torch.arange(E,device=dev)[None,None,:]
    touches=(entities==sb[...,None])&v[...,None]
    targets=(entities==tg[...,None])&v[...,None]
    offered=material&choice[...,None]
    # A selected target or a card inspected in a prompt is not spent.
    own=(x[...,7]>.5)&b.entity_valid
    hand=(x[...,0]>.5)&own
    board=(x[...,1]>.5)&own
    mull=choice&((l[...,27]-.375).abs()<1e-5)
    outgoing=(touches&play[...,None])|(material&(fuse|mull)[...,None])
    spent=outgoing&hand[:,None,:]
    kept=(~spent)&hand[:,None,:]
    cost=x[...,13]
    d=(x[...,14]-cost).relu()
    same=(b.entity_rule[:,:,None]==b.entity_rule[:,None,:])&(b.entity_rule[...,None]>=0)
    same&=b.entity_valid[:,None,:]&b.entity_valid[:,:,None]
    ledger_rows=own&(x[...,61]>.5)
    known=ledger_rows&(x[...,64]>.5)
    def related(mask):return (same&mask[:,None,:]).any(-1)
    copies=related(known&(x[...,63]>0))
    # Distinguish the live card from a copy elsewhere and a merely printed
    # possibility in the reserve. Never collapse actions with the same face.
    near=same&(cost[:,:,None]==cost[:,None,:])&(x[...,72,None]==x[:,None,:,72])
    near&=(x[...,37,None]==x[:,None,:,37])&(x[...,40,None]==x[:,None,:,40])
    def represented(mat):
        with torch.autocast(device_type=dev.type,enabled=False):
            return (kept.float()@mat.float().transpose(1,2))>0
    like=represented(near)
    cheaper=represented(same&(cost[:,:,None]>cost[:,None,:]))
    payable=(cost<=((g[:,4:5]+.1).clamp_max(1)+1e-5))&hand
    slots=(touches&play[...,None]).any(1)
    uses=(touches|material).sum(1)
    def tally(mask):return mask.float().sum(-1)
    def total(mask,val):return (mask.float()*val[:,None,:]).sum(-1)
    def view(a):return a[:,None].expand(B,A)
    def count(mask):return view(tally(mask))
    def share(mask,den):return tally(mask)/den.clamp_min(1)
    paid=tally(spent)
    pp=(g[:,3]+g[:,5]*.2)[:,None]
    left=(pp-l[...,10]+.1*extra).clamp_min(0)
    # Base price pressure only. Discounts, variants and spells that return
    # mana can alter this estimate; keep source rule tokens intact.
    affordable=kept&slots[:,None,:]&(cost[:,None,:]<=left[...,None]+1e-5)
    can_hit=board&(x[...,20]>.5)
    can_face=board&(x[...,46]>.5)
    attack_budget=(x[...,22]-x[...,21]).clamp_min(0)*2
    face=(l[...,16]>.5)&attack
    trade=attack&~face
    cap=view((can_face.float()*x[...,16]*attack_budget).sum(1))
    foe=g[:,2:3]*2
    threat=((x[...,7]<-.5)&b.entity_valid&(x[...,1]>.5)&(x[...,89]>.5))
    pressure=view((threat.float()*x[...,16]).sum(1))
    hits=src[...,16]*attack
    answer=dst[...,16]*trade
    # Same product does not imply same materials, grants, effects or timing.
    product=b.product_rule.long()
    ok=(product>=0)&(product<rule_count)&v
    products=x.new_zeros(B,max(1,rule_count)).scatter_add_(
        1,product.clamp(0,max(0,rule_count-1)),ok.float())
    altprod=(products.gather(1,product.clamp(0,max(0,rule_count-1)))-1).clamp_min(0)*ok
    typ=l[...,:9]*v[...,None]
    family=(typ*typ.sum(1,keepdim=True)).sum(-1)
    def conflicts(y):
        # Exclude this move and omit absent (-1) pointer matches.
        return ((y*(y.sum(1)[:,None,:]-1).clamp_min(0)).sum(-1)).float()
    selected=tally(offered)
    known_face=related(known)
    num=v.sum(1,keepdim=True).float().clamp_min(1)
    columns=[
        l[...,10],left*main*~end,pp*end,end*(num-1)/10,extra.float(),
        tally(affordable)*main*~end/5,tally(kept&slots[:,None,:]&(~affordable|end[...,None]))*main/5,
        paid/5,tally(material)*fuse/5,
        share(spent&like,paid),share(spent&cheaper,paid),tally(kept&payable[:,None,:])/5,
        total(spent,(uses-1).clamp_min(0)).log1p()/3,
        share(spent&known_face[:,None,:],paid),share(spent&copies[:,None,:],paid),
        share(spent&~known_face[:,None,:],paid),tally(kept)/9,
        total(kept,d),total(spent,d),tally(kept&(cost[:,None,:]<=.1))/5,
        tally(spent&(cost[:,None,:]<=0))/5,
        count(can_hit)/5,end*cap,cap,trade*src[...,46]*src[...,16],
        attack*((src[...,22]-src[...,21])<=.5),hits,answer,
        torch.where(face,hits-foe,(hits-dst[...,18])*trade),
        trade*(src[...,18]-answer),trade*dst[...,26],trade*dst[...,34],
        attack*src[...,34],attack*src[...,30],trade*dst[...,89],src[...,18]*attack,
        trade*(answer>=src[...,18])*(src[...,34]==0),
        evo*(1-src[...,58]),sevo*(1-src[...,59]),(engage|fuse).float(),selected/5,
        choice*(count(offered.any(1))-selected)/5,
        conflicts(offered).log1p()/3,ok.float(),
        ok*l[...,22],ok*l[...,23],ok*l[...,24],
        altprod.log1p()/3,(family-1).clamp_min(0).log1p()/3,
        (num-family)/num,conflicts(touches).log1p()/3,conflicts(targets).log1p()/3,
        l[...,31],view(g[:,20]),view(g[:,49]),pressure]
    if len(columns)!=WIDTH:raise ValueError("ledger schema mismatch")
    return torch.stack(columns,-1).float().masked_fill(~v[...,None],0.)


class MenuLedger(torch.nn.Module):
    """A zero-initialized new set of inputs to the existing actor; no side score."""
    def __init__(self,dim):
        super().__init__()
        self.incoming=torch.nn.Linear(2*WIDTH,dim,bias=False)
        torch.nn.init.zeros_(self.incoming.weight)
    def forward(self,b,rule_count,ctx):
        x=ledger(b,rule_count)
        avg=x.sum(1,keepdim=True)/b.legal_valid.sum(1)[:,None,None].clamp_min(1)
        # Learn both absolute exposure and trade-offs vs the other legal moves.
        return self.incoming(torch.cat((x,x-avg),dim=-1))*(1+torch.tanh(ctx[:,None,:]))
