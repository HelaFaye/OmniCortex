from __future__ import annotations
import json, os, statistics, sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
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
            try:
                row=json.loads(line)
            except ValueError as exc:
                raise SystemExit(f"{path}:{no}: invalid JSON: {exc}") from exc
            if not isinstance(row,dict):
                raise SystemExit(f"{path}:{no}: ledger record must be a JSON object")
            rows.append(row)
    return rows

def stats(values):
    xs=[float(x) for x in values if isinstance(x,(int,float))]
    if not xs: return {"n":0,"mean":None,"median":None,"stdev":None,"min":None,"max":None}
    return {"n":len(xs),"mean":round(statistics.mean(xs),4),"median":round(statistics.median(xs),4),
      "stdev":round(statistics.stdev(xs),4) if len(xs)>1 else 0.0,"min":round(min(xs),4),"max":round(max(xs),4)}

def resolve_model_id(model_id,endpoint_model):
    """Require the same model identity for inference and model-scoped action permissions."""
    selected=str(model_id or endpoint_model or "").strip()
    if not selected:
        raise SystemExit("specify the served model with --endpoint URL@model or --model-id; Studio permissions are model-scoped")
    return selected


def canonical_endpoint_base(url):
    """Return the API base URL without credentials, query strings or fragments."""
    try:
        parts=urlsplit(url)
        if parts.scheme.lower() not in ("http","https") or not parts.hostname:
            raise ValueError("endpoint must be an HTTP(S) URL with a hostname")
        if parts.username is not None or parts.password is not None:
            raise ValueError("endpoint URL must not contain username/password; use --api-key-env")
        if parts.query or parts.fragment:
            raise ValueError("endpoint URL must not contain a query string or fragment")
        port=parts.port
    except ValueError as exc:
        raise ValueError(f"invalid endpoint URL: {exc}") from exc
    host=parts.hostname.lower()
    if ":" in host:
        host=f"[{host}]"
    netloc=f"{host}:{port}" if port is not None else host
    return urlunsplit((parts.scheme.lower(),netloc,parts.path.rstrip("/"),"",""))


def summarize(cases,records,modes):
    required={(case["id"],run,mode)
              for case in cases
              for run in range(int(case.get("n_runs",1)))
              for mode in modes}
    latest={}
    for row in records:
        key=(row.get("case"),row.get("run"),row.get("mode"))
        latest[key]=row
    unexpected=sorted(set(latest)-required,key=lambda x:tuple(str(v) for v in x))
    completed={key:latest[key] for key in required
               if key in latest and latest[key].get("verdict")!="error"}
    missing=sorted(required-set(completed),key=lambda x:tuple(str(v) for v in x))
    rows=list(completed.values())
    result={}
    def false_retrieval_count(row):
        names=row.get("discovery",{}).get("false_retrieved_names")
        return len(names) if isinstance(names,list) else None
    getters={
        "prompt_tokens":lambda x:x.get("usage",{}).get("prompt_tokens"),
        "completion_tokens":lambda x:x.get("usage",{}).get("completion_tokens"),
        "total_tokens":lambda x:x.get("usage",{}).get("total_tokens"),
        "task_seconds":lambda x:x.get("seconds"),
        "model_requests":lambda x:x.get("model_request_count"),
        "request_latency_seconds":lambda x:[r.get("latency_seconds") for r in x.get("requests",[])],
        "schemas_sent":lambda x:x.get("total_tool_schemas_sent"),
        "false_tool_calls":lambda x:x.get("discovery",{}).get("false_tool_calls"),
        "false_retrievals":false_retrieval_count,
        "expected_tool_search_recall":lambda x:x.get("discovery",{}).get("expected_tool_search_recall"),
        "expected_tool_schema_availability":lambda x:x.get("discovery",{}).get("expected_tool_schema_availability"),
    }
    for mode in modes:
        group=[row for key,row in completed.items() if key[2]==mode]
        block={
            "trials":len(group),
            "passed":sum(row.get("verdict")=="correct" for row in group),
            "pass_rate":round(sum(row.get("verdict")=="correct" for row in group)/len(group),4) if group else None,
            "per_case":{
                case["id"]:{
                    "runs":sum((case["id"],run,mode) in completed for run in range(int(case.get("n_runs",1)))),
                    "passed":sum((case["id"],run,mode) in completed and completed[(case["id"],run,mode)].get("verdict")=="correct"
                                 for run in range(int(case.get("n_runs",1)))),
                } for case in cases
            },
        }
        for key,get in getters.items():
            values=[]
            for row in group:
                value=get(row)
                values.extend(value if isinstance(value,list) else ([value] if value is not None else []))
            block[key]=stats(values)
        result[mode]=block
    paired=[]
    if set(modes)=={"eager","deferred"}:
        eager={(key[0],key[1]):row for key,row in completed.items() if key[2]=="eager"}
        deferred={(key[0],key[1]):row for key,row in completed.items() if key[2]=="deferred"}
        for key in sorted(set(eager)&set(deferred)):
            a,b=eager[key],deferred[key]
            def delta(field):
                x=a.get("usage",{}).get(field); y=b.get("usage",{}).get(field)
                return y-x if isinstance(x,(int,float)) and isinstance(y,(int,float)) else None
            a_seconds=a.get("seconds"); b_seconds=b.get("seconds")
            paired.append({
                "case":key[0],"run":key[1],"eager":a.get("verdict"),"deferred":b.get("verdict"),
                "prompt_tokens_delta":delta("prompt_tokens"),"total_tokens_delta":delta("total_tokens"),
                "seconds_delta":round(b_seconds-a_seconds,6) if isinstance(a_seconds,(int,float)) and isinstance(b_seconds,(int,float)) else None,
                "requests_delta":b.get("model_request_count",0)-a.get("model_request_count",0),
                "schemas_delta":b.get("total_tool_schemas_sent",0)-a.get("total_tool_schemas_sent",0),
            })
    return {
        "complete":not missing and not unexpected,
        "desired_trials":len(required),
        "completed_trials":len(completed),
        "missing_trials":[{"case":c,"run":r,"mode":m} for c,r,m in missing],
        "unexpected_trials":[{"case":c,"run":r,"mode":m} for c,r,m in unexpected],
        "errored_attempts":sum(row.get("verdict")=="error" for row in records),
        "modes":result,
        "paired":paired,
    }

