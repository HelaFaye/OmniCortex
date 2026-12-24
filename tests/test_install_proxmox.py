"""install_product.py --deploy proxmox (scripts/install_proxmox.py), on simulated hosts. No pct runs for real."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import install_product  # noqa: E402
import install_proxmox as IP  # noqa: E402
import proxmox_lxc  # noqa: E402


def _root(tmp_path, kind, os_id="debian", codename="trixie"):
    r = tmp_path / kind
    (r / "etc").mkdir(parents=True)
    (r / "etc/os-release").write_text(f'ID={os_id}\nVERSION_CODENAME={codename}\n')
    if kind == "pve":
        (r / "usr/bin").mkdir(parents=True)
        (r / "usr/bin/pveversion").write_text("#!/bin/sh\n")
        (r / "etc/pve").mkdir()
    if kind == "ct":
        (r / "run/systemd").mkdir(parents=True)
        (r / "run/systemd/container").write_text("lxc\n")
    return r


class Runner:
    """Records commands; git archive writes the tar it was asked for."""

    def __init__(self, fail=(), status="status: running"):
        self.calls, self.fail, self.status = [], set(fail), status

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        if cmd[:3] == ["git", "-C", str(IP.ROOT)] and "archive" in cmd:
            Path(cmd[cmd.index("-o") + 1]).write_bytes(b"tar")
        rc = 1 if any(tag in " ".join(cmd) for tag in self.fail) else 0
        out = self.status if cmd[:2] == ["pct", "status"] else ""
        return SimpleNamespace(returncode=rc, stdout=out, stderr="")


@pytest.mark.parametrize("kind,machine,expected", [
    ("pve", "aarch64", "pve-host"), ("pve", "x86_64", "pve-host"),
    ("ct", "aarch64", "pve-container"), ("plain", "aarch64", "arm-no-pve"), ("plain", "x86_64", "no-pve"),
])
def test_detect(tmp_path, kind, machine, expected):
    assert IP.detect(str(_root(tmp_path, kind)), machine)["kind"] == expected


def test_arm_board_without_proxmox_fails_closed_and_points_to_carbide(tmp_path, capsys):
    run = Runner()
    rc = IP.main(["--ctid", "101", "--yes"], root=str(_root(tmp_path, "plain")), machine="aarch64", run=run)
    assert rc == 2 and run.calls == []
    err = capsys.readouterr().err
    assert "Carbide" in err and "source-built" in err and "--deploy standalone" in err


def test_x86_without_proxmox_says_to_install_it_first(tmp_path, capsys):
    rc = IP.main([], root=str(_root(tmp_path, "plain")), machine="x86_64", run=Runner())
    assert rc == 2 and "Install Proxmox VE on the host first" in capsys.readouterr().err


def test_host_needs_a_container_id(tmp_path, capsys):
    run = Runner()
    assert IP.main(["--yes"], root=str(_root(tmp_path, "pve")), machine="aarch64", run=run) == 2
    assert run.calls == [] and "--ctid" in capsys.readouterr().out


def test_host_dry_run_prints_the_plan_and_changes_nothing(tmp_path, capsys, monkeypatch):
    applied = []
    monkeypatch.setattr(proxmox_lxc, "apply", lambda pl, log=print: applied.append(pl) or 0)
    run = Runner()
    rc = IP.main(["--ctid", "101", "--role", "studio"], root=str(_root(tmp_path, "pve")), machine="aarch64", run=run)
    out = capsys.readouterr().out
    assert rc == 0 and run.calls == [] and applied == []
    assert "dry run" in out and "pct push 101" in out and "install_product.py --deploy standalone" in out


def test_host_apply_requires_root(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(IP.os, "geteuid", lambda: 1000, raising=False)
    run = Runner()
    rc = IP.main(["--ctid", "101", "--yes"], root=str(_root(tmp_path, "pve")), machine="aarch64", run=run)
    assert rc == 2 and run.calls == [] and "needs root" in capsys.readouterr().out


def test_host_apply_refuses_a_missing_container(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(IP.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(proxmox_lxc, "apply", lambda pl, log=print: pytest.fail("applied without a container"))
    run = Runner(fail=["pct status"])
    rc = IP.main(["--ctid", "101", "--yes"], root=str(_root(tmp_path, "pve")), machine="aarch64", run=run)
    assert rc == 2 and run.calls == [["pct", "status", "101"]] and "does not exist" in capsys.readouterr().out


def test_host_apply_refuses_a_stopped_container(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(IP.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(proxmox_lxc, "apply", lambda pl, log=print: pytest.fail("applied to a stopped container"))
    run = Runner(status="status: stopped")
    rc = IP.main(["--ctid", "101", "--yes"], root=str(_root(tmp_path, "pve")), machine="aarch64", run=run)
    assert rc == 2 and "pct start 101" in capsys.readouterr().out


def test_host_apply_configures_copies_installs_and_checks_in_order(tmp_path, monkeypatch):
    monkeypatch.setattr(IP.os, "geteuid", lambda: 0, raising=False)
    applied = []
    monkeypatch.setattr(proxmox_lxc, "apply", lambda pl, log=print: applied.append(pl["ctid"]) or 0)
    run = Runner()
    rc = IP.main(["--ctid", "101", "--role", "studio", "--yes", "--torch", "none"],
                 root=str(_root(tmp_path, "pve")), machine="aarch64", run=run)
    assert rc == 0 and applied == [101]
    flat = [" ".join(c) for c in run.calls]
    assert flat[0] == "pct status 101"
    assert any(c.startswith("git -C") and " archive " in c for c in flat)
    push = next(i for i, c in enumerate(flat) if c.startswith("pct push 101 "))
    install = next(i for i, c in enumerate(flat) if "install_product.py --deploy standalone --profile studio" in c)
    check = next(i for i, c in enumerate(flat) if c.endswith("proxmox_lxc.py check"))
    assert push < install < check
    assert flat[install].endswith("--torch none")      # installer options reach the install in the container


def test_agent_role_copies_but_does_not_install_studio(tmp_path, monkeypatch):
    monkeypatch.setattr(IP.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(proxmox_lxc, "apply", lambda pl, log=print: 0)
    run = Runner()
    assert IP.main(["--ctid", "102", "--role", "agent", "--yes"],
                   root=str(_root(tmp_path, "pve")), machine="aarch64", run=run) == 0
    flat = [" ".join(c) for c in run.calls]
    assert not any("install_product.py" in c for c in flat) and flat[-1].endswith("proxmox_lxc.py check")


def test_failed_step_stops_the_install(tmp_path, monkeypatch):
    monkeypatch.setattr(IP.os, "geteuid", lambda: 0, raising=False)
    monkeypatch.setattr(proxmox_lxc, "apply", lambda pl, log=print: 0)
    run = Runner(fail=["tar -xf"])
    assert IP.main(["--ctid", "101", "--yes"], root=str(_root(tmp_path, "pve")), machine="aarch64", run=run) == 1
    assert not any("install_product.py" in " ".join(c) for c in run.calls)


def test_inside_a_container_installs_then_checks(tmp_path, monkeypatch):
    seen, checks = [], []
    monkeypatch.setattr(proxmox_lxc, "main", lambda argv: checks.append(argv) or 0)
    rc = IP.main(["--yes", "--torch", "none"], root=str(_root(tmp_path, "ct")), machine="aarch64",
                 standalone=lambda args: seen.append(args) or 0, run=Runner())
    assert rc == 0 and seen == [["--yes", "--torch", "none"]] and checks and checks[0][0] == "check"


def test_product_selector_dispatches_proxmox_deploy(monkeypatch):
    got = {}

    def fake(argv, standalone=None):
        got["argv"], got["standalone"] = argv, standalone
        return 0

    monkeypatch.setattr(install_product.install_proxmox, "main", fake)
    monkeypatch.setattr(install_product.installer, "main", lambda argv: got.setdefault("studio", argv) or 0)
    assert install_product.main(["--deploy", "proxmox", "--ctid", "101", "--yes"]) == 0
    assert got["argv"] == ["--ctid", "101", "--yes"] and callable(got["standalone"])
    got["standalone"](["--yes"])                         # inside a container: the normal studio profile
    assert got["studio"] == ["--yes"]


def test_default_deploy_stays_standalone(monkeypatch):
    monkeypatch.setattr(install_product.install_proxmox, "main", lambda *a, **k: pytest.fail("proxmox path taken"))
    monkeypatch.setattr(install_product.installer, "main", lambda argv: 0)
    assert install_product.main(["--yes"]) == 0
