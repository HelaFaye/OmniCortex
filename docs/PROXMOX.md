# Proxmox: headless inference and remote OmniCortex clients

Use Proxmox to host the **inference workload**, not the interactive desktop client. The normal topology is a
headless LXC that receives the host's GPU device nodes and runs an inference backend; the OmniCortex dashboard,
browser, Godot, Kivy/Android and terminal clients run on a separate workstation, laptop or phone.

There are two distinct integration paths:

- **OmniCortex Remote worker:** the LXC runs the Remote agent beside an existing local inference backend. A Studio
  on another computer pairs with it through the Remote page. This is what `scripts/proxmox_lxc.py --role agent`
  provisions.
- **Carbide inference stack:** Carbide owns its own gateway and engine services, credentials, model policy and
  systemd lifecycle. Deploy those from the Carbide repository; do not substitute OmniCortex Studio's standalone
  launcher for Carbide's gateway/engine. See [CARBIDE.md](CARBIDE.md).

The optional `--role studio` path runs an OmniCortex Studio process inside the container. It is a workbench service,
not a Carbide engine installer; it does not create Carbide's gateway, provision its engine, or establish a secure
external listener. Keep the user-facing dashboard outside Proxmox unless you deliberately want to host Studio
there as a separate workbench service.

The harness supports legacy and current hardware alike. The examples below are an AMD Instinct MI50 and an NVIDIA
Tesla M10 on an RK3588 board, the hardest case. The same steps work for any AMD or NVIDIA GPU on any Proxmox host.

> **Status:** the LXC plan is covered by simulated RK3588/MI50 and x86/M10 tests, including ROCm mount
> and `rocminfo` checks. It has **not** been exercised on a physical Proxmox node or MI50. The upstream
> `mi50-arm` host kernel/ROCm procedure also remains hardware-unqualified.

## Install with the product installer

`scripts/install_product.py --deploy proxmox` is the one-command path. `--deploy standalone` (the default) installs
on this computer as before. What `--deploy proxmox` does depends on where it runs:

| Where | What happens |
|---|---|
| Proxmox VE host | Plans the GPU/device passthrough for an **existing, running** LXC container (`--ctid`), the same plan as `proxmox_lxc.py plan`. With `--yes`, as root, it applies the plan, copies this checkout's committed tree into the container at `/opt/omnicortex`, installs Studio there (`--role studio`, the default) and runs `proxmox_lxc.py check` inside. `--role agent` copies OmniCortex but leaves starting the remote agent to you. |
| Inside a Proxmox LXC container | Installs the selected profile here, then runs `proxmox_lxc.py check`. |
| ARM board without Proxmox VE | Stops. On ARM, Proxmox VE comes from Carbide's own source-built, signed ARM64 package set in an Armbian Debian 13 image ([Which Proxmox on RK3588](#which-proxmox-on-rk3588)); it is not published yet, and the installer does not add any other Proxmox repository. |
| Any other computer without Proxmox VE | Stops and says to install Proxmox VE first. |

```bash
python3 scripts/install_product.py --deploy proxmox --ctid 101                      # print the plan; changes nothing
sudo python3 scripts/install_product.py --deploy proxmox --ctid 101 --models /srv/models --yes --torch none
```

Without `--yes`, or with `--check`, nothing on the host changes. Installer options such as `--torch` are passed to
the install inside the container. The container needs `python3`, `python3-venv` and `tar`.

## Why a container and not a VM

To give a VM a GPU, Proxmox hands the card to VFIO. The kernel allows that only when the IOMMU reports cache
coherency (`IOMMU_CAP_CACHE_COHERENCY`), and refuses it otherwise. Boards whose PCIe is not cache-coherent, such as
RK3588 and the Raspberry Pi 5, can never pass a GPU to a VM, whatever the Proxmox build or VM option.

A container shares the host's kernel, so it needs no VFIO and has no virtualisation overhead. The GPU driver runs
on the host, and the container gets the device nodes:

| GPU | The host runs | The container gets | The container installs |
|---|---|---|---|
| AMD | amdgpu (and KFD for ROCm) | `/dev/kfd`, `/dev/dri/renderD*` | Mesa Vulkan; ROCm mounted read-only from the host |
| NVIDIA | NVIDIA's kernel module | `/dev/nvidia0…N`, `nvidiactl`, `nvidia-uvm`, `nvidia-uvm-tools` | the same driver version's user space, `--no-kernel-module` |

On x86 servers with the IOMMU on, a VM with VFIO also works. The container is still simpler, and lets the host and
other containers share the card.

## Use: headless worker in LXC, Studio elsewhere

On the Proxmox host:

