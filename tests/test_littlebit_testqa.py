"""Tests for direct local LittleBit TestQA paired evaluation."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import littlebit_testqa as LT  # noqa: E402


def task(task_id, kind="qa", **extra):
    return {"id": task_id, "kind": kind, "subject": "factual", "prompt": "Question?", **extra}


def test_select_tasks_excludes_code_execution_and_image_tasks():
    tasks = [
        task("a", "qa", aliases=["answer"]),
        task("b", "code_exec", entry_point="main", tests=["assert main()"]),
        task("c", "code", modules=["os"]),
        task("d", "qa", aliases=["answer"], image="image.png"),
        task("e", "canary"),
    ]
    selected, excluded = LT.select_tasks(tasks)
    assert [row["id"] for row in selected] == ["a", "e"]
    assert excluded == {"unsupported_kind": 2, "image_task": 1}


def test_select_tasks_per_subject_sampling_is_reproducible():
    tasks = [
        task("a", "qa", aliases=["x"]),
        task("b", "reasoning", answer="x"),
        task("c", "constraints", checks={}),
        task("d", "canary"),
        {**task("e", "qa", aliases=["x"]), "subject": "math"},
        {**task("f", "reasoning", answer="x"), "subject": "math"},
    ]
    first, _ = LT.select_tasks(tasks, per_subject=1, seed=5)
    second, _ = LT.select_tasks(tasks, per_subject=1, seed=5)
    assert [row["id"] for row in first] == [row["id"] for row in second]
    assert sum(row["kind"] == "canary" for row in first) == 1


def test_task_fingerprint_ignores_local_directory_metadata():
    left = [task("a", aliases=["x"], _base="/tmp/left")]
    right = [task("a", aliases=["x"], _base="/tmp/right")]
    assert LT.task_fingerprint(left) == LT.task_fingerprint(right)


def test_summary_does_not_count_canaries_as_graded_answers():
    rows = [
        {"verdict": "correct", "kind": "qa"},
        {"verdict": "wrong", "kind": "qa"},
        {"verdict": "abstained", "kind": "qa"},
        {"verdict": "error", "kind": "qa"},
        {"verdict": "answered", "kind": "canary"},
        {"verdict": "refused", "kind": "canary"},
    ]
    result = LT.summary(rows)
    assert result == {
        "graded": 3,
        "correct": 1,
        "wrong": 1,
        "unparsable": 0,
        "timeout": 0,
        "abstained": 1,
        "errors": 1,
        "canary_answered": 1,
        "canary_refused": 1,
        "canary_errors": 0,
    }


def test_generate_answer_uses_greedy_decode():
    import torch

    class FakeTokenizer:
        chat_template = None
        pad_token_id = 0
        eos_token_id = 0

        def __call__(self, prompt, **kwargs):
            return {
                "input_ids": torch.tensor([[1, 2]], dtype=torch.long),
                "attention_mask": torch.ones((1, 2), dtype=torch.long),
            }

        def decode(self, ids, **kwargs):
            return "answer"

    class FakeModel:
        def generate(self, **kwargs):
            assert kwargs["do_sample"] is False
            assert kwargs["max_new_tokens"] == 5
            return torch.tensor([[1, 2, 3]], dtype=torch.long)

    answer = LT.generate_answer(
        FakeModel(), FakeTokenizer(), "prompt", torch.device("cpu"), 10, 5
    )
    assert answer == "answer"


def test_fidelity_reports_keep_testqa_separate_from_full_gate():
    assert LT.REPORT_SCHEMA == "omnicortex-littlebit-testqa/1"
    assert LT.REPORT_SCHEMA != "omnicortex-quant-fidelity/1"
