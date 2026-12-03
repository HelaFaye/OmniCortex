"""Parse evaluator templates into argv before expanding dynamic values.

The template uses POSIX shell-style quoting only to group static arguments.
It is never evaluated by a shell. Dynamic paths and values are substituted
after tokenization, so spaces and shell metacharacters remain literal data.
"""
from __future__ import annotations

import shlex
from typing import Any


def format_evaluator_argv(template: str, **values: Any) -> list[str]:
    """Return a shell-free argv list from an executable/argument template.

    Existing templates may continue to quote placeholders, for example:
    python evaluator.py --model "{model}". Tokenization happens before
    interpolation, so each placeholder remains exactly one argv element.
    """
    if not isinstance(template, str):
        raise ValueError("evaluator command template must be a string")
    try:
        tokens = shlex.split(template, posix=True)
    except ValueError as exc:
        raise ValueError(f"invalid evaluator command template quoting: {exc}") from exc
    if not tokens or not tokens[0]:
        raise ValueError("evaluator command template must name an executable")

    replacements = {key: str(value) for key, value in values.items()}
    try:
        argv = [token.format_map(replacements) for token in tokens]
    except (KeyError, IndexError, ValueError) as exc:
        raise ValueError(f"invalid evaluator command template placeholder: {exc}") from exc

    if any("\x00" in argument for argument in argv):
        raise ValueError("evaluator command arguments must not contain NUL characters")
    return argv
