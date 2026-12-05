#!/usr/bin/env python3
"""
A scoreboard kept in a GitHub repository (docs/SHARING.md#a-scoreboard-on-github): no server to host.

- **Submitting.** A score card arrives as an issue. The card itself is public JSON. Its verification
  log (each item's reply) is sealed to the board's public key (X25519, HKDF-SHA256,
  ChaCha20-Poly1305), so only the board's own workflow can read it. A long log continues in comments.
- **Accepting.** The board's workflow runs `github_board.py action`. It unseals the log with the
  BOARD_KEY secret, regrades every reply with the TestQA bank (scoreboard_server.verify_card), and then:
  - a verified card is committed as cards/<sha[:2]>/<sha>/<variant>/<issue>.json, and board.json is rebuilt;
  - a rejected or duplicate card is not committed;
  - either way, the workflow comments with the outcome and closes the issue.
  The log is never committed.
- **Reading.** board.json holds every model and variant's aggregate, the speed measurements cards carry,
  the fitted speed prediction weights (perf_predict.py), and the measurement weights
  (measure_weights.py). Studio and anyone else read it from raw.githubusercontent.com.

    python scripts/github_board.py init ./my-board --omnicortex-repo owner/omnicortex   # skeleton + keys
    python scripts/github_board.py submit --board owner/my-board --card c.json --log l.json  # (Studio does this)
    python scripts/github_board.py rebuild ./my-board
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

MARK = "<!-- omnicortex-card v1 -->"
MARK_PROFILE = "<!-- omnicortex-hw-profile v1 -->"      # a hardware support profile, for review (public: no sealing)
MARK_REPORT = "<!-- omnicortex-hw-report v1 -->"        # "this profile worked / did not work for me"
MARK_FEATURE = "<!-- omnicortex-feature-pack v1 -->"    # a feature pack (feature_pack.py), for review
MARK_BRIDGE = "<!-- omnicortex-concept-bridge v1 -->"  # two-model Concept Translation artifact
INFO = b"omnicortex-board-v1"
PART = 60000                         # GitHub issue bodies and comments hold 65536 characters
CARD_MAX = 50000
MAX_PARTS = 40
API = "https://api.github.com"
REPO_RE = re.compile(r"[\w.-]+/[\w.-]+")
COMMIT_RE = re.compile(r"^[0-9a-fA-F]{40}$")


# ================================================================ sealing

def keygen() -> tuple[str, str]:
    """-> (private, public), both base64 raw X25519 keys."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    from cryptography.hazmat.primitives import serialization as ser
    k = X25519PrivateKey.generate()
    raw = dict(encoding=ser.Encoding.Raw)
    priv = k.private_bytes(format=ser.PrivateFormat.Raw, encryption_algorithm=ser.NoEncryption(), **raw)
    pub = k.public_key().public_bytes(format=ser.PublicFormat.Raw, **raw)
    return base64.b64encode(priv).decode(), base64.b64encode(pub).decode()


def _key(shared: bytes, eph: bytes, pub: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=eph + pub, info=INFO).derive(shared)


def seal(data: bytes, pub_b64: str) -> str:
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    from cryptography.hazmat.primitives import serialization as ser
    pub = base64.b64decode(pub_b64)
    eph = X25519PrivateKey.generate()
    ephp = eph.public_key().public_bytes(encoding=ser.Encoding.Raw, format=ser.PublicFormat.Raw)
    key = _key(eph.exchange(X25519PublicKey.from_public_bytes(pub)), ephp, pub)
    nonce = os.urandom(12)
    ct = ChaCha20Poly1305(key).encrypt(nonce, zlib.compress(data, 9), INFO)
    return base64.b64encode(ephp + nonce + ct).decode()


def unseal(blob: str, priv_b64: str) -> bytes:
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    from cryptography.hazmat.primitives import serialization as ser
    raw = base64.b64decode(re.sub(r"\s+", "", blob))
    ephp, nonce, ct = raw[:32], raw[32:44], raw[44:]
    k = X25519PrivateKey.from_private_bytes(base64.b64decode(priv_b64))
    pub = k.public_key().public_bytes(encoding=ser.Encoding.Raw, format=ser.PublicFormat.Raw)
    key = _key(k.exchange(X25519PublicKey.from_public_bytes(ephp)), ephp, pub)
    return zlib.decompress(ChaCha20Poly1305(key).decrypt(nonce, ct, INFO), bufsize=2**20)


# ================================================================ issues

