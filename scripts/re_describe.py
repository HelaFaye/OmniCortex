#!/usr/bin/env python3
"""
Can a local model describe how a program works, from a reverse-engineering tool's evidence alone?

The target is a build of an open-source program that is newer than the model, so nothing about it can come from the
model's training data. REA (github.com/morluto/rea) analyses the build; this script turns REA's evidence into a
digest, asks the model questions about how the program works, and grades the answers against facts taken from the
program's own source.

    python scripts/re_describe.py run --questions qa/re/strata-host.jsonl \\
        --analysis server=runs/rea-server.json --analysis app=runs/rea-app.json --rea node_modules/.bin/rea \\
        --endpoint m=http://127.0.0.1:8080/v1@qwen --out runs/re-describe

Each question is asked twice:
- **with the evidence:** the REA digest goes in the prompt;
- **without:** the control. The program is newer than the model, so a right answer here can only be a lucky guess,
  and the gap between the two is what the evidence taught the model.

**Grading.** Every question lists the facts a right answer must contain, each as alternatives (regular
expressions, case-insensitive). A question scores the share of facts found, and counts as right only if all of
them are there. Two rules keep the grade honest:
- a fact that the question already contains doesn't count, so an answer that only repeats the question scores nothing;
- an answer that declines ("I'm sorry", "the evidence doesn't say") and gives none of the facts is counted as
  declined; a hedge that still gives facts keeps them.

Any file name the answer mentions that REA did not find is counted as made up.

**Newer than the model.** The questions file states when the model was released and when the target was created.
`run` refuses a target that isn't newer, and `--target-created` (the CI job reads it from GitHub) overrides the
file's date.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

FILE_RE = re.compile(r"\b[\w./-]+\.(?:mjs|cjs|js|jsx|ts|tsx|py|json)\b")
DECLINE = re.compile(r"\b(i'?m sorry|i cannot|i can'?t|i don'?t know|i do not know|not able to|unable to|no specific "
                     r"(information|mention)|does not (directly )?(say|mention|address)|doesn'?t (say|mention)|"
                     r"not (publicly )?available|there is no (direct |specific )?mention)\b", re.I)


# ---------------------------------------------------------------- the questions

def load_questions(path: str | Path) -> tuple[dict, list[dict]]:
    meta, qs = {}, []
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if "meta" in rec:
            meta = rec["meta"]
        else:
            qs.append(rec)
    for q in qs:
        if not q.get("id") or not q.get("question") or not q.get("need"):
            raise ValueError(f"question needs id, question and need: {q}")
        for group in q["need"]:
            for alt in group:
                re.compile(alt)
            if not usable(group, q["question"]):
                raise ValueError(f"{q['id']}: every alternative of {group} is in the question itself, so an answer "
                                 "that only repeats the question would pass")
    return meta, qs


def newer(target_created: str, model_released: str) -> bool:
    return target_created[:10] > model_released[:10]


# ---------------------------------------------------------------- REA's evidence

def rea_view(rea: str, evidence: str, view: dict) -> dict:
    req = json.dumps({"source": {"kind": "evidence-file", "path": evidence}, "view": view})
    r = subprocess.run([rea, "inspect-analysis-view", "-", "--json"], input=req, capture_output=True, text=True,
                       timeout=600)
    try:
        out = json.loads(r.stdout)
    except ValueError as e:
        raise RuntimeError(f"rea inspect-analysis-view gave no JSON (exit {r.returncode}): {r.stderr[-300:]}") from e
    if "error" in out:
        raise RuntimeError(f"rea: {out.get('message')} {json.dumps(out.get('details'))[:300]}")
    return out.get("normalized_result", out)


def modules(rea: str, evidence: str, limit: int = 256, cap: int = 5000) -> list[str]:
    """Every module and asset path REA found, paging the modules view."""
    out, off = [], 0
    while off is not None and len(out) < cap:
        page = rea_view(rea, evidence, {"kind": "page", "collection": "modules", "offset": off, "limit": limit})
        out += [i["path"] for i in page.get("items", []) if i.get("path")]
        off = (page.get("coverage") or {}).get("next_offset")
    return sorted(set(out))


def analysis_parts(analysis_json: str | Path) -> tuple[str, dict]:
    """(the full evidence file, the summary's statistics) from `rea analyze-javascript-application --json`."""
    d = json.loads(Path(analysis_json).read_text())
    nxt = (d.get("delivery") or {}).get("next") or {}
    evidence = ((nxt.get("arguments") or {}).get("source") or {}).get("path")
    if not evidence:
        raise ValueError(f"{analysis_json}: no evidence file in the result (did the analysis fail?)")
    summary = ((d.get("summary") or {}).get("normalized_result") or {}).get("summary") or {}
    return evidence, summary


def collect(analysis_json: str | Path, rea: str) -> Path:
    """Read an analysis's module list from REA's evidence now, into ANALYSIS.modules.json beside it.

    REA keeps the full evidence in its own cache, which can evict it once another analysis runs, so collect each
    part straight after analysing it; `run` then uses the saved list."""
    evidence, summary = analysis_parts(analysis_json)
    out = Path(analysis_json).with_suffix(".modules.json")
    out.write_text(json.dumps({"summary": summary, "modules": modules(rea, evidence)}))
    return out


def part(analysis_json: str | Path, rea: str) -> tuple[dict, list[str]]:
    """(summary, modules) for one analysed part: the collected list if there is one, else read from REA now."""
    saved = Path(analysis_json).with_suffix(".modules.json")
    if saved.exists():
        d = json.loads(saved.read_text())
        return d["summary"], d["modules"]
    evidence, summary = analysis_parts(analysis_json)
    return summary, modules(rea, evidence)


CODE_EXT = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".json", ".html", ".wasm", ".node", ".py")


