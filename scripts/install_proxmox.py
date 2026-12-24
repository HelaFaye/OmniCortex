#!/usr/bin/env python3
"""Install OmniCortex for a Proxmox VE deployment (install_product.py --deploy proxmox).

What happens depends on where it runs:

    Proxmox VE host     plan the GPU/device passthrough for an existing LXC container (proxmox_lxc.py), and with
                        --yes as root apply it, copy this OmniCortex checkout into the container and install there
    inside a container  install OmniCortex here, then check the GPU environment (proxmox_lxc.py check)
    ARM board, no PVE   stop: Proxmox VE on ARM comes from Carbide's own source-built, signed ARM64 package set
                        (Carbide docs/PLAN.md, Phase 6), which is not published yet; use --deploy standalone
    other, no PVE       stop: install Proxmox VE first, then run this on the host

Nothing on the host changes without --yes. --check (or omitting --yes) prints the plan and stops.

    python scripts/install_product.py --deploy proxmox --ctid 101                    # print the plan
    python scripts/install_product.py --deploy proxmox --ctid 101 --role studio --yes
"""
from __future__ import annotations

import argparse
import os
import platform
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import proxmox_lxc  # noqa: E402

CONTAINER_DIR = "/opt/omnicortex"
ARM = {"aarch64", "arm64", "armv7l", "armv7"}


def _os_release(root: str) -> dict:
    out = {}
    for name in ("etc/os-release", "usr/lib/os-release"):
        path = Path(root) / name
        if path.is_file():
            for line in path.read_text(errors="replace").splitlines():
                if "=" in line:
                    key, value = line.split("=", 1)
                    out[key] = value.strip().strip('"')
            break
    return out


def _in_container(root: str) -> bool:
    marker = Path(root) / "run/systemd/container"
    if marker.is_file() and marker.read_text().strip() == "lxc":
        return True
    try:
        environ = (Path(root) / "proc/1/environ").read_bytes()
    except OSError:
        return False
    return b"container=lxc" in environ.split(b"\0")


def detect(root: str = "/", machine: str | None = None) -> dict:
    """Where this runs: pve-host, pve-container, arm-no-pve or no-pve, with the facts behind the choice."""
    machine = (machine or platform.machine()).lower()
    osr = _os_release(root)
    pve = (Path(root) / "usr/bin/pveversion").exists() and (Path(root) / "etc/pve").is_dir()
    if pve:
        kind = "pve-host"
    elif _in_container(root):
        kind = "pve-container"
    elif machine in ARM:
        kind = "arm-no-pve"
    else:
        kind = "no-pve"
    return {"kind": kind, "machine": machine, "os_id": osr.get("ID", ""),
            "os_codename": osr.get("VERSION_CODENAME", ""), "armbian": (Path(root) / "etc/armbian-release").exists()}


def _source_archive(dest: Path, run=subprocess.run) -> Path:
    """This checkout's committed tree as a tar file; uncommitted changes are not copied."""
    tar = dest / "omnicortex-src.tar"
    r = run(["git", "-C", str(ROOT), "archive", "--format=tar", "-o", str(tar), "HEAD"], capture_output=True, text=True)
    if r.returncode or not tar.is_file():
        raise SystemExit("could not archive this OmniCortex checkout (git archive HEAD); install from a git clone")
    dirty = run(["git", "-C", str(ROOT), "status", "--porcelain"], capture_output=True, text=True)
    if dirty.returncode == 0 and dirty.stdout.strip():
        print("note: uncommitted changes in this checkout are not copied into the container", file=sys.stderr)
    return tar


def container_steps(ctid: int, role: str, inner_args: list[str]) -> list[list[str]]:
    """pct commands that copy the staged source into the container and install it there."""
    ct = str(ctid)
    steps = [
        ["pct", "exec", ct, "--", "mkdir", "-p", CONTAINER_DIR],
        ["pct", "exec", ct, "--", "tar", "-xf", "/root/omnicortex-src.tar", "-C", CONTAINER_DIR],
        ["pct", "exec", ct, "--", "rm", "-f", "/root/omnicortex-src.tar"],
    ]
    if role == "studio":
        steps.append(["pct", "exec", ct, "--", "python3", f"{CONTAINER_DIR}/scripts/install_product.py",
                      "--deploy", "standalone", "--profile", "studio", "--yes", "--no-shortcut", "--no-browser",
                      *inner_args])
    steps.append(["pct", "exec", ct, "--", "python3", f"{CONTAINER_DIR}/scripts/proxmox_lxc.py", "check"])
    return steps


