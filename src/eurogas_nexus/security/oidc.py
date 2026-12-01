"""Import-safe OIDC access-token verification (R32A).

Supported flow is machine-to-machine / bearer access-token validation against
a company OIDC issuer. No login redirect, PKCE, refresh token, or session is
implemented. Discovery and JWKS retrieval are lazy, cached, and bounded; this
module performs no network I/O at import time.
"""

from __future__ import annotations

import base64
import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

OIDC_ISSUER_ENV = "EUROGAS_NEXUS_OIDC_ISSUER"
OIDC_CLIENT_ID_ENV = "EUROGAS_NEXUS_OIDC_CLIENT_ID"
OIDC_AUDIENCE_ENV = "EUROGAS_NEXUS_OIDC_AUDIENCE"
OIDC_ROLE_CLAIM_ENV = "EUROGAS_NEXUS_OIDC_ROLE_CLAIM"
OIDC_SCOPE_CLAIM_ENV = "EUROGAS_NEXUS_OIDC_SCOPE_CLAIM"
OIDC_ALLOW_HTTP_ENV = "EUROGAS_NEXUS_OIDC_ALLOW_HTTP"
OIDC_CLIENT_SECRET_ENV = "EUROGAS_NEXUS_OIDC_CLIENT_SECRET"
OIDC_REDIRECT_URI_ENV = "EUROGAS_NEXUS_OIDC_REDIRECT_URI"
OIDC_PROVISIONING_MODE_ENV = "EUROGAS_NEXUS_OIDC_PROVISIONING_MODE"
OIDC_APPROVED_DOMAINS_ENV = "EUROGAS_NEXUS_OIDC_APPROVED_DOMAINS"
OIDC_GROUPS_ROLE_MAP_ENV = "EUROGAS_NEXUS_OIDC_GROUPS_ROLE_MAP"
OIDC_GROUPS_SCOPE_MAP_ENV = "EUROGAS_NEXUS_OIDC_GROUPS_SCOPE_MAP"

DISCOVERY_CACHE_TTL_SECONDS = 300.0
DEFAULT_LEEWAY_SECONDS = 60.0
SUPPORTED_ALGORITHM = "RS256"

#: Roles a group or claim value may be mapped to (EUROGAS_NEXUS_OIDC_GROUPS_ROLE_MAP).
MAPPABLE_ROLES = ("VIEWER", "SCHEDULER", "REVIEWER", "ANALYST", "OPERATOR", "ADMIN")

_cache: dict[str, tuple[float, Any]] = {}


@dataclass(frozen=True)
class OidcValidationError(Exception):
    """Safe OIDC validation failure; never carries token material."""

    code: str
    status_code: int
    message: str

    def __str__(self) -> str:
        return f"{self.code}: {self.message}"


@dataclass(frozen=True, slots=True)
class OidcIdentity:
    """Claims extracted from a verified OIDC access/id token."""

    subject: str
    name: str
    role: str
    data_scopes: tuple[str, ...]
    issuer: str
    email: str | None = None
    groups: tuple[str, ...] = ()
    #: Office code from the claim named by EUROGAS_NEXUS_SSO_OFFICE_CLAIM (directory mode).
    office: str | None = None
    #: The provider's ``email_verified`` claim when present (None: not asserted).
    email_verified: bool | None = None


def oidc_configured(environ=None) -> bool:
    """Return whether an OIDC issuer and client id are configured."""

    if environ is not None:
        return bool(str(environ.get(OIDC_ISSUER_ENV, "")).strip()) and bool(
            str(environ.get(OIDC_CLIENT_ID_ENV, "")).strip()
        )
    return bool(_issuer()) and bool(_client_id())


