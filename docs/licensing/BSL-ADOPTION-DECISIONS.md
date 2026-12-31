# BSL adoption decision record

> **Working record only — not an operative license, legal opinion, or grant of rights.**
>
> Do not copy this document or `BUSL-1.1-DRAFT.md` into a repository root as `LICENSE`. Do not add BSL source headers, SPDX identifiers, badges, or release labels until the identified work and licensor have been cleared and the final BSL text has been approved.

**Review date:** 2026-12-24 (America/Los_Angeles)  
**OmniCortex baseline at start of review:** `main@e319756c46c36853aac6c93d91ec22f439117eb8`  
**Updated source register:** `docs/licensing/SOURCE_REGISTER.md` (includes the 2026-12-24 AI-provenance clarification)  
**Working license:** Business Source License 1.1 (`BUSL-1.1`)  
**Status:** parameter policy partially drafted; legal Licensor and file-level rights clearance unresolved.

## 1. Executive finding

The existing proposal is a plausible BSL 1.1 policy draft, but it is not ready to become operative. The key blocker is no longer just an incomplete file inventory: the proposed split-out plugin candidates have AI-attributed source history that needs file-level human-authorship and contractual-rights review. The first six relatively self-contained plugins were introduced in commits whose GitHub author and committer are `claude` and whose message includes a Claude Opus 5.5 co-author trailer. That metadata is evidence of AI involvement, not a legal conclusion about authorship or ownership.

The project can make progress without a blanket relicensing action: finish the legal decision record, establish the Licensor, classify exact source and contribution provenance, build the clean-room Plugin SDK, and only then produce a positive Licensed Work manifest for an initial BSL release.

## 2. BSL 1.1 requirements verified against the authoritative text

