# LittleBit integration handoff

Updated 2026-12-03 after PR #13 merged. The implementation is on `main` at merge commit
[`3f8e587`](https://github.com/HelaFaye/OmniCortex/commit/3f8e587f9800082478b67791807fb24aed174f05); the source PR head was
`fe2a8056191af5e958f9f54ed53663a28ca3a645`. Exact-head workflow
[#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430) passed: pytest
934 passed / 33 skipped / 7 warnings, Browser UI (Playwright) 1 passed, and llama.cpp
integration 17 passed / 2 optional Docker checks skipped. These results validate the
synthetic/test harness only; no live LittleBit training or matched reference-versus-LittleBit
quality comparison had been run at that point. PR #57 later adds a real published-checkpoint
CPU load/forward/generation smoke, described below.

## Published LittleBit HF checkpoint smoke — PR #57

The job hash-verifies the published Qwen3-0.6B archive, safely extracts it,
pins SamsungLabs/LittleBit, then exercises inspection, tokenizer construction,
model loading, CPU forward and greedy generation. Early attempts exposed
multiple metadata/runtime mismatches rather than a successful model load:

- `eff_bit` and `split_dim` may be null in this checkpoint; the pinned
  upstream `LittleBitLinear` accepts those values. `58aef91` corrected the
  inspector and added regression coverage.
- `tee` originally masked the model smoke's Python exit status; `pipefail`
  now makes the job fail closed.
- The checkpoint stores its token list as `extra_special_tokens`; the pinned
  Transformers runtime expects `additional_special_tokens`.
- The checkpoint uses `quant_func=smoothsign` and `quant_mod=littlebit`,
  while pinned upstream exports `SmoothSign` and `LittleBitLinear` and
  resolves names case-sensitively. `1dc5d10` uses explicit aliases validated
  against the actual pinned exports, avoiding collision with the `littlebit`
  Python submodule.
- Qwen3's modeling module is eagerly imported before the upstream loader's
  PyTorch meta-device context to avoid import-time meta tensor initialization.

Only the temporary extracted test copy is normalized; the original archive
remains protected by its fixed SHA-256. The smoke report preserves both
original and normalized metadata hashes. It does not prove the unmodified
checkpoint loads without a compatibility layer.

The rank-aware smoke on 8ccf2c7 reached the real model load and inference path but failed afterward while
writing its report: the runner hardware JSON had not been parsed into the hardware variable. Commit
32138ce (https://github.com/HelaFaye/OmniCortex/commit/32138ce00623f1d38d25b61852f80b5623065851) loads and
schema-validates that record before loading the model and verifies all folded and packed factors after load.

The dedicated job then **passed** in workflow #50761534420
(https://github.com/HelaFaye/OmniCortex/actions/runs/50761534420). Its report validates 196 LittleBit modules
(28 instances of each q/k/v/o, gate/up/down), with saved ranks, binarized/folded state, finite folded factors
and packed-factor shapes checked. The CPU forward produced finite logits and greedy generation returned 12
tokens. Retained output: artifact 17419799145
(https://github.com/HelaFaye/OmniCortex/actions/runs/50761534420/artifacts/17419799145).
This verifies this published Qwen3-0.6B checkpoint with the Qwen3-specific compatibility adapter; it is not
a generic upstream loader fix. The pytest job in that same workflow was still running when the next PR head
was pushed, so do not represent that workflow as fully green. The current branch head 0ee4fcd has a new
exact-head test run pending.

**Still open:** actual LittleBit training; matched dense-base/LittleBit
quality evaluation; next-token fidelity, broader TestQA and Truth Probe
transfer; HF H-Neuron/CETT; other architectures; GPU/ROCm/MI50 execution.

## Published checkpoint rank-plan mismatch — 2026-12-21

On `687b496`, the published checkpoint passed archive verification,
inspector validation, tokenizer construction, Qwen3 initialization and
LittleBit layer patching, but state-dict loading failed on factor shapes.
The archived `summary.json` specifies rank 128 for attention q/k/v/o and
rank 256 for MLP gate/up/down, while the pinned upstream loader derives
168/192 from the single global `eff_bit=0.55` value.

Commit `8ccf2c7` adds a Qwen3-specific rank adapter. It reads the summary,
requires all seven projection types, checks each in/out dimension and
validates one instance of each projection per model layer. It then constructs
the LittleBit modules with the saved rank for each projection. The smoke
report records the summary hash and training commit. It does not change the
external upstream checkout or source archive.

The dedicated real-checkpoint CPU smoke passed on 32138ce in workflow
#50761534420 (https://github.com/HelaFaye/OmniCortex/actions/runs/50761534420), including finite logits,
greedy generation and post-load validation of the 196 folded/packed modules. PR #57's newer head 0ee4fcd
retains this code and adds the separate llama.cpp activation patcher compatibility fix; its complete
exact-head test suite is pending. The adapter remains specific to this published Qwen3 checkpoint, not
arbitrary LittleBit checkpoints or architectures.

## Current state

The integration provides a pinned upstream wrapper, training/evaluation/inspection Studio jobs,
packed-safetensors validation, immutable input provenance, matched next-token fidelity, paired TestQA,
frozen HF Truth Probe transfer, and a read-only three-lane candidate-quality assessment in Studio.
The assessment rejects mismatched report provenance and remains review-only until HF H-Neuron/CETT and
stronger base/probe provenance are available. The official upstream is SamsungLabs/LittleBit at commit
8d119d30b64c25f8750f82cceeb7bd0044221b78.

LittleBit is a Hugging Face/PyTorch checkpoint format, not GGUF. Its upstream source remains external
(CC BY-NC 4.0) and is not vendored.

## Reproducible training-input provenance

The training wrapper now resolves Hub model IDs before starting upstream training:

- `--model-revision` accepts a Hub branch, tag or commit (default `main`).
- The wrapper resolves that name through Hugging Face Hub to a 40-character commit SHA, downloads that immutable snapshot, and passes its local snapshot path to the pinned upstream trainer.
- A local model directory is accepted without `--model-revision`.
- Every file in the selected model snapshot/local directory is SHA-256 hashed. The tree is hashed again after training; any input mutation prevents a provenance manifest from being written.
- The wrapper imports the pinned upstream `utils.datautils.load_tokenizer` implementation to compute the same tokenizer-hash cache key that `prepare_dataset` uses.
- After training, every file in the actual prepared tokenized dataset cache is hashed. If a pre-existing cache changes during training, manifest creation is refused.

The manifest stores these records under `provenance.model_source` and
`provenance.training_dataset`. This identifies the model bytes and tokenized training data actually
consumed. The upstream `load_dataset` calls still use their pinned-code defaults for C4/Wikitext
source revisions; do not describe the content hash as a source-revision pin. The content hash covers
the exact prepared training cache, which is the data the trainer consumes.

The new `--model-revision` field is also available in Studio's LittleBit training job. Model and
dataset hashing reads the full files and can add I/O time for large checkpoints/datasets.

## Before the first model comparison

1. For new code changes, require fresh CI on the resulting `main` commit. The merged PR head passed the three jobs recorded above; do not treat those synthetic tests as a real model-quality result.
2. Prepare a local full-precision/reference Transformers checkpoint and a matching LittleBit checkpoint
   from the same base model and tokenizer. Both must use safetensors. The evaluator intentionally does
   not download model repositories or load pickle-based .bin weights.
3. Review any model/tokenizer Python code. The pinned upstream trainer, quantized-model loader and
   evaluator hard-code Transformers trust_remote_code=True. Both generic `littlebit.py train/evaluate`
   commands and their Studio jobs now fail closed unless the operator explicitly opts in with
   `--trust-remote-code`. This records consent; it does not sandbox upstream code. Use the flag only
   after reviewing the exact local model/tokenizer code.
4. Run the fixed starter corpus, then repeat with a larger task-representative corpus. Record the exact
   model/config/weight/tokenizer hashes and text/token-ID hashes. A matching model-ID label is not proof of identical base weights or an immutable Hub revision.
   If labels differ or are absent, independently verify the base weights and explicitly pass
   --assume-same-base-model; the report records this as an operator assertion.

Example:

    python scripts/littlebit_fidelity.py \
      --upstream ~/src/LittleBit \
      --reference ~/models/qwen2.5-0.5b-instruct \
      --littlebit runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --texts qa/littlebit-fidelity.txt \
      --out runs/littlebit-fidelity \
      --device auto --max-tokens 1024 \
      --trust-remote-code

The next-token report is littlebit-fidelity.json and littlebit-fidelity.md. It gives full-vocabulary forward KL
(reference to LittleBit), top-1 agreement, and teacher-forced perplexity on exactly matching token IDs.
The report uses a deliberately separate schema; it is not input to scripts/accept_gate.py.

## TestQA knowledge comparison

    python scripts/littlebit_testqa.py \
      --upstream ~/src/LittleBit \
      --reference ~/models/qwen2.5-0.5b-instruct \
      --littlebit runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --tasks qa/bank --per-subject 5 --seed 0 \
      --out runs/littlebit-testqa --trust-remote-code

This uses the existing OmniCortex TestQA graders and caches each model's outputs separately. It only includes
reasoning, factual QA, constraints and canary tasks. All code task kinds and image tasks are excluded, and no
generated code is executed. Review the same task IDs, per-subject rows, confident mistakes, new abstentions
and ungraded canary refusals together.

## Truth Probe transfer

A third preliminary transfer check is now implemented:

    python scripts/littlebit_truth_transfer.py \
      --upstream ~/src/LittleBit \
      --reference ~/models/qwen2.5-0.5b-instruct \
      --littlebit runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --probe runs/qwen2.5-0.5b.truth.npz \
      --truth-data qa/littlebit-truth-heldout.jsonl \
      --assume-holdout-disjoint \
      --out runs/littlebit-truth-transfer \
      --device auto --trust-remote-code

Train the probe on qa/truth (or a larger separate training bank), never on qa/littlebit-truth-heldout.jsonl.
The existing probe format does not record a training-row hash, so holdout disjointness is an operator
assertion. The runner keeps the probe frozen, compares identical labelled rows on the reference and LittleBit
HF layers, requires matching stage identities, and reports held-out AUROC per stage. It records the probe,
models, weights, tokenizer and source-data hashes. A matching model ID remains a label match, not proof of
identical weights. The bundled holdout has 30 labelled questions and is a reproducible starter, not a
promotion-sized benchmark.

## Remaining qualification

- Expand next-token distribution measurements across enough fixed tokens and representative subjects.
- Run scripts/littlebit_testqa.py on a fixed, balanced TestQA bank. It reuses the reference-correct / LittleBit-wrong / abstained accounting and keeps canaries separate. Expand coverage beyond the safe text-only reasoning/QA/constraints tasks; code-execution and image task support is intentionally excluded.
- Add HF H-Neuron/CETT activity-drift and classifier-flag measurements. The frozen Truth Probe transfer lane is implemented, but it does not substitute for H-Neuron/CETT.
- Combine the three available reports with the read-only candidate assessment:

      python scripts/littlebit_acceptance.py \
        --fidelity runs/littlebit-fidelity/littlebit-fidelity.json \
        --testqa runs/littlebit-testqa/littlebit-testqa.json \
        --truth-transfer runs/littlebit-truth-transfer/littlebit-truth-transfer.json \
        --preset strict --out runs/littlebit-acceptance

  The tool requires exact cross-report model/tokenizer/upstream hashes and re-evaluates the default/strict metric
  thresholds. It intentionally returns *review*, never *accept*, until H-Neuron/CETT is measured; metadata
  identity assertions and Truth Probe holdout disjointness also remain review items.
- Investigate a reviewed upstream FP16/FP32 training adaptation. The pinned training script currently
  hard-codes BF16 for the student, teacher, TrainingArguments and saved parameters; this blocks MI50/gfx906
  training. Do not change that status without a real training run and numerical checks.
- Evaluate supported model families from the upstream README separately; do not infer broad family support
  from one Llama/Qwen smoke test.
- Serving through Studio, GGUF conversion, remote/Proxmox dispatch and physical CUDA/ROCm/MI50 performance
  remain separate, unqualified work.

## What CI proves

The wrapper/evaluator tests use synthetic data for command construction, safe metadata inspection,
immutable-revision resolution, content hashing, tokenizer-cache-key discovery, accounting, bounds and
default-deny remote-code gates. The real-checkpoint smoke hash-verifies and safely extracts the published
Qwen3-0.6B checkpoint, then attempts the pinned loader through the temporary metadata compatibility path.
Exact-head real-checkpoint CPU load/forward/generation has since passed on PR #57, with no model-quality claim; see the exact-head validation section below. No LittleBit training, matched model-quality comparison,
or GPU/ROCm/MI50 support is established.

Exact-head validation for the merged PR is run
[#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430) on
`fe2a8056191af5e958f9f54ed53663a28ca3a645`: pytest 934 passed / 33 skipped / 7 warnings,
Playwright 1 passed, and llama.cpp integration 17 passed / 2 optional Docker checks skipped.
The earlier pre-provenance run #47044525601 is superseded and must not be used as evidence
for the merged implementation. The remaining real-model and hardware qualification gaps above
are not closed by CI.
