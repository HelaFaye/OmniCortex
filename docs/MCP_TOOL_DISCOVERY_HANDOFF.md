# Deferred MCP tool discovery — engineering handoff

**Date:** 2026-12-12  
**Replacement PR:** [#49](https://github.com/HelaFaye/OmniCortex/pull/49)  
**Current implementation commit at handoff revision:** `43efabc28a66258e4017102148666db876aa93db`  
**Branch:** `feat/mcp-tool-discovery-rebased`  
**Baseline:** `main` at merge commit `57613672862e54e4633d3c8f71d419bb4c6018cf`  
**Superseded source PR:** [#47](https://github.com/HelaFaye/OmniCortex/pull/47), branch `feat/mcp-tool-discovery-v2`  
**Trust dependency:** [#48](https://github.com/HelaFaye/OmniCortex/pull/48), merged.

## Goal

Reduce prompt schema load for large MCP catalogs while retaining OmniCortex's existing MCP execution, operator trust, tool-rule, action-permission and approval boundaries. This is an OmniCortex-native progressive catalog informed by the Hermes tool-deferral design; no Hermes source was copied.

## Implementation

- `scripts/mcp_tool_search.py` builds an in-memory catalog from connected `hub.openai_tools()`.
  - Indexed fields: server prefix, tool name, description and top-level parameter names.
  - Normalization: ASCII tokenization and lightweight English stemming.
  - Ranking: BM25 with exact-name priority and rarest-token/coverage admission gates.
  - Search results contain names and short descriptions only; a full schema is returned for one exact search result by `oc_tool_describe`.
  - Progressive discovery activates at 16 or more tools (`DEFAULT_DEFERRAL_THRESHOLD`).
- Studio exposes a compact bridge: `oc_tool_search`, `oc_tool_describe` and `oc_tool_call`.
- Stages are separated by model-visible tool results: a tool must be returned by search before describe, and its describe result must return before call. A later stage in the same parallel call batch is rejected.
- `oc_tool_call` resolves the exact original MCP function and nested arguments. Authorization is evaluated against the original server/tool and arguments, never the bridge function.
- While deferral is active, direct calls to hidden underlying MCP tools are rejected.
- Search/describe are local read-only catalog operations; real calls use the existing operator tool rules, trust gate, action permissions and user approval path.

## Security invariants carried from merged trust PR #48

- Server annotations and `autoApprove` are used only for operator-trusted servers.
- Unknown servers do not gain automatic approval from server declarations; an explicit matching operator tool rule may allow.
- Untrusted servers require one-time approval; standing allow rules and server declarations do not bypass that requirement.
- Explicit deny rules and action-level permission checks remain authoritative.
- Plugin-provided trust is not authoritative; trust comes only from operator-controlled configuration.

## Regression coverage

- `tests/test_mcp_tool_search.py`: BM25 ranking, exact-name matching, server/argument indexing, generic-query behavior, compact bridge schema and threshold behavior.
- `tests/test_mcp_tool_search_dispatch.py`: original MCP identity/arguments reach authorization, untrusted execution still requires approval, hidden direct calls are rejected, and staged discovery cannot be chained before results return.
- PR #47's earlier code/docs heads passed workflows [48924370627](https://github.com/HelaFaye/OmniCortex/actions/runs/48924370627) and [48925099039](https://github.com/HelaFaye/OmniCortex/actions/runs/48925099039). Those runs predate this reconstruction on current `main`; replacement exact-head CI is required before merge.

## Known limits

- The threshold is a fixed tool count (16), not derived from context size or actual schema-token budget.
- Tokenization/stemming is English-oriented; non-ASCII and multilingual discovery quality is not established.
- Only top-level parameter names are indexed; nested properties are not recursively indexed.
- Search ranking and query gates have deterministic tests, but measured tool-selection accuracy, task success, token reduction and latency improvement have not been established.
- The bridge routes arguments through existing permissions and approval; it is not a substitute for MCP server-side validation.
- Discovery state is per chat request; later user turns may need to search and describe again.

## Benchmark boundary

The existing `scripts/toolcall_bench.py` is intentionally an in-memory synthetic harness, not the production MCP bridge. Preserve it. A separate paired evaluation should call Studio's real `chat_with_tools` and `mcp_tool_search` through a local fixture MCP server with in-memory effects, using identical catalog/tools/policy/model settings in eager and deferred arms. Retain per-request token usage/latency, end-to-end time, task and tool/argument accuracy, false discovery and repeated-run spread. See `docs/HERMES_AGENT_REVIEW_HANDOFF.md` for the full evaluation design.

## Dependency and merge state

PR #48 merged the operator-controlled trust implementation into `main` at `57613672862e54e4633d3c8f71d419bb4c6018cf`. The original deferred-discovery PR #47 still targets the old `feat/mcp-server-trust` branch and is intentionally not the merge candidate. PR #49 is the replacement rebuilt from current `main` at `43efabc28a66258e4017102148666db876aa93db`.

The reconstruction applies the discovery import and `chat_with_tools` implementation to current `viz/studio.py`; it preserves the current main branch's `chat_search` import and searchable-chat implementation rather than replacing the entire older file from PR #47.

## Ordered next steps

1. Run and inspect full exact-head CI on PR #49 after the final documentation update.
2. Review the integrated Studio diff and focused MCP discovery/trust tests, then merge only the replacement PR when its exact-head checks pass.
3. Rebase/review benchmark PR #40 onto the new main and make it exercise the production bridge in matched eager-versus-deferred model trials.
4. Report measured task/tool accuracy, false discovery, schema and total tokens, per-request/end-to-end latency and repeated-run spread. Do not claim benefit before those measurements exist.
