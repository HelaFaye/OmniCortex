"""Tests for the stdlib-only LittleBit integration boundary."""

import json
import struct
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import littlebit  # noqa: E402


def _write_safetensors(path: Path, keys: list[str]) -> None:
    header = {}
    for index, key in enumerate(keys):
        header[key] = {
            "dtype": "I32" if key.endswith(("_packed", "_shape")) else "F32",
            "shape": [1],
            "data_offsets": [index * 4, (index + 1) * 4],
        }
    encoded = json.dumps(header, separators=(",", ":")).encode("utf-8")
    encoded += b" " * ((8 - len(encoded) % 8) % 8)
    path.write_bytes(struct.pack("<Q", len(encoded)) + encoded + b"\x00" * (4 * len(keys)))


def _checkpoint(tmp_path: Path, *, shape_key: bool = True) -> Path:
    root = tmp_path / "checkpoint"
    root.mkdir()
    (root / "littlebit_config.json").write_text(json.dumps({
        "quant_func": "SmoothSign",
        "eff_bit": 0.5,
        "split_dim": 64,
        "residual": True,
        "kv_factor": 1.0,
        "min_split_dim": 8,
        "use_itq": True,
        "itq_n_iter": 50,
    }))
    (root / "config.json").write_text(json.dumps({
        "model_type": "llama",
        "_name_or_path": "example/base-model",
    }))
    keys = ["model.layers.0.mlp.down_proj.U_packed"]
    if shape_key:
        keys.append("model.layers.0.mlp.down_proj.U_shape")
    _write_safetensors(root / "model.safetensors", keys)
    return root


def test_inspect_reads_metadata_and_safetensors_header_only(tmp_path):
    root = _checkpoint(tmp_path)
    report = littlebit.inspect_checkpoint(root)

    assert report["format"] == "littlebit-hf-packed"
    assert report["model_type"] == "llama"
    assert report["base_model"] == "example/base-model"
    assert report["quantization"]["eff_bit"] == 0.5
    assert report["quantization"]["use_itq"] is True
    assert report["packed_factor_tensor_count"] == 1
    assert report["packed_format_valid"] is True
    assert all("sha256" not in item for item in report["files"] if item["path"] == "model.safetensors")


def test_inspect_accepts_upstream_null_eff_bit_and_split_dim(tmp_path):
    root = _checkpoint(tmp_path)
    config_path = root / "littlebit_config.json"
    config = json.loads(config_path.read_text())
    config["eff_bit"] = None
    config["split_dim"] = None
    config_path.write_text(json.dumps(config))

    report = littlebit.inspect_checkpoint(root)

    assert report["quantization"]["eff_bit"] is None
    assert report["quantization"]["split_dim"] is None
    assert report["quantization"]["min_split_dim"] == 8


def test_littlebit_real_smoke_loads_published_per_projection_rank_plan(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "tests"))
    import littlebit_checkpoint_real_smoke as smoke  # noqa: PLC0415

    summary = {
        "training_commit": "e593d6553ef640d0a09ce85f49fc31d4f73286b6",
        "plan": {
            "layers": 28,
            "per_layer": {
                "q_proj": {"in": 1024, "out": 2048, "rank": 128},
                "k_proj": {"in": 1024, "out": 1024, "rank": 128},
                "v_proj": {"in": 1024, "out": 1024, "rank": 128},
                "o_proj": {"in": 2048, "out": 1024, "rank": 128},
                "gate_proj": {"in": 1024, "out": 3072, "rank": 256},
                "up_proj": {"in": 1024, "out": 3072, "rank": 256},
                "down_proj": {"in": 3072, "out": 1024, "rank": 256},
            },
        },
    }
    (tmp_path / "summary.json").write_text(json.dumps(summary))

    result = smoke.load_checkpoint_rank_plan(tmp_path)

    assert result["layers"] == 28
    assert result["training_commit"] == summary["training_commit"]
    assert result["per_layer"]["q_proj"]["rank"] == 128
    assert result["per_layer"]["gate_proj"]["rank"] == 256
    assert len(result["sha256"]) == 64


