# Persistent-session and batched-decode benchmark

\`scripts/session_bench.py\` qualifies the session-retention and multi-request serving behavior of a local
\`llama-server\` build (including mx-llama.cpp). It deliberately does not extend \`engine_optimizer.py\`: that
optimizer remains the single-request, one-slot settings search and is the control for ordinary request
performance.

The benchmark starts one server process per run and keeps it alive for the full workload. It sends each
conversation to a pinned server slot, using the server's own chat-template renderer and completion API. It
records server prompt-cache counters, per-request timing, generated token IDs, and slot snapshots. A two-slot
run is not considered useful merely because aggregate throughput rises: first-turn single-request regression,
per-session latency, prompt reuse, and correctness remain visible alongside aggregate decode rate.

## Requirements and fail-closed behavior

- A local GGUF file and an executable \`llama-server\` from the build being qualified.
- A server build advertising \`-np\` / \`--parallel\`, continuous batching, \`--slots\`, cache type K/V flags,
  \`--cache-ram\`, \`--no-cache-idle-slots\`, host and port binding, model and context flags.
- The live server must expose \`/health\`, \`/apply-template\`, \`/completion\`, and \`/slots\`. The harness checks
  the template and slot endpoints at startup and verifies the actual slot ID returned by each completion.
- Exact snapshot mode (`--snapshot-resume`) additionally requires the server's `--slot-save-path PATH` option and
  `POST /slots/{slot_id}?action=save|restore`; unsupported binaries fail closed.
- Python standard library only for the harness. The optional logical KV-capacity estimate imports the
  repository's existing \`scripts/vram_budget.py\` and \`gguf\` reader.

The public mx-llama.cpp source inspected for this interface is pinned at
[mxxm-t/mx-llama.cpp \`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08\`](https://github.com/mxxm-t/mx-llama.cpp/tree/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08).
That source documents slot assignment (\`id_slot\`), request-level prompt caching, token return, \`/apply-template\`,
\`/slots\`, parallel slots and continuous batching. It is a design reference, not a claim that every local binary
has the same features: the harness probes the installed binary's \`--help\` and requires the live endpoints.

The server binds only to \`127.0.0.1\` on a free local port. It refuses extra arguments that override options
owned by the harness (model, context, slot count, cache options, batching, host or port). Credential-like server arguments (API keys, tokens, passwords or authorization values) are rejected so they cannot be copied into run manifests, summaries or logs. Unsupported required
flags or endpoints stop the run instead of silently turning a two-session test into a single-slot test.

### Cache-isolation guard

The pinned mx-llama.cpp source revision has \`cache_ram_mib = 8192\` and \`cache_idle_slots = true\` as defaults, and its server publishes idle-slot prompt state into a shared RAM-backed cache when new tasks launch. Upstream [issue #27148](https://github.com/ggml-org/llama.cpp/issues/27148) documents cross-session prompt/KV contamination in a multi-slot configuration: a new conversation can receive stale state from an unrelated conversation. The issue author reported a mitigation for explicit multi-slot mode: disable both the RAM cache and idle-slot snapshots.

Accordingly, this harness defaults to \`--cache-ram 0\` plus \`--no-cache-idle-slots\`, while leaving request-level \`cache_prompt=true\` enabled. The latter retains prompt/KV reuse within each session's pinned slot; it does not require the shared cross-slot RAM cache. The harness also defaults to \`--aux-every 0\`, so the normal qualification path does not introduce unpinned (\`id_slot=-1\`) auxiliary requests. These safeguards are based on the public upstream report and the pinned fork's source defaults; they are not proof that the exact bug reproduces on the user's MI50 build.

Do not enable \`--cache-ram-mib\` with a positive value or \`--cache-idle-slots on\` for real/private conversations until the exact local fork revision has been reviewed and passed a dedicated cross-session stress test. Treat \`--aux-every N\` as an explicit slot-reassignment stress option, and use only synthetic data for it.

## Workload format

The default [\`qa/session_workload.json\`](../qa/session_workload.json) is a small synthetic correctness workload
with two independent conversations (\`amber\` and \`cobalt\`) and unrelated short auxiliary questions. It is a
smoke-test workload, **not** a representative performance suite. The two conversations each have four turns
and checks that later replies recover their own facts without leaking the other session's facts.

A workload is JSON with schema \`omnicortex-session-workload/1\`:

\`\`\`json
{
  "schema": "omnicortex-session-workload/1",
  "system": "A shared system instruction for both sessions.",
  "sessions": [
    {
      "id": "session-a",
      "turns": ["First user turn", "Follow-up turn"],
      "checks": [
        {"after_turn": 1, "contains": ["expected fact"], "not_contains": ["other session fact"]}
      ]
    },
    {
      "id": "session-b",
      "turns": ["Independent first turn", "Independent follow-up"]
    }
  ],
  "auxiliary": ["A short unrelated request"]
}
\`\`\`

There must be exactly two uniquely named sessions with at least two nonempty turns each. A check's
\`after_turn\` is zero-based. \`contains\` and \`not_contains\` are case-insensitive substring checks, useful as
smoke assertions but not a substitute for a semantic judge. Use a frozen workload and keep its exact file hash
with the results for any performance comparison. Do not use an evolving or random prompt set across A/B/A arms.

## Scenarios

- \`solo\` uses one slot and runs each conversation serially. This is the single-request baseline.
- \`switch\` uses two pinned slots and alternates sessions turn by turn. By default it sends only the pinned
  session requests; \`--aux-every N\` opts into an unrelated request every N rounds using \`id_slot=-1\`.
- \`concurrent\` uses two pinned slots and releases both session requests for each turn at a barrier, measuring
  the combined wall-clock span. By default it sends only the two pinned session requests; \`--aux-every N\`
  opts into unrelated unpinned requests between batches.

\`switch\` isolates retention while alternating between two dedicated session slots. \`concurrent\` exercises
simultaneous prefill/decode under continuous batching while retaining independent session slots. Run both when
qualifying the combined design rather than assuming one predicts the other. Add unpinned auxiliary traffic only
as a separate isolation stress case.

## Run commands

Set paths for the exact binary and model being qualified:

\`\`\`bash
export OC_LLAMA="$HOME/mx-llama.cpp"
export OC_LLAMA_SERVER="$OC_LLAMA/build/bin/llama-server"
MODEL="$HOME/models/model.gguf"
\`\`\`

The minimal three-arm A/B/A comparison for slot switching is:

\`\`\`bash
python scripts/session_bench.py run --model "$MODEL" --out runs/session/a1 \\
  --scenario solo --slots 1 --ctx 8192 --cache-type-k f16 --cache-type-v f16 --cache-ram-mib 0 --cache-idle-slots off --aux-every 0 --require-semantic-checks

python scripts/session_bench.py run --model "$MODEL" --out runs/session/b-switch \\
  --scenario switch --slots 2 --ctx 8192 --cache-type-k f16 --cache-type-v f16 --cache-ram-mib 0 --cache-idle-slots off --aux-every 0 --require-semantic-checks

python scripts/session_bench.py run --model "$MODEL" --out runs/session/a2 \\
  --scenario solo --slots 1 --ctx 8192 --cache-type-k f16 --cache-type-v f16 --cache-ram-mib 0 --cache-idle-slots off --aux-every 0 --require-semantic-checks

python scripts/session_bench.py compare --a1 runs/session/a1 --b runs/session/b-switch \\
  --a2 runs/session/a2
\`\`\`

For a simultaneous batched-decode candidate, use `--scenario concurrent` for B with the same cache and
`--aux-every 0` settings. These values are part of run identity and must match in all arms. Consider repeating
the A/B/A series in alternating order to reduce systematic warm-up and thermal bias. A single series is a
diagnostic, not a promotion decision.

**Bounded slices.** Add `--max-new-requests N` to stop a run cleanly after N newly committed session requests:

```bash
python scripts/session_bench.py run --model "$MODEL" --out runs/sliced/switch \
  --scenario switch --slots 2 --snapshot-resume --max-new-requests 1

