from __future__ import annotations
import json, os, statistics, sys
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
DEFAULT_CASES=ROOT/"qa/toolcall/core.json"
import toolcall_bench as tb
from mcp_toolcall_bench_fixture import FixtureHub
from mcp_toolcall_bench_runtime import run_trial

def read_ledger(path):
    if not path.exists(): return []
    rows=[]
    for no,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
        if line.strip():
            try: rows.append(json.loads(line))
            except ValueError as exc: raise SystemExit(f"{path}:{no}: invalid JSON: {exc}") from exc
    return rows

def stats(values):
    xs=[float(x) for x in values if isinstance(x,(int,float))]
    if not xs: return {"n":0,"mean":None,"median":None,"stdev":None,"min":None,"max":None}
    return {"n":len(xs),"mean":round(statistics.mean(xs),4),"median":round(statistics.median(xs),4),
      "stdev":round(statistics.stdev(xs),4) if len(xs)>1 else 0.0,"min":round(min(xs),4),"max":round(max(xs),4)}

def summarize(cases,records,modes):
    latest={(x.get("case"),x.get("run"),x.get("mode")):x for x in records}
    rows=[x for x in latest.values() if x.get("verdict")!="error"]; result={}
    getters={"prompt_tokens":lambda x:x.get("usage",{}).get("prompt_tokens"),
      "completion_tokens":lambda x:x.get("usage",{}).get("completion_tokens"),"total_tokens":lambda x:x.get("usage",{}).get("total_tokens"),
      "task_seconds":lambda x:x.get("seconds"),"model_requests":lambda x:x.get("model_request_count"),
      "request_latency_seconds":lambda x:[r.get("latency_seconds") for r in x.get("requests",[])],
      "schemas_sent":lambda x:x.get("total_tool_schemas_sent"),"false_tool_calls":lambda x:x.get("discovery",{}).get("false_tool_calls"),
      "false_retrievals":lambda x:len(x.get("discovery",{}).get("false_retrieved_names",[])),
      "expected_tool_recall":lambda x:x.get("discovery",{}).get("expected_tool_recall")}
    for mode in modes:
        group=[x for x in rows if x.get("mode")==mode]
        block={"trials":len(group),"passed":sum(x.get("verdict")=="correct" for x in group),
          "pass_rate":round(sum(x.get("verdict")=="correct" for x in group)/len(group),4) if group else None,
          "per_case":{c["id"]:{"runs":sum(x.get("case")==c["id"] for x in group),
            "passed":sum(x.get("case")==c["id"] and x.get("verdict")=="correct" for x in group)} for c in cases}}
        for key,get in getters.items():
            vals=[]
            for row in group:
                value=get(row); vals.extend(value if isinstance(value,list) else ([value] if value is not None else []))
            block[key]=stats(vals)
        result[mode]=block
    paired=[]
    if set(modes)=={"eager","deferred"}:
        eager={(x.get("case"),x.get("run")):x for x in rows if x.get("mode")=="eager"}
        deferred={(x.get("case"),x.get("run")):x for x in rows if x.get("mode")=="deferred"}
        for key in sorted(set(eager)&set(deferred)):
            a,b=eager[key],deferred[key]
            def delta(field):
                x=a.get("usage",{}).get(field); y=b.get("usage",{}).get(field)
                return y-x if isinstance(x,(int,float)) and isinstance(y,(int,float)) else None
            paired.append({"case":key[0],"run":key[1],"eager":a.get("verdict"),"deferred":b.get("verdict"),
              "prompt_tokens_delta":delta("prompt_tokens"),"total_tokens_delta":delta("total_tokens"),
              "seconds_delta":round(b.get("seconds",0)-a.get("seconds",0),6),
              "requests_delta":b.get("model_request_count",0)-a.get("model_request_count",0),
              "schemas_delta":b.get("total_tool_schemas_sent",0)-a.get("total_tool_schemas_sent",0)})
    desired=sum(int(c.get("n_runs",1)) for c in cases)*len(modes)
    return {"complete":len(rows)>=desired,"desired_trials":desired,"successful_trials":len(rows),
      "errored_attempts":sum(x.get("verdict")=="error" for x in records),"modes":result,"paired":paired}

def make_identity(args,url,model,cases,digest,modes):
    return {"fixture_version":"oc-production-discovery-fixture-v1","modes":modes,"endpoint_host":urlsplit(url).netloc,
      "model":args.model_id or model,"checkpoint":args.checkpoint,"quantization":args.quantization,"backend":args.backend,
      "cases":[x["id"] for x in cases],"cases_sha256":digest,
      "catalog_hashes":{x["id"]:FixtureHub(x).catalog_sha256 for x in cases},
      "temperature":args.temperature,"max_tokens":args.max_tokens,"seed":args.seed,
      "max_turns":args.max_turns,"runs":args.runs,"commit":tb.git_commit()}

