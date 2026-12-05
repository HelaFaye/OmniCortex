# v0.1.0 pre-alpha release handoff

Updated 2026-12-04. This is the operational handoff for publishing the first OmniCortex pre-alpha release. The repository-wide progress record is [STATUS.md](STATUS.md); release asset contents and limitations are in [the release notes](releases/v0.1.0.md).

## v0.1.0 WIP publication authorized — source only, no license

The maintainer has explicitly authorized a **source-only GitHub prerelease** for `v0.1.0` without adopting a project license. This changes the earlier hold only for an immutable source snapshot. It does not grant a general permission to install, run, modify, or redistribute OmniCortex-authored materials outside the limited rights provided by GitHub's platform terms and applicable law.

The tag workflow has a dedicated `v0.1.0` path that publishes the GitHub prerelease and skips every compiled/package deliverable. Do not attach or publish platform bundles, the Android APK, browser-extension packages, PyInstaller artifacts, build provenance, or checksums for this WIP.

**The binary/usable-release hold remains in place.** The preliminary coverage audit still has unresolved ownership, upstream-derived code, GPL boundary, third-party package, and artifact-notice findings. A source-only snapshot does not resolve those findings or grant permission to use the code. No root `LICENSE` or source-file BSL headers are added. The BSL proposal and coverage audit remain documentation drafts only.

The `v0.1.0` tag may be created only from a current `main` commit after both `tests.yml` and `android.yml` push workflows complete successfully for that exact SHA. The Android run is a CI gate only; no APK is released. Full binary release requires a separate rights-clearance decision and matching artifact-level notices.

## Source and merge state

- PR [#26](https://github.com/HelaFaye/OmniCortex/pull/26) and release-preparation PR [#27](https://github.com/HelaFaye/OmniCortex/pull/27) are merged.
- Licensing documentation PR [#30](https://github.com/HelaFaye/OmniCortex/pull/30) is merged at [`c9b2971`](https://github.com/HelaFaye/OmniCortex/commit/c9b2971110065623c33c31afaf02efefdae228c8). Its BSL proposal remains non-operative.
- The source-only WIP release procedure is defined in `.github/workflows/binaries.yml` and these release notes.
- At the last pre-release inspection, `main` was `9aba7bf4f7f9dca3d7a6447bfc6b6a1644b0d978`; no `v0.1.0` tag or GitHub release existed. Re-read `main` immediately before tagging because this commit is expected to advance.

## Verified PR-head qualification

All three PR #27 workflows passed on exact head `a4fe4cd889b81e567bb9feeb3eb3fae8edbb7240`:

- [Tests #47442978176](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978176): 993 passed, 34 skipped, 7 warnings; Browser UI, Godot native UI, Kivy desktop UI, llama.cpp integration and the pinned mx CPU snapshot lane reported successful/skipped according to their configured optionality.
- [Android #47442978190](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978190): multi-ABI APK build and x86-64 emulator APK build passed; the Android 13 emulator self-test passed. The debug APK and emulator report artifacts were uploaded.
- [Binaries #47442978233](https://github.com/HelaFaye/OmniCortex/actions/runs/47442978233): all 10 matrix targets completed successfully, including the best-effort Linux ARMv7 QEMU target; browser extension packaging passed. The default llama.cpp tag `b13001` resolved to and each platform build verified immutable commit `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`.

The first post-merge Android attempt on PR #26's merge commit failed during Gradle resolution after Maven Central returned HTTP 429 responses; its emulator self-test never started. PR #27 serializes APK and emulator jobs and shares the Gradle dependency cache; the exact PR-head Android run above passed.

## Exact-main WIP release gate

The tag-triggered `binaries` workflow checks the tagged commit against successful `tests.yml` and `android.yml` push workflows on `main`. Both runs must have `head_sha == GITHUB_SHA`. Do not create the tag until both workflows are completed successfully on the exact current `main` SHA.

For exactly `v0.1.0`, the workflow skips `native`, `container`, `windows`, and `extension` build jobs and uses the `source-only-wip-release` job to publish a prerelease with no uploaded assets. GitHub's generated source archives are the only release downloads. All other `v*` tags retain the existing binary-release pipeline and its separate rights/notice requirements.

The `android.yml` push trigger includes changes to `.github/workflows/binaries.yml` and `docs/releases/**`; the WIP release-policy commit touches both so the exact new main SHA receives the required Android workflow run.

## Tag and publish

Once exact-main tests and Android are both green and `main` has not advanced, create the annotated tag from a local checkout:

```sh
git fetch origin main
git switch main
git pull --ff-only
git rev-parse HEAD
git ls-remote --tags origin refs/tags/v0.1.0
git tag -a v0.1.0 -m "OmniCortex v0.1.0 — WIP (source only; no license)"
git push origin v0.1.0
```

The `git ls-remote` command must show no existing tag ref. Confirm `git rev-parse HEAD` matches the SHA with successful exact-main test and Android workflows immediately before creating the tag.

After pushing the tag:

1. Confirm the `binaries` workflow starts for `refs/tags/v0.1.0` and the exact-main gate resolves both successful run IDs for that SHA.
2. Confirm `source-only-wip-release` succeeds and GitHub shows **OmniCortex v0.1.0 — WIP (source only; no license)** as a prerelease.
3. Confirm no uploaded binary, Android, extension, provenance, or checksum assets are attached. GitHub's generated source archives are expected.
4. Record the tag SHA, exact-main CI run IDs, and release URL here and in `docs/STATUS.md`.

Do not use the normal binary release job for this version. Full binary packaging requires a separate release decision after the outstanding rights and artifact-level notice work is complete.

## Qualification boundaries

The Android deliverable is a debug APK, not a Play Store-signed release. Hosted CI and its emulator do not qualify a physical Android device or real Studio pairing. Physical MI50/gfx906 ROCm/HIP, GPU offload and numerical parity, Orange Pi/Proxmox deployment, and sustained target workload remain unqualified. The published release notes must retain these limitations.
