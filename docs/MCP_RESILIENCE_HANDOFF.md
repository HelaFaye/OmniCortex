# MCP session recovery — engineering handoff

**Date:** 2026-12-11  
**PR:** [#44](https://github.com/HelaFaye/OmniCortex/pull/44)  
**Branch:** `fix/mcp-session-recovery`  
**Base:** `main` at `dfdd97cfd1757ac85f1c73b04240a4d08fe9c829`  
**Latest implementation commit:** `b14af9c400b7414cf86005cd28fe59001d411fdd`

## Scope and rationale

The existing Studio MCP client already resolves the original server/tool, evaluates
`tool_rules.py`, applies `permissions.check_call()`, and waits for user approval when
required. Keep that authority unchanged.

This work addresses session lifecycle and ambiguous outcomes only. Hermes Agent was
reviewed as an architectural reference; no Hermes source was copied.

## Implementation

- `scripts/mcp_client.py`
  - `_Conn.run()` supervises the active MCP session and reconnects after a detected
    call/list transport exception.
  - Backoff is bounded to five retries at 1, 2, 4, 8 and 16 seconds.
  - Each successful session gets a new generation. Queued work from an older generation
    is rejected instead of running against a newly connected server.
  - Disconnected servers expose no stale tool definitions and are not resolvable for
    new calls.
  - `_Bridge` arbitrates dispatch versus caller timeout under a lock. A queued call
    cancelled before dispatch cannot run later.
  - A timeout or transport/cancellation failure after dispatch produces **OUTCOME
    UNKNOWN**, directs the model not to retry, and asks for external-state inspection.
    A dispatched timeout resets the local connection so later calls can reconnect;
    the operation itself is never replayed.
  - `MCPHub.status()` exposes connected/reconnecting state and retry/reconnect counts.
    The existing Tools → Reconnect / reload config path restarts a task after the retry
    budget is exhausted.

- `tests/fake_mcp_server.py` remains the shared three-tool fixture (`add`, `echo`, `boom`) used by existing connector/Studio tests.
- `tests/fake_mcp_recovery_server.py` is a dedicated fixture with `echo`, `crash` and `slow` tools for the recovery tests; it avoids changing the shared fixture's tool inventory.

- `tests/test_connectors.py`
  - Covers dispatch/cancel ordering, recovery after a server crash, and recovery after
    an in-flight timeout.

## Commands and verification

Required local checks when the optional MCP dependency is installed:

```bash
python -m pytest -q tests/test_connectors.py
python -m pytest -q tests
```

The existing `.github/workflows/tests.yml` pytest job installs
`requirements-transfer-full.txt`, which includes `mcp>=2.3,<3`, and runs the full
`tests` suite. Exact-head workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481)
passed on `b14af9c400b7414cf86005cd28fe59001d411fdd`: pytest, Browser UI, llama.cpp integration,
Godot, Kivy, and all three native installer jobs passed. The optional pinned mx CPU slot-snapshot
lane was skipped by workflow configuration; this is not MI50/GPU qualification.

**Local verification limitation:** the authoring container could not resolve
`github.com` and did not have the optional `mcp` package installed. No local test
pass is claimed.

## Known limits / not claimed

- Recovery is reactive to a failed MCP call/list operation or a dispatched-call timeout.
  It does not independently detect an idle transport loss with a heartbeat.
- No credential refresh/OAuth recovery is added.
- PR #44 does not add operator-controlled server trust; that follow-up is implemented
  separately in stacked PR [#46](https://github.com/HelaFaye/OmniCortex/pull/46). The trust
  change keeps annotation and `autoApprove` semantics scoped to operator-trusted servers.
- A server-side operation may continue after the client times out or disconnects.
  **Outcome unknown is not rollback.** Do not repeat a write until external state has
  been inspected.
- Fake stdio tests do not qualify remote HTTP behavior against a live third-party MCP
  service.
- Reconnection does not imply availability, correctness or idempotency of the external
  server.

## Ordered next steps

1. PR #44 is test-green on its exact head. Merge it before the stacked feature PRs, then
   retarget #45 and #46 to `main` and rerun their full exact-head checks.
2. Inspect PR #46's trust tests and Playwright result; the optional mx CPU lane remains
   skipped and no GPU qualification is claimed.
3. Add BM25 deferred MCP tool discovery only alongside the tool-use benchmark in PR #40
   (or its merged equivalent), preserving original tool identity and the existing
   permission/approval path.
4. Investigate FTS5 conversation recall as a separate feature. Keep saved chat JSON
   authoritative and treat the search index as rebuildable derived data.
5. Consider an idle heartbeat only if tests establish that the MCP SDK's transport
   liveness is not otherwise surfaced. Avoid extra periodic traffic without evidence.
