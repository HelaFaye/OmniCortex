# Hermes Agent review — consolidated engineering handoff

**Date:** 2026-12-12  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Main base inspected:** `dfdd97cfd1757ac85f1c73b04240a4d08fe9c829`  
**Current main at handoff:** unchanged at the inspected base; no PR was merged.

## Executive result

Hermes Agent is not being adopted as OmniCortex's runtime. Its useful mechanisms have been implemented selectively in native OmniCortex branches: MCP recovery/no-blind-retry, searchable chat history, operator-controlled MCP trust, and progressive BM25 tool discovery. No Hermes source code was copied.

Root `AGENTS.md` was read before implementation. Existing permission, worker, RAG, Jobs, benchmark and serving architecture was preserved; no replacement runtime, parallel scheduler, messaging gateway, RBAC surface or second plugin system was added. `AGENTS.md` itself was not changed.

## Workstreams and PRs

| PR | Work | Code verification | State / dependency |
|---|---|---|---|
| [#44](https://github.com/HelaFaye/OmniCortex/pull/44) | MCP recovery, bounded reconnect, generation-safe queued calls, outcome-unknown/no-blind-retry | Workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481) passed; pytest, Browser UI, llama.cpp, Kivy, Godot and native installers | Open on `main`; merge first. |
| [#45](https://github.com/HelaFaye/OmniCortex/pull/45) | Rebuildable FTS5 search of saved JSON conversations; Studio sidebar/API; open at matching message | Workflow [48919270539](https://github.com/HelaFaye/OmniCortex/actions/runs/48919270539) passed on `28c91f4a678c876ed5f8c43fa1f3c4b5dd169b65` | Open, stacked on #44; retarget to `main` after #44. |
| [#46](https://github.com/HelaFaye/OmniCortex/pull/46) | MCP trust: unknown/trusted/untrusted, annotation/autoApprove gating, one-time untrusted approval, plugin trust overrides, approval downgrade recheck | Workflow [48924573114](https://github.com/HelaFaye/OmniCortex/actions/runs/48924573114) passed on `8bd66961108b944e2825022972cdd6cb93c3301b`: pytest 1,071 passed, 34 skipped, 7 warnings; Browser UI and platform jobs passed | Open, stacked on #44; exact-original-name plugin trust regression included; retarget after #44. |
| [#47](https://github.com/HelaFaye/OmniCortex/pull/47) | BM25 deferred MCP schema discovery (search → describe → original-tool call), preserving authorization | Code-head workflow [48924370627](https://github.com/HelaFaye/OmniCortex/actions/runs/48924370627) passed: pytest 1,079 passed, 34 skipped, 7 warnings; Browser UI and platform checks passed. Docs-inclusive head `45daa670b77e2ba081d9a086c8710053f0316da4` has active workflow [48925099039](https://github.com/HelaFaye/OmniCortex/actions/runs/48925099039). | Open; based on older trust-branch head, divergent from #46's current head. Rebase after #46 merges; do not merge as-is. |

PR [#40](https://github.com/HelaFaye/OmniCortex/pull/40) remains the separate tool-call behavior benchmark. It is needed to establish whether progressive discovery improves local-model tool accuracy, schema tokens, total tokens or latency. PR #47 passing routing tests is not evidence of model-quality benefit.

## Architecture and security invariants retained

- Existing `tool_rules.py` and `permissions.py` remain authoritative for real MCP calls. Discovery search/describe are local read-only catalog operations; bridge call resolves the original MCP server/tool and arguments before approval.
- Unreviewed servers default to `unknown`: self-declared `readOnlyHint` and `autoApprove` are ignored unless an explicit operator tool rule allows the call. `untrusted` ignores standing allows and requires one-time approval. `trusted` may use annotations and `autoApprove`, but cannot override deny rules or action permissions.
- Plugin-provided trust claims are discarded. Operator overrides match exact original names to avoid trust crossing between `plugin.server` and `plugin_server`, which share a normalized function prefix.
- A dispatched timeout or transport loss is `OUTCOME UNKNOWN`; the operation is never replayed automatically. Reconnect recovers future calls only.
- Chat JSON remains authoritative. FTS5 is derived/rebuildable; it indexes only titles and visible user/assistant text, not tools, reasoning or image payloads. HMAC token indexing is data minimization, not encryption.

## What is not claimed

- No MI50/gfx906, ROCm/HIP hardware or physical accelerator qualification. The optional pinned mx CPU snapshot job was skipped in these workflows.
- No measured model accuracy/token/latency benefit for BM25 tool discovery yet.
- No internal automatic conversation-memory injection; history search is user-facing only.
- No proactive idle MCP heartbeat, OAuth refresh or guaranteed rollback for timed-out remote writes.
- No local pytest pass was claimed from the authoring environment; GitHub Actions is the verification source.

## Per-feature handoffs

- `docs/MCP_RESILIENCE_HANDOFF.md` — PR #44 recovery behavior and limits.
- `docs/CHAT_HISTORY_SEARCH_HANDOFF.md` — PR #45 FTS5 design, privacy boundaries and UI behavior.
- `docs/MCP_SERVER_TRUST_HANDOFF.md` — PR #46 trust policy, plugin overrides and regression coverage.
- `docs/MCP_TOOL_DISCOVERY_HANDOFF.md` — PR #47 BM25 design, tests, limitations and rebase instructions.

## Ordered next steps

1. Review/merge PR #44 first; it is the base for #45 and #46.
2. Retarget #45 and #46 to `main` after #44 merges; rerun required checks on their final main-based heads.
3. Rebase #47 onto the merged trust/main head. Preserve trust-gated authorization and original-tool resolution while resolving `viz/studio.py` overlap. Run exact-head CI after rebasing.
4. Use PR #40 to compare eager and deferred schemas with repeated tool-use tasks. Track exact tool/argument behavior, task success, false discovery, schema tokens, total tokens and latency.
5. Only consider model-visible history search after separate permission/provenance design and a benchmark. Do not automatically inject old conversation claims as current facts.

## Merge state

No PR was merged, no branch was retargeted to `main`, and `main` was not modified. The four implementation PRs remain open in the dependency order above.