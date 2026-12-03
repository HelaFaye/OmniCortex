"""Tests for the stdlib-only LittleBit integration boundary."""

import json
import struct
import sys
from pathlib import Path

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
    manifest_path = littlebit.write_manifest(root, inspection, training={"seed": 42})
    manifest = json.loads(manifest_path.read_text())
    assert manifest["upstream"]["commit"] == littlebit.UPSTREAM_COMMIT
    assert manifest["training"]["seed"] == 42
    assert any(item.get("sha256") for item in manifest["files"] if item["path"] == "model.safetensors")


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
        if argv[-2:] == ["rev-parse", "HEAD"]:
            output = littlebit.UPSTREAM_COMMIT + "\n"
        else:
            output = ""
        return type("Result", (), {"returncode": 0, "stdout": output, "stderr": ""})()

    monkeypatch.setattr(littlebit, "_run", fake_run)
    result = littlebit.validate_upstream(root)
    assert result["commit"] == littlebit.UPSTREAM_COMMIT
    assert len(calls) == 2


def test_validate_upstream_rejects_modified_checkout(tmp_path, monkeypatch):
    root = tmp_path / "littlebit"
    (root / "quantization" / "modules").mkdir(parents=True)
    for rel in ("main.py", "eval.py", "quantization/hub.py", "quantization/modules/littlebit.py"):
        (root / rel).write_text("# upstream")

    def fake_run(argv, **kwargs):
        if "rev-parse" in argv:
            output = littlebit.UPSTREAM_COMMIT + "\n"
        else:
            output = " M main.py\n"
        return type("Result", (), {"returncode": 0, "stdout": output, "stderr": ""})()

    monkeypatch.setattr(littlebit, "_run", fake_run)
    with pytest.raises(littlebit.LittleBitError, match="not clean"):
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
