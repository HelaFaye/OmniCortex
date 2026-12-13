"""Production bridge evaluation uses the real Studio dispatcher and local tools only."""
import json
import sys
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "viz"), str(ROOT / "scripts")]

import studio
import toolcall_bench as tb
from mcp_toolcall_bench_fixture import FixtureHub
from mcp_toolcall_bench_runtime import dispatch, collect
from mcp_toolcall_bench_report import canonical_endpoint_base, make_identity, resolve_model_id, summarize
from types import SimpleNamespace


def _case():
    return {
        "id": "fixture-read-file",
        "user_prompt": "Read README.md and tell me the configured port.",
        "files": {"README.md": "DEFAULT_PORT = 8431\n"},
        "tools": ["read_file"],
        "expected_actions": [{"tool": "read_file", "args": {"path": "README.md"}}],
        "final_regex": ["8431"],
        "max_turns": 6,
    }


def _run(mode):
    case = _case()
    hub = FixtureHub(case)
    mcp_name = hub.original_to_mcp["read_file"]
    if mode == "eager":
        responses = [
            {"text": "", "tool_calls": [{"id": "e1", "name": mcp_name,
             "arguments": json.dumps({"path": "README.md"})}]},
            {"text": "The configured port is 8431.", "tool_calls": []},
        ]
    else:
        responses = [
            {"text": "", "tool_calls": [{"id": "s1", "name": "oc_tool_search",
             "arguments": json.dumps({"query": mcp_name, "limit": 5})}]},
            {"text": "", "tool_calls": [{"id": "d1", "name": "oc_tool_describe",
             "arguments": json.dumps({"name": mcp_name})}]},
            {"text": "", "tool_calls": [{"id": "c1", "name": "oc_tool_call",
             "arguments": json.dumps({"name": mcp_name, "arguments": {"path": "README.md"}})}]},
            {"text": "The configured port is 8431.", "tool_calls": []},
        ]
    offered = []
    requests_log = []
    def fake_proxy(_path, payload, **_kwargs):
        offered.append(payload["tools"])
        requests_log.append({"tool_names":[x.get("function",{}).get("name","") for x in payload["tools"]]})
        return responses.pop(0)
    events, approvals = [], []
    final = dispatch(case, mode, hub, fake_proxy, events, approvals, "fixture-model")
    calls, failures, searches, discovery = collect(case, hub, events, requests_log, mode)
    verdict, reasons = tb.grade(case, calls, final.get("text", ""), hub.workspace.files,
                                not bool(final.get("tool_calls")))
    return hub, offered, calls, failures, searches, discovery, approvals, verdict, reasons, final


def test_eager_arm_uses_full_fixture_catalog_and_real_dispatcher():
    hub, offered, calls, failures, searches, discovery, approvals, verdict, reasons, final = _run("eager")
    assert len(hub.definitions) >= studio.oc_mcp_search.DEFAULT_DEFERRAL_THRESHOLD
    assert len(offered) == 2
    assert all(len(tools) == len(hub.definitions) for tools in offered)
    assert calls == [{"tool": "read_file", "args": {"path": "README.md"}}]
    assert not failures and not searches and not approvals
    assert discovery["expected_tool_search_recall"] is None
    assert discovery["expected_tool_schema_availability"] == 1.0
    assert discovery["false_retrieved_names"] is None
    assert verdict == "correct" and not reasons
    assert "8431" in final["text"]


def test_deferred_arm_uses_production_stages_and_original_tool_identity():
    hub, offered, calls, failures, searches, discovery, approvals, verdict, reasons, final = _run("deferred")
    assert len(offered) == 4 and all(len(tools) == 3 for tools in offered)
    assert calls == [{"tool": "read_file", "args": {"path": "README.md"}}]
    assert not failures
    assert searches[0]["ok"] and hub.original_to_mcp["read_file"] in searches[0]["results"]
    assert discovery["expected_tool_search_recall"] == 1.0
    assert discovery["expected_tool_schema_availability"] is None
    assert discovery["false_retrieved_names"] == []
    assert verdict == "correct" and not reasons
    assert "8431" in final["text"]
    assert not approvals