def issue_parts(card: dict, log: dict, pub_b64: str) -> tuple[str, str, list[str]]:
    """-> (title, body, comments). The sealed log is split over the body and comments when long."""
    sealed = seal(json.dumps(log, separators=(",", ":")).encode(), pub_b64)
    chunks = [sealed[i:i + PART] for i in range(0, len(sealed), PART)] or [""]
    if len(chunks) > MAX_PARTS:
        raise ValueError(f"the verification log is too large ({len(sealed)} characters sealed)")
    m = card.get("model") or {}
    title = f"card: {m.get('file', '?')} ({card.get('variant_id', '?')})"
    cj = json.dumps(card, indent=1)
    if len(cj) > CARD_MAX:
        raise ValueError("the card is too large for an issue")
    body = (f"{MARK}\nA OmniCortex score card. This board's workflow verifies it, then commits it or says why "
            f"not.\n\n```json\n{cj}\n```\n\nVerification log, sealed to the board's key "
            f"(part 1 of {len(chunks)}):\n\n```sealed\n{chunks[0]}\n```\n")
    comments = [f"{MARK} part {i + 2} of {len(chunks)}\n\n```sealed\n{c}\n```\n" for i, c in enumerate(chunks[1:])]
    return title, body, comments


def parse_issue(body: str, comments: list[str] = ()) -> tuple[dict, str]:
    if MARK not in (body or ""):
        raise ValueError("not a OmniCortex card")
    m = re.search(r"```json\n(.*?)\n```", body, re.S)
    if not m:
        raise ValueError("no card JSON in the issue")
    card = json.loads(m.group(1))
    total = int((re.search(r"\(part 1 of (\d+)\)", body) or [0, 1])[1])
    parts = {1: (re.search(r"```sealed\n(.*?)\n```", body, re.S) or [None, ""])[1]}
    for c in comments:
        pm = re.search(re.escape(MARK) + r" part (\d+) of (\d+)", c or "")
        if pm and int(pm.group(2)) == total:
            parts[int(pm.group(1))] = (re.search(r"```sealed\n(.*?)\n```", c, re.S) or [None, ""])[1]
    if sorted(parts) != list(range(1, total + 1)):
        raise ValueError(f"the sealed log has {len(parts)} of {total} parts")
    return card, "".join(parts[i] for i in range(1, total + 1))


def plain_issue(mark: str, title: str, doc: dict, intro: str) -> tuple[str, str]:
    j = json.dumps(doc, indent=1)
    if len(j) > CARD_MAX:
        raise ValueError("too large for an issue")
    return title, f"{mark}\n{intro}\n\n```json\n{j}\n```\n"


def parse_plain(body: str, mark: str) -> dict:
    if mark not in (body or ""):
        raise ValueError("not this kind of submission")
    m = re.search(r"```json\n(.*?)\n```", body, re.S)
    if not m:
        raise ValueError("no JSON in the issue")
    return json.loads(m.group(1))


def submit_profile(repo: str, profile: dict, token: str) -> dict:
    import hw_profiles
    doc = hw_profiles.submission(profile)
    t, b = plain_issue(MARK_PROFILE, f"hardware profile: {doc['id']} ({doc['title']})"[:200], doc,
                       "A hardware support profile submitted for review. The board's workflow checks it and adds it "
                       "to profiles/pending/; a maintainer reviews it and moves it to profiles/accepted/.")
    return _open(repo, t, b, token)


def submit_feature_pack(repo: str, data: bytes, token: str) -> dict:
    import feature_pack
    doc = feature_pack.board_doc(data)
    m = doc["manifest"]
    t, b = plain_issue(MARK_FEATURE, f"feature pack: {m['id']} ({m['kind']}, {m['base'].get('hf_repo') or 'model'})"[:200], doc,
                       "A feature pack submitted for review. The board's workflow checks its hashes and adds it to "
                       "features/pending/; a maintainer reviews it and moves it to features/accepted/.")
    return _open(repo, t, b, token)


def accept_feature(board: Path, number: int, body: str) -> dict:
    import base64
    import feature_pack
    try:
        doc = parse_plain(body, MARK_FEATURE)
        data = base64.b64decode(doc["zip_b64"])
        man, _ = feature_pack.read(data)
    except (ValueError, KeyError, TypeError) as e:
        return {"status": "rejected", "note": f"not a valid feature pack: {e}"[:300]}
    d = board / "features" / "pending"
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{man['id']}@{int(number)}.zip"
    path.write_bytes(data)
    (d / f"{man['id']}@{int(number)}.json").write_text(json.dumps({**man, "_issue": int(number)}, indent=1))
    rebuild(board)
    return {"status": "verified", "note": "waiting for a maintainer's review in features/pending/",
            "path": str(path.relative_to(board))}


