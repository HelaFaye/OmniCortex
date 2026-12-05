"""Godot client: open it on this computer, connected to a Studio."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MIN_GODOT_VERSION = (4, 7, 0)
DEFAULT_GODOT_VERSION = "4.7.2-stable"


def parse_godot_version(output: str) -> tuple[int, int, int] | None:
    """Extract the numeric version from Godot's --version output."""
    match = re.search(r"(?<!\d)(\d+)\.(\d+)(?:\.(\d+))?", output)
    if not match:
        return None
    return tuple(int(part or 0) for part in match.groups())


def probe_godot(executable: str) -> tuple[tuple[int, int, int] | None, str | None]:
    """Return a compatible Godot version, or a diagnostic for an unusable binary."""
    try:
        result = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)

    output = (result.stdout or "") + "\n" + (result.stderr or "")
    if result.returncode:
        return None, f"--version exited with status {result.returncode}: {output.strip()}"
    version = parse_godot_version(output)
    if version is None:
        return None, f"could not parse Godot --version output: {output.strip() or '(empty)'}"
    if version < MIN_GODOT_VERSION:
        return None, f"Godot {'.'.join(map(str, version))} is too old; this project requires Godot 4.7 or newer"
    return version, None


def _pinned_version() -> str:
    config = Path(__file__).resolve().with_name("client-install.json")
    version = DEFAULT_GODOT_VERSION
    if config.is_file():
        try:
            version = json.loads(config.read_text(encoding="utf-8")).get("godot_version", version)
        except (OSError, json.JSONDecodeError):
            raise SystemExit(f"Invalid client install metadata: {config}")
    if not isinstance(version, str) or not version:
        raise SystemExit(f"Invalid Godot version in client install metadata: {config}")
    return version


def resolve_godot(
    explicit: str = "",
    *,
    home: Path | None = None,
    environ: dict[str, str] | None = None,
) -> str:
    """Choose a Godot 4.7+ binary, downloading the pinned runtime if needed."""
    env = os.environ if environ is None else environ
    requested = explicit or env.get("OC_GODOT") or ""
    if requested:
        version, error = probe_godot(requested)
        if error:
            raise SystemExit(f"Configured Godot binary {requested!r} is unusable: {error}")
        return requested

    home = home or Path.home()
    mine = home / ".omnicortex" / "godot" / ("godot.exe" if os.name == "nt" else "godot")
    if mine.exists():
        version, error = probe_godot(str(mine))
        if not error:
            return str(mine)
        print(f"Ignoring cached Godot runtime: {error}", file=sys.stderr, flush=True)

    for name in ("godot4", "godot"):
        candidate = shutil.which(name)
        if not candidate:
            continue
        version, error = probe_godot(candidate)
        if not error:
            return candidate
        print(f"Ignoring {candidate}: {error}", file=sys.stderr, flush=True)

    downloader = Path(__file__).resolve().with_name("get_godot.py")
    if not downloader.is_file():
        raise SystemExit("Godot 4.7+ not found and get_godot.py is missing; install Godot 4.7 or newer manually")
    version = _pinned_version()
    print(f"Godot 4.7+ not found; downloading pinned {version} with SHA-512 verification…", flush=True)
    result = subprocess.run(
        [sys.executable, str(downloader), "--version", version, "--folder", str(mine.parent)],
        check=False,
    )
    if result.returncode:
        raise SystemExit(f"Godot download or checksum verification failed (exit {result.returncode})")
    if not mine.exists():
        raise SystemExit(f"Godot downloader completed but expected runtime is missing: {mine}")
    installed_version, error = probe_godot(str(mine))
    if error:
        raise SystemExit(f"Downloaded Godot runtime failed its version check: {error}")
    return str(mine)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", default="http://127.0.0.1:7870")
    parser.add_argument("--tab", default="")
    parser.add_argument("--godot", default="")
    args = parser.parse_args(argv)

    here = Path(__file__).resolve().parent / "client"
    godot = resolve_godot(args.godot)
    env = dict(os.environ, OC_STUDIO=args.studio, **({"OC_TAB": args.tab} if args.tab else {}))
    print(f"$ {godot} --path {here}  (Studio {args.studio})", flush=True)
    return subprocess.call([godot, "--path", str(here)], env=env)


if __name__ == "__main__":
    sys.exit(main())
