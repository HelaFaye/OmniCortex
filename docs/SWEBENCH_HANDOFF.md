# SWE-bench Lite pilot handoff

**Updated:** 2026-12-21 (PST)  
**Repository:** `HelaFaye/OmniCortex`  
**Branch:** `bench/swebench-lite-pilot-20261220`  
**Base:** `main` at `44a4f96e0074c5513ae1f081149e203a6973a160`

## Purpose and scope

Add reproducible coding-task evidence alongside LittleBit throughput measurements.
The existing `scripts/benchmarks.py swebench predict` path is a single-shot
retrieval baseline: it sends a prepared issue plus BM25-retrieved code to an
OpenAI-compatible endpoint and extracts a unified diff. It is **not** an
interactive SWE-agent.

The pilot compares four CPU inference conditions on identical ordered
examples. A matrix job is created for each reasoning mode, and each mode job
runs both model arms:

1. LittleBit Qwen3-0.6B GGUF, asset filename ending `q4_k`, runtime tensor
   type `Q1_0`, reasoning off.
2. Dense Qwen3-0.6B Q8_0 reference, reasoning off.
3. LittleBit Qwen3-0.6B GGUF, reasoning on.
4. Dense Qwen3-0.6B Q8_0 reference, reasoning on.

The reference is a comparison arm, not a quality-equivalent checkpoint.
Separate artifacts and manifests identify the reasoning mode.

## Immutable inputs

| Input | Pin / identity |
|---|---|
| LittleBit runtime | `GeniusDevam/littlebit-gguf@9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c` |
| llama.cpp submodule | `6aee50801d091f78b3baacd505f5e95d8e8f6838` |
| LittleBit GGUF | `littlebit-qwen3-0.6b-q4_k.gguf`, SHA-256 `32b4d986f6738a6a985eed80eaeece31a788876b0caa46aea5d2fa59468c2245` |
| Dense reference GGUF | `Qwen3-0.6B-Q8_0.gguf`, SHA-256 `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` |
| Retrieval dataset | `princeton-nlp/SWE-bench_Lite_bm25_13K@8d4bee9605fd8d72f14373a7f64d070c92f575c8` |
| Test parquet SHA-256 | `6089b58194f0298428bee5d2e707f47c6a4865ecc42cae557d5ea20e5c6d8cde` |

The workflow takes the first N records in the pinned test parquet (default N=3;
manual dispatch offers 1, 3 or 5) and requires both arms to receive the same
ordered instance IDs. Inference is CPU-only with context size 32,768 and at
most 2,048 generated tokens.

## Generation configuration

