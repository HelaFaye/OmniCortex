# LittleBit integration

OmniCortex consumes the maintained [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) fork through a pinned local checkout. The fork preserves the upstream SamsungLabs/LittleBit implementation and its license; OmniCortex does not vendor that source or reinterpret LittleBit checkpoints as GGUF files.

## What the integration covers

- **LittleBit (NeurIPS 2025):** latent low-rank factorization with binary factors and learned magnitude
  vectors; optional residual factorization.
- **LittleBit-2 (ICML 2026):** the same deployed factorized layer with optional joint iterative
  quantization (Joint-ITQ) during initialization. It is opt-in with the option **--use-itq true**.
- **Training:** **scripts/littlebit.py train** launches the upstream DeepSpeed trainer and validates the
  checkpoint after upstream returns. A successful process exit is not enough: upstream currently catches
  some save exceptions, so OmniCortex checks for the LittleBit configs and packed factor tensors.
- **Evaluation:** **scripts/littlebit.py evaluate** delegates perplexity and zero-shot evaluation to the
  upstream **eval.py**.
- **Inspection:** **scripts/littlebit.py inspect** reads JSON metadata and safetensors headers only. It
  never unpickles .pt files or loads model weights. It checks that packed factors have matching shape
  metadata and can optionally hash the large model shards.
- **Provenance:** completed training writes **omnicortex-littlebit-manifest.json** beside the model.
  The manifest records the exact upstream commit, quantization configuration, immutable Hub model
  revision (or local model tree hash), the full input-model content hash, the exact prepared tokenized
  dataset-cache content hash, and checkpoint file sizes and SHA-256 hashes. It does not certify quality.

## Maintained fork pin and license

