#!/usr/bin/env python3
"""Install the OmniCortex Godot desktop client without installing Studio or PyTorch.

The project is copied per-user. Godot itself is downloaded on first launch by
plugins/godot-client/get_godot.py, which verifies the upstream SHA-512 manifest.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "godot-client"
GODOT_VERSION = "4.7.2-stable"

# Keep these targets aligned with plugins/godot-client/get_godot.py. The
# installer refuses targets for which that helper has no verified runtime.
RUNTIME_ASSETS = {
    ("Linux", "x86_64"): "linux.x86_64",
    ("Linux", "aarch64"): "linux.arm64",
    ("Linux", "arm64"): "linux.arm64",
    ("Linux", "armv7l"): "linux.arm32",
    ("Linux", "armv7"): "linux.arm32",
    ("Windows", "amd64"): "win64.exe",
    ("Windows", "x86_64"): "win64.exe",
    ("Windows", "arm64"): "windows_arm64.exe",
}


def runtime_asset(system: str, machine: str) -> str | None:
    """Return the matching upstream Godot asset suffix, or None if unsupported."""
    if system == "Darwin" and machine in {"x86_64", "arm64", "aarch64"}:
        return "macos.universal"
    return RUNTIME_ASSETS.get((system, machine.lower()))


def default_install_dir(
    system: str | None = None,
    home: Path | None = None,
    environ: dict[str, str] | None = None,
) -> Path:
    system = system or platform.system()
    home = home or Path.home()
    env = os.environ if environ is None else environ
    if system == "Windows":
        base = Path(env.get("LOCALAPPDATA") or (home / "AppData" / "Local"))
        return base / "OmniCortex" / "Client"
    if system == "Darwin":
        return home / "Library" / "Application Support" / "OmniCortex" / "Client"
    base = Path(env.get("XDG_DATA_HOME") or (home / ".local" / "share"))
    return base / "omnicortex" / "client"


def copy_client(plugin_dir: Path, install_dir: Path) -> Path:
    """Copy only the Godot client project and its verified-runtime bootstrap."""
    if not (plugin_dir / "client" / "project.godot").is_file():
        raise FileNotFoundError(f"Godot client project not found under {plugin_dir}")
    if not (plugin_dir / "get_godot.py").is_file() or not (plugin_dir / "open.py").is_file():
        raise FileNotFoundError(f"Godot client bootstrap scripts are missing under {plugin_dir}")

    install_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        plugin_dir / "client",
        install_dir / "client",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".godot", ".DS_Store"),
    )
    shutil.copy2(plugin_dir / "get_godot.py", install_dir / "get_godot.py")
    shutil.copy2(plugin_dir / "open.py", install_dir / "open.py")
    return install_dir / "open.py"


def write_install_metadata(install_dir: Path, godot_version: str = GODOT_VERSION) -> Path:
    path = install_dir / "client-install.json"
    metadata = {"schema_version": 1, "godot_version": godot_version}
    path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return path


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _desktop_escape(value: str) -> str:
    """Quote a path for a freedesktop .desktop Exec field."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$").replace("`", "\\`").replace("%", "%%") + '"'


