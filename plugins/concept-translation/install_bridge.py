"""Verify and install an .ocbridge against both exact local model snapshots."""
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
    parser.add_argument("--artifact", required=True, help="community .ocbridge file")
    parser.add_argument("--source-model-dir", required=True, help="exact local Hugging Face source checkpoint")
    parser.add_argument("--target-model-dir", required=True, help="exact local Hugging Face target checkpoint")
    parser.add_argument("--root", help="optional install root (defaults to OC_HOME or ~/.omnicortex/features/bridges)")
    args = parser.parse_args(argv)
    try:
        result = bridge_pack.install(
            Path(args.artifact).read_bytes(), args.source_model_dir, args.target_model_dir,
            Path(args.root).expanduser() if args.root else None,
        )
        print(json.dumps(result, indent=1))
    except (bridge_pack.BridgePackError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
