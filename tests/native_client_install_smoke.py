"""Native-host smoke test for the per-user Godot client installer."""
from __future__ import annotations

import importlib.util
import json
import os
import plistlib
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install_product.py"
GODOT_VERSION = "4.7.2-stable"


def run(command: list[str], *, env: dict[str, str], cwd: Path, timeout: int = 180) -> subprocess.CompletedProcess[str]:
    print("+", subprocess.list2cmdline(command), flush=True)
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True,
                            timeout=timeout, check=False)
    if result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n", flush=True)
    if result.stderr:
        print(result.stderr, file=sys.stderr,
              end="" if result.stderr.endswith("\n") else "\n", flush=True)
    if result.returncode:
        raise RuntimeError(f"command failed with exit {result.returncode}: {command!r}")
    return result


def release_windows_godot_handles(godot: Path, *, env: dict[str, str]) -> None:
    """Stop only processes executing this test's temporary Godot binary.

    Windows keeps an executable locked while any process still has that image
    mapped. Godot can leave a helper/editor process behind after the headless
    child exits; remove those exact-path processes before TemporaryDirectory
    attempts to delete the verified runtime.
    """
    cleanup_env = dict(env)
    cleanup_env["OMNICORTEX_GODOT_RUNTIME_EXE"] = str(godot.resolve())
    script = r"""
$ErrorActionPreference = 'Stop'
$target = [System.IO.Path]::GetFullPath($env:OMNICORTEX_GODOT_RUNTIME_EXE)
function Get-TargetGodotProcesses {
    @(Get-CimInstance Win32_Process | Where-Object {
        $_.ExecutablePath -and
        [System.StringComparer]::OrdinalIgnoreCase.Equals(
            [System.IO.Path]::GetFullPath($_.ExecutablePath), $target)
    })
}
$running = Get-TargetGodotProcesses
foreach ($process in $running) {
    Write-Output "Stopping leftover test Godot process $($process.ProcessId)"
    Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue
}
$deadline = (Get-Date).AddSeconds(10)
do {
    Start-Sleep -Milliseconds 250
    $stillRunning = Get-TargetGodotProcesses
} while ($stillRunning.Count -gt 0 -and (Get-Date) -lt $deadline)
if ($stillRunning.Count -gt 0) {
    Write-Error "Godot process still holds the temporary runtime: $($stillRunning.ProcessId -join ',')"
    exit 1
}
Start-Sleep -Milliseconds 500
"""
    run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        env=cleanup_env, cwd=ROOT, timeout=30)


