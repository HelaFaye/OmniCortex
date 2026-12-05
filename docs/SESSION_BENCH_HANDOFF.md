# Engineering handoff: exact snapshots, bounded resume and pooled reporting

**Date:** 2026-12-04  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Working branch:** `main`  
**Merged pull request:** [#12 — Add persistent-session and batched-decode benchmark](https://github.com/HelaFaye/OmniCortex/pull/12), merged at `d2bb584`  
**Latest fully green PR #12 evidence before gfx906/Proxmox integration:** `c310dbcb5194d4208024ae04e85b53da75ee555b`
**Initial fail-closed Proxmox implementation/test head:** `0063538191d358ece69b02fb9443eecd5ad1ee09`; subsequent DMI-only PCIe-aperture refinement is recorded below.  
**Strict GPU-switch regression commit:** `7ce21646eaa702af486046d2cc7fe536e975f316`  
**Source/binary provenance guard:** `e79d8380e8aaa41a8702ec7d3dc14515f46c1634`  
**Root AGENTS.md policy commit:** `f81a76330c87f345e10e710243fdaf8d5d947ce8`  
**Fail-closed semantic-check gate:** `9eda64b6b7a5af07eab51605071ad11275ab8f4c`  
**Roadmap:** [Phase 6: serving](ROADMAP.md#phase-6-serving)

## 2026-12-04 continuation — PR #34 CPU-only CI hardening and log review

**Repository:** [`HelaFaye/OmniCortex`](https://github.com/HelaFaye/OmniCortex)  
**PR:** [#34 — Pin required llama.cpp CI and add weekly upstream compatibility checks](https://github.com/HelaFaye/OmniCortex/pull/34)  
**Verification branch/head:** `ci/llamacpp-pinned-weekly-compat` at
[`5c7c483d0dcb94af16fb3aa6a436d7b3b0b1cb64`](https://github.com/HelaFaye/OmniCortex/commit/5c7c483d0dcb94af16fb3aa6a436d7b3b0b1cb64).  
**PR comparison at verification:** 15 commits ahead of `main`, 0 behind.  
**Handoff refresh branch:** `handoff/ci-2026-12-04`, a docs-only branch rooted at that exact PR head.  
**PR state:** open and unmerged; no merge performed.

### Work completed in this workstream

The PR branch pins the required upstream llama.cpp integration lane to
`ggml-org/llama.cpp@fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`, checks that the checkout
and executable provenance match that immutable revision, keys the build cache to the source and local build
inputs, and installs `gguf-py` editable from that exact checkout. The regression guard is
`tests/test_llama_ci.py`.

A separate scheduled/manual `.github/workflows/llama-compat.yml` resolves the newest version-sorted
`b[0-9]*` tag (or accepts a reviewed b-tag/full commit SHA), resolves annotated tags to an immutable commit,
rejects branch names, builds that selected SHA, verifies the resulting checkout SHA, and runs the llama.cpp
integration plus Truth Probe tests. Its two GitHub Actions dependencies are pinned to verified action commit
SHAs. This workflow is intentionally separate from the routine required test lane. Its live upstream build has
not yet been run.

The pinned mx snapshot integration is enabled on this PR branch and explicitly forces CPU mode:
`OC_MX_EXPECT_GPU=0`, `OC_MX_TEST_NGL=0`. Hosted development and CI remain CPU-only. The
gfx906/HIP procedure is deferred to an operator-run test on the physical MI50; the instructions are in
[GFX906_INFERENCE_HANDOFF.md](GFX906_INFERENCE_HANDOFF.md).

Related PR-branch commits:
- [`938a7b7`](https://github.com/HelaFaye/OmniCortex/commit/938a7b7d091c07395ad580bb018fdfa6b642bf9d)
  — add concept-edit GGUF export and SAGE control-vector server-load tests to the pinned llama.cpp lane.
- [`a59b10b`](https://github.com/HelaFaye/OmniCortex/commit/a59b10b7b6e04b3757a114d85e6db0f7dbe37046)
  — separate CPU CI from later physical MI50 qualification in the gfx906 handoff.
- [`7b54dd0`](https://github.com/HelaFaye/OmniCortex/commit/7b54dd0785873f0c675b25824ed701fc982b4dcb)
  — align the roadmap with CPU-only CI and the deferred hardware gate.
- [`5c7c483`](https://github.com/HelaFaye/OmniCortex/commit/5c7c483d0dcb94af16fb3aa6a436d7b3b0b1cb64)
  — refresh status with the same boundary.

### Exact-head CI evidence

Both workflows on exact head `5c7c483d0dcb94af16fb3aa6a436d7b3b0b1cb64` completed successfully.

Test workflow [#47492453844](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453844):
**6/6 jobs passed**.

| Job | Result |
|---|---|
| pytest | **1,025 passed, 34 skipped, 7 warnings** |
| pinned llama.cpp | **25 passed, 2 optional Docker skips** |
| pinned mx CPU slot snapshot | **11 passed** |
| Playwright browser UI | **4 passed** |
| Kivy desktop UI | **2 passed** |
| Godot native UI | Job passed; UI/scene, 3D and fake-Studio smoke steps passed |

The pinned upstream llama.cpp source SHA was
`fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`. The lane ran
`tests/test_llamacpp_integration.py`, `tests/test_truth_probe.py`,
`tests/test_concept_edit.py`, and `tests/test_sage_edit.py`. Only the two
`OC_DOCKER_IMAGE` container cases were skipped. The exact build cache was restored; compilation was not
repeated in this run.

The pinned mx source SHA was `557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`.
CPU mode was enforced with `OC_MX_EXPECT_GPU=0` and `OC_MX_TEST_NGL=0`.
The exact cache was restored; compilation was not repeated in this run. Snapshot integration passed
11 tests, and artifact
[`mx-session-snapshot-47492453844`](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453844/artifacts/15920858550)
was uploaded (865 bytes).

Android workflow [#47492453949](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453949):
**2/2 jobs passed**.
- APK job built the debug package for `arm64-v8a` and `armeabi-v7a`, reported Gradle
  `BUILD SUCCESSFUL`, and uploaded
  [`omnicortex-android-apk`](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453949/artifacts/15921069662)
  (38,903,261 bytes; ZIP SHA-256
  `d753c666d36adc6ca6f675f8df6f857a2aa31749e957987c2a36ca2656b1dcbc`).
- Emulator job built the x86_64 test package, booted an Android emulator and ran
  `tests/android/run_selftest.sh`. The final self-test line was **`DONE pass=13 fail=0`**.
  It uploaded
  [`omnicortex-android-emulator-run`](https://github.com/HelaFaye/OmniCortex/actions/runs/47492453949/artifacts/15921544417)
  (436,045 bytes; ZIP SHA-256
  `e5b96b6d3a6072bed0b540fcf3af2a90c0e9049d7167b84f5ec5454fc5cd3273`).

The Android self-test covered pairing, model list and selection, streamed chat, risk display, Truth Probe,
emotion display, correction cancel/save, review, new-chat navigation, QR scanner interaction, persisted pairing
after restart and unpair. Two diagnostics remain for follow-up, but did not fail the CI self-test:
1. Kivy logged `Error when copying logo directory` with `Permission denied` for bundled icons copied to
   the app's `.kivy/icon` directory. Determine whether this is an expected write attempt against a read-only
   bundle or a real packaging/runtime issue.
2. The QR scanner interaction returned the Google Play services “scanner is still downloading” fallback.
   The check established that the scanner path responded, not that the module finished downloading or a
   camera QR scan succeeded.

### Log findings and residual warning triage

- The 34 pytest skips are a mixture of hardware, optional Docker, local llama binary and optional package/UI
  gates. Dedicated Kivy/Godot/browser and pinned llama/mx jobs cover separate paths. The two pinned llama
  container tests remain explicitly untested because `OC_DOCKER_IMAGE` was not configured.
- Pytest warnings: scalar conversion of a gradient-tracking tensor at
  `tests/test_concept_edit.py:60`; Transformers `past_key_values` deprecation warnings (5 occurrences,
  removal announced for Transformers 5.40.0); and a PyTorch protocol-4 restricted-unpickler warning in the
  malicious-checkpoint test. The safe-load negative test passed; this is not evidence that hostile pickle
  loading succeeded.
- Additional non-fatal messages: Node `punycode`/`url.parse()` deprecations, action runtime Node 20-to-24
  migration warnings, a parallel pip-cache reservation race, and headless Godot V-Sync/ALSA fallback logs.
  Kivy and Godot jobs both passed.

### Verdict and boundaries

**Verdict: exact-head hosted CI is green.** Both the test workflow (6/6 jobs) and Android workflow
(2/2 jobs) succeeded on the exact PR head `5c7c483d0dcb94af16fb3aa6a436d7b3b0b1cb64`.
The Android emulator app self-test passed all 13 checks. PR #34 remains open and unmerged.

Do not overstate what this proves:
- Both upstream build jobs in the test workflow restored exact-build caches; this run did not freshly compile
  either pinned source tree.
- The Docker-specific server and cett-dump cases were skipped.
- The scheduled/manual latest-upstream `llama-compat.yml` compatibility workflow has not yet been executed.
- Hosted CPU and Android emulator tests do not qualify physical MI50/gfx906 HIP, ROCm backend parity,
  GPU layer offload, VRAM headroom, thermals, real-device camera scanning, or model serving performance.

### Ordered next steps for the next engineer

1. **Preserve PR state and obtain maintainer direction.** PR #34 is green on exact-head test and Android
   workflows but remains unmerged. Do not merge, retarget or rewrite history without explicit maintainer
   authorization. The docs refresh is on separate branch `handoff/ci-2026-12-04` to keep the active PR branch
   untouched while its Android workflow was running; the emulator run has since completed. Review the
   documentation diff and port the three doc updates into PR #34 (or rebase/copy the handoff branch as an
   ordinary fast-forward) only after confirming the PR head has not moved.
2. **Review Android runtime diagnostics.** Inspect the Kivy icon-copy permission error and decide whether the
   code should avoid that copy on Android/read-only resources or whether the target path/permissions need
   fixing. Separately decide whether the scanner test should wait for the Google Play module download or report
   this as a degraded path instead of full QR-scanner coverage. Do not turn the existing successful self-test
   into a failure merely because these diagnostics appeared; add focused regression coverage if a defect is
   confirmed.
3. **Exercise the live upstream compatibility workflow.** Once `llama-compat.yml` is available on the
   default branch, manually dispatch it with `llama_ref` empty to exercise newest version-sorted b-tag
   resolution. Record the selected tag and immutable SHA from the workflow summary, confirm the build checkout
   SHA matches, and inspect the full build/integration logs. This is a separate drift check; do not silently
   change the required pinned llama.cpp revision.
4. **Triage the non-blocking warnings in small changes.** First fix the assertion at
   `tests/test_concept_edit.py:60` by detaching the tensor before scalar conversion. Then review Transformers
   cache API call sites before the announced 5.40.0 removal. Trace Node `punycode`/`url.parse()` deprecations
   to their dependency chain and review action releases that support the runner's Node 24 runtime before
   upgrading. The cache reservation race did not fail a job; only address it if it recurs or causes real cache loss.
5. **Keep physical MI50 qualification separate.** Do not add hosted MI50 requirements or set
   `OC_MX_EXPECT_GPU=1` in CI. On the physical MI50 host, follow the staged preflight, HIP build,
   `test-backend-ops`, ROCm-vs-CPU parity and strict GPU snapshot test in
   [GFX906_INFERENCE_HANDOFF.md](GFX906_INFERENCE_HANDOFF.md). Keep multi-slot serving opt-in until
   physical correctness, session isolation and workload performance gates pass.

The continuation handoff, status and roadmap updates are committed on branch
`handoff/ci-2026-12-04`, based on the verified PR #34 head. This is a docs-only continuation branch; it
does not change PR #34 or any workflow result.

## Live state and latest continuation

- PR #12 merged into `main` on 2026-12-04 at [`d2bb584`](https://github.com/HelaFaye/OmniCortex/commit/d2bb584df721cd8181a5390dbe40047e5fe8c8e0). Merge parents are previous main `0bf0ef11f9e3b2d1fef5d1a3638ef7422e9f317d` and PR head `8a6bc48035357a592d82a608634ddd39a5e42d39`. Keep multi-slot serving opt-in until physical MI50/HIP correctness, semantic session isolation and target-workload performance are reviewed.
- Post-merge main [test run #47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214) passed all four jobs: pytest **978 passed, 34 skipped, 7 warnings**; Browser UI/Playwright **1 passed**; generic llama.cpp integration **17 passed, 2 optional Docker checks skipped**; pinned mx CPU slot-snapshot integration **11 passed**.
- PR #25 merged on 2026-12-04 at [`6850603`](https://github.com/HelaFaye/OmniCortex/commit/68506031cbddec04c45827a81b71408a0fdb2be8). Exact-head run [#47242951451](https://github.com/HelaFaye/OmniCortex/actions/runs/47242951451) passed pytest **993 passed, 34 skipped, 7 warnings**, Browser UI/Playwright and generic llama.cpp integration; the pinned-mx CPU job was skipped by its branch condition. Its planner input validation is on `main`; physical Proxmox/MI50 remains unqualified.
- The pinned mx job had a cache miss for its exact build key and performed a **fresh CPU build** from `mxxm-t/mx-llama.cpp@557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`, then ran live save/restart/restore integration. Artifact [`mx-session-snapshot-47239109214`](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214/artifacts/15790561581) records server SHA-256 `1b88fc7b6d6946e0cc407ebf8a2c28a223895000703c011f4d3b8ae451d45af0`, model SHA-256 `adf392234e26903221cc0253d7fe83cd06efbc75a903d00fa16cb1916230ff0f`, workload SHA-256 `1b17ec20a9bda841aed19b4a14c6aee64e8b0b32ad485a9bf15562a0510724d3`, eight committed snapshots, six restores, zero restore failures, 8/8 uninterrupted/resumed token-ID parity and stable `amber → 0` / `cobalt → 1` slots. The run used x86_64 CPU with `server_ngl=0`; it is not gfx906/HIP/GPU qualification.
- Completed binary matrix [#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996) passed **10/10 target jobs**, including Linux ARMv7 under QEMU. Later PR matrix [#47237360555](https://github.com/HelaFaye/OmniCortex/actions/runs/47237360555) completed successfully with **10/10 target jobs passed**.
- The merged browser journey dismisses first-run onboarding through visible desktop/mobile controls, tests the Help menu, chat, Docs collection creation, desktop Tasks flyout and mobile layout. Post-merge browser artifact is `omnicortex-browser-ui` (artifact ID `15790126479`).
- Open [PR #24](https://github.com/HelaFaye/OmniCortex/pull/24), branch
`test/mobile-nav-more-ui`, covers the phone-sized More → Jobs path and
improves the underlying control. `viz/ui_links.py` uses a real button with
`aria-controls`/`aria-expanded`, keyboard activation, Escape dismissal with
focus return, and outside-click dismissal. Its browser journey tests Space,
Escape, pointer reopening and Jobs navigation. Old exact-head run
[#47242735843](https://github.com/HelaFaye/OmniCortex/actions/runs/47242735843)
passed pytest **978/34/7**, Browser UI and llama.cpp integration. It is synchronized with current `main` after PR #25 merged at `6850603`.
Require a fresh, green exact-head workflow on the combined tree before merging.
- No physical Proxmox/Orange Pi/MI50, VBIOS/BAR/coherency, container ROCm, gfx906 HIP/backend parity, GPU offload, target semantic isolation, VRAM headroom or matched A/B hardware performance has been established.

### Orange Pi / gfx906 build preparation
### Orange Pi / gfx906 build preparation (2026-12-02)

The current build target is the pinned `mxxm-t/mx-llama.cpp` commit
[`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`](https://github.com/mxxm-t/mx-llama.cpp/tree/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08).
The GPU code target is `gfx906`; the host binaries must match the host running them. The current physical test host is
the Orange Pi 5 Plus (AArch64), but the same gfx906 source/build configuration can be built for a supported x86_64
ROCm host.

- `docs/MX_LLAMA.md` provides the Orange Pi host preflight, exact pinned build command, a separate checkout
  (`$HOME/mx-llama.cpp-qualified`) to preserve an existing mx checkout, and post-build source/ELF/device checks.
- Review of the pinned mx HIP CMake confirms it enables CMake's HIP language and maps `AMDGPU_TARGETS` to
  `CMAKE_HIP_ARCHITECTURES`. Its build guide selects the HIP compiler through `HIPCXX`. The shared
  `scripts/build_llama_tools.sh` now resolves that compiler from `hipconfig -l/clang` or
  `$ROCM_PATH/llvm/bin/clang`, then exports `HIPCXX`, `HIP_PATH`, `ROCM_PATH`, and ROCm
  `PATH`/`LD_LIBRARY_PATH` for both CMake configuration and compilation.
- A deterministic mocked regression test verifies the selected compiler and ROCm environment reach both CMake
  phases. The normal CI CPU lane exercises this build-script path but cannot validate HIP compilation.
- The Orange Pi's installed ROCm state has not been inspected from this session, and there is no shell/SSH access
  to the board here. Do not start a source build blindly: run the read-only `mi50-arm/scripts/check-mi50.sh`
  diagnostic and preflight commands in `docs/MX_LLAMA.md` first. Only build ROCm from source if the board lacks a
  usable gfx906 toolchain. Physical HIP smoke, backend parity, session snapshot restore and GPU offload remain
  unverified.
- Related documentation correction: [mi50-arm PR #4](https://github.com/HelaFaye/mi50-arm/pull/4) fixes the stale
  README assertion that native AArch64 ROCm needs no patches. Its documentation CI passed in run
  [47024009508](https://github.com/HelaFaye/mi50-arm/actions/runs/47024009508); the PR remains open.

### Proxmox LXC deployment preparation (2026-12-02)

The Proxmox backend is intended to host OmniCortex in an arm64/amd64 LXC while the Proxmox host retains ownership
of the GPU driver. For the Orange Pi 5 Plus/RK3588 + MI50, this is the required model: no VFIO passthrough, no
`vfio-pci` binding, and no kernel module inside the container. The host must have the patched amdgpu/KFD path
working before the LXC can use the card.

Implementation changes:
- `scripts/proxmox_lxc.py` now resolves ROCm/models bind-source paths and carries them as preflight requirements;
  `apply` checks every source directory before issuing any `pct` command. `/dev/kfd` is passed only when it exists.
- ROCm mounts remain read-only at `/opt/rocm`; the generated environment carries `ROCM_PATH`, `HIP_PATH`,
  `HIP_PLATFORM`, `PATH`, `LD_LIBRARY_PATH`, `CMAKE_PREFIX_PATH`, and sets
  `HSA_USERPTR_FOR_PAGED_MEM=0` unless PCIe coherency is positively established.
- The LXC check verifies the ROCm mount and HIP tool executables, warns about environment paths, runs `rocminfo`,
  and fails when it cannot find any GPU agent. When `--rocm` is requested, plan/apply also block a missing AMD
  GPU, missing host `/dev/kfd` or AMD DRM render node, or an AMD device that is unbound or bound to a non-`amdgpu` driver.
- Host coherency detection is tri-state. Known RK3588 identity is non-coherent; x86 is treated as coherent; an
  unidentified ARM/ACPI host remains unknown and cannot be marked VFIO-capable. This avoids treating an absent
  device-tree compatible string as proof of coherency. A DMI-only RK3588 identity also leaves the PCIe aperture
  unknown; run `amd_vbios.py --window-mib 1024` for Device Tree mode or `--window-mib 768` for edk2 ACPI mode.
- `amd-gfx906-mx` now matches ROCm gfx906 devices only; `amd-gfx906-arm` matches Vulkan only. A ROCm MI50 on
  AArch64 therefore selects the pinned mx/HIP profile rather than the Vulkan fallback.
- `tests/test_proxmox.py` adds simulated cases for missing KFD, missing bind sources (and no partial `pct` apply),
  symlinked ROCm mounts, ACPI/DMI identity, HIP environment, and positive/negative rocminfo agent enumeration.
  Merged PR #25 adds planner-input regression tests for multiline CPU-set config
  injection, malformed CPU lists, invalid ports/GIDs and comma-delimited
  mount-source option injection. Exact-head run #47242951451 passed all 993
  pytest tests (34 skipped, 7 warnings).

Relevant commits on this PR branch:
- Proxmox plan/runtime implementation: `e3ea5c013196dc6da5553a2a1ee56400d9be5105`; fail-closed ROCm
  apply blockers: `59e9d5c5bde6d562393939a8f4719f0a253f42fe`, no-AMD blocker
  `965cd0dc098012ff5f57b242f7d7a19068e35d5f`, and corrected main-CLI render-GID lookup ordering
  `9174c69087995f888463354910d2a83e30029478`.
- Proxmox regression fixtures: `60704ffea1d1977e0cd0a75a2458006967c88287`, shell-fixture correction
  `fe4a977bc78f8d55b5f2c2dfaeff2b5b802eb3dd`, fail-closed apply coverage
  `87d311534c9cd31b1d56426cb144208423d83d0e` / `948a34c48f3da8076f484ce6ddc0376068012cf2`, and CLI
  no-lookup/no-pct regression `0063538191d358ece69b02fb9443eecd5ad1ee09`. The plan API docstring is clarified in
  `5de1cd21c0568f5df7b7c436cce2a5c479e64930`; unbound AMD blocker and regression are in
  `f9353c8055bf797a6bcc5d95353407c523967190` / `88094d1e0bdd7952c28ca22bfe8ab534c321040b`; latest Proxmox
  guide fix is `3be2b0b450d670152bae89690d3ce4a8620cbc41`; latest Proxmox docs/status/handoff are in
  `f2cdd2607fd7568989cde93098db8629cfd0cddc`, `681c63dcdad37a2a3798cc24b758dfdc817f7b8a`, and this
  handoff commit.
- ARM ROCm/Vulkan profile matching regression: `a786d8ecae4be90ed41f106f9281ffa8e901d595`; profile selectors
  `7c721dcb9cfd713ec50088d21787f0d41350d3a6` and `d727f7c276790d8a8e0c782e251033c268e1e39e`.
- Proxmox usage guide: `f1e002e5770870f167cd4fffbbe7404ad29d2280`; AGENTS rule:
  `7461a441a0db26eab85f3e55b43b7ce59f6c2767`. DMI-only PCIe-aperture uncertainty:
  `db0bb629d82a07cb3dbd3169beabe396337eec33`, regression
  `02461ac73a4350407d4fd7e4e20cf6588a3fc0d8`, and firmware-mode guide
  `eab0168c12da1445a7fd6c3aff8c652847f45395`.

Validation boundary: all these Proxmox tests are fake-sysfs/fake-runtime tests. They prove planning, preflight and
check behavior only. There is no physical Proxmox host, Orange Pi LXC, patched amdgpu/KFD, mounted ROCm runtime,
or MI50 execution result in this session. After the current PR head's CI is green, the board sequence remains:
read-only host inventory and VBIOS/BAR check → verify `/dev/kfd` and amdgpu binding → LXC dry-run review → apply
to an existing CT → container `proxmox_lxc.py check` and `rocminfo` → HIP smoke test → pinned mx build with
`--backend-ops` → `llama-server --list-devices` → `gpu-parity.sh -b ROCm0` → GPU-qualified snapshot/semantic
session tests. Stop on any failed gate.

## Objective

Continue the session-aware serving benchmark from its fake-server-tested foundation. Exact snapshot resume, pooled/weighted reports, and bounded repeated-resume CI are implemented. The pinned mx-llama.cpp CPU backend has now passed real save/restart/restore and greedy token-parity qualification. The remaining hardware gate is the same test on a physical MI50 HIP build; keep preload and restore overhead separate from inference metrics.

Do not promote multi-slot serving based on aggregate throughput alone. Session isolation, cache correctness, output parity, fairness, latency regression and memory headroom remain acceptance gates.

## Current repository state

- PR [#11](https://github.com/HelaFaye/OmniCortex/pull/11) was merged on 2026-12-02 as `e42d0cb437d626a213116e7eae1f5199eb78d275`. PR #12 subsequently merged on 2026-12-04 at `d2bb584`; PR #24 is the open mobile-navigation accessibility and browser-test follow-up. Its branch is based on current `main`; the root `AGENTS.md` preserves both REA-specific and persistent-session-specific guidance.
- The earlier pytest regressions are fixed in `d9ec7bae239be950d73e01f56c850e421fa00b96`: the cache-RAM assertion accepts the server's `-cram` or `--cache-ram` spelling, and auxiliary traffic is tested separately so the A/B/A comparator retains strict settings equality.
- Regression fixes passed [CI run 46900549551](https://github.com/HelaFaye/OmniCortex/actions/runs/46900549551). Exact snapshot support passed [CI run 46904788442](https://github.com/HelaFaye/OmniCortex/actions/runs/46904788442) (842 passed, 33 skipped, 6 warnings).
- Historical note: [run 46967121739](https://github.com/HelaFaye/OmniCortex/actions/runs/46967121739) passed the repeated fake-server suite but its first pinned mx build failed while provisioning an optional embedded UI bundle. The REST-only workflow now disables both UI build and prebuilt-UI retrieval; the later pinned CPU build and live snapshot test passed in CI run 46980846853, and the latest CPU integration rerun passed 11 tests in run 47003800221.
- The artifact verified eight one-request slices for each solo arm and switch, four two-request slices for concurrent, eight unique scored requests per run, 4/4 concurrent batches, matching preload/restore run identities, and passing A/B/A token parity.
- Exact snapshot support is now implemented in `scripts/session_bench.py` behind `--snapshot-resume`. It asks the server to save each pinned session slot after a successful turn, validates the returned slot/token/byte/timing data and on-disk file, hashes it, atomically promotes it, then commits a request event referencing it.
- Restart in exact mode verifies the previous committed turn's snapshot association, run identity, basename/path, byte count and SHA-256 before calling `POST /slots/{slot_id}?action=restore`; the response slot, filename, restored token count, byte count and restore timing are checked. Missing or corrupt snapshots fail closed.
- Legacy `--resume` without `--snapshot-resume` remains available as an explicitly degraded transcript-replay mode (`mode=transcript_replay`, `degraded=true`). Snapshot mode is part of run identity and must be enabled consistently from the first run through every resume.
- Fake-server tests now exercise save/restore, per-turn checkpoint metadata, exact resume, corruption rejection and inference-only batch timing. The CI lane now repeats clean pause/restart/resume for all scenarios and a sliced solo A/B/A comparison. The fake server stores synthetic JSON state; it does not prove real llama.cpp KV/checkpoint/draft serialization.
- The pinned mx-llama.cpp source at [`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`](https://github.com/mxxm-t/mx-llama.cpp/tree/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08) has been built and exercised on its CPU backend. The detailed inspected CPU result remains the 469792 artifact: eight uninterrupted/resumed request comparisons, eight committed snapshots, six exact restores, zero restore failures and stable per-session slots. The latest CPU integration rerun passed 11 tests in CI run 47003800221, including strict switch and source/binary path regression coverage. The physical gfx906/HIP MI50 gate remains outstanding.
- Snapshot save/restore timings and byte/token counts are retained separately. Concurrent-batch `wall_s` is the envelope of request inference monotonic start/end timestamps, not worker lifetime, so snapshot saves are excluded from inference throughput.
- `--max-new-requests N` performs a clean pause; the summary records `slice.paused=true` and returns success only for a resumable incomplete run. Concurrent mode pauses after a complete cohort/batch.
- Each server/model startup has a unique preload event (including failed starts) with model/server hashes, run identity and elapsed time. Each physical restore has a unique timed event with snapshot identity, bytes and tokens. Summary totals keep these events separate from scored inference and state the no-double-counting note.
- Pooled reporting is implemented in `scripts/session_bench.py`: each run writes `summary.md`; `report --run ... --out ...` writes `report.json`/`report.md` for one or more ledgers with identical `identity_sha256`. The importer verifies each manifest's `identity_sha256` against its canonical `identity` object, deduplicates by run-scoped event identity, preserves request retry attempts, ignores byte-identical re-imports, and fails closed on conflicting duplicates or mismatched benchmark identities. Auxiliary traffic is accounted separately and does not inflate duplicate scored-request counts.
- Pooled per-request decode and prompt rates use summed token counts divided by summed per-request measured durations. In `concurrent` mode these are per-request activity rates, not server aggregate rates; complete-batch aggregate throughput is reported separately from batch tokens and batch wall spans. Request means/medians are recomputed from raw deduplicated observations.
- Restore accounting reports all restore attempts, exact-snapshot and transcript-replay subsets, saved/restored bytes and tokens, client-observed wall time, engine-reported `restore_ms`, and token-weighted plus unweighted exact-restore means. The human-readable report includes resume count and retry-budget completion when a slice-controller record exists.
- Failed server/model startup retains its failed preload event and writes an incomplete `summary.json` and `summary.md`, so startup failures remain importable and are not silently lost.
- The repeated-resume test now runs the actual report importer twice over each fully resumed `solo`, `switch`, and `concurrent` result, checking idempotent deduplication, unique request/preload counts, resume invocation count, retry-budget status and Markdown output. Additional tests cover unequal sample counts, pooled rates, weighted restore time, colliding event labels across independent runs, identity mismatch, conflicting duplicate records, manifest identity-hash integrity, scored-only duplicate counts excluding auxiliary traffic, failed startup, and old/mixed/current preload-event formats.
- Recent implementation commits include script changes `21a0d7cdbf9e01f1a52f80368b675a85699c7443`, `a0ff09597a11ee4b632c7ab34fe92e95905d36a0`, `157ee1243cb03221611c90af71bd0abb0982e12d`, `702ae63e192332b98f1e43da03887e9334951387`, and the importer-integrity fix `2f8bc5c90f9fcb224082f10b9171cd9b2fe76e3e`; recent regression tests are `647600561ffdbe25fe7e848bd5141c2aee25ae5a`, `8d061e169524932b54a1b2ec80102a6353e9c813`, `50c9835fb41d29adb3b0d21ecf74d5a78ba1b347`, `5b6d52bba514db7e74fe0014e2f1e1b9a8274282`, and `44a4f8e0f2e5794e4f8d9335a379684811aba787`. The guide was clarified in `c1a4373d5364d79add9db14a9d620ef2ebc54bed`.
- Historical earlier code head `1a9345712d9ffdfe10875528c0a8443ce2343104` passed [run 46979277205](https://github.com/HelaFaye/OmniCortex/actions/runs/46979277205): pytest (**872 passed, 34 skipped, 6 warnings**), generic llama.cpp integration (**17 passed, 2 skipped**) and pinned mx CPU snapshot integration (**7 passed**). The detailed 865-byte CPU report and 62,728-byte synthetic report from that run were downloaded, inspected and hashed; they remain historical evidence for the original harness.

### CI and branch discipline

CI is commit-specific. Latest fully green PR #12 head before this documentation-only refresh `c310dbcb5194d4208024ae04e85b53da75ee555b` passed
[run 47003800221](https://github.com/HelaFaye/OmniCortex/actions/runs/47003800221):
- pytest: **879 passed, 34 skipped, 6 warnings**;
- generic llama.cpp integration: **17 passed, 2 skipped**;
- pinned mx-llama.cpp CPU snapshot integration: **11 passed**.

The run uploaded `mx-session-snapshot-47003800221` (865 bytes) and
`session-bench-resume-47003800221-1` (62,688 bytes). The pinned mx CPU binary was reused from the validated cache; the
test still verified its exact revision, converter, CPU process-restart/restore and regression guards. This hosted run
does not qualify HIP/GFX906, GPU offload or the physical MI50. PR #12 has since merged; do not promote multi-slot serving until the MI50 hardware gate and
target-workload review pass.


## Workstream 1 — precise per-slot snapshot resume

### Use the pinned fork's slot save/restore API

The public mx-llama.cpp revision already inspected for the harness,
[`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`](https://github.com/mxxm-t/mx-llama.cpp/tree/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08),
implements server slot snapshots:

- CLI option `--slot-save-path PATH` enables the endpoint and requires an existing directory.
- The server registers `POST /slots/:id_slot`.
- Use query `action=save` or `action=restore`; the JSON request body contains `{"filename":"..." }`.
- Save responses report `id_slot`, `filename`, `n_saved`, `n_written` and `timings.save_ms`.
- Restore responses report `id_slot`, `filename`, `n_restored`, `n_read` and `timings.restore_ms`.
- The pinned fork serializes prompt tokens and target KV state, and appends supported context-checkpoint and speculative/draft state. Restore validates that restored tokens fit the slot context and that the token state is valid.

Useful pinned source locations:

- [CLI option `--slot-save-path`](https://github.com/mxxm-t/mx-llama.cpp/blob/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08/common/arg.cpp)
- [Slot save/restore implementation](https://github.com/mxxm-t/mx-llama.cpp/blob/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08/tools/server/server-context.cpp)
- [HTTP route registration](https://github.com/mxxm-t/mx-llama.cpp/blob/557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08/tools/server/server.cpp)

Do not silently assume every installed mx build has this API. Probe the binary and verify a real save/restore cycle against the exact local server before enabling snapshot mode. If unsupported, fail closed with a useful error; retain transcript-replay restore only as an explicitly named fallback/degraded mode, not as “exact snapshot resume”.

### Snapshot lifecycle and commit ordering

**Implemented; the pinned real mx CPU save/restart/restore path passed in CI run 46980846853. This is CPU-backend evidence only, not HIP/gfx906 or MI50 qualification.**

The current `--snapshot-resume` path commits one immutable snapshot per successful session turn:

1. A pinned session request completes; its inference timestamps are captured before snapshot maintenance begins.
2. The harness requests `action=save` using a unique temporary basename in the run's private `slot-snapshots/` directory.
3. It checks the returned slot/filename, positive token and byte counts, save timing, regular-file status and exact file size; it then computes SHA-256.
4. It sets the file to `0600`, atomically renames it to an immutable `.slot` name, and syncs the containing directory.
5. It appends the successful request event with snapshot ID, SHA-256, bytes, tokens, save duration, session/slot/turn, prompt hash and run-identity hash. The successful request event is the commit point.

An orphan snapshot without a committed successful request event is ignored. On restart the harness selects the snapshot referenced by the last successful turn for that session, verifies session/slot/turn/run identity and safe filename/path, then verifies file size and SHA-256 before restore. The server restore response must match the requested slot and filename and the saved byte/token counts. Exact mode never silently falls back to transcript replay.

The run identity includes snapshot mode, model/workload/harness/host/server identity and benchmark settings. `--snapshot-resume` must therefore be present for the initial run and every resume invocation. A legacy `--resume` without it remains explicitly marked as degraded transcript replay.

### Crash consistency and concurrent batches

- The append-only request event ledger remains the source of truth; snapshot files are recovery state referenced by committed events.
- If the process stops before snapshot commit and successful request append, that response is not scored; the next invocation resumes from the previous committed snapshot.
- Snapshot filenames are unique, file data is stored under a `0700` directory with `0600` files, and filenames are validated before restore.
- Concurrent requests save their own pinned slot after the individual response completes. Batch inference span is computed from the earliest request inference start to the latest request inference end; post-inference snapshot saves are excluded.
- Snapshot save and restore duration, bytes and tokens are kept in separate summary accounting. Full server/model preload accounting remains part of Workstream 3.

### Remaining engine-level verification

The fake server persists synthetic JSON state and confirms the harness contract only. The pinned real mx CPU integration has already passed process-restart/restore parity: eight committed snapshots, six exact restores, zero restore failures, distinct stable slots and 8/8 greedy token-ID parity. The remaining acceptance run is the same pinned test on the physical MI50 HIP build. Separately, exercise missing/truncated files, wrong session/slot/identity and crash boundaries against the real pinned server where practical. The current fixture does not use a draft model; add a separate save/restore parity case before relying on draft/speculative state in a deployment.

## Workstream 2 — CI that repeatedly resumes each bench until complete

**Status: implemented and CI-verified against the deterministic fake server.** `--max-new-requests N` pauses cleanly after N newly committed session requests (concurrent stops at whole-cohort boundaries). The existing `.github/workflows/tests.yml` pytest job repeats fresh harness/server invocations with `--resume` until complete for `solo`, `switch` and `concurrent`, plus a full sliced solo A/B/A comparison. It has a 16-invocation test cap, a 40-minute job timeout, no-duplicate and run-identity assertions, and uploads synthetic run artifacts for 14 days. The latest completed baseline run 46980846853 passed the suite. This fake-server lane verifies orchestration/reporting only; it is not a hardware benchmark.

### Hosted deterministic CI lane

Use the deterministic fake server and a small synthetic fixture model/workload. Extend the fake server with the same slot save/restore route and state validation contract as the pinned mx server. The test lane should:

- Cover `solo`, `switch` and `concurrent` workloads; include at least one complete A/B/A comparison.
- Force a controlled interruption after a small bounded amount of work (for example, one committed request/turn), terminate the benchmark process/server, then invoke the same benchmark again with `--resume`.
- Repeat the invocation/restart cycle until that bench's manifest/summary reports `complete=true`.
- Keep the same output directory and snapshot directory across iterations. Check that model/workload/server/harness/settings identity is unchanged.
- Enforce both a maximum number of resume attempts and a hard job timeout. An infinite retry loop is not acceptable; exhausted retries must fail the job and preserve diagnostic artifacts.
- Assert that committed requests are never executed/scored twice, every resumed session uses the latest committed snapshot, invalid/corrupt snapshots are rejected, every expected request finishes, and concurrent aggregate coverage counts only complete paired batches.
- Run report aggregation over the fully resumed result, not a fresh result that bypasses the resume path.

The benchmark CLI may need a test-only or general bounded-slice option (for example, stop after N newly committed requests) so CI can deterministically force process restarts. It must stop cleanly, persist its state, and distinguish “paused/incomplete but resumable” from an actual request failure.

A useful job structure is a matrix over the bench scenarios with a bounded loop inside each matrix leg: invoke one slice, inspect the machine-readable summary/exit status, resume the same output directory while incomplete, then assert completion. Do not make CI rerun an entire model load and all earlier requests from scratch.

### Hardware lane

The hosted fake-server job proves resumability and accounting; it does not qualify gfx906. Once a self-hosted runner with the MI50/mx build is registered, add a separately gated/manual hardware workflow using a dedicated runner label and a configured local GGUF path. Do not put a 32 GB model or ROCm dependency on the generic Ubuntu runner, and do not claim the hosted lane is an MI50 test. Keep real snapshot files, server logs and model paths private; upload only sanitized summaries unless explicit storage policy permits more.

## Workstream 3 — preload ledger and weighted report accounting

**Status: implemented; latest completed baseline CI run 46980846853 passed the full suite and uploaded the synthetic report artifact.** Run manifests have a stable `run_id`; every appended event carries that ID. Imported physical attempts are counted once per run-scoped event identity, while separate process starts and restores remain separate events. Confirm the strict-switch follow-up on the newest branch-head run.

### Import and deduplication rules

- Import directories containing `manifest.json`, `events.jsonl` and `summary.json`.
- All manifests in one aggregate report must have the same `identity_sha256`. This prevents pooling different model, workload, server binary, harness, host or settings.
- Deduplicate request attempts by `(run_id, type, event_id, attempt)`; deduplicate unique physical preload/restore events by `(run_id, type, event_id)`.
- A failed request attempt and its later retry remain distinct records. The latest attempt determines whether that logical request is scored; failed attempts remain visible in failure accounting.
- Re-importing the same ledger is idempotent. A second physical start or restore is counted separately even if its local event label collides with an event in another run.
- Byte-identical duplicate event records are ignored and counted. Conflicting content for the same run-scoped event identity fails closed.
- Failed server/model starts must remain importable. The harness now writes an incomplete summary and human-readable summary alongside the failed preload event.

### Metric calculation rules

- Keep scored inference measurements separate from startup and snapshot-restore overhead.
- Pooled per-request decode rate is `sum(generated_tokens) / sum(per_request_decode_seconds)`; pooled per-request prompt rate is `sum(newly_processed_prompt_tokens) / sum(per_request_prompt_seconds)`. Do not average per-request TPS or per-slice TPS.
- In `concurrent` mode, those pooled rates describe per-request activity, not system aggregate throughput. System aggregate throughput is calculated separately as total generated tokens across complete batches divided by the sum of complete-batch inference wall spans. Partial or uneven batches are excluded.
- Arithmetic request means and medians are calculated from deduplicated raw observations, with sample counts. Never average segment means or medians.
- Report server/model preload attempts, successes, failures and total elapsed time separately from inference metrics.
- Report all restore attempts/successes/failures, and exact-snapshot versus transcript-replay subsets. Include snapshot bytes/tokens saved and restored.
- Report token-weighted restore elapsed mean (`sum(restore_elapsed_ms * restored_tokens) / sum(restored_tokens)`) alongside the unweighted mean. The elapsed metric is client-observed wall time; engine-reported `restore_ms` is shown separately.
- Report unique scored requests, duplicate/replayed event records, run-scoped unique physical event counts, resume count and retry-budget state where `slice-controller.json` is available.
- Include the exact note: **Preload time is reported separately and is not counted again in per-request or per-batch performance metrics.**
- Do not silently add preload/restore time into inference latency or throughput. If an end-to-end metric is later introduced, define its event inclusion and numerator/denominator explicitly.

### Output and command

Each run writes `summary.json` and `summary.md`. The A/B/A comparator includes separate preload/resume accounting for A1, candidate B and A2 in `comparison.json`.

Aggregate repeated imports or independent runs of the exact same identity:

```bash
python scripts/session_bench.py report --run runs/session/switch-a --run runs/session/switch-b --out reports/session-switch
```

The command writes `report.json` and `report.md`; it does not average already-aggregated segment summaries. The report states completeness, run count, snapshot-resume modes, pooled inference metrics, preload/restore accounting and deduplication counts.

### Deterministic tests and acceptance criteria

The focused suite covers:
- pooled per-request decode/prompt rates from token/time totals, plus pooled concurrent aggregate throughput from complete batch wall spans;
- arithmetic means and medians from raw observations with uneven sample counts;
- token-weighted and unweighted snapshot-restore wall-time means;
- duplicate ledger ingestion without double-counting requests or physical events;
- independent runs with colliding local event labels remaining separate;
- mismatched identities and conflicting duplicate events rejected;
- failed server startup retained as an importable failed preload;
- legacy, mixed-format and current preload resume counting;
- repeated report generation after each fully resumed `solo`, `switch` and `concurrent` CI scenario, including retry-budget and Markdown output checks.

Only mean and median request latency are currently reported. Additional percentiles must be calculated from the same raw observation set; they must never be derived by averaging prior segment percentiles.

### Verification boundary and remaining gates

**Latest fully green PR #12 head before this documentation-only refresh:** `c310dbcb5194d4208024ae04e85b53da75ee555b`.

The exact-head [CI run 47003800221](https://github.com/HelaFaye/OmniCortex/actions/runs/47003800221) passed all three jobs:
- pytest: **879 passed, 34 skipped, 6 warnings**;
- generic llama.cpp integration: **17 passed, 2 skipped**;
- pinned mx-llama.cpp CPU snapshot integration: **11 passed**, including the strict GPU-switch and source/binary provenance regression tests.

Artifacts uploaded: `mx-session-snapshot-47003800221` (865 bytes) and
`session-bench-resume-47003800221-1` (62,688 bytes). The run is still CPU-only; it does not demonstrate HIP/GFX906
operation, GPU offload or MI50 performance. The semantic-assertion gate for `--require-semantic-checks` is now
tested as part of the 879-test suite and requires nonempty coverage for both sessions.

The remaining gates are physical MI50/HIP snapshot qualification, instruction-tuned semantic workload execution on
the target, and matched solo-A1 / two-slot-B / solo-A2 hardware performance trials.

#### Real pinned mx CPU result

Source: `mxxm-t/mx-llama.cpp` commit `557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`.

Inspected sanitized artifact `mx-session-snapshot-46979277205` (865 bytes; SHA-256 `01aea98d37bb5d9fd99807e754d54b92df5dbb252ff35962a258565f521cd135`):
- `llama-server` SHA-256: `1b88fc7b6d6946e0cc407ebf8a2c28a223895000703c011f4d3b8ae451d45af0`;
- server version: `1.0.0-dev (build 1, commit 557a606)`, GNU 13.3.0;
- generated model SHA-256: `adf392234e26903221cc0253d7fe83cd06efbc75a903d00fa16cb1916230ff0f`;
- workload SHA-256: `1b17ec20a9bda841aed19b4a14c6aee64e8b0b32ad485a9bf15562a0510724d3`;
- host: Linux 7.0.0-1020-aws x86_64; HIP/GPU fields null; CPU backend (`ngl=0`);
- model/server context 2048; two server slots; 8/8 uninterrupted/resumed scored requests;
- eight committed snapshots; seven process-resume invocations; six successful exact restores; zero restore failures;
- stable session mapping: `amber → slot 0`, `cobalt → slot 1`;
- 817,920 bytes / 3,004 tokens saved; 529,392 bytes / 1,944 tokens restored;
- session isolation and greedy token-ID parity passed.

This proves the pinned server's CPU slot-state serialization, process restart/restore, slot affinity and greedy continuation parity.
The fixture is an offline randomly initialized tiny Llama model: it does not test semantic answer quality, HIP/gfx906 operation,
GPU offload, VRAM headroom or MI50 performance. The latest test job reused a validated cached binary; the earlier green run
[46973555463](https://github.com/HelaFaye/OmniCortex/actions/runs/46973555463) built the pinned server from this same exact source pin.

#### Synthetic repeated-resume/report artifact

Inspected artifact `session-bench-resume-46979277205-1` (62,728 bytes; SHA-256 `9837f3e45de7198693317b1040b7a24efca44e946f792a06e2b0f347e466d14f`). It contains complete `solo`, `switch`
and `concurrent` fake-server scenarios. The sliced A/B/A switch comparison passed complete rendered-prompt-hash and token-ID
parity for all eight requests, with the semantic fixture checks passing. The concurrent fixture pooled **4/4 complete batches**
and reported 5,733.397 tokens/s from deterministic fake batch spans. This is synthetic report-regression evidence only; it is
not real mx CPU or MI50 performance data.

#### Remaining MI50/HIP acceptance gate

No physical MI50/GFX906 execution is available from the hosted Actions runner. At that earlier handoff PR #12 remained open; it has since merged. The same
integration against a HIP-built pinned mx server on the actual MI50 host. With `OC_MX_EXPECT_GPU=1`, the test cannot be skipped:
missing checkout/server/converter inputs, nonpositive `OC_MX_TEST_NGL`, missing expected device, absent or unwritable
`OC_MX_QUALIFICATION_REPORT`, or unavailable `hipconfig --version` / `hipcc --version` is a test failure. It then checks the
expected device in `llama-server --list-devices`, requires nonzero GPU layer offload in both server logs, and writes the
server/model/workload hashes plus host/HIP provenance to the JSON report. Only the optional CPU lane may skip for missing local build inputs.

### Next engineer — immediate execution sequence

The next task is **physical MI50/HIP qualification**, not more fake-server work or a repeat CPU-only build.

1. Start from this PR branch and read the root `AGENTS.md` plus this handoff. Confirm the current PR head and its required checks are still green before touching the hardware lane.
2. On the actual MI50 host, record the environment and confirm the card is visible:
   ```bash
   uname -a
   hipconfig --version
   hipcc --version
   rocminfo | grep -E -i -C 2 'MI50|gfx906'
   ```
   Also save the output of `llama-server --list-devices` after the build. Do not infer the GPU from the host profile or from a successful HIP compile.
3. Build the pinned mx revision for gfx906 using the documented helper command below. The test requires `OC_MX_LLAMA_SERVER` to resolve to `$OC_MX_LLAMA/build/bin/llama-server`; do not point it at a separately installed or stale executable. Keep `-j 2` for the initial build and keep `GGML_ENABLE_CUSTOM_AR=0` for the first qualification.
4. Run the GPU-qualified integration command below with `OC_MX_TEST_NGL=99`, `OC_MX_EXPECT_GPU=1` and `OC_MX_EXPECT_GPU_DEVICE=MI50`. Use a fresh `--basetemp` so the uninterrupted/restarted server logs and snapshot files are retained for inspection.
5. Inspect `artifacts/mi50-session-snapshot-result.json`. Require `gpu_expected=true`, `gpu_device_match` to be MI50, `gpu_offload_verified=true`, `server_ngl>0`, eight committed snapshots, six successful exact restores, zero restore failures, stable distinct slots and `token_id_parity_verified=true`. Check that server/model/workload hashes, `hipconfig_version` and `hipcc_version` are populated. Preserve the JSON, server logs, build output and environment inventory together.
6. If the test fails, do not weaken the assertions or treat a device-list match as a pass. Inspect the retained `uninterrupted/server.log` and `restarted/server.log`, the slot files, the exact server build and HIP visibility/toolchain outputs; record the first failing request/restore and fix the underlying cause.
7. After snapshot correctness passes, run a suitable instruction-tuned model with `--require-semantic-checks`. The workload must define at least one meaningful `contains` or `not_contains` assertion for each session; missing checks or failed assertions must return nonzero. The tiny random fixture is strictly a serialization/slot/parity test. Then run matched target-workload solo-A1 / two-slot-B / solo-A2 trials and review per-session latency/fairness, first-turn regression, memory headroom, preload cost and restore overhead separately from inference throughput.
8. Keep multi-slot serving opt-in until the MI50 correctness gate and target-workload hardware performance review are complete. PR #12 has since merged, but this CPU qualification and synthetic report timings do not qualify the physical GPU.

#### Pinned MI50 build and test commands

```bash
# In the LXC container, with /opt/rocm mounted read-only and the planned environment applied.
. "$HOME/mi50-arm/scripts/rocm-env.sh"
hipcc --offload-arch=gfx906 "$HOME/mi50-arm/tests/hip-smoke.hip" -o /tmp/mi50-hip-smoke
/tmp/mi50-hip-smoke

# Build the exact pinned mx source in a separate checkout and include backend parity tooling.
bash scripts/build_llama_tools.sh --backend hip \
  --repo https://github.com/mxxm-t/mx-llama.cpp \
  --ref 557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08 \
  --dir "$HOME/mx-llama.cpp-qualified" --portable --backend-ops \
  --cmake "-DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF" -j 2

git -C "$HOME/mx-llama.cpp-qualified" rev-parse HEAD
file "$HOME/mx-llama.cpp-qualified/build/bin/llama-server"
"$HOME/mx-llama.cpp-qualified/build/bin/llama-server" --list-devices
LLAMA_BIN="$HOME/mx-llama.cpp-qualified/build/bin" "$HOME/mi50-arm/scripts/gpu-parity.sh" -b ROCm0

mkdir -p artifacts
export GGML_ENABLE_CUSTOM_AR=0
export OC_MX_LLAMA="$HOME/mx-llama.cpp-qualified"
export OC_MX_LLAMA_SERVER="$OC_MX_LLAMA/build/bin/llama-server"
export OC_MX_TEST_NGL=99
export OC_MX_EXPECT_GPU=1
export OC_MX_EXPECT_GPU_DEVICE=MI50
export OC_MX_QUALIFICATION_REPORT=artifacts/mi50-session-snapshot-result.json
python -m pytest -q -p no:cacheprovider -rs \
  --basetemp=artifacts/mi50-pytest-tmp \
  tests/test_session_bench_mx_integration.py
```

A passing run must emit the JSON report and preserve the basetemp directory. If pytest fails before the report is written,
the basetemp directory is the primary source for server logs and the precise failed assertion.

## Repository-wide pull-request review (2026-12-02)

At the time of that historical snapshot the repository had two open pull requests. PR #11 merged first; PR #12 subsequently merged on 2026-12-04.

### PR #11 — merged

PR #11 was merged on 2026-12-02 as `e42d0cb437d626a213116e7eae1f5199eb78d275`.
Its latest code checks passed on head `704d6c4b9f37e10ff61586d5420d664a33a8c19b`:
- [tests run 46964988617](https://github.com/HelaFaye/OmniCortex/actions/runs/46964988617): pytest 846 passed, 33 skipped, 6 warnings; llama.cpp integration passed.
- [REA run 46964988724](https://github.com/HelaFaye/OmniCortex/actions/runs/46964988724): passed, including the target-newer-than-model control, target build without token access, REA analysis, llama.cpp build, model resolution/download, provenance capture, serve, ask-and-grade, and artifact upload.
- Inspected artifact `re-describe` from run 46964988724. It records model repo revision `91cad51170dc346986eccefdc2dd33a9da36ead9`, model file SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`, llama.cpp commit `cdaf1d9e8741c7e859ff88ed99d737737d3e2a64`, server SHA-256 `76e84bec823828ad081c87839bbdfe034fb29d9efc11074effde858dbcb0bf82`, REA 7.0.0, and pinned target commit `8db8753d55850a1e36cf61db19faf8f08fa90f30`. The experiment scored 1/10 right with evidence and 0/10 without; this is a measurement, not a general model capability claim.

### PR #12 — historical pre-merge snapshot (superseded 2026-12-04)

At the time of this historical snapshot, PR #12's branch was `feat/session-aware-serving-bench` and the PR was open, non-draft and unmerged. The current synchronized head is `429e4189a64b447c60e550a2f186fe334ef3782e`; exact-head [run #47221636070](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636070) passed all four test jobs (pytest 978/34/7 warnings, Playwright 1, llama.cpp 17 passed/2 optional skips, pinned mx CPU snapshot 11). Binary matrix [run #47221636041](https://github.com/HelaFaye/OmniCortex/actions/runs/47221636041) has nine successful targets and a macOS ARM64 retry in progress. Physical MI50/HIP and target-workload gates remain mandatory.

The CPU qualification is complete. The physical MI50/HIP save/restart/restore, actual GPU layer offload, semantic session-isolation and output-parity qualification remains mandatory. The merge did not satisfy the separate MI50 gate or target-workload hardware performance review; keep serving promotion blocked until those checks pass.

The Proxmox implementation/test changes are on head `0063538191d358ece69b02fb9443eecd5ad1ee09`. This handoff
was subsequently refreshed in a documentation-only commit. Earlier exact-head runs
[47028871952](https://github.com/HelaFaye/OmniCortex/actions/runs/47028871952) and
[47028871962](https://github.com/HelaFaye/OmniCortex/actions/runs/47028871962) were queued, not completed.
The final branch tip's checks must be read from GitHub before treating the software changes as CI-validated.


## Proxmox preflight review follow-up (2026-12-02)

The current branch remains `feat/session-aware-serving-bench` in [PR #12](https://github.com/HelaFaye/OmniCortex/pull/12).
Follow-up code commit: `9dda28399f198e7f91c79552cb4ef9432daedea8` (parent `12b1d66f250e0eef6ddce19e565e1ac3c74b6df8`).

A focused review found a gap in the previously described DRM-node guard: `scripts/proxmox_lxc.py:gpus()` used
sysfs `<PCI device>/drm/renderD*` entries to populate the paths passed into LXC, but did not check that the
corresponding host `/dev/dri/renderD*` node existed. The follow-up now includes render/card nodes only when the
host `/dev/dri` node exists. The `--rocm` plan therefore blocks a sysfs-present/device-node-absent MI50, and
the in-container `check` explicitly fails when ROCm is configured but either `/dev/kfd` or a render node is absent.

Regression coverage:
- `tests/test_proxmox.py::test_rocm_plan_blocks_missing_render_node` keeps the sysfs entry while removing the actual
  host device node and verifies the generated ROCm plan is blocked.
- `tests/test_proxmox.py::test_proxmox_check_requires_render_node_when_rocm_is_configured` verifies the LXC check
  fails when KFD is present but its render node is missing.
- The normal MI50 fixture now models both sysfs and `/dev/dri/renderD128`.

The Proxmox guide now states that sysfs alone is insufficient. Hardware state is unchanged: there has still been no
physical Proxmox, Orange Pi, ROCm, patched amdgpu/KFD or MI50 execution in this session. PR #12 was later merged on software evidence; do not treat the merge as hardware qualification or
promote multi-slot serving on the strength of these simulated tests.

At parent head `12b1d66`, tests run [47031000616](https://github.com/HelaFaye/OmniCortex/actions/runs/47031000616)
and binary matrix run [47031000575](https://github.com/HelaFaye/OmniCortex/actions/runs/47031000575) were still
running; the browser-extension, Windows ARM64 and macOS ARM64 jobs had passed, while Windows x64 was cancelled.
The DRM-node fix is at `9dda28399f198e7f91c79552cb4ef9432daedea8`; inspect fresh workflows for this exact head
before treating the new regression coverage as CI-passed.


## Proxmox regression and exact-head CI follow-up (2026-12-03)

The current branch is `feat/session-aware-serving-bench` in [PR #12](https://github.com/HelaFaye/OmniCortex/pull/12).
The latest code commit at this handoff refresh is `c1290e4c3c2efe6b91b651288171a6bb874cd21a`; the preceding
Proxmox host/container DRM-node correction is `9dda28399f198e7f91c79552cb4ef9432daedea8`.

### Regression analysis and correction

Exact-head tests run [47031565243](https://github.com/HelaFaye/OmniCortex/actions/runs/47031565243) on
`797742aa18936d0c3c477178b770316eecaffe61` reported 888 passed, two failed, 34 skipped and six warnings.
The two failures were expectations for diagnostic wording:
- The non-coherent RK3588 warning said `cache-coherent`; a test searched for `coherency`. The test now verifies
  the actual warning and explicitly asserts `HSA_USERPTR_FOR_PAGED_MEM=0`.
- The VFIO blocker did detect the non-`amdgpu` binding, but its message said the AMD GPU "is vfio-pci".
  The source now reports "bound to vfio-pci" and continues to report an unbound GPU as "unbound".

No blocker was removed or relaxed. The correction is in `c1290e4`.

### Exact-head validation

For `c1290e4c3c2efe6b91b651288171a6bb874cd21a`:
- [Run 47032452974](https://github.com/HelaFaye/OmniCortex/actions/runs/47032452974): pinned mx CPU snapshot integration **11 passed**; generic llama.cpp integration passed; full pytest was still in progress when this note was prepared.
- [Run 47032452937](https://github.com/HelaFaye/OmniCortex/actions/runs/47032452937): binary matrix in progress. Browser extension, Windows ARM64 and macOS x64 jobs had passed at the last inspection.

The pinned mx report from run 47032452974 records source commit
`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`, x86_64 CPU server SHA-256
`1b88fc7b6d6946e0cc407ebf8a2c28a223895000703c011f4d3b8ae451d45af0`, generated model SHA-256
`adf392234e26903221cc0253d7fe83cd06efbc75a903d00fa16cb1916230ff0f`, workload SHA-256
`1b17ec20a9bda841aed19b4a14c6aee64e8b0b32ad485a9bf15562a0510724d3`, eight committed snapshots, six restores,
zero restore failures and token-ID parity. This remains CPU-only evidence (`--ngl 0`), not GPU qualification.

### Hardware acceptance remains blocked on physical execution

No Proxmox host, Orange Pi, mounted ROCm runtime, patched amdgpu/KFD kernel or MI50 was accessible in this
software-validation session. PR #12 has since merged; keep multi-slot serving opt-in. After current software CI is green, the
next physical operator should follow `docs/PROXMOX.md` in order: host inventory and firmware-mode VBIOS/BAR
window; reviewed LXC plan and apply; in-container KFD/render-node access and `rocminfo` gfx906 agent; MI50 HIP
smoke; pinned mx HIP build with `--backend-ops`; device enumeration and `gpu-parity.sh -b ROCm0`; GPU-qualified
snapshot/semantic isolation; then matched solo-A1 / two-slot-B / solo-A2 workload trials. Keep the raw model,
runtime, binary and thermal/memory provenance with the qualification report.

## Post-merge validation and follow-up (2026-12-04)

PR #12 merged into `main` at [`d2bb584`](https://github.com/HelaFaye/OmniCortex/commit/d2bb584df721cd8181a5390dbe40047e5fe8c8e0). Post-merge test run
[#47239109214](https://github.com/HelaFaye/OmniCortex/actions/runs/47239109214)
passed all four jobs: pytest 978 passed / 34 skipped / 7 warnings; Playwright
1 passed; generic llama.cpp 17 passed / 2 optional Docker skips; pinned mx CPU
snapshot integration 11 passed.

The pinned mx job rebuilt its CPU server from
`mxxm-t/mx-llama.cpp@557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`: the exact
mx cache key was not found, so the build step executed. The report
(`mx-session-snapshot-47239109214`) verifies server binary SHA-256
`1b88fc7b6d6946e0cc407ebf8a2c28a223895000703c011f4d3b8ae451d45af0`,
model hash `adf392234e26903221cc0253d7fe83cd06efbc75a903d00fa16cb1916230ff0f`,
workload hash `1b17ec20a9bda841aed19b4a14c6aee64e8b0b32ad485a9bf15562a0510724d3`,
eight committed snapshots, six exact restores, zero failures, 8/8
uninterrupted/resumed token-ID parity and stable `amber → 0` /
`cobalt → 1` slots. The run used `server_ngl=0`, x86_64 CPU; it is not
gfx906/HIP qualification.

The completed binary matrix
[#47229039996](https://github.com/HelaFaye/OmniCortex/actions/runs/47229039996)
passed all 10 targets, including Linux ARMv7/QEMU. The later PR matrix
[#47237360555](https://github.com/HelaFaye/OmniCortex/actions/runs/47237360555)
completed successfully with **10/10 target jobs passed**.

Open PR #24's old head passed exact-head run #47242735843: pytest 978/34/7,
Browser UI and llama.cpp integration all passed. The branch is synchronized with merged main commit `6850603`; a fresh, green exact-head workflow on the combined tree is required before merge.

The PR merge does not qualify physical Proxmox/Orange Pi/MI50 hardware,
VBIOS/BAR/coherency, mounted ROCm runtime, gfx906 HIP backend parity,
actual GPU layer offload, target semantic isolation, VRAM headroom or
matched solo-A1 / two-slot-B / solo-A2 performance. Preserve the fail-closed
hardware promotion gate in `docs/PROXMOX.md` and `docs/ROADMAP.md`.