BRIDGE_INLINE_MAX = 24 * 1024
BRIDGE_DOWNLOAD_MAX = 768 * 2**20
_RELEASE_HOSTS = {"github.com", "release-assets.githubusercontent.com",
                  "objects.githubusercontent.com", "github-releases.githubusercontent.com"}


def _validate_release_asset_url(url: str, redirect: bool = False) -> str:
    """Allow public HTTPS GitHub Release asset URLs only; redirect targets are tightly host-allowlisted."""
    if not isinstance(url, str) or len(url) > 4096:
        raise ValueError("release asset URL is missing or too long")
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("release assets must use a public HTTPS URL without credentials or a custom port")
    host = (parsed.hostname or "").lower()
    if redirect:
        if host not in _RELEASE_HOSTS:
            raise ValueError(f"refusing release-asset redirect to untrusted host {host!r}")
        return url
    if host != "github.com" or parsed.query or parsed.fragment:
        raise ValueError("use the direct public GitHub release download URL, without query or fragment")
    parts = [urllib.parse.unquote(x) for x in parsed.path.strip("/").split("/")]
    if (len(parts) != 6 or parts[2:4] != ["releases", "download"] or
            any(not x or x in (".", "..") or "/" in x or "\\\\" in x for x in parts) or
            not parts[-1].lower().endswith(".ocbridge")):
        raise ValueError("URL must be /OWNER/REPO/releases/download/TAG/ASSET.ocbridge")
    return url


class _ReleaseAssetRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_release_asset_url(newurl, redirect=True)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_release_asset(url: str) -> bytes:
    """Download a public GitHub Release asset with redirect and size limits."""
    _validate_release_asset_url(url)
    opener = urllib.request.build_opener(_ReleaseAssetRedirectHandler())
    request = urllib.request.Request(url, headers={"User-Agent": "OmniCortex-community-bridge/1",
                                                   "Accept": "application/octet-stream"})
    with opener.open(request, timeout=90) as response:
        _validate_release_asset_url(response.geturl(), redirect=True)
        length = response.headers.get("Content-Length")
        if length and int(length) > BRIDGE_DOWNLOAD_MAX:
            raise ValueError("release asset exceeds the 768 MiB bridge limit")
        data = response.read(BRIDGE_DOWNLOAD_MAX + 1)
    if not data or len(data) > BRIDGE_DOWNLOAD_MAX:
        raise ValueError("release asset is empty or exceeds the 768 MiB bridge limit")
    return data


def submit_bridge(repo: str, data: bytes, token: str, artifact_url: str | None = None) -> dict:
    """Submit a verified bridge inline when small, or as a SHA-pinned public Release asset."""
    import concept_bridge_pack
    manifest, _ = concept_bridge_pack.read(data)
    digest = hashlib.sha256(data).hexdigest()
    doc = {"schema": "omnicortex-concept-bridge-submission/1", "artifact_sha256": digest,
           "artifact_bytes": len(data), "manifest": manifest}
    if len(data) <= BRIDGE_INLINE_MAX:
        if artifact_url:
            raise ValueError("small bridges are embedded directly; omit --artifact-url")
        doc["artifact_b64"] = base64.b64encode(data).decode("ascii")
    else:
        if not artifact_url:
            raise ValueError("large bridges belong on a public GitHub Release; pass --artifact-url and a .ocbridge release download URL")
        _validate_release_asset_url(artifact_url)
        remote = download_release_asset(artifact_url)
        if hashlib.sha256(remote).hexdigest() != digest:
            raise ValueError("the public Release asset does not match the selected local artifact SHA-256")
        doc["artifact_url"] = artifact_url
    source = manifest["bridge"]["source"]["model_id"]
    target = manifest["bridge"]["target"]["model_id"]
    title = f"concept bridge: {source} → {target} ({manifest['id']})"[:200]
    mode = "inline" if "artifact_b64" in doc else "public GitHub Release asset"
    intro = (f"A Concept Translation bridge submitted for community review. The board verifies the full artifact "
             f"SHA-256, both model fingerprints, array dimensions and embedded manifest; the submission is stored "
             f"in features/bridges/pending/. Artifact delivery: {mode}.")
    if artifact_url:
        intro += f"\n\nRelease asset: {artifact_url}\nArtifact SHA-256: {digest}"
    t, body = plain_issue(MARK_BRIDGE, title, doc, intro)
    return _open(repo, t, body, token)