def inspect_native_launcher(system: str, *, home: Path, data_home: Path,
                            install_dir: Path, env: dict[str, str]) -> None:
    entry = install_dir / "open.py"
    if system == "Linux":
        desktop = data_home / "applications" / "omnicortex-client.desktop"
        assert desktop.is_file(), f"desktop entry was not created: {desktop}"
        rows = {}
        for line in desktop.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                rows[key] = value
        assert rows.get("Type") == "Application"
        assert rows.get("Name") == "OmniCortex Client"
        assert rows.get("Terminal") == "true"
        assert shlex.split(rows.get("Exec", "")) == [sys.executable, str(entry)]
        print(f"Verified Linux desktop entry: {desktop}", flush=True)
        return

    if system == "Darwin":
        app = home / "Applications" / "OmniCortex Client.app"
        plist_path = app / "Contents" / "Info.plist"
        executable = app / "Contents" / "MacOS" / "OmniCortex Client"
        assert plist_path.is_file(), f"application Info.plist is missing: {plist_path}"
        assert executable.is_file(), f"application executable is missing: {executable}"
        with plist_path.open("rb") as stream:
            info = plistlib.load(stream)
        assert info.get("CFBundleIdentifier") == "org.omnicortex.client", info
        assert info.get("CFBundleExecutable") == "OmniCortex Client", info
        assert executable.stat().st_mode & 0o111, "application launcher is not executable"
        launcher = executable.read_text(encoding="utf-8")
        assert launcher.startswith("#!/bin/sh\n")
        assert shlex.quote(sys.executable) in launcher
        assert shlex.quote(str(entry)) in launcher
        print(f"Verified macOS application bundle: {app}", flush=True)
        return

    if system == "Windows":
        shortcut_dir = Path(env["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        shortcut = shortcut_dir / "OmniCortex Client.lnk"
        assert shortcut.is_file(), f"Start Menu shortcut was not created: {shortcut}"
        quoted = "'" + str(shortcut).replace("'", "''") + "'"
        ps = (
            f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({quoted});"
            "[pscustomobject]@{TargetPath=$s.TargetPath;Arguments=$s.Arguments;"
            "WorkingDirectory=$s.WorkingDirectory}|ConvertTo-Json -Compress"
        )
        result = run(["powershell", "-NoProfile", "-Command", ps],
                     env=env, cwd=ROOT, timeout=30)
        data = json.loads(result.stdout)
        assert Path(data["TargetPath"]) == Path(sys.executable), data
        assert data["Arguments"] == f'"{entry}"', data
        assert Path(data["WorkingDirectory"]) == install_dir, data
        print(f"Verified Windows Start Menu shortcut: {shortcut}", flush=True)
        return

    raise AssertionError(f"unexpected host OS: {system}")


def main() -> int:
    if sys.platform.startswith("linux"):
        system = "Linux"
    elif sys.platform == "darwin":
        system = "Darwin"
    elif sys.platform == "win32":
        system = "Windows"
    else:
        raise SystemExit(f"unsupported CI host: {sys.platform}")

    with tempfile.TemporaryDirectory(prefix="omnicortex native client ") as temporary:
        root = Path(temporary)
        home = root / "home profile"
        data_home = root / "xdg data"
        install_dir = root / "client install"
        home.mkdir(parents=True)
        data_home.mkdir(parents=True)

        env = dict(os.environ)
        env.update({
            "HOME": str(home),
            "USERPROFILE": str(home),
            "APPDATA": str(home / "AppData" / "Roaming"),
            "LOCALAPPDATA": str(home / "AppData" / "Local"),
            "XDG_DATA_HOME": str(data_home),
        })

        install_command = [
            sys.executable, str(INSTALLER), "--profile", "client",
            "--install-dir", str(install_dir),
        ]
        run(install_command, env=env, cwd=ROOT, timeout=120)

        project = install_dir / "client"
        opener = install_dir / "open.py"
        downloader = install_dir / "get_godot.py"
        metadata = install_dir / "client-install.json"
        assert (project / "project.godot").is_file()
        assert (project / "tests" / "ui_smoke.gd").is_file()
        assert opener.is_file() and downloader.is_file() and metadata.is_file()
        assert not (project / ".godot").exists(), "generated Godot import state was copied"
        assert json.loads(metadata.read_text(encoding="utf-8")) == {
            "schema_version": 1, "godot_version": GODOT_VERSION,
        }
        inspect_native_launcher(system, home=home, data_home=data_home,
                                install_dir=install_dir, env=env)

        # A repeated install must preserve the staged client and native launcher.
        run(install_command, env=env, cwd=ROOT, timeout=120)
        inspect_native_launcher(system, home=home, data_home=data_home,
                                install_dir=install_dir, env=env)

        # Run the copied downloader so the test covers the installed bootstrap.
        runtime_dir = home / ".omnicortex" / "godot"
        download = run([
            sys.executable, str(downloader), "--version", GODOT_VERSION,
            "--folder", str(runtime_dir),
        ], env=env, cwd=ROOT, timeout=600)
        assert "SHA-512 matches" in download.stdout, "Godot SHA-512 verification was not reported"

        godot = runtime_dir / ("godot.exe" if system == "Windows" else "godot")
        assert godot.is_file(), f"verified Godot launcher is missing: {godot}"
        resolved_binary = godot.resolve()
        assert resolved_binary.is_relative_to(runtime_dir.resolve()), "Godot escaped its per-user runtime cache"
        assert not resolved_binary.is_relative_to(install_dir.resolve()), "runtime was copied into client sources"

        version_result = run([str(godot), "--version"], env=env, cwd=ROOT, timeout=30)
        match = re.search(r"(?<!\d)(\d+)\.(\d+)(?:\.(\d+))?",
                          version_result.stdout + version_result.stderr)
        assert match, f"could not parse Godot version: {version_result.stdout!r}"
        version = tuple(int(part or 0) for part in match.groups())
        assert version >= (4, 7, 0), f"Godot {version} is below the project minimum"

        # Exercise the installed launcher's real version resolver without
        # opening a GUI window in the hosted runner.
        spec = importlib.util.spec_from_file_location("installed_omnicortex_godot_open", opener)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        resolved = module.resolve_godot(explicit=str(godot), home=home, environ=env)
        assert Path(resolved) == godot

        try:
            run([str(godot), "--headless", "--editor", "--path", str(project), "--quit"],
                env=env, cwd=ROOT, timeout=240)
            run([str(godot), "--headless", "--path", str(project),
                 "--script", "res://tests/ui_smoke.gd"],
                env=env, cwd=ROOT, timeout=240)

            print(f"PASS: {system}; per-user install, launcher artifact, repeat install, "
                  f"Godot {'.'.join(map(str, version))}, SHA-512, project import and UI smoke",
                  flush=True)
        finally:
            if system == "Windows":
                release_windows_godot_handles(godot, env=env)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, OSError, RuntimeError, subprocess.SubprocessError,
            json.JSONDecodeError) as exc:
        print(f"NATIVE CLIENT INSTALL SMOKE FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
