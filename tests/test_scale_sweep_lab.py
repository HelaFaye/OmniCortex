import json
import shlex
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

from scale_sweep_lab import SweepEngine, parse_scales, scale_tag, wilson_interval, parse_eval_json, activation_profile_data


def test_scale_grid():
    assert parse_scales(0.2, 0.4, 0.1) == [0.2, 0.3, 0.4]
    assert parse_scales(0.8, 1.2, 0.1) == [0.8, 0.9, 1.0, 1.1, 1.2]


def test_scale_tag():
    assert scale_tag(0.2) == 'supp200'
    assert scale_tag(0.35) == 'supp350'
    assert scale_tag(1.0) == 'base100'
    assert scale_tag(1.2) == 'amp1200'


def test_wilson_interval():
    lo, hi = wilson_interval(80, 100)
    assert 0.70 < lo < 0.77
    assert 0.83 < hi < 0.89


def test_eval_json():
    d = parse_eval_json('{"correct":80,"total":100}')
    assert d['score'] == 0.8
    assert 0 < d['lower_ci'] < 0.8 < d['upper_ci'] < 1


def test_activation_profile(tmp_path):
    p = tmp_path / 'h.json'
    p.write_text(json.dumps({'n_layers': 3, 'n_neurons': 8, 'by_layer': {'0':[1,3], '2':[7]}}))
    d = activation_profile_data(str(p))
    assert d['n_layers'] == 3
    assert d['layers'][0]['selected'] == 2
    assert d['layers'][1]['selected'] == 0


def test_scale_sweep_evaluator_keeps_dynamic_paths_as_literal_argv(tmp_path, monkeypatch):
    marker = "scale-sweep-evaluator-shell-marker"
    monkeypatch.chdir(tmp_path)
    model = tmp_path / "base model.gguf"
    model.write_bytes(b"GGUF")
    profile = tmp_path / "profile with spaces.json"
    profile.write_text(json.dumps({
        "n_layers": 1, "n_neurons": 1, "by_layer": {"0": [0]}
    }))
    suppressor = tmp_path / "suppressor.py"
    suppressor.write_text(
        "import shutil, sys\na=sys.argv\n"
        "shutil.copyfile(a[a.index('--gguf')+1], a[a.index('--out')+1])\n"
    )
    evaluator = tmp_path / "sweep evaluator.py"
    evaluator.write_text(
        "import json, os, sys\n"
        "open(os.environ['CAPTURE'], 'w').write(json.dumps(sys.argv[1:]))\n"
        "print(json.dumps({'score': 0.9}))\n"
    )
    capture = tmp_path / "sweep-argv.json"
    monkeypatch.setenv("CAPTURE", str(capture))
    output_dir = tmp_path / f"sweep output $(touch {marker})"
    command = (
        f"{shlex.quote(sys.executable)} {shlex.quote(str(evaluator))} "
        '--model "{model}" --scale "{scale}" --baseline "{baseline}" '
        '--profile "{profile}"'
    )

    result = SweepEngine().run(
        model=str(model),
        profile=str(profile),
        output_dir=str(output_dir),
        scales=[0.5],
        scratch_policy="none",
        suppressor=str(suppressor),
        evaluator_cmd=command,
        baseline_score=0.8,
    )
    args = json.loads(capture.read_text())
    model_path = result["history"][0]["output"]

    assert result["history"][0]["score"] == 0.9
    assert args[args.index("--model") + 1] == model_path
    assert args[args.index("--profile") + 1] == str(profile)
    assert args[args.index("--scale") + 1] == "0.5"
    assert args[args.index("--baseline") + 1] == "0.8"
    assert not (tmp_path / marker).exists()
