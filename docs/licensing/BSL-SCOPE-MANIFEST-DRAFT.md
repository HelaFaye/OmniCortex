# OmniCortex BSL 1.1 scope manifest — working draft

> **NOT AN OPERATIVE LICENSE OR FINAL LICENSED WORK MANIFEST.**
>
> This inventory is a review aid for defining a future, version-specific BSL 1.1 Licensed Work. It does not license this repository, any release, or any listed candidate file. No root `LICENSE`, source headers, or BSL release should be created from this draft alone.

**Review date:** 2026-12-25 (distribution-history status updated; the source baseline below remains historical)  
**Repository baseline:** `main@a309ef25ff733f9c0e52151e8dce3e180c56cdbc`  
**Baseline tree:** 641 tracked files  
**Proposed license:** Business Source License 1.1  
**Proposed Additional Use Grant:** Production Use permitted for independent Personal Use and Organization Groups with annual worldwide consolidated Gross Receipts below US$2,000,000  
**Proposed Change License:** `GPL-2.0-or-later`  
**Licensor:** unresolved; a legal person/entity must be named in the final license  
**Licensed Work version:** not selected  
**First BSL distribution:** unresolved; a temporary root BUSL-1.1 license appeared on `main` on 2026-12-25; verify visibility, recipient access and distribution  
**Change Date:** not established; the temporary root text specified 2030-12-25, but counsel must assess whether any BSL distribution occurred and what date applies

## 1. Scope rule

The future BSL Licensed Work must be a positive, version-specific list of exact files whose copyright and licensing rights the named Licensor owns or is authorized to grant. A directory name, repository visibility, commit author field, build inclusion, runtime dependency, or integration relationship does not by itself establish that a file belongs in the Licensed Work.

The final manifest should record, for every included file:

- exact repository-relative path;
- content hash at the release commit;
- rights holder and basis for the Licensor's authority;
- source/provenance classification and exact upstream reference, if any;
- applicable third-party notices or retained license obligations;
- explicit inclusion approval.

Do not use broad directory globs as the final legal scope. If a file changes after the manifest is approved, the new version must be reviewed and its manifest refreshed.

## 2. Maintainer authorship declaration

The maintainer identifies original, project-specific OmniCortex work that is not copied or adapted from third-party material and is not otherwise attributable to another rights holder as the maintainer's own work. No software tool or service is designated as an author, co-author, contributor, copyright holder, or licensor for that original project-specific work.

This declaration is limited to original project-specific material. It does not claim ownership of upstream-derived source, third-party libraries, models, datasets, weights, fonts, artwork, or other assets. It does not change the rights attached to valid earlier grants or the terms applicable to third-party material.

## 3. Exact-path inventory and initial classification

The companion [`FILE_SCOPE_REGISTER.csv`](FILE_SCOPE_REGISTER.csv) lists all **642 tracked blob files** present at source commit `08b944e17dfb10176de097ff5f3f7a987b1f92e9`, with each path's Git blob SHA, file mode, byte size and initial review disposition. The CSV is a reproducibility aid. Its categories are triage labels based on path, extension and already established exclusions; they are **not** a completed human source review, ownership finding, license determination or approval for inclusion. The CSV itself was created after the source commit and is not one of those 642 baseline entries.

Initial counts: 303 candidate-code review; 92 documentation-content review; 136 test/fixture review; 29 build/config/dependency review; 20 data/model/fixture review; 21 asset/generated-content review; 12 external-model integration review; 8 llama.cpp/tool/binary review; 7 installer/shell entrypoint review; 7 other external integration review; 5 known MIT-adapted exclusions; 1 third-party MIT notice; and 1 ComfyUI GPL extension legal hold. All candidate and review categories remain unapproved pending file-level provenance and rights review.

## 4. Candidate review queues — not yet included

The following areas contain potential original OmniCortex work, but none is included automatically. Every file must be reviewed for upstream origin, human contribution history, generated content, third-party notices, and distribution context before it can appear in the final BSL manifest.

