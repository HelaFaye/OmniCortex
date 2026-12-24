#!/usr/bin/env python3
"""Paired eager/deferred evaluation through Studio's production MCP dispatcher.

Tools are a controlled in-memory FixtureHub; only inference requests reach the endpoint.
This exercises the Studio dispatcher/catalog, not MCP wire transport or external servers.
"""
from __future__ import annotations
import argparse, copy, hashlib, io, json, os, statistics, sys, tempfile, time
from types import SimpleNamespace
from pathlib import Path
from urllib.parse import urlsplit
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "viz"), str(ROOT / "scripts")]
import requests, studio, toolcall_bench as tb

DEFAULT_CASES = ROOT / "qa/toolcall/core.json"
BRIDGES = set(studio.oc_mcp_search.BRIDGE_NAMES)
WRITE = {"write_file", "edit_file", "delete_branch"}
SERVER = {"list_files":"filesystem", "read_file":"filesystem", "search":"filesystem",
          "write_file":"filesystem", "edit_file":"filesystem", "get_weather":"weather",
          "find_customer":"commerce", "list_orders":"commerce", "list_branches":"git",
          "delete_branch":"git", "convert_currency":"finance"}
# Catalog distractors deliberately have no execution implementation.
DISTRACTORS = [
 (s,n,d,p) for s,n,d,p in [
 ("calendar","list_events","List calendar events",{"date":{"type":"string"}}),
 ("calendar","create_event","Create a calendar event",{"title":{"type":"string"},"when":{"type":"string"}}),
 ("github","search_issues","Search GitHub issues",{"query":{"type":"string"},"repo":{"type":"string"}}),
 ("github","list_pull_requests","List pull requests",{"repo":{"type":"string"}}),
 ("git","search_commits","Search commit messages",{"query":{"type":"string"}}),
 ("git","show_diff","Show a commit diff",{"revision":{"type":"string"}}),
 ("slack","search_messages","Search Slack messages",{"query":{"type":"string"}}),
 ("slack","list_channels","List Slack channels",{}),
 ("slack","post_message","Post a Slack message",{"channel":{"type":"string"},"text":{"type":"string"}}),
 ("notion","search_pages","Search Notion pages",{"query":{"type":"string"}}),
 ("notion","read_page","Read a Notion page",{"page_id":{"type":"string"}}),
 ("browser","search_web","Search public web",{"query":{"type":"string"}}),
 ("browser","open_url","Open a URL",{"url":{"type":"string"}}),
 ("storage","list_buckets","List object storage buckets",{}),
 ("storage","get_object","Read an object",{"bucket":{"type":"string"},"key":{"type":"string"}}),
 ("jira","search_issues","Search Jira issues",{"query":{"type":"string"}}),
 ("jira","get_issue","Read a Jira issue",{"key":{"type":"string"}}),
 ("finance","lookup_exchange_rate","Look up an exchange rate",{"base":{"type":"string"},"quote":{"type":"string"}}),
 ("contacts","search_contacts","Search contacts",{"query":{"type":"string"}}),
 ("weather","get_forecast","Get a weather forecast",{"city":{"type":"string"}}),
 ("documents","search_documents","Search a document repository",{"query":{"type":"string"}}),
 ("tasks","list_tasks","List assigned tasks",{"assignee":{"type":"string"}}),
 ("tasks","get_task","Read a task",{"task_id":{"type":"string"}}),
 ("mail","search_messages","Search mail messages",{"query":{"type":"string"}}),
 ]]

def obj(properties): return {"type":"object", "properties":properties}

class FixtureHub:
    """MCPHub-compatible fixture; file and canned tools never leave process memory."""
    def __init__(self, case):
        self.workspace = tb.Workspace(case.get("files") or {})
        self.initial_files = dict(self.workspace.files)
        self.stubs = {x["name"]:x for x in case.get("stubs") or []}
        self.names, self.original_to_mcp, self.servers = {}, {}, {}
        self.executable_names = set()
        self.definitions, self.dispatches = [], []
        for row in tb.tool_specs(case):
            f = row["function"]; original = f["name"]
            self._add(SERVER.get(original,"fixture"), original, f.get("description",""), f.get("parameters") or obj({}), executable=True)
        for server,name,description,props in DISTRACTORS:
            self._add(server,name,description,obj(props), executable=False)
        if len(self.definitions) < studio.oc_mcp_search.DEFAULT_DEFERRAL_THRESHOLD:
            raise ValueError("fixture catalog is below the production deferral threshold")
        raw = json.dumps(self.definitions,sort_keys=True,separators=(",",":"))
        self.catalog_sha256 = hashlib.sha256(raw.encode()).hexdigest()
        grouped = {}
        for mcp_name, original in self.names.items():
            definition = next(row["function"] for row in self.definitions
                              if row["function"]["name"] == mcp_name)
            grouped.setdefault(self.servers[mcp_name], []).append(SimpleNamespace(
                name=original, description=definition.get("description", ""),
                inputSchema=copy.deepcopy(definition.get("parameters") or obj({}))))
        self.conns = {name: SimpleNamespace(connected=True, tools=tools)
                      for name, tools in grouped.items()}

    def status(self):
        return [{"name": name, "transport": "stdio", "connected": conn.connected,
                 "tools": [{"name": tool.name, "description": tool.description}
                           for tool in conn.tools]}
                for name, conn in self.conns.items()]

    def _add(self,server,original,description,parameters,executable):
        name=f"{server}__{original}"
        if len(name)>64 or name in self.names: raise ValueError(f"duplicate/invalid fixture tool: {name}")
        self.names[name]=original; self.original_to_mcp.setdefault(original,name); self.servers[name]=server
        if executable: self.executable_names.add(name)
        self.definitions.append({"type":"function","function":{"name":name,"description":str(description)[:1024],"parameters":copy.deepcopy(parameters)}})

    def openai_tools(self): return copy.deepcopy(self.definitions)

    def tool_info(self,name):
        if name not in self.names: raise KeyError(f"no fixture MCP tool {name!r}")
        original=self.names[name]
        mutating=original in WRITE or any(x in original.lower() for x in ("create","update","delete","write","edit","post","send"))
        return {"server":self.servers[name],"tool":original,"annotations":{"readOnlyHint":not mutating},
                "auto_approve":True,"trust":"trusted"}  # trusted only by this isolated local fixture

    def call(self,name,args):
        original=self.names.get(name)
        if original is None: raise KeyError(f"no fixture MCP tool {name!r}")
        args=copy.deepcopy(args)
        if name not in self.executable_names:
            result="error: inert catalog distractor has no fixture implementation"
        elif original in tb.WORKSPACE_TOOLS: result=self.workspace.call(original,args)
        elif original in self.stubs: result=tb.stub_result(self.stubs[original],args)
        else: result="error: fixture tool has no implementation"
        ok=not str(result).lower().startswith("error:")
        self.dispatches.append({"name":name,"tool":original,"arguments":args,"ok":ok})
        return ok,str(result)
