#!/usr/bin/env python3
"""
Proxmox backend (docs/PROXMOX.md): run OmniCortex, either Studio or the remote agent, in an LXC container on a
Proxmox VE host, with the host's GPUs shared into it.

Why a container and not a VM: passing a GPU to a VM (VFIO) needs an IOMMU that reports cache coherency, and the
kernel refuses it otherwise. Boards whose PCIe is not cache-coherent (RK3588, Raspberry Pi 5) can never do it,
whatever the Proxmox build. A container shares the host's kernel and its GPU driver, needs no VFIO, and has no
virtualisation overhead. On x86 servers a VM with VFIO works too; this backend does the container either way.

    host     what this host has: CPU, board, coherency, GPUs and their device nodes, fast cores, PCIe window
    plan     the pct commands and container settings for a container (prints; changes nothing)
    apply    run that plan's pct commands (on the Proxmox host, as root, with --yes)
    check    inside the container: can OmniCortex open the GPU, and is the environment right

    python scripts/proxmox_lxc.py host
    python scripts/proxmox_lxc.py plan --ctid 101 --role agent --models /srv/models
    python scripts/proxmox_lxc.py apply --ctid 101 --role agent --models /srv/models --yes
    python scripts/proxmox_lxc.py check          # inside the container

The GPU driver stays on the host: amdgpu (with KFD for ROCm) or NVIDIA's kernel module, patched there if the board
needs it (the mi50-arm and m10-arm guides). The container holds only user space: Mesa or ROCm for AMD, and for NVIDIA
the same driver version's user-space libraries, installed with --no-kernel-module.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# device-tree compatibles of boards whose PCIe is not cache-coherent with the CPU, and their small 64-bit windows
NONCOHERENT = {"rockchip,rk3588": 1 << 30, "rockchip,rk3588s": 1 << 30, "brcm,bcm2712": None}
NVIDIA_NAMES = {"0x13bd": "Tesla M10", "0x17fd": "Tesla M40", "0x1b38": "Tesla P40", "0x15f8": "Tesla P100",
                "0x1db4": "Tesla V100"}
ROLES = {"studio": 7870, "agent": 47871}


def _read(p: Path) -> str:
    try:
        return p.read_text(errors="replace").strip()
    except OSError:
        return ""


# ================================================================ host facts

def big_cores(root: str = "/") -> str | None:
    """The fastest cores as a cpuset ("4-7"), when cores differ in capacity (big.LITTLE); else None."""
    caps = {}
    for d in (Path(root) / "sys/devices/system/cpu").glob("cpu[0-9]*"):
        c = _read(d / "cpu_capacity")
        if c.isdigit():
            caps[int(d.name[3:])] = int(c)
    if not caps or len(set(caps.values())) < 2:
        return None
    top = max(caps.values())
    ids = sorted(i for i, c in caps.items() if c == top)
    runs, start = [], ids[0]
    for a, b in zip(ids, ids[1:] + [None]):
        if b != a + 1:
            runs.append(f"{start}-{a}" if a != start else str(a))
            start = b
    return ",".join(runs)


def gpus(root: str = "/") -> list[dict]:
    """AMD and NVIDIA GPUs on the PCI bus, with their device nodes."""
    out = []
    base = Path(root) / "sys/bus/pci/devices"
    for dev in sorted(base.glob("*")) if base.is_dir() else []:
        vendor, cls = _read(dev / "vendor"), _read(dev / "class")
        if vendor not in ("0x1002", "0x10de") or not cls.startswith(("0x03", "0x12")):
            continue
        devid = _read(dev / "device")
        g = {"pci": dev.name, "vendor": "amd" if vendor == "0x1002" else "nvidia", "device": devid,
             "driver": Path(os.readlink(dev / "driver")).name if (dev / "driver").is_symlink() else None,
             "render": [], "card": []}
        dri_nodes = Path(root) / "dev/dri"
        for n in sorted((dev / "drm").glob("*")) if (dev / "drm").is_dir() else []:
            # Sysfs describes the DRM device, but Proxmox can only pass a real host /dev node.
            # Do not treat a stale/missing udev node as usable GPU access.
            if n.name.startswith("renderD") and (dri_nodes / n.name).exists():
                g["render"].append(f"/dev/dri/{n.name}")
            elif n.name.startswith("card") and (dri_nodes / n.name).exists():
                g["card"].append(f"/dev/dri/{n.name}")
        if g["vendor"] == "amd":
            import amd_vbios
            g["model"] = amd_vbios.VEGA20.get(devid)
        else:
            g["model"] = NVIDIA_NAMES.get(devid)
        out.append(g)
    return out


def nvidia_nodes(root: str = "/") -> list[str]:
    d = Path(root) / "dev"
    names = sorted(p.name for p in d.glob("nvidia*") if p.name != "nvidia-caps")
    return [f"/dev/{n}" for n in names if re.fullmatch(r"nvidia(\d+|ctl|-uvm|-uvm-tools)", n)]


def _device_tree_compatibles(root: str = "/") -> list[str]:
    return _read(Path(root) / "proc/device-tree/compatible").replace("\x00", " ").split()


def _dmi_identity(root: str = "/") -> str:
    base = Path(root) / "sys/class/dmi/id"
    return " ".join(_read(base / name) for name in
                    ("product_name", "board_name", "board_vendor", "sys_vendor", "product_version")).lower()


def host_coherent_hint(root: str = "/", machine: str | None = None) -> bool | None:
    """PCIe coherency: False for known non-coherent boards, True for x86, None when ARM identity is unknown.

    Proxmox VE on RK3588 may boot using ACPI and expose no device-tree compatible string. Use DMI identity when
    available; otherwise do not infer coherency merely from the absence of a known device-tree compatible.
    """
    compat = _device_tree_compatibles(root)
    identity = _dmi_identity(root)
    if any(c in NONCOHERENT for c in compat) or "rk3588" in identity or "orange pi 5 plus" in identity:
        return False
    arch = (machine or platform.machine()).lower()
    if arch in {"x86_64", "amd64", "i386", "i486", "i586", "i686"}:
        return True
    return None


def host_facts(root: str = "/", machine: str | None = None) -> dict:
    arch = machine or platform.machine()
    compat = _device_tree_compatibles(root)
    identity = _dmi_identity(root)
    known_board = next((c for c in compat if c in NONCOHERENT), None)
    if known_board is None and ("rk3588" in identity or "orange pi 5 plus" in identity):
        known_board = "rockchip,rk3588"
    board = known_board or (compat[0] if compat else identity or None)
    coherent = host_coherent_hint(root, arch)
    gs = gpus(root)
    nv_ver = _read(Path(root) / "proc/driver/nvidia/version")
    m = re.search(r"(\d{3}\.\d+(\.\d+)?)", nv_ver)
    return {
        "machine": arch,
        "board": board,
        "coherent_pcie": coherent,
        "pcie_window": NONCOHERENT.get(known_board) if known_board in compat else None,
        "vfio_possible": coherent is True and any((Path(root) / "sys/kernel/iommu_groups").glob("*")),
        "proxmox": (Path(root) / "usr/sbin/pct").exists() or (Path(root) / "etc/pve").is_dir(),
        "big_cores": big_cores(root),
        "gpus": gs,
        "kfd": (Path(root) / "dev/kfd").exists(),
        "nvidia_nodes": nvidia_nodes(root),
        "nvidia_driver": m.group(1) if m else None,
    }


# ================================================================ the plan

def _validate_cpuset(cpus: str) -> None:
    """Reject malformed or multiline CPU lists before writing them into an LXC config."""
    if not isinstance(cpus, str) or not cpus or cpus != cpus.strip():
        raise ValueError("cpus: expected a comma-separated CPU list such as 4-7 or 0-3,6")
    parts = cpus.split(",")
    if any(not re.fullmatch(r"\\d+(?:-\\d+)?", part) for part in parts):
        raise ValueError("cpus: expected a comma-separated CPU list such as 4-7 or 0-3,6")
    for part in parts:
        ends = part.split("-")
        if len(ends) == 2 and int(ends[0]) > int(ends[1]):
            raise ValueError(f"cpus: descending range is not valid: {part}")


def _bind_source(value: str, label: str) -> Path:
    """Resolve a host mount source and reject Proxmox's comma-delimited option syntax."""
    source = Path(value).expanduser().resolve()
    source_text = str(source)
    if any(char in source_text for char in (",", "\\n", "\\r", "\\x00")):
        raise ValueError(f"{label}: path contains a character not supported by Proxmox mount syntax")
    return source


