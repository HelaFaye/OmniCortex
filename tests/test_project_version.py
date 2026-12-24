"""The repository's VERSION file is the one project version for released packages.

v0.1.1 shipped an APK named and built as 0.1.0 because clients/kivy/buildozer.spec had its own static version
(docs/RELEASE_HANDOFF.md). These checks keep the Android client, the browser extension and the release tag on
VERSION.
"""

import configparser
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text().strip()
SPEC = ROOT / "clients/kivy/buildozer.spec"
CHECK_APK = ROOT / "tests/android/check_apk_version.sh"


def test_version_file_is_plain_semver():
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION), VERSION
    assert (ROOT / "VERSION").read_text() == VERSION + "\n"


def _spec():
    # buildozer reads the spec with ConfigParser and %(...)s interpolation.
    cfg = configparser.ConfigParser()
    cfg.read(SPEC)
    return cfg


def test_buildozer_reads_version_from_version_file():
    app = _spec()["app"]
    assert "version" not in app, "a static version would conflict with version.regex/version.filename"
    # Same lookup as buildozer 1.5.0 Buildozer.get_version(): open(version.filename) from the spec's directory
    # (buildozer runs in clients/kivy), then re.search(version.regex).
    path = (SPEC.parent / app["version.filename"]).resolve()
    assert path == (ROOT / "VERSION").resolve()
    match = re.search(app["version.regex"], path.read_text())
    assert match and match.group(1) == VERSION


def test_extension_builder_defaults_to_version_file(tmp_path):
    out = subprocess.run([sys.executable, str(ROOT / "extension/build.py"), "--out", str(tmp_path)],
                         capture_output=True, text=True, cwd=tmp_path, check=False)
    assert out.returncode == 0, out.stderr
    zips = sorted(tmp_path.glob("omnicortex-extension-*.zip"))
    assert len(zips) == 2, list(tmp_path.iterdir())
    for z in zips:
        with zipfile.ZipFile(z) as zf:
            assert json.loads(zf.read("manifest.json"))["version"] == VERSION, z.name


def test_release_gate_requires_tag_to_match_version():
    binaries = (ROOT / ".github/workflows/binaries.yml").read_text()
    assert 'want="v$(tr -d \'[:space:]\' < VERSION)"' in binaries
    assert 'test "$GITHUB_REF_NAME" = "$want"' in binaries
    assert "--version \"$(echo" not in binaries, "extension version must come from VERSION, not the tag"
    android = (ROOT / ".github/workflows/android.yml").read_text()
    assert "bash tests/android/check_apk_version.sh" in android
    assert '"VERSION"' in android


def _fake_sdk(tmp_path, version_name):
    tool = tmp_path / "sdk/build-tools/34.0.0/aapt"
    tool.parent.mkdir(parents=True)
    tool.write_text("#!/bin/sh\n"
                    f"echo \"package: name='org.omnicortex.omnicortex' versionCode='1' versionName='{version_name}'\"\n")
    tool.chmod(0o755)
    return tmp_path / "sdk"


def _check(tmp_path, apk_name, version_name):
    apk = tmp_path / apk_name
    apk.write_bytes(b"not a real apk")
    env = dict(os.environ, ANDROID_HOME=str(_fake_sdk(tmp_path, version_name)), HOME=str(tmp_path))
    env.pop("ANDROID_SDK_ROOT", None)
    return subprocess.run(["bash", str(CHECK_APK), str(apk)], capture_output=True, text=True, env=env, check=False)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell fake aapt")
def test_apk_check_accepts_matching_manifest(tmp_path):
    res = _check(tmp_path, f"omnicortex-{VERSION}-arm64-v8a_armeabi-v7a-debug.apk", VERSION)
    assert res.returncode == 0, res.stderr
    assert f"versionName {VERSION} matches VERSION" in res.stdout


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell fake aapt")
def test_apk_check_rejects_stale_manifest_version(tmp_path):
    res = _check(tmp_path, f"omnicortex-{VERSION}-arm64-v8a_armeabi-v7a-debug.apk", "0.1.0")
    assert res.returncode != 0
    assert "versionName is '0.1.0'" in res.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX shell fake aapt")
def test_apk_check_rejects_stale_file_name(tmp_path):
    res = _check(tmp_path, "omnicortex-0.1.0-arm64-v8a_armeabi-v7a-debug.apk", VERSION)
    assert res.returncode != 0
    assert "does not carry version" in res.stderr
