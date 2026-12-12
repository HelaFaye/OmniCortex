# Searchable chat history — engineering handoff

**Date:** 2026-12-11  
**Branch:** `feat/chat-history-search`  
**PR:** [#45](https://github.com/HelaFaye/OmniCortex/pull/45)  
**Branch:** `feat/chat-history-search`  
**PR base:** `fix/mcp-session-recovery` (PR #44; currently `b14af9c400b7414cf86005cd28fe59001d411fdd`)  
**Initial fork point:** `2c99af9a965aa69c3cae73530e7bc6b7fe367c15` (then-current PR #44 branch head)  
**Latest code commit:** `cb3f0574cdf294689cd96f08c20ffe8993737628`

## Goal

Add searchable conversation history without replacing Studio's existing per-chat JSON
records or its document RAG system. This branch is stacked on the MCP resilience branch
so it should be reviewed/merged after PR #44, or retargeted to `main` once #44 is merged.

## Implementation

- `scripts/chat_search.py` owns the derived FTS5 index.
  - Source files are `<chats_dir>/<chat-id>.json`; they remain authoritative.
  - SQLite index is `.search-index.sqlite3`; a per-install random HMAC key is `.search-key`.
  - Index rows contain HMAC-SHA256 token hashes, chat id, message index and role. Raw
    message bodies and titles are not copied into SQLite.
  - Only title and visible user/assistant text are indexed. `think`, tool messages,
    sources/check metadata, image URLs and inline base64 data are excluded.
  - Before querying, the index reconciles new/changed/deleted JSON files by filename,
    mtime and size. `rebuild_index()` reconstructs it from the source JSON.
  - All query terms must match one message. Results are hydrated from the source JSON
    and include short snippets; a final HMAC check rejects stale hits if a source file
    changed between index sync and hydration.
- `viz/studio.py` exposes `GET /api/chats/search?q=...`.
- `viz/studio_page.py` adds a Chats sidebar search field; selecting a result loads the
  original chat and scrolls to the matching message when the result is a message hit.
- `tests/test_chat_search.py` checks search scope, no plaintext bodies in the SQLite file,
  single-message AND matching, source update/deletion reconciliation and full rebuild.
- `tests/test_studio.py` covers the HTTP endpoint alongside the existing chat round-trip.

## Browser UI correction

The first Playwright run caught a chat-list event-binding bug: `$('#chats .m')` returns a single element, but the handler called `.forEach()` on it. The handler now uses `$('#chats .m')` so all matching saved-chat rows are bound. The message-scroll target likewise uses `$('#log .msg')` before indexing by the saved message index. This correction is committed in `cb3f0574cdf294689cd96f08c20ffe8993737628`.

## Verification

Run:

```bash
python -m pytest -q tests/test_chat_search.py tests/test_studio.py
python -m pytest -q tests
```

Exact-head workflow [48918355009](https://github.com/HelaFaye/OmniCortex/actions/runs/48918355009) passed on `bdd17163072d21b429caf2ce2256b68b000a26c8`: pytest, Browser UI, Kivy, Godot, llama.cpp integration and the Linux x86-64, Windows x64 and macOS ARM64 installer jobs all succeeded. The optional pinned mx CPU slot-snapshot lane was skipped; no MI50/GPU qualification is implied. The authoring container could not reach GitHub and no local pytest result is claimed. PR #45 is open against the MCP resilience branch; merge PR #44 first, then retarget #45 to `main` and rerun the workflow.

## Limitations and follow-up

- No FTS5 support is provided when the system SQLite lacks FTS5; search returns a clear
  availability error instead of falling back to an unbounded scan.
- Matching is AND across one message, not across an entire conversation. This is
  intentional for precision; query relaxation/OR can be evaluated later.
- The feature is currently user-facing only. It does not inject previous conversations
  into prompts or expose them as an internal model tool.
- HMAC token indexing avoids storing the original terms in SQLite, but it is not
  encryption or a security boundary. The `.search-key` and source JSON still require
  filesystem protection; same-user access can access both.
- Incremental consistency uses file mtime_ns and size. A rare same-size write with a
  colliding timestamp may be missed until `rebuild_index()` is used.
- The current search index ignores multimodal image content and all tool outputs.

## Next steps

1. Merge PR #44 first, then retarget PR #45 to `main` and rerun all exact-head checks.
2. Confirm API access remains aligned with the existing `/api/chats` role/paired-device policy.
3. After merge, consider an optional internal `search_chats` model tool only if permission checks, provenance and a separate behavior benchmark are specified.
4. Keep this separate from document RAG; do not automatically inject retrieved history or treat recalled claims as verified current facts.
