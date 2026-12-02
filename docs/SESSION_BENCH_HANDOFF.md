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

- PR [#12](https://github.com/HelaFaye/OmniCortex/pull/12) is open and mergeable on `feat/session-aware-serving-bench`.
- The earlier pytest regressions are fixed in `d9ec7bae239be950d73e01f56c850e421fa00b96`: the cache-RAM assertion accepts the server's `-cram` or `--cache-ram` spelling, and auxiliary traffic is tested separately so the A/B/A comparator retains strict settings equality.
- Regression fixes passed [CI run 46900549551](https://github.com/HelaFaye/OmniCortex/actions/runs/46900549551). Exact snapshot support passed [CI run 46904788442](https://github.com/HelaFaye/OmniCortex/actions/runs/46904788442) (842 passed, 33 skipped, 6 warnings).
- Bounded repeated-resume CI passed on code head 11332db73e30a511fc4e425e31a5e86e41640fd8 in [run 46916344427](https://github.com/HelaFaye/OmniCortex/actions/runs/46916344427): **843 passed, 33 skipped, 6 warnings**; generic llama.cpp integration passed and the 45,413-byte synthetic results artifact uploaded successfully.
- The artifact verified eight one-request slices for each solo arm and switch, four two-request slices for concurrent, eight unique scored requests per run, 4/4 concurrent batches, matching preload/restore run identities, and passing A/B/A token parity.
- Exact snapshot support is now implemented in `scripts/session_bench.py` behind `--snapshot-resume`. It asks the server to save each pinned session slot after a successful turn, validates the returned slot/token/byte/timing data and on-disk file, hashes it, atomically promotes it, then commits a request event referencing it.
- Restart in exact mode verifies the previous committed turn's snapshot association, run identity, basename/path, byte count and SHA-256 before calling `POST /slots/{slot_id}?action=restore`; the response slot, filename, restored token count, byte count and restore timing are checked. Missing or corrupt snapshots fail closed.
- Legacy `--resume` without `--snapshot-resume` remains available as an explicitly degraded transcript-replay mode (`mode=transcript_replay`, `degraded=true`). Snapshot mode is part of run identity and must be enabled consistently from the first run through every resume.
- Fake-server tests now exercise save/restore, per-turn checkpoint metadata, exact resume, corruption rejection and inference-only batch timing. The CI lane now repeats clean pause/restart/resume for all scenarios and a sliced solo A/B/A comparison. The fake server stores synthetic JSON state; it does not prove real llama.cpp KV/checkpoint/draft serialization.
- The pinned mx-llama.cpp source at [`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`](https://github.com/mxxm-t/mx-llama.cpp/tree/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08) has been inspected: its slot file includes prompt tokens/target KV and supported context-checkpoint and draft/speculative state. A build/run against that exact revision and an MI50 restore qualification remain outstanding.
- Snapshot save/restore timings and byte/token counts are retained separately. Concurrent-batch `wall_s` is the envelope of request inference monotonic start/end timestamps, not worker lifetime, so snapshot saves are excluded from inference throughput.
- `--max-new-requests N` performs a clean pause; the summary records `slice.paused=true` and returns success only for a resumable incomplete run. Concurrent mode pauses after a complete cohort/batch.
- Each server/model startup has a unique preload event (including failed starts) with model/server hashes, run identity and elapsed time. Each physical restore has a unique timed event with snapshot identity, bytes and tokens. Summary totals keep these events separate from scored inference and state the no-double-counting note.
- Report-level idempotent import/deduplication, pooled throughput, sample-count-weighted averages and weighted/unweighted restore-time means remain to be implemented.

### CI and branch discipline

CI is commit-specific. The hardening head passed [run 46916344427](https://github.com/HelaFaye/OmniCortex/actions/runs/46916344427): pytest 843 passed, 33 skipped, 6 warnings; generic llama.cpp integration passed; the synthetic artifact uploaded. This verifies the fake-server resume state machine and preload identity accounting, not real slot serialization on the pinned mx binary or MI50. Do not merge PR #12 until the pinned engine and hardware gates are met.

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

**Implemented in the current PR branch; fake-server-tested, but not yet validated against the pinned engine binary.**

The current `--snapshot-resume` path commits one immutable snapshot per successful session turn:

1. A pinned session request completes; its inference timestamps are captured before snapshot maintenance begins.
2. The harness requests `action=save` using a unique temporary basename in the run's private `slot-snapshots/` directory.
3. It checks the returned slot/filename, positive token and byte counts, save timing, regular-file status and exact file size; it then computes SHA-256.
4. It sets the file to `0600`, atomically renames it to an immutable `.slot` name, and syncs the containing directory.
5. It appends the successful request event with snapshot ID, SHA-256, bytes, tokens, save duration, session/slot/turn, prompt hash and run-identity hash. The successful request event is the commit point.

An orphan snapshot without a committed successful request event is ignored. On restart the harness selects the snapshot referenced by the last successful turn for that session, verifies session/slot/turn/run identity and safe filename/path, then verifies file size and SHA-256 before restore. The server restore response must match the requested slot and filename and the saved byte/token counts. Exact mode never silently falls back to transcript replay.

The run identity includes snapshot mode, model/workload/harness/host/server identity and benchmark settings. `--snapshot-resume` must therefore be present for the initial run and every resume invocation. A legacy `--resume` without it remains explicitly marked as degraded transcript replay.

### Crash consistency and concurrent batches

- The append-only request event ledger remains the source of truth; snapshot files are recovery state referenced by committed events.
- If the process stops before snapshot commit and successful request append, that response is not scored; the next invocation resumes from the previous committed snapshot.
- Snapshot filenames are unique, file data is stored under a `0700` directory with `0600` files, and filenames are validated before restore.
- Concurrent requests save their own pinned slot after the individual response completes. Batch inference span is computed from the earliest request inference start to the latest request inference end; post-inference snapshot saves are excluded.
- Snapshot save and restore duration, bytes and tokens are kept in separate summary accounting. Full server/model preload accounting remains part of Workstream 3.

### Remaining engine-level verification

The fake server persists synthetic JSON state and confirms the harness contract only. Still required: build the exact pinned mx-llama.cpp revision, run a real save/restart/restore parity test, verify context-checkpoint/draft state on that build, then repeat on the actual MI50 server. Test missing/truncated files, wrong session/slot/identity, each crash boundary, and independent per-session checkpoint progress before calling this workstream complete.

## Workstream 2 — CI that repeatedly resumes each bench until complete

**Status: implemented and CI-verified against the deterministic fake server.** `--max-new-requests N` pauses cleanly after N newly committed session requests (concurrent stops at whole-cohort boundaries). The existing `.github/workflows/tests.yml` pytest job repeats fresh harness/server invocations with `--resume` until complete for `solo`, `switch` and `concurrent`, plus a full sliced solo A/B/A comparison. It has a 16-invocation test cap, a 40-minute job timeout, no-duplicate and run-identity assertions, and uploads synthetic run artifacts for 14 days. Run 46916344427 passed. This is not a hardware benchmark.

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

**Status: partial.** Every server/model startup (including failures) now has a unique preload event with model/server/run identity and duration; every physical slot restore has a unique event with snapshot identity, bytes/tokens, timing and status. Summary totals and the no-double-counting statement are present. Report-level deduplication across imported ledgers, pooled rates, sample-count-weighted means, and weighted/unweighted restore-time averages remain outstanding. Treat every preload operation as a first-class event. At minimum distinguish:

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

## Suggested next execution sequence

1. Implement idempotent report aggregation by unique scored-request and physical-preload event IDs; use pooled throughput, sample-count-weighted means, and weighted/unweighted restore-time averages.
2. Add crash-boundary tests (response before snapshot, snapshot promotion before event append, committed event after snapshot), one-sided concurrent interruption, missing/truncated snapshots and wrong-identity/session/slot rejection.
3. Build and test the pinned mx-llama.cpp revision on CPU; verify real save/restart/restore and output parity against uninterrupted execution.
4. Run a separate MI50 hardware save/restart/restore, session-isolation and performance qualification with exact server/model identity recorded.
5. Only after these gates pass, run target-workload performance experiments and decide whether multi-slot serving should be enabled by default.
