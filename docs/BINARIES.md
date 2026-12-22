# Prebuilt binaries

`.github/workflows/binaries.yml` builds two kinds of binary for every platform:

- **The llama.cpp tools OmniCortex drives:**
  - `llama-cett-dump`, the activation extractor;
  - `llama-server`;
  - `llama-quantize`;
  - `llama-eval-callback`.
- **The remote agent** as a single executable, `omnicortex-remote`. Copy it to another computer and run
  `omnicortex-remote pair` there ([REMOTE.md](REMOTE.md)). That computer needs no Python and no checkout.

| package | built on | llama.cpp backend | notes |
|---|---|---|---|
| `windows-x64` | Windows Server 2022 | CPU | |
| `windows-x86` | Windows Server 2022, Win32 | CPU (no AVX) | 32-bit: models up to about 2 GB |
| `windows-arm64` | Windows 11 on ARM | CPU | Snapdragon and other ARM laptops |
| `macos-arm64` | macOS 15, Apple silicon | Metal | all five native executables are checked as thin `arm64` binaries |
| `macos-x64` | macOS 15, Apple silicon, cross-compiled for Intel | Metal | PyInstaller is explicitly targeted at `x86_64`; all five native executables are checked as thin Intel binaries, and the helper smoke runs under Rosetta |
| `linux-x64` | Ubuntu 24.04 | CPU | |
| `linux-arm64` | Ubuntu 24.04 on ARM | CPU | Raspberry Pi 4/5 (64-bit OS), ARM servers |
| `linux-x86` | Debian 12 i386 container | CPU (no AVX) | best effort: 32-bit |
| `linux-armv7` | Debian 12 armhf container (QEMU) | CPU | best effort: 32-bit ARM, slow to build |
| Android APK | Ubuntu 24.04 Android CI runner | Kivy / python-for-android | debug APK for sideloaded pre-alpha testing; not Play Store-signed |

**Static executables.** The tools are linked statically, so they run from any folder with nothing beside
them; the Metal shader file comes along on macOS.

**macOS architecture gate.** `scripts/ci/build_unix.sh` passes PyInstaller an explicit `--target-arch` (`x86_64` for Intel or `arm64` for Apple silicon). Before the smoke test and archive step, `lipo -archs` must report exactly the package's expected architecture for `omnicortex-remote` and each of the four `llama-*` executables. A host-side `--help` invocation alone is not accepted as proof that every packaged executable targets the intended Mac.

**GPU builds.** The packages are CPU builds, and Metal on Macs. CUDA, ROCm and Vulkan builds depend on the
GPU and its driver, so OmniCortex builds them on the machine that has the GPU: **Setup → Build llama.cpp**,
or `scripts/build_llama_tools.sh --backend cuda|hip|vulkan`.

**32-bit targets** (`windows-x86`, `linux-x86`, `linux-armv7`) are built without AVX, FMA and F16C, and
llama.cpp supports them on a best-effort basis. If one fails to build, the rest of the run still
publishes.

## When it runs

- **A tag `v*`** builds every platform package and extension. The release job also downloads the Android APK
  from the successful `main` Android workflow for the exact same commit; it fails closed if that matching artifact
  is unavailable. It attaches the packages, the debug APK, `BUILD_PROVENANCE.txt`, and `SHA256SUMS` to the
  release. The provenance file records the OmniCortex commit, resolved immutable llama.cpp commit, Android CI run,
  and release-build run.
- **By hand**, from Actions → binaries → Run workflow. The default is the reviewed upstream llama.cpp
  `b13001` tag, verified to resolve to `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`. An operator may explicitly
  override it with a reviewed tag or commit. CI resolves the selected ref to a commit SHA and verifies that every
  platform build used that exact commit; the tag-triggered release records both the ref and commit in
  `BUILD_PROVENANCE.txt`.
- **Pull requests** that change the build scripts, `llama-tools/` or `remote/` run it too, so a broken
  build shows up before release.

## Building one locally

