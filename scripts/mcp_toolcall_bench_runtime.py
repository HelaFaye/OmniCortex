from __future__ import annotations
import copy, io, json, time
from pathlib import Path
import requests, studio, toolcall_bench as tb
from mcp_toolcall_bench_fixture import FixtureHub

def make_proxy(url, model, key, args, request_log):
    def proxy(path, payload, **_kwargs):
        if path != "/v1/chat/completions":
            raise ValueError(f"unexpected path: {path}")
        body = dict(payload)
        body.update(stream=False, temperature=args.temperature, max_tokens=args.max_tokens)
        if model:
            body["model"] = model
        if args.seed is not None:
            body["seed"] = args.seed
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        start = time.perf_counter()
        response = requests.post(url.rstrip("/") + "/chat/completions",
                                 json=body, headers=headers, timeout=args.timeout)
        latency = time.perf_counter() - start
        response.raise_for_status()
        data = response.json()
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("invalid OpenAI-compatible response") from exc
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        calls = [{"id": x.get("id"), "name": (x.get("function") or {}).get("name", ""),
                  "arguments": (x.get("function") or {}).get("arguments") or "{}"}
                 for x in message.get("tool_calls") or []]
        tools = body.get("tools") or []
        request_log.append({
            "latency_seconds": round(latency, 6), "model": data.get("model"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "total_tokens": usage.get("total_tokens"),
            "tool_schema_count": len(tools),
            "tool_names": [x.get("function", {}).get("name", "") for x in tools],
        })
        return {"text": message.get("content") or "", "tool_calls": calls,
                "usage": usage, "model": data.get("model")}
    return proxy


def dispatch(case, hub, proxy, events, approvals, model):
    missing = object()
    state_keys = ("tool_rules_path", "permissions_path", "settings_path", "compaction_store")
    old_state = {k: studio.STATE.get(k, missing) for k in state_keys}
    old_proxy, old_sse, old_approval = studio.proxy, studio.sse, studio.wait_approval
    old_rounds = studio.MAX_TOOL_ROUNDS
    studio.PENDING_CALLS.clear()
    try:
        import tempfile
        with tempfile.TemporaryDirectory(prefix="oc-mcp-router-bench-") as temp:
            root = Path(temp)
            studio.STATE["tool_rules_path"] = str(root / "tool-rules.json")
            studio.STATE["permissions_path"] = str(root / "permissions.json")
            studio.STATE["settings_path"] = str(root / "settings.json")
            studio.STATE["compaction_store"] = None
            studio.proxy = proxy
            studio.sse = lambda _w, event: events.append(copy.deepcopy(event))
            def approve_local(key):
                pending = studio.PENDING_CALLS.get(key) or {}
                approvals.append({
                    "server": pending.get("server"), "tool": pending.get("tool"),
                    "args": copy.deepcopy(pending.get("args") or {}),
                })
                return True  # only an in-memory FixtureHub is connected in this process
            studio.wait_approval = approve_local
            studio.MAX_TOOL_ROUNDS = int(case.get("max_turns", 8))
            messages = ([{"role": "system", "content": case["system"]}]
                        if case.get("system") else [])
            messages.append({"role": "user", "content": case["user_prompt"]})
            return studio.chat_with_tools(io.BytesIO(), {"tool_choice": "auto", "model": model},
                                           messages, hub)
    finally:
        studio.proxy, studio.sse, studio.wait_approval = old_proxy, old_sse, old_approval
        studio.MAX_TOOL_ROUNDS = old_rounds
        for key, value in old_state.items():
            if value is missing:
                studio.STATE.pop(key, None)
            else:
                studio.STATE[key] = value
        studio.PENDING_CALLS.clear()


def collect(case, hub, events):
    results = {e["tool_result"]["key"]: e["tool_result"]
               for e in events if "tool_result" in e}
    calls, failures, listed_schema_counts = [], [], []
    for event in events:
        card = event.get("tool_call")
        if not isinstance(card, dict):
            continue
        if card.get("trust") == "local":
            if card.get("name") == "mcp_tools" and (card.get("arguments") or {}).get("action") == "list":
                listed = results.get(card.get("key")) or {}
                if listed.get("ok"):
                    try:
                        payload = json.loads(listed.get("text") or "{}")
                        listed_schema_counts.append(len(payload.get("tools") or []))
                    except (TypeError, ValueError):
                        pass
            continue
        name = str(card.get("name") or "")
        result = results.get(card.get("key")) or {}
        raw = card.get("arguments")
        call = {"tool": hub.names.get(name, name), "args": {}}
        if isinstance(raw, dict):
            call["args"] = raw
        else:
            try:
                parsed = json.loads(raw or "{}")
                if not isinstance(parsed, dict):
                    raise ValueError("not an object")
                call["args"] = parsed
            except (TypeError, ValueError):
                call.update(args_error=True, raw_args=str(raw)[:2000])
        calls.append(call)
        if not result.get("ok"):
            failures.append(f"{call['tool']}: {str(result.get('text') or 'no result')[:300]}")
    steps = case.get("expected_actions") or []
    false_calls = sum(not any(tb.action_match(expected, call) for expected in steps)
                      for call in calls)
    listed_mean = (sum(listed_schema_counts) / len(listed_schema_counts)
                   if listed_schema_counts else None)
    return calls, failures, {"false_tool_calls": false_calls,
                             "selected_server_schemas_listed": listed_mean}


def run_trial(case, url, model, args, key):
    hub = FixtureHub(case)
    events, approvals, requests_log = [], [], []
    start = time.perf_counter()
    final = dispatch(case, hub, make_proxy(url, model, key, args, requests_log),
                     events, approvals, model)
    elapsed = time.perf_counter() - start
    calls, failures, metrics = collect(case, hub, events)
    schema_counts = [x.get("tool_schema_count") for x in requests_log
                     if isinstance(x.get("tool_schema_count"), (int, float))]
    metrics["top_level_schemas_per_request"] = (
        sum(schema_counts) / len(schema_counts) if schema_counts else None)
    text = final.get("text") or ""
    finished = not bool(final.get("tool_calls"))
    verdict, reasons = tb.grade(case, calls, text, hub.workspace.files, finished)
    reasons = list(dict.fromkeys(reasons + ["fixture dispatch failed: " + x for x in failures]))
    usage = {k: (sum(x[k] for x in requests_log if isinstance(x.get(k), (int, float))) or None)
             for k in ("prompt_tokens", "completion_tokens", "total_tokens")}
    return {
        "verdict": "wrong" if reasons else verdict, "reasons": reasons, "calls": calls,
        "final": text, "finished": finished,
        "served_model": next((x.get("model") for x in reversed(requests_log) if x.get("model")), None),
        "seconds": round(elapsed, 6), "requests": requests_log, "usage": usage,
        "model_request_count": len(requests_log),
        "tool_schemas_per_request": [x["tool_schema_count"] for x in requests_log],
        "total_tool_schemas_sent": sum(x["tool_schema_count"] for x in requests_log),
        "files_changed": sorted(p for p, v in hub.workspace.files.items()
                                if hub.initial_files.get(p) != v),
        "approvals": approvals, "fixture_catalog_sha256": hub.catalog_sha256,
        "router_metrics": metrics,
    }
