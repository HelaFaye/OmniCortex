"""Production bridge evaluation uses the real Studio dispatcher and local tools only."""
import json
import sys
from types import SimpleNamespace

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "viz"), str(ROOT / "scripts")]

import studio
import toolcall_bench as tb
from mcp_toolcall_bench_fixture import FixtureHub
from mcp_toolcall_bench_runtime import dispatch, collect
from mcp_toolcall_bench_report import canonical_endpoint_base, make_identity, resolve_model_id, summarize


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


def _run():
    case = _case()
    hub = FixtureHub(case)
    mcp_name = hub.original_to_mcp["read_file"]
    server = hub.servers[mcp_name]
    responses = [
        {"text": "", "tool_calls": [{"id": "list1", "name": "mcp_tools",
         "arguments": json.dumps({"action": "list", "server": server})}]},
        {"text": "", "tool_calls": [{"id": "call1", "name": "mcp_tools",
         "arguments": json.dumps({"action": "call", "server": server, "tool": "read_file",
                                  "args": {"path": "README.md"}})}]},
        {"text": "The configured port is 8431.", "tool_calls": []},
    ]
    offered = []
    requests_log = []
    def fake_proxy(_path, payload, **_kwargs):
        offered.append(payload["tools"])
        requests_log.append({"tool_names":[x.get("function",{}).get("name","") for x in payload["tools"]]})
        return responses.pop(0)
    events, approvals = [], []
    final = dispatch(case, hub, fake_proxy, events, approvals, "fixture-model")
    calls, failures, metrics = collect(case, hub, events)
    verdict, reasons = tb.grade(case, calls, final.get("text", ""), hub.workspace.files,
                                not bool(final.get("tool_calls")))
    return hub, offered, calls, failures, metrics, approvals, verdict, reasons, final


def test_compact_router_keeps_external_schemas_out_of_the_model_prefix():
    hub, offered, calls, failures, metrics, approvals, verdict, reasons, final = _run()
    assert len(hub.definitions) > 5
    assert len(offered) == 3
    assert all([x["function"]["name"] for x in tools] ==
               ["core_memory", "scope", "history", "python_repl", "mcp_tools"] for tools in offered)
    assert all(hub.original_to_mcp["read_file"] not in
               [x["function"]["name"] for x in tools] for tools in offered)
    assert calls == [{"tool": "read_file", "args": {"path": "README.md"}}]
    assert not failures and not approvals
    assert metrics["top_level_schemas_per_request"] == 5
    assert metrics["selected_server_schemas_listed"] == 1
    assert metrics["false_tool_calls"] == 0
    assert verdict == "correct" and not reasons
    assert "8431" in final["text"]


def test_router_preserves_original_tool_identity():
    hub, offered, calls, failures, _metrics, approvals, verdict, reasons, final = _run()
    assert calls[0]["tool"] == "read_file"
    assert hub.dispatches[0]["name"] == hub.original_to_mcp["read_file"]
    assert hub.servers[hub.dispatches[0]["name"]] == "filesystem"
    assert not failures and not approvals
    assert verdict == "correct" and "8431" in final["text"]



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
    server = hub.servers[mcp_name]
    responses = [
        {"text": "", "tool_calls": [{"id": "wl", "name": "mcp_tools",
         "arguments": json.dumps({"action": "list", "server": server})}]},
        {"text": "", "tool_calls": [{"id": "wc", "name": "mcp_tools",
         "arguments": json.dumps({"action": "call", "server": server, "tool": "write_file",
                                  "args": {"path": "output.txt", "content": "done"}})}]},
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
    final = dispatch(case, hub, fake_proxy, events, approvals, "fixture-model")
    calls, failures, _metrics = collect(case, hub, events)
    verdict, reasons = tb.grade(case, calls, final.get("text", ""), hub.workspace.files,
                                not bool(final.get("tool_calls")))
    assert calls == [{"tool": "write_file", "args": {"path": "output.txt", "content": "done"}}]
    assert not failures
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
        {"case":"case-a","run":0,"mode":"router","verdict":"correct","usage":{}},
        {"case":"unexpected-case","run":0,"mode":"router","verdict":"correct","usage":{}},
    ]
    summary = summarize(cases, records, ["router"])
    assert summary["complete"] is False
    assert summary["desired_trials"] == 2
    assert summary["completed_trials"] == 1
    assert summary["modes"]["router"]["trials"] == 1
    assert summary["modes"]["router"]["passed"] == 1
    assert summary["missing_trials"] == [{"case":"case-b","run":0,"mode":"router"}]
    assert summary["unexpected_trials"] == [{"case":"unexpected-case","run":0,"mode":"router"}]



def test_benchmark_identity_records_tokenizer_and_transport_policy():
    args = SimpleNamespace(
        model_id="local-model", checkpoint="sha256:checkpoint", tokenizer="sha256:tokenizer",
        quantization="Q4_K_M", backend="llama.cpp build abc", temperature=0.2,
        max_tokens=256, seed=9, timeout=45.0, retries=2, max_turns=8, runs=3,
    )
    identity = make_identity(
        args, "https://Example.com/proxy/v1", "served-model", [_case()],
        "case-digest", ["router"],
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


def test_benchmark_cli_imports_without_test_path_bootstrap():
    import subprocess
    script = ROOT / "scripts" / "mcp_toolcall_bench.py"
    completed = subprocess.run([sys.executable, str(script), "--help"],
                               cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert completed.returncode == 0, completed.stderr
    assert "compact MCP router" in completed.stdout
