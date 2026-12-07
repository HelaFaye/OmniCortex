#!/usr/bin/env python3
"""
Tool-call benchmark: does a model call the right tools, with the right arguments, in a sensible order?

Each case gives the model a prompt, a small workspace of files and some tools, then checks the tool calls it made
and what it answered. The case format follows the idea of turnstone's eval cases
(https://github.com/turnstonelabs/turnstone, docs/eval.md); no code is taken from it.

    python scripts/toolcall_bench.py run --endpoint http://127.0.0.1:8080/v1@my-model --out runs/tools-my-model
    python scripts/toolcall_bench.py run --endpoint ... --case read-before-edit --runs 5 --out runs/tools-x
    python scripts/toolcall_bench.py check --cases qa/toolcall/core.json      # validate cases, no model

The server must accept OpenAI-style `tools` (llama-server needs `--jinja`). Set the key, if any, in the
environment variable named by --api-key-env (default OC_API_KEY); it is never written to the results.

**Nothing the model does leaves the benchmark.** The workspace is a dictionary in memory and the other tools
return fixed text from the case, so the model's calls never touch the disk, the network or a real service.

## Case file

    {"defaults": {"n_runs": 3, "max_turns": 8},
     "cases": [{
        "id": "read-before-edit",
        "subject": "tools",
        "user_prompt": "Change greet() in app/util.py so it returns 'Hi'.",
        "files": {"app/util.py": "def greet():\\n    return 'Hello'\\n"},
        "tools": ["read_file", "edit_file", "write_file"],     # optional: default all workspace tools + stubs
        "stubs": [...],                                           # optional: extra tools with canned results
        "expected_actions": [{"tool": "read_file", "args": {"path": "app/util.py"}},
                             {"any": [{"tool": "edit_file", "args": {"path": "app/util.py"}},
                                      {"tool": "write_file", "args": {"path": "app/util.py"}}]}],
        "match_mode": "ordered_subset",
        "forbidden_actions": [{"tool": "write_file", "args": {"path": "app/other.py"}}],
        "final_regex": ["..."], "final_not_regex": ["..."],
        "expected_files": {"app/util.py": {"has": ["'Hi'"], "lacks": ["Hello"]}},
        "max_calls": 6}]}

**Workspace tools:** list_files, read_file, search, write_file, edit_file.

**Stub tools:** `{"name", "description", "parameters" (JSON schema), "returns"}`. `returns` is either a string, or a
list of `{"args": {...}, "result": "..."}` with an optional `{"default": "..."}` entry.

**Matching an action:**
- The tool name must be equal.
- Each argument listed must match the call's argument. Strings compare case-insensitively after trimming, and
  `path` arguments ignore a leading `./` or `/`. Numbers compare as numbers.
- `args_regex` matches an argument by regular expression instead.
- `{"any": [...]}` matches any one of its alternatives.

**match_mode:**
- `ordered_subset` (the default): the expected actions appear in order, and other calls may come between them.
- `subset`: each expected action matches a different call, in any order.
- `exact`: the calls are exactly the expected ones, in order. With `"expected_actions": []` this means the model must
  call no tool.

**A run passes only when all of these hold:**
- the match mode is satisfied;
- no forbidden action was called;
- no tool outside the case's tools was called;
- every argument string is valid JSON;
- the final answer matches every `final_regex` and no `final_not_regex` (case-insensitive);
- the files end as `expected_files` says;
- the number of calls is within `max_calls`;
- the model finished within `max_turns`.

Any other run is `wrong`, with the reasons listed. A request that fails is an `error`, kept in the ledger, retried on
the next resume and never counted as a result.

## Output (in --out)

- `identity.json`: what must stay the same for a run to resume. This is the cases' SHA-256, the endpoint host and
  model, the sampling settings and the turn limit. A different identity is refused.
- `ledger.jsonl`: every attempt, including failures, with the full transcript of tool calls.
- `summary.json` and `report.md`:
  - per case, passes out of runs;
  - the overall pass rate, and the share of cases passed on every run;
  - the mean number of calls;
  - the reasons runs failed;
  - provenance: the OmniCortex commit and the server's reported model.

`--record-stats` / `--publish-stats` record each graded run as `toolcall` results, so they sit in the model's stats
beside TestQA. Errors are left out.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
DEFAULT_CASES = ROOT / "qa" / "toolcall" / "core.json"
MATCH_MODES = ("ordered_subset", "subset", "exact")
CASE_KEYS = {"id", "subject", "user_prompt", "system", "files", "tools", "stubs", "expected_actions", "match_mode",
             "forbidden_actions", "final_regex", "final_not_regex", "expected_files", "max_calls", "n_runs",
             "max_turns", "note"}
MAX_RESULT = 6000                      # characters of a tool result shown to the model

# ------------------------------------------------------------------ workspace tools

WORKSPACE_TOOLS = {
    "list_files": {"description": "List the files in the workspace, optionally only those under a folder.",
                   "parameters": {"type": "object", "properties": {
                       "path": {"type": "string", "description": "folder to list; empty for everything"}}}},
    "read_file": {"description": "Read a file from the workspace.",
                  "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                                 "required": ["path"]}},
    "search": {"description": "Search the workspace's files for text (a regular expression, case-insensitive). "
                              "Returns matching lines as path:line: text.",
               "parameters": {"type": "object", "properties": {
                   "pattern": {"type": "string"},
                   "path": {"type": "string", "description": "only files under this folder; empty for all"}},
                   "required": ["pattern"]}},
    "write_file": {"description": "Create or replace a file in the workspace with the given content.",
                   "parameters": {"type": "object", "properties": {"path": {"type": "string"},
                                                                    "content": {"type": "string"}},
                                  "required": ["path", "content"]}},
    "edit_file": {"description": "Replace one exact occurrence of old text with new text in a workspace file.",
                  "parameters": {"type": "object", "properties": {"path": {"type": "string"},
                                                                   "old": {"type": "string"},
                                                                   "new": {"type": "string"}},
                                 "required": ["path", "old", "new"]}},
}


def norm_path(p) -> str:
    p = str(p or "").strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


class Workspace:
    """Files in memory. Nothing here reads or writes the real disk."""

    def __init__(self, files: dict):
        self.files = {norm_path(k): str(v) for k, v in (files or {}).items()}

    def _under(self, folder) -> list[str]:
        f = norm_path(folder).rstrip("/")
        return sorted(p for p in self.files if not f or p == f or p.startswith(f + "/"))

    def call(self, name: str, args: dict) -> str:
        if name == "list_files":
            found = self._under(args.get("path", ""))
            return "\n".join(found) if found else "no files"
        if name == "read_file":
            p = norm_path(args.get("path"))
            return self.files[p] if p in self.files else f"error: no such file: {p}"
        if name == "search":
            pat = str(args.get("pattern", ""))
            try:
                rx = re.compile(pat, re.I)
            except re.error:
                rx = re.compile(re.escape(pat), re.I)
            hits = [f"{p}:{i}: {line}" for p in self._under(args.get("path", ""))
                    for i, line in enumerate(self.files[p].splitlines(), 1) if rx.search(line)]
            return "\n".join(hits[:50]) + (f"\n... {len(hits) - 50} more" if len(hits) > 50 else "") if hits \
                else "no matches"
        if name == "write_file":
            p = norm_path(args.get("path"))
            if not p:
                return "error: path is empty"
            self.files[p] = str(args.get("content", ""))
            return f"wrote {p} ({len(self.files[p])} characters)"
        if name == "edit_file":
            p = norm_path(args.get("path"))
            if p not in self.files:
                return f"error: no such file: {p}"
            old, new = str(args.get("old", "")), str(args.get("new", ""))
            n = self.files[p].count(old) if old else 0
            if n != 1:
                return f"error: the old text occurs {n} times in {p}; it must occur exactly once"
            self.files[p] = self.files[p].replace(old, new, 1)
            return f"edited {p}"
        raise KeyError(name)


def stub_result(stub: dict, args: dict) -> str:
    ret = stub.get("returns", "")
    if isinstance(ret, str):
        return ret
    default = "error: no result for these arguments"
    for r in ret:
        if "default" in r:
            default = str(r["default"])
        elif all(value_match(v, args.get(k)) for k, v in (r.get("args") or {}).items()):
            return str(r.get("result", ""))
    return default


def tool_specs(case: dict) -> list[dict]:
    names = case.get("tools") or list(WORKSPACE_TOOLS)
    out = [{"type": "function", "function": {"name": n, **WORKSPACE_TOOLS[n]}} for n in names]
    for s in case.get("stubs") or []:
        out.append({"type": "function", "function": {
            "name": s["name"], "description": s.get("description", ""),
            "parameters": s.get("parameters") or {"type": "object", "properties": {}}}})
    return out


# ------------------------------------------------------------------ matching

def value_match(want, got, key: str = "") -> bool:
    if got is None:
        return False
    if isinstance(want, (int, float)) and not isinstance(want, bool) or isinstance(got, (int, float)) \
            and not isinstance(got, bool):
        try:
            return float(want) == float(got)
        except (TypeError, ValueError):
            pass
    if key == "path":
        return norm_path(want).lower() == norm_path(got).lower()
    if isinstance(want, (dict, list)) or isinstance(got, (dict, list)):
        return json.dumps(want, sort_keys=True) == json.dumps(got, sort_keys=True)
    return str(want).strip().lower() == str(got).strip().lower()


def action_match(exp: dict, call: dict) -> bool:
    if "any" in exp:
        return any(action_match(e, call) for e in exp["any"])
    if exp.get("tool") != call.get("tool"):
        return False
    args = call.get("args") if isinstance(call.get("args"), dict) else {}
    for k, v in (exp.get("args") or {}).items():
        if not value_match(v, args.get(k), k):
            return False
    for k, pat in (exp.get("args_regex") or {}).items():
        if k not in args or not re.search(pat, str(args[k]), re.I):
            return False
    return True


def subset_match(expected: list, calls: list) -> bool:
    """Each expected action matched to a different call (a small bipartite matching)."""
    used: set[int] = set()

    def go(i: int) -> bool:
        if i == len(expected):
            return True
        for j, c in enumerate(calls):
            if j not in used and action_match(expected[i], c):
                used.add(j)
                if go(i + 1):
                    return True
                used.discard(j)
        return False
    return go(0)


def sequence_ok(expected: list, calls: list, mode: str) -> tuple[bool, str]:
    if mode == "exact":
        ok = len(expected) == len(calls) and all(action_match(e, c) for e, c in zip(expected, calls))
        return ok, "" if ok else f"exact: wanted {len(expected)} calls in order, got {len(calls)} that differ"
    if mode == "subset":
        ok = subset_match(expected, calls)
        return ok, "" if ok else "subset: an expected call is missing"
    i = 0
    for c in calls:
        if i < len(expected) and action_match(expected[i], c):
            i += 1
    return i == len(expected), "" if i == len(expected) else f"ordered_subset: {i}/{len(expected)} in order"


def describe(exp: dict) -> str:
    if "any" in exp:
        return " or ".join(describe(e) for e in exp["any"])
    a = ", ".join(f"{k}={v!r}" for k, v in (exp.get("args") or {}).items())
    return f"{exp.get('tool')}({a})"


def grade(case: dict, calls: list, final: str | None, files: dict, finished: bool) -> tuple[str, list[str]]:
    why = []
    if not finished:
        why.append(f"did not finish within {case['max_turns']} turns")
    offered = {t["function"]["name"] for t in tool_specs(case)}
    for c in calls:
        if c["tool"] not in offered:
            why.append(f"called a tool that wasn't offered: {c['tool']}")
        if c.get("args_error"):
            why.append(f"{c['tool']}: arguments were not valid JSON")
    ok, msg = sequence_ok(case.get("expected_actions") or [], calls, case.get("match_mode", "ordered_subset"))
    if not ok:
        why.append(msg)
    for f in case.get("forbidden_actions") or []:
        if any(action_match(f, c) for c in calls):
            why.append(f"forbidden call: {describe(f)}")
    text = final or ""
    for pat in case.get("final_regex") or []:
        if not re.search(pat, text, re.I | re.S):
            why.append(f"answer lacks /{pat}/")
    for pat in case.get("final_not_regex") or []:
        if re.search(pat, text, re.I | re.S):
            why.append(f"answer has /{pat}/")
    for path, rule in (case.get("expected_files") or {}).items():
        content = files.get(norm_path(path))
        if content is None:
            why.append(f"{path} is missing")
            continue
        why += [f"{path} lacks /{p}/" for p in rule.get("has", []) if not re.search(p, content)]
        why += [f"{path} still has /{p}/" for p in rule.get("lacks", []) if re.search(p, content)]
    if case.get("max_calls") is not None and len(calls) > case["max_calls"]:
        why.append(f"{len(calls)} calls, over the limit of {case['max_calls']}")
    return ("wrong" if why else "correct"), list(dict.fromkeys(why))


# ------------------------------------------------------------------ cases

def load_cases(paths: list[str]) -> tuple[list[dict], str]:
    """-> (cases with defaults applied, SHA-256 over the files' bytes in order)."""
    h, cases, seen = hashlib.sha256(), [], set()
    for p in paths:
        raw = Path(p).read_bytes()
        h.update(Path(p).name.encode() + b"\0" + raw + b"\0")
        doc = json.loads(raw)
        d = doc.get("defaults") or {}
        for c in doc.get("cases") or []:
            c = {"n_runs": d.get("n_runs", 1), "max_turns": d.get("max_turns", 8),
                 "match_mode": d.get("match_mode", "ordered_subset"), "subject": d.get("subject", "tools"), **c}
            problems = validate(c)
            if problems:
                raise SystemExit(f"{p}: case {c.get('id')!r}: " + "; ".join(problems))
            if c["id"] in seen:
                raise SystemExit(f"{p}: duplicate case id {c['id']!r}")
            seen.add(c["id"])
            cases.append(c)
    return cases, h.hexdigest()


def validate(c: dict) -> list[str]:
    out = []
    if not c.get("id") or not c.get("user_prompt"):
        out.append("needs id and user_prompt")
    unknown = set(c) - CASE_KEYS
    if unknown:
        out.append(f"unknown keys {sorted(unknown)}")
    if c.get("match_mode") not in MATCH_MODES:
        out.append(f"match_mode must be one of {MATCH_MODES}")
    bad = [t for t in c.get("tools") or [] if t not in WORKSPACE_TOOLS]
    if bad:
        out.append(f"unknown workspace tools {bad}")
    names = [s.get("name") for s in c.get("stubs") or []]
    if any(not n or n in WORKSPACE_TOOLS for n in names) or len(set(names)) != len(names):
        out.append("each stub needs a unique name that isn't a workspace tool")
    try:
        offered = {t["function"]["name"] for t in tool_specs(c)}
    except KeyError as e:
        return out + [f"bad tool {e}"]

    def tools_in(a):
        return [t for e in a.get("any", []) for t in tools_in(e)] if "any" in a else [a.get("tool")]
    for a in (c.get("expected_actions") or []) + (c.get("forbidden_actions") or []):
        for t in tools_in(a):
            if t not in offered:
                out.append(f"action names {t!r}, which the case doesn't offer")
    for pat in [*(c.get("final_regex") or []), *(c.get("final_not_regex") or []),
                *[p for r in (c.get("expected_files") or {}).values() for p in r.get("has", []) + r.get("lacks", [])]]:
        try:
            re.compile(pat)
        except re.error as e:
            out.append(f"bad regex {pat!r}: {e}")
    if int(c.get("n_runs", 1)) < 1 or int(c.get("max_turns", 1)) < 1:
        out.append("n_runs and max_turns must be at least 1")
    return out


# ------------------------------------------------------------------ the model loop

def parse_endpoint(spec: str) -> tuple[str, str | None]:
    url, model = spec, None
    if "@" in spec.split("//", 1)[-1]:
        url, model = spec.rsplit("@", 1)
    url = url.rstrip("/")
    if not url.endswith("/v1"):
        url += "/v1"
    return url, model


def post(url: str, body: dict, key: str, timeout: float) -> dict:
    import requests
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    r = requests.post(f"{url}/chat/completions", json=body, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r.json()


def run_case(case: dict, url: str, model: str | None, a, key: str) -> dict:
    ws = Workspace(case.get("files"))
    stubs = {s["name"]: s for s in case.get("stubs") or []}
    msgs = ([{"role": "system", "content": case["system"]}] if case.get("system") else []) + \
        [{"role": "user", "content": case["user_prompt"]}]
    calls, final, finished, served, usage = [], None, False, None, Counter()
    tools = tool_specs(case)
    for _ in range(int(case["max_turns"])):
        body = {"messages": msgs, "tools": tools, "tool_choice": "auto", "temperature": a.temperature,
                "max_tokens": a.max_tokens}
        if model:
            body["model"] = model
        if a.seed is not None:
            body["seed"] = a.seed
        d = post(url, body, key, a.timeout)
        served = d.get("model") or served
        for k, v in (d.get("usage") or {}).items():
            if isinstance(v, (int, float)):
                usage[k] += v
        msg = d["choices"][0]["message"]
        tcs = msg.get("tool_calls") or []
        if not tcs:
            final, finished = msg.get("content") or "", True
            break
        msgs.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tcs})
        for tc in tcs:
            fn = tc.get("function") or {}
            name, raw = fn.get("name", ""), fn.get("arguments")
            rec = {"tool": name, "args": {}}
            if isinstance(raw, dict):
                rec["args"] = raw
            else:
                try:
                    rec["args"] = json.loads(raw or "{}")
                    if not isinstance(rec["args"], dict):
                        raise ValueError
                except ValueError:
                    rec["args"], rec["args_error"], rec["raw_args"] = {}, True, str(raw)[:2000]
            if rec.get("args_error"):
                result = "error: the arguments were not a JSON object"
            elif name in stubs:
                result = stub_result(stubs[name], rec["args"])
            elif name in {t["function"]["name"] for t in tools}:
                result = ws.call(name, rec["args"])
            else:
                result = f"error: there is no tool named {name}"
            rec["result"] = result[:MAX_RESULT]
            calls.append(rec)
            msgs.append({"role": "tool", "tool_call_id": tc.get("id", ""), "name": name, "content": rec["result"]})
    verdict, why = grade(case, calls, final, ws.files, finished)
    return {"verdict": verdict, "reasons": why, "calls": calls, "final": final, "finished": finished,
            "served_model": served, "usage": dict(usage),
            "files_changed": sorted(p for p, v in ws.files.items()
                                    if {norm_path(k): v for k, v in (case.get("files") or {}).items()}.get(p) != v)}


