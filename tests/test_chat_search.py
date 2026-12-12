"""Tests for the rebuildable local chat-history search index."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import chat_search


def _write_chat(root: Path, chat_id: str, *, title: str, messages: list[dict]) -> Path:
    path = root / f"{chat_id}.json"
    path.write_text(json.dumps({
        "id": chat_id, "title": title, "model": "fixture-model",
        "updated": 1_800_000_000, "messages": messages,
    }), encoding="utf-8")
    return path


def test_search_indexes_visible_text_without_tools_reasoning_or_images(tmp_path):
    chat_id = "a1b2c3d4e5f60718"
    _write_chat(tmp_path, chat_id, title="MI50 qualification", messages=[
        {"role": "user", "content": "Qualify MI50 gfx906 ROCm backend parity."},
        {"role": "assistant", "content": [
            {"type": "text", "text": "Run the MI50 backend parity test."},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,private-inline-image"}},
        ], "think": "private reasoning phrase must not be indexed"},
        {"role": "tool", "content": "tool-payload-secret must not be indexed"},
    ])

    result = chat_search.search_chats(tmp_path, "MI50 gfx906")
    assert result["indexed_chats"] == 1
    assert result["results"]
    assert result["results"][0]["id"] == chat_id
    assert any("gfx906" in row["snippet"] for row in result["results"] if row["message_index"] == 0)
    assert chat_search.search_chats(tmp_path, "private reasoning")["results"] == []
    assert chat_search.search_chats(tmp_path, "tool payload secret")["results"] == []
    assert chat_search.search_chats(tmp_path, "private inline image")["results"] == []

    index_bytes = (tmp_path / ".search-index.sqlite3").read_bytes()
    for plaintext in (b"MI50", b"gfx906", b"tool-payload-secret", b"private reasoning phrase"):
        assert plaintext not in index_bytes
    if os.name == "posix":
        assert (tmp_path / ".search-key").stat().st_mode & 0o777 == 0o600
        assert tmp_path.stat().st_mode & 0o777 == 0o700


def test_search_requires_all_terms_in_the_same_message(tmp_path):
    _write_chat(tmp_path, "0123456789abcdef", title="Split facts", messages=[
        {"role": "user", "content": "alpha is in the question"},
        {"role": "assistant", "content": "beta is only in the answer"},
    ])
    assert chat_search.search_chats(tmp_path, "alpha beta")["results"] == []
    assert chat_search.search_chats(tmp_path, "alpha")["results"]
    assert chat_search.search_chats(tmp_path, "beta")["results"]


def test_search_reconciles_modified_and_deleted_json_sources(tmp_path):
    chat_id = "fedcba9876543210"
    path = _write_chat(tmp_path, chat_id, title="First record", messages=[
        {"role": "user", "content": "old phrase in source json"},
    ])
    assert chat_search.search_chats(tmp_path, "old phrase")["results"]

    path = _write_chat(tmp_path, chat_id, title="Updated record", messages=[
        {"role": "user", "content": "new phrase in source json"},
    ])
    old = path.stat()
    os.utime(path, ns=(old.st_atime_ns, old.st_mtime_ns + 2_000_000_000))
    assert chat_search.search_chats(tmp_path, "old phrase")["results"] == []
    assert chat_search.search_chats(tmp_path, "new phrase")["results"]

    path.unlink()
    assert chat_search.search_chats(tmp_path, "new phrase")["results"] == []


def test_rebuild_index_recreates_only_derived_data(tmp_path):
    chat_id = "1029384756abcdef"
    _write_chat(tmp_path, chat_id, title="Snapshot restore", messages=[
        {"role": "user", "content": "exact session checkpoint restoration"},
    ])
    first = chat_search.search_chats(tmp_path, "session checkpoint")
    assert first["results"]
    rebuilt = chat_search.rebuild_index(tmp_path)
    assert rebuilt["indexed_chats"] == 1
    assert chat_search.search_chats(tmp_path, "session checkpoint")["results"]
    assert (tmp_path / f"{chat_id}.json").exists()