def accept_bridge(board: Path, number: int, body: str) -> dict:
    """Verify bridge bytes and provenance; only external-asset metadata is committed to the board."""
    import concept_bridge_pack
    try:
        doc = parse_plain(body, MARK_BRIDGE)
        if doc.get("schema") != "omnicortex-concept-bridge-submission/1":
            raise ValueError("unsupported bridge submission schema")
        expected_sha = doc.get("artifact_sha256")
        expected_bytes = doc.get("artifact_bytes")
        if not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            raise ValueError("artifact_sha256 must be a full SHA-256")
        if isinstance(expected_bytes, bool) or not isinstance(expected_bytes, int) or not 1 <= expected_bytes <= BRIDGE_DOWNLOAD_MAX:
            raise ValueError("artifact_bytes is outside the supported limit")
        if "artifact_b64" in doc:
            if "artifact_url" in doc:
                raise ValueError("a bridge must use either inline data or an external URL, not both")
            encoded = doc["artifact_b64"]
            if not isinstance(encoded, str):
                raise ValueError("artifact_b64 must be a string")
            data = base64.b64decode(encoded, validate=True)
            if len(data) > BRIDGE_INLINE_MAX:
                raise ValueError("inline bridge submissions are limited to 24 KiB; use a GitHub Release asset")
            artifact_url = None
        elif "artifact_url" in doc:
            artifact_url = _validate_release_asset_url(doc["artifact_url"])
            data = download_release_asset(artifact_url)
        else:
            raise ValueError("bridge submission has neither artifact_b64 nor artifact_url")
        if len(data) != expected_bytes or hashlib.sha256(data).hexdigest() != expected_sha:
            raise ValueError("downloaded artifact size or SHA-256 does not match the issue submission")
        manifest, _ = concept_bridge_pack.read(data)
        if manifest != doc.get("manifest"):
            raise ValueError("submitted manifest differs from the validated artifact manifest")
    except Exception as exc:
        return {"status": "rejected", "note": f"not a valid Concept Translation bridge: {type(exc).__name__}: {exc}"[:300]}

    bridge_root = board / "features" / "bridges"
    for state in ("pending", "accepted"):
        directory = bridge_root / state
        if directory.is_dir():
            for existing in directory.glob("*.json"):
                try:
                    saved = json.loads(existing.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if saved.get("artifact_sha256") == expected_sha:
                    return {"status": "rejected", "note": "this exact Concept Translation artifact is already on the board"}
    d = bridge_root / "pending"
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{manifest['id']}@{int(number)}"
    record = {"schema": "omnicortex-concept-bridge-review/1", "id": manifest["id"],
              "title": manifest["title"], "manifest": manifest, "artifact_sha256": expected_sha,
              "artifact_bytes": expected_bytes, "artifact_url": artifact_url, "_issue": int(number)}
    if artifact_url is None:
        artifact_path = d / f"{stem}.ocbridge"
        artifact_path.write_bytes(data)
        record["artifact_path"] = str(artifact_path.relative_to(board))
    path = d / f"{stem}.json"
    path.write_text(json.dumps(record, indent=1, sort_keys=True), encoding="utf-8")
    rebuild(board)
    delivery = "Release asset URL + SHA-256" if artifact_url else "small inline artifact"
    return {"status": "verified", "note": f"bridge integrity and paired-model fingerprints are recorded; waiting for maintainer review in features/bridges/pending/ ({delivery})",
            "path": str(path.relative_to(board))}


def submit_report(repo: str, rep: dict, token: str) -> dict:
    t, b = plain_issue(MARK_REPORT, f"profile report: {rep['profile']} {rep['purpose']} "
                       f"{'worked' if rep['worked'] else 'did not work'}"[:200], rep,
                       "How a hardware support profile did on someone's hardware.")
    return _open(repo, t, b, token)


def _open(repo: str, title: str, body: str, token: str) -> dict:
    if not REPO_RE.fullmatch(repo):
        raise ValueError("a board is owner/repo")
    if not token:
        raise ValueError("submitting to GitHub needs a token that may open issues (Settings → Sharing results)")
    iss = _gh("POST", f"/repos/{repo}/issues", token, {"title": title, "body": body})
    return {"status": "submitted", "url": iss.get("html_url"), "number": iss.get("number")}


def _gh(method: str, path: str, token: str | None, body=None, timeout: float = 30):
    req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "omnicortex",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def board_key(repo: str, branch: str = "main") -> str:
    with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/{branch}/board.pub", timeout=20) as r:
        k = r.read().decode().strip()
    if len(base64.b64decode(k)) != 32:
        raise ValueError(f"{repo}/board.pub is not an X25519 public key")
    return k


def submit(repo: str, card: dict, log: dict, token: str, pub: str | None = None) -> dict:
    """Open the issue (and its comments). -> {"status": "submitted", "url", "number"}."""
    if not REPO_RE.fullmatch(repo):
        raise ValueError("a board is owner/repo")
    if card.get("visibility") != "public":
        raise ValueError("everything on a GitHub board is public; this card is private (an unlisted model). "
                         "List the model by hand to submit it, or use a scoreboard server")
    if not token:
        raise ValueError("submitting to GitHub needs a token that may open issues (Settings → Sharing results)")
    title, body, comments = issue_parts(card, log, pub or board_key(repo))
    iss = _gh("POST", f"/repos/{repo}/issues", token, {"title": title, "body": body})
    for c in comments:
        _gh("POST", f"/repos/{repo}/issues/{iss['number']}/comments", token, {"body": c})
    return {"status": "submitted", "note": "the board's workflow verifies it and answers on the issue",
            "url": iss.get("html_url"), "number": iss.get("number")}


# ================================================================ the board's side

def card_path(board: Path, card: dict, number: int) -> Path:
    sha = card["model"]["sha256"]
    return board / "cards" / sha[:2] / sha / str(card.get("variant_id") or "none") / f"{int(number)}.json"


def all_cards(board: Path) -> list[dict]:
    out = []
    for p in sorted((board / "cards").rglob("*.json")) if (board / "cards").is_dir() else []:
        try:
            out.append(json.loads(p.read_text()))
        except ValueError:
            continue
    return out


def rebuild(board: Path) -> dict:
    import scoreboard_server as sb
    cards = all_cards(board)
    rows = sb.aggregate(cards)
    out = {"updated": int(time.time()), "cards": len(cards), "rows": rows}
    try:
        import perf_predict
        samples = perf_predict.samples_from_board(rows)
        if samples:
            out["perf_model"] = perf_predict.fit(samples).to_json()
    except Exception as e:                     # a board still publishes without the extras
        out["perf_model_error"] = str(e)[:200]
    try:
        import measure_weights
        out["measure_weights"] = measure_weights.from_board(rows)
    except Exception as e:
        out["measure_weights_error"] = str(e)[:200]
    try:
        import hw_profiles

        def docs(d):
            return [json.loads(f.read_text()) for f in sorted((board / "profiles" / d).glob("*.json"))] \
                if (board / "profiles" / d).is_dir() else []
        reps = [json.loads(f.read_text()) for f in sorted((board / "reports" / "hw").glob("*.json"))] \
            if (board / "reports" / "hw").is_dir() else []
        out["hw_profiles"] = {"accepted": docs("accepted"),
                              "pending": [{"id": p.get("id"), "title": p.get("title"), "issue": p.get("_issue")}
                                          for p in docs("pending")],
                              "reports": hw_profiles.aggregate_reports(reps)}
    except Exception as e:
        out["hw_profiles_error"] = str(e)[:200]
    feats = {}
    for state in ("pending", "accepted"):
        d = board / "features" / state
        feats[state] = [json.loads(f.read_text()) for f in sorted(d.glob("*.json"))] if d.is_dir() else []
    out["feature_packs"] = {k: [{x: m.get(x) for x in ("id", "title", "kind", "base", "_issue")} for m in v]
                            for k, v in feats.items()}
    bridge_states = {}
    for state in ("pending", "accepted"):
        directory = board / "features" / "bridges" / state
        bridge_states[state] = [json.loads(item.read_text(encoding="utf-8"))
                                for item in sorted(directory.glob("*.json"))] if directory.is_dir() else []
    out["concept_bridges"] = {
        state: [{"id": item.get("id"), "title": item.get("title"),
                 "artifact_sha256": item.get("artifact_sha256"),
                 "artifact_bytes": item.get("artifact_bytes"), "artifact_url": item.get("artifact_url"),
                 "bridge": item.get("manifest", {}).get("bridge"), "issue": item.get("_issue")}
                for item in records]
        for state, records in bridge_states.items()
    }
    (board / "board.json").write_text(json.dumps(out, indent=1))
    return out


def accept_profile(board: Path, number: int, body: str) -> dict:
    import hw_profiles
    try:
        p = hw_profiles.validate(parse_plain(body, MARK_PROFILE))
    except (ValueError, KeyError) as e:
        return {"status": "rejected", "note": f"not a valid profile: {e}"[:300]}
    p = {k: v for k, v in p.items() if k not in ("file",)}
    p["status"], p["_issue"] = "community-pending", int(number)
    exists = (board / "profiles" / "accepted" / f"{p['id']}.json").exists()
    path = board / "profiles" / "pending" / (f"{p['id']}@{int(number)}.json" if exists else f"{p['id']}.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(p, indent=1))
    rebuild(board)
    return {"status": "verified", "note": ("an update to an accepted profile, " if exists else "") +
            "waiting for a maintainer's review in profiles/pending/", "path": str(path.relative_to(board))}


def accept_report(board: Path, number: int, body: str) -> dict:
    try:
        r = parse_plain(body, MARK_REPORT)
    except ValueError as e:
        return {"status": "rejected", "note": str(e)}
    if r.get("schema") != "omnicortex-hw-report/1" or not isinstance(r.get("profile"), str):
        return {"status": "rejected", "note": "not a version 1 profile report"}
    keep = {k: r.get(k) for k in ("schema", "profile", "purpose", "worked", "hardware", "os", "machine", "note", "gen_tok_s")}
    path = board / "reports" / "hw" / f"{int(number)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(keep, indent=1))
    rebuild(board)
    return {"status": "verified", "note": "report counted", "path": str(path.relative_to(board))}


def accept(board: Path, number: int, body: str, comments: list[str], priv: str, tasks=None) -> dict:
    """Verify one issue (a score card, a hardware profile or a profile report); commit-ready files on success.
    -> {"status", "note", "path"?}."""
    if MARK_PROFILE in (body or ""):
        return accept_profile(board, number, body)
    if MARK_REPORT in (body or ""):
        return accept_report(board, number, body)
    if MARK_BRIDGE in (body or ""):
        return accept_bridge(board, number, body)
    if MARK_FEATURE in (body or ""):
        return accept_feature(board, number, body)
    import scoreboard_server as sb
    import testqa as tq
    try:
        card, sealed = parse_issue(body, comments)
        log = json.loads(unseal(sealed, priv))
    except Exception as e:
        return {"status": "rejected", "note": f"unreadable: {type(e).__name__}: {e}"[:300]}
    if card.get("card_version") != 1 or len(str((card.get("model") or {}).get("sha256", ""))) != 64:
        return {"status": "rejected", "note": "not a version 1 card with a model SHA-256"}
    if card.get("visibility") != "public":
        return {"status": "rejected", "note": "private cards are not accepted on a public board"}
    digest = hashlib.sha256(json.dumps(log, sort_keys=True).encode()).hexdigest()
    seen = {c.get("_log_sha256") for c in all_cards(board)}
    if digest in seen:
        return {"status": "rejected", "note": "this exact result was already accepted"}
    if tasks is None:
        tasks = {t["id"]: t for t in tq.load_tasks([str(ROOT / "qa" / "bank")], None, None, 0)}
    status, note = sb.verify_card(tasks, card, log)
    if status != "verified":
        return {"status": status, "note": note}
    p = card_path(board, card, number)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({**card, "_log_sha256": digest, "_issue": int(number)}, indent=1))
    rebuild(board)
    return {"status": "verified", "note": note, "path": str(p.relative_to(board))}


def action(board: Path, number: int, out: Path) -> int:
    """In the board's workflow: read the issue through the API, accept or reject, write the outcome."""
    repo, token, priv = os.environ["GITHUB_REPOSITORY"], os.environ.get("GITHUB_TOKEN"), os.environ.get("BOARD_KEY")
    iss = _gh("GET", f"/repos/{repo}/issues/{number}", token)
    body = iss.get("body") or ""
    if MARK_PROFILE in body or MARK_REPORT in body or MARK_FEATURE in body or MARK_BRIDGE in body:
        res = accept(board, number, body, [], "")               # public submissions: nothing sealed
    elif not priv:
        res = {"status": "rejected", "note": "the board has no BOARD_KEY secret"}
    else:
        comments, page = [], 1
        while True:
            got = _gh("GET", f"/repos/{repo}/issues/{number}/comments?per_page=100&page={page}", token)
            comments += [c.get("body") or "" for c in got]
            if len(got) < 100 or page >= 5:
                break
            page += 1
        res = accept(board, number, body, comments, priv)
    out.write_text(json.dumps(res))
    print(json.dumps(res))
    return 0


WORKFLOW = """name: accept score cards
on:
  issues:
    types: [opened, edited]
  issue_comment:
    types: [created]
permissions:
  contents: write
  issues: write
concurrency: board
jobs:
  accept:
    if: (contains(github.event.issue.body, '<!-- omnicortex-card v1 -->') || contains(github.event.issue.body, '<!-- omnicortex-hw-profile v1 -->') || contains(github.event.issue.body, '<!-- omnicortex-hw-report v1 -->') || contains(github.event.issue.body, '<!-- omnicortex-feature-pack v1 -->') || contains(github.event.issue.body, '<!-- omnicortex-concept-bridge v1 -->')) && github.event.issue.state == 'open' && github.actor != 'github-actions[bot]'
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@df4cb1c069e1874edd31b4311f1884172cec0e10 # actions/checkout v6.0.3
        with: {persist-credentials: false}
      - uses: actions/checkout@df4cb1c069e1874edd31b4311f1884172cec0e10
        with:
          repository: __NS_REPO__
          ref: __NS_REF__
          path: ns
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # actions/setup-python v7.1.0
        with: {python-version: '3.12'}
      - run: pip install cryptography numpy
      - name: verify
        env: {BOARD_KEY: '${{ secrets.BOARD_KEY }}', GITHUB_TOKEN: '${{ github.token }}'}
        run: python ns/scripts/github_board.py action --board . --issue ${{ github.event.issue.number }} --out /tmp/result.json
      - name: commit
        env: {GH_TOKEN: '${{ github.token }}'}
        run: |
          if [ "$(python -c "import json;print(json.load(open('/tmp/result.json'))['status'])")" = verified ]; then
            git config user.name "board" && git config user.email "board@users.noreply.github.com"
            git add -A cards profiles reports features board.json && git commit -m "submission #${{ github.event.issue.number }}"
            AUTH_HEADER=$(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w 0)
            git -c http.https://github.com/.extraheader="AUTHORIZATION: basic $AUTH_HEADER" push
          fi
      - name: answer
        env: {GH_TOKEN: '${{ github.token }}'}
        run: |
          S=$(python -c "import json;r=json.load(open('/tmp/result.json'));print(r['status']+': '+r['note'])")
          case "$S" in "rejected: the sealed log has"*) exit 0;; esac   # more parts are still coming
          gh issue comment ${{ github.event.issue.number }} --body "$S"
          gh issue close ${{ github.event.issue.number }}
"""


def _current_source_commit() -> str:
    """Return the exact source checkout commit used to generate a new board verifier."""
    try:
        dirty = subprocess.run(
            ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=all"],
            check=True, capture_output=True, text=True, timeout=5,
        )
        if dirty.stdout.strip():
            raise ValueError(
                "the OmniCortex source checkout is dirty; commit or remove local changes before generating a pinned verifier"
            )
        result = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--verify", "HEAD^{commit}"],
            check=True, capture_output=True, text=True, timeout=5,
        )
    except ValueError:
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "cannot determine the current OmniCortex commit; pass --omnicortex-ref with a full 40-character commit SHA"
        ) from exc
    commit = result.stdout.strip().lower()
    if not COMMIT_RE.fullmatch(commit):
        raise ValueError("the current OmniCortex checkout did not resolve to a full commit SHA")
    return commit


