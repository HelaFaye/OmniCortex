# Engineering handoff: exact snapshots, bounded resume and pooled reporting

**Date:** 2026-12-02  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Working branch:** `feat/session-aware-serving-bench`  
**Pull request:** [#12 — Add persistent-session and batched-decode benchmark](https://github.com/HelaFaye/OmniCortex/pull/12)  
**Roadmap:** [Phase 6: serving](ROADMAP.md#phase-6-serving)

## Objective

Continue the session-aware serving benchmark from its fake-server-tested foundation. Exact snapshot resume and bounded repeated-resume CI are implemented. The pooled/weighted reporting implementation is now on the PR branch and has focused deterministic tests; the next immediate gate is current-head CI. Then qualify the actual pinned mx-llama.cpp save/restart/restore API on CPU and repeat on MI50 hardware. Keep preload operations visible and separate from inference metrics.

Do not promote multi-slot serving based on aggregate throughput alone. Session isolation, cache correctness, output parity, fairness, latency regression and memory headroom remain acceptance gates.

## Current repository state

- PR [#12](https://github.com/HelaFaye/OmniCortex/pull/12) remains open on `feat/session-aware-serving-bench`. The current branch is not mergeable against `main`: both branches add different root `AGENTS.md` files, and `main` has advanced four commits from the PR's merge base. Do not overwrite the branch-specific session-benchmark guidance while resolving that add/add conflict.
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
- Pooled reporting is implemented in `scripts/session_bench.py`: each run writes `summary.md`, and `report --run ... --out ...` produces `report.json`/`report.md` from one or more ledgers with identical `identity_sha256`. Event deduplication is run-scoped; request attempts retain their attempt number; conflicting duplicate records fail closed.
- Pooled decode and prompt throughput use summed token counts divided by summed measured inference durations. Request means/medians are recomputed from the raw deduplicated observations. Restore wall-time means are reported both unweighted and weighted by restored token count; the server's engine-reported `restore_ms` is a separate metric.
- Failed server/model startup now retains its preload event and writes an incomplete summary, making failure overhead available to the report importer.
- Reporting code and tests were added in commits `f7ad96b`, `f17f606`, `80374cb`, `0f49ed8`, `337fb2d`, and `20ec11b`; guide update: `220e40d`. These commits do not yet have an observed current-head CI result. Do not describe the new reporting code as CI-passed until the PR-head run completes.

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

**Status: implementation added; current-head CI verification pending.** The raw ledger has unique event IDs for each server/model start and each physical restore. New runs also carry a stable manifest-level \`run_id\`; every appended event records it. The report importer scopes event identity by run so it can distinguish duplicate ingestion from separate physical attempts.

### Identity and import rules

- Import a run directory containing \`manifest.json\`, \`events.jsonl\` and \`summary.json\`.
- All input manifests must have the same \`identity_sha256\`. This prevents combining different model, workload, server binary, harness, host or benchmark settings.
- Deduplicate identical records by \`(run_id, type, event_id, attempt)\` for request attempts and \`(run_id, type, event_id)\` for unique physical preload/restore events.
- A failed request attempt and a later successful attempt are distinct ledger records; score only the latest attempt for that logical request ID. Preserve failures in the report.
- A repeated import of the same physical preload event counts once. A second server start or restore is a distinct event even if a local event label or snapshot ID is repeated in another run.
- Ignore byte-identical duplicate records and count them. If the same run-scoped event identity carries different content, fail closed rather than picking one arbitrarily.
- Failed server/model starts must have an incomplete \`summary.json\` and \`summary.md\` as well as their failed preload event; otherwise the ledger cannot participate in report aggregation. This failure-summary path is implemented and has a regression test.

### Metric calculation rules

- Keep scored inference measurements separate from startup and snapshot-restore overhead.
- Decode throughput is \`sum(generated_tokens) / sum(measured_decode_seconds)\`; prompt throughput is \`sum(newly_processed_prompt_tokens) / sum(measured_prompt_seconds)\`. Do not average per-request TPS or per-slice TPS.
- Arithmetic request means and medians are calculated from the merged raw observations, with their sample counts. Do not average segment means or medians.
- Concurrent aggregate throughput is calculated from the sum of complete-batch generated tokens divided by the sum of their measured inference wall spans. Partial/uneven batches are excluded.
- Report total server/model preload attempts, successes, failures and elapsed time.
- Report all restore attempts/successes/failures, exact-snapshot counts separately from transcript-replay counts, snapshot bytes/tokens saved/restored, and restore elapsed time.
- Report the **token-weighted mean** restore elapsed time (\`sum(restore_elapsed_ms * restored_tokens) / sum(restored_tokens)\`) alongside the **unweighted mean**. Also retain the engine-reported \`restore_ms\` separately from client-observed wall elapsed time.
- Report unique scored requests, duplicate/replayed event records, unique physical preload/restore event counts, resume invocation count and CI retry-budget state when a \`slice-controller.json\` is supplied.
- Include the exact note: **preload time is reported separately and is not counted again in per-request or per-batch performance metrics**.
- Do not produce an end-to-end latency or throughput figure by silently adding startup/restore overhead. If one is ever added, define its numerator/denominator and event-inclusion rules explicitly.

### Output and command

A single run writes \`summary.json\` and \`summary.md\`. An A/B/A comparison adds a separate \`preload_and_resume_accounting\` object for A1, B and A2 in \`comparison.json\`.

Aggregate one or more runs of the same exact benchmark identity:

\`\`\`bash
python scripts/session_bench.py report \\
  --run runs/session/switch-a \\
  --run runs/session/switch-b \\
  --out reports/session-switch
\`\`\`

The command writes \`report.json\` and \`report.md\`. The report states completeness, run count, snapshot resume modes, pooled inference metrics, preload/restore overhead and deduplication counts. It does not average already-aggregated summary numbers.

### Tests and acceptance criteria

The deterministic suite now covers:
- pooled decode/prompt throughput from token and duration totals;
- sample-count means across uneven run sizes;
- token-weighted and unweighted snapshot-restore wall-time means;
- run-scoped duplicate handling when the same ledger is imported more than once;
- independent physical runs with colliding local event labels remaining distinct;
- failed conflicting duplicates rejected rather than silently selected;
- failed server startup remaining importable with a failed preload record;
- report CLI argument parsing and human-readable report generation.

Additional percentile metrics beyond the currently emitted mean/median can be added from the same raw observation set; no percentile is derived by averaging prior summaries.

**Current verification boundary:** the latest previously passing CI is [run 46916344427](https://github.com/HelaFaye/OmniCortex/actions/runs/46916344427), on code head \`11332db73e30a511fc4e425e31a5e86e41640fd8\`. That run predates the pooled-reporting commits listed above. No current-head CI result for the report implementation has been observed yet. The exact pinned mx-llama.cpp CPU snapshot integration and manual MI50 hardware run are also still outstanding.

### Remaining acceptance gates and execution sequence

1. Obtain a green full pytest run and generic llama.cpp integration on the current PR head; inspect the new test results and uploaded artifacts.
2. Resolve the root \`AGENTS.md\` add/add conflict without losing either main's shared rules or this branch's focused serving guidance. Keep branch-specific instructions in the narrowest appropriate file.
3. Build the pinned mx-llama.cpp revision \`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08\` on CPU and run an actual save/stop/restart/restore cycle. Compare uninterrupted and restored token IDs, restored token counts and session isolation.
4. Run a separate MI50 hardware save/restart/restore and isolation qualification; record exact server executable SHA/version, model hash, GPU/runtime, command line and output parity.
5. Only after those gates pass, use repeated target-workload A/B/A measurements to assess multi-slot performance, fairness, memory headroom and whether the configuration should remain opt-in or be promoted.

PR #12 remains open. Fake-server CI and host-side reporting tests do not establish real KV serialization, MI50 correctness, or production readiness.
