"""GGUF readers must accept 2-D weights written with trailing unit dims.

llama.cpp's llama-quantize (seen at b13681) stores ffn_down as GGUF dims [n_ff, n_embd, 1, 1], so
GGUFReader hands back data shaped (1, 1, n_embd, row_bytes). The column norms and row slicing must
match the same matrix stored as plain 2-D.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import extract_activations_gguf as EAG  # noqa: E402
import neuron_attrib as NA  # noqa: E402

gguf = pytest.importorskip("gguf")
N_EMBD, N_FF, LAYERS = 64, 128, 2


def _write(path, mats, qtype, unit_dims):
    w = gguf.GGUFWriter(str(path), "llama")
    for layer, m in enumerate(mats):
        q = gguf.quants.quantize(m, qtype) if qtype != gguf.GGMLQuantizationType.F32 else m
        if unit_dims:
            q = q.reshape(1, 1, *q.shape)
        w.add_tensor(f"blk.{layer}.ffn_down.weight", q, raw_dtype=qtype)
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()


@pytest.mark.parametrize("qname", ["F32", "Q8_0", "Q4_0"])
def test_column_norms_and_rows_ignore_trailing_unit_dims(tmp_path, qname):
    qtype = getattr(gguf.GGMLQuantizationType, qname)
    rng = np.random.default_rng(0)
    mats = [rng.normal(size=(N_EMBD, N_FF)).astype(np.float32) for _ in range(LAYERS)]
    flat, padded = tmp_path / "flat.gguf", tmp_path / "padded.gguf"
    _write(flat, mats, qtype, unit_dims=False)
    _write(padded, mats, qtype, unit_dims=True)
    t = gguf.GGUFReader(str(padded)).tensors[0]
    assert [int(x) for x in t.shape] == [N_FF, N_EMBD, 1, 1]      # the layout llama-quantize now writes

    want = EAG.weight_col_norms(str(flat), LAYERS)
    got = EAG.weight_col_norms(str(padded), LAYERS)
    for layer in range(LAYERS):
        assert got[layer].shape == (N_FF,)
        np.testing.assert_allclose(got[layer], want[layer], rtol=1e-6)
    assert EAG.layer_norms(str(padded), LAYERS).shape == (LAYERS, N_FF)
    if qname == "F32":
        np.testing.assert_allclose(want[0], np.linalg.norm(mats[0], axis=0), rtol=1e-5)

    w_flat, w_pad = NA.GGUFWeights(str(flat)), NA.GGUFWeights(str(padded))
    np.testing.assert_allclose(w_pad.ffn(0, "down"), w_flat.ffn(0, "down"), rtol=1e-6)
    rows = [3, 10, 63]
    np.testing.assert_allclose(w_pad.get("blk.1.ffn_down.weight", rows=rows),
                               w_flat.get("blk.1.ffn_down.weight", rows=rows), rtol=1e-6)
    assert w_pad.get("blk.1.ffn_down.weight", rows=rows).shape == (len(rows), N_FF)


def test_non_matrix_ffn_down_is_rejected(tmp_path):
    path = tmp_path / "cube.gguf"
    w = gguf.GGUFWriter(str(path), "llama")
    w.add_tensor("blk.0.ffn_down.weight", np.zeros((2, N_EMBD, N_FF), np.float32))
    w.write_header_to_file()
    w.write_kv_data_to_file()
    w.write_tensors_to_file()
    w.close()
    with pytest.raises(SystemExit, match="not a 2D matrix"):
        EAG.weight_col_norms(str(path), 1)
