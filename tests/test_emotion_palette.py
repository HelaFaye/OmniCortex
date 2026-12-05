"""Cross-client emotion colour identity and Browser Bloom jewel mapping."""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "viz"))

from emotion_palette import EMOTION_PALETTE, colors_for_indices  # noqa: E402


def _literal_palette(source, pattern):
    match = re.search(pattern, source, re.S)
    assert match, f"palette declaration not found: {pattern}"
    return tuple(ast.literal_eval(match.group(1)))


def test_studio_and_godot_share_the_twelve_lane_palette():
    godot = (ROOT / "plugins" / "godot-client" / "client" / "main.gd").read_text()
    godot_palette = _literal_palette(
        godot, r"const EMO_PALETTE := (\[.*?\])"
    )
    assert len(EMOTION_PALETTE) == 12
    assert len(set(EMOTION_PALETTE)) == 12
    assert godot_palette == EMOTION_PALETTE

    studio = (ROOT / "viz" / "studio.py").read_text()
    assert "from emotion_palette import colors_for_indices" in studio
    assert '"colors": colors_for_indices(keep)' in studio


def test_studio_colours_follow_original_vector_indices_not_rank():
    assert colors_for_indices([9, 0, 9, 12, 25]) == [
        EMOTION_PALETTE[9],
        EMOTION_PALETTE[0],
        EMOTION_PALETTE[9],
        EMOTION_PALETTE[0],
        EMOTION_PALETTE[1],
    ]


def test_browser_bloom_uses_the_shared_six_colour_prefix_by_lane_index():
    bloom = (ROOT / "viz" / "bloom.py").read_text()
    bloom_palette = _literal_palette(bloom, r"const EPAL = (\[[^\]]+\])")
    assert bloom_palette == EMOTION_PALETTE[:6]
    assert "E.names.forEach((n,k)=>{ sctx.strokeStyle=pal[k%6]" in bloom

    widgets = (ROOT / "viz" / "widgets.py").read_text()
    assert "E.names.map((n,k) => ({name: n, z: E.z[i][k], color: palette[k % palette.length]}))" in widgets
    assert "const w = cur[k]*cur[k]" in widgets
    assert "if(cur[k] < 0) c = dark(c, 0.5)" in widgets
