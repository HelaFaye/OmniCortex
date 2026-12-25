# Split-repository licensing readiness

**Checked:** 2026-12-24 (America/Los_Angeles)  
**OmniCortex baseline:** `main@e319756c46c36853aac6c93d91ec22f439117eb8`  
**Status:** no destination repository is yet ready for an operative BSL 1.1 grant; no license files were added by this review.

## Executive finding

The repository bootstrap completed: the 16 newly requested repositories exist, and the pre-existing `OC-ComfyUI-Plugin` destination was verified. GitHub metadata checks show all 17 repositories are public, use `main` as the default branch, and currently have size zero. They are empty destinations, not yet extracted projects. There is therefore no code in those destination repositories to license today.

The OmniCortex BSL 1.1 proposal remains expressly draft-only. `docs/LICENSING.md`, `docs/licensing/BUSL-1.1-DRAFT.md`, `docs/licensing/COVERAGE_AUDIT.md`, and `docs/licensing/SOURCE_REGISTER.md` require the Licensor's legal identity, a positive version-specific file/hash manifest, contributor-rights review, separate treatment of third-party material, resolution of the ComfyUI boundary, distribution notices, and qualified counsel review before an operative BSL file or source headers are added. This review preserves that hold; it does not grant rights or convert the draft into a license.

