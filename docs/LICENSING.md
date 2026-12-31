# Interim licensing status and proposed BSL terms

**Current status:** interim notice; no general project-wide software license is yet in effect  
**Draft proposal:** Business Source License 1.1 with a US$2,000,000 worldwide consolidated Gross Receipts threshold for the Additional Use Grant's Production Use permission  
**Last reviewed:** 2026-12-25

## Current permissions

GitHub currently reports the OmniCortex repository as private (checked 2026-12-25). Conflicting public/private metadata checks were also observed on 2026-12-24; the time and cause of that discrepancy, and the complete history of earlier public/private intervals, have not been reconstructed. The project has not adopted a general project-wide software license for original materials whose rights are controlled by the project maintainer. This notice does not decide whether earlier public availability, GitHub-hosted copies, or artifact distributions created rights.

Except for permissions that apply through GitHub's platform terms and rights that cannot be restricted under applicable law, no general permission is currently granted to use, reproduce, modify, distribute, sublicense, incorporate, or create derivative works from those materials outside GitHub.

The proposed BSL terms in [the draft](licensing/BUSL-1.1-DRAFT.md) are not an effective license. They do not currently grant production-use permission to any organization, regardless of its revenue. No verified first public distribution under BSL 1.1 is currently established. A temporary root BUSL-1.1 `LICENSE` and `NOTICE` appeared on `main` in the 2026-12-25 adoption sequence (ending at `7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c`) and are removed by the corrective branch. GitHub metadata reported the repository as private on 2026-12-25, but that observation does not establish historical visibility, collaborator access, copies, downloads, or distribution to other recipients. The first public BSL distribution date and any resulting Change Date are therefore **unresolved**. Qualified counsel must assess whether the temporary license was publicly distributed or otherwise furnished to recipients, whether any copies or artifacts carried it, and what rights may have arisen. Do not assert that no BSL Change Date started, or calculate one, until those facts and the legal effect have been reviewed. Earlier pre-adoption source snapshots do not by themselves establish a BSL distribution. Each future BSL-covered version must state its own exact Change Date in the completed license. No root `LICENSE` file or BSL source headers should be added until the rights-clearance gates in the draft and [coverage audit](licensing/COVERAGE_AUDIT.md) are complete and qualified counsel has reviewed the terms. A preliminary scope inventory is available in [BSL-SCOPE-MANIFEST-DRAFT.md](licensing/BSL-SCOPE-MANIFEST-DRAFT.md), with an exact-path/blob inventory in [FILE_SCOPE_REGISTER.csv](licensing/FILE_SCOPE_REGISTER.csv); both are review aids, not the final version-specific Licensed Work manifest. A supplemental [BSL adoption decision record](licensing/BSL-ADOPTION-DECISIONS.md) now documents the current parameter choices, the exact AI-attributed plugin source-history findings, and the additional rights evidence needed. The [2026-12-25 BSL interval evidence record](licensing/BSL-INTERVAL-EVIDENCE.md) preserves the temporary root-license timeline, release/artifact checks, unresolved distribution and Change Date questions, and a counsel handoff checklist. The [split-repository readiness matrix](licensing/SPLIT-REPOSITORY-READINESS.md) records each new destination's extraction and licensing gate. These documents do not change the draft-only status.

## Proposed BSL 1.1 policy — not yet effective

The current proposal is:

- Production use is permitted without a separate commercial agreement for an independent individual making genuine Personal Use, or an Organization Group with annual worldwide consolidated Gross Receipts strictly below **US$2,000,000**.
- Exactly US$2,000,000 or more requires a separate written commercial agreement for Production Use.
- Parent entities, subsidiaries, and all entities under common Control are aggregated worldwide.
- No employee-count, contractor-count, user-count, or installation-count restriction applies.
- Gross Receipts include grants, research grants, government appropriations, donations, gifts, charitable contributions, sponsorships, dues, sales, subscriptions, service income, interest, dividends, rents, royalties, and other income. Proposed exclusions include taxes collected for authorities, bona fide refunds, intercompany amounts eliminated on consolidation, debt proceeds, equity issuances/capital contributions, and custodial funds; these exclusions require legal/accounting review.
- BSL's baseline rights to copy, modify, create derivative works, redistribute, and make non-production use remain available to all recipients, including organizations above the threshold.
- Research, development, testing, staging, evaluation, benchmarking, education, and security assessment remain non-production uses when not relied upon for live operational work.
- Each version would change to GPL-2.0-or-later no later than four years after first public distribution under BSL 1.1.

The US$2,000,000 threshold and all other proposed terms remain draft policy only until a final BSL license expressly applies to an identified version. The proposal is source-available, not an Open Source license or OSI-approved license. Eligibility is assessed annually except for material group changes; later revenue eligibility does not reinstate rights automatically terminated by a prior violation. The current draft also defines cash- versus accrual-basis treatment, annualization for groups operating less than twelve months, and a limited thirty-day transition after a material Organization Group change. These details remain subject to accounting and legal review.

## Important BSL 1.1 consequence

The standard BSL 1.1 Terms state that any use of the Licensed Work in violation of the License automatically terminates the recipient's rights under the License for the current and all other versions. The standard text does not include a general notice-and-cure period. A later change in revenue eligibility does not itself reinstate terminated rights. These consequences are one reason the Additional Use Grant and eligibility process require careful legal review. See the [official BSL 1.1 text](https://mariadb.com/bsl11/).

## Public GitHub repository permissions

When a repository is public, GitHub's Terms of Service permit other GitHub users to view and fork that repository through GitHub's Service. Those platform permissions are limited to the Service and its functionality; they are not a general software license for use or redistribution outside GitHub. Whether OmniCortex was public at any earlier date, and which snapshots or artifacts were distributed during those periods, remains a separate historical-review question.