The matrix sets the pinned llama.cpp CLI flag to `--reasoning off` or
`--reasoning on`. At the exact pinned llama.cpp commit, `--reasoning off`
sets chat-template `enable_thinking=false`; `--reasoning on` sets
`enable_thinking=true`. The option accepts `on|off|auto` in
[`common/arg.cpp`](https://github.com/ggml-org/llama.cpp/blob/6aee50801d091f78b3baacd505f5e95d8e8f6838/common/arg.cpp).

Both modes deliberately keep temperature 0.7, top-p 0.8, top-k 20 and seed
42 fixed across both model arms to isolate the reasoning toggle rather than
compare separately tuned presets. The request cap remains 2,048 completion
tokens. In reasoning-on mode, thinking and final answer consume that same
budget; a long trace can therefore leave fewer tokens for the patch. This is
a controlled fixed-budget comparison, not a mode-optimized benchmark. The
manifest records the reasoning mode and shared token budget.

The OpenAI-compatible client in `scripts/testqa.py::ask` captures
`reasoning_content` / `reasoning` separately and wraps it as a
`<think>...</think>` segment when needed. `scripts/benchmarks.py::extract_patch`
calls `strip_think()` before diff extraction, so reasoning text is not saved
as the patch or copied into prediction JSONL records. The official Qwen3
quickstart documents the non-thinking sampling guidance:
[Qwen3 quickstart](https://github.com/QwenLM/Qwen3/blob/main/docs/source/getting_started/quickstart.md).

Patch extraction accepts a `<patch>` body or a fenced code block only when
the extracted body begins with unified-diff file headers and contains a hunk.
It discards the Markdown fence and any explanation outside the fence. Patch
format validation is still not evidence that a patch applies or resolves an
issue.

## Model asset export and cache

The companion workflow
[`.github/workflows/swebench-model-assets.yml`](../.github/workflows/swebench-model-assets.yml)
creates one package containing both exact input GGUFs, provenance, and the
upstream license/notice files. It runs independently of the active prediction
matrix so adding asset retention does not cancel a long inference run.

| Model asset | Source / immutable identity | SHA-256 | Observed size |
|---|---|---|---:|
| LittleBit checkpoint archive | [GeniusDevam/littlebit-gguf release `littlebit-qwen3-0.6b-v1`](https://github.com/GeniusDevam/littlebit-gguf/releases/tag/littlebit-qwen3-0.6b-v1) | `9067b2a3d611ac4ee05f100442cdcf8f6865c732a447ca749077be4f45c26874` | 357,120,000 bytes |
| LittleBit Qwen3-0.6B Q1_0 | [GeniusDevam/littlebit-gguf release `littlebit-qwen3-0.6b-v1`](https://github.com/GeniusDevam/littlebit-gguf/releases/tag/littlebit-qwen3-0.6b-v1); model card [DaddyDevam/littlebit-qwen3-0.6b@`54a22cbf433fe275cbdd3af32beb36065de14a1d`](https://huggingface.co/DaddyDevam/littlebit-qwen3-0.6b/tree/54a22cbf433fe275cbdd3af32beb36065de14a1d) | `32b4d986f6738a6a985eed80eaeece31a788876b0caa46aea5d2fa59468c2245` | 131,172,416 bytes |
| Dense Qwen3-0.6B Q8_0 | [Qwen/Qwen3-0.6B-GGUF@`1eaf4d9657fe65ad10a51eab76a8db5b363bddaa`](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/tree/1eaf4d9657fe65ad10a51eab76a8db5b363bddaa) | `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` | 639,446,688 bytes |

The artifact is retained for 14 days. It contains the checkpoint archive,
the exact Q1_0 inference GGUF, and the dense Q8_0 reference. The Actions
cache is keyed by all three SHA-256 values and immutable model revisions; each
cache restore is followed by SHA-256 validation, and a missing or invalid
file is fetched again. The package includes the LittleBit `LICENSE` and
`NOTICE`, and the dense Qwen `LICENSE`. Both weight model cards declare
Apache-2.0. The LittleBit file also needs the pinned runtime and llama.cpp
submodule shown above; the model asset package is not a standalone runtime.

The export package is generated under the workflow artifact, not committed to
Git or added to the release. The cache is a temporary CI convenience, not
durable model hosting. The first export attempt failed before upload because
the checksum command received an escaped newline as part of the filename; the
corrected workflow installs `huggingface_hub` explicitly and verifies all
three files. Inspect the artifact manifest and SHA-256 values before use.

## CI results and corrective history

- Full software CI [run #50703623235](https://github.com/HelaFaye/OmniCortex/actions/runs/50703623235)
  passed on exact head `33de5a0d871180fcf679ba901254ac729699332a`:
  pytest **1,141 passed, 36 skipped, 6 warnings** in 304.71 seconds;
  llama.cpp integration **25 passed, 2 skipped, 1 warning**; the LittleBit
  importer smoke, Kivy, Browser UI, Godot and native Linux/Windows/macOS
  installer jobs passed. Optional mx snapshot and environment-dependent
  cases were skipped.
- Reasoning-off paired prediction [run #50703623247](https://github.com/HelaFaye/OmniCortex/actions/runs/50703623247)
  completed on the same exact head. Build, immutable revisions, model/dataset
  downloads and SHA-256 checks, and both inference jobs passed. Static
  validation failed as designed and the artifact uploaded successfully:
  [artifact 17400462276](https://github.com/HelaFaye/OmniCortex/actions/runs/50703623247),
  archive digest `sha256:484c9dced3a43c56d3b2ef4d0c65744c67c19ffbe5ce918ce26d8ba25fcfd850`.
- Manifest results: both arms returned 3/3 records, zero request errors,
  and identical ordered IDs. LittleBit Q1_0 produced **0/3 non-empty patches**;
  all three were flagged `empty_patch`. Dense Q8_0 produced 3/3
  non-empty/structurally valid diffs, but the checker flagged
  `astropy__astropy-14182` for
  `nonprogressing_while:table/connect.py:26` and
  `astropy__astropy-14365` for `no_op_diff`.
- Manual review of dense `astropy__astropy-12907` still found a semantic
  miss: its diff did not implement the reference PR's `_cstack`
  matrix-preservation change, despite passing the narrow static checks.
- The new workflow revision adds a parallel matrix for reasoning off/on,
  with both model arms in each job and a separate manifest/artifact per
  mode. The mode switch is verified against the pinned CLI source. The next
  workflow run must verify the actual `--reasoning on` inference behavior
  and compare all four model/mode outputs.

## Paired prediction result and runner provenance — workflow #50725039493

The reasoning-off and reasoning-on jobs both completed their pinned CPU
runtime builds, model/dataset hash checks and both model-generation arms,
then failed the static patch-quality gate. Each mode artifact contains its
prediction JSONL, server logs, manifest and its own runner hardware JSON/
Markdown snapshot; the manifest binds that snapshot's SHA-256, schema and
UTC capture time.

| Reasoning mode | LittleBit Q1_0 | Dense Q8_0 reference |
|---|---|---|
| off | 3/3 empty patches | `no_op_diff` on `astropy__astropy-14365` |
| on | 3/3 empty patches | `no_op_diff` on `astropy__astropy-14182` and `astropy__astropy-14365` |

The LittleBit arm did not produce a usable patch on any of these three tasks
in either reasoning mode. The dense reference also produced no-op diffs.
This is a prediction-only pilot, not official SWE-bench resolution scoring;
the three-task sample is not a stable quality estimate.

**Current paired rerun:** workflow #50762138261
(https://github.com/HelaFaye/OmniCortex/actions/runs/50762138261) is running
on code head 0ee4fcd; a documentation-only handoff update follows it. At the latest check,
reasoning-off and reasoning-on
were both building the pinned CPU runtime; prediction requests and artifacts
were not yet available. Read the live PR #57 checks for status after the documentation-only update. The predecessor run #50761534492
(https://github.com/HelaFaye/OmniCortex/actions/runs/50761534492) on 32138ce
was cancelled when the follow-up commit superseded that head. No new model-
comparison conclusions are warranted until both current arms finish and their
manifests, outputs and per-job hardware inventories are reviewed. See the live
[PR #57 checks](https://github.com/HelaFaye/OmniCortex/pull/57/checks).

## Response-level inference diagnostics

The predictor retains each extracted patch together with the final visible response and generation metadata (usage counts, finish reason, reasoning-block presence/length/termination). The reasoning body itself is deliberately not retained. The workflow manifest summarizes empty visible responses, unterminated reasoning blocks and token-limit completions per task. This distinguishes extraction/format failures from generations that consume their budget before producing a final answer.

## CI boundary: prediction only

The hosted workflow builds the pinned LittleBit runtime plus `llama-server`,
verifies model and dataset hashes, generates both prediction JSONL files, and
uploads server logs and a manifest. The manifest counts response coverage,
request errors, empty patches, structurally valid diffs and static quality
findings. Static checks can reject a few obvious defects, but cannot prove
that a patch applies or resolves an issue.

Docker-based SWE-bench scoring is intentionally not attempted on a standard
GitHub-hosted public Linux runner. Current standard x64 runners do not satisfy
the SWE-bench maintainers' recommended disk and CPU headroom. A scored run
needs a sufficiently provisioned x86-64 self-hosted/larger runner or a
separately configured cloud evaluation service. No sufficiently provisioned self-hosted runner or cloud evaluator credentials
are configured by this PR.

## Upstream report schema and safe import

Inspected the current official
`SWE-bench/SWE-bench@swebench/harness/reporting.py` source on 2026-12-19
(blob `87aab4513554f245a14f7b7a0a33016b2c7d1394`). Schema version 2 retains
`infra_failure_ids` and `ambiguous_failure_ids` inside the official
`unresolved_ids` / `error_ids` sets. It also emits `incomplete_ids` for
tasks without predictions. The official scoring report and denominator are
unchanged by those advisory classifications.

OmniCortex's importer now excludes IDs tagged infrastructure/ambiguous from
graded model statistics and does not create rows for incomplete tasks. It
continues to count resolved IDs as correct, empty patches as abstentions and
other unresolved/error IDs as wrong. Regression coverage verifies that only
the four classifiable examples in a synthetic schema-v2 report enter graded
stats. This changes OmniCortex's downstream stats denominator, not the
official SWE-bench resolution score or the raw harness report.

## Scored-run procedure (follow-up)

1. Use the exact prediction JSONL files from the CI artifact.
2. Run the official SWE-bench Docker harness against the matching
   `princeton-nlp/SWE-bench_Lite` test dataset.
3. Give LittleBit and Q8_0 different `run_id` values. The official harness
   caches by `run_id` + `instance_id`; reusing a run ID with changed
   predictions can silently reuse stale results.
4. Preserve `logs/evaluation/<run_id>/results.json`, task logs and the full
   dataset/revision identity. Report resolved, unresolved, infrastructure,
   ambiguous, empty-patch and incomplete counts separately.
5. Import only after checking how the current report schema classifies
   infrastructure/ambiguous failures; these are not model failures.
6. Never train on any Lite/Verified test instance used in the evaluation.

## Unresolved

- Run exact-head CI for the new static quality diagnostics; verify the
  no-op, placeholder and non-progressing-loop findings appear in the manifest
  and that the job fails closed while still uploading its artifact.
- The static checker cannot catch every semantically incorrect patch; the
  task-12907 output demonstrates that an apparently valid, relevant-file diff
  can still miss the actual change.
- No official Docker evaluation has run; resolved-task count remains unknown.
  Use unique run IDs for every changed prediction file because the harness
  caches by run ID and instance ID.
- The 3-task pilot is too small for a stable model-quality estimate or
  leaderboard comparison.
- Recheck the importer against the contemporary upstream report schema before
  using it for production stats.

## Latest paired prediction result — workflow #50766305291 (2026-12-21)

Run: [#50766305291](https://github.com/HelaFaye/OmniCortex/actions/runs/50766305291),
PR #57 head `67c121af0fdc756ab5d20e75d83d0cac24be9b78`. Both jobs completed
the pinned runtime build, immutable source/model/dataset verification, both
prediction arms, and artifact upload. Both jobs returned failure from the
post-generation validation step.

| Mode | LittleBit Q1_0 | Dense Q8_0 reference |
|---|---|---|
| Reasoning off | 3/3 successful requests, 0 patches; all three ended with `finish_reason=length` | 3/3 non-empty/structurally valid diffs; non-progressing-loop flags for `astropy__astropy-14182`, no-op diff for `astropy__astropy-14365` |
| Reasoning on | 3/3 successful requests, 0 patches; all three ended with `finish_reason=length` | 2/3 successful requests; one `JSONDecodeError: Unterminated string` for `astropy__astropy-14182`; two structurally valid diffs |

All six LittleBit outputs had visible text but no extractable patch. Their
responses were largely incoherent numeric/text sequences, and server logs
show all six completed at the 2,048-token budget. This is a negative result
for the tested checkpoint/runtime/prompt configuration, not a statement that
all LittleBit checkpoints or settings behave identically.

Artifact links:
- Reasoning off: [artifact 17427739458](https://github.com/HelaFaye/OmniCortex/actions/runs/50766305291/artifacts/17427739458)
- Reasoning on: [artifact 17429097955](https://github.com/HelaFaye/OmniCortex/actions/runs/50766305291/artifacts/17429097955)

Both inventories show GitHub-hosted Ubuntu 24.04 x86-64, 2 physical / 4
logical processors, 15.61 GiB RAM, about 83.36 GiB free workspace disk and
no usable GPU/KFD. Reasoning-off ran on Intel Xeon Platinum 8573C; reasoning-on
ran on AMD EPYC 7763. Do not compare cross-mode latency or throughput as
though the runner hardware were controlled. The JSON inventory records
`RUNNER_ENVIRONMENT=github-hosted`, but its Markdown summary incorrectly
said `local-runner`; the collector fix reads `RUNNER_NAME`, `RUNNER_OS`,
and `RUNNER_ARCH`.

The dense reasoning-on job recorded an SSE JSON decode error, but the exact
raw event frame was not retained. Its root cause is unresolved. The streaming
client now assembles multiple SSE `data:` fields before decoding one event,
with a regression for multiline framing. That correction is standards-based;
a fresh exact-head pilot is still required to determine whether it removes the
observed error.

No Docker-based resolution evaluation ran. Structurally valid Q8_0 diffs were
not applied or test-run; static findings are not semantic correctness
evidence. The standard hosted runner remains inappropriate for the Docker
harness. Keep PR #57 draft and unmerged.

## Follow-up correction set

The follow-up commit on PR #57:
- parses Server-Sent Events by event boundary and joins multiple `data:`
  fields before decoding;
- classifies a synthesized reasoning-wrapper close using the server's
  `finish_reason`, preserves visible partial answers, and never stores the
  reasoning body; response diagnostics expose an explicit `truncated` flag;
- fixes GitHub-hosted runner naming in the Markdown hardware summary;
- sets Kivy's Android `KIVY_HOME` to writable app-private storage before
  importing Kivy, verifies that directory in the emulator self-test, and
  fails the emulator gate if the prior icon-copy permission error returns.

Exact-head tests, Android emulator CI and a fresh paired SWE-bench prediction
run remain acceptance gates. Model quality and official Docker scoring remain
separate gates.


## Paired SWE-bench Lite result and next diagnostic — 2026-12-21

Workflow [#50897145855](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855) completed on PR head `fb0bcdcac2811e825f318594000519b269a3aff1`. Both reasoning-mode jobs built the pinned CPU runtime, verified immutable inputs, generated all six predictions per model mode, and uploaded artifacts. Both jobs failed only at the intended post-generation static quality gate; request errors were zero and all three selected instance IDs matched between model arms.

| Mode | LittleBit Q1_0 | Dense Q8_0 reference |
|---|---|---|
| Reasoning off | 0/3 patches; all 3 responses ended with `finish_reason=length` | 3/3 structurally valid diffs; one non-progressing-loop finding and one no-op diff |
| Reasoning on | 0/3 patches; all 3 responses ended with `finish_reason=length` | 3/3 structurally valid diffs; two no-op diffs |

LittleBit's six visible replies were numeric/repetitive text rather than patch output. Runtime logs confirm exactly 2,048 generated tokens per request, at approximately 2.5–2.8 tokens/second on the hosted CPU runners. Prompt evaluation used about 13,812–15,102 model tokens per task. The three-instance sample is diagnostic evidence, not a stable SWE-bench score.

The prompt/parser path was reviewed: the BM25 dataset's prepared `text` prompt is passed as-is; `extract_patch()` removes reasoning wrappers and accepts only tagged patch bodies or fenced/standalone unified diffs with file headers and hunks. Dense reference outputs were extracted through this path, including fenced diffs. LittleBit's returned content did not contain a patch to extract. The response stream reports `finish_reason=length`; this is not a parser or request-transport failure. The shared 2,048-token cap may still truncate a late answer, so the next PR-triggered diagnostic uses one fixed task and 4,096 completion tokens. This isolates the budget question without repeating the full three-task run. The workflow manifest records the selected budget, and its token-limit detector uses that value rather than a hard-coded 2,048.

Artifacts:
- [Reasoning off](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855/artifacts/17485877774)
- [Reasoning on](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855/artifacts/17485264597)

Docker-based SWE-bench resolution scoring was not run. Structurally valid diffs must not be described as resolved tasks.

 
## Full-precision-first paired diagnostic — next run

The next paired CPU diagnostic starts with the highest-fidelity available reference, not Q8_0:
1. **Original dense BF16** — `ggml-org/Qwen3-0.6B-GGUF`, immutable revision `426eae92d7a4b4aa84982d7184666f40ca5f69d2`, `Qwen3-0.6B-BF16.gguf`, SHA-256 `65a16246f5814dc0587acadcf0328186b17febf6dcaeb1b13efa9243b551d38e`.
2. **Dense Q8_0** — the same repository and exact revision, `Qwen3-0.6B-Q8_0.gguf`, SHA-256 `361cc68159042c36ebff7715dc5a2e4612153e88f3e9c9c234820849d6dc9e1d`.
3. **LittleBit Q1_0** — the separately trained QAT/distilled Qwen3-0.6B checkpoint, immutable release asset SHA-256 `32b4d986f6738a6a985eed80eaeece31a788876b0caa46aea5d2fa59468c2245`.

BF16 and Q8_0 are two precision variants of the same dense Qwen3-0.6B source. LittleBit is a distinct QAT/distilled checkpoint, not merely a lower-bit re-encoding of those same weights; interpret it as a separate model/training-method arm. All three arms use the same pinned SWE-bench Lite rows, retrieval prompts, llama.cpp runtime build, reasoning setting, context, completion budget, temperature, top-p/top-k, seed and CPU runner. The manifest records all revisions and hashes and validates identical ordered task IDs across all three arms.

The workflow uses the published BF16 GGUF directly, avoiding an unreviewed conversion dependency. The upstream model repository publishes BF16 and Q8_0 variants and identifies Qwen/Qwen3-0.6B as the source. The baseline run is pending; do not describe the intended design as measured evidence until its artifacts exist.

## Exact-head result: bounded 4,096-token run #81

Run [#50923866524](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866524) completed both reasoning modes on head `1ceda34645478fadf9ccdc1a9146a20a8bb2af5e`, with the same one-task slice (`astropy__astropy-12907`):
- LittleBit Q1_0 returned one successful HTTP response but **zero extracted patches** in both modes. Both replies were truncated at the shared 4,096-token limit and ended with `finish_reason=length`; the visible content is incoherent numeric text.
- Dense Q8_0 returned one non-empty, structurally valid diff in each mode and had no current static-checker flags. This is not semantic correctness or a resolution score. Source inspection shows its new `CompoundModel` handling follows existing early-return/type-handling code, so its effectiveness is unproven.
- Runtime builds, immutable input checks, inference and artifact uploads succeeded. The job failed at the intended static-quality gate because LittleBit produced empty patches.
- The manifest records `resolved_count: null`; no official Docker SWE-bench harness scoring ran. A single task in two reasoning settings is diagnostic evidence, not a stable benchmark score.

Artifacts: [reasoning off](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866524/artifacts/17493316274) and [reasoning on](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866524/artifacts/17493270829).

## Client CI diagnosis and corrections

The LittleBit client E2E artifact from [run #50923866536](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866536) recorded a server-side `503` and llama-server child exit code `-4` (SIGILL). The CLI smoke incorrectly marked this as passed because it accepted a long error/banner string after a zero process exit. The follow-up adds explicit HTTP/model-load error rejection and regression tests. The workflow also compiles a portable `GGML_NATIVE=OFF` runtime and bumps its shared cache key; the prior cache used native CPU build settings without encoding runner CPU features. This is a mitigation for a likely cross-runner instruction-set mismatch, not a confirmed root cause until rerun.

The Android emulator artifact from [run #50923866541](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866541) shows the app's Kivy cache setup succeeded, while pairing and API steps failed with `Errno 101: Network is unreachable` to `10.0.2.2:8790`. The restart failure cascades from pairing never succeeding. The follow-up switches the harness to `adb reverse tcp:8790 tcp:8790` with a loopback pairing URL. This remains unverified until the next emulator run. The QR scanner opened Google Play Services, but QR decoding was not proven.

PR #57 remains draft and unmerged. No model pin is changed for production, no MI50/ROCm qualification is implied, and no task is called resolved without Docker scoring.


## Exact-head full-precision / Q8_0 / LittleBit result — workflow #50932729002

**Date:** 2026-12-21 PST (workflow timestamps 2026-12-22 UTC)  
**PR:** [#57](https://github.com/HelaFaye/OmniCortex/pull/57)  
**Head:** `5c110e12698af7ada654fe81f28de561d81a11a2`  
**Workflow:** [#50932729002](https://github.com/HelaFaye/OmniCortex/actions/runs/50932729002)

Both reasoning-mode jobs completed the pinned runtime build, immutable input checks, model/dataset downloads, hardware capture, all three inference requests and artifact upload. Both failed at the intended paired-prediction quality gate. Each arm had one successful response per model and zero request errors. The failure is model-output quality/completion, not an HTTP/runtime/download or patch-extraction infrastructure failure.

The one pinned test instance was `astropy__astropy-12907` from `princeton-nlp/SWE-bench_Lite_bm25_13K@8d4bee9605fd8d72f14373a7f64d070c92f575c8` (parquet SHA-256 `6089b58194f0298428bee5d2e707f47c6a4865ecc42cae557d5ea20e5c6d8cde`). The three arms were:
1. Original dense Qwen3-0.6B BF16, asset SHA-256 `65a16246f5814dc0587acadcf0328186b17febf6dcaeb1b13efa9243b551d38e`.
2. Same-source dense Qwen3-0.6B Q8_0, asset SHA-256 `361cc68159042c36ebff7715dc5a2e4612153e88f3e9c9c234820849d6dc9e1d`.
3. Separate LittleBit Q1_0 QAT/distilled checkpoint, asset SHA-256 `32b4d986f6738a6a985eed80eaeece31a788876b0caa46aea5d2fa59468c2245`.

The model/runtime pins, prompt/dataset slice, context (32,768), CPU execution (4 threads), temperature 0.7, top-p 0.8, top-k 20 and seed 42 were shared. Each reasoning mode was run as a separate matrix job on different hosted CPU hardware; the inventories are retained in each artifact. Do not compare cross-mode timing as a controlled performance A/B result.

### Results

| Reasoning | Original dense BF16 | Same-source dense Q8_0 | LittleBit Q1_0 |
|---|---|---|---|
| Off | 1/1 response; one structurally valid diff; static checker flagged `no_op_diff`; natural stop | 1/1 response; one structurally valid diff; no static flags, but manual comparison shows it is not the issue fix; natural stop | 1/1 response; 0 patches; gibberish/repetitive visible output; hit 4,096-token cap |
| On | 1/1 response; output began a tagged diff but was truncated/incomplete at 4,096 tokens, so no patch extracted | 1/1 response; reasoning consumed the shared 4,096-token budget, no visible final answer and no patch extracted | 1/1 response; 0 patches; gibberish/repetitive visible output; hit 4,096-token cap |

The reasoning-off Q8_0 diff adds an `else` branch returning an all-ones separability matrix from `_separable`; it does not implement the upstream fix. Astropy PR [#12907](https://github.com/astropy/astropy/pull/12907) fixes the nested-compound calculation in `astropy/modeling/separable.py::_cstack` by preserving the computed right-hand matrix (`cright[..., ...] = right`, rather than filling that region with `1`) and adds regression cases. The model's plausible explanation and structurally valid diff were not semantic correctness.

The BF16 reasoning-off patch was flagged as no-op by the static checker. The reasoning-on BF16 partial patch did not complete its patch wrapper/diff; refusing to extract an incomplete diff is correct behavior. LittleBit produced no usable patch in either mode, and the numeric/repetitive output is not a parser issue. The model arms all returned HTTP success; there were no missing tasks or request errors.

### Artifacts and hardware provenance

- Reasoning off: [artifact 17496937839](https://github.com/HelaFaye/OmniCortex/actions/runs/50932729002/artifacts/17496937839), SHA-256 `e72265beeb6ce159416f05a3c197968ca9ccef07f93da107d083a1163db85bb6`.
- Reasoning on: [artifact 17499349134](https://github.com/HelaFaye/OmniCortex/actions/runs/50932729002/artifacts/17499349134), SHA-256 `43ac02479e78e60012fbb299d8fab5a432ce8c81f1b42cb31da8e11b7edc51f4`.

Both archives include manifest, three prediction JSONL files, server logs, runner hardware JSON and Markdown. Reasoning-off was captured on GitHub-hosted Ubuntu 24.04 x86-64, Intel Xeon 6975P-C, 2 physical / 4 logical CPUs, 15.33 GiB memory, no usable GPU/KFD. Reasoning-on was GitHub-hosted Ubuntu 24.04 x86-64, AMD EPYC 9V45, 2 physical / 4 logical CPUs, 15.64 GiB memory, no usable GPU/KFD. The manifest records `resolved_count: null`; no official Docker-based SWE-bench harness ran.

### Decision

Treat this as a completed, bounded negative diagnostic for this checkpoint/configuration. Do not spend another hosted CPU run merely increasing this LittleBit checkpoint's token budget or repeating the same one-task predictions. The published model card at [DaddyDevam/littlebit-qwen3-0.6b](https://huggingface.co/DaddyDevam/littlebit-qwen3-0.6b) describes it as a research model for sub-1-bit tooling rather than a practical chat-quality model; this is consistent with the observed results. Keep it as a quantization/runtime research artifact, not a coding candidate.

For future coding-quality measurement, select a coding-capable model and retain the existing comparison discipline: start with the highest-fidelity available baseline (BF16 where available), then same-source Q8_0 and progressively lower-bit variants with identical prompts, tokenizer/chat template, task slice and generation settings. Keep any separately trained/distilled checkpoint clearly labeled as a distinct model arm. Run official resolution scoring only on an appropriately provisioned evaluation environment, with task-level results and unique run IDs. No SWE-bench score, MI50/gfx906 capability or model promotion is established here.



## Merge disposition — 2026-12-21 PST

PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) merged to `main` at `a211ab6038ee595ad497c1ef482eaae7ae1768c5` after exact-code-head tests, Android emulator/client evidence, and the paired diagnostic artifacts were reviewed. The intentionally failing static prediction-quality gate was accepted as a recorded negative experiment, not treated as a code test pass. No resolved-task score was claimed.

The macOS packaging follow-up PR [#59](https://github.com/HelaFaye/OmniCortex/pull/59) merged to `main` at `13a468cec43661fe7ecd39949c479c633194ceb8`. Binary workflow [#50939319074](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074) passed all platform/extension jobs after the isolated Intel retry. The Intel artifact [17502496453](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074/artifacts/17502496453) was locally inspected: all five executables are Mach-O x86_64 and ZIP SHA-256 matched GitHub's digest. The ARM64 artifact [17497402673](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074/artifacts/17497402673) was also independently inspected and contains five thin Mach-O arm64 executables.

Both merges preserve the distinction between CI/build evidence and model quality or physical hardware qualification. Docker-based SWE-bench scoring was not run; LittleBit Q1_0 was not promoted as a coding model; MI50/gfx906, ROCm/HIP and physical Orange Pi qualification remain separate.


## Next coding-model experiment selection — 2026-12-21

The completed Qwen3-0.6B / LittleBit diagnostic is negative and is not being repeated with larger token budgets. The next candidate is the official **Qwen2.5-Coder-7B-Instruct** GGUF, selected because it is code-specialized and its 7B model weights are Apache-2.0. The 3B sibling is deliberately excluded because its release uses Qwen research-only license terms; license must be checked per exact model artifact, not inferred across the family.

The controlled comparison is:
1. Original unquantized FP16 from `Qwen/Qwen2.5-Coder-7B-Instruct-GGUF@13fb94bfda8c8cf22497dc57b78f391a9acb426a`.
2. Same-source Q8_0.
3. Same-source Q4_K_M.

Exact filenames, sizes, SHA-256 values, the pinned dataset and commands are in [SWEBENCH_CODING_MODEL_HANDOFF.md](SWEBENCH_CODING_MODEL_HANDOFF.md). The original is FP16, not BF16; Q8_0 must remain labelled quantized. All variants use the same immutable repository revision.

**First test:** five fixed-order rows from the same pinned `SWE-bench_Lite_bm25_13K` parquet; one normal coder-instruct mode; 32K context; 4,096 completion tokens; temperature 0.7, top-p 0.8, top-k 20, repetition penalty 1.1 and seed 42. Run each model sequentially on the same target/server config. Compare ordered task IDs, retain raw predictions and per-arm runner snapshots, and review patches manually. The five-task subset is diagnostic only: no resolution count or benchmark score.

**Hardware requirement:** use the physical Orange Pi + MI50 via the pinned mx-llama.cpp HIP build in `docs/MX_LLAMA.md`. Before inference require the host inventory, real gfx906 HIP smoke, exact source SHA, device enumeration and `mi50-arm/scripts/gpu-parity.sh -b ROCm0` to pass. Load with direct I/O (`-lm dio`); the existing mx guide records that mmap hangs on this stack. Never set `HSA_FORCE_FINE_GRAIN_PCIE=1` for the RK3588 non-coherent PCIe host. Capture runner hardware separately just before each model load.

The FP16 GGUF is 15.2 GB (approximately 14.16 GiB), and a 32K FP16 K/V cache is approximately 1.75 GiB before compute buffers and allocator overhead. These are sizing estimates only. The Orange Pi's 16 GB system RAM and host-side staging may be the limiting resource despite the MI50's 32 GB VRAM. Measure actual memory pressure and stop on OOM; do not infer successful feasibility from model-file size or nominal VRAM.

No download, inference, HIP smoke, GPU parity or hardware qualification was performed during this documentation update. The separate branch is a runbook handoff, not a benchmark result. Stage the first physical run only after all hardware gates pass. If the FP16 reference cannot load, retain that failure and do not relabel Q8_0 as full precision. If the five-task screen is promising, plan a larger sample as a new run; official SWE-bench Lite scoring needs the full test set and a sufficiently provisioned Docker evaluator.

