"""Local, rebuildable full-text index for saved Studio conversations.

The JSON chat records remain authoritative. This index stores only per-token HMACs,
chat/message identifiers and roles; message text and multimodal payloads are read
from the source JSON only when a user opens a search result.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import unicodedata
from pathlib import Path
from typing import Any

CHAT_ID_RE = re.compile(r"^[a-f0-9]{8,32}$")
TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
MAX_QUERY_TERMS = 12
MAX_MESSAGE_TERMS = 4096
MAX_INDEXED_FILE_BYTES = 64 * 1024 * 1024
MAX_RESULTS = 50
MAX_SCAN_RESULTS = 250
SNIPPET_CHARS = 220

_LOCK = threading.RLock()
_KEY_BYTES = 32
_KEY_ID_LABEL = b"OmniCortex chat search index key id v1"


class SearchIndexError(RuntimeError):
    """The derived index is unavailable or cannot be read safely."""


def _paths(chats_dir: str | os.PathLike[str]) -> tuple[Path, Path, Path]:
    if not chats_dir:
        raise ValueError("chat storage is not configured")
    root = Path(chats_dir).expanduser()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Chat history is private local state. Tighten the directory that also holds the
    # per-install HMAC key and the derived index; this does not change the JSON format.
    try:
        os.chmod(root, 0o700)
    except OSError:
        pass
    return root, root / ".search-key", root / ".search-index.sqlite3"


def _load_key(path: Path) -> bytes:
    try:
        key = path.read_bytes()
    except FileNotFoundError:
        key = secrets.token_bytes(_KEY_BYTES)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            return _load_key(path)
        with os.fdopen(fd, "wb") as handle:
            handle.write(key)
            handle.flush()
            os.fsync(handle.fileno())
    if len(key) != _KEY_BYTES:
        raise SearchIndexError(f"chat search key is invalid: {path}")
    try:
        os.chmod(path, 0o600)
    except OSError as exc:
        raise SearchIndexError(f"cannot make the chat search key private: {exc}") from exc
    return key


def _secure_db_files(path: Path) -> None:
    for candidate in (path, Path(str(path) + "-wal"), Path(str(path) + "-shm")):
        if candidate.exists():
            try:
                os.chmod(candidate, 0o600)
            except OSError:
                pass


def _hash_token(token: str, key: bytes) -> str:
    return hmac.new(key, token.encode("utf-8"), hashlib.sha256).hexdigest()


def _tokens(text: str, key: bytes, limit: int) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    out = []
    for match in TOKEN_RE.finditer(normalized):
        word = match.group(0)
        if word:
            out.append(_hash_token(word, key))
            if len(out) >= limit:
                break
    return out


def _message_text(content: Any) -> str:
    """Text only: never index image URLs, base64 blocks or non-text structured parts."""
    if isinstance(content, str):
        return content[:500_000]
    if isinstance(content, list):
        parts = [p.get("text", "") for p in content
                 if isinstance(p, dict) and p.get("type") == "text" and isinstance(p.get("text"), str)]
        return "\n".join(parts)[:500_000]
    return ""


def _connect(db_path: Path, key: bytes) -> sqlite3.Connection:
    db = None
    try:
        db = sqlite3.connect(str(db_path), timeout=10.0)
        db.execute("PRAGMA busy_timeout=10000")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
        db.execute("CREATE TABLE IF NOT EXISTS chat_index_files (chat_id TEXT PRIMARY KEY, mtime_ns INTEGER NOT NULL, size INTEGER NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS chat_index_meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS chat_fts USING fts5(chat_id UNINDEXED, message_index UNINDEXED, role UNINDEXED, terms, tokenize=\"ascii\")")
        key_id = hmac.new(key, _KEY_ID_LABEL, hashlib.sha256).hexdigest()
        saved = db.execute("SELECT value FROM chat_index_meta WHERE name='key_id'").fetchone()
        if saved is None or saved[0] != key_id:
            db.execute("DELETE FROM chat_fts")
            db.execute("DELETE FROM chat_index_files")
            db.execute("INSERT OR REPLACE INTO chat_index_meta(name,value) VALUES('key_id',?)", (key_id,))
        _secure_db_files(db_path)
        return db
    except sqlite3.Error as exc:
        if db is not None:
            db.close()
        raise SearchIndexError(f"SQLite FTS5 chat index unavailable: {exc}") from exc


def _index_record(db: sqlite3.Connection, chat_id: str, record: dict, key: bytes) -> None:
    db.execute("DELETE FROM chat_fts WHERE chat_id=?", (chat_id,))
    title = record.get("title")
    if isinstance(title, str):
        terms = _tokens(title, key, MAX_MESSAGE_TERMS)
        if terms:
            db.execute("INSERT INTO chat_fts(chat_id,message_index,role,terms) VALUES(?,?,?,?)",
                       (chat_id, -1, "title", " ".join(terms)))
    messages = record.get("messages")
    if not isinstance(messages, list):
        return
    for index, message in enumerate(messages):
        if not isinstance(message, dict) or message.get("role") not in ("user", "assistant"):
            continue
        text = _message_text(message.get("content"))
        terms = _tokens(text, key, MAX_MESSAGE_TERMS)
        if terms:
            db.execute("INSERT INTO chat_fts(chat_id,message_index,role,terms) VALUES(?,?,?,?)",
                       (chat_id, index, message["role"], " ".join(terms)))


def _sync_index(db: sqlite3.Connection, root: Path, key: bytes, force: bool = False) -> int:
    source_files = {p.stem: p for p in root.glob("*.json") if CHAT_ID_RE.fullmatch(p.stem)}
    known = {row[0]: (row[1], row[2]) for row in
             db.execute("SELECT chat_id,mtime_ns,size FROM chat_index_files")}
    for chat_id in set(known) - set(source_files):
        db.execute("DELETE FROM chat_fts WHERE chat_id=?", (chat_id,))
        db.execute("DELETE FROM chat_index_files WHERE chat_id=?", (chat_id,))
    for chat_id, path in source_files.items():
        try:
            before = path.stat()
        except OSError:
            continue
        identity = (before.st_mtime_ns, before.st_size)
        if not force and known.get(chat_id) == identity:
            continue
        db.execute("DELETE FROM chat_fts WHERE chat_id=?", (chat_id,))
        record = None
        if before.st_size <= MAX_INDEXED_FILE_BYTES:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                record = None
        try:
            after = path.stat()
        except OSError:
            continue
        # The atomic save may have replaced this file while it was being read.
        if (after.st_mtime_ns, after.st_size) != identity:
            continue
        if isinstance(record, dict) and record.get("id") == chat_id:
            _index_record(db, chat_id, record, key)
        db.execute("INSERT OR REPLACE INTO chat_index_files(chat_id,mtime_ns,size) VALUES(?,?,?)",
                   (chat_id, identity[0], identity[1]))
    db.commit()
    _secure_db_files(root / ".search-index.sqlite3")
    row = db.execute("SELECT count(*) FROM chat_index_files").fetchone()
    return int(row[0] if row else 0)


def _snippet(text: str, query_tokens: list[str]) -> str:
    if len(text) <= SNIPPET_CHARS:
        return text
    folded = unicodedata.normalize("NFKC", text).casefold()
    positions = [folded.find(token) for token in query_tokens if token and folded.find(token) >= 0]
    start = max(0, (min(positions) if positions else 0) - SNIPPET_CHARS // 3)
    end = min(len(text), start + SNIPPET_CHARS)
    snippet = ("…" if start else "") + text[start:end]
    if end < len(text):
        snippet += "…"
    return snippet


def search_chats(chats_dir: str | os.PathLike[str], query: str, limit: int = 20) -> dict:
    """Search saved user/assistant text. All query terms must occur in one message.

    Results carry a short snippet from the source JSON record; neither raw message
    bodies nor titles are duplicated into SQLite. The index is automatically reconciled
    against JSON filenames, mtimes and sizes before searching.
    """
    raw_query = str(query or "").strip()
    query_terms = list(dict.fromkeys(
        m.group(0) for m in TOKEN_RE.finditer(unicodedata.normalize("NFKC", raw_query).casefold())))[:MAX_QUERY_TERMS]
    if not query_terms:
        return {"query": raw_query, "results": [], "indexed_chats": 0}
    try:
        limit = max(1, min(int(limit), MAX_RESULTS))
    except (TypeError, ValueError):
        limit = 20
    root, key_path, db_path = _paths(chats_dir)
    with _LOCK:
        key = _load_key(key_path)
        db = _connect(db_path, key)
        try:
            indexed_chats = _sync_index(db, root, key)
            hashes = [_hash_token(term, key) for term in query_terms]
            expression = " AND ".join(f'"{value}"' for value in hashes)
            scan_limit = min(MAX_SCAN_RESULTS, max(limit, limit * 8))
            rows = db.execute(
                "SELECT chat_id,message_index,role,bm25(chat_fts) AS rank FROM chat_fts "
                "WHERE chat_fts MATCH ? ORDER BY rank ASC, chat_id ASC, message_index ASC LIMIT ?",
                (expression, scan_limit),
            ).fetchall()
        except sqlite3.Error as exc:
            raise SearchIndexError(f"chat history search failed: {exc}") from exc
        finally:
            db.close()
    results = []
    per_chat = {}
    for chat_id, message_index, role, _rank in rows:
        if per_chat.get(chat_id, 0) >= 2:
            continue
        path = root / f"{chat_id}.json"
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if not isinstance(record, dict) or record.get("id") != chat_id:
            continue
        try:
            index = int(message_index)
        except (TypeError, ValueError):
            continue
        title = record.get("title") if isinstance(record.get("title"), str) else "Untitled"
        if index == -1:
            matched_text = title
        else:
            messages = record.get("messages")
            if not isinstance(messages, list) or not (0 <= index < len(messages)):
                continue
            message = messages[index]
            if not isinstance(message, dict) or message.get("role") not in ("user", "assistant"):
                continue
            matched_text = _message_text(message.get("content"))
        # A source file can change after the stat-based sync above. Never return a
        # newly edited message just because its old row matched the query.
        current_terms = set(_tokens(matched_text, key, MAX_MESSAGE_TERMS))
        if not all(value in current_terms for value in hashes):
            continue
        results.append({
            "id": chat_id, "title": title, "model": record.get("model"),
            "updated": record.get("updated"),
            "n": len(record.get("messages", [])) if isinstance(record.get("messages"), list) else 0,
            "message_index": index, "role": role, "snippet": _snippet(matched_text, query_terms),
        })
        per_chat[chat_id] = per_chat.get(chat_id, 0) + 1
        if len(results) >= limit:
            break
    return {"query": raw_query, "results": results, "indexed_chats": indexed_chats,
            "match_mode": "all terms in one message"}


def forget_chat(chats_dir: str | os.PathLike[str], chat_id: str) -> None:
    """Remove one chat from the derived index immediately after source deletion."""
    if not CHAT_ID_RE.fullmatch(str(chat_id or "")):
        raise ValueError("bad chat id")
    root, key_path, db_path = _paths(chats_dir)
    if not db_path.exists():
        return
    with _LOCK:
        key = _load_key(key_path)
        db = _connect(db_path, key)
        try:
            db.execute("DELETE FROM chat_fts WHERE chat_id=?", (chat_id,))
            db.execute("DELETE FROM chat_index_files WHERE chat_id=?", (chat_id,))
            db.commit()
            _secure_db_files(db_path)
        except sqlite3.Error as exc:
            raise SearchIndexError(f"could not remove chat from search index: {exc}") from exc
        finally:
            db.close()


def rebuild_index(chats_dir: str | os.PathLike[str]) -> dict:
    """Force a full rebuild from the authoritative JSON files."""
    root, key_path, db_path = _paths(chats_dir)
    with _LOCK:
        key = _load_key(key_path)
        db = _connect(db_path, key)
        try:
            db.execute("DELETE FROM chat_fts")
            db.execute("DELETE FROM chat_index_files")
            count = _sync_index(db, root, key, force=True)
            return {"indexed_chats": count, "index": str(db_path)}
        except sqlite3.Error as exc:
            raise SearchIndexError(f"could not rebuild chat search index: {exc}") from exc
        finally:
            db.close()
