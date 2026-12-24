"""Local session compaction, reversible history, and constrained REPL primitives.

The store is deliberately independent of Studio's UI transcript: compaction only
changes the engine-facing prompt. Exact source messages and large tool payloads
remain in a private SQLite database until explicitly recalled.
"""
from __future__ import annotations

import ast
import hashlib
from contextlib import contextmanager
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

MAX_MEMORY_TOKENS = 1500
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
MAX_REPL_SECONDS = 30
MAX_REPL_OUTPUT = 64 * 1024
MAX_REPL_CODE = 12000
HIGH_WATERMARK = 0.80
LOW_WATERMARK = 0.45
BLOCK_ID = re.compile(r"^b[1-9][0-9]*$")
MEMORY_NAMES = frozenset({"goal", "env_state", "failed_attempts", "next_steps"})
DOMAIN_PATTERNS = {
    "ghidra": (
        (re.compile(r"(?im)^\s*WARNING:\s*undefined4.*$"), ""),
        (re.compile(r"(?im)^\s*undefined4\s+padding.*$"), ""),
    ),
    "unity": (),
    "biomcp": (),
}


class SessionError(ValueError):
    pass


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      default=str).encode("utf-8")


def estimate_tokens(text: str) -> int:
    # UTF-8 bytes / 3 is intentionally conservative for CJK, code and emoji;
    # callers may inject the actual backend tokenizer for tighter accounting.
    return max(1, (len(str(text).encode("utf-8")) + 2) // 3)


def message_text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(p.get("text", "")) for p in content if isinstance(p, dict))
    return ""


def message_tokens(message: dict, count=estimate_tokens) -> int:
    # Tool arguments are part of the prompt even when assistant content is null.
    text = message_text(message)
    calls = message.get("tool_calls") or []
    if calls:
        text += "\n" + canonical(calls).decode("utf-8")
    multimodal = 0
    content = message.get("content")
    if isinstance(content, list):
        for part in content:
            if not isinstance(part, dict) or part.get("type") == "text" or "text" in part:
                continue
            detail = part.get("detail")
            image = part.get("image_url")
            if isinstance(image, dict):
                detail = detail or image.get("detail")
            multimodal += 1024 if detail == "low" else 4096
    return count(text) + 8 + multimodal


def complete_turn_groups(messages: list[dict]) -> list[tuple[int, int]]:
    """Return half-open message ranges ending only after a complete tool-call group."""
    groups, start, pending = [], None, set()
    for i, message in enumerate(messages):
        role = message.get("role")
        if role == "user" and start is None:
            start = i
        if start is None:
            continue
        if role == "assistant":
            for call_index, call in enumerate(message.get("tool_calls") or []):
                # Missing IDs cannot be matched to tool results; keep the turn
                # uncut rather than accidentally archiving an incomplete call group.
                pending.add(call.get("id") or f"__missing_tool_call_id_{i}_{call_index}")
        elif role == "tool":
            pending.discard(message.get("tool_call_id"))
        if role == "assistant" and not pending and i > start:
            groups.append((start, i + 1))
            start = None
    return groups


def _headroom_compress(payload: str) -> tuple[str, str | None]:
    """Optional local Headroom transforms; no proxy and no model/API calls.

    SmartCrusher runs lossless-only. CodeCompressor is accepted only when it
    reports syntactically valid output; the exact source is archived on change.
    """
    output, notes = payload, []
    try:
        from headroom.transforms.smart_crusher import smart_crush_tool_output
        candidate, changed, info = smart_crush_tool_output(
            output, with_compaction=False, lossless_only=True)
        if changed and isinstance(candidate, str) and candidate:
            output = candidate
            notes.append(str(info or "Headroom SmartCrusher (lossless)"))
    except Exception:
        pass
    looks_like_code = bool(re.search(r"(?m)^\s*(?:def |class |import |from |#include |function )", output))
    if looks_like_code:
        try:
            from headroom.transforms.code_compressor import CodeCompressor
            compressed = CodeCompressor().compress(output)
            candidate = getattr(compressed, "compressed", None)
            if (isinstance(candidate, str) and candidate and len(candidate) < len(output)
                    and bool(getattr(compressed, "syntax_valid", False))):
                output = candidate
                notes.append("Headroom CodeCompressor (syntax-valid; source archived)")
        except Exception:
            pass
    return output, "; ".join(notes) if notes else None



