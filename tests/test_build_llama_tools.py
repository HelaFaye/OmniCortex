"""Build-script integration guards that do not require a GPU or ROCm installation."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = ROOT / "scripts" / "build_llama_tools.sh"
MX_REPO = "https://github.com/mxxm-t/mx-llama.cpp"
MX_REF = "557a6068f4c5c8fb0ba9982d2a912eeeb2dcaa08"


def _executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o755)


def test_hip_build_propagates_rocm_compiler_environment_to_cmake(tmp_path: Path) -> None:
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    rocm = tmp_path / "rocm"
    compiler = rocm / "llvm" / "bin" / "clang"
    compiler.parent.mkdir(parents=True)
    _executable(compiler, "#!/bin/sh\nexit 0\n")

    _executable(
        fake_bin / "hipconfig",
        '#!/bin/sh\nprintf "%s\\n" "$ROCM_PATH/llvm/bin"\n',
    )
    _executable(
        fake_bin / "git",
        """#!/usr/bin/env bash
if [[ "${1-}" == "-C" ]]; then
  shift 2
  case "${1-}" in
    remote) printf '%s\\n' "$OC_TEST_REPO_URL"; exit 0 ;;
    fetch|checkout) exit 0 ;;
  esac
fi
echo "unexpected git invocation: $*" >&2
exit 90
""",
    )
    cmake_log = tmp_path / "cmake.log"
    _executable(
        fake_bin / "cmake",
        """#!/usr/bin/env bash
{
  printf 'HIPCXX=%s\\n' "${HIPCXX-}"
  printf 'HIP_PATH=%s\\n' "${HIP_PATH-}"
  printf 'ROCM_PATH=%s\\n' "${ROCM_PATH-}"
  printf 'ARGS='
  printf '%q ' "$@"
  printf '\\n---\\n'
} >> "$OC_TEST_CMAKE_LOG"
""",
    )

    checkout = tmp_path / "mx-checkout"
    (checkout / ".git").mkdir(parents=True)
    (checkout / "tools").mkdir()
    (checkout / "tools" / "CMakeLists.txt").write_text("", encoding="utf-8")

    env = os.environ.copy()
    env.pop("HIPCXX", None)
    env.pop("HIP_PATH", None)
    env["ROCM_PATH"] = str(rocm)
    env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", "")
    env["OC_TEST_CMAKE_LOG"] = str(cmake_log)
    env["OC_TEST_REPO_URL"] = MX_REPO

    result = subprocess.run(
        [
            "bash",
            str(BUILD_SCRIPT),
            "--backend",
            "hip",
            "--repo",
            MX_REPO,
            "--ref",
            MX_REF,
            "--dir",
            str(checkout),
            "--portable",
            "--backend-ops",
            "--cmake",
            "-DAMDGPU_TARGETS=gfx906 -DGGML_HIP_GRAPHS=ON -DGGML_HIP_RCCL=OFF",
            "-j",
            "2",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    log = cmake_log.read_text(encoding="utf-8")
    records = [record for record in log.split("---") if record.strip()]
    assert len(records) == 2, log
    expected = str(compiler)
    for record in records:
        assert f"HIPCXX={expected}" in record
        assert f"HIP_PATH={rocm}" in record
        assert f"ROCM_PATH={rocm}" in record
    configure, build_record = records
    assert "-DLLAMA_BUILD_TESTS=ON" in configure
    assert "--target" in build_record and "test-backend-ops" in build_record
    assert "-DGGML_HIP=ON" in configure
    assert "-DAMDGPU_TARGETS=gfx906" in configure
    assert "-DGGML_HIP_GRAPHS=ON" in configure
    assert "-DGGML_HIP_RCCL=OFF" in configure
