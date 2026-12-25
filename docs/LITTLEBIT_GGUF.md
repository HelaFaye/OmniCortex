# LittleBit input from GGUF: Qwen3 Q6_K exploration

**Status: experimental branch prototype.** The initial target is a single-file, dense Qwen3 GGUF whose GGUF file type is MOSTLY_Q6_K.

## Why import through a checkpoint?

LittleBit's published workflow starts from a Transformers model. It patches exact torch.nn.Linear modules into LittleBitLinear, initializes latent factors from the source weights, and uses a teacher/student training loop. The current OmniCortex wrapper delegates to the maintained `HelaFaye/LittleBit` fork of that workflow; it does not accept GGUF as a training input.

The bridge therefore has two explicit stages:

1. **GGUF → Transformers checkpoint.** Transformers imports the Q6_K tensor payloads, dequantizes them to a selected floating-point dtype, maps GGUF tensor names into Qwen3 parameters, and writes a sharded safetensors checkpoint plus tokenizer and a source manifest.
2. **Transformers checkpoint → LittleBit.** The existing scripts/littlebit.py train command consumes that intermediate directory. The pinned LittleBit trainer uses the converted model as both its student initialization and teacher source.

This is not a reversible conversion. A Q6_K GGUF has already discarded precision relative to its original BF16/FP16 source. Dequantization only reconstructs the Q6_K approximation; LittleBit training then approximates that already-quantized model.

## Initial support boundary

The prototype deliberately supports only:

- general.architecture = qwen3;
- general.file_type = MOSTLY_Q6_K;
- a single-file GGUF (split.count absent or 1);
- the standard dense Qwen3 Transformers architecture.

It explicitly rejects Qwen3-MoE, Qwen3-VL, Qwen4, DeepSeek-V4 and split GGUFs. They need their own tensor map and converted-module coverage. Do not infer compatibility from the fact that an engine can serve those files.

The maintained LittleBit fork's documented supported-model list includes Qwen3, but that statement does not prove every Qwen3 derivative, GGUF tensor layout, or exported tokenizer is compatible. The converter verifies the returned model type and fails closed if Transformers reports missing, unexpected or shape-mismatched model weights (except the tied lm_head.weight case).

## Inspect the source without dequantizing it

The inspection pass reads metadata and the GGUF tensor table only. It does not materialize tensor payloads.

    python scripts/littlebit_gguf.py inspect --gguf ~/models/Qwen3-8B-Q6_K.gguf
    python scripts/littlebit_gguf.py inspect --gguf ~/models/Qwen3-8B-Q6_K.gguf --json

Check the architecture, file type, split count and tensor-type distribution before attempting conversion. The input is expected to report qwen3, MOSTLY_Q6_K, one file, and a substantial Q6_K tensor set.

## Convert to an HF safetensors checkpoint

Run in a dedicated environment containing PyTorch, Accelerate, Transformers with Qwen3 GGUF import support, and the gguf-py package from the same pinned llama.cpp checkout as the importer:

    python scripts/littlebit_gguf.py convert \
      --gguf ~/models/Qwen3-8B-Q6_K.gguf \
      --out ~/models/derived/Qwen3-8B-from-Q6_K \
      --dtype bfloat16

The default output dtype is BF16 because the pinned LittleBit trainer hard-codes BF16 training. float16 and float32 are available for import diagnostics, but do not change the fork trainer's BF16 requirement. Conversion runs on CPU and requires enough RAM and disk for a full dequantized model; the peak memory requirement is substantially larger than the Q6_K file.

The importer requests `GgufConfig(dequantize=True)`: Transformers expands GGUF blocks into ordinary dense floating-point parameters and removes its temporary GGUF quantizer state before the model is saved. The converter verifies that no quantizer object or quantization config remains before serialization. This avoids attempting to save a still-quantized GGUF model.

The implementation checks that the installed Transformers GGUF importer registers qwen3. This matters because released Transformers builds have differed in their GGUF architecture mappings. The investigation checked the mapping at huggingface/transformers@4d3c8dcf9064055d92f5ff36b6b5e25706cb79c0; the converter does not claim that every released version contains it. A missing Qwen3 mapping is a hard error, not a fallback to partially initialized parameters.

The generated directory contains:

- config.json, tokenizer files and one or more .safetensors shards;
- omnicortex-gguf-source-manifest.json, including the input GGUF SHA-256, file type, tensor-type inventory, Transformers version, dtype, tokenizer vocabulary hash and output shard sizes.

No pickle-based .bin weights are written. The existing LittleBit training wrapper fingerprints all files in this intermediate directory, so its own provenance record binds the GGUF source manifest as well as the converted weights.

## Real-model CI smoke

The PR test workflow includes a CPU-only end-to-end import gate using the single-file
`lmstudio-community/Qwen3-0.6B-GGUF` Q6_K file. CI pins the file to the HF commit
that introduced it and verifies its SHA-256 before reading it. It also pins the
Transformers revision containing the Qwen3 GGUF mapping and uses the GGUF Python
package from OmniCortex's pinned llama.cpp commit.

The job inspects the real GGUF, converts it to BF16 safetensors, reloads the
converted checkpoint and tokenizer, verifies the saved tokenizer vocabulary hash,
and runs one finite-logit CPU forward pass. Its JSON artifacts preserve the
source inventory, conversion manifest and forward-pass report.

This is a conversion/import smoke test only. It does not run LittleBit training,
compare against the original BF16 model, measure fidelity, establish production
quality, or qualify MI50/ROCm/ARM hardware. The 0.6B size is deliberately chosen
to fit hosted CPU CI; it does not prove that larger Qwen3 checkpoints fit the
same runner memory budget.


