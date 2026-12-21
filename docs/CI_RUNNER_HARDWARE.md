# Model-run hardware provenance

Every model execution record must identify the runner that actually executed it. This applies to inference, serving, training/fine-tuning, conversion that loads model weights, and model evaluation/benchmarking. A model's name, a workflow's `runs-on` label, or a generic “CPU”/“GPU” note is not a substitute for an observed runner snapshot.

## Standard capture

Use the shared inventory utility immediately before loading the model or starting its server:

```bash
python scripts/runner_hardware.py --workspace "$GITHUB_WORKSPACE" --output runs/runner-hardware.json
```

For a local run, omit `GITHUB_WORKSPACE` and use the directory containing the run's artifacts:

```bash
python scripts/runner_hardware.py --workspace "$PWD" --output runs/runner-hardware.json
```

The command writes both:

- `runner-hardware.json`: machine-readable snapshot with schema `omnicortex.runner-hardware/1`;
- `runner-hardware.md`: compact human-readable summary, also appended to `GITHUB_STEP_SUMMARY` in GitHub Actions.

The capture should happen after the runner setup and required framework packages are installed, but before model initialization. It is a point-in-time snapshot; it does not continuously monitor temperature, clocks, utilization, power or thermal throttling during the run.

## What is recorded

The JSON records the GitHub workflow/job/run identity when available, including the actual runner variables
`RUNNER_NAME`, `RUNNER_OS`, and `RUNNER_ARCH`; OS, kernel and host architecture; CPU model/vendor, logical processors, physical-core topology when the OS exposes it, feature flags, frequency governor and reported maximum frequency; total and available RAM, swap; Linux cgroup CPU/memory limits and process CPU affinity; workspace storage capacity/free space; GPU/accelerator inventory and driver details from `nvidia-smi`, `rocm-smi`, `xpu-smi`, `lspci` or the platform-native inventory command; framework-visible CUDA/HIP/XPU devices and memory where PyTorch is importable; Python and relevant model-runtime package versions; and `llama-server --version` when it is on `PATH`.

The utility intentionally does not dump the process environment, credentials, GPU UUIDs or hostnames. Optional inventory commands may not exist or may lack permission. Their unavailable/error status is represented in JSON; missing vendor tooling must not be described as proof that no accelerator exists. The framework-level probe is separately recorded so driver visibility is not confused with framework usability.

## Artifact and manifest rules

- Put the JSON and Markdown record in the same run artifact directory as the model output and logs.
- If the hardware record is stored separately, the model-run manifest/log must reference its exact filename, schema, UTC capture time and SHA-256.
- Where a persistent server/test log exists, include the human-readable Markdown summary in the same run bundle; GitHub Actions also appends it to the job summary.
- Record the model/checkpoint hash, tokenizer/data revision, runner record reference, runtime/library versions, and run configuration together.
- Capture each matrix job independently. Different jobs may be scheduled on different runner instances even when their `runs-on` labels match.
- Keep the inventory if the model run fails, times out, is cancelled after starting, or produces no usable output. The failed run's hardware is still part of the evidence.
- For retries or resumed jobs, retain a new capture for the new attempt; do not overwrite the original run's record.

## Current CI integration

- `.github/workflows/tests.yml`: model-backed CPU emotion integration, published LittleBit HF checkpoint loading/generation, dense Qwen3 GGUF import and Qwen3 Q6_K llama.cpp inference each capture runner hardware; report JSON binds the inventory hash/schema/timestamp and artifacts retain the JSON/Markdown.
- `.github/workflows/swebench-lite-pilot.yml`: each reasoning-mode matrix job writes the runner snapshot into its prediction artifact and binds its SHA-256/schema/timestamp into the prediction manifest.
- `.github/workflows/littlebit-client-e2e.yml`: the shared pinned Q1_0 model served through Studio for CLI, browser, Godot and Kivy client smoke tests is preceded by a runner capture; the manifest binds its SHA-256/schema/timestamp and the artifact retains the runner JSON/Markdown, server version, model hash and per-client reports.
- `.github/workflows/re-describe.yml`: the runner snapshot is part of the immutable provenance JSON and model-run artifact.
- `.github/workflows/llama-compat.yml`: `manifest.json` records the test outcome, exact llama.cpp commit/server hash, and runner inventory filename/schema/capture time/SHA-256; both runner snapshots and the manifest are retained with the job evidence.

Model-asset download/cache jobs and pure binary packaging/build jobs do not execute models, so they do not need a model-run record. Emulator UI jobs using a fake model endpoint are also not model execution.

## Interpretation limits

A CI snapshot describes the resources visible to that job at capture time. A hosted CPU runner with no visible GPU does not qualify CUDA, ROCm, KFD, Vulkan or physical accelerator behavior. A device reported by `lspci` or a vendor tool does not prove a framework can use it. The report must be considered alongside the model/runtime test and any physical hardware qualification; it does not replace either.

## Regression coverage

`tests/test_runner_hardware.py` covers CPU inventory parsing, missing optional tools, resource-limit capture, JSON serialization and summary output. It also checks that each current model-run workflow retains a hardware record and that model-run reports/manifests bind the inventory. Extend that guard whenever a new model-execution workflow or job is added.

## Hosted-runner summary labels

GitHub Actions exposes the allocated runner identity through `RUNNER_NAME`,
`RUNNER_OS`, and `RUNNER_ARCH`; these are not named `GITHUB_RUNNER_*`.
The Markdown summary prefers those actual variables and labels a hosted runner
as `GitHub-hosted runner` if the name is unavailable. It must not call a
known hosted environment `local-runner`. The JSON remains authoritative and
retains the full observed runner environment. Regression coverage is in
`tests/test_runner_hardware.py`.
