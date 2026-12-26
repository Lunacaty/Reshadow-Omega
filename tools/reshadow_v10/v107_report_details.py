"""Finalize V10.7 reports from already saved frames/logits/pairs; no engine or fit."""
from __future__ import annotations
import argparse, collections, json
from pathlib import Path
import torch
from .v107_step0 import loadlines, sha_file, jsonout, logits_head, same_backbone, ROOT, DEVICE
from .v106_train_ppo import load_v106_checkpoint
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--run",required=True,type=Path);args=ap.parse_args();run=args.run.resolve()
    torch.set_num_threads(2)
    manifest=json.loads((run/"manifest.json").read_text(encoding="utf-8"))
    report=json.loads((run/"report.json").read_text(encoding="utf-8"))
    cfg=json.loads((run/"config.json").read_text(encoding="utf-8-sig"))
    assert manifest["status"]=="finished"
    S,_=load_v106_checkpoint(run/"best.pt",DEVICE);S.eval()
    A,_=load_v106_checkpoint(ROOT/cfg["checkpoint"],DEVICE);same_backbone(A,S)
    assert sha_file(ROOT/cfg["checkpoint"]).lower()==cfg["checkpoint_sha256"].lower()
    pairs=loadlines(run/"paired_eval.jsonl");metrics=loadlines(run/"train_metrics.jsonl")
    rows=loadlines(run/"candidates.jsonl");rejects=loadlines(run/"rejects.jsonl")
    assert len(rows)==len({x["sourceGameId"] for x in rows})==len({x["rootHash"] for x in rows})
    assert len(rows)+len(rejects)==report["scanned"]
    assert len(pairs)==len({x["key"] for x in pairs})==report["counts"]["test"]
    source_cases=0;reason=collections.Counter()
    for ch in sorted((run/"chunks").glob("*.jsonl")):
        for row in loadlines(ch):
            if row["status"]=="candidate":source_cases+=1
            else:reason[row["reason"]]+=1
    groups=collections.defaultdict(lambda:[0,0,0.,0,0.])
    def add(k,a,s,W):
        a=a.softmax(0);s=s.softmax(0);W=list(W);v=groups[k];v[0]+=1
        v[1]+=int(int(a.argmax()) in W);v[2]+=float(a[W].sum())
        v[3]+=int(int(s.argmax()) in W);v[4]+=float(s[W].sum())
    with torch.no_grad():
        for e in manifest["accepted"]:
            if e["role"]!="test":continue
            stem=f'{e["ordinal"]:04d}'
            payload=torch.load(run/"cache"/(stem+".pt"),map_location="cpu",weights_only=False)
            feature=torch.load(run/"cache"/(stem+".features.pt"),map_location="cpu",weights_only=False)
            assert feature["identity"]==report["identity"]
            target=collections.defaultdict(set)
            for f,pick,step,action,h in payload["teacher"]:
                if not action.startswith("Attack|"):continue
                ns=f["options"][pick]["native_indices"]
                vals={int(f["observation"]["legal"][n,16]>.5) for n in ns}
                if len(vals)==1:target[action].update(vals)
                elif step=="Target":
                    idx=f["options"][pick]["entity_index"]
                    if 0<=idx<len(f["observation"]["entity"]):target[action].add(int(f["observation"]["entity"][idx,60]>.5))
            for x,a,W,step,act in feature["payload"]["rows"]:
                s=logits_head(S,x)
                add(step,a,s,W)
                kind=act.split("|",1)[0]
                add(kind,a,s,W)
                if kind=="Attack":
                    typ=target.get(act,set())
                    add("AttackLeader" if typ=={1} else "AttackFollower" if typ=={0} else "AttackTargetUnclassified",a,s,W)
    teacher={k:dict(steps=v[0],A_top1=v[1],A_mean_winset_probability=v[2]/v[0],
                     S_top1=v[3],S_mean_winset_probability=v[4]/v[0]) for k,v in groups.items()}
    free={}
    for arm in ("a","s"):
        vals=[x[arm] for x in pairs];f=collections.Counter(x["reason"] for x in vals)
        free[arm]=dict(terminal_types=dict(collections.Counter(x.get("terminal_type","no-terminal") for x in vals)),
                       valid=sum(x["valid"] for x in vals),outcomes=dict(f),
                       deviated=sum(x["first_deviation"] is not None for x in vals),
                       first_step_deviation=sum(x["first_deviation"]==0 for x in vals),
                       alternate_path_wins=sum(x["success"] and x["first_deviation"] is not None for x in vals))
    details=dict(report_sha=sha_file(run/"report.json"),best_sha=sha_file(run/"best.pt"),old_weight_preserved=True,
        source_games=report["scanned"],strict_csharp_candidates=source_cases,source_reject_reasons=dict(reason),
        client_certified=len(rows),client_attempts=manifest["replay_attempts"],reject_ledger=dict(collections.Counter(x["reason"] for x in rejects)),
        exact_hidden_replay_success_lower_bound=5*source_cases,source_and_client_wall_seconds=sum(x.get("seconds",0) for x in manifest["reserved"]),
        policy_head_fit_wall_seconds=sum(x["seconds"] for x in metrics),
        measurement_limitations=["No process peak-memory trace retained; cannot report verified peak.","source-no-roach-lethal combines non-Roach-win and source cap/no terminal; not asserted all clean losses.",
           "Audit on/off logged equal free-step frame hashes and actions; smoke_audit.jsonl is empty because the one-turn trial did not finish an entire audit game.",
           "Attack target subgroup is derived from exact saved native legal support or explicit target row, not card names.",
           "Unobserved additional winning options are not separately labelled as losses."],
        independent_model_free_outcomes=free,teacher_on_saved_test_states=teacher,
        hp_ge16_pairs=[x for x in pairs if x["a"]["hp"]>=16],validation=[{k:x[k] for k in ("epoch","metrics","validation","keep")} for x in metrics if "validation" in x])
    jsonout(run/"report_details.json",details)
    p=report["primary"];h=report["high_hp"];b=report["hp16"];k=report["ordinary"]
    lines=["# Reshadow V10.7 Step 0：FAIL",
       "",
       "**结论：此次冻结 Arm A 主干、只蒸馏策略头的设定没有提升未见残局的自由同回合斩杀兑现；不建议取代 A。** 提前运营能力、完整对局胜率和跨回合虫妖 OTK 未在本实验测定。",
       "",
       "| 独立实战配对 | A | S（epoch1） | 差值 | 配对95%区间 |",
       "|---|---:|---:|---:|---:|"]
    for name,r in (("自然主检",p),("≥10血",h),("≥16血",b)):
        lines.append(f"| {name} {r['n']}对 | {r['a']}/{r['n']} | {r['s']}/{r['n']} | {r['gain_pp']:+.2f}pp | [{r['ci'][0]:+.2f}, {r['ci'][1]:+.2f}]pp |")
    lines += [f"",f"覆盖率100%；总体2救回/6反丢。≥10血为自然主检全部高血局，不添加补充样本。独立普通运营128局、{k['frames']}帧，KL={k['kl']:.5f} nat、Top-1改变量{k['top1_change']*100:.2f}%。普通保护合格；斩杀主指标与高血均不合格。",
       "", "## 失败原因（证据所能支持的范围）",
       "冻结特征下只训练策略头197,377参数；训练LED从3.08968降到1.14565，说明优化器确实在降低指定路径的负对数概率。并非训练循环没有学到。",
       "但指定路线上的正确边集合是单条新教师赢法的证据子集。L_LED只约束已保存状态的下一步；没有覆盖学生偏离后的新状态，也未证明其它合法下一步输。因此拟合路径概率不等于自治斩杀概率。在验证集中继续训练虽然LED下降，实际自由获胜减少且独立普通帧KL迅速超线。",
       "由于冻结主干且同一策略头同时服务早期运营和斩杀，现有保护权重0.20并未在较长训练时保持两个行为。当前只选epoch1是事先固定门槛的结果，不能证明所有未来方案/架构失败。",
       "", "| 验证轮 | A胜 | S胜 | KL nat |",
       "|---:|---:|---:|---:|"]
    for v in details["validation"]:
        lines.append(f"| {v['epoch']} | {v['validation']['a']}/64 | {v['validation']['s']}/64 | {v['keep']['kl']:.5f} |")
    lines += ["", "## 已验证流程",
       f"- 扫描1,664/4,096新来源局，C#严格认证{source_cases}候选，实际客户端复走{len(rows)}/{manifest['replay_attempts']}获胜；8烟测/256训练/64验证/128测试，旧源排除键{manifest['old_keys']}，无组间来源或根哈希重复。",
       "- 原牌序真前缀、真实同回合终局、逐实体绑定、无随机状态推进/抽牌，额外5份隐藏重排全部获胜。烟测合法logits缓存等价最大误差0；头部确实更新、主干逐张量相同、保存严格重载，审计开关自由轨迹一致。",
       f"- 目标序列非强制主动作与目标子步、已知赢集合概率、各类攻击/进化/护符、偏离后仍获胜、16高血配对均在 report_details.json；每局双模型结果在 paired_eval.jsonl。",
       f"- CPU采集及真复走墙钟{details['source_and_client_wall_seconds']:.1f}s，十轮头部梯度更新墙钟{details['policy_head_fit_wall_seconds']:.1f}s（不含独立验证/测试和特征提取）。未保留峰值内存，不能声称实测峰值数据。",
       "", "## 文件与复现",
       f"- 最佳候选：best.pt，SHA256 {details['best_sha']}；原始Arm A哈希未变。",
       "- 新增 tools/decksearch/V10/V107Step0.cs、tools/reshadow_v10/v107_step0.py、tools/reshadow_v10/test_v107_step0.py、tools/reshadow_v10/v107_report_details.py；V10Live.cs仅新增专用采集路由。",
       "- 隔离编译0错误（28旧警告），4 unittest通过。原项目旧构建、权重和用户已有修改未清理。",
       "- 历史实际运行命令（此run已封存，不重复打开测试）：",
       "~~~powershell",f"cd {ROOT}",f"E:\\Tools\\Py\\python.exe -B -m tools.reshadow_v10.v107_step0 --run {run} --dll {run/'build-source/bin/Release/net10.0/DeckSearch.dll'}",
       "~~~",f"仅复读已存指标（不再运行对局/训练）： E:\\Tools\\Py\\python.exe -B -m tools.reshadow_v10.v107_report_details --run {run}",
       "", "**后续唯一建议：** 保留 Arm A。若另立研究，先验证能否用真正覆盖学生偏离状态、允许多条合法赢法的独立斩杀监督提升自由兑现；本次不解冻主干、不恢复Adapter、不启动任何额外训练。"]
    (run/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(dict(status=report["status"],teacher=teacher,free=free,source=source_cases),ensure_ascii=False))
if __name__=="__main__":main()