def _validate_gid(value: int | None, label: str) -> None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFF):
        raise ValueError(f"{label}: expected a non-negative Linux group ID")


def plan(facts: dict, ctid: int, role: str = "agent", render_gid: int | None = None, video_gid: int | None = None,
         rocm: str | None = None, models: str | None = None, cpus: str | None = "auto", card_nodes: bool = False,
         port: int | None = None) -> dict:
    """Return pct/config/container instructions, env, warnings, host_paths to preflight, and apply blockers."""
    if role not in ROLES:
        raise ValueError(f"role: {' or '.join(ROLES)}")
    if not 100 <= int(ctid) <= 999999999:
        raise ValueError("ctid: a Proxmox container id (100 or more)")
    _validate_gid(render_gid, "render_gid")
    _validate_gid(video_gid, "video_gid")
    warn, pct, conf, inside, env = [], [], [], [], {}
    host_paths = []
    blockers = []
    amd = [g for g in facts["gpus"] if g["vendor"] == "amd"]
    nv = [g for g in facts["gpus"] if g["vendor"] == "nvidia"]
    if rocm and not amd:
        blockers.append("ROCm requested, but no AMD GPU was detected on the Proxmox host.")
    n = 0

    def dev(path, gid=None):
        nonlocal n
        spec = path + (f",gid={gid}" if gid is not None else "")
        pct.append(["pct", "set", str(ctid), f"-dev{n}", spec])
        n += 1

    if not facts["gpus"]:
        warn.append("no AMD or NVIDIA GPU found on this host: the container will run on the CPU")
    coherent = facts.get("coherent_pcie")
    if coherent is False:
        warn.append(f"{facts['board']}: PCIe is not cache-coherent, so a VM cannot be given the GPU (VFIO refuses); "
                    "this container route is the only one. The host kernel's GPU driver must carry the "
                    "non-coherent fixes (mi50-arm for AMD, m10-arm for NVIDIA Maxwell).")
    elif coherent is None:
        warn.append("PCIe coherency could not be established from this host's firmware/board identity. Treat it as "
                    "non-coherent: use LXC, not VFIO, until coherency is positively verified. ROCm's "
                    "HSA_USERPTR_FOR_PAGED_MEM=0 will be set when mounted.")
    if amd:
        if render_gid is None:
            warn.append("render group id inside the container unknown: run `pct exec "
                        f"{ctid} -- getent group render` and pass --render-gid (apply looks it up itself)")
        if any(g["driver"] != "amdgpu" for g in amd):
            bindings = sorted({g["driver"] or "unbound" for g in amd if g["driver"] != "amdgpu"})
            binding_text = ", ".join(
                "unbound" if driver == "unbound" else f"bound to {driver}"
                for driver in bindings
            )
            warn.append("an AMD GPU is " + binding_text
                        + ": amdgpu must bind on the host (no vfio-pci.ids=, no amdgpu blacklist)")
            if rocm:
                blockers.append(
                    "ROCm requested, but an AMD GPU is " + binding_text
                    + "; bind the host GPU to amdgpu first."
                )
        if facts["kfd"]:
            dev("/dev/kfd", render_gid)
        else:
            warn.append("/dev/kfd missing: ROCm (HIP) will not work in this container; Vulkan may still work. "
                        "Build the host kernel with HSA_AMD=y and verify KFD before enabling HIP.")
            if rocm:
                blockers.append("ROCm requested, but host /dev/kfd is missing; fix the host kernel/KFD before applying this HIP container plan.")
        for g in amd:
            if not g["render"] and rocm:
                blockers.append(f"ROCm requested, but AMD GPU {g['pci']} has no amdgpu DRM render node; verify the host driver binding.")
            for r in g["render"]:
                dev(r, render_gid)
            if card_nodes:
                for c in g["card"]:
                    dev(c, video_gid)
        if rocm:
            source = _bind_source(rocm, "rocm")
            source_text = str(source)
            host_paths.append(source_text)
            if not source.is_dir():
                warn.append(f"ROCm bind-mount source {source_text} is not an existing directory on the Proxmox host; "
                            "apply will refuse until it exists. Symlinks are resolved for Proxmox's bind-mount rule.")
            pct.append(["pct", "set", str(ctid), "-mp0", f"{source_text},mp=/opt/rocm,ro=1"])
            env.update({
                "ROCM_PATH": "/opt/rocm",
                "HIP_PATH": "/opt/rocm",
                "HIP_PLATFORM": "amd",
                "PATH": "/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                "LD_LIBRARY_PATH": "/opt/rocm/lib",
                "CMAKE_PREFIX_PATH": "/opt/rocm",
            })
            if coherent is not True:
                env["HSA_USERPTR_FOR_PAGED_MEM"] = "0"
        inside.append("apt-get install -y mesa-vulkan-drivers vulkan-tools   # Vulkan: the first backend to try")
    if nv:
        nodes = facts["nvidia_nodes"]
        if not any(x.startswith("/dev/nvidia-uvm") for x in nodes):
            warn.append("/dev/nvidia-uvm is missing until something on the host uses CUDA: run "
                        "`nvidia-modprobe -u -c=0` on the host at boot (a systemd unit) before the container starts")
            nodes = nodes + ["/dev/nvidia-uvm", "/dev/nvidia-uvm-tools"]
        for x in nodes:
            dev(x)
        ver = facts.get("nvidia_driver")
        if ver:
            inside.append(f"sh NVIDIA-Linux-$(uname -m)-{ver}.run --no-kernel-module --silent   "
                          "# user space only, the host's exact version")
        else:
            warn.append("NVIDIA driver version unknown (no /proc/driver/nvidia/version): install the container's "
                        "user-space libraries at exactly the host driver's version, with --no-kernel-module")
        if any(g.get("model") == "Tesla M10" for g in nv):
            warn.append("Tesla M10: four GPUs on one card; llama.cpp splits a model across them with "
                        "--split-mode layer. Maxwell needs CUDA 12.9 at most (profile nvidia-legacy-sm50-70).")
    if models:
        source = _bind_source(models, "models")
        source_text = str(source)
        host_paths.append(source_text)
        if not source.is_dir():
            warn.append(f"models bind-mount source {source_text} is not an existing directory on the Proxmox host; "
                        "apply will refuse until it exists. Symlinks are resolved for Proxmox's bind-mount rule.")
        pct.append(["pct", "set", str(ctid), "-mp1", f"{source_text},mp=/models"])
    cpus = facts.get("big_cores") if cpus == "auto" else cpus
    if cpus:
        _validate_cpuset(cpus)
        conf.append(f"lxc.cgroup2.cpuset.cpus: {cpus}")
    port = ROLES[role] if port is None else port
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("port: expected an integer from 1 to 65535")
    inside += ["git clone <your OmniCortex repository> ~/omnicortex && cd ~/omnicortex && ./install.sh",
               "python scripts/hw_profiles.py match   # which hardware profile fits this GPU"]
    if role == "agent":
        inside.append(f"remote/omnicortex-remote.sh serve --mode lan --port {port}   # then pair it from "
                      "Studio (Remote); it finds llama-server on its usual port")
    else:
        inside.append(f"venv/bin/python viz/studio.py --host 0.0.0.0 --port {port}"
                      + (" --models-dir /models" if models else "")
                      + "   # a non-loopback bind needs Studio's token and TLS")
    if facts["vfio_possible"]:
        warn.append("this host could also pass the GPU to a VM (VFIO); the container shares it with the host "
                    "instead, which is simpler and has no overhead")
    return {"ctid": int(ctid), "role": role, "port": port, "pct": pct, "conf": conf, "container": inside,
            "env": env, "warnings": warn, "host_paths": host_paths, "blockers": blockers}


