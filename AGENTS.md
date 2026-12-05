# AGENTS.md

These shared rules apply throughout this repository. More-specific nested AGENTS.md files add or specialize rules for their subtree. Follow the repository's CONTRIBUTING, security, build, and test documentation too.

## 1. Understand the actual repository state
- Read this file, README, relevant architecture/design docs, contribution/build/test instructions, and the source involved. Trace call paths, data flow, ownership, and external contracts before editing.
- Inspect active branch, tracking/upstream refs, recent commits, status, staged/unstaged diffs, untracked/generated files, remotes, and submodules. Do not assume the default branch is active.
- Preserve user/other contributors' work. Never reset, clean, force-checkout, force-push, or overwrite changes for convenience. Fetching is not permission to merge or rebase.
- Verify actual source revisions, dependency pins, target architecture, board/device/game revision, and runtime configuration. Treat old notes, names, summaries, and third-party claims as leads, not proof.

## 2. Make small, evidence-led changes
- Prefer the smallest fix for a demonstrated problem. Follow existing architecture, APIs, naming, formatting, resource, timing, and compatibility constraints; avoid speculative abstractions and unrelated cleanup.
- Do not invent measurements, pinouts, register meanings, protocol behavior, supported versions, or performance results. Label facts, measurements, derived values, estimates, hypotheses, and plans distinctly.
- Before changing APIs, wire/file formats, binary layouts, persistent data, or cross-repository contracts, identify consumers and compatibility/migration consequences.
- Add focused regression coverage for confirmed bugs. Keep unrelated refactors separate.

## 3. Plans, progress, and handoffs
- For substantial work, read the existing plan, progress/status log, decisions, and handoff first. Continue the existing record; do not create competing documents.
- Update plans when scope, priority, dependencies, or sequence change. Update progress as evidence arrives. At the end of each work session/turn that advances the project, update the relevant progress and handoff.
- Record date, changes/rationale, exact files/commits, commands and CI run links, observed results, unresolved questions, and what remains unverified.
- A handoff must work without chat history: branch/ref and commit, worktree caveats, authoritative docs, verified facts, failed/blocked checks, artifacts/logs, risks, and ordered next steps.
- Do not create tracking docs for trivial edits. Keep README, roadmap, issues, plan, progress, and handoff status consistent.

## 4. Verify the actual target
- Identify target architecture, OS, toolchain, SDK/framework, board/device revision, runtime, and configuration. Run narrow tests first, then broader affected build/integration checks.
- Inspect output and exit status. Run applicable format, lint, static analysis, sanitizer, unit/integration, packaging, generated-file, and diff/whitespace checks.
- Use the most accurate emulator for the actual target/peripherals; prioritize fidelity over raw speed, then optimize runtime. Prefer running the real target firmware/software image over host-only approximations when supported.
- For ESP32 firmware, use qemu_esp32 for ESP32-S3/C5 checks when its SoC/board/peripheral models cover the path. Preserve chip differences; one variant's model does not prove another.
- For GBA behavior, use mGBA or another validated GBA emulator. For other non-x86 targets, select an emulator that models that actual architecture/peripherals.
- A host build, x86 CI, mock, simulator, emulator, static analysis, or ERC/DRC pass proves only what that method covers. Use physical hardware for electrical, analog, RF, thermal, acoustic, mechanical, sensor, or timing claims not faithfully modeled.
- Report exactly what passed, failed, was skipped, and remains unverified. Compilation alone does not prove runtime, compatibility, safety, or performance.

