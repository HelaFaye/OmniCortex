# LittleBit GGUF exploration handoff

Updated 2026-12-07. Branch: feat/littlebit-gguf-exploration.

## Baseline

- Repository: HelaFaye/OmniCortex.
- Branch base: main at dfdd97cfd1757ac85f1c73b04240a4d08fe9c829.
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

The first exact-head PR CI run completed the deterministic suite successfully:
pytest and the existing llama.cpp, browser, Godot, Kivy and Linux/Windows installer
jobs passed. The macOS ARM64 installer was queued at the last inspection. Those
checks did not use a real GGUF file.

A dedicated real-model CI lane downloads the 0.6B Qwen3 Q6_K fixture at pinned HF
revision `5110e2f`, checks its SHA-256, and uses the reviewed Transformers source
revision plus pinned llama.cpp GGUF package. CI confirmed the fixture is dense
Qwen3 MOSTLY_Q6_K and that Transformers dequantizes and loads all 311 tensors.
The first attempt failed at serialization because the GGUF quantizer still marked
the model non-serializable. The importer is now being changed to request
`GgufConfig(dequantize=True)` and to reject residual quantizer state before save;
the corrected exact-head CI result is pending.


At handoff creation, code is not yet run against a real Qwen3 Q6_K file, and no model-quality or accelerator qualification is claimed. The deterministic tests cover metadata inventory, architecture/quantization/split rejection and loading-info guards only. CI must run on the exact branch head after the files are committed.

## Ordered next steps

1. Run inspect on the actual Qwen3 Q6_K GGUF and check that its architecture, file type, tensor distribution and split count match the guard.
2. Run convert on a host with sufficient RAM/disk in a dedicated environment using a Transformers build whose actual GGUF mapping includes qwen3; preserve the emitted source manifest.
3. Check all GGUF tensors were mapped and no parameters were left uninitialized; resolve any tokenizer/config mismatch before training.
4. Run one small, reproducible Qwen3 training smoke only on BF16-capable hardware, retaining the exact converted checkpoint and LittleBit manifest.
5. Run matched next-token fidelity, paired TestQA and frozen Truth Probe transfer; keep the Q6_K-derived reference distinct from a separate original BF16/FP16 comparison.
6. Add architecture-specific support only after tensor coverage and numerical parity tests exist. Qwen3-MoE, Qwen3-VL, Qwen4 and DeepSeek-V4 remain separate investigations.

## Risks and boundaries

- Q6_K is already lossy; a second compression stage may reduce quality further.
- The Transformers Qwen3 GGUF importer is not present in every released Transformers version inspected. The branch detects importer capability, and exact package provenance must be retained.
- The converter writes full-precision-typed weights and tokenizer files, so storage/RAM use will exceed the Q6_K GGUF size.
- The LittleBit upstream license is CC BY-NC 4.0; upstream remains external and pinned, not vendored.
- LittleBit's BF16-only trainer still excludes MI50/gfx906 until an independently reviewed and hardware-validated precision adaptation exists.
