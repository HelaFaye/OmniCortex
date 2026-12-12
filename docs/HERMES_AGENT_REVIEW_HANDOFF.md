# Hermes Agent review — consolidated engineering handoff

**Date:** 2026-12-12  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Current `main`:** `8f7a8bf4c56e5331293724db420490638d5df2da`  
**Worktree:** no local OmniCortex checkout is mounted in the authoring environment; GitHub state and Actions are authoritative here.

## Executive result

Hermes Agent is not being adopted as OmniCortex's runtime. Useful mechanisms were implemented selectively in native OmniCortex code: MCP recovery/no-blind-retry, searchable chat history, operator-controlled MCP trust, and progressive BM25 tool discovery. No Hermes source code was copied.

Root `AGENTS.md` was read on `main` and again on `feat/mcp-server-trust`. The latter adds the durable MCP trust rule: server annotations and `autoApprove` are untrusted unless the operator explicitly trusts the server; plugin-supplied trust is never authoritative; untrusted servers require one-time approval; deny and action-permission checks remain authoritative.

## Merged work

| PR | Result | Evidence |
|---|---|---|
| [#44](https://github.com/HelaFaye/OmniCortex/pull/44) — MCP recovery | Merged to `main` at `5635f2fd69bb5d8620bbf44a751c3b94fed1ee3f`. Bounded reconnect, generation-safe queued calls, dispatch-aware timeout and outcome-unknown/no-blind-retry behavior. | Exact-head workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481): eight jobs passed; optional pinned mx CPU snapshot skipped. |
| [#45](https://github.com/HelaFaye/OmniCortex/pull/45) — Conversation search | Merged to `main` at `8f7a8bf4c56e5331293724db420490638d5df2da`. Rebuildable FTS5 index over authoritative saved JSON chats, privacy-conscious token storage, Studio search and browser coverage. | Exact-head workflow [48919270539](https://github.com/HelaFaye/OmniCortex/actions/runs/48919270539) passed; optional pinned mx CPU snapshot skipped. |

## Open workstreams

| PR | Current head | CI evidence | State |
|---|---|---|---|
| [#46](https://github.com/HelaFaye/OmniCortex/pull/46) — MCP server trust | Rebuilt candidate branch `feat/mcp-server-trust-rebased`, based on current `main` `8f7a8bf4c56e5331293724db420490638d5df2da`; exact-head checks pending. | Previous documentation-inclusive workflow [48925415822](https://github.com/HelaFaye/OmniCortex/actions/runs/48925415822) passed on source implementation head `68e770d557e86f9b203d33057ed859d560a071b9`: pytest 1,071 passed, 34 skipped, 7 warnings; Browser UI, llama.cpp, Kivy, Godot and native installers passed. | Original PR #46 is retained as the source; use the rebased candidate for review and pull after exact-head CI passes. It preserves PR #45's conversation-search code and adds operator-controlled trust.
| [#47](https://github.com/HelaFaye/OmniCortex/pull/47) — BM25 deferred discovery | `45daa670b77e2ba081d9a086c8710053f0316da4` | Documentation-inclusive workflow [48925099039](https://github.com/HelaFaye/OmniCortex/actions/runs/48925099039) passed on `45daa670b77e2ba081d9a086c8710053f0316da4`; optional pinned mx CPU snapshot skipped. A handoff-only docs refresh was later committed as `73f377694ed2a4c4a5ee06fd0f4a0296295a9df7`; no CI run exists for that docs-only head. | Still based on old trust head `3771f17d2855bceba0a53322208ccdfb1373232c`; GitHub reports dirty/divergent against the current trust branch. Rebase after #46 is integrated. |
| [#40](https://github.com/HelaFaye/OmniCortex/pull/40) — Tool-call benchmark | `a0f8ba0e35501d68d8c21747d8133d43e9f456cd` | Pytest, Browser UI, llama.cpp, Kivy, Godot, Linux and Windows installer checks passed; macOS installer job was cancelled; mx CPU snapshot skipped. | Open and dirty against the advanced `main`; needs rebasing before merge or benchmark promotion. |

## Architecture and security invariants retained

- Existing `tool_rules.py` and `permissions.py` remain authoritative for real MCP calls. Discovery search/describe are local catalog operations; the bridge resolves the original MCP server/tool and arguments before approval.
- Unreviewed servers default to `unknown`: self-declared `readOnlyHint` and `autoApprove` are ignored unless an explicit operator tool rule allows the call.
- `untrusted` ignores standing allows and requires one-time approval. `trusted` may use annotations and `autoApprove`, but cannot override deny rules or action permissions.
- Plugin-provided trust claims are discarded. Operator overrides match exact original names, preventing trust crossing between names such as `plugin.server` and `plugin_server`.
- A dispatched timeout or transport loss is **OUTCOME UNKNOWN**; the operation is never replayed automatically. Reconnect recovers future calls only.
- Chat JSON remains authoritative. FTS5 is derived/rebuildable; it indexes titles and visible user/assistant text, not tools, reasoning or image payloads. HMAC token indexing is data minimization, not encryption.

## Benchmark finding: PR #40 is not yet an A/B evaluation

The current `scripts/toolcall_bench.py` has 11 synthetic core cases and records server usage counters plus total per-case attempt duration in `ledger.jsonl`. It does not currently summarize token usage or latency, record per-request latency, or exercise a large MCP catalog and the production search/describe/call bridge. No real-model tool-call score or eager-versus-deferred comparison has been run.

A valid comparison must use the same model/checkpoint, quantization, prompt cases, sampling settings, backend and server build in both arms; measure task success, correct tool/argument selection, false discovery, prompt/completion/total tokens, per-request and end-to-end latency, and run-to-run spread. The deferred arm must exercise the actual production BM25 catalog and original-tool authorization path, not a separate benchmark-only ranking implementation.

## What is not claimed

- No MI50/gfx906, ROCm/HIP hardware or physical accelerator qualification. The optional pinned mx CPU snapshot jobs were skipped.
- No measured model accuracy, token or latency benefit for BM25 tool discovery.
- No internal automatic conversation-memory injection; history search is user-facing only.
- No proactive idle MCP heartbeat, OAuth refresh or guaranteed rollback for timed-out remote writes.
- No local pytest pass is claimed from this authoring environment; GitHub Actions is the verification source.

## Ordered next steps

1. Run full exact-head CI on `feat/mcp-server-trust-rebased`, inspect the merged Studio and test diff, then use its replacement PR for review/merge. Keep original PR #46 open until the replacement passes.
2. Run exact-head CI on the rebased #46 head and merge only after every required job passes.
3. Rebase #47 onto the resulting `main` (including trust). Preserve trust-gated authorization, exact original-tool identity and the staged search → describe → call protocol. Resolve the `viz/studio.py` overlap and run exact-head CI.
4. Rebase PR #40 onto current `main`; extend its reporting/fixture coverage for a paired eager-versus-deferred MCP catalog evaluation. Do not substitute synthetic BM25 for the production implementation.
5. Run the paired benchmark on the same local model/runtime with controlled repeated trials. Retain raw ledgers and provenance; do not claim benefit until measured.
6. Keep optional CPU snapshot skips and physical MI50/HIP qualification clearly separate.

## Merge state

PRs #44 and #45 are merged. PRs #46, #47 and #40 remain open. No force-push was performed. Current `main` is `8f7a8bf4c56e5331293724db420490638d5df2da`.
