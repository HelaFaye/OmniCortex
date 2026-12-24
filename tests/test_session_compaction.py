import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import session_compaction as sc


def test_core_memory_budget_and_exact_replace(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    store.memory_edit("s", "replace", "goal", new_text="Fix the parser")
    store.memory_edit("s", "append", "goal", new_text="Keep compatibility")
    result = store.memory_edit("s", "replace_text", "goal", "parser", "tokenizer")
    assert result["content"] == "Fix the tokenizer\nKeep compatibility"
    assert store.render_memory("s").startswith("PINNED CORE MEMORY")
    try:
        store.memory_edit("s", "replace_text", "goal", "missing", "x")
        assert False, "missing exact match should fail"
    except sc.SessionError:
        pass



def test_concurrent_core_memory_appends_are_serialized(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = sc.SessionStore(tmp_path / "state.sqlite")
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda i: store.memory_edit("s", "append", "goal", new_text=f"item-{i}"),
                      range(24)))
    lines = store.memory("s")["goal"].splitlines()
    assert len(lines) == 24
    assert set(lines) == {f"item-{i}" for i in range(24)}



def test_history_blocks_are_exact_and_fts_searchable(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    messages = [{"role": "user", "content": "Where is symbol FUN_401000?"},
                {"role": "assistant", "content": "It is in parser.c at line 42."}]
    block = store.archive("s", messages, 0, 1)
    assert block == "b1"
    assert store.recall("s", block) == messages
    hits = store.search("s", "FUN_401000")
    assert hits and hits[0]["block_id"] == block


def test_artifact_ingestion_preserves_raw_and_returns_preview(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    raw = json.dumps({"items": [{"id": i, "value": "payload " * 100} for i in range(800)],
                      "nextCursor": "secret-cursor", "unused": None})
    filtered, meta = store.ingest("s", "biomcp", raw, threshold=10)
    stub = json.loads(filtered)
    assert meta["offloaded"] and stub["artifact"] == "ctx_artifact_1"
    assert "nextCursor" in filtered
    assert "unused" not in filtered
    assert store.artifact("s", "ctx_artifact_1") == raw
    assert sc.crush_payload("unity", '{"localToWorldMatrix":[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],"x":1}') == '{"x":1}'


def test_branch_return_archives_trace_and_promotes_only_explicit_updates(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    base = [{"role": "user", "content": "Inspect this binary"}]
    store.branch("s", base, "Find entry point")
    trace = [{"role": "assistant", "content": "candidate 0x401000"}]
    result = store.return_branch("s", "Entry point likely 0x401000", {"env_state": "verified: entry 0x401000"}, trace)
    assert result["restore_messages"] == base
    assert result["archived_trace"] == "b1"
    assert store.recall("s", "b1") == trace
    assert store.memory("s")["env_state"] == "verified: entry 0x401000"


def test_compaction_cuts_only_complete_old_turns_and_keeps_memory(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    store.memory_edit("s", "replace", "goal", new_text="Preserve exact source")
    messages = [{"role": "system", "content": "You are precise"}]
    for i in range(8):
        messages.extend([{"role": "user", "content": f"turn {i} " + "data " * 180},
                         {"role": "assistant", "content": f"answer {i} " + "facts " * 180}])
    compacted, info = store.compact("s", messages, 1800, reserve=100)
    assert info and info["status"] == "cut"
    assert any("PINNED CORE MEMORY" in m.get("content", "") for m in compacted)
    assert store.recall("s", info["block_id"])


def test_repl_isolated_and_artifact_binding(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    store.save_artifact("s", "alpha\nbeta\ngamma")
    executor = sc.LocalToolExecutor(store, "s")
    result = executor.execute("python_repl", {"code": "result = ctx_artifact_1.splitlines()"})
    assert result["result"] == ["alpha", "beta", "gamma"]
    try:
        sc.run_repl("import os", {})
        assert False, "imports must be blocked"
    except (sc.SessionError, SyntaxError, ValueError):
        pass


def test_exactly_five_model_facing_tools():
    names = [t["function"]["name"] for t in sc.model_tools()]
    assert names == ["core_memory", "scope", "history", "python_repl", "mcp_tools"]


def test_repl_can_call_server_proxy_and_llm_query_without_schema_injection():
    calls = []
    def mcp_call(server, tool, args):
        calls.append((server, tool, args))
        return {"content": "decompiled function body", "artifact": None}
    result = sc.run_repl(
        'result = ghidra.decompile(address="0x401000")',
        {}, mcp_call=mcp_call, mcp_servers=["ghidra"])
    assert result["result"] == "decompiled function body"
    assert calls == [("ghidra", "decompile", {"address": "0x401000"})]
    llm = sc.run_repl('result = llm_query("summarize this")', {},
                      llm_query=lambda prompt: "summary: " + prompt)
    assert llm["result"] == "summary: summarize this"


def test_compaction_reuses_verified_cuts_instead_of_archiving_twice(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    messages = [{"role": "system", "content": "system"}]
    for i in range(8):
        messages.extend([{"role": "user", "content": f"turn {i} " + "data " * 180},
                         {"role": "assistant", "content": f"answer {i} " + "facts " * 180}])
    first, info = store.compact("s", messages, 1800, reserve=100)
    assert info["status"] == "cut"
    second, info2 = store.compact("s", messages, 1800, reserve=100)
    assert [m["content"] for m in second if "Archived block" in m.get("content", "")] == [
        m["content"] for m in first if "Archived block" in m.get("content", "")]
    assert info2["status"] in {"hysteresis-hold", "below-trigger"}


def test_repl_keeps_large_artifacts_out_of_result_pipe(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    payload = "0123456789abcdef" * 32768
    store.save_artifact("s", payload)
    executor = sc.LocalToolExecutor(store, "s")
    result = executor.execute("python_repl", {"code": "result = len(ctx_artifact_1)"})
    assert result["result"] == len(payload)


def test_invalid_scope_promotion_does_not_archive_trace_or_close_branch(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    base = [{"role": "user", "content": "parent"}]
    store.branch("s", base, "inspect")
    try:
        store.return_branch("s", "summary", {"not_a_block": "bad"}, [{"role": "assistant", "content": "trace"}])
        assert False, "invalid memory update must fail"
    except sc.SessionError:
        pass
    assert store.branch_active("s")
    assert store.search("s", "trace") == []


def test_bio_mcp_cleanup_preserves_live_pagination_cursor():
    cleaned = json.loads(sc.crush_payload(
        "biomcp", '{"items":[1,null,2],"nextCursor":"page-2","optional":null}'
    ))
    assert cleaned == {"items": [1, None, 2], "nextCursor": "page-2"}
    generic = json.loads(sc.crush_payload(
        "other", '{"items":[1,null,2],"nextCursor":"page-2","optional":null}'
    ))
    assert generic == {"items": [1, None, 2], "nextCursor": "page-2", "optional": None}


def test_compaction_token_accounting_includes_tool_arguments_and_images():
    plain = {"role": "assistant", "content": None}
    call = {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "function": {"name": "mcp_tools", "arguments": '{"args":"' + ("x" * 8000) + '"}'}}
    ]}
    image = {"role": "user", "content": [{"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}]}
    assert sc.message_tokens(call) > sc.message_tokens(plain) + 1000
    assert sc.message_tokens(image) >= 4096


def test_branch_trace_excludes_saved_parent_and_checks_parent_identity(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    base = [{"role": "user", "content": "parent context"}]
    trace = [{"role": "assistant", "content": "branch result"}]
    store.branch("s", base, "inspect")
    assert store.branch_trace("s", base + trace) == trace
    try:
        store.branch_trace("s", [{"role": "user", "content": "edited parent"}] + trace)
        assert False, "edited parent transcript must not be accepted"
    except sc.SessionError:
        pass


def test_repl_supports_bracketed_mcp_server_names():
    calls = []
    def mcp_call(server, tool, args):
        calls.append((server, tool, args))
        return {"content": "three matching papers", "artifact": None}
    result = sc.run_repl(
        'result = mcp["bio-mcp"]["search"](query="moon geology")',
        {}, mcp_call=mcp_call, mcp_servers=["bio-mcp"])
    assert result["result"] == "three matching papers"
    assert calls == [("bio-mcp", "search", {"query": "moon geology"})]


def test_token_estimate_is_not_low_for_cjk_text():
    assert sc.estimate_tokens("漢" * 1200) >= 1200


def test_large_history_recall_is_offloaded_but_remains_exact(tmp_path):
    store = sc.SessionStore(tmp_path / "state.sqlite")
    messages = [{"role": "user", "content": "archived detail " * 5000}]
    block_id = store.archive("s", messages, 0, 0)
    raw = store.recall("s", block_id)
    executor = sc.LocalToolExecutor(store, "s")
    result = executor.execute("history", {"action": "recall", "query_or_block_id": block_id})
    variable = result["ingestion"]["variable_name"]
    assert result["ingestion"]["offloaded"] is True
    assert executor._variables[variable] == raw
    assert store.recall("s", block_id) == raw
