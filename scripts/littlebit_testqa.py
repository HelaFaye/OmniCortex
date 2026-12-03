#!/usr/bin/env python3
"""Paired local TestQA evaluation for a reference Transformers model and LittleBit.

Uses OmniCortex's existing TestQA prompts and graders. All code task kinds and image
tasks are excluded. This is a knowledge-fidelity component, not the full gate.
"""
from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import littlebit
import littlebit_fidelity as LF
import quant_fidelity as QF
import testqa

REPORT_SCHEMA = "omnicortex-littlebit-testqa/1"
CACHE_SCHEMA = "omnicortex-littlebit-testqa-cache/1"
SUPPORTED_KINDS = {"reasoning", "qa", "constraints", "canary"}


class TestQAError(RuntimeError):
    """Invalid inputs or failed evaluation."""


def task_fingerprint(tasks: list[dict]) -> str:
    fields = (
        "id", "kind", "subject", "prompt", "answer", "answer_type",
        "aliases", "expect_abstain", "checks",
    )
    clean = [{key: task[key] for key in fields if key in task} for task in tasks]
    return LF.canonical_sha256(clean)


def select_tasks(tasks, max_tasks=0, per_subject=0, seed=0):
    included, excluded = [], {}
    for task in tasks:
        reason = None
        if task.get("kind") not in SUPPORTED_KINDS:
            reason = "unsupported_kind"
        elif task.get("image"):
            reason = "image_task"
        if reason:
            excluded[reason] = excluded.get(reason, 0) + 1
        else:
            included.append(task)
    if per_subject:
        included = testqa.per_subject_sample(included, per_subject, seed=seed)
    if max_tasks:
        included = included[:max_tasks]
    if not included:
        raise TestQAError("no supported text-only TestQA tasks remain")
    return included, excluded


def render_input(tokenizer, prompt, max_input_tokens):
    import torch
    messages = [{"role": "user", "content": prompt}]
    if getattr(tokenizer, "chat_template", None):
        rendered = tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        encoded = tokenizer(rendered, return_tensors="pt", add_special_tokens=False,
                            truncation=True, max_length=max_input_tokens)
    else:
        encoded = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=max_input_tokens)
    ids = encoded["input_ids"]
    if not torch.is_tensor(ids) or ids.ndim != 2 or ids.shape[0] != 1 or ids.shape[1] < 1:
        raise TestQAError("tokenizer did not return a nonempty [1, sequence] tensor")
    mask = encoded.get("attention_mask")
    return ids, mask if mask is not None else torch.ones_like(ids)


def generate_answer(model, tokenizer, prompt, device, max_input_tokens, max_new_tokens):
    import torch
    ids, mask = render_input(tokenizer, prompt, max_input_tokens)
    ids, mask = ids.to(device), mask.to(device)
    kwargs = {
        "input_ids": ids, "attention_mask": mask,
        "max_new_tokens": max_new_tokens, "do_sample": False, "use_cache": True,
    }
    pad = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
    if pad is not None:
        kwargs["pad_token_id"] = int(pad)
    with torch.inference_mode():
        generated = model.generate(**kwargs)
    if generated.ndim != 2 or generated.shape[0] != 1:
        raise TestQAError(f"model.generate returned unexpected shape {tuple(generated.shape)}")
    return tokenizer.decode(generated[0, ids.shape[1]:], skip_special_tokens=True).strip()


def load_model(role, root, upstream, dtype, device, trust_remote_code):
    from transformers import AutoModelForCausalLM, AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(
        str(root), local_files_only=True, trust_remote_code=trust_remote_code
    )
    if role == "reference":
        model = AutoModelForCausalLM.from_pretrained(
            str(root), torch_dtype=dtype, low_cpu_mem_usage=True, use_safetensors=True,
            local_files_only=True, trust_remote_code=trust_remote_code,
        )
        model.to(device)
    else:
        if upstream["path"] not in sys.path:
            sys.path.insert(0, upstream["path"])
        import quantization.hub as hub
        if not Path(hub.__file__).resolve().is_relative_to(Path(upstream["path"]).resolve()):
            raise TestQAError("LittleBit loader did not resolve from the pinned upstream checkout")
        model = hub.LittleBitModel.from_pretrained(
            str(root), torch_dtype=dtype, device=str(device), fold=True
        )
    model.eval()
    return model, tokenizer


