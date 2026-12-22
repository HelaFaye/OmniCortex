# External benchmarks

TestQA is the fast, local, per-subject check. These are the standard external
benchmarks, wired to the same models and, where it makes sense, to the same
rolling stats that Studio's `auto` routing and the retraining pipeline use.

## Runner hardware and benchmark provenance

Every benchmark or model-evaluation run must carry a snapshot of the runner
that actually executed it. Capture after environment setup and immediately
before loading the model or starting its server:

```bash
RUN_DIR=runs/my-benchmark
mkdir -p "$RUN_DIR"
python scripts/runner_hardware.py --workspace "$PWD" --output "$RUN_DIR/runner-hardware.json"
```

Keep `runner-hardware.json` and `runner-hardware.md` beside raw predictions,
server logs and reports. The JSON records runner identity, OS/kernel/arch,
CPU topology, RAM/swap, cgroup CPU/memory limits, process affinity, workspace
disk, accelerator/driver inventory, framework-visible devices and relevant
software versions. Missing optional vendor tooling is recorded as unavailable;
it is not proof that no GPU exists. The snapshot is point-in-time and does not
measure utilization, temperature, power or throttling throughout the run.

Each report must co-locate the inventory or reference its exact filename,
schema, UTC capture time and SHA-256. Capture matrix jobs and retries
separately. A workflow `runs-on` label or generic CPU/GPU label is not
sufficient. See [CI runner hardware provenance](CI_RUNNER_HARDWARE.md).

