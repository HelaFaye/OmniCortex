# Sharing Concept Translation bridges

OmniCortex's ordinary **Feature pack** remains the right format for small, single-model discoveries: H-Neurons, SAE selections, steering directions and presets. A fitted Concept Translation bridge is different. It maps a *pair* of representation spaces and contains a dense matrix plus two centering vectors, so it has a separate artifact and verification path.

## What is inside

A fitted bridge contains:

- `W`, with shape `[target_width, source_width]`;
- `mu_a` and `mu_b`, the source and target centering vectors;
- versioned metadata naming the source and target model IDs, architecture, layer index, layer count and hidden width;
- optional immutable model revisions and SHA-256 fingerprints of both complete local model trees;
- the SHA-256 of the exact calibration input file, plus separate SHA-256 fingerprints of the normalized training and held-out text subsets, the split encoding, counts, pooling procedure, ridge alpha, random seed and held-out R².

The raw calibration texts and model weights are **not** included. The dataset fingerprint identifies the exact input-file bytes. The training/held-out fingerprints hash canonical JSON arrays of the trimmed, non-empty text rows in each deterministic split. These hashes reveal neither the text nor its license, quality or possible overlap with another dataset.

The bridge packer requires both model-tree fingerprints. A model tree must be a local Hugging Face snapshot containing `config.json` and safetensors or PyTorch weight files. The fitter and installer cross-check the snapshot architecture, hidden width and layer count against the model description/bridge metadata; supplied revisions must be immutable 40-character Hub commit SHAs. Fingerprinting hashes file paths, sizes and contents. Supplying `--model-a-fingerprint-dir` and `--model-b-fingerprint-dir` is still an operator assertion that those directories contain the same checkpoints that the fitter loaded. The fitter cannot independently observe weights inside a separate running model process.

## Fit and package

Fit using the same calibration file for both models. Use immutable Hub commit revisions where available, and pass the exact local snapshots for fingerprinting:

```bash
python plugins/concept-translation/bridge.py \
  --model-a org/model-a --layer-a 12 \
  --model-b org/model-b --layer-b 14 \
  --texts calibration.txt \
  --model-a-revision <model-a-commit-sha> \
  --model-b-revision <model-b-commit-sha> \
  --model-a-fingerprint-dir /models/model-a-snapshot \
  --model-b-fingerprint-dir /models/model-b-snapshot \
  --storage-dtype float32 \
  --out runs/concepts/a-to-b.npz

python scripts/concept_bridge_pack.py pack \
  --bridge runs/concepts/a-to-b.npz \
  --id model-a-to-model-b-r12-r14 \
  --title "Model A layer 12 to Model B layer 14" \
  --out model-a-to-b.ocbridge

python scripts/concept_bridge_pack.py inspect model-a-to-b.ocbridge
```

The same packaging action is available in Studio under Jobs → Plugins: concept-translation →
**Package a community bridge**. It runs the same validator and emits the artifact SHA-256 in the job log.

The fit can still be used locally without model-tree fingerprints, but it cannot be packaged as a community bridge. Older local-fit NPZ files that contain only the legacy `{a, b, layer_a, layer_b, r2, texts}` metadata must be refit before they can be packaged; the missing model and calibration provenance cannot be reconstructed from tensor dimensions. The package is a ZIP container with only `manifest.json` and the fitted `bridge.npz`. It uses an uncompressed outer ZIP so that the already-sized NPZ is not pointlessly recompressed. Its limit is 768 MiB. For scale, a float64 4096 × 4096 matrix alone is 128 MiB; 8192 × 8192 is 512 MiB. Pass `--storage-dtype float32` to the fitter to halve the matrix size; float64 remains the default. The selected dtype is recorded and checked against all three arrays.

## Install against both exact checkpoints

Download the `.ocbridge` and verify it against the two corresponding local snapshots:

```bash
python scripts/concept_bridge_pack.py install model-a-to-b.ocbridge \
  --source-model-dir /models/model-a-snapshot \
  --target-model-dir /models/model-b-snapshot
```

Studio exposes the same operation as Jobs → Plugins: concept-translation →
**Install a community bridge**, with explicit source and target snapshot paths.

Installation re-hashes both snapshots and refuses the bridge unless both match exactly. The extracted `bridge.npz` and its manifest are written under `~/.omnicortex/features/bridges/<id>/` (or the `OC_HOME` feature directory). Use the reported bridge path with `plugins/concept-translation/translate.py`. The translator outputs a normalised target-space direction; it does not switch the active Studio model or apply steering by itself.

This strict check is intentionally stronger than matching dimensions, architecture labels or Hugging Face repository names. A same-shape fine-tune is not treated as the same checkpoint. It is also not a semantic-equivalence test: matching file hashes prove checkpoint identity, while held-out R² describes the fitted activation correspondence on the held-out calibration rows. Neither proves that a translated direction has the same behavioural meaning on every prompt, task or model revision.

## Community review board

Small artifacts (up to 24 KiB) can be embedded in a GitHub issue. Larger artifacts **must** be uploaded separately as a public GitHub Release asset; they are not committed into the board's Git tree. New boards created with the current `github_board.py init` receive the bridge-aware workflow automatically. For an existing board, update only its generated workflow (this does not regenerate or replace either board key), then commit and push that file:

```bash
python scripts/github_board.py update-workflow ./local-board \
  --omnicortex-repo HelaFaye/OmniCortex --omnicortex-ref <40-character-commit-sha>
git -C ./local-board add .github/workflows/accept.yml
git -C ./local-board commit -m "chore(board): enable Concept Translation bridge reviews"
git -C ./local-board push
```
The board issue records the asset download URL, exact byte count and whole-artifact SHA-256. Its workflow downloads the URL, allows only HTTPS GitHub Release URLs and their GitHub asset-CDN redirect hosts, checks the SHA-256 and full `.ocbridge` manifest, and writes a compact review record under `features/bridges/pending/`. External binaries remain Release assets.

The verifier source must be pinned to a full immutable 40-character commit SHA.
New boards use the exact commit of the local OmniCortex checkout; the update
command rejects branch and tag names. The generated workflow also pins its
GitHub Actions by commit SHA.

Example for a large bridge, after creating a public Release and uploading the `.ocbridge` file:

```bash
python scripts/github_board.py submit-bridge \
  --board community/omnicortex-board \
  --artifact model-a-to-b.ocbridge \
  --artifact-url https://github.com/community/bridge-artifacts/releases/download/v1/model-a-to-b.ocbridge
```

The command verifies that the public Release asset currently matches the local file before opening the issue. The board verifies it again when the issue workflow runs. No GitHub token is embedded in the release URL or artifact. `GITHUB_TOKEN` or `OC_GITHUB_TOKEN` needs permission to open an issue on the board.

Board acceptance means **integrity-checked and awaiting maintainer review**, not scientifically endorsed. A maintainer should examine the model and dataset provenance, held-out score, calibration scale and intended use before moving a submission from `features/bridges/pending/` to `features/bridges/accepted/`. No automatic concept synchronization or cross-revision semantic verification is implied.
