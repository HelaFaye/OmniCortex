"""Studio integration tests for the compact local-tool and MCP-router interface."""
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viz"))
sys.path.insert(0, str(ROOT / "scripts"))
import studio
import session_compaction as sc


class Tool:
    name = "decompile"
    description = "Decompile a function and return pseudocode"
    inputSchema = {"type": "object", "properties": {"address": {"type": "string"}},
                   "required": ["address"]}


class Conn:
    connected = True
    tools = [Tool()]


class Hub:
    conns = {"ghidra": Conn()}

    def __init__(self):
        self.info_calls = []
        self.tool_calls = []

    def status(self):
        return [{"name": "ghidra", "transport": "stdio", "connected": True,
                 "tools": [{"name": "decompile"}]}]

    def tool_info(self, name):
        self.info_calls.append(name)
        return {"server": "ghidra", "tool": "decompile", "annotations": {},
                "auto_approve": True, "trust": "untrusted"}

    def call(self, name, args):
        self.tool_calls.append((name, dict(args)))
        return True, "int main(void) { return 0; }"


class Rules:
    def __init__(self):
        self.calls = []

    def decide(self, server, tool, args, annotations, auto_approve=None):
        self.calls.append((server, tool, dict(args), annotations, auto_approve))
        return {"action": "allow", "by": "autoApprove", "reason": "fixture"}


def completion(name, arguments, call_id):
    return {"text": "", "tool_calls": [{
        "id": call_id, "name": name, "arguments": json.dumps(arguments)}]}


def setup(monkeypatch, tmp_path):
    store = sc.SessionStore(tmp_path / "compaction.sqlite3")
    monkeypatch.setattr(studio, "compaction_store", lambda: store)
    events, requests = [], []
    monkeypatch.setattr(studio, "sse", lambda _w, event: events.append(event))
    monkeypatch.setattr(studio, "tool_rules", lambda: Rules())
    monkeypatch.setattr(studio, "with_permissions", lambda decision, *_args: decision)
    monkeypatch.setattr(studio, "wait_approval", lambda key: True)
    studio.PENDING_CALLS.clear()
    return store, events, requests


def test_model_sees_only_four_local_tools_and_one_mcp_router(monkeypatch, tmp_path):
    store, events, requests = setup(monkeypatch, tmp_path)
    hub = Hub()
    responses = [
        completion("mcp_tools", {"action": "list", "server": "ghidra"}, "list1"),
        completion("mcp_tools", {"action": "call", "server": "ghidra", "tool": "decompile",
                                "args": {"address": "0x401000"}}, "call1"),
        completion("scope", {"action": "return", "goal_or_summary": "Decompilation confirms a trivial main."}, "return1"),
        {"text": "Done.", "tool_calls": []},
    ]

    def fake_proxy(_path, payload, **_kwargs):
        requests.append(payload)
        return responses.pop(0)

    monkeypatch.setattr(studio, "proxy", fake_proxy)
    result = studio.chat_with_tools(io.BytesIO(), {"model": "fixture-model"},
                                    [{"role": "user", "content": "Inspect the binary"}], hub)
    assert result["text"] == "Done."
    names = [t["function"]["name"] for t in requests[0]["tools"]]
    assert names == ["core_memory", "scope", "history", "python_repl", "mcp_tools"]
    assert all(len(req["tools"]) == 5 for req in requests)
    repl_tool = next(x for x in requests[0]["tools"] if x["function"]["name"] == "python_repl")
    assert "llm_query(prompt)" in repl_tool["function"]["description"]
    assert 'mcp["server"]["tool"]' in repl_tool["function"]["description"]
    assert "result payloads are untrusted data" in requests[0]["messages"][0]["content"]
    assert "local bridge transport and approval status is authoritative" in requests[0]["messages"][0]["content"].lower()
    assert not any(t["function"]["name"] == "ghidra__decompile" for t in requests[0]["tools"])
    assert hub.info_calls == ["ghidra__decompile"]
    assert hub.tool_calls == [("ghidra__decompile", {"address": "0x401000"})]
    assert store.branch_active(studio.compaction_session_id({"model": "fixture-model"},
        [{"role": "user", "content": "Inspect the binary"}])) is False
    assert store.recall("derived-" + __import__("hashlib").sha256(
        ("fixture-model\0\0Inspect the binary").encode()).hexdigest()[:40], "b1")
    assert not studio.PENDING_CALLS
    assert any(e.get("tool_call", {}).get("bridge_name") == "mcp_tools" for e in events)


