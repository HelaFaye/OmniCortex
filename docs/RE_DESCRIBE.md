# Describing a program from its build: a local model with REA

Can a local model explain how a complex program works, given only what a reverse-engineering tool finds in the
program's build? `scripts/re_describe.py` measures it, and the `re-describe` CI job
(`.github/workflows/re-describe.yml`) runs it every Monday, on demand, and on pull requests that change it.

## Why the target must be newer than the model

A model may already know a famous program from its training data, and then a right answer proves nothing about
the analysis. So:
- the target is an open-source program **created after the model was released**;
- the CI job reads the target's creation date from GitHub and stops if it isn't later than the model's release
  date (which is in the questions file);
- every question is also asked **without** the evidence, as a control. For a program the model can't know, the
  control should decline or guess wrong, and the difference between the two runs is what the evidence taught it.

## How it works

1. **Fetch and build.** The target at a pinned commit, built with its own build. The build sees no token.
2. **Resolve experiment inputs.** Each run resolves the Hugging Face model repository to a commit SHA and the latest llama.cpp release tag. It records the exact model revision and file SHA-256, llama.cpp tag and source commit, `llama-server` version and binary SHA-256, REA package version, target commit, runner platform and server configuration. The provenance is embedded in `re-describe.json`/`.md` and uploaded as `runs/provenance.json`.
3. **Analyse.** [REA](https://github.com/morluto/rea) (`rea analyze-javascript-application`) analyses the
   build statically: it doesn't run it. Its static JavaScript analysis needs no Ghidra, IDA or Hopper, which suits a
   CI runner. Its native-binary analysis does need one of them, so it isn't used here yet.
4. **Digest.** `re_describe.py` pages REA's evidence (the module view) into a digest that fits the model's window:
   every file REA found, by folder, with REA's counts.
5. **Ask.** Each question goes to the model twice: with the digest, and without it.
6. **Grade.** Each question lists the facts a right answer contains, as alternative patterns, taken from the
   comments at the top of the target's own source files. The grading rules:
   - **Score:** the share of the facts the answer contains. An answer is **right** only with all of them.
   - **Echoes don't count:** a fact the question itself contains proves nothing, so a question set where every
     alternative of some fact is in the question is refused.
   - **Declined:** an answer that declines and gives no facts. A hedge that still gives facts keeps them.
   - **Made up:** a file name the answer gives that REA didn't find.

## The target and model

| | |
|---|---|
| Target | Strata's app host (`niko1221/strata`, `app/host`, MIT): a React/Vite front end and a Node server of about 150 modules, at commit `8db8753` (2026-11-28) |
| Questions | `qa/re/strata-host.jsonl`: ten questions, each with the source file its facts come from |
| Model | Qwen2.5-1.5B-Instruct (released 2024-09-19), Q4_K_M in CI, served by llama.cpp on the runner's CPU; the exact Hugging Face revision and downloaded-file SHA-256 are recorded per run |
| REA | `rea-agents` 7.0.0 |

## Results

| Run | Model | Evidence | Right with / without | Mean score with / without | Declined with / without | Made-up file names |
|---|---|---|---|---|---|---|
| CI, 2026-12-01 | Q4_K_M | the built front end (347 files) and the server (149) | 1 / 0 of 10 | 0.23 / 0.00 | 2 / 9 | 3 |
| Local trial | Q8_0 | the server only | 2 / 0 of 10 | 0.42 / 0.05 | 2 / 9 | 0 |

**Without the evidence, the model knew nothing about the program**, as expected for a target created after it
was released. With the evidence, it got some of the way:
- **CI:** it got *updates* right (from `app-updater.mjs` and `updates.mjs`), and partly got the tunnel, LAN sharing
  and uploads.
- **Local trial:** it got *web-search* and *telemetry* right.

**Why the two runs differ:**
- **More quantization** in CI (Q4_K_M against Q8_0).
- **A noisier prompt:** the front end's hundreds of hashed bundle names come before the server's files. Since
  2026-12-01, each part gets an equal share of the digest, and fonts, pictures and styles are left out. Even so,
  the model declined the web-search question that it answered in the trial.

A 1.5B model reading file names is near the floor of what this can measure. The score should move with a larger
model, an agent loop that reads REA's deeper views, or both.

### Reproducibility record

The workflow deliberately follows the newest Qwen GGUF repository revision and latest matching llama.cpp release
tag so the scheduled experiment can track upstream changes. Those mutable selectors are resolved before use.
Every run's `provenance.json` records the resolved model repository commit and model-file SHA-256, llama.cpp tag
and checkout commit, `llama-server` version and executable SHA-256, installed REA version, pinned target commit,
target creation date, runner platform and serving parameters. The report embeds this object in both JSON and
Markdown, so two scores can be compared only after their actual model and engine inputs are inspected.

**The local trial in detail:**
- **What it got right:** it named the web-search back ends (DuckDuckGo and Bing) from `web-search-ddg.mjs` and
  `web-search-bing.mjs`.
- **What it missed** (in both runs): some answers were given in `gguf.mjs` and `request-queue.mjs`, yet it said
  the evidence didn't mention a model format or how requests are queued.
- **No file names were made up in the trial.** In CI it made up three.

A 1.5B model reads file names, not behaviour. REA's deeper views (facts, fact groups, module references) carry
more, but a small model can't use them without an agent loop. That loop is the next step: below.

**An earlier version of the grader gave false credit**, and its numbers aren't comparable. Refusals that repeated
words from the question ("monitor", "update") counted as facts, so the control looked as if it got two of ten
right. The two rules above (echoes don't count, refusals are declined) fixed it.

## Next

- **An agent loop:** the model drives REA itself through MCP (Settings → Connectors), asking for the views it
  needs, instead of reading a fixed digest.
- **Native binaries:** a C or Rust target analysed through Ghidra in CI.
- **More and harder questions:** ones whose facts are in function bodies, not file names.
- **Bigger local models:** where the hardware allows, the same job on a larger model, for comparison.