```bash
python scripts/proxmox_lxc.py host                       # GPUs, device nodes, coherency, fast cores
python scripts/amd_vbios.py --window-mib 1024  # Device Tree mode; change to 768 for edk2 ACPI mode
python scripts/proxmox_lxc.py plan --ctid 101 --role agent --models /srv/models --rocm /opt/rocm
python scripts/proxmox_lxc.py apply --ctid 101 --role agent --models /srv/models --rocm /opt/rocm --yes
```

The worker role leaves the dashboard on a different computer. Install the inference backend in the container,
verify its local API on loopback, then start the Remote agent. From the external Studio, use **Remote → Add a
host** and pair the worker. Do not bind llama-server directly to the public network: the agent is its controlled
access surface. If the LXC instead hosts Carbide, use Carbide's gateway/engine architecture and follow
[CARBIDE.md](CARBIDE.md); its gateway is a different API and is linked from Studio's **Link** page as an
OpenAI-compatible inference endpoint.

`plan` prints everything and changes nothing:
- the `pct set` commands for the device nodes, the ROCm mount and the models folder;
- a cpuset line for `/etc/pve/lxc/<id>.conf`, which keeps the container on the fastest cores (on RK3588, the A76
  cores 4–7, found from each core's capacity);
- the environment the container needs;
- the commands to run inside it.

A custom `--cpus` value must be a comma-separated list of CPU IDs and inclusive ranges
(for example, `--cpus 4-7` or `--cpus 0-3,6`). Malformed, descending or multiline values are rejected
before any host configuration is written. Custom `--port` values must be TCP ports 1–65535.
The `--render-gid` and `--video-gid` values must be non-negative Linux group IDs.

The `--rocm` and `--models` source paths are resolved before planning and must not contain commas,
because Proxmox's mountpoint argument uses commas to separate mount options. A rejected path leaves the
host unchanged.

`apply --yes` runs the `pct` commands and adds the cpuset line. It looks up the container's `render` group id itself
(`pct exec <id> -- getent group render`). Device passthrough needs `root@pam`.

The same plan is in Studio under Jobs → Setup → **Proxmox: run OmniCortex in a container with the GPU**.

Inside the container, after installing OmniCortex:

```bash
python scripts/proxmox_lxc.py check          # can this user open the GPU, is the environment right
python scripts/hw_profiles.py match          # the hardware profile for this GPU
```

For `--role agent`, start the Remote agent and pair it from Studio (Remote). For `--role studio`, start the separate Studio workbench service; that role does not install or supervise Carbide's inference engine.

### Roles

- **agent** (default): the Remote agent on port 47871. External Studio uses this machine's inference backend
  through pairing. This is the recommended OmniCortex-only role for a headless Proxmox compute node.
- **studio**: the OmniCortex workbench service on port 7870, bound to all interfaces. It is optional; it is not the
  inference engine and does not provision Carbide. A non-loopback bind requires Studio's token and TLS. A separate
  desktop client can connect to it, but hosting Studio in Proxmox is not required.

## AMD: the MI50 and other Vega 20 cards

- **amdgpu must bind on the host.** Don't set `vfio-pci.ids=`, and don't blacklist amdgpu. `plan` warns when an AMD
  GPU is bound to another driver.
- **ROCm on a non-coherent or unidentified ARM host** needs `HSA_USERPTR_FOR_PAGED_MEM=0`. The plan sets it
  unless PCIe coherency is positively established; `check` warns when it is missing. When `--rocm` is supplied,
  `check` also verifies the mount, `rocminfo`/HIP tool executables, environment paths, and that `rocminfo`
  exposes at least one GPU agent.
- **Vulkan first.** llama.cpp's Vulkan backend runs on Mesa and needs no ROCm. The hardware profile
  `amd-gfx906-arm` uses it for inference on ARM hosts.
### MI50 with the pinned mx-llama.cpp HIP backend

For the gfx906 serving path, keep three layers distinct: the Proxmox host owns the kernel driver and KFD, the LXC
container receives the device nodes and a read-only ROCm user-space mount, and OmniCortex builds its pinned mx
fork inside that container. Do not install a second kernel driver or bind-mount host kernel modules into the CT.

On the Proxmox host, first run the read-only host diagnostics. Confirm the MI50 binds to `amdgpu`, `/dev/kfd`
exists, the render node is present, and the BAR/VBIOS check is not a hard failure:

```bash
python scripts/proxmox_lxc.py host
python scripts/amd_vbios.py --window-mib 1024  # Device Tree mode; change to 768 for edk2 ACPI mode
cd /path/to/mi50-arm
sudo ./scripts/check-mi50.sh
```

The host must already have a working, gfx906-capable ROCm installation. If it does not, build the host-native
AArch64 ROCm stack using the instructions in [mi50-arm](https://github.com/HelaFaye/mi50-arm); do not start that
large source build from inside the container. For the Orange Pi/RK3588, preserve the non-coherent PCIe kernel/GTT
fixes and the required `HSA_USERPTR_FOR_PAGED_MEM=0` setting. Do not enable VFIO or bind the card to `vfio-pci`.

Create an arm64 Debian/Ubuntu LXC container first. Obtain the render GID from **inside that container**, then print
and review the plan before applying it:

```bash
pct exec 101 -- getent group render
python scripts/proxmox_lxc.py plan --ctid 101 --role agent --render-gid 993 \
  --models /srv/models --rocm /opt/rocm
python scripts/proxmox_lxc.py apply --ctid 101 --role agent --render-gid 993 \
  --models /srv/models --rocm /opt/rocm --yes
```

Replace `101`, `993`, and the source paths with the actual container, group ID and host directories. The ROCm
source must exist as a directory on the Proxmox host; symlinks are resolved in the generated bind-mount source.
`apply` rechecks all bind-mount directories before issuing any `pct` changes. When `--rocm` is requested, it
also refuses to apply unless an AMD GPU is detected, `/dev/kfd` and its actual host `/dev/dri/renderD*` device node exist, and the AMD GPU is not known to be bound
to a driver other than `amdgpu` (including an unbound device). A sysfs DRM entry alone is not enough: the host device node must exist for Proxmox to pass it.
The plan passes `/dev/kfd` only when it exists, plus the verified AMD render node, and mounts ROCm read-only at `/opt/rocm`.

The generated environment includes `ROCM_PATH`, `HIP_PATH`, `HIP_PLATFORM`, `PATH`,
`LD_LIBRARY_PATH`, `CMAKE_PREFIX_PATH`, and `HSA_USERPTR_FOR_PAGED_MEM=0` for known or uncertain PCIe
coherency. Persist those exact values inside the CT (for example in `/etc/environment`) and start a new login
session. On an ACPI-booted ARM host where both device-tree and DMI board identity are absent, the detector reports
PCIe coherency as unknown and conservatively withholds any VFIO recommendation.

Inside the CT, validate the mounted runtime before building. The check fails when ROCm is configured but either `/dev/kfd` or a `/dev/dri/renderD*` node is absent; it then checks the mounted tools and confirms that `rocminfo` exposes a GPU agent:

```bash
python scripts/proxmox_lxc.py check
hipconfig --version
hipcc --version
rocminfo | grep -E -i -C 2 'MI50|gfx906'
python scripts/hw_profiles.py match
```

When ROCm is available, the hardware matcher selects `amd-gfx906-mx` for its ROCm device; the ARM Vulkan
fallback profile is restricted to Vulkan devices. Before the full mx build, run the MI50 HIP smoke test from a
checkout of mi50-arm. Then build the pinned mx revision and its backend-operation parity executable:

```bash
git clone --branch claude/wonderful-mendel-d4h4r7 https://github.com/HelaFaye/mi50-arm.git "$HOME/mi50-arm"
hipcc --offload-arch=gfx906 "$HOME/mi50-arm/tests/hip-smoke.hip" -o /tmp/mi50-hip-smoke
/tmp/mi50-hip-smoke
```

The smoke test must execute and report the MI50/gfx906 device and its GPU round-trip PASS; compilation alone is not
enough. Then follow [MX_LLAMA.md](MX_LLAMA.md) for the exact pinned mx build, server device enumeration, and
`gpu-parity.sh -b ROCm0` comparison against CPU. Do not start model inference or benchmark runs until the HIP
smoke and backend-operation parity both pass. The later pinned session-snapshot test must be run with
`OC_MX_EXPECT_GPU=1` and must verify actual nonzero layer offload, restore parity, and session isolation.

This is the documented deployment path, not evidence that this hardware stack has passed on a physical board. The
current software tests model the host and container filesystem; they do not model PCIe coherency, GTT visibility,
GPU execution, thermal behavior, or performance.

### VBIOS and the BAR

`scripts/amd_vbios.py` reads each card's VBIOS from sysfs and compares it with a community comparison of MI50
32 GB VBIOS ROMs:

| VBIOS | Card | Resizable BAR | BAR | What it means |
|---|---|---|---|---|
| 113-D1631711-100 | AMD MI50 32 GB (2021) | no | 16 GB | Vulkan sees only 16 GB; on RK3588 the BAR cannot be placed at all |
| 113-D1631700-111 | AMD MI50 32 GB (2020) | yes | 32 GB | recommended without display output |
| 113-D1640200-043 | Radeon Pro V420 32 GB | yes | 32 GB | display output, 178 W cap, lowest idle power |
| 113-D163A1XT-045 | Apple Radeon Pro VII 32 GB | yes | 32 GB | PCIe Gen 3 only, higher idle power |

That comparison was tested on x86, with AMD's original PCB. Some cards use a simplified PCB, with 240 TMUs and 60 ROPs
instead of 256 and 64 (`amdgpu_top -d` shows which). The VBIOSes were not tested on it.

Pass the actual firmware-mode PCIe window to `amd_vbios.py`: the RK3588 Device Tree mode uses the documented
1 GiB window; edk2 ACPI mode has a 768 MiB 64-bit window. DMI can identify the Orange Pi board but does not prove
which aperture is active, so DMI-only host detection leaves `pcie_window` unset rather than assuming 1 GiB.

RK3588's PCIe 3.0 x4 controller has a 1 GiB 64-bit window (768 MiB in edk2-rk3588's ACPI mode, with at most 512 MiB
for one BAR). The MI50's BAR0 has to be shrunk to 256 MiB before amdgpu binds, which needs resizable BAR. The GPU
still uses all its VRAM through a small BAR. So on RK3588:
- a card on `113-D1631711-100` cannot work as it is. The check says **FAIL** and names the VBIOSes that can.
- a card with resizable BAR gets a **WARN** with the resize command.
- a BAR that already fits is **OK**.

Cards running different VBIOS versions in one machine have caused ROCm failures in that testing, so the check flags
a mix.

The check only reads. Reflashing a VBIOS can brick a card. If you decide to, do it on an x86 machine with
`amdvbflash`, keep a backup of the original ROM, and match the memory size.

## NVIDIA: the Tesla M10 and other cards

- **Matching versions.** The container's user-space driver must be exactly the host's version. The plan reads the
  version from `/proc/driver/nvidia/version` and prints the installer line with `--no-kernel-module`.
- **The uvm nodes.** `/dev/nvidia-uvm` appears only after something on the host uses CUDA. Run
  `nvidia-modprobe -u -c=0` on the host at boot (a systemd unit) before the container starts. The plan passes the
  nodes anyway and says so.
- **The M10 is four GPUs on one card.** Every `/dev/nvidiaN` is passed. llama.cpp splits a model across them with
  `--split-mode layer`; vLLM does not support Maxwell.
- **On RK3588**, Maxwell needs NVIDIA's proprietary module, patched for non-coherent PCIe (the m10-arm guide:
  driver 580.95.05 aarch64, CUDA 12.9). The hardware profile `nvidia-maxwell-arm` builds llama.cpp for compute 5.0
  and 5.2.