## 5. Integrate CI into existing workflows
- Before adding a workflow, inspect .github/workflows, triggers, jobs, matrices, permissions, and reusable workflows.
- When an existing workflow has the right trigger and purpose, add the check as a step, job, matrix entry, or reusable-workflow call. Do not duplicate triggers or repeat setup/build/test work in a separate workflow.
- Add a separate workflow only for a genuinely distinct trigger, permission boundary, schedule, runtime/isolation need, or lifecycle that materially benefits from separation; document why.
- Add deterministic regression tests and CI for reproducible defects. Use fixtures/mocks for external services/hardware; routine CI must not depend on live endpoints or destructive device operations.
- For non-x86 targets, use an appropriate emulator, cross-toolchain, container, or correctly configured self-hosted runner. Keep hardware and long performance runs separate from fast regression gates.
- Verify the workflow on the actual PR/branch head and inspect logs/artifacts. A workflow file or queued job is not a passing test.

## 6. Review upstream and dependencies regularly
Applies to forks and to copied/vendored code, submodules, patches, generated code, and material dependencies.
- At least monthly while an integration is active, and before releases/major integration work, check authoritative upstream commits, supported branches, tags/releases, changelogs, compatibility notes, security advisories, and fixes for known local issues.
- When touching an upstream-derived component, check again; compare the exact local pin/vendor/submodule revision with the relevant upstream revision. Verify the real source repository and fork parent.
- Record date, upstream repository and exact refs/versions inspected, relevant changes, and whether adopted/deferred/rejected with reason. Use existing dependency/plan/progress/handoff docs; add a tracker only when useful.
- Do not blindly merge or update to latest. Preserve local adaptations and patch provenance; review diffs and API/ABI changes; adopt focused, reversible updates. Explain intentional pins and unvalidated newer versions.
- After updates, run relevant upstream tests and this repository's integration/regression checks. Recheck licensing, attribution, and security.
- Contribute generally useful fixes to the owning upstream project when appropriate. Record issues/PRs/commits and local backports; avoid unexplained private divergence.

## 7. Provenance, safety, terminal and Git discipline
- Treat every externally sourced PyTorch `.pt`/`.pth` checkpoint as untrusted pickle data. Load through `scripts/safe_load.py::torch_load` (`weights_only=True`); do not add direct unrestricted `torch.load` calls. Keep `OC_TRUST_PICKLE=1` out of services, CI and shared environments; it is only for a locally created, independently trusted file.
- Retain provenance for technical claims: source/path/commit, datasheet revision/page, firmware/model hash, tool version, setup, reproducible command, units, and uncertainty.
- Separate raw observations from interpretation. Preserve negative results and contradictions; resolve or label them unresolved.
- Do not commit credentials, private keys, proprietary firmware/BIOS, copyrighted ROMs/assets, private device data, or excluded generated files. Prefer synthetic fixtures and documented local inputs.
- Default physical/destructive operations to read-only/simulation. Require explicit authorization for flashing, writes, calibration, high-current or irreversible actions; record target, operation, safe state, and recovery path.
- Prefer short sequential terminal commands with visible output. Avoid opaque multi-step shell chains; do not use `set -e`, `exec`, or `exit` to conceal/bundle failures. Verify command paths, capitalization, options, branch names, and tool versions. Never force-push shared history.
- Review the final diff, status, generated files, and test results before reporting.

## 8. Keep AGENTS.md current as the project evolves
- Treat this file as a living set of operational instructions, not a one-time policy snapshot. When work reveals a durable project-specific rule, corrected path or command, new build/test entry point, changed dependency/upstream relationship, emulator limitation, hardware constraint, recurring failure, security boundary, or useful workflow preference, assess whether AGENTS.md should be updated.
- Update the narrowest applicable AGENTS.md in the same workstream/session once the change is verified. Put subtree-specific rules in the relevant nested file; put repository-wide rules at the root. Do not duplicate a rule across files when inheritance already covers it.
- Keep instructions evidence-based and actionable. Prefer a concise rule and a pointer to the authoritative design/procedure document over copying large explanations or volatile status into AGENTS.md.
- Remove or revise obsolete, contradicted, overly broad, or disproven instructions when new evidence supersedes them. Check the rest of the file and relevant nested guidance for conflicts before editing.
- Do not add one-off task notes, guesses, personal commentary, or temporary debugging steps. Record transient findings in progress/handoff docs instead.
- Verify referenced files, commands, workflow names, branch names, and dependency versions against the current tree before recording them. At the end of substantial work, include any AGENTS.md maintenance in the diff review and handoff/progress note.

