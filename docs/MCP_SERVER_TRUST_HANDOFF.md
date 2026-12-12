# MCP server trust — engineering handoff

**Date:** 2026-12-11  
**PR:** [#46](https://github.com/HelaFaye/OmniCortex/pull/46)  
**Branch:** `feat/mcp-server-trust`  
**Base:** `fix/mcp-session-recovery` from PR #44  
**Base commit:** `b14af9c400b7414cf86005cd28fe59001d411fdd`  
**Implementation head before this documentation update:** `7ca7a372b35d16f0fb80f5e2269cece94687debc`

## Goal

Treat MCP server metadata as untrusted until an operator reviews the server. A server cannot
self-authorize through `readOnlyHint`, `autoApprove` or an annotation-based tool category.
Keep trust separate from disabled state, tool rules and action permissions.

## Trust semantics

- `unknown` is the default for newly configured and legacy servers. Server annotations and
  `autoApprove` are ignored. The call asks unless an explicit matching operator tool rule allows it.
- `trusted` allows the existing annotation/tool-rule/`autoApprove` flow, but every call still
  passes `permissions.check_call()` and deny rules remain authoritative.
- `untrusted` ignores annotations, `autoApprove` and standing allow rules. Every call requires
  one-time approval. The approval endpoint rejects `always`, `tool` and `args` remembered grants;
  `deny` is still allowed. Explicit deny rules and action-permission denials remain effective.
- Missing/invalid trust values resolve to `unknown`.
- Disabled remains a separate setting and disables exposure/connection.
- Plugin-provided MCP transports remain plugin-managed. Any plugin-supplied trust field is
  discarded; only a trust-only `mcp.json` entry overlays operator trust without replacing the
  plugin command/URL. The regression fixture attempts plugin self-promotion to `trusted` and
  verifies it remains `unknown` until the operator writes the override.

## Implementation

- `scripts/mcp_client.py`: trust validation/default, public/status metadata, trusted-only
  `auto_approved()`, suppression of auto-probe for non-trusted servers, and trust-only plugin
  overrides.
- `viz/studio.py`: original `tool_rules.py` and `permissions.py` remain in the call path;
  untrusted allow decisions become one-time asks, unreviewed servers ignore server metadata,
  and standing grants are refused for untrusted pending calls. The approval endpoint rechecks
  the live trust setting so a downgrade while a card is open blocks standing grants.
- `viz/settings_page.py`: trust selector for configured connectors and inline trust selector
  for plugin-provided connectors.
- `viz/studio_page.py`: untrusted approval cards expose one-time allow/deny plus optional
  permanent deny, but no standing allow control.
- `tests/test_connectors.py`, `tests/test_studio.py`: cover defaults, validation, plugin
  self-promotion/overrides, autoApprove gating, one-time approval, no standing allow, deny
  precedence, trust downgrade during a pending approval and read-only permission handling.

## Verification

Run:

```bash
python -m pytest -q tests/test_connectors.py tests/test_studio.py
python -m pytest -q tests
```

Exact-head workflow [48918389498](https://github.com/HelaFaye/OmniCortex/actions/runs/48918389498)
is running on head `7ca7a372b35d16f0fb80f5e2269cece94687debc`; pytest and Browser UI are still
in progress while the native installers, Kivy and Godot jobs have passed. The llama.cpp
integration is also still running; the optional pinned mx CPU snapshot lane is skipped by
workflow configuration. The authoring container could not reach GitHub and did not have the
optional `mcp` dependency installed; no local test pass is claimed.

## Known limits

- `trusted` is an operator choice, not a cryptographic attestation or proof the remote server
  is safe. Review the server command, URL, implementation and credentials before trusting it.
- Untrusted one-time approvals still rely on the human understanding the tool name, arguments
  and external effects displayed by Studio.
- Trust does not replace the action-level permission policy, does not enable retries, and does
  not grant access to disabled connectors.
- A trust-only plugin override is stored in `mcp.json`; deleting that override returns the plugin
  server to `unknown` on the next load.

## Next steps

1. Verify the current PR head with pytest and Browser UI; inspect the exact logs for the new
   tests and the trust selectors.
2. Add a small browser UI assertion for changing plugin trust if the existing browser fixture
   can expose a deterministic fake plugin connector without live external dependencies.
3. Once PR #44 is merged, retarget this PR to `main`, rerun checks, and merge only when all
   required checks are green.