The official BSL 1.1 template also requires completed Licensor, Licensed Work, Additional Use Grant, Change Date, and Change License parameters, and restricts edits to the standard terms. Each version has its own Change Date. See [MariaDB's BSL 1.1 text](https://mariadb.com/bsl11/) and [adoption FAQ](https://mariadb.com/bsl-faq-adopting/).

## Destination inventory and extraction gates

All destination repositories listed below were verified empty (`size: 0`) on the check date.

| Destination | Intended OmniCortex source | Readiness finding |
|---|---|---|
| [OC-ComfyUI-Plugin](https://github.com/HelaFaye/OC-ComfyUI-Plugin) | `plugins/comfyui/` | **Legal hold.** The custom-node package is installed into ComfyUI's GPL-3.0 extension area; the extension/combined-work boundary is unresolved. The installer/wrapper and custom nodes must be classified separately. Do not place the custom nodes under BSL on the current record. |
| [OC-Adversarial-Canary](https://github.com/HelaFaye/OC-Adversarial-Canary) | `plugins/adversarial-canary/` | **Candidate after rights review.** Package-local imports appear self-contained. Its introduction is recorded in a Claude-coauthored commit (`35b97e8`); that attribution is evidence to review, not a conclusion about copyright ownership. |
| [OC-Audio-Stem-Map](https://github.com/HelaFaye/OC-Audio-Stem-Map) | `plugins/audio-stem-map/` | **Candidate after rights/dependency review.** Uses NumPy and optional Mido; preserve dependency notices. Its introduction is in the same Claude-coauthored commit (`35b97e8`). |
| [OC-Claim-Spotter](https://github.com/HelaFaye/OC-Claim-Spotter) | `plugins/claim-spotter/` | **Candidate after rights review.** Main scripts import a package-local claims module. Its framework/example history includes Claude-coauthored commits (`9a09603`, `651411b`). |
| [OC-Cluster-Offload](https://github.com/HelaFaye/OC-Cluster-Offload) | `plugins/cluster-offload/` | **Blocked on API decoupling.** `plan.py` imports `layer_stream` and `plugin_api` from OmniCortex's `scripts/`; replace with an explicit SDK/API dependency or a pinned host contract. Introduction is Claude-coauthored (`35b97e8`). |
| [OC-Concept-Translation](https://github.com/HelaFaye/OC-Concept-Translation) | `plugins/concept-translation/` | **Blocked on API/provenance review.** The bridge imports OmniCortex `interventions` and `littlebit` modules conditionally. Decouple through a stable API; do not copy or absorb the separately licensed CC BY-NC LittleBit implementation. History includes both maintainer commits and a Claude-coauthored introduction (`35b97e8`). |
| [OC-Godot-Client](https://github.com/HelaFaye/OC-Godot-Client) | `plugins/godot-client/` | **Candidate after full history/asset review.** The client has substantial later maintainer-authored maintenance, but its initial/add-on history includes Claude-coauthored commits (`2d71a41`, `651411b`, `f4b7ae3`). Audit generated Godot UID/scene files and external engine/runtime terms separately. |
| [OC-Graph-Screens](https://github.com/HelaFaye/OC-Graph-Screens) | `plugins/graph-screens/` | **Candidate after rights review.** Current code appears package-scoped; history includes Claude-coauthored commits (`2d71a41`, `651411b`). |
| [OC-Jewel-Styles](https://github.com/HelaFaye/OC-Jewel-Styles) | `plugins/jewel-styles/` | **Candidate after source/asset review.** Includes JavaScript and GDScript styling assets; history includes Claude-coauthored commits (`2d71a41`, `651411b`). |
| [OC-Pose](https://github.com/HelaFaye/OC-Pose) | `plugins/pose/` | **Blocked on core-boundary and asset review.** The orchestrator depends on internal training/export workflows; keep those dependencies explicit rather than copying core scripts. Godot shaders and Blender/Godot assets need provenance review. The add-on's initial implementation and completion include Claude-coauthored commits (`2cc6818`, `01f1e25`, `f4b7ae3`). |
| [OC-Semantic-Friction](https://github.com/HelaFaye/OC-Semantic-Friction) | `plugins/semantic-friction/` | **Blocked on API decoupling.** `check.py` imports the core `scripts/friction.py`; replace it with a stable SDK/API boundary or an independently reviewed implementation. Introduction is Claude-coauthored (`35b97e8`). |
| [OC-Theme-Pack](https://github.com/HelaFaye/OC-Theme-Pack) | `plugins/theme-pack/` | **Candidate after asset/rights review.** Theme data is not automatically cleared merely because it is JSON; verify authorship and any embedded third-party palette/artwork terms. History includes Claude-coauthored commits (`2d71a41`, `651411b`). |
| [OC-Browser-Extension](https://github.com/HelaFaye/OC-Browser-Extension) | `extension/` | **Candidate after rights and artifact review.** History includes Claude-coauthored implementation/hardening commits (`dab5b5d`, `334b048`, `e5c3b28`); generated icon assets and bundled/runtime-loaded JavaScript require separate provenance and notice checks. |
| [OC-Kivy-Client](https://github.com/HelaFaye/OC-Kivy-Client) | `clients/kivy/` | **Blocked on contributor and package review.** Several core client features and Android work are in Claude-coauthored commits (`64da903`, `e6cf440`, `01fcb27`, `92eb609`, among others). Resolve file/history rights and inspect the actual Android/Python dependency closure and notices. |
| [OC-NeMo-Gym](https://github.com/HelaFaye/OC-NeMo-Gym) | `integrations/nemo_gym/omnicortex_testqa/` | **Blocked on decoupling and data provenance.** The integration imports the core `scripts/gym_bridge.py`; the current package also has config and example-data files. Its path history is a Claude-coauthored commit (`6526b37`). |
| [OC-Remote-Agent](https://github.com/HelaFaye/OC-Remote-Agent) | `remote/` | **Candidate after complete rights/dependency review.** The package has a substantial independent lifecycle, but several implementation/security commits are Claude-coauthored and the packaged runtime needs an artifact-level dependency/notice audit. |
| [OC-Plugin-SDK](https://github.com/HelaFaye/OC-Plugin-SDK) | New clean-room SDK, not an existing source directory | **Best future first target.** It is empty and has no inherited source to clear. Define and implement the external plugin contract from scratch; license only after the final Licensor and BSL parameters are approved and the initial source/dependency manifest is complete. Do not copy the OmniCortex host runtime into it. |

The commit references above are path-history spot checks, not complete commit/hunk provenance audits. A Claude author or co-author trailer does not itself decide ownership, copyrightability, or licensing authority; equally, a maintainer commit author field does not replace a rights review. The current source register's `candidate-code-review` labels are triage labels, not approval to license.

## Safe order of work

1. **Finalize the grant once, centrally.** Confirm the exact legal Licensor, approve or revise the US$2,000,000 worldwide consolidated Gross Receipts Additional Use Grant and its definitions, settle the documentation policy, and obtain qualified counsel's review. Use the unmodified BSL 1.1 standard text with only permitted parameters and the Additional Use Grant; do not publish the current draft as `LICENSE`.
2. **Start with the clean-room SDK.** Define the external plugin contract and compatibility fixtures in `OC-Plugin-SDK` without copying the OmniCortex runtime. This is the cleanest future BSL candidate, but it is not licensable until its initial code and dependencies exist and the legal parameters are final.
3. **Extract self-contained packages next.** Prioritize Adversarial Canary, Audio Stem Map, Claim Spotter, Graph Screens, Jewel Styles and Theme Pack for file-level source, asset and dependency review. Godot Client and Remote Agent follow after full history and dependency review.
4. **Decouple core-coupled plugins.** Cluster Offload, Semantic Friction, Concept Translation, Pose and NeMo Gym should consume a versioned SDK/host API rather than copying files from OmniCortex. Preserve LittleBit's CC BY-NC boundary.
5. **Keep ComfyUI separate.** Resolve the GPL-3.0 custom-node boundary before selecting a license for any extracted package. A BSL label on the repository must not imply that the custom nodes or external ComfyUI application are covered.
6. **Audit actual distributions.** Produce SBOMs and notices for each browser extension, APK, native client, remote-agent archive and any bundled binaries before release.

## Current action

No `LICENSE`, BSL source header, SPDX declaration, or license badge was added to any destination repository. This is intentional: all destinations are empty, and the existing BSL proposal's documented release blockers remain open. The next concrete licensing milestone is a reviewed Licensor/terms decision plus the first positive file/hash manifest for a cleanly separated project; only then should an operative BSL 1.1 file be committed to that project's repository.
