# Release handoff — v0.1.2 in preparation; v0.1.1 completed

Updated 2026-12-24. v0.1.2 is being prepared from `main`; its notes are [releases/v0.1.2.md](releases/v0.1.2.md). The v0.1.1 record below is unchanged. Project status is [STATUS.md](STATUS.md), package boundaries are [BINARIES.md](BINARIES.md), and hardware qualification is [GFX906_INFERENCE_HANDOFF.md](GFX906_INFERENCE_HANDOFF.md).

## v0.1.2 — steps

1. **Done in the release-preparation PR:** the project version moves to the root `VERSION` file (`0.1.2`). This closes "Android versioning", item 6 of the ordered work below.
   - `clients/kivy/buildozer.spec` reads it through `version.filename`/`version.regex`.
   - The Android workflow's APK job runs `tests/android/check_apk_version.sh`. It reads the manifest `versionName` with the SDK's `aapt`/`aapt2` and checks the file name too.
   - `extension/build.py` defaults to `VERSION`.
   - The binaries workflow's release gate refuses a tag other than `v$(cat VERSION)`, and a tag without `docs/releases/<tag>.md`.
   - `tests/test_project_version.py` covers these checks, including the checker against a fake `aapt`.
2. **After merge:** the `main` push runs of `tests.yml` and `android.yml` for the merge commit must complete. Android must succeed; the Android run must show the version check passing on the real APK. In `tests.yml` every job except macOS ones must succeed or be skipped (`scripts/ci/release_gate.py`).
   - **Observed 2026-12-24:** on `7995db0`, Android run 51569519571 passed and the APK reported `versionName 0.1.2`.
   - In tests run 51569519481 every job passed except "Native client installer (macOS ARM64)". GitHub could not assign it a hosted runner, on the first run and on re-run ("not acquired by Runner of type hosted even after multiple attempts"). The binaries PR run's `macos-x64` job failed the same way.
   - So macOS jobs became non-blocking. The gate records their results, the release attaches the macOS archives only when they build, and `BUILD_PROVENANCE.txt` lists anything not built.
3. **Tag:** push `v0.1.2` at that exact merge commit. Do not retag or move v0.1.1.
4. **After the binaries workflow:** record here, as for v0.1.1, the run IDs, the asset count, the APK file name and the `SHA256SUMS` check.

The remote agent (`remote/`) keeps its own package version, `0.1.0`. It is versioned separately; this release does not change it.

## Completed release — do not retag or rebuild

