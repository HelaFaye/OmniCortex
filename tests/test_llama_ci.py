"""Regression guards for the pinned and scheduled llama.cpp CI lanes."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PINNED_COMMIT = "fb8774a79f7138415cb6d48d5fc85c632bfcdc0f"


def test_required_llamacpp_ci_uses_the_reviewed_immutable_commit() -> None:
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")

    assert f"LLAMA_CPP_REF: {PINNED_COMMIT}" in workflow
    assert 'key: llama-${{ env.LLAMA_CPP_REF }}-' in workflow
    assert '--ref "$LLAMA_CPP_REF"' in workflow
    assert 'test "$actual" = "$LLAMA_CPP_REF"' in workflow
    assert 'python -m pip install -e "$HOME/llama.cpp/gguf-py"' in workflow
    assert "not the pinned llama.cpp checkout" in workflow
    assert "pip install -e ~/llama.cpp/gguf-py || true" not in workflow
    assert "git ls-remote --tags" not in workflow
    assert "github.event.inputs.llama_ref" not in workflow


def test_upstream_compatibility_lane_is_scheduled_and_sha_verifies_build() -> None:
    workflow = (ROOT / ".github" / "workflows" / "llama-compat.yml").read_text(encoding="utf-8")

    assert 'cron: "17 8 * * 1"' in workflow
    assert "workflow_dispatch:" in workflow
    assert "--sort=-v:refname" in workflow
    assert "refs/tags/b[0-9]*" in workflow
    assert "refs/tags/$name^{}" in workflow
    assert re.search(r"\^\[0-9a-fA-F\]\{40\}\$", workflow)
    assert "branches are refused" in workflow
    assert 'test "$actual" = "$LLAMA_CPP_SHA"' in workflow
    action_shas = re.findall(r"uses: actions/[a-z-]+@([0-9a-f]{40})", workflow)
    assert len(action_shas) == 2