def digest(parts: dict[str, tuple[dict, list[str]]], budget: int = 12000) -> str:
    """What the model is shown: for each analysed part, what REA counted and its code files, by folder.

    Each part gets an equal share of the budget, so a bundle of hundreds of front-end files can't crowd out the
    server; fonts, pictures and styles are left out, and the digest says how many files it didn't show."""
    head = ("Evidence from a static analysis (REA) of a program's build. The program's source was not available; "
            "these are the files and counts the analysis found.")
    share = max(400, (budget - len(head)) // max(1, len(parts)))
    out = [head]
    for label, (summary, mods) in parts.items():
        st = summary.get("statistics") or {}
        code = [m for m in mods if m.lower().endswith(CODE_EXT)]
        L = [f"\n## {label}: {st.get('relevant_files', len(mods))} files, "
             f"{st.get('parsed_javascript_files', '?')} JavaScript files parsed, {st.get('findings', '?')} findings"]
        el = summary.get("electron") or {}
        if el.get("browser_windows") or el.get("preload_entrypoints"):
            L.append(f"Electron: {el.get('browser_windows')} windows, {el.get('preload_entrypoints')} preloads")
        folders: dict[str, list[str]] = {}
        for m in code:
            d, _, f = m.rpartition("/")
            folders.setdefault(d or ".", []).append(f)
        used, shown = sum(len(x) + 1 for x in L), 0
        for d, fs in sorted(folders.items(), key=lambda kv: (kv[0].count("/"), kv[0])):   # top folders first
            line = f"{d}/: " + ", ".join(fs)
            if used + len(line) + 1 > share:
                room = share - used - len(d) - 4
                if room > 40:
                    cut = line[:len(d) + 3 + room].rsplit(", ", 1)[0]
                    L.append(cut)
                    shown += cut.count(", ") + 1
                break
            L.append(line)
            used += len(line) + 1
            shown += len(fs)
        hidden = len(mods) - shown
        if hidden:
            L.append(f"({hidden} more files not shown: {len(mods) - len(code)} fonts, pictures and styles, and "
                     f"{max(0, len(code) - shown)} code files past this part's share of the space)")
        out += L
    return "\n".join(out)


# ---------------------------------------------------------------- asking and grading

def prompt(question: str, evidence: str | None, name: str) -> str:
    if evidence is None:
        return (f"Question about the program {name}: {question}\nAnswer in two or three sentences. If you don't know, "
                "say so.")
    return (f"{evidence}\n\nUsing only the evidence above, answer this question about the program {name}: {question}\n"
            "Answer in two or three sentences, naming the files that support the answer. If the evidence doesn't say, "
            "say so.")


def usable(group: list[str], question: str) -> list[str]:
    """The alternatives that prove something: one the question already contains proves nothing."""
    return [alt for alt in group if not re.search(alt, question, re.I)]


def grade(answer: str, need: list[list[str]], known_files: set[str], question: str = "") -> dict:
    found = [any(re.search(alt, answer, re.I) for alt in usable(group, question)) for group in need]
    # a hedge that still gives facts ("it doesn't say directly, but updates.mjs...") keeps them; a refusal has none
    declined = not answer.strip() or (bool(DECLINE.search(answer)) and not any(found))
    names = {m.split("/")[-1] for m in known_files} | set(known_files)
    made_up = sorted({f for f in FILE_RE.findall(answer) if f not in names and f.split("/")[-1] not in names})
    return {"score": round(sum(found) / len(need), 3), "right": all(found), "declined": declined,
            "facts_found": found, "made_up_files": made_up}


def run(a) -> dict:
    meta, qs = load_questions(a.questions)
    created = a.target_created or meta.get("target_created")
    released = meta.get("model_released")
    if not (created and released):
        raise SystemExit("the questions file needs meta.target_created and meta.model_released")
    if not newer(created, released) and not a.allow_older:
        raise SystemExit(f"the target ({created}) is not newer than the model ({released}): its workings could be "
                         "in the model's training data")
    parts, known = {}, set()
    for spec in a.analysis:
        label, _, path = spec.partition("=")
        summary, mods = part(path, a.rea)
        parts[label] = (summary, mods)
        known |= set(mods)
    ev = digest(parts, a.budget)
    provenance = {}
    if a.provenance:
        try:
            provenance = json.loads(Path(a.provenance).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"could not read run provenance {a.provenance}: {exc}") from exc
        if not isinstance(provenance, dict):
            raise SystemExit("run provenance must be a JSON object")
    import testqa as tq
    _, url, model = tq.parse_endpoint(a.endpoint)
    opts = SimpleNamespace(temperature=0.0, max_tokens=a.max_tokens, api_key="", request_timeout=a.timeout)
    rows = []
    for q in qs:
        for mode in a.modes:
            t0 = time.time()
            try:
                ans = tq.strip_think(tq.ask(url, model, prompt(q["question"], ev if mode == "evidence" else None,
                                                               meta.get("target", "the target")), opts)).strip()
                err = None
            except Exception as e:
                ans, err = "", f"{type(e).__name__}: {e}"
            g = grade(ans, q["need"], known, q["question"])
            rows.append({"id": q["id"], "mode": mode, "answer": ans, "error": err, "seconds": round(time.time() - t0, 1),
                         **g})
            print(f"  {q['id']:<16} {mode:<8} {'right' if g['right'] else 'declined' if g['declined'] else 'score ' + str(g['score'])}"
                  + (f"  made up: {', '.join(g['made_up_files'])}" if g["made_up_files"] else ""), flush=True)
    by = {}
    for mode in a.modes:
        rs = [r for r in rows if r["mode"] == mode]
        by[mode] = {"questions": len(rs), "right": sum(r["right"] for r in rs),
                    "mean_score": round(sum(r["score"] for r in rs) / max(1, len(rs)), 3),
                    "declined": sum(r["declined"] for r in rs),
                    "made_up_files": sum(len(r["made_up_files"]) for r in rs),
                    "errors": sum(bool(r["error"]) for r in rs)}
    rep = {"schema": "omnicortex-re-describe/1", "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "target": meta.get("target"),
           "target_commit": meta.get("target_commit"), "target_created": created, "model": model,
           "model_released": released, "digest_chars": len(ev), "files_found": len(known), "summary": by,
           "provenance": provenance, "rows": rows}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "digest.txt").write_text(ev)
    (out / "re-describe.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    (out / "re-describe.md").write_text(markdown(rep, qs))
    return rep


def markdown(rep: dict, qs: list[dict]) -> str:
    L = [f"# Describing {rep['target']} from its build", "",
         f"Target created {rep['target_created'][:10]}, model released {rep['model_released'][:10]}: the target is "
         f"newer, so the model can't have read about it. REA found {rep['files_found']} files.", "",
         "| Mode | Right | Mean score | Declined | Made-up file names | Errors |", "|---|---|---|---|---|---|"]
    for mode, s in rep["summary"].items():
        L.append(f"| {mode} | {s['right']} of {s['questions']} | {s['mean_score']:.2f} | {s['declined']} | "
                 f"{s['made_up_files']} | {s['errors']} |")
    provenance = rep.get("provenance") or {}
    if provenance:
        L += ["", "## Run provenance", "", "| Field | Value |", "|---|---|"]
        for key, value in sorted(provenance.items()):
            rendered = json.dumps(value, sort_keys=True, ensure_ascii=False)
            rendered = rendered.replace("|", "\\|").replace("\\n", " ")
            L.append(f"| {key} | {rendered} |")
    L += ["", "| Question | " + " | ".join(rep["summary"]) + " |", "|---|" + "---|" * len(rep["summary"])]
    for q in qs:
        cells = []
        for mode in rep["summary"]:
            r = next((r for r in rep["rows"] if r["id"] == q["id"] and r["mode"] == mode), None)
            cells.append("-" if r is None else ("right" if r["right"] else "declined" if r["declined"]
                                                else f"{r['score']:.2f}"))
        L.append(f"| {q['id']}: {q['question']} | " + " | ".join(cells) + " |")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--questions", required=True)
    r.add_argument("--analysis", action="append", required=True, metavar="LABEL=FILE",
                   help="rea analyze-javascript-application --json output (repeatable: server=..., app=...)")
    r.add_argument("--rea", default="rea", help="the rea command")
    r.add_argument("--endpoint", required=True, help="label=URL@model")
    r.add_argument("--modes", default="evidence,none", type=lambda s: [m for m in s.split(",") if m])
    r.add_argument("--budget", type=int, default=12000, help="characters of evidence in the prompt")
    r.add_argument("--max-tokens", type=int, default=256)
    r.add_argument("--timeout", type=float, default=600)
    r.add_argument("--target-created", help="ISO date the target was created (overrides the questions file)")
    r.add_argument("--provenance", help="JSON file with immutable model, engine, REA, target and runner identities")
    r.add_argument("--allow-older", action="store_true", help="run even if the target isn't newer than the model")
    r.add_argument("--min-right", type=int, help="fail (exit 1) if fewer questions are right with the evidence")
    r.add_argument("--out", required=True)
    c = sub.add_parser("collect", help="read an analysis's modules from REA's evidence now (before another analysis)")
    c.add_argument("analysis", help="rea analyze-javascript-application --json output")
    c.add_argument("--rea", default="rea")
    a = p.parse_args(argv)
    if a.cmd == "collect":
        out = collect(a.analysis, a.rea)
        print(f"{out}: {len(json.loads(out.read_text())['modules'])} modules")
        return 0
    for m in a.modes:
        if m not in ("evidence", "none"):
            p.error(f"unknown mode {m}: evidence or none")
    rep = run(a)
    print(markdown(rep, load_questions(a.questions)[1]))
    s = rep["summary"].get("evidence")
    if a.min_right is not None and s and s["right"] < a.min_right:
        print(f"only {s['right']} right with the evidence (--min-right {a.min_right})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