def make_shortcut(
    system: str,
    install_dir: Path,
    python_executable: str,
    home: Path | None = None,
    environ: dict[str, str] | None = None,
    runner=subprocess.run,
) -> Path:
    """Create a per-user launcher. Does not require administrator privileges."""
    home = home or Path.home()
    env = os.environ if environ is None else environ
    entry = install_dir / "open.py"

    if system == "Windows":
        start = Path(env.get("APPDATA") or (home / "AppData" / "Roaming"))
        start = start / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        start.mkdir(parents=True, exist_ok=True)
        shortcut = start / "OmniCortex Client.lnk"
        args = _ps_quote(f'"{entry}"')
        ps = (
            f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({_ps_quote(str(shortcut))});"
            f"$s.TargetPath={_ps_quote(python_executable)};"
            f"$s.Arguments={args};"
            f"$s.WorkingDirectory={_ps_quote(str(install_dir))};"
            "$s.Description='OmniCortex remote desktop client';$s.Save()"
        )
        result = runner(
            ["powershell", "-NoProfile", "-Command", ps],
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip()[-500:] or "could not create the Start menu shortcut")
        return shortcut

    if system == "Darwin":
        app = home / "Applications" / "OmniCortex Client.app"
        macos = app / "Contents" / "MacOS"
        macos.mkdir(parents=True, exist_ok=True)
        exe_name = "OmniCortex Client"
        plist = (
            "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            "<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" "
            "\"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">\n"
            "<plist version=\"1.0\"><dict>"
            "<key>CFBundleName</key><string>OmniCortex Client</string>"
            "<key>CFBundleDisplayName</key><string>OmniCortex Client</string>"
            "<key>CFBundleIdentifier</key><string>org.omnicortex.client</string>"
            f"<key>CFBundleExecutable</key><string>{exe_name}</string>"
            "<key>CFBundlePackageType</key><string>APPL</string>"
            "</dict></plist>\n"
        )
        (app / "Contents" / "Info.plist").write_text(plist, encoding="utf-8")
        executable = macos / exe_name
        executable.write_text(
            "#!/bin/sh\n"
            f"exec {shlex.quote(python_executable)} {shlex.quote(str(entry))} \"$@\"\n",
            encoding="utf-8",
        )
        executable.chmod(0o755)
        return app

    data_home = Path(env.get("XDG_DATA_HOME") or (home / ".local" / "share"))
    applications = data_home / "applications"
    applications.mkdir(parents=True, exist_ok=True)
    desktop = applications / "omnicortex-client.desktop"
    desktop.write_text(
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=OmniCortex Client\n"
        "Comment=Connect to a remote OmniCortex Studio\n"
        f"Exec={_desktop_escape(python_executable)} {_desktop_escape(str(entry))}\n"
        "Terminal=true\n"
        "Categories=Development;Science;\n",
        encoding="utf-8",
    )
    desktop.chmod(0o644)
    return desktop


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--install-dir", type=Path, help="client install directory (default: per-user)")
    parser.add_argument("--no-shortcut", action="store_true", help="copy the client without creating a launcher")
    parser.add_argument("--check", action="store_true", help="show the plan without copying files")
    args = parser.parse_args(argv)

    system, machine = platform.system(), platform.machine().lower()
    asset = runtime_asset(system, machine)
    print(f"Client target: {system} {machine}")
    if asset is None:
        print(
            "No verified Godot runtime mapping exists for this OS/architecture. "
            "Supported targets are Linux x86-64/ARM64/ARMv7, Windows x64/ARM64, and universal macOS.",
            file=sys.stderr,
        )
        return 2

    install_dir = (args.install_dir or default_install_dir()).expanduser()
    print(f"Godot runtime: {GODOT_VERSION} ({asset}); downloaded and SHA-512-verified on first launch")
    print(f"Client files: {install_dir}")
    print(f"Python launcher: {sys.executable}")
    if not args.no_shortcut:
        if system == "Windows":
            print(f"Start menu: {Path(os.environ.get('APPDATA', str(Path.home()))) / 'Microsoft/Windows/Start Menu/Programs/OmniCortex Client.lnk'}")
        elif system == "Darwin":
            print(f"Application: {Path.home() / 'Applications' / 'OmniCortex Client.app'}")
        else:
            data_home = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local/share"))
            print(f"Application menu: {data_home / 'applications/omnicortex-client.desktop'}")
    if args.check:
        return 0

    try:
        entry = copy_client(PLUGIN, install_dir)
        metadata = {"schema_version": 1, "godot_version": GODOT_VERSION}
        (install_dir / "client-install.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        if not args.no_shortcut:
            shortcut = make_shortcut(system, install_dir, sys.executable)
            print(f"Created {shortcut}")
    except (OSError, RuntimeError) as exc:
        print(f"Client installation failed: {exc}", file=sys.stderr)
        return 1

    print(f"Installed client sources at {install_dir}")
    print("The first launch downloads Godot 4.7.2-stable and verifies its upstream SHA-512 checksum.")
    print(f"Launcher: {sys.executable} {entry}")
    print("The client does not install Studio, PyTorch, llama.cpp, or model weights.")
    return 0


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        sys.exit("OmniCortex Client installer needs Python 3.10 or newer.")
    sys.exit(main())