## Runner hardware and report provenance

The real-file import/forward-smoke job captures `runner-hardware.json` and
`runner-hardware.md` beside the inspection, conversion and forward-pass
reports. The forward report binds the exact inventory filename, schema, UTC
capture time and SHA-256. This records the hosted CPU runner that performed
conversion/reload; it does not qualify accelerator support. The separate
LittleBit HF factor checkpoint and Q1_0 GGUF serving paths retain their own
per-run hardware records. See [CI_RUNNER_HARDWARE.md](CI_RUNNER_HARDWARE.md).

## Train LittleBit from the converted snapshot

Use the existing wrapper and the already-pinned, clean HelaFaye/LittleBit maintained-fork checkout:

    python scripts/littlebit.py train \
      --upstream ~/src/LittleBit \
      --python ~/venvs/littlebit/bin/python \
      --model-id ~/models/derived/Qwen3-8B-from-Q6_K \
      --dataset c4_wiki \
      --save-dir runs/littlebit-from-q6k \
      --f-name qwen3-8b-q6k-littlebit2 \
      --num-gpus 1 --eff-bit 0.5 --residual true --use-itq true \
      --trust-remote-code

The existing security acknowledgement remains required because the pinned upstream training entry point sets trust_remote_code=True, even though the Qwen3 architecture itself is expected to be provided by Transformers. Review the model/tokenizer assets and run only in an appropriately isolated, credential-minimized environment.

The trainer loads the converted snapshot as both student and teacher. This explores how well LittleBit can approximate the Q6_K model; it does not distill from an independent higher-precision teacher. A future extension could accept a separately verified BF16/FP16 teacher, but that is a distinct experiment and must record separate source-model hashes.

## Evaluation sequence

For the first paired comparison, use the converted Q6_K-derived HF directory as --reference, because that is the actual source of the LittleBit training run:

    python scripts/littlebit_fidelity.py \
      --upstream ~/src/LittleBit \
      --reference ~/models/derived/Qwen3-8B-from-Q6_K \
      --littlebit runs/littlebit-from-q6k/qwen3-8b-q6k-littlebit2 \
      --texts qa/littlebit-fidelity.txt \
      --out runs/littlebit-q6k-fidelity \
      --device auto --max-tokens 1024 \
      --trust-remote-code

Then run paired TestQA and Truth Probe transfer, followed by scripts/littlebit_acceptance.py. The current acceptance aggregator deliberately remains review until HF H-Neuron/CETT drift and stronger base/probe provenance are available. The starter corpus and 30-row Truth Probe holdout are smoke inputs, not promotion-sized benchmarks.

Keep a separate evaluation against the original, higher-precision HF checkpoint when one is available. That comparison quantifies the combined Q6_K + LittleBit quality loss. Do not combine those two reference comparisons into one score.

## What this prototype does not establish

- A real Qwen3-0.6B Q6_K file was imported successfully in exact-head CI [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419): its pinned SHA-256 was verified, all 311 GGUF tensors were dequantized and loaded by Transformers, a BF16 safetensors checkpoint was exported and reloaded, and a CPU forward pass completed with finite logits. This validates the file-conversion/import path for this pinned dense Qwen3 model only.
- Conversion correctness on the actual GGUF, tokenizer parity, greedy token-ID parity and next-token distributions remain to be demonstrated.
- It does not establish LittleBit numerical correctness or performance on CUDA, ROCm, MI50/gfx906, CPU inference or ARM.
- The current pinned LittleBit fork trainer still requires a BF16-capable accelerator; MI50/gfx906 remains blocked by the fork's BF16 hard-code.
- No support is claimed for Qwen3-MoE, Qwen3-VL, Qwen4, DeepSeek-V4 or arbitrary GGUF architectures.

See LITTLEBIT_GGUF_HANDOFF.md for the branch status and ordered next steps.


---

## Distinguish this importer from the published LittleBit inference GGUF

This document describes a **dense Qwen3 Q6_K GGUF → Transformers safetensors checkpoint** conversion path used as input for a future LittleBit training run. It does not describe the LittleBit-2 inference GGUF used by the current client and SWE-bench pilots.

The served inference artifact is the separate [GeniusDevam/littlebit-gguf](https://github.com/GeniusDevam/littlebit-gguf) release `littlebit-qwen3-0.6b-v1`, pinned in OmniCortex as runtime commit `9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c` and llama.cpp commit `6aee50801d091f78b3baacd505f5e95d8e8f6838`. Its filename has a `q4_k` suffix because non-LittleBit tensors such as embeddings/output head use Q4_K; the LittleBit projection tensors use Q1_0. It is a separately trained LittleBit-2 Qwen3-0.6B checkpoint, not a converted instance of the dense Q6_K fixture described above.

The GGUF project's software repository is MIT licensed, but its README states that model weights keep their own license and identifies this published checkpoint as CC BY-NC 4.0. The project reports lower quality than its dense Q8_0 Qwen3-0.6B reference (WikiText-2 perplexity 32.70 vs 17.90; C4 validation 94.26 vs 26.85). Those are publisher-reported measurements, not OmniCortex reproductions. See [LITTLEBIT.md](LITTLEBIT.md), [LITTLEBIT_HANDOFF.md](LITTLEBIT_HANDOFF.md) and [the source register](licensing/SOURCE_REGISTER.md) for the parent SamsungLabs source comparison, quality limitations and license boundaries.

Do not mix these artifact identities, hashes, evaluation references, conversion provenance or licenses. The dense Q6_K import smoke does not validate the LittleBit-2 inference GGUF format, and successful LittleBit-2 serving does not validate this dense Q6_K importer.
