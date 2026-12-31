# BSL coverage and rights-clearance audit

**Status:** preliminary; not a completed software bill of materials or legal opinion  
**Historical repository baseline inspected:** `main` at `97e779104f148236f97030a3dc7e92fdf8228265` (the original audit snapshot; current main is recorded in the 2026-12-17 refresh below)  
**Draft branch:** `licensing/busl-1.1-draft`  
**Last reviewed:** 2026-12-25

## Executive finding

OmniCortex is not ready for a root-level Business Source License 1.1 grant. The repository contains original code, upstream-derived work, optional integrations, third-party dependency declarations, and release artifacts with independent license obligations. There is no root `LICENSE`, `NOTICE`, or `THIRD_PARTY_NOTICES.md`; the README's former statement "MIT, following upstream H-Neurons" does not identify a precise file-level scope.

The maintainer identifies original, project-specific work not copied or adapted from third-party material and not otherwise attributable to another rights holder as their own. The actual file/path manifest remains a release blocker because the repository also contains upstream adaptations, integrations and separately licensed components.

## BSL distribution status

No verified first public distribution under BSL 1.1 is currently established. A temporary root BUSL-1.1 `LICENSE` and `NOTICE` appeared on `main` in the 2026-12-25 adoption sequence (ending at `7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c`) and are removed by the corrective branch. GitHub metadata reported the repository as private on 2026-12-25, but that observation does not establish historical visibility, collaborator access, copies, downloads, or distribution to other recipients. The first public BSL distribution date and any resulting Change Date are therefore **unresolved**. Qualified counsel must assess whether the temporary license was publicly distributed or otherwise furnished to recipients, whether any copies or artifacts carried it, and what rights may have arisen. Do not assert that no BSL Change Date started, or calculate one, until those facts and the legal effect have been reviewed. Earlier pre-adoption source snapshots do not by themselves establish a BSL distribution.

## Exact-path inventory

The preliminary [`BSL-SCOPE-MANIFEST-DRAFT.md`](BSL-SCOPE-MANIFEST-DRAFT.md) defines the approach, while [`FILE_SCOPE_REGISTER.csv`](FILE_SCOPE_REGISTER.csv) records 642 tracked paths with Git blob SHAs at source commit `08b944e17dfb10176de097ff5f3f7a987b1f92e9`. Its initial labels are path-based triage only; they do not establish authorship, provenance, license, ownership or Licensed Work inclusion. The final manifest must be reviewed and approved file by file.

## Separate license conditions — Licensed Work versus dependencies and assets

**Current legal state:** OmniCortex has no operative root project license. The Business Source License 1.1 (BSL) and its parameters described below are proposals only. Until the rights holder, contributors, and exact Licensed Work manifest are approved, no reader should treat the BSL draft as a grant for the repository or its release artifacts.

The BSL, if adopted, can cover only the specifically identified work the Licensor owns or is authorized to license. It cannot absorb third-party code, research adaptations, models, datasets, external applications, package dependencies, or binaries merely because OmniCortex calls, installs, wraps, or distributes them.