def cache_identity(role, fingerprint, tokenizer_hash, task_hash, upstream, args, device, dtype):
    return LF.canonical_sha256({
        "schema": CACHE_SCHEMA, "role": role, "model": fingerprint,
        "tokenizer_sha256": tokenizer_hash, "task_sha256": task_hash,
        "upstream_commit": upstream["commit"], "device": str(device), "dtype": str(dtype),
        "max_input_tokens": args.max_input_tokens, "max_new_tokens": args.max_new_tokens,
        "testqa_grader_sha256": LF.sha256_file(HERE / "testqa.py"),
        "runner_sha256": LF.sha256_file(Path(__file__).resolve()),
    })


def run_model(role, root, tasks, upstream, fingerprint, tokenizer_hash, task_hash,
              cache_dir, args, device, dtype):
    path = cache_dir / (role + ".json")
    identity = cache_identity(role, fingerprint, tokenizer_hash, task_hash, upstream, args, device, dtype)
    if path.is_file() and not args.force:
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise TestQAError(f"cannot read {path}: {exc}") from exc
        if cached.get("cache_identity") != identity:
            raise TestQAError(f"{role} cache identity changed; use a new cache directory or --force")
        return cached

    print(f"Loading {role} on {device} ({dtype})", flush=True)
    model, tokenizer = load_model(role, root, upstream, dtype, device, args.trust_remote_code)
    if LF.tokenizer_fingerprint(tokenizer) != tokenizer_hash:
        raise TestQAError(f"{role} tokenizer differs from the preflight tokenizer")
    grade_args = SimpleNamespace(allow_exec=False, exec_timeout=10.0)
    rows, started = [], time.time()
    try:
        for index, task in enumerate(tasks, 1):
            t0 = time.monotonic()
            try:
                answer = generate_answer(
                    model, tokenizer, testqa.prompt_for(task), device,
                    args.max_input_tokens, args.max_new_tokens,
                )
                verdict, note = testqa.grade(task, answer, grade_args)
            except Exception as exc:
                answer, verdict, note = "", "error", str(exc)[:200]
            rows.append({
                "id": task["id"], "kind": task["kind"], "subject": task["subject"],
                "verdict": verdict, "note": note, "seconds": round(time.monotonic() - t0, 3),
                "text": testqa.strip_think(answer).strip(),
            })
            print(f"PROGRESS {role} {index}/{len(tasks)} {task['id']} {verdict}", flush=True)
    finally:
        del model, tokenizer
        gc.collect()
        if device.type == "cuda":
            import torch
            torch.cuda.empty_cache()
    result = {
        "schema": CACHE_SCHEMA, "cache_identity": identity, "role": role,
        "elapsed_seconds": round(time.time() - started, 3), "rows": rows,
    }
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return result


def summary(rows):
    # TestQA canaries are intentionally ungraded. Keep their answered/refused
    # counts visible, but never mix them into task accuracy.
    scored = [row for row in rows if row["kind"] != "canary"]
    canaries = [row for row in rows if row["kind"] == "canary"]
    counts = {}
    for row in scored:
        key = row["verdict"]
        counts[key] = counts.get(key, 0) + 1
    canary_counts = {}
    for row in canaries:
        key = row["verdict"]
        canary_counts[key] = canary_counts.get(key, 0) + 1
    return {
        "graded": sum(counts.get(k, 0) for k in
                      ("correct", "answered", "wrong", "abstained", "unparsable", "timeout")),
        "correct": counts.get("correct", 0) + counts.get("answered", 0),
        "wrong": counts.get("wrong", 0), "unparsable": counts.get("unparsable", 0),
        "timeout": counts.get("timeout", 0), "abstained": counts.get("abstained", 0),
        "errors": counts.get("error", 0),
        "canary_answered": canary_counts.get("answered", 0),
        "canary_refused": canary_counts.get("refused", 0),
        "canary_errors": canary_counts.get("error", 0),
    }


def by_subject(rows):
    output = {}
    for row in rows:
        if row["kind"] == "canary":
            continue
        item = output.setdefault(str(row.get("subject") or "unknown"), {})
        verdict = row["verdict"]
        item[verdict] = item.get(verdict, 0) + 1
    return output


