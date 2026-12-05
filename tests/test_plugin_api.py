"""The plugin API must authenticate Studio's local HTTPS endpoint."""
import datetime
import ipaddress
import json
import ssl
import sys
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import plugin_api  # noqa: E402


def _self_signed_certificate(folder: Path, name: str):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=1))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    cert_path = folder / f"{name}.pem"
    key_path = folder / f"{name}-key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ))
    return cert_path, key_path


def _https_server(cert_path: Path, key_path: Path, seen: list[str | None]):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers.get("Authorization"))
            payload = json.dumps({"ok": True}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))
    server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_https_loopback_refuses_to_connect_without_studio_certificate(monkeypatch):
    monkeypatch.setenv("OMNICORTEX_URL", "https://127.0.0.1:7880")
    monkeypatch.delenv("OMNICORTEX_TLS_CERT", raising=False)
    with pytest.raises(RuntimeError, match="refusing an unverified loopback connection"):
        plugin_api.call("/api/status")


def test_https_loopback_accepts_studio_certificate_and_sends_token(tmp_path, monkeypatch):
    cert, key = _self_signed_certificate(tmp_path, "studio")
    seen = []
    server, thread = _https_server(cert, key, seen)
    try:
        monkeypatch.setenv("OMNICORTEX_URL", f"https://127.0.0.1:{server.server_port}")
        monkeypatch.setenv("OMNICORTEX_TLS_CERT", str(cert))
        monkeypatch.setenv("OMNICORTEX_TOKEN", "test-plugin-token")
        assert plugin_api.call("/api/status") == {"ok": True}
        assert seen == ["Bearer test-plugin-token"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_https_loopback_rejects_an_unrelated_certificate(tmp_path, monkeypatch):
    server_cert, server_key = _self_signed_certificate(tmp_path, "studio")
    other_cert, _ = _self_signed_certificate(tmp_path, "unrelated")
    seen = []
    server, thread = _https_server(server_cert, server_key, seen)
    try:
        monkeypatch.setenv("OMNICORTEX_URL", f"https://127.0.0.1:{server.server_port}")
        monkeypatch.setenv("OMNICORTEX_TLS_CERT", str(other_cert))
        with pytest.raises(urllib.error.URLError):
            plugin_api.call("/api/status")
        assert seen == []
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
