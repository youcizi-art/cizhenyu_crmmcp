"""Authenticated CRM HTTP client — Bearer token from Deploy session."""

from __future__ import annotations

import json
import ssl
import time
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlencode

from crm_session import load_active_session


def _ssl_context() -> ssl.SSLContext:
    try:
        return ssl.create_default_context()
    except Exception:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx


class CrmClient:
    def __init__(self, origin: str, token: str):
        self.origin = origin.rstrip("/")
        self.token = token.strip()
        if self.token.lower().startswith("bearer "):
            self.token = self.token[7:].strip()
        self._ctx = _ssl_context()

    @classmethod
    def from_active(cls, fallback_origin: str | None = None) -> "CrmClient":
        s = load_active_session(fallback_origin)
        return cls(s["origin"], s["token"])

    def request(
        self,
        method: str,
        path: str,
        body: Any | None = None,
        query: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        url = f"{self.origin}{path}"
        if query:
            qs = urlencode({k: v for k, v in query.items() if v is not None and str(v) != ""})
            if qs:
                url = f"{url}?{qs}"
        data = None
        req_headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
            "User-Agent": "cizhenyu-crmmcp/0.2",
        }
        if headers:
            for k, v in headers.items():
                if v is not None and str(v) != "":
                    req_headers[str(k)] = str(v)
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            req_headers["Content-Type"] = "application/json"

        last = ""
        for attempt in range(4):
            if attempt:
                time.sleep(0.6 * attempt)
            req = urllib.request.Request(url, data=data, headers=req_headers, method=method.upper())
            try:
                with urllib.request.urlopen(req, context=self._ctx, timeout=120) as res:
                    text = res.read().decode("utf-8", errors="replace")
                    if not text.strip():
                        return None
                    return json.loads(text)
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", errors="replace")
                last = f"{path} → {e.code}: {text}"
                if e.code >= 500 and attempt < 3:
                    continue
                raise RuntimeError(last) from None
            except Exception as e:  # noqa: BLE001
                last = f"请求失败 {path}: {e}"
                if attempt < 3:
                    continue
                raise RuntimeError(last or f"请求失败 {path}") from None
        raise RuntimeError(last or f"请求失败 {path}")

    def get(
        self,
        path: str,
        query: dict[str, str] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return self.request("GET", path, query=query, headers=headers)

    def post(
        self,
        path: str,
        body: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return self.request("POST", path, body=body, headers=headers)

    def put(
        self,
        path: str,
        body: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return self.request("PUT", path, body=body, headers=headers)

    def delete(self, path: str, headers: dict[str, str] | None = None) -> Any:
        return self.request("DELETE", path, headers=headers)