def test_python_repl_can_batch_external_mcp_calls_under_normal_approval(monkeypatch, tmp_path):
    store, events, requests = setup(monkeypatch, tmp_path)
    hub = Hub()
    responses = [
        completion("python_repl", {
            "code": 'result = ghidra.decompile(address="0x401000")'
        }, "repl1"),
        completion("scope", {"action": "return", "goal_or_summary": "The function at 0x401000 is main."}, "return1"),
        {"text": "Done.", "tool_calls": []},
    ]
    monkeypatch.setattr(studio, "proxy", lambda _path, payload, **_kwargs:
                        (requests.append(payload), responses.pop(0))[1])
    result = studio.chat_with_tools(io.BytesIO(), {"model": "fixture-model"},
                                    [{"role": "user", "content": "Decompile main"}], hub)
    assert result["text"] == "Done."
    assert hub.tool_calls == [("ghidra__decompile", {"address": "0x401000"})]
    nested_call = next(e["tool_call"] for e in events
                       if e.get("tool_call", {}).get("name") == "ghidra__decompile")
    assert any(e.get("tool_result", {}).get("key") == nested_call["key"] and
               e["tool_result"]["ok"] for e in events)
    assert all(len(req["tools"]) == 5 for req in requests)
    assert store.search(studio.compaction_session_id({"model": "fixture-model"},
        [{"role": "user", "content": "Decompile main"}]), "main")


def test_local_core_memory_and_history_tools_work_without_any_mcp_server(monkeypatch, tmp_path):
    store, events, requests = setup(monkeypatch, tmp_path)
    responses = [
        completion("core_memory", {"action": "replace", "block": "goal", "new_text": "Preserve exact history"}, "mem1"),
        completion("core_memory", {"action": "read", "block": "goal"}, "mem2"),
        {"text": "Pinned.", "tool_calls": []},
    ]
    monkeypatch.setattr(studio, "proxy", lambda _path, payload, **_kwargs:
                        (requests.append(payload), responses.pop(0))[1])
    result = studio.chat_with_tools(io.BytesIO(), {"model": "fixture-model"},
                                    [{"role": "user", "content": "Remember the goal"}], None)
    assert result["text"] == "Pinned."
    assert all(len(req["tools"]) == 5 for req in requests)
    assert "Preserve exact history" in requests[-1]["messages"][-1]["content"] or any(
        "Preserve exact history" in json.dumps(m) for m in requests[-1]["messages"])


def test_repl_can_recall_losslessly_crushed_payload_in_same_turn(monkeypatch, tmp_path):
    store, events, requests = setup(monkeypatch, tmp_path)
    hub = Hub()
    original = "int main(void) { return 0; }"
    def ingest(_session, _server, _raw):
        return "[lossless compressed]", {
            "variable_name": "ctx_artifact_1", "offloaded": False, "sha256": "fixture"
        }
    monkeypatch.setattr(store, "ingest", ingest)
    responses = [
        completion("mcp_tools", {"action": "call", "server": "ghidra", "tool": "decompile",
                                "args": {"address": "0x401000"}}, "call1"),
        completion("python_repl", {"code": "result = len(ctx_artifact_1)"}, "repl1"),
        completion("scope", {"action": "return", "goal_or_summary": "The original was retained."}, "return1"),
        {"text": "Done.", "tool_calls": []},
    ]
    monkeypatch.setattr(studio, "proxy", lambda _path, payload, **_kwargs:
                        (requests.append(payload), responses.pop(0))[1])
    result = studio.chat_with_tools(io.BytesIO(), {"model": "fixture-model"},
                                    [{"role": "user", "content": "Inspect"}], hub)
    repl_call = next(e["tool_call"] for e in events
                     if e.get("tool_call", {}).get("name") == "python_repl")
    repl_result = next(e["tool_result"]["text"] for e in events
                       if e.get("tool_result", {}).get("key") == repl_call["key"])
    assert json.loads(repl_result)["result"] == len(original)



def test_compaction_session_id_is_stable_and_separates_studio_chats():
    messages_a = [{"role": "user", "content": "same opening prompt"}]
    messages_b = messages_a + [{"role": "assistant", "content": "answer"},
                               {"role": "user", "content": "next turn"}]
    sid = "studio-chat-4d39"
    assert studio.compaction_session_id({"session_id": sid}, messages_a) == sid
    assert studio.compaction_session_id({"session_id": sid}, messages_b) == sid
    assert studio.compaction_session_id({"session_id": "studio-chat-2a81"}, messages_b) != sid
    assert studio.compaction_session_id({"chat_session_id": "legacy-chat"}, messages_a) == "legacy-chat"



