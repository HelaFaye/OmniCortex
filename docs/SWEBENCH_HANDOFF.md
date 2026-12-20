# SWE-bench Lite pilot handoff

**Updated:** 2026-12-19 (PST)  
**Repository:** `HelaFaye/OmniCortex`  
**Branch:** `bench/swebench-lite-pilot-20261220`  
**Base:** `main` at `44a4f96e0074c5513ae1f081149e203a6973a160`

## Purpose and scope

Add reproducible coding-task evidence alongside LittleBit throughput measurements.
The existing `scripts/benchmarks.py swebench predict` path is a single-shot
retrieval baseline: it sends a prepared issue + BM25-retrieved-code prompt to an
OpenAI-compatible endpoint and extracts a unified diff. It is **not** a
SWE-agent-style interactive coding agent.

The CI pilot compares two CPU inference arms on identical examples:

1. LittleBit Qwen3-0.6B GGUF, filename ending `q4_k`, runtime tensor type
   `Q1_0`.
2. Dense Qwen3-0.6B Q8_0 reference.

The reference is a comparison arm, not a quality-equivalent model. The goal is
to check whether the compressed checkpoint can produce usable patch-shaped
outputs relative to the dense reference, not to infer model-quality equivalence.

## Immutable inputs

| Input | Pin / identity |
|---|---|
| LittleBit runtime | `GeniusDevam/littlebit-gguf@9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c` |
| llama.cpp submodule | `6aee50801d091f78b3baacd505f5e95d8e8f6838` |
| LittleBit GGUF | `littlebit-qwen3-0.6b-q4_k.gguf`, SHA-256 `32b4d986f6738a6a985eed80eaeece31a788876b0caa46aea5d2fa59468c2245` |
| Dense reference GGUF | `Qwen3-0.6B-Q8_0.gguf`, SHA-256 `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031` |
| Retrieval dataset | `princeton-nlp/SWE-bench_Lite_bm25_13K@8d4bee9605fd8d72f14373a7f64d070c92f575c8` |
| Test parquet SHA-256 | `6089b58194f0298428bee5d2e707f47c6a4865ecc42cae557d5ea20e5c6d8cde` |

The pilot takes the first N records in the pinned test parquet (default N=3,
manually selectable as 1, 3 or 5) and enforces identical ordered instance IDs
for both model arms. Inference is CPU-only, greedy (`temperature=0`), with
four threads, 32,768 context tokens and at most 2,048 generated tokens.

## CI boundary: prediction only

The workflow builds the pinned LittleBit runtime plus `llama-server`, verifies
the model and dataset hashes, generates both prediction JSONL files, and uploads
server logs and a manifest. The manifest counts non-empty patches and
structurally valid unified diffs. Those are format/coverage diagnostics only;
they are not resolution results.

Docker-based SWE-bench scoring is intentionally not attempted on a standard
GitHub-hosted public Linux runner. Current GitHub runner documentation lists
14 GB SSD, 16 GB RAM and 4 CPUs for the standard x64 Linux runner. The SWE-bench
maintainers recommend at least 120 GB free disk, 16 GB RAM and 8 CPU cores for
local evaluation. A real scored run therefore needs a suitable larger or
self-hosted x86-64 runner, or a separately configured cloud evaluation service.
No cloud evaluator credentials are configured by this change.

## Result record

No SWE-bench resolution result is claimed by the prediction workflow. Record
the workflow run URL, artifact ID, instance IDs, patch-validity counts, runtime
and model hashes here after the first successful run. Keep prediction files and
raw server logs; do not infer a score from patch presence or diff syntax.

## First CI attempt and download recovery — 2026-12-19

The first exact-head pilot workflow [50588495774](https://github.com/HelaFaye/OmniCortex/actions/runs/50588495774)
successfully checked out the immutable runtime and llama.cpp revisions and
built `llama-server`. It then failed before model inference: the raw
Hugging Face `/resolve/` download for the dense Q8_0 reference returned HTTP
429 after the LittleBit asset had downloaded. No predictions were generated
and no artifact was uploaded.

The workflow now installs `huggingface_hub>=1.2.0,<2.0` and uses
`hf_hub_download` for the immutable Qwen3 model revision and pinned dataset
revision. Hugging Face documents header-aware 429 retry handling in
`huggingface_hub` 1.2.0+; the SHA-256 checks remain the final acceptance
condition. The workflow also exports resolved download paths to both the
current shell and subsequent CI steps. The revised exact-head run [50590408306](https://github.com/HelaFaye/OmniCortex/actions/runs/50590408306) is the acceptance gate. The revised exact-head run [50590408306](https://github.com/HelaFaye/OmniCortex/actions/runs/50590408306) has now built the CPU server, downloaded both model files and the pinned retrieval parquet using the Hub SDK, and passed all three SHA-256 checks. This validates the recovery on this run. LittleBit Q1_0 generation is currently in progress; no paired prediction artifact or task-resolution result is available yet.

The general PR suite [50588495707](https://github.com/HelaFaye/OmniCortex/actions/runs/50588495707)
passed all required jobs, including pytest. The optional pinned mx CPU snapshot
job was skipped. This is repository software CI evidence only.

## Latest exact-head CI update — 2026-12-19 (PST)

Prediction run [50590408306](https://github.com/HelaFaye/OmniCortex/actions/runs/50590408306) completed the pinned runtime build and verified downloads for both models and the BM25 test parquet. The LittleBit Q1_0 prediction step remains active; the dense Q8_0 arm, paired-ID validation and artifact upload are pending. No prediction result or score is claimed.

Full PR suite [50590408319](https://github.com/HelaFaye/OmniCortex/actions/runs/50590408319) finished with 1,136 passed, 36 skipped and 2 failed. All non-pytest jobs passed, including browser UI, llama.cpp, all three native installers, Kivy, Godot and the Qwen3 Q6_K importer; the optional mx snapshot was skipped. The pytest failures were assertion mismatches: the stats ingestion adapter maps the source row's `id` to the stored `task` field, and the expected Studio log omitted the deliberate `graded` qualifier. The tests are corrected to assert the persisted `task` field and current log wording; the importer behavior itself produced the expected graded denominator (4) and excluded 2 infrastructure, 2 ambiguous and 1 incomplete cases.

The run also uploaded the real Qwen3 Q6_K importer report and Qwen3 emotion-builder smoke report. These are CPU execution/plumbing evidence only, not model-quality or cross-model emotion validation.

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

- CI prediction outputs and exact coverage have not yet been verified.
- No Docker evaluation has run; resolved-task count remains unknown.
- The pilot slice is too small for a stable model-quality estimate or
  leaderboard comparison.
- The existing `swebench import` path should be checked against the
  contemporary upstream report schema before it is used for production stats.