def test_littlebit_real_smoke_rejects_incomplete_rank_plan(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "tests"))
    import littlebit_checkpoint_real_smoke as smoke  # noqa: PLC0415

    (tmp_path / "summary.json").write_text(json.dumps({
        "plan": {"layers": 28, "per_layer": {"q_proj": {"in": 1024, "out": 2048, "rank": 128}}}
    }))

    with pytest.raises(SystemExit, match="unsupported checkpoint projection plan"):
        smoke.load_checkpoint_rank_plan(tmp_path)

def test_littlebit_real_smoke_normalizes_published_tokenizer_config(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "tests"))
    import littlebit_checkpoint_real_smoke as smoke  # noqa: PLC0415

    original = {
        "tokenizer_class": "Qwen2Tokenizer",
        "extra_special_tokens": ["<|im_start|>", "<|im_end|>"],
        "model_max_length": 131072,
    }
    path = tmp_path / "tokenizer_config.json"
    path.write_text(json.dumps(original))

    result = smoke.normalize_tokenizer_config(tmp_path)
    normalized = json.loads(path.read_text())

    assert result["schema_normalized"] is True
    assert result["normalization"] == "extra_special_tokens(list)->additional_special_tokens(list)"
    assert result["source_sha256"] != result["normalized_sha256"]
    assert "extra_special_tokens" not in normalized
    assert normalized["additional_special_tokens"] == original["extra_special_tokens"]
    assert normalized["model_max_length"] == 131072


def test_littlebit_real_smoke_rejects_conflicting_special_token_lists(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "tests"))
    import littlebit_checkpoint_real_smoke as smoke  # noqa: PLC0415

    path = tmp_path / "tokenizer_config.json"
    path.write_text(json.dumps({
        "extra_special_tokens": ["<|im_start|>"],
        "additional_special_tokens": ["<|im_end|>"],
    }))

    with pytest.raises(SystemExit, match="conflicting"):
        smoke.normalize_tokenizer_config(tmp_path)


def test_littlebit_real_smoke_resolves_checkpoint_symbols_case_insensitively():
    import sys
    from types import SimpleNamespace

    sys.path.insert(0, str(ROOT / "tests"))
    import littlebit_checkpoint_real_smoke as smoke  # noqa: PLC0415

    exports = SimpleNamespace(SmoothSign=object(), STEBinary=object())
    modules = SimpleNamespace(LittleBitLinear=object(), littlebit=object())
    assert smoke.resolve_export_name(exports, "smoothsign", "quant_func") == "SmoothSign"
    assert smoke.resolve_export_name(exports, "STEBinary", "quant_func") == "STEBinary"
    assert smoke.resolve_export_name(modules, "littlebit", "quant_mod") == "LittleBitLinear"


def test_littlebit_real_smoke_normalizes_quantization_symbol_names(tmp_path):
    import sys
    from types import SimpleNamespace

    sys.path.insert(0, str(ROOT / "tests"))
    import littlebit_checkpoint_real_smoke as smoke  # noqa: PLC0415

    (tmp_path / "littlebit_config.json").write_text(json.dumps({"quant_func": "smoothsign"}))
    (tmp_path / "config.json").write_text(json.dumps({"quant_func": "smoothsign", "quant_mod": "littlebit"}))
    functions = SimpleNamespace(SmoothSign=object())
    modules = SimpleNamespace(LittleBitLinear=object())

    result = smoke.normalize_quantization_config(tmp_path, functions, modules)
    littlebit_config = json.loads((tmp_path / "littlebit_config.json").read_text())
    model_config = json.loads((tmp_path / "config.json").read_text())

    assert result["littlebit_config.json"]["schema_normalized"] is True
    assert result["config.json"]["schema_normalized"] is True
    assert littlebit_config["quant_func"] == "SmoothSign"
    assert model_config["quant_func"] == "SmoothSign"
    assert model_config["quant_mod"] == "LittleBitLinear"

def test_inspect_hashes_weight_shards_only_when_requested(tmp_path):
    root = _checkpoint(tmp_path)
    report = littlebit.inspect_checkpoint(root, hash_weights=True)
    weight = next(item for item in report["files"] if item["path"] == "model.safetensors")
    assert len(weight["sha256"]) == 64


def test_inspect_rejects_missing_shape_metadata(tmp_path):
    root = _checkpoint(tmp_path, shape_key=False)
    with pytest.raises(littlebit.LittleBitError, match="without matching shape"):
        littlebit.inspect_checkpoint(root)


