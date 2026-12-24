# Local compaction and MCP router — engineering handoff

**Date:** 2026-12-24  
**Branch:** \`feat/local-compaction-mcp-bridge-20261224\`  
**Base:** \`main\` at \`7995db0932ceb1a0b03f8a4990b1e3144785830c\`  
**State:** implementation in progress; exact-head CI and runtime verification required before merge.

## Objective

Keep long-running local-agent sessions bounded without destroying exact history, and allow domain MCP servers without placing their full schemas in the model's top-level tool prefix.

The model-facing surface is five tools:

1. \`core_memory\` — read, replace, append, or exact-text replace in pinned blocks.
2. \`scope\` — branch into an isolated subtask and return with a summary and explicitly supplied memory updates.
3. \`history\` — FTS5 search or exact recall of a \`[bX]\` block.
4. \`python_repl\` — bounded Python over persisted \`ctx_artifact_N\` payloads and server proxy objects.
5. \`mcp_tools\` — list one server's schemas or call one tool.

External MCP tool definitions are never copied into the top-level model tool array. The MCP server catalog is a compact capability index only.

## Architecture and implementation

### Session storage and reversible compaction

- \`scripts/session_compaction.py\` owns a private SQLite/WAL store under \`~/.omnicortex/compaction/sessions.sqlite3\`.
- Pinned blocks are restricted to \`goal\`, \`env_state\`, \`failed_attempts\`, and \`next_steps\`, with a combined 1,500-token budget.
- Exact history is stored in immutable, SHA-256-verified \`history_blocks\`; SQLite FTS5 indexes block text. \`history(action="recall")\` returns the original JSON messages, not a summary.
- Active prompt cuts are persisted as message ranges plus canonical digests. Each request revalidates the source range before rendering a short stub. Edited or shifted source messages invalidate the affected cuts rather than silently returning stale history.
- The automatic gauge uses 80% high / 45% low hysteresis. It cuts only complete user/assistant turns and does not cut the latest complete turn. Assistant tool-call groups are not cut until their matching tool responses and assistant completion are present.
- The pinned prefix is reinserted before each owner chat. The pre-commit guard checks that it remains in the retained prefix and within budget. The full original turns remain recallable.
- The original UI/client transcript is not rewritten; only the engine-facing prompt is folded.

### Branching and promotion

- \`scope(action="branch")\` stores the exact parent transcript and goal.
- MCP exploration automatically starts a branch before the first server schema lookup or external call. Python REPL MCP proxies use the same automatic branch.
- \`scope(action="return")\` archives the branch trace as an immutable FTS5-indexed block, restores the parent prompt, and promotes only explicitly supplied \`memory_updates\`. Updates are validated as a set against the memory budget before being committed.
- This restores the application transcript. Actual KV-cache rewind behavior remains backend-specific; OmniCortex does not claim a llama.cpp/vLLM cache rewind API where none is exposed.

### Artifacts and REPL

- MCP payloads are normalized before entering the active prompt. Ghidra warning/padding cleanup, BioMCP null/cursor cleanup, and Unity identity-matrix cleanup are deterministic and narrow.
- Outputs above 4,000 estimated tokens are stored verbatim as content-addressed SQLite artifacts and replaced by a metadata stub (type, count, keys, and five-line preview). Identical payloads in one session deduplicate by SHA-256.
- The MCP client result ceiling is 16 MiB so large results can reach the ingestion/offload stage rather than being truncated at 20,000 characters.
- \`python_repl\` executes in a short-lived isolated Python subprocess with an AST allowlist, stripped environment, 30-second wall timeout, bounded output and variable sizes, and POSIX address-space/CPU/file-size limits where supported. Imports, file access, shell execution and arbitrary builtins are not exposed.
- REPL variables persist in SQLite; artifact variables are restored from the exact artifact store. The model can use \`ghidra.decompile(...)\`, \`unity.get_hierarchy()\`, or \`mcp["bio-mcp"]["search"](...)\`. Calls from the REPL return through the same MCP authorization callback as router calls.
- \`llm_query(prompt)\` is a bounded auxiliary call to the active local model (maximum eight calls per REPL invocation, 4,000-character prompt and 512-token response).

### MCP bridge and transport

- \`scripts/mcp_bridge.py\` is a compact facade over the existing \`MCPHub\`; it does not create a second transport manager.
- Existing \`~/.omnicortex/mcp.json\` remains the canonical registry for compatibility. A duplicate \`mcp_servers.json\` is intentionally not introduced.
- Stdio and Streamable HTTP remain supported; explicit \`transport: "sse"\` selects the legacy SSE client transport. Schemas are cached by the existing hub and returned only when the model asks for one server.
- The static system-prefix catalog is limited to a short line of connected server names/capability descriptions. It does not contain tool schemas.
- Both \`mcp_tools\` and REPL proxy calls resolve the original server/tool and invoke the existing tool rules, operator trust policy, action permissions, and one-time approval path. Remote annotations and server-supplied trust do not bypass those checks.

### Headroom integration

- The optional adapter uses \`SmartCrusher\` in lossless-only mode and accepts \`CodeCompressor\` output only when it reports syntactically valid code. Exact originals are archived before any accepted transformation.
- \`headroom-ai\` is not added to core requirements: upstream v0.46.0 declares a substantial dependency set (including LiteLLM and ast-grep). The adapter falls back cleanly when the optional package is absent. No proxy/daemon or remote model call is introduced by this adapter.
- This is deliberately narrower than calling Headroom's whole-message \`compress()\` pipeline. Its offline/no-provider behavior was not assumed from the environment variable alone.

## Security and compatibility boundaries

- MCP calls are never authorized against the router name; authorization uses the original server, tool, and nested arguments.
- Unreviewed/untrusted servers still require one-time approval. Existing deny rules and action-level permission checks remain authoritative.
- The REPL is a constrained execution environment, not a hardened OS sandbox for hostile multi-tenant code. POSIX resource limits are unavailable on some platforms; the wall timeout and AST restrictions still apply.
- The current session-ID fallback hashes model, system prompt, and first user message. Clients should provide a stable \`session_id\` for guaranteed isolation between chats that begin with identical prompts.
- Compaction is skipped when the active engine context size cannot be determined and while a branch is active.
- FTS5 availability is required from the platform SQLite build.

## Files changed

- \`scripts/session_compaction.py\`
- \`scripts/mcp_bridge.py\`
- \`scripts/mcp_client.py\`
- \`viz/studio.py\`
- \`tests/test_session_compaction.py\`
- \`tests/test_mcp_bridge.py\`
- \`tests/test_mcp_tool_search_dispatch.py\`
- \`tests/test_connectors.py\`

## Post-review hardening — 2026-12-24

The first PR-head review found that the REPL child included every `ctx_artifact_N` payload in its result-state JSON and then rejected payloads above 64 KiB. The child now omits immutable artifact variables from returned state; they remain stored in the parent SQLite artifact table and are loaded for subsequent REPL invocations. A regression test reads the length of a 512 KiB artifact without sending that artifact back through the result pipe.

A second review found that losslessly crushed payloads below the 4,000-token offload threshold were archived, but their original variables were not added to the already-running executor. The router and REPL callback now bind any returned `variable_name`, not only offloaded artifacts. A Studio integration test checks same-turn recovery after a lossless transform.

The MCP bridge also now has an integration test that starts the repository's real fake stdio MCP subprocess through `MCPHub`, lists its schemas, calls the original `calc__add` tool, and verifies the authorization callback receives the original server/tool/arguments. This qualifies the local stdio bridge path with a real MCP client/server exchange; it does not qualify remote Streamable HTTP or SSE deployments.

Scope return now validates all requested memory updates and the aggregate memory budget before archiving the branch trace. A regression test verifies that invalid promotion leaves the branch active and does not create a searchable trace block.

Commits added after the initial PR head:
- `7f5ec25bf071a88ff974778b9cf01c47fb13b61c` — keep large artifact payloads out of REPL result IPC.
- `978fb9e6d550c7cb8c4dcb84df82188c0b403337` — large-artifact regression test.
- `f08799a26995e51b06f13aedc068c94e64c8bc02` — bind every recoverable original in the active executor.
- `a0bcf441941afaeb98597120ba252632426b2802` — validate scope promotion before archiving.
- `0b5849dad3405b81229066385c927dfdfcbcc493` — failed-promotion regression test.
- `5f82134138fb75a36ca1841222f6d3967d3590d4` — same-turn recovery regression test.
- `d53bb3875bb492306e75f4c0a13b117d5eb09708` — real stdio MCP bridge integration test.

The original PR-head tests run `51588407426` (#669) was still executing at the time of this update; its Python 3.11 and 3.13 pytest steps had started, and Ruff had passed. Workflow #673 for the subsequent documentation/test head was cancelled after a newer branch update. The latest implementation/test commit `d53bb3875bb492306e75f4c0a13b117d5eb09708` and the current branch tip have no completed exact-head CI result. The cancellation was observed from GitHub Actions; it was not manually requested. Therefore the latest regression tests and stdio integration test are not CI-qualified yet.

## Verification plan

Run focused tests first:

\`\`\`bash
python -m pytest -q tests/test_session_compaction.py tests/test_mcp_bridge.py tests/test_mcp_tool_search_dispatch.py tests/test_connectors.py
\`\`\`

Then the full existing pytest suite and inspect the exact-head \`.github/workflows/tests.yml\` run. The fake MCP tests validate the local state machine and approval routing only; they do not qualify third-party Ghidra, Unity, BioMCP servers, remote HTTP/SSE deployments, backend KV-cache behavior, or production performance.

## Ordered next steps

1. Run focused tests and fix failures.
2. Run the full pytest suite through the existing workflow; inspect every job and exact branch SHA.
3. Add a local Streamable HTTP and SSE MCP server fixture to complement the now-present real stdio bridge integration test; include large-output offload and an approval-denial path.
4. Verify stable session IDs from the Studio client and update the client request contract if it currently omits one.
5. Decide whether to publish a pinned optional Headroom extra after reviewing its full dependency and licensing impact.
6. Only after those gates, open a PR; do not merge on mock-only evidence.
