# mx-llama.cpp: a llama.cpp fork for the MI50

[mx-llama.cpp](https://github.com/mxxm-t/mx-llama.cpp) is a llama.cpp fork tuned for AMD's gfx906 (Instinct MI50
and MI60, Radeon VII):
- weights repacked for gfx906;
- tensor parallelism across several GPUs (`-sm tensor -tps N`);
- its own AllReduce between GPUs, which writes directly to the peer GPUs' memory.

OmniCortex builds and serves it like llama.cpp itself. cett-dump and the server activations patch build into it
unchanged, so the H-neuron checks and the truth probe work with it.

## Build

The hardware profile `amd-gfx906-mx` (Setup → Hardware support profiles) does this for you:

```bash
python scripts/hw_profiles.py plan --id amd-gfx906-mx     # shows the command
python scripts/hw_profiles.py apply --id amd-gfx906-mx
```

For an isolated qualification checkout, use the equivalent command below. The built-in profile defaults to
`~/mx-llama.cpp`; the explicit `--dir` here preserves any existing checkout:

```bash
scripts/build_llama_tools.sh --backend hip --repo https://github.com/mxxm-t/mx-llama.cpp \
    --ref 557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08 --dir "$HOME/mx-llama.cpp-qualified" \
    --portable --backend-ops --cmake "-DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF" -j 2
```

- **Separate checkout:** the example uses `$HOME/mx-llama.cpp-qualified`, so it does not overwrite an existing
  `~/mx-llama.cpp` or `~/llama.cpp`. `build_llama_tools.sh` refuses to build one repository inside a clone of
  another repository, or the reverse.
- **Pinned source:** the command uses mx commit
  `557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`, the revision used by the session-snapshot CPU integration. Keep
  this pin until a replacement has passed the same compatibility and hardware gates. The built-in
  `amd-gfx906-mx` profile carries this same `llama.ref` ([HARDWARE_PROFILES.md](HARDWARE_PROFILES.md)).
- **GPU target vs host architecture:** `gfx906` selects the MI50's GPU code objects; it does not require an ARM
  host. A native x86_64 build produces x86_64 server/tool binaries, while a native AArch64 build produces
  AArch64 binaries. For this Orange Pi test system, build natively on the board (or use a separately qualified
  AArch64 cross-build); an x86_64 executable will not run on the Orange Pi. The same gfx906 GPU target can be
  used from a supported x86_64 ROCm host.