def test_inspect_rejects_non_littlebit_checkpoint(tmp_path):
    root = tmp_path / "ordinary-model"
    root.mkdir()
    (root / "config.json").write_text(json.dumps({"model_type": "llama"}))
    with pytest.raises(littlebit.LittleBitError, match="littlebit_config.json"):
        littlebit.inspect_checkpoint(root)


def test_inspect_rejects_invalid_effective_bit_count(tmp_path):
    root = _checkpoint(tmp_path)
    config = json.loads((root / "littlebit_config.json").read_text())
    config["eff_bit"] = 0
    (root / "littlebit_config.json").write_text(json.dumps(config))
    with pytest.raises(littlebit.LittleBitError, match="eff_bit"):
        littlebit.inspect_checkpoint(root)


def test_inspect_accepts_sharded_index_and_checks_shape_keys(tmp_path):
    root = tmp_path / "sharded"
    root.mkdir()
    (root / "littlebit_config.json").write_text(json.dumps({"eff_bit": 0.8}))
    (root / "config.json").write_text(json.dumps({"model_type": "qwen2"}))
    _write_safetensors(root / "model-00001-of-00001.safetensors", [
        "model.layers.0.mlp.down_proj.V_packed",
        "model.layers.0.mlp.down_proj.V_shape",
    ])
    weight_map = {
        "model.layers.0.mlp.down_proj.V_packed": "model-00001-of-00001.safetensors",
        "model.layers.0.mlp.down_proj.V_shape": "model-00001-of-00001.safetensors",
    }
    (root / "model.safetensors.index.json").write_text(json.dumps({"weight_map": weight_map}))
    assert littlebit.inspect_checkpoint(root)["packed_factor_tensor_count"] == 1


def test_inspect_rejects_index_keys_missing_from_shard_header(tmp_path):
    root = tmp_path / "bad-index"
    root.mkdir()
    (root / "littlebit_config.json").write_text(json.dumps({"eff_bit": 0.8}))
    (root / "config.json").write_text(json.dumps({"model_type": "llama"}))
    _write_safetensors(root / "model-00001-of-00001.safetensors", [
        "model.layers.0.mlp.down_proj.U_shape",
    ])
    weight_map = {
        "model.layers.0.mlp.down_proj.U_packed": "model-00001-of-00001.safetensors",
        "model.layers.0.mlp.down_proj.U_shape": "model-00001-of-00001.safetensors",
    }
    (root / "model.safetensors.index.json").write_text(json.dumps({"weight_map": weight_map}))
    with pytest.raises(littlebit.LittleBitError, match="keys absent"):
        littlebit.inspect_checkpoint(root)


def test_manifest_records_upstream_pin_and_weight_hashes(tmp_path):
    root = _checkpoint(tmp_path)
    inspection = littlebit.inspect_checkpoint(root, hash_weights=True)
    manifest_path = littlebit.write_manifest(
        root, inspection, training={"seed": 42}, provenance={"model_source": {"resolved_revision": "a" * 40}}
    )
    manifest = json.loads(manifest_path.read_text())
    assert manifest["upstream"]["commit"] == littlebit.UPSTREAM_COMMIT
    assert manifest["training"]["seed"] == 42
    assert manifest["provenance"]["model_source"]["resolved_revision"] == "a" * 40
    assert any(item.get("sha256") for item in manifest["files"] if item["path"] == "model.safetensors")



def test_fingerprint_directory_is_stable_and_detects_content_changes(tmp_path):
    root = tmp_path / "tree"
    root.mkdir()
    (root / "b.bin").write_bytes(b"beta")
    (root / "a.bin").write_bytes(b"alpha")
    first = littlebit.fingerprint_directory(root)
    second = littlebit.fingerprint_directory(root)
    assert first["tree_sha256"] == second["tree_sha256"]
    assert [item["path"] for item in first["files"]] == ["a.bin", "b.bin"]
    assert first["file_count"] == 2
    (root / "a.bin").write_bytes(b"changed")
    third = littlebit.fingerprint_directory(root)
    assert third["tree_sha256"] != first["tree_sha256"]