def validate_oidc_access_token(
    token: str | None,
    *,
    http_get: Callable[..., Any] | None = None,
    now_utc: datetime | None = None,
    leeway_seconds: float = DEFAULT_LEEWAY_SECONDS,
    expected_nonce: str | None = None,
) -> OidcIdentity:
    """Validate one OIDC access token and return its mapped identity.

    Args:
        token: Compact JWT access token.
        http_get: Injectable HTTP GET function for discovery/JWKS (tests use
            a fake; production uses the bounded httpx default).
        now_utc: Evaluation clock; defaults to now.
        leeway_seconds: Clock-skew tolerance.
        expected_nonce: Optional expected OIDC ``nonce`` claim; when provided, tokens
            without a matching string claim are rejected.

    Returns:
        OidcIdentity with subject, display name, mapped role, and scopes.

    Raises:
        OidcValidationError: When configuration, discovery, signature, or
            claims validation fails. No exception message carries the token.
    """

    issuer = _issuer()
    client_id = _client_id()
    audience = _audience() or client_id
    if not issuer or not client_id:
        raise OidcValidationError(
            code="oidc_not_configured",
            status_code=503,
            message="OIDC issuer/client id are not configured.",
        )
    if not token or not token.strip():
        raise OidcValidationError(
            code="oidc_token_missing",
            status_code=401,
            message="OIDC access token is required.",
        )

    now = _as_utc(now_utc or datetime.now(UTC))
    header, payload, signing_input, signature = _decode_jwt(token)
    _validate_header(header)
    _validate_payload_claims(
        payload,
        issuer=issuer,
        client_id=client_id,
        audience=audience,
        now_utc=now,
        leeway_seconds=leeway_seconds,
    )

    if expected_nonce is not None:
        token_nonce = payload.get("nonce")
        if not isinstance(token_nonce, str) or token_nonce != expected_nonce:
            raise OidcValidationError(
                code="oidc_nonce_invalid",
                status_code=403,
                message="OIDC token nonce does not match the authorization request.",
            )
    jwks = _cached_json(
        "jwks",
        lambda: _fetch_jwks(
            issuer,
            http_get=http_get or _default_http_get,
            allow_insecure=_allow_insecure(),
        ),
        ttl_seconds=DISCOVERY_CACHE_TTL_SECONDS,
    )
    key = _select_signing_key(jwks, header.get("kid"))
    _verify_rs256_signature(key, signing_input, signature)

    email = payload.get("email")
    groups = tuple(
        value
        for value in _claim_list(payload, "groups") + _claim_list(payload, "realm_access.groups")
        if value
    )
    return OidcIdentity(
        subject=str(payload["sub"]),
        name=_display_name(payload),
        role=_mapped_role(payload),
        data_scopes=_mapped_scopes(payload),
        issuer=issuer,
        email=email if isinstance(email, str) and email.strip() else None,
        groups=groups,
        office=_office_claim(payload),
        email_verified=(
            payload["email_verified"] if isinstance(payload.get("email_verified"), bool) else None
        ),
    )


def _office_claim(payload: dict) -> str | None:
    """Office code from the claim named by EUROGAS_NEXUS_SSO_OFFICE_CLAIM (default office)."""

    claim = os.environ.get("EUROGAS_NEXUS_SSO_OFFICE_CLAIM", "").strip() or "office"
    value = payload.get(claim)
    return str(value).strip().upper()[:16] if isinstance(value, str) and value.strip() else None


def _decode_jwt(token: str) -> tuple[dict, dict, bytes, bytes]:
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise OidcValidationError(
            code="oidc_token_malformed",
            status_code=401,
            message="OIDC access token must be a compact three-part JWT.",
        )
    try:
        header = json.loads(_b64url_decode(parts[0]))
        payload = json.loads(_b64url_decode(parts[1]))
    except (ValueError, TypeError) as exc:
        raise OidcValidationError(
            code="oidc_token_malformed",
            status_code=401,
            message="OIDC access token header/payload are not valid JSON.",
        ) from exc
    if not isinstance(header, dict) or not isinstance(payload, dict):
        raise OidcValidationError(
            code="oidc_token_malformed",
            status_code=401,
            message="OIDC access token header/payload must be JSON objects.",
        )
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    signature = _b64url_decode_raw(parts[2])
    return header, payload, signing_input, signature