def render(pl: dict) -> str:
    lines = [f"# OmniCortex {pl['role']} in container {pl['ctid']} (port {pl['port']})", "", "## on the Proxmox host (root@pam)"]
    lines += [" ".join(shlex.quote(x) for x in c) for c in pl["pct"]] or ["# no devices to pass"]
    if pl["conf"]:
        lines += ["", f"## add to /etc/pve/lxc/{pl['ctid']}.conf"] + pl["conf"]
    if pl["env"]:
        lines += ["", "## environment inside the container (e.g. /etc/environment)"]
        lines += [f"{k}={v}" for k, v in pl["env"].items()]
    lines += ["", "## inside the container"] + pl["container"]
    lines += ["", "## then, inside the container", "python scripts/proxmox_lxc.py check"]
    if pl.get("blockers"):
        lines += ["", "## BLOCKED: apply is refused"] + [f"- {w}" for w in pl["blockers"]]
    if pl["warnings"]:
        lines += ["", "## notes"] + [f"- {w}" for w in pl["warnings"]]
    return "\n".join(lines)


def _container_gid(ctid: int, group: str) -> int | None:
    r = subprocess.run(["pct", "exec", str(ctid), "--", "getent", "group", group], capture_output=True, text=True)
    parts = r.stdout.strip().split(":")
    return int(parts[2]) if r.returncode == 0 and len(parts) > 2 and parts[2].isdigit() else None