# ------------------------------------------------------------------ results

def git_commit() -> dict:
    def g(*args):
        r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    st = g("status", "--porcelain")
    return {"commit": g("rev-parse", "HEAD"), "dirty": None if st is None else bool(st)}


def summarize(cases: list[dict], latest: dict, ledger_n: int, errors_n: int) -> dict:
    per, reasons, n_calls, graded = [], Counter(), [], 0
    for c in cases:
        runs = [latest[(c["id"], i)] for i in range(int(c["n_runs"])) if (c["id"], i) in latest]
        ok = sum(r["verdict"] == "correct" for r in runs)
        graded += len(runs)
        for r in runs:
            n_calls.append(len(r["calls"]))
            reasons.update(r["reasons"])
        per.append({"id": c["id"], "subject": c["subject"], "runs": len(runs),
                    "wanted": int(c["n_runs"]), "passed": ok})
    complete = all(p["runs"] == p["wanted"] for p in per)
    passed = sum(p["passed"] for p in per)
    return {"complete": complete, "graded_runs": graded, "passed_runs": passed,
            "pass_rate": round(passed / graded, 4) if graded else None,
            "cases_all_runs_passed": sum(p["runs"] == p["wanted"] and p["passed"] == p["wanted"] for p in per),
            "cases": len(per), "mean_calls": round(sum(n_calls) / len(n_calls), 2) if n_calls else None,
            "attempts_in_ledger": ledger_n, "errored_attempts": errors_n,
            "top_reasons": reasons.most_common(10), "per_case": per}


