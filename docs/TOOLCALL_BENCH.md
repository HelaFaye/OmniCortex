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
  - the case files' SHA-256;
  - the endpoint's host and model;
  - temperature, max tokens and seed;
  - any overrides of runs or turns.

  A different identity is refused, so results of different settings never mix.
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