def _host(a, inner_args: list[str], run=subprocess.run, log=print) -> int:
    facts = proxmox_lxc.host_facts(a.root)
    if a.ctid is None:
        log("ERROR: on a Proxmox VE host, pass --ctid: the id of an existing LXC container to install into.")
        log("Create one first, for example in the web UI or with: pct create <ctid> <template> ...")
        return 2
    pl = proxmox_lxc.plan(facts, a.ctid, a.role, a.render_gid, None, a.rocm, a.models, "auto")
    log(proxmox_lxc.render(pl))
    if pl["blockers"]:
        return 2
    staged = container_steps(a.ctid, a.role, inner_args)
    log("\n## then, to install OmniCortex in the container")
    log(f"pct push {a.ctid} <this checkout as a tar> /root/omnicortex-src.tar")
    log("\n".join(" ".join(shlex.quote(x) for x in c) for c in staged))
    if a.check or not a.yes:
        log("\n(dry run: nothing was changed; add --yes, as root on the Proxmox host, to do this)")
        return 0
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        log("ERROR: apply needs root on the Proxmox host (pct). Nothing was changed.")
        return 2
    status = run(["pct", "status", str(a.ctid)], capture_output=True, text=True)
    if status.returncode:
        log(f"ERROR: container {a.ctid} does not exist on this host. Create it first; nothing was changed.")
        return 2
    if "status: running" not in (status.stdout or ""):
        log(f"ERROR: container {a.ctid} is not running; start it with: pct start {a.ctid}. Nothing was changed.")
        return 2
    if any(g["vendor"] == "amd" for g in facts["gpus"]) and a.render_gid is None:
        a.render_gid = proxmox_lxc._container_gid(a.ctid, "render")
        if a.render_gid is None:
            log("ERROR: could not read the container's render group id; pass --render-gid. Nothing was changed.")
            return 2
        pl = proxmox_lxc.plan(facts, a.ctid, a.role, a.render_gid, None, a.rocm, a.models, "auto")
    rc = proxmox_lxc.apply(pl, log=log)
    if rc:
        return rc
    with tempfile.TemporaryDirectory() as tmp:
        tar = _source_archive(Path(tmp), run=run)
        push = ["pct", "push", str(a.ctid), str(tar), "/root/omnicortex-src.tar"]
        log("$ " + " ".join(shlex.quote(x) for x in push))
        if run(push).returncode:
            log("ERROR: could not copy OmniCortex into the container")
            return 1
    for c in staged:
        log("$ " + " ".join(shlex.quote(x) for x in c))
        r = run(c)
        if r.returncode:
            if c[-1] == "check":
                log("the container check reported problems; see above")
            else:
                log("ERROR: step failed; the container needs python3, python3-venv and tar "
                    f"(for example: pct exec {a.ctid} -- apt-get install -y python3 python3-venv)")
            return r.returncode
    if a.role == "agent":
        log(f"\nOmniCortex is in {CONTAINER_DIR} in container {a.ctid}. Start the remote agent there "
            "(remote/omnicortex-remote.sh serve --mode lan) and pair it from Studio's Remote page.")
    return 0


def main(argv: list[str] | None = None, root: str = "/", machine: str | None = None,
         standalone=None, run=subprocess.run) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    p.add_argument("--ctid", type=int, help="existing LXC container id on the Proxmox host")
    p.add_argument("--role", choices=list(proxmox_lxc.ROLES), default="studio",
                   help="studio (default) or the headless remote agent")
    p.add_argument("--models", help="a host folder of models to mount at /models")
    p.add_argument("--rocm", help="the host's ROCm install to mount read-only (e.g. /opt/rocm)")
    p.add_argument("--render-gid", type=int, help="the render group's id inside the container")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("--root", default=root, help=argparse.SUPPRESS)
    a, inner = p.parse_known_args(argv)
    where = detect(a.root, machine)
    kind = where["kind"]
    print(f"Proxmox deployment: this is {kind} ({where['machine']}, {where['os_id'] or '?'} "
          f"{where['os_codename'] or ''})".rstrip())
    if kind == "pve-host":
        return _host(a, inner, run=run)
    if kind == "pve-container":
        args = [*(["--yes"] if a.yes else []), *(["--check"] if a.check else []), *inner]
        rc = (standalone or _standalone)(args)
        if rc or a.check:
            return rc
        return proxmox_lxc.main(["check", "--root", a.root])
    if kind == "arm-no-pve":
        print("Proxmox VE is not installed on this board. On ARM, Proxmox VE comes from Carbide's own "
              "source-built, signed ARM64 package set installed into an Armbian Debian 13 (Trixie) image "
              "(Carbide docs/PLAN.md, Phase 6). That package set is not published yet, so this installer does "
              "not add a Proxmox repository. Use --deploy standalone for now.", file=sys.stderr)
        return 2
    print("Proxmox VE is not installed here. Install Proxmox VE on the host first, then run this on the host "
          "with --ctid; or use --deploy standalone to install OmniCortex directly.", file=sys.stderr)
    return 2


def _standalone(args: list[str]) -> int:
    import installer
    return installer.main(args)


if __name__ == "__main__":
    sys.exit(main())