def _resolve_source_ref(oc_ref: str | None) -> str:
    commit = _current_source_commit() if oc_ref is None else str(oc_ref).strip().lower()
    if not COMMIT_RE.fullmatch(commit):
        raise ValueError("--omnicortex-ref must be an immutable full 40-character commit SHA; branch and tag names are refused")
    return commit


def update_workflow(board: Path, oc_repo: str, oc_ref: str | None = None) -> dict:
    """Refresh an existing board's verifier, pinned to an immutable source commit, without changing its keys or data."""
    if not REPO_RE.fullmatch(oc_repo):
        raise ValueError("--omnicortex-repo is owner/repo")
    oc_ref = _resolve_source_ref(oc_ref)
    board = Path(board)
    if not board.is_dir() or not (board / "board.pub").is_file():
        raise ValueError("expected an existing board directory with board.pub; this command does not initialize or rotate keys")
    workflow = board / ".github" / "workflows" / "accept.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    temporary = workflow.with_suffix(".yml.tmp")
    temporary.write_text(WORKFLOW.replace("__NS_REPO__", oc_repo).replace("__NS_REF__", oc_ref), encoding="utf-8")
    os.replace(temporary, workflow)
    return {"workflow": str(workflow), "keys_unchanged": True, "omnicortex_repo": oc_repo, "omnicortex_ref": oc_ref}


