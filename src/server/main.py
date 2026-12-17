"""FastAPI application for HSK Master Webapp (19 REST endpoints + SPA static serving).

Implements docs/openapi_contract.md v1.0 and all ADLC Gotchas:
- GOTCHA-04: 1MB max request body enforcement (HTTP 413) + block PDF/multipart uploads (HTTP 415).
- GOTCHA-19: scrypt password hashing, hashed Bearer tokens, strict per-user scoping (zero IDOR),
  phone overview masking, audited PII reveal, portable JSON export, atomic account deletion.
- GOTCHA-XSS-CV: sanitize/HTML-escape all untrusted text inputs + defensive security headers.
- GOTCHA-HSK-PINYIN: tone conversion & tone extraction per official Pinyin vowel priority rules.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.server import ai_graders_v2, catalog_v2, db, exam_engine_v2, roleplay_engine
from src.server.curriculum_data import (
    GRAMMAR_DATA,
    HSK_LEVEL_META,
    QUIZ_BY_ID,
    QUIZ_DATA,
    VOCAB_BY_ID,
    VOCAB_DATA,
)
from src.server.exam_engine import MockExamEngine, validate_hsk_curriculum_dataset
from src.server.hsk_core import extract_tones, to_tone_marks, utc_now_iso
from src.server.security import (
    SlidingWindowRateLimiter,
    mask_phone_overview,
    normalize_email,
    sanitize_text,
    strip_control_chars,
    validate_phone,
    verify_password,
)

APP_VERSION = "1.0.0"
EXAM_STUDIO_VERSION = "2.0.0"
SERVICE_NAME = "hsk-master-webapp"
MAX_BODY_BYTES = 1_048_576  # 1 MB (GOTCHA-04)
WEB_DIR = Path(__file__).resolve().parent.parent / "web"

logger = logging.getLogger("hsk_master.server")
rate_limiter = SlidingWindowRateLimiter()

_SECURITY_HEADERS: list[tuple[bytes, bytes]] = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"strict-transport-security", b"max-age=31536000; includeSubDomains"),
    (b"permissions-policy", b"geolocation=(), microphone=(self), camera=()"),
    (
        b"content-security-policy",
        (
            b"default-src 'self'; "
            b"script-src 'self'; "
            b"style-src 'self' 'unsafe-inline'; "
            b"img-src 'self' data:; "
            b"font-src 'self' data:; "
            b"connect-src 'self'; "
            b"frame-ancestors 'none'; "
            b"object-src 'none'; "
            b"base-uri 'self'"
        ),
    ),
]


class APIError(Exception):
    """Structured API error rendered in the standard error envelope."""

    def __init__(
        self,
        status_code: int,
        error: str,
        code: str,
        extra: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(error)
        self.status_code = status_code
        self.error = error
        self.code = code
        self.extra = extra or {}
        self.headers = headers or {}


class _PayloadTooLargeError(Exception):
    """Internal signal raised when streamed body exceeds MAX_BODY_BYTES."""


class SecurityAndLimitsMiddleware:
    """Pure ASGI middleware enforcing GOTCHA-04 limits, security headers, and safe logging."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.monotonic()
        method = scope.get("method", "GET")
        path = scope.get("path", "/")
        headers = {k.lower(): v for k, v in scope.get("headers", [])}

        # GOTCHA-04: Reject raw PDF and multipart uploads with 415
        raw_ct = headers.get(b"content-type", b"").decode("latin-1").lower().strip()
        media_type = raw_ct.split(";", 1)[0].strip()
        if media_type in ("application/pdf", "multipart/form-data"):
            await self._send_json_error(
                send,
                status_code=415,
                payload={
                    "error": "Unsupported media type; raw PDF and multipart uploads are not allowed",
                    "code": "UNSUPPORTED_MEDIA_TYPE",
                },
            )
            return

        # GOTCHA-04: Reject requests with Content-Length > 1MB immediately with 413
        raw_cl = headers.get(b"content-length")
        if raw_cl is not None:
            try:
                content_length = int(raw_cl.decode("latin-1").strip())
            except ValueError:
                await self._send_json_error(
                    send,
                    status_code=400,
                    payload={"error": "Invalid Content-Length header", "code": "VALIDATION_ERROR"},
                )
                return
            if content_length > MAX_BODY_BYTES:
                await self._send_json_error(
                    send,
                    status_code=413,
                    payload={
                        "error": "Payload exceeds maximum allowed size of 1MB",
                        "code": "PAYLOAD_TOO_LARGE",
                        "max_bytes": MAX_BODY_BYTES,
                    },
                )
                return

        # Also guard streamed/chunked bodies without Content-Length
        bytes_read = 0
        response_started = False
        status_code_seen = 500

        async def guarded_receive() -> Message:
            nonlocal bytes_read
            message = await receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                bytes_read += len(body)
                if bytes_read > MAX_BODY_BYTES:
                    raise _PayloadTooLargeError()
            return message

        async def send_with_headers(message: Message) -> None:
            nonlocal response_started, status_code_seen
            if message["type"] == "http.response.start":
                response_started = True
                status_code_seen = int(message["status"])
                existing = list(message.get("headers", []))
                existing_keys = {k.lower() for k, _ in existing}
                for hk, hv in _SECURITY_HEADERS:
                    if hk not in existing_keys:
                        existing.append((hk, hv))
                message = {**message, "headers": existing}
            await send(message)

        try:
            await self.app(scope, guarded_receive, send_with_headers)
        except _PayloadTooLargeError:
            status_code_seen = 413
            if not response_started:
                await self._send_json_error(
                    send,
                    status_code=413,
                    payload={
                        "error": "Payload exceeds maximum allowed size of 1MB",
                        "code": "PAYLOAD_TOO_LARGE",
                        "max_bytes": MAX_BODY_BYTES,
                    },
                )
        finally:
            elapsed_ms = round((time.monotonic() - start) * 1000.0, 2)
            # Safe structured log: NEVER logs Authorization, bodies, tokens, or PII
            logger.info("%s %s -> %s (%.2fms)", method, path, status_code_seen, elapsed_ms)

    @staticmethod
    async def _send_json_error(send: Send, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            *_SECURITY_HEADERS,
        ]
        await send({"type": "http.response.start", "status": status_code, "headers": headers})
        await send({"type": "http.response.body", "body": body})


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize database schema (when auto-init enabled) and cleanly close pools on shutdown."""
    if db.is_auto_init_schema_enabled():
        db.init_db()
    try:
        yield
    finally:
        db.close_pg_pools()


app = FastAPI(
    title="HSK Master Webapp API",
    version=APP_VERSION,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)
app.add_middleware(SecurityAndLimitsMiddleware)


@app.exception_handler(APIError)
async def handle_api_error(_request: Request, exc: APIError) -> JSONResponse:
    content = {"error": exc.error, "code": exc.code, **exc.extra}
    return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers or None)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0] if exc.errors() else {}
    msg = first.get("msg", "Invalid request parameters")
    return JSONResponse(
        status_code=400,
        content={"error": str(msg), "code": "VALIDATION_ERROR"},
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_exception(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
        413: "PAYLOAD_TOO_LARGE",
        415: "UNSUPPORTED_MEDIA_TYPE",
        429: "RATE_LIMITED",
    }
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": str(exc.detail) if exc.detail else "Request error",
            "code": code_map.get(exc.status_code, "HTTP_ERROR"),
        },
    )


# ---------------------------------------------------------------------------
# Helpers & Dependencies
# ---------------------------------------------------------------------------


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def _rate_limit_int(env_key: str, default: int) -> int:
    raw = os.environ.get(env_key, "").strip()
    if raw:
        try:
            val = int(raw)
            if val > 0:
                return val
        except ValueError:
            pass
    return default


def _enforce_rate_limit(request: Request, *, bucket_name: str, env_key: str, default_limit: int, window_sec: float = 60.0, subject: str = "") -> None:
    limit = _rate_limit_int(env_key, default_limit)
    key = f"{bucket_name}:{_client_ip(request)}:{subject}"
    allowed, retry_after = rate_limiter.check(key, limit=limit, window_sec=window_sec)
    if not allowed:
        raise APIError(
            429,
            "Too many requests. Please wait before trying again.",
            "RATE_LIMITED",
            extra={"retry_after_sec": retry_after},
            headers={"Retry-After": str(retry_after)},
        )


async def _parse_json_object(request: Request, *, allow_empty: bool = False) -> dict[str, Any]:
    raw = await request.body()
    if not raw or not raw.strip():
        if allow_empty:
            return {}
        raise APIError(400, "Request body is required", "VALIDATION_ERROR")
    try:
        parsed = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise APIError(400, "Invalid JSON request body", "VALIDATION_ERROR") from exc
    if not isinstance(parsed, dict):
        raise APIError(400, "Request body must be a JSON object", "VALIDATION_ERROR")
    return parsed


def _parse_optional_level(level: str | None) -> int | None:
    if level is None or level == "":
        return None
    try:
        val = int(level)
    except ValueError as exc:
        raise APIError(400, "HSK level must be an integer between 1 and 6", "VALIDATION_ERROR") from exc
    if not (1 <= val <= 6):
        raise APIError(400, "HSK level must be between 1 and 6", "VALIDATION_ERROR")
    return val


def _parse_required_level(level: Any) -> int:
    if level is None or isinstance(level, bool):
        raise APIError(400, "HSK level (1..6) is required", "VALIDATION_ERROR")
    try:
        val = int(level)
    except (TypeError, ValueError) as exc:
        raise APIError(400, "HSK level must be an integer between 1 and 6", "VALIDATION_ERROR") from exc
    if not (1 <= val <= 6):
        raise APIError(400, "HSK level must be between 1 and 6", "VALIDATION_ERROR")
    return val


def _parse_quiz_limit(limit: str | None) -> int:
    if limit is None or limit == "":
        return 5
    try:
        val = int(limit)
    except ValueError as exc:
        raise APIError(400, "limit must be an integer between 1 and 10", "VALIDATION_ERROR") from exc
    if not (1 <= val <= 10):
        raise APIError(400, "limit must be between 1 and 10", "VALIDATION_ERROR")
    return val


def get_optional_user(request: Request) -> dict[str, Any] | None:
    """Resolve Bearer token if provided; raise 401 if header is present but invalid or expired."""
    auth_header = request.headers.get("authorization")
    if auth_header is None:
        return None
    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise APIError(401, "Malformed Authorization header", "UNAUTHORIZED")
    token = parts[1].strip()
    user, status = db.resolve_session_token(token)
    if status == "EXPIRED":
        raise APIError(401, "Session has expired. Please log in again.", "SESSION_EXPIRED")
    if user is None:
        raise APIError(401, "Invalid or expired authentication token", "INVALID_TOKEN")
    return user


OptionalUserDep = Annotated[dict[str, Any] | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUserDep) -> dict[str, Any]:
    """Require an authenticated Bearer session."""
    if user is None:
        raise APIError(401, "Authentication required", "UNAUTHORIZED")
    return user


CurrentUserDep = Annotated[dict[str, Any], Depends(get_current_user)]


def _build_srs_card_response(card_row: dict[str, Any], notes_map: dict[str, str]) -> dict[str, Any]:
    vocab = VOCAB_BY_ID[card_row["vocab_id"]]
    return {
        "vocab_id": vocab["id"],
        "hsk_level": vocab["hsk_level"],
        "hanzi": vocab["hanzi"],
        "pinyin": vocab["pinyin"],
        "pinyin_numbered": vocab["pinyin_numbered"],
        "meaning_vi": vocab["meaning_vi"],
        "example_zh": vocab["example_zh"],
        "example_pinyin": vocab["example_pinyin"],
        "example_vi": vocab["example_vi"],
        "grammar_tip_vi": vocab["grammar_tip_vi"],
        "tone_pattern": vocab["tone_pattern"],
        "note": notes_map.get(vocab["id"], ""),
        "repetitions": int(card_row["repetitions"]),
        "interval_days": int(card_row["interval_days"]),
        "ease_factor": float(card_row["ease_factor"]),
        "last_quality": card_row["last_quality"],
        "due_at": card_row["due_at"],
        "last_reviewed_at": card_row["last_reviewed_at"],
    }


# ---------------------------------------------------------------------------
# 2.1 System Health (Endpoint 1)
# ---------------------------------------------------------------------------


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": SERVICE_NAME,
        "version": APP_VERSION,
        "db_backend": db.get_db_backend_name(),
        "curriculum": {
            "levels": len(HSK_LEVEL_META),
            "vocab_count": len(VOCAB_DATA),
            "grammar_count": len(GRAMMAR_DATA),
            "quiz_count": len(QUIZ_DATA),
        },
        "timestamp": utc_now_iso(),
    }


# ---------------------------------------------------------------------------
# 2.2 Authentication & Session Management (Endpoints 2-5 + logout-all)
# ---------------------------------------------------------------------------


@app.post("/api/auth/register", status_code=201)
async def auth_register(request: Request) -> JSONResponse:
    _enforce_rate_limit(request, bucket_name="register", env_key="HSK_RATE_LIMIT_REGISTER", default_limit=20)
    body = await _parse_json_object(request)

    raw_email = body.get("email")
    raw_password = body.get("password")
    raw_display_name = body.get("display_name")
    raw_phone = body.get("phone")

    if not isinstance(raw_email, str):
        raise APIError(400, "Valid email is required", "VALIDATION_ERROR")
    try:
        email = normalize_email(raw_email)
    except ValueError as exc:
        raise APIError(400, str(exc), "VALIDATION_ERROR") from exc

    if not isinstance(raw_password, str) or not (8 <= len(raw_password) <= 128):
        raise APIError(
            400,
            "Password must be between 8 and 128 characters",
            "VALIDATION_ERROR",
        )

    if not isinstance(raw_display_name, str):
        raise APIError(400, "display_name is required", "VALIDATION_ERROR")
    cleaned_name = strip_control_chars(raw_display_name).strip()
    if not (1 <= len(cleaned_name) <= 80):
        raise APIError(
            400,
            "display_name must be between 1 and 80 characters",
            "VALIDATION_ERROR",
        )
    safe_display_name = sanitize_text(cleaned_name, max_len=80)

    if raw_phone is not None and not isinstance(raw_phone, str):
        raise APIError(400, "phone must be a string or null", "VALIDATION_ERROR")
    try:
        validated_phone = validate_phone(raw_phone)
    except ValueError as exc:
        raise APIError(400, str(exc), "VALIDATION_ERROR") from exc

    if db.get_user_by_email(email) is not None:
        raise APIError(409, "An account with this email already exists", "EMAIL_EXISTS")

    try:
        user = db.create_user(
            email=email,
            password=raw_password,
            display_name=safe_display_name,
            phone=validated_phone,
            is_demo=False,
        )
    except db.DBIntegrityError as exc:
        raise APIError(409, "An account with this email already exists", "EMAIL_EXISTS") from exc

    token = db.create_session(user["id"])
    return JSONResponse(
        status_code=201,
        content={"token": token, "user": db.format_user_profile(user)},
    )


@app.post("/api/auth/login")
async def auth_login(request: Request) -> dict[str, Any]:
    _enforce_rate_limit(request, bucket_name="login", env_key="HSK_RATE_LIMIT_LOGIN", default_limit=10)
    body = await _parse_json_object(request)
    raw_email = body.get("email")
    raw_password = body.get("password")

    if not isinstance(raw_email, str) or not raw_email.strip() or not isinstance(raw_password, str) or not raw_password:
        raise APIError(400, "Email and password are required", "VALIDATION_ERROR")

    try:
        email = normalize_email(raw_email)
    except ValueError as exc:
        raise APIError(401, "Invalid email or password", "INVALID_CREDENTIALS") from exc

    user = db.get_user_by_email(email)
    if user is None or not verify_password(raw_password, user["password_hash"], user["password_salt"]):
        raise APIError(401, "Invalid email or password", "INVALID_CREDENTIALS")

    token = db.create_session(user["id"])
    return {"token": token, "user": db.format_user_profile(user)}


@app.post("/api/auth/demo")
async def auth_demo(request: Request) -> dict[str, Any]:
    await _parse_json_object(request, allow_empty=True)
    starter_hsk1 = [item for item in VOCAB_DATA if item["hsk_level"] == 1][:5]
    user = db.get_or_create_demo_user(starter_hsk1)
    token = db.create_session(user["id"])
    return {"token": token, "user": db.format_user_profile(user)}


@app.get("/api/auth/me")
async def auth_me(user: CurrentUserDep) -> dict[str, Any]:
    return {"user": db.format_user_profile(user)}


@app.post("/api/auth/logout-all")
async def auth_logout_all(user: CurrentUserDep) -> dict[str, Any]:
    revoked_count = db.revoke_all_user_sessions(user["id"])
    return {"revoked": True, "revoked_sessions": revoked_count}


# ---------------------------------------------------------------------------
# 2.3 Curriculum & Learner Notes (Endpoints 6-9)
# ---------------------------------------------------------------------------


@app.get("/api/curriculum/levels")
async def curriculum_levels(user: OptionalUserDep) -> dict[str, Any]:
    per_level_stats = (
        db.compute_progress_stats(user["id"])["per_level"]
        if user is not None
        else {lvl: {"enrolled": 0, "learned": 0, "due": 0} for lvl in range(1, 7)}
    )

    levels_out: list[dict[str, Any]] = []
    for lvl in range(1, 7):
        meta = HSK_LEVEL_META[lvl]
        vocab_count = sum(1 for v in VOCAB_DATA if v["hsk_level"] == lvl)
        grammar_count = sum(1 for g in GRAMMAR_DATA if g["hsk_level"] == lvl)
        quiz_count = sum(1 for q in QUIZ_DATA if q["hsk_level"] == lvl)
        stats = per_level_stats[lvl]
        levels_out.append(
            {
                "level": lvl,
                "title": meta["title"],
                "cefr": meta["cefr"],
                "official_target_words": meta["target_word_count"],
                "description_vi": meta["description_vi"],
                "vocab_count": vocab_count,
                "grammar_count": grammar_count,
                "quiz_count": quiz_count,
                "in_srs_count": stats["enrolled"],
                "learned_count": stats["learned"],
                "due_count": stats["due"],
            }
        )
    return {"levels": levels_out}


@app.get("/api/curriculum/vocab")
async def curriculum_vocab(
    user: OptionalUserDep,
    level: str | None = None,
    q: str | None = None,
) -> dict[str, Any]:
    parsed_level = _parse_optional_level(level)

    raw_q = strip_control_chars(q).strip() if q is not None else ""
    if len(raw_q) > 100:
        raise APIError(400, "Search query q must not exceed 100 characters", "VALIDATION_ERROR")
    needle = raw_q.lower()
    safe_q = sanitize_text(raw_q, max_len=100)

    srs_map = db.get_user_srs_map(user["id"]) if user is not None else {}
    notes_map = db.get_user_notes_map(user["id"]) if user is not None else {}

    filtered: list[dict[str, Any]] = []
    for item in VOCAB_DATA:
        if parsed_level is not None and item["hsk_level"] != parsed_level:
            continue
        if needle:
            haystack = " ".join(
                (
                    item["hanzi"],
                    item["pinyin"],
                    item["pinyin_numbered"],
                    item["meaning_vi"],
                )
            ).lower()
            if needle not in haystack:
                continue

        srs_card = srs_map.get(item["id"])
        enriched = {
            **item,
            "in_srs": srs_card is not None,
            "learned": bool(srs_card is not None and int(srs_card["repetitions"]) >= 1),
            "note": notes_map.get(item["id"], ""),
        }
        filtered.append(enriched)

    filtered.sort(key=lambda v: (v["hsk_level"], v["id"]))
    return {
        "level": parsed_level,
        "query": safe_q,
        "total": len(filtered),
        "items": filtered,
    }


@app.get("/api/curriculum/grammar")
async def curriculum_grammar(
    _user: OptionalUserDep,
    level: str | None = None,
) -> dict[str, Any]:
    parsed_level = _parse_optional_level(level)
    items = [
        g for g in GRAMMAR_DATA if parsed_level is None or g["hsk_level"] == parsed_level
    ]
    return {
        "level": parsed_level,
        "total": len(items),
        "items": items,
    }


@app.post("/api/notes/{vocab_id}")
async def save_learner_note(
    vocab_id: str,
    request: Request,
    user: CurrentUserDep,
) -> dict[str, Any]:
    if vocab_id not in VOCAB_BY_ID:
        raise APIError(404, f"Vocabulary item '{vocab_id}' not found", "VOCAB_NOT_FOUND")

    body = await _parse_json_object(request)
    if "note" not in body or not isinstance(body["note"], str):
        raise APIError(400, "Field 'note' must be a string", "VALIDATION_ERROR")

    cleaned = strip_control_chars(body["note"]).strip()
    if len(cleaned) > 1000:
        raise APIError(400, "Note must not exceed 1000 characters", "VALIDATION_ERROR")

    safe_note = sanitize_text(cleaned, max_len=1000)
    updated_at = db.upsert_learner_note(user["id"], vocab_id, safe_note)
    return {
        "vocab_id": vocab_id,
        "note": safe_note,
        "updated_at": updated_at,
    }


# ---------------------------------------------------------------------------
# 2.4 Spaced Repetition System — SM-2 (Endpoints 10-12)
# ---------------------------------------------------------------------------


@app.get("/api/srs/due")
async def srs_due(
    user: CurrentUserDep,
    level: str | None = None,
) -> dict[str, Any]:
    parsed_level = _parse_optional_level(level)
    rows = db.get_due_srs_cards(user["id"], level=parsed_level)
    notes_map = db.get_user_notes_map(user["id"])
    cards = [_build_srs_card_response(r, notes_map) for r in rows if r["vocab_id"] in VOCAB_BY_ID]
    return {
        "level": parsed_level,
        "due_count": len(cards),
        "cards": cards,
    }


@app.post("/api/srs/enroll")
async def srs_enroll(
    request: Request,
    user: CurrentUserDep,
) -> JSONResponse:
    body = await _parse_json_object(request)
    vocab_id = body.get("vocab_id")
    if not isinstance(vocab_id, str) or not vocab_id.strip():
        raise APIError(400, "Field 'vocab_id' is required", "VALIDATION_ERROR")
    vocab_id = vocab_id.strip()

    vocab = VOCAB_BY_ID.get(vocab_id)
    if vocab is None:
        raise APIError(404, f"Vocabulary item '{vocab_id}' not found", "VOCAB_NOT_FOUND")

    already_enrolled, card_row = db.enroll_srs_card(user["id"], vocab_id, vocab["hsk_level"])
    notes_map = db.get_user_notes_map(user["id"])
    status = 200 if already_enrolled else 201
    return JSONResponse(
        status_code=status,
        content={
            "already_enrolled": already_enrolled,
            "card": _build_srs_card_response(card_row, notes_map),
        },
    )


@app.post("/api/srs/review")
async def srs_review(
    request: Request,
    user: CurrentUserDep,
) -> dict[str, Any]:
    body = await _parse_json_object(request)
    vocab_id = body.get("vocab_id")
    quality = body.get("quality")

    if not isinstance(vocab_id, str) or not vocab_id.strip():
        raise APIError(400, "Field 'vocab_id' is required", "VALIDATION_ERROR")
    vocab_id = vocab_id.strip()

    if isinstance(quality, bool) or not isinstance(quality, int) or not (0 <= quality <= 5):
        raise APIError(400, "Field 'quality' must be an integer between 0 and 5", "VALIDATION_ERROR")

    vocab = VOCAB_BY_ID.get(vocab_id)
    if vocab is None:
        raise APIError(404, f"Vocabulary item '{vocab_id}' not found", "VOCAB_NOT_FOUND")

    card_row = db.review_srs_card(user["id"], vocab_id, vocab["hsk_level"], quality)
    notes_map = db.get_user_notes_map(user["id"])
    return {"card": _build_srs_card_response(card_row, notes_map)}


# ---------------------------------------------------------------------------
# 2.5 Pinyin Tone Utility (Endpoint 13)
# ---------------------------------------------------------------------------


@app.post("/api/pinyin/convert")
async def pinyin_convert(request: Request) -> dict[str, Any]:
    body = await _parse_json_object(request)
    raw_text = body.get("text")
    if not isinstance(raw_text, str):
        raise APIError(400, "Field 'text' must be a string", "VALIDATION_ERROR")
    if len(raw_text) > 2000:
        raise APIError(400, "Field 'text' must not exceed 2000 characters", "VALIDATION_ERROR")

    cleaned = strip_control_chars(raw_text)
    return {
        "input": cleaned,
        "tone_marked": to_tone_marks(cleaned),
        "tones": extract_tones(cleaned),
    }


# ---------------------------------------------------------------------------
# 2.6 Quiz & Auto-SRS Remediation (Endpoints 14-15)
# ---------------------------------------------------------------------------


@app.get("/api/quiz")
async def get_quiz(
    _user: OptionalUserDep,
    level: str | None = None,
    limit: str | None = None,
) -> dict[str, Any]:
    parsed_level = _parse_required_level(level)
    parsed_limit = _parse_quiz_limit(limit)

    matching = [q for q in QUIZ_DATA if q["hsk_level"] == parsed_level][:parsed_limit]
    # Strip correct_index and explanation_vi to prevent answer leakage
    questions = [
        {
            "id": q["id"],
            "hsk_level": q["hsk_level"],
            "vocab_id": q["vocab_id"],
            "question_type": q["question_type"],
            "prompt_vi": q["prompt_vi"],
            "prompt_zh": q["prompt_zh"],
            "options": q["options"],
        }
        for q in matching
    ]
    return {
        "level": parsed_level,
        "total": len(questions),
        "questions": questions,
    }


@app.post("/api/quiz/submit")
async def submit_quiz(
    request: Request,
    user: CurrentUserDep,
) -> dict[str, Any]:
    body = await _parse_json_object(request)
    parsed_level = _parse_required_level(body.get("level"))
    answers = body.get("answers")

    if not isinstance(answers, list) or len(answers) == 0 or len(answers) > 50:
        raise APIError(400, "Field 'answers' must be a non-empty list", "VALIDATION_ERROR")

    details: list[dict[str, Any]] = []
    missed_vocab_ids: list[str] = []
    seen_missed: set[str] = set()
    score = 0

    for entry in answers:
        if not isinstance(entry, dict):
            raise APIError(400, "Each answer must be an object", "VALIDATION_ERROR")
        qid = entry.get("question_id")
        selected = entry.get("selected_index")
        if not isinstance(qid, str) or qid not in QUIZ_BY_ID:
            raise APIError(400, f"Unknown question_id: {qid!r}", "VALIDATION_ERROR")
        if isinstance(selected, bool) or not isinstance(selected, int) or not (0 <= selected <= 3):
            raise APIError(
                400,
                "selected_index must be an integer between 0 and 3",
                "VALIDATION_ERROR",
            )

        q = QUIZ_BY_ID[qid]
        correct_idx = int(q["correct_index"])
        is_correct = selected == correct_idx
        if is_correct:
            score += 1
        else:
            vid = q["vocab_id"]
            if vid not in seen_missed and vid in VOCAB_BY_ID:
                seen_missed.add(vid)
                missed_vocab_ids.append(vid)

        details.append(
            {
                "question_id": qid,
                "vocab_id": q["vocab_id"],
                "selected_index": selected,
                "correct_index": correct_idx,
                "is_correct": is_correct,
                "explanation_vi": q["explanation_vi"],
            }
        )

    total = len(details)
    pct = round((score / total) * 100.0, 1)

    attempt_id = db.record_quiz_attempt(
        user_id=user["id"],
        level=parsed_level,
        score=score,
        total=total,
        pct=pct,
        details=details,
    )

    # Auto-SRS enrollment for every missed question
    for vid in missed_vocab_ids:
        vocab = VOCAB_BY_ID[vid]
        db.enroll_srs_card(
            user["id"],
            vid,
            vocab["hsk_level"],
            reset_due_if_exists=True,
        )

    return {
        "attempt_id": attempt_id,
        "level": parsed_level,
        "score": score,
        "total": total,
        "pct": pct,
        "details": details,
        "auto_enrolled_srs_ids": missed_vocab_ids,
    }


# ---------------------------------------------------------------------------
# 2.7 Progress Analytics (Endpoint 16)
# ---------------------------------------------------------------------------


@app.get("/api/progress")
async def get_progress(user: CurrentUserDep) -> dict[str, Any]:
    stats = db.compute_progress_stats(user["id"])
    per_level = stats["per_level"]

    levels_summary: list[dict[str, Any]] = []
    for lvl in range(1, 7):
        meta = HSK_LEVEL_META[lvl]
        vocab_count = sum(1 for v in VOCAB_DATA if v["hsk_level"] == lvl)
        lvl_stats = per_level[lvl]
        mastery_pct = round((lvl_stats["learned"] / vocab_count) * 100.0, 1) if vocab_count else 0.0
        levels_summary.append(
            {
                "level": lvl,
                "title": meta["title"],
                "vocab_count": vocab_count,
                "enrolled_count": lvl_stats["enrolled"],
                "learned_count": lvl_stats["learned"],
                "due_count": lvl_stats["due"],
                "mastery_pct": mastery_pct,
            }
        )

    return {
        "total_vocab": len(VOCAB_DATA),
        "total_enrolled": stats["total_enrolled"],
        "total_learned": stats["total_learned"],
        "due_count": stats["due_count"],
        "total_reviews": stats["total_reviews"],
        "quiz_attempts_count": stats["quiz_attempts_count"],
        "quiz_avg_score": stats["quiz_avg_score"],
        "streak_days": stats["streak_days"],
        "levels": levels_summary,
    }


# ---------------------------------------------------------------------------
# 2.8 Privacy & NĐ 13/2023 Compliance (Endpoints 17-19)
# ---------------------------------------------------------------------------


@app.post("/api/privacy/reveal-phone")
async def privacy_reveal_phone(
    request: Request,
    user: CurrentUserDep,
) -> dict[str, Any]:
    _enforce_rate_limit(
        request,
        bucket_name="reveal_phone",
        env_key="HSK_RATE_LIMIT_REVEAL",
        default_limit=5,
        subject=user["id"],
    )
    body = await _parse_json_object(request)
    raw_reason = body.get("reason")
    if not isinstance(raw_reason, str):
        raise APIError(400, "Field 'reason' is required", "VALIDATION_ERROR")

    cleaned_reason = strip_control_chars(raw_reason).strip()
    if not (3 <= len(cleaned_reason) <= 300):
        raise APIError(
            400,
            "Field 'reason' must be between 3 and 300 characters",
            "VALIDATION_ERROR",
        )

    raw_phone = user.get("phone")
    if not raw_phone:
        raise APIError(404, "No phone number is registered for this account", "NO_PHONE_ON_FILE")

    safe_reason = sanitize_text(cleaned_reason, max_len=300)
    audit_id, recorded_at = db.record_pii_audit(user["id"], "reveal_phone", safe_reason)
    return {
        "phone": raw_phone,
        "phone_masked": mask_phone_overview(raw_phone),
        "audit_id": audit_id,
        "recorded_at": recorded_at,
    }


@app.get("/api/privacy/export")
async def privacy_export(user: CurrentUserDep) -> JSONResponse:
    exported = db.export_user_data(user["id"])
    return JSONResponse(
        status_code=200,
        content=exported,
        media_type="application/json; charset=utf-8",
    )


@app.delete("/api/privacy/account")
async def privacy_delete_account(user: CurrentUserDep) -> dict[str, Any]:
    user_id = user["id"]
    deleted_at = db.delete_user_account_atomically(user_id)
    return {
        "deleted": True,
        "user_id": user_id,
        "deleted_at": deleted_at,
    }


# ---------------------------------------------------------------------------
# 2.9 Mock Exam Engine & Curriculum Validator (Endpoints 20-23 — ADLC 2.1.1)
# ---------------------------------------------------------------------------


def _get_exam_engine() -> MockExamEngine:
    pg_url = db.get_database_url()
    if pg_url is not None:
        return MockExamEngine(database_url=pg_url)
    return MockExamEngine(db.get_effective_sqlite_path())


@app.get("/api/curriculum/validate")
async def curriculum_validate() -> dict[str, Any]:
    return validate_hsk_curriculum_dataset()


@app.post("/api/exam/start", status_code=201)
async def exam_start(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    hsk_level = body.get("hsk_level", 1)
    duration_sec = body.get("duration_sec", 2400)
    if isinstance(hsk_level, bool) or not isinstance(hsk_level, int) or not (1 <= hsk_level <= 6):
        raise APIError(400, "Field 'hsk_level' must be an integer 1..6", "VALIDATION_ERROR")
    if isinstance(duration_sec, bool) or not isinstance(duration_sec, int) or not (60 <= duration_sec <= 7200):
        raise APIError(400, "Field 'duration_sec' must be an integer 60..7200", "VALIDATION_ERROR")
    return _get_exam_engine().start_exam(
        user_id=user["id"],
        hsk_level=hsk_level,
        duration_sec=duration_sec,
    )


@app.post("/api/exam/{session_id}/checkpoint")
async def exam_checkpoint(session_id: str, request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    seq = body.get("checkpoint_seq")
    answers = body.get("answers", {})
    if isinstance(seq, bool) or not isinstance(seq, int) or seq < 1:
        raise APIError(400, "Field 'checkpoint_seq' must be an integer >= 1", "VALIDATION_ERROR")
    if not isinstance(answers, dict):
        raise APIError(400, "Field 'answers' must be a JSON object", "VALIDATION_ERROR")
    try:
        return _get_exam_engine().save_checkpoint(
            user_id=user["id"],
            session_id=session_id,
            checkpoint_seq=seq,
            answers=answers,
        )
    except LookupError as exc:
        raise APIError(404, "Exam session not found", str(exc)) from exc
    except PermissionError as exc:
        raise APIError(403, "Forbidden: exam belongs to another user", str(exc)) from exc
    except ValueError as exc:
        raise APIError(400, str(exc), str(exc)) from exc


@app.post("/api/exam/{session_id}/submit")
async def exam_submit(session_id: str, request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    final_answers = body.get("answers")
    if final_answers is not None and not isinstance(final_answers, dict):
        raise APIError(400, "Field 'answers' must be a JSON object", "VALIDATION_ERROR")
    try:
        return _get_exam_engine().submit_exam(
            user_id=user["id"],
            session_id=session_id,
            final_answers=final_answers,
        )
    except LookupError as exc:
        raise APIError(404, "Exam session not found", str(exc)) from exc
    except PermissionError as exc:
        raise APIError(403, "Forbidden: exam belongs to another user", str(exc)) from exc
    except ValueError as exc:
        raise APIError(400, str(exc), str(exc)) from exc


@app.get("/api/exam/history")
async def exam_history(
    user: CurrentUserDep,
    limit: str | None = None,
) -> dict[str, Any]:
    parsed_limit = 20
    if limit is not None and limit != "":
        try:
            parsed_limit = int(limit)
        except ValueError as exc:
            raise APIError(400, "limit must be an integer between 1 and 50", "VALIDATION_ERROR") from exc
        if not (1 <= parsed_limit <= 50):
            raise APIError(400, "limit must be between 1 and 50", "VALIDATION_ERROR")
    items = _get_exam_engine().list_user_exam_history(user_id=user["id"], limit=parsed_limit)
    return {"total": len(items), "items": items}


# ---------------------------------------------------------------------------
# HSK v1.5: Closed-Loop Learner Onboarding & Hybrid AI Roleplay Coach
# ---------------------------------------------------------------------------


@app.get("/api/profile")
async def get_learner_profile(user: CurrentUserDep) -> dict[str, Any]:
    profile = db.get_or_init_learner_profile(user["id"])
    return {
        **profile,
        "goal_tracks": list(roleplay_engine.GOAL_TRACKS),
        "industry_contexts": list(roleplay_engine.INDUSTRY_CONTEXTS),
        "quota": roleplay_engine._quota_summary(profile),
    }


@app.put("/api/profile")
async def update_learner_profile(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    existing = db.get_or_init_learner_profile(user["id"])

    current_hsk = body.get("current_hsk", existing["current_hsk"])
    target_hsk = body.get("target_hsk", existing["target_hsk"])
    goal_track = str(body.get("goal_track", existing["goal_track"])).strip()
    industry_context = str(body.get("industry_context", existing["industry_context"])).strip()
    onboarding_completed = body.get("onboarding_completed", True)
    llm_opt_in = body.get("llm_opt_in", existing["llm_opt_in"])

    if isinstance(current_hsk, bool) or not isinstance(current_hsk, int) or not (1 <= current_hsk <= 6):
        raise APIError(400, "Field 'current_hsk' must be an integer 1..6", "VALIDATION_ERROR")
    if isinstance(target_hsk, bool) or not isinstance(target_hsk, int) or not (1 <= target_hsk <= 6):
        raise APIError(400, "Field 'target_hsk' must be an integer 1..6", "VALIDATION_ERROR")
    if goal_track not in roleplay_engine.GOAL_TRACKS:
        raise APIError(
            400,
            f"Field 'goal_track' must be one of {list(roleplay_engine.GOAL_TRACKS)}",
            "VALIDATION_ERROR",
        )
    if industry_context not in roleplay_engine.INDUSTRY_CONTEXTS:
        raise APIError(
            400,
            f"Field 'industry_context' must be one of {list(roleplay_engine.INDUSTRY_CONTEXTS)}",
            "VALIDATION_ERROR",
        )
    if not isinstance(onboarding_completed, bool) or not isinstance(llm_opt_in, bool):
        raise APIError(400, "Fields 'onboarding_completed' and 'llm_opt_in' must be booleans", "VALIDATION_ERROR")

    updated = db.upsert_learner_profile(
        user["id"],
        current_hsk=current_hsk,
        target_hsk=target_hsk,
        goal_track=goal_track,
        industry_context=industry_context,
        onboarding_completed=onboarding_completed,
        llm_opt_in=llm_opt_in,
    )
    return {
        **updated,
        "goal_tracks": list(roleplay_engine.GOAL_TRACKS),
        "industry_contexts": list(roleplay_engine.INDUSTRY_CONTEXTS),
        "quota": roleplay_engine._quota_summary(updated),
    }


@app.post("/api/roleplay/next")
async def roleplay_next_scenario(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request) if (request.headers.get("content-length") not in (None, "0")) else {}
    preferred_track = body.get("goal_track")
    if preferred_track is not None and str(preferred_track) not in roleplay_engine.GOAL_TRACKS:
        raise APIError(
            400,
            f"Field 'goal_track' must be one of {list(roleplay_engine.GOAL_TRACKS)}",
            "VALIDATION_ERROR",
        )
    return roleplay_engine.get_next_scenario(user["id"], preferred_track=preferred_track)


@app.post("/api/roleplay/answer")
async def roleplay_submit_answer(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    rate_limiter.check(f"roleplay:{user['id']}", limit=30, window_sec=60)
    body = await _parse_json_object(request)
    scenario_id = body.get("scenario_id")
    user_reply = body.get("user_reply")
    use_llm = body.get("use_llm", False)

    if not isinstance(scenario_id, str) or not scenario_id.strip():
        raise APIError(400, "Field 'scenario_id' is required", "VALIDATION_ERROR")
    if not isinstance(user_reply, str):
        raise APIError(400, "Field 'user_reply' must be a string", "VALIDATION_ERROR")
    if not isinstance(use_llm, bool):
        raise APIError(400, "Field 'use_llm' must be a boolean", "VALIDATION_ERROR")

    try:
        return roleplay_engine.evaluate_roleplay_answer(
            user_id=user["id"],
            scenario_id=scenario_id.strip(),
            user_reply=user_reply,
            use_llm=use_llm,
        )
    except LookupError as exc:
        raise APIError(404, str(exc), "NOT_FOUND") from exc
    except ValueError as exc:
        raise APIError(400, str(exc), "VALIDATION_ERROR") from exc


@app.get("/api/roleplay/history")
async def roleplay_history(user: CurrentUserDep, limit: str | None = None) -> dict[str, Any]:
    parsed_limit = 20
    if limit is not None and limit != "":
        try:
            parsed_limit = int(limit)
        except ValueError as exc:
            raise APIError(400, "limit must be an integer between 1 and 50", "VALIDATION_ERROR") from exc
        if not (1 <= parsed_limit <= 50):
            raise APIError(400, "limit must be between 1 and 50", "VALIDATION_ERROR")
    items = db.list_roleplay_attempts(user["id"], limit=parsed_limit)
    return {"total": len(items), "items": items}


# ---------------------------------------------------------------------------
# HSK Master v2.0 Exam Studio APIs (Dual-Standard HSK 3.0 & 2.0, Levels 1-6)
# ---------------------------------------------------------------------------


@app.get("/api/v2/catalog/stats")
async def v2_catalog_stats() -> dict[str, Any]:
    return {"exam_studio_version": EXAM_STUDIO_VERSION, **catalog_v2.get_catalog_stats()}


@app.get("/api/v2/catalog/vocab")
async def v2_catalog_vocab(
    standard: str = "hsk30",
    level: str | None = None,
    q: str = "",
    page: int = 1,
    page_size: int = 24,
) -> dict[str, Any]:
    parsed_level: int | None = None
    if level is not None and level != "":
        try:
            parsed_level = int(level)
        except ValueError as exc:
            raise APIError(400, "level must be an integer 1..6", "VALIDATION_ERROR") from exc
        if not (1 <= parsed_level <= 6):
            raise APIError(400, "level must be between 1 and 6", "VALIDATION_ERROR")
    return catalog_v2.search_catalog_v2(
        standard=standard,
        level=parsed_level,
        query=q,
        page=page,
        page_size=page_size,
    )


@app.get("/api/v2/strokes/{char}")
async def v2_hanzi_strokes(char: str) -> dict[str, Any]:
    data = catalog_v2.get_hanzi_stroke_data(char)
    if data is None:
        raise APIError(404, f"Stroke SVG data not found for character '{char}'", "NOT_FOUND")
    return data


@app.get("/api/v2/blueprints")
async def v2_exam_blueprints(standard: str = "hsk30") -> dict[str, Any]:
    std = "hsk20" if standard.strip().lower() == "hsk20" else "hsk30"
    return {
        "standard": std,
        "exam_levels": [catalog_v2.get_exam_blueprint(std, lv) for lv in range(1, 7)],
        "speaking_levels": [catalog_v2.get_speaking_blueprint(lv) for lv in range(3, 7)],
    }


@app.get("/api/v2/placement/test")
async def v2_placement_test() -> dict[str, Any]:
    return catalog_v2.get_placement_test()


@app.post("/api/v2/placement/submit")
async def v2_placement_submit(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    raw_answers = body.get("answers")
    if not isinstance(raw_answers, dict):
        raise APIError(400, "answers must be an object mapping item_id -> option index", "VALIDATION_ERROR")
    clean_answers: dict[str, int] = {}
    for k, v in raw_answers.items():
        if isinstance(v, int) and not isinstance(v, bool):
            clean_answers[str(k)] = v
    result = catalog_v2.evaluate_placement_answers(clean_answers)
    saved = db.record_placement_result_v2(
        user_id=user["id"],
        estimated_level=result["estimated_current_level"],
        recommended_target_level=result["recommended_target_level"],
        accuracy_pct=result["accuracy_pct"],
        weakest_skill=result["weakest_skill"],
        skill_scores=result["skill_scores"],
    )
    return {**result, "saved": saved}


@app.get("/api/v2/study-plan")
async def v2_get_study_plan(user: CurrentUserDep) -> dict[str, Any]:
    plan = db.get_study_plan_v2(user["id"])
    latest_placement = db.get_latest_placement_v2(user["id"])
    if plan is None:
        base_lvl = latest_placement["estimated_level"] if latest_placement else 0
        tgt_lvl = latest_placement["recommended_target_level"] if latest_placement else 3
        weak = latest_placement["weakest_skill"] if latest_placement else "listening"
        plan = catalog_v2.generate_personalized_study_plan(
            standard="hsk30",
            current_level=base_lvl,
            target_level=tgt_lvl,
            daily_minutes=45,
            weak_skill=weak,
        )
    return {"plan": plan, "latest_placement": latest_placement}


@app.post("/api/v2/study-plan")
async def v2_save_study_plan(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    standard = str(body.get("standard") or "hsk30")
    try:
        current_level = int(body.get("current_level", 0))
        target_level = int(body.get("target_level", 3))
        daily_minutes = int(body.get("daily_minutes", 45))
    except (TypeError, ValueError) as exc:
        raise APIError(400, "current_level, target_level and daily_minutes must be integers", "VALIDATION_ERROR") from exc
    exam_date = str(body.get("exam_date") or "").strip() or None
    weak_skill = str(body.get("weak_skill") or "listening").strip()
    plan = catalog_v2.generate_personalized_study_plan(
        standard=standard,
        current_level=current_level,
        target_level=target_level,
        exam_date_str=exam_date,
        daily_minutes=daily_minutes,
        weak_skill=weak_skill,
    )
    saved = db.upsert_study_plan_v2(user["id"], plan)
    return {"plan": saved}


@app.post("/api/v2/exam/generate")
async def v2_exam_generate(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    _ = user
    body = await _parse_json_object(request)
    standard = str(body.get("standard") or "hsk30")
    mode = str(body.get("mode") or "sprint").strip().lower()
    if mode not in ("sprint", "full"):
        mode = "sprint"
    try:
        level = int(body.get("level", 3))
    except (TypeError, ValueError) as exc:
        raise APIError(400, "level must be an integer 1..6", "VALIDATION_ERROR") from exc
    if not (1 <= level <= 6):
        raise APIError(400, "level must be between 1 and 6", "VALIDATION_ERROR")
    seed = body.get("seed")
    parsed_seed = int(seed) if isinstance(seed, int) and not isinstance(seed, bool) else None
    return exam_engine_v2.generate_dual_standard_exam(standard=standard, level=level, mode=mode, seed=parsed_seed)


@app.post("/api/v2/exam/submit")
async def v2_exam_submit(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    standard = str(body.get("standard") or "hsk30")
    mode = str(body.get("mode") or "sprint").strip().lower()
    try:
        level = int(body.get("level", 3))
    except (TypeError, ValueError) as exc:
        raise APIError(400, "level must be an integer 1..6", "VALIDATION_ERROR") from exc
    seed = body.get("seed")
    parsed_seed = int(seed) if isinstance(seed, int) and not isinstance(seed, bool) else None
    paper = exam_engine_v2.generate_dual_standard_exam(standard=standard, level=level, mode=mode, seed=parsed_seed)

    raw_obj = body.get("objective_answers") or {}
    raw_wrt = body.get("writing_responses") or {}
    if not isinstance(raw_obj, dict) or not isinstance(raw_wrt, dict):
        raise APIError(400, "objective_answers and writing_responses must be objects", "VALIDATION_ERROR")
    obj_answers = {str(k): v for k, v in raw_obj.items() if isinstance(v, int) and not isinstance(v, bool)}
    wrt_responses = {str(k): str(v) for k, v in raw_wrt.items()}

    report = exam_engine_v2.grade_dual_standard_exam(
        paper=paper,
        objective_answers=obj_answers,
        writing_responses=wrt_responses,
    )
    saved = db.record_exam_v2_session(user["id"], mode, report)
    return saved


@app.get("/api/v2/exam/history")
async def v2_exam_history(user: CurrentUserDep, limit: int = 15) -> dict[str, Any]:
    items = db.list_exam_v2_sessions(user["id"], limit=limit)
    return {"total": len(items), "items": items}


@app.post("/api/v2/writing/grade")
async def v2_writing_grade(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    standard = str(body.get("standard") or "hsk30")
    try:
        level = int(body.get("level", 4))
        min_chars = int(body.get("min_chars", 20))
    except (TypeError, ValueError) as exc:
        raise APIError(400, "level and min_chars must be integers", "VALIDATION_ERROR") from exc
    prompt_zh = sanitize_text(str(body.get("prompt_zh") or "HSK Writing Task"), max_len=500)
    candidate_text = strip_control_chars(str(body.get("candidate_text") or ""))
    task_id = sanitize_text(str(body.get("task_id") or "custom"), max_len=64)
    target_keywords = [str(k) for k in (body.get("target_keywords") or []) if str(k).strip()][:10]
    use_live_ai = bool(body.get("use_live_ai", True))

    result = ai_graders_v2.grade_writing_cti_rubric(
        level=level,
        standard=standard,
        prompt_zh=prompt_zh,
        candidate_text=candidate_text,
        target_keywords=target_keywords,
        min_chars=max(1, min(600, min_chars)),
        use_live_ai=use_live_ai,
    )
    saved = db.record_ai_evaluation_v2(
        user_id=user["id"],
        eval_kind="writing",
        standard=result["standard"],
        level=result["level"],
        task_id=task_id,
        mode=result["mode"],
        total_score_100=result["total_score_100"],
        pillars=result["pillars"],
        feedback_vi=result.get("han_viet_tip", ""),
    )
    return {**result, **saved}


@app.get("/api/v2/speaking/tasks")
async def v2_speaking_tasks(level: int = 3) -> dict[str, Any]:
    if not (3 <= level <= 6):
        raise APIError(400, "HSK Speaking level must be between 3 and 6", "VALIDATION_ERROR")
    return ai_graders_v2.get_speaking_tasks(level)


@app.post("/api/v2/speaking/evaluate")
async def v2_speaking_evaluate(request: Request, user: CurrentUserDep) -> dict[str, Any]:
    body = await _parse_json_object(request)
    try:
        level = int(body.get("level", 3))
    except (TypeError, ValueError) as exc:
        raise APIError(400, "level must be an integer 3..6", "VALIDATION_ERROR") from exc
    task_id = sanitize_text(str(body.get("task_id") or "SPK3-1"), max_len=64)
    part_type = sanitize_text(str(body.get("part_type") or "listen_repeat"), max_len=40)
    target_zh = strip_control_chars(str(body.get("target_zh") or ""))[:500]
    transcript_zh = strip_control_chars(str(body.get("transcript_zh") or ""))[:1200]
    consent_accepted = bool(body.get("consent_accepted", False))
    use_live_ai = bool(body.get("use_live_ai", True))

    try:
        result = ai_graders_v2.evaluate_speaking_attempt(
            level=level,
            task_id=task_id,
            part_type=part_type,
            target_zh=target_zh,
            transcript_zh=transcript_zh,
            consent_accepted=consent_accepted,
            use_live_ai=use_live_ai,
        )
    except ValueError as exc:
        raise APIError(400, str(exc), "ND13_CONSENT_REQUIRED") from exc

    saved = db.record_ai_evaluation_v2(
        user_id=user["id"],
        eval_kind="speaking",
        standard="hsk30",
        level=result["level"],
        task_id=task_id,
        mode=result["mode"],
        total_score_100=result["total_score_100"],
        pillars=result["pillars"],
        feedback_vi=result["feedback_vi"],
    )
    return {**result, **saved}


@app.get("/api/v2/evaluations/history")
async def v2_evaluations_history(user: CurrentUserDep, kind: str | None = None, limit: int = 20) -> dict[str, Any]:
    clean_kind = kind.strip().lower() if kind and kind.strip().lower() in ("writing", "speaking") else None
    items = db.list_ai_evaluations_v2(user["id"], eval_kind=clean_kind, limit=limit)
    return {"total": len(items), "items": items}


# ---------------------------------------------------------------------------
# Static Frontend Serving (graceful when src/web is empty or populated)
# ---------------------------------------------------------------------------


def _resolve_web_file(rel_path: str) -> Path | None:
    if not WEB_DIR.is_dir():
        return None
    try:
        base = WEB_DIR.resolve()
        candidate = (base / rel_path).resolve()
        if not candidate.is_relative_to(base):
            return None
        if candidate.is_file():
            return candidate
    except OSError:
        return None
    return None


@app.get("/", include_in_schema=False)
async def serve_index() -> Response:
    index_file = _resolve_web_file("index.html")
    if index_file is not None:
        return FileResponse(index_file, media_type="text/html; charset=utf-8")
    return JSONResponse(
        status_code=200,
        content={
            "service": SERVICE_NAME,
            "version": APP_VERSION,
            "message": "HSK Master API is running. Frontend index.html not yet deployed.",
        },
    )


@app.get("/static/{file_path:path}", include_in_schema=False)
async def serve_static_prefixed(file_path: str) -> Response:
    target = _resolve_web_file(file_path)
    if target is None:
        raise APIError(404, "Static asset not found", "NOT_FOUND")
    return FileResponse(target)


@app.get("/{asset_path:path}", include_in_schema=False)
async def serve_root_asset(asset_path: str) -> Response:
    if asset_path == "api" or asset_path.startswith("api/"):
        raise APIError(404, "API endpoint not found", "NOT_FOUND")
    target = _resolve_web_file(asset_path)
    if target is not None:
        return FileResponse(target)
    raise APIError(404, "Resource not found", "NOT_FOUND")