def apply(pl: dict, log=print) -> int:
    if not shutil.which("pct"):
        raise SystemExit("pct not found: run apply on the Proxmox host")
    if pl.get("blockers"):
        for blocker in pl["blockers"]:
            log(f"ERROR: {blocker}")
        log("ERROR: no pct changes made")
        return 2
    for source in pl.get("host_paths", []):
        if not Path(source).is_dir():
            log(f"ERROR: host bind-mount source {source} is not an existing directory; no pct changes made")
            return 2
    for c in pl["pct"]:
        log("$ " + " ".join(shlex.quote(x) for x in c))
        r = subprocess.run(c)
        if r.returncode:
            return r.returncode
    if pl["conf"]:
        p = Path(f"/etc/pve/lxc/{pl['ctid']}.conf")
        text = p.read_text()
        add = [ln for ln in pl["conf"] if ln not in text]
        if add:
            p.write_text(text.rstrip("\n") + "\n" + "\n".join(add) + "\n")
            log(f"added to {p}: " + "; ".join(add))
    return 0


# ================================================================ inside the container

def _rooted_path(root: str, path: str) -> Path:
    p = Path(path)
    if str(Path(root)) == "/":
        return p
    return Path(root) / str(p).lstrip("/")


def _rocminfo_gpu_targets(output: str) -> list[str]:
    targets = []
    for block in re.split(r"\n\*{5,}\s*\n", output):
        if re.search(r"Device Type:\s+GPU", block):
            m = re.search(r"\bName:\s+(gfx[0-9a-f]+)", block)
            if m:
                targets.append(m.group(1))
    return targets


