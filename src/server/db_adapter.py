"""Dual-Backend Database Adapter (SQLite WAL + PostgreSQL 16) for HSK Master Webapp.

Implemented under ADLC 2.2 Tier 3 HITL Move-37 Architecture:
- Zero-regression SQLite fallback via HSK_DB_PATH (default local & dev mode).
- Production PostgreSQL 16 backend via HSK_DATABASE_URL (postgresql:// or postgres://).
- Deterministic '?' -> '%s' placeholder translation outside SQL string literals.
- Pooled PostgreSQL connections via psycopg2.pool.ThreadedConnectionPool.
- Portable DBIntegrityError unifying sqlite3.IntegrityError and psycopg2.IntegrityError.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

try:
    import psycopg2
    import psycopg2.extras
    import psycopg2.pool
except ImportError:  # pragma: no cover - optional only when psycopg2 not installed
    psycopg2 = None  # type: ignore[assignment]

logger = logging.getLogger("hsk_master.db_adapter")

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "hsk_master.db"


class DBIntegrityError(Exception):
    """Backend-neutral integrity constraint violation (SQLite or PostgreSQL)."""


def get_db_path() -> Path:
    """Resolve current SQLite DB path from HSK_DB_PATH env var or default."""
    raw = os.environ.get("HSK_DB_PATH", "").strip()
    return Path(raw) if raw else DEFAULT_DB_PATH


def normalize_postgres_url(raw_url: str) -> str:
    """Normalize PostgreSQL connection string for psycopg2 (postgresql://...)."""
    url = raw_url.strip()
    if url.startswith("postgresql+psycopg2://"):
        return "postgresql://" + url[len("postgresql+psycopg2://") :]
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def to_sqlalchemy_url(raw_url: str | None = None) -> str:
    """Resolve SQLAlchemy / Alembic database URL from HSK_DATABASE_URL or HSK_DB_PATH."""
    candidate = (raw_url if raw_url is not None else os.environ.get("HSK_DATABASE_URL", "")).strip()
    if candidate:
        if candidate.startswith("postgres://"):
            return "postgresql+psycopg2://" + candidate[len("postgres://") :]
        if candidate.startswith("postgresql://"):
            return "postgresql+psycopg2://" + candidate[len("postgresql://") :]
        if candidate.startswith(("postgresql+psycopg2://", "sqlite:")):
            return candidate
        raise ValueError(f"Unsupported HSK_DATABASE_URL scheme: {candidate.split(':', 1)[0]!r}")

    db_path = get_db_path().resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_path}"


def get_database_url() -> str | None:
    """Return normalized PostgreSQL URL if HSK_DATABASE_URL targets PostgreSQL, else None."""
    raw = os.environ.get("HSK_DATABASE_URL", "").strip()
    if not raw:
        return None
    lower = raw.lower()
    if lower.startswith(("postgresql://", "postgres://", "postgresql+psycopg2://")):
        return normalize_postgres_url(raw)
    if lower.startswith("sqlite:///"):
        return None
    raise ValueError(f"Unsupported HSK_DATABASE_URL scheme: {raw.split(':', 1)[0]!r}")


def get_effective_sqlite_path() -> Path:
    """Resolve effective SQLite path (supporting sqlite:/// in HSK_DATABASE_URL or HSK_DB_PATH)."""
    raw = os.environ.get("HSK_DATABASE_URL", "").strip()
    if raw.lower().startswith("sqlite:///"):
        return Path(raw[len("sqlite:///") :])
    return get_db_path()


def get_db_backend_name() -> str:
    """Return active persistence backend name ('postgresql' or 'sqlite')."""
    return "postgresql" if get_database_url() is not None else "sqlite"