| Material | Separate license / condition | Required handling |
|---|---|---|
| Original OmniCortex-authored source selected for a future Licensed Work | **BSL-1.1 proposal only** | Define a file/path manifest and rights holder first. The draft's US$2,000,000 worldwide consolidated Gross Receipts threshold and `GPL-2.0-or-later` Change License are not operative until approved. Apply the final Additional Use Grant and Change Date only to that defined work and version. |
| H-Neurons-adapted pipeline files | **MIT-derived/adapted source** | Preserve the MIT copyright and permission notice for `scripts/classifier.py`, `scripts/extract_activations.py`, `scripts/oc_common.py`, `scripts/intervene_model.py`, and `scripts/collect_responses_lmstudio.py`. A BSL root license must not erase these obligations; keep them outside the BSL scope unless counsel clears a lawful separate treatment. |
| NeuronScope comparison | **MIT upstream reference; no copied implementation blocks identified in the reviewed operations** | Retain attribution as a design/functional reference. Do not label the reviewed `scripts/interventions.py` MIT-derived solely because it implements similar concepts. The comparison is limited to the stated pinned files and is not repository-wide clearance. |
| LittleBit fork source and LittleBit checkpoints | **CC BY-NC 4.0**, inherited by `HelaFaye/LittleBit` from SamsungLabs/LittleBit, independently of OmniCortex | Preserve parent attribution and license notices. The noncommercial condition remains; a fork or repository move does not remove it, and the BSL cannot grant commercial rights in LittleBit source or checkpoints. Record the exact fork/checkpoint revision and hashes. |
| Qwen3 base model and related tokenizer/data assets | **Separate model, tokenizer, dataset, and artifact terms**; the identified Qwen3 base-model terms are Apache-2.0 | Verify each actual file/revision and its model card. Do not assume the base-model license replaces LittleBit's checkpoint terms or vice versa. |
| ComfyUI application | **GPL-3.0** at the pinned upstream source snapshot | If the application is redistributed, comply with GPL-3.0, including applicable license, notice, and corresponding-source obligations. Keep optional Manager/LLM node packs separately inventoried and pinned. |
| OmniCortex ComfyUI custom nodes | **GPL-3.0 extension/combined-work boundary unresolved** | Do not put these files in the BSL Licensed Work or distribute a combined package on an assumed license theory until counsel resolves the extension boundary. The fact that the reviewed node code calls Studio over HTTP and did not copy ComfyUI implementation does not settle the legal question. |
| llama.cpp tools and binaries | **MIT at upstream repository level**, with separate licenses for vendored dependencies and static-link closure | Retain upstream and nested dependency notices; inspect the actual binaries in each release. |
| Python packages, Kivy/Android runtime, browser extensions, remote agent, containers, and OS packages | **Per-component/per-artifact licenses** | Resolve exact versions and generate an SBOM/notice bundle from each actual release archive, APK, extension, and container. |
| Models, checkpoints, weights, datasets, tokenizers, adapters, and user-provided inputs | **Per-asset terms** | Exclude from any project-wide grant unless individually identified and licensed for the intended use. |

### BSL conditions are not dependency licenses

The draft BSL applies only to the defined Licensed Work. Its Additional Use Grant and Change License do not amend or waive conditions attached to included dependencies. The proposed `GPL-2.0-or-later` Change License permits a GPL-3.0 path; Apache-2.0 is compatible with GPL-3.0 but not GPL-2.0-only. If Apache-2.0 material is part of a combined work after the Change Date, the GPL-3.0 option—not GPL-2.0-only—would be required for that combined work, assuming all other included components are compatible and their conditions/notices are met. Before the Change Date, the BSL terms and each third-party component's own conditions still apply. This is not blanket permission to combine or relicense all dependencies.

## Verified repository facts

- The recursive Git tree for the inspected baseline contained 656 entries and was not truncated.
- No root or nested files named `LICENSE`, `LICENCE`, `COPYING`, `NOTICE`, or `THIRD_PARTY_NOTICES` were found in that tree.
- The only `AGENTS.md` found was at repository root.
- The 100 most recent commit records returned Alisha Faye as commit author. This is useful evidence but does not establish the complete authorship history, copyright ownership, or rights in imported/adapted code.
- The README at the inspected baseline ended with "MIT, following upstream H-Neurons." No full MIT license text accompanied that project-wide statement.
- `docs/CREDITS.md` distinguishes research/method references from code usage in places, but it is not a file-level software provenance inventory or a distribution SBOM.
- The maintained HelaFaye/LittleBit fork is documented as an external implementation inheriting CC BY-NC 4.0 from SamsungLabs/LittleBit and is invoked by OmniCortex tooling; this project cannot grant commercial rights to it.
- ComfyUI is cloned and installed separately by the optional integration, but OmniCortex also includes Python custom-node source that is installed in ComfyUI's custom-node directory. The legal status of that extension boundary has not been resolved.
- Release workflows package static llama.cpp tools, a remote agent, browser extensions, and Android APK artifacts. Each artifact has its own dependency and notice analysis requirements.

## Preliminary coverage classification

