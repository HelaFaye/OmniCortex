# OmniCortex source and license register

**Review date:** 2026-12-24  
**Reviewed source baseline:** `main@e319756c46c36853aac6c93d91ec22f439117eb8` (source-history review; later commits in this workstream update licensing documentation only)  
**Status:** preliminary path/source register; not a complete SBOM, license grant, rights opinion or release notice bundle.

The 2026-12-24 split-repository and AI-contribution review is recorded in [BSL-ADOPTION-DECISIONS.md](BSL-ADOPTION-DECISIONS.md). It adds path-history and commit-object evidence for the six relatively self-contained plugin packages, distinguishes Git author/co-author metadata from legal authorship, and records the Anthropic terms and U.S. copyrightability evidence that remain to be checked.

## Current project licensing posture

The root repository has no operative `LICENSE`, `NOTICE` or `THIRD_PARTY_NOTICES.md`. `docs/LICENSING.md` records an interim rights-reserved posture for OmniCortex-authored material. The BSL 1.1 document under `docs/licensing/BUSL-1.1-DRAFT.md` is draft-only and does not grant production-use rights.

Keep the licensing hold. Do not add a root BSL file, BSL source headers, a root MIT license, or a blanket Apache license while rights, scope and historical README wording remain unresolved.

## Candidate and excluded file scope

The working scope inventory is in [`BSL-SCOPE-MANIFEST-DRAFT.md`](BSL-SCOPE-MANIFEST-DRAFT.md). The companion [`FILE_SCOPE_REGISTER.csv`](FILE_SCOPE_REGISTER.csv) records all 642 tracked blob paths at `08b944e17dfb10176de097ff5f3f7a987b1f92e9`, with blob SHAs and conservative initial triage labels. These are not rights or ownership findings. Exact path/hash approvals still require file-level source and rights review.

| Path / material | Current evidence | Treatment / remaining work |
|---|---|---|
| Original core Python, Studio, CLI and service code under `scripts/**`, `viz/**`, `web/**`, `remote/**`, `clients/**` | The maintainer claims original, project-specific work not identified as upstream-derived or otherwise third-party material as their own work. The directories also contain integrations and files with separate provenance. | Candidate for the BSL Licensed Work only after a file-level scope manifest separates original project work from MIT-adapted files, third-party components, external integrations and any other rights-holder material. |
| Tests, browser tests, docs, plugin manifests and generated data | Heterogeneous original material, fixtures and referenced datasets | Classify each source file; decide whether prose/docs have separate terms. |
| `scripts/interventions.py` | Compared against `RudrenduPaul/NeuronScope@7b36f97577343709a54d62b5069b5551b73e5eee` in the 2026-12-17 source review | The reviewed operations use a separate Hugging Face Transformers implementation; no copied implementation blocks were identified in the compared operations/schema. Retain attribution as a functional/design reference; do not currently classify the reviewed operations as MIT-derived. This is not a repository-wide clearance. |
| H-Neurons-related pipeline/features | `README.md` and `docs/CREDITS.md` identify H-Neurons research lineage; exact upstream MIT notice is retained in `third-party/H-NEURONS-MIT.txt` | The 2026-12-17 comparison maps five adapted pipeline paths later in this register. Preserve MIT notice for those files; review remaining related paths and full history before finalizing a Licensed Work manifest. Method attribution alone does not license the whole repository. |
| `plugins/comfyui/comfy_nodes/omnicortex_nodes/**` | OmniCortex-authored custom-node source is installed into ComfyUI's custom-node extension directory | GPL-3.0 host boundary unresolved. Obtain legal review; do not include in a BSL Licensed Work until cleared. |
| External ComfyUI application | Installed separately by optional integration; upstream project is GPL-3.0 | Keep separate from OmniCortex-authored code and retain its GPL notices and dependencies if redistributed. |
| LittleBit implementation fork | Current integration branch pin `HelaFaye/LittleBit@b6acb8ef8159e4a394c43edaac54134b653435d9`, parent `SamsungLabs/LittleBit`; inherits CC BY-NC 4.0 | Integration delegates to a user-supplied checkout and does not vendor its source. Keep it outside the BSL scope; the fork retains the inherited NonCommercial condition. |
| LittleBit checkpoints | Model/checkpoint assets have their own license and model-card terms | Record exact Hub revision, base model, tokenizer, dataset and hashes for every evaluation/training artifact. Do not bundle without separate rights. |
| llama.cpp tools / binaries | v0.1.1 release pipeline resolved `b13001` to `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f` | Upstream llama.cpp is MIT at repository level; vendor dependencies and each static binary need artifact-level notices. |
| Python and optional training dependencies | Dependency manifests span multiple packages and license families | Resolve exact versions and generate SBOM/notices for each install/profile; manifests alone are not a complete package closure. |
| Android APK and browser extensions | v0.1.1 artifacts exist; build output includes Android/Java, Kivy/Python and extension resources | Inspect actual package contents and bundle license notices. The previous release's APK version-label discrepancy is recorded in `docs/RELEASE_HANDOFF.md`. |
| Models, weights, datasets, tokenizers, adapters and user assets | Downloads and user-provided files are not generally licensed by the repository | Exclude unless individually identified and terms authorize the intended use. |

