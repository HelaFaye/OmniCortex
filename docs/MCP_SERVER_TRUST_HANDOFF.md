# MCP server trust — engineering handoff

**Date:** 2026-12-11
**PR:** [#46](https://github.com/HelaFaye/OmniCortex/pull/46)
**Branch:** `feat/mcp-server-trust-rebased` (rebased integration candidate)
**Base:** `main`, including merged PRs #44 and #45
**Base commit:** `8f7a8bf4c56e5331293724db420490638d5df2da`
**Rebased candidate:** exact commit recorded by the integration branch; full exact-head CI pending.
**Source implementation CI:** [workflow 48925415822](https://github.com/HelaFaye/OmniCortex/actions/runs/48925415822) — passed on pre-rebase head `68e770d557e86f9b203d33057ed859d560a071b9`. **Rebased candidate CI:** pending.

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
  discarded; only a trust-only `mcp_servers.json` entry overlays operator trust without replacing the
  plugin command/URL. Overrides match exact original names; a regression fixture ensures a
  `plugin.server` override cannot transfer trust to `plugin_server`.

## Implementation

- `scripts/mcp_client.py`: trust validation/default, public/status metadata, trusted-only
  `auto_approved()`, suppression of auto-probe for non-trusted servers, and exact-original-name
  trust-only plugin overrides. Trust is not matched using `_safe()` normalized function names.
- `viz/studio.py`: original `tool_rules.py` and `permissions.py` remain in the call path;
  untrusted allow decisions become one-time asks, unreviewed servers ignore server metadata,
  and standing grants are refused for untrusted pending calls. The approval endpoint rechecks
  the live trust setting so a downgrade while a card is open blocks standing grants.
- `viz/settings_page.py`: trust selector for configured connectors and inline trust selector
  for plugin-provided connectors. `viz/studio.py` resolves plugin trust overrides by exact
  original server name, not by the normalized MCP function prefix.
- `viz/studio_page.py`: untrusted approval cards expose one-time allow/deny plus optional
  permanent deny, but no standing allow control.
- `tests/test_connectors.py`, `tests/test_studio.py`: cover defaults, validation, plugin
  self-promotion/overrides, autoApprove gating, one-time approval, no standing allow, deny
  precedence, trust downgrade during a pending approval and read-only permission handling.
- `tests/test_transfer_mcp.py`: the connector probe fixture explicitly marks its server
  operator-trusted because that test expects Connector Test to execute its read-only probe.
- `browser_tests/test_studio_forms.py`: verify `autoApprove` is disabled by default, enabled
  only after selecting Trusted, and disabled again for Untrusted/Unreviewed; authentication and
  transport-mode fields remain reversible.

## Verification

Run:

```bash
python -m pytest -q tests/test_connectors.py tests/test_studio.py
python -m pytest -q tests
```

Latest exact-head workflow [48924573114](https://github.com/HelaFaye/OmniCortex/actions/runs/48924573114)
passed on `8bd66961108b944e2825022972cdd6cb93c3301b`:

- pytest: **1,071 passed, 34 skipped, 7 warnings** in 314.09 seconds;
- Browser UI (Playwright), llama.cpp integration, Kivy desktop UI, Godot native UI;
- native client installers for Linux x86-64, macOS ARM64 and Windows x64.

The pinned mx-llama.cpp CPU slot-snapshot job was skipped by workflow configuration. This
run does not qualify MI50/gfx906, HIP, physical hardware, or the skipped GPU-dependent pytest
cases. The authoring container could not reach GitHub and did not have the optional `mcp`
dependency installed; no local pytest pass is claimed.

### Superseded failures and corrections

- Workflow `48918766472`: the pre-existing connector-dialog Playwright test tried to click
  `autoApprove` while trust was still Unreviewed. The UI correctly disables it. The test now
  chooses Trusted explicitly and verifies it is disabled again after downgrade.
- Workflow `48919387459`: the new test used an unsupported Playwright checkbox matcher. It now
  uses the repository's supported `to_be_checked()` / `not_to_be_checked()` assertions.
- Workflow `48919944078`: the plugin self-promotion fixture had already written an operator
  `trusted` override before asserting plugin-only trust. The test now first proves the plugin
  claim alone resolves to Unreviewed, then adds the operator override. The transfer-MCP test
  that expects a probe now explicitly configures its test server as Trusted.
- Workflow `48921399023`: the test asserted a literal `trust` field even though the loader
  intentionally strips plugin-supplied trust. It now checks the effective fail-closed result
  with `trust_level()`.
- Workflow `48922184494`: the plugin regression used `pytest.raises` without importing pytest.
  The missing test import is present in the verified head.

## Known limits

- `trusted` is an operator choice, not a cryptographic attestation or proof the remote server
  is safe. Review the server command, URL, implementation and credentials before trusting it.
- Untrusted one-time approvals still rely on the human understanding the tool name, arguments
  and external effects displayed by Studio.
- Trust does not replace the action-level permission policy, does not enable retries, and does
  not grant access to disabled connectors.
- A trust-only plugin override is stored in `mcp_servers.json`; deleting that override returns the plugin
  server to `unknown` on the next load.

## Worktree and merge state

Changes were committed directly to the GitHub branch through the repository connector. No local
checkout/worktree was available in the authoring environment, so no local `git status`, diff, or
pytest execution is claimed. The GitHub PR diff and exact-head Actions results are the authoritative
state recorded here.

PR #46 is open and mergeable, based on `fix/mcp-session-recovery` at PR #44's verified head.
PR #44 and sibling stacked PR #45 are also open and mergeable. No PR was merged or retargeted in
this work session.

## Next steps

1. Review and merge PR [#44](https://github.com/HelaFaye/OmniCortex/pull/44) first. Its exact-head
   workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481) passed
   on `b14af9c400b7414cf86005cd28fe59001d411fdd`.
2. After #44 merges, retarget sibling PRs [#45](https://github.com/HelaFaye/OmniCortex/pull/45)
   and [#46](https://github.com/HelaFaye/OmniCortex/pull/46) to `main`; rerun required checks on
   each final head before merge. PR #45's exact-head workflow [48919270539](https://github.com/HelaFaye/OmniCortex/actions/runs/48919270539)
   passed on `28c91f4a678c876ed5f8c43fa1f3c4b5dd169b65`.
3. Optionally add a browser test that exercises the inline plugin-trust dropdown with a
   deterministic fake plugin connector. The plugin self-promotion/override behavior is covered
   by pytest, but this specific inline plugin row is not yet driven in Playwright.
4. Keep the pinned mx CPU snapshot/GPU qualification lanes distinct. No MI50/gfx906 qualification
   is established by these results.