## Project-specific rules

- Product installer entry point: use `python scripts/install_product.py --profile studio|client|combined`; the existing double-click launchers default to `studio` and pass through `--profile`. Keep the client runtime target map in `scripts/install_client.py` synchronized with `plugins/godot-client/get_godot.py` (including Linux `armv7l` → official `linux.arm32` asset); the installer must reject unsupported OS/architectures. `plugins/godot-client/open.py` must enforce the project minimum Godot version (currently 4.7), reject an explicitly configured older binary, and use the SHA-512-verified pinned downloader when a cached or PATH runtime is too old. `tests/test_client_install_profiles.py` runs through the existing pytest workflow. Source-checkout profiles are not native `.deb`, AUR, MSI/MSIX, DMG or PKG packages.
- Generated Studio form help for long fields must not insert or remove normal-flow content during focus/blur; use a non-layout-affecting overlay so adjacent pointer targets do not move during a click. Keep generated boolean controls as one wrapping label around the native checkbox and visible text, with help icons outside the label; browser tests must exercise both label and native-input pointer paths after focusing and blurring a long-help field. When recording pointer hit targets, call `elementFromPoint()` only when both event client coordinates are finite; `input`/`change` events have no pointer coordinates.

OmniCortex is a cross-platform LLM research/workbench project spanning model analysis, activation tooling, LoRA/GGUF export, serving, routing, and repeatable hardware benchmarks.

- Read `docs/ROADMAP.md`, `docs/STATUS.md`, relevant architecture docs, and the active benchmark/handoff record before changing scope. Keep roadmap, status/progress, and engineer handoff aligned; update them at the end of each work turn when work advances.
- Preserve benchmark provenance: exact model/checkpoint hash, tokenizer, quantization, context length, prompt set, backend, runtime/build commit, hardware, environment, flags, warm-up, preload, and per-run measurements. Distinguish cold start, preload, prompt processing, and generation.
- For resumable benchmarks, resume from an exact session snapshot and verify its identity before continuing. Retain every preload record; account for preload cost only once, and report the weighted aggregate using the actual measured denominators rather than treating each resumed segment as a fresh preload. Make this visible in the report.
- CI benchmark jobs should repeat/resume until each requested bench is complete, upload durable session/results artifacts, and make incomplete/failed runs explicit. Never mark a partial bench complete or silently discard failed attempts. Keep a lightweight CI regression lane distinct from long hardware performance runs.
- Use CPU or mock backends for deterministic correctness tests, then verify GPU-specific behavior on the actual supported backend and hardware. Do not claim MI50/gfx906 support from build success alone; consult `docs/COMPATIBILITY.md` and hardware-specific status.
- For HIP builds through `scripts/build_llama_tools.sh`, explicitly select the host HIP compiler with `HIPCXX` and preserve `HIP_PATH`/`ROCM_PATH`, ROCm `PATH`, and library paths through both CMake configuration and compilation. Keep the host executable architecture distinct from the GPU code target (for example, AArch64 host binaries targeting `gfx906`).
- For MI50/HIP qualification, build `test-backend-ops` with `scripts/build_llama_tools.sh --backend-ops` and run `mi50-arm/scripts/gpu-parity.sh` against `ROCm0` before model inference. A listed GPU or successful HIP build alone does not establish numeric correctness.
- For AMD GPUs in Proxmox LXC, keep amdgpu/KFD and the kernel-specific non-coherent PCIe fixes on the host; pass only existing device nodes and mount the host-native ROCm user space read-only. Never recommend VFIO when PCIe coherency is false or unknown. Test the generated plan and container runtime checks with simulated fixtures, but label physical Proxmox/MI50 execution separately.
- A Proxmox HIP plan requires an AMD GPU bound to `amdgpu`, the actual host `/dev/kfd` node, and the actual host `/dev/dri/renderD*` node for that GPU. Sysfs DRM entries alone do not prove that udev created passable device nodes. Reject apply before any `pct` mutation when a prerequisite is absent, and make the in-container ROCm check require both KFD and a render node. DMI board identity does not establish the PCIe aperture: require the actual firmware-mode window (RK3588 Device Tree 1024 MiB or edk2 ACPI 768 MiB) for the VBIOS/BAR check.
- Compare A/B performance with controlled order, fresh processes, repeated trials, recorded effective settings, and spread/noise. A microbenchmark win is not a model-level win until verified on the whole workload. Preserve answer/output fidelity when evaluating performance flags.