| Candidate area | Review treatment |
|---|---|
| `scripts/**` | Review file by file; exclude the H-Neurons-adapted paths listed in Section 4 unless a separate rights analysis authorizes a different treatment. |
| `viz/**`, `web/**`, `remote/**` | Candidate original application/service code; inspect individual files, embedded assets, generated resources, and package/runtime boundaries. |
| `clients/**` and `plugins/godot-client/**` | Candidate client code; review source, generated UID/assets, runtime dependencies, and platform packaging separately. |
| `extension/**` | Candidate browser-extension code; inspect bundled JavaScript, build output, third-party libraries and browser-store packaging. |
| `plugins/**` outside the ComfyUI custom-node hold | Candidate plugin/integration code; review each host API and any copied or adapted code individually. |
| `integrations/**`, `profiles/**` | Candidate integration/configuration work; check upstream templates, examples, model-specific content and embedded third-party files. |
| `llama-tools/**` | Review local wrappers and scripts separately from llama.cpp source, compiled binaries and linked dependency closure. |
| `tests/**`, `browser_tests/**`, `qa/**`, `data/**`, `tok/**` | Do not automatically classify fixtures, corpora, tokenizers, generated data, models or test assets as project-owned source; determine their own source and terms. |
| `docs/**`, root documentation and project metadata | Decide whether documentation is included under BSL or receives a separate documentation license. Preserve copied upstream documentation and third-party notices. |
| `.github/**`, `docker/**`, root configuration/build files | Review configuration, workflow snippets, actions, container base images, package manifests and copied examples; their presence in the repository does not make all dependencies part of the Licensed Work. |

## 5. Known exclusions and legal holds

| Material or exact path | Current license / boundary | Required treatment |
|---|---|---|
| `scripts/classifier.py` | H-Neurons-adapted pipeline code; upstream MIT obligations | Keep the H-Neurons copyright and permission notice. Exclude from the BSL manifest unless a separate rights analysis establishes a lawful and clearly documented scope that preserves all prior MIT rights. |
| `scripts/extract_activations.py` | H-Neurons-adapted pipeline code; upstream MIT obligations | Same as above. |
| `scripts/oc_common.py` | H-Neurons-adapted shared pipeline code; upstream MIT obligations | Same as above. |
| `scripts/intervene_model.py` | H-Neurons-adapted intervention workflow; upstream MIT obligations | Same as above. |
| `scripts/collect_responses_lmstudio.py` | H-Neurons-adapted collection stage; upstream MIT obligations | Same as above. |
| `docs/licensing/third-party/H-NEURONS-MIT.txt` | Retained verbatim upstream MIT license notice | Third-party notice only; not OmniCortex's root license and not part of the BSL Licensed Work. |
| `plugins/comfyui/comfy_nodes/omnicortex_nodes/**` | GPL-3.0 host/extension relationship unresolved | Exclude pending qualified legal review of the custom-node extension and distribution boundary. Do not infer that HTTP separation or lack of copied ComfyUI source settles the question. |
| External ComfyUI application, ComfyUI-Manager and optional node packs | Separate repositories and licenses; runtime revision currently not pinned | Do not include in the BSL Licensed Work. Pin exact versions and meet their own license/notice conditions for each distribution. |
| HelaFaye/LittleBit fork at `b6acb8ef8159e4a394c43edaac54134b653435d9` (parent: SamsungLabs/LittleBit) | Inherits CC BY-NC 4.0 | Keep outside BSL scope; preserve parent attribution and all noncommercial conditions. Fork ownership does not remove upstream rights, and the BSL Additional Use Grant cannot grant commercial rights to this implementation. |
| LittleBit checkpoints, Qwen3 base weights, tokenizers, datasets and adapters | Per-model/per-asset terms; the identified Qwen3 base-model terms are Apache-2.0 | Exclude unless each immutable artifact, license, source and hash is identified and independently cleared. Do not conflate LittleBit checkpoint terms with Qwen3 base-model terms. |
| llama.cpp source/tools and statically linked binaries | Upstream MIT at repository level; nested dependencies have separate terms | Do not assume the repository-level MIT license covers every packaged binary or static-link dependency. Keep separate and provide artifact-specific notices/SBOMs. |
| Python packages, Kivy/Android runtimes, browser libraries, OS packages, containers and base images | Per-component licenses | Not part of the BSL Licensed Work merely because installed or packaged by OmniCortex. Generate resolved-version SBOMs/notices for each artifact. |
| User-provided files, imported weights, private datasets and downloaded assets | User/third-party ownership and terms | Exclude unless separately identified and authorized for the intended distribution. |