The current official BSL 1.1 text states that the standard grant permits copying, modification, derivative works, redistribution, and non-production use; an Additional Use Grant may add limited production use. The Licensor must specify a GPL Version 2.0-or-later or GPL-compatible Change License, provide an Additional Use Grant that does not impose additional restrictions (or state "None"), specify a Change Date, and not otherwise modify the standard license. The BSL provides a four-year maximum from first public distribution of each specific version, and violation automatically terminates rights under the BSL for current and other versions. See [MariaDB's BSL 1.1 text](https://mariadb.com/bsl11/) and [SPDX BUSL-1.1](https://spdx.org/licenses/BUSL-1.1.html).

The BSL is **not an Open Source license** under the Open Source Definition. It does offer source availability, broad non-production rights, and a later conversion to an Open Source Change License. See [MariaDB's adoption FAQ](https://mariadb.com/bsl-faq-adopting/).

The BSL FAQ says a contributor who wants a patch maintained inside a BSL project can license that contribution under the "new BSD" license or dedicate it to the public domain. The same FAQ warns that BSL is incompatible with GPL before its Change Date and that mixed works remain subject to the requirements of their respective licenses. This supports keeping the BSL Licensed Work boundary separate from GPL-licensed integrations and dependencies. See the [contribution guidance](https://mariadb.com/bsl-faq-adopting/) and [combining-code guidance](https://mariadb.com/bsl-faq-adopting/).

## 3. Current proposed BSL parameters

These are the contents of the existing draft, not final decisions or operative terms.

| Parameter | Current proposal | Remaining decision / evidence |
|---|---|---|
| License | BSL 1.1 (`BUSL-1.1`) | Preserve the unmodified standard text, with only allowed parameter substitutions and the approved Additional Use Grant. |
| Licensor | **Proposed: the maintainer as an individual natural person**, limited to rights personally owned or validly assigned to that person; insert verified full legal name only in the operative license. | **Provisional, not release-ready.** No LLC or corporation is required solely to license the individual's own work. The individual cannot receive copyright from an AI system that holds none. Anthropic's output clause transfers only Anthropic's rights, if any. Other human contributors' rights and any work-made-for-hire/employment claims must be resolved. |
| Licensed Work | A named version, limited to files affirmatively listed in a version-specific manifest | **Blocking.** The manifest must contain exact paths and hashes, rights-holder basis, origin, and exclusions. Do not imply that an entire repository is covered. |
| Additional Use Grant | Independent natural-person Personal Use, or Production Use by an Organization Group with worldwide consolidated Gross Receipts strictly below US$2,000,000 | **Counsel review.** Keep the grant additive: it should expand permission for qualifying Production Use, never narrow the standard BSL grant. |
| Threshold equality | Exactly US$2,000,000 is outside the Additional Use Grant | Confirm that this strict boundary is intentional. |
| Organization Group | Ultimate parent, controlled entities, and entities under common Control, worldwide | Confirm the control test, consolidation and changes of control. |
| Gross Receipts | Broad receipts, expressly including grants, public appropriations, donations, contributions, sponsorships and investment income | **Maintainer and counsel decision.** This can make a university, nonprofit or public body ineligible for Production Use even when its funding is unrelated to the software. Non-production research and education remain permitted under the standard grant. |
| Measurement | Annual fiscal-year measurement, with rules for newly operating groups, acquisition/change-of-control events, cash/accrual accounting and annualization | Confirm the partial-year calculation, restricted funds, exchange-rate source, multi-year grants, and treatment of sole proprietors and independent professionals. |
| Production Use | Ordinary live product/service and operational workflows; excludes research, engineering, testing, staging, isolated pilots, and teaching when not relied on for live operations | **Counsel review.** Retain examples and test ambiguous hybrid cases. |
| Change Date | No date assigned; proposal is no later than four years after the first BSL distribution of the specific version | **Blocking at release.** The final license must contain a specific calendar date, not the current formula. The release record must establish the actual first-distribution date for that version. |
| Change License | GPL-2.0-or-later | Check the exact Licensed Work and its third-party code for compatibility. If Apache-2.0 material is part of a combined work after conversion, the GPL-3.0 option rather than GPL-2.0-only is needed, subject to all other component terms. |
| Earlier rights | Preserve any rights validly granted under earlier versions or public distributions | **Counsel review.** The old README's broad "MIT, following upstream H-Neurons" language and public pre-alpha releases remain historical issues; a future BSL must not purport to revoke rights already granted. |

### Parameters that should not be guessed

1. **Licensor identity.** Do not fill the placeholder from `HelaFaye`, a profile display name, or repository ownership. The Licensor must be the actual rights-holding natural person or legal entity, and the authority chain must match the proposed manifest.
2. **Change Date.** Do not backdate it to a pre-BSL publication or assign a date before the first BSL distribution. Set the actual date when preparing each covered version. The BSL's four-year anniversary is a maximum, not a reason to pre-assign a date now.
3. **Historical license effect.** Do not decide the effect of earlier README wording or public releases without counsel and a record of exactly what was distributed, when, and with what accompanying notices.
4. **Contributor authority.** Do not infer a copyright assignment from a GitHub commit author, a co-author trailer, a pull-request merge, a DCO checkbox, or repository control.

## 4. AI-assisted contribution review

### What the source history establishes

The following GitHub path-history and commit-object checks were made against OmniCortex `main`. Full commit objects were retrieved for the listed introduction commits; the listed paths were also queried individually with GitHub's path-history endpoint.

| Source package | Introduction commit | Git metadata and source evidence | Current disposition |
|---|---|---|---|
| `plugins/adversarial-canary/` | `35b97e8909f4ab9f6001ad20f717e735e4b6c320`, 2026-11-04 | `claude` author and committer; Claude Opus 5.5 co-author trailer. The package files were added in this commit. | **AI-authorship review required** before a BSL claim. |
| `plugins/audio-stem-map/` | `35b97e8909f4ab9f6001ad20f717e735e4b6c320`, 2026-11-04 | Same author/committer/co-author metadata; `stems.py` and manifest were added in this commit. It imports NumPy and optional Mido. | **AI-authorship and dependency review required.** |
| `plugins/claim-spotter/` | `9a096030326556cd1c576887eaa48a3e3dc9dc51`, 2026-10-14 | `claude` author and committer; Claude Opus 5.5 co-author trailer. The package scripts, page and manifest were added in this commit. `651411b` later changes the manifest as part of the project rename. | **AI-authorship review required** before a BSL claim. |
| `plugins/graph-screens/` | `2d71a41750779503a5f695584d4f291b8b0f521d`, 2026-10-27 | `claude` author and committer; Claude Opus 5.5 co-author trailer. The two screen scripts and manifest were added in this commit. `651411b` later changes the manifest for the rename. | **AI-authorship review required** before a BSL claim. |
| `plugins/jewel-styles/` | `2d71a41750779503a5f695584d4f291b8b0f521d`, 2026-10-27 | Same author/committer/co-author metadata; JavaScript, GDScript and manifest were added in this commit. `651411b` later changes the manifest for the rename. | **AI-authorship and asset-expression review required.** |
| `plugins/theme-pack/` | `2d71a41750779503a5f695584d4f291b8b0f521d`, 2026-10-27 | Same author/committer/co-author metadata; theme JSON and manifest were added in this commit. `651411b` later changes the manifest for the rename. | **AI-authorship and palette/content provenance review required.** |

The same `35b97e8` commit introduced Cluster Offload, Concept Translation, and Semantic Friction. Those have the additional obstacle of importing or depending on core OmniCortex modules. Concept Translation has later maintainer-authored commits in its folder history, so it is a mixed-history package and needs file-by-file attribution.

Other relevant history:

- `2d71a417` also introduced much of the Godot client extraction and add-on packaging. Godot Client has subsequent maintainer-authored maintenance commits, so it is not in the same evidence category as the six packages above.
- `remote/` has both Claude-attributed commits and later maintainer-authored work.
- The Kivy client history includes substantial Claude-attributed commits and later maintainer-authored changes.
- The NeMo Gym integration path was introduced by a Claude-attributed commit and imports a core OmniCortex bridge.
- The earlier source-register spot-check separately recorded Claude-attributed contributions in H-Neurons-adapted files, Kivy, NeMo Gym, ComfyUI, docs and tests.

The commit records demonstrate AI involvement and identify where to investigate. They do **not** reveal how much human creative control was exercised in the corresponding Claude sessions. They also do not determine whether an output is copyrightable, whether its copyright was assigned, or whether third-party material was included.

### Provider contract versus copyrightability

The current [Anthropic Consumer Terms](https://www.anthropic.com/legal/consumer-terms), effective 2025-10-08, govern individual Claude Free, Pro and Max services and expressly include Claude Code used through those plans. Section 4 says that, subject to compliance, Anthropic assigns the user its right, title and interest—**if any**—in Outputs. The current [Anthropic Commercial Terms](https://www.anthropic.com/legal/commercial-terms), effective 2025-06-17, govern API keys and other offerings that reference those terms; Section B says the Customer owns Outputs and Anthropic assigns its right, title and interest—**if any**—in Outputs. Anthropic's Legal Center identifies Teams/Enterprise Claude Code as commercial-terms use. These are the published versions found in the current Legal Center at this review; preserve the version in force when each session occurred.

The commit messages reference `claude.ai/code` sessions, but that URL and the Git metadata do not prove whether the individual account was Free/Pro/Max, attached to a business workspace, or covered by an API/commercial agreement. Record the service, plan/workspace, account contracting party, and applicable terms version for each session. The assignment language is relevant contractual evidence, but "if any" does not guarantee that an output is copyrightable, grant rights Anthropic does not hold, resolve third-party content, or substitute for a file-level human-authorship analysis.

**Current U.S. authorities add an important distinction.** In `Thaler v. Perlmutter`, No. 23-5233 (D.C. Cir. Mar. 18, 2025), the D.C. Circuit affirmed the refusal to register an artwork for which the application named the AI system as the sole author and described it as autonomously generated. The court held that a non-human machine cannot be the recognized author under the Copyright Act. The court expressly did not reach Thaler's alternative contention that he himself was the author because he created and used the machine; that contention had been waived before the agency. On March 2, 2026, the Supreme Court denied certiorari in No. 25-449. A certiorari denial is not a Supreme Court decision on the merits; it left the D.C. Circuit judgment in place. The D.C. Circuit judgment is binding within that circuit, not a nationwide Supreme Court holding. See the [D.C. Circuit opinion (official PDF)](https://www.supremecourt.gov/DocketPDF/25/25-449/365491/20250717180129701_Exh.%20B%20-%2020250318%20COA%20Order%20.pdf) and [Supreme Court docket](https://www.supremecourt.gov/docket/docketfiles/html/public/25-449.html).

Separately, the U.S. Copyright Office's [January 29, 2025 report summary](https://www.copyright.gov/newsnet/2025/1060.html) states that AI-assisted output may be protected where a human author determines sufficient expressive elements; a human-authored work perceptible in the output, creative selection/coordination/arrangement, and creative modifications may qualify, while prompts alone do not provide sufficient control. The Copyright Office's policy does not make a case-specific determination about these plugin files. The Thaler litigation also does not decide whether substantial human specification, iterative direction, source editing, selection, arrangement, testing-driven modifications, or other contributions in an AI-assisted software workflow satisfy the human-authorship requirement. This needs a file-by-file assessment and qualified counsel review, including the relevant law in the Licensor's and intended contributors' jurisdictions.

### Individual Licensor model and the limits of assignment

**Working decision for planning:** the maintainer may act as the BSL Licensor in an individual natural-person capacity for rights personally owned or otherwise validly controlled. A company or LLC is not required solely to license an individual's own copyright. Under 17 U.S.C. § 201(a), copyright initially vests in the human author; § 201(b) separately addresses works made for hire. Under § 204(a), a transfer of copyright ownership generally requires a writing signed by the owner or an authorized agent. Employment, contractor, joint-authorship, prior assignment, and other contributor arrangements must be checked before identifying the owner.

This is **not** a declaration that the maintainer owns every repository file, nor that an AI system assigned its copyright to the maintainer. A generative AI system is not a human copyright author under the current U.S. position. There is no AI-owned copyright for the maintainer to hold in trust, inherit, or receive by assignment. The maintainer may own copyright in their own original code and in sufficiently original human-authored modifications, selection, coordination, or arrangement of AI-assisted material. Prompts, requirements, routine review, or acceptance of a generated patch alone do not establish copyright ownership in all expression produced by the model.

The Anthropic clauses described above provide a separate contractual route. For individual Claude Free/Pro/Max use, the published Consumer Terms (effective 2025-10-08; § 4) assign the user Anthropic's right, title and interest—**if any**—in Outputs. For API and commercial offerings governed by the Commercial Terms (effective 2025-06-17; § B), Anthropic says the Customer owns Outputs as between the parties and assigns its right, title and interest—**if any**. This can support contractual entitlement to qualifying output, but it cannot create copyright where none exists, prove human authorship, or transfer third-party rights. The terms applicable to each cited Claude Code session must still be established from account/service records; a `claude.ai/code` URL or Git author/co-author metadata does not prove the plan or contracting party.

Accordingly, the final BSL Licensor may be the individual maintainer for (a) original human-authored material, (b) copyrightable human modifications and creative selection/arrangement, and (c) any relevant rights actually assigned by a provider or contributor. Purely AI-generated, uncopyrightable expression must not be represented as exclusive copyrighted property merely because it appears in a file or a provider contract describes the customer as owning Outputs. A BSL notice cannot manufacture copyright or expand the Licensor's rights. The final manifest must identify protected human expression and contractual rights separately, and preserve all third-party licenses.

The full legal name is intentionally not inferred from GitHub profile or commit metadata and need not be placed in this working document. It must be supplied and verified before an operative BSL file is published. This remains a proposed ownership structure pending file-level review and qualified counsel.

**Authority:** [17 U.S.C. §§ 201 and 204](https://www.copyright.gov/title17/92chap2.html); [Anthropic Consumer Terms, § 4](https://www.anthropic.com/legal/consumer-terms); [Anthropic Commercial Terms, § B](https://www.anthropic.com/legal/commercial-terms); [U.S. Copyright Office AI report summary (2025-01-29)](https://www.copyright.gov/newsnet/2025/1060.html); [*Thaler v. Perlmutter* Supreme Court docket](https://www.supremecourt.gov/docket/docketfiles/html/public/25-449.html).

### Required classification for each path or separable portion

Use these labels in the final path/hash manifest:

- `human-authored`: human expression is established, with source history and review evidence.
- `AI-assisted-human-authored`: AI was used as a tool, but the human's expressive control, modifications, or creative selection/arrangement are documented.
- `AI-generated-unresolved`: the available evidence does not establish sufficient human authorship or the required contractual rights. Do not include in the BSL Licensed Work without further review.
- `third-party-derived`: copied/adapted code, assets or text; preserve and follow the upstream license, and exclude unless counsel approves a precise lawful treatment.
- `generated-or-external-asset`: generated files, artwork, icons, models, palettes, datasets or other assets needing separate provenance.
- `unresolved`: origin, rights holder, contribution or terms cannot yet be established.

For AI-assisted material, retain the exact commit, affected paths, model/tool, session reference if available, applicable terms, human-authored specification, material manual edits, tests and review record. A prompt-only record or simple approval of a generated patch is not enough to claim copyright in all generated expression.

Where sufficient human authorship cannot be established, either exclude the affected material from the BSL manifest or undertake a separately documented implementation from a functional specification that does not copy the source expression. A clean-room rewrite must still receive its own contributor, dependency and similarity review.

## 5. Contributor policy required before BSL releases

The current repository root has no `CONTRIBUTING.md` and its `.github/` top-level contains only `workflows/`; no repository-level CLA or DCO policy was found in the checked tree. The project therefore does not yet have a published, enforceable contributor-rights intake procedure.

Recommended policy for the **first** BSL-covered version:

1. Keep the initial Licensed Work maintainer-controlled. Do not merge outside contributions into the positive Licensed Work manifest unless the rights grant is documented.
2. Preserve the exact author and co-author metadata; do not rewrite history to hide tool involvement.
3. For outside contributions, use counsel-reviewed contribution terms that grant the Licensor the rights needed to distribute the contribution under BSL 1.1 and the Change License, and to make the approved Additional Use Grant. Alternatively, accept separately licensed contributions only where their license is compatible and their notices/rights remain explicit.
4. A DCO attestation is useful provenance evidence but is not, by itself, a copyright assignment. Do not represent it as one.
5. If relying on the MariaDB FAQ's BSD contribution approach, require the precise BSD license text and preserve its notices; have counsel check how that contribution remains separately licensed alongside the BSL Licensed Work. Do not assume a BSD header has transferred ownership to the Licensor.

## 6. Initial BSL scope recommendation

- **Do not license all of OmniCortex under one BSL grant.** Define each independent product/repository as its own positive Licensed Work, with its own version, manifest and release-specific Change Date.
- **Do not treat AI metadata as either automatic disqualification or clearance.** The six AI-introduced packages remain candidates, not cleared works. Verify the actual Anthropic account/service terms and contracting party for the cited sessions, then classify each file's human-authored expression, model-generated expression, selection/arrangement, and third-party content. Include only material for which the individual Licensor can establish the required rights; keep unresolved or unprotectable portions outside any claim of exclusive copyright.
- **Make `OC-Plugin-SDK` the first intended BSL product only after clean-room implementation.** It is an empty destination and can be authored against a published external plugin contract without importing OmniCortex core. Its own newly created code, dependencies and contribution history still need review.
- **Consider `OC-Godot-Client` and `OC-Remote-Agent` after file-level mixed-history review.** Both have later maintainer-authored work, but their earlier AI-attributed commits and third-party/runtime dependencies still need classification.
- **Keep `OC-ComfyUI-Plugin` on legal hold** for the custom-node/GPL-3.0 boundary. Do not apply BSL to the combined integration package on the assumption that HTTP calls automatically resolve the extension question.
- **Decouple core-dependent packages** through a versioned SDK/host API; do not copy core modules into plugin repositories merely to make them appear self-contained.
- Preserve H-Neurons MIT notices, LittleBit CC BY-NC 4.0, ComfyUI GPL-3.0 requirements, llama.cpp and nested dependency notices, and per-model/data licensing. A project BSL cannot override those terms.

## 7. Decisions and evidence still required

### Maintainer decisions

- Confirm the provisional choice to license as the maintainer in an individual natural-person capacity; provide and verify the full legal name only when preparing the operative BSL file. A separate entity is optional, not required.
- Whether the proposed US$2,000,000 threshold and broad inclusion of grants, donations and public appropriations reflect the intended business policy.
- Whether to keep the full four-year maximum or choose an earlier Change Date for each product/version.
- Whether the first Licensed Work is `OC-Plugin-SDK` only, or another independently cleared product.
- Whether the first release is strictly maintainer-authored, with no external code contributions until a contributor agreement is adopted.

### Evidence required

- The applicable Anthropic Consumer or Commercial Terms, contracting party, service/account type, and historical terms version for each Claude Code session used in the source history; preserve plan/workspace or API-provider evidence.
- Session-level review of the AI-introduced files, separating human-authored specifications/decisions and material modifications from generated expression.
- Full commit, PR and path/hunk provenance for every file in each proposed initial manifest; current path-history sampling is not the complete repository-wide audit.
- Copyright-holder and employment/contract assignment review for all material in the positive manifest.
- Complete per-release dependency and asset SBOMs/notices, including browser extension, Android APK, native client, remote-agent and bundled-binary distributions.
- Counsel's review of the Additional Use Grant, accounting definitions, Change License compatibility, historical README/publication effects, automatic termination, and ComfyUI boundary.

## 8. Release gate

A product may receive an operative BSL 1.1 license only when all of the following are true:

- The Licensor's full legal identity and authority are documented.
- The Licensed Work is a positive version-specific list of exact paths and hashes, with unresolved and third-party material excluded.
- Every contribution has a documented rights basis; AI-assisted material has a documented human-authorship and applicable-contract basis or is excluded.
- The Additional Use Grant and Change License have been approved by the maintainer and reviewed by qualified software-licensing counsel.
- The exact Change Date is set for the specific version and cannot precede its first BSL distribution.
- The standard BSL 1.1 text is reproduced without prohibited modification.
- Required third-party notices and artifact-level SBOMs are present in the actual distributions.
- The README, source headers, repository metadata, release artifacts and terms all describe the same scope.

Until then, keep the interim rights-reserved notice and BSL draft-only language. Do not add an operative `LICENSE` or imply that a public GitHub repository is BSL-licensed.


### Confirmed Claude Pro service history — 2026-12-24

The maintainer confirms that all Claude Code sessions contributing to the project and plugin source history were performed through the maintainer's personal Claude Pro account. The previously open question about personal Pro versus API/Team/Enterprise use is therefore resolved in favor of the individual Consumer Terms track. Anthropic's Legal Center currently lists the 2025-10-08 Consumer Terms as governing individual Pro and Claude Code through those plans; § 4 assigns Anthropic's rights in Outputs only "if any." Because the relevant source commits include October–November 2026 activity and a third-party tracker reports a 2026-09-01 terms change, retain the accepted-terms evidence or authoritative historical version before final clearance. Do not rely on the tracker as the contract itself. This confirmation does not establish human authorship or clear individual files.