python scripts/session_bench.py run --model "$MODEL" --out runs/sliced/switch \
  --scenario switch --slots 2 --snapshot-resume --max-new-requests 1 --resume
```

Keep the same model, server, workload, scenario, snapshot mode, and benchmark settings on every invocation.
A clean pause returns exit status 0 and writes `complete=false`, `slice.paused=true`, and the number of requests
committed in `slice.newly_completed_requests`. Resume the same output directory with `--resume` until
`complete=true`. Zero or negative limits are rejected. The slice limit is an operational stop control and is
not part of the run identity.

Concurrent runs stop only after the entire cohort and its batch event commit. A two-session cohort may therefore
commit two requests with `--max-new-requests 1`; this preserves complete paired batch accounting. The CI
controller also needs a maximum invocation count and a hard job timeout.

Use \`--require-semantic-checks\` to make a run return nonzero if any workload check fails. The comparison also
reports semantic-check outcomes, but it is not a general-purpose LLM judge.

## What is measured

Each completion uses the server's \`/apply-template\` to render the exact full conversation history. The rendered
prompt is sent to \`/completion\` with its session's fixed \`id_slot\`, \`cache_prompt=true\`, token return and timing
collection enabled. This is intentionally different from passing only the newest user turn: session reuse is
only valid if the server can recognize and retain the previous transcript's KV state.

The event log records:

| Field | Meaning |
|---|---|
| \`cache_n\` | Prompt tokens reused from the server's retained prompt/KV state for this request |
| \`prompt_n\` | Prompt tokens newly processed for this request |
| \`prompt_ms\`, \`prompt_tps\` | Server prompt-processing time and reported prompt rate |
| \`predicted_n\`, \`predicted_ms\`, \`decode_tps\` | Generated tokens, server decode time and reported decode rate |
| \`ttft_ms\` | Client-observed time from request start to the first streamed content/token; includes transport and client overhead |
| \`token_ids\` | Generated token IDs for exact greedy-output parity checks |
| \`prompt_sha256\` | Hash of the rendered prompt, to verify A/B/A prompt identity without writing raw prompts to the event log |
| \`actual_slot\` | Slot ID returned by the server; checked against the requested session slot |

\`/slots\` snapshots record the slot's \`n_ctx\`, current prompt-token count, prompt tokens processed/cached, and
whether it is processing. These values are useful occupancy and context-capacity evidence; they are not a
measurement of allocated GPU bytes.

The optional \`kv_capacity_estimate\` reuses \`scripts/vram_budget.py\`'s architecture-derived formula to estimate
the full logical K+V payload capacity for each slot's reported \`n_ctx\` and the selected K/V cache types. It is
**not** measured resident VRAM. Actual memory depends on layer placement, unified-pool behavior, backend
allocation and alignment, and other overhead. Do not present this estimate as per-slot physical allocation.

For concurrent batches, \`aggregate_tps\` is generated tokens divided by the observed wall-clock span of the
whole concurrent group. This is the aggregate throughput measure; averaging each request's decode rate is not
a substitute for it. Per-session decode rate and median TTFT remain separately reported to expose fairness and
single-session regressions. The summary reports concurrent-batch coverage. A resumed partial group or an
uneven final turn may complete its pending request, but is not counted as a two-session aggregate batch.

## Correctness and interpretation

The A/B/A comparator requires the same model hash, workload hash, host snapshot, server binary/version and
harness hash across all arms. Apart from scenario and slot count, settings must match. It checks:

1. exact rendered-prompt hash parity between solo A1, candidate B and solo A2;
2. generated token-ID parity (when every request supplies token IDs);
3. workload semantic checks, if provided;
4. first-turn TTFT regression for the same cold-start control session across A1/B/A2, continuation TTFT,
   per-request decode rate, prompt-cache reuse and concurrent
   aggregate throughput.

A prompt-cache hit is meaningful only when the session-specific follow-up shows nonzero \`cache_n\` and a
correspondingly smaller \`prompt_n\` than a cold replay of that same rendered transcript. Review the actual
per-request events, not just the summary totals. Low metric coverage is inconclusive, not evidence of no cost.

The shared RAM-backed cross-slot cache is a separate mechanism from a slot's retained KV prompt. Do not infer
that the shared cache is safe merely because \`cache_n\` and \`prompt_n\` look correct: upstream issue #27148
reported corrupted replies whose API cache-hit counter remained zero. Semantic checks and token-ID parity are
necessary, but a larger adversarial isolation workload is still required before enabling shared cross-slot reuse.

Keep the two-slot setting opt-in until repeated, target-workload A/B/A runs demonstrate correct independent
sessions, meaningful KV reuse, an acceptable single-request first-turn regression, and enough memory headroom.
An aggregate throughput improvement does not establish that one conversation became faster.

## Resume and output files

Each run directory contains:

- `manifest.json`: model, workload, binary, host and settings identity hashes;
- `events.jsonl`: append-only request attempts, slot telemetry, exact snapshot references, unique restore events,
  server/model preload events and concurrent-batch events;
- `summary.json`: latest successful request state, derived metrics and snapshot save/restore accounting;
- `slot-snapshots/`: private immutable binary slot snapshots, created only when `--snapshot-resume` is enabled;
- `server.log`: the local server's combined stdout/stderr.

Run directories are created with restrictive permissions (directory `0700`, files `0600`). Event records and slot
snapshots contain private assistant outputs and conversation/KV state. Keep run directories private; do not commit
real conversation outputs, private prompts, snapshot files or host logs to the repository.

### Two explicit resume modes

**Transcript replay (legacy fallback).** Run the same command with `--resume` but without `--snapshot-resume`.
The harness rebuilds the completed transcript and issues a zero-token prefill (`n_predict=0`,
`cache_prompt=false`) into the pinned slot. This reconstructs KV from conversation history; it does not persist
or restore the previous engine KV state. The event ledger labels this as `mode=transcript_replay` and
`degraded=true`. Do not describe this path as exact snapshot resume.

**Exact slot snapshot.** Enable `--snapshot-resume` on the initial run and keep it enabled on every subsequent
invocation. For a restart, add `--resume` while retaining all other options and the same output directory. The
identity check refuses a changed model, workload, server binary, host, harness or setting, including snapshot mode.

With this mode enabled, the harness starts the server with `--slot-save-path` pointing at the run's private
`slot-snapshots/` directory. After each successful pinned session completion it:

1. asks the server to save that exact slot to a unique temporary filename;
2. verifies the returned slot and filename, positive saved-token and byte counts, save timing, regular file and
   exact reported file size;
3. calculates SHA-256, sets the file to mode `0600`, atomically renames it to an immutable `.slot` filename,
   and syncs the snapshot directory;
4. appends the successful request event with its snapshot ID, hash, byte/token counts, session/slot/turn and
   run-identity hash.

The request event is the commit point. An orphan snapshot without a successful request event is never selected
for resume. On restart, the harness locates the snapshot referenced by the last committed turn, checks the
session/slot/turn and run identity, validates its basename/path, file size and SHA-256, then calls
`POST /slots/{slot_id}?action=restore`. It verifies the returned slot, filename, restored token count, byte count
and restore timing. Missing, corrupt, mismatched or unsupported snapshots fail closed; exact mode never silently
falls back to transcript replay.

The inspected pinned mx-llama.cpp revision serializes prompt tokens and target KV state and appends supported
context-checkpoint and speculative/draft state. That is a source-level interface finding, not proof that an
arbitrary local binary or the MI50 build implements the same behavior. See the source pin and qualification
boundary below.

`summary.json` reports committed snapshot count, bytes and tokens saved, save time, restore attempts/successes/
failures, bytes and tokens restored, and restore time. Every physical server/model startup is a unique
`type=preload` event with a unique ID, run identity, model/server hashes, timestamps, elapsed time and
success/failure status. Each physical snapshot restore is a unique `type=restore` event with snapshot identity,
byte/token counts and measured timing. Summary totals are calculated from the append-only ledger; distinct
physical starts/restores remain distinct records.

Snapshot save/restore and server/model preload timings are retained separately from scored inference. Concurrent
batch spans use monotonic inference start/end timestamps, so startup, restore and snapshot serialization are not
added to per-request latency or aggregate decode throughput. The report explicitly states:
**Preload time is reported separately and is not counted again in per-request or per-batch performance metrics.**

The existing `.github/workflows/tests.yml` pytest job repeats clean-stop/restart/resume for `solo`, `switch`
and `concurrent`, plus a sliced solo A/B/A comparison. It uploads the synthetic manifests, event logs, summaries,
controller records, comparisons and fake slot snapshots as a 14-day Actions artifact. The fixtures are synthetic;
they do not contain real model weights or user conversation state.

## Pooled and weighted reporting

Every completed or partially resumable run now writes both `summary.json` and a human-readable `summary.md`.
The summary's `performance_accounting` is built from the unique committed session-request events in that run:

- **Pooled per-request decode rate** is total generated tokens divided by the sum of measured per-request decode durations. It is not the arithmetic mean of request or slice TPS.
- **Pooled per-request prompt rate** is total newly processed prompt tokens divided by the sum of measured per-request prompt-processing durations.
- In `concurrent` mode these are per-request activity rates, not system aggregate rates. System aggregate decode throughput is calculated separately from total generated tokens divided by complete paired-batch inference wall spans.
- **Request timing means and medians** are calculated over the merged raw request observations. The report includes the sample count so uneven slices cannot silently receive equal weight.
- **Concurrent aggregate throughput** is pooled from the sum of generated tokens and the sum of complete paired-batch inference wall spans. Only complete batch events are included.

The `preload_accounting` section separately reports server/model start attempts and duration, restore attempts for all modes with exact-snapshot and transcript-replay counts split out, restore bytes/tokens, token-weighted and unweighted exact-restore wall-time means, resume count, and unique scored-request count. Failed server starts are retained as failed preload events and now also produce an incomplete `summary.json`/`summary.md`, so they remain importable. Transcript-replay restores are labelled separately from exact snapshot restores. Client-observed restore elapsed time and the engine's `restore_ms` are reported separately.

To combine repeated imports or multiple independent runs of the *same benchmark identity*, use:

```bash
python scripts/session_bench.py report --run runs/session/switch-a --run runs/session/switch-b --out reports/session-switch
```

Every input must contain `manifest.json`, `events.jsonl` and `summary.json`, and all inputs must have the same `identity_sha256`. That deliberately prevents pooling different models, binaries, workloads, harness revisions, hosts or settings into one result. The command writes `report.json` and `report.md`.

Deduplication is idempotent and scoped by `(run_id, event_id)`. Before pooling, the importer verifies that each manifest's `identity_sha256` matches its canonical `identity` object and requires the same identity hash across all input runs. Re-importing the same ledger does not count its requests or physical preloads twice. Request attempts retain their attempt number so failed attempts remain visible while the latest successful attempt is scored once. Auxiliary requests are accounted separately and do not inflate duplicate scored-request counts. Independent physical runs remain distinct even when their local event labels happen to match. Identical duplicate records are ignored and counted; conflicting records with the same run-scoped event identity fail closed.

`comparison.json` also includes preload/resume accounting for solo A1, candidate B and solo A2. Startup and restore overhead remains separate from inference metrics; there is no implicit end-to-end throughput or model-latency figure that adds preload time.

## Current qualification boundary

The fake-server suite covers exact slot snapshots, corruption rejection, clean pauses, repeated process/server restarts,
preload identity, request deduplication, concurrent batch boundaries and report aggregation. [CI run 46967121739](https://github.com/HelaFaye/OmniCortex/actions/runs/46967121739)
passed on PR #12 head `e93483ba7fc56b9aaf83c2b4f9e819c437266a5f`: **852 passed, 34 skipped, 6 warnings**; generic
llama.cpp integration passed and the synthetic report artifact uploaded. The artifact verifies all three fake-server
scenarios and their aggregated reports, including pooled concurrent batches, preload/restore deduplication and retry-budget
completion.

The pinned mx-llama.cpp CPU lane was added to `.github/workflows/tests.yml` and checks out the exact source revision
`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`. Its first CI attempt failed while building `llama-server`: the fork's
CMake configuration attempted to download a latest embedded Llama Chat UI bundle, then rejected that bundle because
it lacked the legacy `bundle[hash].js` and `bundle[hash].css` names. This happened before the snapshot integration test
started. The REST API test does not need the UI; the workflow is being corrected to set both
`LLAMA_BUILD_UI=OFF` and `LLAMA_USE_PREBUILT_UI=OFF`. No pinned mx CPU snapshot parity result is claimed yet.

The fake server stores synthetic JSON state; it does not serialize real llama.cpp KV, context-checkpoint or draft buffers.
The pinned mx source API has been inspected, but actual save/restart/restore correctness must still pass on the binary built
from that exact revision. MI50 hardware restore, cross-session isolation and output parity are a separate required gate.

## Engineering follow-up

The pooled/weighted report implementation and deterministic tests are now on PR #12, but are not yet covered by
a verified current-head CI run. The immediate next step is to obtain that CI result and inspect the generated
reports in the repeated-resume artifact. Then run the pinned mx CPU snapshot save/restart/restore integration
test and the separate MI50 hardware qualification. See the [engineering handoff](SESSION_BENCH_HANDOFF.md)
and [Phase 6 roadmap](ROADMAP.md#phase-6-serving) for the acceptance criteria.