def init(board: Path, oc_repo: str, oc_ref: str | None = None) -> dict:
    """Create a board whose verifier is pinned to this checkout's exact commit (or an explicit immutable SHA)."""
    if not REPO_RE.fullmatch(oc_repo):
        raise ValueError("--omnicortex-repo is owner/repo")
    oc_ref = _resolve_source_ref(oc_ref)
    board.mkdir(parents=True, exist_ok=True)
    priv, pub = keygen()
    (board / "board.pub").write_text(pub + "\n")
    kp = board / "board.key"
    kp.write_text(priv + "\n")
    os.chmod(kp, 0o600)
    (board / ".gitignore").write_text("board.key\n")
    update_workflow(board, oc_repo, oc_ref)
    for sub in ("cards", "profiles/pending", "profiles/accepted", "reports/hw",
                "features/bridges/pending", "features/bridges/accepted"):
        (board / sub).mkdir(parents=True, exist_ok=True)
        (board / sub / ".keep").write_text("")
    (board / "README.md").write_text(
        "# OmniCortex scoreboard\n\nScore cards arrive as issues and are verified by the workflow in "
        "`.github/workflows/accept.yml`: replies are regraded with the TestQA bank of "
        f"`{oc_repo}` ({oc_ref}). Accepted cards are in `cards/`; `board.json` aggregates them.\n\n"
        "Submit from OmniCortex Studio: Settings → Sharing results → scoreboard `github:OWNER/REPO`.\n"
        "Update an existing board verifier without rotating its keys: `python scripts/github_board.py update-workflow ./board "
        f"--omnicortex-repo {oc_repo} --omnicortex-ref {oc_ref}`.\n")
    rebuild(board)
    return {"board": str(board), "public_key": pub, "private_key_file": str(kp),
            "next": ["create the repository on GitHub and push these files",
                     "Settings → Secrets and variables → Actions → New secret BOARD_KEY = the contents of board.key",
                     "then delete board.key"]}