| benchmark | for | runs where | feeds stats as |
|---|---|---|---|
| [CLIP_benchmark](https://github.com/LAION-AI/CLIP_benchmark) incl. ImageNetV2, ImageNet-Sketch, VTAB | CLIP / SigLIP, and their H-Neuron edits | local, `scripts/clip_bench.py` | (report only) |
| [LiveBench](https://github.com/LiveBench/LiveBench) | chat models | LiveBench's own runner against any OpenAI endpoint | graded, per category |
| [SWE-bench](https://github.com/SWE-bench/SWE-bench) | coding models | predictions here, scoring in SWE-bench's Docker harness | graded, subject `code` |
| [BenchLM.ai](https://benchlm.ai/benchmarks) and other leaderboards | published vendor scores | import of a CSV/JSON export | **reference only** |

## CLIP_benchmark (ImageNetV2, ImageNet-Sketch, VTAB, ...)

```bash
pip install clip_benchmark
python scripts/clip_bench.py eval --model openai/clip-vit-base-patch32 \
    --dataset imagenet1k imagenetv2 imagenet_sketch imagenet-r vtab/cifar100 vtab/dtd \
    --dataset-root ~/datasets/clip_benchmark \
    --h_neurons models/clip/h_neurons.json --scales 1 0.75 0.5 0 --out runs/clip-bench.json
```

- Any Hugging Face CLIP/SigLIP is wrapped to the open_clip interface, and
  classification runs through CLIP_benchmark's own `zero_shot_classifier` and
  `run_classification` with its class names and templates. Top-1 and top-5 are
  therefore comparable with its published numbers for the same checkpoint.
- With `--h_neurons`, every dataset is evaluated at each `--scale`, and the
  report adds OmniCortex's selective metrics from the same logits: coverage,
  confident error rate, selective accuracy. That shows whether suppression
  helps *out of distribution* (Sketch, ImageNet-R/A, VTAB), which is the real
  test of a profile found on one image set.
- **ImageNetV2** ([modestyachts/ImageNetV2](https://github.com/modestyachts/ImageNetV2))
  downloads automatically. **ImageNet-Sketch**
  ([HaohanWang/ImageNet-Sketch](https://github.com/HaohanWang/ImageNet-Sketch))
  and ImageNet-1k need a manual download into `--dataset-root`; see
  CLIP_benchmark's dataset notes.
- **VTAB** ([google-research/task_adaptation](https://github.com/google-research/task_adaptation)):
  `vtab/<task>` names (cifar100, dtd, flowers, pets, svhn, sun397, caltech101,
  eurosat, resisc45, pcam, clevr_count_all, dsprites_*, smallnorb_*, kitti, ...)
  are built through task_adaptation and TensorFlow Datasets:
  `pip install task_adaptation tensorflow tensorflow-datasets`.
- `--dataset imagefolder:/path` evaluates any local ImageFolder; `--limit N`
  takes a random subset for quick runs.

To find H-Neurons on the distribution you benchmark on, export images
(from a *different split* than you evaluate on) and run the vision pipeline:

```bash
python scripts/clip_bench.py export --dataset imagenetv2 --split train --per-class 5 --out data/inv2-folder
python scripts/clip_neurons.py collect --model openai/clip-vit-base-patch32 --images data/inv2-folder --out runs/clip
```

## LiveBench

```bash
git clone https://github.com/LiveBench/LiveBench && pip install -e LiveBench
python scripts/benchmarks.py livebench run --livebench LiveBench \
    --endpoint http://127.0.0.1:7870/v1@my-model --bench live_bench/math live_bench/coding \
    --publish-stats http://127.0.0.1:7870
```

This drives LiveBench's own `run_livebench.py` against the endpoint (Studio
loads the model on demand), then imports `ground_truth_judgment.jsonl`.
Categories map to subjects: coding → code, math and data_analysis → math,
reasoning → logic, language and instruction_following → writing. LiveBench
scores some tasks with partial credit and has no notion of abstaining; full
marks count as correct (`--full-marks` to change the threshold), anything
else as wrong. `livebench import` re-imports results you already have.
Agentic-coding categories need Docker, as in LiveBench itself.

## SWE-bench

The completed LittleBit pilot and the next coding-model hardware experiment have separate handoffs:
- [SWE-bench Lite prediction pilot and completed results](SWEBENCH_HANDOFF.md)
- [Qwen2.5-Coder-7B-Instruct FP16/Q8_0/Q4_K_M runbook and MI50 gates](SWEBENCH_CODING_MODEL_HANDOFF.md)


```bash
pip install swebench
python scripts/benchmarks.py swebench predict --endpoint http://127.0.0.1:7870/v1@my-model \
    --dataset princeton-nlp/SWE-bench_Lite_bm25_13K --limit 50 --out runs/swe/preds.jsonl
python scripts/benchmarks.py swebench evaluate --predictions runs/swe/preds.jsonl \
    --dataset princeton-nlp/SWE-bench_Lite --run-id my-model-1 --max-workers 2
python scripts/benchmarks.py swebench import --report logs/evaluation/my-model-1/results.json --model my-model \
    --publish-stats http://127.0.0.1:7870
```

- `predict` is the single-shot retrieval baseline from the SWE-bench paper:
  the `*_bm25_*` (or `*_oracle`) datasets carry the issue plus retrieved source
  files in a ready prompt; the model answers with a unified diff in
  `<patch>` tags. It resumes where it stopped. Agent scaffolds such as
  SWE-agent score much higher; their predictions files import the same way.
- `evaluate` calls `swebench.harness.run_evaluation`, which applies each patch
  in a Docker container and runs the repository's tests. It needs Docker and
  plenty of disk (see the SWE-bench README).
  Each prediction JSONL row also retains the extracted patch and final visible response,
  plus completion usage, finish reason and reasoning-block lengths/status. Reasoning
  text itself is not written to artifacts. This distinguishes empty extraction,
  empty visible answers, and generations stopped at the token limit.
- `import` reads the harness report at `logs/evaluation/<run_id>/results.json`
  (the current upstream location). It records resolved, empty-patch and
  non-resolved model outcomes under subject `code`, but excludes report IDs
  tagged as infrastructure failures, ambiguous failures or incomplete tasks.
  This is an OmniCortex graded-stat denominator; it does not rewrite the
  official SWE-bench report or its benchmark score. Use a new `run_id` for
  every changed prediction set: the harness caches by `run_id` and
  `instance_id`.



### Model asset retention

The companion
[`SWE-bench model asset export`](../.github/workflows/swebench-model-assets.yml)
workflow packages the LittleBit Qwen3-0.6B checkpoint archive, its exact Q1_0
GGUF, and the dense Qwen3-0.6B Q8_0 reference. It verifies all three SHA-256
digests, includes the LittleBit
`LICENSE`/`NOTICE`, the dense reference `LICENSE`, and a provenance manifest.
The downloadable artifact is retained for 14 days. An Actions cache keyed by
both model hashes and immutable source revisions avoids repeated model downloads
on later export runs. The files are not committed to the repository and are not
treated as OmniCortex-owned model weights. See [the handoff](SWEBENCH_HANDOFF.md)
for exact pins and hashes.

### Hosted-CI prediction pilot

The opt-in [SWE-bench Lite prediction workflow](../.github/workflows/swebench-lite-pilot.yml)
compares the LittleBit Qwen3-0.6B GGUF (runtime tensor type `Q1_0`) with the
dense Qwen3-0.6B Q8_0 reference on the same fixed-order examples from
`princeton-nlp/SWE-bench_Lite_bm25_13K`. The retrieval dataset revision and
parquet hash, both model hashes, LittleBit/llama.cpp commits, prompts' ordered
instance IDs, and generation settings are kept in the artifact manifest.
This is a **single-shot retrieval baseline**, not an agent that can inspect the
repository interactively, run commands, or revise a patch.

The hosted workflow intentionally generates predictions and validates patch
format only; it does **not** claim SWE-bench tasks resolved. Official scoring
applies each patch in a Docker environment and runs the repository's tests.
The SWE-bench maintainers recommend at least 120 GB free disk, 16 GB RAM and
8 CPU cores, while standard public GitHub Linux runners provide 14 GB SSD,
16 GB RAM and 4 CPUs. The standard runner is therefore not an appropriate
host for the full Docker scoring phase. A scored run needs a suitably sized
x86-64 self-hosted/larger runner or a separately configured cloud evaluation
service. See [the handoff](SWEBENCH_HANDOFF.md).

The three-to-five-task pilot is exploratory and not leaderboard-comparable.
It measures output/patch-generation behavior on a tiny, fixed slice; a
structurally valid diff is not evidence that the patch applies or passes tests.
The dense Q8_0 model is a reference arm, not a quality-equivalent checkpoint.

The hosted pilot also runs conservative static quality checks for empty patches,
no-op diffs, explicit placeholder text, and Python comparison-controlled `while` loops
with no apparent condition-variable progress. These findings fail the pilot
gate and are retained in the manifest. They are heuristics, not a semantic
correctness proof: a plausible-looking diff can still edit the wrong code or
implement the behavior incorrectly. Only the official Docker harness
establishes whether a task is resolved.

**Latest paired prediction run — 2026-12-21:** workflow
[#50766305291](https://github.com/HelaFaye/OmniCortex/actions/runs/50766305291)
completed both reasoning-mode jobs and uploaded both artifacts. The jobs
failed the deliberate static-quality/request-error validation step, not model
build or artifact upload.

| Mode | LittleBit Q1_0 | Dense Q8_0 reference |
|---|---|---|
| Reasoning off | 3/3 successful responses; 0 extracted patches; every completion ended with `finish_reason=length` | 3/3 non-empty, structurally valid diffs; non-progressing-loop findings on `astropy__astropy-14182`, no-op diff on `astropy__astropy-14365` |
| Reasoning on | 3/3 successful responses; 0 extracted patches; every completion ended with `finish_reason=length` | 2/3 successful responses; one recorded SSE JSON decoding error for `astropy__astropy-14182`; two structurally valid diffs |

All six LittleBit completions contained visible output but no extractable
patch. The text was largely incoherent numeric/text sequences, and the server
logs show all six used the 2,048-token completion budget. This is a negative
result for this checkpoint/runtime/prompt configuration, not proof that
LittleBit can never produce a patch. The three-task sample is exploratory.

The two matrix jobs each retained a runner inventory. Both used GitHub-hosted
Ubuntu 24.04 x86-64 with 2 physical cores, 4 logical processors, 15.61 GiB
RAM and no usable GPU/KFD. The reasoning-off CPU was an Intel Xeon Platinum
8573C; reasoning-on was an AMD EPYC 7763. Cross-mode latency/throughput is
therefore runner-confounded. The JSON records `github-hosted`, but the
human-readable inventory incorrectly said `local-runner`; the collector and
regression test now use GitHub's actual `RUNNER_*` variables.

The reasoning-on dense-reference request logged a malformed SSE JSON event.
The raw malformed frame was not retained, so its precise cause is unresolved.
The streaming client is being corrected to assemble all `data:` lines within
an SSE event before JSON decoding; a new exact-head run must establish whether
the observed failure recurs. This standards-compliant parser change is not
claimed as a proven root-cause fix.

Artifacts:
- [Reasoning off](https://github.com/HelaFaye/OmniCortex/actions/runs/50766305291/artifacts/17427739458)
- [Reasoning on](https://github.com/HelaFaye/OmniCortex/actions/runs/50766305291/artifacts/17429097955)

No Docker-based SWE-bench evaluation ran, and no resolved-task score is known.

The hosted workflow now runs a two-mode matrix: pinned llama.cpp
`--reasoning off` (Qwen3 chat-template `enable_thinking=false`) and
`--reasoning on` (`enable_thinking=true`). Each mode compares both model
arms on the same pinned task slice and uploads a separate artifact/manifest.
Sampling is held constant across modes and models—temperature 0.7, top-p 0.8,
top-k 20 and seed 42—to isolate the reasoning toggle; these values follow
Qwen3's documented non-thinking preset and are not claimed to be optimal for
thinking mode. Each response has a 2,048-token completion cap. In reasoning-on
mode, thinking tokens and the final answer share that cap, so reasoning can
reduce the budget left for the patch. The request client extracts
`reasoning_content` separately and patch extraction strips the
`<think>...</think>` segment before recording the diff. The prediction
importer unwraps a code fence only when its contents are a complete unified
diff and rejects fenced/prose-wrapped responses as patch artifacts. Hosted CI requests use
OpenAI-compatible SSE streaming; the configured request timeout is a
between-chunk inactivity limit, not a whole-response deadline. Failed
requests remain in the prediction JSONL as explicit error records and are
eligible for retry on a subsequent invocation. The workflow records an
incomplete manifest and still uploads logs when either arm fails.

The CI pilot uses `huggingface_hub>=1.2.0` and
`hf_hub_download` against immutable model/dataset revisions so the Hub SDK
can honor its documented `RateLimit`-header-aware retry behavior for HTTP
429 resolver responses. The downloaded model and parquet still must match
their pinned SHA-256 digests; retries do not relax provenance checks.


### Retraining on SWE-bench deficits

Never retrain on the instances you evaluate on. SWE-bench's train split comes
from different repositories than its test sets and carries gold patches, so
`train-data` builds the retraining set from it:

```bash
# the model's own attempts on the train split (for DPO pairs and failure modes)
python scripts/benchmarks.py swebench predict --endpoint ...@my-model \
    --dataset princeton-nlp/SWE-bench_bm25_13K --split train --limit 2000 --out runs/swe/train-preds.jsonl
python scripts/benchmarks.py swebench train-data --dataset princeton-nlp/SWE-bench_bm25_13K \
    --predictions runs/swe/train-preds.jsonl --report my-model.my-model-1.json \
    --exclude princeton-nlp/SWE-bench_Lite princeton-nlp/SWE-bench_Verified \
    --anchors runs/retrain/sft.jsonl --limit 1500 --out runs/swe-retrain
python scripts/finetune.py --model org/base-model --data runs/swe-retrain --method qlora --dpo \
    --max-length 16384 --gradient-checkpointing --out runs/swe-adapter
```

| piece | detail |
|---|---|
| targets | the gold patch in `<patch>` tags, the format `predict` asks for; kept only if it is a well-formed diff |
| failure modes | each train instance the model got wrong is labelled `no_patch` (no diff at all), `malformed_patch`, `wrong_files` (edited none of the files the fix touches) or `wrong_fix` |
| priority | `--report` from a test run says which failure dominates (e.g. mostly empty patches); training instances with that failure come first under `--limit` |
| DPO | gold patch chosen, the model's own patch rejected |
| replay | instances the model already solved, plus `--anchors`, make up the rest at `--deficit-fraction` |
| leakage | `--exclude` drops any instance id that appears in the named test sets |

Retrieval prompts are long (the 13K variants are about 13K tokens), so set
`--max-length` to fit and expect memory to scale with it; `--max-chars` drops
outliers. Measure afterwards on the test set you evaluated before.

## BenchLM.ai and other leaderboards

BenchLM aggregates *published* results across many benchmarks. It is a
leaderboard, not a harness: it says how a vendor's model scored, not how your
local quant or edited copy does. So those numbers are imported as
**reference** stats, shown in Studio's tooltip, and never used by `auto`:

```bash
python scripts/benchmarks.py leaderboard import --file benchlm-export.csv \
    --map qwen3-8b-gguf/qwen3-8b-q6_k=Qwen3-8B --source benchlm
```

The file needs `model`, `benchmark` and `score` columns (`--model-col` etc.
to rename; percentages or 0-1 both work). Benchmark names are mapped to
subjects by keyword (GPQA → science, SWE-bench/HumanEval/LiveCodeBench → code,
AIME/MATH → math, MMLU/SimpleQA → factual, IFEval → writing, MMMU → vision,
ARC/BBH → logic). To measure a model yourself on those suites, use the
harnesses above or TestQA.

## Tested here

The adapters are tested offline: CLIP_benchmark's zero-shot code on a tiny
CLIP (with and without scaling), LiveBench judgment import, SWE-bench
prediction (against a fake endpoint, including resume), report import,
train-data construction (failure modes, priority, exclusion, replay), and
leaderboard import. Real datasets, the SWE-bench Docker harness and LiveBench
runs need network access to Hugging Face and the dataset hosts, which this
environment did not have.


## LittleBit Qwen3-0.6B published quality context — 2026-12-21

The exact GGUF used by the LittleBit client/SWE-bench pilot comes from [GeniusDevam/littlebit-gguf](https://github.com/GeniusDevam/littlebit-gguf) at `9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c`, not directly from a SamsungLabs release. Its README publishes the following Qwen3-0.6B perplexity figures for its trained LittleBit-2 checkpoint:

| Model | WikiText-2 test PPL | C4 validation PPL |
|---|---:|---:|
| LittleBit Qwen3-0.6B (publisher's 0.55-target checkpoint) | 32.70 | 94.26 |
| Dense Qwen3-0.6B Q8_0 reference | 17.90 | 26.85 |
| Qwen3-0.6B Q2_K with importance matrix | 34.38 | 51.15 |

These are publisher-reported results from that project's evaluation, not OmniCortex measurements and not a SWE-bench score. The publisher explicitly cautions that the checkpoint is a research model and underperforms comparable-size alternatives / Q2_K outside its training domain. The poor replies in [LittleBit client E2E #50890373944](https://github.com/HelaFaye/OmniCortex/actions/runs/50890373944) are consistent with that quality risk but do not diagnose its cause by themselves. Do not interpret passing client transport/rendering checks as a quality result.

The GGUF asset is named `q4_k` because its non-LittleBit tensors (including embedding/output-head storage) use Q4_K; the low-bit LittleBit projection tensors are represented in Q1_0. The artifact's separate software repository is MIT licensed, while its README says model weights keep their own license and identifies the checkpoint as CC BY-NC 4.0. See [LITTLEBIT.md](LITTLEBIT.md) and [the source register](licensing/SOURCE_REGISTER.md) for provenance and license boundaries.


### OmniCortex client replay: descriptive repetition, not a benchmark score

The current PR-head client replay [#50897145957](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145957) passed all four client paths, but its responses were poor. A descriptive lexical diagnostic over the captured replies (lowercase alphanumeric word tokens; overlapping 5-grams) found repeated 5-grams covering 79.3% of CLI reply tokens, 56.3% of browser reply tokens and 93.9% of Godot reply tokens. This is not a standardized benchmark or causal diagnosis; it records that passing transport/rendering checks must not be called a model-quality pass. Raw outputs and runner/model provenance are retained in artifact #17480285928.


## SWE-bench LittleBit completion-budget diagnostic — 2026-12-21

The paired prediction run [#50897145855](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855) completed but both reasoning-mode jobs correctly failed the static output-quality gate. LittleBit Q1_0 produced 0/3 patches in each mode; all six replies hit the 2,048-token completion cap and consisted of numeric/repetitive visible output. Dense Q8_0 produced three structurally valid diffs per mode, but each mode had two static quality findings (off: non-progressing loop plus no-op; on: two no-op diffs). No request errors occurred. Artifacts: [off](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855/artifacts/17485877774), [on](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855/artifacts/17485264597).

Server logs show approximately 13.8k–15.1k input tokens and 2.5–2.8 output tokens/second for LittleBit on hosted CPU runners. The prepared BM25 prompt is passed through unchanged; tagged/fenced diff extraction works for dense outputs. LittleBit emitted no patch syntax, so this is presently model-output/budget evidence, not evidence of a parser defect. The follow-up PR-triggered run is intentionally reduced to one fixed task and a 4,096-token budget; manual dispatch retains its three-task, 2,048-token defaults and offers 1/3/5 tasks and 2,048/4,096 tokens. This diagnostic does not change either model pin and does not perform official Docker resolution scoring.

 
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
