# Release handoff — v0.1.1 completed

Updated 2026-12-05. This document records the completed v0.1.1 binary pre-alpha release and the next release-engineering work. The canonical release notes are [releases/v0.1.1.md](releases/v0.1.1.md); project status is [STATUS.md](STATUS.md), package boundaries are [BINARIES.md](BINARIES.md), and hardware qualification is [GFX906_INFERENCE_HANDOFF.md](GFX906_INFERENCE_HANDOFF.md).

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

There are generic bootstrap scripts for Windows, macOS and Linux, but no OS-native client-only or client+server installer families:

| Platform | What exists now | What is not published |
|---|---|---|
| Arch / EndeavourOS | Generic Linux installer; pacman prerequisite hints | PKGBUILD/AUR package, separate client/server variants |
| Debian / Ubuntu | Generic Linux installer; apt prerequisite hints | .deb/APT repo, separate client/server variants |
| Armbian | Generic Linux installer; Linux ARM64/ARMv7 supporting tool archives | Armbian image or dedicated package/installer |
| Raspberry Pi OS | Generic Linux installer; Linux ARM64/ARMv7 supporting tool archives | Pi-specific image or dedicated package/installer |
| Windows | `Install OmniCortex.bat` bootstrap; ZIP tool bundles x64/x86/ARM64 | MSI/MSIX and separate client/server installers |
| macOS | `Install OmniCortex.command` bootstrap; x64/ARM64 tool tarballs | Signed DMG/PKG and separate client/server installers |

The current root installer sets up the Python Studio application and browser UI on one machine. The Godot and terminal clients can connect to a remote Studio, but there are no dedicated published desktop-client-only installers. The Android debug APK is client-only and pairs with a separate Studio host. See [BINARIES.md](BINARIES.md).

## Ordered next work

1. **Android versioning:** replace the static Buildozer version with a version supplied from the release tag/project version and add a CI assertion against APK manifest metadata.
2. **Define product package profiles:** explicitly specify a client-only desktop package (Godot client, and whether the terminal client is bundled), a Studio/server package, and a combined local client+server installer. Do not call the current llama-tools/remote-agent archives any of these.
3. **Add native package targets only after deciding the support contract:** Arch/Endeavour (PKGBUILD/package repository), Debian/Ubuntu (deb/repository), Armbian/Raspberry Pi OS (arm64 and armhf/armv7 package variants), Windows (signed MSI/MSIX or documented portable bundle), macOS (signed/notarized DMG/PKG or documented portable bundle). Keep package architecture and OS/ABI requirements explicit.
4. **Package validation:** install/uninstall/upgrade tests on clean target images or VMs for each supported distro and architecture; test client-only pairing against a separate Studio host and combined local operation separately. ARM hardware testing is distinct from QEMU build success.
5. **Release workflow:** preserve immutable source refs and exact-main tests/Android gates. Avoid making best-effort 32-bit/QEMU jobs block the required release upload after required artifacts are ready, but retain and report their outcome accurately.
6. **Rights and notices:** continue the ownership/provenance/GPL-boundary and artifact-level third-party notice audit. v0.1.1 publication did not create a general license or activate the draft BSL grant.
7. **Hardware qualification:** run the operator-only MI50/gfx906 HIP build, backend-op parity and GPU session-snapshot procedure; hosted CPU and emulator checks are not substitutes.

Do not create another tag, modify v0.1.1 assets, infer a license grant, or claim physical hardware qualification as part of this closeout.
