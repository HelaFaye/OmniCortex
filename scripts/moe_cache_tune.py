#!/usr/bin/env python3
"""
Tune llama.cpp's MoE cache for one model on this computer (Jobs -> Setup -> Tune the MoE cache).

With a mixture-of-experts model's experts kept in system RAM (`-cmoe`, `-ncmoe`), llama.cpp can keep the most-used
experts on the GPU (`--moe-cache-mib`) and compute a share of the misses on the CPU (`--moe-cache-cpu-share`).
llama.cpp's own tuner, `scripts/moe-cache-tune.py` in the llama.cpp checkout, starts the server six times, fits
this machine's upload and CPU speeds, and recommends both. This runs it and keeps the answer:

    python scripts/moe_cache_tune.py --model m.gguf --llama ~/llama.cpp --out runs/moe-tune --threads 8 --ctx 32768

The recommendation goes to `OUT/moe-cache.json` as engine options (`moe_cache_mib`, `moe_cache_cpu_share`), which
Studio's model settings take as they are. It needs a llama.cpp that has the MoE cache (its `--help` lists
`--moe-cache-mib`); the tuner itself is in llama.cpp, not here.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REC = re.compile(r"--moe-cache-mib\s+(\d+)\s+--moe-cache-cpu-share\s+([\d.]+)")


def find_tuner(llama: str | None, server: str | None) -> Path | None:
    cands = []
    if llama:
        cands.append(Path(llama).expanduser() / "scripts" / "moe-cache-tune.py")
    if os.environ.get("OC_LLAMA"):
        cands.append(Path(os.environ["OC_LLAMA"]) / "scripts" / "moe-cache-tune.py")
    if server:
        cands.append(Path(server).resolve().parents[2] / "scripts" / "moe-cache-tune.py")   # build/bin/llama-server
    return next((c for c in cands if c.exists()), None)


def parse(text: str) -> dict | None:
    m = None
    for m in REC.finditer(text):
        pass
    if not m:
        return None
    return {"moe_cache_mib": int(m.group(1)), "moe_cache_cpu_share": float(m.group(2))}


def command(a, server: str) -> list[str]:
    cmd = [server, "-m", a.model]
    cmd += ["-ncmoe", str(a.n_cpu_moe)] if a.n_cpu_moe else ["-cmoe"]
    if a.threads:
        cmd += ["-t", str(a.threads)]
    if a.ctx:
        cmd += ["-c", str(a.ctx)]
    if a.ngl is not None:
        cmd += ["-ngl", str(a.ngl)]
    if a.load_mode:
        cmd += ["-lm", a.load_mode]
    return cmd


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True, help="the MoE GGUF")
    p.add_argument("--out", required=True, help="results folder (the tuner reuses runs of the same command)")
    p.add_argument("--llama", help="llama.cpp checkout holding scripts/moe-cache-tune.py (default $OC_LLAMA)")
    p.add_argument("--server", help="llama-server (default: LLAMA/build/bin/llama-server)")
    p.add_argument("--n-cpu-moe", type=int, default=0, help="keep only the first N layers' experts in RAM (0: all)")
    p.add_argument("--threads", type=int)
    p.add_argument("--ctx", type=int)
    p.add_argument("--ngl", type=int, default=99)
    p.add_argument("--load-mode", choices=["none", "mlock", "dio"],
                   help="pinned host experts, which the CPU share needs (dio on mx-llama.cpp for gfx906)")
    p.add_argument("--max-mib", type=int, help="cap the cache below what fits on the GPU")
    a = p.parse_args(argv)
    llama = a.llama or os.environ.get("OC_LLAMA")
    server = a.server or (str(Path(llama).expanduser() / "build" / "bin" / "llama-server") if llama else None)
    if not server or not Path(server).exists():
        p.error("no llama-server: give --server or --llama")
    if not Path(a.model).exists():
        p.error(f"no such model: {a.model}")
    helptext = subprocess.run([server, "--help"], capture_output=True, text=True).stdout
    if "--moe-cache-mib" not in helptext:
        print("this llama.cpp has no MoE cache (--moe-cache-mib is not in its --help): update it", file=sys.stderr)
        return 2
    tuner = find_tuner(llama, server)
    if tuner is None:
        print("llama.cpp's scripts/moe-cache-tune.py was not found: give --llama, the checkout it is in",
              file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(tuner), "--out", str(out / "runs"), "--markdown"]
    if a.max_mib:
        cmd += ["--max-mib", str(a.max_mib)]
    cmd += ["--"] + command(a, server)
    print("running:", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    (out / "tune.md").write_text(r.stdout)
    rec = parse(r.stdout + r.stderr)
    if r.returncode != 0 or rec is None:
        print(f"the tuner gave no recommendation (exit status {r.returncode})", file=sys.stderr)
        return 1
    if "--moe-cache-cpu-share" not in helptext:
        rec.pop("moe_cache_cpu_share")             # this build can't take it; the size still stands
    result = {"model": Path(a.model).name, "engine_options": {"cpu_moe": not a.n_cpu_moe,
                                                              **({"n_cpu_moe": a.n_cpu_moe} if a.n_cpu_moe else {}),
                                                              **rec}}
    (out / "moe-cache.json").write_text(json.dumps(result, indent=1))
    print(f"wrote {out / 'moe-cache.json'}: {result['engine_options']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