The integration now consumes [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit), the maintained fork of [SamsungLabs/LittleBit](https://github.com/SamsungLabs/LittleBit), at immutable commit
[`b6acb8ef8159e4a394c43edaac54134b653435d9`](https://github.com/HelaFaye/LittleBit/commit/b6acb8ef8159e4a394c43edaac54134b653435d9).
At the time of this review, that fork commit is identical to SamsungLabs/LittleBit `main`; it contains 15 commits after the former OmniCortex pin `8d119d30b64c25f8750f82cceeb7bd0044221b78`.
The reviewed upstream changes include default-deny model remote-code execution, safer `torch.load(weights_only=True)` handling, strict missing-parameter checks, Transformers 5 / Hugging Face Hub 1 compatibility, resumable training checkpoints, teacher offloading, and opt-in chunked distillation loss.

The current fork still hard-codes BF16 training (`bf16=True`). These upstream improvements do not qualify FP16/FP32 training, MI50/gfx906 support, or any physical accelerator. Those remain separate implementation and hardware-validation gates.

The fork inherits CC BY-NC 4.0 from SamsungLabs/LittleBit. Fork ownership, additional commits, and relocation into a separate repository do not remove the upstream NonCommercial condition. OmniCortex keeps the external fork and all LittleBit checkpoints outside its proposed BSL Licensed Work; checkpoint, base-model, tokenizer, dataset and GGUF-asset terms remain independently applicable. The fork is not a Samsung-endorsed project.

The wrapper requires the checkout's Git `origin` to identify `HelaFaye/LittleBit`, requires the exact immutable commit above, and refuses dirty or mismatched checkouts. Keep the parent upstream relationship for provenance, but do not substitute a direct SamsungLabs checkout at runtime.

## Install and preflight

Keep the fork requirements in a dedicated Python environment. OmniCortex intentionally does not add
DeepSpeed, lm-eval, datasets, or LittleBit's version-specific dependency pins to its core install.

    git clone https://github.com/HelaFaye/LittleBit.git ~/src/LittleBit
    git -C ~/src/LittleBit checkout --detach b6acb8ef8159e4a394c43edaac54134b653435d9
    python -m venv ~/venvs/littlebit
    # Install the requirements and PyTorch build appropriate to the training host
    # using the exact instructions in the pinned fork README.
    ~/venvs/littlebit/bin/python scripts/littlebit.py preflight \
      --upstream ~/src/LittleBit --python ~/venvs/littlebit/bin/python --mode evaluate

The wrapper requires the Git `origin` to be `HelaFaye/LittleBit`, the exact fork pin, and a clean working tree. It will not silently
execute the parent upstream repository, an unreviewed branch, a dirty checkout, or a newer source revision.

The upstream README recommends Python 3.12. Its README's CUDA/PyTorch/Transformers installation example and
its current `requirements.txt` do not describe one identical fully locked environment. Follow the pinned
README for the target platform, record the actual installed environment, and do not assume the example's
CUDA wheel is suitable for ROCm or CPU hosts. The wrapper checks package presence and the PyTorch device
properties it needs; it does not resolve or install package versions.

**Model-code trust remains default-deny.** The maintained fork now defaults `trust_remote_code` to false in training, evaluation, tokenizer loading, and its quantized-model loader. OmniCortex retains an additional explicit `--trust-remote-code` acknowledgement at its own CLI and Studio launch boundaries, and passes that choice through to the fork. A model repository can still supply Python code when the operator opts in; that flag is an acknowledgement, not a sandbox.

The generic `scripts/littlebit.py train` and `evaluate` commands refuse to proceed unless the operator
passes `--trust-remote-code`. Studio exposes the same unchecked-by-default option on both jobs. When supplied,
the wrapper passes this opt-in to the maintained fork's model and tokenizer loaders, which otherwise default
to `trust_remote_code=False`. The flag is an explicit acknowledgement, not a sandbox. Review model and
tokenizer code and dependencies first, prefer immutable local snapshots after review, and do not expose
secrets or broad host credentials to a training/evaluation job. A dedicated virtual environment limits
dependency collisions but is not a sandbox.

The training wrapper now resolves a Hub model ID and requested branch/tag/commit (default:
`main`) through Hugging Face Hub metadata, downloads the resolved 40-character commit snapshot,
and passes that local snapshot path to upstream training. It hashes every file in that snapshot and
re-hashes it after training; a changed input tree prevents manifest creation. Local model directories
are fingerprinted the same way. Use `--model-revision` to select a branch, tag or commit explicitly.

The wrapper also asks the pinned upstream tokenizer routine for the exact seven-character dataset-cache
key used by `prepare_dataset`. After training it fingerprints every file in that prepared, tokenized
cache (including the Arrow shards and metadata). If a pre-existing cache changes during training, the
manifest is refused. The manifest records both content trees and their SHA-256 digests. The upstream
dataset downloader still resolves its source datasets according to the pinned upstream code; the
manifest's content hash identifies the exact tokenized training data actually consumed, rather than
claiming an immutable upstream C4/Wikitext revision.

These additions make the training inputs auditable and content-addressed. They do not prove that an
arbitrary model repository's Python code is safe or that two different base snapshots have equivalent
weights.

Studio launches these jobs on the host/container running Studio. The current integration does not dispatch
LittleBit training to a remote worker or Proxmox GPU container automatically.

## Train

Example for a BF16-capable accelerator:

    python scripts/littlebit.py train \
      --upstream ~/src/LittleBit --python ~/venvs/littlebit/bin/python \
      --model-id Qwen/Qwen2.5-0.5B --dataset c4_wiki \
      --save-dir runs/littlebit --f-name qwen2.5-0.5b-littlebit2 \
      --num-gpus 1 --eff-bit 0.5 --residual true --use-itq true \\
      --trust-remote-code

The initial wrapper exposes the upstream training options used by the integration. It launches the
upstream DeepSpeed module with an argument vector (no shell), refuses to overwrite a non-empty output
directory, and validates the produced checkpoint before recording a manifest. Training requires the
upstream dependencies, its dataset preparation, and a compatible accelerator/runtime; this wrapper
does not install packages or fetch gated model/dataset assets. The `--trust-remote-code` flag is required
for the command (including `--dry-run`) so the security acknowledgement is visible before launch.

**Important hardware limitation:** the pinned upstream **main.py** currently hard-codes
**TrainingArguments(bf16=True)**, loads the student and teacher in BF16, and saves model parameters as
BF16. The wrapper detects this before launching and refuses training when the selected accelerator does
not report BF16 support. In particular, this means LittleBit training on MI50/gfx906 is not supported
by this initial integration. A real FP16/FP32 adaptation must be made and validated separately; a
successful import or CPU test is not evidence of MI50 training support.

**Training-path distinction:** `scripts/littlebit.py train` starts from a dense Hugging Face model and
quantization-aware trains a new LittleBit representation. The pinned upstream script uses that same
dense model as student initialization and teacher. It is not a continuation fine-tune of an already
compressed LittleBit checkpoint. The standard `scripts/finetune.py` path supports LoRA, QLoRA and full
SFT/DPO training on dense Transformers checkpoints; it does not load LittleBit packed factors or the
published Q1_0 GGUF. Direct PEFT/LoRA adaptation of existing `LittleBitLinear` factors is not implemented.
See [RETRAINING.md](RETRAINING.md) for the standard dense-base path and its boundaries.

## Evaluate

    python scripts/littlebit.py evaluate \
      --upstream ~/src/LittleBit --python ~/venvs/littlebit/bin/python \
      --model-id runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --ppl-task wikitext2,c4 --zeroshot-task boolq,piqa \
      --seqlen 2048 --batch-size 1 \\
      --trust-remote-code

The upstream evaluator selects BF16 only when the device reports support and otherwise selects FP32.
Actual accelerator correctness and performance still require target-hardware validation.

## Inspect and record

    python scripts/littlebit.py inspect \
      --checkpoint runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --write-manifest --json

Inspection does not load tensors. **--hash-weights** reads all checkpoint shards and can take substantial
time on multi-GiB models. Writing a manifest also hashes every model shard automatically. The effective
bit target in the configuration is a requested target, not a measured model-quality or deployment guarantee.

## Matched next-token distribution fidelity

The first model-quality measurement is implemented in **scripts/littlebit_fidelity.py** and exposed in
Studio as **Measure LittleBit distribution fidelity**. It compares a local full-precision Transformers
checkpoint with a local LittleBit checkpoint on exactly the same token IDs.

    python scripts/littlebit_fidelity.py \
      --upstream ~/src/LittleBit \
      --reference ~/models/qwen2.5-0.5b-instruct \
      --littlebit runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --texts qa/littlebit-fidelity.txt \
      --out runs/littlebit-fidelity \
      --device auto --max-tokens 1024 --max-sequence-length 256 \
      --trust-remote-code

The text file is UTF-8 with one fixed sample per line. The evaluator verifies local checkpoint architectures, tokenizer vocabularies and tokenizer backend configuration,
and rejects a reference model without safetensors weights. It checks base-model identity labels when present.
**A matching model-ID label is not proof of identical base weights or an immutable Hub revision.** The report
therefore calls a matching label `identity-labels-match-not-weight-verified`. When labels are absent or differ,
the operator must explicitly pass --assume-same-base-model after independently verifying the same base weights;
the report records that as `operator-asserted`.

It does not download models or datasets. Use local, reviewed, immutable snapshots for both models and retain
the input file. The evaluator also verifies that the imported LittleBit loader actually comes from the pinned
maintained-fork checkout, not a different installed Python package.

The evaluator runs one model at a time. It writes the reference's float32, full-vocabulary log-probabilities
to a temporary memory-mapped file, unloads the reference model, and then loads LittleBit. The temporary
cache is approximately:

    prediction_tokens * vocabulary_size * 4 bytes

The default cap is 8 GiB; use --max-temp-gib to change it, or --temp-dir to select a filesystem with enough
space. The default 1024 prediction tokens are an initial qualification sample, not a representative benchmark.
The starter corpus at qa/littlebit-fidelity.txt is a fixed, authored smoke corpus. Increase the token count
and use a fixed, task-representative corpus for a promotion decision. Temporary log-probabilities are deleted after the report is written.

The report includes full-vocabulary forward KL (reference to LittleBit), top-1 agreement, teacher-forced
perplexity for both models, checkpoint/config/tokenizer hashes, text and token-ID hashes, runtime dtype and
device, and a preliminary keeps/check/loses result using the existing next-token thresholds. Weight shards
are SHA-256 hashed by default; --skip-weight-hash omits the potentially expensive full-file reads.

**Remote model code is an explicit trust decision.** The maintained fork defaults
`trust_remote_code=False` in its loader and tokenizer paths. OmniCortex still requires
`--trust-remote-code` as an additional operator acknowledgement before this evaluator starts,
then passes the opt-in through to model loading. Review the model and tokenizer Python code before
opting in; the environment is not a sandbox.

This report uses its own preliminary schema and is deliberately not accepted by scripts/accept_gate.py.
The next-token report measures only distributions. The paired TestQA report adds answer retention, but neither
report measures H-Neuron/CETT drift, truth-probe AUROC transfer, serving performance, or GPU correctness.


## Paired TestQA knowledge fidelity

The next preliminary measurement is implemented in scripts/littlebit_testqa.py and exposed in Studio as
Measure LittleBit TestQA retention. It loads the same local TestQA tasks for the reference and LittleBit
models, formats prompts with the model's chat template when available, and uses OmniCortex's existing
TestQA grading functions for reasoning, factual QA, instruction constraints and canaries.

    python scripts/littlebit_testqa.py \
      --upstream ~/src/LittleBit \
      --reference ~/models/qwen2.5-0.5b-instruct \
      --littlebit runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --tasks qa/bank \
      --per-subject 5 --seed 0 \
      --out runs/littlebit-testqa \
      --trust-remote-code

Generation is greedy for repeatability. Reference and LittleBit models run sequentially. Per-model answer caches
are bound to model/config/weight fingerprints, tokenizer identity, task-set hash, upstream commit, runtime
dtype/device and generation limits. Use --force to regenerate, or a new --cache-dir for a separate run.

All code task kinds (including executable-code tasks) and image tasks are explicitly excluded. This tool never executes generated model code.
The report keeps confident mistakes separate from new abstentions, compares the same task IDs, includes
per-subject counts and keeps ungraded canary answered/refused results outside accuracy. It records excluded
task types. Choose a larger balanced bank and review the raw rows for a promotion decision.

This report has its own preliminary schema. It is not the full acceptance gate and does not claim H-Neuron/CETT
drift, truth-probe AUROC transfer, vision performance, model serving performance or hardware qualification.
A model-ID label match is not proof of the exact same base weights; the same base provenance assertion and
remote-code trust requirements described above still apply.

The current engineering handoff and qualification sequence are tracked in [LITTLEBIT_HANDOFF.md](LITTLEBIT_HANDOFF.md).

## Truth Probe transfer

The third preliminary quality check is implemented in scripts/littlebit_truth_transfer.py and is exposed
in Studio as Measure LittleBit Truth Probe transfer. It uses OmniCortex's existing HF Truth Probe feature
extractor and Probe format. The probe is trained on the reference checkpoint and then kept frozen while the
same held-out labelled answers are featurized by the reference and LittleBit checkpoints.

The starter split is deliberately separate:

- Probe training rows: build from qa/truth (or a larger training bank).
- Transfer holdout: qa/littlebit-truth-heldout.jsonl. Do not include this file in probe training.

Example training and transfer:

    python scripts/truth_probe.py data --bank qa/truth --out runs/littlebit-truth-train.jsonl
    python scripts/truth_probe.py train \
      --hf ~/models/qwen2.5-0.5b-instruct \
      --data runs/littlebit-truth-train.jsonl \
      --out runs/qwen2.5-0.5b.truth.npz \
      --device auto --dtype float32

    python scripts/littlebit_truth_transfer.py \
      --upstream ~/src/LittleBit \
      --reference ~/models/qwen2.5-0.5b-instruct \
      --littlebit runs/littlebit/qwen2.5-0.5b-littlebit2 \
      --probe runs/qwen2.5-0.5b.truth.npz \
      --truth-data qa/littlebit-truth-heldout.jsonl \
      --assume-holdout-disjoint \
      --out runs/littlebit-truth-transfer \
      --device auto --trust-remote-code

The probe file stores no training-row fingerprint. The runner therefore refuses unless the operator explicitly
asserts that the supplied evaluation rows are disjoint from probe training. It also checks that the probe
uses the HF backend, its stages match exactly in both models, and its model label identifies the reference;
otherwise the operator must explicitly assert the probe/reference provenance. Model-ID equality is a label
match, not proof of identical base weights. The report records all assertions, source file hashes, canonical
row hash, probe hash, model/config/weight hashes, tokenizer hash, and per-stage held-out AUROC.

This is a transfer measurement for the probe's learned representation, not a proof that the model knows a
fact or a full H-Neuron/CETT comparison. Its report schema is preliminary and is not accepted by
scripts/accept_gate.py. Use a larger held-out set for promotion decisions; the bundled 30-question file is
only a reproducible starter.

## LittleBit candidate-quality assessment and remaining qualification

LittleBit checkpoints are Hugging Face/PyTorch artifacts. They are not GGUF quants and do not currently
flow through **quantization_lab.py**, **quant_select.py**, or the GGUF-only measurements in
[QUANT_FIDELITY.md](QUANT_FIDELITY.md). The three preliminary measurements now have a read-only aggregator:
**scripts/littlebit_acceptance.py** (also exposed in Studio as *Assess LittleBit quality evidence*).

Run it only after generating the matched next-token, TestQA and Truth Probe reports:

    python scripts/littlebit_acceptance.py \
      --fidelity runs/littlebit-fidelity/littlebit-fidelity.json \
      --testqa runs/littlebit-testqa/littlebit-testqa.json \
      --truth-transfer runs/littlebit-truth-transfer/littlebit-truth-transfer.json \
      --preset strict --out runs/littlebit-acceptance

It writes **littlebit-acceptance.json** and **littlebit-acceptance.md**. Before scoring, it requires all
three reports to agree on the pinned upstream revision, fully hashed reference and LittleBit checkpoint
contents, tokenizer, model architecture and quantization metadata. It also validates the probe and dataset
fingerprints, checks metric consistency, and recalculates the three metric lanes against the selected
default/strict limits. Missing hashes, mismatched inputs or incompatible schemas are rejected.

This is a candidate-quality assessment, not the repository's deployment acceptance gate. It deliberately
cannot return *accept* yet: the HF LittleBit path has no H-Neuron/CETT activity-drift and classifier-flip
measurement, while base-weight identity and Truth Probe holdout disjointness remain label-matched or
operator-asserted rather than cryptographically established. Passing the available numeric lanes therefore
returns *review*; a metric failure returns *reject*. No report can establish GGUF conversion, serving,
model-family breadth, CUDA/ROCm numerical correctness or target-hardware performance.

The tests for this aggregator use synthetic reports. The first CI tests exercise the wrapper, checkpoint
metadata validation, packed-key structure, input provenance and deterministic accounting. They do not run
LittleBit training or establish numerical correctness on CUDA, ROCm, MI50, ARM, or any model family.

## Real published checkpoint CPU smoke — PR #57

PR #57 adds a dedicated CI lane for the published LittleBit Qwen3-0.6B Hugging Face/PyTorch checkpoint
archive. It verifies the archive SHA-256, safely extracts the archive, checks out the exact
SamsungLabs/LittleBit source revision, and validates the checkpoint with
`scripts/littlebit.py inspect`. The temporary extracted copy then receives narrow, recorded compatibility
normalizations: the tokenizer's `extra_special_tokens` list is moved to the
`additional_special_tokens` key expected by the pinned Transformers version; `quant_func=smoothsign`
maps to the actual `SmoothSign` export; and `quant_mod=littlebit` maps to the `LittleBitLinear` class
rather than the same-named Python submodule. The Qwen3 modeling module is eagerly imported before the
upstream loader enters its PyTorch meta-device context. These changes do not modify the source archive:
the report records original/normalized metadata hashes plus the runner inventory filename/schema/time/SHA.
The smoke then attempts the pinned `LittleBitModel.from_pretrained` loader, finite-logit CPU forward pass
and short greedy generation. The exact-head result is pending.


**Compatibility boundary:** the published checkpoint serializes optional null quantization fields,
a tokenizer special-token key that differs from the pinned Transformers schema, and lowercase
quantization/module identifiers while the pinned LittleBit loader resolves Python exports
case-sensitively. The CI adapter operates only on the temporary extraction and records before/after
hashes; it does not rewrite the source archive or imply that the unmodified checkpoint loads directly
in this pinned stack. The `1a9ed5b` attempt reached upstream patching but passed a submodule instead
of the `LittleBitLinear` class; commit `1dc5d10` adds an explicit, verified alias for this case.
See [STATUS.md](STATUS.md) for exact-head CI.


**Saved-rank adapter:** the checkpoint `summary.json` defines rank 128 for
`q_proj`, `k_proj`, `v_proj` and `o_proj`, and rank 256 for `gate_proj`,
`up_proj` and `down_proj`, across 28 layers. The pinned upstream loader uses
one global `eff_bit` to infer each rank; for this checkpoint it constructs
168 for attention q_proj and 192 for MLP projections, which cannot accept
the saved factors. The current smoke reads the archived rank plan, validates
all seven projection shapes and 28-layer coverage against the instantiated
Qwen3 model, and supplies per-projection `split_dim` overrides. The report
records the summary hash and checkpoint training commit. This is a
Qwen3-specific adapter for this published artifact, not generic per-module
rank support in the stock upstream loader.

Pinned archive:

- Release: [GeniusDevam/littlebit-gguf `littlebit-qwen3-0.6b-v1`](https://github.com/GeniusDevam/littlebit-gguf/releases/tag/littlebit-qwen3-0.6b-v1)
- File: `littlebit-qwen3-0.6b-checkpoint.tar`, 357,120,000 bytes
- SHA-256: `9067b2a3d611ac4ee05f100442cdcf8f6865c732a447ca749077be4f45c26874`
- Loader: SamsungLabs/LittleBit `8d119d30b64c25f8750f82cceeb7bd0044221b78`

The real-checkpoint lane is separate from `littlebit-gguf-real-import`: that other job starts with a dense
Qwen3 Q6_K GGUF, dequantizes it to a dense Transformers checkpoint, and tests a CPU forward pass. Neither
smoke is a matched quality comparison, a LittleBit training run, a proof of tokenizer/greedy parity against
the original BF16 source, or hardware acceleration qualification. The current pinned training path remains
BF16-only and cannot train on MI50/gfx906.

The runner hardware snapshot (`runner-hardware.json` and `.md`) is retained beside every model-run artifact.
See [CI_RUNNER_HARDWARE.md](CI_RUNNER_HARDWARE.md) for the required inventory fields and manifest linkage.
PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) adds the CPU integration lane; its exact-head result and limitations are recorded in the upstream review section below.

---

## GGUF input bridge exploration

The dense Qwen3 Q6_K importer merged in PR #42 and has a real CPU import/forward smoke on its pinned
0.6B fixture (all 311 GGUF tensors inspected/dequantized, BF16 safetensors reloaded, finite logits).
It remains a single-file dense Qwen3 Q6_K bridge into a Transformers checkpoint. This is not direct GGUF
training, not recovery of the original pre-quantized weights, and not the same artifact as the published
LittleBit factorized HF checkpoint or its Q1_0 inference GGUF. See [LITTLEBIT_GGUF.md](LITTLEBIT_GGUF.md)
for the independent conversion path and its limitations. Qwen3-MoE, Qwen3-VL, Qwen4, DeepSeek-V4 and
other GGUF architectures remain unqualified.


---

## Upstream and published Qwen3-0.6B checkpoint review — 2026-12-21

At the 2026-12-21 review point, [SamsungLabs/LittleBit](https://github.com/SamsungLabs/LittleBit) `main` was at `b6acb8ef8159e4a394c43edaac54134b653435d9`, while the then-active OmniCortex integration pin remained `8d119d30b64c25f8750f82cceeb7bd0044221b78`, 15 commits behind. This paragraph records the pre-migration state; the 2026-12-24 maintained-fork migration and current pin are documented above.

The intervening upstream changes included default-deny remote-code loading, safer `torch.load(weights_only=True)`, strict missing-parameter checks, Transformers 5 compatibility, safer checkpoint saving/upload, resumable training, teacher offload, and optional chunked distillation loss to reduce peak memory. The reviewed trainer still configures training with `bf16=True`; it does not remove the MI50/gfx906 training blocker.

At that 2026-12-21 point, the pin was deliberately held during the client/SWE-bench pilot because the intervening changes touched model loading, serialization, training and Transformers compatibility. The subsequent 2026-12-24 migration adopts the reviewed fork snapshot with origin/commit checks; runner-backed loader and checkpoint regressions remain outstanding. The OmniCortex safetensors-only checkpoint acceptance and explicit remote-code acknowledgement remain required.

The serving model tested in the client and SWE-bench workflows is a separate artifact path:
- Runtime repository: [GeniusDevam/littlebit-gguf](https://github.com/GeniusDevam/littlebit-gguf), commit `9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c`; its bundled llama.cpp is `6aee50801d091f78b3baacd505f5e95d8e8f6838`.
- Release: [littlebit-qwen3-0.6b-v1](https://github.com/GeniusDevam/littlebit-gguf/releases/tag/littlebit-qwen3-0.6b-v1). The GGUF filename ends in `q4_k` because the non-LittleBit tensors (including embeddings and output head) use Q4_K; the compressed LittleBit projection tensors use llama.cpp Q1_0. Those labels describe different tensor groups in the same file.
- The project documents a separately trained LittleBit-2 Qwen3-0.6B checkpoint: 0.55 target bits per projection weight, 0.618 planned and 0.679 in the GGUF. Its recipe uses the LittleBit-2 Joint-ITQ initializer, SmoothSign, a separate QAT training loop, and FP16 GPU matmuls on two Kaggle T4 GPUs. It is not the SamsungLabs upstream training run.
- The GGUF repository's MIT license applies to its software; its README states that model weights keep their own licenses and identifies this checkpoint as CC BY-NC 4.0. Do not treat the converter/runtime MIT license as a commercial grant for the weights or SamsungLabs-derived implementation.
- The project reports WikiText-2 / C4 validation perplexities of 32.70 / 94.26 for this LittleBit checkpoint, versus 17.90 / 26.85 for its dense Qwen3-0.6B Q8_0 reference. Its own README calls the checkpoint a research model and warns that it loses to comparable-size alternatives and to Q2_K outside its training domain. These are publisher-reported measurements, not OmniCortex reproductions.

The exact-head client E2E replies were highly repetitive and semantically poor even for a greeting prompt. That aligns with the checkpoint's published quality cautions and must remain visible in the handoff. The client E2E pass proves client/model discovery, transport and rendering only; it is not a model-quality pass, nor evidence that Studio/CLI/Godot/Kivy need rewriting to fix checkpoint quality.


## SWE-bench result — current serving checkpoint, 2026-12-21

The pinned LittleBit Qwen3-0.6B Q1_0 GGUF was tested against dense Qwen3-0.6B Q8_0 on three fixed Astropy BM25-retrieval tasks with both reasoning modes. LittleBit returned no patch on all six requests, each consuming the full 2,048-token budget; visible text was numeric/repetitive rather than a unified diff. Dense Q8_0 returned structurally valid diffs but had two static quality findings in each mode. This is consistent with the published quality caveat, but the pilot does not establish the cause or generalize to all LittleBit checkpoints. The run is prediction-only and has no official SWE-bench resolution score. See [the detailed handoff](SWEBENCH_HANDOFF.md) and [the exact artifacts](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855).

The next PR-triggered diagnostic uses one fixed task and a 4,096-token completion budget to distinguish simple output truncation from persistent generation degeneration. No model source/runtime pin is changed by that experiment.

## Hosted CPU performance benchmark (separate GGUF research implementation)

The dedicated `littlebit_cpu_benchmark` job in `.github/workflows/tests.yml` measures CPU throughput for a published Qwen3-0.6B LittleBit
GGUF checkpoint against a pinned Qwen3-0.6B Q8_0 GGUF reference. It checks exact source SHA-256 values,
builds the separately maintained `GeniusDevam/littlebit-gguf` runtime at
`9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c` and its `ggml-org/llama.cpp` submodule at
`6aee50801d091f78b3baacd505f5e95d8e8f6838`, then runs three independent hosted runner replicas, each performing 20 fresh-process pairs in alternating AB/BA
order on the GitHub-hosted CPU runner. CPU identity, ISA flags, governor when exposed, and effective CMake settings are retained.

The measured workloads are `llama-bench` prompt processing (`pp128`) and generation (`tg32`), with four
CPU threads, batch 2048, microbatch 512, CPU-only execution and one internal repetition per process. The
report includes every trial, median/mean/spread, process wall time, peak RSS, model file sizes and source/runtime
provenance, including replica identity; raw stdout/stderr are uploaded as a CI artifact. It is intentionally isolated from the fast test
workflow and can also be invoked manually.

**Interpretation boundary:** this is a performance-only experiment using an independently published
experimental checkpoint and its separately maintained patched llama.cpp runtime. It does not run
OmniCortex's pinned HelaFaye/LittleBit HF/PyTorch fork or the OmniCortex GGUF importer. The two files
have different quantization and sizes; the result is not a quality-equivalent comparison. No perplexity,
TestQA, KL, Truth Probe, H-Neuron/CETT, output fidelity, time-to-first-token, server concurrency, MI50/gfx906,
ROCm/HIP, ARM, or physical-hardware qualification is implied. The upstream publisher cautions that this
Qwen3-0.6B research checkpoint is low quality and is intended to test sub-1-bit tooling rather than practical
chat quality.

### First hosted CPU run — 2026-12-19

The first exact-head A/B job passed in [CI run 50584511540](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540).
It completed five alternating AB/BA pairs (10 successful fresh-process trials, zero
failures) and uploaded the JSON/Markdown report and raw logs in
[artifact 17349232239](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540/artifacts/17349232239).

On the Ubuntu 24.04 x86-64 GitHub runner (AMD EPYC 9V45, four logical CPUs exposed),
the median results were:

| Metric | LittleBit GGUF (runtime Q1_0) | Qwen3 Q8_0 reference | Ratio |
|---|---:|---:|---:|
| Prompt processing (pp128) | 266.38 tok/s | 304.81 tok/s | 0.874x |
| Generation (tg32) | 108.45 tok/s | 58.15 tok/s | 1.865x |
| Peak process RSS | 309,676 KiB | 717,368 KiB | 0.432x |
| GGUF file size | 131,172,416 bytes | 639,446,688 bytes | 0.205x |

This is a mixed performance observation: higher short-generation throughput and lower
memory/storage, but slower prompt processing. The release asset filename ends in `q4_k`, but
`llama-bench` reports the LittleBit file's model type as `qwen3 0.6B Q1_0`; the pinned
upstream format documentation specifies Q1_0 tensors for its compressed projections.
The dense Q8_0 reference is not a quality-equivalent comparison. The publisher describes the
LittleBit checkpoint as experimental and low quality. No model-quality, token-fidelity,
serving/TTFT, concurrency, ARM, MI50/gfx906, ROCm/HIP, power/thermal or physical-device
claim follows from this hosted CPU microbenchmark.



### Second hosted CPU run — 2026-12-20

The documentation-refreshed exact-head run [50585239954](https://github.com/HelaFaye/OmniCortex/actions/runs/50585239954) passed its five-pair pilot (10 successful fresh-process trials, zero failures); raw JSON/logs are in [artifact 17349064207](https://github.com/HelaFaye/OmniCortex/actions/runs/50585239954/artifacts/17349064207). The Ubuntu 24.04 host was Intel Xeon 6975P-C with four logical CPUs exposed.

| Metric (median) | LittleBit runtime Q1_0 | Qwen3 Q8_0 reference | Ratio |
|---|---:|---:|---:|
| Prompt processing (pp128) | 176.50 tok/s | 494.30 tok/s | 0.357x |
| Generation (tg32) | 74.14 tok/s | 45.38 tok/s | 1.634x |
| Peak process RSS | 312,212 KiB | 1,405,596 KiB | 0.222x |
| GGUF file size | 131,172,416 bytes | 639,446,688 bytes | 0.205x |

Per-model throughput CVs on this host were 0.54%/0.39% for LittleBit/reference prompt processing and 2.56%/0.77% for generation. The EPYC pilot CVs were 1.81%/1.09% for prompt processing and 3.75%/1.39% for generation. The host-to-host prompt ratio difference is material; do not pool unlike CPUs or average absolute throughput across hosts. The next exact-head protocol expands to 20 pairs (40 process trials), records CPU ISA and CMake build settings, and explicitly sets `GGML_NATIVE=ON`.
