"""Godot client: open it on this computer, connected to a Studio."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--studio", default="http://127.0.0.1:7870")
p.add_argument("--tab", default="")
p.add_argument("--godot", default="")
a = p.parse_args()
here = Path(__file__).resolve().parent / "client"
mine = Path.home() / ".omnicortex" / "godot" / ("godot.exe" if os.name == "nt" else "godot")
g = a.godot or os.environ.get("OC_GODOT") or (str(mine) if mine.exists() else None) or shutil.which("godot4") \
    or shutil.which("godot")
if not g:
    downloader = Path(__file__).resolve().with_name("get_godot.py")
    if not downloader.is_file():
        raise SystemExit("Godot 4 not found and get_godot.py is missing; install Godot 4 manually")
    print("Godot 4 not found; downloading the pinned stable runtime with SHA-512 verification…", flush=True)
    config = Path(__file__).resolve().with_name("client-install.json")
    version = "4.7.2-stable"
    if config.is_file():
        try:
            version = json.loads(config.read_text(encoding="utf-8")).get("godot_version", version)
        except (OSError, json.JSONDecodeError):
            raise SystemExit(f"Invalid client install metadata: {config}")
    result = subprocess.run([sys.executable, str(downloader), "--version", version, "--folder", str(mine.parent)])
    if result.returncode:
        raise SystemExit(f"Godot download or checksum verification failed (exit {result.returncode})")
    if not mine.exists():
        raise SystemExit(f"Godot downloader completed but expected runtime is missing: {mine}")
    g = str(mine)
env = dict(os.environ, OC_STUDIO=a.studio, **({"OC_TAB": a.tab} if a.tab else {}))
print(f"$ {g} --path {here}  (Studio {a.studio})", flush=True)
sys.exit(subprocess.call([g, "--path", str(here)], env=env))
