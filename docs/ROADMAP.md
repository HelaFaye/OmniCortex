# Roadmap

## LittleBit implementation ownership and integration migration — 2026-12-24

The LittleBit implementation workstream is moving to the maintained [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) fork. Its reviewed `main` pin `b6acb8ef8159e4a394c43edaac54134b653435d9` matches SamsungLabs/LittleBit `main` and is 15 commits beyond OmniCortex's former runtime pin. The fork inherits CC BY-NC 4.0; this is an ownership/workflow boundary, not a license change or grant of commercial rights.

The integration is proposed in [OmniCortex PR #69](https://github.com/HelaFaye/OmniCortex/pull/69), currently draft and unmerged. The fork's maintenance policy is proposed in [HelaFaye/LittleBit PR #1](https://github.com/HelaFaye/LittleBit/pull/1), also draft and unmerged. PR #69's current head and changed-file inventory are in [STATUS.md](STATUS.md).

**Current blocker:** exact-head client, Android, and tests workflows repeatedly failed before any steps or logs appeared ([latest client #51664502348](https://github.com/HelaFaye/OmniCortex/actions/runs/51664502348), [Android #51664502404](https://github.com/HelaFaye/OmniCortex/actions/runs/51664502404), [tests #51664502350](https://github.com/HelaFaye/OmniCortex/actions/runs/51664502350)). A targeted pytest retry also reproduced it. Current repository metadata reports OmniCortex as public, and the three workflow definitions are active; standard hosted-runner billing is therefore not the leading explanation. Do not alter workflow code speculatively; check repository Actions policy and runner/account restrictions first. Keep PRs draft until actual exact-head CI passes. See [STATUS.md](STATUS.md) and [LITTLEBIT_HANDOFF.md](LITTLEBIT_HANDOFF.md).

Keep LittleBit algorithms, trainer, inference loader, checkpoint serialization and implementation-level tests in the fork. Keep OmniCortex orchestration, matched evaluation, quality gates, reporting and product surfaces here. Dated SamsungLabs pins in benchmark/handoff entries remain historical unless an entry explicitly describes the current dependency.

**After the migration:** plan a clean-room, independently licensable low-bit training/inference implementation in a separate repository, not inside the CC BY-NC fork and not by porting its implementation. First author an independent design specification, record provenance, inventory dependencies/assets, and obtain patent/freedom-to-operate review before commercial or licensing claims. The sequence and technical acceptance gates are tracked in [issue #68](https://github.com/HelaFaye/OmniCortex/issues/68). Do not start implementation until the fork migration and current integration quality/provenance gates are complete.

## Next coding-model qualification — 2026-12-21 PST

Next planned experiment: official Qwen2.5-Coder-7B-Instruct GGUF, same-source FP16 / Q8_0 / Q4_K_M comparison. The exact model revision, hashes, Apache-2.0 provenance, dataset pin, five-task protocol and MI50 gates are captured in [SWEBENCH_CODING_MODEL_HANDOFF.md](SWEBENCH_CODING_MODEL_HANDOFF.md).

The first stage is prediction-only on five identical ordered BM25 test tasks. No score is claimed from that subset. Use the existing SWE-bench predictor; preserve per-arm server logs, raw JSONL and a separate hardware inventory immediately before each model load. Run on the physical Orange Pi + MI50 using the pinned mx-llama.cpp/HIP stack only after the gfx906 smoke and full backend parity gates pass. Do not use hosted CPU CI for the 15.2 GB FP16 reference: its standard worker memory is not appropriate for this model and does not qualify gfx906.

The model run has **not** been started. The documentation branch does not alter `main`. A failed FP16 load must be retained as a failed highest-fidelity arm; do not silently replace it with Q8_0. If the five-task results contain useful reviewable patches, predeclare a larger follow-up before running it. Official resolution scoring remains a separate, properly provisioned Docker-harness gate.

---

## Current main status — 2026-12-21 PST (workflow timestamps 2026-12-22 UTC)

The two active engineering PRs are now merged:

- PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) at `a211ab6038ee595ad497c1ef482eaae7ae1768c5`: paired SWE-bench Lite prediction pilot, LittleBit/client hardening, Android emulator fixes, regression tests, and artifact/provenance handoffs.
- PR [#59](https://github.com/HelaFaye/OmniCortex/pull/59) at `13a468cec43661fe7ecd39949c479c633194ceb8`: explicit macOS PyInstaller architecture targeting and a fail-closed five-executable thin-architecture gate.

**Software gates:** PR #57 tests [#50932728995](https://github.com/HelaFaye/OmniCortex/actions/runs/50932728995) passed (pytest 1,178 passed / 36 skipped / 6 warnings plus listed integration, model-import/checkpoint and client tests). Android [#50932728988](https://github.com/HelaFaye/OmniCortex/actions/runs/50932728988) passed 14/14 emulator checks; QR decode remains unverified. Client E2E passed request/transport/rendering but not semantic model quality. Re-describe completed with low accuracy. The paired SWE-bench pilot [#50932729002](https://github.com/HelaFaye/OmniCortex/actions/runs/50932729002) is a completed negative one-task prediction diagnostic; no official Docker resolution score exists.

**Binary gates:** PR #59 tests [#50939319131](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319131) passed all required jobs. Binary matrix [#50939319074](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074) passed all target/extension jobs, including Linux ARMv7/QEMU, macOS x64, and macOS ARM64. All five macOS x64 executables independently verified as thin Mach-O x86_64; all five macOS ARM64 executables independently verified as thin Mach-O arm64. Both ZIP hashes matched GitHub artifact digests.

**Next work:** select a coding-capable model for future SWE-bench runs and use an appropriately provisioned Docker scoring environment. Continue hardware-specific MI50/gfx906 and Orange Pi qualification separately; hosted CPU jobs do not establish accelerator support, physical compatibility or performance. Do not promote LittleBit Q1_0 from the client E2E or negative SWE-bench pilot.

Post-merge `main` tests [#50951548519](https://github.com/HelaFaye/OmniCortex/actions/runs/50951548519) passed all 11 jobs on `ff50b65f4863fab1c84b8a1562725abf6de6c4b2`. The initial PR #60 exact-head tests [#50953811854](https://github.com/HelaFaye/OmniCortex/actions/runs/50953811854) passed all 10 executed jobs; the optional mx CPU snapshot was skipped. The follow-up runbook command-clarity edit requires its own exact-head CI. No target hardware or model inference has been qualified.

---

---

The plan for the next stages, and how far each item has got. [STATUS.md](STATUS.md) says where things stand
today; this file holds the longer plan, from the engineering spec of 2026-11-23 and the audit that came with it.

**How to read it:**
- Each phase builds on the ones before it, and phases run in this order unless you reorder them.
- Every item has a status: **done**, **partial** (part of it exists; what is missing is said), or **planned**.
- **Check on hardware** marks a claim that has to be measured on the real card before it is relied on.

**Rules that hold throughout:**
- **API keys** (a teacher's, such as DeepSeek's) come only from environment variables or a protected config file.
  They never go into datasets, logs, manifests, job records or reports.
- **Nothing is promoted without a gate.** A trained adapter, a new quant or an automatic change is kept only if
  it passes the acceptance gate (phase 2), and the gate's report is kept with it.
- **Credits:** every model, dataset, paper and tool that a phase uses goes into [CREDITS.md](CREDITS.md) in the
  same pull request.
- **Model-run hardware provenance:** every model execution (inference/serving,
  training/fine-tuning, weight conversion, evaluation and benchmarking) must
  capture the actual runner immediately before model loading. Retain JSON and
  Markdown beside logs/artifacts, and bind manifests by filename, schema, UTC
  capture time and SHA-256. Capture matrix jobs/retries independently. Current
  CI lanes are guarded by `tests/test_runner_hardware.py`; local/manual runs use
  `scripts/runner_hardware.py`. See [CI_RUNNER_HARDWARE.md](CI_RUNNER_HARDWARE.md).

## Target setup

The setup the spec is written for:

| Part | Choice | Notes |
|---|---|---|
| Teacher | DeepSeek V4.1 Flash, through an OpenAI-compatible API | the audit gives the endpoint as `https://api.deepseek.com/v1@deepseek-flash`; confirm the model id against DeepSeek's model list before use |
| Student | Qwen3.8-27B (dense) or Qwen3.6-35B-A3B (mixture of experts) | |
| Card | 32 GB (MI50 32 GB) | the 27B at 4 to 5 bits fits for inference; see the training notes |
| Context | 200K to 262K tokens, Q8_0 KV cache | the KV size depends on each model's attention layout: measure with **Memory budget** (`vram_budget`), don't assume |

**Training on one 32 GB card (check on hardware):**
- A 27B dense model in FP16 is about 54 GB of weights, and the 35B-A3B about 70 GB, so neither trains in FP16 on
  one 32 GB card, not even with LoRA. The options:
  - shard the FP16 base over several cards (DeepSpeed ZeRO-3 or FSDP);
  - train LoRA on a GPTQ or AWQ base (ZeRO-2 is enough);
  - distil into a smaller student.
- bitsandbytes doesn't run on gfx906, so QLoRA isn't available there. `finetune.py` already refuses QLoRA on ROCm
  and says so.

## Historical qualification snapshot (2026-12-21; superseded by active gates above)

PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) is still draft and unmerged. Its current code-bearing head is `80b931f474312107326c62da98a0e973d7ef06f6`; the current documentation-only head is `fb0bcdcac2811e825f318594000519b269a3aff1`.

**Software and platform validation:** tests workflow [#50897145808, attempt 2](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145808) passed with pytest 1,175 passed / 36 skipped / 6 warnings. Browser Playwright, Godot, Kivy/Xvfb, llama.cpp integration, real published LittleBit HF CPU load/generation, dense Qwen3 Q6_K import, and Linux x86-64 / Windows x64 / macOS ARM64 installers passed. The initially cancelled macOS ARM64 installer job passed when retried individually. The optional mx CPU slot snapshot was skipped. Binary workflow [#50897145793](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145793) passed all 10/10 platform and extension jobs, including Linux ARMv7 and macOS ARM64. Android workflow [#50897145946](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145946) passed APK build and emulator self-test (14/14); the Google Play Services QR module was still downloading and the paste-link fallback was shown, so successful QR decode is not claimed.

**Client integration versus model quality:** current-head real-model E2E [#50897145957](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145957) passed CLI, Studio browser, native Godot and Kivy journeys. Captured answers were repetitive and semantically poor. This validates model discovery, request/stream transport and rendering only; it is not a model-quality result. The third-party Qwen3-0.6B LittleBit-2 checkpoint publisher reports substantially higher perplexity than its dense Q8_0 reference (WikiText-2 32.70 vs 17.90; C4 validation 94.26 vs 26.85). Keep this checkpoint-quality issue separate from UI defects and preserve the raw outputs.

**Upstream and hardware boundary:** the active SamsungLabs/LittleBit pin is `8d119d30b64c25f8750f82cceeb7bd0044221b78`, 15 commits behind upstream main `b6acb8ef8159e4a394c43edaac54134b653435d9` as checked 2026-12-21. The newer upstream has safer loading/checkpoint handling, Transformers 5 compatibility, resumable training and optional chunked KD loss, but still hard-codes BF16 training. Do not advance the pin in this PR; review it separately. LittleBit training on MI50/gfx906 remains blocked until a precision adaptation is reviewed and numerically/hardware validated.

**Current experiments:** REA workflow [#50897145933](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145933) completed with low results: evidence mode 1/10 fully correct (mean 0.233; two response rows with made-up file names), no-evidence mode 0/10 (mean 0; nine refusals), zero request errors. The paired SWE-bench Lite CPU pilot [#50897145855](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855) has generated the LittleBit Q1_0 predictions in both reasoning modes and is currently generating dense Q8_0 references. It is prediction-only; Docker resolution scoring is intentionally not attempted. Update [STATUS.md](STATUS.md), [SWEBENCH_HANDOFF.md](SWEBENCH_HANDOFF.md) and [LITTLEBIT_HANDOFF.md](LITTLEBIT_HANDOFF.md) with artifact-backed results after that run completes. No MI50/ROCm qualification is established by any of these hosted CPU jobs.

**Merged serving implementation (updated 2026-12-04):** PR #12 merged into
`main` at [`d2bb584`](https://github.com/HelaFaye/OmniCortex/commit/d2bb584df721cd8181a5390dbe40047e5fe8c8e0). Post-merge main workflow
[#47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214)
passed all four jobs: pytest (978 passed, 34 skipped, 7 warnings), Browser UI
(1 passed), generic llama.cpp integration (17 passed, 2 optional Docker skips),
and pinned mx CPU snapshot integration (11 passed). The latter rebuilt the
pinned mx CPU server because its exact cache key was not present, then verified
live save/restart/restore. Completed binary matrix
[#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996)
passed 10/10 target jobs. Physical hardware promotion gates remain outstanding.
### Persistent sessions and Proxmox / MI50 serving — merged PR #12

**Status: merged into `main` at [`d2bb584`](https://github.com/HelaFaye/OmniCortex/commit/d2bb584df721cd8181a5390dbe40047e5fe8c8e0); post-merge software/CPU CI passed;
physical MI50/HIP and target-workload qualification remain outstanding.**

PR #12 added the fixed-workload `solo`, `switch` and `concurrent` session
harness, exact per-slot snapshots and bounded process-restart resume, pinned mx
integration, and fail-closed Proxmox LXC planning/checking. Post-merge main run
[#47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214)
passed pytest (978 passed, 34 skipped, 7 warnings), Browser UI (1 passed),
generic llama.cpp integration (17 passed, 2 optional Docker skips), and pinned
mx CPU snapshot integration (11 passed). That mx job had a cache miss and
performed a fresh pinned CPU build before the integration. Binary matrix
[#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996)
passed all 10 target jobs. Hosted checks do not replace physical MI50/HIP,
GPU offload, target semantic isolation or performance qualification.
### LittleBit quantization — merged PR #13

**Status: integration merged to `main` at `3f8e587`; exact PR-head CI passed; real
model-pair evidence, H-Neuron/CETT and hardware qualification remain outstanding.**

LittleBit is a separate Hugging Face/PyTorch QAT and checkpoint path, not a
GGUF/llama.cpp quantizer. The branch pins SamsungLabs/LittleBit at
`8d119d30b64c25f8750f82cceeb7bd0044221b78` (CC BY-NC 4.0). The merged feature head includes the current main commit as a second parent. Its
exact-head workflow [#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430)
passed pytest (934 passed, 33 skipped, 7 warnings), Browser UI (Playwright; 1 passed),
and llama.cpp integration (17 passed, 2 optional Docker checks skipped).

The integration includes the upstream training/evaluation wrapper, safe
packed-safetensors inspection, manifests and Studio jobs. Training resolves a
Hub model ID to an immutable commit SHA and fingerprints the downloaded model
tree before and after training. It derives the exact upstream tokenizer-cache
key and fingerprints the prepared tokenized dataset cache. The raw C4/Wikitext
source revision selected by upstream `load_dataset` defaults is not separately
pinned; the prepared cache hash identifies the actual tokenized data consumed.

Three preliminary comparison components are present:

- **Next-token distribution fidelity:** local safetensors-only reference and
  LittleBit checkpoints; architecture/tokenizer checks; full-vocabulary
  forward KL, top-1 agreement and teacher-forced perplexity over identical
  token IDs. Its report remains a preliminary schema, not the full
  `scripts/accept_gate.py` report. The fixed 32-line corpus and 1,024-token cap
  are smoke-scale.
- **Paired TestQA retention:** `scripts/littlebit_testqa.py` and the Studio
  job use existing graders for reasoning, QA, constraints and canaries.
  Code-execution and image tasks are excluded; generated code is not executed.
  Reports separate confident mistakes, new abstentions, canaries and errors.
- **Frozen HF Truth Probe transfer:** `scripts/littlebit_truth_transfer.py`
  keeps the reference-trained probe fixed while scoring identical labelled
  held-out answers on both models. The bundled 30-row set is a starter, not
  representative validation. The existing probe format has no training-row
  fingerprint, so holdout disjointness remains operator-asserted.

The read-only `scripts/littlebit_acceptance.py` aggregator and Studio job
combine all three reports. It rejects mismatched schemas, upstream revision,
fully hashed reference/LittleBit checkpoint files, tokenizer, architecture,
quantization metadata or inconsistent metrics, then re-applies the existing
default/strict thresholds. It deliberately cannot return **accept** yet:
HF H-Neuron/CETT activity drift and classifier flag flips are unmeasured;
base-weight identity and probe/reference identity are label-matched or
operator-asserted rather than cryptographically established. Passing the
available metric lanes therefore remains **review**. A measurement failure
or incompatible/missing inputs is rejected.

The pinned upstream loader enables Transformers `trust_remote_code=True`.
All execution entry points retain explicit default-deny opt-ins; this is
operator acknowledgement, not sandboxing. The upstream trainer hard-codes
BF16 for student/teacher training and saved parameters. MI50/gfx906 training
remains blocked pending a reviewed, numerically validated FP16/FP32 adaptation.

### Hosted CPU performance microbenchmark (2026-12-19)

A dedicated, path-gated `littlebit_cpu_benchmark` job in `.github/workflows/tests.yml` measures prompt-processing and generation throughput for
an independently published Qwen3-0.6B LittleBit GGUF checkpoint versus a pinned Qwen3-0.6B Q8_0 reference.
Both models are SHA-256 pinned; the patched GGUF runtime and llama.cpp submodule are pinned to immutable
commits. The path-gated PR job is isolated from routine pytest; the lane also runs on main pushes and on manual `workflow_dispatch` of the existing tests workflow. Three independent Ubuntu 24.04 hosted-runner replicas are configured per PR run, with 20 fresh-process AB/BA pairs each; reports include replica ids, CPU/ISA fingerprints and effective CMake build settings and upload per-run
JSON/logs, median/mean/spread, elapsed time and peak RSS. The first full benchmark job passed on PR #56's initial code head in [exact-head run #50584511540](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540): five alternating AB/BA pairs completed (10 fresh-process trials, zero failures), with raw JSON/Markdown and logs in [artifact 17349232239](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540/artifacts/17349232239). On the hosted AMD EPYC 9V45 x86-64 runner (four logical CPUs exposed), median LittleBit (runtime-reported Q1_0) versus Qwen3 Q8_0 results were 266.38 vs 304.81 tok/s prompt processing (0.874x), 108.45 vs 58.15 tok/s generation (1.865x), 309,676 vs 717,368 KiB peak RSS (0.432x), and 131,172,416 vs 639,446,688 bytes file size (0.205x). This is a mixed performance observation, not a quality-equivalent comparison. The release asset filename ends in `q4_k`, but llama-bench reports `qwen3 0.6B Q1_0`; upstream docs specify Q1_0 compressed projection tensors. This is a performance-only, CI-host-specific
microbenchmark; it is not OmniCortex's official HF/PyTorch LittleBit trainer, model-quality validation,
TTFT/server performance, MI50/gfx906 qualification or physical hardware evidence. The checkpoint publisher
labels its model experimental and low quality. See [LITTLEBIT.md](LITTLEBIT.md) for exact pins and limits.

### LittleBit from GGUF (exploration, 2026-12-07)

PR #42 merged this dense Qwen3 Q6_K import path into `main` at [`8c56762`](https://github.com/HelaFaye/OmniCortex/commit/8c56762850a2718e3d312c921f5616924882f9ce). Exact-head CI [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419) verified the pinned `lmstudio-community/Qwen3-0.6B-GGUF` file, imported/dequantized all 311 tensors, exported BF16 safetensors, reloaded the checkpoint and passed a CPU forward pass. This validates the pinned dense Qwen3 import path only; it is not recovery of original HF weights and does not demonstrate LittleBit training, quality/fidelity or accelerator support. Qwen3-MoE, Qwen3-VL, Qwen4 and DeepSeek-V4 require independent tensor coverage, tokenizer/config checks and parity tests. See [LITTLEBIT_GGUF.md](LITTLEBIT_GGUF.md) and [LITTLEBIT_GGUF_HANDOFF.md](LITTLEBIT_GGUF_HANDOFF.md).

| Qualification item | Current status |
|---|---|
| Upstream pin, license and attribution | pinned; external, CC BY-NC 4.0 |
| Training input provenance | immutable Hub model commit and full model-tree hashes; exact prepared tokenized-cache hash; raw dataset source revision not independently pinned |
| Safe checkpoint inspection | JSON and safetensors-header inspection, packed-factor/shape pairing, optional shard hashes; no pickle loading |
| Next-token fidelity | evaluator implemented; synthetic tests only; no real model comparison |
| Paired TestQA retention | CLI, Studio job and synthetic helper tests; no real pair evaluated |
| Frozen Truth Probe transfer | CLI, Studio job, synthetic helper tests and 30-row starter holdout; no real transfer result |
| Candidate-quality assessment | cross-report identity and threshold aggregation implemented; review-only pending H-Neuron/CETT and stronger base/probe provenance |
| Probe/reference and holdout provenance | model identity labels and operator assertions; no immutable base-weight match or probe training-row fingerprint |
| Remote code trust | default-deny opt-ins at CLI and Studio execution entry points |
| MI50/gfx906 training | blocked by upstream BF16-only trainer |
| Serving / GGUF / physical GPU | unqualified |

Do not infer numerical quality, model-family coverage or hardware support from
wrapper tests, synthetic fixtures, a process exit code or a small smoke
corpus. Real matched-checkpoint experiments and complete acceptance evidence
are required before promotion.

## Phase 0: interface review and quick starts (2026-11-23)

**Status: done; merged via PR #11 on 2026-12-02.**

**What was reviewed:**
- the sidebar (Chat; Models; Docs; Tools; Tasks; Studio; Connect; Add-ons; System; Setup; Settings);
- the Jobs list: about 110 jobs in 13 groups;
- the help menu;
- the standard use cases.

**Findings:**
- **The sidebar is clear;** its labels match what people come to do.
- **Jobs is the hard part.** It holds about 110 jobs, named by method ("Deficit dataset", "SAGE", "CETT"), so
  someone with a goal ("make this model better at my code") has to know the method first.
  - **Fix:** task-first [QUICKSTART.md](QUICKSTART.md) guides, linked from the top of Jobs and from the help
    menu. Each step opens its job with the form already filled in.
  - **Decision:** the Jobs labels themselves stay as they are for now, as the audit advised. Renaming them would
    break people's habits and the docs.
- **Asking about a repository took one upload per file.** The Docs tab now adds a whole folder, keeping each
  file's path. On the command line: `rag.py add --folder`.
- **Lab's "Open in Jobs" buttons opened the job list, not the job.** They now open the job.
- **Left for later, then done on 2026-11-30:**
  - the two snapshot jobs are now *Environment: record a snapshot in Studio* and *Environment: export a snapshot
    file*;
  - the older pages' own rows of links are gone, so the sidebar is the only navigation;
  - every heading is the page's sidebar name;
  - the add-on pages group is called *Extras*, no longer a second *Add-ons*;
  - Setup no longer scrolls sideways on a phone.
- **Still open:** the Retrain group mixes data, training, merging and quantizing jobs.

**The six quick-start paths:**
1. ask about a repository;
2. fix or extend one;
3. measure coding ability;
4. improve weaknesses;
5. adapt a model to a repository (waits on phase 1);
6. prepare for deployment.

## Phase 1: adapt a model to a repository ("parametric context distillation")

**Status: partial.** `scripts/repo_adapt.py` ([REPO_ADAPT.md](REPO_ADAPT.md)) does the scan, the questions, the
judge, the mix, the manifest, staleness and the size check, as two jobs. It reuses what exists:
- `deficits.py`: teacher, verification, replay, holdout;
- `finetune.py`: LoRA;
- `merge_export.py --lora-gguf`;
- Studio's LoRA hot-swap and scale;
- `truth_probe.py`.

| Item | Status |
|---|---|
| **Repository scanner:** files, symbols, public interfaces, build files, tests; the same skip rules as the Docs folder import | done (`repo_adapt.py`: Python by its parser; JavaScript and TypeScript, Rust, Go, C and C++ headers, Java, Kotlin, C# by pattern) |
| **Questions grounded in the source:** the teacher writes question-and-answer pairs, each citing the file and lines it rests on | done |
| **Judge:** a pair is kept only if its answer is supported by the cited source (a second teacher pass, or a check that runs the code) | done |
| **Provenance manifest:** for each pair, the repository, commit, files and lines, teacher, judge verdict and time; no keys | done |
| **Expiry:** the adapter records a fingerprint of the repository's core interfaces and the git commit. When the interfaces change, Studio says the adapter is stale. Commits that don't touch them don't expire it | done |
| **Training mix:** 85% repository pairs and 15% general replay, so the model doesn't forget what it knew (`deficits.py`'s own default is a 25% deficit share, for failures) | done (too little replay is a warning) |
| **LoRA:** rank 16 or 32; exported as a GGUF LoRA so Studio can switch it on per chat; a size check refuses an adapter larger than its budget | partial (the LoRA, the export, the hot-swap and the size check exist; a Studio indicator for a stale adapter is planned) |
| **Truth-probe calibration check:** the base model's probe still reads the adapted model (AUROC drop within the gate's limit) | partial (`quant_fidelity.py`'s truth transfer does this for quants; it will reuse it) |
| **Tests:** the scanner, the manifest, expiry against real git histories, and the mix ratios | done (`tests/test_repo_adapt.py`, with a fake teacher; a trial with a real small teacher is in REPO_ADAPT.md) |
| **API keys from the environment only** | partial: done in `repo_adapt.py` (`--key-env`; the tests check that no output holds the key). `deficits.py` still takes `--api-key` on the command line, where job records and the process list can see it; move it to the same scheme |

## Phase 2: one acceptance gate

**Status: partial.** The gate itself is done (`accept_gate.py`). Training-side guards, the CI mocks and the
diff view are left. Before it, two gates existed:
- `retrain_gate.py`: fixed against broken items on the holdout;
- `quant_fidelity.py`: what a quant kept.

The plan is one gate that any change (a retrain, an adapter, a quant, an automatic change) must pass, with one
report.

| Item | Status |
|---|---|
| **Holdout fixed against broken items,** per subject | done (`retrain_gate.py`) |
| **Next-token KL and same top token** against the reference | done (`quant_fidelity.py`) |
| **TestQA answers lost,** judged by their 95% interval | done |
| **H-neuron drift and truth-probe AUROC transfer** | done |
| **One gate over every report:** retrain, quant fidelity and repository adapter; accept, review or reject | done (`accept_gate.py`, [ACCEPT_GATE.md](ACCEPT_GATE.md)) |
| **A strict preset:** truth-probe AUROC drop at most 0.02 (the default is 0.05) | done (`--preset strict` in `accept_gate.py` and `quant_fidelity.py`) |
| **KL anchor during training:** a KL penalty against the base model's outputs on replay data | done (`finetune.py --kl-anchor`, LoRA and QLoRA; [RETRAINING.md](RETRAINING.md)) |
| **Collapse guardrails:** stop training when output diversity, abstention rate or KL to the base moves past a limit | done (`finetune.py --guard-every`; also empty replies and a NaN loss; exits 5) |
| **Mock `llama-cett-dump` and judge fixtures,** so CI runs the whole gate without a model | partial (the integration test builds a tiny model; the mocks are planned) |
| **Cross-quant regression diff view:** item by item, which answers each quant gained and lost, side by side in Studio | planned |

## Phase 3: training on MI50 (gfx906)

**Status: planned.** It needs the hardware to verify.

| Item | Status |
|---|---|
| **FP16 LoRA** on gfx906, which has no bf16, with [STATUS.md](STATUS.md)'s fp16 range check (item 4) before training | planned |
| **SimPO and ORPO** preference training: no reference model, so it fits more easily | planned |
| **DeepSpeed:** ZeRO-2 for a GPTQ or AWQ base, ZeRO-3 for an FP16 base over several cards | planned |
| **Capability flags** in `profiles/hardware`: bf16, fp16, int8 dot products, flash attention, xGMI, bitsandbytes. Jobs read them to refuse what a card can't do | partial (the profiles exist; the flags are planned) |
| **Hybrid MI50 + M10 cluster:** a scheduler that gives each card what it does well. The producer and consumer SimPO pipeline: the M10s generate candidate replies (inference only), and the MI50s train | planned |
| **xGMI notes:** what multi-MI50 links do and don't speed up. llama.cpp's tensor split doesn't use xGMI collectives, and AllReduce over xGMI is unverified | planned (check on hardware) |
| **`GGML_CUDA_DISABLE_GRAPHS`:** confirm whether it applies to HIP builds before any profile sets it | planned (check on hardware) |

## Phase 3A: qualify and optimize gfx906 inference

**Status: partial, hardware gates pending.** This is an inference-and-systems workstream alongside Phase 3's training work. It uses the pinned
`amd-gfx906-mx` profile and `mxxm-t/mx-llama.cpp`; it does not replace that engine or assume another gfx906
engine's kernels are drop-in compatible. The ROCm build, backend-op parity executable, and Proxmox LXC deployment
path are now wired and covered by simulated/CPU tests. Physical MI50 results are still required before a setting
or performance claim is promoted. Routine development and hosted CI are deliberately CPU-only; see [GFX906_INFERENCE_HANDOFF.md](GFX906_INFERENCE_HANDOFF.md) for the deferred, operator-run MI50/HIP build, backend-op parity and GPU session-snapshot tests.

**Why this is separate from training:** the current profile builds a gfx906-targeted HIP engine and enables
`GGML_HIP_GRAPHS`, but [STATUS.md](STATUS.md) records the GPU path as untested on hardware. The existing
[`engine_optimizer.py`](../scripts/engine_optimizer.py) measures settings, but it does not by itself provide a
frozen, source-attributed workload and a complete hardware/build provenance record. The next step is to establish
a trustworthy baseline before attempting more kernel or transport changes.

| Item | Status |
|---|---|
| **Pin the inference stack:** record the mx-llama.cpp commit, OmniCortex integration patches, ROCm/hipcc/clang, rocBLAS and driver versions, CMake options, model/tokenizer hashes, and effective server configuration for every run | partial; built-in profile pins mx commit `557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08` and fixed CMake flags, but host ROCm/driver and model-run provenance remain uncollected |
| **Hardware qualification:** inventory each card, VRAM, PCIe topology, peer capabilities, host RAM/cgroup limits, CPU affinity, clocks, power, temperatures and available RAS/ECC counters; reuse `hostcheck.py`, `vram_budget.py` and the hardware-profile code rather than creating a second inventory system | partial; host/VRAM checks and a simulated RK3588 Proxmox LXC plan exist, but actual gfx906 runtime, topology, GTT coherency and thermal behavior are not qualified |
| **Proxmox LXC deployment:** pass host-owned KFD/render devices into an unprivileged arm64 container, mount ROCm read-only, preserve non-coherent PCIe settings, and verify the runtime before the pinned mx build | partial; simulated RK3588/MI50 plans require actual host `/dev/dri/renderD*` nodes rather than sysfs entries alone, the container check requires KFD plus a render node and a visible ROCm agent, and binding diagnostics identify VFIO vs unbound states; PR #25 merged CPU-set/port/GID/mount-source validation at `6850603` and exact-head run #47242951451 passed 993 pytest tests (34 skipped, 7 warnings), Playwright and llama.cpp integration; real Proxmox/MI50 operation remains untested |
| **Frozen benchmark corpus:** freeze distinct prose, code-generation, code-edit and long-prompt inputs; store token IDs, rendered prompt/template identity, model and tokenizer revisions, source attribution, and SHA-256 manifests | planned |
| **Persistent-server measurement:** warm the same resident engine with distinct inference requests; measure prefill and decode separately at fixed prompt/output sizes; verify zero cross-request prefix/KV reuse or report actual reuse; retain per-request raw records | partial; `engine_optimizer.py` already warms and repeats requests, but uses generated filler and is a tuning tool, not a frozen comparison protocol |
| **Session retention and batched decode:** measure per-session state retention independently from prefix reuse, then concurrent decode across independent sessions; record prompt work avoided, first-token latency, per-session and aggregate throughput, slot memory and evictions | planned; the UI exposes `parallel`, but the current optimizer hardcodes one slot and disables request prompt caching |
| **A/B/A comparison and result schema:** run baseline, candidate, then baseline again with the same frozen inputs and effective settings; retain medians, dispersion, token counts, request wall time, startup time and all raw records | planned |
| **GPU correctness gate:** run the fork's backend-operation tests on the actual GPU, compare representative operations with CPU references, and compare deterministic token streams before accepting performance-only changes | partial; profile/build helper now optionally builds `test-backend-ops` and `docs/MX_LLAMA.md` documents the HIP smoke and ROCm-vs-CPU parity sequence; no physical gfx906 execution is verified |
| **HIP graph qualification:** test the exact HIP runtime's capture, replay, update, pinned-host input refresh, event dependencies and any peer-copy nodes used by the engine; compare graph-enabled and disabled paths for output correctness and end-to-end benefit | partial; `GGML_HIP_GRAPHS=ON` is already in the profile, but its actual behavior and benefit on the target host have not been measured |
| **rocBLAS prefill tuning experiment:** only if profiling shows rocBLAS-backed GEMMs are material, enumerate candidates by exact shape and token bucket, validate numerical output, and generate a tuning table guarded by gfx906 and the full rocBLAS version | planned; no tuning result or static table is to be assumed portable |
| **MoE and host-I/O diagnosis:** record expert-cache hits/misses, CPU fallback work, page faults, I/O wait, thread placement and stall durations; compare thread counts against the actual cpuset; evaluate random-access advice only for measured random-read paths | partial; the engine options and MoE-cache tuner exist, but the complete MI50-side diagnosis is not integrated |
| **Speculative decoding economics:** report draft proposals, accepted tokens, verification work, latency, throughput and memory cost; compare against non-speculative decode on identical workloads | partial; mx-llama.cpp already has MTP and recurrent-state optimizations, but OmniCortex has not qualified their net benefit on its hardware |
| **Thermal and reliability guard:** log available sensors and RAS/ECC counters during sustained runs; abort on sensor loss, hardware errors, resets, unexplained stalls or the host's configured thermal/power safety limit; keep stock clocks and timings for the initial baseline | planned |
| **Promotion and reporting:** publish the reproducible run bundle, keep experimental flags opt-in until qualified, and require the existing [acceptance gate](ACCEPT_GATE.md) whenever numerical behavior, quantization or model quality changes | planned |

### Measurement contract

The benchmark must distinguish model loading, runtime warm-up, filesystem cache state, and prefix/KV-cache reuse. A newly
started process is not automatically a cold filesystem-cache run. Use different frozen prompts for warm-up and
measurement so that repeatedly reusing one prefix does not masquerade as general prefill throughput. A practical
first suite is 12 distinct PP2048 warm-up requests followed by independent PP2048/4096/8192/16384 measurement
requests, with a fixed output budget (initially TG256) and at least three scored repetitions where runtime permits.
The exact suite and its hashes become a protocol version; do not change it between A/B arms.

Record actual token counts from the engine, not character-based estimates. Report pooled prefill tokens divided by
prefill time and generated tokens divided by decode time, plus per-request wall time. Preserve early EOS, failed
requests, timeouts and incomplete runs; do not silently replace them or score a partial suite as complete. Keep
thinking mode, sampler, speculation, context, KV types, batching, slots and cache policy fixed within a comparison.
When reuse cannot be disabled, record engine-reported reused tokens and label the run accordingly.

A deterministic performance-only change should preserve greedy token IDs. Where an optimization changes floating-point
order and exact equality is not an appropriate operator-level criterion, define a numerical tolerance first and run the
existing quality/fidelity gate; do not silently waive correctness. A speculative path must be compared with the matching
non-speculative path, and acceptance rate alone is not evidence of a speedup.

### Session retention and batched decode

Treat these as three separate mechanisms, not one generic "KV cache" feature:

1. **Prompt-prefix reuse** reuses matching prompt tokens across requests. It is useful for shared system prompts and repeated documents, but it is not proof that a conversation's full live state remains resident.
2. **Session retention** keeps a conversation's KV and any architecture-specific recurrent state available for its next turn, avoiding a full replay of that conversation's history.
3. **Batched decode** schedules tokens from multiple active sessions together. This can amortize dense/shared weight reads, but it consumes additional per-session state and may increase the number of distinct routed MoE experts touched in each window.

The current mx-llama.cpp server documents parallel slots, continuous batching, a unified KV pool, idle-slot caching and prompt-cache controls. OmniCortex's option table exposes `parallel` and some prompt-cache controls, but not the full slot/cache surface. More importantly, `engine_optimizer.py` starts the server with `-np 1` and sends `cache_prompt: false` on its benchmark request. It therefore cannot measure the intended session-retention path as written. Keep that optimizer as the single-request tuning tool; add a separate persistent-server session workload to the frozen benchmark harness.

Use a fixed engine binary and model, and begin with two slots:

| Arm | Workload | What it isolates |
|---|---|---|
| A | One conversation, one turn at a time, one slot | Cold/replay baseline |
| B | The same conversation over multiple turns, one slot, prompt caching enabled | Prompt-prefix reuse without concurrent sessions |
| C | Two independent conversations alternated, two slots | Whether each conversation survives the other session's activity |
| D | One long conversation with a short unrelated side request between turns | Whether auxiliary requests evict the main session |
| E | Two independent conversations generating simultaneously, two slots | Batched decode and aggregate throughput |
| F | The same two-session workload with retention and batched decode together | Combined behaviour; compare against C and E |

Only raise the slot count after measuring memory and confirming the two-slot case is stable. Do not assume that `parallel=2` or `parallel=4` is beneficial merely because aggregate throughput rises.

For every request, retain: session ID, slot ID, admission/restore path, actual prompt and generated token counts, engine-reported reused tokens, TTFT, prompt/decode time, per-session tok/s, aggregate generated tok/s, request wall time, peak VRAM/RAM, and slot eviction/restore counters where available. Record whether a request was admitted to an idle slot, resumed from a retained slot, restored from a prompt cache, or recomputed from scratch.

The acceptance gate must include:
- greedy token-by-token equality between each session run alone and the same session under the multi-session schedule;
- correct continuation after alternating sessions, slot eviction and restore;
- isolation after cancellation, early client disconnect and session completion (no token or state leakage between sessions);
- measured single-session regression as well as aggregate throughput and switching latency;
- measured slot memory at the exact model, context length and KV type.

Keep model quantization, KV precision, sampling, speculation, prompt template, cache settings and context fixed within each A/B/A comparison. First measure without speculative decoding; test MTP in batched slots only as a separate axis because each slot may require additional draft state and the engine may impose compatibility limits. A high aggregate rate is not a win if individual latency, slot memory, expert residency or output correctness becomes unacceptable.

Do not conflate llama.cpp's prompt-cache reuse, idle-slot caching, a unified KV allocator and per-session live-slot retention. Probe the exact built server's `--help` and record its supported flags before adding them to `engine_options.py`; unsupported options must remain absent from the UI. Relevant current server controls include `--parallel`, continuous batching, `--kv-unified`, `--cache-idle-slots`, `--cache-ram` and `--cache-prompt`, subject to the selected build's support.

### Order of work

1. Capture an untouched baseline and prove that the current engine can load the selected model, answer a short smoke
   request, and complete the frozen benchmark on the target hardware.
2. Verify GPU operation parity, memory accounting, graph behavior and the actual peer topology. Keep
   `GGML_ENABLE_CUSTOM_AR=0` until the exact host's peer-write path has passed an isolated correctness and stability
   check. Never set `HSA_FORCE_FINE_GRAIN_PCIE=1` merely because a guide for another PCIe host uses it; the current
   gfx906 profile explicitly warns against it on non-coherent hosts such as RK3588.
3. Profile prefill, decode, MoE expert placement and host-side waits separately. Only then select a single optimization
   hypothesis for an A/B/A run.
4. Treat rocBLAS tuning as an opt-in experiment. A table is valid only for its measured architecture, library build,
   matrix shape/strides and token bucket. Retune after a ROCm/rocBLAS change, report whether the selected solution
   actually ran or fell back, and measure power/energy as well as speed. Do not copy a static table from another card.
5. Run a sustained stability workload after short-run wins. Keep all sensor/RAS evidence and restore any experimental
   state before ending the session.

### Reference review and adaptation decisions

The following reviews are pinned to the refs inspected for this roadmap update. They are methodological references,
not endorsements of importing their whole engines or patches.

| Reference | Findings | Decision for OmniCortex |
|---|---|---|
| [iacopPBK/llama.cpp-gfx906](https://github.com/iacopPBK/llama.cpp-gfx906/tree/master) at `125db33d` | Its README says the fork is no longer updated and points to mx-llama.cpp. Its gfx906 work covers Q8 attention, RoPE, DPP reductions, MMQ/MMVQ, fused norm/gather and quantization paths. | Do not base a new integration on this retired fork. The active mx fork already credits iacopPBK for its Q8_0 path; use the old fork as kernel-history and A/B methodology context only. |
| [iacopPBK/gfx906-quartz](https://github.com/iacopPBK/gfx906-quartz/tree/main) at `52a4bed7` | A specialized two-card (experimental four-card) Q8_0 engine. Its strongest reusable work is HIP graph qualification, per-card memory ledgers, topology-aware peer exchange, and direct-versus-graph output checks. Its ROCm 7.14 graph experiments found important stream/event and peer-copy capture caveats. | Do not port the persistent engine. Adapt the graph and peer-transport test matrix to the HIP features OmniCortex's actual mx build uses. Treat Quartz's device-specific graph findings as test hypotheses, not universal HIP guarantees. |
| [hboyd2003/Strata `perf/gfx906-pf-rocblas-h16`](https://github.com/hboyd2003/Strata/tree/perf/gfx906-pf-rocblas-h16) at `0d51ece4` | The requested branch is 92 commits behind current Strata main and has no branch-exclusive commits in the compare result. The retained design uses per-shape/token-bucket rocBLAS tuning and FP16 skip-widen. The historical MI50 result reports prefill gains but also higher power and a 32 MiB VRAM cost; current Strata documentation says its static table was superseded by runtime tuning. | Reuse the tuning methodology, numerical checks, exact version guards and energy accounting. Do not copy old solution indices, tables or claims. First prove that OmniCortex's mx build exposes the relevant rocBLAS path. |
| [mixa3607/ML-gfx906 `strata-ds4-opt`](https://github.com/mixa3607/ML-gfx906/tree/strata-ds4-opt) at `53640a3d` | Contains MI50 HBM measurement discipline, benchmark/result provenance and an instructive four-MI50 peer-transport experiment that passed startup but timed out on its first prompt. | Adopt one-variable-at-a-time experiments, RAS checks, immutable run provenance, startup gates and explicit rejection of failed transport arms. Do not copy its HBM timing values or DeepSeek deployment configuration. |
| [mixa3607/ML-gfx906 `maya-bench`](https://github.com/mixa3607/ML-gfx906/tree/maya-bench) at `85799735` | Adds frozen tokenized corpora, source revisions, stable case IDs, a persistent-engine runner, warm-up/measurement separation and fake-engine tests. The runner exposes reuse counters but does not itself guarantee reuse is disabled. | Adapt the frozen-input and persistent-runner design, add independent cache-reuse checks, and test interruption/error handling. Keep corpus sources and licences in the manifest. |
| [0c33/project-maya](https://github.com/0c33/project-maya/tree/gfx906-deepseek) at `fa5bc1bc` | Reports a two-card 16 GB MI50 DeepSeek deployment with CPU expert spill, I/O stalls, draft economics and thermal watchdogs. Its own results show high draft acceptance did not guarantee faster decoding; it also documents residual long-context stalls. | Adopt stage-level profiling, host-I/O diagnosis, CPU-thread/cpuset checks and sustained thermal monitoring. Treat its model, topology, power and throughput numbers as workload-specific, not OmniCortex baselines. |

### Additional references reviewed for session/batch and compiler work

| Reference | Findings | Decision for OmniCortex |
|---|---|---|
| [Strata](https://github.com/Niko1221/Strata) and [PR #559](https://github.com/Niko1221/Strata/pull/559) | The design reference for independent batch slots, per-session state, batched decode windows and server-side request handoff. PR #559 is closed and unmerged; treat it as a design proposal, not an upstream-main feature. |
| [Strata-gfx906-Gemini](https://github.com/QPhuGit/Strata-gfx906-Gemini/tree/gfx906-opt-0.2.23) (Gemini Argon and Neon) | Documents the gfx906 port's parity gates and the batch/session workflow. Use its testing approach as a reference; do not assume its kernels or performance results transfer to mx-llama.cpp. |
| [Strata-HotRod](https://github.com/sangharshadhyeta/Strata-HotRod/tree/upstream-dsv41) | DeepSeek-specific examples of KV/VRAM budgeting, request-end telemetry and the risks of read-ahead or expert-cache experiments. Use as measurement guidance only; its CUDA model/host results are not gfx906 baselines. |
| [rpcribari/Strata](https://github.com/rpcribari/Strata/tree/rp-graft-0214) | Reproducible ROCm 10.1 / Clang 24 gfx906 build recipe and a separately reported toolchain comparison. Treat its speed figures as workload-specific, not as evidence for a particular compiler flag. |
| [mixa3607/ML-gfx906](https://github.com/mixa3607/ML-gfx906) and [exabit-io/llama.cpp-gfx906-tuning](https://github.com/exabit-io/llama.cpp-gfx906-tuning/blob/main/reports/2026-11-14-rocm-10.1.md) | ROCm gfx906 build automation and detailed LLVM 23/24 code-generation investigation. The latter traces an LLVM 24 gfx906 register-pressure regression to machine LICM and reports the upstream fix; use this to define a compiler-version A/B, not to assume every ROCm 10.2 package has identical contents. |
| [hboyd2003/Strata](https://github.com/hboyd2003/Strata/tree/perf/gfx906-pf-rocblas-h16), [gfx906 test log](https://github.com/hboyd2003/Strata/blob/main/docs/gfx906/tested.md) | Its gfx906 experiment log reports `max-ilp` as harmful on that tested workload (−6.6%). This conflicts with gains reported by other builds only at the workload level; keep the flag opt-in and test it with the exact compiler, model and prompt suite. |

**Active engine context:** the reviewed [mxxm-t/mx-llama.cpp](https://github.com/mxxm-t/mx-llama.cpp) head was
`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`. Its feature documentation already describes gfx906 weight repacking,
custom peer-write collectives, MTP/recurrent rollback and whole-token HIP graph work. This strengthens the case for
pinning and qualifying the actual engine revision rather than reimplementing those features in OmniCortex.

## Phase 4: long context and multi-turn

**Status: planned.**

| Item | Status |
|---|---|
| **TestQA long-context items:** facts placed at depths through 200K to 262K-token contexts (needle and multi-needle), with Q8_0 KV | planned |
| **Multi-turn items:** a fact given early, asked about later; a correction mid-conversation that must stick | planned |
| **Memory check before running:** `vram_budget` for the model, the context and the KV type; refuse with the numbers rather than running out of memory | partial (the job exists; the link to TestQA is planned) |
| **Telemetry overhead:** tokens per second with and without each probe, at long context | planned |

## Phase 5: better teaching data

**Status: partial.** Teacher-guided deficit distillation exists in `deficits.py`; these extend it.

| Item | Status |
|---|---|
| **Teacher-guided deficit distillation** with verification, replay and a holdout | done |
| **Multi-teacher:** two or more teachers; a pair is kept when they agree, or when the judge picks one | planned |
| **Counterfactual activation patching:** which layers carry a failure, to focus training there | partial (activation patching exists in Interventions; using it to pick training layers is planned) |
| **Teacher-labelled SAE features:** the teacher names the features of a trained dictionary | partial (Features 3 describes features; teacher labelling is planned) |
| **Sycophancy traps:** items where the user asserts a wrong answer; the model should hold the right one | planned |
| **Contrastive truth probes:** probes trained on paired true and false statements that differ in one fact | planned |
| **Fidelity-verified requantization:** after retraining, requantize and pass the gate before the new GGUF replaces the old | partial (each step exists; chaining them is planned) |
| **Training-data source lists:** curated and licensed sources per field (software engineering, reverse engineering, chemistry, physics), with licences recorded | planned |
| **Provenance and credits extraction:** each training row keeps its source and licence; credits are generated from them | planned |

## Phase 6: serving

**Status: in progress; persistent-session qualification is opt-in pending pinned-engine and hardware gates.**

| Item | Status |
|---|---|
| **Cost- and confidence-aware routing:** route to the cheapest model whose calibrated confidence clears the bar | partial (routing by subject and measured accuracy exists) |
| **Post-quant Platt scaling:** recalibrate confidence after quantizing, on the holdout | planned |
| **Prompt-lookup speculative decoding:** drafts copied from the prompt, for edits and code | partial (`engine_optimize --spec` tries draft-free speculative decoding) |
| **Prefix-KV pinning:** keep the system prompt and tool definitions cached across requests | planned |
| **Persistent-session and concurrent-decode qualification:** | partial (fixed-workload `solo`/`switch`/`concurrent`, strict A/B/A, slot telemetry and pooled reporting are implemented; post-merge main [run #47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214) passed pytest 978 (34 skipped, 7 warnings), Browser UI 1, generic llama.cpp 17 (2 optional Docker skips), and pinned mx CPU snapshot integration 11; the pinned CPU server was freshly built on a cache miss; physical HIP/MI50 correctness, target semantic isolation and target-workload performance remain hardware gates) |
| **Precise slot-snapshot resume:** | partial (post-merge [run #47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214) freshly built the pinned CPU server and passed 11 snapshot/restore integration tests; artifact records eight committed snapshots, six exact restores, zero failures, 8/8 greedy token-ID parity and stable `amber → 0` / `cobalt → 1` slots; gfx906/HIP remains unverified) |
| **Repeated-resume CI qualification:** | partial (bounded slices complete `solo`, `switch` and `concurrent`; post-merge main run [#47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214) passed all four jobs and uploaded session benchmark, browser UI and pinned mx snapshot artifacts; hosted CPU correctness is validated, while MI50/HIP qualification remains) |
| **Preload ledger and weighted reporting:** | partial (run-scoped event identity and manifest integrity; pooled token/time rates, complete-batch aggregate throughput, raw-sample means/medians, weighted/unweighted restore time and failed-start accounting; the previously inspected synthetic artifact for run 469792 passed A/B/A and pooled four complete concurrent batches; run 469865 uploaded a fresh synthetic report artifact (`session-bench-resume-47003800221-1`, 62,688 bytes); target hardware performance and MI50 memory headroom remain unmeasured) |
| **Pareto per-layer suppression solver:** the per-layer H-neuron suppression scale that trades hallucination against accuracy best, jointly with [STATUS.md](STATUS.md)'s per-layer size budget | planned |
| **MoE router-gate probing:** which experts the router picks for each subject, and whether the router's confidence predicts errors | partial (the MoE expert sweep exists) |
| **MCP loop and thrash detector:** spot an agent calling the same tool with the same arguments, or undoing its own edits; warn, then stop | planned |
| **Truth-weighted context compaction:** when the context fills, drop what the truth probe rates least reliable first | planned |

## Phase 7: telemetry on MI50

**Status: planned.**

| Item | Status |
|---|---|
| **Decode-only projected probes:** read a few directions per layer during generation, not whole activations | planned |
| **Sparse H-neuron subset:** read only the classifier's neurons | planned |
| **Checkpoint logit lens:** the lens at a few layers, not all | planned |
| **Forensic replay:** record the inputs and seeds so that a flagged reply can be recomputed in full later | planned |
| **Overhead budget:** each probe's cost is measured (phase 4), and a probe that costs more than its budget is off by default | planned |

## Phase 8: image-model attribution

**Status: planned.**

| Item | Status |
|---|---|
| **Models:** SDXL; CommonCanvas, which is trained on Creative Commons images, so its sources can be named | planned |
| **Nearest training images:** a FAISS index over LAION-Aesthetics embeddings; check the dataset's current availability and terms (LAION re-released its sets as Re-LAION) | planned |
| **Gray-box membership check:** a denoising-loss Z-score of an image against reference images | planned |
| **Interfaces:** an MCP tool, a Studio panel, and a watched folder that reports new images over server-sent events | planned |
| **Workers:** an opt-in split between M10 and MI50 cards | planned |
| **Wording:** a membership score is evidence, not proof, and the panel says so | planned |

## Phase 9: unattended improvement

**Status: planned.** Every change still passes the gate (phase 2), and nothing is promoted without it.

| Item | Status |
|---|---|
| **Git commit shadowing:** a shadow branch records each automatic change, so it can be reviewed and reverted | planned |
| **Curiosity scout:** finds candidate improvements on GitHub, arXiv and SearXNG, through a safe browser that only reads | planned |
| **Curiosity reviewer:** ranks what the scout found. With `manual_lock` on, a person approves each change | planned |
| **Sandbox:** anything the scout brings in runs in Podman with `--network=none` | planned |
| **Overnight orchestrator, promotion gate, systemd timer** | planned |
| **Installer profiles** for the Studio server, client-only Godot desktop app, and combined install | partial: `scripts/install_product.py` dispatches `studio`, `client`, and `combined`; the client-only installer stages the Godot project per-user and bootstraps the SHA-512-verified Godot runtime on first launch for Linux x64/ARM64/ARMv7, Windows x64/ARM64, and universal macOS. Native `.deb`, AUR/PKGBUILD, MSI/MSIX, DMG/PKG and board-specific packages remain planned; physical ARM-board installs are not qualified |

## Phase 10: dockable, resizable panels (the next interface update)

**Status: planned.** Asked for on 2026-12-01, after VRCX and Blender. In Blender, every area of the window can be
split, joined and resized, and set to any editor; the arrangement is saved per workspace.

**The aim:** Studio's panels (chat, the model list, documents, the reply inspector, live activations, the job log,
the risk strip) can be:
- resized by dragging the edges between them;
- docked beside, above or below one another, or stacked as tabs;
- popped out into their own window and docked back;
- arranged once and kept, per workspace (Settings → Workspaces already exists), with *Reset layout* always
  available.

| Item | Status |
|---|---|
| **Inventory:** which parts of each page are panels, and which belong together | planned |
| **A docking library for plain JavaScript** (Studio has no build step and no framework): dockview's core package, or golden-layout. Both are MIT. Pick one by trying both on the chat page | planned |
| **Layout storage** per workspace in Studio's settings, not only in the browser, so a layout follows the workspace to another computer | planned |
| **Phones:** below 700 px wide, panels fall back to today's single column; docking is for wide screens | planned |
| **Keyboard and screen readers:** every panel reachable and movable without a mouse | planned |
| **Tests:** a browser test that docks, resizes, reloads and finds the layout kept | planned |

## Phase 11: shared results, community statistics and recommendations (base)
### Emotion interoperability: registry, mappings and comparable evidence

**Status: partial foundation.** The first layer adds the provisional
`data/emotions/registry.json` and versioned `omnicortex-emotion-mapping/1` contract
(`data/emotions/mapping.schema.json`), with exact registry-term search, explicit mapping application and provenance validation
(`scripts/emotion_registry.py`). Term search never maps a model vector by spelling alone; only community-accepted
mapping entries receive canonical IDs/colors. It preserves model-local source labels, pins the registry revision,
requires one mapping per vector label, and keeps scientific verification separate from community
moderation. Identity colors are distinct from vector-lane colors.

| Item | Status |
|---|---|
| Stable canonical IDs, labels, explicit aliases/synonyms and typed concept relationships | partial: provisional seed vocabulary; requires maintainer review and community governance |
| Stable identity colors plus unknown-label fallback | done in the registry/lookup contract; not yet consumed by clients |
| Versioned per-model mapping schema with checkpoint, vector artifact, dataset, sample-count, evidence and verification provenance | foundation done; no mapping authoring workflow yet |
| Community mapping submission, integrity checks and pending/accepted review lifecycle | planned; extend the existing Concept Translation board patterns rather than duplicate them |
| Unified-review representation of sources side by side with compatibility-aware aggregation | planned; current self-reported emotion extras remain unchanged and must not be treated as comparable |
| Studio, Godot, Browser Bloom and extension use of mapped IDs/colors while retaining lane colors for unmapped vectors | planned |

A label match is not proof that two models encode the same representation. Mappings are explicit proposals;
their confidence is not calibrated, accepted community review is not scientific verification, and no
activation values may be aggregated solely because they share a canonical ID.


**Status: planned**, from the requests of 2026-12-03, audited against `main` at `81b117e` on 2026-12-07.

**Always base, never add-ons** (decided 2026-12-03):
- recommended engines;
- retraining and fine-tuning;
- H-neurons;
- activation statistics;
- benchmarking;
- issue reporting.

Since 2026-12-07, retraining, the H-Neuron pipeline, the neuron review, SWE-bench/LiveBench and sharing results are
marked base in `viz/addons.py`: listed on the Add-ons page, never removable ([ADDONS.md](ADDONS.md)).

**What exists today** (audited, not run end to end here):
- **Cards:** `scripts/score_cards.py` makes a card per model and setup ([SHARING.md](SHARING.md)). A card holds:
  - the GGUF hash;
  - the variant: H-neuron set and scale, LoRA, engine options and sampling;
  - coarse hardware;
  - TestQA right/wrong/declined per subject;
  - measured speed.
- **Board:** a scoreboard can be a GitHub repository (`github:OWNER/REPO`). A submission is an issue, and a
  generated verifier workflow re-grades it and commits the verified card.
- **OmniCortex's own repository** has no board yet: no issue template, no verifier workflow.
- **Browser extension:** it reads boards and Studios and shows every statistic, but it doesn't rank them by
  hardware ([BROWSER_EXTENSION.md](BROWSER_EXTENSION.md)).

| Item | Status |
|---|---|
| **A board on OmniCortex's own repository:** issue template, verifier workflow, card store. Needs the maintainer's decision on moderation, labels and whether verified cards are committed to this repo or a separate data repo | planned (decision needed) |
| **Cards with more than TestQA:** the other benchmarks (SWE-bench, LiveBench, re-describe), the neuron review's activation and hallucination statistics (per layer, per subject), skill results, and the git commit of the OmniCortex that measured them; each with its sample size | partial: paired SWE-bench prediction has static patch-quality checks, compares reasoning off/on for LittleBit Q1_0 and dense Q8_0, and has hash-pinned model asset export/cache. The 2026-12-21 three-task run produced 0/3 LittleBit patches in both reasoning modes; dense-reference diffs included static defects and one request error. Docker resolution scoring, substantive patch review, broader task coverage, and controlled cross-mode performance comparison remain open |
| **CS SCRAW: community-sourced, statistically common recommended activation weights.** A scheduled job every day at 08:00 UTC (03:00 EST; 04:00 while the US is on daylight time, since GitHub's cron is UTC only). Per model and variant, it gathers verified cards' H-neuron scales and their measured effect on hallucination and accuracy. It publishes the recommendation with its confidence interval and sample count, only where enough independent hardware and users agree. Studio offers it as a suggestion, never applies it silently, and the acceptance gate checks it like any change | planned |
| **Extension ranks by your hardware:** statistics measured on this computer's detected hardware come first, then a hardware watch list kept in its settings, then the rest, each marked with its hardware | planned |
| **REA with an H-neuron-edited model:** run `re-describe` on the base model and on the same model with its H-neurons suppressed, matched in everything else, to see whether made-up file names and confident wrong answers drop. Needs an H-neuron classifier for the CI model | planned |

**Reviewed 2026-12-07:** turnstone and the 30 arXiv papers, under *Engines and models to add* below.

## Engines and models to add

### Radiance

[Radiance](https://codeberg.org/StillDeadcode/radiance) is an inference server for AMD GPUs, written in C++ and
HIP under Apache-2.0. It was reviewed on 2026-11-24, at commit `f1113ee`.

**What it is:**
- **Models:** language models, plus image, video, speech and music generation, from its own `.rad` containers. A
  container holds the weights, tokenizer, chat template and any drafter. Its quantizers (IQR, rotated int8) are
  its own, not GGUF.
- **APIs:** OpenAI's (chat, completions, Responses, images, audio, video), Anthropic's Messages, and
  llama-server's native one. Logprobs come with up to 20 alternatives per token (`top_logprobs`, `n_probs`).
- **Cards:** its kernels target RDNA4 (gfx1200/1201), RDNA3 (gfx11xx) and Strix Halo (gfx1151). A CPU build
  (AVX-512 and AVX2) serves every model, slowly for large ones. Any other card needs a kernel library written
  for it, so **the MI50 (gfx906) isn't served on its GPU today**.
- **LoRA:** serves PEFT adapters (what `finetune.py` writes) beside the base model without merging. A request
  picks one by model name, and adapters load and unload while serving.
- **Internals:** no activations are exposed over its API. Hidden states are read internally, for drafters only.

**What OmniCortex can and can't use:**

| Feature | With Radiance |
|---|---|
| Chat, TestQA, routing, the gate's knowledge count, per-token confidence | yes: they need only its OpenAI-compatible API and logprobs |
| Repository adapters and Fix This Mistake adapters | yes: it serves `finetune.py`'s PEFT output as it is, with no GGUF conversion |
| KL divergence for quant fidelity | approximately: from the top 20 logprobs per token, not llama-perplexity's full distribution |
| H-neurons, the truth probe, emotion vectors, features | no: these need activations, which its API doesn't give; they stay on llama.cpp and PyTorch |
| MI50 and M10 rigs | CPU only, until someone writes gfx906 kernels for it |

**The plan:**

| Step | Status |
|---|---|
| **Reviewed:** what it serves, its cards, its API, LoRA, internals | done |
| **As a remote endpoint:** link a running Radiance or other OpenAI-compatible service through Studio's Link page, then use its namespaced models in chat and compatible tools; retain a separate endpoint-specific TestQA gate and evidence | partial; generic OpenAI-compatible endpoint linking is implemented on branch `feat/openai-endpoint-links` with HTTPS/credential validation and model discovery, but the Radiance-specific TestQA gate and CPU verification remain outstanding |
| **As a Studio engine:** start `radiance --config` from a generated YAML, list `.rad` files as models, and map adapter hot-swap onto its `/v1/load_lora_adapter` | planned |
| **Fidelity from logprobs:** a KL estimate from top-k logprobs, so `.rad` quants can be compared on an endpoint; say in the report that it is an estimate | planned |
| **Hardware profiles:** RDNA3, RDNA4 and Strix Halo with Radiance as an engine choice; gfx906 marked as unsupported | planned |
| **Credits** in [CREDITS.md](CREDITS.md) when the first step lands | planned |
| **Activations, added by us** (a patch set, like `llama-tools/` for llama.cpp, offered upstream): a tap after each MLP block's `silu_mul` (the `ffn` buffer, CETT's input) copied out for chosen layers and served the way our llama.cpp server-activations patch does; quantised-activation blocks (w8a8, fp8) dequantised in the tap. Developed on its CPU backend, which runs the same graph. Building blocks it already has: `kld-record`/`kld-ref` (full-vocabulary KL and top-1 agreement, for quant fidelity), `calib-corpus` (per-linear input statistics, not per token), a debug buffer probe (first row only), and control vectors in project mode on one architecture (steering needs an add mode) | planned |
| **MI50 kernels for Radiance** | later; [COMPATIBILITY.md](COMPATIBILITY.md) says plainly it isn't served on gfx906 |

### Runtimes for models larger than the card (reviewed 2026-11-30)

Each one's hardware support is in [COMPATIBILITY.md](COMPATIBILITY.md). Open pull requests were read on 2026-11-30.

| Project | What it is | What OmniCortex gets from it | Status |
|---|---|---|---|
| **llama.cpp's MoE cache** (`docs/moe-cache.md`, `scripts/moe-cache-tune.py`, upstream) | With a mixture-of-experts model's experts in RAM (`-cmoe`, `-ncmoe`, `-ot`), the most-used experts stay on the GPU (`--moe-cache-mib`), and a share of the misses run on the CPU (`--moe-cache-cpu-share`). The tuner picks both by running the server six times | Engine options in Studio for all five flags, checked against each build's `--help`. The mx-llama.cpp fork has the cache size but not the CPU share. Jobs → Setup → *Tune the MoE cache* runs the tuner and keeps its pick | **done** (needs a real MoE model on a GPU to verify) |
| **tandem.cpp** (`ewhacc/tandem.cpp`, MIT, v0.5.2) | A patch set on llama.cpp `f5222f25c` that extends the same MoE cache: per-PC self-tuning of the CPU/upload split, reads from RAM or SSD, measured on 22 GB to 300+ GB models. CUDA and HIP (RX 7900 XTX measured). Open PR #5: reuse prefill arena slots and coalesce adjacent reads | A build profile that applies its patch at its base commit, like `llama-tools/`. It's **not compatible with mx-llama.cpp as-is**: a dry run of its patch on the fork conflicts in most of its 46 files, because both moved on from llama.cpp's MoE cache differently. Combining them is a port | planned; the mx port is a separate, larger item |
| **AirLLM** (`lyogavin/airllm`, Apache-2.0) | PyTorch inference that streams one decoder layer at a time (and single experts for MoE), so huge models run in a few GB of VRAM. Since 2026-09 it also trains LoRA with the frozen base streamed: a 27B in about 2 GB. CUDA, CPU, and MLX on Apple (Llama-style models only). 51 open PRs: MLX speed-ups (#423), QLoRA fixes (#416 to #421), resumable splitting (#378), dry-run disk and VRAM estimates (#377) | It wraps the real Hugging Face model and streams layers in with forward hooks, so **our PyTorch instruments should work on models far larger than the card**: H-neurons, the truth probe, emotion vectors, logit lens. Its streamed training answers phase 3's problem that a 27B FP16 base doesn't fit one 32 GB MI50. Its adapters are `.pt` files, not PEFT, so they need converting for `merge_export.py` and Radiance | planned: a loader option in the PyTorch path, then a training backend |
| **Anima** (`Verdagon/Anima`) | A 2024 fork of AirLLM's original home (`lyogavin/Anima`): the 33B Chinese QLoRA model, DPO training, the 100K-context Anima model, and AirLLM before it moved out. No open PRs | Nothing beyond AirLLM itself; its training scripts are older versions of what AirLLM now ships | reviewed; nothing to add |
| **deltafin** (`gavamedia/deltafin`, MIT, Rust) | One binary that runs the full, unquantized Kimi K3 (2.8T) on consumer hardware, with draft models proposing and K3 checking every token. MPS/Metal, CUDA, CPU; macOS arm64 and Linux. 0.29 tok/s on an M1 Max. Open PR #36: Windows CUDA tiering and Kimi K3.1 Pro | A remote endpoint for K3 itself, through its OpenAI-style API; useful as a teacher or reference for TestQA, not for instruments (no activations) | planned: as an endpoint only |
| **Strata** (`niko1221/strata`, MIT) | A GGUF engine with its own app, built from parts of ggml: experts cached on the GPU, OpenAI and Anthropic APIs, many hardware guides. An MI50 hand build (`-DSTRATA_HIP_GFX906=ON`) is community-tested, with 2×MI50 numbers. About 780 open PRs, mostly engine fixes, benchmarks and app changes | As an engine Studio can start or reach, for GGUF models on its supported cards, the MI50 included. tandem.cpp's results compare against it: faster when the model fits in RAM, slower when it doesn't. Its docs mention no activation access, so instruments stay on llama.cpp. Our A/B test rules (STATUS item 5) already came from its MI50 fork | planned: as an endpoint, then an engine |

### REA: reverse engineering for agents (reviewed 2026-12-01)

[REA](https://github.com/morluto/rea) (MIT) is an MCP server and CLI for inspecting binaries, JavaScript and
Electron apps, .NET assemblies and websites. Its native decompilation goes through Hopper, Ghidra, IDA or Kuna.

**OmniCortex's support for it so far:**
- **Generic only, before 2026-12-01:** *reverse-engineering* is a task subject that routing and Projects
  recognise, and any MCP server, REA included, can be added under Settings → Connectors. There was no REA-specific
  integration or test.
- **Now:** the `re-describe` CI job ([RE_DESCRIBE.md](RE_DESCRIBE.md)).

| Item | Status |
|---|---|
| **A CI test:** REA analyses a build of an open-source program newer than the model, and a local model describes how it works; graded against the program's source, with a no-evidence control | done (`re-describe`; a CPU trial in the doc) |
| **REA as a ready-made connector** in Settings → Connectors, with its setup steps | planned |
| **An agent loop:** the model asks REA for views over MCP instead of reading a fixed digest | planned |
| **Native targets:** Ghidra in CI, a C or Rust program newer than the model | planned |

### Turnstone (reviewed 2026-12-07)

[Turnstone](https://github.com/turnstonelabs/turnstone) (Apache-2.0) was reviewed at commit `20ee62d`. It is a
self-hosted harness for tool-using agents: shell, file, search, web and planning tools over OpenAI-compatible
servers (llama.cpp, vLLM), Anthropic or Gemini, with terminal and browser interfaces, a cluster dashboard,
MCP, skills, personas, memory and optional RBAC/SSO/audit. It drives an agent; REA gives an agent evidence. The two
are complementary.

**What it does that OmniCortex lacks, read from its docs and code:**
- **A judge for each tool call** (`docs/judge.md`). An instant rule tier classifies risk. An LLM tier with read-only
  tools then gives a verdict, confidence and recommendation. The verdict is advisory. An opt-in mode auto-approves
  only on a completed LLM `approve` at or above a confidence bar (default 0.95), and fails closed on a timeout, an
  error or a low confidence. Every verdict is stored "for audit and future calibration".
- **Agent-behaviour evals** (`docs/eval.md`). A case has a prompt, optional setup files, and `expected_actions`
  (tool names and exact arguments). Scoring uses `exact`, `ordered_subset` (the default) or `subset` matching,
  over `n_runs` runs. A separate optimizer edits the prompt and tool descriptions by a UCB tree search over
  variants. It depends on the eval, never the other way round.
- **Deferred tools** (`turnstone/core/tool_search.py`). Past a tool-count threshold, tools are hidden behind a
  `tool_search` function. Local models get a client-side BM25 index.

**OmniCortex today:** `scripts/permissions.py` allows, asks or denies each action by rule. `scripts/mcp_client.py`
exposes connected MCP tools to chat; per-server `trust` now gates whether MCP annotations and
`autoApprove` are honored. `scripts/judge_agreement.py` measures two answer judges against each other
(Cohen's kappa). Nothing evaluates which tools a model calls.

| Item | Decision | Status |
|---|---|---|
| **Tool-call behaviour cases as a benchmark kind:** turnstone's case shape (prompt, setup files, expected actions, the three match modes, n runs), run against a local model with OmniCortex's permissions and MCP tools. Results go on a card per model, H-neuron settings included, so the effect of an edit on tool use is measured, not assumed. Fake tools in unit tests | adopt (base: benchmarking) | The synthetic path is implemented in `scripts/toolcall_bench.py` with 11 core cases and the Studio job. The production-dispatch eager/deferred experiment is merged via PR [#50](https://github.com/HelaFaye/OmniCortex/pull/50) at `59779ec584ef2ac481dc3e7530e8e28227dfd63b`; exact-head workflow [49089170599](https://github.com/HelaFaye/OmniCortex/actions/runs/49089170599) passed all eight required jobs. No local-model A/B trials or measured model benefit exist yet. |
| **An advisory judge for tool calls that ask:** the rule tier comes from `permissions.py`, the model tier from a configured judge endpoint. The verdict is shown beside the approval prompt and stored. Auto-approval only fails closed, is opt-in per profile, and never overrides a deny rule. Before anyone relies on it, `judge_agreement.py` reports its agreement with the user's own past decisions | adopt, advisory first | planned |
| **Deferred MCP tools with a BM25 `tool_search`** past a threshold, since small local models lose accuracy when dozens of tool schemas fill their context. The tool-call cases above measure whether it helps | adopt, measured | Merged in PR [#49](https://github.com/HelaFaye/OmniCortex/pull/49) at [`6b12b82`](https://github.com/HelaFaye/OmniCortex/commit/6b12b823089ee93803f5a78227c2f16e9a293686); exact-head workflow [49001985959](https://github.com/HelaFaye/OmniCortex/actions/runs/49001985959) passed all eight required jobs. Production eager/deferred evaluation was merged in PR [#50](https://github.com/HelaFaye/OmniCortex/pull/50) at [`59779ec`](https://github.com/HelaFaye/OmniCortex/commit/59779ec584ef2ac481dc3e7530e8e28227dfd63b); final exact-head workflow [49089170599](https://github.com/HelaFaye/OmniCortex/actions/runs/49089170599) passed all eight required jobs. Both optional pinned mx CPU snapshot runs were skipped. No local-model A/B result or model benefit is established. |
| **Prompt optimizer by tree search** | defer: OmniCortex tunes weights and engines, not prompts; revisit after the tool-call cases exist | — |
| **Cluster dashboard, RBAC/SSO, personas, chat channels** | reject for now: Carbide and Studio's remote hosts cover serving; OmniCortex is a single-user workbench | — |

### Hermes Agent (reviewed 2026-12-11)

[NousResearch/Hermes Agent](https://github.com/NousResearch/hermes-agent) was inspected at
`56b897886c4709c56b915c6e8b3bf90654052fca`. It is a full agent runtime; OmniCortex is not adopting
it as a replacement. The useful comparison is in its implementation, especially
`tools/mcp/connection.py`, `tools/mcp/policy.py`, `tools/tool_search_catalog.py`,
`tools/session_search_tool.py`, `evals/core_tool_deferral/` and
`evals/session_search_schema/`. No Hermes source code was copied in this review or in PR #44.

**Capabilities OmniCortex already has:** model/worker routing, a human-approved Director plan,
document RAG, MCP tool rules combined with action-level permissions, Jobs, TestQA, held-out
model evaluation and resumable serving benchmarks. Hermes' provider routing, general-purpose
terminal backends, messaging gateway, multi-user RBAC and cluster dashboard would duplicate
or broaden the current architecture.

| Item | Decision | Status |
|---|---|---|
| **MCP session recovery and no-blind-retry semantics** | Adopt a smaller reactive reconnect supervisor. A request that times out or loses its transport after dispatch is *outcome unknown*; never replay it automatically. Preserve `tool_rules.py`, `permissions.py` and the current Studio approval path. | Merged in PR [#44](https://github.com/HelaFaye/OmniCortex/pull/44) at [`5635f2f`](https://github.com/HelaFaye/OmniCortex/commit/5635f2fd69bb5d8620bbf44a751c3b94fed1ee3f); exact-head workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481) passed. Recovery is reactive to failed operations/timeouts, not an independent idle heartbeat. Five bounded retries use 1/2/4/8/16-second backoff; manual Tools → Reconnect remains available after the retry budget. |
| **Explicit MCP server trust posture** | Adopt operator-controlled unknown/trusted/untrusted states separately from disabled. Unknown ignores annotations/`autoApprove` unless an explicit tool rule allows; untrusted requires one-time approval and ignores all standing allows; trusted may use annotations and `autoApprove`, still subject to action permissions and deny rules. Plugin-supplied trust claims are stripped; only a trust-only `mcp.json` operator override can elevate a plugin transport. | Merged in replacement PR [#48](https://github.com/HelaFaye/OmniCortex/pull/48) at [`5761367`](https://github.com/HelaFaye/OmniCortex/commit/57613672862e54e4633d3c8f71d419bb4c6018cf). Exact-head workflow [48943639693](https://github.com/HelaFaye/OmniCortex/actions/runs/48943639693) passed pytest, Browser UI, llama.cpp integration, Kivy, Godot and Linux/macOS/Windows native installers; optional pinned mx CPU snapshot skipped. Original PR #46 is closed as superseded. |
| **Deferred MCP tool discovery with BM25** | Adopt and measure using Hermes' intent-token gates, exact-name matching, server/vendor labels and parameter-name indexing. Retain OmniCortex's original server/tool resolution and run every real call through the existing permission checks. | Implemented and merged in replacement PR [#49](https://github.com/HelaFaye/OmniCortex/pull/49); old PR #47 is closed as superseded. The original PR #40 is also closed as superseded by the merged synthetic and production-dispatch benchmark work in PRs #49/#50. Exact-head software CI passed; no model-quality benefit is established until matched local-model trials are run. |
| **Searchable conversation history** | Adopt a derived SQLite FTS5 index over the existing saved-chat JSON records. Keep JSON authoritative; index incrementally, support rebuild, exclude tool/reasoning/image payloads, store keyed token hashes rather than message bodies, and return source-chat links/snippets. This complements document RAG rather than replacing it. | Merged in PR [#45](https://github.com/HelaFaye/OmniCortex/pull/45) at [`8f7a8bf`](https://github.com/HelaFaye/OmniCortex/commit/8f7a8bf4c56e5331293724db420490638d5df2da); exact-head workflow [48919270539](https://github.com/HelaFaye/OmniCortex/actions/runs/48919270539) passed. User-facing history search only; not injected model memory. |
| **Trajectory/batch infrastructure** | Borrow resumability and per-tool statistics only where useful. Do not adopt raw reasoning export or discard no-reasoning turns by default. Apply OmniCortex's benchmark provenance, secret handling and held-out rules. | Selective reference; no wholesale port planned. |
| **Skills and lifecycle management** | Consider small, versioned procedural playbooks that call existing scripts/Jobs. Pin important procedures and make archival recoverable; do not create a second plugin system or autonomously rewrite project instructions. | Deferred. |
| **Worktree-isolated coding workers** | Consider later as an opt-in Director worker type. A child must use a separate worktree/branch, return a diff and test evidence, and never merge or apply changes automatically. | Deferred; the existing human-reviewed worker model remains the default. |
| **Hermes cron, chat channels and multi-user runtime** | Do not duplicate the current Jobs/orchestrator or add messaging/RBAC scope without a separate product requirement. | Deferred/rejected for current scope. |

Useful evaluation references: Hermes' tool-deferral battery checks tool selection, arguments,
multi-step behavior, false discovery, task success, token use and latency with isolated fixtures.
Its session-search schema A/B harness holds the seeded store and grader fixed. Reuse that
experimental design, but compare against OmniCortex's own models and retain repeated runs,
equal denominators, transcripts and failure accounting.

### arXiv papers (reviewed 2026-12-07)

The 30 papers listed on 2026-12-03 were read from their arXiv abstracts only, through arXiv's export API, not as
full texts. Their results are the authors' claims and have not been reproduced here. Most of them are about
LLM agents writing or tuning GPU kernels. OmniCortex doesn't write kernels; it pins and qualifies an engine
(phase 3A). So most of them bear on how OmniCortex measures and searches, not on what it builds.

| Paper | What it reports | Decision for OmniCortex |
|---|---|---|
| [2610.36623](https://arxiv.org/abs/2610.36623) God Does Not Play Dice: batch invariance | Kernels that aren't batch-invariant change a request's output with the batch it shares; 19 violations among 83 released artifacts | **adopt:** the session benchmark's greedy equality between a session alone and batched (phase 3A acceptance gate) is this check. Add a case that batches one fixed request with different neighbours and compares token IDs |
| [2609.22220](https://arxiv.org/abs/2609.22220) Measuring the Checker | Mutation analysis scores a benchmark's correctness checker by the share of injected faults it catches | **adopt:** mutation tests for OmniCortex's own graders (re-describe, TestQA, the acceptance gate): known-wrong answers and reports that each must reject |
| [2607.16241](https://arxiv.org/abs/2607.16241) KernelBench-Verified | Models game weak baselines and narrow test inputs to inflate speedups | **adopt as a rule:** A/B against the strongest settings of the same engine, and keep output-fidelity checks beside every speed claim (already in the measurement contract) |
| [2609.30057](https://arxiv.org/abs/2609.30057) KREX | Shares GPUs between agents and keeps only the timing-sensitive regions exclusive | **adopt:** a per-GPU lock around measured regions in `engine_optimizer.py` and the benchmarks, so a concurrent job cannot skew a timing |
| [2608.02611](https://arxiv.org/abs/2608.02611) KernelBrain; [2606.12563](https://arxiv.org/abs/2606.12563) Arbor; [2610.24291](https://arxiv.org/abs/2610.24291) principle-level local optima | Screen many candidates cheaply and spend full budget on survivors; search trees with backtracking; optimizers plateau inside one family of ideas | **consider:** a cheap screening pass in `engine_optimizer.py` (short requests) before full trials, and report which options its trials actually varied |
| [2611.34584](https://arxiv.org/abs/2611.34584) Routing and cache retention for multi-turn inference | Routing, admission and KV eviction for agent sessions with gaps between turns | **consider** for phase 6 and the session benchmark's retention arms; theory, not yet a recipe |
| [2611.25813](https://arxiv.org/abs/2611.25813) MTP drafting | One shared multi-token-prediction drafting head | **watch:** follow the pinned engine's MTP support; compare against the matching non-speculative path as the contract requires |
| [2608.20711](https://arxiv.org/abs/2608.20711) AsmEvo | Agent edits compiled AMDGPU code objects, verified for functional equivalence | **watch:** the only paper aimed at AMD binaries; gfx906 is not claimed. Not for OmniCortex unless kernel work starts |
| [2609.10550](https://arxiv.org/abs/2609.10550) Optimizing inference across the deployment stack | Published speed numbers are measured under incomparable conditions | supports the provenance rules already in place; no change |
| [2611.32975](https://arxiv.org/abs/2611.32975) Roofline intensity estimated by LLMs | Off-the-shelf models estimate arithmetic intensity from source and compiler output | no change |
| [2607.28824](https://arxiv.org/abs/2607.28824) NUMA multi-partition GPUs | Data access patterns of LLM kernels on partitioned GPUs | no change: MI50 is not partitioned |
| [2611.19292](https://arxiv.org/abs/2611.19292) Weight-space programming | A model writes every weight of a small network by hand, with no training | no change; out of scope |
| [2611.19061](https://arxiv.org/abs/2611.19061) LLMs for AI infrastructure | A survey | reference only |
| Agentic kernel generation and tuning: [2606.26758](https://arxiv.org/abs/2606.26758) EGG, [2606.26453](https://arxiv.org/abs/2606.26453) KernelPro, [2607.24762](https://arxiv.org/abs/2607.24762) Kernel Forge, [2606.17518](https://arxiv.org/abs/2606.17518) SpecGen, [2607.14541](https://arxiv.org/abs/2607.14541) Atrex-Bench, [2608.21157](https://arxiv.org/abs/2608.21157) HIERA, [2610.03226](https://arxiv.org/abs/2610.03226) D2K-Bench, [2610.36576](https://arxiv.org/abs/2610.36576) learning what to profile, [2611.04331](https://arxiv.org/abs/2611.04331) Warpline, [2610.20980](https://arxiv.org/abs/2610.20980) Little Dragon, [2609.33074](https://arxiv.org/abs/2609.33074) KernelZero, [2607.17979](https://arxiv.org/abs/2607.17979) harness engineering, [2609.36800](https://arxiv.org/abs/2609.36800) AI as a compiler, [2611.03517](https://arxiv.org/abs/2611.03517) Ask, Don't Equip, [2609.30059](https://arxiv.org/abs/2609.30059) KernelOPT | Agents that generate, profile and tune CUDA/Triton/PTX kernels, mostly on NVIDIA | no change: OmniCortex qualifies a pinned engine instead of writing kernels. Two common lessons are already its rules: a harness that enforces correctness before timing (2607.17979), and model-level gains over kernel microbenchmarks (2609.30059, 2607.14541) |

## More automated tests in CI

Asked for on 2026-11-25. This is now **in progress** rather than wholly planned:
- Browser CI drives a real Chromium session through onboarding, Help, chat, Docs collection creation, Jobs, desktop flyouts and the mobile More menu; a second inventory-driven test clicks every desktop rail and grouped-flyout destination.
- Android CI builds the Kivy APK and runs the real app in an x86_64 emulator against a deterministic fake Studio. The Android workflow now runs on pull requests touching the client, its self-test or workflow.
- Godot CI downloads checksum-verified Godot 4.7.2, imports the project, and runs a headless UI test over all seven top-level tabs and both grouped tab sets, including reversible controls.
- The coverage matrix and explicit limitations are maintained in [UI_E2E.md](UI_E2E.md).

Still planned: browser interaction coverage for each page's forms and actions; Godot fake-Studio workflows and rendered 3D interaction tests; desktop Kivy window automation; Firefox/WebKit; and physical Android/device/hardware qualification. Hosted CI and headless tests do not establish GPU, 3D rendering, physical-device or real-deployment behavior.

## Order, as the audit recommends

1. Phase 1's scanner, question generator, judge, manifest and expiry tests. *Done.*
2. Wire them into `finetune.py` and `merge_export.py`, with the 15% replay and the size check. *Done as job
   steps (quick-start path 5); a Studio stale-adapter indicator is left.*
3. Phase 2's strict preset (AUROC drop at most 0.02). *Done, with one gate over every report.*
4. A Studio job for phase 1, and quick-start path 5 completed. *Done.*
5. Phase 3: the MI50 training path and the capability flags, checked on hardware.
6. Phase 4: long context, xGMI and telemetry benchmarks.

Phases 5 to 9 follow. The open items in [STATUS.md](STATUS.md)'s *Next stage* still stand alongside these:
- the per-layer size budget;
- the fp16 range check;
- A/B tests of settings.


The second pilot was on Intel Xeon 6975P-C and recorded 176.50 vs 494.30 tok/s prompt processing (0.357x), 74.14 vs 45.38 tok/s generation (1.634x), and 0.222x peak RSS. The first EPYC pilot's prompt ratio was 0.874x. Each pilot had low within-host variation, so the runner/build difference is a major confounder. The current next run expands to 20 pairs and captures CPU ISA/CMake details. The release asset ends in `q4_k`, but runtime model type is Q1_0 for compressed projections.