# Progress and plan

## CPU-only validation and deferred MI50 qualification — PR #34

PR [#34](https://github.com/HelaFaye/OmniCortex/pull/34) remains open and unmerged. The branch
`ci/llamacpp-pinned-weekly-compat` was verified at exact head
[`5c7c483d0dcb94af16fb3aa6a436d7b3b0b1cb64`](https://github.com/HelaFaye/OmniCortex/commit/5c7c483d0dcb94af16fb3aa6a436d7b3b0b1cb64),
15 commits ahead of `main` and 0 behind it.

Both exact-head GitHub Actions workflows completed successfully on that SHA:

- Test workflow [#47492453844](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453844):
  **6/6 jobs passed**. Detailed job logs were inspected.
- Android workflow [#47492453949](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453949):
  **2/2 jobs passed** (APK build and emulator self-test).

| Test workflow job | Observed result |
|---|---|
| pytest | **1,025 passed, 34 skipped, 7 warnings** in 287.50 s |
| pinned llama.cpp integration | **25 passed, 2 skipped** in 29.35 s |
| pinned mx CPU slot snapshot integration | **11 passed** in 15.14 s |
| Browser UI / Playwright | **4 passed** in 100.93 s |
| Kivy desktop UI | **2 passed** in 17.22 s |
| Godot native UI | All job steps passed: scene/script import, UI smoke, 3D trace viewer, and fake-Studio API smoke |

The pinned llama.cpp job verified and used
`ggml-org/llama.cpp@fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`. It ran the generic
llama.cpp integration, Truth Probe, concept-edit GGUF export, and SAGE control-vector server-load tests.
The two skips require `OC_DOCKER_IMAGE` to exercise the container server and container `cett-dump`; they
are not failures. The exact build cache was hit, so the build step was skipped while the pinned checkout and
existing binaries were checked before the integration tests ran.

The mx job explicitly used `OC_MX_EXPECT_GPU=0` and `OC_MX_TEST_NGL=0`, verified
`mxxm-t/mx-llama.cpp@557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`, restored its exact-build cache,
and passed the real CPU save/restart/restore integration. The compile step was skipped due to that cache hit;
this run is not fresh-build evidence and is not gfx906/HIP qualification. Its sanitized 865-byte report was
uploaded as artifact
[`mx-session-snapshot-47492453844`](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453844/artifacts/15920858550).

The separate Android run built and uploaded the debug APK artifact
[`omnicortex-android-apk`](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453949/artifacts/15921069662)
(38,903,261 bytes; SHA-256 of the artifact ZIP:
`d753c666d36adc6ca6f675f8df6f857a2aa31749e957987c2a36ca2656b1dcbc)). The emulator job booted its
x86_64 Android emulator, ran `tests/android/run_selftest.sh`, and uploaded
[`omnicortex-android-emulator-run`](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453949/artifacts/15921544417)
(436,045 bytes; artifact ZIP SHA-256:
`e5b96b6d3a6072bed0b540fcf3af2a90c0e9049d7167b84f5ec5454fc5cd3273)). The runtime self-test ended with
**13 passed, 0 failed**. Covered checks included pairing, model listing/selection, streamed chat, risk,
truth-probe and emotion displays, correction cancel/save, review, new-chat navigation, QR scanner interaction,
saved-pairing restart and unpair.

Two Android runtime observations remain worth reviewing even though the self-test passed:
- Kivy logged `Error when copying logo directory` with `Permission denied` while copying bundled icon files
  into the app's `.kivy/icon` directory. The 13-check self-test continued and passed; verify whether the
  copy failure is an expected read-only bundle condition or a packaging/runtime defect.
- The QR scanner interaction returned a Google Play services “scanner is still downloading” fallback. The
  self-test counted this as a successful scanner response, but this does not establish that the scanner module
  finished downloading or that a subsequent real QR scan succeeds on a fully provisioned device.

The 34 pytest skips are environment/optional-path gates (GPU, local llama binaries, optional Docker, missing
optional packages and UI dependencies); several have separate dedicated CI jobs. Do not collapse them into
a statement that the suite only ran 1,025 tests without coverage from the other jobs. The two Docker-only skips
in the pinned llama job remain explicitly untested.

The 7 pytest warnings were:
- a test assertion in `tests/test_concept_edit.py:60` converts a `requires_grad=True` tensor to a scalar;
  detach before scalar conversion;
- five Transformers `past_key_values` deprecation warnings, including the warning that this argument is
  scheduled for removal in Transformers 5.40.0; review the affected model calls against the supported Cache API;
- one PyTorch restricted-unpickler warning for pickle protocol 4 during the malicious-checkpoint rejection test.
  This warning is not evidence of a bypass: the test passed and the restricted loader rejected the hostile input.

Non-blocking runner/dependency messages also appeared: Node `punycode` and `url.parse()` deprecations,
the GitHub Actions Node 20-to-24 migration warning for the currently used action versions, an occasional
non-fatal pip-cache reservation race between parallel jobs, and Godot's headless V-Sync/ALSA fallback messages.
The Godot job passed and fell back to its dummy audio driver; no product test failed.

Routine hosted CI remains CPU-only. No result above proves MI50/gfx906 HIP compilation, backend numerical
parity, GPU layer offload, target-device memory headroom, thermals, or serving performance. The operator-run
procedure remains in [GFX906_INFERENCE_HANDOFF.md](GFX906_INFERENCE_HANDOFF.md).

The separate scheduled/manual upstream compatibility workflow
[`llama-compat.yml`](../.github/workflows/llama-compat.yml) was not executed by these exact-head PR
workflows. Its live newest-tag resolution/build remains unvalidated; see the continuation handoff for the next step.

Where OmniCortex stands, what has and hasn't been checked, and what comes next. Updated 2026-12-04. The longer plan, phase by phase, is
[ROADMAP.md](ROADMAP.md). The active v0.1.0 tag-and-publish sequence is tracked in [RELEASE_HANDOFF.md](RELEASE_HANDOFF.md).

## Licensing decision — interim rights-reserved posture

The maintainer selected an interim no-general-license posture rather than adopting a mismatched standard license. Interim-only PR [#29](https://github.com/HelaFaye/OmniCortex/pull/29) was closed as superseded. Documentation-only PR [#30](https://github.com/HelaFaye/OmniCortex/pull/30) was merged at [`c9b2971`](https://github.com/HelaFaye/OmniCortex/commit/c9b2971110065623c33c31afaf02efefdae228c8). It adds `docs/licensing/BUSL-1.1-DRAFT.md` and `docs/licensing/COVERAGE_AUDIT.md`, updates the interim notice, and links the draft from the README. No root `LICENSE` file or source-file BSL headers were added.

The proposal would permit Production Use under the Additional Use Grant for independent Personal Use or Organization Groups with annual worldwide consolidated Gross Receipts strictly below US$2 million. It counts grants and public funding, has no headcount test, and defines research/education non-production examples and new-organization measurement. The proposal is not effective, grants no additional permission, and is source-available rather than OSI-approved Open Source. The documentation PR's exact-head test workflow [#47469154910](https://github.com/HelaFaye/OmniCortex/actions/runs/47469154910) passed. Historical README licensing scope and rights potentially granted by earlier copies/releases remain unresolved; the interim notice does not purport to revoke them. A source-only v0.1.0 WIP prerelease without a project license is authorized, subject to exact-main CI; the installable/binary release remains held pending rights clearance and artifact-level notices.

## Concept Translation bridge sharing — PR #31 in progress

PR [#31](https://github.com/HelaFaye/OmniCortex/pull/31) adds a separate, provenance-checked
`.ocbridge` artifact for fitted Concept Translation bridges. It deliberately does not change the
single-model Feature-pack format. The artifact preserves the fitted `W`, `mu_a`, and `mu_b`
arrays and records both model identities, layer/architecture/dimension metadata, checkpoint-tree
SHA-256 fingerprints, the raw calibration-file SHA-256, deterministic training/held-out text-subset
fingerprints, the split encoding, pooling procedure, fit parameters, storage dtype, and held-out R².
Neither model weights nor calibration text are distributed.

The fitter cross-checks the supplied local Hugging Face snapshot's config architecture, hidden width,
and layer count against the loaded model description. The packer and installer verify both complete
snapshot trees; the installer refuses either model if its fingerprint or declared dimensions differ.
Fingerprint directory arguments remain an operator assertion that the snapshot is the checkpoint
actually loaded by the fitter. Checkpoint identity and held-out activation R² do not prove behavioural
or semantic equivalence across prompts or revisions.

The Concept Translation plugin exposes **Package a community bridge** and **Install a community
bridge** as Studio Jobs. The community board accepts artifacts up to 24 KiB inline; larger artifacts
are public GitHub Release assets referenced by URL, byte count, and SHA-256, so dense matrices are
not committed into the board repository. Board submissions are integrity-checked and placed into
pending maintainer review, not auto-endorsed. Existing boards can refresh their generated workflow
without rotating their encryption keys.

At this status snapshot, PR #31 is open and not merged. Exact-head Actions run
[47473983722](https://github.com/HelaFaye/OmniCortex/actions/runs/47473983722) is testing
`17dc0cd4557d4988195304db74355de97e26fbe2`; Kivy, Godot, and llama.cpp have passed, while
pytest and the Playwright browser journey are still running. Branch updates cancel superseded runs,
so use the latest run associated with PR #31 when checking its final status.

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
- **#12** (merged 2026-12-04): persistent-session and batched-decode benchmark, exact slot snapshots and bounded resume, pinned mx CPU integration, Proxmox LXC readiness checks, and a real-browser Studio journey. The merge does not qualify physical MI50/HIP or target-workload performance.
- **#26** (merged 2026-12-04 at `eb5246f`): cross-client UI regression expansion, browser Jobs-form interaction coverage, expanded Kivy and Godot journeys, and PR-aware Android workflow cancellation. Exact PR-head tests and Android runs passed; post-merge main tests passed. The first post-merge Android emulator build hit Maven Central HTTP 429 rate limiting before the emulator self-test, and the main APK job was still running at this status snapshot. The later PR #27 Android workflow passed both APK build and emulator self-test after serializing the build jobs and sharing Gradle cache; see the v0.1.0 release handoff.

PR #12 merged into `main` on 2026-12-04 at [`d2bb584`](https://github.com/HelaFaye/OmniCortex/commit/d2bb584df721cd8181a5390dbe40047e5fe8c8e0). The merge commit has
parents `0bf0ef11f9e3b2d1fef5d1a3638ef7422e9f317d` (previous `main`) and
`8a6bc48035357a592d82a608634ddd39a5e42d39` (the PR head).
Post-merge main test workflow [#47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214)
passed all four jobs: pytest **978 passed, 34 skipped, 7 warnings**; Browser
UI/Playwright **1 passed**; generic llama.cpp integration **17 passed, 2 optional
Docker checks skipped**; pinned mx CPU snapshot integration **11 passed**.

The completed binary matrix [#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996)
passed **10/10 target jobs**, including Linux ARMv7 under QEMU. A later matrix
[#47237360555](https://github.com/HelaFaye/OmniCortex/actions/runs/47237360555)
completed successfully with **10/10 target jobs passed**. Its binary-build
inputs match the earlier completed matrix.

The merged browser journey removes the first-run onboarding obstruction and
tests the Help menu, chat, Docs collection creation, desktop Tasks flyout and
mobile layout. PR [#24](https://github.com/HelaFaye/OmniCortex/pull/24)
merged on 2026-12-04 at [`50b6cfa`](https://github.com/HelaFaye/OmniCortex/commit/50b6cfac0bb34229803904aeb24eb325d1436944).
Its exact-head workflow [#47246075695](https://github.com/HelaFaye/OmniCortex/actions/runs/47246075695)
passed pytest (993 passed, 34 skipped, 7 warnings), Browser UI and llama.cpp
integration. Post-merge main workflow [#47268550779](https://github.com/HelaFaye/OmniCortex/actions/runs/47268550779)
passed all four jobs, including the pinned mx CPU snapshot integration.
Physical MI50/HIP and target-workload qualification remain outstanding.


| PR | Branch | State checked 2026-12-04 | Boundary |
|---|---|---|---|
| [#12 — persistent-session and batched-decode benchmark](https://github.com/HelaFaye/OmniCortex/pull/12) | `feat/session-aware-serving-bench` | **Merged** 2026-12-04 at [`d2bb584`](https://github.com/HelaFaye/OmniCortex/commit/d2bb584df721cd8181a5390dbe40047e5fe8c8e0); post-merge main run [#47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214) passed all four jobs; binary matrix [#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996) passed 10/10 targets | Persistent sessions, exact snapshots/resume, pinned mx CPU integration, Proxmox LXC readiness and browser UI journey are on `main`. CPU/hosted CI does not qualify physical MI50/HIP, GPU offload, target semantic isolation/parity, VRAM headroom or hardware performance. Keep multi-slot serving opt-in pending those gates. |
| [#13 — LittleBit quantization workflow](https://github.com/HelaFaye/OmniCortex/pull/13) | `feat/littlebit-integration` | Merged 2026-12-03; merge commit [`3f8e587`](https://github.com/HelaFaye/OmniCortex/commit/3f8e587f9800082478b67791807fb24aed174f05); exact PR-head run [#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430) passed | Adds pinned LittleBit QAT, immutable model and prepared-tokenized-dataset provenance, next-token fidelity, paired TestQA, frozen HF Truth Probe transfer and a fail-closed three-lane candidate assessment. The assessment remains review-only pending HF H-Neuron/CETT plus stronger base/probe provenance. No real model-pair run; the 30-row truth set remains operator-asserted disjoint. BF16-only upstream training excludes MI50/gfx906. |
| [#25 — Proxmox LXC planner input validation](https://github.com/HelaFaye/OmniCortex/pull/25) | `fix/proxmox-input-validation` | **Merged** 2026-12-04 at [`6850603`](https://github.com/HelaFaye/OmniCortex/commit/68506031cbddec04c45827a81b71408a0fdb2be8); exact-head run [#47242951451](https://github.com/HelaFaye/OmniCortex/actions/runs/47242951451) passed | Rejects multiline/malformed CPU sets, invalid TCP ports and GIDs, and comma/control-bearing Proxmox mount sources; regression tests passed in the 993-test suite. Simulated tests only; physical Proxmox/MI50 remains unqualified. |
| [#24 — accessible mobile More navigation](https://github.com/HelaFaye/OmniCortex/pull/24) | `test/mobile-nav-more-ui` | **Merged** 2026-12-04 at [`50b6cfa`](https://github.com/HelaFaye/OmniCortex/commit/50b6cfac0bb34229803904aeb24eb325d1436944); exact-head run [#47246075695](https://github.com/HelaFaye/OmniCortex/actions/runs/47246075695) and post-merge main run [#47268550779](https://github.com/HelaFaye/OmniCortex/actions/runs/47268550779) passed | More is a native keyboard-operable button with expanded-state semantics, Escape focus return and outside-click dismissal; Playwright covers keyboard and pointer navigation to Jobs. |
| [#27 — v0.1.0 pre-alpha release preparation](https://github.com/HelaFaye/OmniCortex/pull/27) | `release/v0.1.0-pre-alpha` | **Merged** 2026-12-04 at [`86434c8`](https://github.com/HelaFaye/OmniCortex/commit/86434c8c2f3d2e67849fece3cddd6907c406ee15); PR-head tests [#47442978176](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978176), Android [#47442978190](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978190), and binaries [#47442978233](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978233) passed | Adds the immutable llama.cpp `b13001` pin check, exact-tagged-main CI gate, same-commit Android APK attachment, provenance and checksums. Main push tests [#47453820899](https://github.com/HelaFaye/OmniCortex/actions/runs/47453820899) and Android [#47453820908](https://github.com/HelaFaye/OmniCortex/actions/runs/47453820908) were still running at this handoff snapshot; do not tag until both pass on the final source commit. |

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
| Proxmox backend ([PROXMOX.md](PROXMOX.md)) | Host-owned AMD KFD/amdgpu, read-only ROCm LXC mount, device-node and runtime checks, ACPI-safe coherency detection, MI50/VBIOS gating; planner input validation merged via [PR #25](https://github.com/HelaFaye/OmniCortex/pull/25) | Exact-head run [#47242951451](https://github.com/HelaFaye/OmniCortex/actions/runs/47242951451) passed pytest **993/34/7**, Browser UI and llama.cpp integration; physical Proxmox/MI50 remains untested |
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
| CI (`.github/workflows/tests.yml`, `binaries.yml`, `android.yml`, `re-describe.yml`) | CPU tests, llama.cpp integration, native binary matrix, Android APK/emulator self-test, and scheduled/dispatch REA evaluation | PR #18 exact-head run [#47118921822](https://github.com/HelaFaye/OmniCortex/actions/runs/47118921822) passed: pytest 855 passed, 33 skipped, 7 warnings; llama.cpp integration 17 passed, 2 skipped. Post-merge main run [#47120270205](https://github.com/HelaFaye/OmniCortex/actions/runs/47120270205) also passed: pytest 855 passed, 33 skipped, 7 warnings; llama.cpp integration 17 passed, 2 skipped. The later main push [#47123075638](https://github.com/HelaFaye/OmniCortex/actions/runs/47123075638), on PR #19's merge commit `be6fc8a`, also completed successfully. Main push #47116914678 had one intermittent RAG sidecar fixture failure; PR #18 hardens the test and both post-merge main runs are green. Check each independent binary, Android and scheduled workflow at its own current head. Windows x86 remains best-effort. PR #34 pins the required llama.cpp integration to upstream b13001 / fb8774a79f7138415cb6d48d5fc85c632bfcdc0f and adds a separate weekly/manual latest-b-tag compatibility workflow; this does not auto-update the required baseline |
| Kivy client ([MOBILE_CLIENTS.md](MOBILE_CLIENTS.md)) | Python/Kivy app for Studio | `clients/kivy`: pairing by link or QR code with certificate pinning, model choice, streamed chat, the risk strip, the truth probe, the emotion jewel, Fix This Mistake, the review lookup. CI against a fake Studio over TLS; the real app driven on a virtual display against a fake Studio; `/api/emotions` on a tiny real model. CI builds the Android APK. Not yet against a real Studio or on a phone |
| Session-aware serving benchmark ([SESSION_BENCH.md](SESSION_BENCH.md)) | Persistent `solo`/`switch`/`concurrent` sessions, per-slot exact snapshots, bounded process-restart resume, A/B/A output checks and pooled/weighted reporting | Post-merge main [run #47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214): pytest **978 passed, 34 skipped, 7 warnings**; Browser UI **1 passed**; generic llama.cpp **17 passed, 2 optional skips**; pinned mx CPU snapshot **11 passed**. Binary [run #47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996): **10/10 target jobs passed**. The mobile More → Jobs path is in open PR #24 and awaits exact-head CI. Physical MI50/HIP, GPU offload and target-workload qualification remain pending |

### Merged PR #12 — session-aware serving (updated 2026-12-04)

[PR #12](https://github.com/HelaFaye/OmniCortex/pull/12) merged into `main`
on 2026-12-04 at [`d2bb584`](https://github.com/HelaFaye/OmniCortex/commit/d2bb584df721cd8181a5390dbe40047e5fe8c8e0). The merge commit has parents
`0bf0ef11f9e3b2d1fef5d1a3638ef7422e9f317d` (previous `main`) and
`8a6bc48035357a592d82a608634ddd39a5e42d39` (the PR head).

- Post-merge [test workflow #47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214)
  passed all four jobs: pytest **978 passed, 34 skipped, 7 warnings**; Browser
  UI/Playwright **1 passed**; generic llama.cpp integration **17 passed, 2
  optional Docker checks skipped**; pinned mx CPU slot-snapshot integration **11 passed**.
- The pinned mx job had a cache miss for its exact build key and performed a
  **fresh CPU build** from
  `mxxm-t/mx-llama.cpp@557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`, then ran
  the live save/restart/restore integration. Artifact
  [`mx-session-snapshot-47239109214`](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214/artifacts/15790561581)
  records server SHA-256
  `1b88fc7b6d6946e0cc407ebf8a2c28a223895000703c011f4d3b8ae451d45af0`,
  model SHA-256
  `adf392234e26903221cc0253d7fe83cd06efbc75a903d00fa16cb1916230ff0f`,
  workload SHA-256
  `1b17ec20a9bda841aed19b4a14c6aee64e8b0b32ad485a9bf15562a0510724d3`,
  eight committed snapshots, six exact restores, zero failures, 8/8
  uninterrupted/resumed token-ID parity and stable `amber → 0` /
  `cobalt → 1` slots. The run used x86_64 CPU with `server_ngl=0`;
  it is not gfx906/HIP/GPU qualification.
- The completed binary matrix
  [#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996)
  passed **10/10 target jobs**, including Linux ARMv7/QEMU. The later PR matrix
  [#47237360555](https://github.com/HelaFaye/OmniCortex/actions/runs/47237360555)
  completed successfully with **10/10 target jobs passed**.
- The merged browser journey dismisses first-run onboarding through visible
  desktop/mobile controls, tests the Help menu, chat, Docs collection creation,
  desktop Tasks flyout and mobile layout. The post-merge browser artifact is
  `omnicortex-browser-ui` (artifact ID `15790126479`).
- Hardware promotion remains blocked on actual host/VBIOS/BAR/coherency checks,
  Proxmox LXC device/runtime validation, gfx906 HIP backend parity and GPU
  offload, target semantic isolation, VRAM headroom and matched
  solo-A1 / two-slot-B / solo-A2 performance trials. Keep multi-slot serving
  opt-in until those gates pass.

Open follow-up [PR #24](https://github.com/HelaFaye/OmniCortex/pull/24) updates
the mobile More control and browser regression test. Its old head
`3dee7e235b9a58561ed47045b00d2583249cfc33` passed exact-head run
[#47242735843](https://github.com/HelaFaye/OmniCortex/actions/runs/47242735843):
pytest **978 passed, 34 skipped, 7 warnings**, Browser UI and llama.cpp
integration passed. The branch is synchronized with current `main` after PR #25 merged at
`6850603`; merge only after green exact-head CI on the combined branch.
### Proxmox LXC qualification (2026-12-02)

The Proxmox path now prepares a container for the same pinned gfx906 mx serving stack without moving the GPU driver
into the container. The host retains amdgpu/KFD and its non-coherent PCIe kernel fixes; LXC receives `/dev/kfd`, AMD
render nodes, and a read-only host ROCm mount. The plan now supplies the HIP/ROCm environment, resolves symlinked
mount sources, and makes `apply` reject missing host directories before issuing any `pct` changes. A
`--rocm` plan is blocked if no AMD GPU or host `/dev/kfd` is detected, or if the AMD GPU is known to be bound to
a non-`amdgpu` driver, is unbound, or has no DRM render node. DMI-only RK3588 detection also leaves the PCIe aperture unknown, requiring an explicit firmware-mode window for the BAR check. The container check verifies the ROCm tools and invokes `rocminfo` to require a visible GPU agent.

The host detector treats unidentified ARM/ACPI PCIe coherency as unknown, not as coherent, and therefore withholds
VFIO eligibility. The hardware matcher now selects the gfx906 mx profile only for ROCm devices and the ARM fallback
profile only for Vulkan devices. PR #25 merged this planner hardening at
[`6850603`](https://github.com/HelaFaye/OmniCortex/commit/68506031cbddec04c45827a81b71408a0fdb2be8).
Its exact-head run [#47242951451](https://github.com/HelaFaye/OmniCortex/actions/runs/47242951451)
passed **993 pytest tests** (34 skipped, 7 warnings), Browser UI and llama.cpp
integration. The added guards reject malformed/multiline CPU sets, invalid
ports/GIDs, and mount-source commas/control characters. This is simulated
software evidence only. A follow-up review found that sysfs DRM entries had
been mistaken for proof that the actual host `/dev/dri/renderD*` node existed. Commit `9dda28399f198e7f91c79552cb4ef9432daedea8` now filters host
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
- **PR #12:** merged on 2026-12-04 at `d2bb584`. Post-merge main run [#47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214) passed all four test jobs: pytest 978 passed / 34 skipped / 7 warnings, Browser UI 1 passed, generic llama.cpp 17 passed / 2 optional skips, and freshly built pinned mx CPU snapshot integration 11 passed. Binary matrix [#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996) passed 10/10 targets. Physical Proxmox/MI50 host, VBIOS/BAR/coherency, container ROCm, gfx906 HIP/GPU offload, target semantic isolation/parity and A/B performance remain unqualified.
- **PR #13 / LittleBit:** merged at `3f8e587`. Exact PR-head run [#47218195430](https://github.com/HelaFaye/OmniCortex/actions/runs/47218195430) passed pytest (934 passed, 33 skipped, 7 warnings), Browser UI/Playwright (1 passed) and llama.cpp integration (17 passed, 2 optional Docker checks skipped). These tests validate the synthetic harness and browser journey, not a live LittleBit training run or real checkpoint comparison. The 30-row holdout's disjointness remains operator-asserted; H-Neuron/CETT and stronger base/probe provenance remain outstanding; upstream BF16-only training still blocks MI50/gfx906.
- **Project license:** no root `LICENSE`, `COPYING` or `NOTICE` file is present. A maintainer rights review must determine the intended license scope and third-party notices; this audit does not choose a license.
- **Hardware qualification:** MI50/gfx906, Orange Pi/Proxmox, Tesla M10/Maxwell-on-ARM, ROCm/HIP, CUDA and Vulkan rows remain unverified without dated physical evidence.



## Cross-client UI regression expansion — 2026-12-04

Main now includes PR #26 at merge commit
[`eb5246f`](https://github.com/HelaFaye/OmniCortex/commit/eb5246fde304bed6f2d1fd2eb832c9b14c19515c).
Its exact PR-head test [#47437704234](https://github.com/HelaFaye/OmniCortex/actions/runs/47437704234)
and Android [#47437704295](https://github.com/HelaFaye/OmniCortex/actions/runs/47437704295)
both passed. Post-merge main tests [#47440872385](https://github.com/HelaFaye/OmniCortex/actions/runs/47440872385)
passed pytest (**993 passed, 34 skipped, 7 warnings**), Browser UI, Godot native UI,
Kivy desktop UI, generic llama.cpp integration, and pinned mx CPU snapshot integration.
Post-merge Android run [#47440872625](https://github.com/HelaFaye/OmniCortex/actions/runs/47440872625)
hit repeated Maven Central HTTP 429 responses while Gradle resolved dependencies in its emulator build;
the Android self-test did not start. The separate multi-ABI APK job was still running at this status snapshot.

PR [#26](https://github.com/HelaFaye/OmniCortex/pull/26) on
`test/cross-client-ui-e2e` adds inventory-driven browser navigation, a
Godot 4.7.2 native UI job, Android PR triggers and a cross-client UI coverage
matrix. An earlier interaction-test revision passed Godot at 81 checks, 43
controls, 0 failures; the first Browser UI attempt exposed two test-harness
issues (Playwright checked-assertion signature and hidden-radio targeting),
which were corrected in a subsequent commit.

The current interaction-coverage increment adds:
- browser tests that open every advertised Jobs kind, reversibly exercise its
  generated fields/advanced options, and switch all connector-dialog auth and
  transport modes before cancelling without saving;
- a 13-step Kivy self-test that activates actual screen buttons, opens the
  Spinner dropdown and selects an option, submits/cancels the Truth and Fix
  dialogs, uses Lookup, returns to Chat, exercises idle Stop and New, activates
  Scan QR, verifies persistence and unpairs through the UI;
- a dedicated `kivy-desktop-ui` Xvfb workflow job that installs Kivy 2.3.1 and
  runs the same fake-Studio widget journey, rather than allowing the desktop UI
  test to silently skip when Kivy is absent from the general pytest environment;
- Godot tests that visit each active page, exercise reversible controls and
  selector signals, keyboard-activate safe local/disconnected actions, validate
  the informational Lab empty state, and build a deterministic synthetic 3D
  trace under Xvfb/Mesa software OpenGL to exercise actual MultiMesh layer
  filtering, risk/emotion seeking, playback, gizmo axis/Frame/Projection/Sway
  buttons, wheel zoom and screenshot file output; the Godot app journey also
  connects to a disposable fake Studio and exercises the actual HTTPRequest
  transport, model selection, chat/check, fake job submission, project draft/
  approval, Settings save and page-data refreshes;
- an updated UI test matrix distinguishing exercised controls from remaining
  network, 3D rendering, physical-device and untested page-action boundaries.

The Browser Jobs-form regression was traced to an asynchronous saved-profile
callback that could re-render generated controls after the form first appeared.
The page now exposes a readiness marker only after that profile request has
completed and any saved default has been applied; Playwright waits for the
marker before pointer interaction. This revision retests the explicit checkbox
label path after hydration rather than masking it with scripted state changes.
The Godot fake-Studio app journey has passed 52 checks with zero failures on
commit `1b2e971`; the synthetic 3D smoke passed 20 checks with zero failures.
Cross-client CI has passed on the exact PR head and post-merge main tests. The first post-merge Android
emulator build on PR #26's merge commit failed during Gradle dependency resolution after repeated Maven Central
HTTP 429 responses. PR #27 then serialized the APK and emulator builds and shared Gradle dependencies; its exact-head
Android run passed both jobs and the emulator self-test. After PR #27 merged as `86434c8`, fresh `main` push runs
[#47453820899](https://github.com/HelaFaye/OmniCortex/actions/runs/47453820899) (tests) and
[#47453820908](https://github.com/HelaFaye/OmniCortex/actions/runs/47453820908) (Android) started for that exact
commit and were still running at this handoff snapshot. The release tag remains blocked until both finish successfully.
Remaining work includes Godot TLS pairing/owner-device permission paths,
rendered-pixel/hardware-GPU qualification, additional browser page-action
journeys, physical Android qualification and real deployment testing. No
hosted emulator or headless test qualifies physical hardware.

## Audit trust-hardening implementation — 2026-12-04

The audit follow-up is being applied on `fix/audit-trust-hardening-main`,
branched from the current post-PR31 main tree
[`efe75fdf`](https://github.com/HelaFaye/OmniCortex/commit/efe75fdf9e5d9d55aa19cc69721771a087cb72c8).
It preserves PR #31's merged Concept Translation bridge sharing implementation.

The branch addresses two verified trust gaps:
- GitHub board verifier generation now requires a full immutable OmniCortex
  source commit SHA, defaults to the exact local checkout commit, pins
  GitHub Actions to immutable commit SHAs, disables credential persistence
  on the source-only checkout, and uses a fixed Ubuntu runner. Existing board
  keys remain unchanged when the verifier is updated.
- Studio passes its configured TLS certificate to plugin processes. The
  plugin API trusts that exact certificate for loopback HTTPS and keeps
  certificate and IP-SAN verification enabled; missing or invalid trust
  material fails closed.

Targeted regression tests cover immutable source references, verifier updates
without key rotation, certificate acceptance, unrelated-certificate
rejection and bearer-token transport. CI results will be recorded after the
exact PR head has completed its checks.

Licensing/ownership clearance and physical accelerator qualification remain
external acceptance gates; hosted CI cannot establish either.


## llama.cpp CI pinning and upstream compatibility — 2026-12-04

PR [#34](https://github.com/HelaFaye/OmniCortex/pull/34) pins routine
`tests.yml` llama.cpp integration to upstream `ggml-org/llama.cpp` commit
`fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`, verified from upstream tag
`b13001` on 2026-12-04. The build is checked out by SHA; CI verifies that
`HEAD` is exactly the pinned commit, and the cache key includes that source
SHA and local build inputs.

A separate `.github/workflows/llama-compat.yml` workflow checks upstream
compatibility every Monday and on manual dispatch. It resolves the latest
version-sorted `b[0-9]*` tag (or a manually selected b-tag/full SHA) to a
full commit SHA, builds that exact revision, verifies the resulting checkout,
and runs the llama.cpp / Truth Probe integration tests. It does not auto-update
the required pin.

The upstream reference was rechecked against GitHub's `refs/tags/b13001`:
it resolves to `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`. The exact-head
test workflow [#47487380339](https://github.com/HelaFaye/OmniCortex/actions/runs/47487380339)
completed successfully on `e1cc0325c9db66ba18ac61c80760beb1ca40739d` (attempt 2):
pytest, pinned llama.cpp integration, Godot, Kivy and Browser UI all passed.
The first Browser UI attempt failed in the advanced-options interaction; the
single-job retry passed. The optional pinned mx CPU snapshot job was skipped
under its configured conditions.

Android run [#47487380355](https://github.com/HelaFaye/OmniCortex/actions/runs/47487380355)
built the multi-ABI APK successfully. Its separate x86-64 emulator APK build
and emulator self-test were still running at this status snapshot.

The compatibility workflow's configuration regression tests passed, but no
scheduled or manual compatibility run has completed yet. The separate
upstream latest-tag build therefore remains unvalidated. Hosted CPU and
emulator checks do not qualify MI50/gfx906 HIP, GPU offload or numerical parity.

The pinned llama.cpp integration install was additionally hardened on PR #34:
the editable `gguf-py` installation is now mandatory (no ignored pip failure),
and CI asserts that the imported `gguf` module originates inside the exact
pinned `$HOME/llama.cpp/gguf-py` checkout. A regression test guards both
conditions. The refreshed exact-head checks are running; results must be read
from the latest PR head, not the earlier green attempt.