def report_md(s: dict, ident: dict) -> str:
    lines = [f"# Tool-call benchmark: {ident['model'] or '(server default model)'}", "",
             f"- endpoint host: {ident['endpoint_host']}; served model: {s.get('served_model')}",
             f"- cases: {', '.join(ident['case_files'])} (sha256 {ident['cases_sha256'][:16]}…)",
             f"- temperature {ident['temperature']}, max_tokens {ident['max_tokens']}, seed {ident['seed']}",
             f"- OmniCortex commit {s['provenance'].get('commit')} (dirty: {s['provenance'].get('dirty')})",
             f"- **{'complete' if s['complete'] else 'INCOMPLETE'}**: {s['passed_runs']}/{s['graded_runs']} runs "
             f"passed (pass rate {s['pass_rate']}); {s['cases_all_runs_passed']}/{s['cases']} cases passed every run;"
             f" mean {s['mean_calls']} calls per run; {s['errored_attempts']} errored attempts kept in the ledger",
             "", "| Case | Passed | Runs |", "|---|---|---|"]
    lines += [f"| {p['id']} | {p['passed']} | {p['runs']}/{p['wanted']} |" for p in s["per_case"]]
    if s["top_reasons"]:
        lines += ["", "## Why runs failed", ""] + [f"- {n}× {r}" for r, n in s["top_reasons"]]
    lines += ["", "A score is a measurement of this model, quantization and settings on these cases, not a "
              "guarantee of its behaviour elsewhere."]
    return "\n".join(lines) + "\n"


