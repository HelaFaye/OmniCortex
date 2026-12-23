"""Regression tests for the LittleBit CLI smoke's response-quality gate."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from littlebit_cli_smoke import chat_failed


def test_cli_does_not_count_a_studio_503_as_a_reply():
    reply = (
        "chatting with model on http://127.0.0.1:7870. /check /right /wrong /model NAME /new /quit\n"
        "! Studio said 503: could not load model: exited with code -4\n"
        "backend hot-swap tried: CPU only: exited with code -4"
    )
    assert chat_failed(0, reply)


def test_cli_rejects_plain_error_and_nonzero_exit():
    assert chat_failed(0, "error: model failed to load")
    assert chat_failed(2, "Hello from the model")


def test_cli_accepts_a_nonempty_model_reply():
    assert not chat_failed(0, "chatting with model on http://127.0.0.1:7870\nHello!")
