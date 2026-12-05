"""A plugin script's way to call the Studio that runs it.

Studio supplies OMNICORTEX_URL and, when authentication is enabled,
OMNICORTEX_TOKEN. For local HTTPS it also supplies OMNICORTEX_TLS_CERT; the
client trusts that exact configured certificate and keeps IP hostname checks.
"""
from __future__ import annotations

import ipaddress
import json
import os
import ssl
import urllib.request
from urllib.parse import urlsplit


def base() -> str:
    u = os.environ.get("OMNICORTEX_URL")
    if not u:
        raise RuntimeError("not run by Studio (no OMNICORTEX_URL)")
    return u.rstrip("/")


def _ssl_context(url: str) -> ssl.SSLContext | None:
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https":
        return None

    host = parsed.hostname or ""
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = host.lower() == "localhost"

    if loopback:
        cert_file = os.environ.get("OMNICORTEX_TLS_CERT", "").strip()
        if not cert_file:
            raise RuntimeError(
                "Studio HTTPS requires OMNICORTEX_TLS_CERT; refusing an unverified loopback connection"
            )
        cert_file = os.path.abspath(os.path.expanduser(cert_file))
        try:
            # The configured Studio certificate is the sole trust anchor for this local connection.
            # Keep normal certificate-chain and IP-SAN validation enabled.
            return ssl.create_default_context(cafile=cert_file)
        except (OSError, ssl.SSLError) as exc:
            raise RuntimeError(f"cannot load Studio's pinned TLS certificate {cert_file!r}: {exc}") from exc

    return ssl.create_default_context()


def call(path: str, body=None, timeout: float = 120):
    url = base()
    req = urllib.request.Request(url + path, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": "Bearer " + os.environ["OMNICORTEX_TOKEN"]}
                                             if os.environ.get("OMNICORTEX_TOKEN") else {})})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context(url)) as r:
        return json.loads(r.read())


def chat(model: str | None, messages: list[dict], max_tokens: int = 400, temperature: float = 0.0) -> str:
    r = call("/v1/chat/completions", {**({"model": model} if model else {}), "messages": messages,
                                      "max_tokens": max_tokens, "temperature": temperature})
    return ((r.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