def is_auto_init_schema_enabled() -> bool:
    """Return False when HSK_AUTO_INIT_SCHEMA is explicitly set to 0/false/no."""
    raw = os.environ.get("HSK_AUTO_INIT_SCHEMA", "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


def translate_qmark_to_pyformat(sql: str) -> str:
    """Translate DB-API qmark ('?') placeholders to pyformat ('%s'), preserving string literals."""
    out: list[str] = []
    in_single = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_single and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_single = not in_single
        elif not in_single and ch == "?":
            out.append("%s")
        elif ch == "%":
            out.append("%%")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _split_sql_statements(script: str) -> list[str]:
    """Split a static DDL script into individual executable SQL statements."""
    statements: list[str] = []
    buf: list[str] = []
    in_single = False
    i = 0
    n = len(script)
    while i < n:
        ch = script[i]
        if ch == "'":
            buf.append(ch)
            if in_single and i + 1 < n and script[i + 1] == "'":
                buf.append("'")
                i += 2
                continue
            in_single = not in_single
        elif not in_single and ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


class DualCursor:
    """Lightweight cursor wrapper exposing fetchone/fetchall/rowcount uniformly."""

    def __init__(self, raw_cursor: Any, *, backend: str) -> None:
        self._cursor = raw_cursor
        self.backend = backend

    @property
    def rowcount(self) -> int:
        return int(self._cursor.rowcount) if self._cursor.rowcount is not None else 0

    def fetchone(self) -> Mapping[str, Any] | None:
        row = self._cursor.fetchone()
        if row is None:
            return None
        return dict(row) if self.backend == "postgresql" else row

    def fetchall(self) -> list[Mapping[str, Any]]:
        rows = self._cursor.fetchall()
        if self.backend == "postgresql":
            return [dict(r) for r in rows]
        return list(rows)


class DualConnection:
    """Unified connection facade over SQLite3 and PostgreSQL (psycopg2)."""

    def __init__(self, raw_conn: Any, *, backend: str) -> None:
        self._conn = raw_conn
        self.backend = backend

    def execute(self, sql: str, params: Sequence[Any] = ()) -> DualCursor:
        if self.backend == "sqlite":
            try:
                cur = self._conn.execute(sql, tuple(params))
                return DualCursor(cur, backend="sqlite")
            except sqlite3.IntegrityError as exc:
                raise DBIntegrityError(str(exc)) from exc

        pg_sql = translate_qmark_to_pyformat(sql)
        cur = self._conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        try:
            cur.execute(pg_sql, tuple(params))
        except psycopg2.IntegrityError as exc:
            raise DBIntegrityError(str(exc)) from exc
        return DualCursor(cur, backend="postgresql")

    def executescript(self, script: str) -> None:
        if self.backend == "sqlite":
            self._conn.executescript(script)
            return
        with self._conn.cursor() as cur:
            for stmt in _split_sql_statements(script):
                cur.execute(stmt)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()


_pool_lock = threading.Lock()
_pg_pools: dict[str, Any] = {}


def _get_pg_pool(dsn: str) -> Any:
    if psycopg2 is None:  # pragma: no cover
        raise RuntimeError("psycopg2-binary is required when HSK_DATABASE_URL targets PostgreSQL")
    with _pool_lock:
        pool = _pg_pools.get(dsn)
        if pool is None or getattr(pool, "closed", False):
            pool = psycopg2.pool.ThreadedConnectionPool(minconn=1, maxconn=10, dsn=dsn)
            _pg_pools[dsn] = pool
        return pool


def _pg_cleanup_errors() -> tuple[type[BaseException], ...]:
    if psycopg2 is not None:
        return (psycopg2.Error, psycopg2.pool.PoolError, OSError, RuntimeError)
    return (OSError, RuntimeError)


def close_pg_pools() -> None:
    """Close and discard all cached PostgreSQL connection pools (clean shutdown/test teardown)."""
    cleanup_errors = _pg_cleanup_errors()
    with _pool_lock:
        for pool in list(_pg_pools.values()):
            try:
                if not getattr(pool, "closed", False):
                    pool.closeall()
            except cleanup_errors as exc:
                logger.debug("Ignoring PostgreSQL pool close error during teardown: %s", exc)
        _pg_pools.clear()


def open_sqlite_connection(db_path: Path) -> sqlite3.Connection:
    """Open a WAL-mode SQLite connection with foreign keys and busy timeout enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def open_managed_connection(
    *,
    db_path: Path | None = None,
    database_url: str | None = None,
) -> Generator[DualConnection, None, None]:
    """Yield a transactional DualConnection for either PostgreSQL or SQLite."""
    pg_url = normalize_postgres_url(database_url) if database_url else None
    if pg_url is None and db_path is None:
        pg_url = get_database_url()

    if pg_url is not None:
        pool = _get_pg_pool(pg_url)
        raw_conn = pool.getconn()
        cleanup_errors = _pg_cleanup_errors()
        broken = False
        try:
            dual = DualConnection(raw_conn, backend="postgresql")
            yield dual
            dual.commit()
        except Exception:
            try:
                raw_conn.rollback()
            except cleanup_errors as rb_exc:
                logger.debug("PostgreSQL rollback failed; marking connection broken: %s", rb_exc)
                broken = True
            raise
        finally:
            try:
                pool.putconn(raw_conn, close=broken or bool(getattr(raw_conn, "closed", 0)))
            except cleanup_errors as put_exc:
                logger.debug("Ignoring PostgreSQL pool putconn error during teardown: %s", put_exc)
        return

    target = db_path or get_effective_sqlite_path()
    raw_sqlite = open_sqlite_connection(target)
    try:
        dual = DualConnection(raw_sqlite, backend="sqlite")
        yield dual
        dual.commit()
    except Exception:
        raw_sqlite.rollback()
        raise
    finally:
        raw_sqlite.close()
