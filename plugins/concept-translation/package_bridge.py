"""Package a provenance-complete Concept Translation NPZ as an .ocbridge community artifact."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import concept_bridge_pack as bridge_pack  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bridge", required=True, help="fitted Concept Translation .npz")
    parser.add_argument("--id", required=True, help="stable lower-case community artifact identifier")
    parser.add_argument("--title", default="")
    parser.add_argument("--description", default="")
    parser.add_argument("--out", required=True, help="output .ocbridge file")
    args = parser.parse_args(argv)
    try:
        data = bridge_pack.build(Path(args.bridge).read_bytes(), args.id, args.title, args.description)
        output = Path(args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)
        print(json.dumps({"out": str(output), "bytes": len(data),
                          "sha256": bridge_pack.sha256(data)}, indent=1))
    except (bridge_pack.BridgePackError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
