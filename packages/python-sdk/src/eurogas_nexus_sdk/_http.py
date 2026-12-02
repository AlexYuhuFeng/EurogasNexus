"""SDK HTTP transport helpers: connection pooling, retries, ETag 304 caching, and auth headers.

Release deployments require the deployment token on every request and an
explicit operator principal (``EUROGAS_NEXUS_PRINCIPAL``) for OPERATOR routes.
Both are read from the environment for standalone module functions, or passed
explicitly per instance to :class:`eurogas_nexus_sdk.NexusClient` /
:class:`eurogas_nexus_sdk.AsyncNexusClient` so concurrent callers never leak
credentials through global process state.

Performance and resilience features (Wave 13):
* Persistent thread-safe ``httpx.Client`` keep-alive connection pool (avoids per-request
  TCP/TLS handshakes on paged and repeated reads).
* Client-side ``ETag`` / ``If-None-Match`` conditional cache (:class:`EtagCache`) paired
  with the server's ``ConditionalReadMiddleware`` (returns cached 200 payloads on 304).
* Automatic jittered exponential-backoff retries on idempotent GET requests for transient
  ``429``, ``502``, ``503``, ``504`` and transport errors, honoring ``Retry-After``.
* Backward-compatible dispatch: when a test monkeypatches ``httpx.get`` / ``httpx.post``
  directly, standalone helpers honor the monkeypatch without bypassing it.
"""

from __future__ import annotations

import asyncio
import atexit
import hashlib
import os
import random
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

import httpx

API_TOKEN_ENV = "EUROGAS_NEXUS_PUBLIC_API_TOKEN"
LEGACY_API_TOKEN_ENV = "EUROGAS_NEXUS_API_TOKEN"
PRINCIPAL_ENV = "EUROGAS_NEXUS_PRINCIPAL"
IDENTITY_ENV = "EUROGAS_NEXUS_IDENTITY_BEARER"
PRINCIPAL_HEADER = "X-Eurogas-Principal"
IDENTITY_HEADER = "X-Eurogas-Identity"

_UNSET = object()

# Snapshot original module-level httpx functions at import time so standalone helpers
# detect monkeypatches in legacy unit tests and remain 100% backward compatible.
_ORIG_HTTPX_GET = httpx.get
_ORIG_HTTPX_POST = httpx.post
_ORIG_HTTPX_PUT = httpx.put
_ORIG_HTTPX_PATCH = httpx.patch

_RETRYABLE_STATUSES = frozenset({429, 502, 503, 504})


@dataclass(frozen=True)
class RetryPolicy:
    """Bounded jittered exponential backoff policy for transient HTTP/network errors."""

    max_retries: int = 2
    base_delay_seconds: float = 0.25
    max_delay_seconds: float = 8.0
    retry_statuses: frozenset[int] = _RETRYABLE_STATUSES

    def delay_for(self, attempt: int, retry_after_header: str | None = None) -> float:
        if retry_after_header:
            try:
                parsed = float(retry_after_header.strip())
                if parsed >= 0.0:
                    return min(self.max_delay_seconds, parsed)
            except ValueError:
                pass
        exp = min(self.max_delay_seconds, self.base_delay_seconds * (2**attempt))
        # Full jitter in [0.5 * exp, 1.0 * exp] avoids synchronized thundering herds.
        return exp * (0.5 + 0.5 * random.random())


DEFAULT_RETRY_POLICY = RetryPolicy()


class EtagCache:
    """Thread-safe bounded LRU cache mapping request keys to ``(etag, response)`` pairs.

    Keys include a SHA-256 fingerprint of the request's auth headers so two principals or
    tokens can never observe each other's cached conditional responses.
    """

    def __init__(self, max_entries: int = 512) -> None:
        self._max_entries = max(1, int(max_entries))
        self._lock = threading.Lock()
        self._store: OrderedDict[
            tuple[str, tuple[tuple[str, str], ...], str], tuple[str, httpx.Response]
        ] = OrderedDict()

    @staticmethod
    def _auth_fingerprint(headers: dict[str, str]) -> str:
        relevant = tuple(
            (k.lower(), v)
            for k, v in sorted(headers.items())
            if k.lower() in {"authorization", "x-eurogas-principal", "x-eurogas-identity", "cookie"}
        )
        if not relevant:
            return "anon"
        digest = hashlib.sha256(repr(relevant).encode("utf-8")).hexdigest()[:16]
        return digest

    @staticmethod
    def _norm_params(params: Any) -> tuple[tuple[str, str], ...]:
        if not params or params is _UNSET:
            return ()
        if isinstance(params, dict):
            return tuple(sorted((str(k), str(v)) for k, v in params.items() if v is not None))
        return ()

    def make_key(
        self, url: str, params: Any, headers: dict[str, str]
    ) -> tuple[str, tuple[tuple[str, str], ...], str]:
        return (url, self._norm_params(params), self._auth_fingerprint(headers))

    def get(
        self, key: tuple[str, tuple[tuple[str, str], ...], str]
    ) -> tuple[str, httpx.Response] | None:
        with self._lock:
            entry = self._store.get(key)
            if entry is not None:
                self._store.move_to_end(key)
            return entry

    def put(
        self,
        key: tuple[str, tuple[tuple[str, str], ...], str],
        etag: str,
        response: httpx.Response,
    ) -> None:
        with self._lock:
            self._store[key] = (etag, response)
            self._store.move_to_end(key)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)