def _validate_header(header: dict) -> None:
    if header.get("alg") != SUPPORTED_ALGORITHM:
        raise OidcValidationError(
            code="oidc_algorithm_unsupported",
            status_code=403,
            message="Only RS256 OIDC access tokens are accepted.",
        )
    if not header.get("kid"):
        raise OidcValidationError(
            code="oidc_token_kid_missing",
            status_code=403,
            message="OIDC access token is missing a key id (kid).",
        )


def _validate_payload_claims(
    payload: dict,
    *,
    issuer: str,
    client_id: str,
    audience: str,
    now_utc: datetime,
    leeway_seconds: float,
) -> None:
    if payload.get("iss") != issuer:
        raise OidcValidationError(
            code="oidc_issuer_invalid",
            status_code=403,
            message="OIDC access token issuer does not match configuration.",
        )
    audiences = payload.get("aud")
    if isinstance(audiences, list):
        valid_audiences = {client_id, audience}
        if not any(value in valid_audiences for value in audiences):
            raise OidcValidationError(
                code="oidc_audience_invalid",
                status_code=403,
                message="OIDC access token audience does not match configuration.",
            )
    elif audiences not in {client_id, audience}:
        raise OidcValidationError(
            code="oidc_audience_invalid",
            status_code=403,
            message="OIDC access token audience does not match configuration.",
        )
    if not isinstance(payload.get("sub"), str) or not payload["sub"].strip():
        raise OidcValidationError(
            code="oidc_subject_missing",
            status_code=403,
            message="OIDC access token is missing a subject claim.",
        )
    exp = payload.get("exp")
    if not isinstance(exp, int | float) or _epoch_seconds(exp) <= (
        now_utc.timestamp() - leeway_seconds
    ):
        raise OidcValidationError(
            code="oidc_token_expired",
            status_code=401,
            message="OIDC access token has expired.",
        )
    nbf = payload.get("nbf")
    if nbf is not None and (
        not isinstance(nbf, int | float)
        or _epoch_seconds(nbf) > now_utc.timestamp() + leeway_seconds
    ):
        raise OidcValidationError(
            code="oidc_token_not_yet_valid",
            status_code=403,
            message="OIDC access token is not valid yet.",
        )


def _mapped_role(payload: dict) -> str:
    """The role from explicitly configured mappings only (security review M3).

    The values of the role claim (``EUROGAS_NEXUS_OIDC_ROLE_CLAIM``), ``realm_access.roles``
    and the ``groups`` claim are looked up, exactly, in ``EUROGAS_NEXUS_OIDC_GROUPS_ROLE_MAP``.
    Generic names (``admin``, ``ops``) and the OAuth ``scope`` string are never read as roles:
    a realm-wide role another application uses must not make someone an administrator here.
    Use application-prefixed group names in the map (``eurogas-nexus-admin``).
    """

    mapping = _groups_role_map()
    values = set(_claim_list(payload, _role_claim()))
    values.update(_claim_list(payload, "realm_access.roles"))
    values.update(_claim_list(payload, "groups"))
    matched = [mapping[value] for value in values if value in mapping]
    if not matched:
        # No mapped role: least privilege rather than fail-open.
        return "VIEWER"
    return max(matched, key=MAPPABLE_ROLES.index)


def _mapped_scopes(payload: dict) -> tuple[str, ...]:
    """Data scopes from the group map, and from a scope claim only when one is configured.

    A token never grants ``*`` or an explicit permission (``PERM:``): those are given by an
    administrator in the application (security review M3).
    """

    groups = set(_claim_list(payload, "groups")) | set(_claim_list(payload, _role_claim()))
    scopes: list[str] = []
    for group, items in _groups_scope_map().items():
        if group in groups:
            scopes.extend(items)
    claim = os.environ.get(OIDC_SCOPE_CLAIM_ENV, "").strip()
    if claim:
        scopes.extend(_claim_list(payload, claim))
    clean = [
        value.strip()
        for value in scopes
        if value.strip() and value.strip() != "*" and not value.strip().upper().startswith("PERM:")
    ]
    return tuple(dict.fromkeys(clean))