This notice does not override or expand the rights and obligations in GitHub's Terms of Service. See [GitHub Terms of Service, Section 5 — License Grant to Other Users](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#5-license-grant-to-other-users) and [GitHub's repository licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).

## Third-party materials remain separately licensed

This notice applies only to materials for which the relevant rights holder has not granted a separate license. It does not revoke, replace, or restrict a valid third-party license.

Third-party software, copied or adapted code, libraries, tools, models, model weights, datasets, documentation, images, fonts, and other assets remain subject to their own licenses and terms. Users must identify and comply with the license applicable to each component.

In particular:

- The upstream [H-Neurons](https://github.com/thunlp/H-Neurons) MIT license applies only to material actually covered by that upstream license; it does not automatically license all of OmniCortex.
- The maintained [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) fork inherits CC BY-NC 4.0 from [SamsungLabs/LittleBit](https://github.com/SamsungLabs/LittleBit). The current OmniCortex integration pin is recorded in [LITTLEBIT.md](LITTLEBIT.md). Moving the checkout into our fork does not remove the NonCommercial condition, and the project license cannot grant commercial rights to that implementation or separately licensed checkpoints.
- ComfyUI is a separately installed external application under GPL-3.0. Its license and the licensing boundary of OmniCortex's custom-node integration require separate review.
- llama.cpp, Python dependencies, Android libraries, model weights, datasets, and other assets retain their own licenses and notices.

See [CREDITS.md](CREDITS.md) for research and software references. That page is not a complete software bill of materials or a substitute for required third-party notices. The [coverage audit](licensing/COVERAGE_AUDIT.md) records the outstanding provenance and compatibility work.

## Earlier README wording

Earlier revisions of the README described the project as "MIT, following upstream H-Neurons." That wording did not identify the files, contributions, or other materials to which it was intended to apply and should not be relied on as a clear statement that the entire repository was MIT-licensed.

This interim notice does not purport to revoke or retroactively change rights that may already have been validly granted for earlier versions or copies. The scope and legal effect of earlier README statements, distributions, and contributions require separate rights review. Do not assume that this notice settles those historical questions.

## Contributions

A public issue or pull request does not, by itself, assign a contributor's copyright to the project maintainer. The project must verify rights to all contributions included in the eventual Licensed Work and establish a contribution process compatible with BSL and its Change License before accepting contributions on that basis.

## Future license

The project is preparing a BSL 1.1 proposal as described above. The draft is not operative. Any final license will identify the versions and materials it covers. A future license change will not automatically revoke rights that were validly granted under an earlier license.

**This notice is not legal advice and should not be treated as a substitute for review by qualified intellectual-property counsel.**


## 2026-12-17 source-register update

The reviewed current `main` source baseline is `a309ef25ff733f9c0e52151e8dce3e180c56cdbc`. The preliminary file/path and upstream-source register is now in [`licensing/SOURCE_REGISTER.md`](licensing/SOURCE_REGISTER.md). It records the current LittleBit pin, H-Neurons and NeuronScope references, the ComfyUI custom-node boundary, the llama.cpp release pin, and unresolved Android/browser/native artifact notices.

This update does not make BSL effective, grant production-use rights, resolve the historical README wording, determine rights to every contribution, or clear the GPL-3.0 ComfyUI extension boundary. Keep the current rights-reserved notice and release hold.


## 2026-12-24 LittleBit maintained-fork integration

The OmniCortex integration is being migrated from the old direct SamsungLabs checkout pin to the maintained fork [HelaFaye/LittleBit](https://github.com/HelaFaye/LittleBit) at `b6acb8ef8159e4a394c43edaac54134b653435d9`. This fork commit currently matches the parent SamsungLabs/LittleBit `main` commit, and the fork retains the upstream CC BY-NC 4.0 license. No license is changed by this repository move. LittleBit implementation code and separately licensed model/checkpoint assets remain outside any proposed OmniCortex BSL Licensed Work.

The current GitHub metadata reports OmniCortex as private. Historical visibility, earlier README grants, and any rights arising from earlier distributions remain unresolved; this update does not retroactively determine or revoke any prior rights.

## 2026-12-25 BSL adoption hold and corrective record

A 23-commit sequence on `main` after `977b9e738601a1b766139a91995446dba126d3b3` temporarily added a root BUSL-1.1 `LICENSE`, a BUSL `NOTICE`, BUSL SPDX headers to 18 source/test files, and a BUSL license declaration to `remote/pyproject.toml`. The sequence ended at `7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c`. Review found that the root license text, Additional Use Grant, scope record and current rights-clearance evidence were not yet aligned: the official BSL 1.1 text was not reproduced in full; the new Additional Use Grant differed materially from the documented proposal; and no positive version-specific path/hash manifest or completed rights review existed.

The corrective branch `recovery/bsl-adoption-hold-20261225` removes those new declarations, restores the 19 affected tracked files to their exact contents at `977b9e738601a1b766139a91995446dba126d3b3`, and deletes the root `LICENSE` and `NOTICE`. It does not rewrite history or change application behavior. At the time this entry was added, `main` still contained the declarations described above; after the corrective PR merges, the default branch will no longer contain them.

**This correction is not a legal determination that no rights were granted by any earlier copy or access, and it does not purport to revoke rights that may already have validly arisen.** The legal effect of the temporary license, any copies or downloads, historical repository visibility, earlier public snapshots, and any recipient reliance must be assessed by qualified counsel. Preserve the original commits and investigate distribution/access records before making claims about prior rights.