## Which Proxmox on RK3588

- **Official Proxmox VE 9.2 arm64:**
  - It needs UEFI, so edk2-rk3588 firmware.
  - Single-board computers are not supported, and the installer has failed on some boards. Installing Debian 13
    first and adding Proxmox on top is the fallback.
  - Its kernel has to be rebuilt with the non-coherent GTT patch.
- **The community port (PXVirt) on Armbian:** keeps your own patched Armbian kernel.
- **For the M10:** its patched module has only been built against Linux 6.18, and the official arm64 kernel is
  7.0, so PXVirt on Armbian with a 6.18 kernel is the safer route for now. m10-arm's `docs/PROXMOX.md` has the
  host and container steps.

The mi50-arm guide (`docs/PROXMOX.md` there) has the steps for both. OmniCortex starts once the host's driver works.

- **The project's own route: Carbide's source-built Proxmox VE 9 ARM64 package set.** Carbide (its `docs/PLAN.md`,
  Phase 6) builds the Proxmox VE packages from reviewed upstream source into a signed local ARM64 APT repository and
  installs them into an Armbian Debian 13 (Trixie) image, keeping the Armbian kernel. It is not built yet. This is
  the only Proxmox source the OmniCortex installer will use on ARM boards; until it is published,
  `--deploy proxmox` on an ARM board without Proxmox VE stops rather than adding another repository.

## What is not done

- Real-hardware runs: none yet, on either card.
- VMs: this backend does not create VMs or set up VFIO. Where VFIO works, Proxmox's own GPU passthrough guide
  applies, and OmniCortex installs in the VM as on any computer.
- Creating the container: make it in Proxmox first (an arm64 or amd64 Debian or Ubuntu template, unprivileged).
  The plan configures an existing container, and the installer requires it to be running.
- Installing Proxmox VE on an ARM board: waits on Carbide's source-built package set (above).
- The installer's Proxmox path is tested on simulated hosts only, not on a real Proxmox node.