def _display_name(payload: dict) -> str:
    for key in ("preferred_username", "email", "name"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return str(payload["sub"])


def _claim_list(payload: dict, claim: str) -> list[str]:
    value: Any = payload
    for part in claim.split("."):
        if not isinstance(value, dict):
            return []
        value = value.get(part)
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value if isinstance(item, str)]
    return []


def _select_signing_key(jwks: dict, kid: str | None) -> dict:
    keys = jwks.get("keys")
    if not isinstance(keys, list):
        raise OidcValidationError(
            code="oidc_jwks_invalid",
            status_code=503,
            message="OIDC JWKS response is missing keys.",
        )
    for key in keys:
        if isinstance(key, dict) and key.get("kid") == kid and key.get("kty") == "RSA":
            return key
    raise OidcValidationError(
        code="oidc_jwks_key_missing",
        status_code=403,
        message="OIDC JWKS has no matching RSA signing key.",
    )


def _verify_rs256_signature(key: dict, signing_input: bytes, signature: bytes) -> None:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa

        n = int.from_bytes(_b64url_decode_raw(key["n"]), "big")
        e = int.from_bytes(_b64url_decode_raw(key["e"]), "big")
        public_key = rsa.RSAPublicNumbers(e, n).public_key()
        # Re-serialize once to reject structurally invalid public keys early.
        public_key.public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        public_key.verify(
            signature,
            signing_input,
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
    except (KeyError, TypeError, ValueError, InvalidSignature) as exc:
        raise OidcValidationError(
            code="oidc_signature_invalid",
            status_code=403,
            message="OIDC access token signature is invalid.",
        ) from exc


def _fetch_jwks(
    issuer: str,
    *,
    http_get: Callable[..., Any],
    allow_insecure: bool,
) -> dict:
    if not issuer.startswith("https://") and not allow_insecure:
        raise OidcValidationError(
            code="oidc_issuer_insecure",
            status_code=503,
            message=(
                "OIDC issuer must use https://; set EUROGAS_NEXUS_OIDC_ALLOW_HTTP "
                "only for a reviewed development/test issuer."
            ),
        )
    discovery = _cached_json(
        "discovery",
        lambda: _fetch_discovery(issuer, http_get=http_get),
        ttl_seconds=DISCOVERY_CACHE_TTL_SECONDS,
    )
    jwks_uri = discovery.get("jwks_uri")
    if not isinstance(jwks_uri, str) or not jwks_uri:
        raise OidcValidationError(
            code="oidc_discovery_invalid",
            status_code=503,
            message="OIDC discovery response is missing jwks_uri.",
        )
    response = http_get(jwks_uri, timeout=5.0)
    try:
        status_code = int(getattr(response, "status_code", 0))
        if status_code != 200:
            raise OidcValidationError(
                code="oidc_jwks_unavailable",
                status_code=503,
                message="OIDC JWKS endpoint did not return 200.",
            )
        data = response.json()
    except OidcValidationError:
        raise
    except Exception as exc:
        raise OidcValidationError(
            code="oidc_jwks_unavailable",
            status_code=503,
            message="OIDC JWKS endpoint is unavailable or invalid.",
        ) from exc
    if not isinstance(data, dict):
        raise OidcValidationError(
            code="oidc_jwks_invalid",
            status_code=503,
            message="OIDC JWKS response is not a JSON object.",
        )
    return data


def _fetch_discovery(issuer: str, *, http_get: Callable[..., Any]) -> dict:
    url = f"{issuer.rstrip('/')}/.well-known/openid-configuration"
    try:
        response = http_get(url, timeout=5.0)
        if int(getattr(response, "status_code", 0)) != 200:
            raise OidcValidationError(
                code="oidc_discovery_unavailable",
                status_code=503,
                message="OIDC discovery endpoint did not return 200.",
            )
        data = response.json()
    except OidcValidationError:
        raise
    except Exception as exc:
        raise OidcValidationError(
            code="oidc_discovery_unavailable",
            status_code=503,
            message="OIDC discovery endpoint is unavailable or invalid.",
        ) from exc
    if not isinstance(data, dict) or data.get("issuer") != issuer:
        raise OidcValidationError(
            code="oidc_discovery_invalid",
            status_code=503,
            message="OIDC discovery issuer does not match configuration.",
        )
    return data


def oidc_discovery(http_get: Callable[..., Any] | None = None) -> dict:
    """Return the configured issuer discovery document (cached)."""

    issuer = _issuer()
    if not issuer:
        raise OidcValidationError(
            code="oidc_not_configured",
            status_code=503,
            message="OIDC issuer is not configured.",
        )
    return _cached_json(
        "discovery",
        lambda: _fetch_discovery(issuer, http_get=http_get or _default_http_get),
        ttl_seconds=DISCOVERY_CACHE_TTL_SECONDS,
    )


def oidc_authorization_url(
    *,
    state: str,
    code_challenge: str,
    redirect_uri: str,
    nonce: str,
    http_get: Callable[..., Any] | None = None,
) -> str:
    """Build a provider-neutral authorization-code + PKCE login URL."""

    from urllib.parse import urlencode

    discovery = oidc_discovery(http_get=http_get)
    endpoint = discovery.get("authorization_endpoint")
    if not isinstance(endpoint, str) or not endpoint:
        raise OidcValidationError(
            code="oidc_discovery_invalid",
            status_code=503,
            message="OIDC discovery is missing authorization_endpoint.",
        )
    params = {
        "response_type": "code",
        "client_id": _client_id(),
        "redirect_uri": redirect_uri,
        "scope": "openid profile email roles entitlements",
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    separator = "&" if "?" in endpoint else "?"
    return f"{endpoint}{separator}{urlencode(params)}"


def exchange_authorization_code(
    *,
    code: str,
    code_verifier: str,
    redirect_uri: str,
    http_get: Callable[..., Any] | None = None,
    http_post: Callable[..., Any] | None = None,
) -> dict:
    """Exchange one authorization code at the provider token endpoint."""

    discovery = oidc_discovery(http_get=http_get)
    endpoint = discovery.get("token_endpoint")
    if not isinstance(endpoint, str) or not endpoint:
        raise OidcValidationError(
            code="oidc_discovery_invalid",
            status_code=503,
            message="OIDC discovery is missing token_endpoint.",
        )
    payload = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "client_id": _client_id(),
        "code_verifier": code_verifier,
    }
    secret = _client_secret()
    post = http_post or _default_http_post
    try:
        response = post(
            endpoint,
            data=payload,
            auth=(_client_id(), secret) if secret else None,
            timeout=5.0,
        )
        if int(getattr(response, "status_code", 0)) != 200:
            raise OidcValidationError(
                code="oidc_token_exchange_failed",
                status_code=403,
                message="OIDC token endpoint rejected the authorization code.",
            )
        data = response.json()
    except OidcValidationError:
        raise
    except Exception as exc:
        raise OidcValidationError(
            code="oidc_token_exchange_unavailable",
            status_code=503,
            message="OIDC token endpoint is unavailable.",
        ) from exc
    if not isinstance(data, dict):
        raise OidcValidationError(
            code="oidc_token_exchange_invalid",
            status_code=503,
            message="OIDC token endpoint returned a non-object response.",
        )
    return data


def configured_oidc_profile() -> dict:
    """Return the safe, non-secret OIDC configuration profile for admins."""

    return {
        "issuer": _issuer(),
        "client_id": _client_id(),
        "audience": _audience() or _client_id(),
        "redirect_uri": oidc_redirect_uri(),
        "provisioning_mode": _provisioning_mode(),
        "role_claim": _role_claim(),
        "scope_claim": _scope_claim(),
        "client_secret_configured": bool(_client_secret()),
        "groups_role_map": _groups_role_map(),
        "groups_scope_map": _groups_scope_map(),
    }


def oidc_redirect_uri() -> str:
    return os.environ.get(OIDC_REDIRECT_URI_ENV, "").strip() or "/api/auth/oidc/callback"


def provisioning_mode() -> str:
    return _provisioning_mode()


def approved_domains() -> tuple[str, ...]:
    return tuple(
        value.strip().lower()
        for value in os.environ.get(OIDC_APPROVED_DOMAINS_ENV, "").split(",")
        if value.strip()
    )


def groups_role_map() -> dict[str, str]:
    return _groups_role_map()


def groups_scope_map() -> dict[str, list[str]]:
    return _groups_scope_map()


def clear_oidc_cache() -> None:
    """Clear cached discovery/JWKS documents (tests and forced refresh)."""

    _cache.clear()


def _cached_json(name: str, loader: Callable[[], Any], *, ttl_seconds: float) -> Any:
    now = time.monotonic()
    cached = _cache.get(name)
    if cached is not None and cached[0] > now:
        return cached[1]
    value = loader()
    _cache[name] = (now + ttl_seconds, value)
    return value


def _default_http_post(url: str, *, data: dict, auth=None, timeout: float):
    import httpx

    return httpx.post(url, data=data, auth=auth, timeout=timeout, follow_redirects=True)


def _client_secret() -> str:
    return os.environ.get(OIDC_CLIENT_SECRET_ENV, "").strip()


def _provisioning_mode() -> str:
    return os.environ.get(OIDC_PROVISIONING_MODE_ENV, "preprovisioned").strip().lower()


def _groups_role_map() -> dict[str, str]:
    raw = os.environ.get(OIDC_GROUPS_ROLE_MAP_ENV, "").strip()
    try:
        value = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}
    if not isinstance(value, dict):
        return {}
    return {
        str(key): str(item).upper()
        for key, item in value.items()
        if str(item).upper() in MAPPABLE_ROLES
    }