_CLIENT_LOCK = threading.Lock()
_DEFAULT_CLIENT: httpx.Client | None = None
_DEFAULT_ETAG_CACHE = EtagCache(max_entries=512)


def _get_default_client() -> httpx.Client:
    """Return process-wide pooled httpx.Client with keep-alive connections."""

    global _DEFAULT_CLIENT
    with _CLIENT_LOCK:
        if _DEFAULT_CLIENT is None or _DEFAULT_CLIENT.is_closed:
            _DEFAULT_CLIENT = httpx.Client(
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50),
                follow_redirects=False,
            )
        return _DEFAULT_CLIENT


def close_default_client() -> None:
    """Close the shared default pooled HTTP client and clear its ETag cache."""

    global _DEFAULT_CLIENT
    with _CLIENT_LOCK:
        if _DEFAULT_CLIENT is not None and not _DEFAULT_CLIENT.is_closed:
            _DEFAULT_CLIENT.close()
        _DEFAULT_CLIENT = None
    _DEFAULT_ETAG_CACHE.clear()


atexit.register(close_default_client)


class NexusAPIError(httpx.HTTPStatusError):
    """A refusal or failure from the Eurogas Nexus API, with the server's stable fields.

    Every SDK call raises this from ``response.raise_for_status()``. It is an
    ``httpx.HTTPStatusError``, so existing ``except httpx.HTTPStatusError`` handlers keep
    working; new code can read the fields instead of parsing the body:

    * ``status_code``: the HTTP status;
    * ``code``: the endpoint's own stable code (``permission_denied``, ``cargo_not_found``,
      ...) when it gave one, else the envelope's ``error``; ``None`` when the body carried
      neither (a proxy page, for example);
    * ``error`` and ``family``: the envelope's catalogue code and family (``not_found``,
      ``VALIDATION``), the same for every endpoint;
    * ``message``: what the server said, in words;
    * ``recoverability``: the server's hint (``retry``, ``fix_request``, ...) when given;
    * ``correlation_id``: quote it to an administrator to find the request in the logs;
    * ``detail``: the full ``detail`` object as sent.
    """

    def __init__(self, response: httpx.Response) -> None:
        body: Any = None
        try:
            body = response.json()
        except ValueError:
            body = None
        detail = body.get("detail") if isinstance(body, dict) else None
        self.status_code = response.status_code
        self.detail = detail
        self.code: str | None = None
        self.message = ""
        if isinstance(detail, dict):
            self.code = detail.get("code")
            self.message = str(detail.get("message") or "")
        elif isinstance(detail, list):  # request validation: one entry per field
            self.code = "validation_failed"
            self.message = "; ".join(
                f"{'.'.join(str(part) for part in item.get('loc', ()))}: {item.get('msg')}"
                for item in detail
                if isinstance(item, dict)
            )
        elif isinstance(detail, str):
            self.message = detail
        envelope = body if isinstance(body, dict) else {}
        self.error = envelope.get("error")
        self.family = envelope.get("family")
        if self.code is None and isinstance(self.error, str):
            self.code = self.error
        self.recoverability = envelope.get("recoverability")
        self.correlation_id = envelope.get("correlation_id") or response.headers.get(
            "x-request-id"
        )
        text = f"{response.status_code} {self.code or response.reason_phrase}"
        if self.message:
            text += f": {self.message}"
        if self.correlation_id:
            text += f" (correlation id {self.correlation_id})"
        super().__init__(text, request=response.request, response=response)


def _raise_typed(response: httpx.Response) -> httpx.Response:
    if response.is_success:
        return response
    raise NexusAPIError(response)


def _clean(url: str) -> str:
    """Collapse doubled slashes in the path, so ``base_url`` may end with ``/`` everywhere."""

    scheme, separator, rest = url.partition("://")
    if not separator:
        return url
    path, query_mark, query = rest.partition("?")
    while "//" in path:
        path = path.replace("//", "/")
    return f"{scheme}://{path}{query_mark}{query}"