| Material or area | Proposed treatment | Evidence / work remaining |
|---|---|---|
| OmniCortex-authored core Python, web UI, Studio, CLI, and service code | Candidate for BSL Licensed Work | Confirm copyright holder and inspect source for copied/adapted upstream code; generate a reviewed path manifest. |
| OmniCortex-authored documentation and tests | Candidate, but decide whether documentation is included | Confirm ownership; consider a separate documentation license rather than applying software terms to prose. |
| H-Neurons-derived portions | Keep separately identified; exclude from any BSL Licensed Work unless their MIT-derived material is separately licensed or the scope is otherwise legally cleared | `SOURCE_REGISTER.md` maps the reviewed adapted pipeline files and retains the exact upstream MIT notice. The comparison is scoped; review remaining H-Neurons-related paths and history before finalizing a file manifest. |
| `scripts/interventions.py` / NeuronScope attribution | Reviewed operations currently treated as a distinct implementation; retain attribution | The pinned `trace.py`, TransformerLens backend and schema were compared in `SOURCE_REGISTER.md`; no copied implementation blocks were identified in the reviewed operations/schema. This bounded comparison is not repository-wide clearance. |
| llama.cpp source, vendored subcomponents, and statically linked binaries | Keep separately licensed; exclude from BSL Licensed Work | The release build compiles and packages llama.cpp tools. Audit the exact pinned source, vendor build graph, notices, and each binary. |
| LittleBit source and implementation | Exclude | External pinned HelaFaye/LittleBit fork inherits CC BY-NC 4.0 from SamsungLabs/LittleBit as documented in `docs/LITTLEBIT.md`; the OmniCortex license cannot remove its noncommercial condition. |
| ComfyUI itself | Exclude | Installed separately; upstream ComfyUI is GPL-3.0. |
| OmniCortex ComfyUI custom nodes | Blocked pending legal review | Included in this repository and copied into ComfyUI's custom-node extension area. Determine whether distribution/loading creates a combined or derivative work under GPL-3.0; no conclusion is asserted here. |
| Python packages and optional dependencies | Separately licensed; not covered by root BSL grant | The dependency manifests include packages under Apache-2.0, MIT, BSD, MPL and other licenses. Need a resolved-version SBOM and notice bundle for each distribution. |
| Kivy desktop/Android app and APK dependencies | Separately licensed components remain excluded | Inspect the actual packaged APK and Python-for-Android/Java/Maven artifacts. Build manifests alone are insufficient to identify all packaged notices. |
| Browser extensions and JavaScript loaded from CDNs | Separate license and provenance review | Identify bundled files, external runtime loads, and applicable library notices; do not infer licenses from package names. |
| Model weights, checkpoints, datasets, tokenizers, and Hub downloads | Excluded unless separately identified and licensed | Each model, dataset, tokenizer, and asset retains its own terms. The BSL grant cannot grant rights the project does not own. |
| Generated binaries, wheels, containers, and packaged release assets | Mixed distribution; requires artifact-level license bundle | A source-code BSL file alone does not satisfy every third-party notice obligation for a combined distribution. |

## BSL-specific compatibility findings

