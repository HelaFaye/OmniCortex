#!/usr/bin/env python3
"""Select a product install profile: Studio, client-only, or combined.

Examples:
  python scripts/install_product.py --profile studio
  python scripts/install_product.py --profile client
  python scripts/install_product.py --profile combined --yes --torch none
  python scripts/install_product.py --deploy proxmox --ctid 101          # plan a Proxmox VE container install

--deploy standalone (the default) installs on this computer. --deploy proxmox installs into an LXC container on a
Proxmox VE host, or, run inside such a container, installs there and checks its GPU access (install_proxmox.py).
"""
from __future__ import annotations

import argparse
import platform
import sys

import install_client
import install_proxmox
import installer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--profile",
        choices=("studio", "client", "combined"),
        default="studio",
        help="studio installs the local service and browser UI; client installs the Godot remote client; combined installs both",
    )
    parser.add_argument("--client-dir", help="override the per-user client install directory")
    parser.add_argument("--no-client-shortcut", action="store_true", help="do not add the client to the OS app menu")
    parser.add_argument(
        "--deploy",
        choices=("standalone", "proxmox"),
        default="standalone",
        help="standalone installs on this computer; proxmox installs into a Proxmox VE LXC container",
    )
    args, remaining = parser.parse_known_args(argv)
    if sys.version_info < (3, 10):
        print("OmniCortex installers require Python 3.10 or newer.", file=sys.stderr)
        return 2
    if args.deploy == "proxmox":
        return install_proxmox.main(remaining, standalone=lambda rest: _install_profile(args, rest))
    return _install_profile(args, remaining)


def _install_profile(args: argparse.Namespace, remaining: list[str]) -> int:
    client_args = ["--install-dir", args.client_dir] if args.client_dir else []
    if args.no_client_shortcut:
        client_args.append("--no-shortcut")

    if args.profile == "studio":
        return installer.main(remaining)
    if args.profile == "client":
        return install_client.main(client_args + remaining)

    # Check client support before installing Studio. Otherwise an unsupported
    # target (for example Windows x86) could receive a partial combined install.
    system, machine = platform.system(), platform.machine().lower()
    if install_client.runtime_asset(system, machine) is None:
        print(
            f"The combined profile is not supported on {system} {machine}; "
            "install Studio alone or use a supported client target.",
            file=sys.stderr,
        )
        return 2

    # Preserve the Studio install's selected torch/extras/venv options. Once
    # Studio setup is complete, install the independent client without torch.
    if "--check" in remaining:
        result = installer.main(remaining)
        if result:
            return result
        return install_client.main(["--check"] + client_args)
    result = installer.main(remaining)
    if result:
        return result
    return install_client.main(client_args)


if __name__ == "__main__":
    sys.exit(main())
