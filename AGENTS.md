# Agent Instructions

## Working method
- Read this file, the README, contribution/build instructions, and relevant source before editing. Trace the actual call path and data flow; do not infer behavior from filenames or old notes alone.
- Check the current branch, worktree status, diff, remotes, and submodules before changing anything. Preserve existing user edits and uncommitted work; never reset, clean, force-push, or overwrite it to make a task easier.
- Make small, reviewable changes. Prefer short sequential shell commands whose failures remain visible; do not use `set -e`, `exec`, or `exit` to bundle multi-step work.
- Distinguish implemented behavior from plans, guesses, and unverified device behavior.

## Plans, progress, and handoffs
- For substantial or multi-step work, keep the repository's plan, progress log, and engineering handoff current. Read them before work, update them as decisions or evidence change, and update relevant documents at the end of each work session.
- Record what changed, why, exact verification performed (commands and CI run links when available), results, remaining gaps, and next actionable steps. Do not mark work complete merely because code was written.
- Reuse the existing documentation structure. Create a new plan/progress/handoff document only when the work warrants a durable record; avoid duplicate or stale status documents.

## Verification and claims
- Before claiming success, inspect the diff and run the narrowest relevant tests, then broader build/integration checks affected by the change. Check formatting, generated outputs, and CI results where applicable.
- Add deterministic regression tests for bugs. Prefer fixtures and mocks; do not turn a test into a destructive or live-device operation.
- State exactly what passed, what failed, what was skipped, and what remains unverified. A host test, mock, or emulator result is not proof of physical-device behavior.

## Automation and upstream work
- Put repeatable, deterministic checks in CI when practical, extending existing workflows rather than adding redundant jobs.
- When a change fixes an upstream defect, inspect the current upstream implementation and contribution rules. Keep local changes separable, preserve attribution and license notices, and send a focused upstream fix or backport when useful. Do not blindly merge upstream or overwrite project-specific work.

## Project-specific guidance
OmniCortex is a cross-platform LLM research/workbench project spanning model analysis, activation tooling, LoRA/GGUF export, serving, routing, and repeatable hardware benchmarks.

- Read `docs/ROADMAP.md`, `docs/STATUS.md`, relevant architecture docs, and the active benchmark/handoff record before changing scope. Keep roadmap, status/progress, and engineer handoff aligned; update them at the end of each work turn when work advances.
- Preserve benchmark provenance: exact model/checkpoint hash, tokenizer, quantization, context length, prompt set, backend, runtime/build commit, hardware, environment, flags, warm-up, preload, and per-run measurements. Distinguish cold start, preload, prompt processing, and generation.
- For resumable benchmarks, resume from an exact session snapshot and verify its identity before continuing. Retain every preload record; account for preload cost only once, and report the weighted aggregate using the actual measured denominators rather than treating each resumed segment as a fresh preload. Make this visible in the report.
- CI benchmark jobs should repeat/resume until each requested bench is complete, upload durable session/results artifacts, and make incomplete/failed runs explicit. Never mark a partial bench complete or silently discard failed attempts. Keep a lightweight CI regression lane distinct from long hardware performance runs.
- Use CPU or mock backends for deterministic correctness tests, then verify GPU-specific behavior on the actual supported backend and hardware. Do not claim MI50/gfx906 support from build success alone; consult `docs/COMPATIBILITY.md` and hardware-specific status.
- Compare A/B performance with controlled order, fresh processes, repeated trials, recorded effective settings, and spread/noise. A microbenchmark win is not a model-level win until verified on the whole workload. Preserve answer/output fidelity when evaluating performance flags.

## Regular upstream and dependency review

This repository integrates upstream model tooling and serving/analysis projects, including llama.cpp and H-Neurons-derived methods.
- At the start of work touching an integration, check the authoritative upstream repository, supported development branch, recent commits, tags/releases, changelog, and relevant security advisories.
- While the integration remains active, repeat this review at least monthly and before releases or major integration milestones. Record the review date, exact upstream refs/versions, relevant changes, and whether each was adopted, deferred, or rejected with a reason.
- Check for upstream fixes to known local issues, API/ABI changes, compatibility breaks, and security fixes. Do not assume a locally pinned version is current merely because it builds.
- Compare changes before adopting them. Prefer narrow, reproducible updates or backports over blind merges. Preserve local modifications, patch provenance, hashes, attribution, and license notices.
- Run the upstream component's applicable tests and this repository's integration tests after updates. Keep version pins when a newer revision is not yet validated, and explain why.
- Contribute generally useful fixes to the project that owns the defect when appropriate; link the upstream issue, PR, or commit in the local progress/handoff record.