def crush_payload(server: str, payload: str) -> str:
    """Deterministic domain cleanup. Never mutates the exact stored artifact."""
    name = str(server).lower()
    text = str(payload)
    if name in DOMAIN_PATTERNS:
        for pattern, replacement in DOMAIN_PATTERNS[name]:
            text = pattern.sub(replacement, text)
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return text.strip()
    def clean(value):
        if isinstance(value, dict):
            out = {}
            for key, item in value.items():
                # BioMCP emits optional null fields; retain live pagination cursors
                # because they are operational state needed to fetch subsequent pages.
                if name == "biomcp" and item is None:
                    continue
                if name == "unity" and key in {"localToWorldMatrix", "worldToLocalMatrix"} and item == [
                    1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1
                ]:
                    continue
                out[key] = clean(item)
            return out
        if isinstance(value, list):
            return [clean(item) for item in value]
        return value
    return json.dumps(clean(data), ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _preview(payload: str, lines: int = 5) -> str:
    return "\n".join(payload.splitlines()[:lines])[:1200]


class SessionStore:
    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._init()

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA foreign_keys=ON")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _init(self):
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS session_memory(
              session TEXT NOT NULL, name TEXT NOT NULL, content TEXT NOT NULL,
              updated REAL NOT NULL, PRIMARY KEY(session,name));
            CREATE TABLE IF NOT EXISTS history_blocks(
              session TEXT NOT NULL, block_id TEXT NOT NULL, start_turn INTEGER,
              end_turn INTEGER, payload TEXT NOT NULL, digest TEXT NOT NULL,
              created REAL NOT NULL, PRIMARY KEY(session,block_id));
            CREATE VIRTUAL TABLE IF NOT EXISTS history_fts USING fts5(
              session UNINDEXED, block_id UNINDEXED, content);
            CREATE TABLE IF NOT EXISTS artifacts(
              session TEXT NOT NULL, artifact_id INTEGER NOT NULL, variable TEXT NOT NULL,
              media_type TEXT NOT NULL, payload BLOB NOT NULL, digest TEXT NOT NULL,
              created REAL NOT NULL, PRIMARY KEY(session,artifact_id));
            CREATE TABLE IF NOT EXISTS repl_variables(
              session TEXT NOT NULL, name TEXT NOT NULL, value_json TEXT NOT NULL,
              updated REAL NOT NULL, PRIMARY KEY(session,name));
            CREATE TABLE IF NOT EXISTS branches(
              session TEXT PRIMARY KEY, base_json TEXT NOT NULL, goal TEXT NOT NULL,
              created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS session_cuts(
              session TEXT NOT NULL, start_idx INTEGER NOT NULL, end_idx INTEGER NOT NULL,
              block_id TEXT NOT NULL, digest TEXT NOT NULL,
              PRIMARY KEY(session,start_idx,end_idx));
            CREATE TABLE IF NOT EXISTS session_compaction(
              session TEXT PRIMARY KEY, latched INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS counters(
              session TEXT PRIMARY KEY, next_block INTEGER NOT NULL DEFAULT 1,
              next_artifact INTEGER NOT NULL DEFAULT 1);
            """)
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    @staticmethod
    def _session(session: str) -> str:
        session = str(session or "").strip()
        if not session or len(session) > 128 or any(c in session for c in "\0\r\n"):
            raise SessionError("invalid session identifier")
        return session

    def _counter(self, db, session: str, column: str) -> int:
        if column not in {"next_block", "next_artifact"}:
            raise SessionError("invalid counter")
        db.execute("INSERT OR IGNORE INTO counters(session) VALUES(?)", (session,))
        row = db.execute(f"SELECT {column} FROM counters WHERE session=?", (session,)).fetchone()
        value = int(row[0])
        db.execute(f"UPDATE counters SET {column}=? WHERE session=?", (value + 1, session))
        return value

    def memory(self, session: str) -> dict[str, str]:
        session = self._session(session)
        with self._db() as db:
            return {r["name"]: r["content"] for r in db.execute(
                "SELECT name,content FROM session_memory WHERE session=? ORDER BY name", (session,))}

    def _memory_tokens(self, values: dict[str, str]) -> int:
        return sum(estimate_tokens(k) + estimate_tokens(v) for k, v in values.items())

    def memory_edit(self, session: str, action: str, block: str,
                    old_text: str = "", new_text: str = "") -> dict:
        session = self._session(session)
        if block not in MEMORY_NAMES:
            raise SessionError(f"block must be one of: {', '.join(sorted(MEMORY_NAMES))}")
        if action not in {"read", "replace", "append", "replace_text"}:
            raise SessionError("action must be read, replace, append or replace_text")
        with self._db() as db:
            if action == "read":
                row = db.execute("SELECT content FROM session_memory WHERE session=? AND name=?",
                                 (session, block)).fetchone()
                current = row["content"] if row else ""
                return {"block": block, "content": current, "tokens": estimate_tokens(current)}
            # Serialize read/modify/write so concurrent edits cannot lose updates
            # or independently pass a combined memory-budget check.
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT name,content FROM session_memory WHERE session=?",
                              (session,)).fetchall()
            values = {row["name"]: row["content"] for row in rows}
            current = values.get(block, "")
            if action == "replace":
                updated = str(new_text)
            elif action == "append":
                updated = current + (("\\n" if current else "") + str(new_text))
            else:
                if not old_text or old_text not in current:
                    raise SessionError("replace_text requires an exact, non-empty old_text match")
                updated = current.replace(old_text, str(new_text), 1)
            values[block] = updated
            if self._memory_tokens(values) > MAX_MEMORY_TOKENS:
                raise SessionError(f"core memory budget exceeded ({MAX_MEMORY_TOKENS} tokens)")
            db.execute("INSERT INTO session_memory VALUES(?,?,?,?) ON CONFLICT(session,name) "
                       "DO UPDATE SET content=excluded.content,updated=excluded.updated",
                       (session, block, updated, time.time()))
        return {"block": block, "content": updated, "tokens": estimate_tokens(updated)}

    def render_memory(self, session: str) -> str:
        values = self.memory(session)
        if not values:
            return ""
        return "PINNED CORE MEMORY (operator constraints; preserve across compaction):\n" + "\n".join(
            f"[{name}]\n{values[name]}" for name in sorted(values) if values[name].strip())

    def archive(self, session: str, messages: list[dict], start: int, end: int) -> str:
        session = self._session(session)
        payload = canonical(messages)
        digest = hashlib.sha256(payload).hexdigest()
        with self._db() as db:
            number = self._counter(db, session, "next_block")
            block_id = f"b{number}"
            db.execute("INSERT INTO history_blocks VALUES(?,?,?,?,?,?,?)",
                       (session, block_id, start, end, payload.decode(), digest, time.time()))
            text = "\n".join(message_text(m) for m in messages)
            db.execute("INSERT INTO history_fts(session,block_id,content) VALUES(?,?,?)",
                       (session, block_id, text))
        return block_id

    def recall(self, session: str, block_id: str) -> list[dict]:
        session = self._session(session)
        if not BLOCK_ID.fullmatch(str(block_id)):
            raise SessionError("block id must look like b3")
        with self._db() as db:
            row = db.execute("SELECT payload,digest FROM history_blocks WHERE session=? AND block_id=?",
                             (session, block_id)).fetchone()
        if row is None:
            raise SessionError(f"no history block {block_id}")
        raw = row["payload"].encode()
        if hashlib.sha256(raw).hexdigest() != row["digest"]:
            raise SessionError(f"history block {block_id} failed its integrity check")
        return json.loads(row["payload"])

    def search(self, session: str, query: str, limit: int = 8) -> list[dict]:
        session = self._session(session)
        terms = re.findall(r"[A-Za-z0-9_]+", str(query))[:12]
        if not terms:
            return []
        expression = " AND ".join('"' + t.replace('"', '""') + '"' for t in terms)
        with self._db() as db:
            rows = db.execute("SELECT block_id,bm25(history_fts) AS rank,snippet(history_fts,2,'[',']','…',12) AS excerpt "
                              "FROM history_fts WHERE session=? AND history_fts MATCH ? "
                              "ORDER BY rank LIMIT ?", (session, expression, max(1, min(int(limit), 20)))).fetchall()
        return [{"block_id": r["block_id"], "excerpt": r["excerpt"], "rank": r["rank"]} for r in rows]

    def save_artifact(self, session: str, payload: str, media_type: str = "text/plain") -> dict:
        session = self._session(session)
        raw = payload.encode("utf-8")
        if len(raw) > MAX_ARTIFACT_BYTES:
            raise SessionError("artifact exceeds 16 MiB safety limit")
        digest = hashlib.sha256(raw).hexdigest()
        with self._db() as db:
            existing = db.execute("SELECT artifact_id,variable,media_type FROM artifacts "
                                   "WHERE session=? AND digest=? ORDER BY artifact_id LIMIT 1",
                                   (session, digest)).fetchone()
            if existing:
                return {"artifact_id": existing["artifact_id"], "variable_name": existing["variable"],
                        "bytes": len(raw), "sha256": digest, "media_type": existing["media_type"],
                        "deduplicated": True}
            usage = db.execute("SELECT COUNT(*) AS n,COALESCE(SUM(length(payload)),0) AS bytes "
                               "FROM artifacts WHERE session=?", (session,)).fetchone()
            if usage["n"] >= 128 or usage["bytes"] + len(raw) > 64 * 1024 * 1024:
                raise SessionError("session artifact retention limit reached (128 artifacts / 64 MiB)")
            number = self._counter(db, session, "next_artifact")
            variable = f"ctx_artifact_{number}"
            db.execute("INSERT INTO artifacts VALUES(?,?,?,?,?,?,?)",
                       (session, number, variable, media_type, raw, digest, time.time()))
        return {"artifact_id": number, "variable_name": variable, "bytes": len(raw),
                "sha256": digest, "media_type": media_type, "deduplicated": False}

    def load_repl_variables(self, session: str) -> dict:
        session = self._session(session)
        with self._db() as db:
            rows = db.execute("SELECT name,value_json FROM repl_variables WHERE session=?", (session,)).fetchall()
        return {row["name"]: json.loads(row["value_json"]) for row in rows}

    def save_repl_variables(self, session: str, values: dict) -> None:
        session = self._session(session)
        if not isinstance(values, dict):
            raise SessionError("REPL variables must be an object")
        clean, total = {}, 0
        for name, value in values.items():
            if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", name):
                continue
            if name.startswith("ctx_artifact_"):
                continue
            encoded = canonical(value).decode("utf-8")
            size = len(encoded.encode("utf-8"))
            if size > 128 * 1024:
                raise SessionError(f"REPL variable {name!r} exceeds 128 KiB")
            total += size
            clean[name] = encoded
        if len(clean) > 128:
            raise SessionError("persistent REPL variables exceed 128 bindings")
        if total > 512 * 1024:
            raise SessionError("persistent REPL variables exceed 512 KiB total")
        with self._db() as db:
            for name, encoded in clean.items():
                db.execute("INSERT INTO repl_variables VALUES(?,?,?,?) ON CONFLICT(session,name) "
                           "DO UPDATE SET value_json=excluded.value_json,updated=excluded.updated",
                           (session, name, encoded, time.time()))

    def artifacts(self, session: str) -> dict[str, str]:
        session = self._session(session)
        with self._db() as db:
            rows = db.execute("SELECT variable,payload,digest FROM artifacts WHERE session=? ORDER BY artifact_id", (session,)).fetchall()
        values = {}
        for row in rows:
            raw = bytes(row["payload"])
            if hashlib.sha256(raw).hexdigest() != row["digest"]:
                raise SessionError(f"artifact {row['variable']} failed integrity check")
            values[row["variable"]] = raw.decode("utf-8")
        return values

    def artifact(self, session: str, variable: str) -> str:
        session = self._session(session)
        if not re.fullmatch(r"ctx_artifact_[1-9][0-9]*", variable):
            raise SessionError("invalid artifact variable")
        number = int(variable.rsplit("_", 1)[1])
        with self._db() as db:
            row = db.execute("SELECT payload,digest FROM artifacts WHERE session=? AND artifact_id=?",
                             (session, number)).fetchone()
        if row is None:
            raise SessionError(f"no artifact {variable}")
        raw = bytes(row["payload"])
        if hashlib.sha256(raw).hexdigest() != row["digest"]:
            raise SessionError(f"artifact {variable} failed integrity check")
        return raw.decode("utf-8")

    def ingest(self, session: str, server: str, payload: str, token_count=estimate_tokens,
               threshold: int = 4000) -> tuple[str, dict]:
        raw = str(payload)
        crushed = crush_payload(server, raw)
        crushed, headroom_note = _headroom_compress(crushed)
        changed = crushed != raw
        meta = self.save_artifact(session, raw) if changed else None
        if token_count(crushed) > threshold:
            meta = meta or self.save_artifact(session, raw)
            lines = crushed.splitlines()
            try:
                value = json.loads(crushed)
                kind = type(value).__name__
                count = len(value) if hasattr(value, "__len__") else 1
                keys = list(value)[:20] if isinstance(value, dict) else []
            except ValueError:
                kind, count, keys = "text", len(lines), []
            stub = {"artifact": meta["variable_name"], "type": kind, "items_or_lines": count,
                    "keys": keys, "preview": _preview(crushed)}
            return json.dumps(stub, ensure_ascii=False), {**meta, "offloaded": True,
                                                            "headroom": headroom_note}
        if meta:
            notice = f"[Original response recoverable as {meta['variable_name']} via python_repl.]\n"
            return notice + crushed, {**meta, "offloaded": False, "headroom": headroom_note}
        return crushed, {"offloaded": False, "tokens": token_count(crushed),
                         "headroom": headroom_note}

    def branch_active(self, session: str) -> bool:
        session = self._session(session)
        with self._db() as db:
            return db.execute("SELECT 1 FROM branches WHERE session=?", (session,)).fetchone() is not None

    def branch(self, session: str, messages: list[dict], goal: str) -> dict:
        session = self._session(session)
        goal = str(goal or "").strip()
        if not goal or len(goal) > 4000:
            raise SessionError("branch goal must be 1-4,000 characters")
        with self._db() as db:
            if db.execute("SELECT 1 FROM branches WHERE session=?", (session,)).fetchone():
                raise SessionError("a branch is already active; return before nesting")
            snapshot = canonical(messages).decode()
            db.execute("INSERT INTO branches VALUES(?,?,?,?)", (session, snapshot, str(goal), time.time()))
        return {"status": "branched", "goal": str(goal), "base_messages": len(messages)}

    def branch_trace(self, session: str, messages: list[dict]) -> list[dict]:
        """Extract branch-only messages after verifying the saved parent prefix."""
        session = self._session(session)
        with self._db() as db:
            row = db.execute("SELECT base_json FROM branches WHERE session=?", (session,)).fetchone()
        if row is None:
            raise SessionError("no active branch")
        base = json.loads(row["base_json"])
        if len(messages) < len(base) or canonical(messages[:len(base)]) != canonical(base):
            raise SessionError("branch transcript no longer matches its saved parent")
        return messages[len(base):]

    def return_branch(self, session: str, summary: str,
                      memory_updates: dict[str, str] | None = None, branch_messages: list[dict] | None = None) -> dict:
        session = self._session(session)
        summary = str(summary or "").strip()
        if not summary or len(summary) > 4000:
            raise SessionError("branch return summary must be 1-4,000 characters")
        with self._db() as db:
            row = db.execute("SELECT base_json FROM branches WHERE session=?", (session,)).fetchone()
        if row is None:
            raise SessionError("no active branch")
        base = json.loads(row["base_json"])
        trace = branch_messages or []
        # Validate all explicitly promoted facts and their combined budget before
        # archiving the trace or mutating pinned state.
        updates = memory_updates or {}
        if not isinstance(updates, dict):
            raise SessionError("memory_updates must be an object")
        current = self.memory(session)
        candidate = dict(current)
        for block, value in updates.items():
            if block not in MEMORY_NAMES or not isinstance(value, str):
                raise SessionError(f"invalid core-memory update for {block!r}")
            candidate[block] = value
        if self._memory_tokens(candidate) > MAX_MEMORY_TOKENS:
            raise SessionError(f"core memory budget exceeded ({MAX_MEMORY_TOKENS} tokens)")
        block_id = self.archive(session, trace, len(base), len(base) + max(0, len(trace) - 1)) if trace else None
        with self._db() as db:
            for block, value in updates.items():
                db.execute("INSERT INTO session_memory VALUES(?,?,?,?) ON CONFLICT(session,name) "
                           "DO UPDATE SET content=excluded.content,updated=excluded.updated",
                           (session, block, value, time.time()))
            db.execute("DELETE FROM branches WHERE session=?", (session,))
        return {"status": "returned", "summary": str(summary), "restore_messages": base,
                "archived_trace": block_id, "memory_updated": sorted(updates)}

    def compact(self, session: str, messages: list[dict], context_size: int,
                reserve: int = 2048, count=estimate_tokens) -> tuple[list[dict], dict | None]:
        """Apply persistent, digest-verified reversible cuts with high/low hysteresis."""
        session = self._session(session)
        if context_size <= 0:
            return messages, None
        fixed_count = 0
        while fixed_count < len(messages) and messages[fixed_count].get("role") == "system":
            fixed_count += 1
        fixed, body = messages[:fixed_count], messages[fixed_count:]
        memory = self.render_memory(session)
        if memory and not any(message_text(m) == memory for m in fixed):
            fixed = fixed + [{"role": "system", "content": memory}]
        with self._db() as db:
            cuts = db.execute("SELECT start_idx,end_idx,block_id,digest FROM session_cuts "
                              "WHERE session=? ORDER BY start_idx", (session,)).fetchall()
            row = db.execute("SELECT latched FROM session_compaction WHERE session=?", (session,)).fetchone()
        latched = bool(row["latched"]) if row else False
        cursor, stubs, valid = 0, [], []
        for cut in cuts:
            start, end = int(cut["start_idx"]), int(cut["end_idx"])
            if start != cursor or end < start or end >= len(body):
                break
            archived = body[start:end + 1]
            digest = hashlib.sha256(canonical(archived)).hexdigest()
            block_id = str(cut["block_id"])
            if digest != cut["digest"] or not BLOCK_ID.fullmatch(block_id):
                break
            stubs.append({"role": "system", "content":
                f"[Archived block {block_id}; exact source messages {start}-{end} retained. "
                f"Recall with history(action='recall', query_or_block_id='{block_id}').]"})
            valid.append(cut)
            cursor = end + 1
        if len(valid) != len(cuts):
            with self._db() as db:
                db.execute("DELETE FROM session_cuts WHERE session=? AND start_idx>=?",
                           (session, cursor))
                db.execute("INSERT INTO session_compaction(session,latched) VALUES(?,0) "
                           "ON CONFLICT(session) DO UPDATE SET latched=0", (session,))
            latched = False
        active = fixed + stubs + body[cursor:]
        total = sum(message_tokens(m, count) for m in active)
        usage = total / context_size
        if latched and usage <= LOW_WATERMARK:
            latched = False
            with self._db() as db:
                db.execute("UPDATE session_compaction SET latched=0 WHERE session=?", (session,))
        elif latched and usage < HIGH_WATERMARK:
            return active, {"status": "hysteresis-hold", "usage": usage,
                            "blocks": [r["block_id"] for r in valid]}
        if usage < HIGH_WATERMARK:
            return active, {"status": "below-trigger", "usage": usage,
                            "blocks": [r["block_id"] for r in valid]}
        groups = complete_turn_groups(body[cursor:])
        if len(groups) < 2:
            return active, {"status": "no-complete-old-turn", "usage": usage,
                            "blocks": [r["block_id"] for r in valid]}
        target = max(256, int(context_size * LOW_WATERMARK) - max(0, reserve))
        kept, cut_count = total, 0
        suffix = body[cursor:]
        for start, end in groups[:-1]:
            if kept <= target:
                break
            kept -= sum(message_tokens(m, count) for m in suffix[start:end])
            cut_count += 1
        if not cut_count:
            return active, {"status": "nothing-cut", "usage": usage}
        local_end = groups[cut_count - 1][1]
        absolute_start, absolute_end = cursor, cursor + local_end - 1
        archived = body[absolute_start:absolute_end + 1]
        block_id = self.archive(session, archived, absolute_start, absolute_end)
        digest = hashlib.sha256(canonical(archived)).hexdigest()
        with self._db() as db:
            db.execute("INSERT INTO session_cuts VALUES(?,?,?,?,?)",
                       (session, absolute_start, absolute_end, block_id, digest))
            db.execute("INSERT INTO session_compaction(session,latched) VALUES(?,1) "
                       "ON CONFLICT(session) DO UPDATE SET latched=1", (session,))
        stub = {"role": "system", "content":
            f"[Archived block {block_id}; exact source messages {absolute_start}-{absolute_end} retained. "
            f"Recall with history(action='recall', query_or_block_id='{block_id}').]"}
        retained = fixed + stubs + [stub] + body[absolute_end + 1:]
        prefix = "\n".join(message_text(m) for m in retained[:len(fixed) + len(stubs) + 1])
        if memory and memory not in prefix:
            raise SessionError("CompactionGuard: pinned core memory missing from retained prefix")
        if self._memory_tokens(self.memory(session)) > MAX_MEMORY_TOKENS:
            raise SessionError("CompactionGuard: pinned core memory exceeds its token budget")
        after = sum(message_tokens(m, count) for m in retained)
        return retained, {"status": "cut", "block_id": block_id,
                          "messages_archived": len(archived), "tokens_before": total,
                          "tokens_after": after, "usage_before": usage,
                          "usage_after": after / context_size, "reversible": True,
                          "blocks": [r["block_id"] for r in valid] + [block_id]}

    def close(self):
        pass


# REPL source runs with isolated Python, no imports, filesystem, shell, or network.
_REPL = r'''
import ast, json, re, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
except (ImportError, AttributeError, OSError, ValueError):
    pass
data = json.loads(sys.stdin.readline())
values = data.get("variables", {})
servers = data.get("mcp_servers", [])
runtime_env = None
def rpc(payload):
    sys.stdout.write(json.dumps({"rpc": payload}, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    response = json.loads(sys.stdin.readline())
    if response.get("error"):
        raise RuntimeError(response["error"])
    artifact = response.get("artifact")
    if artifact:
        values[artifact["variable_name"]] = artifact["payload"]
        if runtime_env is not None:
            runtime_env[artifact["variable_name"]] = artifact["payload"]
    return response.get("content", "")
def llm_query(prompt):
    prompt = str(prompt)
    if not prompt.strip() or len(prompt) > 4000:
        raise ValueError("llm_query accepts 1-4,000 characters")
    return rpc({"kind":"llm_query","prompt":prompt})
class ToolProxy:
    def __init__(self, server, tool):
        self.server, self.tool = server, tool
    def __call__(self, *args, **kwargs):
        if args:
            raise TypeError("MCP tools accept keyword arguments only")
        return rpc({"kind":"mcp_call","server":self.server,"tool":self.tool,"args":kwargs})
class ServerProxy:
    def __init__(self, server):
        self.server = server
    def __getattr__(self, tool):
        if tool.startswith("_"):
            raise AttributeError(tool)
        return ToolProxy(self.server, tool)
    def __getitem__(self, tool):
        if not isinstance(tool, str) or tool.startswith("_"):
            raise KeyError(tool)
        return ToolProxy(self.server, tool)
def findall(pattern, text): return re.findall(pattern, text)
def search(pattern, text):
    m = re.search(pattern, text)
    return m.group(0) if m else None
safe = {"len":len,"min":min,"max":max,"sum":sum,"sorted":sorted,"enumerate":enumerate,
 "range":range,"abs":abs,"round":round,"str":str,"int":int,"float":float,"bool":bool,
 "list":list,"tuple":tuple,"dict":dict,"set":set,"findall":findall,"search":search,
 "json_loads":json.loads,"llm_query":llm_query}
env = {"__builtins__": safe, **values, "mcp":{name:ServerProxy(name) for name in servers},
       "llm_query":llm_query}
runtime_env = env
for server in servers:
    if server.isidentifier() and not server.startswith("_"):
        env[server] = ServerProxy(server)
tree = ast.parse(data["code"], mode="exec")
allowed = (ast.Module, ast.Expr, ast.Assign, ast.Name, ast.Load, ast.Store, ast.Constant,
 ast.Subscript, ast.Slice, ast.BinOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv,
 ast.Mod, ast.UnaryOp, ast.USub, ast.UAdd, ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.Gt,
 ast.LtE, ast.GtE, ast.BoolOp, ast.And, ast.Or, ast.List, ast.Tuple, ast.Dict, ast.Set,
 ast.Call, ast.Attribute, ast.keyword, ast.For, ast.If, ast.ListComp, ast.DictComp,
 ast.comprehension, ast.JoinedStr, ast.FormattedValue)
def allowed_call_target(func):
    if isinstance(func, (ast.Name, ast.Attribute)):
        return True
    if isinstance(func, ast.Subscript):
        server = func.value
        return (isinstance(server, ast.Subscript)
                and isinstance(server.value, ast.Name) and server.value.id == "mcp"
                and isinstance(server.slice, ast.Constant) and isinstance(server.slice.value, str)
                and isinstance(func.slice, ast.Constant) and isinstance(func.slice.value, str))
    return False
for node in ast.walk(tree):
    if not isinstance(node, allowed): raise ValueError("unsupported syntax: " + type(node).__name__)
    if isinstance(node, ast.Name) and node.id.startswith("_"): raise ValueError("private names are blocked")
    if isinstance(node, ast.Attribute) and (node.attr.startswith("_") or node.attr in {"format", "format_map", "mro"}):
        raise ValueError("private or introspective attributes are blocked")
    if isinstance(node, ast.Call) and not allowed_call_target(node.func): raise ValueError("indirect calls blocked")
exec(compile(tree, "<omnicortex-repl>", "exec"), env, env)
result = env.get("result")
# Artifact payloads are immutable in the parent SQLite store. Do not serialize
# multi-megabyte ctx_artifact_N values back through the bounded REPL result pipe.
saved = {k:v for k,v in env.items() if not k.startswith("ctx_artifact_") and
         not k.startswith("_") and k not in safe and k not in {"mcp","llm_query"} and
         not isinstance(v, (ServerProxy, ToolProxy)) and k not in servers}
for key,value in saved.items():
    if len(json.dumps(value, default=str)) > 65536:
        raise ValueError("REPL variable exceeds 64 KiB; keep only a compact result")
print(json.dumps({"rpc":"result","result":result,"variables":saved}, ensure_ascii=False, default=str), flush=True)
'''


def run_repl(code: str, variables: dict[str, str], llm_query: Callable[[str], str] | None = None,
             mcp_call: Callable[[str, str, dict], dict] | None = None,
             mcp_servers: list[str] | None = None) -> dict:
    if not isinstance(code, str) or not code.strip() or len(code) > MAX_REPL_CODE:
        raise SessionError(f"python_repl code must be 1-{MAX_REPL_CODE} characters")
    reserved = {"mcp", "llm_query", "len", "min", "max", "sum", "sorted", "enumerate",
                "range", "abs", "round", "str", "int", "float", "bool", "list", "tuple",
                "dict", "set", "findall", "search", "json_loads"}
    if any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", k) or k.startswith("_") or k in reserved
           for k in variables):
        raise SessionError("invalid or reserved REPL variable binding")
    import queue
    import threading
    data = json.dumps({"code": code, "variables": variables,
                       "mcp_servers": [s for s in (mcp_servers or []) if re.fullmatch(r"[A-Za-z0-9_-]{1,40}", s)]},
                      ensure_ascii=False)
    with tempfile.TemporaryFile(mode="w+b") as err:
        proc = subprocess.Popen([sys.executable, "-I", "-S", "-u", "-c", _REPL],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err,
                                text=True, encoding="utf-8", bufsize=1,
                                env={"PATH": os.defpath, "PYTHONIOENCODING": "utf-8"})
        events: queue.Queue[str | None] = queue.Queue()
        def read_stdout():
            try:
                for line in proc.stdout:
                    events.put(line)
            finally:
                events.put(None)
        reader = threading.Thread(target=read_stdout, daemon=True)
        reader.start()
        try:
            proc.stdin.write(data + "\n")
            proc.stdin.flush()
            deadline = time.monotonic() + MAX_REPL_SECONDS
            result = None
            mcp_count = llm_count = 0
            while time.monotonic() < deadline:
                try:
                    line = events.get(timeout=0.1)
                except queue.Empty:
                    if proc.poll() is not None:
                        break
                    continue
                if line is None:
                    break
                if len(line.encode("utf-8")) > MAX_REPL_OUTPUT:
                    raise SessionError("python_repl protocol message exceeded 64 KiB")
                event = json.loads(line)
                if event.get("rpc") == "result":
                    result = event
                    break
                request = event.get("rpc") or {}
                if request.get("kind") == "llm_query":
                    llm_count += 1
                    if llm_count > 8:
                        response = {"error":"python_repl exceeded 8 llm_query calls"}
                    elif llm_query is None:
                        response = {"error":"llm_query is unavailable"}
                    else:
                        prompt = str(request.get("prompt") or "")
                        if not prompt.strip() or len(prompt) > 4000:
                            response = {"error":"llm_query prompt must be 1-4,000 characters"}
                        else:
                            try:
                                response = {"content":str(llm_query(prompt))[:12000]}
                            except Exception as exc:
                                response = {"error":f"{type(exc).__name__}: {exc}"[:500]}
                elif request.get("kind") == "mcp_call":
                    mcp_count += 1
                    if mcp_count > 20:
                        response = {"error":"python_repl exceeded 20 MCP calls"}
                    elif mcp_call is None:
                        response = {"error":"MCP proxy is unavailable"}
                    else:
                        try:
                            response = mcp_call(str(request.get("server") or ""),
                                                str(request.get("tool") or ""),
                                                request.get("args") if isinstance(request.get("args"), dict) else {})
                            if not isinstance(response, dict):
                                response = {"content":str(response)}
                        except Exception as exc:
                            response = {"error":f"{type(exc).__name__}: {exc}"[:1000]}
                else:
                    response = {"error":"unknown REPL RPC request"}
                proc.stdin.write(json.dumps(response, ensure_ascii=False, default=str) + "\n")
                proc.stdin.flush()
            if result is None:
                if time.monotonic() >= deadline:
                    raise SessionError("python_repl exceeded its 30-second time limit")
                err.seek(0)
                detail = err.read(2000).decode("utf-8", "replace")
                raise SessionError(detail or "python_repl exited without a result")
            proc.stdin.close()
            proc.wait(timeout=2)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=2)
            try:
                proc.stdin.close()
            except OSError:
                pass
            reader.join(timeout=1)
            proc.stdout.close()
    if proc.returncode:
        err.seek(0)
        raise SessionError(err.read(2000).decode("utf-8", "replace") or "python_repl failed")
    saved = result.get("variables")
    if not isinstance(saved, dict):
        raise SessionError("python_repl returned invalid variable state")
    return {"result":result.get("result"),"variables":saved,
            "mcp_calls":mcp_count,"llm_query_calls":llm_count,
            "isolation":"restricted AST in isolated short-lived Python subprocess"}


def model_tools() -> list[dict]:
    """Four local session tools plus one compact MCP router."""
    def tool(name, description, properties, required):
        return {"type":"function","function":{"name":name,"description":description,
            "parameters":{"type":"object","properties":properties,"required":required,
                          "additionalProperties":False}}}
    return [
      tool("core_memory","Read or edit pinned working memory. Actions: read, replace, append, replace_text.",
           {"action":{"type":"string","enum":["read","replace","append","replace_text"]},
            "block":{"type":"string","enum":sorted(MEMORY_NAMES)},"old_text":{"type":"string","maxLength":4000},
            "new_text":{"type":"string","maxLength":4000}},["action","block"]),
      tool("scope","Start a reversible subtask branch by saving the parent transcript. Return restores the parent and archives the branch trace. Parent context remains in the active prompt while exploring; branches are not isolated prompts. Promote only independently verified memory_updates. Actions: branch, return.",
           {"action":{"type":"string","enum":["branch","return"]},"goal_or_summary":{"type":"string","minLength":1,"maxLength":4000},
            "memory_updates":{"type":"object","maxProperties":16,"additionalProperties":{"type":"string","maxLength":4000}}},["action","goal_or_summary"]),
      tool("history","Search archived turns or recall an exact block by ID. Large exact blocks may be offloaded to ctx_artifact_N; use python_repl to inspect them.",
           {"action":{"type":"string","enum":["search","recall"]},"query_or_block_id":{"type":"string","maxLength":1024}},
           ["action","query_or_block_id"]),
      tool("python_repl","Run bounded Python in a constrained local subprocess over archived ctx_artifact_N variables. Use llm_query(prompt) for bounded recursive model calls and mcp[\"server\"][\"tool\"](...) for approved MCP calls. No imports, shell, filesystem or direct network.",
           {"code":{"type":"string","maxLength":12000}},["code"]),
      tool("mcp_tools","List schemas for one connected MCP server, or call one tool through existing server-trust, tool-rule, action-permission and approval checks.",
           {"action":{"type":"string","enum":["list","call"]},"server":{"type":"string","maxLength":64},
            "tool":{"type":"string","maxLength":128},"args":{"type":"object","maxProperties":128}},["action","server"])
    ]


class LocalToolExecutor:
    def __init__(self, store: SessionStore, session: str):
        self.store, self.session = store, session
        self._variables: dict[str, object] = {**store.load_repl_variables(session), **store.artifacts(session)}

    def execute(self, name: str, args: dict, messages: list[dict] | None = None,
                mcp_router: Callable[[str, str, str, dict], object] | None = None,
                mcp_call: Callable[[str, str, dict], dict] | None = None,
                llm_query: Callable[[str], str] | None = None,
                mcp_servers: list[str] | None = None) -> dict:
        if name == "core_memory":
            return self.store.memory_edit(self.session, args["action"], args["block"],
                                          args.get("old_text", ""), args.get("new_text", ""))
        if name == "scope":
            if args["action"] == "branch":
                return self.store.branch(self.session, messages or [], args["goal_or_summary"])
            if args["action"] == "return":
                trace = self.store.branch_trace(self.session, messages or [])
                return self.store.return_branch(self.session, args["goal_or_summary"], args.get("memory_updates"), trace)
            raise SessionError("scope action must be branch or return")
        if name == "history":
            if args["action"] == "search":
                return {"results": self.store.search(self.session, args["query_or_block_id"])}
            if args["action"] == "recall":
                raw = self.store.recall(self.session, args["query_or_block_id"])
                try:
                    filtered, meta = self.store.ingest(self.session, "history", raw)
                except Exception as exc:
                    limit = 12000
                    filtered = raw[:limit]
                    truncated = len(raw) > limit
                    filtered += "\n[history artifact could not be stored; exact block remains in SQLite]"
                    meta = {"offloaded": False, "archive_error": f"{type(exc).__name__}: {exc}",
                            "truncated": truncated}
                if meta.get("variable_name"):
                    self._variables[meta["variable_name"]] = raw
                return {"messages": filtered, "ingestion": meta}
            raise SessionError("history action must be search or recall")
        if name == "python_repl":
            result = run_repl(args["code"], self._variables, llm_query=llm_query,
                              mcp_call=mcp_call, mcp_servers=mcp_servers)
            self._variables.update(result.get("variables") or {})
            self.store.save_repl_variables(self.session, self._variables)
            return {"result": result.get("result"), "variables": sorted(self._variables),
                    "mcp_calls": result.get("mcp_calls", 0),
                    "llm_query_calls": result.get("llm_query_calls", 0),
                    "isolation": result.get("isolation")}
        if name == "mcp_tools":
            if args["action"] == "list":
                if not mcp_router:
                    raise SessionError("MCP router is unavailable")
                return {"server": args["server"], "tools": mcp_router("list", args["server"], "", {})}
            if args["action"] == "call":
                if not mcp_router or not args.get("tool") or not isinstance(args.get("args", {}), dict):
                    raise SessionError("MCP router is unavailable or call arguments are invalid")
                raw = str(mcp_router("call", args["server"], args["tool"], args.get("args", {})))
                filtered, meta = self.store.ingest(self.session, args["server"], raw)
                if meta.get("variable_name"):
                    self._variables[meta["variable_name"]] = raw
                return {"result": filtered, "ingestion": meta}
            raise SessionError("mcp_tools action must be list or call")
        raise SessionError(f"unknown local tool {name!r}")
