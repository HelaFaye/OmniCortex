from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evaluator_command import format_evaluator_argv


def test_evaluator_template_expands_after_argument_parsing():
    template = 'python "tools/eval script.py" --model "{model}" --profile {profile} --scale {scale}'
    model = "/models/model with spaces;$(touch marker).gguf"
    profile = "/profiles/profile with spaces.json"

    argv = format_evaluator_argv(
        template, model=model, profile=profile, scale=0.5
    )

    assert argv == [
        "python",
        "tools/eval script.py",
        "--model",
        model,
        "--profile",
        profile,
        "--scale",
        "0.5",
    ]


def test_evaluator_template_does_not_interpret_shell_operators():
    argv = format_evaluator_argv(
        "python evaluator.py {model} | tee {log}",
        model="model; touch marker",
        log="result log.txt",
    )

    assert argv == [
        "python",
        "evaluator.py",
        "model; touch marker",
        "|",
        "tee",
        "result log.txt",
    ]


def test_evaluator_template_rejects_malformed_quotes():
    with pytest.raises(ValueError, match="quoting"):
        format_evaluator_argv('python evaluator.py --model "{model}')


def test_evaluator_template_rejects_unknown_placeholders():
    with pytest.raises(ValueError, match="placeholder"):
        format_evaluator_argv("python evaluator.py --model {missing}", model="x")


def test_evaluator_template_rejects_nul_arguments():
    with pytest.raises(ValueError, match="NUL"):
        format_evaluator_argv("python evaluator.py {model}", model="bad\x00path")