def test_resolve_training_model_source_fingerprints_local_snapshot(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text('{"model_type":"llama"}')
    (model / "model.safetensors").write_bytes(b"weights")
    result = littlebit.resolve_training_model_source(
        sys.executable, str(model), None, tmp_path
    )
    assert result["source"] == "local-directory"
    assert result["path"] == str(model.resolve())
    assert result["resolved_revision"] is None
    assert len(result["content"]["tree_sha256"]) == 64
    assert len(next(item for item in result["content"]["files"] if item["path"] == "model.safetensors")["sha256"]) == 64


def test_resolve_training_model_source_pins_hub_id_to_snapshot_commit(tmp_path, monkeypatch):
    snapshot = tmp_path / "hub-snapshot"
    snapshot.mkdir()
    (snapshot / "config.json").write_text('{"model_type":"llama"}')
    (snapshot / "model.safetensors").write_bytes(b"hub weights")
    revision = "0123456789abcdef0123456789abcdef01234567"
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({
                "repository": "org/model",
                "requested_revision": "release",
                "resolved_revision": revision,
                "snapshot_path": str(snapshot),
            }) + "\n",
            stderr="",
        )

    monkeypatch.setattr(littlebit, "_run", fake_run)
    result = littlebit.resolve_training_model_source(
        "littlebit-python", "org/model", "release", tmp_path
    )
    assert result["source"] == "huggingface-hub"
    assert result["resolved_revision"] == revision
    assert result["requested_revision"] == "release"
    assert result["path"] == str(snapshot.resolve())
    assert calls[0][0][-2:] == ["org/model", "release"]


def test_resolve_training_model_source_rejects_revision_for_local_path(tmp_path):
    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text('{"model_type":"llama"}')
    with pytest.raises(littlebit.LittleBitError, match="local model directories"):
        littlebit.resolve_training_model_source(
            sys.executable, str(model), "main", tmp_path
        )


def test_resolve_training_dataset_cache_uses_pinned_upstream_key(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    cache = data_root / "c4_wiki" / "abc1234"
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({
                "cache_path": str(cache),
                "tokenizer_cache_key": "abc1234",
                "tokenizer_hash_input_sha256": "f" * 64,
            }) + "\n",
            stderr="",
        )

    monkeypatch.setattr(littlebit, "_run", fake_run)
    result = littlebit.resolve_training_dataset_cache(
        "littlebit-python", tmp_path, tmp_path / "model", data_root, "c4_wiki"
    )
    assert result["tokenizer_cache_key"] == "abc1234"
    assert Path(result["cache_path"]) == cache.resolve()
    assert calls[0][1]["cwd"] == tmp_path
    assert "from utils.datautils import load_tokenizer" in calls[0][0][2]


def test_resolve_training_dataset_cache_rejects_path_outside_data_root(tmp_path, monkeypatch):
    outside = tmp_path / "outside" / "cache"
    outside.mkdir(parents=True)

    def fake_run(argv, **kwargs):
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({
                "cache_path": str(outside),
                "tokenizer_cache_key": "abc1234",
            }) + "\n",
            stderr="",
        )

    monkeypatch.setattr(littlebit, "_run", fake_run)
    with pytest.raises(littlebit.LittleBitError, match="outside --data-root"):
        littlebit.resolve_training_dataset_cache(
            "littlebit-python", tmp_path, tmp_path / "model", tmp_path / "data", "c4_wiki"
        )

def test_train_environment_refuses_accelerators_without_bf16(monkeypatch):
    monkeypatch.setattr(littlebit, "probe_python", lambda *args: {
        "modules": {name: True for name in ["torch", "transformers", "datasets", "deepspeed", "accelerate", "safetensors", "sentencepiece", "tensorboardX"]},
        "cuda_available": True,
        "bf16_supported": False,
        "torch": "2.x",
    })
    with pytest.raises(littlebit.LittleBitError, match="hard-codes BF16"):
        littlebit.check_environment(sys.executable, "train")


def test_eval_command_targets_upstream_eval_script(tmp_path):
    upstream_path = tmp_path / "upstream"
    upstream_path.mkdir()
    args = type("Args", (), {
        "model_id": "runs/littlebit-checkpoint",
        "ppl_task": "wikitext2,c4",
        "zeroshot_task": "boolq,piqa",
        "seqlen": 2048,
        "batch_size": 2,
        "num_fewshot": 0,
        "limit": 10,
        "use_accelerator": False,
        "fp_eval": False,
    })()
    command = littlebit.build_eval_command(
        args, {"path": str(upstream_path), "commit": littlebit.UPSTREAM_COMMIT}, sys.executable
    )
    assert command[1] == str(upstream_path / "eval.py")
    assert command[command.index("--ppl_task") + 1] == "wikitext2,c4"
    assert command[command.index("--batch_size") + 1] == "2"



