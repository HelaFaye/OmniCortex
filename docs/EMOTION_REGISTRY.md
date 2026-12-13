# Emotion identities and mapping artifacts

This document describes the first interoperability layer for model-local emotion vectors. It deliberately
separates **what a model calls a vector**, **which community concept a researcher proposes it corresponds
to**, and **whether that proposal has been checked or reviewed**.

## Registry

The provisional registry is `data/emotions/registry.json`, schema
`omnicortex-emotion-registry/1`, version `1.0.0`. Each concept has:

- a stable `oc:emotion:<slug>` identifier;
- a display label, explicit aliases and explicit synonym terms;
- typed concept relationships (for example `related_to` or `contrasts_with`);
- an identity color, plus a short definition and curation state.

The initial entries are a **seed vocabulary**, not a validated universal ontology. They are open to
maintainer correction. A registry version and its exact file SHA-256 are recorded in every mapping so that
a later registry edit cannot silently change what an old mapping means.

Registry vocabulary lookup is intentionally conservative, but it is **not** a model-vector mapping:

```bash
python scripts/emotion_registry.py validate-registry
python scripts/emotion_registry.py lookup-term "happy"
python scripts/emotion_registry.py lookup-term "model-specific state"
```

Only a case-insensitive, Unicode-normalized, whitespace-normalized exact match against a concept label,
alias or synonym returns a vocabulary entry. Punctuation is retained; there is no fuzzy match, embedding
match, or automatic semantic inference. This lookup is useful for searching the registry; it must never be
applied directly to a model's source labels to assign canonical identity. Two models can use the same
spelling for different learned directions.

A model-local vector remains unmapped unless a versioned mapping artifact explicitly binds its exact source
label and index. Use `map-label` to inspect an explicit proposal. Draft, pending, rejected and superseded
mapping entries do not receive a canonical ID or identity color; only a community-accepted entry does.
Unknown and unaccepted labels retain their original source label with no identity color. Consumers may
still use the vector's lane-index color for that local vector.

## Identity colors are not lane colors

`identity_color` identifies a canonical registry concept and can eventually be reused across clients.
The existing `viz/emotion_palette.py` palette identifies positions in a model's emotion-vector array.
Those positions can change between vector artifacts and are not semantic identities.

Keep both dimensions available:

- mapped concept: canonical ID and registry identity color;
- unmapped vector: local source label and lane-index color.

Do not replace the lane palette with registry colors, derive an identity from a lane index, or recolor an
unmapped vector as though its label were canonical. The seed registry's identity colors are intentionally
separate from the current lane colors.

## Versioned mapping artifact

The JSON Schema is `data/emotions/mapping.schema.json`, schema
`omnicortex-emotion-mapping/1`. One mapping describes exactly one source model's emotion-vector artifact
and covers every source label by index. Its required provenance includes:

- model ID, immutable 40-character model revision (or an explicit local fingerprint revision),
  architecture and checkpoint-tree SHA-256;
- the exact `emotions.pt` SHA-256, vector format, ordered labels, available layers and selected layer;
- measurement source, method, metric and unit, dataset SHA-256, sample count, sample unit,
  and train/held-out counts;
- an explicit target registry version and SHA-256;
- one proposed mapping per vector label, including canonical ID (or null), relation, confidence,
  supporting example references and counterexample references;
- creation tool/version and timestamp, plus independent verification and community-review states.

Example validation:

```bash
python scripts/emotion_registry.py validate-mapping runs/emotions/model/mapping.json
python scripts/emotion_registry.py validate-mapping runs/emotions/model/mapping.json \
  --vectors runs/emotions/model/emotions.pt \
  --checkpoint-dir /models/model-snapshot \
  --dataset runs/emotions/stories
```

Without the optional file arguments, validation checks schema invariants and the pinned registry digest,
not the bytes of files held elsewhere. With them, the CLI hashes those exact files/directories and compares
them. Directory fingerprints use `omnicortex-tree-sha256/1`: sorted relative UTF-8 paths, file sizes and
SHA-256 file digests; symlinks are rejected. A single dataset file uses its raw SHA-256.

Mapping evidence references samples by ID and SHA-256; raw stories, chats, prompts and private datasets do
not belong in a public mapping artifact. This first format intentionally does not accept free-text excerpts.
Researchers should retain the underlying evidence privately and share only references they are entitled
to publish.

