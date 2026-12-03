import json, shlex, tempfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from adaptive_tuner import AdaptiveTuner,LocalWorkerClient,parse_eval,wilson_interval

def test_wilson():
 lo,hi=wilson_interval(50,100);assert 0<lo<.5<hi<1

def test_parse():
 x=parse_eval({'correct':8,'total':10});assert x['score']==.8 and 'lower_ci' in x

def test_adaptive_local_client():
 class C:
  def __init__(self):self.calls=[]
  def submit(self,j): self.calls.append(j); return {'status':'completed','scale':j['scale'],'score':1-abs(j['scale']-.37),'correct':99,'total':100,'upper_ci':.99,'lower_ci':.97}
  def wait(self,j): return j
 with tempfile.TemporaryDirectory() as d:
  r=AdaptiveTuner(Path(d)/'state.json').run(client=C(),minimum=.1,maximum=.9,initial_step=.2,autotune_resolution=.05,batch_size=2,margin_of_error=.01,max_batches=5)
  assert r['status'] in {'resolution_reached','max_batches_reached','margin_reached'}
  assert len(r['results'])>=2

def test_state_resume_file():
 with tempfile.TemporaryDirectory() as d:
  p=Path(d)/'state.json';AdaptiveTuner(p)._save();assert p.exists();assert json.loads(p.read_text())['version']==2

def test_batches_narrow_after_each_batch():
 class C:
  def __init__(self): self.scales=[]
  def submit(self,j):
   self.scales.append(j['scale']); return {'status':'completed','scale':j['scale'],'score':1-abs(j['scale']-.35),'correct':90,'total':100}
  def wait(self,j): return j
 with tempfile.TemporaryDirectory() as d:
  c=C(); r=AdaptiveTuner(Path(d)/'s.json').run(client=c,minimum=.1,maximum=.9,initial_step=.2,autotune_resolution=.05,batch_size=3,margin_of_error=.0,max_batches=3)
  batches=r['batches']
  assert len(batches)>=2
  assert batches[1]['hi']-batches[1]['lo'] < batches[0]['hi']-batches[0]['lo']

def test_adaptive_resume_uses_next_interval():
 class C:
  def __init__(self): self.scales=[]
  def submit(self,j): self.scales.append(j['scale']); return {'status':'completed','scale':j['scale'],'score':1-abs(j['scale']-.62)}
  def wait(self,j): return j
 with tempfile.TemporaryDirectory() as d:
  state=Path(d)/'state.json'; c=C(); r=AdaptiveTuner(state).run(client=c,minimum=.0,maximum=1.0,initial_step=.25,autotune_resolution=.01,batch_size=3,margin_of_error=.0,max_batches=1)
  next_lo,next_hi=r['next_interval']
  c2=C(); r2=AdaptiveTuner(state).run(client=c2,minimum=.0,maximum=1.0,initial_step=.25,autotune_resolution=.01,batch_size=3,margin_of_error=.0,max_batches=1)
  assert c2.scales
  assert all(next_lo <= x <= next_hi for x in c2.scales)


def test_local_evaluator_keeps_dynamic_paths_as_literal_argv(tmp_path, monkeypatch):
    marker = "adaptive-evaluator-shell-marker"
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "source model.gguf"
    source.write_bytes(b"GGUF")
    profile = tmp_path / "profile with spaces.json"
    profile.write_text("{}")
    suppressor = tmp_path / "suppressor.py"
    suppressor.write_text(
        "import shutil, sys\na=sys.argv\n"
        "shutil.copyfile(a[a.index('--gguf')+1], a[a.index('--out')+1])\n"
    )
    evaluator = tmp_path / "evaluator with spaces.py"
    evaluator.write_text(
        "import json, os, sys\n"
        "open(os.environ['CAPTURE'], 'w').write(json.dumps(sys.argv[1:]))\n"
        "print(json.dumps({'score': 0.9}))\n"
    )
    capture = tmp_path / "argv.json"
    monkeypatch.setenv("CAPTURE", str(capture))
    output_dir = tmp_path / f"candidates $(touch {marker})"
    output_dir.mkdir(parents=True)
    command = (
        f"{shlex.quote(sys.executable)} {shlex.quote(str(evaluator))} "
        "--model {model} --scale {scale} --profile {profile}"
    )
    client = LocalWorkerClient(
        str(source), str(profile), str(suppressor), str(output_dir),
        evaluator_cmd=command,
    )

    result = client.submit({"scale": 0.5, "timeout": 30})
    assert result["status"] == "completed", result
    model_path = result["model"]
    assert result["score"] == 0.9
    args = json.loads(capture.read_text())
    assert args[args.index("--model") + 1] == model_path
    assert args[args.index("--profile") + 1] == str(profile)
    assert args[args.index("--scale") + 1] == "0.5"
    assert not (tmp_path / marker).exists()
