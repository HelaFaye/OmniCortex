# Local compaction and MCP router — engineering handoff

**Date:** 2026-12-24  
**Branch:** \`feat/local-compaction-mcp-bridge-20261224\`  
**Base:** \`main\` at \`836401c8587925595a39c4db3187cab3227af281\`  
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
- Core-memory edits use a SQLite `BEGIN IMMEDIATE` read/modify/write transaction, so concurrent appends cannot silently overwrite one another or independently pass a stale combined-budget check.
- Exact history is stored in immutable, SHA-256-verified \`history_blocks\`; SQLite FTS5 indexes block text. \`history(action="recall")\` returns the original JSON messages, not a summary.
- Active prompt cuts are persisted as message ranges plus canonical digests. Each request revalidates the source range before rendering a short stub. Edited or shifted source messages invalidate the affected cuts rather than silently returning stale history.
- The automatic gauge uses 80% high / 45% low hysteresis. It cuts only complete user/assistant turns and does not cut the latest complete turn. Assistant tool-call groups are not cut until their matching tool responses and assistant completion are present. Token estimates include serialized tool-call arguments and a conservative 4,096-token allowance per non-low-detail multimodal part (1,024 for low-detail images); these remain estimates, not the backend tokenizer's exact count.
- The pinned prefix is reinserted before each owner chat. The pre-commit guard checks that it remains in the retained prefix and within budget. The full original turns remain recallable.
- The original UI/client transcript is not rewritten; only the engine-facing prompt is folded.

### Branching and promotion

- \`scope(action="branch")\` stores the exact parent transcript and goal.
- MCP exploration automatically starts a branch before the first server schema lookup or external call. Python REPL MCP proxies use the same automatic branch.
- \`scope(action="return")\` archives the branch trace as an immutable FTS5-indexed block, restores the parent prompt, and promotes only explicitly supplied \`memory_updates\`. Updates are validated as a set against the memory budget before being committed.
- This restores the application transcript. Actual KV-cache rewind behavior remains backend-specific; OmniCortex does not claim a llama.cpp/vLLM cache rewind API where none is exposed.

### Artifacts and REPL

- MCP payloads are normalized before entering the active prompt. Ghidra warning/padding cleanup, BioMCP null-field cleanup that preserves live pagination cursors, and Unity identity-matrix cleanup are deterministic and narrow.
- Outputs above 4,000 estimated tokens are stored verbatim as content-addressed SQLite artifacts and replaced by a metadata stub (type, count, keys, and five-line preview). Identical payloads in one session deduplicate by SHA-256. Retention is bounded to 128 artifacts / 64 MiB per session, with a 16 MiB per-artifact ceiling; persistent REPL state is bounded to 128 bindings / 512 KiB.
- The MCP client result ceiling is 16 MiB so large results can reach the ingestion/offload stage rather than being truncated at 20,000 characters.
- \`python_repl\` executes in a short-lived isolated Python subprocess with an AST allowlist, stripped environment, 30-second wall timeout, bounded output and variable sizes, and POSIX address-space/CPU/file-size limits where supported. Imports, file access, shell execution and arbitrary builtins are not exposed.
- REPL variables persist in SQLite; artifact variables are restored from the exact artifact store. The model can use \`ghidra.decompile(...)\`, \`unity.get_hierarchy()\`, or \`mcp["bio-mcp"]["search"](...)\`. Calls from the REPL return through the same MCP authorization callback as router calls.
- \`llm_query(prompt)\` is a bounded auxiliary call to the active local model (maximum eight calls per REPL invocation, 4,000-character prompt and 512-token response).

### MCP bridge and transport

- \`scripts/mcp_bridge.py\` is a compact facade over the existing \`MCPHub\`; it does not create a second transport manager.
- The canonical registry is \`~/.omnicortex/mcp_servers.json\`. An existing \`~/.omnicortex/mcp.json\` is selected only when the canonical file is absent, preserving legacy installs without maintaining two active registries. Studio, the MCP CLI and the Connectors settings page resolve the same path.
- Stdio and Streamable HTTP remain supported; explicit \`transport: "sse"\` selects the legacy SSE client transport. Schemas are cached by the existing hub and returned only when the model asks for one server.
- The static system-prefix catalog is limited to sanitized connected server names and tool counts. Remote-controlled tool descriptions are deliberately excluded from the system prompt to prevent connector-supplied prompt injection. It does not contain tool schemas.
- Both \`mcp_tools\` and REPL proxy calls resolve the original server/tool and invoke the existing tool rules, operator trust policy, action permissions, and one-time approval path. Remote annotations and server-supplied trust do not bypass those checks.

### Headroom integration

- The optional adapter uses \`SmartCrusher\` in lossless-only mode and accepts \`CodeCompressor\` output only when it reports syntactically valid code. Exact originals are archived before any accepted transformation.
- \`headroom-ai\` is not added to core requirements: upstream v0.46.0 declares a substantial dependency set (including LiteLLM and ast-grep). The adapter falls back cleanly when the optional package is absent. No proxy/daemon or remote model call is introduced by this adapter.
- This is deliberately narrower than calling Headroom's whole-message \`compress()\` pipeline. Its offline/no-provider behavior was not assumed from the environment variable alone.

## Security and compatibility boundaries

- MCP calls are never authorized against the router name; authorization uses the original server, tool, and nested arguments.
- Unreviewed/untrusted servers still require one-time approval. Existing deny rules and action-level permission checks remain authoritative.
- The REPL is a constrained execution environment, not a hardened OS sandbox for hostile multi-tenant code. POSIX resource limits are unavailable on some platforms; the wall timeout and AST restrictions still apply.
- Studio now generates, sends and persists a UUID session ID per chat; older saved chats fall back to their saved chat ID. External API clients should send \`session_id\` or \`chat_session_id\`; the legacy fallback hashes model, system prompt and first user message and can collide for separate chats with identical openings.
- Compaction is skipped when the active engine context size cannot be determined and while a branch is active. A branch currently retains the parent prompt and has no branch-local compaction, so long exploratory branches can still approach the model context limit.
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
- \`tests/fake_mcp_http_server.py\`
- \`tests/test_studio.py\`
- \`viz/studio_page.py\`

## Post-review hardening — 2026-12-24

The first PR-head review found that the REPL child included every `ctx_artifact_N` payload in its result-state JSON and then rejected payloads above 64 KiB. The child now omits immutable artifact variables from returned state; they remain stored in the parent SQLite artifact table and are loaded for subsequent REPL invocations. A regression test reads the length of a 512 KiB artifact without sending that artifact back through the result pipe.

A second review found that losslessly crushed payloads below the 4,000-token offload threshold were archived, but their original variables were not added to the already-running executor. The router and REPL callback now bind any returned `variable_name`, not only offloaded artifacts. A Studio integration test checks same-turn recovery after a lossless transform.

The MCP bridge has integration tests that start real FastMCP subprocesses through `MCPHub` for stdio, Streamable HTTP, and legacy SSE, list their schemas, call `calc__add`, and verify the authorization callback receives the original server/tool/arguments. These exercise the local MCP client/server exchanges for all three supported transports; HTTP/SSE cases also transfer a response above 100 KB. Separate Studio integration tests exercise >4K-token artifact offload and same-turn REPL recall, and prove that denying an untrusted server's approval prevents invocation. They do not qualify arbitrary third-party deployments, remote TLS/proxy configurations, or server-specific semantics.

Scope return now validates all requested memory updates and the aggregate memory budget before archiving the branch trace. A regression test verifies that invalid promotion leaves the branch active and does not create a searchable trace block.

Commits added after the initial PR head:
- `7f5ec25bf071a88ff974778b9cf01c47fb13b61c` — keep large artifact payloads out of REPL result IPC.
- `978fb9e6d550c7cb8c4dcb84df82188c0b403337` — large-artifact regression test.
- `f08799a26995e51b06f13aedc068c94e64c8bc02` — bind every recoverable original in the active executor.
- `a0bcf441941afaeb98597120ba252632426b2802` — validate scope promotion before archiving.
- `0b5849dad3405b81229066385c927dfdfcbcc493` — failed-promotion regression test.
- `5f82134138fb75a36ca1841222f6d3967d3590d4` — same-turn recovery regression test.
- `d53bb3875bb492306e75f4c0a13b117d5eb09708` — real stdio MCP bridge integration test.
- `adf5f111935791b3570c392d263af4eae24bf0c1` — real FastMCP HTTP/SSE fixture.
- `9e3c1abe502d9f4a052a6539f2819b786a1301fd` — live Streamable HTTP and SSE integration tests.
- `44819e3d679e920c1a30605ec921d2dd82d2562e` — stable UUID per Studio chat, sent on each request.
- `4ef189e6ac98be40714cb9390c65bff201ddb44a` — persist session identity in saved chat records.
- `5a4fa7548a8d0d3e62dd3a53e2bbcbb15df99663` — saved-chat session identity regression test.
- `05cee151d6041ae1cc82a199814fa4e9b60ed005` — explicit session identity stability test.

The original PR-head tests run `51588407426` (#669) is still executing against an obsolete revision; its Python 3.11 and 3.13 pytest steps had started, and Ruff had passed. Workflow #673 was cancelled after a newer branch update. Tests workflow #695 was queued for the branch head before the most recent status/handoff documentation commits. Confirm the exact current PR head and its associated run before treating the latest tests as CI-qualified.

## Verification plan

Run focused tests first:

\`\`\`bash
python -m pytest -q tests/test_session_compaction.py tests/test_mcp_bridge.py tests/test_mcp_tool_search_dispatch.py tests/test_connectors.py tests/test_studio.py
\`\`\`

Then the full existing pytest suite and inspect the exact-head \`.github/workflows/tests.yml\` run. The fake MCP tests validate the local state machine and approval routing only; they do not qualify third-party Ghidra, Unity, BioMCP servers, remote HTTP/SSE deployments, backend KV-cache behavior, or production performance.

## Ordered next steps

1. Run focused tests and fix failures.
2. Run the full pytest suite through the existing workflow; inspect every job and exact branch SHA.
3. Run the focused tests and full pytest matrix against the latest PR head; fix any failures before review.
4. Exercise external OpenAI-compatible clients with explicit `session_id`; the first-party Studio UI now generates, persists and restores one.
5. Decide whether to publish a pinned optional Headroom extra after reviewing its full dependency and licensing impact.
6. Only after those gates, mark the PR ready for review; do not merge before exact-head CI passes.


## CI follow-up — 2026-12-24

The first exact-head CI run exposed two small implementation/test issues and two assertions that did not distinguish schema discovery from execution:

- MCP result text now normalizes lone Unicode surrogates to U+FFFD before applying the UTF-8 byte ceiling; Python's direct encoder replacement would otherwise emit ASCII `?`.
- MCP router target validation no longer performs a redundant `tool_info()` lookup before the bridge's authorized call path. The bridge remains the single source of the original tool metadata used for authorization.
- Router schema discovery is itself a successful local tool operation and emits its own correlated tool-call/result events. Approval tests now select the actual `calc__add` event and correlate its result by call key, rather than counting schema-discovery events as executions.

These changes require a fresh exact-head CI run; no result from the previous head qualifies them.


The follow-up implementation is committed after the original `d2009f3` review head. The current branch includes the Unicode normalization, single metadata lookup, and event-key-correlated approval test fixes described above. Validation must run against the latest branch head.
