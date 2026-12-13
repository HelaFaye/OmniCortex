"""Studio integration tests for deferred MCP tool discovery."""
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viz"))
sys.path.insert(0, str(ROOT / "scripts"))
import studio


class _Rules:
    def __init__(self):
        self.calls = []

    def decide(self, server, tool, args, annotations, auto_approve=None):
        self.calls.append((server, tool, dict(args), annotations, auto_approve))
        return {"action": "allow", "by": "autoApprove", "reason": "fixture"}


class _Hub:
    def __init__(self, tool_defs):
        self.tool_defs = tool_defs
        self.info_calls = []
        self.tool_calls = []

    def openai_tools(self):
        return self.tool_defs

    def tool_info(self, name):
        self.info_calls.append(name)
        return {
            "server": "github",
            "tool": "create_issue",
            "annotations": {"readOnlyHint": False},
            "auto_approve": True,
            "trust": "untrusted",
        }

    def call(self, name, arguments):
        self.tool_calls.append((name, dict(arguments)))
        return True, "created issue #314"


def _tool(name, description, properties=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties or {}},
        },
    }


def _completion(name, arguments, call_id):
    return {
        "text": "",
        "tool_calls": [{
            "id": call_id,
            "name": name,
            "arguments": json.dumps(arguments),
        }],
    }


def test_deferred_bridge_resolves_original_tool_and_preserves_authorization(monkeypatch):
    tool_defs = [
        _tool("github__create_issue", "Create a GitHub issue", {"title": {}, "body": {}})
    ]
    tool_defs.extend(
        _tool(f"other{i}__tool{i}", f"Unrelated utility tool {i}", {"value": {}})
        for i in range(15)
    )
    hub = _Hub(tool_defs)
    rules = _Rules()
    responses = [
        _completion("oc_tool_search", {"query": "create github issue"}, "s1"),
        _completion("oc_tool_describe", {"name": "github__create_issue"}, "s2"),
        _completion("oc_tool_call", {
            "name": "github__create_issue",
            "arguments": {"title": "Search result", "body": "Found through BM25"},
        }, "s3"),
        {"text": "Created the issue.", "tool_calls": []},
    ]
    proxy_calls = []
    events = []

    def fake_proxy(path, payload, **kwargs):
        proxy_calls.append((path, payload["tools"], list(payload["messages"])))
        return responses.pop(0)

    def wait_approval(key):
        pending = studio.PENDING_CALLS[key]
        assert pending["server"] == "github"
        assert pending["tool"] == "create_issue"
        assert pending["args"] == {"title": "Search result", "body": "Found through BM25"}
        assert pending["trust"] == "untrusted"
        return True

    monkeypatch.setattr(studio, "proxy", fake_proxy)
    monkeypatch.setattr(studio, "sse", lambda _w, event: events.append(event))
    monkeypatch.setattr(studio, "tool_rules", lambda: rules)
    monkeypatch.setattr(studio, "with_permissions", lambda decision, *_args: decision)
    monkeypatch.setattr(studio, "wait_approval", wait_approval)
    studio.PENDING_CALLS.clear()

    result = studio.chat_with_tools(
        io.BytesIO(), {"model": "fixture-model"},
        [{"role": "user", "content": "Create a GitHub issue"}], hub,
    )

    assert result["text"] == "Created the issue."
    assert all(len(tools) == 3 for _path, tools, _msgs in proxy_calls)
    assert [name for name in hub.info_calls] == ["github__create_issue"]
    assert hub.tool_calls == [(
        "github__create_issue",
        {"title": "Search result", "body": "Found through BM25"},
    )]
    # The original, resolved operation—not oc_tool_call—is authorized.
    assert rules.calls == [(
        "github", "create_issue",
        {"title": "Search result", "body": "Found through BM25"},
        {}, False,
    )]
    assert not studio.PENDING_CALLS
    tool_cards = [event["tool_call"] for event in events if "tool_call" in event]
    assert [card["name"] for card in tool_cards] == [
        "oc_tool_search", "oc_tool_describe", "github__create_issue",
    ]
    assert tool_cards[-1]["bridge_name"] == "oc_tool_call"
    tool_results = [event["tool_result"] for event in events if "tool_result" in event]
    assert len(tool_results) == 3 and all(event["ok"] for event in tool_results)


def test_deferred_catalog_rejects_direct_hidden_tool_call(monkeypatch):
    tool_defs = [_tool(f"server__tool{i}", f"tool capability {i}") for i in range(16)]
    hub = _Hub(tool_defs)
    responses = [
        _completion("server__tool0", {"value": 1}, "direct"),
        {"text": "I need to search first.", "tool_calls": []},
    ]
    events = []
    monkeypatch.setattr(studio, "proxy", lambda *_args, **_kwargs: responses.pop(0))
    monkeypatch.setattr(studio, "sse", lambda _w, event: events.append(event))
    hub.tool_info = lambda _name: (_ for _ in ()).throw(AssertionError("hidden tool must not resolve"))
    hub.call = lambda *_args: (_ for _ in ()).throw(AssertionError("hidden tool must not execute"))

    studio.chat_with_tools(
        io.BytesIO(), {"model": "fixture-model"},
        [{"role": "user", "content": "Use a server tool"}], hub,
    )
    result = next(event["tool_result"] for event in events if "tool_result" in event)
    assert not result["ok"]
    assert "MCP tools are deferred" in result["text"]



def test_discovery_stages_cannot_be_chained_before_results_are_returned(monkeypatch):
    tool_defs = [
        _tool("github__create_issue", "Create a GitHub issue", {"title": {}, "body": {}})
    ]
    tool_defs.extend(
        _tool(f"other{i}__tool{i}", f"Unrelated utility tool {i}", {"value": {}})
        for i in range(15)
    )
    hub = _Hub(tool_defs)
    hub.tool_info = lambda name: {
        "server": "github", "tool": "create_issue", "annotations": {},
        "auto_approve": False, "trust": "trusted",
    }
    rules = _Rules()
    responses = [
        _completion("oc_tool_search", {"query": "create github issue"}, "s1"),
        {
            "text": "",
            "tool_calls": [
                {"id": "d1", "name": "oc_tool_describe",
                 "arguments": json.dumps({"name": "github__create_issue"})},
                {"id": "c1", "name": "oc_tool_call",
                 "arguments": json.dumps({"name": "github__create_issue",
                                          "arguments": {"title": "Too early", "body": "same batch"}})},
            ],
        },
        _completion("oc_tool_call", {
            "name": "github__create_issue",
            "arguments": {"title": "Ready", "body": "after describe result"},
        }, "c2"),
        {"text": "done", "tool_calls": []},
    ]
    events = []
    monkeypatch.setattr(studio, "proxy", lambda *_args, **_kwargs: responses.pop(0))
    monkeypatch.setattr(studio, "sse", lambda _w, event: events.append(event))
    monkeypatch.setattr(studio, "tool_rules", lambda: rules)
    monkeypatch.setattr(studio, "with_permissions", lambda decision, *_args: decision)

    studio.chat_with_tools(
        io.BytesIO(), {"model": "fixture-model"},
        [{"role": "user", "content": "Create an issue"}], hub,
    )
    results = [event["tool_result"] for event in events if "tool_result" in event]
    assert [item["ok"] for item in results] == [True, True, False, True]
    assert "previously returned" in results[2]["text"]
    assert hub.tool_calls == [(
        "github__create_issue",
        {"title": "Ready", "body": "after describe result"},
    )]
