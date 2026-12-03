# LittleBit integration handoff

Updated 2026-12-02. Current implementation branch: feat/littlebit-integration. Security-gate work starts from `920a308`.
Pull request: https://github.com/HelaFaye/OmniCortex/pull/13

## Current state

The initial integration provides a pinned upstream wrapper, training/evaluation/inspection Studio jobs,
packed-safetensors validation, checkpoint provenance, and a preliminary matched next-token distribution
evaluator. The official upstream is SamsungLabs/LittleBit at commit
8d119d30b64c25f8750f82cceeb7bd0044221b78.

LittleBit is a Hugging Face/PyTorch checkpoint format, not GGUF. Its upstream source remains external
(CC BY-NC 4.0) and is not vendored.

## Before the first model comparison

1. Check PR #13 CI on the exact current head and fix any failures before removing draft status.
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
- Add H-Neuron/CETT and truth-probe transfer measurements where the PyTorch instrumentation path supports
  the model architecture. Do not reuse GGUF-only activation results as if they came from a Transformers model.
- Combine the evidence in a LittleBit-aware acceptance report and require the needed measurements before
  giving an acceptance verdict.
- Investigate a reviewed upstream FP16/FP32 training adaptation. The pinned training script currently
  hard-codes BF16 for the student, teacher, TrainingArguments and saved parameters; this blocks MI50/gfx906
  training. Do not change that status without a real training run and numerical checks.
- Evaluate supported model families from the upstream README separately; do not infer broad family support
  from one Llama/Qwen smoke test.
- Serving through Studio, GGUF conversion, remote/Proxmox dispatch and physical CUDA/ROCm/MI50 performance
  remain separate, unqualified work.

## What CI proves

The wrapper and fidelity-metric tests use synthetic data. They validate command construction, safe checkpoint
metadata inspection, numeric accounting, tokenizer/input bounds, and default-deny remote-code gates for the
CLI entry points. They do not run LittleBit inference, verify a trained checkpoint, or establish model quality
or hardware support.