@pytest.mark.parametrize(
    "origin",
    [
        "https://github.com/HelaFaye/LittleBit",
        "https://github.com/HelaFaye/LittleBit.git",
        "git@github.com:HelaFaye/LittleBit.git",
        "ssh://git@github.com/HelaFaye/LittleBit.git",
        "HTTPS://GITHUB.COM/HELAFAYE/LITTLEBIT/",
    ],
)
def test_normalized_github_repository_accepts_fork_remote_forms(origin):
    assert littlebit._normalized_github_repository(origin) == "https://github.com/helafaye/littlebit"


def test_littlebit_checkpoint_workflow_uses_the_wrapper_pin():
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text()
    start = workflow.index("  littlebit-hf-real-checkpoint:")
    end = workflow.index("\n  littlebit-gguf-real-import:", start)
    section = workflow[start:end]
    assert "repository: HelaFaye/LittleBit" in section
    assert f"LITTLEBIT_UPSTREAM_COMMIT: {littlebit.UPSTREAM_COMMIT}" in section
    assert f"ref: {littlebit.UPSTREAM_COMMIT}" in section

def test_validate_upstream_requires_exact_revision_and_clean_checkout(tmp_path, monkeypatch):
    root = tmp_path / "littlebit"
    (root / "quantization" / "modules").mkdir(parents=True)
    (root / "quantization" / "hub.py").write_text("# upstream")
    (root / "quantization" / "modules" / "littlebit.py").write_text("# upstream")
    (root / "main.py").write_text("# upstream")
    (root / "eval.py").write_text("# upstream")

    calls = []

    def fake_run(argv, **kwargs):
        calls.append(argv)
        if argv[-3:] == ["remote", "get-url", "origin"]:
            output = littlebit.UPSTREAM_REPOSITORY + "\n"
        elif argv[-2:] == ["rev-parse", "HEAD"]:
            output = littlebit.UPSTREAM_COMMIT + "\n"
        else:
            output = ""
        return type("Result", (), {"returncode": 0, "stdout": output, "stderr": ""})()

    monkeypatch.setattr(littlebit, "_run", fake_run)
    result = littlebit.validate_upstream(root)
    assert result["commit"] == littlebit.UPSTREAM_COMMIT
    assert result["repository"] == littlebit.UPSTREAM_REPOSITORY
    assert len(calls) == 3


def test_validate_upstream_rejects_modified_checkout(tmp_path, monkeypatch):
    root = tmp_path / "littlebit"
    (root / "quantization" / "modules").mkdir(parents=True)
    for rel in ("main.py", "eval.py", "quantization/hub.py", "quantization/modules/littlebit.py"):
        (root / rel).write_text("# upstream")

    def fake_run(argv, **kwargs):
        if argv[-3:] == ["remote", "get-url", "origin"]:
            output = littlebit.UPSTREAM_REPOSITORY + "\n"
        elif "rev-parse" in argv:
            output = littlebit.UPSTREAM_COMMIT + "\n"
        else:
            output = " M main.py\n"
        return type("Result", (), {"returncode": 0, "stdout": output, "stderr": ""})()

    monkeypatch.setattr(littlebit, "_run", fake_run)
    with pytest.raises(littlebit.LittleBitError, match="not clean"):
        littlebit.validate_upstream(root)



def test_validate_upstream_rejects_non_fork_origin(tmp_path, monkeypatch):
    root = tmp_path / "littlebit"
    (root / "quantization" / "modules").mkdir(parents=True)
    for rel in ("main.py", "eval.py", "quantization/hub.py", "quantization/modules/littlebit.py"):
        (root / rel).write_text("# upstream")

    def fake_run(argv, **kwargs):
        if argv[-3:] == ["remote", "get-url", "origin"]:
            output = "https://github.com/SamsungLabs/LittleBit.git\n"
        else:
            output = ""
        return type("Result", (), {"returncode": 0, "stdout": output, "stderr": ""})()

    monkeypatch.setattr(littlebit, "_run", fake_run)
    with pytest.raises(littlebit.LittleBitError, match="expected the maintained fork"):
        littlebit.validate_upstream(root)

