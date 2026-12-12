# MCP session recovery — engineering handoff

**Date:** 2026-12-11  
**PR:** [#44](https://github.com/HelaFaye/OmniCortex/pull/44)  
**Branch:** `fix/mcp-session-recovery`  
**Base:** `main` at `dfdd97cfd1757ac85f1c73b04240a4d08fe9c829`  
**Latest implementation commit before docs update:** `2930bde5f492a27a1c34c8313cfdbfaa281e70cd`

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
`tests` suite. PR #44's exact-head Actions run must pass before merge.

**Local verification limitation:** the authoring container could not resolve
`github.com` and did not have the optional `mcp` package installed. No local test
pass is claimed. Check the exact latest PR head rather than an earlier run.

## Known limits / not claimed

- Recovery is reactive to a failed MCP call/list operation or a dispatched-call timeout.
  It does not independently detect an idle transport loss with a heartbeat.
- No credential refresh/OAuth recovery is added.
- No operator-controlled server trust posture is added. MCP annotations and existing
  `autoApprove` semantics are otherwise unchanged.
- A server-side operation may continue after the client times out or disconnects.
  **Outcome unknown is not rollback.** Do not repeat a write until external state has
  been inspected.
- Fake stdio tests do not qualify remote HTTP behavior against a live third-party MCP
  service.
- Reconnection does not imply availability, correctness or idempotency of the external
  server.

## Ordered next steps

1. Inspect PR #44's latest exact-head pytest logs, especially the three tests in
   `tests/test_connectors.py`. Fix any SDK/version or subprocess-cleanup issue.
2. Run the full CI suite and inspect all required checks. Do not merge while any required
   check is in progress, skipped unexpectedly or failing.
3. Add explicit MCP server trust posture as a separate change: unknown defaults to ask;
   untrusted ignores `readOnlyHint`; disabled servers are not exposed; trust must be
   operator-controlled and separate from `autoApprove`.
4. Add BM25 deferred MCP tool discovery only alongside the tool-use benchmark in PR #40
   (or its merged equivalent), preserving original tool identity and the existing
   permission/approval path.
5. Investigate FTS5 conversation recall as a separate feature. Keep saved chat JSON
   authoritative and treat the search index as rebuildable derived data.
6. Consider an idle heartbeat only if tests establish that the MCP SDK's transport
   liveness is not otherwise surfaced. Avoid extra periodic traffic without evidence.
