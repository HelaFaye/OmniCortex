# Engineering handoff: exact session snapshots and resumable benchmark CI

**Date:** 2026-12-02  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Working branch:** `feat/session-aware-serving-bench`  
**Pull request:** [#12 — Add persistent-session and batched-decode benchmark](https://github.com/HelaFaye/OmniCortex/pull/12)  
**Roadmap:** [Phase 6: serving](ROADMAP.md#phase-6-serving)

## Objective

Continue the session-aware serving benchmark from its current fake-server-tested foundation. The next milestone is to make interruption recovery exact and auditable, then prove it in CI by repeatedly running each benchmark in bounded slices until it is complete. Keep all preload operations visible in the event ledger and report correctly pooled/weighted measurements without folding preload time into per-request latency or counting the same preload more than once.

Do not promote multi-slot serving based on aggregate throughput alone. Session isolation, cache correctness, output parity, fairness, latency regression and memory headroom remain acceptance gates.

## Current repository state

- PR #12 is open and mergeable. The branch already contains `scripts/session_bench.py`, the two-session synthetic workload, offline fake-server tests, and `docs/SESSION_BENCH.md`.
- The harness has `solo`, `switch` and `concurrent` modes; pinned slot IDs; server-side template rendering; token-ID and semantic checks; JSONL events; run identity checks; torn-tail recovery; and A/B/A comparison.
- The cache-isolation hardening defaults to a disabled shared RAM cache (`--cache-ram-mib 0`), disabled idle-slot snapshots (`--cache-idle-slots off`), and no unpinned auxiliary requests (`--aux-every 0`). Same-slot request-level prompt/KV reuse remains enabled.
- The current `--resume` path is **not a precise KV snapshot restore**. It reconstructs each session transcript from successful request events and issues a zero-token prefill (`n_predict=0`, `cache_prompt=false`) for the next pending prompt. A restore event is recorded, but the KV state is recomputed after a server restart.
- The current restore event records prompt hash/length, slot ID, token counters and timestamp, but does not yet provide a durable snapshot identity, snapshot-file integrity check, or full preload timing ledger.
- The default synthetic workload is a correctness smoke test, not a representative serving/performance workload.

### CI state and immediate repair

The last completed workflow checked during this handoff was run [46891210303](https://github.com/HelaFaye/OmniCortex/actions/runs/46891210303), on commit `9a9e4812dbaa93e340ca9204495fac94a303244a`:

| Job | Result | Detail |
|---|---|---|
| `pytest` | **failed** | 2 failed, 838 passed, 33 skipped |
| `llama.cpp integration` | **passed** | cett-dump build and integration tests passed |

The two failures are test-fixture issues introduced with the cache-isolation change:

1. `test_solo_switch_ab_a_correctness_cache_and_resume` assumes the fake server command uses `--cache-ram`. The fake server advertises both spellings, and the harness correctly chooses the preferred short spelling `-cram`. Make the assertion accept either supported spelling and check that its following value is `0`.
2. `test_concurrent_requests_use_distinct_slots_and_record_batches` sets `--aux-every 1` only for B, then attempts an A/B/A comparison. The comparator correctly rejects the settings mismatch. Either set `--aux-every 1` for both solo A arms too, or test unpinned auxiliary traffic independently and compare the normal zero-auxiliary A/B/A series.

Fix these first, rerun the full test workflow, and verify both jobs pass before stacking the snapshot-resume implementation on top. The previous CI run [46887778613](https://github.com/HelaFaye/OmniCortex/actions/runs/46887778613) passed on the pre-isolation-hardening head; it does not validate the current head.

## Workstream 1 — precise per-slot snapshot resume

### Use the pinned fork's slot save/restore API

The public mx-llama.cpp revision already inspected for the harness,
[`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`](https://github.com/mxxm-t/mx-llama.cpp/tree/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08),
implements server slot snapshots:

- CLI option `--slot-save-path PATH` enables the endpoint and requires an existing directory.
- The server registers `POST /slots/:id_slot`.
- Use query `action=save` or `action=restore`; the JSON request body contains `{"filename":"..." }`.
- Save responses report `id_slot`, `filename`, `n_saved`, `n_written` and `timings.save_ms`.
- Restore responses report `id_slot`, `filename`, `n_restored`, `n_read` and `timings.restore_ms`.
- The pinned fork serializes prompt tokens and target KV state, and appends supported context-checkpoint and speculative/draft state. Restore validates that restored tokens fit the slot context and that the token state is valid.

Useful pinned source locations:

- [CLI option `--slot-save-path`](https://github.com/mxxm-t/mx-llama.cpp/blob/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08/common/arg.cpp)
- [Slot save/restore implementation](https://github.com/mxxm-t/mx-llama.cpp/blob/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08/tools/server/server-context.cpp)
- [HTTP route registration](https://github.com/mxxm-t/mx-llama.cpp/blob/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08/tools/server/server.cpp)

Do not silently assume every installed mx build has this API. Probe the binary and verify a real save/restore cycle against the exact local server before enabling snapshot mode. If unsupported, fail closed with a useful error; retain transcript-replay restore only as an explicitly named fallback/degraded mode, not as “exact snapshot resume”.

### Snapshot lifecycle and commit ordering

Implement one durable snapshot per session at each successful turn boundary (or a documented configurable checkpoint cadence, with the default being every turn):

1. A request completes and its result is available in memory.
2. Save the affected slot to a unique temporary snapshot filename through the server API. For concurrent mode, save each completed session slot independently after the concurrent response timings have been captured.
3. Verify the server response identifies the requested slot and reports the expected token count. Verify the file exists, has a plausible nonzero size, and calculate its SHA-256.
4. Atomically promote the completed temporary file to its immutable snapshot filename (same filesystem), then persist snapshot metadata.
5. Append/commit the successful request event with a reference to that exact snapshot ID and hash. Only then is that turn considered committed for resume.

This ordering is important. If a process dies before the successful request event is committed, an orphan snapshot must not cause the turn to be skipped. If the event is committed, its referenced snapshot must already be present and verified. Preserve previous snapshots until the newer snapshot and matching event are committed; do not overwrite the only recoverable checkpoint in place.

On restart:

- Validate run identity and snapshot metadata before starting any restore.
- For each session, locate the latest committed snapshot referenced by a successful request event.
- Verify snapshot hash, byte count, session/slot association and expected model/server/workload/settings identity.
- Restore directly into that session's pinned slot using the snapshot API. Check returned slot ID and restored token count.
- Continue at the next uncommitted turn. Do not replay the transcript with a zero-token prefill when a valid exact snapshot is available.
- If a snapshot is missing, corrupt, incompatible, or restores into the wrong slot, fail closed (or enter an explicit, separately reported replay fallback). Never silently label transcript replay as snapshot restore.
- A session with no committed turn has no slot snapshot to restore; start it normally.

Bind snapshots to at least: run identity hash; model SHA-256; server binary SHA-256 and version; harness/protocol version; workload SHA-256; rendered-prompt hash at checkpoint; session ID; slot ID; completed turn index; context size; K/V cache types; relevant KV-unified/cache flags; LoRA/draft/speculative configuration if present; snapshot file SHA-256, size and returned token count. Reject mismatches rather than attempting a risky restore.

Keep the snapshot directory private (directory mode `0700`, files mode `0600`), never upload real prompt/KV snapshots as public CI artifacts, use strict server-validated filenames with no path traversal, and keep snapshot retention bounded by a documented policy. A snapshot contains private conversation state even though it is not human-readable.

### Crash consistency and concurrent batches

- The event ledger is the source of truth for completed requests; snapshots are recovery state referenced by committed events.
- Preserve append-only events and existing torn-tail recovery. Validate malformed interior records and hash mismatches strictly.
- A crash after the model response but before snapshot+event commit means that request is retried from the previous committed slot state; the uncommitted result is not scored.
- In concurrent mode, each slot can have a committed snapshot independently. A two-session batch counts as a completed aggregate batch only when both matching requests are committed and the batch event records both. A resumed one-sided batch is not retroactively counted as a full concurrent batch.
- A save/restore operation is maintenance overhead, not part of the model's request TTFT/decode timing. Capture inference request timing before snapshot serialization begins.

## Workstream 2 — CI that repeatedly resumes each bench until complete

Add a dedicated CI workflow or job (suggested name: `session-bench-resume`) that exercises the real resume state machine, not just the happy path in one uninterrupted process.

### Hosted deterministic CI lane

Use the deterministic fake server and a small synthetic fixture model/workload. Extend the fake server with the same slot save/restore route and state validation contract as the pinned mx server. The test lane should:

- Cover `solo`, `switch` and `concurrent` workloads; include at least one complete A/B/A comparison.
- Force a controlled interruption after a small bounded amount of work (for example, one committed request/turn), terminate the benchmark process/server, then invoke the same benchmark again with `--resume`.
- Repeat the invocation/restart cycle until that bench's manifest/summary reports `complete=true`.
- Keep the same output directory and snapshot directory across iterations. Check that model/workload/server/harness/settings identity is unchanged.
- Enforce both a maximum number of resume attempts and a hard job timeout. An infinite retry loop is not acceptable; exhausted retries must fail the job and preserve diagnostic artifacts.
- Assert that committed requests are never executed/scored twice, every resumed session uses the latest committed snapshot, invalid/corrupt snapshots are rejected, every expected request finishes, and concurrent aggregate coverage counts only complete paired batches.
- Run report aggregation over the fully resumed result, not a fresh result that bypasses the resume path.

The benchmark CLI may need a test-only or general bounded-slice option (for example, stop after N newly committed requests) so CI can deterministically force process restarts. It must stop cleanly, persist its state, and distinguish “paused/incomplete but resumable” from an actual request failure.

A useful job structure is a matrix over the bench scenarios with a bounded loop inside each matrix leg: invoke one slice, inspect the machine-readable summary/exit status, resume the same output directory while incomplete, then assert completion. Do not make CI rerun an entire model load and all earlier requests from scratch.

### Hardware lane

The hosted fake-server job proves resumability and accounting; it does not qualify gfx906. Once a self-hosted runner with the MI50/mx build is registered, add a separately gated/manual hardware workflow using a dedicated runner label and a configured local GGUF path. Do not put a 32 GB model or ROCm dependency on the generic Ubuntu runner, and do not claim the hosted lane is an MI50 test. Keep real snapshot files, server logs and model paths private; upload only sanitized summaries unless explicit storage policy permits more.

## Workstream 3 — preload ledger and weighted report accounting

Treat every preload operation as a first-class event. At minimum distinguish:

1. **Server/model preload:** each server process start and time-to-ready/model-load interval.
2. **Slot snapshot preload:** each restore of one session's saved slot state after a server restart.

For every preload event, retain a unique immutable ID and record: invocation/attempt ID; run ID; preload kind; session and slot if applicable; referenced snapshot ID and SHA-256; bytes read; restored token count; start/end timestamps; elapsed milliseconds; return status; server/model identity; and any error. Persist both successful and failed attempts. A repeated real restore after a server restart is a new physical preload attempt and must remain visible; replaying/re-emitting the same ledger event during aggregation must not count it twice.

Use explicit event IDs/idempotent aggregation so repeated CI invocations can safely rebuild the report from the append-only ledger. Do not deduplicate different physical preload attempts merely because they refer to the same snapshot; instead deduplicate duplicate event ingestion by the unique event ID.

### Metric calculation rules

- Keep **scored inference measurements** separate from preload and snapshot save/restore overhead.
- Never add preload duration to each resumed request's TTFT, prompt time, decode time or concurrent-batch span.
- When combining partial/resumed benchmark output, merge successful scored requests by stable request/event ID and include each committed scored request exactly once.
- Do not take an unweighted average of per-invocation averages. For an arithmetic mean over request observations, use a sample-count-weighted mean: `sum(sample_mean_i * sample_count_i) / sum(sample_count_i)`.
- For throughput, use pooled totals rather than averaging rates: `sum(generated_tokens) / sum(measured_decode_seconds)`; prompt throughput similarly uses total newly processed prompt tokens divided by total prompt-processing seconds. For a latency distribution, preserve the individual observations and calculate the reported median/percentiles from the merged observations rather than averaging medians.
- Count each unique preload event once in a separate overhead ledger. Report total server/model preload milliseconds, total successful snapshot-restore milliseconds, failed preload attempts, preload count, total bytes and tokens restored, and a clearly labelled weighted mean restore time (weight by restored token count; also show the unweighted per-restore mean so the weighting is transparent).
- If a single operational end-to-end figure is reported, define it explicitly: scored inference time plus each actual server/model preload and each actual slot restore once. Do not label that figure as model latency or decode throughput.

### Required report additions

Add a dedicated **Preload and resume accounting** section to `summary.json` and the human-readable report (and to `comparison.json` where relevant), containing:

- number of server/model preload attempts and successful starts;
- number of snapshot restore attempts/successes/failures;
- total snapshot bytes and restored tokens;
- total server/model preload time and total snapshot restore time;
- weighted mean restore time (weighted by restored tokens) and unweighted mean restore time;
- number of unique committed scored requests and deduplicated/replayed event IDs;
- number of resumes/restarts and whether the bench completed within the CI retry budget;
- an explicit note: **preload time is reported separately and is not counted again in per-request or per-batch performance metrics**.

The report must make clear whether results are a complete run, a resumed run, or a degraded transcript-replay fallback. Preload overhead should remain visible even though it is excluded from inference performance metrics.

## Tests and acceptance criteria

Add deterministic tests for:

- snapshot save then restore yields the same slot prompt/token count and output parity as an uninterrupted run;
- resume after interruption at every commit boundary (response before save, save before event append, event append after snapshot commit);
- a two-session run where only one slot has a newer committed snapshot;
- corrupted, truncated, missing and wrong-session/wrong-slot snapshots;
- model/server/workload/context/cache/harness identity mismatch;
- repeated CI slices do not duplicate scored request IDs, snapshot records or preload accounting;
- server/model and slot restore preloads are each recorded; failed attempts remain visible;
- weighted arithmetic means use sample counts correctly; throughput is pooled from totals; percentiles are recomputed from raw observations;
- preload time does not alter TTFT, per-request decode TPS or concurrent batch TPS;
- CI stops on completion, fails on retry-budget exhaustion, and preserves artifacts on failure.

Before closing this workstream:

1. Current PR CI is green on the latest commit.
2. Fake-server repeated-resume CI completes all scenarios and A/B/A without duplicate scoring.
3. Pinned mx-llama.cpp slot save/restore passes an integration test against the exact server revision.
4. A manual MI50 run proves correct save/restore on the actual local build; record exact server SHA/version and model identity.
5. Session isolation and output parity pass on restored snapshots.
6. Reports include the preload ledger/weighted metrics and explicit no-double-counting note.
7. Only then proceed to target-workload performance runs and decide whether multi-slot serving should be enabled by default.

## Suggested first execution sequence

1. Fix the two pytest regressions listed above and get CI green.
2. Implement and test the fake server's slot snapshot API plus append-only snapshot/preload ledger.
3. Implement the real mx slot save/restore adapter with `--slot-save-path` and strict startup probing.
4. Add deterministic bounded-slice/resume controls and the repeated-resume CI job.
5. Add pooled/weighted aggregation and report notes.
6. Run the pinned mx CPU integration test, then the MI50 hardware qualification; do not conflate the two.

