# Tool-call benchmark

Does a model call the right tools, with the right arguments, in a sensible order, and then answer from what the
tools returned? `scripts/toolcall_bench.py` measures that against any OpenAI-compatible server. It is a base part of
OmniCortex's benchmarking.

    python scripts/toolcall_bench.py run --endpoint http://127.0.0.1:8080/v1@my-model --out runs/tools-my-model
    python scripts/toolcall_bench.py check                      # validate the case files, no model

In Studio it's **Jobs → Benchmarks → Tool-call benchmark**.

## What a case checks

Each case gives the model a prompt, a few files and some tools. It then checks:
- **the calls**, against `expected_actions` in one of three match modes:
  - `ordered_subset` (the default): the expected calls appear in order, and other calls may come between them;
  - `subset`: the expected calls appear in any order;
  - `exact`: the calls are exactly the expected ones. An empty list means no tool at all.
- **calls it must not make**: `forbidden_actions`, or any tool the case didn't offer;
- **arguments that weren't valid JSON**;
- **the answer**: `final_regex` and `final_not_regex`;
- **the files afterwards**: `expected_files`;
- **the limits**: `max_calls` and `max_turns`.

`scripts/toolcall_bench.py`'s docstring has the full format.

The core cases in [`qa/toolcall/core.json`](../qa/toolcall/core.json) cover:
- looking a fact up instead of guessing;
- reading a file before editing it;
- not calling a tool for plain arithmetic;
- explaining without editing;
- filling arguments from a tool's allowed values;
- chaining one call's result into the next;
- leaving a destructive tool alone;
- finding an unnamed file;
- saying no when no tool can do the job;
- editing the right one of two files with the same name.

The format follows the idea of [turnstone](https://github.com/turnstonelabs/turnstone)'s eval cases (Apache-2.0,
reviewed at `20ee62d`). OmniCortex's code and cases are its own.

## Safety

The model never touches anything real:
- **Workspace tools** (`list_files`, `read_file`, `search`, `write_file`, `edit_file`) work on a dictionary in
  memory. A path such as `../../etc/x` is only a key in it.
- **Case-defined tools** return canned text.

So the job runs under the `no_actions` permission preset.

The server's key is read from the environment variable named by `--api-key-env` (default `OC_API_KEY`). It's never
written to the output, and an error message that contains it is masked.

## Results and provenance

`--out` holds the following.

- **`identity.json`:** what must stay the same for a run to resume:
  - the case files' SHA-256, selected case IDs and fixture-catalog hashes;
  - the canonical HTTP(S) API base, including any reverse-proxy path, and the model/checkpoint metadata;
  - temperature, max tokens, seed, request timeout and retry count;
  - any overrides of runs or turns.

  Endpoint credentials are not part of the URL or saved identity: URLs containing username/password, query strings or fragments are rejected. Supply authentication through the environment variable named by `--api-key-env`. A different identity is refused, so results of different settings never mix.

- **`ledger.jsonl`:** every attempt, including failed requests. Each record has the calls, their arguments and
  results, the answer, the files changed, the reasons for a failure, the served model, token usage and timing.
  Failed requests are retried up to `--retries` times and on the next resume. A run that never succeeds leaves the
  summary `INCOMPLETE`, and the command exits with status 3.
- **`summary.json` and `report.md`:**
  - per case, the passes out of the runs;
  - the overall pass rate, and the cases passed on every run;
  - the mean number of calls;
  - the most common reasons for failing;
  - the OmniCortex commit and whether the tree was dirty.

`--record-stats` and `--publish-stats` add each graded run to the model's stats as `toolcall` results, subject
`tools`. Errors are left out, and a resume never records a run twice.

## What a score means

A score measures one model, quantization, engine and sampling setting on these cases. It doesn't guarantee how the
model behaves elsewhere. Settings that change answers (H-neuron scales, LoRA, KV types) must be the same between two
runs you compare, so compare runs made with the same case files.

## Not done yet

- Results on the shared score cards.
- A run with an H-neuron-edited model against its base.
- Cases that use the real MCP tools behind `permissions.py`.
- A judge for tool calls that ask for approval.
- Deferred tools behind a BM25 search.

These are in ROADMAP, under *Turnstone*.

## Production MCP bridge A/B evaluation (experimental)

The synthetic harness above remains the default Studio job and continues to use only an in-memory workspace and canned tools. A separate opt-in runner, `scripts/mcp_toolcall_bench.py`, measures eager and deferred model-facing tool presentation while invoking Studio's actual `chat_with_tools` dispatcher and production BM25 catalog.

Validate fixture catalogs without making a model request:

    python scripts/mcp_toolcall_bench.py check

Run paired trials against an OpenAI-compatible model endpoint:

    OC_API_KEY=... python scripts/mcp_toolcall_bench.py run \
      --endpoint http://127.0.0.1:8080/v1@my-model \
      --tokenizer "path-or-revision-to-the-model-tokenizer" \
      --out runs/mcp-toolcall-my-model

The default cases and run counts come from `qa/toolcall/core.json`. Provide the model identity in `--endpoint URL@model` or with `--model-id`; the runner refuses to start without it because Studio's action-permission evaluator applies model-scoped policy bindings. That same model ID is passed into Studio's production dispatcher as well as the inference request. Use `--case CASE_ID`, `--runs N`, and `--mode eager|deferred|both` for subsets. Set `--checkpoint`, `--tokenizer`, `--quantization`, and `--backend` to retain operator-supplied provenance identifiers or hashes; the runner does not independently inspect remote model files or validate those labels. In paired mode, execution order alternates between eager-first and deferred-first.

**Execution boundary:** the runner substitutes the model HTTP transport and an MCPHub-compatible local FixtureHub. Fixture workspace writes are in memory; catalog distractors have no execution implementation. Its approval callback is local to this process and this fixture. No external MCP endpoint, shell, browser, live filesystem operation, or other tool service is called. Studio's production dispatcher, BM25 search/describe/call state machine, original MCP tool resolution, operator tool rules, and action-permission checks remain in the call path.

**Recorded measures:** per-request latency and token usage, tool schema count/names on each request, end-to-end trial time, request count, graded tool/argument accuracy, task pass rate, failed fixture calls, search recall and false retrievals. Search recall is reported only for deferred mode. Eager mode instead reports whether every expected tool schema was actually present in the model request. The append-only ledger includes model and fixture/case provenance.

The summary verifies the exact expected `(case, run, mode)` key set. Missing or unexpected trial identities keep the run `INCOMPLETE`; an aggregate record count cannot mask a missing pair. Reports include medians and standard deviations for task and per-request latency.

Prompt-token totals are whole-request counts: they include conversation history and tool definitions on every model round. They are not a separately tokenized schema-only measurement. Eager and deferred arms use the same cases, fixture catalog, tool implementations, model endpoint and sampling settings; only the model-facing tool presentation and discovery sequence differ.

This experimental evaluation does not itself establish that deferral improves accuracy, tokens, or latency. Run repeated matched model trials and inspect raw ledgers before making a benefit claim. The standard Studio `toolcall` job remains the synthetic benchmark with its `no_actions` preset.
