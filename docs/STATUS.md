## Exact-head Actions evidence refresh — 2026-12-27 PST

A companion evidence update is staged on [`audit/bsl-interval-evidence-20261227`](https://github.com/HelaFaye/OmniCortex/tree/audit/bsl-interval-evidence-20261227), based on corrective PR #77's exact head `9040a480d2aeae60d1ec0df4ee31e81d2245b36a`. See [BSL-INTERVAL-EVIDENCE.md](licensing/BSL-INTERVAL-EVIDENCE.md) for the complete run IDs and observations.

Four PR workflows were created against that head on 2026-12-25 15:44:30Z: tests [51809154034] (12 failed, 2 skipped), Android [51809154052] (APK failed, emulator skipped), LittleBit client E2E [51809154070] (one failed job), and binaries [51809154036] (one failed, seven skipped). Every failed job reported `runner_id=0`, no runner name and zero steps; representative step queries were empty, all four artifact queries returned zero artifacts, and representative job-log retrieval returned `BlobNotFound`. No test or build command ran. These are startup failures, not product-code results; the underlying runner/account cause is still unknown.

The earlier evidence note that the latest docs-only head had no associated workflows is superseded: these four runs are associated with `9040a48`, and their actual creation time is December 25 (not December 27). No CI has been rerun or dispatched. Because `.github/workflows/tests.yml` runs on every pull request, the documentation correction is kept on a non-PR companion branch to avoid an implicit broad test run; no billing or runner settings were changed.

---

## BSL interval evidence and access-history handoff — 2026-12-25 PST

Added [`docs/licensing/BSL-INTERVAL-EVIDENCE.md`](licensing/BSL-INTERVAL-EVIDENCE.md) to the corrective PR. It records the first root `LICENSE` commit (`f00a7d9`, 2026-12-25 08:20:50Z), the `NOTICE` commit one second later, the adoption-sequence end (`7f2f79f`, 09:07:34Z), the release/artifact checks, and the remaining evidence needed to assess the temporary-license interval. GitHub reported the repository private at the point checked; historical visibility, collaborator access, recipient copies and the legal effect remain unresolved.

The record identifies the personal-account Security log as the next useful evidence source: preserve a filtered export for `repo:HelaFaye/OmniCortex`, inspecting `repo.access`, `repo.add_member` and `repo.remove_member`. GitHub documents a 90-day Security log retention window. Repository Traffic Insights can add aggregate clone/view/path counts for the last 14 days but cannot identify every reader. These records can improve the factual timeline; neither is a file-level record of every copy or download.

The evidence record also documents that the final adoption push workflows produced zero artifacts and failed before runner steps. GitHub Status reported no public incident on 2026-12-25; runner allocation cause remains undiagnosed pending the Actions run annotations and account usage/budget evidence.

---

## Interim licensing restored on a corrective branch — 2026-12-25 PST

A 23-commit BSL adoption sequence reached `main@7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c`, adding a root `LICENSE` and `NOTICE`, 18 source/test SPDX headers, and one package metadata declaration. The adoption was premature relative to the project's own release gates: the standard BSL text was incomplete, the new Additional Use Grant differed from the reviewed draft, no positive version-specific path/hash manifest existed, and file/contributor/third-party clearance remained open.

Created corrective branch [`recovery/bsl-adoption-hold-20261225`](https://github.com/HelaFaye/OmniCortex/tree/recovery/bsl-adoption-hold-20261225) from that exact main head. It restores the affected source/package files to their pre-adoption blobs at `977b9e738601a1b766139a91995446dba126d3b3`, removes the root license/notice, and records the legal uncertainty. No history is rewritten and no functional source/test logic is changed. The correction was pending review/merge when this entry was written; after the corrective PR merges, the default branch will no longer contain those declarations.

The correction does not decide whether earlier access or copies generated enforceable rights and does not purport to revoke any rights already granted. Counsel must assess that interval and any recipient copies. Current GitHub metadata reported the repository private on 2026-12-25, but this does not establish historical visibility or distribution.

The latest CI-triggered corrective PR #77 head was `426bdc74f69d9a512fc980d7586d6876d6bd1f0d` (the source/header restoration was already present; the subsequent `1031329c462591e86a82c5d42985dd634dbe25bb` commit changes only status/decision-record prose). On head `426bdc74`, tests [run 51763301522](https://github.com/HelaFaye/OmniCortex/actions/runs/51763301522) had 12 failed and 2 skipped jobs; Android [run 51763301528](https://github.com/HelaFaye/OmniCortex/actions/runs/51763301528) had the APK job fail and emulator job skip; client end-to-end [run 51763301558](https://github.com/HelaFaye/OmniCortex/actions/runs/51763301558) had its only job fail; and binaries [run 51763301539](https://github.com/HelaFaye/OmniCortex/actions/runs/51763301539) had one failed and seven skipped jobs. Every failed job reported `runner_id=0`, an empty runner name and zero steps. These are runner-startup failures, not product-test results; there is no CI pass or code-level failure evidence from these runs. The later `1031329c` docs-only head has no associated workflow runs in the current Actions query. The previous check attempts on heads `5992695` and earlier also failed in the same way.

---

# Progress and plan

## AI-assisted source rights — U.S. legal update — 2026-12-24 PST

The BSL decision record now includes the March 18, 2025 D.C. Circuit opinion in `Thaler v. Perlmutter` and the Supreme Court's March 2, 2026 denial of certiorari. The denial is not a Supreme Court merits ruling; the D.C. Circuit decision concerned a work expressly submitted with an AI system as sole author and did not decide Thaler's waived alternative argument that he himself authored the work through creating/using the system. The U.S. Copyright Office separately recognizes that human modifications and creative arrangement can qualify, while prompts alone do not. This narrows the legal distinction for AI-assisted software and avoids treating the case as a ruling on all AI-assisted code.

Updated [BSL-ADOPTION-DECISIONS.md](licensing/BSL-ADOPTION-DECISIONS.md) with this current-law nuance, clarified which Anthropic terms apply to consumer versus commercial Claude Code use, and the evidence needed to establish which terms governed each session. No conclusion about copyrightability or ownership of individual files has been made; the first six plugin packages remain unlicensed candidates pending per-file human-authorship and contract review.

---

## BSL adoption and AI-contribution rights audit — draft remains non-operative — 2026-12-24 PST

Verified the current BSL 1.1 mechanics against MariaDB's official text and SPDX. The existing proposal retains BSL 1.1, a US$2,000,000 worldwide consolidated Gross Receipts threshold for the Additional Use Grant, and GPL-2.0-or-later as the Change License. The Licensor identity and exact version-specific Licensed Work remain unresolved; no Change Date is assigned. No operative `LICENSE`, source headers or SPDX declarations were added.

Audited GitHub path history and full commit objects for the six relatively self-contained plugin candidates. Their source was introduced in Claude-authored/committed changes with Claude Opus 5.5 co-author trailers: `35b97e8` (Adversarial Canary and Audio Stem Map), `9a09603` (Claim Spotter), and `2d71a41` (Graph Screens, Jewel Styles and Theme Pack). The checked path histories show no later maintainer-authored source commits for these six packages; the later `651411b` changes are rename/manifest updates. This is provenance evidence, not a copyrightability or ownership conclusion.

The current Anthropic Consumer Terms and Commercial Terms assign/recognize rights in Outputs only to the extent of rights Anthropic has ("if any"). The U.S. Copyright Office's 2025 report states that prompts alone do not establish authorship, while human expressive modifications or creative arrangement may qualify. Which Anthropic terms applied to each session, and the degree of human authorship, remain to be evidenced.

Added [BSL-ADOPTION-DECISIONS.md](licensing/BSL-ADOPTION-DECISIONS.md), updated [SPLIT-REPOSITORY-READINESS.md](licensing/SPLIT-REPOSITORY-READINESS.md), and corrected the AI-metadata distinction in [SOURCE_REGISTER.md](licensing/SOURCE_REGISTER.md). The source register now treats Claude author/co-author fields as provenance metadata rather than as legal author designations. The next inputs required are the exact legal Licensor identity and the Anthropic account/service type used for the cited Claude Code sessions. Qualified counsel review remains required before a BSL release.

---

## Plugin and integration repository split — licensing remains on hold — 2026-12-24 PST

Created the 16 planned repositories for the 11 remaining plugin packages, four standalone clients/integrations, and the shared Plugin SDK; verified the existing `OC-ComfyUI-Plugin` destination. GitHub metadata checks show all 17 destinations are public, on `main`, and empty (`size: 0`). No source has yet been extracted, so no destination contains a Licensed Work.

The per-repository source, history, dependency and licensing gates are recorded in [SPLIT-REPOSITORY-READINESS.md](licensing/SPLIT-REPOSITORY-READINESS.md). Several plugin packages are relatively self-contained candidates; Cluster Offload, Semantic Friction, Concept Translation, Pose and NeMo Gym need explicit core/API decoupling. ComfyUI custom nodes remain on legal hold because the GPL-3.0 extension boundary is unresolved. Path-history checks also found Claude co-author/author records across the source packages; these require a human rights determination and do not themselves decide ownership.

**No BSL license was added.** The existing BSL 1.1 proposal is still expressly non-operative. Its Licensor identity, positive version-specific file/hash manifest, contributor-rights review, dependency boundaries, artifact notices and qualified legal review remain open. Do not copy the draft into an operative `LICENSE`, add source headers, or imply that empty public repositories are BSL-licensed. The clean-room `OC-Plugin-SDK` is the best first target once the final licensor/terms are approved and original source is implemented.

---

## LittleBit maintained-fork migration — exact-head validation green — 2026-12-25

The maintained implementation fork [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) is pinned at `b6acb8ef8159e4a394c43edaac54134b653435d9`, identical to SamsungLabs/LittleBit `main` at the reviewed point and 15 commits beyond OmniCortex's former pin. The fork retains CC BY-NC 4.0; moving repository ownership does not change source rights or grant commercial permissions.

- Fork maintenance/provenance policy: [HelaFaye/LittleBit PR #1](https://github.com/HelaFaye/LittleBit/pull/1), draft, open and mergeable.
- OmniCortex migration: [PR #69](https://github.com/HelaFaye/OmniCortex/pull/69), draft, open and mergeable. Current validated head: `6855f75dfb51bc1046377061866834685f7218aa` (21 files changed).
- Follow-on independently licensable implementation plan: [issue #68](https://github.com/HelaFaye/OmniCortex/issues/68). It must be implemented in a separate clean-room repository, not inside the inherited CC BY-NC fork.

**Exact-head validation on PR #69 head `6855f75dfb51bc1046377061866834685f7218aa`:**

- **Tests workflow [#51718024125](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125): success, no failed jobs.** Python 3.11 and 3.13 each report 1,357 passed, 36 skipped and 98 warnings; Ruff passed on both. The separate Python 3.11 Qwen3 emotion-model integration check passed (1 passed).
- **Published LittleBit HF checkpoint CPU smoke:** passed with the exact maintained fork checkout/origin/revision/clean-state checks, checkpoint archive checksum, model load, finite-logit forward pass, generation and 196 projection-module/folded-factor checks. The smoke passes `trust_remote_code=False` explicitly; the legacy CLI option is only a deprecated no-op. Artifact [17822590181](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17822590181). The report records the 588 missing quantization-metadata buffers as loader warnings; the smoke still completed successfully. This is checkpoint compatibility and CPU inference smoke evidence, not a quality result.
- **Client end-to-end [#51718024159](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024159): success.** The LittleBit-backed CLI, Studio browser chat, native Godot UI and Kivy UI journeys passed.
- **Android [#51718024115](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024115): success.** APK build and embedded-version check passed (artifact [17822332480](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024115/artifacts/17822332480)); the x86-64 emulator APK and self-test passed 14 checks with 0 failures (artifact [17822294289](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024115/artifacts/17822294289)). The scanner check exercised the Google Play Services fallback because its QR scanner module was still downloading; successful QR decoding is not established.
- **Hosted CPU A/B benchmark:** all three replicas completed 20 paired AB/BA repetitions each (40 successful trials, 0 failed trials per replica). Separate reports: [replica 1](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17821034711), [replica 2](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17822033096), [replica 3](https://github.com/HelaFaye/OmniCortex/actions/runs/51718024125/artifacts/17822745765). These are exploratory hosted x86-64 CPU measurements; retain replicas separately and do not infer MI50/ARM performance or model-quality equivalence.
- Also passed: Playwright browser UI, llama.cpp integration, LittleBit GGUF Q6_K import/forward, Godot, Kivy, and Linux x86-64, Windows x64 and macOS ARM64 native installers. The optional pinned mx-llama.cpp CPU-slot snapshot was skipped by design.

The earlier zero-step/zero-log runner-start failures on prior heads are superseded by these real exact-head executions. No current runner-start blocker is outstanding.

**Validation boundaries:** LittleBit training, matched model-quality evaluation, next-token fidelity, MI50/gfx906, ROCm/HIP, ARM execution, physical hardware, throughput qualification and power/thermal behaviour remain unverified. The hosted CPU throughput lane does not change those limits. Fork training still hard-codes BF16; no FP16/FP32 adaptation is claimed.

**Next:** keep PR #69 and LittleBit PR #1 draft pending owner review. Preserve the inherited CC BY-NC boundary. Do not begin the independent implementation until the migration and its provenance/licensing review are complete; follow issue #68 for the clean-room design, dependency and patent/FTO gates.
## Release gate: macOS jobs recorded, not required — 2026-12-24

- **Why:** GitHub's hosted macOS runners could not be assigned twice on `main` (`7995db0`) for "Native client installer (macOS ARM64)", and the same happened to the binaries `macos-x64` job. Every other test job passed.
- **Gate:** `binaries.yml`'s release gate now reads the newest completed `main` tests run through `scripts/ci/release_gate.py`. Every job must succeed or be skipped except macOS jobs, whose results go into `BUILD_PROVENANCE.txt`. Android must still succeed.
- **macOS builds:** `continue-on-error`.
- **Release job:** requires the Linux x64/ARM64, Windows x64/ARM64 and both extension assets, and lists the optional assets not built.
- **Tests:** `tests/test_release_gate.py` covers the gate decisions and the workflow wiring.

## Release preparation: v0.1.2 and a single project version — 2026-12-24

- The root `VERSION` file (`0.1.2`) is now the project version:
  - the Kivy APK reads it through Buildozer's `version.filename`;
  - the browser extensions take their manifest version from it;
  - the release gate requires the tag to be `v` plus `VERSION`, with notes in `docs/releases/`.
- v0.1.1's APK still carried 0.1.0. The Android workflow now checks the built APK's manifest `versionName` and file name with `tests/android/check_apk_version.sh`.
- Checked here: `tests/test_project_version.py` (7 tests). It covers Buildozer 1.5.0's actual lookup, the extension ZIP manifests, the workflow gates, and the APK checker against a fake `aapt`. The real APK check runs only in the Android workflow.
- Release notes: [releases/v0.1.2.md](releases/v0.1.2.md). Steps and what remains: [RELEASE_HANDOFF.md](RELEASE_HANDOFF.md).

## Installer: standalone or Proxmox VE deployment — 2026-12-24

`scripts/install_product.py` gains `--deploy standalone|proxmox` (default standalone, unchanged). `--deploy proxmox` (`scripts/install_proxmox.py`) detects where it runs:
- **Proxmox VE host:** plans device passthrough for an existing, running LXC container with `proxmox_lxc.py`. With `--yes` as root, it applies the plan, copies the committed checkout into `/opt/omnicortex`, installs Studio there (`--role studio`), and runs `proxmox_lxc.py check`.
- **Inside a container:** installs the selected profile, then runs the check.
- **ARM board without Proxmox VE:** fails closed and points to Carbide's planned source-built ARM64 Proxmox VE package set (Carbide Phase 6), which this installer will use once it is published.
- **Other computers without Proxmox VE:** says to install Proxmox VE first.

Verified only with `tests/test_install_proxmox.py` on simulated hosts (18 cases, with no real `pct` calls). Not yet run on a physical Proxmox node. Next: an Armbian Trixie variant of the mi50-arm image (Carbide Phase 6 step 7), then Carbide's Proxmox VE source builds.


## llama.cpp compatibility: quantized GGUF tensors with trailing unit dims — 2026-12-24

A manual run of the llama.cpp upstream compatibility workflow on `main` at `a5068a7` (run [51501423498](https://github.com/HelaFaye/OmniCortex/actions/runs/51501423498), llama.cpp `b13681` at `1d113fe07aaf9ab8cd2348b386df10c6df711374`) failed `test_quant_fidelity_end_to_end` with `ValueError: all input arrays must have the same shape` in `extract_activations_gguf.layer_norms`.

- **Cause, reproduced locally:** `llama-quantize` built at that commit writes 2-D weights as GGUF dims `[n_ff, n_embd, 1, 1]`, so `GGUFReader` returns data shaped `(1, 1, n_embd, row_bytes)`. `weight_col_norms` assumed a 2-D array, returning a `(1, 64, 128)` norm for layer 0 and flattened `(8192,)` norms for the rest. The converter's F32 output was still plain 2-D.
- **Fix:** `weight_col_norms` reshapes each matrix from the tensor's own GGUF dims and rejects non-matrix tensors; `neuron_attrib.GGUFWeights.get` flattens leading unit dims before slicing rows, which previously indexed the wrong axis.
- **Test:** `tests/test_gguf_unit_dims.py` writes the same F32, Q8_0 and Q4_0 matrices as plain 2-D and with trailing unit dims and requires identical norms and row slices; it fails without the fix. The fixed code also gives `(128,)` norms on the real `b13681` Q8_0/Q4_0 files.
- **Not yet verified:** the full compatibility workflow on this change.


## Licensing BSL-scope docs re-landed on `main` — 2026-12-23

The licensing documentation from PR #55 (its PR #54 closeout and the later BSL-scope commits) had merged only into that PR's integration branch, never `main`. It is re-applied here as one change on `main` at `e4bb501`; the dated 2026-12-17 sections below are unchanged from PR #55. `docs/licensing/FILE_SCOPE_REGISTER.csv` remains keyed to source commit `08b944e17dfb10176de097ff5f3f7a987b1f92e9` and was not regenerated, so it does not list files added since. Maintainer commit `5a27286` on that branch had removed the register's AI-attribution spot-check and ComfyUI contributor-history notes; at the maintainer's direction they are kept here alongside the new maintainer authorship declaration, and the review-scope item again names AI-assisted material. No root license, SPDX metadata or release notice is added, and the BSL remains a draft.


## Test-suite portability fixes from a local audit — 2026-12-15

A local run of the full pytest suite on `main` at `adf9327` (Arch Linux x86-64, Ryzen 7 7730U, Python 3.11
venv, CPU PyTorch 2.15.0, Godot 4.8 dev on PATH) reported 1137 passed, 28 skipped and 8 failed. None of the
failures was a product defect:

- **Godot import dirtied the checkout (7 failures).** `tests/test_clients.py::godot_project_imported` imports
  `plugins/godot-client/client` in place; Godot 4.4+ then writes `.uid` files for the three
  `client/tests/*.gd` scripts, which had none committed (the other eight scripts did). Later pinned-verifier
  tests refuse a dirty checkout. Reproduced in a clean worktree with one
  `godot --headless --editor --path plugins/godot-client/client --quit`. Fixed by committing the three
  Godot-generated `.uid` files; the new Godot-free `test_godot_client_scripts_have_committed_uids` keeps CI
  (which has no Godot in the pytest job) from regressing.
- **`test_project_venv_is_used` failed whenever pytest runs from a virtualenv (1 failure).** The test linked
  the fake project's `.venv/bin/python` to `sys.executable`; without a `pyvenv.cfg` beside the link that runs
  the base interpreter (`sys.prefix=/usr`), which may lack numpy. Reproduced with a uv-managed Python 3.11
  venv. The fake interpreter now forwards to the exact test interpreter, and the test also checks that the
  reported numpy version is the test run's own. `scripts/oc_requirements.py` was correct and is unchanged.

Verified only: `tests/test_requirements.py` and `tests/test_clients.py` (19 passed, 8 Godot parse tests skipped
without Godot) in a Linux container, plus the reproducing venv. The seven verifier tests were not rerun on the
audit machine with Godot after the fix, and the audit's Vulkan inference, Studio, browser-UI and native-client
checks were not run (blocked by the local Claude Code sandbox).

**Re-landed on `main` 2026-12-23.** This fix first merged only into the integration branch of PR #55, never `main`. It is
re-applied from `main` at `e4bb501`, which has since added `client/tests/littlebit_model_smoke.gd` without a `.uid`. The new
test caught it; its `.uid` was generated by a Godot 4.8 dev headless import of a copy of the client tree, not written by hand.

The PR's first CI run also exposed a race in `tests/test_tuning_worker_hardening.py::test_same_size_output_requires_matching_provenance` (Python 3.13: `assert 3 == 1`). Its `subprocess.run` patch is process-wide, so a background presence probe left by another test (`loginctl list-sessions`, `ps -eo comm=`) was counted as a tuning call. The fake now counts only the worker's own `--gguf` command and passes other commands to the real `subprocess.run`. Reproduced locally with a thread calling `ps` during the test: `assert 2 == 1` before the change, pass after.

---

## Next coding-quality experiment — 2026-12-21 PST

The two prior engineering PRs are merged. The next planned coding-quality comparison is a separate, hardware-gated Qwen2.5-Coder-7B-Instruct runbook on branch `bench/qwen25-coder7b-swebench-handoff-20261221`; it has not been executed.

- Candidate: official `Qwen/Qwen2.5-Coder-7B-Instruct-GGUF`, immutable revision `13fb94bfda8c8cf22497dc57b78f391a9acb426a`, Apache-2.0.
- Comparison order: original unquantized FP16 → same-source Q8_0 → same-source Q4_K_M. The FP16 file is 15.2 GB (not BF16); the exact hashes, dataset pin and runbook are in [SWEBENCH_CODING_MODEL_HANDOFF.md](SWEBENCH_CODING_MODEL_HANDOFF.md).
- First stage is a five-task, one-mode, prediction-only screen on the same ordered BM25 rows across all three variants. No SWE-bench resolution score is claimed.
- The Orange Pi 5 Plus / MI50 target requires the existing `docs/MX_LLAMA.md` preflight, physical gfx906 HIP smoke, exact pinned mx build and CPU/GPU parity pass before model inference. Use the required direct-I/O (`-lm dio`) loading mode; the mx guide records mmap as hanging on this stack.
- No model download, model load, inference, GPU parity or physical hardware run has been performed for this candidate in this documentation-only update. Do not infer support or performance from the model's nominal 32 GB GPU fit.

The post-merge `main` tests run [#50951548519](https://github.com/HelaFaye/OmniCortex/actions/runs/50951548519) completed successfully on `ff50b65f4863fab1c84b8a1562725abf6de6c4b2` (11/11 jobs). The original PR #60 head `49b84c1734e8ae4a55e230ace253afae46742f8f` also passed its exact-head tests [#50953811854](https://github.com/HelaFaye/OmniCortex/actions/runs/50953811854) (10 success; optional mx CPU snapshot skipped). A follow-up runbook edit is now fixing terminal-context reproducibility; its new head still needs exact-head CI. Neither run performs physical MI50 qualification.

2026-12-23: merged `main` at `2eac309` (after PRs #56 and #58) into this branch; the only conflict was this file, resolved by keeping both sides. The new head needs exact-head CI.

---

## LittleBit hosted CPU benchmark — first successful measurement (2026-12-19)

The path-gated CPU-only A/B lane in `.github/workflows/tests.yml` completed its first
full exact-head execution on PR #56, commit
`d4730023bf195c8923e44d704a34ce87a65a50c8`. The dedicated benchmark job passed in
[workflow run 50584511540](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540):
the pinned LittleBit runtime and llama.cpp submodule were verified, both model
SHA-256 checks passed, all five paired repetitions completed, and the report plus
raw stdout/stderr logs were uploaded as
[artifact 17349232239](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540/artifacts/17349232239)
(`littlebit-cpu-throughput-50584511540-1`, 30-day retention).

The runner was Ubuntu 24.04 / x86-64 on an AMD EPYC 9V45 host, with four logical
CPUs exposed to the job. Settings were four threads, 128 prompt tokens, 32
generation tokens, batch 2048, microbatch 512, CPU-only, five fresh-process
pairs in alternating AB/BA order, and llama-bench's default warm-up.

| Metric (median) | LittleBit GGUF (runtime Q1_0) | Qwen3 reference Q8_0 | LittleBit / reference |
|---|---:|---:|---:|
| Prompt processing, 128 tokens | 266.38 tok/s | 304.81 tok/s | 0.874x |
| Generation, 32 tokens | 108.45 tok/s | 58.15 tok/s | 1.865x |
| Peak process RSS | 309,676 KiB | 717,368 KiB | 0.432x |
| GGUF file size | 131,172,416 bytes | 639,446,688 bytes | 0.205x |

The report is complete: **10 successful process trials, zero failed trials**.
This is a mixed performance result: the LittleBit checkpoint was faster on the
short generation workload and used less memory/storage, but its prompt-processing
throughput was lower. The release asset filename ends in `q4_k`, but `llama-bench`
reports the LittleBit model type as `qwen3 0.6B Q1_0`; upstream format docs specify Q1_0
compressed projection tensors. This is not a quality-equivalent comparison to dense Q8_0. The checkpoint
publisher describes the LittleBit research artifact as experimental and low
quality.

This is evidence only for these two pinned GGUFs, the separately maintained
`GeniusDevam/littlebit-gguf` runtime, the recorded workload and this hosted
x86-64 runner. It does not qualify OmniCortex's maintained HelaFaye/LittleBit HF trainer,
the GGUF importer, model quality, token fidelity, TTFT, concurrency, ARM,
MI50/gfx906, ROCm/HIP, power/thermal behavior or physical hardware. The
benchmark job's success is only one check in the workflow; consult the exact-head
workflow and PR checks for the remaining suite.

## Audit fixes — 2026-12-15 to 2026-12-21 (branch `fix/audit-findings`, in review)

Three independent audits of `main` at `adf9327` agreed on one critical finding (the Studio ran code for
any website: no token by default and no Host/Origin check), one break (the sparse classifier fails on
scikit-learn 1.10), and that the `code_sandboxed` preset was not a sandbox. The branch fixes every
finding that held up when checked against the code, one commit per area.

**Behaviour changes, each with an opt-out:**

- Every local server refuses requests whose `Host` is not the bound address or `localhost`, and
  cross-site browser requests (Origin / `Sec-Fetch-Site`). Extra names: `--allowed-host` or
  `OC_ALLOWED_HOSTS`. The Studio token stays opt-in (`launch.py --secure`).
- `code_sandboxed` runs commands in a container; TestQA defaults to one when Docker or Podman is
  present. The old local behaviour is the explicit `code_local` preset.
- Tool-approval rules: `..` is resolved before matching, values over the match limit ask, and new
  "exact" rules match only the exact call. Exact rules saved before this change stay loose until re-made.
- Add-on digests include bytecode and packages may not ship it; add-on folders that already hold
  `.pyc` files show as changed once.
- Remote agent: downloads from the host's own loopback or link-local addresses are off
  (`fetch_local` owner switch); the pairing attempt cap is 200 instead of 5.
- CI tests Python 3.11 and 3.13, so check names gain the Python version.

**Not changed, with reasons:** licence choice (owner decision); repository size and module splitting
(large refactors with no defect to fix); broad `except`/`pass` cleanup and packaging (no specific
failure found); `AGENTS.md` rules for other targets (owner's own instructions); signing add-on indexes
(needs a key-management design: the docs now say an index is a publisher you trust); pinning Actions to
commit SHAs and the sandbox image to a digest (follow-up; `OC_SANDBOX_IMAGE` added). The tuning
worker's job timeout was already capped at 24 hours.

**Verified here (2026-12-21, Python 3.13, CPU torch from PyPI, branch rebased on `44a4f96`):** full
`pytest tests` on `main` gave 1,135 passed, 1 failed (`test_clip_neurons::test_full_pipeline`, the
scikit-learn 1.10 break), 37 skipped. On this branch: 1,259 passed, 0 failed, 37 skipped.
`ruff --select F821,F822,F823,E9,F63,F7 .` passes. The `model_transfer.py` aiohttp middleware has no
test of its own, and the WebRTC page change is covered by a static test and a parse check.

**Re-verified after merging `main` at `ff50b65` (2026-12-23, Python 3.11, scikit-learn 1.9.1):** the only conflict was this file. Full `pytest tests`: 1,265 passed, 0 failed, 55 skipped. The `ruff` selection above passes. The scikit-learn 1.10 fix was not re-run here, because this environment has 1.9.1; CI covers Python 3.11 and 3.13.

**Next steps:** review the PR; re-make any exact tool rules; decide on Actions SHA pinning and index signing.

## Latest merged implementation status — 2026-12-21 PST (workflow timestamps 2026-12-22 UTC)

Both reviewed workstreams are merged into `main`; the repository's current main head before this documentation follow-up is `13a468cec43661fe7ecd39949c479c633194ceb8`.

### PR #57 — paired SWE-bench pilot, LittleBit/client and CI hardening

- [PR #57](https://github.com/HelaFaye/OmniCortex/pull/57) merged at `a211ab6038ee595ad497c1ef482eaae7ae1768c5`, preserving its commit history.
- Exact code-bearing head `5c110e12698af7ada654fe81f28de561d81a11a2`: tests [#50932728995](https://github.com/HelaFaye/OmniCortex/actions/runs/50932728995) passed (pytest 1,178 passed / 36 skipped / 6 warnings, llama.cpp integration, Qwen3 Q6_K import, published LittleBit checkpoint CPU smoke, Playwright, Godot, Kivy and native installers). Optional pinned mx CPU slot snapshot skipped.
- Android [#50932728988](https://github.com/HelaFaye/OmniCortex/actions/runs/50932728988) passed APK build and x86_64 emulator self-test: 14 passed, 0 failed. QR decoding was not proven; the test used the paste-link fallback.
- LittleBit client E2E [#50932729013](https://github.com/HelaFaye/OmniCortex/actions/runs/50932729013) passed CLI, browser Studio, Godot and Kivy journeys. The responses were repetitive/semantically poor; this is transport and rendering evidence, not a model-quality pass.
- Re-describe [#50932728960](https://github.com/HelaFaye/OmniCortex/actions/runs/50932728960) completed as a low-accuracy exploratory experiment.
- SWE-bench pilot [#50932729002](https://github.com/HelaFaye/OmniCortex/actions/runs/50932729002) completed both reasoning modes and uploaded artifacts, then failed the intentional post-generation quality gate. The BF16 and Q8_0 predictions were not correct fixes; LittleBit Q1_0 produced no usable patches. No official Docker SWE-bench harness ran; `resolved_count` remains unknown. See [SWEBENCH_HANDOFF.md](SWEBENCH_HANDOFF.md).
- The earlier binary artifact exposed the Intel macOS architecture defect; it was corrected and verified by PR #59 below.

### PR #59 — macOS native executable architecture correction

- [PR #59](https://github.com/HelaFaye/OmniCortex/pull/59) merged at `13a468cec43661fe7ecd39949c479c633194ceb8`, now based directly on `main`.
- Tests [#50939319131](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319131): all required jobs passed; optional pinned mx CPU snapshot skipped.
- Binary workflow [#50939319074](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074): every platform/extension job passed, including Linux ARMv7/QEMU and both macOS architectures. WIP source-only prerelease/release publication was intentionally skipped.
- macOS x64 retry job [157285614255](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074/job/157285614255) logged `EXE target arch: x86_64` and `lipo -archs` verification for all five executables. Artifact [17502496453](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074/artifacts/17502496453), SHA-256 `f706343f4fb5a2653ea0628f65f51d3ae0ac54b5359c126c7057623911f37134`, passed ZIP and nested TAR.GZ integrity checks. Independent inspection confirmed that `omnicortex-remote` and all four `llama-*` tools are Mach-O x86_64, and the locally computed digest matched GitHub's published artifact digest.
- macOS ARM64 artifact [17497402673](https://github.com/HelaFaye/OmniCortex/actions/runs/50939319074/artifacts/17497402673), SHA-256 `35bae3376d10985cf8842da8e9e4e9f1991c95711536c7a1c2ad1730438f8c59`, was also independently checked: all five executables are thin Mach-O arm64 and its local archive digest matched GitHub's digest.

### Remaining qualification boundaries

The LittleBit Q1_0 checkpoint remains a separate QAT/distilled research model, not a coding-quality candidate. Preserve future precision comparisons in the order original dense BF16, same-source Q8_0, then lower-bit variants; keep separately trained checkpoints distinct. A scored coding evaluation needs a coding-capable model and sufficiently provisioned official SWE-bench Docker evaluation.

All evidence above is hosted software/CPU CI and package inspection. It does not qualify physical Orange Pi, MI50/gfx906, ROCm/HIP, GPU execution, Metal execution, or target performance. No model is promoted by this merge.

Post-merge main CI was triggered by the merge commits. The latest full tests run at the pre-documentation main head was queued as [#50951396986](https://github.com/HelaFaye/OmniCortex/actions/runs/50951396986); refresh its result before treating it as a post-merge green build.

---


## Historical PR #57 verification snapshot — 2026-12-21 (superseded by the current CI assessment above)

PR #57 is open, draft and unmerged on bench/swebench-lite-pilot-20261220; main remains unchanged. The latest
code-bearing commit is 0ee4fcd (https://github.com/HelaFaye/OmniCortex/commit/0ee4fcdd19dd1f9990611418fa896db43cf3682b).
A documentation-only handoff update follows it; no runtime or test code changed in that follow-up. The PR base remains
44a4f96e0074c5513ae1f081149e203a6973a160. Check live PR #57 checks for the current branch-tip workflow state.

**Published LittleBit HF checkpoint smoke passed** on the immediately preceding code head
32138ce (https://github.com/HelaFaye/OmniCortex/commit/32138ce00623f1d38d25b61852f80b5623065851),
in tests workflow #50761534420 (https://github.com/HelaFaye/OmniCortex/actions/runs/50761534420).
The job verified the pinned SamsungLabs/LittleBit revision
8d119d30b64c25f8750f82cceeb7bd0044221b78, hash-checked and loaded the published Qwen3-0.6B checkpoint on CPU,
and completed finite-logit forward execution and greedy generation (12 generated tokens). The integrity report
validated all **196 LittleBit layers**: each of the seven projections appears 28 times; all modules are binarized
and folded; residual mode is consistent; folded factors are finite and correctly shaped; packed-factor tensor
and shape metadata are valid. Retained report and logs: artifact 17419799145
(https://github.com/HelaFaye/OmniCortex/actions/runs/50761534420/artifacts/17419799145).

On that same 32138ce tests run, llama.cpp integration, LittleBit Q6_K GGUF import/forward, Browser UI, Godot,
Kivy, and native Linux, Windows and macOS installer jobs passed. The pytest job was still running when the next
commit superseded that head; the optional pinned mx job was skipped. This is a successful dedicated checkpoint
smoke, not a claim that the entire workflow completed green.

**Activation patcher compatibility:** upstream llama.cpp commit
d106dbe71754139eb02cee17317ee915e8ffc0cd added ggml_backend_sched_can_reuse(sched.get()) to the graph-reuse
condition. Commit 0ee4fcd moves the patcher anchor to the stable graph-parameter setup line immediately before
the reuse branch and adds tests for both condition forms, idempotence, and fail-closed behavior. A source-level
check confirms that this anchor exists in the pinned source and places the callback before the branch. The
exact-head re-describe workflow is still running; do not claim the patched server builds until that job passes.

**Code-change checks triggered on 0ee4fcd (before the documentation-only follow-up):**
- tests #50762138253 (https://github.com/HelaFaye/OmniCortex/actions/runs/50762138253) — queued.
- re-describe #50762138262 (https://github.com/HelaFaye/OmniCortex/actions/runs/50762138262) — running REA analysis, before llama.cpp build.
- SWE-bench paired pilot #50762138261 (https://github.com/HelaFaye/OmniCortex/actions/runs/50762138261) — reasoning-off/on CPU jobs building their pinned runtime; no new predictions yet.
- Android #50762138327 (https://github.com/HelaFaye/OmniCortex/actions/runs/50762138327) — APK build in progress.
- binaries #50762138237 (https://github.com/HelaFaye/OmniCortex/actions/runs/50762138237) — target builds in progress; immutable-source and main-CI prechecks passed.

These workflow statuses are snapshots from the code-bearing commit; the documentation-only handoff update
retriggered PR checks. Use the live PR check list for the current branch-tip state. All of the above is hosted
CPU/software CI. It does not establish LittleBit model quality, training success, GPU/ROCm support, or MI50/gfx906 qualification.

## LittleBit HF smoke correction history

Early jobs #50724588098 (https://github.com/HelaFaye/OmniCortex/actions/runs/50724588098) and
#50725039527 (https://github.com/HelaFaye/OmniCortex/actions/runs/50725039527) were marked green although their
Python smoke failed on int(None) in inspect_checkpoint; tee masked the exit code. Commit 58aef91 preserves valid
nullable eff_bit and split_dim settings and enables pipefail. The 1a9ed5b attempt exposed the lowercase
quantization-module versus class-name collision; 1dc5d10 added explicit upstream symbol aliases. A later run
exposed the tokenizer field-name mismatch and lazy Qwen3 import inside PyTorch's meta-device context; the smoke
applies these compatibility changes only to its temporary extracted copy, leaving the hash-pinned source archive
unchanged.

The 687b496 attempt exposed the saved-rank mismatch: the checkpoint stores rank 128 for attention q/k/v/o and
rank 256 for MLP gate/up/down, while the pinned upstream global-eff_bit inference produced ranks 168 and 192.
The Qwen3-specific adapter from 8ccf2c7 reads and validates the archived summary.json plan, then instantiates
each projection with its saved rank. Commit 32138ce fixed the report-writer exception and added post-load checks;
the dedicated real-checkpoint smoke then passed as documented above. Do not generalize this adapter to other
architectures or arbitrary LittleBit checkpoints.

## Model-run hardware provenance and LittleBit real-checkpoint CI — 2026-12-20/21

## SWE-bench Lite paired prediction pilot — PR #57 (2026-12-20)

PR #57 remains open, draft and unmerged on
`bench/swebench-lite-pilot-20261220`; keep `main` unchanged. Base:
`44a4f96e0074c5513ae1f081149e203a6973a160`.

**Exact-head software CI before the model-retention addition:**
[run #50703623235](https://github.com/HelaFaye/OmniCortex/actions/runs/50703623235)
passed on `33de5a0d871180fcf679ba901254ac729699332a`. Pytest:
**1,141 passed, 36 skipped, 6 warnings** in 304.71 seconds.
llama.cpp integration: **25 passed, 2 skipped, 1 warning**. The LittleBit
Q6_K importer smoke, Kivy, Browser UI, Godot and native Linux, Windows and
macOS installer jobs passed. Optional mx snapshot and environment-dependent
tests were skipped. CPU/software evidence only; not MI50/gfx906 qualification.

**Completed reasoning-off prediction baseline:**
[run #50703623247](https://github.com/HelaFaye/OmniCortex/actions/runs/50703623247)
on `33de5a0d871180fcf679ba901254ac729699332a`. Both model-generation
steps passed; validation failed closed on static findings and the artifact
upload succeeded. Artifact [17400462276](https://github.com/HelaFaye/OmniCortex/actions/runs/50703623247)
contains both prediction files, manifest and server logs.

- LittleBit Q1_0 returned 3/3 records, zero request errors, but **0/3
  non-empty patches**; all three were flagged `empty_patch`.
- Dense Q8_0 returned 3/3 non-empty, structurally valid diffs. The gate
  flagged `astropy__astropy-14182` for
  `nonprogressing_while:table/connect.py:26` and
  `astropy__astropy-14365` for `no_op_diff`.
- Manual review of `astropy__astropy-12907` found a semantic miss the
  static heuristics do not catch: the diff does not implement the reference
  `_cstack` matrix-preservation change.

**Latest completed paired prediction evidence:** workflow
[#50725039493](https://github.com/HelaFaye/OmniCortex/actions/runs/50725039493)
completed both reasoning-mode CPU jobs, uploaded their manifests/artifacts,
then failed the static patch-quality gate. LittleBit Q1_0 returned **3/3
empty patches** in both reasoning-off and reasoning-on. Dense Q8_0 had a
`no_op_diff` on `astropy__astropy-14365` in reasoning-off and on
`astropy__astropy-14182` plus `astropy__astropy-14365` in reasoning-on.
This is a 3-task prediction-only pilot, not official resolution scoring.

**Current paired rerun:** [#50762138261](https://github.com/HelaFaye/OmniCortex/actions/runs/50762138261)
is running on current PR head `0ee4fcd`. At the latest check, both reasoning-off
and reasoning-on jobs were building their pinned CPU runtime; prediction
requests and artifacts were not yet available. Its predecessor run
[#50761534492](https://github.com/HelaFaye/OmniCortex/actions/runs/50761534492)
on `32138ce` was cancelled when the follow-up commit superseded that head.
Inspect both current arms' artifacts and per-job hardware inventories before
drawing conclusions.
**Reasoning-mode comparison:****Reasoning-mode comparison:** prediction matrix
[run #50715013500](https://github.com/HelaFaye/OmniCortex/actions/runs/50715013500)
was started on `feece13630d4d536dacc1e7c12a8167960c7da67`, before the
model-export workflow was added. At the latest check, reasoning-off had
passed runtime build and model/dataset hash verification and was generating
LittleBit predictions; reasoning-on had passed immutable source verification
and was building the runtime. The matrix uses separate `reasoning=off/on`
jobs and both model arms in each job. This companion model-export workflow
does not modify the active prediction workflow or cancel those jobs.

**Model asset retention:** companion workflow
[`.github/workflows/swebench-model-assets.yml`](../.github/workflows/swebench-model-assets.yml)
exports the LittleBit checkpoint archive, its Q1_0 GGUF, and the dense Q8_0
reference to a hash-verified package. It preserves LittleBit `LICENSE` and
`NOTICE`, the Qwen reference `LICENSE`, and `provenance.json`. The workflow
uses a SHA/revision-keyed Actions cache and uploads a downloadable 14-day
artifact. All three weight files are verified before upload. The model cards
declare the LittleBit and dense weights Apache-2.0;
the dense Qwen reference is also Apache-2.0. Model weights remain third-party
assets, not OmniCortex-owned files. The first export attempt [run #50715793817](https://github.com/HelaFaye/OmniCortex/actions/runs/50715793817)
failed in the checksum shell command because its filename escape was
double-escaped; no artifact was uploaded. The corrected workflow explicitly
installs the Hub client, exports the checkpoint as well as both GGUFs, and
verifies each SHA-256 before upload.

**Latest result (2026-12-21):** workflow
[#50766305291](https://github.com/HelaFaye/OmniCortex/actions/runs/50766305291)
completed both reasoning modes and uploaded both artifacts. LittleBit Q1_0
returned 3/3 visible responses but 0/3 patches in both modes; all six
completions ended at `finish_reason=length`. Dense Q8_0 returned 3/3
structurally valid diffs in reasoning-off, with non-progressing-loop and
no-op findings; reasoning-on returned 2/3 successful responses and one SSE
JSON decoding error. No Docker resolution score exists. Runner inventories
show different CPUs between reasoning modes, so cross-mode performance
comparisons are not controlled. See [SWEBENCH_HANDOFF.md](SWEBENCH_HANDOFF.md)
for artifacts, runner provenance, and limitations.

**Next gates:** exact-head software CI, Android emulator verification of the
Kivy private-cache correction, a fresh paired prediction run, substantive
review of reference patches, and a separately provisioned Docker evaluation.
LittleBit's generation quality remains an open model-quality gate. Keep PR #57
draft and unmerged.

See [SWEBENCH_HANDOFF.md](SWEBENCH_HANDOFF.md).

---

## Merge batch complete — 2026-12-13

The requested integration batch is merged. Current `main` before this documentation update is
`5b88eb652b23a78f3b5edd0f52dad953df2106b3`. There are no open pull requests.

| PR | Result | Exact-head verification |
|---|---|---|
| [#49](https://github.com/HelaFaye/OmniCortex/pull/49) — deferred MCP discovery | Merged at [`6b12b82`](https://github.com/HelaFaye/OmniCortex/commit/6b12b823089ee93803f5a78227c2f16e9a293686) | [49001985959](https://github.com/HelaFaye/OmniCortex/actions/runs/49001985959), all eight required jobs passed |
| [#50](https://github.com/HelaFaye/OmniCortex/pull/50) — production MCP A/B harness | Merged at [`59779ec`](https://github.com/HelaFaye/OmniCortex/commit/59779ec584ef2ac481dc3e7530e8e28227dfd63b) | [49089170599](https://github.com/HelaFaye/OmniCortex/actions/runs/49089170599), all eight required jobs passed |
| [#43](https://github.com/HelaFaye/OmniCortex/pull/43) — ROCm prefix discovery | Merged at [`7418c1d`](https://github.com/HelaFaye/OmniCortex/commit/7418c1d1bd880e0e069f3d8f713db6945d09025d) | [49090261202](https://github.com/HelaFaye/OmniCortex/actions/runs/49090261202), all eight required jobs passed |
| [#42](https://github.com/HelaFaye/OmniCortex/pull/42) — LittleBit Qwen3 Q6_K GGUF import | Merged at [`8c56762`](https://github.com/HelaFaye/OmniCortex/commit/8c56762850a2718e3d312c921f5616924882f9ce) | [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419), all eight required jobs passed |
| [#41](https://github.com/HelaFaye/OmniCortex/pull/41) — emotion registry and mapping schema | Merged at [`5b88eb6`](https://github.com/HelaFaye/OmniCortex/commit/5b88eb652b23a78f3b5edd0f52dad953df2106b3) | [49091833704](https://github.com/HelaFaye/OmniCortex/actions/runs/49091833704), all eight required jobs passed on the final combined #41/#42 head |

All five exact-head runs skipped the optional pinned mx CPU snapshot lane. They are software/CI evidence only.
They do not establish MI50/gfx906, ROCm/HIP, KFD, Orange Pi or other physical accelerator qualification.
The #49 merge proceeded under the explicit owner instruction despite no independent reviewer approval; the
focused review request is retained in [the PR discussion](https://github.com/HelaFaye/OmniCortex/pull/49#issuecomment-7669217744).

PR [#40](https://github.com/HelaFaye/OmniCortex/pull/40) was closed unmerged as superseded by #50.
Older #46 and #47 are also closed unmerged as superseded. No open PRs remained at the final GitHub check.

**Remaining evidence gaps:** no real-model eager/deferred A/B trials have been run; the GGUF importer has not
been used for LittleBit training; the emotion registry remains provisional and is not a validated
psychological ontology; and ROCm prefix resolver tests do not qualify physical GPU execution.

The post-merge `main` test and Android workflows were triggered on `5b88eb652b23a78f3b5edd0f52dad953df2106b3`;
their state is tracked separately from the passing PR-head checks while they finish.

## Emotion registry and versioned mapping foundation — 2026-12-07

The emotion-registry foundation was merged in PR #41 at [`5b88eb6`](https://github.com/HelaFaye/OmniCortex/commit/5b88eb652b23a78f3b5edd0f52dad953df2106b3). Exact-head software workflow [49091833704](https://github.com/HelaFaye/OmniCortex/actions/runs/49091833704) passed, including the real `scripts/emotions.py build` CPU integration using `Qwen/Qwen3-0.6B` at immutable revision `167b8104f88905a951069f5f95f9776908da5f68`. It verifies `model.safetensors` SHA-256 `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`, extracts hidden states across all 28 layers, and checks the `[28, 4, 1024]` output tensor plus held-out metric plumbing using a 16-story synthetic dataset (3 training + 1 held-out example for each of four emotions). It does not gate on or claim scientific meaning for tiny-corpus accuracy. The separate Android APK workflow [49091833702](https://github.com/HelaFaye/OmniCortex/actions/runs/49091833702) was still running at this documentation update.

The pinned Qwen3-4B Q6_K smoke passed on exact branch head `d47288af6cbf6ba2ff2ac9201a8f04484549f6f3` in [CI run #47918118517](https://github.com/HelaFaye/OmniCortex/actions/runs/47918118517). The official GGUF at `Qwen/Qwen3-4B-GGUF@a9a60d009fa7ff9606305047c2bf77ac25dbec49` matched SHA-256 `8a08533841623c2a689763b9318d8e27b3e052ad5b38015d4be4c04fa96f68a3`; GGUF metadata contained 253 Q6_K tensors; the pinned CPU `llama-server` returned the required chat-completion marker. The dedicated Qwen pytest reported **1 passed in 29.22s**. The existing llama.cpp integration suite reported **25 passed, 2 skipped**. Its JSON report is uploaded as artifact `qwen3-q6-smoke-47918118517` (retained through 2027-01-06). This validates GGUF loading and CPU chat inference only; it is not emotion-vector extraction or mapping-quality validation. At the time this note was written, the other full-suite jobs (pytest, Browser UI and macOS installer) were still running; Kivy, Godot, Linux/Windows installers had passed and the optional mx snapshot job was skipped.
The initial exact-head run exposed two test-fixture defects (an escaped rather than actual NBSP input and a hash-mismatch assertion using a nonexistent file). Both were corrected. Exact-head CI run [#47916190196](https://github.com/HelaFaye/OmniCortex/actions/runs/47916190196) at `45b0e3a46b5d10e5694e6e791332e945c7f98e5a` then passed: pytest, llama.cpp integration, Browser UI, Kivy UI, Godot UI, and all three native installer targets. The optional pinned mx snapshot job was skipped by its existing branch condition.



Started on `feat/emotion-registry-mapping-schema`, based on `main` at
`dfdd97cfd1757ac85f1c73b04240a4d08fe9c829`. This is the first interoperability layer after PR #32's
lane-palette parity and PR #31's Concept Translation bridge-sharing infrastructure.

Added a provisional emotion vocabulary with stable `oc:emotion:<slug>` IDs, explicit aliases,
synonym terms, typed semantic relationships and identity colors. Exact term lookup is vocabulary search only;
it does not identify a vector from its label. Only an explicit, community-accepted mapping can assign a
canonical ID and identity color. Added the versioned
`omnicortex-emotion-mapping/1` JSON Schema and a standard-library validator/CLI. A mapping binds the
source model revision and checkpoint tree, exact vector artifact, dataset, sample counts, selected layer,
every source label, proposed canonical relation/confidence, supporting and counterexample sample hashes,
tool provenance, scientific verification state and community-review state. Unknown labels remain
unmapped with no canonical identity color.

The existing 12-color lane-index palette and Studio/Godot/Browser Bloom behavior are unchanged. The
unified-review schema and existing self-reported emotion extras are also unchanged: no new aggregation is
performed. Community submission/review plumbing, registry promotion, client consumption and comparable
cross-model summaries remain future steps. The seed vocabulary is editorial scaffolding, not a validated
psychological ontology or evidence of model-to-model semantic equivalence.

The exact registry digest is pinned in each mapping artifact. Draft, pending, rejected and superseded
mapping entries remain unmapped in client-facing identity resolution. Optional validator arguments can verify the
actual `emotions.pt`, model snapshot tree and measurement dataset bytes; structural validation alone does
not independently establish those external bytes. Targeted tests are added to the existing pytest suite.
Exact-head CI status and the final PR head will be recorded after publishing this branch.



## Production MCP benchmark — verification update (2026-12-13)

PR [#50](https://github.com/HelaFaye/OmniCortex/pull/50) merged into `main` at [`59779ec`](https://github.com/HelaFaye/OmniCortex/commit/59779ec584ef2ac481dc3e7530e8e28227dfd63b). Exact-head workflow [49082145755](https://github.com/HelaFaye/OmniCortex/actions/runs/49082145755) completed successfully: all eight required jobs passed, including pytest, Browser UI, llama.cpp, Kivy, Godot and Linux/macOS/Windows native installers. The optional pinned mx CPU snapshot was skipped. No local-model A/B trials have been run, so model accuracy, token savings and latency benefit remain unmeasured. This is software/CI evidence only, not MI50/gfx906 or other accelerator hardware qualification.

The selected model ID is required and forwarded to Studio's dispatcher so model-scoped `permissions.py` checks use the same model as inference. The summary records non-error attempts as completed trials separately from task passes; the corrected regression fixture expects two eager passes. No local-model A/B trials have run, so model accuracy, token savings and latency benefit remain unmeasured.

PR [#49](https://github.com/HelaFaye/OmniCortex/pull/49) was merged into `main` at [`6b12b82`](https://github.com/HelaFaye/OmniCortex/commit/6b12b823089ee93803f5a78227c2f16e9a293686). The focused independent-review request remains useful as design context; it is no longer an open merge dependency.

## Tool-call benchmark — 2026-12-07 (in progress)

`scripts/toolcall_bench.py` runs tool-call cases against an OpenAI-compatible server. The model's tools are simulated:
an in-memory workspace and canned results. Each case's calls, arguments, answer and resulting files are graded
against expected actions in `exact`, `ordered_subset` or `subset` mode. It has 11 core cases
(`qa/toolcall/core.json`), a Studio job (`toolcall`, permission preset `no_actions`), and stats recorded as
`toolcall`. The run keeps a resumable ledger with an identity check and records the OmniCortex commit.
Docs: [TOOLCALL_BENCH.md](TOOLCALL_BENCH.md).

**Verified:**
- `tests/test_toolcall_bench.py` passes: 7 tests against a scripted fake server.
- Every core case passes with an ideal transcript.
- Every case that expects a tool call or a file change fails without one.
- Every forbidden call fails its case.

**Not verified:** no real model has been run on the cases yet, so there's no measured score and the cases'
difficulty is unknown.

**Next:**
1. Run the cases on a local model with `llama-server --jinja` and record the result here.
2. Put the results on score cards.
3. Compare a base model with its H-neuron-edited version.
4. Add cases over the real MCP tools behind `permissions.py`.



## Production MCP benchmark — 2026-12-12 (experimental)

The original `scripts/toolcall_bench.py` remains the deterministic synthetic tool benchmark used by the Studio job. PR [#50](https://github.com/HelaFaye/OmniCortex/pull/50), stacked on deferred-discovery PR #49, adds a separate A/B path invoking Studio's production `chat_with_tools` dispatcher and BM25 bridge with an MCPHub-compatible in-memory fixture. The eager arm exposes the full fixture catalog; the deferred arm exposes the three production discovery bridge tools. Model inference alone reaches the configured endpoint.

The fixture tests cover eager dispatch, deferred search → describe → call, original MCP tool identity/argument resolution, and action-permission approval for an in-memory write. Inert catalog distractors have no external execution implementation.

The benchmark review corrected three measurement/provenance defects: eager mode now reports expected-schema availability rather than a meaningless zero BM25 search-recall score; endpoint identity retains the API base path while rejecting URL credentials/query/fragment; and completion requires exact expected `(case, run, mode)` coverage. Timeout and retry settings are part of run identity. Reports distinguish deferred search recall from eager schema availability and include latency spread. The resume identity also records the operator-supplied tokenizer identifier/revision/hash alongside checkpoint, quantization and backend metadata.

**Verified baseline:** exact-head workflow [49012098287](https://github.com/HelaFaye/OmniCortex/actions/runs/49012098287) passed all eight required jobs on `3baa62a9bda5f7b943c079230eecd1b179f0424f`; optional pinned mx CPU snapshot skipped. A follow-up forwards the selected model ID into Studio's dispatcher so model-scoped permissions are evaluated correctly, and corrects the completed-trial label. Its first exact-head run [49013021959](https://github.com/HelaFaye/OmniCortex/actions/runs/49013021959) reached 1,099 passed and 34 skipped, with one failure caused by an incorrect expected count in the summary test (the fixture contains two passing eager rows, not one). The assertion was corrected in `cc048a5de8920180a4b5495470fa3e46fef45025`; that exact head passed workflow [49082145755](https://github.com/HelaFaye/OmniCortex/actions/runs/49082145755), all eight required jobs, with the optional pinned mx CPU snapshot skipped. No local model A/B trials have been run; accuracy, token reduction and latency benefit remain unmeasured. The runner measures Studio's dispatcher/catalog path, not MCP wire transport or live connectors.

Docs: [TOOLCALL_BENCH.md](TOOLCALL_BENCH.md).


## Hermes Agent MCP workstreams — current integration state (2026-12-13)

The selective Hermes-inspired MCP work is being integrated as separate, reviewable changes. No Hermes source was copied.

**Merged**
- PR [#44](https://github.com/HelaFaye/OmniCortex/pull/44), MCP session recovery, merged at `5635f2fd69bb5d8620bbf44a751c3b94fed1ee3f`. Exact-head workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481) passed; optional pinned mx CPU snapshot skipped.
- PR [#45](https://github.com/HelaFaye/OmniCortex/pull/45), searchable conversation history, merged at `8f7a8bf4c56e5331293724db420490638d5df2da`. Exact-head workflow [48919270539](https://github.com/HelaFaye/OmniCortex/actions/runs/48919270539) passed; optional pinned mx CPU snapshot skipped.
- Replacement PR [#48](https://github.com/HelaFaye/OmniCortex/pull/48), operator-controlled MCP server trust, merged at [`5761367`](https://github.com/HelaFaye/OmniCortex/commit/57613672862e54e4633d3c8f71d419bb4c6018cf). Exact-head workflow [48943639693](https://github.com/HelaFaye/OmniCortex/actions/runs/48943639693) passed on `98a2c5f0593f061b114757899ca77c3cc944e427`: pytest, Browser UI, llama.cpp integration, Kivy, Godot and Linux/macOS/Windows native installers. Optional pinned mx CPU snapshot skipped. Original PR #46 is closed unmerged as superseded.

**Merged and superseded**

- PR [#49](https://github.com/HelaFaye/OmniCortex/pull/49), deferred MCP discovery, merged at `6b12b823089ee93803f5a78227c2f16e9a293686`; exact-head run [49001985959](https://github.com/HelaFaye/OmniCortex/actions/runs/49001985959) passed all eight required jobs. The merge followed the explicit owner instruction; independent maintainer approval was not obtained.
- PR [#50](https://github.com/HelaFaye/OmniCortex/pull/50), production-dispatch eager/deferred benchmark, merged at `59779ec584ef2ac481dc3e7530e8e28227dfd63b`; exact-head run [49089170599](https://github.com/HelaFaye/OmniCortex/actions/runs/49089170599) passed all eight required jobs.
- PR [#43](https://github.com/HelaFaye/OmniCortex/pull/43), ROCm prefix discovery and installer probe consistency, merged at `7418c1d1bd880e0e069f3d8f713db6945d09025d`; exact-head run [49090261202](https://github.com/HelaFaye/OmniCortex/actions/runs/49090261202) passed all eight required jobs.
- PR [#42](https://github.com/HelaFaye/OmniCortex/pull/42), dense Qwen3 Q6_K GGUF-to-BF16-safetensors import, merged at `8c56762850a2718e3d312c921f5616924882f9ce`; exact-head run [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419) passed all eight required jobs, including real CPU import, reload and forward pass.
- PR [#41](https://github.com/HelaFaye/OmniCortex/pull/41), provisional emotion registry and mapping schema, merged at `5b88eb652b23a78f3b5edd0f52dad953df2106b3`; final combined exact-head run [49091833704](https://github.com/HelaFaye/OmniCortex/actions/runs/49091833704) passed all eight required jobs, including the Qwen3 emotion-builder CPU smoke and full pytest.
- PR [#40](https://github.com/HelaFaye/OmniCortex/pull/40) is closed unmerged as superseded by #50. PRs #46 and #47 are also closed unmerged as superseded.

**Deferred-discovery implementation**
- The branch adds an in-memory BM25 catalog over server/tool names, descriptions and top-level argument names, with exact-name priority and rare-term/coverage admission gates.
- At 16 or more connected MCP tools, Studio presents `oc_tool_search`, `oc_tool_describe` and `oc_tool_call` rather than all full schemas. Search results contain names/descriptions; one exact schema is returned only after describe.
- The sequence is staged: search result must return before describe, and describe result must return before call. Hidden direct MCP tool calls are rejected while deferral is active.
- The real MCP name and argument object are re-resolved before existing operator tool rules, server-trust checks, action permissions and approval. The bridge function is not the authorization identity.

**Production benchmark boundary**
- The original `scripts/toolcall_bench.py` remains a synthetic harness with in-memory workspace and canned stub tools. It does not call live services.
- The new experimental runner uses Studio's real `chat_with_tools` and production BM25 bridge with a local MCPHub-compatible fixture. It changes only the model-facing catalog mode and model transport, and the fixture's tool implementations operate in memory.
- The fixture tests cover eager dispatch, staged deferred discovery, original MCP identity/arguments, permissions requiring approval for an in-memory write, and inert catalog distractors.
- The A/B runner records per-request latency/token usage, end-to-end time, schema counts, deferred search recall, eager expected-schema availability, false retrievals and task grading. Whole-request token counts include conversation history and schemas; they are not an isolated schema-token estimate.
- Resume identity includes the canonical API base path, model metadata, sampling settings, timeout and retries. URL credentials/query/fragment are rejected; credentials remain environment-only.
- Completion is based on exact expected case/run/mode coverage, with missing and unexpected trial keys reported explicitly.
- No measured model-selection accuracy, task-success improvement, token reduction or latency benefit is claimed. No local model trials have run yet.

**Evidence and limitations**
- The original PR #47 source heads passed historical workflows [48924370627](https://github.com/HelaFaye/OmniCortex/actions/runs/48924370627) and [48925099039](https://github.com/HelaFaye/OmniCortex/actions/runs/48925099039), but those runs do not replace exact-head evidence for #49. #49's exact-head run is listed above.
- The fixed 16-tool threshold, English-oriented tokenization/stemming and top-level-only argument indexing have not been calibrated against model context budgets or multilingual catalogs.
- Optional pinned mx CPU snapshot lanes are not MI50/gfx906 hardware qualification. No physical accelerator qualification is claimed.

The consolidated review and merge history is in [HERMES_AGENT_REVIEW_HANDOFF.md](HERMES_AGENT_REVIEW_HANDOFF.md).
## Turnstone and 30 arXiv papers reviewed — 2026-12-07

Reviewed turnstone at `20ee62d` and the abstracts of the 30 arXiv papers listed on 2026-12-03. The arXiv abstracts came
through `export.arxiv.org`, because `arxiv.org` itself isn't reachable from this environment. The full papers were
not read and no result was reproduced. Decisions are in ROADMAP under *Engines and models to add*.

Planned, not started:
- tool-call behaviour cases as a benchmark kind;
- an advisory judge for tool calls that ask;
- deferred MCP tools behind a BM25 search;
- a batch-invariance case in the session benchmark;
- mutation tests for OmniCortex's graders;
- a per-GPU lock around measured regions.

Documentation only; no code changed.

## Base parts can't be removed — 2026-12-07

Retraining, the H-Neuron pipeline, the neuron review (activation and hallucination statistics), SWE-bench/LiveBench
and sharing results are now base in `viz/addons.py` (`base: True`). The Add-ons page lists them as *part of the base*
with no Remove button, the API refuses removing them, and a configuration that removed one earlier is ignored. Tests:
`tests/test_addons.py`. ROADMAP phase 11 plans the shared results, the CS SCRAW job and the extension's hardware
ranking.

## External inference endpoint linking and Carbide deployment boundary — in progress

The user-facing client/workbench is intended to run outside Proxmox while the inference workload runs in a headless LXC. Carbide owns its inference gateway and engine; OmniCortex owns the dashboard/workbench. The integration branch `feat/openai-endpoint-links` adds owner-only linking for OpenAI-compatible inference endpoints: verify `GET /v1/models`, store the client credential in the protected links file, list remote models and proxy inference. It does not change Carbide's service bind, firewall, TLS/VPN exposure, or expose remote administration and GPU controls.

The Carbide gateway template currently binds to loopback (`127.0.0.1:7869`); remote workstation access still needs an explicitly configured TLS listener, VPN route or trusted reverse proxy. MI50/ROCm runtime, Proxmox LXC operation, and remote Carbide network exposure are not qualified by OmniCortex's fixture tests. See [CARBIDE.md](CARBIDE.md), [CLIENTS.md](CLIENTS.md), and [PROXMOX.md](PROXMOX.md). Exact-head tests and CI status will be recorded after branch verification.

## Product install profiles — merged in PR #37 (2026-12-07)

Branch [`packaging/client-install-profiles`](https://github.com/HelaFaye/OmniCortex/tree/packaging/client-install-profiles) adds a common `scripts/install_product.py` selector with `studio`, `client`, and `combined` profiles. The existing Windows, macOS and Linux desktop launchers now route through it while retaining Studio as the default.

The client-only profile copies the Godot project and launch/bootstrap helpers into per-user application data and creates an OS launcher without installing Studio, PyTorch, llama.cpp or model weights. Godot 4.7.2-stable is downloaded on first launch using the existing upstream SHA-512 manifest verification. The runtime mapping is Linux x86-64/ARM64/ARMv7, Windows x64/ARM64, and universal macOS. The Linux ARMv7 entry uses the official Godot 4.7.2 linux.arm32 release asset. Windows x86 is explicitly rejected because there is no matching Godot runtime asset. Physical board installs remain unqualified.

The combined profile preflights client platform support before changing the machine, then runs the existing Studio installer and installs the separate Godot client. `open.py` now enforces Godot 4.7+: an explicitly configured older binary is rejected, while stale cached/PATH binaries fall through to the pinned 4.7.2-stable download and SHA-512 verification. All three desktop GUI bootstraps now route through the profile selector; the Linux launcher had still been invoking the legacy Studio-only entry point and is corrected here. Windows Start Menu and macOS app-bundle generation are covered with mocked host APIs, not real Windows/macOS install runs. The Linux `.desktop` launcher escapes `%` field codes, and unsupported combined targets fail before Studio installation.

The first full exact-head test attempt exposed a pre-existing race in `tests/test_studio.py`: its free backend port could be selected again by the later ephemeral Studio HTTP listener. The fixture now binds Studio first and selects an adjacent-free backend/embedding pair that excludes the listener port. The branch's exact-head CI is being rerun after these code and regression-test changes. Merge only after the latest head's required checks finish successfully. These remain source-checkout bootstrap installers; no native `.deb`, AUR/PKGBUILD, MSI/MSIX, DMG or PKG package has been built. Armbian and Raspberry Pi OS physical installation/runtime remain unqualified.

## CPU-only validation and deferred MI50 qualification — PR #34 merged

PR [#34](https://github.com/HelaFaye/OmniCortex/pull/34) merged on 2026-12-05 at [`6083fb0`](https://github.com/HelaFaye/OmniCortex/commit/6083fb05648f7e0f4b23f0884e4e02587be65050). Routine `tests.yml` llama.cpp integration is pinned to upstream `ggml-org/llama.cpp` tag `b13001`, resolved to immutable commit `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`. A separate weekly/manual `llama-compat.yml` workflow checks a selected upstream b-tag or full commit without automatically moving the required baseline.

The exact-main test run [#47496014442](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014442) passed on the tagged commit: pytest, pinned llama.cpp integration, Godot, Kivy, Browser UI and the pinned mx CPU slot-snapshot integration all succeeded. Android run [#47496014418](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014418) also passed on that exact SHA, including the multi-ABI debug APK and Android emulator self-test. The pinned mx lane was CPU-only; none of these results qualifies MI50/HIP.

The physical-device acceptance procedure remains operator-run and is recorded in [GFX906_INFERENCE_HANDOFF.md](GFX906_INFERENCE_HANDOFF.md): build the pinned mx engine with HIP and `test-backend-ops`, run ROCm-vs-CPU backend parity, then run `tests/test_session_bench_mx_integration.py` with `OC_MX_EXPECT_GPU=1`, a named MI50, positive layer offload and a qualification report path. Hosted CPU results do not qualify gfx906/HIP correctness, GPU offload, VRAM headroom, thermals or performance.

Where OmniCortex stands, what has and hasn't been checked, and what comes next. Updated 2026-12-05. The longer plan, phase by phase, is
[ROADMAP.md](ROADMAP.md). The completed v0.1.1 release record and next release tasks are tracked in [RELEASE_HANDOFF.md](RELEASE_HANDOFF.md); canonical release notes are in [releases/v0.1.1.md](releases/v0.1.1.md).

## Licensing decision — interim rights-reserved posture

The maintainer selected an interim no-general-license posture rather than adopting a mismatched standard license. Interim-only PR [#29](https://github.com/HelaFaye/OmniCortex/pull/29) was closed as superseded. Documentation-only PR [#30](https://github.com/HelaFaye/OmniCortex/pull/30) was merged at [`c9b2971`](https://github.com/HelaFaye/OmniCortex/commit/c9b2971110065623c33c31afaf02efefdae228c8). It adds `docs/licensing/BUSL-1.1-DRAFT.md` and `docs/licensing/COVERAGE_AUDIT.md`, updates the interim notice, and links the draft from the README. No root `LICENSE` file or source-file BSL headers were added.

The proposal would permit Production Use under the Additional Use Grant for independent Personal Use or Organization Groups with annual worldwide consolidated Gross Receipts strictly below US$2 million. It counts grants and public funding, has no headcount test, and defines research/education non-production examples and new-organization measurement. The proposal is not effective, grants no additional permission, and is source-available rather than OSI-approved Open Source. The documentation PR's exact-head test workflow [#47469154910](https://github.com/HelaFaye/OmniCortex/actions/runs/47469154910) passed. Historical README licensing scope and rights potentially granted by earlier copies/releases remain unresolved; the interim notice does not purport to revoke them. The source-only v0.1.0 WIP prerelease was followed by publication of binary pre-alpha v0.1.1 on 2026-12-05. That publication did not adopt a project-wide license, activate the BSL draft, settle historical README scope, or close the ownership/provenance/GPL-boundary/third-party notice audit. The interim notice remains authoritative for project-owned materials; each third-party component retains its own license and obligations. Treat publication as a release event, not a licensing decision or hardware qualification.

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

PR #42 merged the LittleBit Qwen3 Q6_K GGUF import bridge into `main` at [`8c56762`](https://github.com/HelaFaye/OmniCortex/commit/8c56762850a2718e3d312c921f5616924882f9ce). Exact-head workflow [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419) passed the real-file CPU smoke: pinned source hash, all 311 tensors, BF16 safetensors export, reload and CPU forward pass. This does not establish LittleBit training, model fidelity, tokenizer parity or accelerator qualification. See [LITTLEBIT_GGUF_HANDOFF.md](LITTLEBIT_GGUF_HANDOFF.md).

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
| [#27 — v0.1.0 pre-alpha release preparation](https://github.com/HelaFaye/OmniCortex/pull/27) | `release/v0.1.0-pre-alpha` | **Merged** 2026-12-04 at [`86434c8`](https://github.com/HelaFaye/OmniCortex/commit/86434c8c2f3d2e67849fece3cddd6907c406ee15); PR-head tests [#47442978176](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978176), Android [#47442978190](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978190), and binaries [#47442978233](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978233) passed | Adds the immutable llama.cpp `b13001` pin check, exact-tagged-main CI gate, same-commit Android APK attachment, provenance and checksums. Those earlier main runs were superseded for release qualification by exact-SHA tests [#47496014442](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014442) and Android [#47496014418](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014418), both successful on `6083fb05648f7e0f4b23f0884e4e02587be65050`, the v0.1.1 tag and main commit. |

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
| CI (`.github/workflows/tests.yml`, `binaries.yml`, `android.yml`, `re-describe.yml`) | CPU tests, llama.cpp integration, native binary matrix, Android APK/emulator self-test, and scheduled/dispatch REA evaluation | PR #18 exact-head run [#47118921822](https://github.com/HelaFaye/OmniCortex/actions/runs/47118921822) passed: pytest 855 passed, 33 skipped, 7 warnings; llama.cpp integration 17 passed, 2 skipped. Post-merge main run [#47120270205](https://github.com/HelaFaye/OmniCortex/actions/runs/47120270205) also passed: pytest 855 passed, 33 skipped, 7 warnings; llama.cpp integration 17 passed, 2 skipped. The later main push [#47123075638](https://github.com/HelaFaye/OmniCortex/actions/runs/47123075638), on PR #19's merge commit `be6fc8a`, also completed successfully. Main push #47116914678 had one intermittent RAG sidecar fixture failure; PR #18 hardens the test and both post-merge main runs are green. Check each independent binary, Android and scheduled workflow at its own current head. Windows x86, Linux x86 and Linux ARMv7 are configured as best-effort targets. On v0.1.1, exact-main tests [#47496014442](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014442), Android [#47496014418](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014418), and binary release [#47499792504](https://github.com/HelaFaye/OmniCortex/actions/runs/47499792504) all succeeded on tag/main SHA `6083fb05648f7e0f4b23f0884e4e02587be65050`. The binary run built all nine native platform bundles and the browser extension; the release attached the Android APK, both extension archives, provenance and checksums. |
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

## Audit follow-up — 2026-12-04

Two narrowly scoped corrections are in progress:

- PR #34's pinned llama.cpp CI branch now fails closed if installation of
  `$HOME/llama.cpp/gguf-py` fails, then verifies that Python imported
  `gguf` from that exact pinned checkout. A regression guard prevents
  reintroducing the ignored-install fallback. Changes are on
  `ci/llamacpp-pinned-weekly-compat`; the new exact-head CI must complete
  before the PR is considered verified. (Update 2026-12-07: PR #34 has since merged, in
  `6083fb0`.)
- This branch corrects `docs/SECURITY.md`: LittleBit PR #13 merged in
  `3f8e587f`, so the previous statement that its default-deny gates existed
  only on an unmerged branch was obsolete. The correction preserves the
  warning that the opt-in acknowledges arbitrary upstream code execution and
  is not a sandbox.

Loopback DNS resolution/bind consistency remains an audit item, not a
confirmed vulnerability or completed fix. The current `check_bind` helper
resolves hostnames for its policy decision while service-specific socket
creation occurs elsewhere; before changing that contract, trace every caller
and ensure the address validated is exactly the address bound. Do not weaken
the existing fail-closed behavior or assume DNS is stable between resolution
and bind.

No MI50/HIP, physical Android, or real deployment qualification is implied by
these source/documentation changes.


## v0.1.1 binary pre-alpha release — 2026-12-05

Release: [OmniCortex v0.1.1 — Pre-alpha](https://github.com/HelaFaye/OmniCortex/releases/tag/v0.1.1). The tag is `6083fb05648f7e0f4b23f0884e4e02587be65050`, identical to `main` at publication. PR #34 is merged at this commit.

Exact-main tests [#47496014442](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014442) passed all six jobs: pytest, pinned llama.cpp integration, Godot, Kivy, Browser UI and pinned mx CPU slot-snapshot integration. Android [#47496014418](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014418) passed both APK and emulator jobs. Binary workflow [#47499792504](https://github.com/HelaFaye/OmniCortex/actions/runs/47499792504) passed the immutable llama.cpp resolver, exact-main gate, nine native platform builds, browser extension and release upload. Linux x86, Linux ARMv7 and Windows x86 remain designated best-effort targets even though all three succeeded in this run.

The release has 14 assets: Linux x64/x86/ARM64/ARMv7; macOS x64/ARM64; Windows x64/x86/ARM64; the multi-ABI Android debug APK; Chromium and Firefox extensions; `BUILD_PROVENANCE.txt`; and `SHA256SUMS`. The provenance records llama.cpp `b13001` → `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`, tests run `47496014442`, Android run `47496014418`, and binary run `47499792504`.

The release job's `sha256sum -c SHA256SUMS` passed for all 13 packaged payload/provenance entries before upload. GitHub's server-side SHA-256 digest metadata was checked for all 14 uploaded assets. Reconstructing the generated manifest from those payload digests produced 1,252 bytes and SHA-256 `79db6f5477373d4886952258f8614fe8a0f9e175759cef0878ac0d45d7ac867b`, matching the published `SHA256SUMS` asset digest. This validates the upload/manifest consistency; it is not a separate workstation download-and-check of every binary.

The Android APK's filename is `omnicortex-0.1.0-arm64-v8a_armeabi-v7a-debug.apk`, and `clients/kivy/buildozer.spec` still declares `version = 0.1.0`, despite release tag v0.1.1. The APK passed the exact-commit build and emulator workflow. The APK's internal manifest version was not independently decoded in this inspection; make the package version derive from the release version and assert the manifest value before the next APK release. Do not rewrite the immutable v0.1.1 asset.

The native release archives are supporting llama.cpp tool/remote-agent bundles, not standalone Studio desktop installers. The repository currently has generic bootstrap installers for Linux, Windows and macOS, but not separate client-only and client+server distro-native packages; see [BINARIES.md](BINARIES.md). The Android APK is the only client-only release package.

The release remains a prerelease and is experimental. It does not qualify physical MI50/gfx906 ROCm/HIP, GPU offload, numeric parity, Orange Pi/Proxmox deployment, or target performance. Licensing/ownership clearance and artifact-level third-party notice work remain external gates; publication does not create a project-wide license or activate the BSL proposal.

## Remaining release-engineering follow-ups

1. Make the Android version injected from the release/tag version instead of a stale literal in `clients/kivy/buildozer.spec`.
2. Separate client-only and client+server packaging profiles and decide which distribution formats to support: Arch/Endeavour package metadata, Debian-family packages, ARM board packages, Windows installer, and macOS signed installer.
3. Prevent best-effort 32-bit/QEMU jobs from unnecessarily delaying publication once required artifacts are safely available; preserve their reported outcomes.
4. Continue rights/provenance and artifact-notice clearance. Do not describe the release as licensed or production-ready.
5. Run physical MI50/gfx906 HIP/backend-op parity and GPU session-snapshot tests using the operator procedure; hosted CPU CI is not a substitute.


## Installer-profile native-host qualification — PR #37 (2026-12-05)

PR #37 adds a native-host smoke matrix to the existing `.github/workflows/tests.yml` rather than creating a duplicate workflow. The matrix covers Ubuntu 24.04 x86-64, Windows Server 2025 x64, and macOS 26 ARM64.

`tests/native_client_install_smoke.py` performs a clean client-only installation into a temporary user profile on each host, inspects the generated Linux desktop entry / Windows Start Menu shortcut / macOS application bundle, repeats the installation to check idempotence, downloads the pinned Godot 4.7.2-stable runtime and requires the upstream SHA-512 match, invokes the installed launcher's Godot version resolver, then runs a headless editor import and the client UI smoke test against the installed project.

This matrix is native OS evidence for those three runner architectures only. It does not qualify Windows ARM64, Linux ARM64/ARMv7, physical Raspberry Pi/Armbian hardware, native package formats, upgrade/uninstall lifecycle, or real client-to-Studio pairing. Record the exact PR-head workflow result here after the matrix completes.


## ROCm discovery from non-login environments — 2026-12-11

A focused regression was found in `scripts/accelerators.py`: the AMD
hardware detector invoked only the bare `rocminfo` command from PATH. A
valid ROCm installation selected through `ROCM_PATH` or `HIP_PATH` could
therefore be missed by a desktop launcher or service that did not source the
interactive ROCm profile.

The branch `fix/rocminfo-prefix-discovery` now resolves `rocminfo` from the
explicit ROCm/HIP prefix first, then PATH, then `/opt/rocm`. It continues to
remove `HSA_OVERRIDE_GFX_VERSION` from the inventory process so physical gfx
identity is not replaced by a compatibility override. The new detector
regression uses a fake executable in a temporary ROCm prefix with an empty
PATH and requires the AMD device to be reported as `rocm:0` / `gfx906`.

This is a discovery-path fix only. It does not prove KFD initialization,
device-node access, HIP execution, GPU parity or MI50 hardware support. The branch was merged into `main` through PR [#43](https://github.com/HelaFaye/OmniCortex/pull/43) at `7418c1d1bd880e0e069f3d8f713db6945d09025d`. Exact-head workflow [49090261202](https://github.com/HelaFaye/OmniCortex/actions/runs/49090261202) passed all eight required jobs. This remains a discovery-path fix only; physical Orange Pi/MI50 qualification remains separate.


## ROCm installer probe consistency — 2026-12-11

The cross-platform Setup wizard in `scripts/installer.py` had the same
PATH-only ROCm probe as the worker inventory. It now calls the shared
`accelerators.rocminfo_command()` resolver, retaining the installer’s
existing removal of `HSA_OVERRIDE_GFX_VERSION` when identifying the real
gfx target. `tests/test_installer.py` exercises the actual installer probe
with a temporary `ROCM_PATH` and empty `PATH`. This keeps setup-time
PyTorch selection and runtime hardware inventory consistent; the test remains
synthetic and does not establish physical ROCm/KFD functionality.

The follow-up environment-isolation regression makes the shared resolver honor
the supplied environment map: when `PATH` is absent it uses the platform's
default child-process search path (`os.defpath`), while an explicitly empty
`PATH` disables PATH lookup rather than consulting the process-global PATH.
The explicit `ROCM_PATH`/`HIP_PATH` prefix checks and final `/opt/rocm`
fallback remain unchanged. Tests cover both omitted and empty PATH values.
Exact-head CI for the final branch revision remains the acceptance gate.

No hardware claim is added: these are resolver and installer tests using
synthetic files, not proof of KFD initialization, MI50 HIP execution or
Orange Pi/MI50 qualification.

## ROCm resolver exact-head CI — 2026-12-11

Exact-head workflow [48910594664](https://github.com/HelaFaye/OmniCortex/actions/runs/48910594664)
passed on `af16c5bb938af5bf0dc5591854fb3bc2f69d0e1d`: pytest, pinned
llama.cpp integration, Browser UI/Playwright, Godot native UI, Kivy desktop
UI, and the Linux x86-64, Windows x64 and macOS ARM64 installer jobs all
passed. The pinned mx-llama.cpp CPU slot-snapshot job was intentionally
skipped. This is software/host CI evidence only, not ROCm/KFD/HIP or physical
MI50 qualification.

The resolver test coverage is being extended to assert that an explicit
`ROCM_PATH` outranks a conflicting PATH binary and that `HIP_PATH` is used
when `ROCM_PATH` is unset. The branch CI for that added coverage is the
acceptance gate for the resulting head.

## Browser test synchronization fix — 2026-12-11

The follow-up resolver test run
[48911843997](https://github.com/HelaFaye/OmniCortex/actions/runs/48911843997)
exposed a failure in `browser_tests/test_studio_forms.py`, unrelated to ROCm:
the jobs wizard test waited for the `/api/jobs/options` response but did not
wait for the asynchronous `loadExtra()` renderer to apply that response.
`openKind()` can render once immediately and again after the saved-profile
lookup; during this interval `#allopts` may still show the previous job
kind's controls or be about to be hidden. Playwright's summary click then
timed out as the element became invisible.

The test now records each options response's exact ordered flag list and waits
until `#extra [data-flag]` and `#allopts.hidden` match that list before
interacting. It asserts the summary is visible for non-empty schemas and that
the details element is hidden for empty schemas. This retains real browser
clicks and field interaction; it does not bypass the UI or reduce coverage.

The exact-head workflow for this synchronization change is the acceptance
gate. The previous resolver CI run passed native installers, Godot, Kivy and
llama.cpp integration; pytest remained in progress, Browser UI failed this
timing race, and the pinned mx CPU snapshot job was skipped. This is test
harness stabilization, not an accelerator runtime change.


## Browser test event-handler correction — 2026-12-11

The first renderer-synchronization attempt in commit
`b2e8b2b6aba698649fd13f96e5c19c177f249e52` failed because the Playwright
`page.on("response")` callback called `response.json()` while handling the
response event. The synchronous Playwright dispatcher cannot safely wait for
the response body from inside that callback; the run ended with the options
schema missing and a secondary `TargetClosedError` during browser teardown.

The follow-up retains the Response object in the event callback and parses
its JSON body in the main test flow after the response has been observed. It
then waits until the actual rendered `data-flag` set and `#allopts.hidden`
state exactly match that response before clicking/entering values. This is
the intended fix for the two distinct races: event-handler body consumption
and asynchronous DOM rendering. Exact-head CI is required before calling the
browser test stable.


## Exact-head resolver and browser regression CI — 2026-12-11

Exact-head workflow
[48914114665](https://github.com/HelaFaye/OmniCortex/actions/runs/48914114665)
passed on `2ea8665da49709e4696b9b079814322d79e99386`:
- pytest: **1,065 passed, 34 skipped, 7 warnings**;
- Browser UI/Playwright: passed, including the all-job-kinds wizard and reversible advanced-option controls;
- llama.cpp integration, Kivy desktop UI, Godot native UI: passed;
- native installers for Linux x86-64, Windows x64 and macOS ARM64: passed;
- pinned mx-llama.cpp CPU slot-snapshot integration: intentionally skipped.

The browser test synchronization fix waits for the exact options API flag list
to be rendered before interacting with advanced controls. The response handler
only stores the Response object; its JSON body is parsed in the main test flow,
avoiding blocking the synchronous Playwright event dispatcher.

The resolver regressions cover explicit ROCM_PATH precedence, HIP_PATH fallback,
an empty PATH, omitted PATH, and installer/runtime resolver consistency. All
of these use synthetic paths and host CI. They do not establish physical KFD
initialization, MI50 HIP parity, or RK3588 hardware compatibility.


## Licensing/source-provenance register — 2026-12-17

The initial source-register review used `main@adf932704803756dd7126d66b8dcafc95187be29`; the source/code baseline refreshed for that licensing review was `main@ab275b86fcd83aba854e00503f6db4274bc95530`. Added `docs/licensing/SOURCE_REGISTER.md`, which records the LittleBit CC BY-NC 4.0 source pin, H-Neurons/NeuronScope MIT references, ComfyUI GPL-3.0 integration boundary, llama.cpp release pin, candidate path groups and artifact-level notice gaps.

The existing `docs/LICENSING.md` interim rights-reserved posture remains unchanged in substance. The BSL 1.1 proposal is not an effective license. No root license, SPDX/REUSE metadata or release notices have been applied. Rights clearance, source comparisons, ComfyUI boundary review and artifact-specific SBOM/notice generation remain outstanding. PR #51 test-isolation work is separate from this licensing documentation.


## Licensing re-review — 2026-12-17

The current source register and coverage audit were refreshed against `main@ab275b86fcd83aba854e00503f6db4274bc95530`. The NeuronScope comparison is now described consistently with its bounded result: no copied implementation blocks were identified in the reviewed operations, not a repository-wide clearance. The BSL remains draft-only; its `GPL-2.0-or-later` Change License requires a GPL-3.0 route if Apache-2.0 material is included in a combined work after the Change Date, and does not resolve pre-Change-Date mixed-license obligations. The ComfyUI custom-node boundary, rights-holder clearance and artifact-specific SBOM/notices remain release holds. No operative root license or release asset was added.


## Licensing provenance closeout — 2026-12-17

Documentation PR #53 merged to `main` at `a309ef25ff733f9c0e52151e8dce3e180c56cdbc`; its PR head was `e317cffa29b5d6815915594ece28218cfa4cb4d8`. The merge refreshes the source register and coverage audit, records the maintainer's scope declaration, and clarifies third-party license boundaries and BSL Change License compatibility. It does not adopt a root license or grant additional rights.

Merge-push test run [50036739127](https://github.com/HelaFaye/OmniCortex/actions/runs/50036739127) completed successfully on `a309ef25ff733f9c0e52151e8dce3e180c56cdbc`. All ten jobs passed: llama.cpp integration, pinned mx CPU slot-snapshot integration, macOS/Windows/Linux native installer smoke tests, Kivy desktop UI, Browser Playwright, LittleBit Qwen3 Q6_K CPU import, Godot headless UI and pytest. The self-hosted hardware lanes remain distinct and are not implied by these hosted CI results.


## BSL 1.1 policy direction — 2026-12-17

The selected target remains BSL 1.1 for a specifically defined, rights-cleared Licensed Work, with the proposed US$2,000,000 worldwide consolidated Gross Receipts threshold for qualifying Production Use and `GPL-2.0-or-later` as the Change License. The proposal is not operative; the root licensing hold remains in force.

No OmniCortex version has been publicly distributed under BSL 1.1. The existing public pre-alpha source/artifacts were not distributed under BSL, so no BSL Change Date has started. Each future BSL-covered version must carry its own exact Change Date in the completed standard license.

The maintainer's authorship declaration covers only original project-specific work, not upstream-derived code or separately licensed components. The H-Neurons-adapted files retain MIT obligations; LittleBit remains CC BY-NC 4.0; Qwen3 assets have their own model/tokenizer/data terms; ComfyUI is GPL-3.0 and its custom-node extension boundary remains unresolved; llama.cpp and all packaged dependencies retain their own notices.

Remaining release gates: complete the file-level Licensed Work manifest and source/history review; resolve the ComfyUI extension boundary; finish platform-artifact SBOM/notice bundles; confirm all rights needed for the proposed grant; and obtain qualified counsel's review of the Additional Use Grant and Change License. No root license or release notice bundle was added by this update.


The preliminary file-scope inventory is in `docs/licensing/BSL-SCOPE-MANIFEST-DRAFT.md`. It identifies candidate review queues and known exclusions against the 641-file baseline; it is not the final Licensed Work manifest and applies no license to any path.


The 642-file exact-path/blob inventory was added as `docs/licensing/FILE_SCOPE_REGISTER.csv`, keyed to source commit `08b944e17dfb10176de097ff5f3f7a987b1f92e9`. Its initial categories are triage only; the final BSL path manifest still requires file-by-file source, contributor and rights-holder review.


## Pilot variance and expanded sampling — 2026-12-20

The second pilot on Intel Xeon 6975P-C completed in [run 50585239954](https://github.com/HelaFaye/OmniCortex/actions/runs/50585239954); its 10 successful process trials are retained in [artifact 17349064207](https://github.com/HelaFaye/OmniCortex/actions/runs/50585239954/artifacts/17349064207). Median pp128 was 176.50 vs 494.30 tok/s (0.357x), tg32 was 74.14 vs 45.38 tok/s (1.634x), and peak RSS was 312,212 vs 1,405,596 KiB (0.222x).

Across the two five-pair pilots, throughput CVs were EPYC: prompt 1.81%/1.09%, generation 3.75%/1.39%; Xeon: prompt 0.54%/0.39%, generation 2.56%/0.77% (LittleBit/reference). The large host-to-host prompt difference is not explained by within-run dispersion. The next exact-head run uses three independent hosted runner replicas with 20 alternating AB/BA pairs each (up to 120 processes), explicitly sets `LITTLEBIT_NATIVE=ON`, and records replica identity, CPU identity/ISA, governor when exposed, and CMake cache settings. Keep absolute results stratified by host/build.

## LittleBit / client validation follow-through — 2026-12-21

PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) is still open, draft and unmerged at `fb0bcdcac2811e825f318594000519b269a3aff1`.

- [Tests #50897145808, attempt 2](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145808): **success**. pytest 1,175 passed / 36 skipped / 6 warnings. Browser Playwright, Godot headless UI, Kivy/Xvfb, llama.cpp integration, published LittleBit HF checkpoint CPU load/generation, Qwen3 Q6_K import, and Linux x86-64 / Windows x64 / macOS ARM64 native installers passed. The optional mx-llama.cpp CPU slot snapshot was skipped. macOS ARM64 installer was initially cancelled in attempt 1, then the single job was rerun and passed in attempt 2.
- [LittleBit client E2E #50897145957](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145957): **success** on the current PR head, covering CLI, Studio browser, Godot native UI and Kivy desktop. The model responses are still semantically poor and repetitive; the pass only proves the integrated client/model request and rendering paths.
- [Binaries #50897145793](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145793): **10/10 platform/extension jobs passed**, including Linux ARMv7, Linux ARM64, Linux x86/x64, Windows x86/x64/ARM64, macOS x64/ARM64 and the browser extension. The source-only WIP prerelease/release jobs were skipped by design.
- [Android #50897145946](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145946): APK build and x86_64 emulator both passed. The emulator log records **14 passed, 0 failed**, including writable app-private Kivy cache, pairing, model discovery, chat, risk/truth/emotion views, corrections, review, new-chat, restart and unpair. The scanner path invoked Google Play Services, but its QR module was still downloading and the app displayed its paste-link fallback; this is not a verified successful QR decode.
- [re-describe #50897145933](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145933): **success**. Against Strata commit `8db8753d55850a1e36cf61db19faf8f08fa90f30`, REA 7.0.0 found 496 files. Evidence mode answered 1/10 fully correctly (mean score 0.233; 2 answer rows contained made-up file names; 0 errors). No-evidence mode answered 0/10 fully correctly (mean score 0.0; 9/10 declined; 0 errors). This is a low-scoring but completed analysis experiment, not a CI blocker. Its model and runner provenance are in artifact #17480797152.
- [SWE-bench Lite paired pilot #50897145855](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855): both reasoning-off/on arms have built the pinned CPU runtime, verified the model and retrieval dataset, generated the LittleBit Q1_0 predictions and are now generating dense Q8_0 reference predictions. The paired prediction report and static patch-quality results are not yet available. Docker resolution scoring is intentionally not run.

The LittleBit upstream comparison and checkpoint-quality/licensing boundaries are documented in [LITTLEBIT.md](LITTLEBIT.md), [LITTLEBIT_HANDOFF.md](LITTLEBIT_HANDOFF.md), and [licensing/SOURCE_REGISTER.md](licensing/SOURCE_REGISTER.md). Do not promote the client E2E green result as model quality or MI50/ROCm qualification.


## Latest paired prediction CI — 2026-12-21

PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) remains open, draft and unmerged at `fb0bcdcac2811e825f318594000519b269a3aff1`. The completed current-head check rollup after workflow #50897145855: **26 success, 3 skipped, 2 failures, 0 queued/running**. Both failures are the paired SWE-bench reasoning-off/on jobs' intentional model-output quality gate, not infrastructure/build failures. Each run completed with 3/3 LittleBit and 3/3 dense-reference responses and zero request errors; LittleBit produced no patches and all six responses exhausted the 2,048-token cap. Dense Q8_0 produced 3/3 structurally valid diffs per mode but had two static quality findings per mode. See [workflow #50897145855](https://github.com/HelaFaye/OmniCortex/actions/runs/50897145855) and [the SWE-bench handoff](SWEBENCH_HANDOFF.md).

All other current-head suites passed: tests #50897145808 (pytest 1,175 passed / 36 skipped / 6 warnings; optional mx slot snapshot skipped), binaries #50897145793 (10/10 platform/extension jobs), Android #50897145946 (APK and x86_64 emulator, 14/14 checks), LittleBit client E2E #50897145957, and re-describe #50897145933 (experiment completed but low accuracy; see its artifact). Android QR decoding remains unverified because the emulator exercised the paste-link fallback while the optional scanner module downloaded.

The follow-up changes the PR-triggered SWE-bench diagnostic to one fixed task and a 4,096-token cap to test whether the previous shared 2,048-token budget hid a final patch. Manual dispatch retains its three-task / 2,048-token defaults. Prompt/parser inspection found no extraction defect: dense fenced/tagged diffs extract successfully; LittleBit's six outputs contain no diff syntax and finish at the server token limit. No model pin is changed, and no official Docker resolution scoring ran. Keep PR #57 draft and unmerged pending the follow-up artifact and review.

 
## Full-precision-first diagnostic and client CI follow-up — 2026-12-21

PR [#57](https://github.com/HelaFaye/OmniCortex/pull/57) remains open, draft and unmerged at `1ceda34645478fadf9ccdc1a9146a20a8bb2af5e`.

- SWE-bench paired pilot [#50923866524](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866524): both reasoning modes completed build, checksum/source validation, inference and artifact upload; both failed the intended static gate. On `astropy__astropy-12907`, LittleBit Q1_0 returned 0/1 patches and exhausted the 4,096-token output budget in both modes. Dense Q8_0 returned a structurally valid diff in each mode, but this is not semantic correctness or a Docker resolution result. Docker scoring was not run.
- Tests [#50923866463](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866463): pytest and most integrations passed; macOS ARM64 installer job cancelled; optional mx snapshot skipped.
- Binaries [#50923866464](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866464): Linux ARMv7 was still building at the last poll; preserve that run and refresh its state before pushing.
- Android [#50923866541](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866541): APK built; emulator self-test failed because emulator requests to `10.0.2.2:8790` returned `Network is unreachable`; Kivy private-cache check passed. Harness now uses ADB reverse and loopback.
- LittleBit client E2E [#50923866536](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866536): server returned 503 after child exit `-4` (SIGILL). CLI smoke was falsely green because it accepted error output; follow-up rejects HTTP/model-load failures, tests the guard, and rebuilds with portable CPU flags under a new cache key.
- Re-describe [#50923866527](https://github.com/HelaFaye/OmniCortex/actions/runs/50923866527) completed, but remains a low-quality exploratory result.

Next precision test order: original dense BF16 → same-source dense Q8_0 → LittleBit Q1_0. The BF16/Q8 assets share `ggml-org/Qwen3-0.6B-GGUF@426eae92d7a4b4aa84982d7184666f40ca5f69d2`; LittleBit is explicitly documented as a separate QAT/distilled checkpoint arm. Current CI head predates these changes; no BF16 result exists yet.


## macOS package architecture correction — 2026-12-21

PR [#59](https://github.com/HelaFaye/OmniCortex/pull/59) carries a focused correction on branch `fix/macos-binary-arch-gate-20261221`, based on PR #57's exact head `5c110e12698af7ada654fe81f28de561d81a11a2`. It targets PR #57's branch rather than `main`, keeping the validation workflow separate from the active SWE-bench and Linux ARMv7 jobs on PR #57.

The defect is confirmed in binary run [#50932729005](https://github.com/HelaFaye/OmniCortex/actions/runs/50932729005): the `macos-x64` archive contains four x86_64 llama.cpp tools but an ARM64-only `omnicortex-remote`. The log records PyInstaller selecting ARM64 on the Apple-silicon runner. The package's host-side `--help` smoke therefore did not qualify the Intel artifact.

The correction in `scripts/ci/build_unix.sh` explicitly passes PyInstaller `--target-arch x86_64` for `macos-x64` and `--target-arch arm64` for `macos-arm64`. It then checks the exact thin architecture of all five packaged executables using `lipo -archs` before the helper smoke and archive step. `docs/BINARIES.md` records this gate.

PR #59 exact head: `17bfa14883885f0871008553a90463e08ec014be`. Its binaries workflow [#50939245639](https://github.com/HelaFaye/OmniCortex/actions/runs/50939245639) is in progress; tests [#50939247089](https://github.com/HelaFaye/OmniCortex/actions/runs/50939247089) are queued. The new packaging fix is not yet CI-qualified. Keep PR #59 draft and do not merge it into PR #57's branch until its macOS architecture checks pass and PR #57's existing active runs have completed.

At the latest refresh, PR #57 binary run #50932729005 still has Linux ARMv7 in progress, and paired SWE-bench run #50932729002 still has both reasoning arms in progress. The cancelled macOS ARM64 attempt in the old binary run has no job log available; PR #59's new workflow is building both macOS targets with the architecture assertions instead.