def check(root: str = "/", env: dict | None = None) -> list[dict]:
    """PASS / WARN / FAIL lines for device access and the mounted ROCm runtime inside an LXC container."""
    env = os.environ if env is None else env
    out = []

    def r(level, text):
        out.append({"level": level, "text": text})
    d = Path(root) / "dev"
    kfd, render = d / "kfd", sorted((d / "dri").glob("renderD*")) if (d / "dri").is_dir() else []
    nv = [d / x.split("/")[-1] for x in nvidia_nodes(root)]
    if not (kfd.exists() or render or nv):
        r("fail", "no GPU device nodes (/dev/kfd, /dev/dri/renderD*, /dev/nvidia*): pass them with pct set -devN")
    for p in [kfd, *render, *nv]:
        if not p.exists():
            continue
        if os.access(p, os.R_OK | os.W_OK):
            r("pass", f"{p} opens for reading and writing")
        else:
            r("fail", f"{p} exists but this user cannot open it: check the gid= of its devN entry against "
                      "`getent group render` here (mode=0666 is the blunt fallback)")
    coherent = host_coherent_hint(root)
    if kfd.exists() and render and env.get("HSA_USERPTR_FOR_PAGED_MEM") != "0" and coherent is not True:
        r("warn", "HSA_USERPTR_FOR_PAGED_MEM is not 0: on a known or possible non-coherent host ROCm needs it "
                  "(set it in /etc/environment)")
    rocm_path = env.get("ROCM_PATH") or env.get("HIP_PATH")
    if rocm_path:
        if not kfd.exists():
            r("fail", f"ROCm is configured at {rocm_path}, but /dev/kfd is missing: HIP cannot access the host GPU")
        if not render:
            r("fail", f"ROCm is configured at {rocm_path}, but no /dev/dri/renderD* node is available in the container")
        rocm = _rooted_path(root, rocm_path)
        if not rocm.is_dir():
            r("fail", f"ROCM_PATH={rocm_path} is not mounted as a directory in the container")
        else:
            bin_dir = rocm / "bin"
            tools = {name: bin_dir / name for name in ("rocminfo", "hipconfig", "hipcc")}
            missing = [name for name, path in tools.items() if not path.is_file() or not os.access(path, os.X_OK)]
            if missing:
                r("fail", "ROCm mount is missing executable tool(s): " + ", ".join(missing))
            else:
                for key, wanted in (("PATH", (f"{rocm_path}/bin", f"{rocm_path}/llvm/bin")),
                                    ("LD_LIBRARY_PATH", (f"{rocm_path}/lib",)),
                                    ("CMAKE_PREFIX_PATH", (rocm_path,))):
                    entries = env.get(key, "").split(":")
                    absent = [entry for entry in wanted if entry not in entries]
                    if absent:
                        r("warn", f"{key} does not include " + ", ".join(absent) + "; HIP tools or shared libraries may not load")
                try:
                    result = subprocess.run([str(tools["rocminfo"])], capture_output=True, text=True, timeout=30,
                                            env={**os.environ, **env})
                except (OSError, subprocess.SubprocessError) as exc:
                    r("fail", f"rocminfo could not run inside the container: {exc}")
                else:
                    if result.returncode:
                        r("fail", f"rocminfo failed with exit {result.returncode}: {(result.stderr or result.stdout).strip()[:300]}")
                    else:
                        targets = _rocminfo_gpu_targets(result.stdout)
                        if targets:
                            r("pass", "ROCm GPU agents visible: " + ", ".join(targets))
                        else:
                            r("fail", "rocminfo ran but exposed no GPU agents; check KFD, host amdgpu, firmware and device access")
    elif kfd.exists():
        r("warn", "/dev/kfd is passed through but ROCM_PATH/HIP_PATH is not set; AMD Vulkan can still work, but HIP is not configured")
    if nv and not any(p.name == "nvidia-uvm" for p in nv):
        r("fail", "/dev/nvidia-uvm missing: CUDA cannot start. On the host: nvidia-modprobe -u -c=0, then pass it")
    if nv and not shutil.which("nvidia-smi"):
        r("warn", "nvidia-smi not found: install the host driver's user-space libraries (--no-kernel-module)")
    return out


