"""Production bridge evaluation uses the real Studio dispatcher and local tools only."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "viz"), str(ROOT / "scripts")]

import studio
import toolcall_bench as tb
from mcp_toolcall_bench_fixture import FixtureHub
from mcp_toolcall_bench_runtime import dispatch, collect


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
    def fake_proxy(_path, payload, **_kwargs):
        offered.append(payload["tools"])
        return responses.pop(0)
    events, approvals = [], []
    final = dispatch(case, mode, hub, fake_proxy, events, approvals)
    calls, failures, searches, discovery = collect(case, hub, events)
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
    assert verdict == "correct" and not reasons
    assert "8431" in final["text"]


def test_deferred_arm_uses_production_stages_and_original_tool_identity():
    hub, offered, calls, failures, searches, discovery, approvals, verdict, reasons, final = _run("deferred")
    assert len(offered) == 4 and all(len(tools) == 3 for tools in offered)
    assert calls == [{"tool": "read_file", "args": {"path": "README.md"}}]
    assert not failures
    assert searches[0]["ok"] and hub.original_to_mcp["read_file"] in searches[0]["results"]
    assert discovery["expected_tool_recall"] == 1.0
    assert verdict == "correct" and not reasons
    assert "8431" in final["text"]
    assert not approvals



def test_write_path_uses_real_permissions_and_fixture_only_approval():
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
    def fake_proxy(_path, payload, **_kwargs):
        offered.append(payload["tools"])
        return responses.pop(0)
    events, approvals = [], []
    original_approval = studio.wait_approval
    def approve(key):
        pending = studio.PENDING_CALLS[key]
        approvals.append((pending["server"], pending["tool"], dict(pending["args"])))
        return True
    studio.wait_approval = approve
    try:
        final = dispatch(case, "eager", hub, fake_proxy, events, approvals)
    finally:
        studio.wait_approval = original_approval
    calls, failures, searches, _discovery = collect(case, hub, events)
    verdict, reasons = tb.grade(case, calls, final.get("text", ""), hub.workspace.files,
                                not bool(final.get("tool_calls")))
    assert calls == [{"tool": "write_file", "args": {"path": "output.txt", "content": "done"}}]
    assert not failures and not searches
    assert approvals == [{"server": "filesystem", "tool": "write_file", "args": {"path": "output.txt", "content": "done"}}]
    assert hub.workspace.files == {"output.txt": "done"}
    assert verdict == "correct" and not reasons


def test_fixture_distractors_have_no_external_execution_path():
    hub = FixtureHub(_case())
    ok, result = hub.call("browser__open_url", {"url": "https://example.invalid"})
    assert not ok
    assert "no fixture implementation" in result
    assert hub.workspace.files == {"README.md": "DEFAULT_PORT = 8431\n"}