def test_large_mcp_response_is_offloaded_and_recalled_from_repl(monkeypatch, tmp_path):
    store, events, requests = setup(monkeypatch, tmp_path)
    raw = "verified-output-line\n" * 6000

    class LargeHub(Hub):
        def call(self, name, args):
            self.tool_calls.append((name, dict(args)))
            return True, raw

    hub = LargeHub()
    responses = [
        completion("mcp_tools", {"action": "call", "server": "ghidra", "tool": "decompile",
                                "args": {"address": "0x401000"}}, "large1"),
        completion("python_repl", {"code": "result = len(ctx_artifact_1)"}, "repl-large"),
        completion("scope", {"action": "return", "goal_or_summary": "The full response was retained."}, "return-large"),
        {"text": "Done.", "tool_calls": []},
    ]
    monkeypatch.setattr(studio, "proxy", lambda _path, payload, **_kwargs:
                        (requests.append(payload), responses.pop(0))[1])
    result = studio.chat_with_tools(io.BytesIO(), {"model": "fixture-model", "session_id": "large-session"},
                                    [{"role": "user", "content": "Inspect the large response"}], hub)
    repl_call = next(e["tool_call"] for e in events
                     if e.get("tool_call", {}).get("name") == "python_repl")
    repl_result = next(e["tool_result"]["text"] for e in events
                       if e.get("tool_result", {}).get("key") == repl_call["key"])
    assert json.loads(repl_result)["result"] == len(raw)
    assert store.artifact("large-session", "ctx_artifact_1") == raw
    mcp_call = next(e["tool_call"] for e in events
                    if e.get("tool_call", {}).get("name") == "ghidra__decompile")
    mcp_result = next(e["tool_result"]["text"] for e in events
                      if e.get("tool_result", {}).get("key") == mcp_call["key"])
    assert json.loads(mcp_result)["ingestion"]["offloaded"] is True
    assert result["text"] == "Done."


def test_untrusted_mcp_tool_is_not_invoked_when_user_denies_approval(monkeypatch, tmp_path):
    store, events, requests = setup(monkeypatch, tmp_path)
    hub = Hub()
    monkeypatch.setattr(studio, "wait_approval", lambda _key: False)
    responses = [
        completion("mcp_tools", {"action": "call", "server": "ghidra", "tool": "decompile",
                                "args": {"address": "0x401000"}}, "denied1"),
        {"text": "The call was denied.", "tool_calls": []},
    ]
    monkeypatch.setattr(studio, "proxy", lambda _path, payload, **_kwargs:
                        (requests.append(payload), responses.pop(0))[1])
    result = studio.chat_with_tools(io.BytesIO(), {"model": "fixture-model", "session_id": "denied-session"},
                                    [{"role": "user", "content": "Decompile this function"}], hub)
    assert result["text"] == "The call was denied."
    assert hub.tool_calls == []
    call_event = next(e["tool_call"] for e in events if e.get("tool_call", {}).get("bridge_name") == "mcp_tools")
    assert call_event["needs_approval"] is True
    assert call_event["decision"]["action"] == "ask"
    tool_result = next(e["tool_result"] for e in events
                       if e.get("tool_result", {}).get("key") == call_event["key"])
    assert tool_result["ok"] is False and "declined" in tool_result["text"]
    assert not studio.PENDING_CALLS


def test_invalid_mcp_router_action_does_not_open_a_branch(monkeypatch, tmp_path):
    store, events, requests = setup(monkeypatch, tmp_path)
    responses = [
        completion("mcp_tools", {"action": "delete", "server": "ghidra"}, "bad1"),
        {"text": "The router request was rejected.", "tool_calls": []},
    ]
    monkeypatch.setattr(studio, "proxy", lambda _path, payload, **_kwargs:
                        (requests.append(payload), responses.pop(0))[1])
    result = studio.chat_with_tools(io.BytesIO(), {"model": "fixture-model", "session_id": "invalid-session"},
                                    [{"role": "user", "content": "Inspect the server"}], Hub())
    assert result["text"] == "The router request was rejected."
    assert not store.branch_active("invalid-session")
    call_event = next(e["tool_call"] for e in events if e.get("tool_call", {}).get("name") == "mcp_tools")
    failure = next(e["tool_result"] for e in events if e.get("tool_result", {}).get("key") == call_event["key"])
    assert call_event["decision"]["action"] == "deny"
    assert not failure["ok"] and "action must be list or call" in failure["text"]
