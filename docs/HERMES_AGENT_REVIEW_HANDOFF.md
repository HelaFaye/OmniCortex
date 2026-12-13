# Hermes Agent review — consolidated engineering handoff

**Date:** 2026-12-13  
**Repository:** [HelaFaye/OmniCortex](https://github.com/HelaFaye/OmniCortex)  
**Current `main`:** `5b88eb652b23a78f3b5edd0f52dad953df2106b3`  
**Replacement discovery branch:** `feat/mcp-tool-discovery-rebased` at `7adba1b31070db8c4ff25db18723445f3b0c7e1c` (PR [#49](https://github.com/HelaFaye/OmniCortex/pull/49))  
**Worktree:** no local OmniCortex checkout is mounted in this authoring environment; repository refs and GitHub Actions are the evidence source for the changes made here.

## Executive result

Hermes Agent is not being adopted as OmniCortex's runtime. Useful mechanisms were implemented selectively in native OmniCortex code: MCP session recovery/no-blind-retry, searchable conversation history, operator-controlled MCP server trust, and progressive BM25 tool discovery. No Hermes source code was copied.

The root `AGENTS.md` was read on current `main`. It defines the durable MCP security boundary: remote annotations and `autoApprove` are not trusted unless the operator explicitly trusts the server; plugin-supplied trust cannot grant authority; untrusted servers require one-time approval; explicit denies and action-level permissions remain authoritative.

## Merged work

| PR | Result | Exact-head evidence and boundaries |
|---|---|---|
| [#44](https://github.com/HelaFaye/OmniCortex/pull/44) — MCP recovery | Merged at `5635f2fd69bb5d8620bbf44a751c3b94fed1ee3f`. | Workflow [48916281481](https://github.com/HelaFaye/OmniCortex/actions/runs/48916281481) passed; optional pinned mx CPU snapshot skipped. |
| [#45](https://github.com/HelaFaye/OmniCortex/pull/45) — conversation search | Merged at `8f7a8bf4c56e5331293724db420490638d5df2da`. | Workflow [48919270539](https://github.com/HelaFaye/OmniCortex/actions/runs/48919270539) passed; optional pinned mx CPU snapshot skipped. |
| [#48](https://github.com/HelaFaye/OmniCortex/pull/48) — operator-controlled MCP trust | Merged at `57613672862e54e4633d3c8f71d419bb4c6018cf`. | Workflow [48943639693](https://github.com/HelaFaye/OmniCortex/actions/runs/48943639693) passed on its exact head; optional pinned mx CPU snapshot skipped. |
| [#49](https://github.com/HelaFaye/OmniCortex/pull/49) — deferred MCP discovery | Merged at `6b12b823089ee93803f5a78227c2f16e9a293686`. | Exact-head workflow [49001985959](https://github.com/HelaFaye/OmniCortex/actions/runs/49001985959) passed all eight required jobs. **No independent reviewer approval was obtained**; it was merged under the user's explicit instruction after a focused review request was posted in [the PR discussion](https://github.com/HelaFaye/OmniCortex/pull/49#issuecomment-7669217744). |
| [#50](https://github.com/HelaFaye/OmniCortex/pull/50) — production MCP eager/deferred benchmark | Merged at `59779ec584ef2ac481dc3e7530e8e28227dfd63b`. | Final PR-head workflow [49089170599](https://github.com/HelaFaye/OmniCortex/actions/runs/49089170599) passed all eight required jobs. The benchmark is implemented, but no model A/B trials or performance benefit have been measured. |
| [#43](https://github.com/HelaFaye/OmniCortex/pull/43) — ROCm prefix discovery | Merged at `7418c1d1bd880e0e069f3d8f713db6945d09025d`. | Exact-head workflow [49090261202](https://github.com/HelaFaye/OmniCortex/actions/runs/49090261202) passed all eight required jobs. Tests validate explicit prefix/PATH precedence with fixtures; there is no physical KFD/HIP/MI50 qualification. |
| [#42](https://github.com/HelaFaye/OmniCortex/pull/42) — LittleBit Qwen3 Q6_K GGUF import | Merged at `8c56762850a2718e3d312c921f5616924882f9ce`. | Exact-head workflow [49090973419](https://github.com/HelaFaye/OmniCortex/actions/runs/49090973419) passed all eight required jobs, including real CPU inspection, import of all 311 tensors, BF16 safetensors export/reload and finite-logit forward pass. No LittleBit training or model-quality claim. |
| [#41](https://github.com/HelaFaye/OmniCortex/pull/41) — emotion registry and mapping schema | Merged at `5b88eb652b23a78f3b5edd0f52dad953df2106b3`. | Final combined #41/#42 head workflow [49091833704](https://github.com/HelaFaye/OmniCortex/actions/runs/49091833704) passed all eight required jobs, including the Qwen3 CPU emotion-builder smoke and full pytest. The seed registry is provisional; the synthetic corpus does not prove psychological validity or cross-model semantic equivalence. |

PR #40 is closed unmerged as superseded by #50. PRs #46 and #47 are also closed unmerged as superseded. The optional pinned mx CPU snapshot was skipped in each of the five newly merged PR workflows above. No MI50/gfx906, physical ROCm/KFD, ARM-board or accelerator performance qualification is implied.

## Merge batch final state

The final GitHub state check found no open PRs. `main` is `5b88eb652b23a78f3b5edd0f52dad953df2106b3`. The PR-head CI checks listed above passed; post-merge `main` workflows [49092520922](https://github.com/HelaFaye/OmniCortex/actions/runs/49092520922) and [49092520899](https://github.com/HelaFaye/OmniCortex/actions/runs/49092520899) were still running at the time this handoff was refreshed. The latter is the separate Android workflow.

## Deferred discovery design and security

- `scripts/mcp_tool_search.py` builds an in-memory BM25 catalog from connected MCP tool definitions. It indexes server prefix, function name, description and top-level argument names, using ASCII tokenization and lightweight English stemming.
- At 16 or more connected tools, Studio presents `oc_tool_search`, `oc_tool_describe` and `oc_tool_call` rather than all complete schemas. Search results contain names/descriptions; one exact schema is returned after describe.
- The protocol is staged across model-visible tool results: search must return before describe; describe must return before call. A same-batch chained describe/call is rejected. Direct calls to hidden underlying tools are rejected while deferral is active.
- The exact original MCP server/tool identity and nested arguments are resolved before authorization. The bridge function name is never used as the authorization identity.
- Server annotations and `autoApprove` are used only when the operator-trust state is `trusted`. Unknown servers do not gain authority from declarations; untrusted servers require one-time approval and ignore standing allows. Deny rules and `permissions.py` action checks remain authoritative. Plugin-provided trust does not grant trust.

## Benchmark review: PR #40 is not yet a model comparison

The current `scripts/toolcall_bench.py` is intentionally a deterministic synthetic harness:
- It sends case-provided workspace tools and canned stub tools directly to an OpenAI-compatible endpoint.
- The workspace is an in-memory dictionary; tool results are simulated in the benchmark process. It does not invoke `MCPHub`, Studio's production `chat_with_tools` dispatcher, or the BM25 search/describe/call bridge.
- It aggregates endpoint usage counters in each attempt record and records whole-attempt elapsed time, but does not retain per-request latency or summarize token/latency statistics as a paired comparison.
- The eleven core cases and seven tests validate the harness and grader. No real-model score or eager-versus-deferred comparison is recorded.

Keep this safe synthetic benchmark intact. A separate evaluation path should invoke Studio's real `chat_with_tools` and `mcp_tool_search` code with a controlled local fixture MCP server whose tools have only in-memory effects. The eager and deferred arms must use the same fixture catalog, tool implementations, trust/permission policy, model, prompt cases, sampling settings and backend. The fixture's trust/approval setup must be explicit and local to that harness; no live external MCP service should be called.

Record, per paired trial:
- exact argument match; task success; unneeded/false tool calls and failed discovery;
- deferred search recall separately from eager expected-schema availability;
- prompt, completion and total token counts for every model request and whole task;
- per-request and end-to-end latency, tool round count and repeated-run spread;
- model/checkpoint ID or hash, tokenizer ID/revision/hash, quantization, credential-free API base path, endpoint/backend build, case/catalog hashes, sampling parameters, timeout/retries, warm-up/order and repository commit.

Do not infer benefit from a microbenchmark or a synthetic BM25 fixture. The deferred arm must use the production catalog and production Studio dispatcher.



## Production deferred-discovery benchmark

The original #40 benchmark uses only simulated in-memory workspace/canned tools and does not exercise the production MCP dispatcher. The replacement branch `feat/mcp-toolcall-bench-production` preserves that harness, and adds an opt-in paired evaluation path that calls Studio's actual `chat_with_tools` and BM25 search/describe/call bridge using a controlled in-memory MCPHub-compatible fixture. The model HTTP endpoint is the only external connection. It records per-request latency/token usage, schema counts, end-to-end task time, call/argument grading, task pass rate, expected-tool retrieval and false retrievals. The fixture tests include a write action routed through actual permissions and a fixture-only approval callback.

No model trials have run yet; the measured effect remains unknown. The runner measures the Studio dispatcher/catalog path but does not test MCP network transports or live external servers. The synthetic `toolcall` Studio job remains unchanged with `no_actions`.

## What is not claimed

- No measured model-accuracy, task-success, token or latency benefit from deferred MCP discovery.
- No MI50/gfx906, ROCm/HIP hardware or physical accelerator qualification. Optional pinned mx CPU snapshot lanes were skipped.
- No automatic conversation-memory injection; searchable history remains user-facing.
- No proactive MCP idle heartbeat, OAuth refresh or guaranteed rollback for remote operations after dispatch.

## Ordered next steps

1. Run repeated matched eager/deferred trials against a pinned local model and runtime using the merged production benchmark. Preserve raw ledgers, model/checkpoint/tokenizer hashes, endpoint/backend provenance, sampling settings, run order and per-request measurements. No model benefit is established until this evaluation is complete.
2. Validate the Qwen3 Q6_K importer beyond the current CPU smoke: tokenizer parity, greedy token-ID parity and next-token distribution checks. Run a small LittleBit training smoke only on a supported BF16-capable device, with pinned source and training provenance. MI50/gfx906 remains blocked by the upstream BF16 trainer constraint.
3. Keep the emotion registry provisional until evidence-backed mappings have been independently reviewed and model/vector/dataset provenance are comparable. Do not treat the seed vocabulary as a scientific ontology.
4. Qualify ROCm prefix discovery on actual supported hardware separately: KFD/device-node access, HIP execution, backend-op parity and workload-level performance are not proven by fixture tests or hosted CPU CI.
5. Reconcile the post-merge `main` and Android workflow results in STATUS once their exact-main runs complete.

## Current merge state

Current `main`: `5b88eb652b23a78f3b5edd0f52dad953df2106b3`. No open pull requests remained at the final GitHub state check. PRs #41, #42, #43, #49 and #50 are merged. PR #40 is closed unmerged as superseded by #50; PRs #46 and #47 are closed unmerged as superseded. The #49 merge was made under the explicit owner instruction without independent reviewer approval. No force-push was used. The current authoring environment has no local OmniCortex checkout mounted; GitHub refs and Actions provide the evidence recorded here.
