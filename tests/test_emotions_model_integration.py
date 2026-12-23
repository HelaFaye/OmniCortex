"""End-to-end CPU smoke for scripts/emotions.py build on a pinned real Qwen3 checkpoint.

The generated story set is deliberately tiny. This validates the model loader,
hidden-state capture, vector construction, held-out metric plumbing and safe
artifact serialization. Its accuracy is not a scientific result.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODEL_REPO = "Qwen/Qwen3-0.6B"
MODEL_REVISION = "167b8104f88905a951069f5f95f9776908da5f68"
MODEL_WEIGHTS_SHA256 = "f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b"
EMOTIONS = ("happy", "sad", "afraid", "angry")

pytestmark = pytest.mark.skipif(
    os.environ.get("OC_RUN_EMOTION_MODEL_INTEGRATION") != "1",
    reason="set OC_RUN_EMOTION_MODEL_INTEGRATION=1 to download Qwen3 and run the CPU emotion builder",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _story_rows() -> list[dict[str, str]]:
    # The emotion labels are metadata only; the stories do not name their target emotion.
    samples = {
        "happy": [
            "The ferry finally reached the island before sunset. The whole family stepped onto the pier, found the small cafe still open, and spent the evening laughing over warm food and old photographs.",
            "After months of practice, the choir entered the hall and heard the audience join in on the final song. The director looked around at the smiling faces and knew the difficult rehearsals had been worthwhile.",
            "The email arrived just as the shop was closing. The apprentice read it twice, then ran to tell her colleagues that the workshop had chosen her design for the spring exhibition.",
            "A neighbour returned the missing parcel with a note saying it had been delivered next door by mistake. The two households shared tea on the porch and made plans for a weekend walk.",
        ],
        "sad": [
            "While sorting the kitchen drawers, Mara found the handwritten recipe card her grandmother used every winter. The ink had faded, and the familiar flour marks brought back an afternoon that would not come again.",
            "The old cinema closed on Friday. A few regular visitors stood outside reading the notice, remembering the films they had watched there and the friends who used to meet them at the door.",
            "At the station, Daniel watched the train disappear around the bend. He folded the unused ticket into his pocket and walked slowly toward the quiet street where the apartment was waiting.",
            "The garden bench was still beneath the tree, but the second cup stayed untouched. Rain began to collect on the table as the afternoon grew dim.",
        ],
        "afraid": [
            "The lights failed halfway through the tunnel. Somewhere beyond the next bend a metal door slammed, and the phone showed no signal. Lina held the wall and listened before taking another step.",
            "A sharp crack came from the empty attic after midnight. The staircase creaked under a weight that could not be seen, and the hallway seemed much longer than it had during the day.",
            "The small boat drifted away from the shore as the wind strengthened. The engine sputtered once and stopped, leaving the crew staring at the dark line of clouds moving across the water.",
            "The lift stopped between floors without warning. The emergency button clicked but gave no answer, and the display remained blank while the cabin settled into silence.",
        ],
        "angry": [
            "The mechanic returned the car with the same fault and a bill for work that had never been completed. Rowan read the invoice, asked for the manager, and refused to pay for another careless attempt.",
            "Someone had deleted the shared project files hours before the deadline. The team searched the audit log, found the account responsible, and demanded an explanation from the supervisor.",
            "The contractor painted over the agreed measurements and left the materials blocking the entrance. The residents gathered the photographs and sent a formal complaint before another day was lost.",
            "The council changed the meeting time after people had travelled across town to attend. When the doors were locked, the visitors wrote down each name and asked for the decision to be reviewed.",
        ],
    }
    return [
        {"emotion": emotion, "text": text}
        for emotion in EMOTIONS
        for text in samples[emotion]
    ]


def test_qwen3_hf_hidden_states_build_emotion_vectors(tmp_path: Path) -> None:
    """Run the actual emotion-vector CLI against all 28 layers of real Qwen3-0.6B."""
    report_path = Path(os.environ.get(
        "OC_EMOTION_MODEL_REPORT", "artifacts/emotion-builder-qwen3-0.6b.json"
    ))
    report = {
        "schema": "omnicortex-emotion-builder-smoke/1",
        "status": "failed",
        "scope": (
            "real Hugging Face/PyTorch hidden-state emotion-vector builder smoke; "
            "tiny synthetic story fixture, not a scientific emotion validation"
        ),
        "model": {
            "repo_id": MODEL_REPO,
            "revision": MODEL_REVISION,
            "weights_sha256_expected": MODEL_WEIGHTS_SHA256,
            "format": "safetensors",
            "dtype": "float32",
        },
        "execution": {"backend": "cpu", "layers": "all"},
    }
    started = time.monotonic()
    try:
        hardware_path = Path(os.environ.get(
            "OC_EMOTION_MODEL_RUNNER_HARDWARE",
            report_path.parent / "runner-hardware.json",
        )).resolve()
        if not hardware_path.is_file():
            raise AssertionError(f"runner hardware record is missing: {hardware_path}")
        hardware = json.loads(hardware_path.read_text(encoding="utf-8"))
        if hardware.get("schema") != "omnicortex.runner-hardware/1":
            raise AssertionError("runner hardware record has an unsupported schema")
        report["runner_hardware"] = {
            "file": hardware_path.name,
            "sha256": sha256_file(hardware_path),
            "schema": hardware["schema"],
            "captured_at_utc": hardware.get("captured_at_utc"),
        }

        from huggingface_hub import snapshot_download

        model_dir = Path(snapshot_download(
            repo_id=MODEL_REPO,
            revision=MODEL_REVISION,
            repo_type="model",
            allow_patterns=[
                "*.json", "*.safetensors", "*.txt", "*.model", "*.tiktoken"
            ],
        )).resolve()
        assert model_dir.name == MODEL_REVISION, (
            f"expected exact snapshot {MODEL_REVISION}, got {model_dir}"
        )
        weights = model_dir / "model.safetensors"
        assert weights.is_file(), f"pinned model weights are missing: {weights}"
        weights_sha = sha256_file(weights)
        assert weights_sha == MODEL_WEIGHTS_SHA256, (
            f"Qwen3 checkpoint checksum mismatch: expected {MODEL_WEIGHTS_SHA256}, got {weights_sha}"
        )
        report["model"].update({
            "snapshot_path": str(model_dir),
            "weights_sha256": weights_sha,
            "weights_size_bytes": weights.stat().st_size,
        })

        import torch
        import transformers

        torch.set_num_threads(2)
        try:
            torch.set_num_interop_threads(2)
        except RuntimeError:
            pass
        report["execution"].update({
            "torch_version": torch.__version__,
            "transformers_version": transformers.__version__,
        })

        stories_dir = tmp_path / "stories"
        stories_dir.mkdir()
        stories_file = stories_dir / "stories.jsonl"
        rows = _story_rows()
        stories_file.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
        report["dataset"] = {
            "path": str(stories_file),
            "sha256": sha256_file(stories_file),
            "story_count": len(rows),
            "counts_per_emotion": {emotion: 4 for emotion in EMOTIONS},
            "split": "3 training + 1 held-out story per emotion",
        }

        output_dir = tmp_path / "emotion-vectors"
        env = {
            **os.environ,
            "OMP_NUM_THREADS": "2",
            "MKL_NUM_THREADS": "2",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
        }
        command = [
            sys.executable,
            str(ROOT / "scripts" / "emotions.py"),
            "build",
            "--model", str(model_dir),
            "--stories", str(stories_dir),
            "--dtype", "float32",
            "--device", "cpu",
            "--holdout", "0.25",
            "--start", "2",
            "--denoise", "0",
            "--seed", "23",
            "--out", str(output_dir),
        ]
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=900,
        )
        report["execution"]["command"] = command
        report["execution"]["stdout_tail"] = result.stdout[-8000:]
        report["execution"]["stderr_tail"] = result.stderr[-8000:]
        assert result.returncode == 0, (
            f"emotions.py build exited {result.returncode}\n"
            f"stdout:\n{result.stdout[-8000:]}\nstderr:\n{result.stderr[-8000:]}"
        )

        vector_file = output_dir / "emotions.pt"
        info_file = output_dir / "emotions.json"
        assert vector_file.is_file() and info_file.is_file(), (
            "emotion builder did not write both emotions.pt and emotions.json"
        )
        info = json.loads(info_file.read_text(encoding="utf-8"))

        sys.path.insert(0, str(ROOT / "scripts"))
        from safe_load import torch_load

        vectors = torch_load(vector_file, map_location="cpu")
        assert vectors["format"] == "omnicortex-emotions/1"
        assert vectors["names"] == info["names"]
        assert set(vectors["names"]) == set(EMOTIONS)
        assert info["n_layers"] == 28
        assert vectors["layers"] == list(range(28))
        assert tuple(vectors["vectors"].shape) == (28, 4, 1024)
        assert vectors["vectors"].dtype == torch.float16
        assert tuple(vectors["center"].shape) == (28, 1024)
        assert tuple(vectors["mu"].shape) == (28, 4)
        assert tuple(vectors["sd"].shape) == (28, 4)
        assert torch.isfinite(vectors["vectors"]).all()
        assert torch.isfinite(vectors["center"]).all()
        assert torch.isfinite(vectors["mu"]).all()
        assert torch.isfinite(vectors["sd"]).all()
        assert torch.linalg.vector_norm(vectors["vectors"].float()) > 0

        assert info["chance"] == pytest.approx(0.25)
        assert info["counts"] == {emotion: [3, 1] for emotion in EMOTIONS}
        assert len(info["accuracy"]) == 28
        assert len(info["accuracy_top5"]) == 28
        assert all(0.0 <= float(value) <= 1.0 for value in info["accuracy"].values())
        assert all(0.0 <= float(value) <= 1.0 for value in info["accuracy_top5"].values())
        assert info["default_layer"] in range(28)
        assert info["best_layer"] in range(28)
        assert vectors["removed_pcs"] == {}

        report["output"] = {
            "vector_file": "emotions.pt",
            "vector_sha256": sha256_file(vector_file),
            "vector_size_bytes": vector_file.stat().st_size,
            "format": info["format"] if "format" in info else vectors["format"],
            "names": info["names"],
            "n_layers": info["n_layers"],
            "vector_shape": list(vectors["vectors"].shape),
            "vector_dtype": str(vectors["vectors"].dtype),
            "default_layer": info["default_layer"],
            "best_layer": info["best_layer"],
            "chance": info["chance"],
            "heldout_accuracy_by_layer": info["accuracy"],
            "heldout_top5_by_layer": info["accuracy_top5"],
            "counts": info["counts"],
        }
        report["status"] = "passed"
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        report["duration_seconds"] = round(time.monotonic() - started, 3)
        write_report(report_path, report)
