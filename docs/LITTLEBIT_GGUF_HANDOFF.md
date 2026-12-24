# LittleBit GGUF exploration handoff

Updated 2026-12-13. Merged into `main` through PR #42 at `8c56762850a2718e3d312c921f5616924882f9ce`.

## Baseline

- Repository: HelaFaye/OmniCortex.
- Final integrated verification head: `c58920fe9ac8f6145b41e89874e33c426f0e008a`; merged `main` now includes PR #42 and PR #41.
- Root policy read: AGENTS.md.
- Existing method guide: docs/LITTLEBIT.md.
- Existing handoff: docs/LITTLEBIT_HANDOFF.md.
- Existing upstream LittleBit pin: SamsungLabs/LittleBit at 8d119d30b64c25f8750f82cceeb7bd0044221b78.
- LittleBit is an HF/PyTorch checkpoint workflow, not a GGUF quantizer or a GGUF model loader.

## Upstream facts inspected

- At the pinned LittleBit revision, quantization/utils/quant_util.py::apply_littlebit_patch maps exact nn.Linear modules to LittleBitLinear and excludes names containing lm_head.
- Its default conversion applies to dense nn.Linear layers; the integration's family-specific special handling is currently for Phi-3 attention. This does not qualify arbitrary MoE expert implementations or newer hybrid attention blocks.
- LittleBit upstream's README lists Qwen3 among supported families.
- main.py loads the HF student and teacher from the same model_id; therefore, a converted GGUF-derived checkpoint used with the current wrapper becomes both the LittleBit student initialization and teacher.
- main.py still hard-codes BF16 training.
- huggingface/transformers at commit 4d3c8dcf9064055d92f5ff36b6b5e25706cb79c0 includes Qwen3 in the legacy GGUF config mapping, while checked stable tags v4.51.0, v4.52.4, v4.53.3, v4.55.0, v4.56.0 and v4.57.1 did not contain the Qwen3 GGUF mapping at the inspected path. The prototype probes the actual installed mapping and fails closed rather than trusting a version number.
- The pinned llama.cpp converter/runtime base used by OmniCortex CI is fb8774a79f7138415cb6d48d5fc85c632bfcdc0f (GGUF package path: gguf-py).

## Branch prototype

The first target is a single-file dense Qwen3 MOSTLY_Q6_K GGUF. The branch adds:

- scripts/littlebit_gguf.py: metadata/tensor-table inspection without materializing tensors; an opt-in conversion through Transformers' native GGUF importer into a safetensors HF directory; strict source architecture/file-type/split guards; input SHA-256 manifest; fail-closed model loading checks.
- tests/test_littlebit_gguf.py: synthetic metadata and rejection tests; no large model or live endpoint is needed.
- docs/LITTLEBIT_GGUF.md: usage, method boundaries and evaluation sequence.

The conversion is explicitly dequantization, not recovery. The source Q6_K weight values are expanded into a floating-point model snapshot. The original BF16/FP16 source information is not present in the GGUF.

## Verification state

PR #42 merged this importer into `main` at `8c56762850a2718e3d312c921f5616924882f9ce`. Exact-head workflow [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419) passed all eight required jobs; the pinned mx CPU snapshot was skipped. The workflow ran the real-file CPU import lane as well as pytest, llama.cpp, Browser UI, Kivy, Godot and native installer checks.

The dedicated real-model lane downloads the 0.6B Qwen3 Q6_K fixture at pinned HF
revision `5110e2f`, checks its SHA-256, and uses pinned Transformers and llama.cpp
GGUF package revisions. Exact-head CI [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419)
verified the fixture is dense Qwen3 MOSTLY_Q6_K, dequantized and loaded all 311
tensors, exported a BF16 safetensors checkpoint, reloaded it, and passed a CPU
forward pass with finite logits. The importer requests `GgufConfig(dequantize=True)`
and rejects residual quantizer state before save.


The pinned dense Qwen3-0.6B Q6_K file passed inspection, all-311-tensor import/dequantization, BF16 safetensors export/reload and CPU forward pass on PR #42 exact head [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419). The full combined main-bound stack also passed workflow [49091833704](https://github.com/HelaFaye/OmniCortex/actions/runs/49091833704). This does not establish tokenizer parity, greedy token-ID parity, next-token distribution fidelity, LittleBit training quality, or accelerator performance. No LittleBit training result or accelerator qualification is claimed.

## Runner hardware provenance

The real-file import/forward-smoke artifact retains `runner-hardware.json`
and `runner-hardware.md` beside the source inspection, conversion manifest
and forward-pass report. The report binds the exact inventory by filename,
schema, UTC capture time and SHA-256. This describes the hosted CPU runner
used for conversion/reload; it does not establish accelerator support.

## Ordered next steps

1. Add deterministic tokenizer/config compatibility and source-manifest regression coverage around the already-passing dense Qwen3 import path.
2. Verify greedy token-ID and next-token distribution parity against a pinned reference implementation; keep Q6_K-derived weights distinct from any original BF16/FP16 checkpoint comparison.
3. Run one small, reproducible Qwen3 LittleBit training smoke only on BF16-capable hardware, retaining the exact converted checkpoint and LittleBit manifest.
4. Run matched next-token fidelity, paired TestQA and frozen Truth Probe transfer; keep the Q6_K-derived teacher comparison separate from an original higher-precision checkpoint.
5. Add architecture-specific support only after independent tensor coverage and numerical parity tests exist. Qwen3-MoE, Qwen3-VL, Qwen4 and DeepSeek-V4 remain separate investigations.