1. BSL 1.1's standard grant permits copying, modification, derivative works, redistribution, and non-production use. The Additional Use Grant may add limited production permission, but it must not further restrict the standard grant.
2. The Change License must be GPL version 2 or later, or a license compatible with GPL version 2 or later. The current proposal is GPL-2.0-or-later.
3. Before the Change Date, a mixed work is subject to both the BSL terms and the other component licenses. Combining BSL code with GPL-covered code can be difficult because the BSL production-use limitation is not permitted by GPL; publishing BSL source does not convert it into GPL software. Keep the Licensed Work boundary and distribution context explicit (see the [MariaDB BSL adoption FAQ](https://mariadb.com/bsl-faq-adopting/)).
4. The BSL applies separately for each version. A Change Date no later than the fourth anniversary of first public distribution must be recorded for each version.
5. BSL 1.1's standard Terms, Covenants, and Notice must not be rewritten. Only the permitted parameter fields and an Additional Use Grant that does not impose extra restrictions may be supplied.
6. BSL 1.1 provides that any use of the Licensed Work in violation of the License automatically terminates the recipient's rights for the current and all other versions. The standard text does not provide a general notice-and-cure period; do not import a cure period from a custom-license draft. A later below-threshold revenue assessment does not itself reinstate rights after termination.

## Maintainer decisions still required

The following policy choices affect the final BSL scope or user permissions. The draft retains the current proposal until the maintainer chooses otherwise; no operative terms are being changed by this table.

| Decision | Option A | Option B | Current recommendation / consequence |
|---|---|---|---|
| **Named Licensor** | The individual copyright holder licenses the approved work in their personal legal capacity. | A company or other legal entity licenses work it owns or controls. | **Must be confirmed before finalization.** Use the actual legal person/entity with authority over every included file; a GitHub username or repository owner string is not enough. Do not guess or fill the placeholder. |
| **Documentation scope** | Include selected project-authored docs in the BSL Licensed Work. | Keep documentation out of the software BSL manifest and select a separate documentation license (for example, CC BY 4.0) after a separate review. | **Recommend B.** This avoids applying the production-use restriction to manuals and research notes. The documentation license is not yet selected. |
| **Gross Receipts breadth** | Keep the current definition counting grants, research grants, appropriations, donations, sponsorships, dues and other income of the worldwide Organization Group. | Exclude some restricted research/education grants or public funds, or count only receipts tied to production/commercial use. | **Maintainer decision required.** Option A is the current draft and is easier to measure consistently, but it may make large universities, public bodies and nonprofits ineligible for live operational Production Use even where funding is unrelated. The existing non-production research, development and teaching exceptions remain available regardless of receipts. |
| **ComfyUI custom nodes** | Keep `plugins/comfyui/comfy_nodes/omnicortex_nodes/**` excluded and under legal hold. | Seek a separate GPL-3.0-compatible distribution/license for the custom nodes, or detach/remove the integration. | **Recommend keep excluded pending counsel.** Do not include these paths in BSL or distribute them as a combined ComfyUI package based only on the HTTP boundary. |
| **Future outside contributions** | Keep the first BSL Licensed Work maintainer-only; accept no outside code into its manifest without a separate written grant. | Adopt a contributor agreement (or reviewed contribution terms) that expressly permits distribution under BSL and the Change License. | **Recommend A for the first cleared version; B before inviting outside code contributions.** A DCO sign-off is not automatically a copyright assignment. |
| **Historical README MIT wording** | Treat the old blanket wording as ambiguous and preserve any earlier valid grants while applying a clearly scoped future license. | Assert that no valid project-wide MIT grant ever arose. | **Do not choose without counsel.** The current interim notice correctly avoids claiming retroactive revocation or deciding the legal effect of prior publication. |

### Selected parameters that are not currently in contention

The working policy remains **BSL 1.1**, the **US$2,000,000** worldwide consolidated Gross Receipts threshold, and **GPL-2.0-or-later** as the Change License. BSL 1.1 permits a GPL 2.0-or-later Change License, and the `-or-later` option provides a GPLv3 route where a combined work includes Apache-2.0 material; Apache-2.0 is compatible with GPLv3 but not GPLv2-only. This does not resolve any pre-Change-Date mixed-license issue or authorize bundling excluded dependencies. See the [official BSL 1.1 text](https://mariadb.com/bsl11/) and [Apache Software Foundation's GPL compatibility note](https://www.apache.org/licenses/GPL-compatibility).

## Required follow-up, in order

1. Extend source-level and commit/hunk-level provenance review to the remaining upstream-derived, generated, copied and otherwise unclassified paths not covered by the completed H-Neurons and NeuronScope comparisons.
2. Enumerate every source file proposed for the Licensed Work and assign one status: project-owned candidate, third-party licensed, adapted/upstream-derived, generated, external integration, or unresolved.
3. Verify all contributors and contributions across the complete Git history and pull-request record; obtain any required assignments, CLAs, or BSD-compatible contribution grants. The inspected 100-commit sample is not a complete ownership audit; recent commit-author metadata alone is not sufficient.
4. Resolve the GPL-3.0 boundary for ComfyUI custom nodes and any other GPL-linked components.
5. Build exact release artifacts and generate SBOMs/notices for platform bundles, browser extensions, Android APKs, PyInstaller agent, and statically linked llama.cpp binaries.
6. Decide the BSL scope, Licensor identity, documentation treatment, currency conversion source, multi-year grant accounting, partial-year annualization, and threshold transition rules with counsel.
7. Publish a version-specific Licensed Work manifest and only then finalize the BSL parameters and source-file notices.

## Release gate

Do not remove the licensing hold in `docs/RELEASE_HANDOFF.md`, publish a usable v0.1.0 release, or place a BSL license at repository root until:
- a qualified rights holder is named;
- all covered files and contributions are cleared;
- third-party component boundaries and required notices are verified;
- the BSL Additional Use Grant and Change License are approved by counsel; and
- the exact release source and artifacts have matching license/notice documentation.


## 2026-12-17 addendum — current main and source register

**Main reviewed in this earlier 2026-12-17 addendum:** `adf932704803756dd7126d66b8dcafc95187be29`. This was the review point for that addendum, not the current default-branch head; the latest main refresh is recorded below.

The current source inventory is in [`SOURCE_REGISTER.md`](SOURCE_REGISTER.md). It confirms these points and leaves them open:

- The first addendum recorded NeuronScope source comparison as pending. The subsequent 2026-12-17 comparison in `SOURCE_REGISTER.md` inspected `core/trace.py`, the TransformerLens backend and schema against `scripts/interventions.py`; no copied implementation blocks were identified in the reviewed operations. That bounded result does not clear unreviewed files or full history.
- H-Neurons remains a credited research lineage and MIT source repository. Method attribution alone does not prove source copying or authorize a project-wide MIT license.
- OmniCortex ComfyUI custom-node source remains in this repository and is installed into ComfyUI's custom-node extension area. No final GPL-3.0 combined-work determination is made.
- At the original 2026-12-17 source-register review point, the LittleBit checkout was external at `8d119d30b64c25f8750f82cceeb7bd0044221b78` and declared CC BY-NC 4.0. The 2026-12-24 migration now proposes `HelaFaye/LittleBit@b6acb8ef8159e4a394c43edaac54134b653435d9`, which inherits the same license. Model/checkpoint, base-model, tokenizer and dataset terms remain separate.
- v0.1.1 release assets include native archives, Android APK and browser extensions, but this update has not generated or verified a complete artifact-level SBOM/notice bundle.
- The BSL draft, US$2,000,000 threshold and `GPL-2.0-or-later` Change License remain proposals only.

No root `LICENSE`, SPDX headers, `.reuse/dep5`, version-specific Licensed Work manifest or new release artifact was added. The root license hold remains in force.


## 2026-12-17 addendum — source comparisons completed in part

This addendum refines the preliminary H-Neurons and NeuronScope findings above; it does not remove the licensing hold.

- **H-Neurons:** exact pinned upstream MIT text is retained at `docs/licensing/third-party/H-NEURONS-MIT.txt`. The source register maps the current adapted pipeline files: `scripts/classifier.py`, `scripts/extract_activations.py`, `scripts/oc_common.py`, `scripts/intervene_model.py`, and `scripts/collect_responses_lmstudio.py`. Preserve the MIT notice for those adapted files. `scripts/sample_balanced_ids.py`, `scripts/make_answer_tokens.py`, and `scripts/clip_neurons.py` remain separately classified; method or behavior similarity alone is not treated as copied code.
- **NeuronScope:** the exact pinned `core/trace.py`, TransformerLens backend and schema were compared with OmniCortex's `scripts/interventions.py`. The reviewed implementation uses a distinct Hugging Face backend and materially different calculations, summaries and interventions; no copied implementation blocks were identified in the reviewed operations. Keep attribution as a design/functional reference, but do not classify the reviewed file as MIT-derived on current evidence.
- These are bounded source comparisons, not a full repository or Git-history audit. All remaining H-Neurons/NeuronScope-derived or generated material must be checked before a final Licensed Work manifest. The ComfyUI GPL-3.0 custom-node boundary, LittleBit CC BY-NC restrictions, contributor/rightsholder clearance, BSL draft terms, and artifact-specific SBOM/notices remain release blockers.

The source register records exact revisions, path-level treatment, comparison scope and limitations. It is not legal clearance.


## 2026-12-17 addendum — refreshed default branch and mixed-license compatibility

**Current default branch reviewed:** `main@ab275b86fcd83aba854e00503f6db4274bc95530`. The historical audit snapshot and earlier `adf932704803756dd7126d66b8dcafc95187be29` review point above are retained as dated evidence, not represented as the current head. Contributor-attribution follow-up PR #53 merged on 2026-12-17 at `a309ef25ff733f9c0e52151e8dce3e180c56cdbc` (PR head `e317cffa29b5d6815915594ece28218cfa4cb4d8`). Its merge-push test run is `50036739127`; see `docs/STATUS.md` for the job-level closeout. The licensing hold remains in force.

The refreshed `docs/licensing/SOURCE_REGISTER.md` records the current baseline and the source-comparison limits. The following remain unchanged: there is no root operative `LICENSE`; the BSL 1.1 draft and US$2,000,000 Additional Use Grant remain proposals; the ComfyUI custom-node extension boundary remains unresolved; LittleBit source/checkpoint terms remain separate; and release-specific SBOMs/notices are incomplete.

### Apache-2.0 and `GPL-2.0-or-later`

Apache-2.0 is compatible with GPL-3.0 but not with GPL-2.0-only. The proposed BSL Change License is `GPL-2.0-or-later`, which permits a GPL-3.0 path. If Apache-2.0 material is included in a combined work after the Change Date, the GPL-3.0 option—not GPL-2.0-only—would be needed for that combined work, provided all other included components are compatible and their license conditions/notices are met ([Apache Software Foundation compatibility note](https://www.apache.org/licenses/GPL-compatibility)).

This does not make a pre-Change-Date BSL distribution automatically compatible with Apache-2.0 or other third-party terms. A mixed work before the Change Date must satisfy both the BSL terms and the other component licenses. Whether Apache-2.0 files belong inside the defined BSL Licensed Work or should be kept outside as separately licensed material remains unresolved and requires counsel review. The `-or-later` suffix is not blanket permission to relicense or combine every dependency.

The root licensing hold remains in force. No root `LICENSE`, source headers, file manifest, or release artifacts were created by this review.


## 2026-12-17 BSL policy selection and current-main refresh

The selected proposal remains BSL 1.1 with the US$2,000,000 worldwide consolidated Gross Receipts threshold for the Additional Use Grant's Production Use permission and `GPL-2.0-or-later` as the Change License. These are draft policy choices, not an operative grant.

The current main reviewed for this update is `a309ef25ff733f9c0e52151e8dce3e180c56cdbc`; its recursive Git tree contains 641 entries. No root `LICENSE`, `LICENCE`, `COPYING`, `NOTICE` or `THIRD_PARTY_NOTICES` file is present. The version-specific Licensed Work manifest, rights-holder confirmation, ComfyUI boundary decision, artifact-level SBOM/notices and counsel review remain release gates. The preliminary [`BSL-SCOPE-MANIFEST-DRAFT.md`](BSL-SCOPE-MANIFEST-DRAFT.md) and [`FILE_SCOPE_REGISTER.csv`](FILE_SCOPE_REGISTER.csv) are review inventories only; neither clears or includes candidate files.

The maintainer-authorship declaration is recorded in `SOURCE_REGISTER.md`. It does not extend to the H-Neurons MIT adaptations, LittleBit CC BY-NC material, ComfyUI GPL-3.0 application or unresolved custom-node boundary, llama.cpp and nested dependencies, or separately licensed model/data assets.


## 2026-12-24 LittleBit fork migration note

The current integration branch changes the external implementation pin to `HelaFaye/LittleBit@b6acb8ef8159e4a394c43edaac54134b653435d9`. At review time, this fork commit is identical to SamsungLabs/LittleBit `main` and is 15 commits beyond the former integration pin. The fork inherits CC BY-NC 4.0; no license has changed, and the LittleBit implementation/checkpoints remain excluded from the proposed OmniCortex BSL Licensed Work. Separate model, tokenizer, dataset and GGUF terms remain in force.

This dependency migration does not complete the repository-wide provenance audit, regenerate the stale 642-path inventory, or clear any other release hold.

## 2026-12-25 temporary adoption and correction

The 2026-12-25 adoption sequence added a root BUSL-1.1 license and notice to `main` at `7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c`. The corrective branch `recovery/bsl-adoption-hold-20261225` removes those declarations and the associated source/package metadata while preserving all history. The repository was reported private by GitHub metadata on 2026-12-25, but the historical visibility and distribution/access record has not been reconstructed. No definitive conclusion about first public distribution or the Change Date is recorded; counsel must assess any recipients, copies and rights from the temporary license period.
