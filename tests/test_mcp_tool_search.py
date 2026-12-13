"""BM25 retrieval tests for deferred MCP tool schemas."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mcp_tool_search


def _tool(name, description, properties=None):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": properties or {}},
    }}


def test_bm25_search_ranks_exact_and_intent_match_before_generic_noise():
    defs = [
        _tool("github__create_issue", "Create a new GitHub issue", {"title": {}, "body": {}, "labels": {}}),
        _tool("github__list_repositories", "List repositories in the GitHub account", {"owner": {}}),
        _tool("files__search", "Search files by path or text", {"query": {}, "path": {}}),
        _tool("slack__send_message", "Send a message to a Slack channel", {"channel": {}, "text": {}}),
        _tool("calendar__create_event", "Create a calendar event", {"title": {}, "start": {}}),
        _tool("browser__search_web", "Search the public web", {"query": {}}),
    ]
    catalog = mcp_tool_search.build_catalog(defs)
    found = mcp_tool_search.search_catalog(catalog, "create github issue with labels")
    assert found and found[0]["name"] == "github__create_issue"
    assert "schema" not in found[0]
    exact = mcp_tool_search.search_catalog(catalog, "github create issue")
    assert exact[0]["name"] == "github__create_issue"


def test_search_includes_server_and_argument_names_but_rejects_generic_one_term_noise():
    defs = [
        _tool("linear__create_ticket", "Create a support ticket", {"project_id": {}, "assignee": {}}),
        _tool("github__create_issue", "Create an issue", {"title": {}, "body": {}}),
        _tool("files__search", "Search files by path or text", {"query": {}, "path": {}}),
    ]
    catalog = mcp_tool_search.build_catalog(defs)
    assert mcp_tool_search.search_catalog(catalog, "linear project_id")[0]["name"] == "linear__create_ticket"
    assert mcp_tool_search.search_catalog(catalog, "nonexistent capability") == []
    # A generic term alone is not evidence of a useful tool when many tools share it.
    generic = mcp_tool_search.search_catalog(catalog, "create")
    assert len(generic) <= 5


def test_describe_requires_an_exact_catalog_name_and_returns_full_schema():
    schema = _tool("github__create_issue", "Create a new issue", {"title": {"type": "string"}, "body": {"type": "string"}})
    catalog = mcp_tool_search.build_catalog([schema])
    described = mcp_tool_search.describe_tool(catalog, "github__create_issue")
    assert described["parameters"] == schema["function"]["parameters"]
    assert mcp_tool_search.describe_tool(catalog, "create issue") is None


def test_bridge_schema_is_compact_and_names_are_reserved():
    assert len(mcp_tool_search.BRIDGE_TOOLS) == 3
    assert mcp_tool_search.BRIDGE_NAMES == {"oc_tool_search", "oc_tool_describe", "oc_tool_call"}
    assert all("parameters" in t["function"] for t in mcp_tool_search.BRIDGE_TOOLS)


def test_deferral_activates_only_at_the_configured_large_catalog_threshold():
    defs = [_tool(f"server__tool{i}", f"capability {i}") for i in range(17)]
    assert not mcp_tool_search.should_defer(defs[:15])
    assert mcp_tool_search.should_defer(defs[:16])
    assert not mcp_tool_search.should_defer(defs[:1], threshold=2)
    assert mcp_tool_search.should_defer(defs[:2], threshold=2)