def fetch(repo: str, branch: str = "main", timeout: float = 20) -> dict:
    with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/{branch}/board.json", timeout=timeout) as r:
        return json.loads(r.read())


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init", help="a new board repository's files and keys")
    i.add_argument("board")
    i.add_argument("--omnicortex-repo", required=True, help="owner/repo whose TestQA bank verifies cards")
    i.add_argument("--omnicortex-ref", help="immutable 40-character source commit SHA (default: current Git HEAD)")
    s = sub.add_parser("submit", help="open the issue for a card")
    s.add_argument("--board", required=True, help="owner/repo")
    s.add_argument("--card", required=True)
    s.add_argument("--log", required=True)
    s.add_argument("--token", default=os.environ.get("OC_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN"))
    sb = sub.add_parser("submit-bridge", help="submit a Concept Translation bridge for community review")
    sb.add_argument("--board", required=True, help="owner/repo")
    sb.add_argument("--artifact", required=True, help="validated .ocbridge file")
    sb.add_argument("--artifact-url", help="public GitHub Release download URL for artifacts larger than 24 KiB")
    sb.add_argument("--token", default=os.environ.get("OC_GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN"))
    a = sub.add_parser("action", help="(in the board's workflow) verify one issue")
    a.add_argument("--board", required=True)
    a.add_argument("--issue", type=int, required=True)
    a.add_argument("--out", required=True)
    u = sub.add_parser("update-workflow", help="refresh an existing board's verifier workflow without changing keys")
    u.add_argument("board")
    u.add_argument("--omnicortex-repo", required=True, help="owner/repo containing github_board.py")
    u.add_argument("--omnicortex-ref", help="immutable 40-character source commit SHA (default: current Git HEAD)")
    r = sub.add_parser("rebuild", help="regenerate board.json from cards/")
    r.add_argument("board")
    f = sub.add_parser("fetch", help="print a board's board.json")
    f.add_argument("repo")
    args = p.parse_args(argv)
    try:
        if args.cmd == "init":
            print(json.dumps(init(Path(args.board), args.omnicortex_repo, args.omnicortex_ref), indent=1))
        elif args.cmd == "submit":
            print(json.dumps(submit(args.board, json.loads(Path(args.card).read_text()),
                                    json.loads(Path(args.log).read_text()), args.token), indent=1))
        elif args.cmd == "submit-bridge":
            result = submit_bridge(args.board, Path(args.artifact).read_bytes(), args.token, args.artifact_url)
            print(json.dumps(result, indent=1))
        elif args.cmd == "action":
            return action(Path(args.board), args.issue, Path(args.out))
        elif args.cmd == "update-workflow":
            print(json.dumps(update_workflow(Path(args.board), args.omnicortex_repo, args.omnicortex_ref), indent=1))
        elif args.cmd == "rebuild":
            out = rebuild(Path(args.board))
            print(f"{out['cards']} cards, {len(out['rows'])} rows")
        else:
            print(json.dumps(fetch(args.repo), indent=1))
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