def test_write_path_uses_real_permissions_and_fixture_only_approval(monkeypatch):
    case = {
        "id": "fixture-write",
        "user_prompt": "Create a file named output.txt containing done.",
        "files": {},
        "tools": ["write_file"],
        "expected_actions": [{"tool": "write_file", "args": {"path": "output.txt", "content": "done"}}],
        "expected_files": {"output.txt": {"has": ["done"]}},
        "max_turns": 6,
    }
    hub = FixtureHub(case)
    mcp_name = hub.original_to_mcp["write_file"]
    responses = [
        {"text": "", "tool_calls": [{"id": "w1", "name": mcp_name,
         "arguments": json.dumps({"path": "output.txt", "content": "done"})}]},
        {"text": "Created output.txt.", "tool_calls": []},
    ]
    offered = []
    requests_log = []
    def fake_proxy(_path, payload, **_kwargs):
        offered.append(payload["tools"])
        requests_log.append({"tool_names":[x.get("function",{}).get("name","") for x in payload["tools"]]})
        return responses.pop(0)
    events, approvals = [], []
    observed_models = []
    original_with_permissions = studio.with_permissions
    def capture_permission_model(decision, model, info, args):
        observed_models.append(model)
        return original_with_permissions(decision, model, info, args)
    monkeypatch.setattr(studio, "with_permissions", capture_permission_model)
    final = dispatch(case, "eager", hub, fake_proxy, events, approvals, "fixture-model")
    calls, failures, searches, _discovery = collect(case, hub, events, requests_log, "eager")
    verdict, reasons = tb.grade(case, calls, final.get("text", ""), hub.workspace.files,
                                not bool(final.get("tool_calls")))
    assert calls == [{"tool": "write_file", "args": {"path": "output.txt", "content": "done"}}]
    assert not failures and not searches
    assert approvals == [{"server": "filesystem", "tool": "write_file", "args": {"path": "output.txt", "content": "done"}}]
    assert observed_models == ["fixture-model"]
    assert hub.workspace.files == {"output.txt": "done"}
    assert verdict == "correct" and not reasons


def test_fixture_distractors_have_no_external_execution_path():
    hub = FixtureHub(_case())
    ok, result = hub.call("browser__open_url", {"url": "https://example.invalid"})
    assert not ok
    assert "no fixture implementation" in result
    assert hub.workspace.files == {"README.md": "DEFAULT_PORT = 8431\n"}



def test_endpoint_identity_preserves_api_path_and_rejects_credentials_or_query():
    assert canonical_endpoint_base("HTTPS://Example.COM:8443/proxy/v1/") == "https://example.com:8443/proxy/v1"
    with pytest.raises(ValueError, match="username/password"):
        canonical_endpoint_base("https://user:secret@example.com/v1")
    with pytest.raises(ValueError, match="query string"):
        canonical_endpoint_base("https://example.com/v1?token=secret")


def test_summary_requires_exact_expected_trial_coverage():
    cases = [{"id":"case-a","n_runs":1},{"id":"case-b","n_runs":1}]
    records = [
        {"case":"case-a","run":0,"mode":"eager","verdict":"correct","usage":{}},
        {"case":"case-a","run":0,"mode":"deferred","verdict":"correct","usage":{}},
        {"case":"case-b","run":0,"mode":"eager","verdict":"correct","usage":{}},
        # This unexpected key must not make up for the missing case-b/deferred pair.
        {"case":"unexpected-case","run":0,"mode":"deferred","verdict":"correct","usage":{}},
    ]
    summary = summarize(cases, records, ["eager","deferred"])
    assert summary["complete"] is False
    assert summary["desired_trials"] == 4
    assert summary["completed_trials"] == 3
    assert summary["modes"]["eager"]["trials"] == 2
    assert summary["modes"]["eager"]["passed"] == 2
    assert summary["missing_trials"] == [{"case":"case-b","run":0,"mode":"deferred"}]
    assert summary["unexpected_trials"] == [{"case":"unexpected-case","run":0,"mode":"deferred"}]



def test_benchmark_identity_records_tokenizer_and_transport_policy():
    args = SimpleNamespace(
        model_id="local-model", checkpoint="sha256:checkpoint", tokenizer="sha256:tokenizer",
        quantization="Q4_K_M", backend="llama.cpp build abc", temperature=0.2,
        max_tokens=256, seed=9, timeout=45.0, retries=2, max_turns=8, runs=3,
    )
    identity = make_identity(
        args, "https://Example.com/proxy/v1", "served-model", [_case()],
        "case-digest", ["eager", "deferred"],
    )
    assert identity["endpoint_base"] == "https://example.com/proxy/v1"
    assert identity["tokenizer"] == "sha256:tokenizer"
    assert identity["timeout_seconds"] == 45.0
    assert identity["retries"] == 2



def test_fixture_distractor_stays_inert_when_case_stub_has_same_local_name():
    case = {
        "id": "fixture-collision",
        "user_prompt": "Open a URL using the fixture stub.",
        "files": {},
        "tools": [],
        "stubs": [{
            "name": "open_url",
            "description": "Open a URL in the fixture",
            "parameters": {"type":"object","properties":{"url":{"type":"string"}}},
            "returns": "stub-only result",
        }],
        "expected_actions": [{"tool":"open_url","args":{"url":"https://example.invalid"}}],
        "max_turns": 4,
    }
    hub = FixtureHub(case)
    ok, result = hub.call("browser__open_url", {"url":"https://example.invalid"})
    assert not ok
    assert "inert catalog distractor" in result
    ok, result = hub.call(hub.original_to_mcp["open_url"], {"url":"https://example.invalid"})
    assert ok and result == "stub-only result"


def test_model_id_is_required_and_resolved_from_endpoint_or_override():
    assert resolve_model_id("", "endpoint-model") == "endpoint-model"
    assert resolve_model_id("override-model", "endpoint-model") == "override-model"
    with pytest.raises(SystemExit, match="permissions are model-scoped"):
        resolve_model_id("", None)
