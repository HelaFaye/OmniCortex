"""Regression tests for client-only and combined product installation profiles."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import install_client as client  # noqa: E402
import install_product as products  # noqa: E402


@pytest.mark.parametrize(
    "system,machine,expected",
    [
        ("Linux", "x86_64", "linux.x86_64"),
        ("Linux", "aarch64", "linux.arm64"),
        ("Linux", "arm64", "linux.arm64"),
        ("Linux", "armv7l", "linux.arm32"),
        ("Linux", "armv7", "linux.arm32"),
        ("Windows", "amd64", "win64.exe"),
        ("Windows", "x86_64", "win64.exe"),
        ("Windows", "arm64", "windows_arm64.exe"),
        ("Darwin", "x86_64", "macos.universal"),
        ("Darwin", "arm64", "macos.universal"),
    ],
)
def test_godot_runtime_matrix(system, machine, expected):
    assert client.runtime_asset(system, machine) == expected


@pytest.mark.parametrize(
    "system,machine",
    [
        ("Windows", "x86"),
        ("Linux", "i686"),
        ("FreeBSD", "x86_64"),
    ],
)
def test_unsupported_client_targets_fail_closed(system, machine):
    assert client.runtime_asset(system, machine) is None


def test_default_install_directories_are_per_user(tmp_path):
    home = tmp_path / "home"
    assert client.default_install_dir("Linux", home, {}) == home / ".local/share/omnicortex/client"
    assert client.default_install_dir("Linux", home, {"XDG_DATA_HOME": str(tmp_path / "xdg")}) == \
        tmp_path / "xdg/omnicortex/client"
    assert client.default_install_dir("Windows", home, {"LOCALAPPDATA": str(tmp_path / "local")}) == \
        tmp_path / "local/OmniCortex/Client"
    assert client.default_install_dir("Darwin", home, {}) == \
        home / "Library/Application Support/OmniCortex/Client"


def test_copy_client_stages_only_runtime_project_and_bootstrap(tmp_path):
    source = tmp_path / "plugin"
    (source / "client").mkdir(parents=True)
    (source / "client" / "project.godot").write_text("config_version=5\n")
    (source / "client" / "main.gd").write_text("extends Node\n")
    (source / "client" / ".godot").mkdir()
    (source / "get_godot.py").write_text("# downloader\n")
    (source / "open.py").write_text("# opener\n")
    (source / "page").mkdir()
    (source / "page" / "index.html").write_text("plugin UI")

    install = tmp_path / "install"
    entry = client.copy_client(source, install)
    assert entry == install / "open.py"
    assert (install / "client/project.godot").is_file()
    assert (install / "client/main.gd").is_file()
    assert not (install / "client/.godot").exists()
    assert (install / "get_godot.py").is_file()
    assert not (install / "page").exists()
    metadata = client.write_install_metadata(install)
    assert metadata.is_file()
    assert json.loads(metadata.read_text()) == {"schema_version": 1, "godot_version": client.GODOT_VERSION}


def test_linux_shortcut_is_valid_and_points_to_installed_client(tmp_path):
    install = tmp_path / "client%folder"
    install.mkdir()
    (install / "open.py").write_text("# opener\n")
    home = tmp_path / "home"
    desktop = client.make_shortcut(
        "Linux", install, "/usr/bin/python3", home=home, environ={}
    )
    content = desktop.read_text()
    assert desktop == home / ".local/share/applications/omnicortex-client.desktop"
    assert "[Desktop Entry]" in content
    assert '"/usr/bin/python3"' in content
    assert f'"{str(install / "open.py").replace("%", "%%")}"' in content


def test_windows_shortcut_uses_per_user_start_menu_and_python(tmp_path):
    install = tmp_path / "client"
    install.mkdir()
    (install / "open.py").write_text("# opener\n")
    home = tmp_path / "home"
    roaming = tmp_path / "roaming"
    calls = []

    class Result:
        returncode = 0
        stderr = ""

    def runner(argv, **kwargs):
        calls.append((argv, kwargs))
        return Result()

    shortcut = client.make_shortcut(
        "Windows", install, r"C:\Python\python.exe",
        home=home, environ={"APPDATA": str(roaming)}, runner=runner,
    )
    assert shortcut == roaming / "Microsoft/Windows/Start Menu/Programs/OmniCortex Client.lnk"
    assert shortcut.parent.is_dir()
    assert len(calls) == 1
    command = calls[0][0]
    assert command[:2] == ["powershell", "-NoProfile"]
    assert "CreateShortcut" in command[-1]
    assert "OmniCortex Client.lnk" in command[-1]
    assert r"C:\Python\python.exe" in command[-1]
    assert str(install / "open.py") in command[-1]


def test_macos_shortcut_is_a_per_user_application_bundle(tmp_path):
    install = tmp_path / "client"
    install.mkdir()
    (install / "open.py").write_text("# opener\n")
    home = tmp_path / "home"
    app = client.make_shortcut("Darwin", install, "/usr/bin/python3", home=home, environ={})
    executable = app / "Contents/MacOS/OmniCortex Client"
    plist = app / "Contents/Info.plist"
    assert app == home / "Applications/OmniCortex Client.app"
    assert plist.is_file()
    assert "org.omnicortex.client" in plist.read_text()
    assert executable.is_file()
    assert executable.stat().st_mode & 0o111
    assert "exec /usr/bin/python3" in executable.read_text()
    assert str(install / "open.py") in executable.read_text()


def test_profile_dispatches_only_selected_products(monkeypatch):
    calls = []
    monkeypatch.setattr(products.installer, "main", lambda args: calls.append(("studio", args)) or 0)
    monkeypatch.setattr(products.install_client, "main", lambda args: calls.append(("client", args)) or 0)

    assert products.main(["--profile", "client", "--check"]) == 0
    assert [name for name, _ in calls] == ["client"]

    calls.clear()
    assert products.main(["--profile", "studio", "--yes", "--torch", "none"]) == 0
    assert [name for name, _ in calls] == ["studio"]

    calls.clear()
    assert products.main(["--profile", "combined", "--yes", "--torch", "none", "--client-dir", "/tmp/oc-client"]) == 0
    assert [name for name, _ in calls] == ["studio", "client"]
    assert calls[0][1] == ["--yes", "--torch", "none"]
    assert calls[1][1] == ["--install-dir", "/tmp/oc-client"]


def test_installer_runtime_pin_matches_godot_downloader():
    helper = (ROOT / "plugins" / "godot-client" / "get_godot.py").read_text(encoding="utf-8")
    assert f'default="{client.GODOT_VERSION}"' in helper


def test_combined_check_does_not_install(monkeypatch):
    calls = []
    monkeypatch.setattr(products.installer, "main", lambda args: calls.append(("studio", args)) or 0)
    monkeypatch.setattr(products.install_client, "main", lambda args: calls.append(("client", args)) or 0)

    assert products.main(["--profile", "combined", "--check"]) == 0
    assert calls == [("studio", ["--check"]), ("client", ["--check"])]


def test_combined_profile_rejects_unsupported_target_before_studio(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(products.platform, "system", lambda: "Windows")
    monkeypatch.setattr(products.platform, "machine", lambda: "x86")
    monkeypatch.setattr(products.installer, "main", lambda args: calls.append(("studio", args)) or 0)
    monkeypatch.setattr(products.install_client, "main", lambda args: calls.append(("client", args)) or 0)

    assert products.main(["--profile", "combined", "--yes"]) == 2
    assert calls == []
    assert "not supported on Windows x86" in capsys.readouterr().err

def test_existing_bootstrap_launchers_use_profile_selector():
    windows = (ROOT / "Install OmniCortex.bat").read_text(encoding="utf-8")
    macos = (ROOT / "Install OmniCortex.command").read_text(encoding="utf-8")
    linux = (ROOT / "install-gui.sh").read_text(encoding="utf-8")
    assert "scripts\\install_product.py %*" in windows
    assert 'scripts/install_product.py "$@"' in macos
    assert 'scripts/install_product.py "$@"' in linux


