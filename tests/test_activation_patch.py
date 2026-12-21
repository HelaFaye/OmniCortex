"""Regression tests for the llama.cpp server activation patch anchor."""
from __future__ import annotations

import runpy
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
PATCHER = runpy.run_path(str(ROOT / "llama-tools" / "server-activations" / "apply_patch.py"))
patch_file = PATCHER["patch_file"]
reuse_anchor = PATCHER["REUSE_ANCHOR"]
reuse_fix = PATCHER["REUSE_FIX"]


@pytest.mark.parametrize(
    "condition",
    [
        "if (!graph_reuse_disable && gf_res_prev_active == res && res->can_reuse(gparams)) {",
        "if (!graph_reuse_disable && gf_res_prev_active == res && res->can_reuse(gparams) && ggml_backend_sched_can_reuse(sched.get())) {",
    ],
)
def test_eval_callback_anchor_survives_graph_reuse_predicate_changes(tmp_path, condition):
    source = (
        "void llama_context::process_ubatch() {\n"
        "    const auto gparams = graph_params(res, ubatch, mctx, gtype);\n"
        "\n"
        "    // the graph is no longer allocated if a context reallocated buffers\n"
        f"    {condition}\n"
        "        n_reused++;\n"
        "    }\n"
        "}\n"
    )
    path = tmp_path / "llama-context.cpp"
    path.write_text(source, encoding="utf-8")

    patch_file(path, [(reuse_anchor, "\n" + reuse_fix, "after")])

    patched = path.read_text(encoding="utf-8")
    callback_at = patched.index("ggml_backend_sched_set_eval_callback")
    reuse_at = patched.index(condition)
    assert callback_at < reuse_at
    assert patched.count("ns-activations: set the eval callback") == 1


def test_eval_callback_patch_is_idempotent(tmp_path):
    path = tmp_path / "llama-context.cpp"
    path.write_text(
        "    const auto gparams = graph_params(res, ubatch, mctx, gtype);\n"
        "    if (scheduler_can_reuse) {\n",
        encoding="utf-8",
    )
    edit = [(reuse_anchor, "\n" + reuse_fix, "after")]

    patch_file(path, edit)
    first = path.read_text(encoding="utf-8")
    patch_file(path, edit)

    assert path.read_text(encoding="utf-8") == first
    assert first.count("ggml_backend_sched_set_eval_callback") == 1


def test_eval_callback_patch_fails_closed_when_graph_setup_anchor_is_missing(tmp_path):
    path = tmp_path / "llama-context.cpp"
    path.write_text("void process_ubatch() {}\n", encoding="utf-8")

    with pytest.raises(SystemExit, match="anchor not found"):
        patch_file(path, [(reuse_anchor, "\n" + reuse_fix, "after")])
