# Coding-model SWE-bench Lite handoff: Qwen2.5-Coder-7B-Instruct

**Status:** model selected; reproducible, hardware-gated runbook prepared. No model inference or MI50 qualification has been performed from this branch.  
**Repository:** `HelaFaye/OmniCortex`  
**Documentation branch:** `bench/qwen25-coder7b-swebench-handoff-20261221`  
**Base commit:** `ff50b65f4863fab1c84b8a1562725abf6de6c4b2`  
**Scope:** first five pinned SWE-bench Lite BM25 test rows, prediction-only screening. This is not an official SWE-bench score.

## Candidate selection

Use the official **Qwen2.5-Coder-7B-Instruct** dense model. It is code-specialized and is a practical fit target for a 32 GB MI50, subject to actual host/GPU memory measurement and the existing gfx906 qualification gates. The exact GGUF repository revision below publishes three variants of the same model. All model files, including the tokenizer/chat template metadata embedded in GGUF, must come from that one immutable revision.

Do **not** use Qwen2.5-Coder-3B-Instruct as a substitute in this experiment: its model release uses Qwen's research-only license terms rather than the Apache-2.0 grant used by the selected 7B model. Do not infer that model sizes under a shared family name have identical licensing.

### Immutable model inputs

| Comparison order | Tensor precision | Repository / revision | File | Published size | SHA-256 |
|---|---|---|---|---:|---|
| 1 | FP16, unquantized reference | [`Qwen/Qwen2.5-Coder-7B-Instruct-GGUF@13fb94bfda8c8cf22497dc57b78f391a9acb426a`](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/tree/13fb94bfda8c8cf22497dc57b78f391a9acb426a) | [`qwen2.5-coder-7b-instruct-fp16.gguf`](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/blob/13fb94bfda8c8cf22497dc57b78f391a9acb426a/qwen2.5-coder-7b-instruct-fp16.gguf) | 15.2 GB | `688cb5d19a53f91843be63eacca134c3d7dfe9364c4263c67bbeb8c56bd16554` |
| 2 | Q8_0 | same repository and revision | [`qwen2.5-coder-7b-instruct-q8_0.gguf`](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/blob/13fb94bfda8c8cf22497dc57b78f391a9acb426a/qwen2.5-coder-7b-instruct-q8_0.gguf) | 8.1 GB | `b36a4e1c3ddf2ba6fd5501b926128e5fc6430881caaff07e9629bd18f06f685f` |
| 3 | Q4_K_M | same repository and revision | [`qwen2.5-coder-7b-instruct-q4_k_m.gguf`](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/blob/13fb94bfda8c8cf22497dc57b78f391a9acb426a/qwen2.5-coder-7b-instruct-q4_k_m.gguf) | 4.68 GB | `509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c` |

The original reference is **FP16**, not BF16. Q8_0 remains a quantized variant and must never be labelled full precision. Preserve the [upstream model card](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct-GGUF/tree/13fb94bfda8c8cf22497dc57b78f391a9acb426a) and `LICENSE` from the same immutable revision alongside the downloaded weights. The selected model is Apache-2.0; retain its license and provenance with every exported benchmark bundle.

The three reported model files total about 28 GB decimal before dataset, build tree, logs and free-space margin. Check actual free disk before downloading; do not assume an arbitrary mount has enough room.

## Benchmark design

### Stage A — controlled five-task screen

- Dataset: `princeton-nlp/SWE-bench_Lite_bm25_13K`, test parquet at revision `8d4bee9605fd8d72f14373a7f64d070c92f575c8`.
- Test parquet SHA-256: `6089b58194f0298428bee5d2e707f47c6a4865ecc42cae557d5ea20e5c6d8cde`.
- Selection: first five rows in that exact parquet; preserve and compare the ordered `instance_id` values in all three model arms.
- Context: 32,768 tokens.
- Completion cap: 4,096 tokens.
- Sampling: temperature 0.7, top-p 0.8, top-k 20, repetition penalty 1.1, seed 42.
- Single request slot; same pinned server build, GPU backend, host CPU affinity, context, prompt text, tokenizer, chat template and generation settings for every arm.
- One inference mode only. Do not add a reasoning-on/off matrix: this model's standard coder chat template is evaluated in its normal instruct mode.
- Execute the models **sequentially**, never concurrently; only one 7B model is resident at a time.
- Order is FP16 reference → Q8_0 → Q4_K_M. If FP16 cannot load, record the failure and stop the comparison until the failure is understood. Do not silently substitute Q8_0 as the reference.