# host_coherent_hint() is shared by host_facts() and check(); its tri-state result avoids assuming an
# ACPI-booted ARM board is coherent simply because /proc/device-tree is absent.


# ================================================================ CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("host")
    h.add_argument("--json", action="store_true")
    for name in ("plan", "apply"):
        p = sub.add_parser(name)
        p.add_argument("--ctid", type=int, required=True)
        p.add_argument("--role", choices=list(ROLES), default="agent", help="remote agent (default) or Studio")
        p.add_argument("--render-gid", type=int, help="the render group's id inside the container")
        p.add_argument("--video-gid", type=int)
        p.add_argument("--card-nodes", action="store_true", help="also pass /dev/dri/card* (not needed for compute)")
        p.add_argument("--rocm", help="the host's ROCm install to mount read-only (e.g. /opt/rocm)")
        p.add_argument("--models", help="a host folder of models to mount at /models")
        p.add_argument("--cpus", default="auto", help="cpuset for the container (auto: the fastest cores)")
        p.add_argument("--port", type=int)
        p.add_argument("--json", action="store_true")
        if name == "apply":
            p.add_argument("--yes", action="store_true", help="run the pct commands (otherwise only prints them)")
    c = sub.add_parser("check")
    c.add_argument("--json", action="store_true")
    for p in sub.choices.values():
        p.add_argument("--root", default="/", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)

    if a.cmd == "check":
        res = check(a.root)
        if a.json:
            print(json.dumps(res, indent=1))
        for x in res if not a.json else []:
            print(f"[{x['level'].upper()}] {x['text']}")
        return 1 if any(x["level"] == "fail" for x in res) else 0
    facts = host_facts(a.root)
    if a.cmd == "host":
        if a.json:
            print(json.dumps(facts, indent=1))
            return 0
        pcie = {True: "coherent", False: "NOT coherent", None: "unknown (conservative)"}[facts["coherent_pcie"]]
        print(f"{facts['machine']}  board {facts['board'] or '?'}  PCIe {pcie}"
              f"  Proxmox {'yes' if facts['proxmox'] else 'no'}  fast cores {facts['big_cores'] or '-'}")
        for g in facts["gpus"]:
            print(f"  {g['pci']} {g['vendor']} {g.get('model') or g['device']} driver={g['driver']} "
                  f"{' '.join(g['render'])}")
        if facts["nvidia_driver"]:
            print(f"  NVIDIA driver {facts['nvidia_driver']}; nodes {' '.join(facts['nvidia_nodes'])}")
        if facts["vfio_possible"]:
            print("  GPU sharing: an LXC container (this backend), or a VM with VFIO")
        elif facts["coherent_pcie"] is not True:
            print("  GPU sharing: LXC container only until PCIe coherency is positively verified")
        else:
            print("  GPU sharing: LXC container (no IOMMU groups: turn on the IOMMU for VFIO)")
        return 0
    rg = a.render_gid
    pl = plan(facts, a.ctid, a.role, rg, a.video_gid, a.rocm, a.models, a.cpus, a.card_nodes, a.port)
    if a.cmd == "apply" and a.yes and rg is None and any(g["vendor"] == "amd" for g in facts["gpus"]) and not pl["blockers"]:
        rg = _container_gid(a.ctid, "render")
        pl = plan(facts, a.ctid, a.role, rg, a.video_gid, a.rocm, a.models, a.cpus, a.card_nodes, a.port)
    if a.json:
        print(json.dumps(pl, indent=1))
    else:
        print(render(pl))
    if a.cmd == "apply":
        if not a.yes:
            print("\n(dry run: add --yes to run the pct commands)")
            return 0
        if any(g["vendor"] == "amd" for g in facts["gpus"]) and rg is None and not pl["blockers"]:
            raise SystemExit("could not read the container's render group id; pass --render-gid")
        return apply(pl)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    sys.exit(main())
