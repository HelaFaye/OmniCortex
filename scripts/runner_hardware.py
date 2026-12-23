#!/usr/bin/env python3
"""Capture reproducible hardware and runner metadata for model-run logs.

This records the execution host, not the model's supported hardware. Optional
vendor tools are queried when present; missing tools/devices are represented
explicitly rather than treated as errors.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

SCHEMA = "omnicortex.runner-hardware/1"
RUNNER_ENV_KEYS = (
    "GITHUB_ACTIONS", "GITHUB_WORKFLOW", "GITHUB_JOB", "GITHUB_ACTION", "GITHUB_RUN_ID",
    "GITHUB_RUN_ATTEMPT", "GITHUB_REF", "GITHUB_SHA", "GITHUB_RUNNER_OS",
    "GITHUB_RUNNER_ARCH", "GITHUB_RUNNER_NAME", "RUNNER_NAME", "RUNNER_OS", "RUNNER_ARCH",
    "RUNNER_ENVIRONMENT", "ImageOS", "ImageVersion",
)
PACKAGE_NAMES = (
    "torch", "transformers", "accelerate", "deepspeed", "bitsandbytes",
    "safetensors", "gguf", "llama-cpp-python", "peft", "trl",
)


def run_command(argv: Sequence[str], timeout: float = 5.0) -> dict[str, Any]:
    """Run an optional inventory command without making capture fatal."""
    try:
        result = subprocess.run(
            list(argv), check=False, capture_output=True, text=True,
            timeout=timeout, encoding="utf-8", errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "error": str(exc)[:300]}
    return {
        "available": result.returncode == 0,
        "returncode": result.returncode,
        "output": result.stdout.strip()[:12000],
        "stderr": result.stderr.strip()[:1000] if result.returncode else "",
    }


def parse_linux_cpuinfo(text: str) -> dict[str, Any]:
    """Extract CPU identity/topology from /proc/cpuinfo."""
    records: list[dict[str, str]] = []
    for block in text.strip().split("\n\n"):
        record: dict[str, str] = {}
        for line in block.splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            record[key.strip()] = value.strip()
        if record:
            records.append(record)
    first = records[0] if records else {}
    topology_known = bool(records) and all("core id" in row for row in records)
    core_pairs = {
        (row.get("physical id", "0"), row["core id"])
        for row in records if "core id" in row
    }
    flags = first.get("flags", first.get("Features", "")).split()
    return {
        "model": first.get("model name") or first.get("Processor") or platform.processor() or None,
        "vendor": first.get("vendor_id") or first.get("CPU implementer") or None,
        "family": first.get("cpu family") or None,
        "model_number": first.get("model") or None,
        "stepping": first.get("stepping") or None,
        "logical_processors": len(records) or os.cpu_count(),
        "physical_cores": len(core_pairs) if topology_known and core_pairs else None,
        "sockets": len({row.get("physical id", "0") for row in records}) or None,
        "flags": flags,
    }


def cpu_inventory() -> dict[str, Any]:
    result: dict[str, Any] = {
        "architecture": platform.machine(),
        "logical_processors": os.cpu_count(),
        "model": platform.processor() or None,
    }
    if sys.platform.startswith("linux"):
        try:
            parsed = parse_linux_cpuinfo(Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace"))
            result.update({key: value for key, value in parsed.items() if value is not None})
        except OSError as exc:
            result["cpuinfo_error"] = str(exc)
        governors = set()
        for governor_path in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_governor"):
            try:
                governors.add(governor_path.read_text(encoding="utf-8").strip())
            except OSError:
                pass
        governors = sorted(governors)
        if governors:
            result["frequency_governors"] = governors
        max_freqs = []
        for path in Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/cpuinfo_max_freq"):
            try:
                max_freqs.append(int(path.read_text().strip()) * 1000)
            except (OSError, ValueError):
                pass
        if max_freqs:
            result["reported_max_frequency_hz"] = max(max_freqs)
    elif sys.platform == "darwin":
        for key, command in (
            ("model", ["sysctl", "-n", "machdep.cpu.brand_string"]),
            ("physical_cores", ["sysctl", "-n", "hw.physicalcpu"]),
            ("logical_processors", ["sysctl", "-n", "hw.logicalcpu"]),
        ):
            item = run_command(command)
            if item["available"]:
                value = item["output"]
                result[key] = int(value) if key != "model" and value.isdigit() else value
    elif os.name == "nt":
        item = run_command([
            "powershell", "-NoProfile", "-Command",
            "(Get-CimInstance Win32_Processor | Select-Object -First 1 Name,Manufacturer,NumberOfCores,NumberOfLogicalProcessors | ConvertTo-Json -Compress)",
        ])
        if item["available"]:
            try:
                result["windows_processor"] = json.loads(item["output"])
            except ValueError:
                result["windows_processor_raw"] = item["output"]
    return result


def memory_inventory() -> dict[str, Any]:
    result: dict[str, Any] = {}
    if sys.platform.startswith("linux"):
        try:
            values = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                key, value = line.split(":", 1)
                parts = value.strip().split()
                if parts and parts[0].isdigit():
                    values[key] = int(parts[0]) * (1024 if len(parts) > 1 and parts[1] == "kB" else 1)
            result["total_bytes"] = values.get("MemTotal")
            result["available_bytes_at_capture"] = values.get("MemAvailable")
            result["swap_total_bytes"] = values.get("SwapTotal")
            result["swap_free_bytes"] = values.get("SwapFree")
        except (OSError, ValueError):
            pass
    elif sys.platform == "darwin":
        total = run_command(["sysctl", "-n", "hw.memsize"])
        if total["available"] and total["output"].isdigit():
            result["total_bytes"] = int(total["output"])
        swap = run_command(["sysctl", "vm.swapusage"])
        if swap["available"]:
            result["swap"] = swap["output"]
    elif os.name == "nt":
        item = run_command([
            "powershell", "-NoProfile", "-Command",
            "(Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize,FreePhysicalMemory | ConvertTo-Json -Compress)",
        ])
        if item["available"]:
            try:
                values = json.loads(item["output"])
                result["total_bytes"] = int(values["TotalVisibleMemorySize"]) * 1024
                result["available_bytes_at_capture"] = int(values["FreePhysicalMemory"]) * 1024
            except (ValueError, KeyError, TypeError):
                result["raw"] = item["output"]
    return result


def gpu_inventory() -> dict[str, Any]:
    result: dict[str, Any] = {"nvidia_smi": None, "rocm_smi": None, "xpu_smi": None, "display_devices": None}
    nvidia = run_command([
        "nvidia-smi",
        "--query-gpu=name,pci.bus_id,memory.total,driver_version",
        "--format=csv,noheader",
    ])
    result["nvidia_smi"] = nvidia
    rocm = run_command(["rocm-smi", "--showproductname", "--showdriverversion", "--json"])
    result["rocm_smi"] = rocm
    xpu = run_command(["xpu-smi", "discovery", "-j"])
    result["xpu_smi"] = xpu
    if sys.platform.startswith("linux"):
        lspci = run_command(["lspci", "-nn"])
        if lspci["available"]:
            lspci["output"] = "\n".join(
                line for line in lspci["output"].splitlines()
                if any(word in line.lower() for word in ("vga", "3d controller", "display controller", "processing accelerators"))
            )[:12000]
        result["display_devices"] = lspci
        result["device_nodes"] = {
            "kfd": Path("/dev/kfd").exists(),
            "dri": sorted(str(p) for p in Path("/dev/dri").glob("*")) if Path("/dev/dri").exists() else [],
        }
    elif sys.platform == "darwin":
        result["display_devices"] = run_command(["system_profiler", "SPDisplaysDataType"], timeout=15)
    elif os.name == "nt":
        result["display_devices"] = run_command([
            "powershell", "-NoProfile", "-Command",
            "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,AdapterRAM,PNPDeviceID | ConvertTo-Json -Compress",
        ])
    return result



def runtime_limits() -> dict[str, Any]:
    """Record container/cgroup and CPU-affinity limits that can differ from host totals."""
    result: dict[str, Any] = {}
    if not sys.platform.startswith("linux"):
        return result
    try:
        result["cpu_affinity_logical_processors"] = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        pass
    cgroup = Path("/sys/fs/cgroup")
    try:
        cpu_max = (cgroup / "cpu.max").read_text().split()
        if len(cpu_max) == 2 and cpu_max[0] != "max":
            quota, period = int(cpu_max[0]), int(cpu_max[1])
            if quota > 0 and period > 0:
                result["cpu_quota_cores"] = quota / period
    except (OSError, ValueError, IndexError):
        pass
    try:
        memory_max = (cgroup / "memory.max").read_text().strip()
        if memory_max != "max":
            result["memory_limit_bytes"] = int(memory_max)
    except (OSError, ValueError):
        pass
    try:
        memory_current = (cgroup / "memory.current").read_text().strip()
        result["memory_current_bytes_at_capture"] = int(memory_current)
    except (OSError, ValueError):
        pass
    return result


def torch_runtime_inventory() -> dict[str, Any]:
    """Record framework-visible accelerators; do not assume driver tools imply PyTorch support."""
    try:
        import torch
    except Exception as exc:
        return {"available": False, "error": str(exc)[:500]}
    result: dict[str, Any] = {
        "available": True,
        "version": str(torch.__version__),
        "cuda_available": bool(torch.cuda.is_available()),
        "cuda_version": getattr(torch.version, "cuda", None),
        "rocm_hip_version": getattr(torch.version, "hip", None),
        "cuda_devices": [],
        "xpu_available": False,
        "xpu_devices": [],
    }
    if result["cuda_available"]:
        try:
            for index in range(torch.cuda.device_count()):
                props = torch.cuda.get_device_properties(index)
                device: dict[str, Any] = {
                    "index": index,
                    "name": str(getattr(props, "name", "unknown")),
                    "total_memory_bytes": int(getattr(props, "total_memory", 0)) or None,
                    "multiprocessor_count": int(getattr(props, "multi_processor_count", 0)) or None,
                }
                try:
                    device["compute_capability"] = list(torch.cuda.get_device_capability(index))
                except Exception:
                    pass
                architecture = getattr(props, "gcnArchName", None)
                if architecture:
                    device["gcn_architecture"] = str(architecture)
                result["cuda_devices"].append(device)
        except Exception as exc:
            result["cuda_device_probe_error"] = str(exc)[:500]
    try:
        xpu = getattr(torch, "xpu", None)
        result["xpu_available"] = bool(xpu is not None and xpu.is_available())
        if result["xpu_available"]:
            for index in range(xpu.device_count()):
                props = xpu.get_device_properties(index)
                result["xpu_devices"].append({
                    "index": index,
                    "name": str(getattr(props, "name", "unknown")),
                    "total_memory_bytes": int(getattr(props, "total_memory", 0)) or None,
                })
    except Exception as exc:
        result["xpu_probe_error"] = str(exc)[:500]
    return result

def disk_inventory(path: Path) -> dict[str, Any]:
    try:
        usage = shutil.disk_usage(path)
    except OSError as exc:
        return {"path": str(path), "error": str(exc)}
    return {
        "path": str(path),
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes_at_capture": usage.free,
    }


def software_inventory() -> dict[str, Any]:
    packages = {}
    for name in PACKAGE_NAMES:
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            continue
    return {
        "python": sys.version.split()[0],
        "packages": packages,
        "llama_server": run_command(["llama-server", "--version"]) if shutil.which("llama-server") else {"available": False},
    }


def collect_report(workspace: Path | None = None) -> dict[str, Any]:
    workspace = (workspace or Path(os.environ.get("GITHUB_WORKSPACE", Path.cwd()))).resolve()
    runner = {key: os.environ[key] for key in RUNNER_ENV_KEYS if os.environ.get(key)}
    report = {
        "schema": SCHEMA,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "runner": runner,
        "host": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "python_implementation": platform.python_implementation(),
        },
        "cpu": cpu_inventory(),
        "memory": memory_inventory(),
        "storage": {"workspace": disk_inventory(workspace)},
        "gpu": gpu_inventory(),
        "runtime_limits": runtime_limits(),
        "framework_accelerators": torch_runtime_inventory(),
        "software": software_inventory(),
    }
    return report


def markdown_summary(report: dict[str, Any]) -> str:
    cpu = report["cpu"]
    memory = report["memory"]
    runner = report["runner"]
    gpu = report["gpu"]
    nvidia_text = (gpu.get("nvidia_smi") or {}).get("output", "")
    rocm_text = (gpu.get("rocm_smi") or {}).get("output", "")
    devices = nvidia_text or rocm_text or (gpu.get("display_devices") or {}).get("output", "")
    devices = devices.replace("\n", "; ")[:500] if devices else "No GPU reported by the available inventory sources"
    framework = report.get("framework_accelerators") or {}
    framework_devices = framework.get("cuda_devices", []) + framework.get("xpu_devices", [])
    if framework_devices:
        devices += "; framework-visible: " + ", ".join(
            str(item.get("name", "unknown")) for item in framework_devices
        )
    runtime_limits = report.get("runtime_limits") or {}
    total_ram = memory.get("total_bytes")
    effective_ram = runtime_limits.get("memory_limit_bytes") or total_ram
    free_disk = report["storage"]["workspace"].get("free_bytes_at_capture")
    runner_name = runner.get("GITHUB_RUNNER_NAME") or runner.get("RUNNER_NAME")
    runner_os = runner.get("GITHUB_RUNNER_OS") or runner.get("RUNNER_OS") or report["host"]["system"]
    runner_arch = runner.get("GITHUB_RUNNER_ARCH") or runner.get("RUNNER_ARCH") or report["host"]["machine"]
    if not runner_name:
        runner_name = (
            "GitHub-hosted runner"
            if runner.get("RUNNER_ENVIRONMENT") == "github-hosted"
            else "local-runner"
        )
    lines = [
        "## Runner hardware configuration",
        "",
        f"- Runner: {runner_name} "
        f"({runner_os} / {runner_arch}; "
        f"environment: {runner.get('RUNNER_ENVIRONMENT', 'unspecified')})",
        f"- OS/kernel: {report['host']['system']} {report['host']['release']}",
        f"- CPU: {cpu.get('model') or 'unknown'}; "
        f"{cpu.get('physical_cores', 'unknown')} physical cores / "
        f"{cpu.get('logical_processors', 'unknown')} logical processors",
        f"- RAM: {f'{total_ram / (1024 ** 3):.2f} GiB' if isinstance(total_ram, int) else 'unknown'}"
        + (f"; effective cgroup limit {effective_ram / (1024 ** 3):.2f} GiB" if isinstance(effective_ram, int) and effective_ram != total_ram else ""),
        f"- Runtime CPU affinity: {runtime_limits.get('cpu_affinity_logical_processors', 'not reported')} logical CPUs; "
        f"quota: {runtime_limits.get('cpu_quota_cores', 'not reported')} cores",
        f"- GPU/accelerators: {devices}",
        f"- Framework accelerator runtime: CUDA available={framework.get('cuda_available', 'not probed')}; "
        f"CUDA={framework.get('cuda_version')}; HIP={framework.get('rocm_hip_version')}; "
        f"XPU available={framework.get('xpu_available', 'not probed')}",
        f"- Workspace disk free at capture: {f'{free_disk / (1024 ** 3):.2f} GiB' if isinstance(free_disk, int) else 'unknown'}",
        f"- Python: {report['software']['python']}; packages: "
        + (", ".join(f"{k} {v}" for k, v in report["software"]["packages"].items()) or "not installed at capture"),
        f"- Captured: {report['captured_at_utc']}",
        "",
        "Full hardware inventory: `runner-hardware.json`.",
        "",
    ]
    return "\n".join(lines)


def write_report(report: dict[str, Any], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_suffix(output.suffix + ".tmp")
    temp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temp.replace(output)
    markdown = output.with_suffix(".md")
    markdown.write_text(markdown_summary(report), encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", type=Path, default=Path("runner-hardware.json"))
    parser.add_argument("--workspace", type=Path)
    args = parser.parse_args(argv)
    report = collect_report(args.workspace)
    write_report(report, args.output)
    summary = markdown_summary(report)
    print(summary, end="")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as stream:
            stream.write(summary)
    print(f"Full hardware inventory written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