def test_train_command_uses_deepspeed_launcher_and_explicit_littlebit2_flag(tmp_path):
    upstream_path = tmp_path / "upstream"
    upstream_path.mkdir()
    args = type("Args", (), {
        "save_dir": str(tmp_path / "runs"),
        "data_root": str(tmp_path / "data"),
        "f_name": "qwen-lb2",
        "ds_config_path": None,
        "num_gpus": 1,
        "seed": 123,
        "model_id": "Qwen/Qwen2.5-0.5B",
        "dataset": "c4_wiki",
        "num_train_epochs": 1.0,
        "per_device_train_batch_size": 1,
        "gradient_accumulation_steps": 1,
        "warmup_ratio": 0.03,
        "lr": 2e-5,
        "l2l_loss_scale": 10.0,
        "report": "tensorboard",
        "quant_func": "SmoothSign",
        "residual": False,
        "split_dim": 1024,
        "eff_bit": 0.5,
        "kv_factor": 1.0,
        "min_split_dim": 8,
        "use_itq": True,
        "itq_n_iter": 30,
    })()
    command, output = littlebit.build_train_command(
        args, {"path": str(upstream_path), "commit": littlebit.UPSTREAM_COMMIT}, sys.executable
    )
    assert command[:3] == [sys.executable, "-m", "deepspeed.launcher.runner"]
    assert "--use_itq" in command
    assert command[command.index("--use_itq") + 1] == "true"
    assert "--eff_bit" in command and command[command.index("--eff_bit") + 1] == "0.5"
    assert output == (tmp_path / "runs" / "qwen-lb2").resolve()


def test_train_command_rejects_output_name_with_path_components(tmp_path):
    upstream_path = tmp_path / "upstream"
    upstream_path.mkdir()
    args = type("Args", (), {
        "save_dir": str(tmp_path / "runs"),
        "data_root": str(tmp_path / "data"),
        "f_name": "../escaped",
        "ds_config_path": None,
    })()
    with pytest.raises(littlebit.LittleBitError, match="single directory name"):
        littlebit.build_train_command(
            args, {"path": str(upstream_path), "commit": littlebit.UPSTREAM_COMMIT}, sys.executable
        )


def test_model_identifier_resolves_existing_local_directory(tmp_path):
    model = tmp_path / "local-model"
    model.mkdir()
    assert littlebit._resolve_model_identifier(str(model)) == str(model.resolve())
    assert littlebit._resolve_model_identifier("org/model-name") == "org/model-name"


def test_cli_help_does_not_import_optional_ml_stack():
    result = littlebit._run([sys.executable, str(ROOT / "scripts" / "littlebit.py"), "train", "--help"])
    assert result.returncode == 0
    assert "--use-itq" in result.stdout
    assert "--eff-bit" in result.stdout
    assert "--trust-remote-code" in result.stdout
    assert "--model-revision" in result.stdout



@pytest.mark.parametrize(
    ("command", "required_args"),
    [
        ("train", ["--upstream", "unused", "--model-id", "org/model", "--save-dir", "runs"]),
        ("evaluate", ["--upstream", "unused", "--model-id", "org/model"]),
    ],
)
def test_model_code_execution_is_default_denied_before_upstream_access(
    command, required_args, monkeypatch, capsys
):
    accessed = []
    monkeypatch.setattr(littlebit, "validate_upstream", lambda value: accessed.append(value))
    result = littlebit.main([command, *required_args])
    captured = capsys.readouterr()

    assert result == 2
    assert "--trust-remote-code" in captured.err
    assert "not a sandbox" in captured.err
    assert accessed == []


@pytest.mark.parametrize(
    ("command", "required_args"),
    [
        ("train", ["--upstream", "unused", "--model-id", "org/model", "--save-dir", "runs"]),
        ("evaluate", ["--upstream", "unused", "--model-id", "org/model"]),
    ],
)
def test_model_code_execution_opt_in_reaches_upstream_validation(
    command, required_args, monkeypatch, capsys
):
    accessed = []

    def reached_validation(value):
        accessed.append(value)
        raise littlebit.LittleBitError("reached upstream validation")

    monkeypatch.setattr(littlebit, "validate_upstream", reached_validation)
    result = littlebit.main([command, *required_args, "--trust-remote-code"])
    captured = capsys.readouterr()

    assert result == 2
    assert accessed == ["unused"]
    assert "reached upstream validation" in captured.err
