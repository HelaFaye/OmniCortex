from __future__ import annotations
import copy, io, json, os, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "viz"), str(ROOT / "scripts")]
import requests, studio, toolcall_bench as tb
from mcp_toolcall_bench_fixture import FixtureHub, BRIDGES

def make_proxy(url,model,key,args,request_log):
    def proxy(path,payload,**_kwargs):
        if path!="/v1/chat/completions": raise ValueError(f"unexpected path: {path}")
        body=dict(payload); body.update(stream=False,temperature=args.temperature,max_tokens=args.max_tokens)
        if model: body["model"]=model
        if args.seed is not None: body["seed"]=args.seed
        headers={"Authorization":f"Bearer {key}"} if key else {}
        start=time.perf_counter()
        response=requests.post(url.rstrip("/")+"/chat/completions",json=body,headers=headers,timeout=args.timeout)
        latency=time.perf_counter()-start; response.raise_for_status(); data=response.json()
        try: message=data["choices"][0]["message"]
        except (KeyError,IndexError,TypeError) as exc: raise ValueError("invalid OpenAI-compatible response") from exc
        usage=data.get("usage") if isinstance(data.get("usage"),dict) else {}
        calls=[{"id":x.get("id"),"name":(x.get("function") or {}).get("name",""),
                "arguments":(x.get("function") or {}).get("arguments") or "{}"} for x in message.get("tool_calls") or []]
        tools=body.get("tools") or []
        request_log.append({"latency_seconds":round(latency,6),"model":data.get("model"),
            "prompt_tokens":usage.get("prompt_tokens"),"completion_tokens":usage.get("completion_tokens"),
            "total_tokens":usage.get("total_tokens"),"tool_schema_count":len(tools),
            "tool_names":[x.get("function",{}).get("name","") for x in tools]})
        return {"text":message.get("content") or "","tool_calls":calls,"usage":usage,"model":data.get("model")}
    return proxy

def dispatch(case,mode,hub,proxy,events,approvals,model):
    missing=object(); state_keys=("tool_rules_path","permissions_path")
    old_state={k:studio.STATE.get(k,missing) for k in state_keys}
    old_proxy,old_sse,old_approval=studio.proxy,studio.sse,studio.wait_approval
    old_defer,old_rounds=studio.oc_mcp_search.should_defer,studio.MAX_TOOL_ROUNDS
    studio.PENDING_CALLS.clear()
    try:
        with tempfile.TemporaryDirectory(prefix="oc-mcp-bench-") as temp:
            studio.STATE["tool_rules_path"]=str(Path(temp)/"tool-rules.json")
            studio.STATE["permissions_path"]=str(Path(temp)/"permissions.json")
            studio.proxy=proxy; studio.sse=lambda _w,event:events.append(copy.deepcopy(event))
            def approve_local(key):
                pending=studio.PENDING_CALLS.get(key) or {}
                approvals.append({"server":pending.get("server"),"tool":pending.get("tool"),"args":copy.deepcopy(pending.get("args") or {})})
                return True  # only an in-memory FixtureHub is connected in this process
            studio.wait_approval=approve_local
            studio.oc_mcp_search.should_defer=lambda _defs: mode=="deferred"
            studio.MAX_TOOL_ROUNDS=int(case.get("max_turns",8))
            msgs=([{"role":"system","content":case["system"]}] if case.get("system") else [])
            msgs.append({"role":"user","content":case["user_prompt"]})
            return studio.chat_with_tools(io.BytesIO(),{"tool_choice":"auto","model":model},msgs,hub)
    finally:
        studio.proxy,studio.sse,studio.wait_approval=old_proxy,old_sse,old_approval
        studio.oc_mcp_search.should_defer,studio.MAX_TOOL_ROUNDS=old_defer,old_rounds
        for k,v in old_state.items():
            if v is missing: studio.STATE.pop(k,None)
            else: studio.STATE[k]=v
        studio.PENDING_CALLS.clear()

def expected_names(action):
    if "any" in action: return [n for sub in action.get("any") or [] for n in expected_names(sub)]
    name=action.get("tool"); return [name] if isinstance(name,str) else []

