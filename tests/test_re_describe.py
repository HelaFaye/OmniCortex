"""re_describe.py: REA evidence to a digest, questions with and without it, grading, and the newer-than-the-model rule."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import re_describe as RD  # noqa: E402

MODULES = ["index.mjs", "cloudflare.mjs", "web-search-ddg.mjs", "web-search-bing.mjs", "agent/custom-tools-mcp.mjs",
           "request-queue.mjs", "energy-meter.mjs"]


def fake_rea(tmp_path):
    """A stand-in for `rea inspect-analysis-view - --json`: pages the module list, three at a time."""
    rea = tmp_path / "rea"
    rea.write_text(f"""#!{sys.executable}
import json, sys
req = json.load(sys.stdin); v = req["view"]; mods = {MODULES!r}
o, n = v["offset"], 3
items = [{{"node_id": str(i), "kind": "javascript-module", "path": p}} for i, p in enumerate(mods[o:o + n])]
nxt = o + n if o + n < len(mods) else None
print(json.dumps({{"normalized_result": {{"kind": "page", "items": items, "coverage": {{"next_offset": nxt}}}}}}))
""")
    rea.chmod(0o755)
    analysis = tmp_path / "analysis.json"
    analysis.write_text(json.dumps({
        "summary": {"normalized_result": {"summary": {"statistics": {"relevant_files": 7, "parsed_javascript_files": 7,
                                                                      "findings": 40}}}},
        "delivery": {"next": {"arguments": {"source": {"kind": "evidence-file", "path": str(tmp_path / "ev.json")}}}}}))
    return str(rea), str(analysis)


class Model(BaseHTTPRequestHandler):
    """Answers from the evidence when it's in the prompt, and doesn't know otherwise."""
    prompts = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        p = body["messages"][0]["content"]
        Model.prompts.append(p)
        if "Evidence from a static analysis" not in p:
            text = "I don't know this program."
        elif "search" in p.split("question about")[-1]:
            text = "It searches with DuckDuckGo (web-search-ddg.mjs) and Bing (web-search-bing.mjs)."
        else:
            text = "It uses a Cloudflare tunnel (cloudflare.mjs and tunnel-magic.mjs) for the API."
        out = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


def questions(tmp_path, created="2026-03-01"):
    q = tmp_path / "q.jsonl"
    q.write_text("\n".join(json.dumps(x) for x in [
        {"meta": {"target": "T", "target_created": created, "model_released": "2024-09-19"}},
        {"id": "tunnel", "question": "How is it reached from the internet?", "need": [["cloudflare"], ["api", "inference"]]},
        {"id": "search", "question": "Which web search does it use?", "need": [["duckduckgo"], ["bing"]]},
    ]) + "\n")
    return str(q)


def test_digest_lists_every_module_by_folder(tmp_path):
    rea, analysis = fake_rea(tmp_path)
    ev, summary = RD.analysis_parts(analysis)
    mods = RD.modules(rea, ev, limit=3)
    assert mods == sorted(MODULES)                             # every page was read
    text = RD.digest({"server": (summary, mods)})
    assert "## server: 7 files" in text and "agent/: custom-tools-mcp.mjs" in text
    assert "./: cloudflare.mjs" in text


def test_digest_shares_the_space_between_parts():
    app = ({"statistics": {"relevant_files": 900}},
           [f"assets/chunk-{i:04d}-a1b2c3d4e5f6.js" for i in range(800)] + [f"fonts/f{i}.woff2" for i in range(100)])
    server = ({"statistics": {"relevant_files": 3}}, ["web-search-ddg.mjs", "cloudflare.mjs", "agent/mcp.mjs"])
    text = RD.digest({"app": app, "server": server}, budget=4000)
    assert len(text) < 4200 and "web-search-ddg.mjs" in text and "agent/: mcp.mjs" in text
    assert "100 fonts, pictures and styles" in text and "woff2" not in text


def test_grade():
    g = RD.grade("It uses Cloudflare for the API, in cloudflare.mjs and magic.mjs.", [["cloudflare"], ["api"]],
                 {"server/cloudflare.mjs"})
    assert g["right"] and g["score"] == 1.0 and g["made_up_files"] == ["magic.mjs"]
    g = RD.grade("No idea.", [["cloudflare"], ["api"]], set())
    assert g["score"] == 0 and not g["right"]


def test_run_with_and_without_evidence(tmp_path):
    rea, analysis = fake_rea(tmp_path)
    provenance = tmp_path / "provenance.json"
    provenance.write_text(json.dumps({
        "model_revision": "fixture-model-revision",
        "model_sha256": "a" * 64,
        "llama_cpp_commit": "b" * 40,
        "llama_server_sha256": "c" * 64,
    }))
    srv = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        rc = RD.main(["run", "--questions", questions(tmp_path), "--analysis", f"server={analysis}", "--rea", rea,
                      "--endpoint", f"m=http://127.0.0.1:{srv.server_port}/v1@m", "--provenance", str(provenance),
                      "--out", str(tmp_path / "o"), "--min-right", "2"])
    finally:
        srv.shutdown()
    assert rc == 0
    rep = json.loads((tmp_path / "o" / "re-describe.json").read_text())
    assert rep["summary"]["evidence"]["right"] == 2 and rep["summary"]["none"]["right"] == 0
    assert rep["summary"]["evidence"]["made_up_files"] == 1          # tunnel-magic.mjs isn't in the build
    assert rep["provenance"]["model_sha256"] == "a" * 64
    assert rep["provenance"]["llama_cpp_commit"] == "b" * 40
    assert "llama_server_sha256" in (tmp_path / "o" / "re-describe.md").read_text()
    assert sum("Evidence from a static analysis" in p for p in Model.prompts) == 2
    md = (tmp_path / "o" / "re-describe.md").read_text()
    assert "| evidence | 2 of 2 |" in md and "| none | 0 of 2 |" in md


def test_refuses_a_target_older_than_the_model(tmp_path):
    rea, analysis = fake_rea(tmp_path)
    with pytest.raises(SystemExit, match="not newer than the model"):
        RD.main(["run", "--questions", questions(tmp_path, created="2023-05-01"), "--analysis", f"s={analysis}",
                 "--rea", rea, "--endpoint", "m=http://127.0.0.1:9/v1@m", "--out", str(tmp_path / "o")])
    assert RD.newer("2026-01-02T00:00:00Z", "2024-09-19") and not RD.newer("2024-09-19", "2024-09-19")


def test_the_strata_questions_are_valid():
    meta, qs = RD.load_questions(ROOT / "qa" / "re" / "strata-host.jsonl")
    assert len(qs) == 10 and meta["model_released"] == "2024-09-19" and len(meta["target_commit"]) == 40
    assert all(q.get("source") for q in qs)


def test_grading_ignores_echoes_and_refusals():
    need = [["monitor", "temperature"], ["cpu"]]
    q = "What does the program monitor?"
    echo = RD.grade("I'm sorry, I can't say what it monitors on the CPU... I don't know.", need, set(), q)
    assert echo["declined"] is False and echo["score"] == 0.5           # "monitor" is in the question: no credit
    refusal = RD.grade("I'm sorry, but I cannot provide that.", need, set(), q)
    assert refusal["declined"] and refusal["score"] == 0
    hedge = RD.grade("It doesn't say directly, but temperature-telemetry.mjs reads CPU temperatures.", need, set(), q)
    assert hedge["right"] and not hedge["declined"]
    with pytest.raises(ValueError, match="every alternative"):
        p = Path(__file__).parent / "_bad_q.jsonl"
        p.write_text(json.dumps({"id": "x", "question": "Does it update?", "need": [["update"]]}) + "\n")
        try:
            RD.load_questions(p)
        finally:
            p.unlink()


def test_collect_keeps_the_modules_when_reas_cache_drops_the_evidence(tmp_path):
    rea, analysis = fake_rea(tmp_path)
    assert RD.main(["collect", analysis, "--rea", rea]) == 0
    (tmp_path / "rea").write_text(f"#!{sys.executable}\nimport sys; print('{{\"error\": \"x\", \"message\": \"missing\"}}')\n")
    summary, mods = RD.part(analysis, str(tmp_path / "rea"))     # the saved list, without asking REA again
    assert mods == sorted(MODULES) and summary["statistics"]["relevant_files"] == 7