def make_identity(args,url,model,cases,digest,modes):
    return {"fixture_version":"oc-production-discovery-fixture-v2","modes":modes,
      "endpoint_base":canonical_endpoint_base(url),
      "model":args.model_id or model,"checkpoint":args.checkpoint,"tokenizer":args.tokenizer,
      "quantization":args.quantization,"backend":args.backend,
      "cases":[x["id"] for x in cases],"cases_sha256":digest,
      "catalog_hashes":{x["id"]:FixtureHub(x).catalog_sha256 for x in cases},
      "temperature":args.temperature,"max_tokens":args.max_tokens,"seed":args.seed,
      "timeout_seconds":args.timeout,"retries":args.retries,
      "max_turns":args.max_turns,"runs":args.runs,"commit":tb.git_commit()}

def make_report(summary,ident):
    def mean(row,key):
        value=row[key]["mean"]
        return "—" if value is None else f"{value:.2f}"
    def spread(row,key):
        item=row[key]
        return "—" if item["median"] is None else f"{item['median']:.3f} ± {item['stdev']:.3f}"
    lines=[
        "# Production MCP discovery A/B evaluation","",
        f"- Endpoint API base: {ident['endpoint_base']}",
        f"- Model: {ident.get('model') or 'server default'}; checkpoint: {ident.get('checkpoint') or 'unspecified'}",
        f"- Tokenizer: {ident.get('tokenizer') or 'unspecified'}",
        f"- Quantization/backend: {ident.get('quantization') or 'unspecified'} / {ident.get('backend') or 'unspecified'}",
        f"- Case SHA-256: {ident['cases_sha256']}; commit: {ident['commit']}",
        f"- Sampling: temperature {ident['temperature']}, max tokens {ident['max_tokens']}, seed {ident['seed']}",
        f"- Transport: timeout {ident['timeout_seconds']}s; retries {ident['retries']}",
        f"- {'COMPLETE' if summary['complete'] else 'INCOMPLETE'}: {summary['completed_trials']}/{summary['desired_trials']} expected trials; {summary['errored_attempts']} errors",
        "",
        "Only inference requests reach the endpoint; fixture tools run in-memory.","",
        "| Mode | Pass rate | Prompt tokens (mean) | Total tokens (mean) | Task seconds (median ± SD) | Request seconds (median ± SD) | Search recall | Schema availability | False retrievals (mean) | False tool calls (mean) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for mode,row in summary["modes"].items():
        recall=mean(row,"expected_tool_search_recall")
        schema=mean(row,"expected_tool_schema_availability")
        lines.append(
            f"| {mode} | {row['pass_rate']} | {mean(row,'prompt_tokens')} | {mean(row,'total_tokens')} | "
            f"{spread(row,'task_seconds')} | {spread(row,'request_latency_seconds')} | {recall} | {schema} | "
            f"{mean(row,'false_retrievals')} | {mean(row,'false_tool_calls')} |"
        )
    if summary["paired"]:
        lines += ["","## Paired deltas (deferred minus eager)","","| Case | Run | Prompt tokens | Total tokens | Seconds | Requests | Schemas |",
                  "|---|---:|---:|---:|---:|---:|---:|"]
        for x in summary["paired"]:
            lines.append(f"| {x['case']} | {x['run']} | {x['prompt_tokens_delta']} | {x['total_tokens_delta']} | "
                         f"{x['seconds_delta']} | {x['requests_delta']} | {x['schemas_delta']} |")
    if summary["missing_trials"]:
        lines += ["","## Missing trials",""]
        lines += [f"- {x['case']} run {x['run']} ({x['mode']})" for x in summary["missing_trials"]]
    if summary["unexpected_trials"]:
        lines += ["","## Unexpected trial keys",""]
        lines += [f"- {x['case']} run {x['run']} ({x['mode']})" for x in summary["unexpected_trials"]]
    lines += ["","Search recall is meaningful only for deferred mode; eager mode reports expected full-schema availability instead.",
      "Prompt-token values cover full requests, including history and tool schemas on every round; they are not isolated schema-only token counts.",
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
    if args.timeout<=0: raise SystemExit("--timeout must be positive")
    if args.retries<0: raise SystemExit("--retries must be non-negative")
    url,endpoint_model=tb.parse_endpoint(args.endpoint)
    canonical_endpoint_base(url)
    model=resolve_model_id(args.model_id,endpoint_model)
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
