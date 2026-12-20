# SWE-bench Lite pilot handoff

**Updated:** 2026-12-20 (PST)  
**Repository:** `HelaFaye/OmniCortex`  
**Branch:** `bench/swebench-lite-pilot-20261220`  
**Base:** `main` at `44a4f96e0074c5513ae1f081149e203a6973a160`

## Purpose and scope

Add reproducible coding-task evidence alongside LittleBit throughput measurements.
The existing `scripts/benchmarks.py swebench predict` path is a single-shot
retrieval baseline: it sends a prepared issue plus BM25-retrieved code to an
OpenAI-compatible endpoint and extracts a unified diff. It is **not** an
interactive SWE-agent.

The pilot compares two CPU inference arms on identical ordered examples:

1. LittleBit Qwen3-0.6B GGUF, asset filename ending `q4_k`, runtime tensor
   type `Q1_0`.
2. Dense Qwen3-0.6B Q8_0 reference.

The reference is a comparison arm, not a quality-equivalent checkpoint.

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

Both server invocations use the pinned llama.cpp CLI flag `--reasoning off`,
which sets the chat-template `enable_thinking=false` value in the pinned
runtime source. The model pair therefore does not spend the bounded output
budget on Qwen3's hidden thinking trace. Both arms use the same non-thinking
Qwen3 sampling settings: temperature 0.7, top-p 0.8, top-k 20 and seed 42.
The manifest records all of these settings. Qwen3's official guidance
recommends temperature 0.7 and top-p 0.8 for non-thinking mode:
[Qwen3 quickstart](https://github.com/QwenLM/Qwen3/blob/main/docs/source/getting_started/quickstart.md).
Pinned llama.cpp implements `--reasoning off` in
[`common/arg.cpp`](https://github.com/ggml-org/llama.cpp/blob/6aee50801d091f78b3baacd505f5e95d8e8f6838/common/arg.cpp).

Patch extraction accepts a `<patch>` body or a fenced code block only when
the extracted body begins with unified-diff file headers and contains a hunk.
It discards the Markdown fence and any explanation outside the fence. Patch
format validation is still not evidence that a patch applies or resolves an
issue.

## CI results and corrective history

- The first pilot attempt [50588495774](https://github.com/HelaFaye/OmniCortex/actions/runs/50588495774)
  built the pinned server but failed before inference because Hugging Face
  returned HTTP 429 for the dense model resolver. The workflow was corrected
  to use `huggingface_hub>=1.2.0`, immutable revisions and SHA-256 checks.
- Prediction run [50590408306](https://github.com/HelaFaye/OmniCortex/actions/runs/50590408306)
  confirmed runtime build, downloads and all three hashes, then was cancelled
  during the first LittleBit prediction when a new PR commit superseded it.
- Full suite run [50590408319](https://github.com/HelaFaye/OmniCortex/actions/runs/50590408319)
  exposed two stale assertions in the test changes (stats rows store the
  source identifier as `task`; Studio log wording includes `graded outcomes`).
  They were corrected in commit `ea506685`.
- Full suite run [50591305375](https://github.com/HelaFaye/OmniCortex/actions/runs/50591305375)
  then passed on `ea506685`: **1,138 passed, 36 skipped**. All other required
  jobs passed; the optional mx CPU slot snapshot was skipped.
- Prediction run [50591305331](https://github.com/HelaFaye/OmniCortex/actions/runs/50591305331)
  passed build, immutable revision verification, downloads and three hashes.
  The LittleBit arm returned three empty extracted patches. The dense Q8_0 arm
  completed two rows: the first contained a unified diff inside a `python`
  code fence plus explanatory prose; the second was empty. The third request
  was interrupted at the 60-minute workflow limit. Partial artifact:
  [17354355946](https://github.com/HelaFaye/OmniCortex/actions/runs/50591305331/artifacts/17354355946).
  The wrapped dense response exposed the old extractor's permissive check.
- The exact-head rerun [50642793353](https://github.com/HelaFaye/OmniCortex/actions/runs/50642793353)
  built the pinned CPU runtime, verified all model/dataset hashes, completed
  both generation steps, and uploaded artifact
  [17375444690](https://github.com/HelaFaye/OmniCortex/actions/runs/50642793353/artifacts/17375444690).
  The LittleBit Q1_0 client timed out on all three requests at exactly 900
  seconds. The server log shows sustained generation around 2.4 tokens/sec;
  each request was terminated at the client's read timeout before a response
  was saved. The prediction CLI logged each failure but returned success and
  left the LittleBit JSONL absent. Dense Q8_0 generated all three records in
  roughly 5-7 minutes each. Its third response includes placeholder-like
  source comments and is not evidence of a correct patch.
- Paired validation then failed with a missing LittleBit JSONL. The artifact
  retained both server logs and the dense predictions, but no LittleBit JSONL
  or manifest. No SWE-bench scoring ran.
- The follow-up correction adds OpenAI-compatible SSE streaming. Its
  request timeout bounds read inactivity between chunks rather than the whole
  response; the CI pilot uses 600 seconds to tolerate long prompt prefill
  while allowing generation to continue. Request failures are now durably
  written as JSONL error records, retried on a later invocation, and return a
  nonzero status. Both model-arm steps allow validation to run, which writes
  an incomplete manifest and summary before failing the job when any request,
  file or coverage error remains.

No paired result, task-resolution score or model-quality conclusion is claimed
from run #50642793353.

## CI boundary: prediction only

The hosted workflow builds the pinned LittleBit runtime plus `llama-server`,
verifies model and dataset hashes, generates both prediction JSONL files, and
uploads server logs and a manifest. The manifest counts clean extracted
patches and identical task coverage. These are prediction/format diagnostics
only; they are not resolution results.

Docker-based SWE-bench scoring is intentionally not attempted on a standard
GitHub-hosted public Linux runner. Current standard x64 runners do not satisfy
the SWE-bench maintainers' recommended disk and CPU headroom. A scored run
needs a sufficiently provisioned x86-64 self-hosted/larger runner or a
separately configured cloud evaluation service. No cloud evaluator credentials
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

- The SSE streaming and durable request-error changes need exact-head CI
  validation; inspect both JSONL files, request-error counts and server logs.
- No Docker evaluation has run; resolved-task count remains unknown.
- The pilot slice is too small for a stable model-quality estimate or
  leaderboard comparison.
- The existing `swebench import` path should be checked against the
  contemporary upstream report schema before it is used for production stats.
