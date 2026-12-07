# Engineering handoff: gfx906 inference qualification

**Date:** 2026-12-02  
**Repository:** `HelaFaye/OmniCortex`  
**Working branch:** `claude/determined-ritchie-xlemxv`  
**Roadmap update:** commit `0d433079d759916df8027bb3e57caa9442621e82`  
**Starting source revision:** `c4dae0dd5938e4100d3129f2f1fe24d8428ca83e`

This handoff implements the new **Phase 3A: qualify and optimize gfx906 inference** in
[ROADMAP.md](ROADMAP.md). The task is to establish a defensible, repeatable MI50 inference baseline and then
measure a small number of optimization hypotheses. It is not a request to port another inference engine.

## 1. Decisions and boundaries

OmniCortex already has an `amd-gfx906-mx` hardware profile for
[mx-llama.cpp](https://github.com/mxxm-t/mx-llama.cpp). The profile builds the HIP backend for gfx906, enables
`GGML_HIP_GRAPHS=ON`, and leaves `GGML_ENABLE_CUSTOM_AR=0`. `docs/MX_LLAMA.md` says that the gfx906 GPU path has
not yet been verified on hardware. Preserve that conservative default until the exact host has been qualified.

The reviewed mx-llama.cpp head was
`557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08`. Its current feature documentation already describes gfx906 weight
repacking (including the Q8_0 path credited to iacopPBK), multi-GPU collectives, MTP/recurrent-state optimizations,
and whole-token HIP graph work. Treat that SHA as a reviewed candidate, not as proof that it builds or runs on the
target host. First record the currently installed runtime and build. Then decide whether to reproduce the installed
baseline or test the reviewed SHA as a separate candidate.

Do not:
- replace mx-llama.cpp with Quartz or the retired `iacopPBK/llama.cpp-gfx906` fork;
- copy engine-specific Quartz persistent kernels, DeepSeek/Maya data structures, or Strata's old static rocBLAS table;
- merge large reference branches or their model/runtime code into OmniCortex;
- enable custom peer AllReduce, change HIP coherence settings, or tune clocks/UMC timings during baseline work;
- change quantization, KV precision, sampling, speculation, prompt caching, or model weights inside a performance A/B
  comparison unless that setting is the explicit experimental variable;
- claim a performance win from a failed, incomplete, thermally throttled or non-equivalent run.

The requested Strata branch, `perf/gfx906-pf-rocblas-h16`, is 92 commits behind current Strata main and has no
branch-exclusive commits in the compare result. Its retained documentation is useful, but the historical static
solution table is not the current design and must not be copied as-is.

The review also identified session retention and multi-sequence decode as a separate qualification opportunity. The current Quartz main branch has architecture-state prefix snapshots and chunked prefill, but the inspected code does not establish a multi-session batched-decode implementation. Strata documents both per-slot conversation retention and batched decode; use those as a design/test reference, not as an assumption about mx-llama.cpp.

## CPU-only development gate and deferred MI50 qualification

Routine development and hosted CI are CPU-only until the software, exporter, server integration and test suite are stable. The `tests.yml` pytest and pinned upstream llama.cpp jobs install CPU-only PyTorch and build llama.cpp without HIP. The pinned mx session-snapshot job is explicitly forced to `OC_MX_EXPECT_GPU=0` and `OC_MX_TEST_NGL=0`; it is enabled on the active pinned-llama PR so the real CPU save/restart/restore test runs there. Do not add a hosted job that expects an MI50 or a ROCm device. A skipped optional GPU test is not a qualification result.

Keep the real-device checks below as a later, operator-run acceptance gate. Run them only after CPU CI is green and the target host's ROCm/MI50 preflight is complete. They must not be used to block routine CPU development.

### Later: build and run the gfx906 tests on the MI50 host

Use an isolated checkout/build directory and the reviewed mx commit. First capture the installed ROCm/host state as described in Stage 0; do not upgrade ROCm as part of this test.

```bash
scripts/build_llama_tools.sh --backend hip --backend-ops \
  --repo https://github.com/mxxm-t/mx-llama.cpp \
  --dir "$HOME/mx-llama.cpp-qualified" \
  --ref 557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08 \
  --portable \
  --cmake "-DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF"
```

Before running inference, inspect the built `test-backend-ops --help`, then run its supported ROCm backend selection against the MI50 and CPU reference. Preserve the full output and verify that the test actually enumerated and exercised the GPU; zero discovered GPU devices is a failure, not a pass. Run the repository's `mi50-arm/scripts/gpu-parity.sh` against `ROCm0` where that companion repository/tooling is installed, retaining its report.

The existing session-snapshot integration test has a strict GPU mode. It requires the pinned mx checkout, its own server binary, positive layer offload, a named MI50 device, HIP toolchain version output and a writable qualification report. Run it only on the real MI50 host:

```bash
export OC_MX_LLAMA="$HOME/mx-llama.cpp-qualified"
export OC_MX_LLAMA_SERVER="$OC_MX_LLAMA/build/bin/llama-server"
export OC_MX_EXPECT_GPU=1
export OC_MX_EXPECT_GPU_DEVICE=MI50
export OC_MX_TEST_NGL=99
export OC_MX_QUALIFICATION_REPORT="$PWD/artifacts/mi50-session-snapshot.json"
python -m pytest -q -rs tests/test_session_bench_mx_integration.py
```

This test must pass both uninterrupted and process-restarted snapshot runs, confirm that GPU layers were actually offloaded in both server logs, and compare exact greedy token IDs across the two paths. Retain the JSON report, server logs, build/source identity and host manifest. This is a small functional gate, not a long-context, thermal, throughput or production-readiness qualification; those remain later stages in this handoff.

Do not set `OC_MX_EXPECT_GPU=1` in hosted CI. The normal CPU lane uses `OC_MX_EXPECT_GPU=0` and `OC_MX_TEST_NGL=0` explicitly.

---
## 2. Stage 0 — capture the machine and current baseline

Start on the actual MI50 host. Do not install or upgrade ROCm until the currently working environment is recorded.

Capture, where available:
- GPU model, gfx target, VRAM size/free memory, device index, VBIOS and PCI device identity;
- ROCm runtime, HIP compiler, ROCm/LLVM compiler versions, rocBLAS version, kernel driver and host kernel;
- PCIe link width/speed, NUMA placement, peer-access matrix and whether peer writes and peer reads both work;
- CPU model, online CPUs, cpuset/cgroup limits, RAM, available RAM, swap and relevant memlock limits;
- power cap, clocks, temperatures, fan/cooling state, and accessible corrected/uncorrected RAS/ECC counters;
- active GPU processes and other load on the host.

Use the existing OmniCortex hardware/profile and memory tools first:
```bash
python scripts/hw_profiles.py plan --id amd-gfx906-mx
python scripts/hostcheck.py
python scripts/vram_budget.py --help
```

Use `rocminfo`, `rocm-smi` (or the installed equivalent), `lspci -vv`, and OS CPU/memory information for
details not exposed by those tools. Record missing telemetry as **unavailable**, not as zero errors or zero usage.
Do not infer that a two-card topology or coherent PCIe peer access exists just because multiple GPUs are visible.

Store a sanitized snapshot in the run bundle. Remove hostnames, usernames, private paths, API keys and other
secrets before committing or sharing it. Do not save model weights or multi-gigabyte logs in Git; use the repository's
existing artifact conventions or a separate local run directory.

## 3. Stage 1 — pin and reproduce the engine build

First record the current `OC_LLAMA`, `OC_LLAMA_SERVER`, build directory, source remote/ref/SHA, CMake cache,
compiler and loaded shared libraries. Preserve the existing binary so it can be used as the baseline.

For a separate candidate build, use OmniCortex's existing build script and an isolated clone directory. Do not
build a fork inside another llama.cpp checkout:
```bash
scripts/build_llama_tools.sh --backend hip \
  --repo https://github.com/mxxm-t/mx-llama.cpp \
  --dir "$HOME/mx-llama.cpp-qualified" \
  --ref 557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08 \
  --portable \
  --cmake "-DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF"
```

If that ref is incompatible with the installed ROCm or the model/API patchset, preserve the error and test a known
working ref separately. Do not replace the current baseline or silently move to another ROCm release. The current
OmniCortex profile documents a ROCm 6.x requirement for its mx build and warns that gfx906 library availability
varies across ROCm distributions. Verify the actual rocBLAS gfx906 kernels are present at runtime; a successful
compile alone is not enough.

Record:
- exact source SHA (including OmniCortex patches and submodules);
- the complete CMake configure command and cache-relevant options;
- compiler, runtime, driver and rocBLAS versions;
- binary SHA-256 values for `llama-server`, `llama-cett-dump` and libraries used;
- environment variables that affect GPU visibility, graphs, memory, peer transport and loading mode.

Keep `-lm dio` for this mx profile; `docs/MX_LLAMA.md` records mmap hangs on this fork. Do not add
`HSA_FORCE_FINE_GRAIN_PCIE=1` as a generic workaround. The profile explicitly warns against it on non-coherent
hosts, including the RK3588 host case.

## 4. Stage 2 — correctness and startup gates

Before any scored benchmark:

1. Confirm the server identifies the expected gfx906 device(s), allocates the expected VRAM, and loads the exact
   model without silent CPU fallback.
2. Run a short smoke request and preserve the complete server log.
3. Build/run llama.cpp's backend operation test (`test-backend-ops`) against the actual HIP device and CPU
   reference. The current OmniCortex build script does not list this test among its normal build targets; check whether
   the selected source registers it, build it explicitly if available, and document any unsupported/missing tests.
   A test that discovers no GPU is a failure, not a pass.
4. Run representative greedy prompts with the candidate and baseline builds using the same model, tokenizer,
   template, context and sampler. Compare token IDs, not just visually similar text, for paths claimed to be
   performance-only.
5. Verify that the OmniCortex instrumentation still works: `llama-cett-dump`, the server's activation endpoint
   when built with the activation patch, and the H-neuron/truth-probe paths used by the chosen workflow.

If an optimization changes numerical behavior beyond the established tolerance, run the relevant quant-fidelity and
`accept_gate.py` checks. Do not waive a failed parity or quality check because throughput improved.

## 5. Stage 3 — build a frozen, resumable benchmark protocol

Create a small engine-independent benchmark harness rather than extending the parameter search in
`engine_optimizer.py` into a second, incompatible benchmark format. Reuse `engine_optimizer.py` for option
exploration; the new harness is for controlled comparisons with frozen content and hardware provenance.

Suggested initial protocol:
- Freeze distinct prose, code-generation, code-edit and long-context cases. Record source URLs/revisions and licences
  for public-source passages; use a separate private manifest for any private prompts.
- Tokenize with the exact model tokenizer and effective chat template. Store the actual input token IDs, rendered
  template identity/hash, source passage offsets, stable case IDs and SHA-256 of every frozen case file.
- Keep reasoning/thinking mode and prompt format fixed within a protocol version. A reasoning workload and a
  non-reasoning workload are separate tracks.
- Warm one resident engine with 12 distinct PP2048 requests. Retain their per-request diagnostics, but exclude them
  from scored performance.
- Run independent measurement cases at PP2048, PP4096, PP8192 and PP16384, initially with a fixed TG256 budget and
  at least three scored repetitions per case where practical. Add longer contexts only after the basic run is stable.
- Baseline comparison: A1, B, A2. Use identical model bytes, frozen inputs, runtime settings and server capacity.
  Restart between build/configuration arms as required, but use the same warm-up policy for each arm.
- Establish the intended cache policy. Prefer zero cross-request prefix/KV reuse for full-prefill measurements. If the
  engine cannot disable it, capture native reuse/hit counters and label the observed work; never infer zero reuse from
  different prompt text alone.
- Keep filesystem cache state distinct from model-load time, runtime warm-up and prefix/KV reuse. A process restart
  does not prove a cold filesystem cache.
- Report actual input/output token counts, native prompt/decode times, complete request wall time, startup/load time,
  stop reason, draft counters, reuse counters and per-request raw values. Pool tokens over time for aggregate rates;
  do not take an unweighted average of per-request tok/s.
- Preserve EOS, timeouts, request failures and partial runs. A suite is complete only when every required case met its
  completion criteria. A capped output that stops at TG256 is throughput evidence, not evidence of task quality.

Keep one machine-readable result contract with protocol ID/version, case-manifest hash, model/tokenizer hashes,
engine commit, build and runtime manifest, host snapshot, effective settings, per-request metrics, completeness and
failure reasons. Write JSONL during execution so a later interruption does not destroy completed samples. Add
resume support keyed by protocol ID, manifest hash, model/build identity and case ID; refuse resume if any identity
does not match. Do not append results from a different run identity to the same series.

Suggested local layout:
```text
runs/gfx906/<run-id>/
  manifest.json
  hardware.json
  build.json
  cases.jsonl
  warmup.jsonl
  results.jsonl
  sensors.csv
  server.log
  summary.json
  README.md
```

Use the Maya runner's frozen-token, persistent-server and raw-counter ideas, but fix its documented caveat: the runner
exposes `reused` counters yet does not itself guarantee reuse is off. Add fake-engine tests for resume, duplicate case
handling, malformed records, engine ERR/EOF, interrupted writes, identity mismatch and incomplete-suite reporting.

## 6. Stage 4 — qualify HIP graphs and peer transport separately

### HIP graphs

The profile already enables `GGML_HIP_GRAPHS=ON`; first establish what the selected mx revision actually captures
and whether the target workload enters that path. Create graph-enabled and graph-disabled builds or use a documented
runtime switch only if the selected source provides one. Do not invent an environment variable.

Adapt the Quartz test matrix to the actual operations used by mx:
- capture, instantiate, initial launch and repeated replay;
- correct refresh of pinned-host input data on every replay;
- graph node parameter updates if used;
- event recording/waits and dependencies between streams;
- device-to-device copy nodes and peer transport nodes, if used;
- error cleanup after failed capture so a stream is not left unusable;
- greedy output parity between graph and direct execution.

Quartz's ROCm 7.14 findings are useful test hypotheses, not guarantees for another ROCm version: its cross-stream
capture did not compose as expected, a peer-event wait could reuse a stale signal on replay, and
`hipMemcpyPeerAsync` did not behave like a captured `hipMemcpyAsync` device-to-device copy. Test the operations
on the exact runtime and mx code path instead of applying those workarounds blindly.

Measure graph enqueue overhead and end-to-end request time; kernel-chain microbenchmarks alone are insufficient.
Retain graph mode only if it passes correctness and improves the actual workload without unacceptable memory or
stability cost.

### Peer transport and custom AllReduce

If the host has multiple gfx906 cards, record the PCIe topology and test peer read/write capability independently.
Keep `GGML_ENABLE_CUSTOM_AR=0` during baseline. Test the custom peer-write collective only as its own opt-in arm,
with a startup correctness gate, a small deterministic reduction test, multi-request stress and reset/timeout checks.
An initialization message that peer access is enabled is not a successful runtime test. A failed collective must
invalidate the arm and end the run; do not merely increase timeouts or count fallback execution as a custom-AR result.

Do not assume the MI50 topology matches Quartz or Maya. A single-card setup does not need this workstream.

## 7. Stage 5 — profile before tuning

Use the frozen harness and native engine logs to split the workload into:
- prefill GEMMs/attention and their token-shape dependence;
- decode kernels and memory-bandwidth behavior;
- expert routing/cache hits, misses, uploads and CPU fallback;
- host-side page faults, storage latency, I/O wait and thread scheduling;
- speculative draft, verification and accepted-token work;
- allocator, graph and launch overhead.

For MoE models, report the amount of expert work served from VRAM, host RAM and storage where those counters exist.
Compare CPU thread counts only within the actual cgroup/cpuset allocation; host-wide `nproc` can overstate the
available cores in a container. Investigate random-read access hints such as `POSIX_FADV_RANDOM` only when profiles
show random page-cache readahead is a cause of stalls. Verify the effect on the actual engine and filesystem.

For speculative decoding, measure net generation speed, verification cost and additional memory. A high draft
acceptance ratio is not a speedup if the draft model, verification windows or CPU lane add more cost than they save.

## 8. Stage 5A — session retention and batched decode

This is the next high-value harness experiment after the single-request baseline and correctness gates. It does not require writing a new GPU kernel first: qualify the session and batching controls already exposed by the exact mx-llama.cpp server build.

The reviewed references establish two different opportunities:
- **Retained-session switching:** preserve a conversation's live KV and architecture state so a follow-up can resume without recomputing the full history.
- **Batched decode:** advance multiple independent conversations in the same decode window so dense/shared weights can be amortized across rows.

Do not treat these as the same feature. A prefix cache can reuse common prompt tokens without retaining the full session. A unified KV allocator controls memory layout, not session identity. Idle-slot caching may evict a live slot and later reconstruct it from host memory. Record which path actually served each follow-up.

### Current OmniCortex harness limitation

`scripts/engine_options.py` already maps `parallel` to the llama-server slot-count option and exposes some prompt-cache controls. But `scripts/engine_optimizer.py` is not a multi-session benchmark:
- its search space does not include parallel slot count by default;
- `Bench.cmd()` starts the server with `-np 1`;
- `Bench._ask()` sends `cache_prompt: false`;
- it uses one synthetic filler prompt and a single request stream.

Do not turn this optimizer into the session benchmark by simply adding `parallel` to its Bayesian search. Keep its role as a fixed-workload single-request option tuner. Add a separate runner to the frozen, persistent-server harness, with a session-aware workload manifest and per-session JSONL events.

### Capability discovery

Before writing the runner, record the selected server binary's exact version and output from `llama-server --help`. Probe whether this build supports each of the following and record the accepted spelling:
- parallel slots (`--parallel` / `-np`);
- continuous batching (`--cont-batching`);
- prompt caching and cache reuse (`--cache-prompt`, `--cache-reuse`);
- host-memory prompt/KV cache budget (`--cache-ram`);
- unified KV pool and per-slot capacity (`--kv-unified`, `--kv-unified-per-slot`);
- idle-slot cache (`--cache-idle-slots`);
- slot save/restore, only if supported by this exact fork.

Do not assume that an upstream option exists in the selected mx build. Do not pass two contradictory slot-count arguments and rely on parser order; the runner must emit one authoritative value and record the final command line.

### Workload matrix

Run the same frozen session transcripts against these arms. Keep model bytes, template, context, KV precision, sampling and speculative settings fixed within an A/B/A comparison.

| Arm | Workload | Primary question |
|---|---|---|
| A | One conversation, one slot, fresh context | Cold/replay reference |
| B | Same conversation continued over multiple turns, one slot | How much prompt work can the server reuse without concurrency? |
| C | Two independent conversations alternated, two slots | Does each conversation retain its own state when another is active? |
| D | One long conversation with a short unrelated auxiliary request between turns | Does the auxiliary request evict or displace the main conversation? |
| E | Two independent conversations decoding simultaneously, two slots | Does batching improve aggregate throughput, and what happens to per-session latency? |
| F | The two-session alternation and simultaneous decode combined | Does retention plus batching improve the full switching workflow? |

Start with `parallel=1` and `parallel=2`. Raise the slot count only after the engine's memory report shows that the model, per-slot context, compute buffers and any MoE expert cache all fit safely. Do not assume the slot count that fits a dense model will fit a MoE model at the same context.

### Measurements and gates

For every request and session, record session ID, slot ID, admission/restore path, prompt and output token counts, engine-reported reused tokens, TTFT, prompt time, decode time, per-session tok/s, aggregate generated tok/s, request wall time, and peak VRAM/RAM. Record slot evictions, restores, cache hits and actual slot count where the engine exposes them. Save the server log and the exact client schedule.

Run both:
1. **Switching latency:** alternate turns between two existing conversations with a short unrelated request between them. Report first-token time and the number of prompt tokens actually recomputed for each continuation.
2. **Concurrent throughput:** start two or more independent generation streams together. Report per-session rate and total rate, not just aggregate throughput.

A batch may improve total throughput while making each request slower. Per-slot KV consumes memory that can otherwise hold weights or a MoE expert cache. Different conversations may select different routed experts, so their expert traffic need not be shared even when dense weights are. Accept a setting only if it meets the predeclared per-session latency and memory limits as well as improving the intended aggregate or switching metric.

Correctness must cover:
- each slot's greedy token stream against the same conversation run alone;
- continuation after alternating sessions and after slot restore/eviction;
- isolation after stop, cancel, early disconnect and slot reuse;
- no stale prompt prefix or hidden reasoning mismatch causing a false resume;
- output/state consistency when the server returns a session to its solo path.

Keep MTP off for the first comparison. If the exact mx build supports draft verification in parallel slots, add it as a separate arm and account for per-slot draft KV/buffers, proposal acceptance, verification work and net speed. Never infer a gain from acceptance rate alone.

### Promotion rule

Retain the feature only as an opt-in profile until repeated A/B/A runs show:
- correct per-session continuation and no cross-session leakage;
- a reproducible improvement in switching TTFT or aggregate throughput for the target workload;
- acceptable single-session regression, per-session latency and memory headroom;
- no new GPU errors, timeouts or instability during a sustained run.

The relevant design and validation references are listed in [ROADMAP.md](ROADMAP.md) and [CREDITS.md](CREDITS.md). Strata's published slot implementation is a design reference, not a claim that mx-llama.cpp already behaves identically. Quartz's inspected prefix-snapshot implementation should not be described as batched concurrent decode.


## 9. Stage 6 — compiler scheduler and ROCm/LLVM qualification

Do not promote `-mllvm -amdgpu-sched-strategy=max-ilp` as a universal gfx906 setting. The reviewed references disagree on end-to-end outcomes: one gfx906 Strata experiment records a regression on its measured workload, while other builds report improvements associated with a different compiler/toolchain and workload. A public LLVM investigation identifies a gfx906 code-generation regression in LLVM 24's machine-LICM register-pressure handling and reports the upstream fix; this makes LLVM version/build identity material.

When the target binary can be rebuilt, test compiler version and scheduler flag as independent factors:
- LLVM 23/default scheduler;
- LLVM 23/`max-ilp`;
- LLVM 24/default scheduler;
- LLVM 24/`max-ilp`;
- only if codegen evidence warrants it, evaluate LLVM 24 register-pressure threshold controls (for example `amdgpu-vgpr-threshold-percent`) as separate arms.

Use the same source SHA, model, prompt tokens, build options, runtime and host state. Inspect generated code for VGPR spills/reloads on the hot gfx906 kernels, but decide on end-to-end prefill and decode measurements, not the kernel report alone. Do not assume a ROCm release label proves that a particular downstream LLVM fix is present; record the actual compiler version and commit/build provenance.

## 10. Stage 7 — optional rocBLAS tuning experiment

Only start this after the profile demonstrates that a meaningful fraction of prefill time is spent in eligible
rocBLAS-backed GEMMs.

Adapt Strata's *method*, not its code or static tuning table:
1. Enumerate the exact GEMM shape and strides used by the selected mx build, including token buckets.
2. Query candidate solutions from the installed rocBLAS version; measure the default and candidate solutions on the
   actual card with warm-up and repeated timings.
3. Check candidate outputs against the default/reference with a documented numerical tolerance and guard output
   padding/canary regions.
4. Keep a candidate only when it clears a predeclared minimum gain (start at 5% for a per-shape candidate) and
   improves the complete prefill workload, not just a synthetic kernel.
5. Record whether the selected solution actually launched or silently fell back.
6. Bind any table to gfx architecture, exact rocBLAS version/build, matrix shape/strides and token bucket. Invalid or
   stale metadata must cause a safe fallback to the default kernel.
7. Measure VRAM overhead, board power and energy per prompt token. The Strata MI50 report showed that prefill gains
   can carry higher power and an extra 32 MiB allocation; throughput alone is not the objective.
8. Re-run the full frozen A/B/A suite, stability test and relevant quality gate before enabling the result by default.

Do not port the Strata `terminal/tools/hip/tune_rocblas.cpp` wholesale: it targets Strata's own GEMM interface.
Build an Omni/mx-specific tool only if the target backend exposes the required rocBLAS solution-enumeration API and
the profile demonstrates a real opportunity. A ROCm or rocBLAS change invalidates the table and requires retuning.

## 11. Stage 8 — thermal and long-run reliability

Keep stock power limits, clocks and memory timings for this qualification. Add a lightweight sensor sampler alongside
the benchmark where supported, with at least one-second records for power, cap, clocks and available temperature
sensors. Record corrected and uncorrected RAS/ECC counters before and after each arm.

Abort on:
- sensor loss or unreadable health state;
- new uncorrected errors, unexplained corrected-error growth or GPU reset;
- thermal or power-limit violation against the actual card/cooling policy;
- server crash, collective timeout, OOM, unrecoverable device error or unexplained prolonged token stall.

Do not copy the 80°C watchdog setting from the two-card Project Maya host: cooling, sensor semantics and policy differ.
Do not tune PPTable, UCLK, RFCPB, RCDRD or other UMC timings in this task. Any such study is a separate,
explicitly approved experiment with one parameter changed at a time, readback, RAS checks, long stress and a tested
restore procedure.

## 12. Deliverables and completion criteria

Deliver, in this order:

1. **Baseline evidence bundle:** machine/hardware manifest, source/build identity, model identity, frozen protocol and
   raw results, including all failed/incomplete attempts.
2. **Correctness report:** backend-op result, smoke result, greedy parity, instrumentation check, and HIP graph
   feature matrix.
3. **Benchmark harness:** deterministic freezer, persistent runner, JSONL result stream, summary generator, identity-
   checked resume and fake-engine tests.
4. **Optimization experiments:** one hypothesis per A/B/A series, each with a no-change control and full provenance.
5. **Updated docs:** revise `docs/STATUS.md` only after the checks actually run; update
   `docs/HARDWARE_PROFILES.md` or `profiles/hardware/amd-gfx906-mx.json` only when a setting is proven on the
   target stack. Pin the chosen `llama.ref` after the exact build has passed the hardware gates.
6. **Final handoff:** list the exact tested host, source/build/model hashes, commands, results, artifacts, known limits,
   and the next evidence-backed experiment.

The workstream is complete when the selected engine can repeatedly load and serve the target model on the real MI50,
the GPU correctness and relevant graph/peer checks pass, the benchmark suite produces reproducible and resumable
results with complete provenance, and no experimental optimization is promoted without a passing correctness/quality
gate and a measured end-to-end benefit. If no optimization wins, a reliable baseline and a documented rejection of
the candidates is a successful outcome.
