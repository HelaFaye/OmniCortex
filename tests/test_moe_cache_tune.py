"""moe_cache_tune.py: runs llama.cpp's tuner on the right command and keeps its pick as engine options."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import moe_cache_tune as MT  # noqa: E402


def fake_llama(tmp_path, share=True):
    llama = tmp_path / "llama"
    (llama / "build" / "bin").mkdir(parents=True)
    (llama / "scripts").mkdir()
    server = llama / "build" / "bin" / "llama-server"
    flags = "--moe-cache-mib N\\n" + ("--moe-cache-cpu-share F\\n" if share else "")
    server.write_text(f"#!{sys.executable}\nprint('{flags}')\n")
    server.chmod(0o755)
    (llama / "scripts" / "moe-cache-tune.py").write_text(
        "import sys, json\n"
        f"open({str(tmp_path / 'argv.json')!r}, 'w').write(json.dumps(sys.argv[1:]))\n"
        "print('| mib | share | t/s |')\n"
        "print('recommended: `--moe-cache-mib 6144 --moe-cache-cpu-share 0.8` (41.2 t/s, 37.0 with share 0)')\n")
    model = tmp_path / "m.gguf"
    model.write_bytes(b"GGUF")
    return llama, model


def test_runs_the_tuner_and_keeps_its_pick(tmp_path):
    llama, model = fake_llama(tmp_path)
    rc = MT.main(["--model", str(model), "--out", str(tmp_path / "o"), "--llama", str(llama), "--threads", "8",
                  "--load-mode", "dio", "--max-mib", "8000"])
    assert rc == 0
    argv = json.loads((tmp_path / "argv.json").read_text())
    i = argv.index("--")
    assert argv[:i][-2:] == ["--max-mib", "8000"] and argv[i + 2:i + 4] == ["-m", str(model)]
    assert "-cmoe" in argv and argv[argv.index("-lm") + 1] == "dio" and argv[argv.index("-t") + 1] == "8"
    rec = json.loads((tmp_path / "o" / "moe-cache.json").read_text())["engine_options"]
    assert rec == {"cpu_moe": True, "moe_cache_mib": 6144, "moe_cache_cpu_share": 0.8}


def test_a_build_without_the_cpu_share_keeps_the_size_only(tmp_path):
    llama, model = fake_llama(tmp_path, share=False)
    assert MT.main(["--model", str(model), "--out", str(tmp_path / "o"), "--llama", str(llama),
                    "--n-cpu-moe", "20"]) == 0
    rec = json.loads((tmp_path / "o" / "moe-cache.json").read_text())["engine_options"]
    assert rec == {"cpu_moe": False, "n_cpu_moe": 20, "moe_cache_mib": 6144}


def test_refuses_a_build_without_the_cache(tmp_path):
    llama, model = fake_llama(tmp_path)
    (llama / "build" / "bin" / "llama-server").write_text(f"#!{sys.executable}\nprint('-ngl N')\n")
    assert MT.main(["--model", str(model), "--out", str(tmp_path / "o"), "--llama", str(llama)]) == 2


def test_parse():
    assert MT.parse("x\nrecommended: `--moe-cache-mib 512 --moe-cache-cpu-share 0` (3 t/s)") == \
        {"moe_cache_mib": 512, "moe_cache_cpu_share": 0.0}
    assert MT.parse("nothing") is None
