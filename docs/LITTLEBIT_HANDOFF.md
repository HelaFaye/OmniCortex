# LittleBit integration handoff

## Maintained-fork migration status — 2026-12-25

The current migration is proposed on [OmniCortex PR #69](https://github.com/HelaFaye/OmniCortex/pull/69), still draft and unmerged, at exact-head commit `6855f75dfb51bc1046377061866834685f7218aa`. OmniCortex now pins the maintained [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) fork at `b6acb8ef8159e4a394c43edaac54134b653435d9`. The fork's policy is proposed separately in [HelaFaye/LittleBit PR #1](https://github.com/HelaFaye/LittleBit/pull/1), also draft and unmerged. Both preserve the inherited CC BY-NC 4.0 terms; no relicense or commercial grant is implied.

**Exact-head validation:**

- Tests [#51718024125](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125) concluded successfully without failed jobs. Python 3.11 and 3.13 each report 1,357 passed / 36 skipped / 98 warnings; Ruff passed in both. The separate Python 3.11 Qwen3 emotion-model integration check passed (1 passed).
- The real published HF checkpoint CPU smoke passed using the exact fork pin and explicitly disabled remote code via `trust_remote_code=False`. It checked the immutable archive, loaded the model, validated 196 projection modules and folded/packed factors, completed a finite-logit forward pass and generated 12 tokens. Artifact: [17822590181](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17822590181). The report retains a warning for 588 missing quantization-metadata buffers; this did not prevent load/forward/generation. The deprecated `--trust-remote-code` CLI switch is a compatibility no-op and cannot opt in to model-supplied code.
- Client E2E [#51718024159](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024159) passed the real LittleBit-backed CLI, Studio browser, Godot and Kivy journeys.
- Android [#51718024115](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024115) passed APK build/version validation and its x86-64 emulator self-test (14 passed, 0 failed). Artifacts: [APK](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024115/artifacts/17822332480) and [emulator run](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024115/artifacts/17822294289). The scanner check reached the Play Services path but showed its QR module was still downloading and presented the paste-link fallback; QR decoding itself is not qualified.
- Three separate hosted x86-64 CPU benchmark replicas each completed 20 paired AB/BA repetitions (40 successful trials, no failed trials). See [replica 1](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17821034711), [replica 2](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17822033096), and [replica 3](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17822745765). Keep host results separate; this is not MI50/ARM or quality-equivalence evidence.
- Playwright, llama.cpp integration, LittleBit GGUF Q6_K import/forward, Godot, Kivy, and Linux/Windows/macOS ARM64 native installer checks also passed. The optional pinned mx-llama.cpp CPU-slot snapshot was skipped intentionally.

The earlier no-step/no-log runner-start failures refer to superseded heads. They are not the status of this exact-head migration; all three current workflows above executed and returned success.

**Remaining qualification:** no LittleBit training, matched model-quality or next-token-fidelity evaluation, FP16/FP32 training adaptation, MI50/gfx906, ROCm/HIP, ARM inference, physical hardware or power/thermal qualification is established. The fork trainer still hard-codes BF16. The 588-buffer warning remains visible in the checkpoint-smoke evidence and should not be erased from later reports.

The inherited CC BY-NC 4.0 license remains in force. Checkpoint/model/tokenizer/dataset and third-party runtime terms remain separate. No license changes are part of this migration. A clean-room independent low-bit alternative remains planned in [issue #68](https://github.com/HelaFaye/OmniCortex), in a separate repository and only after independent design/provenance, dependency and patent/FTO gates.

---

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

The integration provides a pinned Hugging Face/PyTorch wrapper, training/evaluation/inspection Studio
jobs, packed-safetensors validation, immutable input provenance, matched next-token fidelity, paired TestQA,
frozen HF Truth Probe transfer, and a read-only three-lane candidate-quality assessment in Studio. The
assessment rejects mismatched report provenance and remains review-only until HF H-Neuron/CETT and stronger
base/probe provenance are available. The proposed current source is the maintained HelaFaye/LittleBit fork
at `b6acb8ef8159e4a394c43edaac54134b653435d9`; it matches SamsungLabs/LittleBit main at the reviewed point
and inherits CC BY-NC 4.0. The former OmniCortex pin
`8d119d30b64c25f8750f82cceeb7bd0044221b78` and earlier run records are historical, not the current
dependency. Migration is proposed in [PR #69](https://github.com/HelaFaye/OmniCortex/pull/69), not merged.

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


---

## Exact-head client and real-checkpoint validation — 2026-12-21

PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) code head `80b931f474312107326c62da98a0e973d7ef06f6` passed the test workflow [#50890373954](https://github.com/HelaFaye/OmniCortex/actions/runs/50890373954):
- pytest: **1,175 passed, 36 skipped, 6 warnings**;
- llama.cpp integration, Godot headless UI, Browser/Playwright, Kivy/Xvfb, and native installers for Linux x86-64, Windows x64 and macOS ARM64: passed;
- published LittleBit Hugging Face checkpoint CPU load/forward/generation and dense Qwen3 Q6_K GGUF import CPU smoke: passed;
- optional pinned mx-llama.cpp CPU slot snapshot: skipped.

The published LittleBit HF checkpoint archive SHA-256 is `9067b2a3d611ac4ee05f100442cdcf8f6865c732a447ca749077be4f45c26874`. It is Qwen3-0.6B, `eff_bit=0.55`, `use_itq=true`; the smoke validated 28 layers × 7 projections (196 modules), folded/binarized factors and finite CPU logits. It generated 12 tokens, but the saved sample continued the prompt ("What is 2 + 2? What is 2") instead of answering. This is a checkpoint load/forward smoke, not a quality pass or source-model parity test.

The separate four-client inference E2E [#50890373944](https://github.com/HelaFaye/OmniCortex/actions/runs/50890373944) completed 29/29 checks: CLI, Studio browser (no JavaScript errors), Godot native UI (9 checks) and Kivy desktop (5/5 client self-tests). All returned non-empty text, but the captured answers were highly repetitive and semantically poor even for "Reply with one short sentence: say hello." The smoke's pass condition is client/model discovery, request/stream completion and rendering; it does not score semantic quality. The runner was GitHub-hosted x86-64 CPU with no KFD, ROCm/HIP or CUDA. This is not MI50, Android-on-device inference, or accelerator qualification.

Android workflow [#50890373915](https://github.com/HelaFaye/OmniCortex/actions/runs/50890373915) passed both APK build and emulator. The retained emulator self-test log records **14 passed, 0 failed**. Its scanner path reports that Google Play Services' scanner module was still downloading and offers a paste-link fallback, so do not claim fully provisioned QR scanning from this run.

The earlier statement that exact-head real-checkpoint CPU load/forward/generation was pending is superseded by workflow #50890373954. Model-quality, matched fidelity, paired TestQA, Truth Probe/H-Neuron/CETT, official SWE-bench Docker scoring, and physical ROCm/MI50 qualification remain separate gates.

The latest documentation-only PR commit is `fb0bcdcac2811e825f318594000519b269a3aff1`. GitHub reevaluated the complete PR path filters on that synchronization and started fresh tests, E2E, Android, re-describe, binaries and SWE-bench runs on the new head. Those new runs supersede in-progress attempts on the previous head; consult the current PR checks before promoting any previous run as the final exact-head status.

See [SamsungLabs/LittleBit](https://github.com/SamsungLabs/LittleBit) and the upstream comparison in [LITTLEBIT.md](LITTLEBIT.md). The active pin remains 15 commits behind SamsungLabs main; no broad pin update was taken in this PR. The independent GGUF runtime/model is [GeniusDevam/littlebit-gguf](https://github.com/GeniusDevam/littlebit-gguf), whose published checkpoint documentation warns of weak quality at this model size/bit rate.


## Documentation-head replay — workflow #50897145957

After the documentation-only commit synchronized the PR to `fb0bcdcac2811e825f318594000519b269a3aff1`, the four-client E2E was repeated and passed on that exact head: [workflow #50897145957](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145957), artifact #17480285928.

The manifest verifies the same model SHA-256 (`32b4d986f6738a6a985eed80eaeece31a788876b0caa46aea5d2fa59468c2245`), runtime `GeniusDevam/littlebit-gguf@9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c`, and llama.cpp `6aee50801d091f78b3baacd505f5e95d8e8f6838`. It records CPU-only GitHub-hosted x86-64 inference, reasoning off, temperature 0.1, Studio/server 128-token limits, Godot 300 tokens and two CPU threads.

The latest artifact again records:
- CLI: passed, 757 reply characters; answer repeats "I am a student of the university of the United States".
- Browser: passed, 764 characters, zero JavaScript errors; reply repeats a generic meta-question/answer structure rather than answering the requested greeting.
- Godot: passed, 9 checks, zero failures, 576 reply characters; same repetitive text pattern as CLI.
- Kivy: passed pairing, model discovery, chat, new chat and unpair; 5/5 self-tests, zero failures.

This replay confirms the earlier result is reproducible on the latest PR head. It still proves only end-to-end client discovery, transport and rendering. It does not make semantic accuracy acceptable, and it does not qualify Android on-device inference, MI50, ROCm or other accelerators.


### Lexical repetition diagnostic on the current-head E2E artifact

For a descriptive check only, the saved reply text was tokenized into lowercase alphanumeric word tokens and overlapping n-grams counted. This is not a benchmark score and does not establish causality, but it quantifies the degeneracy visible in the raw output:

| Client reply | Words | Unique-word ratio | Share of tokens in repeated 5-grams |
|---|---:|---:|---:|
| CLI | 154 | 22.1% | 79.3% |
| Browser | 139 | 45.3% | 56.3% |
| Godot | 118 | 11.9% | 93.9% |

The browser response is less repetitive lexically but remains incoherent and does not answer the greeting request. CLI and Godot share the same repeated sentence fragment. Because each client calls the same server/model with different client-side limits and slightly different chat paths, this is a model/runtime-output investigation, not proof that the UIs are defective. Retain raw artifacts for any future prompt-template, tokenizer, quantization or sampling comparison.


## All current-head cross-platform and analysis gates — 2026-12-21

The documentation head `fb0bcdcac2811e825f318594000519b269a3aff1` has now passed the following fresh workflows:

- [Tests #50897145808, attempt 2](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145808): success. pytest 1,175 passed / 36 skipped / 6 warnings; Playwright, Godot, Kivy/Xvfb, llama.cpp integration, published HF checkpoint CPU load/generation, dense Qwen3 Q6_K import, and Linux x86-64 / Windows x64 / macOS ARM64 native installers passed. The initial macOS ARM64 installer job had been cancelled; it was rerun individually after the parent workflow ended and passed. The optional mx-llama.cpp CPU snapshot is skipped.
- [Binaries #50897145793](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145793): all 10 platform/extension jobs passed, covering Linux ARMv7/ARM64/x86/x64, Windows x86/x64/ARM64, macOS x64/ARM64 and the browser extension.
- [Android #50897145946](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145946): APK and x86_64 emulator jobs passed; the emulator self-test logged 14 passed and 0 failed. Scanner initialization invoked Google Play Services while its optional scanner module was still downloading; the app showed its paste-link fallback, so this did not verify a successful QR decode.
- [re-describe #50897145933](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145933): completed successfully against Strata commit `8db8753d55850a1e36cf61db19faf8f08fa90f30`, with REA 7.0.0 and 496 discovered files. Evidence mode: 1/10 fully correct, mean score 0.233, two response rows with made-up file names, zero errors. No-evidence mode: 0/10 fully correct, mean score 0.0, nine of ten declined, zero errors. This is a poor but complete experiment result, not an application CI failure.

The [paired SWE-bench Lite pilot #50897145855](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855) has verified both model arms' immutable inputs and completed LittleBit Q1_0 prediction generation. The dense Q8_0 reference generation is still running in both arms; no paired manifest or static patch-quality report is available yet. Docker-based resolution scoring remains intentionally disabled. Update this handoff with the artifact-derived prediction and quality counts only after the workflow reaches a terminal state.


## SWE-bench prediction quality update — 2026-12-21

The completed paired pilot [#50897145855](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855) gives the current LittleBit Q1_0 serving artifact a negative coding-generation result on three fixed Astropy issues: reasoning-off and reasoning-on each returned 3/3 successful requests but 0/3 patches, with every response ending at the shared 2,048-token limit. The visible output was numeric/repetitive rather than a diff. Dense Q8_0 generated 3/3 structurally valid diffs per mode but each had two static quality findings, including no-op diffs. Artifacts: [reasoning off](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855/artifacts/17485877774), [reasoning on](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855/artifacts/17485264597).

A prompt/parser audit found the pinned BM25 prompt is passed through unchanged and the existing extractor successfully accepts dense tagged/fenced diffs. LittleBit produced no patch markup; the observed `finish_reason=length` plus server-side 2,048-token completion counts point to model generation quality and possibly budget exhaustion, not a parsing regression. The next PR-triggered check is reduced to one fixed task with 4,096 completion tokens. Do not update the SamsungLabs source pin, LittleBit GGUF runtime pin, or model assets based on this pilot alone. No Docker resolution score is available.


## Maintained LittleBit fork migration — 2026-12-24

The active OmniCortex HF/PyTorch integration migration now targets [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) at `b6acb8ef8159e4a394c43edaac54134b653435d9`, rather than checking out the former direct SamsungLabs pin `8d119d30b64c25f8750f82cceeb7bd0044221b78`. The fork currently matches SamsungLabs/LittleBit `main` and contains 15 upstream commits beyond the former pin. Older mentions of the SamsungLabs pin above document the historical PR #57 checkpoint-smoke run, not the new current dependency.

The fork includes default-deny `trust_remote_code`, safer weights-only loading, stricter checkpoint validation, Transformers 5 / Hub 1 compatibility, resumable checkpoints, teacher offload, and optional chunked KD loss. The trainer still hard-codes BF16; these changes do not establish FP16/FP32 training or MI50/gfx906 support.

The fork inherits CC BY-NC 4.0. This migration changes repository ownership and maintenance, not source rights or checkpoint/model-asset terms. OmniCortex continues to exclude the implementation and independently licensed assets from its proposed BSL Licensed Work. The integration validator now checks the fork's Git origin as well as the immutable commit and clean worktree.

The migration is proposed on [OmniCortex PR #69](https://github.com/HelaFaye/OmniCortex/pull/69) and remains draft/unmerged. Exact-head runs [51663699556](https://github.com/HelaFaye/OmniCortex/actions/runs/51663699556) (client E2E), [51663699571](https://github.com/HelaFaye/OmniCortex/actions/runs/51663699571) (Android), and [51663699573](https://github.com/HelaFaye/OmniCortex/actions/runs/51663699573) (tests) failed before recording steps. The failure recurred on the later head in [51664361239](https://github.com/HelaFaye/OmniCortex/actions/runs/51664361239), [51664361259](https://github.com/HelaFaye/OmniCortex/actions/runs/51664361259), and [51664361215](https://github.com/HelaFaye/OmniCortex/actions/runs/51664361215), and again on current head `39e1d8f4d2b7970f0b9a7eee1c708ddcc818c2f2` in [51664502348](https://github.com/HelaFaye/OmniCortex/actions/runs/51664502348) (client E2E), [51664502404](https://github.com/HelaFaye/OmniCortex/actions/runs/51664502404) (Android), and [51664502350](https://github.com/HelaFaye/OmniCortex/actions/runs/51664502350) (tests). Job responses show `steps: null` and `logs_url: null`; direct step retrieval is empty and log retrieval returns `BlobNotFound`. A targeted retry request for the Python 3.11 pytest job was accepted but did not produce a runner-backed execution. This is not a code-level test result.

Current GitHub metadata reports OmniCortex as public, and workflow metadata reports `tests`, `android`, and `LittleBit client end-to-end` as active. GitHub's public status page reports Actions operational with no incident on December 24, 2026. Standard GitHub-hosted runners are free for public repositories, so private-repository compute exhaustion is not the leading explanation ([Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)). The unresolved diagnostic scope is repository Actions policy or account/runner availability restrictions; the available repository connection cannot read the Actions permission settings. Inspect those controls before editing workflow YAML.

Keep both PRs draft until hosted runner execution is restored and exact-head pytest plus the published LittleBit HF checkpoint CPU load/generation smoke pass with reviewable logs/artifacts. No model-quality, FP16/FP32, MI50/gfx906, ROCm or physical-hardware claim is established by this migration.