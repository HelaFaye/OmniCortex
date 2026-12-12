# Searchable chat history — engineering handoff

**Date:** 2026-12-11  
**Branch:** `feat/chat-history-search`  
**Base:** PR #44 branch `fix/mcp-session-recovery`  
**Base commit:** `2c99af9a965aa69c3cae73530e7bc6b7fe367c15`  
**Latest code commit before this handoff:** `a7ca7090f208240d9cfd711c23f38fc44a94c9cf`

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

The first Playwright run caught a chat-list event-binding bug: `$('#chats .m')` returns a single element, but the handler called `.forEach()` on it. The handler now uses `$('#chats .m')` so all matching saved-chat rows are bound. This was corrected in the branch before the current exact-head workflow.

## Verification

Run:

```bash
python -m pytest -q tests/test_chat_search.py tests/test_studio.py
python -m pytest -q tests
```

The corrected exact-head workflow is `48918191063` on branch head `cb3f0574cdf294689cd96f08c20ffe8993737628`. The prior Playwright failure was on its parent head and is superseded. The authoring container could not reach GitHub
and no local pytest result is claimed. Open a stacked PR with base
`fix/mcp-session-recovery`; require the normal pytest and Browser UI jobs to pass.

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

1. Review the exact branch head and run the focused/full test jobs.
2. Exercise the UI in Browser UI CI: submit a query, select a result, verify the chat
   opens at the matched message, clear the query and verify normal chat listing.
3. Confirm API access matches existing `/api/chats` role/paired-device policy.
4. After merge, consider an optional internal `search_chats` model tool only if
   permission checks, provenance and a separate behavior benchmark are specified.
5. Keep this separate from document RAG; do not automatically inject retrieved history
   or treat recalled claims as verified current facts.