- **ROCm toolchain:** gfx906 needs a ROCm/rocBLAS installation that actually contains gfx906 kernels. The mx
  documentation marks gfx906 deprecated in ROCm 7.x; do not assume a generic ROCm 7 installation contains the
  required kernels. On AArch64, [mi50-arm](https://github.com/HelaFaye/mi50-arm) provides a native ROCm 6.3.3
  source-build path, including the required ROCR/CLR AArch64 compatibility patches. Source
  `~/mi50-arm/scripts/rocm-env.sh` on the Orange Pi before building; it also sets
  `HSA_USERPTR_FOR_PAGED_MEM=0` for the RK3588 non-coherent PCIe host.
- **Initial build flags:** keep HIP graphs enabled and RCCL disabled for the single-MI50 build. RCCL is for
  collective/multi-GPU use and is not needed for this qualification. Do not set
  `HSA_FORCE_FINE_GRAIN_PCIE=1` on the RK3588.
- **HIP compiler selection:** the shared builder uses `hipconfig -l/clang` when available, otherwise
  `$ROCM_PATH/llvm/bin/clang`, unless `HIPCXX` is explicitly set. It exports `HIPCXX`, `HIP_PATH`,
  `ROCM_PATH`, and the ROCm executable/library paths throughout CMake configuration and compilation.

### Orange Pi preflight and build

Run these on the Orange Pi in the active `mi50-arm` and OmniCortex checkouts. The diagnostic is read-only:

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

Expected host architecture is `aarch64`; the device agent should expose `gfx906`. If `hipcc` or `rocminfo`
is missing, stop before building and resolve the ROCm prerequisite. Use
[mi50-arm's hardware test plan](https://github.com/HelaFaye/mi50-arm/blob/claude/wonderful-mendel-d4h4r7/docs/HARDWARE-TESTS.md)
to diagnose a missing device, BAR, KFD or kernel issue before attributing it to mx-llama.cpp.

Before compiling the larger mx checkout, verify that HIP actually executes on the MI50:

```bash
hipcc --offload-arch=gfx906 "$HOME/mi50-arm/tests/hip-smoke.hip" -o /tmp/mi50-hip-smoke
/tmp/mi50-hip-smoke
```

**Pass:** the device line identifies the MI50 as `gfx906`, followed by
`PASS: 1048576 values round-tripped through the GPU`. Compile-only success is not sufficient. Stop and
diagnose the kernel/coherency path if the executable faults, hangs, or reports a mismatch.

Then, from the OmniCortex checkout, with the ROCm environment still sourced:

```bash
cd /path/to/OmniCortex
bash scripts/build_llama_tools.sh --backend hip \
  --repo https://github.com/mxxm-t/mx-llama.cpp \
  --ref 557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08 \
  --dir "$HOME/mx-llama.cpp-qualified" \
  --portable \
  --backend-ops \
  --cmake "-DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF" -j 2
```

Before GPU execution, verify the source and host binary:

```bash
git -C "$HOME/mx-llama.cpp-qualified" rev-parse HEAD
file "$HOME/mx-llama.cpp-qualified/build/bin/llama-server"
"$HOME/mx-llama.cpp-qualified/build/bin/llama-server" --list-devices
```

The first command must print the pinned SHA; on the Orange Pi, `file` must identify an AArch64 ELF. Device
enumeration must include the MI50 before a GPU-qualified run. The build includes `test-backend-ops` through
`--backend-ops`, so run the same GPU-vs-CPU checks used by `mi50-arm`:

```bash
LLAMA_BIN="$HOME/mx-llama.cpp-qualified/build/bin" "$HOME/mi50-arm/scripts/gpu-parity.sh" -b ROCm0
```

**Pass:** the selected ROCm backend matches CPU for every operation in the parity harness. Do not start model
inference or accept benchmark results after any failed or missing GPU parity check.


Point Studio at the build in `env.local.sh`:

```bash
export OC_LLAMA="$HOME/mx-llama.cpp"
export OC_CETT="$HOME/mx-llama.cpp/build/bin/llama-cett-dump"
export OC_LLAMA_SERVER="$HOME/mx-llama.cpp/build/bin/llama-server"
```

## Settings

All of these are in a model's settings in Studio:

| Setting | Value | Why |
|---|---|---|
| **Loading mode** | `dio` | Loading with mmap hangs with this fork; direct I/O doesn't |
| **Split** | `tensor` | each layer split across the GPUs (several GPUs only) |
| **Tensor parallel GPUs** (`-tps`) | `0`, or a number that divides the GPU count | `0` puts every GPU in one group; `2` with four GPUs makes two groups of two, run as two pipeline stages |
| Environment `GGML_ENABLE_CUSTOM_AR` | `0` at first | turns off the fork's peer-write AllReduce until you've checked peer-to-peer access works on this host |

- Studio refuses **Tensor parallel GPUs** without split mode `tensor`.
- A llama-server without `-tps` (llama.cpp itself) leaves that setting out, with a note, instead of failing to start.

**Never set `HSA_FORCE_FINE_GRAIN_PCIE=1`** on a host without cache-coherent PCIe, such as an RK3588 board.

## Check it before trusting it

A fork's kernels differ from llama.cpp's. Before relying on its answers:
1. Run llama.cpp's `test-backend-ops` from the fork's build, which compares every GPU operation with the CPU.
   mi50-arm's `scripts/gpu-parity.sh` wraps it and catches the case where no GPU was found.
2. Compare a few greedy answers with llama.cpp itself on the same GGUF.

## Persistent sessions and batched decode

Use [SESSION_BENCH.md](SESSION_BENCH.md) to qualify session retention and two-slot decode against the
installed `llama-server`:

```bash
python scripts/session_bench.py run --model ~/models/model.gguf --out runs/session/switch \
    --scenario switch --slots 2 --ctx 8192 --cache-ram-mib 0 \
    --cache-idle-slots off --aux-every 0 --require-semantic-checks
```

The harness starts one local server for the full run, pins each conversation to a slot, and checks
`/apply-template`, `/completion`, and `/slots`. The default qualification mode disables the shared RAM-backed
cross-slot prompt cache and idle-slot snapshots, but keeps same-slot request-level KV reuse enabled. This is
intentional: upstream [issue #27148](https://github.com/ggml-org/llama.cpp/issues/27148) documents unrelated
conversation state entering other slots under some multi-slot cache configurations. The harness records prompt-
cache reuse (`cache_n`), newly processed
prompt tokens (`prompt_n`), TTFT, decode timing, token IDs, and slot occupancy. Its two-slot results must
be compared with solo A/B/A runs; aggregate throughput alone is not an acceptance criterion.

This is a benchmark harness, not a fork modification. It does not prove that the MI50 build retains sessions
or benefits from continuous batching: that still requires running the qualification workload on the target
binary and hardware.

### Pinned session snapshot qualification (2026-12-02)

The pinned fork's real slot save/restore path passed the CPU-backend process-restart integration in
[PR #12 CI run 46979277205](https://github.com/HelaFaye/OmniCortex/actions/runs/46979277205), was re-run (7 tests) in
[CI run 46980846853](https://github.com/HelaFaye/OmniCortex/actions/runs/46980846853), and passed 11 tests including the new GPU-switch and source/binary provenance guards in exact-head
[CI run 46986553062](https://github.com/HelaFaye/OmniCortex/actions/runs/46986553062). That run uploaded a fresh 865-byte CPU qualification report; the detailed report values below remain explicitly sourced from the inspected 469792 artifact. Source commit: `557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`.
The sanitized artifact `mx-session-snapshot-46979277205` (865 bytes; SHA-256 `01aea98d37bb5d9fd99807e754d54b92df5dbb252ff35962a258565f521cd135`) records server SHA-256
`1b88fc7b6d6946e0cc407ebf8a2c28a223895000703c011f4d3b8ae451d45af0`, generated fixture-model SHA-256
`adf392234e26903221cc0253d7fe83cd06efbc75a903d00fa16cb1916230ff0f`, and workload SHA-256
`1b17ec20a9bda841aed19b4a14c6aee64e8b0b32ad485a9bf15562a0510724d3`. The server reports `1.0.0-dev (build 1, commit 557a606)`, GNU 13.3.0, on a hosted x86_64 Linux CPU runner; HIP and GPU fields are null.

The test ran two sessions in separate pinned slots, saved all eight turns, restarted the server between single-request
slices, restored six previously committed turn snapshots, and compared all eight resumed greedy token streams with
the uninterrupted control. Result: **8/8 token parity; 8 committed snapshots; 6/6 exact restores; 0 restore failures;
`amber` remained in slot 0 and `cobalt` in slot 1**. The server was CPU-only (`--ngl 0`); this validates the
fork's real CPU save/restore API, not HIP or MI50 behavior.

GPU-mode testing is fail-closed: `OC_MX_EXPECT_GPU` accepts only `0` (optional CPU mode) or `1` (required GPU mode); empty or malformed values fail configuration. `OC_MX_LLAMA_SERVER` must resolve to `$OC_MX_LLAMA/build/bin/llama-server`, so the executed binary belongs to the revision-checked checkout. When `OC_MX_EXPECT_GPU=1`, the integration is not skipped if build inputs are absent. It requires positive `OC_MX_TEST_NGL`, an expected device name, a writable `OC_MX_QUALIFICATION_REPORT`, and successful `hipconfig --version` and `hipcc --version` capture before running. It then requires the named device from `llama-server --list-devices` and nonzero layer offload in both uninterrupted and resumed server logs. The optional CPU integration remains independently skippable when its local build is not configured.

#### MI50/HIP follow-up

The same integration test can be run against a HIP-built server. Build the pinned fork on the MI50 host with the
host's supported ROCm toolchain, then run the GPU-qualified test. The test requires both a device-list match and
a positive GPU layer-offload entry in the actual server log.

```bash
bash scripts/build_llama_tools.sh --backend hip \
  --repo https://github.com/mxxm-t/mx-llama.cpp \
  --ref 557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08 \
  --dir "$HOME/mx-llama.cpp" --portable \
  --cmake "-DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF -DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF" -j 2

export GGML_ENABLE_CUSTOM_AR=0
export OC_MX_LLAMA="$HOME/mx-llama.cpp"
export OC_MX_LLAMA_SERVER="$OC_MX_LLAMA/build/bin/llama-server"
export OC_MX_TEST_NGL=99
export OC_MX_EXPECT_GPU=1
export OC_MX_EXPECT_GPU_DEVICE=MI50
export OC_MX_QUALIFICATION_REPORT=artifacts/mi50-session-snapshot-result.json
python -m pytest -q -p no:cacheprovider -rs tests/test_session_bench_mx_integration.py
```

Do not report MI50 qualification from a CPU build, a successful HIP compile, or `--list-devices` alone. The test must
confirm actual layer offload, restore correctness, session-slot isolation and token parity on the physical card.

## What has been checked

| Check | Result |
|---|---|
| cett-dump and the server activations patch build into the fork (`cdc81da`, CPU backend) | builds, no errors |
| `tests/test_llamacpp_integration.py` with the fork's binaries: cett-dump, `--by-weight`, the extraction pipeline and live server activations against PyTorch | 5 passed; the 2 Docker tests were skipped |
| Pinned mx slot snapshot save/restart/restore (`tests/test_session_bench_mx_integration.py`, source `557a6068`) | CPU backend CI: latest run 46986553062 passed 11 integration/regression tests; detailed inspected 469792 report records 8/8 uninterrupted/resumed token parity, 8 snapshots, 6 exact restores, 0 failures and stable two-session slots; GPU offload and MI50 remain unverified |
| The fork's `llama-server` has `-sm tensor`, `-tps` and `-lm dio` | yes |
| The HIP build and physical MI50 execution | not yet verified; the CPU snapshot integration passed, but it used `--ngl 0`; run the GPU-qualified command above on gfx906 |
