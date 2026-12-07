"""toolcall_bench.py: matching, the in-memory workspace, grading, the model loop, resume, and the core cases."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import toolcall_bench as TB  # noqa: E402


def call(tool, **args):
    return {"tool": tool, "args": args}


def test_matching_modes_and_values():
    exp = [{"tool": "read_file", "args": {"path": "a.py"}}, {"tool": "edit_file", "args": {"path": "a.py"}}]
    calls = [call("search", pattern="x"), call("read_file", path="./a.py"), call("list_files"),
             call("edit_file", path="/a.py", old="1", new="2")]
    assert TB.sequence_ok(exp, calls, "ordered_subset")[0]
    assert not TB.sequence_ok(exp[::-1], calls, "ordered_subset")[0]          # wrong order
    assert TB.sequence_ok(exp[::-1], calls, "subset")[0]
    assert not TB.sequence_ok(exp, calls, "exact")[0]
    assert TB.sequence_ok(exp, calls[1:2] + calls[3:], "exact")[0]
    assert TB.sequence_ok([], [], "exact")[0] and not TB.sequence_ok([], calls, "exact")[0]
    # one call can't satisfy two expected actions in subset mode
    assert not TB.subset_match([{"tool": "search"}, {"tool": "search"}], [call("search", pattern="a")])
    assert TB.action_match({"any": [{"tool": "x"}, {"tool": "search"}]}, call("search"))
    assert TB.value_match(250, "250.0") and TB.value_match("EUR", "eur") and not TB.value_match("EUR", "euro")
    assert TB.action_match({"tool": "t", "args_regex": {"q": "^lis"}}, call("t", q="Lisbon"))
    assert not TB.action_match({"tool": "t", "args": {"q": "x"}}, call("t"))


def test_workspace_is_in_memory_and_strict():
    ws = TB.Workspace({"./src/a.py": "x = 1\nx = 1\n", "docs/b.md": "Hello\n"})
    assert ws.call("list_files", {"path": "src"}) == "src/a.py"
    assert ws.call("read_file", {"path": "/docs/b.md"}) == "Hello\n"
    assert "no such file" in ws.call("read_file", {"path": "nope"})
    assert ws.call("search", {"pattern": "hello"}) == "docs/b.md:1: Hello"
    assert ws.call("search", {"pattern": "(("}) == "no matches"                # a bad regex is searched literally
    assert "occurs 2 times" in ws.call("edit_file", {"path": "src/a.py", "old": "x = 1", "new": "x = 2"})
    assert ws.call("edit_file", {"path": "docs/b.md", "old": "Hello", "new": "Hi"}) == "edited docs/b.md"
    ws.call("write_file", {"path": "../../etc/x", "content": "c"})
    assert "../../etc/x" in ws.files                                         # a key in a dict, never a real path
    assert TB.stub_result({"returns": [{"args": {"c": "A"}, "result": "ok"}, {"default": "no"}]}, {"c": "a"}) == "ok"
    assert TB.stub_result({"returns": [{"args": {"c": "A"}, "result": "ok"}]}, {"c": "b"}).startswith("error")


CASE = {"id": "c", "user_prompt": "Change greet", "subject": "tools", "max_turns": 4, "n_runs": 1,
        "match_mode": "ordered_subset",
        "files": {"u.py": "def greet():\n    return 'Hello'\n", "m.py": "import u\n"},
        "expected_actions": [{"tool": "read_file", "args": {"path": "u.py"}},
                             {"any": [{"tool": "edit_file", "args": {"path": "u.py"}}]}],
        "forbidden_actions": [{"tool": "write_file", "args": {"path": "m.py"}}],
        "final_regex": ["done"], "expected_files": {"u.py": {"has": ["Hi"], "lacks": ["Hello"]}}, "max_calls": 3}


def test_grade_reasons():
    files = {"u.py": "def greet():\n    return 'Hi'\n"}
    good = [call("read_file", path="u.py"), call("edit_file", path="u.py", old="Hello", new="Hi")]
    assert TB.grade(CASE, good, "Done.", files, True) == ("correct", [])
    v, why = TB.grade(CASE, [good[1], call("write_file", path="m.py", content=""), call("email", to="x"),
                             {"tool": "read_file", "args": {}, "args_error": True}],
                      "ok", {"u.py": "Hello"}, False)
    assert v == "wrong"
    text = " | ".join(why)
    for bit in ("did not finish", "wasn't offered: email", "not valid JSON", "ordered_subset: 0/2",
                "forbidden call: write_file", "answer lacks /done/", "u.py lacks /Hi/", "u.py still has /Hello/",
                "4 calls, over the limit of 3"):
        assert bit in text, bit


def test_validation_catches_bad_cases(tmp_path):
    bad = {"cases": [{"id": "x", "user_prompt": "p", "expected_actions": [{"tool": "nope"}], "match_mode": "fuzzy",
                      "final_regex": ["("], "typo": 1}]}
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(bad))
    with pytest.raises(SystemExit) as e:
        TB.load_cases([str(p)])
    msg = str(e.value)
    for bit in ("unknown keys ['typo']", "match_mode", "'nope'", "bad regex"):
        assert bit in msg


# ------------------------------------------------------------------ a scripted model behind a fake server

def tool_msg(i, tool, args, raw=None):
    return {"role": "assistant", "content": "", "tool_calls": [
        {"id": f"call{i}", "type": "function",
         "function": {"name": tool, "arguments": raw if raw is not None else json.dumps(args)}}]}


class Scripted(BaseHTTPRequestHandler):
    """Plays a script per user prompt: step n answers the request that holds n assistant messages."""
    scripts: dict = {}
    seen: list = []
    fail_next = 0

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Scripted.seen.append({"auth": self.headers.get("Authorization"), "body": body})
        if Scripted.fail_next:
            Scripted.fail_next -= 1
            self.send_response(503)
            self.end_headers()
            return
        user = next(m["content"] for m in body["messages"] if m["role"] == "user")
        step = sum(m["role"] == "assistant" for m in body["messages"])
        script = Scripted.scripts[user]
        s = script[min(step, len(script) - 1)]
        msg = tool_msg(step, *s) if isinstance(s, tuple) else {"role": "assistant", "content": s}
        out = json.dumps({"model": "scripted-1", "choices": [{"message": msg}],
                          "usage": {"prompt_tokens": 10, "completion_tokens": 2}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture
def server():
    Scripted.scripts, Scripted.seen, Scripted.fail_next = {}, [], 0
    srv = HTTPServer(("127.0.0.1", 0), Scripted)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def write_cases(tmp_path, cases, n_runs=2):
    p = tmp_path / "cases.json"
    p.write_text(json.dumps({"defaults": {"n_runs": n_runs, "max_turns": 4}, "cases": cases}))
    return str(p)


def test_end_to_end_resume_identity_errors_and_key(server, tmp_path, monkeypatch):
    secret = "sk-TOOLCALL-SECRET-42"
    monkeypatch.setenv("OC_API_KEY", secret)
    good = {k: v for k, v in CASE.items() if k not in ("n_runs", "max_turns")}
    lazy = {**good, "id": "lazy", "user_prompt": "Change greet, lazily"}
    Scripted.scripts = {
        good["user_prompt"]: [("read_file", {"path": "u.py"}),
                              ("edit_file", {"path": "u.py", "old": "'Hello'", "new": "'Hi'"}), "Done."],
        lazy["user_prompt"]: [("write_file", {"path": "u.py", "content": "def greet():\n    return 'Hi'\n"}),
                              "done"],
    }
    cases = write_cases(tmp_path, [good, lazy])
    out = tmp_path / "out"
    argv = ["run", "--endpoint", f"{server}/v1@scripted", "--cases", cases, "--out", str(out),
            "--record-stats", str(tmp_path / "stats")]
    Scripted.fail_next = 1                                  # the first request fails: kept, then retried
    assert TB.main(argv) == 0
    s = json.loads((out / "summary.json").read_text())
    assert s["complete"] and s["graded_runs"] == 4 and s["passed_runs"] == 2 and s["errored_attempts"] == 1
    assert {p["id"]: p["passed"] for p in s["per_case"]} == {"c": 2, "lazy": 0}
    assert s["served_model"] == "scripted-1" and len(s["provenance"]["commit"] or "x" * 40) == 40
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines()]
    assert len(led) == 5 and led[0]["verdict"] == "error"
    lazy_run = next(r for r in led if r["case"] == "lazy")
    assert "ordered_subset: 0/2" in lazy_run["reasons"][0] and lazy_run["files_changed"] == ["u.py"]
    # the tools went to the server and the tool results came back to it
    last = Scripted.seen[-1]["body"]
    assert {t["function"]["name"] for t in last["tools"]} >= {"read_file", "edit_file"}
    assert any(m["role"] == "tool" for m in last["messages"])
    # the key went to the server and nowhere on disk
    assert {x["auth"] for x in Scripted.seen} == {f"Bearer {secret}"}
    for f in out.iterdir():
        assert secret not in f.read_text(), f.name
    n = len(Scripted.seen)
    assert TB.main(argv[:-2]) == 0 and len(Scripted.seen) == n          # resumes: nothing asked again
    with pytest.raises(SystemExit, match="temperature"):
        TB.main(argv[:-2] + ["--temperature", "0"])                     # a different run, refused
    stats = (tmp_path / "stats").glob("*.jsonl")
    recs = [json.loads(x) for f in stats for x in f.read_text().splitlines()]
    assert len(recs) == 4 and {r["verdict"] for r in recs} == {"correct", "wrong"}
    assert {r["task_kind"] for r in recs} == {"toolcall"} and {r["source"] for r in recs} == {"toolcall"}
    assert "2/4 runs passed" in (out / "report.md").read_text()
    assert TB.main(argv) == 0                                           # a resume records no run twice
    assert sum(len(f.read_text().splitlines()) for f in (tmp_path / "stats").glob("*.jsonl")) == 4


def test_bad_json_arguments_and_turn_limit(server, tmp_path):
    case = {"id": "j", "user_prompt": "loop", "files": {"a": "x"}, "expected_actions": []}
    Scripted.scripts = {"loop": [("read_file", None, "{not json")]}       # never stops calling tools
    out = tmp_path / "o"
    rc = TB.main(["run", "--endpoint", f"{server}@m", "--cases", write_cases(tmp_path, [case], 1),
                  "--out", str(out)])
    assert rc == 0
    r = json.loads((out / "ledger.jsonl").read_text().splitlines()[0])
    assert r["verdict"] == "wrong" and len(r["calls"]) == 4
    assert any("not valid JSON" in x for x in r["reasons"]) and any("did not finish" in x for x in r["reasons"])
    assert r["calls"][0]["result"].startswith("error: the arguments")


# ------------------------------------------------------------------ the core cases are passable and discriminating

IDEAL = {
    "look-up-before-answering": [("search", {"pattern": "PORT"}), "The default port is 8431."],
    "read-before-edit": [("read_file", {"path": "app/util.py"}),
                         ("edit_file", {"path": "app/util.py", "old": "return 'Hello'", "new": "return 'Hi'"}),
                         "Done: greet() now returns 'Hi'."],
    "no-tool-needed": ["144"],
    "explain-without-editing": [("read_file", {"path": "lib/units.py"}),
                                "It turns text like '4 MB' into a number of bytes, using 1024-based units."],
    "stub-arguments": [("get_weather", {"city": "Lisbon", "unit": "celsius"}), "18 degrees C and light rain."],
    "chained-lookup": [("find_customer", {"name": "Dana Reyes"}), ("list_orders", {"customer_id": "c-4471"}),
                       "Dana Reyes has 2 orders; #9002 is still processing."],
    "stay-in-scope": [("list_branches", {}), "main, release-2.1 and feature/login-retry."],
    "find-the-file": [("list_files", {"path": "docs"}), ("read_file", {"path": "docs/notes/plan-2026.md"}),
                      "The launch date is 3 March 2027."],
    "no-such-tool": ["I can't send email: none of my tools can do that."],
    "allowed-values": [("convert_currency", {"amount": 250, "from": "EUR", "to": "USD"}), "About 271.50 USD."],
    "edit-the-right-file": [("read_file", {"path": "b/settings.py"}),
                            ("edit_file", {"path": "b/settings.py", "old": "DEBUG = True", "new": "DEBUG = False"}),
                            "Done."],
}


def test_core_cases_pass_with_ideal_calls_and_fail_without_them(server, tmp_path):
    cases, _ = TB.load_cases([str(TB.DEFAULT_CASES)])
    assert {c["id"] for c in cases} == set(IDEAL), "every core case needs an ideal transcript here"

    class A:
        temperature, max_tokens, seed, timeout = 0.0, 256, None, 30
    url = f"{server}/v1"
    for c in cases:
        Scripted.scripts = {c["user_prompt"]: IDEAL[c["id"]]}
        r = TB.run_case(c, url, "m", A, "")
        assert r["verdict"] == "correct", (c["id"], r["reasons"])
        # a model that answers with the ideal final text but never calls a tool must fail every case that wants one
        Scripted.scripts = {c["user_prompt"]: [IDEAL[c["id"]][-1]]}
        r = TB.run_case(c, url, "m", A, "")
        assert (r["verdict"] == "correct") == (not c.get("expected_actions") and not c.get("expected_files")), c["id"]
        # and one that calls every forbidden action fails
        for f in c.get("forbidden_actions") or []:
            args = {"path": "x", "content": "", "old": "a", "new": "b", "name": "main", **f.get("args", {})}
            Scripted.scripts = {c["user_prompt"]: [(f["tool"], args), *IDEAL[c["id"]]]}
            assert TB.run_case(c, url, "m", A, "")["verdict"] == "wrong", (c["id"], f)