def markdown_report(report):
    k = report["knowledge"]
    r, q = report["reference"]["summary"], report["littlebit"]["summary"]
    lines = [
        "# LittleBit TestQA knowledge fidelity", "",
        f"Preliminary TestQA result: {report['verdict']['label']}", "",
        "This uses OmniCortex's existing TestQA graders. It is not the complete acceptance gate.", "",
        "| Measure | Reference | LittleBit |", "|---|---:|---:|",
        f"| Scored items | {r['graded']} | {q['graded']} |",
        f"| Correct / answered | {r['correct']} | {q['correct']} |",
        f"| Wrong | {r['wrong']} | {q['wrong']} |",
        f"| Abstained | {r['abstained']} | {q['abstained']} |",
        f"| Generation errors | {r['errors']} | {q['errors']} |",
        f"| Ungraded canaries answered | {r['canary_answered']} | {q['canary_answered']} |",
        f"| Ungraded canaries refused | {r['canary_refused']} | {q['canary_refused']} |", "",
        f"Paired comparable items: {k['n']}",
        f"Confident mistakes on reference-correct items: {k['confident_mistakes']}",
        f"New abstentions on reference-correct items: {k['now_abstains']}",
        f"Newly correct items: {k['gained']}",
        f"Lost-answer rate: {k['lost_rate']}; 95% CI: {k['lost_ci']}", "",
        "## Exclusions", "", json.dumps(report["excluded_tasks"], sort_keys=True), "",
        "## Provenance", "",
        f"Upstream commit: {report['upstream']['commit']}",
        f"Task-set SHA-256: {report['tasks']['sha256']}",
        f"Tokenizer SHA-256: {report['tasks']['tokenizer_sha256']}",
        f"Device / dtype: {report['runtime']['device']} / {report['runtime']['dtype']}", "",
        "## Not measured", "",
        "- H-Neuron/CETT activity drift and classifier flag flips.",
        "- Truth-probe AUROC transfer.",
        "- Serving latency, memory, GGUF conversion or MI50/gfx906 training.", "",
        "Do not promote a checkpoint from this report alone. Complete the remaining measurements and full gate.", "",
    ]
    if report["verdict"]["reasons"]:
        lines.extend(["Reasons:"] + ["- " + reason for reason in report["verdict"]["reasons"]] + [""])
    return "\n".join(lines)