## 6. Version and distribution record

No verified first public distribution under BSL 1.1 is currently established. A temporary root BUSL-1.1 `LICENSE` and `NOTICE` appeared on `main` in the 2026-12-25 adoption sequence (ending at `7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c`) and are removed by the corrective branch. GitHub metadata reported the repository as private on 2026-12-25, but that observation does not establish historical visibility, collaborator access, copies, downloads, or distribution to other recipients. The first public BSL distribution date and any resulting Change Date are therefore **unresolved**. Qualified counsel must assess whether the temporary license was publicly distributed or otherwise furnished to recipients, whether any copies or artifacts carried it, and what rights may have arisen. Do not assert that no BSL Change Date started, or calculate one, until those facts and the legal effect have been reviewed. Earlier pre-adoption source snapshots do not by themselves establish a BSL distribution.

For a future BSL-covered version, complete this record before first public distribution:

| Field | Required value |
|---|---|
| Release/version identifier | To be selected |
| Release commit | Exact immutable Git commit |
| Licensed Work manifest | Exact approved path/hash manifest |
| Named Licensor | Full legal name of person/entity authorized to license every included file |
| First public BSL distribution date | Actual date of first public distribution under BSL 1.1 |
| Change Date | Exact date in the completed standard BSL text; no later than the BSL 1.1 maximum |
| Change License | GPL-2.0-or-later, subject to final compatibility review |
| Additional Use Grant | Final counsel-reviewed text and scope |
| Third-party notices/SBOM | Exact release-specific artifacts and hashes |

Do not calculate a Change Date from an earlier pre-adoption GitHub publication, source snapshot, or pre-alpha artifact merely because it was public under the interim notice. However, do not assume there was no BSL distribution during the 2026-12-25 temporary-license interval; establish visibility, recipient access, copies and applicable legal effect first.

## 7. Remaining gates

1. Complete file-by-file provenance and contribution review for the candidate areas above.
2. Confirm the legal identity of the Licensor and the maintainer's authority to license each included file.
3. Resolve the historic README wording and any valid earlier grants without purporting to revoke prior rights.
4. Obtain a qualified legal determination for the ComfyUI custom-node boundary or permanently exclude those files.
5. Build each supported release artifact and generate its actual SBOM and third-party notice bundle.
6. Have qualified software-licensing counsel review the Additional Use Grant, Gross Receipts definitions/accounting, production-use boundary, automatic termination consequences and Change License compatibility.
7. Only after those gates, create the final exact-path/hash manifest and complete the unmodified BSL 1.1 standard text with the permitted parameters.

**Current disposition:** BSL 1.1 remains the selected target proposal. This draft manifest does not establish the Licensed Work and does not authorize distribution or production use.

## 2026-12-24 LittleBit fork clarification

OmniCortex now proposes to consume the maintained `HelaFaye/LittleBit` fork at `b6acb8ef8159e4a394c43edaac54134b653435d9`, currently identical to the parent SamsungLabs/LittleBit `main`. The fork inherits CC BY-NC 4.0 and remains excluded from the BSL Licensed Work. This dependency update does not change checkpoint, base-model, tokenizer, dataset or GGUF asset terms. The 642-path register above remains a historical inventory baseline, not a regenerated current-main source manifest.