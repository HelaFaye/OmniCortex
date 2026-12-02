# Engineering handoff: exact snapshots, bounded resume and pooled reporting

**Date:** 2026-12-02  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Working branch:** `feat/session-aware-serving-bench`  
**Pull request:** [#12 — Add persistent-session and batched-decode benchmark](https://github.com/HelaFaye/OmniCortex/pull/12)  
**Branch head checked before this handoff update:** `54b1d50b1f9f1b870f60043f57c713ad617f9f93`  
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
- Pooled reporting is implemented in `scripts/session_bench.py`: each run writes `summary.md`; `report --run ... --out ...` writes `report.json`/`report.md` for one or more ledgers with identical `identity_sha256`. The importer verifies each manifest's `identity_sha256` against its canonical `identity` object, deduplicates by run-scoped event identity, preserves request retry attempts, ignores byte-identical re-imports, and fails closed on conflicting duplicates or mismatched benchmark identities. Auxiliary traffic is accounted separately and does not inflate duplicate scored-request counts.
- Pooled per-request decode and prompt rates use summed token counts divided by summed per-request measured durations. In `concurrent` mode these are per-request activity rates, not server aggregate rates; complete-batch aggregate throughput is reported separately from batch tokens and batch wall spans. Request means/medians are recomputed from raw deduplicated observations.
- Restore accounting reports all restore attempts, exact-snapshot and transcript-replay subsets, saved/restored bytes and tokens, client-observed wall time, engine-reported `restore_ms`, and token-weighted plus unweighted exact-restore means. The human-readable report includes resume count and retry-budget completion when a slice-controller record exists.
- Failed server/model startup retains its failed preload event and writes an incomplete `summary.json` and `summary.md`, so startup failures remain importable and are not silently lost.
- The repeated-resume test now runs the actual report importer twice over each fully resumed `solo`, `switch`, and `concurrent` result, checking idempotent deduplication, unique request/preload counts, resume invocation count, retry-budget status and Markdown output. Additional tests cover unequal sample counts, pooled rates, weighted restore time, colliding event labels across independent runs, identity mismatch, conflicting duplicate records, manifest identity-hash integrity, scored-only duplicate counts excluding auxiliary traffic, failed startup, and old/mixed/current preload-event formats.
- Recent implementation commits include script changes `21a0d7cdbf9e01f1a52f80368b675a85699c7443`, `a0ff09597a11ee4b632c7ab34fe92e95905d36a0`, `157ee1243cb03221611c90af71bd0abb0982e12d`, `702ae63e192332b98f1e43da03887e9334951387`, and the importer-integrity fix `2f8bc5c90f9fcb224082f10b9171cd9b2fe76e3e`; recent regression tests are `647600561ffdbe25fe7e848bd5141c2aee25ae5a`, `8d061e169524932b54a1b2ec80102a6353e9c813`, `50c9835fb41d29adb3b0d21ecf74d5a78ba1b347`, `5b6d52bba514db7e74fe0014e2f1e1b9a8274282`, and `44a4f8e0f2e5794e4f8d9335a379684811aba787`. The guide was clarified in `c1a4373d5364d79add9db14a9d620ef2ebc54bed`.
- No workflow run or commit status is visible for the pooled-reporting commits. The last passing CI remains run [46916344427](https://github.com/HelaFaye/OmniCortex/actions/runs/46916344427), on earlier code head `11332db73e30a511fc4e425e31a5e86e41640fd8`; it does not verify the current report implementation. Do not describe the new implementation as CI-passed until the current PR head has a green run.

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

**Status: implementation added; current-head CI verification pending.** Run manifests now have a stable `run_id`; every appended event carries that ID. Imported physical attempts are counted once per run-scoped event identity, while separate process starts and restores remain separate events.

### Import and deduplication rules

- Import directories containing `manifest.json`, `events.jsonl` and `summary.json`.
- All manifests in one aggregate report must have the same `identity_sha256`. This prevents pooling different model, workload, server binary, harness, host or settings.
- Deduplicate request attempts by `(run_id, type, event_id, attempt)`; deduplicate unique physical preload/restore events by `(run_id, type, event_id)`.
- A failed request attempt and its later retry remain distinct records. The latest attempt determines whether that logical request is scored; failed attempts remain visible in failure accounting.
- Re-importing the same ledger is idempotent. A second physical start or restore is counted separately even if its local event label collides with an event in another run.
- Byte-identical duplicate event records are ignored and counted. Conflicting content for the same run-scoped event identity fails closed.
- Failed server/model starts must remain importable. The harness now writes an incomplete summary and human-readable summary alongside the failed preload event.

### Metric calculation rules

- Keep scored inference measurements separate from startup and snapshot-restore overhead.
- Pooled per-request decode rate is `sum(generated_tokens) / sum(per_request_decode_seconds)`; pooled per-request prompt rate is `sum(newly_processed_prompt_tokens) / sum(per_request_prompt_seconds)`. Do not average per-request TPS or per-slice TPS.
- In `concurrent` mode, those pooled rates describe per-request activity, not system aggregate throughput. System aggregate throughput is calculated separately as total generated tokens across complete batches divided by the sum of complete-batch inference wall spans. Partial or uneven batches are excluded.
- Arithmetic request means and medians are calculated from deduplicated raw observations, with sample counts. Never average segment means or medians.
- Report server/model preload attempts, successes, failures and total elapsed time separately from inference metrics.
- Report all restore attempts/successes/failures, and exact-snapshot versus transcript-replay subsets. Include snapshot bytes/tokens saved and restored.
- Report token-weighted restore elapsed mean (`sum(restore_elapsed_ms * restored_tokens) / sum(restored_tokens)`) alongside the unweighted mean. The elapsed metric is client-observed wall time; engine-reported `restore_ms` is shown separately.
- Report unique scored requests, duplicate/replayed event records, run-scoped unique physical event counts, resume count and retry-budget state where `slice-controller.json` is available.
- Include the exact note: **Preload time is reported separately and is not counted again in per-request or per-batch performance metrics.**
- Do not silently add preload/restore time into inference latency or throughput. If an end-to-end metric is later introduced, define its event inclusion and numerator/denominator explicitly.

### Output and command

Each run writes `summary.json` and `summary.md`. The A/B/A comparator includes separate preload/resume accounting for A1, candidate B and A2 in `comparison.json`.

Aggregate repeated imports or independent runs of the exact same identity:

```bash
python scripts/session_bench.py report --run runs/session/switch-a --run runs/session/switch-b --out reports/session-switch
```

The command writes `report.json` and `report.md`; it does not average already-aggregated segment summaries. The report states completeness, run count, snapshot-resume modes, pooled inference metrics, preload/restore accounting and deduplication counts.

### Deterministic tests and acceptance criteria

The focused suite covers:
- pooled per-request decode/prompt rates from token/time totals, plus pooled concurrent aggregate throughput from complete batch wall spans;
- arithmetic means and medians from raw observations with uneven sample counts;
- token-weighted and unweighted snapshot-restore wall-time means;
- duplicate ledger ingestion without double-counting requests or physical events;
- independent runs with colliding local event labels remaining separate;
- mismatched identities and conflicting duplicate events rejected;
- failed server startup retained as an importable failed preload;
- legacy, mixed-format and current preload resume counting;
- repeated report generation after each fully resumed `solo`, `switch` and `concurrent` CI scenario, including retry-budget and Markdown output checks.

Only mean and median request latency are currently reported. Additional percentiles must be calculated from the same raw observation set; they must never be derived by averaging prior segment percentiles.

### Verification boundary and remaining gates

The latest passing CI remains [run 46916344427](https://github.com/HelaFaye/OmniCortex/actions/runs/46916344427), on code head `11332db73e30a511fc4e425e31a5e86e41640fd8`. It passed pytest (843 passed, 33 skipped, 6 warnings), generic llama.cpp integration, and artifact upload; it predates the pooled-reporting changes. No current-head workflow run or status is visible for the new reporting code, so its tests are **not yet CI-verified**.

The fake server validates the harness state machine and report arithmetic only. It does not prove real llama.cpp KV serialization, context checkpoint or draft-state restore. The pinned mx-llama.cpp source at `557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08` has been inspected, but the following remain mandatory:
1. Run current PR-head pytest and generic llama.cpp integration; inspect logs and the repeated-resume report artifacts.
2. Resolve the root `AGENTS.md` add/add conflict without losing main's shared rules or the branch's session-benchmark guidance.
3. Build the pinned mx revision on CPU and run a real save/stop/restart/restore parity test, including per-session slot identity and restored token counts.
4. Repeat snapshot restore, session-isolation and output-parity checks on the actual MI50 build; record exact server SHA/version, model hash, GPU/runtime and command.
5. Only then run repeated target-workload A/B/A performance trials and evaluate fairness, memory headroom and whether multi-slot serving should remain opt-in or be promoted.

PR #12 remains open. Fake-server CI and host-side report tests do not establish real KV serialization, MI50 correctness or production readiness.

## Repository-wide open pull-request review (2026-12-02)

The repository has two open, non-draft pull requests. Neither is merge-ready; no merge was attempted.

### PR #11 — Consistent interface, MoE cache options, re-describe CI job, and more runtimes reviewed

- PR head: `276c8c2cf6d1a399e820ecdffff47dd629fc7c7e`; its latest commit only adds the branch's root `AGENTS.md` guidance. The latest code-bearing CI observed was commit `4a44bd66a69c1183a32499c8d514a00855866144`: [run 46879300683](https://github.com/HelaFaye/OmniCortex/actions/runs/46879300683) reports pytest and generic llama.cpp integration success. The llama.cpp build step was skipped because the cache was hit. The separate experiment [run 46879300654](https://github.com/HelaFaye/OmniCortex/actions/runs/46879300654) passed.
- GitHub reports the PR as not mergeable. Its root `AGENTS.md` contains the same shared rules as `main` plus REA-experiment-specific guidance, producing an add/add conflict. Preserve the branch-specific guidance when resolving it.
- The experiment workflow downloads the Qwen GGUF from a mutable Hugging Face `resolve/main` URL and selects the newest llama.cpp tag at runtime. The checked-in result description does not record the downloaded model's SHA-256 or the resolved `llama-server` binary/build identity. Before merging this research workflow, record those immutable inputs in its report/artifact so results can be reproduced and compared.
- The code-bearing checks are green, but the current PR head has not been re-verified after its AGENTS-only update; the merge conflict and provenance gap remain open.

### PR #12 — Add persistent-session and batched-decode benchmark

- PR head at this review: `54b1d50b1f9f1b870f60043f57c713ad617f9f93`. GitHub reports it as not mergeable because its root `AGENTS.md` conflicts with the newer root file on `main`; preserve the branch-specific persistent-session guidance.
- The last passing repeated-resume workflow is [run 46916344427](https://github.com/HelaFaye/OmniCortex/actions/runs/46916344427) on earlier code head `11332db73e30a511fc4e425e31a5e86e41640fd8`. The pooled-reporting additions after that run have no visible Actions run or commit status yet.
- The pinned mx-llama.cpp CPU save/restart/restore integration and MI50 hardware restore/isolation qualification remain outstanding.

The environment used for this review could not resolve `github.com` from its shell, so a local checkout/test execution was unavailable. GitHub's recorded CI evidence is reported by exact run and commit above; no local test pass is claimed.