def make_report(summary,ident):
    lines=["# Production MCP discovery A/B evaluation","",f"- Endpoint host: {ident['endpoint_host']}",
      f"- Model: {ident.get('model') or 'server default'}; checkpoint: {ident.get('checkpoint') or 'unspecified'}",
      f"- Quantization/backend: {ident.get('quantization') or 'unspecified'} / {ident.get('backend') or 'unspecified'}",
      f"- Case SHA-256: {ident['cases_sha256']}; commit: {ident['commit']}",
      f"- Sampling: temperature {ident['temperature']}, max tokens {ident['max_tokens']}, seed {ident['seed']}",
      f"- {'COMPLETE' if summary['complete'] else 'INCOMPLETE'}: {summary['successful_trials']}/{summary['desired_trials']} trials; {summary['errored_attempts']} errors",
      "","Only inference requests reach the endpoint; fixture tools run in-memory.","",
      "| Mode | Pass rate | Prompt tokens | Total tokens | Task seconds | Requests | Schemas sent | False tool calls |",
      "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for mode,row in summary["modes"].items():
        mean=lambda key:"—" if row[key]["mean"] is None else f"{row[key]['mean']:.2f}"
        lines.append(f"| {mode} | {row['pass_rate']} | {mean('prompt_tokens')} | {mean('total_tokens')} | {mean('task_seconds')} | {mean('model_requests')} | {mean('schemas_sent')} | {mean('false_tool_calls')} |")
    if summary["paired"]:
        lines += ["","## Paired deltas (deferred minus eager)","","| Case | Run | Prompt tokens | Total tokens | Seconds | Requests | Schemas |","|---|---:|---:|---:|---:|---:|---:|"]
        for x in summary["paired"]: lines.append(f"| {x['case']} | {x['run']} | {x['prompt_tokens_delta']} | {x['total_tokens_delta']} | {x['seconds_delta']} | {x['requests_delta']} | {x['schemas_delta']} |")
    lines += ["","Prompt-token values cover full requests, including history and tool schemas per round; schema counts are separately recorded, not inferred as token counts.",
      "The run uses Studio's production chat_with_tools dispatcher and BM25 bridge with an MCPHub-compatible in-memory fixture. It does not test external MCP transport.",
      "Results apply only to the recorded model/backend, catalog, cases and sampling settings. No hardware qualification is implied."]
    return "\n".join(lines)+"\n"

def check(args):
    cases,digest=tb.load_cases(args.cases or [str(DEFAULT_CASES)])
    for case in cases:
        hub=FixtureHub(case); print(f"{case['id']}: {len(hub.definitions)} fixture tools; {hub.catalog_sha256[:12]}")
    print(f"{len(cases)} cases; SHA-256 {digest}"); return 0

def run(args):
    cases,digest=tb.load_cases(args.cases or [str(DEFAULT_CASES)])
    if args.case:
        missing=set(args.case)-{x["id"] for x in cases}
        if missing: raise SystemExit(f"unknown case IDs: {sorted(missing)}")
        cases=[x for x in cases if x["id"] in set(args.case)]
    if args.runs>0: cases=[{**x,"n_runs":args.runs} for x in cases]
    if args.max_turns>0: cases=[{**x,"max_turns":args.max_turns} for x in cases]
    url,endpoint_model=tb.parse_endpoint(args.endpoint); model=args.model_id or endpoint_model
    modes=["eager","deferred"] if args.mode=="both" else [args.mode]
    ident=make_identity(args,url,model,cases,digest,modes); out=Path(args.out).expanduser(); out.mkdir(parents=True,exist_ok=True)
    ip,lp=out/"identity.json",out/"ledger.jsonl"
    if ip.exists() and json.loads(ip.read_text(encoding="utf-8"))!=ident: raise SystemExit("output has a different benchmark identity")
    if not ip.exists() and lp.exists() and lp.stat().st_size: raise SystemExit("ledger exists without identity.json")
    if not ip.exists(): ip.write_text(json.dumps(ident,indent=2)+"\n",encoding="utf-8")
    key=os.environ.get(args.api_key_env,""); records=read_ledger(lp)
    latest={(x.get("case"),x.get("run"),x.get("mode")):x for x in records}
    with lp.open("a",encoding="utf-8") as ledger:
        for case in cases:
            for index in range(int(case.get("n_runs",1))):
                order=modes if index%2==0 else list(reversed(modes))
                for mode in order:
                    identity_key=(case["id"],index,mode); old=latest.get(identity_key)
                    if old and old.get("verdict")!="error": continue
                    for attempt in range(args.retries+1):
                        try: result=run_trial(case,mode,url,model,args,key)
                        except Exception as exc:
                            message=str(exc).replace(key,"***") if key else str(exc)
                            result={"verdict":"error","reasons":[f"{type(exc).__name__}: {message[:500]}"]}
                        result.update({"case":case["id"],"run":index,"mode":mode,"pair_id":f"{case['id']}:{index}","attempt":attempt+1})
                        ledger.write(json.dumps(result,ensure_ascii=False)+"\n"); ledger.flush(); records.append(result); latest[identity_key]=result
                        if result.get("verdict")!="error": break
    summary=summarize(cases,records,modes)
    (out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    (out/"report.md").write_text(make_report(summary,ident),encoding="utf-8")
    print(json.dumps(summary,indent=2)); return 0 if summary["complete"] else 3
