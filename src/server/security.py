"""Security, privacy (NĐ 13/2023/NĐ-CP), and XSS sanitization utilities.

Implements:
- GOTCHA-19: scrypt password hashing with per-user random salt & constant-time compare,
  SHA-256 hashed opaque session tokens, phone overview masking.
- GOTCHA-XSS-CV: control-char stripping, Unicode NFC normalization, HTML escaping.
"""

from __future__ import annotations

import hashlib
import hmac
import html
import re
import secrets
import unicodedata

SCRYPT_N = 16384
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SALT_BYTES = 16

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_ALLOWED_RE = re.compile(r"^[0-9+\-\s().]+$")


def generate_id(prefix: str) -> str:
    """Generate a cryptographically random prefixed identifier."""
    return f"{prefix}_{secrets.token_hex(6)}"


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    """Hash a password with scrypt and a per-user 16-byte random salt.

    Returns (password_hash_hex, salt_hex).
    """
    raw_salt = salt if salt is not None else secrets.token_bytes(SALT_BYTES)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=raw_salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return derived.hex(), raw_salt.hex()


def verify_password(password: str, password_hash_hex: str, salt_hex: str) -> bool:
    """Verify password against stored scrypt hash using constant-time comparison."""
    try:
        raw_salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(password_hash_hex)
    except ValueError:
        return False
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=raw_salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return hmac.compare_digest(derived, expected)


def generate_session_token() -> tuple[str, str]:
    """Generate a secure random Bearer token and its SHA-256 digest for DB storage.

    Returns (raw_token, token_hash_hex). Never store or log raw_token.
    """
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_session_token(raw_token)


def hash_session_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of an opaque session token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def mask_phone_overview(phone: str | None) -> str | None:
    """Mask a phone number for overview/profile responses per NĐ 13/2023/NĐ-CP.

    Examples:
    - '+84 (0) 912.345.678' -> '0912***678'
    - '0912345678' -> '0912***678'
    - '123456' -> '12***6'
    - None / '' -> None
    """
    if phone is None:
        return None
    stripped = phone.strip()
    if not stripped:
        return None

    digits = re.sub(r"\D", "", stripped)
    if not digits:
        return None

    # Normalize Vietnamese international formats (+84 (0) 912.345.678 or +84 912 345 678)
    if digits.startswith("840") and len(digits) >= 11:
        digits = "0" + digits[3:]
    elif stripped.startswith("+84") and digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]

    if len(digits) >= 7:
        return f"{digits[:4]}***{digits[-3:]}"
    if len(digits) >= 4:
        return f"{digits[:2]}***{digits[-1]}"
    return "***"


def strip_control_chars(text: str) -> str:
    """Remove null bytes and dangerous ASCII control characters and NFC-normalize."""
    cleaned = _CONTROL_CHARS_RE.sub("", text)
    return unicodedata.normalize("NFC", cleaned)


def sanitize_text(text: str, max_len: int = 1000) -> str:
    """Sanitize and HTML-escape untrusted user text per GOTCHA-XSS-CV."""
    cleaned = strip_control_chars(text).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len]
    return html.escape(cleaned, quote=True)


def normalize_email(email: str) -> str:
    """Validate and normalize an email address (trimmed & lowercased)."""
    cleaned = strip_control_chars(email).strip().lower()
    if not cleaned or len(cleaned) > 254 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address format")
    return cleaned


def validate_phone(phone: str | None) -> str | None:
    """Validate an optional phone number string."""
    if phone is None:
        return None
    cleaned = strip_control_chars(phone).strip()
    if not cleaned:
        return None
    if len(cleaned) < 7 or len(cleaned) > 25 or not _PHONE_ALLOWED_RE.match(cleaned):
        raise ValueError("Invalid phone number format")
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) < 7 or len(digits) > 15:
        raise ValueError("Phone number must contain between 7 and 15 digits")
    return cleaned


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter for auth & sensitive PII endpoints."""

    def __init__(self) -> None:
        from collections import deque
        from threading import Lock

        self._lock = Lock()
        self._buckets: dict[str, deque[float]] = {}
        self._deque_cls = deque

    def check(self, key: str, *, limit: int, window_sec: float, now: float | None = None) -> tuple[bool, int]:
        """Return (allowed, retry_after_sec). Evicts timestamps outside the rolling window."""
        import math
        import time

        ts = time.monotonic() if now is None else now
        cutoff = ts - window_sec
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = self._deque_cls()
                self._buckets[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, math.ceil(window_sec - (ts - bucket[0])))
                return False, retry_after
            bucket.append(ts)
            return True, 0

    def reset(self) -> None:
        """Clear all rate-limit buckets (used by automated test suites)."""
        with self._lock:
            self._buckets.clear()
