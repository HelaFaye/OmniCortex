"""Shared emotion-lane colours for Studio and the Godot client.

Colours identify positions in the source emotion-vector array, not strength ranks or canonical emotion concepts.
Registry identity colours are a separate semantic layer; unmapped vectors retain their lane colour. Browser Bloom uses the first six entries for its compact trace view.
"""

EMOTION_PALETTE = (
    "#FF4D1A",
    "#3D8BFF",
    "#1D9E75",
    "#E7B65C",
    "#B07CFF",
    "#C9C9D2",
    "#3BC9DB",
    "#F783AC",
    "#A9E34B",
    "#9775FA",
    "#FF8787",
    "#74C0FC",
)


def colors_for_indices(indices):
    """Return a stable palette colour for each original emotion-vector index."""
    return [EMOTION_PALETTE[int(index) % len(EMOTION_PALETTE)] for index in indices]