## Upstream/dependency scope

This project integrates llama.cpp, H-Neurons-derived methods, serving engines, model/tokenizer sources, and model formats. Track exact upstream refs; distinguish upstream capabilities from local adaptations.
- For integrations that call third-party model loaders, treat `trust_remote_code=True` as code execution in the host process. Require an explicit default-deny operator opt-in at every execution entry point (CLI and Studio/job wrappers); a helper CLI's opt-in does not protect another wrapper that launches the same upstream code. A dedicated venv is not a sandbox. In the pinned LittleBit integration, training, evaluation, next-token fidelity, paired TestQA, and frozen Truth Probe transfer must retain explicit default-deny opt-ins in every CLI and Studio entry point. The flag is an acknowledgement, not a sandbox. Truth Probe transfer requires operator assertions for probe/reference provenance and held-out data disjointness because existing probe artifacts do not store immutable weights or a training-row fingerprint (see `docs/SECURITY.md`). The training wrapper resolves Hub model IDs to immutable commit snapshots and hashes the local model tree plus the exact prepared tokenized cache before/after training; do not claim that this independently pins the raw C4/Wikitext dataset revision. The read-only LittleBit candidate assessment must reject cross-report provenance mismatches and remain review-only while HF H-Neuron/CETT and cryptographic base/probe provenance are missing (see `docs/LITTLEBIT.md`).

## REA evidence-to-description evaluation

The REA workflow is a controlled evaluation of whether a local model can describe a previously unseen program from static reverse-engineering evidence. Keep this experiment distinct from OmniCortex's general model-serving, H-Neuron, and single-request optimization work whenever working on this experiment.

- Read docs/RE_DESCRIBE.md, scripts/re_describe.py, qa/re/strata-host.jsonl, tests/test_re_describe.py, and the re-describe workflow before changing the experiment.
- Preserve the novelty control: the pinned target must be demonstrably newer than the model release date, and every question must be asked both with and without the REA evidence. Reject target/model date inconsistencies rather than weakening the check.
- Treat REA output as static-analysis evidence, not runtime truth. Preserve the exact target repository/commit, build command, REA version and output, model identifier/release date/quantization, prompt, endpoint, question set, grading patterns, and result artifacts.
- Keep the grader resistant to question leakage: facts already contained in the question must not count as evidence; answers that invent file paths must be reported; partial facts and genuine declines must remain separate outcomes. Do not tune questions or regexes only to improve a score without documenting the methodological change.
- A score is an experimental measurement, not a model capability guarantee. Keep the control and evidence-assisted results together, report failures and made-up file names, and do not treat a low score as a CI failure when the pipeline itself completed correctly.
- The target build must not receive GitHub credentials or model/API secrets. Keep tokens out of build steps and logs, use a pinned target commit, and keep external target fetch/build/analyze/model phases clearly separated.
- The re-describe workflow is intentionally separate from the fast test workflow because it has its own weekly/manual trigger, external target build, model download/serve runtime, and long timeout. Keep ordinary script tests in the existing test workflow; do not duplicate the expensive experiment on every unrelated change.
- Use deterministic fake REA and model endpoints for unit tests. Only the scheduled/dispatch integration job should contact pinned external inputs; retain reports as evidence and do not claim repeatability across different models or quantizations without matched runs.

