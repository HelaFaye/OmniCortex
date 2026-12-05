"""Carry a direction through a fitted Concept Translation bridge: W @ v, normalised."""
import argparse
import json

import numpy as np


def translate(bridge, vector):
    W = bridge["W"]
    vector = np.asarray(vector, dtype=np.float64).reshape(-1)
    if vector.shape[0] != W.shape[1]:
        raise ValueError(f"the vector has {vector.shape[0]} values; model A's layer has {W.shape[1]}")
    mapped = W @ vector
    return mapped / max(np.linalg.norm(mapped), 1e-12)


def _description(meta: dict) -> tuple[str, object]:
    if meta.get("schema") == "omnicortex-concept-translation/1":
        target = meta["target"]
        return f"{target['model_id']} layer {target['layer']}", meta["validation"]["score"]
    return f"{meta['b']} layer {meta['layer_b']}", meta["r2"]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--bridge", required=True, help="a fitted/installed bridge .npz file")
    parser.add_argument("--vector", required=True, help=".npy direction in source model A's layer")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    bridge = np.load(args.bridge, allow_pickle=False)
    try:
        vector = np.load(args.vector, allow_pickle=False)
        mapped = translate(bridge, vector)
        np.save(args.out, mapped.astype(np.float32), allow_pickle=False)
        meta = json.loads(str(bridge["meta"]))
        target, score = _description(meta)
        print(json.dumps({"out": args.out, "into": target, "bridge_r2": score}))
    finally:
        bridge.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