Five tasks are a low-cost diagnostic, not a representative accuracy estimate. A valid unified diff and a clean static checker are not correctness. Inspect candidate patches against the relevant source and regression tests; retain the raw model responses, patch extraction diagnostics and all negative results. Do not report a resolved-task count at this stage.

### Stage B — only after Stage A produces useful, reviewable patches

Expand the identical three-arm comparison to a larger, predeclared task set (for example 30 tasks) using a new run ID and manifest. Only after that diagnostic supports further spend should a full 300-task SWE-bench Lite prediction set and official Docker resolution evaluation be planned.

The official resolver is a separate gate. Use an appropriately provisioned x86-64 evaluator with the SWE-bench Docker requirements and sufficient free disk (the official guidance recommends at least 120 GB). Do not try to infer resolution from patch syntax, target-file overlap, a successful model request, or the five-task subset.

## Required MI50/gfx906 gates before model inference

Use the existing `docs/MX_LLAMA.md` procedure. Do not relax these checks for this benchmark.

1. On the Orange Pi / RK3588 host, run the read-only MI50 inventory and source the established ROCm environment:
   ```bash
   cd "$HOME/mi50-arm"
   sudo ./scripts/check-mi50.sh
   . ./scripts/rocm-env.sh
   uname -m
   command -v hipcc
   hipcc --version
   hipconfig --version
   rocminfo | grep -E 'Name:.*gfx906|Marketing'
   ```
   Require an AArch64 host and an actual gfx906 GPU agent. Preserve `HSA_USERPTR_FOR_PAGED_MEM=0` for the RK3588 non-coherent PCIe host. Never set `HSA_FORCE_FINE_GRAIN_PCIE=1` here; do not use a spoofed `HSA_OVERRIDE_GFX_VERSION` to pass inventory.
2. Execute the physical GPU smoke before compiling or inferring:
   ```bash
   hipcc --offload-arch=gfx906 "$HOME/mi50-arm/tests/hip-smoke.hip" -o /tmp/mi50-hip-smoke
   /tmp/mi50-hip-smoke
   ```
   Require the MI50/gfx906 identity and `PASS: 1048576 values round-tripped through the GPU`.
3. Build the pinned mx-llama.cpp source in a **separate checkout**, retaining the active `~/mx-llama.cpp` / `~/llama.cpp` directories:
   ```bash
   # Adjust this path if the OmniCortex checkout is not at ~/OmniCortex.
   export OMNICORTEX_DIR="$HOME/OmniCortex"
   cd "$OMNICORTEX_DIR"
   bash scripts/build_llama_tools.sh --backend hip \
     --repo https://github.com/mxxm-t/mx-llama.cpp \
     --ref 557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08 \
     --dir "$HOME/mx-llama.cpp-qualified" \
     --portable --backend-ops \
     --cmake "-DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF" -j 2
   ```
4. Verify the exact mx source SHA, AArch64 executable and actual device enumeration. Then run CPU/GPU backend parity:
   ```bash
   git -C "$HOME/mx-llama.cpp-qualified" rev-parse HEAD
   file "$HOME/mx-llama.cpp-qualified/build/bin/llama-server"
   "$HOME/mx-llama.cpp-qualified/build/bin/llama-server" --list-devices
   LLAMA_BIN="$HOME/mx-llama.cpp-qualified/build/bin" \
     "$HOME/mi50-arm/scripts/gpu-parity.sh" -b ROCm0
   ```
   Require the exact pinned SHA, an AArch64 ELF, visible MI50 and a clean parity pass for every tested backend operation. If any prerequisite is missing, stop before model inference. A HIP build alone is not hardware qualification.

## Model and dataset acquisition

Run on the target after the preflight succeeds. The following uses the immutable HF revision, stores actual bytes outside the Git checkout, verifies each model file and the dataset, and retains upstream provenance. Install the Hub client if needed with `python -m pip install "huggingface_hub>=1.2.0,<2.0"`.