def _typed(response: httpx.Response) -> httpx.Response:
    """Make ``response.raise_for_status()`` raise :class:`NexusAPIError`."""

    response.raise_for_status = lambda: _raise_typed(response)  # type: ignore[method-assign]
    return response


def resolve_api_token(environ: dict[str, str] | None = None) -> str:
    """Return the configured deployment token, preferring the canonical name.

    ``EUROGAS_NEXUS_PUBLIC_API_TOKEN`` is the name the server reads and the one
    the shipped template documents. ``EUROGAS_NEXUS_API_TOKEN`` is accepted as a
    fallback so an existing SDK environment keeps working.
    """

    source = os.environ if environ is None else environ
    # Iterate the variable *names*, not the constant names: this tuple must hold
    # the environment keys themselves.
    for env_name in (API_TOKEN_ENV, LEGACY_API_TOKEN_ENV):
        value = (source.get(env_name) or "").strip()
        if value:
            return value
    return ""


def build_auth_headers(
    *,
    api_token: str | None = None,
    principal: str | None = None,
    identity_bearer: str | None = None,
    fallback_to_env: bool = True,
) -> dict[str, str]:
    """Assemble release-profile auth headers from explicit values or environment fallback."""

    headers: dict[str, str] = {}
    token = (api_token or "").strip() if api_token is not None else (
        resolve_api_token() if fallback_to_env else ""
    )
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resolved_principal = (
        (principal or "").strip()
        if principal is not None
        else (os.environ.get(PRINCIPAL_ENV, "").strip() if fallback_to_env else "")
    )
    if resolved_principal:
        headers[PRINCIPAL_HEADER] = resolved_principal
    resolved_identity = (
        (identity_bearer or "").strip()
        if identity_bearer is not None
        else (os.environ.get(IDENTITY_ENV, "").strip() if fallback_to_env else "")
    )
    if resolved_identity:
        headers[IDENTITY_HEADER] = resolved_identity
    return headers


def auth_headers() -> dict[str, str]:
    """Return release-profile auth headers from the environment."""

    return build_auth_headers(fallback_to_env=True)