def collect(case,hub,events,requests_log,mode):
    results={e["tool_result"]["key"]:e["tool_result"] for e in events if "tool_result" in e}
    calls,failures,searches,retrieved=[],[],[],set()
    for event in events:
        card=event.get("tool_call")
        if not isinstance(card,dict): continue
        name=str(card.get("name") or ""); result=results.get(card.get("key")) or {}
        if name=="mcp_tools" and card.get("trust")=="local":
            # Router schema listing is a local capability lookup, not an executed fixture action.
            continue
        if name=="oc_tool_search":
            raw=card.get("arguments") or {}; query=raw.get("query") if isinstance(raw,dict) else None; found=[]
            if result.get("ok"):
                try: found=[x["name"] for x in json.loads(result.get("text") or "{}").get("tools",[]) if isinstance(x,dict) and x.get("name")]
                except (ValueError,TypeError): pass
            retrieved.update(found); searches.append({"query":query,"results":found,"ok":bool(result.get("ok"))})
        if name in BRIDGES and card.get("trust")=="local":
            if not result.get("ok"):
                failures.append(f"{name}: {str(result.get('text') or 'bridge operation failed')[:300]}")
            continue
        raw=card.get("arguments"); call={"tool":hub.names.get(name,name),"args":{}}
        if isinstance(raw,dict): call["args"]=raw
        else:
            try:
                parsed=json.loads(raw or "{}")
                if not isinstance(parsed,dict): raise ValueError("not an object")
                call["args"]=parsed
            except (TypeError,ValueError): call.update(args_error=True,raw_args=str(raw)[:2000])
        calls.append(call)
        if not result.get("ok"): failures.append(f"{call['tool']}: {str(result.get('text') or 'no result')[:300]}")
    steps=case.get("expected_actions") or []
    expected_by_step=[]
    for step in steps:
        names={hub.original_to_mcp[n] for n in expected_names(step) if n in hub.original_to_mcp}
        expected_by_step.append(names)
    expected=set().union(*expected_by_step) if expected_by_step else set()
    schema_names={name for request in requests_log for name in request.get("tool_names",[])}
    if mode=="eager":
        available=sum(bool(names & schema_names) for names in expected_by_step)
        schema_availability=available/len(steps) if steps else None
        search_recall=None
        recalled=None
        false_retrieved=None
    else:
        recalled=sum(bool(names & retrieved) for names in expected_by_step)
        search_recall=recalled/len(steps) if steps else None
        schema_availability=None
        available=None
        false_retrieved=sorted(retrieved-expected)
    return calls,failures,searches,{
        "retrieved_names":sorted(retrieved) if mode=="deferred" else [],
        "expected_steps":len(steps),
        "retrieved_expected_steps":recalled,
        "expected_tool_search_recall":search_recall,
        "schema_available_expected_steps":available,
        "expected_tool_schema_availability":schema_availability,
        "false_retrieved_names":false_retrieved,
        "false_tool_calls":sum(not any(tb.action_match(e,c) for e in steps) for c in calls),
    }

def run_trial(case,mode,url,model,args,key):
    hub=FixtureHub(case); events=[]; approvals=[]; requests_log=[]
    start=time.perf_counter()
    final=dispatch(case,mode,hub,make_proxy(url,model,key,args,requests_log),events,approvals,model)
    elapsed=time.perf_counter()-start
    calls,failures,searches,discovery=collect(case,hub,events,requests_log,mode)
    text=final.get("text") or ""; finished=not bool(final.get("tool_calls"))
    verdict,reasons=tb.grade(case,calls,text,hub.workspace.files,finished)
    reasons=list(dict.fromkeys(reasons+["fixture dispatch failed: "+x for x in failures]))
    usage={k:(sum(x[k] for x in requests_log if isinstance(x.get(k),(int,float))) or None)
             for k in ("prompt_tokens","completion_tokens","total_tokens")}
    return {"verdict":"wrong" if reasons else verdict,"reasons":reasons,"calls":calls,"final":text,
      "finished":finished,"served_model":next((x.get("model") for x in reversed(requests_log) if x.get("model")),None),
      "seconds":round(elapsed,6),"requests":requests_log,"usage":usage,"model_request_count":len(requests_log),
      "tool_schemas_per_request":[x["tool_schema_count"] for x in requests_log],
      "total_tool_schemas_sent":sum(x["tool_schema_count"] for x in requests_log),
      "files_changed":sorted(p for p,v in hub.workspace.files.items() if hub.initial_files.get(p)!=v),
      "approvals":approvals,"fixture_catalog_sha256":hub.catalog_sha256,"discovery_searches":searches,"discovery":discovery}
