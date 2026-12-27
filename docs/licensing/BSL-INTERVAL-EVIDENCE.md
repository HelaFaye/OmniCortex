# 2026-12-25 BUSL-1.1 interval — evidence record and counsel handoff

**Status:** factual working record; not a legal opinion.  
**Prepared:** 2026-12-25 PST; evidence refreshed 2026-12-27 PST.  
**Repository:** `HelaFaye/OmniCortex` (personal-account repository; GitHub ID `1402271457`).  
**Corrective PR:** [#77](https://github.com/HelaFaye/OmniCortex/pull/77), draft, not merged when this record was prepared.

## Executive finding

A BUSL-1.1 root `LICENSE` and `NOTICE` were added to `main` on 2026-12-25. The root license remained on the default branch after the adoption sequence; PR #77 proposes removing it and the associated source headers without rewriting history.

GitHub's repository metadata reported the repository as **private** when checked on 2026-12-25. That is a point-in-time observation, not a historical visibility log. The available GitHub release and Actions evidence did not identify a BSL release or successful artifact build for the adoption sequence. However, collaborator access, any public interval, recipient copies, downloads, third-party mirrors, and any private delivery of a copy have not been fully reconstructed.

**Conclusion is intentionally unresolved:** do not state that no BSL distribution occurred, that the license had no effect, or that the proposed 2030-12-25 Change Date is or is not operative until qualified counsel has reviewed the actual distribution/access evidence and applicable terms. The corrective commits do not purport to revoke rights that may already have been granted.

## 1. Verifiable Git timeline

All times below are GitHub commit-object timestamps in UTC.

| Event | Exact record | Observed fact |
|---|---|---|
| Pre-adoption baseline | `977b9e738601a1b766139a91995446dba126d3b3` | Parent of the first license commit; no root `LICENSE` or `NOTICE` at this baseline. |
| Root license first added | [`f00a7d91145b3c5dc27317464dde86cabe59a757`](https://github.com/HelaFaye/OmniCortex/commit/f00a7d91145b3c5dc27317464dde86cabe59a757) — 2026-12-25 08:20:50Z | Added root `LICENSE` (38 lines). |
| Root notice added | [`e9ed4a1a32c63113423657f34645eda9fa0f2bbf`](https://github.com/HelaFaye/OmniCortex/commit/e9ed4a1a32c63113423657f34645eda9fa0f2bbf) — 2026-12-25 08:20:51Z | Added root `NOTICE` (15 lines), one second after the license commit. |
| Adoption sequence end | [`7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c`](https://github.com/HelaFaye/OmniCortex/commit/7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c) — 2026-12-25 09:07:34Z | Last of 23 adoption commits on `main`; added the final four-line BUSL header to a Kivy self-test file. |
| Current main at review | `main@7f2f79fb2fed07f7de9ea07c36a2b3f87e78393c` | The root license and notice were still present on `main` when the corrective PR was opened. |
| Corrective work | [PR #77](https://github.com/HelaFaye/OmniCortex/pull/77), branch `recovery/bsl-adoption-hold-20261225` | Removes root license/notice, restores 18 source/test files and `remote/pyproject.toml` to exact pre-adoption blobs, and updates licensing records. It preserves all adoption commits. |

Git author/committer metadata on the license commit identifies the GitHub noreply identity for the repository owner; it is not a cryptographic signature or a legal finding of copyright title.

## 2. What the temporary root license said

The root file identified:

- **Licensor:** Alisha Faye.
- **Licensed Work:** `OmniCortex 0.1.2`.
- **Additional Use Grant:** production use by individuals, nonprofits and educational institutions, plus commercial entities subject to both a fewer-than-20 employees/contractors ceiling and a less-than-US$2 million annual revenue/funding test; it excluded competing managed-service resale.
- **Change Date:** 2030-12-25.
- **Change License:** `AGPL-3.0-or-later`.

The root `LICENSE` was not a complete reproduction of the official BSL 1.1 text: the review identified omitted license-text permission and Licensor Covenants. The Additional Use Grant also materially differed from the prior draft policy. The version-specific path/hash Licensed Work manifest and file/contributor clearance were not complete. These are questions for counsel; this record does not decide the legal effect or severability of the text that was present.

The adoption added BUSL headers to 18 source/test files and a BUSL package metadata declaration to `remote/pyproject.toml`. PR #77 restores those 19 paths to exact blobs from the pre-adoption baseline; no application logic was changed.

## 3. Release and artifact checks performed

| Check | Observed result | What it does not prove |
|---|---|---|
| GitHub Releases list | The returned release list contained `v0.1.1`, published 2026-12-05 08:34:17Z, marked pre-release and with 14 assets. This predates the first BSL commit. | It does not establish whether a tag, package, source copy or distribution exists elsewhere. |
| Release lookup for `v0.1.2` | The direct GitHub Release-by-tag endpoint returned 404 at the time checked. | It does not prove that no Git tag or non-GitHub distribution exists. The README's v0.1.2 reference should be reconciled separately. |
| Push Actions runs for final adoption commit | Tests run [51760350053](https://github.com/HelaFaye/OmniCortex/actions/runs/51760350053) and Android run [51760350013](https://github.com/HelaFaye/OmniCortex/actions/runs/51760350013) failed before executing steps; the per-run artifact endpoint returned zero artifacts for both. | It does not prove that no one copied source from GitHub or another channel. |
| Repository metadata | GitHub reported `private: true` / `visibility: private` when checked on 2026-12-25. | It does not reconstruct prior public/private intervals or collaborator access. |

No evidence in these checks establishes a first public BSL distribution date. Conversely, the absence of a GitHub Release or workflow artifact is not proof that no private recipient received a copy or that no external copy exists.

## 4. GitHub account and traffic evidence to preserve

The repository is owned by a personal GitHub account. GitHub documents a personal-account Security log covering actions within the **last 90 days**, accessible from profile menu → **Settings** → **Archives** → **Security log**. It supports repository and action filters and export to JSON or CSV. See [Reviewing your security log](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/reviewing-your-security-log).

Please preserve an export for this repository and date range, using the repository filter `repo:HelaFaye/OmniCortex` and reviewing these documented event types:

- `repo.access` — repository visibility changed (includes previous and new visibility fields).
- `repo.add_member` — a collaborator was added.
- `repo.remove_member` — a collaborator was removed.

The documented event definitions are in [Security log events](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/security-log-events). These events can help establish visibility changes and collaborator changes. They are **not a file-open/read ledger** and a lack of such events does not prove that no person viewed or copied a file. Preserve the raw export, not only screenshots or a summary.

Also capture **Insights → Traffic** while the relevant period remains in GitHub's available window. GitHub documents aggregate views/clones and popular content/referral paths for the **last 14 days**. See [REST API endpoints for repository traffic](https://docs.github.com/en/rest/metrics/traffic). This may show aggregate views/clones or whether `LICENSE` appeared among popular paths, but it does not identify every reader or establish that a particular person downloaded a full source archive.

Separately record any current or historically known collaborators, deploy keys, GitHub Apps, external CI integrations, release downloads, package-registry uploads, mirrors, and direct copies sent to anyone. Current collaborator settings are not a substitute for the historical security log.

## 5. Questions for qualified software-licensing counsel

1. Under the actual BSL 1.1 language and governing law, what event would constitute first public distribution of the specific Licensed Work in these circumstances? Is private access to a collaborator or other recipient relevant to a different type of grant or distribution?
2. What legal effect, if any, did the incomplete root license and Additional Use Grant have during the interval in which they appeared on `main`? Can any terms operate independently, and what notices/copies matter?
3. Did the version label `OmniCortex 0.1.2`, the repository state, a release artifact, or a recipient copy define a specific Licensed Work? The scope manifest was still explicitly a draft, not a positive approved list.
4. Does the stated Change Date of 2030-12-25 apply to any copy/version, or does the BSL's four-year first-distribution rule result in a different date? Do not calculate this without counsel's answer to Question 1.
5. What consequences arise for recipients or copies if the root license is removed from `main` by PR #77? Confirm that corrective repository changes do not purport to revoke earlier grants.
6. How do the earlier README MIT wording, pre-alpha v0.1.1 release, contributor rights, AI-assisted source, H-Neurons MIT adaptations, LittleBit CC BY-NC 4.0 and ComfyUI GPL-3.0 boundary affect the intended future Licensed Work?

## 6. Separate CI runner-allocation issue

The latest exact-head Actions evidence was retrieved from GitHub on 2026-12-27. Four pull-request workflows were created against PR #77 head `9040a480d2aeae60d1ec0df4ee31e81d2245b36a` at **2026-12-25 15:44:30Z (07:44:30 PST)**:

| Workflow | Run | Result | Job summary |
|---|---:|---|---|
| tests | [51809154034](https://github.com/HelaFaye/OmniCortex/actions/runs/51809154034) | failure | 12 failed, 2 skipped |
| android | [51809154052](https://github.com/HelaFaye/OmniCortex/actions/runs/51809154052) | failure | APK job failed; emulator skipped |
| LittleBit client end-to-end | [51809154070](https://github.com/HelaFaye/OmniCortex/actions/runs/51809154070) | failure | 1 job failed |
| binaries | [51809154036](https://github.com/HelaFaye/OmniCortex/actions/runs/51809154036) | failure | 1 job failed; 7 skipped |

The GitHub Actions jobs API was queried for all four runs. **Every failed job** reported `runner_id=0`, an empty `runner_name`, and `steps: []`; jobs started and completed within approximately 2–3 seconds. The job-step endpoint separately returned empty arrays for representative failed jobs from all four workflows. The artifact endpoint returned zero artifacts for each run. Attempts to retrieve the representative job logs returned GitHub's `BlobNotFound` response. The failures therefore occurred before an executable runner step; they are not failed tests, builds, or product commands.

This corrects an earlier handoff note that said the latest docs-only head had no associated workflow runs. The four runs above are associated with exact head `9040a48`; they were created on December 25, not December 27. No subsequent run or successful execution was found for that head in the Actions query made during this refresh.

GitHub's public status page reported all systems operational and no incident for 2026-12-25 when checked ([GitHub Status](https://www.githubstatus.com/)). That does not rule out account-level billing/usage limits, repository policy restrictions, or a non-public runner-allocation problem. Similar symptom reports exist in the [GitHub Community discussion about private repositories and `runner_id=0`](https://github.com/orgs/community/discussions/215971), but community speculation is not a diagnosis.

The connected GitHub interface does not expose the check-run annotations needed to identify the startup error. The next diagnostic evidence remains the annotation/message visible in the failed job's Actions UI, plus the account's Actions usage/budget/payment state. Do not change workflow architecture or claim tests failed at runtime until a runner executes a step. Do not rerun or dispatch CI until account usage/budget and the failure annotation have been reviewed; this avoids starting potentially billable work without a diagnosis.
 
## 7. Current disposition

- PR #77 remains the corrective draft; it is not merged.
- The BSL adoption PRs #71–#74 and CLA PR #76 remain drafts.
- PR #70 remains a separate draft documentation review.
- Do not delete, rewrite, amend or force-push the adoption history.
- Do not state that the temporary license had no legal effect, that no BSL distribution occurred, or that the Change Date has not started until counsel has considered the preserved evidence.
- No source extraction into split plugin repositories is authorized by this evidence record.

**This document is a factual evidence index for review, not legal advice or a legal conclusion.**