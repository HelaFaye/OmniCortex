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

For a simultaneous batched-decode candidate, use \`--scenario concurrent\` for B with the same cache and
\`--aux-every 0\` settings. These values are part of run identity and must match in all arms. Consider repeating
the A/B/A series in alternating order to reduce systematic warm-up and thermal bias. A single series is a
diagnostic, not a promotion decision.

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

- \`manifest.json\`: model, workload, binary, host and settings identity hashes;
- \`events.jsonl\`: append-only request attempts, slot snapshots, restoration events and concurrent-batch events;
- \`summary.json\`: latest successful request state and derived metrics;
- \`server.log\`: the local server's combined stdout/stderr.

Run directories are created with restrictive permissions (directory \`0700\`, files \`0600\`). Event records contain
assistant outputs and machine/build metadata. Keep run directories private; do not commit real conversation
outputs, private prompts or host logs to the repository.

To resume an interrupted run, invoke the same command with the same output directory and \`--resume\`. The
identity check refuses a changed model, workload, server binary, host or setting. A torn final JSONL record is
recovered; malformed interior records are rejected. Previously successful turns are not retried. When the
server process has restarted, the harness reconstructs each session's completed transcript plus its next pending
user turn into the pinned slot with a zero-token prefill before continuing. **KV memory is not persisted across
a server-process restart**; it is reconstructed from the logged conversation history and is recorded as a
separate restore event, not counted as a scored request.

## Current qualification boundary

The offline fake-server tests exercise CLI validation, slot affinity, request accounting, session switching,
concurrent groups, interrupted-run resume, output parity and KV-capacity calculation. They do not qualify the
real mx-llama.cpp build or the MI50 GPU path. The local mx binary must first pass the live endpoint checks, then
run the workload on the target hardware. No ROCm compiler flags or inference-engine behavior are changed by
this harness.


## Engineering follow-up

The next implementation milestone is exact per-slot snapshot resume through the mx-llama.cpp slot save/restore API, followed by CI that repeatedly resumes bounded benchmark slices until complete. The follow-up also requires a durable preload ledger and pooled/weighted report accounting so preload time remains visible but is never folded into per-request latency or counted twice. See the [engineering handoff](SESSION_BENCH_HANDOFF.md) and [Phase 6 roadmap](ROADMAP.md#phase-6-serving) for implementation sequence and acceptance criteria.