## Verified upstream/license references

| Source | Reference | License status |
|---|---|---|
| [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit), fork of [SamsungLabs/LittleBit](https://github.com/SamsungLabs/LittleBit) | Current integration branch pin `b6acb8ef8159e4a394c43edaac54134b653435d9`; identical to parent `main` at review time | Inherits CC BY-NC 4.0; the fork's `LICENSE` retains the upstream license text. The repository move does not grant commercial rights. |
| [thunlp/H-Neurons](https://github.com/thunlp/H-Neurons) | Public repository; current inspected source reference `53aff9e0b4cb6f83d3285cd46006b2e001dae30a` | MIT at repository level; not a blanket OmniCortex license. |
| [RudrenduPaul/NeuronScope](https://github.com/RudrenduPaul/NeuronScope) | Public repository; inspected source reference `7b36f97577343709a54d62b5069b5551b73e5eee` | MIT at repository level. The reviewed `scripts/interventions.py` operations were compared; no copied implementation blocks were identified there. Retain attribution as a design/functional reference; review other paths separately. |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | License-text snapshot `Comfy-Org/ComfyUI@54b3ffae67eac45e521394004a2cdec39181b26f` | Root `LICENSE` at that source snapshot is GPL-3.0. OmniCortex's installer still clones/pulls a selected branch, so the installed runtime revision remains unpinned and must be recorded per release. |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | Release pin `b13001` → `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f` | MIT at repository level; preserve nested dependency licenses. |

Other methods and research references listed in `docs/CREDITS.md` are not automatically software dependencies or copied code. Verify the exact source and license only where implementation, data or assets are actually used.

## BSL proposal state

The current draft proposes:
- BSL 1.1;
- a US$2,000,000 worldwide consolidated Gross Receipts threshold for the Additional Use Grant's Production Use permission;
- `GPL-2.0-or-later` as the Change License;
- a per-version Change Date no later than four years after first public distribution under BSL 1.1.

No OmniCortex version has been distributed under BSL 1.1. Earlier public source snapshots and pre-alpha artifacts were not BSL distributions and do not start a BSL Change Date. No BSL Change Date is running or assigned. Every future BSL-covered version must receive its own explicit first-distribution record and Change Date in the completed license.

All values remain draft-only. The named Licensor, exact Licensed Work path manifest, contributors' rights, historic README statement, ComfyUI boundary, release artifact notices and legal/accounting review remain blockers. The BSL cannot grant commercial rights to LittleBit CC BY-NC assets or any other third-party work.


### Apache-2.0 material and the proposed Change License

The proposed Change License is `GPL-2.0-or-later`. Apache-2.0 is compatible with GPL version 3, but not with GPL version 2.0-only; the Apache Software Foundation describes this distinction in its [GPL compatibility note](https://www.apache.org/licenses/GPL-compatibility). Therefore, if Apache-2.0 material is part of a combined work that later uses the BSL Change License, the GPL-3.0 option—not a GPL-2.0-only option—would be needed for that combined work, assuming every other included component is compatible and all applicable notices/conditions are met.

This does not clear the pre-Change-Date position. MariaDB's [BSL adoption FAQ](https://mariadb.com/bsl-faq-adopting/) explains that a mixed work before the Change Date is bound by both the BSL terms and the other code's license. Whether Apache-2.0 files should be included in the defined BSL Licensed Work, or should instead be kept outside it as separately licensed material, remains a scope and legal-review question. Do not treat the `-or-later` suffix as automatic permission to combine all dependencies under BSL or GPL.

## Next required work

1. Complete contributor and copyright-holder review over the full Git history and PR records.
2. Extend the file/hunk-level source and history review beyond the H-Neurons paths already mapped and the NeuronScope operations already compared; classify any remaining generated, copied, adapted, AI-assisted or third-party-origin material before publishing a Licensed Work manifest.
3. Resolve the ComfyUI custom-node licensing boundary.
4. Classify every file intended for a BSL or alternative licensed work manifest.
5. Generate separate SBOMs/notices for Linux/macOS/Windows archives, Android APK, browser extensions, PyInstaller/remote-agent artifact and statically linked llama.cpp tools.
6. Record every downloaded model/checkpoint/dataset/tokenizer by immutable revision, license and content hash.
7. Obtain qualified legal review of the proposed BSL parameters and any final grant.

This register must be refreshed when the source pin or release artifact changes. It is not legal advice.


## 2026-12-17 source-level comparison addendum

The comparisons below used the exact revisions listed in this register. They are scoped source reviews, not a complete similarity analysis, legal opinion, or full-history contributor audit.

### H-Neurons — MIT source adaptations

Reviewed upstream: [`thunlp/H-Neurons@53aff9e0b4cb6f83d3285cd46006b2e001dae30a`](https://github.com/thunlp/H-Neurons/tree/53aff9e0b4cb6f83d3285cd46006b2e001dae30a). Its `LICENSE` is MIT, copyright THUNLP (2026). The full license text is retained at [`third-party/H-NEURONS-MIT.txt`](third-party/H-NEURONS-MIT.txt); it is a third-party notice, not OmniCortex's root license.

The following current-main files explicitly replace, adapt, or implement the corresponding upstream pipeline stages and should be treated conservatively as MIT-derived/adapted pending final rights review. Preserve the upstream copyright and permission notice when distributing these files:

| OmniCortex path | Upstream comparison | Classification |
|---|---|---|
| `scripts/classifier.py` | Header identifies two changes from upstream `scripts/classifier.py`; the training/classification pipeline is substantially rewritten for bounded memory, float32/SAGA, explicit index mapping and MoE support. | Adapted H-Neurons pipeline code; retain MIT notice. |
| `scripts/extract_activations.py` and `scripts/oc_common.py` | Extractor header says it replaces the upstream extractor; shared machinery refactors CETT capture, layer filtering, device/offload handling, sequence construction and token-region handling. | Adapted H-Neurons pipeline code; retain MIT notice. |
| `scripts/intervene_model.py` | Implements the upstream H-Neuron selected-`down_proj`-column scaling/export workflow with additional profile, model-shape and selection guards. | Adapted H-Neurons intervention code; retain MIT notice. |
| `scripts/collect_responses_lmstudio.py` | Header says it replaces upstream `collect_responses.py`; it substantially changes sampling transport, concurrency, reasoning handling, truncation policy and resumability. | Adapted H-Neurons data-collection stage; retain MIT notice. |

The exact-line checks found little literal line reuse in several heavily rewritten files. That does not negate the files' explicit replacement/adaptation history; the source headers and `docs/RESEARCH_NOTES.md` describe their upstream relationship. A line-overlap count is only a triage aid, not a legal substantial-similarity test.

The following have **not** been classified as MIT-derived solely from functional resemblance or method use:
- `scripts/sample_balanced_ids.py`: its header says behavior is unchanged and it adds an exclusion option, but the reviewed source comparison did not identify substantial verbatim implementation reuse. Keep the H-Neurons attribution; re-evaluate against full history before any file-level license manifest.
- `scripts/make_answer_tokens.py`: the replacement uses the local tokenizer and saved answer string instead of the upstream LLM token-selection stage; no upstream implementation block was identified in the reviewed file.
- `scripts/clip_neurons.py`: a CLIP/SigLIP extension of the H-Neurons method; no H-Neurons source-code copying was established by this comparison.
- References to CETT, sparse classifiers, or suppression as a research method do not by themselves make every implementation using those ideas MIT-licensed.

### NeuronScope — design reference; no copied implementation identified in reviewed operations

Reviewed upstream: [`RudrenduPaul/NeuronScope@7b36f97577343709a54d62b5069b5551b73e5eee`](https://github.com/RudrenduPaul/NeuronScope/tree/7b36f97577343709a54d62b5069b5551b73e5eee), MIT (copyright Rudrendu Paul and Sourav Nandy, 2026). Compared its `neuronscope/core/trace.py`, `neuronscope/backends/transformer_lens.py`, and `neuronscope/schema.py` with OmniCortex's `scripts/interventions.py`.

The reviewed OmniCortex operations use a separate Hugging Face Transformers model wrapper and hook implementation; NeuronScope uses its TransformerLens backend and activation cache. The attribution calculation, activation summaries, patching options, response fields, and circuit flow also differ. No copied implementation blocks were identified in the reviewed operations or schema comparison. Similar operation names, the versioned JSON envelope, and shared interpretability concepts are not by themselves evidence that NeuronScope source code was copied.

Accordingly, this register records NeuronScope as a design/functional reference and preserves attribution, but does not currently identify `scripts/interventions.py` as MIT-derived code. This is limited to the reviewed files and pinned revisions; it is not a repository-wide clearance. The project rename is a separate attribution.

### Remaining source-review limits

Neither comparison audits every OmniCortex file, the full commit/PR history, generated code, or all contributors. Revisit the mapping if new upstream-derived code is found. Third-party source-derived files must remain separately identified in any future BSL Licensed Work manifest; the BSL proposal cannot replace their MIT obligations.


## 2026-12-17 contributor-attribution spot-check

GitHub path-history records show commits authored under the `claude` login with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` trailers in multiple files relevant to the proposed BSL Licensed Work and the H-Neurons adaptations:

| Path | Path-history result | Claude-attributed commits |
|---|---:|---|
| `scripts/classifier.py` | 3 commits | 1: `1900db3f9c64bf58faf1df6bebe55b45192cceb2` (CLIP/SigLIP H-Neurons extension) |
| `scripts/extract_activations.py` | 5 commits | 3: `6a22e4a008b917491b2804571b4b456d83872577`, `f4b7ae361ce0be384d1b1e06a8b54039c081a171`, `c084e47de72df4171a47dd70c2f578df8a6540c5` |
| `scripts/intervene_model.py` | 5 commits | 2: `f4b7ae361ce0be384d1b1e06a8b54039c081a171`, `c084e47de72df4171a47dd70c2f578df8a6540c5` |
| `scripts/collect_responses_lmstudio.py` | 2 commits | 1: `c084e47de72df4171a47dd70c2f578df8a6540c5` |
| `clients/kivy/omnicortex_client/app.py` | 4 commits | 3: `e6cf440d39ea04e5d09915d6f780893a4d1edaa1`, `01fcb271b90d900030accb3578c6905f7e432236`, `92eb6096933bc9b81857846edba74cc8a8170021` |
| `integrations/nemo_gym/omnicortex_testqa/app.py` | 1 commit | 1: `6526b37de2b5c6c312b7098ed8b8f2a4fcd9ad7f` |

Additional repository path-history samples found Claude-attributed commits in `docs/` (4 in the first 100 results) and `tests/` (2 in the first 100 results). The NeMo integration path is entirely represented by the Claude-attributed commit in the returned path history. The Kivy client and H-Neurons scripts contain both Claude-attributed and HelaFaye-authored commits.

This overlaps the source-adaptation findings above: H-Neurons MIT obligations remain attached to code adapted from upstream, while Git metadata separately records AI-tool participation in subsequent edits/extensions. Neither attribution determines whether the tool output is copyrightable, who owns it, or whether an assignment/license grant exists.

Before adopting any BSL 1.1 terms or defining a Licensed Work, obtain a human maintainer/rightsholder determination for the AI-assisted paths, preserve all applicable third-party notices, and map mixed-origin files at commit/hunk level where needed. The BSL proposal remains non-operative. These path-history samples are not a complete repository-wide contributor ledger or legal clearance.


## Maintainer authorship declaration and AI-assisted provenance

The maintainer identifies original, project-specific OmniCortex work that is not copied or adapted from third-party material and is not otherwise attributable to another rights holder as work the maintainer claims to have authored. This is a maintainer statement of claimed authorship, not an independent legal opinion or completed file-level ownership audit.

**Clarification of Git metadata:** the repository does contain commits that identify the `claude` account as author and committer and include `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` trailers. Some commit messages also include a Claude Code session reference. Those records must be preserved as provenance evidence. They are not being treated as a legal determination that an AI system is a human author, copyright owner, or licensor. The earlier wording that no software tool was designated as a "co-author" was too broad because it failed to distinguish Git metadata from the maintainer's legal position.

For every AI-assisted or AI-generated path proposed for a Licensed Work, separately determine: (1) which human-authored expression, selection, arrangement, or material modification is present; (2) which portions were generated by the model; (3) which Anthropic terms and account/service type applied when the output was created; and (4) whether the maintainer has the rights needed to grant the proposed license. A provider's contractual assignment of rights "if any" does not itself establish that a particular output contains copyrightable human authorship. See [Anthropic Consumer Terms, Section 4](https://www.anthropic.com/legal/consumer-terms), [Anthropic Commercial Terms, Section B](https://www.anthropic.com/legal/commercial-terms), and the [U.S. Copyright Office's January 29, 2025 summary of its AI copyrightability report](https://www.copyright.gov/newsnet/2025/1060.html).

Do not include AI-only or unresolved material in a positive BSL Licensed Work manifest merely because a maintainer supplied prompts, accepted a generated patch, or owns the repository. If the human-authorship and contractual-rights basis cannot be substantiated for a file or separable portion, keep it outside the BSL grant or replace it through a documented, independently authored implementation after legal review. This is a conservative scope rule, not a conclusion that any named AI-assisted file is necessarily uncopyrightable.

This declaration does not claim ownership of upstream-derived code, third-party libraries, models, datasets, assets, or material owned by another contributor. Those items remain separately classified under their applicable licenses and terms. The declaration also does not resolve the specific ComfyUI custom-node extension boundary described below.
## 2026-12-17 ComfyUI boundary verification

The current ComfyUI source was pinned for this review to [`Comfy-Org/ComfyUI@54b3ffae67eac45e521394004a2cdec39181b26f`](https://github.com/Comfy-Org/ComfyUI/tree/54b3ffae67eac45e521394004a2cdec39181b26f). Its root `LICENSE` blob `f288702d2fa16d3cdf0035b15a9fcbc552cd88e7` is the full GNU GPL version 3 text.

### What OmniCortex actually installs

The reviewed OmniCortex paths are:
- `plugins/comfyui/comfy.py`: lifecycle wrapper, URLs, clone/pull logic, virtual-environment and PyTorch selection, and copy of the local node package.
- `plugins/comfyui/install.py`, `node.py`, `run.py`, and `update.py`: clone/pull external ComfyUI and optional node repositories into an external `~/.omnicortex/comfyui` tree, then install requirements.
- `plugins/comfyui/comfy_nodes/omnicortex_nodes/__init__.py`: OmniCortex's custom-node classes. They declare the ComfyUI custom-node interface (`INPUT_TYPES`, `FUNCTION`, `CATEGORY`, `RETURN_TYPES`, and `NODE_CLASS_MAPPINGS`) and call OmniCortex Studio HTTP endpoints. The reviewed file does not import ComfyUI implementation modules or contain an identified copied ComfyUI code block.
- `plugins/comfyui/plugin.json` and `plugins/comfyui/page/index.html`: OmniCortex plugin metadata/UI, not ComfyUI upstream application source.

The installer does not vendor the ComfyUI repository into OmniCortex. It clones ComfyUI at install time, and its `update` action pulls the selected branch. The current installed source revision is therefore **not pinned** by this register. The optional ComfyUI-Manager and three LLM node packs are separately cloned and also need their own immutable revisions and license/notice review before any release image or reproducible build can include them.

This comparison is evidence that the reviewed OmniCortex files are a separately authored host-management wrapper and custom-node implementation, not a copy of ComfyUI source. It does **not** resolve whether a custom node installed into ComfyUI's extension directory is a GPL-3.0 derivative/combined work in the relevant distribution context. Keep the custom-node boundary as a legal review hold; do not place `plugins/comfyui/comfy_nodes/omnicortex_nodes/**` in the proposed BSL Licensed Work until resolved. If redistributing ComfyUI itself, comply with GPL-3.0 and its corresponding-source and notice obligations.

### Contributor history for the ComfyUI integration

Path history reports the GitHub `claude` author login and `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` trailer for three revisions of `plugins/comfyui/comfy.py`:
- `752af9e87ab3eaeb6e4001f7ddb83d4045471f31` — initial add-on/ComfyUI tab;
- `651411b6b548947e35d25a5f74b7ac6d0215018e` — rename;
- `f4b7ae361ce0be384d1b1e06a8b54039c081a171` — final rename/attribution update.

The custom-node file `plugins/comfyui/comfy_nodes/omnicortex_nodes/__init__.py` also has Claude attribution in `f4b7ae361ce0be384d1b1e06a8b54039c081a171`. This is Git metadata, not a determination of copyrightability, authorship, ownership or assignment. Include these paths in the same human maintainer/rightsholder review as the other AI-assisted files above.


## 2026-12-17 BSL distribution status

No OmniCortex version has been publicly distributed under BSL 1.1. The public pre-alpha source and artifacts remain subject to the interim rights-reserved notice, not the BSL proposal. Accordingly, no BSL Change Date has started. A future BSL release must set and record the exact Change Date for that version; it must not backdate that date to an earlier public source snapshot or pre-alpha publication.


---

## 2026-12-21 LittleBit GGUF serving artifact provenance

The current LittleBit serving/E2E artifact is not a direct SamsungLabs release. It is built and published by the independent [GeniusDevam/littlebit-gguf](https://github.com/GeniusDevam/littlebit-gguf) project at immutable commit `9b0078bc7514182fae98bd3fa6dd874ff0d2ec1c`, with llama.cpp pinned there to `6aee50801d091f78b3baacd505f5e95d8e8f6838`.

- The repository's `LICENSE` is MIT and applies to its software. Its README explicitly says model weights keep their own licenses.
- Its `littlebit-qwen3-0.6b-v1` release contains a trained LittleBit-2 Qwen3-0.6B checkpoint/GGUF. The project documentation identifies the checkpoint as CC BY-NC 4.0. Do not infer that the MIT license on the converter/runtime grants commercial rights to the checkpoint or to the upstream SamsungLabs implementation.
- The training notes describe a separate QAT recipe based on the LittleBit-2 Joint-ITQ initializer and SmoothSign, with a 0.55 target projection bit rate and FP16 GPU matmuls. This is not a SamsungLabs upstream checkpoint/training run.
- The base `Qwen/Qwen3-0.6B` model is separately identified as Apache-2.0 in the third-party training notes. The derivative checkpoint's own license and the CC BY-NC obligations attached to LittleBit implementation/assets still require their own analysis; the base-model license does not erase them.
- The GGUF filename's `q4_k` suffix describes Q4_K storage for non-LittleBit tensors such as embeddings/output head; the compressed LittleBit projection tensors use Q1_0. The format naming difference is not evidence of two different checkpoint identities.

The project reports poor small-model quality for this checkpoint relative to a dense Qwen3-0.6B Q8_0 reference; see [its published checkpoint results](https://github.com/GeniusDevam/littlebit-gguf#trained-qwen3-06b-against-same-size-models). Those measurements are upstream-reported and have not been independently reproduced by OmniCortex CI. Keep this artifact's source, model license, and measured quality separate from the SamsungLabs source pin entry above. No license posture or redistribution rights are changed by this note.


## 2026-12-24 LittleBit maintained-fork integration review

**OmniCortex migration branch base:** `main@836401c8587925595a39c4db3187cab3227af281`.
**Proposed implementation dependency:** `HelaFaye/LittleBit@b6acb8ef8159e4a394c43edaac54134b653435d9`.
**Parent/upstream provenance:** `SamsungLabs/LittleBit`; the fork currently matches parent `main` and contains 15 commits after the former OmniCortex pin `8d119d30b64c25f8750f82cceeb7bd0044221b78`.

The reviewed fork changes include default-deny `trust_remote_code`, `torch.load(weights_only=True)` without unsafe fallback, strict missing-parameter checks, Transformers 5 / Hub 1 compatibility, resumable checkpoints, teacher offload, and opt-in chunked KD loss. The trainer still hard-codes BF16; no MI50/gfx906 FP16/FP32 or physical hardware qualification is claimed.

The OmniCortex integration validator now requires the checkout `origin` to identify `HelaFaye/LittleBit`, the exact immutable commit, and a clean worktree. The fork retains CC BY-NC 4.0 and remains outside the proposed BSL Licensed Work. Checkpoint/model/tokenizer/dataset/GGUF terms remain separately applicable.

This is a bounded dependency-migration update, not a complete source-provenance audit. The historical 642-path register and the earlier source-review baseline above are not represented as current.

## 2026-12-24 AI-output allocation and individual-Licensor update

The working BSL structure now proposes the maintainer as Licensor in an **individual natural-person capacity**, limited to rights personally owned or validly controlled. U.S. law permits an individual copyright owner to license the rights they own; copyright initially vests in the human author under 17 U.S.C. § 201(a), § 201(b) addresses qualifying works made for hire, and a transfer of copyright ownership generally requires a signed writing under § 204(a). The final license must state the individual's verified full legal name. GitHub login/profile metadata is not used as proof of legal identity. This is a provisional structure, not a finding that every OmniCortex file is owned by the maintainer.

For Claude-assisted material, the current published [Anthropic Consumer Terms](https://www.anthropic.com/legal/consumer-terms) (effective 2025-10-08; § 4) cover individual Free/Pro/Max use, including Claude Code through those plans, and assign the user Anthropic's right, title and interest—**if any**—in Outputs. The published [Commercial Terms](https://www.anthropic.com/legal/commercial-terms) (effective 2025-06-17; § B) cover API and offerings that reference those terms; they say the Customer owns Outputs as between the parties and assign Anthropic's right, title and interest—**if any**. Anthropic's [Legal Center](https://www.anthropic.com/legal) listed these versions when checked on 2026-12-24. The specific terms and contracting party for each source session are still unverified: `claude.ai/code` session references and Git author/co-author fields do not establish whether a personal plan, business workspace, API account, or third-party cloud provider was used.

The assignment clause is useful contractual evidence, but it is not a copyrightability rule. If a model determined and executed the expressive elements without sufficient human authorship, there may be no U.S. copyright in that generated expression for Anthropic to assign. The maintainer cannot hold an AI-owned copyright on the AI's behalf. The maintainer may own copyright in their own code, sufficiently original expressive modifications, and qualifying creative selection, coordination, or arrangement of AI-assisted work. Prompts, feature requirements, review, or acceptance of a patch alone do not establish ownership of all model-generated expression. Employment, work-made-for-hire, joint-authorship, prior assignments, and other contributors' rights remain separate checks.

For each AI-attributed path, record two separate determinations:
1. **Copyright scope:** human-authored expression and modifications that may be protected; expression determined and executed by the model; original selection/arrangement; and third-party-derived portions.
2. **Contractual rights:** provider, service/account type, contracting party, terms version/date, and any express assignment of rights the provider actually holds.

Keep Git metadata as provenance, not a legal authorship label. The six Claude-introduced plugin packages are not automatically disqualified by that metadata, and they are not automatically cleared by the provider assignment. They remain candidates pending those two determinations, source review, dependency/asset review, and counsel. See [BSL-ADOPTION-DECISIONS.md](BSL-ADOPTION-DECISIONS.md), [17 U.S.C. §§ 201 and 204](https://www.copyright.gov/title17/92chap2.html), and the [U.S. Copyright Office's AI report summary](https://www.copyright.gov/newsnet/2025/1060.html).


## 2026-12-24 Claude Pro session confirmation

The maintainer confirms that **all Claude Code sessions contributing to OmniCortex and its plugin packages were performed through the maintainer's personal Claude Pro account**. For those sessions, use Anthropic's individual Consumer Terms as the contractual track; do not characterize them as API, Team, or Enterprise sessions absent contrary account evidence.

Anthropic's [Legal Center](https://www.anthropic.com/legal), checked 2026-12-24, lists Consumer Terms of Service dated 2025-10-08 and expressly says they govern individual Free, Pro, and Max plans, including Claude Code used through those plans. The published [Consumer Terms, § 4](https://assets.claude.com/ed7f1f94a2ecb7657fb4be5af6f66c66b38fb148.pdf), state that, subject to compliance, Anthropic assigns the user its right, title, and interest—**if any**—in Outputs. The terms also make the user responsible for Inputs and Actions. This supports the contractual-output-rights record for the confirmed Pro sessions, but does not create copyright in AI-only expression, establish human authorship, or clear third-party material.

**Historical-version limitation:** the source-history review identifies Claude-attributed commits in October and November 2026. The Legal Center currently lists the 2025-10-08 Consumer Terms as the Consumer Terms document, but a third-party change tracker reports a 2026-09-01 Consumer Terms change. That tracker is not an authoritative substitute for Anthropic's accepted terms. Before final license clearance, preserve the account's accepted-terms record or an authoritative archived copy applicable to the relevant sessions and reconcile the September 2026 report. Do not state that the 2025-10-08 PDF is conclusively the version accepted for every historical session solely from today's Legal Center listing.

For each affected path, continue to record separately: (1) the human-authored expression, original modifications, and creative selection/arrangement; (2) model-generated expression and any uncopyrightable portions; (3) third-party code, assets, data, and dependencies; and (4) the contractual service/account and terms evidence. The personal Pro confirmation resolves the previously open account/service-type question, not the file-level authorship, scope, or third-party clearance questions.

Sources checked 2026-12-24: [Anthropic Legal Center](https://www.anthropic.com/legal); [Anthropic Consumer Terms, § 4](https://assets.claude.com/ed7f1f94a2ecb7657fb4be5af6f66c66b38fb148.pdf); [third-party September 1, 2026 change record](https://terms.fru.dev/changes/45) (lead requiring authoritative reconciliation, not relied on as governing contract).
