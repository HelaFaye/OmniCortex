# v0.1.0 pre-alpha release handoff

Updated 2026-12-04. This is the operational handoff for publishing the first OmniCortex pre-alpha release. The repository-wide progress record is [STATUS.md](STATUS.md); release asset contents and limitations are in [the release notes](releases/v0.1.0.md).

## Licensing hold — release blocked pending rights clearance

The interim posture in [LICENSING.md](LICENSING.md) grants no general project-wide permission to use OmniCortex-authored software outside GitHub. GitHub's platform view/fork permissions do not provide recipients with a general license to install, run, modify, or redistribute the release assets.

**Do not create or push the `v0.1.0` tag or publish the binary/Android/extension assets while this interim posture is in effect.** A green CI run does not clear this licensing gate. Before publishing a usable release, obtain legal review of historical licensing and ownership, complete the third-party component inventory, and publish an express license or separate written terms that cover the specific source and artifacts being distributed. The proposed BSL 1.1 terms are documented in [BUSL-1.1-DRAFT.md](licensing/BUSL-1.1-DRAFT.md), with open source-coverage and compatibility findings in [COVERAGE_AUDIT.md](licensing/COVERAGE_AUDIT.md). These are documentation drafts only, merged by PR [#30](https://github.com/HelaFaye/OmniCortex/pull/30) at [`c9b2971`](https://github.com/HelaFaye/OmniCortex/commit/c9b2971110065623c33c31afaf02efefdae228c8). Neither document is an operative license. No root `LICENSE` or source-file BSL headers were added. The final BSL implementation would require the precise version-specific Change Date and Change License plus conspicuous display of the completed standard license in each Licensed Work copy. Retain all independent third-party licenses and required notices.

This hold is independent of the technical CI gate below. Reassess this section only after the applicable rights and license documents are in place.


## Source and merge state

- PR [#26](https://github.com/HelaFaye/OmniCortex/pull/26) is merged at `eb5246fde304bed6f2d1fd2eb832c9b14c19515c`.
- Release preparation PR [#27](https://github.com/HelaFaye/OmniCortex/pull/27) is squash-merged at `86434c8c2f3d2e67849fece3cddd6907c406ee15`.
- The confirmed `main` head at this handoff snapshot is `86434c8c2f3d2e67849fece3cddd6907c406ee15`.
- No `v0.1.0` tag exists and no GitHub release has been published.

## Verified PR-head qualification

All three PR #27 workflows passed on exact head `a4fe4cd889b81e567bb9feeb3eb3fae8edbb7240`:

- [Tests #47442978176](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978176): 993 passed, 34 skipped, 7 warnings; Browser UI, Godot native UI, Kivy desktop UI, llama.cpp integration and the pinned mx CPU snapshot lane reported successful/skipped according to their configured optionality.
- [Android #47442978190](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978190): multi-ABI APK build and x86-64 emulator APK build passed; the Android 13 emulator self-test passed. The debug APK and emulator report artifacts were uploaded.
- [Binaries #47442978233](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978233): all 10 matrix targets completed successfully, including the best-effort Linux ARMv7 QEMU target; browser extension packaging passed. The default llama.cpp tag `b13001` resolved to and each platform build verified immutable commit `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`.

The first post-merge Android attempt on PR #26's merge commit failed during Gradle resolution after Maven Central returned HTTP 429 responses; its emulator self-test never started. PR #27 serializes APK and emulator jobs and shares the Gradle dependency cache; the exact PR-head Android run above passed.

## Exact-main release gate

The PR #27 merge triggered new push workflows on exact main commit `86434c8c2f3d2e67849fece3cddd6907c406ee15`:

- [Main tests #47453820899](https://github.com/HelaFaye/OmniCortex/actions/runs/47453820899)
- [Main Android #47453820908](https://github.com/HelaFaye/OmniCortex/actions/runs/47453820908)

At this handoff snapshot both were still in progress. Godot native UI and Kivy desktop UI had completed successfully in the tests workflow; pytest, Browser UI, llama.cpp integration, pinned mx CPU snapshot integration, and the Android APK job were still active. **Do not create or push the release tag until both workflows complete successfully for the exact final `main` commit.** Recheck the main ref and both run head SHAs immediately before tagging.

The tag-triggered `binaries` workflow has a fail-closed `main-ci-gate`: it requires successful `tests.yml` and `android.yml` push runs on `main` whose head SHA matches the tag's commit. The release job then attaches platform packages, browser extension packages, the matching same-commit Android debug APK, `BUILD_PROVENANCE.txt`, and `SHA256SUMS`. The provenance file records the source commit, immutable llama.cpp commit, CI run IDs and release build run.

## Tag and publish

The connected GitHub operations used for this work can inspect refs and create/merge pull requests, but do not expose a Git tag creation/push operation. Once both exact-main gates are green and `main` has not advanced, create the annotated tag from a local checkout:

```sh
git fetch origin main
git switch main
git pull --ff-only
git ls-remote --tags origin refs/tags/v0.1.0
git tag -a v0.1.0 -m "OmniCortex v0.1.0 — Pre-alpha"
git push origin v0.1.0
```

The `git ls-remote` command must return no existing tag ref before creating it. Verify `git rev-parse HEAD` is the approved, green main commit immediately before the tag command.

After the push:

1. Confirm the tag-triggered `binaries` workflow starts on that exact commit and its exact-main gate resolves the successful main tests and Android run IDs.
2. Confirm all required native platform jobs and extension packaging pass. The 32-bit Linux/Windows jobs are documented best-effort targets.
3. Confirm the release is titled **OmniCortex v0.1.0 — Pre-alpha** and marked as a prerelease.
4. Download every release asset; verify `SHA256SUMS` with `sha256sum -c SHA256SUMS`; inspect `BUILD_PROVENANCE.txt` and confirm its source, dependency and run IDs match the tag and CI records.

## Qualification boundaries

The Android deliverable is a debug APK, not a Play Store-signed release. Hosted CI and its emulator do not qualify a physical Android device or real Studio pairing. Physical MI50/gfx906 ROCm/HIP, GPU offload and numerical parity, Orange Pi/Proxmox deployment, and sustained target workload remain unqualified. The published release notes must retain these limitations.
