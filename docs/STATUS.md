# Progress and plan

Where OmniCortex stands, what has and hasn't been checked, and what comes next. Updated 2026-12-03. The longer plan, phase by phase, is
[ROADMAP.md](ROADMAP.md).

## Where things stand

The published `main` history includes the LittleBit integration from PR #13,
merged on 2026-12-03 at [`3f8e587`](https://github.com/HelaFaye/OmniCortex/commit/3f8e587f9800082478b67791807fb24aed174f05). PR #11 merged into
`e42d0cb` on 2026-12-02; PR #14 added restricted SAGE checkpoint loading and
its malicious-pickle regression; PR #15 refreshed the post-audit status; PR #16
replaced shell-form evaluator interpolation with argv-based, `shell=False`
execution; PR #17 synchronized the post-merge handoff; PR #18 stabilized the
RAG embedding sidecar test fixture; PR #19 refreshed status and audit evidence.
All are part of `main`, not pending work.

The merged work arrived through:
- **#3** (merged 2026-11-13): execution-permission, network-service, remote-transfer, tool-rule and tuning-worker hardening;
- **#4**: audit fixes and the Kivy client's API layer;
- **#5**: mx-llama.cpp;
- **#6** (merged 2026-11-16): Kivy desktop and Android client;
- **#7** (merged 2026-11-17): quantization fidelity;
- **#8** (merged 2026-11-23): quick starts, Docs repository folders and repository adaptation;
- **#9** (merged 2026-11-24): acceptance gate and training guards;
- **#10** (merged 2026-11-25): hardware compatibility matrix;
- **#11** (merged 2026-12-02): consistent interface, MoE cache options, REA evaluation and its provenance-recording workflow;
- **#14** (merged 2026-12-03): repository audit, restricted SAGE checkpoint loading, malicious-pickle regression and security/status/roadmap documentation;
- **#15** (merged 2026-12-03): post-audit main-baseline and audit-evidence synchronization;
- **#16** (merged 2026-12-03): shell-free evaluator argv parsing, path/metacharacter regressions and operator documentation;
- **#17** (merged 2026-12-03): post-evaluator status and audit synchronization;
- **#18** (merged 2026-12-03): RAG sidecar test fixture port-selection, upload-response and cleanup hardening.
- **#19** (merged 2026-12-03): post-RAG-fix status/audit refresh and verified post-merge main CI evidence;
- **#20** (merged 2026-12-03): feature-branch base-sync requirements and LittleBit provenance boundaries;
- **#13** (merged 2026-12-03): pinned LittleBit QAT integration, model/dataset provenance, preliminary comparison tools, Studio jobs, and browser UI CI. This merges the implementation scaffolding only; model-pair and hardware qualification remain open.

One larger feature branch remains open: PR #12. It is synchronized with current
`main` by merge commit [`429e418`](https://github.com/HelaFaye/OmniCortex/commit/429e4189a64b447c60e550a2f186fe334ef3782e),
whose second parent is `0bf0ef11f9e3b2d1fef5d1a3638ef7422e9f317d`. It compares
160 commits ahead / 0 behind, with current `main` as its merge base. Exact-head
tests passed in [run #47221636070](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636070):
pytest 978 passed / 34 skipped / 7 warnings, Browser UI 1 passed, generic llama.cpp
17 passed / 2 optional Docker checks skipped, and pinned mx CPU snapshot integration
11 passed. Binary matrix [run #47221636041](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636041)
has nine successful targets; its initially cancelled macOS ARM64 job is being retried.
Physical MI50/HIP and target-workload qualification remain open.


| PR | Branch | State checked 2026-12-03 | Boundary |
|---|---|---|---|
| [#12 — persistent-session and batched-decode benchmark](https://github.com/HelaFaye/OmniCortex/pull/12) | `feat/session-aware-serving-bench` | Open; synchronized head [`429e418`](https://github.com/HelaFaye/OmniCortex/commit/429e4189a64b447c60e550a2f186fe334ef3782e); 160 ahead / 0 behind `main`; exact-head tests run #47221636070 passed; binary run #47221636041 has 9/10 targets green with macOS ARM64 retry running | Adds session/snapshot measurement and Proxmox LXC readiness logic. Software CI validates the harness, pinned CPU snapshot path and packaging targets; it does not qualify physical MI50/HIP, GPU offload, target semantic isolation/parity, or hardware performance. Keep multi-slot serving opt-in and the PR open until those gates pass. |
| [#13 — LittleBit quantization workflow](https://github.com/HelaFaye/OmniCortex/pull/13) | `feat/littlebit-integration` | Merged 2026-12-03; merge commit [`3f8e587`](https://github.com/HelaFaye/OmniCortex/commit/3f8e587f9800082478b67791807fb24aed174f05); exact PR-head run [#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430) passed | Adds pinned LittleBit QAT, immutable model and prepared-tokenized-dataset provenance, next-token fidelity, paired TestQA, frozen HF Truth Probe transfer and a fail-closed three-lane candidate assessment. The assessment remains review-only pending HF H-Neuron/CETT plus stronger base/probe provenance. No real model-pair run; the 30-row truth set remains operator-asserted disjoint. BF16-only upstream training excludes MI50/gfx906. |

Each area has its own document.

The **Checked** column says how far each piece has been verified:
- **CI**: the GitHub Actions test or build runs it on every push;
- **local**: run in a CPU-only container;
- **simulated**: tested against fake hosts or files;
- **not on hardware**: untested on the real card or model it targets.

| Area | What it is | Checked |
|---|---|---|
| The name ([README](../README.md)) | Everything says OmniCortex; old folders move once on first start | CI |
| Hardware profiles ([HARDWARE_PROFILES.md](HARDWARE_PROFILES.md)) | What to install per hardware family and purpose, legacy and current, including MI50 and Maxwell on ARM | CI; not on hardware |
| Unified review and browser extension ([UNIFIED_REVIEW.md](UNIFIED_REVIEW.md), [BROWSER_EXTENSION.md](BROWSER_EXTENSION.md)) | One record per model; stats on model pages | CI; Chromium by hand; Firefox untested |
| Integrated options ([INTEGRATED_OPTIONS.md](INTEGRATED_OPTIONS.md)) | 17 options under Settings → Integrated options | CI |
| Default add-ons and the pose add-on ([ADDONS.md](ADDONS.md), [POSE.md](POSE.md)) | Five default add-ons; video or OpenPose to 3D poses with Godot and Blender clients | CI; the engine clients by hand only |
| Looped models: NVIDIA Dory ([DORY.md](DORY.md)) | Loop count settings, loop sweep, per-loop lens, NeMo Gym environment | CI; not on the real model |
| cett-dump `--by-weight` ([DORY.md](DORY.md#activations-from-the-gguf-cett-dump-and-the-loops)) | Activations for models whose graph doesn't name the MLP output; separates a looped model's passes | CI, identical to name matching; not on Dory |
| Truth probes ([TRUTH_PROBE.md](TRUTH_PROBE.md)) | "Knows but says otherwise", Hugging Face or GGUF, Studio `/api/truth` | CI; local on Qwen2.5 0.5B and 1.5B (results in the doc) |
| Faster activation capture ([PIPELINE.md](PIPELINE.md)) | `device`, `stream` and `auto` capture modes | CI on the CPU; GPU modes not on hardware |
| Proxmox backend ([PROXMOX.md](PROXMOX.md)) | Host-owned AMD KFD/amdgpu, read-only ROCm LXC mount, device-node and runtime checks, ACPI-safe coherency detection, MI50/VBIOS gating | Simulated RK3588/MI50 and x86/M10 hosts; hardware remains untested |
| mx-llama.cpp ([MX_LLAMA.md](MX_LLAMA.md)) | The MI50-tuned llama.cpp fork as the `amd-gfx906-mx` profile; split mode `tensor`, `-tps`, `-lm dio` in Studio | CI; cett-dump and the server activations patch built into the fork and its binaries passed the integration tests (CPU); HIP not on hardware |
| Quantization fidelity ([QUANT_FIDELITY.md](QUANT_FIDELITY.md)) | Did a quant keep what the model knows: KL and top token, TestQA answers lost, H-neuron drift, truth probe transfer; a verdict per quant | CI (tiny model's Q8_0 and Q4_0); local on Qwen2.5-1.5B (F16 against Q8_0, Q4_K_M, Q2_K; results in the doc) |
| LittleBit / LittleBit-2 ([LITTLEBIT.md](LITTLEBIT.md)) | Pinned HF/PyTorch QAT, immutable model/prepared-dataset provenance, safe checkpoint inspection, matched next-token fidelity, paired TestQA, frozen Truth Probe transfer and a fail-closed three-lane candidate assessment | Merged via PR #13; exact-head CI passed (pytest 934 passed / 33 skipped / 7 warnings, Playwright 1 passed, llama.cpp 17 passed / 2 optional skips). No real trained-checkpoint comparison or GPU/accelerator validation; candidate assessment remains review-only pending HF H-Neuron/CETT and stronger weight/probe provenance; BF16-only upstream training blocks MI50/gfx906 |
| Adapting a model to a repository ([REPO_ADAPT.md](REPO_ADAPT.md)) | Scan, teacher questions grounded in the source, judge, 85/15 mix with replay, holdout of whole symbols, provenance manifest, staleness by interface fingerprint, adapter size check | CI with a fake teacher; local trial with Qwen2.5-1.5B as teacher and judge (results in the doc); not yet trained or measured on a real adapter |
| Describing a program from its build ([RE_DESCRIBE.md](RE_DESCRIBE.md)) | REA analyses a build of Strata (newer than the model); Qwen2.5-1.5B answers ten questions with and without the evidence, graded against the source | Merged via #11; workflow run [#46964988724](https://github.com/HelaFaye/OmniCortex/actions/runs/46964988724) passed on the PR head; 1/10 right with evidence, 0/10 without. The report records the resolved model revision and file SHA-256, llama.cpp commit and server SHA-256, REA 7.0.0, pinned target commit and runner details; scheduled/manual evaluation remains distinct from routine CI |
| Hardware compatibility ([COMPATIBILITY.md](COMPATIBILITY.md)) | Every hardware profile's status per engine and feature, with evidence or a reason; shown in Setup | CI checks the matrix is complete and the doc matches; only the CPU rows are verified |
| MoE engine options and cache tuning ([ENGINE.md](ENGINE.md#mixture-of-experts-models-larger-than-the-card)) | `-cmoe`, `-ncmoe`, `-ot`, `--moe-cache-mib`, `--moe-cache-cpu-share`; a job that runs llama.cpp's tuner | CI with a fake server and tuner; checked against the mx-llama.cpp build's `--help`; not run on a MoE model on a GPU |
| Training guards ([RETRAINING.md](RETRAINING.md#guards-stay-close-to-the-base-stop-a-collapsing-run)) | `--kl-anchor` (KL to the base on replay rows, LoRA/QLoRA) and `--guard-every` (stops on collapsing diversity, rising abstention or empty replies, KL drift, NaN loss; exit 5) | CI on a tiny real model (LoRA); not on a real model at scale |
| Acceptance gate ([ACCEPT_GATE.md](ACCEPT_GATE.md)) | One verdict (accept, review, reject) from the retrain gate, quantization fidelity and the adapter check; default and strict presets (truth probe within 0.02 AUROC) | CI; local on the Qwen2.5-1.5B fidelity report (results in the doc) |
| Quick-start guides ([QUICKSTART.md](QUICKSTART.md)) | Six task-first paths, linked from Jobs and the help menu; each step opens its job filled in. The Docs tab adds a whole folder (a repository) | CI (every job link is checked against the job's fields) |
| CI (`.github/workflows/tests.yml`, `binaries.yml`, `android.yml`, `re-describe.yml`) | CPU tests, llama.cpp integration, native binary matrix, Android APK/emulator self-test, and scheduled/dispatch REA evaluation | PR #18 exact-head run [#47118921822](https://github.com/HelaFaye/OmniCortex/actions/runs/47118921822) passed: pytest 855 passed, 33 skipped, 7 warnings; llama.cpp integration 17 passed, 2 skipped. Post-merge main run [#47120270205](https://github.com/HelaFaye/OmniCortex/actions/runs/47120270205) also passed: pytest 855 passed, 33 skipped, 7 warnings; llama.cpp integration 17 passed, 2 skipped. The later main push [#47123075638](https://github.com/HelaFaye/OmniCortex/actions/runs/47123075638), on PR #19's merge commit `be6fc8a`, also completed successfully. Main push #47116914678 had one intermittent RAG sidecar fixture failure; PR #18 hardens the test and both post-merge main runs are green. Check each independent binary, Android and scheduled workflow at its own current head. Windows x86 remains best-effort |
| Kivy client ([MOBILE_CLIENTS.md](MOBILE_CLIENTS.md)) | Python/Kivy app for Studio | `clients/kivy`: pairing by link or QR code with certificate pinning, model choice, streamed chat, the risk strip, the truth probe, the emotion jewel, Fix This Mistake, the review lookup. CI against a fake Studio over TLS; the real app driven on a virtual display against a fake Studio; `/api/emotions` on a tiny real model. CI builds the Android APK. Not yet against a real Studio or on a phone |
| Session-aware serving benchmark ([SESSION_BENCH.md](SESSION_BENCH.md)) | Persistent `solo`/`switch`/`concurrent` sessions, per-slot exact snapshots, bounded process-restart resume, A/B/A output checks and pooled/weighted reporting | PR #12 synchronized at `429e418`; exact-head [run #47221636070](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636070): pytest **978 passed, 34 skipped, 7 warnings**; Browser UI **1 passed**; generic llama.cpp **17 passed, 2 skipped**; pinned mx CPU snapshot **11 passed**. Binary matrix [run #47221636041](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636041) has 9 successful targets; macOS ARM64 retry in progress. Physical MI50/HIP and target-workload performance qualification remain pending |

### Current PR #12 branch — session-aware serving (updated 2026-12-03)

[PR #12 — Add persistent-session and batched-decode benchmark](https://github.com/HelaFaye/OmniCortex/pull/12) remains open and opt-in. The synchronized head is [`429e4189a64b447c60e550a2f186fe334ef3782e`](https://github.com/HelaFaye/OmniCortex/commit/429e4189a64b447c60e550a2f186fe334ef3782e), a two-parent merge with current `main` (`0bf0ef11f9e3b2d1fef5d1a3638ef7422e9f317d`); the branch is 160 ahead / 0 behind.

- Exact-head [CI run #47221636070](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636070) passed all four jobs: pytest **978 passed, 34 skipped, 7 warnings**; Browser UI/Playwright **1 passed**; generic llama.cpp integration **17 passed, 2 optional Docker checks skipped**; pinned mx CPU snapshot process-restart/restore integration **11 passed**.
- Binary matrix [run #47221636041](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636041) has nine successful target jobs. The initial macOS ARM64 job was cancelled before any build step ran; the single-job retry is running as attempt 2. It is not a compiler failure, and the matrix is not yet complete.
- The mx test uses exact source `mxxm-t/mx-llama.cpp@557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`. Server SHA-256: `1b88fc7b6d6946e0cc407ebf8a2c28a223895000703c011f4d3b8ae451d45af0`; generated fixture GGUF SHA-256: `adf392234e26903221cc0253d7fe83cd06efbc75a903d00fa16cb1916230ff0f`; workload SHA-256: `1b17ec20a9bda841aed19b4a14c6aee64e8b0b32ad485a9bf15562a0510724d3`.
- The real CPU result is 8/8 uninterrupted/resumed request token parity, eight committed snapshots, seven resume invocations, six exact restores, zero restore failures, and stable slot mapping `amber → 0` / `cobalt → 1`. The artifact `mx-session-snapshot-46979277205` has SHA-256 `01aea98d37bb5d9fd99807e754d54b92df5dbb252ff35962a258565f521cd135`.
- The companion synthetic report artifact `session-bench-resume-46979277205-1` has SHA-256 `9837f3e45de7198693317b1040b7a24efca44e946f792a06e2b0f347e466d14f`. Its fake-server switch A/B/A comparison passed complete prompt-hash and token-ID parity; concurrent reporting pooled four complete batches. All fixture timings are synthetic and are not hardware performance claims.
- The CPU test ran with `--ngl 0`; HIP/GFX906, GPU offload, MI50 behavior, VRAM headroom and target performance remain unqualified. GPU-mode tests fail closed on missing NGL, device, report-path or HIP-version prerequisites; `OC_MX_EXPECT_GPU` rejects empty or malformed values; the executed server must resolve to the pinned checkout binary; and `--require-semantic-checks` requires nonempty assertions for both sessions and fails on any mismatch. Keep multi-slot serving opt-in and PR #12 open until physical MI50 correctness and target-workload performance review pass.

Exact-head run 47003800221 passed all regression coverage for the strict GPU-mode switch, source/binary path binding and the fail-closed per-session semantic gate. The CI result is CPU/x86 hosted evidence only; it does not replace physical MI50/HIP qualification.

The following build-preparation changes add an Orange Pi host preflight and pinned build procedure in
[MX_LLAMA.md](MX_LLAMA.md), and make `build_llama_tools.sh` select the HIP Clang compiler from `hipconfig -l`
(or the ROCm prefix fallback) while preserving the HIP/ROCm environment through configuration and compilation.
The physical Orange Pi preflight, ROCm runtime, and MI50/HIP checks have not been run from this session; CI is
not a substitute for those gates.

### Proxmox LXC qualification (2026-12-02)

The Proxmox path now prepares a container for the same pinned gfx906 mx serving stack without moving the GPU driver
into the container. The host retains amdgpu/KFD and its non-coherent PCIe kernel fixes; LXC receives `/dev/kfd`, AMD
render nodes, and a read-only host ROCm mount. The plan now supplies the HIP/ROCm environment, resolves symlinked
mount sources, and makes `apply` reject missing host directories before issuing any `pct` changes. A
`--rocm` plan is blocked if no AMD GPU or host `/dev/kfd` is detected, or if the AMD GPU is known to be bound to
a non-`amdgpu` driver, is unbound, or has no DRM render node. DMI-only RK3588 detection also leaves the PCIe aperture unknown, requiring an explicit firmware-mode window for the BAR check. The container check verifies the ROCm tools and invokes `rocminfo` to require a visible GPU agent.

The host detector treats unidentified ARM/ACPI PCIe coherency as unknown, not as coherent, and therefore withholds
VFIO eligibility. The hardware matcher now selects the gfx906 mx profile only for ROCm devices and the ARM fallback
profile only for Vulkan devices. A follow-up review found that sysfs DRM entries had been mistaken for proof that the
actual host `/dev/dri/renderD*` node existed. Commit `9dda28399f198e7f91c79552cb4ef9432daedea8` now filters host
render/card nodes against `/dev/dri`, and the in-container ROCm check explicitly requires both KFD and a render node.
Commit `c1290e4c3c2efe6b91b651288171a6bb874cd21a` clarified bound-driver diagnostics and corrected two regression
expectations without weakening the blockers. Exact-head run `47031565243` exposed 888 passing tests and two failures
in those diagnostic expectations (34 skipped, 6 warnings); the pinned mx CPU snapshot integration passed 11 tests.
The replacement exact-head run `47032452974` has since passed the generic llama.cpp integration and pinned mx CPU
snapshot jobs; full pytest was still running at the time of this status update. Binary matrix run `47032452937`
was still in progress. These are simulated-host/hosted-CPU results; they do not qualify a physical Proxmox node,
Orange Pi, ROCm runtime, or MI50. These are simulated-host/runtime tests; no physical
Proxmox node, Orange Pi, or MI50 has been qualified in this session. The earlier exact-head tests run [47031000616](https://github.com/HelaFaye/OmniCortex/actions/runs/47031000616) and binary matrix run [47031000575](https://github.com/HelaFaye/OmniCortex/actions/runs/47031000575) were still in progress on parent head `12b1d66f250e0eef6ddce19e565e1ac3c74b6df8` when the next preflight correction was made; browser-extension, Windows ARM64 and macOS ARM64 jobs had passed, while one x64 Windows job was cancelled. The DRM-device-node correction is now on head `9dda28399f198e7f91c79552cb4ef9432daedea8`; its new exact-head CI must be checked before calling this fix validated.


Companion repositories:
- **mi50-arm #1** (merged): a VBIOS check in `check-mi50.sh`, and which MI50 VBIOSes can shrink BAR0 on RK3588.
- **m10-arm #1** (merged): a Proxmox guide for sharing the Tesla M10 with an LXC container.
- **mi50-arm #2 and m10-arm #2** (open, ready to merge), after Llaminar's ARM work:
  - `arm-cpu.sh`: what the CPU can execute, and whether a build uses instructions it lacks;
  - `gpu-parity.sh`: every GPU operation checked against the CPU;
  - `cpu-threads-bench.sh`: fast cores against every core, and a longer thread spin, measured on a model;
  - mx-llama.cpp builds (mi50-arm).

## Audit, 2026-11-14

An audit of `main` (bfad43d) plus the commits after it found no problem that blocks the next stage. What was
checked:

| Check | Result |
|---|---|
| Full test suite, CPU-only container with PyTorch and a llama.cpp build with cett-dump | 797 passed, 0 failed. The 19 skips need a GPU, Docker, Godot, `clip_benchmark`, IPv6 loopback, or a `llama-quantize` build |
| CI on `main` | tests green; binaries green except best-effort 32-bit Windows |
| Every Python file compiles; pyflakes undefined names | Clean; the 2 hits are false positives (a string annotation, Blender's property syntax) |
| Every Studio job's fields against its script's flags | All 102 Python jobs match (`tests/test_job_specs.py` checks this on every run) |
| Markdown links; paths named in the docs | No broken links. Missing paths appear only in historical CHANGELOG entries, or belong to a review board's repository |
| Secrets, large files | None. The only key-like strings are the sanitizer's own detection patterns |
| Unsafe loading, shell, archives | **Fixed:** five `torch.load(..., weights_only=False)` calls could run code from a `.pt` file from elsewhere. They now go through `scripts/safe_load.py` (weights only; `OC_TRUST_PICKLE=1` for a file you made). PR #16 replaces the three evaluator `shell=True` calls with a shared argv parser and `shell=False`, with path/metacharacter regression coverage; the evaluator executable remains trusted operator configuration. The one zip extraction relies on Python's own path sanitising |
| Old names | One user-visible log line in the llama-server activations patch now says OmniCortex. Its marker and C++ names keep the old spelling on purpose: renaming them would make the patch apply twice to an existing checkout |

## Still to check on real hardware

None of these can be done in a cloud container. Each turns an "untested" note into a result:

1. **Dory:**
   - build the fork (`docs/DORY.md`);
   - run `extract_activations_gguf.py` on the real GGUF, and check that pass 2's recurrent slots are seen and differ from pass 1's;
   - run the loop sweep.
2. **MI50 (RK3588 or x86):**
   - `check-mi50.sh` and `scripts/amd_vbios.py`;
   - `scripts/proxmox_lxc.py host` and `plan` on the Proxmox host;
   - the `amd-gfx906-arm` profile.
3. **Tesla M10:**
   - m10-arm's `check-pcie.sh` and CUDA self-test;
   - the `nvidia-maxwell-arm` profile;
   - the Proxmox container.
4. **Any CUDA or ROCm GPU:**
   - the `stream` and `device` capture modes (`tests/test_capture_modes.py` runs its GPU test when a GPU is present);
   - a truth probe on a 7B-or-larger model.
5. **Windows ARM64 and macOS builds:** CI builds them; nobody has run them yet.
6. **The Kivy client on Android:** install the APK CI builds, scan Studio's QR code, chat, and try each reply
   check against a real model.

## Next stage, after merging

In this order unless you reorder it. The spec of 2026-11-23 adds phases 1 to 9 of [ROADMAP.md](ROADMAP.md); its
recommended order starts with adapting a model to a repository, then one acceptance gate. These items stay open
alongside it.

1. **Kivy client interface:**
   - **done:** pairing by link or QR code, chat with model choice and streaming, the reply checks (risk strip,
     truth probe), the emotion jewel, Fix This Mistake, the review lookup (`clients/kivy/README.md`);
   - **built, not yet run:** the Android APK (Buildozer, in CI). Next: install it on a phone and pair with a real
     Studio.
2. **Quantization fidelity (from Project Maya's quality reports):** *done:* `scripts/quant_fidelity.py`,
   [QUANT_FIDELITY.md](QUANT_FIDELITY.md). Compare a quantized model with its original:
   - top-1 next-token agreement and KL divergence (llama.cpp's `llama-perplexity --kl-divergence`);
   - TestQA's confident mistakes;
   - H-neuron activity;
   - whether the truth probe still works.

   Together these say whether a quant kept what the model knows. Also: does greedy output match across backends
   (CPU, Vulkan, ROCm, CUDA)? Llaminar gets identical text from Qwen3-0.6B Q8_0 on ARM NEON and x86, so a
   mismatch is worth a look rather than being assumed normal.
3. **A size budget per layer (from IST-DASLab's RCO):** pick each layer's quantization type to hit an exact size,
   protecting the layers OmniCortex measures as important. The output is llama.cpp `--tensor-type` overrides.
   Item 2 measures the result.
4. **fp16 range check, for every card without bf16 (from mi50-vllm-lab and Llaminar):**
   - **Which cards:** every hardware profile whose card has no bfloat16 arithmetic:
     - AMD gfx906 (MI50, MI60, Radeon VII) and older GCN;
     - NVIDIA before Ampere (Maxwell, including the Tesla M10; Pascal; Volta; Turing);
     - Apple M1.

     Each of those profiles gets a field saying so, and the check runs by default for them.
   - **The risk:** a model trained in bf16 can hold values outside fp16's range:
     - **Too large:** above 65504 a value becomes inf, and then NaN.
     - **Too small:** below about 6.1e-5 a value loses precision, and below about 6e-8 it becomes zero.

     A model can also be fine in one tensor and broken in the next.
   - **The check:** for each tensor and each layer's activations, on a short calibration text, it reports:
     - the peak against fp16's maximum;
     - the share of values that would lose precision or become zero.
   - **One rounding rule:** wherever OmniCortex narrows a value to fp16, it uses one rule (round to nearest, ties
     to even, keeping the small values fp16 can still hold), the same on CPU and GPU. Llaminar converts fp16 in
     software for this reason: the hardware instruction rounds the smallest values by a different rule from the
     one its other devices use, which would break their agreement.
   - **The fix:**
     - **Scaling** by a power of two at load time, which leaves the output unchanged. It has to be chosen against
       both limits, because scaling down to avoid overflow pushes small values toward zero.
     - **Per-tensor choice** when one scale can't fit a tensor: keep that tensor in bf16 or fp32 and make the rest
       fp16, as llama.cpp `--tensor-type` overrides (the same output as item 3).
   - **The proof:** item 2's KL divergence and top-1 agreement against the original model decide each choice. Llaminar
     chose fp16 over bf16 for one model's sensitive values the same way, by measuring how much the output changed.
5. **A/B tests of settings with an output check (from the Strata MI50 fork and Llaminar's ARM performance
   review):** a fixed greedy prompt set, answer hashes and timing. A setting is kept only if it's faster and changes
   no answer, or if the changed answers are shown. Llaminar's method, adopted as the rules:
   - **Alternate:** run A B B A, at least two fresh processes per side, and average, so warm-up and heat don't
     favour whichever ran first.
   - **Check the setting took effect** in each run (the run records it), rather than trusting the command line.
   - **Judge on the whole model only.** Llaminar's per-shape kernel tables won 20–25% in isolated benchmarks but
     lost 4–7% inside the model. Removing them gave +4% generation and +9–11% prompt processing.
   - **Report noise:** the spread across repeats goes beside every difference, and a difference smaller than the
     spread isn't reported as a win.
7. **gfx906 profile updates:**
   - **done:** mx-llama.cpp, as the `amd-gfx906-mx` profile ([MX_LLAMA.md](MX_LLAMA.md)), with the ROCm 7 note.
     cett-dump builds into it, and its binaries pass the llama.cpp integration tests;
   - Castagna Veloce the same way, if wanted: a profile with its `llama.repo`.
8. **Llaminar ARM64 backports to mi50-arm and m10-arm.** Those are separate repositories; see their own docs. Open
   there: `arm-cpu.sh` (what the CPU can run), `gpu-parity.sh` (GPU against CPU) and `cpu-threads-bench.sh`
   (fast cores against every core, and a longer thread spin, measured on a model).

## Decisions on record

- **32-bit Windows binaries are best-effort**, like 32-bit Linux. Current llama.cpp uses a 64-bit-only MSVC
  intrinsic; the job no longer fails the run.
- **The Claude GitHub App isn't installed** on the repositories, so CI and review events don't reach the assistant.
  It checks pull requests itself.
- **The fp16 range check applies to every card without bf16**, not only the MI50 (item 4).
- **Not taken from Llaminar:**
  - its NEON and gfx906 kernels: llama.cpp already uses the same nibble lookups (`vqtbl1q_s8` on ARM, `v_perm_b32`
    on AMD), for MXFP4 too;
  - running Llaminar as an engine: on GB10, llama.cpp's CUDA backend is ahead at prompt processing (1063 against
    319 tokens/s) and generation (28.8 against 22.8).
- **No refusal-removal weight edits** (like Project Maya's "Derisked" quant) are planned.


## Repository audit follow-up — 2026-12-03

PR #13 subsequently merged the LittleBit integration to `main` at `3f8e587`; the exact PR head passed run [#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430).
The original audit scope and findings are in [audit/AUDIT_2026-12-02.md](audit/AUDIT_2026-12-02.md).

- **PR #14 / checkpoint safety:** merged. All three SAGE checkpoint reads use the restricted loader; exact-head run [#47045458863](https://github.com/HelaFaye/OmniCortex/actions/runs/47045458863) passed 847 tests, 33 skipped, 7 warnings; llama.cpp integration passed 17, 2 skipped.
- **PR #15 / documentation:** merged. It synchronizes the public status and audit handoff with PR #14's verified merge and CI evidence.
- **PR #16 / evaluator execution:** merged. Exact-head run [#47115765986](https://github.com/HelaFaye/OmniCortex/actions/runs/47115765986) passed 855 tests, 33 skipped, 7 warnings; llama.cpp integration passed 17, 2 skipped. The three evaluator call sites parse templates before placeholder expansion and invoke argv with `shell=False`; evaluator executables remain trusted operator configuration, not a sandbox.
- **PR #17 / documentation:** merged; it synchronized the post-PR16 main baseline and corrected PR #13's pre-provenance CI qualification.
- **PR #18 / RAG test stability:** merged. Exact-head run [#47118921822](https://github.com/HelaFaye/OmniCortex/actions/runs/47118921822) and post-merge main run [#47120270205](https://github.com/HelaFaye/OmniCortex/actions/runs/47120270205) both passed 855 tests, 33 skipped, 7 warnings and llama.cpp integration 17 passed, 2 skipped. The RAG test now checks that the backend port and adjacent sidecar port are both bindable, asserts each upload's HTTP status, and waits for sidecar cleanup. This corrects the test fixture; no production RAG runtime code changed.
- **PR #12:** remains open and synchronized at `429e418` (160 ahead / 0 behind current `main`). Exact-head [run #47221636070](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636070) passed all four test jobs: pytest 978 passed / 34 skipped / 7 warnings, Browser UI 1 passed, generic llama.cpp 17 passed / 2 optional skips, and pinned mx CPU snapshot integration 11 passed. Binary matrix [run #47221636041](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636041) has nine successful target jobs; macOS ARM64 was cancelled before starting and is being retried. Physical Proxmox/MI50 host, VBIOS/BAR/coherency, container ROCm, gfx906 HIP/GPU offload, target semantic isolation/parity and A/B performance remain unqualified.
- **PR #13 / LittleBit:** merged at `3f8e587`. Exact PR-head run [#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430) passed pytest (934 passed, 33 skipped, 7 warnings), Browser UI/Playwright (1 passed) and llama.cpp integration (17 passed, 2 optional Docker checks skipped). These tests validate the synthetic harness and browser journey, not a live LittleBit training run or real checkpoint comparison. The 30-row holdout's disjointness remains operator-asserted; H-Neuron/CETT and stronger base/probe provenance remain outstanding; upstream BF16-only training still blocks MI50/gfx906.
- **Project license:** no root `LICENSE`, `COPYING` or `NOTICE` file is present. A maintainer rights review must determine the intended license scope and third-party notices; this audit does not choose a license.
- **Hardware qualification:** MI50/gfx906, Orange Pi/Proxmox, Tesla M10/Maxwell-on-ARM, ROCm/HIP, CUDA and Vulkan rows remain unverified without dated physical evidence.