- Release: [OmniCortex v0.1.1 — Pre-alpha](https://github.com/HelaFaye/OmniCortex/releases/tag/v0.1.1)
- Tag: `v0.1.1`
- Tag and `main` at publication: `6083fb05648f7e0f4b23f0884e4e02587be65050`
- PR #34 merged into this commit on 2026-12-05.
- Release published as a prerelease; not a draft.
- Binary workflow [#47499792504](https://github.com/HelaFaye/OmniCortex/actions/runs/47499792504) completed successfully.

### Exact-source CI

- Main tests [#47496014442](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014442): all six jobs passed on the exact tagged SHA (pytest, pinned llama.cpp integration, Godot, Kivy desktop, Browser UI and pinned mx CPU slot snapshot).
- Android [#47496014418](https://github.com/HelaFaye/OmniCortex/actions/runs/47496014418): multi-ABI debug APK build and emulator self-test both passed on the exact tagged SHA.
- Binary workflow: immutable llama.cpp resolver and exact-main gate passed; all nine native archives, both browser extension packages, and release upload completed successfully.
- The pinned llama.cpp ref was `b13001`, resolved and built as immutable commit `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`.

### Published assets and integrity

The GitHub release has 14 uploaded assets: nine native archives (Linux x64/x86/ARM64/ARMv7, macOS x64/ARM64, Windows x64/x86/ARM64), the Android debug APK, Chromium and Firefox extension ZIPs, `BUILD_PROVENANCE.txt`, and `SHA256SUMS`.

The release upload job downloaded ten successful Actions artifacts (nine native-platform build artifacts plus one browser-extension artifact; the Android APK came from the exact-main Android run), generated the provenance and checksum files, then ran `sha256sum -c SHA256SUMS`. All 13 entries were reported `OK` before attachment. GitHub's uploaded asset metadata exposes a SHA-256 digest for every release asset. Reconstructing the expected checksum-manifest bytes from the twelve `omnicortex-*` asset digests plus the provenance digest produced 1,252 bytes and SHA-256 `79db6f5477373d4886952258f8614fe8a0f9e175759cef0878ac0d45d7ac867b`, exactly matching the published `SHA256SUMS` asset digest. This verifies consistency between the uploaded files' server-side digest metadata and the published manifest. The release binaries were not independently downloaded to a workstation for a second local `sha256sum -c` run.

The provenance content and digest were also reconstructed and checked: 306 bytes, SHA-256 `ddcc4bde9843a23c9a8d2270596ccdade4521ded4fc873d284b21849f0f70dd0`. It records source SHA `6083fb05648f7e0f4b23f0884e4e02587be65050`, tests run `47496014442`, Android run `47496014418`, and binary run `47499792504`.

### Release caveat found

The attached APK is named `omnicortex-0.1.0-arm64-v8a_armeabi-v7a-debug.apk`. `clients/kivy/buildozer.spec` still declares `version = 0.1.0`. Although the APK build and emulator self-test passed, both its filename and the source Buildozer spec still identify version 0.1.0, not tag v0.1.1. The APK's internal manifest version was not independently decoded in this inspection. Do not replace the immutable release asset. Before the next Android package release, make Buildozer's version derive from the release tag or a single project version source and assert the produced APK manifest metadata matches it.

## Current package/installer inventory

The source-checkout installer profile foundation is now in [PR #37](https://github.com/HelaFaye/OmniCortex/pull/37):

- `scripts/install_product.py --profile studio` retains the existing local Studio/service + browser UI installer.
- `--profile client` stages the Godot remote desktop client per-user, without Studio, PyTorch, llama.cpp or model weights. First launch downloads the pinned Godot 4.7.2-stable runtime and verifies the official SHA-512 manifest. The launcher also enforces the project's Godot 4.7 minimum: stale cached/PATH runtimes are ignored in favor of the pinned download, while an explicitly configured older runtime fails clearly.
- `--profile combined` installs Studio, then the separate Godot client.
- Existing Windows, macOS and Linux GUI bootstrap launchers route to the profile selector and still default to `studio`.

Client runtime mappings: Linux x86-64/ARM64/ARMv7, Windows x64/ARM64, and universal macOS (Intel/Apple silicon). Linux ARMv7 maps to Godot's official `linux.arm32` asset. Windows x86 remains unsupported by this runtime mapping. This is not physical ARM-board qualification.

| Platform | Source-checkout profile | Native package status |
|---|---|---|
| Arch / EndeavourOS | Generic Linux launcher; studio/client/combined | No PKGBUILD/AUR package or repository |
| Debian / Ubuntu | Generic Linux launcher; studio/client/combined | No .deb or APT repository |
| Armbian | Generic Linux launcher; client profile has upstream ARM64 and ARMv7 runtime mappings | No Armbian image/package; ARM board execution unqualified |
| Raspberry Pi OS | Generic Linux launcher; client profile has upstream 64-bit ARM64 and 32-bit ARMv7 runtime mappings | No Pi image/package; physical Pi execution unqualified |
| Windows | BAT launcher; studio/client/combined; tool ZIPs x64/x86/ARM64 | No MSI/MSIX; x86 Godot client unsupported |
| macOS | COMMAND launcher; studio/client/combined; tool tarballs Intel/ARM64 | No signed/notarized DMG or PKG |

The profile installer runs from a repository checkout. It does not yet create portable release archives, native package-manager packages, signed desktop installers, or standalone exported Godot applications. The Android debug APK remains a separate client-only artifact and pairs with an independently hosted Studio. See [BINARIES.md](BINARIES.md).

## Ordered next work

1. **Installer profile CI — PR #37:** the previous exact-head run [#47508348384](https://github.com/HelaFaye/OmniCortex/actions/runs/47508348384) passed all five executed jobs; full pytest reported 1,055 passed, 34 skipped and 7 warnings. The optional mx CPU snapshot job was skipped by its PR trigger. A native-host matrix has now been added to the existing tests workflow for Ubuntu 24.04 x86-64, Windows Server 2025 x64 and macOS 26 ARM64. `tests/native_client_install_smoke.py` installs twice into an isolated temporary user profile, checks the generated native launcher (desktop entry, Start Menu shortcut via PowerShell COM, or macOS app bundle), downloads the pinned Godot 4.7.2-stable runtime and requires the official SHA-512 match, verifies the installed launcher's runtime resolver, then runs headless project import and UI smoke. Merge only after the exact new PR-head run passes. This does not qualify Windows ARM64, Linux ARM64/ARMv7, physical ARM boards, upgrade/uninstall lifecycle, client pairing, or native package formats.
2. **Portable client bundle:** define a versioned, source-provenance-recorded bundle containing the Godot project, installer bootstrap, and client runtime downloader. Keep the Godot runtime separate until downloaded and checksum-verified.
3. **Native Linux packages:** after dependency/licensing review, build Arch/Endeavour PKGBUILD, Debian/Ubuntu .deb, and architecture-aware ARM64 packaging for Armbian/Raspberry Pi OS. Decide whether armhf/ARMv7 should be Studio-only or unsupported.
4. **Windows and macOS packaging:** choose signed MSI/MSIX and signed/notarized DMG/PKG or documented portable packages. No unsigned installer should be presented as a trusted release distribution.
5. **Package validation:** clean install/upgrade/uninstall tests in VMs or target images for each OS/architecture; test client-only pairing against a separate Studio host and combined local operation separately. ARM hardware validation is distinct from CI builds and QEMU.
6. **Android versioning:** done for v0.1.2 (see the steps above); confirm it on the first real APK built from `main`.
7. **Release workflow:** preserve immutable source refs and exact-main tests/Android gates. Avoid making best-effort 32-bit/QEMU jobs block required release uploads after required artifacts are ready.
8. **Rights and notices:** continue ownership/provenance/GPL-boundary and artifact-level third-party notice clearance. v0.1.1 publication did not create a general license or activate the draft BSL grant.
9. **Hardware qualification:** run the operator-only MI50/gfx906 HIP build, backend-op parity and GPU session-snapshot procedure; hosted CPU and emulator checks are not substitutes.

Do not modify v0.1.1 assets, infer a license grant, or claim physical hardware qualification. v0.1.2 is tagged only after the steps above.
