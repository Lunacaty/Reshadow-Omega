from pathlib import Path
import sys,json,torch
from ..slate import Slate,certify
from ..wave_client import run_v9_wave
from .test_v9_ladder import Probe,reject

def main(dll,folder):
    d=Path(folder);d.mkdir();torch.set_num_threads(1)
    n=7;net=Probe()
    with Slate(d)as bank:
        bank.quote=True;bank.probe_only=True
        kw=dict(decksearch_cmd=["dotnet",dll],student_model=net,device="cpu",opponent_model=net,mode="natural",
            seed=313690337,count=n,lanes=12,workers=3,solver_budget=40,max_turn_span=0,
            k_schedule="1",record_natural_steps=False,playbook_sink=bank)
        reject(lambda:run_v9_wave(**kw,out_dir=d/"invalid",split="val"))
        r,_=run_v9_wave(**kw,out_dir=d/"wave",split="train")
    data=json.loads((d/"wave/isolated_arms.json").read_text())["rows"]
    groups,stats,tags=certify(d,bank,r,data)
    print(stats,tags,flush=True)
    assert stats["resolved"]==n
    assert stats["quote_accepted"]+stats["quote_rejected"]==stats["quote_queries"]
    assert stats["quote_covered"]<=stats["quote_queries"]
    for x in r.cost["axis_rows"]:
        if x["quote"] and x["quote"]["instances"]:
            x["quote"]["instances"][0]["promote"]=not x["quote"]["instances"][0]["promote"];break
    if stats["quote_queries"]:reject(lambda:certify(d,bank,r,data))
    print("quote contract",n,len(bank.index),flush=True)

def check_retained(folder):
    # Use the already completed first smoke. No game is replayed. Its C#
    # wave manifest and finished arms were certified by the live IPC runner.
    d=Path(folder);w=d/"wave"
    protocol=json.loads((w/"protocol.json").read_bytes())
    results=json.loads((w/"wave_accounting.json").read_bytes())
    rows=json.loads((w/"isolated_arms.json").read_bytes())["rows"]
    assert protocol["route_quote"] and protocol["count"]==results["complete_prefix"]==5
    assert results["emitted_roles"]==[480]*5 and len(rows)==20
    quote=[r["quote"]for r in results["axis_rows"]if r["quote"]is not None]
    assert len(quote)==10
    def validate():
        events=0
        for q in quote:
            if len(q["instances"])!=q["quotes"] or q["accepted"]+q["rejected"]!=q["quotes"]:raise ValueError("bad receipt count")
            if sum(w["promote"]for w in q["instances"])!=q["accepted"]:raise ValueError("bad bucket")
            for x in q["instances"]:
                events+=1
                if x["promote"] and (not x["paired"] or x["hazard"]):raise ValueError("relaxed contract")
        return events
    n=validate();assert n==4
    q=next(z for z in quote if z["instances"]);row=q["instances"][0]
    row["promote"]=not row["promote"];reject(validate)
    print("quote contract from retained real trace",5,n,flush=True)

if __name__=="__main__":
    if sys.argv[1]=="--check-retained": check_retained(sys.argv[2])
    else:main(*sys.argv[1:])