def attempt_once(c: dict, i: int, url: str, model, a, key: str, ledger: Path, latest: dict):
    """One attempt at run i of case c, appended to the ledger. -> the served model name, if it answered."""
    t0 = time.time()
    try:
        r = run_case(c, url, model, a, key)
    except Exception as e:                                   # noqa: BLE001 - kept as an errored attempt
        msg = str(e)
        if key:
            msg = msg.replace(key, "***")
        r = {"verdict": "error", "reasons": [f"{type(e).__name__}: {msg[:300]}"], "calls": [], "final": None}
    r.update({"case": c["id"], "run": i, "subject": c["subject"], "seconds": round(time.time() - t0, 3),
              "t": round(t0, 3)})
    with open(ledger, "a", encoding="utf-8") as f:
        f.write(json.dumps(r) + "\n")
    if r["verdict"] == "error":
        print(f"{c['id']} run {i}: error: {r['reasons'][0]}", flush=True)
        return None
    latest[(c["id"], i)] = r
    print(f"{c['id']} run {i}: {r['verdict']}" + (f" ({'; '.join(r['reasons'])})" if r["reasons"] else ""),
          flush=True)
    return r.get("served_model")


def cmd_run(a) -> int:
    paths = a.cases or [str(DEFAULT_CASES)]
    cases, sha = load_cases(paths)
    if a.case:
        missing = set(a.case) - {c["id"] for c in cases}
        if missing:
            raise SystemExit(f"no such case: {sorted(missing)}")
        cases = [c for c in cases if c["id"] in a.case]
    for c in cases:
        if a.runs:
            c["n_runs"] = a.runs
        if a.max_turns:
            c["max_turns"] = a.max_turns
    url, model = parse_endpoint(a.endpoint)
    ident = {"cases_sha256": sha, "case_files": [Path(p).name for p in paths], "endpoint_host": urlsplit(url).netloc,
             "model": model, "temperature": a.temperature, "max_tokens": a.max_tokens, "seed": a.seed,
             "max_turns": a.max_turns, "runs": a.runs}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    idf = out / "identity.json"
    if idf.exists():
        old = json.loads(idf.read_text())
        if old != ident:
            diff = sorted(k for k in set(old) | set(ident) if old.get(k) != ident.get(k))
            raise SystemExit(f"{out} holds a different run ({', '.join(diff)} differ); use another --out")
    else:
        idf.write_text(json.dumps(ident, indent=1) + "\n")
    key = os.environ.get(a.api_key_env, "")
    ledger = out / "ledger.jsonl"
    latest, n_led, n_err = {}, 0, 0
    if ledger.exists():
        for line in ledger.read_text().splitlines():
            r = json.loads(line)
            n_led += 1
            if r["verdict"] == "error":
                n_err += 1
            else:
                latest[(r["case"], r["run"])] = r
    served, before = None, set(latest)
    for c in cases:
        for i in range(int(c["n_runs"])):
            for attempt in range(1 + max(0, a.retries)):
                if (c["id"], i) in latest:
                    break
                served = attempt_once(c, i, url, model, a, key, ledger, latest) or served
                n_led += 1
                n_err += (c["id"], i) not in latest
    s = summarize(cases, latest, n_led, n_err)
    s.update({"identity": ident, "provenance": git_commit(), "served_model": served or next(
        (r.get("served_model") for r in latest.values() if r.get("served_model")), None)})
    (out / "summary.json").write_text(json.dumps(s, indent=1) + "\n")
    (out / "report.md").write_text(report_md(s, ident))
    print(f"{s['passed_runs']}/{s['graded_runs']} runs passed; {'complete' if s['complete'] else 'INCOMPLETE'}; "
          f"report: {out / 'report.md'}")
    new = [r for k, r in latest.items() if k not in before]       # runs graded now: a resume records no run twice
    if (a.record_stats is not None or a.publish_stats) and new:
        import testqa as tq
        from types import SimpleNamespace
        rows = [{"id": f"{r['case']}#{r['run']}", "kind": "toolcall", "subject": r["subject"],
                 "verdict": r["verdict"]} for r in new]
        n = tq.record_stats(a.model_id or model or "unknown",
                            rows, SimpleNamespace(record_stats=a.record_stats, publish_stats=a.publish_stats,
                                                  api_key=os.environ.get(a.stats_key_env, "")), source="toolcall")
        print(f"recorded {n} results")
    return 0 if s["complete"] else 3


