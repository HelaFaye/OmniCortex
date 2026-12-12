# Hermes Agent review — consolidated engineering handoff

**Date:** 2026-12-12  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Current `main`:** `57613672862e54e4633d3c8f71d419bb4c6018cf`  
**Replacement discovery branch:** `feat/mcp-tool-discovery-rebased` at `43efabc28a66258e4017102148666db876aa93db` (PR [#49](https://github.com/HelaFaye/OmniCortex/pull/49))  
**Worktree:** no local OmniCortex checkout is mounted in this authoring environment; repository refs and GitHub Actions are the evidence source for the changes made here.

## Executive result

Hermes Agent is not being adopted as OmniCortex's runtime. Useful mechanisms were implemented selectively in native OmniCortex code: MCP session recovery/no-blind-retry, searchable conversation history, operator-controlled MCP server trust, and progressive BM25 tool discovery. No Hermes source code was copied.

The root `AGENTS.md` was read on current `main`. It defines the durable MCP security boundary: remote annotations and `autoApprove` are not trusted unless the operator explicitly trusts the server; plugin-supplied trust cannot grant authority; untrusted servers require one-time approval; explicit denies and action-level permissions remain authoritative.

## Merged work

| PR | Result | Evidence |
|---|---|---|
| [#44](https://github.com/HelaFaye/OmniCortex/pull/44) — MCP recovery | Merged at `5635f2fd69bb5d8620bbf44a751c3b94fed1ee3f`. Bounded reconnect, generation-safe queued calls, dispatch-aware timeout and outcome-unknown/no-blind-retry behavior. | Exact-head workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481) passed; optional pinned mx CPU snapshot skipped. |
| [#45](https://github.com/HelaFaye/OmniCortex/pull/45) — conversation search | Merged at `8f7a8bf4c56e5331293724db420490638d5df2da`. Rebuildable FTS5 index over authoritative saved JSON chats, privacy-conscious token storage and Studio search. | Exact-head workflow [48919270539](https://github.com/HelaFaye/OmniCortex/actions/runs/48919270539) passed; optional pinned mx CPU snapshot skipped. |
| [#48](https://github.com/HelaFaye/OmniCortex/pull/48) — operator-controlled MCP trust | Merged at [`5761367`](https://github.com/HelaFaye/OmniCortex/commit/57613672862e54e4633d3c8f71d419bb4c6018cf). This is the replacement for the original stacked PR #46. | Exact-head workflow [48943639693](https://github.com/HelaFaye/OmniCortex/actions/runs/48943639693) passed on `98a2c5f0593f061b114757899ca77c3cc944e427`: pytest, Browser UI, llama.cpp, Kivy, Godot and native installers for Linux x86-64, macOS ARM64 and Windows x64. Optional pinned mx CPU snapshot skipped. |

Original PR [#46](https://github.com/HelaFaye/OmniCortex/pull/46) was closed as superseded after #48 merged; it was not merged.

## Open workstreams

| PR | Ref | State |
|---|---|---|
| [#49](https://github.com/HelaFaye/OmniCortex/pull/49) — deferred MCP discovery | `feat/mcp-tool-discovery-rebased`, commit `43efabc28a66258e4017102148666db876aa93db`, parent exactly current `main`. | Replacement for old stacked PR #47. It preserves the merged conversation-search code in `viz/studio.py`, integrates progressive BM25 discovery, and updates discovery/roadmap/status handoffs. Exact-head workflow [49001554713](https://github.com/HelaFaye/OmniCortex/actions/runs/49001554713) started on this commit; at this handoff revision pytest and Browser UI were still running while the remaining required jobs had passed. The optional pinned mx CPU snapshot was skipped. If this PR receives further commits, CI must be checked against the new exact head. |
| [#47](https://github.com/HelaFaye/OmniCortex/pull/47) — deferred MCP discovery, old stacked branch | `feat/mcp-tool-discovery-v2`, head `73f377694ed2a4c4a5ee06fd0f4a0296295a9df7`, still based on the old `feat/mcp-server-trust`. | Superseded as merge candidate. A comment directs review to #49. It remains open pending #49 verification; do not merge it. |
| [#40](https://github.com/HelaFaye/OmniCortex/pull/40) — tool-call benchmark | `claude/determined-ritchie-xlemxv` at `a0f8ba0e35501d68d8c21747d8133d43e9f456cd`. | Open and divergent from current `main`: one commit ahead and 23 behind at the time of review. Needs a clean replacement/rebase and an additional production-bridge evaluation path before it can measure deferred discovery. |

## Deferred discovery design and security

- `scripts/mcp_tool_search.py` builds an in-memory BM25 catalog from connected MCP tool definitions. It indexes server prefix, function name, description and top-level argument names, using ASCII tokenization and lightweight English stemming.
- At 16 or more connected tools, Studio presents `oc_tool_search`, `oc_tool_describe` and `oc_tool_call` rather than all complete schemas. Search results contain names/descriptions; one exact schema is returned after describe.
- The protocol is staged across model-visible tool results: search must return before describe; describe must return before call. A same-batch chained describe/call is rejected. Direct calls to hidden underlying tools are rejected while deferral is active.
- The exact original MCP server/tool identity and nested arguments are resolved before authorization. The bridge function name is never used as the authorization identity.
- Server annotations and `autoApprove` are used only when the operator-trust state is `trusted`. Unknown servers do not gain authority from declarations; untrusted servers require one-time approval and ignore standing allows. Deny rules and `permissions.py` action checks remain authoritative. Plugin-provided trust does not grant trust.

## Benchmark review: PR #40 is not yet a model comparison

The current `scripts/toolcall_bench.py` is intentionally a deterministic synthetic harness:
- It sends case-provided workspace tools and canned stub tools directly to an OpenAI-compatible endpoint.
- The workspace is an in-memory dictionary; tool results are simulated in the benchmark process. It does not invoke `MCPHub`, Studio's production `chat_with_tools` dispatcher, or the BM25 search/describe/call bridge.
- It aggregates endpoint usage counters in each attempt record and records whole-attempt elapsed time, but does not retain per-request latency or summarize token/latency statistics as a paired comparison.
- The eleven core cases and seven tests validate the harness and grader. No real-model score or eager-versus-deferred comparison is recorded.

Keep this safe synthetic benchmark intact. A separate evaluation path should invoke Studio's real `chat_with_tools` and `mcp_tool_search` code with a controlled local fixture MCP server whose tools have only in-memory effects. The eager and deferred arms must use the same fixture catalog, tool implementations, trust/permission policy, model, prompt cases, sampling settings and backend. The fixture's trust/approval setup must be explicit and local to that harness; no live external MCP service should be called.

Record, per paired trial:
- expected-tool recall and exact argument match; task success; unneeded/false tool calls and failed discovery;
- prompt, completion and total token counts for every model request and whole task;
- per-request and end-to-end latency, tool round count and repeated-run spread;
- model/checkpoint ID, quantization, tokenizer, endpoint/backend build, case/catalog hashes, sampling parameters, warm-up/order and repository commit.

Do not infer benefit from a microbenchmark or a synthetic BM25 fixture. The deferred arm must use the production catalog and production Studio dispatcher.

## What is not claimed

- No measured model-accuracy, task-success, token or latency benefit from deferred MCP discovery.
- No MI50/gfx906, ROCm/HIP hardware or physical accelerator qualification. Optional pinned mx CPU snapshot lanes were skipped.
- No automatic conversation-memory injection; searchable history remains user-facing.
- No proactive MCP idle heartbeat, OAuth refresh or guaranteed rollback for remote operations after dispatch.

## Ordered next steps

1. Verify all required jobs on the final exact head of replacement PR #49; inspect its current-main diff and focused MCP discovery/trust tests.
2. Merge only #49 after its exact-head checks pass and it receives approval. Then close #47 as superseded.
3. Rebase PR #40's synthetic benchmark onto current `main` without changing its no-real-side-effects guarantee.
4. Add the separate fixture-MCP/production-dispatch evaluation described above. Keep eager and deferred arms identical except for the discovery mode.
5. Run repeated matched trials on a pinned local model/runtime and retain raw ledgers and provenance. Do not claim model benefit until measured.

## Current merge state

PRs #44, #45 and #48 are merged. PR #46 is closed unmerged as superseded. PRs #47, #49 and #40 remain open; #47 is superseded by #49. No force-push was used. Current `main` is `57613672862e54e4633d3c8f71d419bb4c6018cf`.
