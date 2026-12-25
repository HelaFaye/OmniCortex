"""Regression tests for the published LittleBit checkpoint smoke helpers."""
from __future__ import annotations

import json
import runpy
from pathlib import Path

import pytest


SMOKE = runpy.run_path(str(Path(__file__).with_name("littlebit_checkpoint_real_smoke.py")))
load_runner_hardware_record = SMOKE["load_runner_hardware_record"]
normalize_quantization_config = SMOKE["normalize_quantization_config"]
load_checkpoint_model = SMOKE["load_checkpoint_model"]
validate_loaded_littlebit_layers = SMOKE["validate_loaded_littlebit_layers"]


class _Tensor:
    def __init__(self, shape, dtype="float32", values=None):
        self.shape = tuple(shape)
        self.dtype = dtype
        self._values = list(values) if values is not None else []

    def tolist(self):
        return list(self._values)


class _FiniteResult:
    def all(self):
        return self

    def item(self):
        return True


class _Torch:
    int32 = "int32"

    @staticmethod
    def is_tensor(value):
        return isinstance(value, _Tensor)

    @staticmethod
    def isfinite(_value):
        return _FiniteResult()


class _LittleBitLinear:
    def __init__(self, dimensions):
        rank = dimensions["rank"]
        self.in_features = dimensions["in"]
        self.out_features = dimensions["out"]
        self.split_dim = rank
        self.residual = True
        self._binarized = True
        self._folded = True
        self.W_in = _Tensor((2 * rank, self.in_features))
        self.W_out = _Tensor((self.out_features, 2 * rank))
        factors = {
            "U": (self.out_features, rank),
            "V": (rank, self.in_features),
            "U_R": (self.out_features, rank),
            "V_R": (rank, self.in_features),
        }
        self._packed_cache = {}
        for name, shape in factors.items():
            self._packed_cache[f"{name}_shape"] = _Tensor((2,), "int64", shape)
            self._packed_cache[f"{name}_packed"] = _Tensor(
                (shape[0], (shape[1] + 31) // 32), "int32"
            )


class _Model:
    def __init__(self, modules):
        self._modules = modules

    def named_modules(self):
        return iter(self._modules)


def _fixture():
    per_layer = {
        "q_proj": {"in": 4, "out": 4, "rank": 2},
        "k_proj": {"in": 4, "out": 4, "rank": 2},
        "v_proj": {"in": 4, "out": 4, "rank": 2},
        "o_proj": {"in": 4, "out": 4, "rank": 2},
        "gate_proj": {"in": 4, "out": 6, "rank": 2},
        "up_proj": {"in": 4, "out": 6, "rank": 2},
        "down_proj": {"in": 6, "out": 4, "rank": 2},
    }
    modules = [
        (f"model.layers.0.{name}", _LittleBitLinear(dimensions))
        for name, dimensions in per_layer.items()
    ]
    return _Model(modules), {"layers": 1, "per_layer": per_layer}, modules



def test_checkpoint_smoke_forces_remote_code_disabled(tmp_path):
    class _FakeLittleBitModel:
        observed = None

        @classmethod
        def from_pretrained(cls, *args, **kwargs):
            cls.observed = {"args": args, "kwargs": kwargs}
            return object()

    class _FakeTorch:
        float32 = object()

    fake_hub = type("Hub", (), {"LittleBitModel": _FakeLittleBitModel})

    model = load_checkpoint_model(fake_hub, tmp_path, _FakeTorch)

    assert model is not None
    assert _FakeLittleBitModel.observed["kwargs"]["trust_remote_code"] is False
    assert _FakeLittleBitModel.observed["kwargs"]["device"] == "cpu"


def test_quantization_module_alias_is_normalized_in_authoritative_littlebit_config(tmp_path):
    checkpoint = tmp_path / "checkpoint"
    checkpoint.mkdir()
    littlebit_config = checkpoint / "littlebit_config.json"
    model_config = checkpoint / "config.json"
    littlebit_config.write_text(json.dumps({
        "quant_func": "smoothsign",
        "quant_mod": "littlebit",
    }), encoding="utf-8")
    model_config.write_text(json.dumps({
        "quant_func": "smoothsign",
        "quant_mod": "littlebit",
    }), encoding="utf-8")

    class _Functions:
        SmoothSign = object()
        STEBinary = object()

    class _Modules:
        LittleBitLinear = _LittleBitLinear

    report = normalize_quantization_config(checkpoint, _Functions(), _Modules())

    authoritative = json.loads(littlebit_config.read_text(encoding="utf-8"))
    fallback = json.loads(model_config.read_text(encoding="utf-8"))
    assert authoritative["quant_mod"] == "LittleBitLinear"
    assert fallback["quant_mod"] == "LittleBitLinear"
    assert "quant_mod:littlebit->LittleBitLinear" in report["littlebit_config.json"]["normalization"]
    assert "quant_mod:littlebit->LittleBitLinear" in report["config.json"]["normalization"]


def test_runner_hardware_record_is_parsed_and_schema_checked(tmp_path):
    path = tmp_path / "runner-hardware.json"
    path.write_text(json.dumps({
        "schema": "omnicortex.runner-hardware/1",
        "captured_at_utc": "2026-12-21T08:00:00+00:00",
    }), encoding="utf-8")

    record = load_runner_hardware_record(path)

    assert record["schema"] == "omnicortex.runner-hardware/1"
    assert record["captured_at_utc"] == "2026-12-21T08:00:00+00:00"


def test_runner_hardware_record_rejects_wrong_schema(tmp_path):
    path = tmp_path / "runner-hardware.json"
    path.write_text(json.dumps({
        "schema": "wrong/1",
        "captured_at_utc": "2026-12-21T08:00:00+00:00",
    }), encoding="utf-8")

    with pytest.raises(SystemExit, match="schema mismatch"):
        load_runner_hardware_record(path)


def test_loaded_model_integrity_checks_all_folded_packed_factors():
    model, rank_plan, _modules = _fixture()

    report = validate_loaded_littlebit_layers(model, _Torch, _LittleBitLinear, rank_plan)

    assert report["module_count"] == 7
    assert report["layers_per_projection"] == 1
    assert report["projection_counts"] == {name: 1 for name in rank_plan["per_layer"]}
    assert report["residual"] is True
    assert report["binarized"] is True
    assert report["folded"] is True
    assert report["packed_factor_shapes_validated"] is True


def test_loaded_model_integrity_rejects_a_wrong_saved_rank():
    model, rank_plan, modules = _fixture()
    modules[0][1].split_dim = 3

    with pytest.raises(SystemExit, match="split rank differs"):
        validate_loaded_littlebit_layers(model, _Torch, _LittleBitLinear, rank_plan)


def test_loaded_model_integrity_rejects_a_packed_factor_shape_mismatch():
    model, rank_plan, modules = _fixture()
    modules[0][1]._packed_cache["U_shape"] = _Tensor((2,), "int64", (99, 2))

    with pytest.raises(SystemExit, match="shape metadata differs"):
        validate_loaded_littlebit_layers(model, _Torch, _LittleBitLinear, rank_plan)