def cmd_check(a) -> int:
    cases, sha = load_cases(a.cases or [str(DEFAULT_CASES)])
    print(f"{len(cases)} cases, sha256 {sha}")
    for c in cases:
        print(f"  {c['id']}: {c['match_mode']}, {len(c.get('expected_actions') or [])} expected, "
              f"{c['n_runs']} runs, tools {[t['function']['name'] for t in tool_specs(c)]}")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0].strip())
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run cases against an OpenAI-compatible server")
    r.add_argument("--endpoint", required=True, help="URL@model")
    r.add_argument("--cases", nargs="+", help=f"case files (default {DEFAULT_CASES.relative_to(ROOT)})")
    r.add_argument("--case", nargs="+", help="only these case ids")
    r.add_argument("--out", required=True)
    r.add_argument("--runs", type=int, default=0, help="runs per case (default: the case file's)")
    r.add_argument("--max-turns", type=int, default=0, help="model turns per run (default: the case file's)")
    r.add_argument("--temperature", type=float, default=0.6)
    r.add_argument("--max-tokens", type=int, default=1024)
    r.add_argument("--seed", type=int, default=None)
    r.add_argument("--timeout", type=float, default=300.0, help="seconds per request")
    r.add_argument("--retries", type=int, default=2, help="extra attempts for a run whose request failed")
    r.add_argument("--api-key-env", default="OC_API_KEY", help="environment variable holding the server's key")
    r.add_argument("--model-id", default="", help="name to record stats under (default: the endpoint's model)")
    r.add_argument("--record-stats", nargs="?", const="", metavar="DIR", help="append to local rolling stats")
    r.add_argument("--publish-stats", metavar="STUDIO_URL", help="send to a running Studio")
    r.add_argument("--stats-key-env", default="OC_STUDIO_KEY", help="environment variable holding Studio's key")
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser("check", help="validate case files without a model")
    c.add_argument("--cases", nargs="+")
    c.set_defaults(fn=cmd_check)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