```bash
bash scripts/ci/build_unix.sh linux-x64            # or macos-arm64, linux-arm64…  -> dist/omnicortex-linux-x64.tar.gz
SKIP_LLAMA=1 bash scripts/ci/build_unix.sh linux-x64   # only the agent
pwsh scripts/ci/build_windows.ps1 -Target windows-x64 -Arch x64
```

`BACKEND=metal|vulkan|cuda|hip` and `CMAKE_EXTRA="…"` pass through to `scripts/build_llama_tools.sh`.

## Installers versus platform tool bundles

The release archives above are **supporting native tools**, not installable OmniCortex Studio distributions. They contain the llama.cpp executables and the `omnicortex-remote` agent. They do not contain a full Python Studio installation, model weights, or a separately installable desktop client. Studio itself is installed from the repository and launched as a local server with its browser UI.

The repository now has three source-checkout bootstrap profiles (`studio`, `client`, `combined`) selected by `scripts/install_product.py`. Existing double-click launchers default to `studio` and accept `--profile client` or `--profile combined`. These are per-user/script-based installs, not native package-manager products:

| Platform family | Current bootstrap | Native package status |
|---|---|---|
| Arch Linux / EndeavourOS | `install-gui.sh --profile studio\|client\|combined`; prints `pacman` prerequisites where needed | No `PKGBUILD`, AUR package, or distro-maintained repository |
| Debian / Ubuntu | `install-gui.sh --profile studio\|client\|combined`; prints `apt` prerequisites such as Python venv support | No `.deb` package or APT repository |
| Armbian | Same generic Linux bootstrap; Godot client on ARM64 and ARMv7 | No Armbian-specific image or package; physical board qualification remains pending |
| Raspberry Pi OS | Same generic Linux bootstrap; Godot client on 64-bit ARM64 and 32-bit ARMv7 OS | No Pi-specific image or package; physical board qualification remains pending |
| Windows | `Install OmniCortex.bat --profile studio\|client\|combined` | No MSI/MSIX installer. Release ZIPs are supporting tool bundles for x64, x86 and ARM64; Godot client supports x64/ARM64 only |
| macOS | `Install OmniCortex.command --profile studio\|client\|combined` | No signed DMG/PKG installer. Godot client uses the universal runtime for Intel and Apple silicon |

The bootstrap installers are scripts, not native package-manager packages. They create a Python virtual environment, install the OmniCortex application dependencies (and optionally PyTorch/extras), then create a launcher/shortcut where supported. Linux's generic script covers apt-, pacman-, dnf- and zypper-based systems; recognition of a distro is not the same as a distro-specific package or hardware qualification. On ARM boards, `--no-torch` is the smaller Studio/llama.cpp path when a suitable PyTorch wheel or GPU backend is unavailable.

### Client-only versus client+server

- **Client+server:** the current repository installer installs the Studio application/service and its browser UI together on one host. The browser is the default UI; Studio runs locally and serves it over HTTP(S).
- **Client-only desktop:** the `client` profile installs the Godot project and per-user launcher; first launch downloads Godot 4.7.2-stable and checks its official SHA-512 release manifest. Supported runtime targets are Linux x86-64/ARM64/ARMv7, Windows x64/ARM64, and universal macOS. It can connect to a Studio on another machine. This is a source-checkout installer profile, not a native package or a standalone exported Godot application.
- **Combined:** the `combined` profile installs Studio first, then the separate Godot client launcher. The browser UI remains available as the local Studio UI.
- **Client-only Android:** v0.1.1 includes a Kivy debug APK that pairs with a Studio host. It is a sideloadable debug build, not a Play Store-signed package; its filename and Buildozer spec still identify version 0.1.0, not release tag v0.1.1.

There are still no current `.deb`, `.rpm`, Arch/AUR, Flatpak, AppImage, MSI/MSIX, DMG or PKG deliverables. The generic scripts and native tool archives should not be described as those package formats. The per-user profile installer is the foundation for subsequent portable bundles and native package targets, not their replacement.