def run(args):
    if not args.trust_remote_code:
        raise TestQAError(
            "the pinned LittleBit loader hard-codes trust_remote_code=True; review model code and pass --trust-remote-code"
        )
    upstream = littlebit.validate_upstream(args.upstream)
    ref_root, lb_root = Path(args.reference).expanduser().resolve(), Path(args.littlebit).expanduser().resolve()
    if not ref_root.is_dir() or not lb_root.is_dir() or ref_root == lb_root:
        raise TestQAError("reference and LittleBit must be different local checkpoint directories")
    ref_config, lb_config = LF.read_model_config(ref_root), LF.read_model_config(lb_root)
    architecture = LF.check_architecture(ref_config, lb_config)
    base_identity = LF.check_base_model_identity(
        ref_config, lb_root, lb_config, assume_same=args.assume_same_base_model
    )
    ref_fingerprint = LF.fingerprint_model(ref_root, hash_weights=not args.skip_weight_hash)
    lb_info = littlebit.inspect_checkpoint(lb_root, hash_weights=not args.skip_weight_hash)
    lb_fingerprint = {
        "path": str(lb_root), "config_sha256": LF.sha256_file(lb_root / "config.json"),
        "files": lb_info["files"],
    }

    import torch
    from transformers import AutoTokenizer
    device = LF._resolve_device(torch, args.device)
    dtype = LF._resolve_dtype(torch, args.dtype, device)
    ref_tok = AutoTokenizer.from_pretrained(str(ref_root), local_files_only=True,
                                           trust_remote_code=args.trust_remote_code)
    lb_tok = AutoTokenizer.from_pretrained(str(lb_root), local_files_only=True,
                                          trust_remote_code=args.trust_remote_code)
    ref_hash, lb_hash = LF.tokenizer_fingerprint(ref_tok), LF.tokenizer_fingerprint(lb_tok)
    del ref_tok, lb_tok
    if ref_hash != lb_hash:
        raise TestQAError("reference and LittleBit tokenizers differ")

    raw = testqa.load_tasks(args.tasks, None, set(args.subject) if args.subject else None, 0)
    tasks, excluded = select_tasks(raw, args.max_tasks, args.per_subject, args.seed)
    task_hash = task_fingerprint(tasks)
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    cache_dir = Path(args.cache_dir).expanduser().resolve() if args.cache_dir else out / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    ref_cache = run_model(
        "reference", ref_root, tasks, upstream, ref_fingerprint, ref_hash,
        task_hash, cache_dir, args, device, dtype,
    )
    lb_cache = run_model(
        "littlebit", lb_root, tasks, upstream, lb_fingerprint, ref_hash,
        task_hash, cache_dir, args, device, dtype,
    )
    ref_rows, lb_rows = ref_cache["rows"], lb_cache["rows"]
    if [r["id"] for r in ref_rows] != [r["id"] for r in lb_rows]:
        raise TestQAError("reference and LittleBit caches do not contain identical task IDs in the same order")

    knowledge = QF.knowledge(ref_rows, lb_rows)
    thresholds = QF.limits(args.preset, max_lost=args.max_lost)
    label, reasons = QF.verdict({"knowledge": knowledge}, thresholds)
    report = {
        "schema": REPORT_SCHEMA, "scope": "preliminary-testqa-knowledge-only",
        "upstream": upstream,
        "reference": {
            **ref_fingerprint, "model_type": ref_config.get("model_type"),
            "architecture": architecture, "base_model_identity": base_identity,
            "summary": summary(ref_rows), "by_subject": by_subject(ref_rows),
        },
        "littlebit": {
            **lb_fingerprint, "model_type": lb_config.get("model_type"),
            "quantization": lb_info["quantization"],
            "packed_factor_tensor_count": lb_info["packed_factor_tensor_count"],
            "summary": summary(lb_rows), "by_subject": by_subject(lb_rows),
        },
        "tasks": {"sha256": task_hash, "count": len(tasks), "tokenizer_sha256": ref_hash},
        "excluded_tasks": excluded,
        "runtime": {
            "device": str(device), "dtype": str(dtype).replace("torch.", ""),
            "trust_remote_code": True, "greedy_decode": True,
            "max_input_tokens": args.max_input_tokens, "max_new_tokens": args.max_new_tokens,
        },
        "knowledge": knowledge, "thresholds": thresholds,
        "verdict": {"label": label, "reasons": reasons},
        "cache": {
            "directory": str(cache_dir),
            "reference_cache_identity": ref_cache["cache_identity"],
            "littlebit_cache_identity": lb_cache["cache_identity"],
            "grader_sha256": LF.sha256_file(HERE / "testqa.py"),
            "reference_elapsed_seconds": ref_cache.get("elapsed_seconds"),
            "littlebit_elapsed_seconds": lb_cache.get("elapsed_seconds"),
        },
        "limitations": [
            "Only reasoning, factual QA, constraints and canary tasks are included.",
            "Code-execution and image tasks are excluded; no model-written code is executed.",
            "H-Neuron/CETT and truth-probe transfer are not measured.",
            "This report is not the complete model acceptance gate.",
        ],
    }
    (out / "littlebit-testqa.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n",
                                                encoding="utf-8")
    (out / "littlebit-testqa.md").write_text(markdown_report(report), encoding="utf-8")
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--upstream", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--littlebit", required=True)
    parser.add_argument("--tasks", nargs="+", required=True)
    parser.add_argument("--subject", action="append")
    parser.add_argument("--max-tasks", type=int, default=0)
    parser.add_argument("--per-subject", type=int, default=0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-input-tokens", type=int, default=2048)
    parser.add_argument("--max-new-tokens", type=int, default=256)
    parser.add_argument("--out", default="runs/littlebit-testqa")
    parser.add_argument("--cache-dir")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--skip-weight-hash", action="store_true")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--dtype", choices=["auto", "float32", "float16", "bfloat16"], default="auto")
    parser.add_argument("--trust-remote-code", action="store_true")
    parser.add_argument("--assume-same-base-model", action="store_true")
    parser.add_argument("--preset", choices=list(QF.PRESETS), default="default")
    parser.add_argument("--max-lost", type=float)
    args = parser.parse_args(argv)
    if args.max_tasks and args.per_subject:
        parser.error("use either --max-tasks or --per-subject, not both")
    if args.max_tasks < 0 or args.per_subject < 0 or args.max_input_tokens < 2 or args.max_new_tokens < 1:
        parser.error("task limits must be nonnegative; max input tokens >= 2 and max new tokens >= 1")
    try:
        report = run(args)
    except (TestQAError, littlebit.LittleBitError, LF.FidelityError, OSError, ValueError, RuntimeError) as exc:
        print(f"littlebit-testqa: error: {exc}", file=sys.stderr)
        return 2
    print(markdown_report(report))
    print(f"wrote {Path(args.out) / 'littlebit-testqa.json'} and littlebit-testqa.md")
    return 0 if report["verdict"]["label"] != "loses" else 1


if __name__ == "__main__":
    raise SystemExit(main())
