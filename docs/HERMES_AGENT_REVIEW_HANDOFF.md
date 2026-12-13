# Hermes Agent review — consolidated engineering handoff

**Date:** 2026-12-12  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Current `main`:** `57613672862e54e4633d3c8f71d419bb4c6018cf`  
**Replacement discovery branch:** `feat/mcp-tool-discovery-rebased` at `7adba1b31070db8c4ff25db18723445f3b0c7e1c` (PR [#49](https://github.com/HelaFaye/OmniCortex/pull/49))  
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
| [#49](https://github.com/HelaFaye/OmniCortex/pull/49) — deferred MCP discovery | `feat/mcp-tool-discovery-rebased`, commit `7adba1b31070db8c4ff25db18723445f3b0c7e1c`, parent exactly current `main`. | Replacement for old stacked PR #47. It preserves the merged conversation-search code in `viz/studio.py`, integrates progressive BM25 discovery, and updates discovery/roadmap/status handoffs. Exact-head workflow [49001985959](https://github.com/HelaFaye/OmniCortex/actions/runs/49001985959) passed all eight required jobs on `7adba1b31070db8c4ff25db18723445f3b0c7e1c`: pytest, Browser UI, llama.cpp, Kivy, Godot, and the Linux/macOS/Windows installers. The optional pinned mx CPU snapshot was skipped. PR #49 remains open/unmerged pending review. |
| [#47](https://github.com/HelaFaye/OmniCortex/pull/47) — deferred MCP discovery, old stacked branch | `feat/mcp-tool-discovery-v2`, head `73f377694ed2a4c4a5ee06fd0f4a0296295a9df7`, still based on old `feat/mcp-server-trust`. | Closed unmerged as superseded by #49 after #49's exact-head CI passed. |
| [#50](https://github.com/HelaFaye/OmniCortex/pull/50) — production MCP discovery A/B benchmark | `feat/mcp-toolcall-bench-production`, stacked on #49's passing head `7adba1b31070db8c4ff25db18723445f3b0c7e1c`; see the PR for the live head SHA. | Replacement for stale PR #40. Preserves the synthetic benchmark and adds a production Studio-dispatch/fixture-hub A/B runner. The first exact-head workflow [49006414876](https://github.com/HelaFaye/OmniCortex/actions/runs/49006414876) passed all eight required jobs (optional pinned mx CPU snapshot skipped). Subsequent benchmark corrections now distinguish eager schema availability from deferred search recall, bind resume identity to the full credential-free API base and timeout/retry settings, and require exact case/run/mode coverage; benchmark-correction head `3baa62a9bda5f7b943c079230eecd1b179f0424f` passed exact-head workflow [49012098287](https://github.com/HelaFaye/OmniCortex/actions/runs/49012098287): all eight required jobs passed; optional pinned mx CPU snapshot skipped. A follow-up now forwards the explicit model ID into Studio's model-scoped permission evaluator and clarifies completed-trial accounting. Exact-head workflow [49013021959](https://github.com/HelaFaye/OmniCortex/actions/runs/49013021959) then reported 1,099 passed, 34 skipped, and one failed assertion: the summary regression test expected one eager pass although its fixture provides two. The follow-up commit corrects that test expectation; the corrected head needs another exact-head CI run. No model trials have run. |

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
- exact argument match; task success; unneeded/false tool calls and failed discovery;
- deferred search recall separately from eager expected-schema availability;
- prompt, completion and total token counts for every model request and whole task;
- per-request and end-to-end latency, tool round count and repeated-run spread;
- model/checkpoint ID or hash, tokenizer ID/revision/hash, quantization, credential-free API base path, endpoint/backend build, case/catalog hashes, sampling parameters, timeout/retries, warm-up/order and repository commit.

Do not infer benefit from a microbenchmark or a synthetic BM25 fixture. The deferred arm must use the production catalog and production Studio dispatcher.



## Production deferred-discovery benchmark

The original #40 benchmark uses only simulated in-memory workspace/canned tools and does not exercise the production MCP dispatcher. The replacement branch `feat/mcp-toolcall-bench-production` preserves that harness, and adds an opt-in paired evaluation path that calls Studio's actual `chat_with_tools` and BM25 search/describe/call bridge using a controlled in-memory MCPHub-compatible fixture. The model HTTP endpoint is the only external connection. It records per-request latency/token usage, schema counts, end-to-end task time, call/argument grading, task pass rate, expected-tool retrieval and false retrievals. The fixture tests include a write action routed through actual permissions and a fixture-only approval callback.

No model trials have run yet; the measured effect remains unknown. The runner measures the Studio dispatcher/catalog path but does not test MCP network transports or live external servers. The synthetic `toolcall` Studio job remains unchanged with `no_actions`.

## What is not claimed

- No measured model-accuracy, task-success, token or latency benefit from deferred MCP discovery.
- No MI50/gfx906, ROCm/HIP hardware or physical accelerator qualification. Optional pinned mx CPU snapshot lanes were skipped.
- No automatic conversation-memory injection; searchable history remains user-facing.
- No proactive MCP idle heartbeat, OAuth refresh or guaranteed rollback for remote operations after dispatch.

## Ordered next steps

1. Obtain independent maintainer review/approval for PR #49. Its exact-head workflow [49001985959](https://github.com/HelaFaye/OmniCortex/actions/runs/49001985959) passed all eight required jobs; do not self-approve or merge it without the review gate.
2. Run required CI on the corrected exact head of PR #50. Review the changed metric schema and regression tests before promoting it.
3. After #49 merges, retarget #50 to `main`, verify that its diff still contains only the intended benchmark additions/fixes, and rerun required exact-head CI.
4. Close stale PR #40 as superseded only after #50 is accepted and integrated.
5. Run repeated matched trials on a pinned local model/runtime and retain raw ledgers and provenance. Do not claim model benefit until measured.

## Current merge state

PRs #44, #45 and #48 are merged. PR #46 is closed unmerged as superseded. PR #47 is closed unmerged as superseded by #49. PRs #49 and #50 remain open and unmerged; PR #40 remains open but stale, with #50 as its replacement candidate. No force-push was used. Current `main` is `57613672862e54e4633d3c8f71d419bb4c6018cf`.