## Evidence and moderation are different

The default mapping states are:

- `verification.status = unverified`: submitted claims and hashes have not been independently checked;
- `community_review.status = draft`: local working copy, not submitted for review.

Verification can advance to `provenance_checked`, `locally_reproduced` or
`independently_reproduced`. Community review is separately `pending`, `accepted`, `rejected` or
`superseded`. An accepted community submission is a moderation decision, not proof that two models'
internal representations or behaviour are equivalent.

A mapped relation of `equivalent`, `near_synonym` or `related` records the submitter's proposal. Confidence
is a submitter-supplied estimate, not a calibrated probability. At least one supporting sample reference is
required for any mapped concept; counterexamples are retained rather than hidden. Unknown concepts use
`canonical_id: null`, `relation: unmapped` and confidence zero.

## Real-model emotion-builder smoke

The pytest workflow also runs `scripts/emotions.py build` against the official
`Qwen/Qwen3-0.6B` Hugging Face checkpoint on CPU, independently of the GGUF serving test above.

- Immutable repository revision: `167b8104f88905a951069f5f95f9776908da5f68`
- `model.safetensors` SHA-256: `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`
- Source checkpoint format: BF16 safetensors, loaded by the builder in FP32 for CPU execution
- Dataset: 16 generated stories over `happy`, `sad`, `afraid` and `angry`; three training and one held-out story per label
- Build scope: all 28 decoder layers, no neutral-dialogue denoising in this first smoke

The test verifies the exact checkpoint revision and weight digest, runs the actual hidden-state extraction in
`scripts/emotions.py build`, checks that `emotions.pt` and `emotions.json` are written, safely loads the
tensor artifact through `scripts/safe_load.py`, checks the expected `[28, 4, 1024]` vector shape, finite
values and held-out metric fields, and uploads a provenance-bearing report.

This is an end-to-end pipeline smoke, not a meaningful emotion-classification benchmark: the corpus is tiny
and synthetic, and no accuracy threshold is used. The denoising branch, broader story-generation quality,
larger models, quantized HF checkpoints, and target-GPU execution remain separate validation work. This CPU
test does not qualify MI50/ROCm.

## Qwen3 Q6_K CI smoke and scope

The existing `.github/workflows/tests.yml` llama.cpp integration job includes a pinned CPU runtime smoke for
the official `Qwen/Qwen3-4B-GGUF` artifact:

- Repository revision: `a9a60d009fa7ff9606305047c2bf77ac25dbec49`
- File: `Qwen3-4B-Q6_K.gguf`
- SHA-256: `8a08533841623c2a689763b9318d8e27b3e052ad5b38015d4be4c04fa96f68a3`
- Size: approximately 3.31 GB; quantization: `Q6_K`

The test downloads that exact immutable artifact, verifies its SHA-256 and GGUF Q6_K tensor metadata, starts
the repository's pinned `llama-server` with CPU-only execution, and requires a real response from the
OpenAI-compatible `/v1/chat/completions` endpoint. The model cache is keyed by its immutable repository
revision, and a sanitized provenance/result JSON is uploaded as a CI artifact.

**Interpretation limit:** this is a GGUF loader, chat-template and CPU inference smoke. It does not measure
emotion vectors, validate emotion labels, or create an accepted registry mapping. The current
`scripts/emotions.py build` path calls `features.load_model` and captures Hugging Face/PyTorch
`output_hidden_states`. The separate `scripts/extract_activations_gguf.py` path measures FFN down-projection
inputs for the H-Neuron/CETT workflow; those are not the residual-stream vectors emitted by the emotion
builder. Do not combine these spaces or claim that this Q6_K CI test validates emotion extraction. Likewise,
the 4B CI model is a resource-feasible Qwen3 runtime target, not qualification of the larger Qwen3.8-27B
target or MI50/ROCm performance.

## Comparison policy and scope

A matching canonical ID is a vocabulary link, not permission to combine activation values. Future unified
review work must preserve each source separately and compare/aggregate only when model/vector revision,
measurement definition, dataset and sample-unit provenance make the measurements genuinely comparable.
The current lookup schema and its self-reported emotion extras are unchanged by this foundation.

This increment does not yet implement community emotion submissions, board verification workflows, canonical
registry promotion, Studio/Godot/Browser Bloom/extension consumption, or cross-model aggregation. Those are
subsequent stages built on this versioned contract.
