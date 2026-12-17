"""ADLC 2.2 — 0-Token Contract-to-UI Parity, Zero-XSS & JS CSP/DOM Hygiene Gate.

Verifies at 0 LLM tokens:
  1. Every FastAPI /api/* route in src/server/main.py is documented in docs/openapi_contract.md.
  2. Every non-health /api/* route has a corresponding caller in src/web/app.js.
  3. Zero orphan /api/* URLs exist in src/web/app.js.
  4. Zero .innerHTML / .outerHTML / .insertAdjacentHTML XSS sinks exist in src/web/app.js.
  5. Zero CSP-violating inline event keys (e.g. onclick:, onerror:) in JS DOM builder props.
  6. Zero calls to undefined DOM clear helpers (e.g. clearEl() without function definition).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_FASTAPI_ROUTE_RE = re.compile(
    r"@\w+\.(get|post|put|patch|delete)\(\s*['\"](/api/[^'\"]+)['\"]",
    re.IGNORECASE,
)
_OPENAPI_ENDPOINT_RE = re.compile(
    r"\b(GET|POST|PUT|PATCH|DELETE)\s+`?(/api/[A-Za-z0-9_/{}\-]+)`?",
    re.IGNORECASE,
)
_JS_API_CALL_RE = re.compile(r"['\"`](/api/[^'\"`\s]+)")
_DOM_XSS_SINK_RE = re.compile(r"\.(?:innerHTML|outerHTML|insertAdjacentHTML)\b")
_INLINE_EVENT_PROP_RE = re.compile(
    r"\bon(?:click|change|input|submit|error|load|keydown|keyup|mouseover|focus|blur)\s*:",
    re.IGNORECASE,
)
_CLEAR_EL_CALL_RE = re.compile(r"\bclearEl\s*\(")
_CLEAR_EL_DEF_RE = re.compile(r"\bfunction\s+clearEl\b|\b(?:const|let|var)\s+clearEl\s*=")


def normalize_path(path: str) -> str:
    no_query = path.split("?", 1)[0]
    no_query = re.sub(r"(?<!/)\$\{.*$", "", no_query)
    norm = re.sub(r"/\$\{[^}]+\}", "/{}", no_query)
    norm = re.sub(r"\{[^}]+\}", "{}", norm)
    return norm.rstrip("/")


def run_parity_check(repo_root: Path | None = None) -> dict[str, object]:
    root = repo_root or Path(__file__).resolve().parent.parent
    backend_code = (root / "src/server/main.py").read_text(encoding="utf-8")
    openapi_md = (root / "docs/openapi_contract.md").read_text(encoding="utf-8")
    frontend_js = (root / "src/web/app.js").read_text(encoding="utf-8")

    optional = {"/api/health"}
    backend_routes: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for method, raw_path in _FASTAPI_ROUTE_RE.findall(backend_code):
        key = (method.upper(), normalize_path(raw_path))
        if key not in seen:
            seen.add(key)
            backend_routes.append(key)

    doc_routes = {(m.upper(), normalize_path(p)) for m, p in _OPENAPI_ENDPOINT_RE.findall(openapi_md)}
    js_paths = {normalize_path(p) for p in _JS_API_CALL_RE.findall(frontend_js)}

    missing_in_openapi = [f"{m} {p}" for m, p in backend_routes if (m, p) not in doc_routes]
    backend_paths = {p for _, p in backend_routes}
    missing_in_frontend = sorted(p for p in backend_paths if p not in optional and p not in js_paths)
    orphan_frontend_calls = sorted(
        p for p in js_paths if p not in backend_paths and not any(bp.startswith(p + "/") for bp in backend_paths)
    )
    xss_sinks = _DOM_XSS_SINK_RE.findall(frontend_js)
    inline_event_props = _INLINE_EVENT_PROP_RE.findall(frontend_js)
    undefined_clear_el = (
        _CLEAR_EL_CALL_RE.findall(frontend_js) if not _CLEAR_EL_DEF_RE.search(frontend_js) else []
    )

    defined_js_funcs = set(re.findall(r"\b(?:async\s+)?function\s+([A-Za-z0-9_]+)\s*\(", frontend_js)) | set(
        re.findall(r"\b(?:const|let|var)\s+([A-Za-z0-9_]+)\s*=", frontend_js)
    )
    wired_handlers = re.findall(r'addEventListener\(\s*["\'][a-z]+["\']\s*,\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)', frontend_js)
    undefined_event_handlers = sorted({h for h in wired_handlers if h not in defined_js_funcs})

    passed = (
        len(missing_in_openapi) == 0
        and len(missing_in_frontend) == 0
        and len(orphan_frontend_calls) == 0
        and len(xss_sinks) == 0
        and len(inline_event_props) == 0
        and len(undefined_clear_el) == 0
        and len(undefined_event_handlers) == 0
    )
    return {
        "passed": passed,
        "backend_routes_count": len(backend_routes),
        "documented_routes_count": len(doc_routes),
        "frontend_api_paths_count": len(js_paths),
        "missing_in_openapi": missing_in_openapi,
        "missing_in_frontend": missing_in_frontend,
        "orphan_frontend_calls": orphan_frontend_calls,
        "dom_xss_sinks_count": len(xss_sinks),
        "csp_inline_event_props_count": len(inline_event_props),
        "undefined_dom_helpers_count": len(undefined_clear_el),
        "undefined_event_handlers": undefined_event_handlers,
        "llm_tokens_used": 0,
    }


if __name__ == "__main__":
    result = run_parity_check()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result["passed"] else 1)