```bash
export MODEL_REPO="Qwen/Qwen2.5-Coder-7B-Instruct-GGUF"
export MODEL_REV="13fb94bfda8c8cf22497dc57b78f391a9acb426a"
export SWE_DATASET_REV="8d4bee9605fd8d72f14373a7f64d070c92f575c8"
export RUN_DIR="$HOME/runs/swebench-qwen25-coder7b-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$RUN_DIR/models" "$RUN_DIR/licenses" "$RUN_DIR/predictions" "$RUN_DIR/logs" "$RUN_DIR/hardware"

python - <<'PY'
import os
import shutil
from pathlib import Path
from huggingface_hub import hf_hub_download

repo = os.environ["MODEL_REPO"]
rev = os.environ["MODEL_REV"]
root = Path(os.environ["RUN_DIR"])
files = {
    "qwen2.5-coder-7b-instruct-fp16.gguf": "688cb5d19a53f91843be63eacca134c3d7dfe9364c4263c67bbeb8c56bd16554",
    "qwen2.5-coder-7b-instruct-q8_0.gguf": "b36a4e1c3ddf2ba6fd5501b926128e5fc6430881caaff07e9629bd18f06f685f",
    "qwen2.5-coder-7b-instruct-q4_k_m.gguf": "509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c",
}
for filename in files:
    cached = Path(hf_hub_download(repo_id=repo, filename=filename, revision=rev))
    dest = root / "models" / filename
    shutil.copyfile(cached, dest)
    print(f"{filename}\t{dest.stat().st_size}\t{files[filename]}")

for filename in ("README.md", "LICENSE"):
    cached = Path(hf_hub_download(repo_id=repo, filename=filename, revision=rev))
    shutil.copyfile(cached, root / "licenses" / filename)

dataset = Path(hf_hub_download(
    repo_id="princeton-nlp/SWE-bench_Lite_bm25_13K",
    filename="data/test-00000-of-00001.parquet",
    repo_type="dataset",
    revision=os.environ["SWE_DATASET_REV"],
))
shutil.copyfile(dataset, root / "dataset-test.parquet")
print("dataset", (root / "dataset-test.parquet").stat().st_size,
      "6089b58194f0298428bee5d2e707f47c6a4865ecc42cae557d5ea20e5c6d8cde")
PY

cd "$RUN_DIR"
sha256sum models/*.gguf dataset-test.parquet | tee SHA256SUMS
```

Compare the printed / recorded digests to the table above. Stop on any mismatch. Also record `df -h`, `free -h`, cgroup memory limits and current memory pressure before the first load. The FP16 file is about 14.16 GiB; a 32K FP16 K/V cache for this 28-layer / 4-KV-head architecture is roughly 1.75 GiB before runtime buffers, ROCm allocations, fragmentation and host-side staging. This is a sizing estimate, not an assurance that the RK3588 host or the MI50 can execute the run. Direct-I/O loading avoids the known mmap issue in the pinned mx stack; it does not remove the need to measure host memory and GPU headroom.

## Run each model arm

Set the build paths after the parity gate:

```bash
export OC_LLAMA="$HOME/mx-llama.cpp-qualified"
export OC_LLAMA_SERVER="$OC_LLAMA/build/bin/llama-server"
export LLAMA_SERVER="$OC_LLAMA_SERVER"
export SWE_DATASET_FILE="$RUN_DIR/dataset-test.parquet"

printf 'export OMNICORTEX_DIR=%q\\nexport RUN_DIR=%q\\nexport OC_LLAMA=%q\\nexport OC_LLAMA_SERVER=%q\\nexport LLAMA_SERVER=%q\\nexport SWE_DATASET_FILE=%q\\n' \\
  "$OMNICORTEX_DIR" "$RUN_DIR" "$OC_LLAMA" "$OC_LLAMA_SERVER" "$LLAMA_SERVER" "$SWE_DATASET_FILE" \\
  > "$RUN_DIR/run-env.sh"
chmod 600 "$RUN_DIR/run-env.sh"
printf 'For every new terminal, run: source %q\\n' "$RUN_DIR/run-env.sh"
```

For each arm below, use a fresh terminal (or stop the prior server fully before starting the next one). The setup block below writes a per-run `run-env.sh` containing the exact repository, model-run and server paths. In every fresh terminal, source that file using the exact command it prints. On the RK3588, the A76 cores are 4–7; pin server CPU work to those cores. Capture hardware **immediately before each model server starts**; do not reuse one snapshot for all three loads.