def send_with_client(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    params: Any = _UNSET,
    json: Any = _UNSET,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
    retry_policy: RetryPolicy | None = None,
    etag_cache: EtagCache | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """Execute one request through a pooled ``httpx.Client`` with retry + ETag 304 support."""

    cleaned = _clean(url)
    upper_method = method.upper()
    req_headers = dict(headers or {})
    policy = retry_policy if retry_policy is not None else DEFAULT_RETRY_POLICY
    allow_retry = upper_method == "GET" and policy.max_retries > 0

    cache_key = None
    cached_entry = None
    if upper_method == "GET" and etag_cache is not None and "if-none-match" not in {
        k.lower() for k in req_headers
    }:
        cache_key = etag_cache.make_key(cleaned, params, req_headers)
        cached_entry = etag_cache.get(cache_key)
        if cached_entry is not None:
            req_headers["If-None-Match"] = cached_entry[0]

    req_kwargs: dict[str, Any] = dict(kwargs)
    if req_headers:
        req_kwargs["headers"] = req_headers
    if params is not _UNSET:
        req_kwargs["params"] = params
    if json is not _UNSET:
        req_kwargs["json"] = json

    max_attempts = (policy.max_retries + 1) if allow_retry else 1
    last_exc: Exception | None = None
    response: httpx.Response | None = None

    for attempt in range(max_attempts):
        try:
            response = client.request(upper_method, cleaned, timeout=timeout, **req_kwargs)
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt + 1 >= max_attempts:
                raise
            time.sleep(policy.delay_for(attempt))
            continue

        if response.status_code == 304 and cached_entry is not None:
            return _typed(cached_entry[1])

        if response.status_code in policy.retry_statuses and attempt + 1 < max_attempts:
            delay = policy.delay_for(attempt, response.headers.get("retry-after"))
            time.sleep(delay)
            continue

        break

    if response is None:  # pragma: no cover - defensive guard
        assert last_exc is not None
        raise last_exc

    if (
        upper_method == "GET"
        and response.status_code == 200
        and etag_cache is not None
        and cache_key is not None
    ):
        etag = response.headers.get("etag")
        if etag:
            etag_cache.put(cache_key, etag, response)

    return _typed(response)


async def async_send_with_client(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    params: Any = _UNSET,
    json: Any = _UNSET,
    headers: dict[str, str] | None = None,
    timeout: float = 10.0,
    retry_policy: RetryPolicy | None = None,
    etag_cache: EtagCache | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """Execute one request through a pooled ``httpx.AsyncClient`` with retry + ETag 304 support."""

    cleaned = _clean(url)
    upper_method = method.upper()
    req_headers = dict(headers or {})
    policy = retry_policy if retry_policy is not None else DEFAULT_RETRY_POLICY
    allow_retry = upper_method == "GET" and policy.max_retries > 0

    cache_key = None
    cached_entry = None
    if upper_method == "GET" and etag_cache is not None and "if-none-match" not in {
        k.lower() for k in req_headers
    }:
        cache_key = etag_cache.make_key(cleaned, params, req_headers)
        cached_entry = etag_cache.get(cache_key)
        if cached_entry is not None:
            req_headers["If-None-Match"] = cached_entry[0]

    req_kwargs: dict[str, Any] = dict(kwargs)
    if req_headers:
        req_kwargs["headers"] = req_headers
    if params is not _UNSET:
        req_kwargs["params"] = params
    if json is not _UNSET:
        req_kwargs["json"] = json

    max_attempts = (policy.max_retries + 1) if allow_retry else 1
    last_exc: Exception | None = None
    response: httpx.Response | None = None

    for attempt in range(max_attempts):
        try:
            response = await client.request(upper_method, cleaned, timeout=timeout, **req_kwargs)
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt + 1 >= max_attempts:
                raise
            await asyncio.sleep(policy.delay_for(attempt))
            continue

        if response.status_code == 304 and cached_entry is not None:
            return _typed(cached_entry[1])

        if response.status_code in policy.retry_statuses and attempt + 1 < max_attempts:
            delay = policy.delay_for(attempt, response.headers.get("retry-after"))
            await asyncio.sleep(delay)
            continue

        break

    if response is None:  # pragma: no cover - defensive guard
        assert last_exc is not None
        raise last_exc

    if (
        upper_method == "GET"
        and response.status_code == 200
        and etag_cache is not None
        and cache_key is not None
    ):
        etag = response.headers.get("etag")
        if etag:
            etag_cache.put(cache_key, etag, response)

    return _typed(response)


def put(
    url: str,
    *,
    json: Any = None,
    timeout: float = 15.0,
    headers: dict[str, str] | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """PUT with configured auth headers merged in (pooled unless httpx.put is patched)."""

    merged = {**auth_headers(), **(headers or {})}
    if httpx.put is not _ORIG_HTTPX_PUT:
        call_kwargs = dict(kwargs)
        if merged:
            call_kwargs["headers"] = merged
        return _typed(httpx.put(_clean(url), json=json, timeout=timeout, **call_kwargs))
    return send_with_client(
        _get_default_client(), "PUT", url, json=json, headers=merged, timeout=timeout, **kwargs
    )


def patch(
    url: str,
    *,
    json: Any = None,
    timeout: float = 15.0,
    headers: dict[str, str] | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """PATCH with configured auth headers merged in (pooled unless httpx.patch is patched)."""

    merged = {**auth_headers(), **(headers or {})}
    if httpx.patch is not _ORIG_HTTPX_PATCH:
        call_kwargs = dict(kwargs)
        if merged:
            call_kwargs["headers"] = merged
        return _typed(httpx.patch(_clean(url), json=json, timeout=timeout, **call_kwargs))
    return send_with_client(
        _get_default_client(), "PATCH", url, json=json, headers=merged, timeout=timeout, **kwargs
    )


def get(
    url: str,
    *,
    params: dict[str, Any] | None | object = _UNSET,
    timeout: float = 10.0,
    headers: dict[str, str] | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """GET with keep-alive pooling, retries, ETag 304 cache, and configured auth headers.

    ``params`` uses a sentinel so callers that never passed it keep not passing it
    (preserving transport call shapes when ``httpx.get`` is monkeypatched in tests).
    """

    merged = {**auth_headers(), **(headers or {})}
    if httpx.get is not _ORIG_HTTPX_GET:
        call_kwargs = dict(kwargs)
        if merged:
            call_kwargs["headers"] = merged
        if params is not _UNSET:
            call_kwargs["params"] = params
        return _typed(httpx.get(_clean(url), timeout=timeout, **call_kwargs))
    return send_with_client(
        _get_default_client(),
        "GET",
        url,
        params=params,
        headers=merged,
        timeout=timeout,
        etag_cache=_DEFAULT_ETAG_CACHE,
        **kwargs,
    )


def post(
    url: str,
    *,
    json: Any = None,
    timeout: float = 15.0,
    headers: dict[str, str] | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """POST with configured auth headers merged in (pooled when httpx.post is not monkeypatched)."""

    merged = {**auth_headers(), **(headers or {})}
    if httpx.post is not _ORIG_HTTPX_POST:
        call_kwargs = dict(kwargs)
        if merged:
            call_kwargs["headers"] = merged
        return _typed(httpx.post(_clean(url), json=json, timeout=timeout, **call_kwargs))
    return send_with_client(
        _get_default_client(), "POST", url, json=json, headers=merged, timeout=timeout, **kwargs
    )