def _groups_scope_map() -> dict[str, list[str]]:
    raw = os.environ.get(OIDC_GROUPS_SCOPE_MAP_ENV, "").strip()
    try:
        value = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}
    if not isinstance(value, dict):
        return {}
    return {
        str(key): [str(item) for item in (items or [])]
        for key, items in value.items()
        if isinstance(items, list)
    }


def _default_http_get(url: str, *, timeout: float):
    import httpx

    return httpx.get(url, timeout=timeout, follow_redirects=True)


def _b64url_decode(value: str) -> str:
    return _b64url_decode_raw(value).decode("utf-8")


def _b64url_decode_raw(value: str) -> bytes:
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _epoch_seconds(value: int | float) -> float:
    return float(value)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _issuer() -> str:
    return os.environ.get(OIDC_ISSUER_ENV, "").strip()


def _client_id() -> str:
    return os.environ.get(OIDC_CLIENT_ID_ENV, "").strip()


def _audience() -> str:
    return os.environ.get(OIDC_AUDIENCE_ENV, "").strip()


def _role_claim() -> str:
    return os.environ.get(OIDC_ROLE_CLAIM_ENV, "roles").strip() or "roles"


def _scope_claim() -> str:
    # No default (security review M3): a scope claim is read only when one is configured.
    return os.environ.get(OIDC_SCOPE_CLAIM_ENV, "").strip()


def _allow_insecure() -> bool:
    return os.environ.get(OIDC_ALLOW_HTTP_ENV, "").strip().lower() in {"1", "true", "yes"}