Example for the FP16 arm (repeat the same launch and predict sequence with the other model path and label):

```bash
cd "$OMNICORTEX_DIR"
ARM="fp16"
MODEL="$RUN_DIR/models/qwen2.5-coder-7b-instruct-fp16.gguf"
ARM_DIR="$RUN_DIR/$ARM"
mkdir -p "$ARM_DIR"
python scripts/runner_hardware.py --workspace "$PWD" --output "$ARM_DIR/runner-hardware.json"
"$LLAMA_SERVER" --version > "$ARM_DIR/server-version.txt" 2>&1
taskset -c 4-7 "$LLAMA_SERVER" \
  -m "$MODEL" -c 32768 -t 4 -ngl 99 -lm dio -np 1 \
  --temp 0.7 --top-p 0.8 --top-k 20 --repeat-penalty 1.1 --seed 42 \
  --host 127.0.0.1 --port 8080 \
  > "$ARM_DIR/server.log" 2>&1
```

With the server running, use a second terminal. First run the exact `source ...` command printed when `run-env.sh` was created; this restores the correct checkout, run directory, server path and dataset path. Shell variables do not automatically cross terminals.

```bash
cd "$OMNICORTEX_DIR"
python scripts/benchmarks.py swebench predict \
  --endpoint http://127.0.0.1:8080/v1@qwen25-coder7b-fp16 \
  --dataset "$SWE_DATASET_FILE" --split test --limit 5 \
  --max-tokens 4096 --temperature 0.7 --request-timeout 1800 --stream \
  --out "$RUN_DIR/predictions/fp16.jsonl"
```

Stop the server cleanly before the next model. Repeat using:

| Arm | `MODEL` filename | Endpoint label | Output |
|---|---|---|---|
| FP16 | `qwen2.5-coder-7b-instruct-fp16.gguf` | `qwen25-coder7b-fp16` | `predictions/fp16.jsonl` |
| Q8_0 | `qwen2.5-coder-7b-instruct-q8_0.gguf` | `qwen25-coder7b-q8_0` | `predictions/q8_0.jsonl` |
| Q4_K_M | `qwen2.5-coder-7b-instruct-q4_k_m.gguf` | `qwen25-coder7b-q4_k_m` | `predictions/q4_k_m.jsonl` |

Use the same command flags for every arm. Do not pass the LittleBit-specific `--reasoning on/off` switch. Confirm in the server log that the selected ROCm device is used and the intended layers are actually offloaded; if GPU allocation fails, the process falls back to CPU, or the FP16 arm OOMs, retain that arm's logs and stop rather than silently changing the configuration.

## Required output manifest and review

Retain a `manifest.json` with at least:

- schema and unique run ID, UTC start/end times, git commit of OmniCortex and exact mx-llama.cpp / llama.cpp SHAs;
- model repo, immutable revision, each filename, exact byte count and SHA-256, plus Apache-2.0 license file;
- dataset repo, immutable revision, parquet SHA-256, split, limit, and the exact ordered five `instance_id` values for all three arms;
- context, completion cap, sampling settings, repetition penalty, endpoint model labels, server version, DIO mode, HIP backend, actual offloaded layer count, and exact launch commands;
- one hardware JSON + Markdown pair per arm, with exact filename, schema, UTC capture time and SHA-256;
- each arm's predictions JSONL and server log, request/error counts, visible-response/finish-reason data, non-empty patch counts, structural validity counts, static findings and any interruption.

Before interpreting the comparison, verify all three JSONL files contain exactly the same five instance IDs in the same order. Use the existing `benchmarks.patch_quality_flags()` only as a conservative screen; manually inspect patches and apply promising candidates against the matching benchmark repository base commit with their regression tests. A syntactically valid or statically clean patch is not proof of correctness.

No model-quality conclusion should be promoted from five tasks. If the run shows useful, reviewable patches, expand to a predeclared 30-task sample as a separate run, then determine whether a complete 300-task SWE-bench Lite prediction set and official Docker resolution evaluation are warranted.

## Stop conditions

Stop before inference if the host is not AArch64, the MI50 is not visible as gfx906, the HIP smoke or parity gate fails, the source SHA differs, any model/dataset SHA mismatches, the workspace lacks sufficient measured free space, or the server does not use the intended GPU. Retain the failure logs, runner inventory and exact configuration; do not classify an incomplete run as a completed benchmark.
