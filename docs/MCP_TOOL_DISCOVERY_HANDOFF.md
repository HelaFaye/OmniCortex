# Deferred MCP tool discovery — engineering handoff

**Date:** 2026-12-12  
**PR:** [#47](https://github.com/HelaFaye/OmniCortex/pull/47)  
**Branch:** `feat/mcp-tool-discovery-v2`  
**Parent PR:** [#46](https://github.com/HelaFaye/OmniCortex/pull/46), server trust  
**Current docs-inclusive head:** `45daa670b77e2ba081d9a086c8710053f0316da4`  
**Code-head workflow:** [48924370627](https://github.com/HelaFaye/OmniCortex/actions/runs/48924370627) passed on the earlier implementation head.  
**Docs-inclusive workflow:** [48925099039](https://github.com/HelaFaye/OmniCortex/actions/runs/48925099039) passed on the current head.

## Goal

Reduce prompt schema load for large MCP catalogs while keeping the original MCP execution
path, tool identity and authorization policy intact. The mechanism is based on the Hermes
tool-deferral design, but is implemented as an OmniCortex-native local catalog.

## Implementation

- `scripts/mcp_tool_search.py` builds an in-memory catalog from connected `hub.openai_tools()`.
  - Search fields: server prefix, tool name, description and top-level parameter names.
  - Normalization: ASCII tokenization and lightweight English stemming.
  - Ranking: BM25 with exact-name priority plus rarest-token/coverage admission gates.
  - Search results expose names and short descriptions only; full schemas are not sent until
    `oc_tool_describe` is called for one exact result.
  - Progressive discovery activates at 16 or more tools (`DEFAULT_DEFERRAL_THRESHOLD`).
- `viz/studio.py` exposes a compact bridge: `oc_tool_search`, `oc_tool_describe` and
  `oc_tool_call`.
- Discovery is staged: a tool must first be returned by search, then described, then called.
  A later stage is not accepted until the prior result has returned to the model in a later
  round. This avoids chaining a describe and a write in the same parallel tool-call batch.
- `oc_tool_call` resolves the original MCP function name and the nested original arguments.
  The real server/tool is sent through `tool_rules().decide()`, the operator trust gate,
  `permissions.check_call()` and the existing approval flow. The bridge function itself is
  never used as the authorization identity.
- When deferred discovery is active, direct calls to hidden underlying MCP tools are rejected.
- Local search/describe operations do not call remote MCP servers or require approval.

## Tests and verification

- `tests/test_mcp_tool_search.py`: ranking, exact-name matching, server/argument indexing,
  generic-query rejection, compact bridge schema and threshold behavior.
- `tests/test_mcp_tool_search_dispatch.py`: original tool/arguments reach authorization,
  untrusted calls still ask for approval, hidden direct calls are rejected, and discovery
  stages cannot be chained before the preceding result returns.
- Code-head workflow [48924370627](https://github.com/HelaFaye/OmniCortex/actions/runs/48924370627)
  passed on the earlier implementation head; the documentation-inclusive head
  `45daa670b77e2ba081d9a086c8710053f0316da4` also passed workflow
  [48925099039](https://github.com/HelaFaye/OmniCortex/actions/runs/48925099039):
  - pytest: **1,079 passed, 34 skipped, 7 warnings** in 305.91 seconds;
  - Browser UI, llama.cpp integration, Kivy desktop UI, Godot native UI;
  - native installers for Linux x86-64, macOS ARM64 and Windows x64.
  - pinned mx CPU snapshot skipped by workflow configuration.

The first PR run failed Python collection because a generated exception-string expression
was incorrectly escaped. That single syntax defect was corrected in commit
`be743743bddde39feb6cc16e4239882d70a0ea4f`; the exact-head workflow above passed.

## Known limits

- The threshold is a fixed tool count (16), not derived from context size or measured schema
  token budget.
- Tokenization/stemming is a small English-oriented implementation; non-ASCII and multilingual
  discovery quality is not established.
- Only top-level parameter names are indexed; nested object properties are not recursively
  indexed.
- The bridge's BM25 ranking and query gates are unit-tested, but measured tool-selection
  accuracy, token reduction and latency improvement for OmniCortex models have not yet been
  established.
- Tool arguments are resolved and routed through the normal approval/permission path; the
  bridge is not a substitute for MCP server-side validation.
- Search/describe/call allow one discovery sequence per current chat request; a later user
  turn may need to search and describe again.

## Dependency and merge state

PR #47 is stacked on `feat/mcp-server-trust`. It was forked from trust-branch head
`3771f17d2855bceba0a53322208ccdfb1373232c`; the trust branch advanced to
`68e770d557e86f9b203d33057ed859d560a071b9` and now has a documentation refresh on top.
PR #46 was retargeted to `main`, but after PR #45 merged, GitHub reports #46 as dirty/non-mergeable.
PR #47 remains based on the old trust head and is also dirty/divergent. Do not merge #47 as-is.

## Ordered next steps

1. Merge base MCP recovery PR [#44](https://github.com/HelaFaye/OmniCortex/pull/44) first.
2. Retarget/merge trust PR [#46](https://github.com/HelaFaye/OmniCortex/pull/46) after it is
   green on its final exact head.
3. Rebase PR #47 onto the merged trust/main head. Resolve the `viz/studio.py` overlap by
   retaining both trust-gated authorization and progressive discovery. Do not drop the exact
   original tool identity or the live trust checks.
4. Re-run full exact-head CI after the rebase.
5. Measure eager versus deferred schemas with tool-use benchmark PR [#40](https://github.com/HelaFaye/OmniCortex/pull/40):
   tool selection/arguments, task success, false discovery, schema tokens, total tokens,
   latency and repeated-run stability. Do not claim model benefit until this comparison runs.
