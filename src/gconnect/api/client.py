"""Sandbox API'sine TEK ağ çıkışı.

* Sadece izinli host'lar (kırmızı çizgi: gerçek kişiye/veriye ulaşmak = diskalifiye)
* Her yazma isteğinde deterministik Idempotency-Key; retry'da AYNI key
* Retry sadece 429 / 5xx / timeout / bağlantı hatası; 4xx'te retry YOK
* 403 -> ConsentForbiddenError (çağıran kanalı kalıcı kapatır), 422 -> UnprocessableError
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
from typing import Any, Self
from urllib.parse import urljoin, urlparse

import httpx

from gconnect.config import Settings
from gconnect.guardrails.errors import ForbiddenHost

log = logging.getLogger("gconnect.api")

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class ApiError(Exception):
    def __init__(self, status: int, body: Any, method: str, path: str) -> None:
        super().__init__(f"{method} {path} -> {status}: {body}")
        self.status, self.body, self.method, self.path = status, body, method, path


class ConsentForbiddenError(ApiError):
    """403: izin yok. Bu kanal o lead için KALICI kapatılmalı."""


class UnprocessableError(ApiError):
    """422: ör. onaysız sipariş. Retry yok."""


def make_idempotency_key(lead_id: str, action: str, source_event_id: str | None, payload: Any = None) -> str:
    """Aynı mantıksal yazma -> her zaman aynı key (retry ve çökme sonrası yeniden işleme güvenli)."""
    payload_hash = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False).encode()
    ).hexdigest()[:16]
    raw = f"{lead_id}|{action}|{source_event_id or '-'}|{payload_hash}"
    return hashlib.sha256(raw.encode()).hexdigest()[:40]


class SandboxClient:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.s = settings
        headers = {"Accept": "application/json"}
        if settings.api_key:
            val = f"{settings.auth_scheme} {settings.api_key}".strip() if settings.auth_scheme else settings.api_key
            headers[settings.auth_header] = val
        self._http = httpx.AsyncClient(
            base_url=settings.sandbox_base_url,
            headers=headers,
            timeout=settings.http_timeout_s,
            transport=transport,
            follow_redirects=False,  # yönlendirme ile başka host'a kaçış yok
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    def _assert_host(self, path: str) -> None:
        url = urljoin(self.s.sandbox_base_url.rstrip("/") + "/", path.lstrip("/"))
        host = (urlparse(url).hostname or "").lower()
        if host != self.s.sandbox_host:
            raise ForbiddenHost(f"sandbox dışı host engellendi: {host!r}")

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        method = method.upper()
        if path.startswith(("http://", "https://", "//")):
            raise ForbiddenHost(f"mutlak URL kabul edilmez: {path}")
        self._assert_host(path)
        if method in WRITE_METHODS and not idempotency_key:
            raise ValueError(f"{method} {path}: yazma isteği Idempotency-Key olmadan atılamaz")

        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
        attempt = 0
        while True:
            attempt += 1
            try:
                resp = await self._http.request(method, path, json=json_body, params=params, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError) as e:
                if attempt > self.s.http_max_retries:
                    raise
                await self._sleep(attempt, None)
                log.warning("retry %s %s (%s), deneme %d", method, path, type(e).__name__, attempt)
                continue

            if resp.status_code in RETRYABLE_STATUS and attempt <= self.s.http_max_retries:
                await self._sleep(attempt, resp.headers.get("Retry-After"))
                log.warning("retry %s %s status=%d deneme %d", method, path, resp.status_code, attempt)
                continue

            body = _body(resp)
            if resp.status_code == 403:
                raise ConsentForbiddenError(403, body, method, path)
            if resp.status_code == 422:
                raise UnprocessableError(422, body, method, path)
            if resp.status_code >= 400:
                raise ApiError(resp.status_code, body, method, path)
            return body

    async def _sleep(self, attempt: int, retry_after: str | None) -> None:
        delay = None
        if retry_after:
            try:
                delay = float(retry_after)
            except ValueError:
                delay = None
        if delay is None:
            delay = min(8.0, 0.5 * 2 ** (attempt - 1)) + random.uniform(0, 0.3)
        await asyncio.sleep(delay)

    async def get(self, path: str, **params: Any) -> Any:
        return await self.request("GET", path, params=params or None)

    async def post(self, path: str, body: Any, *, idempotency_key: str) -> Any:
        return await self.request("POST", path, json_body=body, idempotency_key=idempotency_key)


def _body(resp: httpx.Response) -> Any:
    if not resp.content:
        return None
    try:
        return resp.json()
    except ValueError:
        return resp.text