## Persistent-session and batched-serving benchmark guidance

The persistent-session workload is implemented in `scripts/session_bench.py` and described by `docs/SESSION_BENCH.md`; its active qualification handoff is `docs/SESSION_BENCH_HANDOFF.md`. Keep this work separate from the single-request parameter search in `engine_optimizer.py`.

- Keep the session benchmark as a fixed-workload, long-lived-server experiment. Preserve pinned session-to-slot assignment, server-rendered chat templates, request/token accounting, cache counters, and output-token identity. Do not merge its results into single-request optimizer scores.
- Exact checkpoint resume requires the server's slot-save path and save/restore endpoints. Verify the actual binary's flags and live endpoint behavior before starting; fail closed when unsupported. Do not silently downgrade snapshot mode to transcript replay. Label legacy transcript replay as degraded and preserve snapshot mode in run identity.
- Treat the fake server as protocol/state-machine test infrastructure only. It cannot prove llama.cpp KV-cache serialization, restoration correctness, draft/speculative state, or cross-session isolation. Run the pinned real-server integration against the exact binary/commit and verify each session's slot identity and restored token counts.
- A passing pinned mx CPU snapshot test proves the CPU backend's real slot serialization/restore path only; it is not evidence of gfx906/HIP support. An MI50 qualification must find the named MI50 in `llama-server --list-devices`, confirm nonzero model layers were actually offloaded in both uninterrupted and resumed server logs, and record the exact binary, model, workload and HIP toolchain provenance.
- When `OC_MX_EXPECT_GPU=1`, the pinned mx integration must never skip: require the pinned checkout, executable server and converter, positive `OC_MX_TEST_NGL`, an expected device name, a writable `OC_MX_QUALIFICATION_REPORT` path, and successful `hipconfig --version` and `hipcc --version` output. A missing prerequisite or provenance field is a failure. The optional CPU lane remains separate and may skip when its local pinned build is not configured. Parse `OC_MX_EXPECT_GPU` strictly (`0` for optional CPU mode, `1` for the required GPU gate); reject empty or other values instead of silently falling back to CPU mode. Require `OC_MX_LLAMA_SERVER` to resolve to that checkout's `build/bin/llama-server`; checking a Git revision while executing an unrelated binary is not valid provenance.
- Retain a durable event ledger for every preload, request, checkpoint save, restore, interruption, and retry. Count preload cost only once for a retained session; report inference-only and end-to-end timings separately. Aggregate resumed slices using the actual measured numerators and denominators (weighted pooling), not an unweighted average of segment averages.
- The `scripts/session_bench.py report` subcommand must verify each manifest's `identity_sha256` against its canonical `identity` object and pool only matching benchmark identities. Deduplicate imported records by run-scoped event identity; preserve distinct physical preload/restore attempts and request retry attempts; reject conflicting duplicate records. Count auxiliary traffic separately from scored requests. Use pooled token/time totals for throughput and raw request observations for means/medians—never average previously aggregated segment summaries.
- Resumed CI must run bounded slices repeatedly until each requested benchmark is complete or an explicit retry/failure limit is reached. Persist the exact snapshot and ledger artifacts between slices; never mark partial work complete or silently discard a failed attempt.
- Keep correctness, session isolation, output parity, per-session latency/fairness, first-request regression, memory headroom, and aggregate throughput visible as separate acceptance dimensions. An aggregate decode-rate gain alone is not an acceptance result. When using `--require-semantic-checks`, require at least one nonempty semantic assertion for each session; missing coverage or a failed assertion is a failure, not a pass.
- Integrate tests into the existing `.github/workflows/tests.yml` and its current job structure where practical. Keep long hardware performance lanes separate from deterministic fake-server regression tests.