## Risks and boundaries

- Q6_K is already lossy; a second compression stage may reduce quality further.
- The Transformers Qwen3 GGUF importer is not present in every released Transformers version inspected. The branch detects importer capability, and exact package provenance must be retained.
- The converter writes full-precision-typed weights and tokenizer files, so storage/RAM use will exceed the Q6_K GGUF size.
- The LittleBit upstream license is CC BY-NC 4.0; upstream remains external and pinned, not vendored.
- LittleBit's BF16-only trainer still excludes MI50/gfx906 until an independently reviewed and hardware-validated precision adaptation exists.


## Hosted CPU throughput benchmark — 2026-12-19

A dedicated, isolated CPU performance job in `.github/workflows/tests.yml` is added for the published `GeniusDevam/littlebit-gguf` Qwen3-0.6B research
checkpoint, not for the HF/PyTorch trainer described in the main LittleBit handoff. It uses runtime commit
`9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c`, pinned llama.cpp submodule
`6aee50801d091f78b3baacd505f5e95d8e8f6838`, LittleBit GGUF SHA-256
`32b4d986f6738a6a985eed80eaeece31a788876b0caa46aea5d2fa59468c2245`, and Qwen3-0.6B Q8_0 reference
SHA-256 `9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031`.

The dedicated job in `tests.yml` is path-gated for relevant PR changes, runs on each main push, and is also run by a manual `workflow_dispatch` of the existing tests workflow. It stays separate from the routine pytest job. The first pilot used five fresh-process pairs on Ubuntu 24.04 CPU, alternating A/B order; the current CI protocol uses three independent hosted runner replicas with 20 pairs each and records replica identity, CPU/ISA and CMake build fingerprints. It records pp128 and
tg32 throughput, process elapsed time, peak RSS, exact build/model provenance, all samples and raw logs.
The initial manual dispatch, [run #530](https://github.com/HelaFaye/OmniCortex/actions/runs/50583563174), exposed invalid workflow edits (a truncated path-matcher and unsupported `runner.temp` in job-level `env`); these were corrected. The detector and gated-job probe passed in [run #50584160795](https://github.com/HelaFaye/OmniCortex/actions/runs/50584160795). The first full benchmark execution passed in [exact-head workflow run #50584511540](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540) on commit `d4730023bf195c8923e44d704a34ce87a65a50c8`. All five AB/BA pairs completed (10 successful fresh-process trials, zero failures); the raw report and trial logs are in [artifact 17349232239](https://github.com/HelaFaye/OmniCortex/actions/runs/50584511540/artifacts/17349232239).

The hosted AMD EPYC 9V45 runner exposed four logical CPUs. Median prompt-processing throughput was 266.38 tok/s for the LittleBit GGUF versus 304.81 tok/s for Qwen3 Q8_0 (0.874x); generation throughput was 108.45 versus 58.15 tok/s (1.865x); median peak RSS was 309,676 versus 717,368 KiB (0.432x); and file size was 131,172,416 versus 639,446,688 bytes (0.205x). The result is mixed: better short-generation throughput and lower memory/storage, but slower prompt processing. The differently quantized checkpoints are not a quality-equivalent comparison.

This remains a performance-only hosted x86-64 microbenchmark of an independently published experimental/low-quality research checkpoint and its separately maintained patched llama.cpp runtime. It does not measure model quality or output fidelity and does not test OmniCortex's official SamsungLabs/LittleBit HF/PyTorch trainer or GGUF importer. No MI50/gfx906, ROCm/HIP, ARM, TTFT, serving/concurrency, power/thermal or physical-hardware qualification is implied.


## Second pilot and expanded sampling — 2026-12-20

The second five-pair run passed on Intel Xeon 6975P-C (four logical CPUs) in [exact-head run 50585239954](https://github.com/HelaFaye/OmniCortex/actions/runs/50585239954), with 10 successful processes and zero failures. Raw report/logs: [artifact 17349064207](https://github.com/HelaFaye/OmniCortex/actions/runs/50585239954/artifacts/17349064207). Median pp128 was 176.50 vs 494.30 tok/s (0.357x), tg32 was 74.14 vs 45.38 tok/s (1.634x), and peak RSS was 312,212 vs 1,405,596 KiB (0.222x).

The first AMD EPYC 9V45 pilot and this Intel Xeon pilot have low within-host CVs but materially different prompt ratios. The next run uses three independent hosted runner replicas with 20 alternating AB/BA pairs each, and records replica identity, CPU vendor/family/model/stepping/microcode, ISA flags, governor when available, and effective CMake settings. Keep results separated by host. `llama-bench` reports the LittleBit model type as `qwen3 0.6B Q1_0`; the published asset suffix `q4_k` is not a complete description of its projection tensors.


## 2026-12-24 HF/PyTorch implementation-fork distinction

The OmniCortex HF/PyTorch LittleBit trainer is being migrated to the maintained [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) fork at `b6acb8ef8159e4a394c43edaac54134b653435d9`. This does not change the separately maintained `GeniusDevam/littlebit-gguf` serving runtime, its llama.cpp submodule, published checkpoint hashes, or the hosted CPU-only benchmark protocol recorded above. Keep the HF/PyTorch fork, GGUF converter/importer, and external GGUF serving artifact as three separate provenance and validation paths.

HelaFaye/LittleBit inherits CC BY-NC 4.0 from SamsungLabs/LittleBit; no commercial-use permission is created by the repository move. The fork's trainer still hard-codes BF16 and has not qualified MI50/gfx906 training.