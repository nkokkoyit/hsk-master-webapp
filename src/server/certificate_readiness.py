"""Official CTI certificate readiness evaluation + input sanitization.

* ``evaluate_certificate_readiness`` - Dual-Standard (HSK 2.0 / HSK 3.0)
  pass/fail and readiness banding using official CTI score scales.
* ``sanitize_candidate_note`` - XSS-safe, ND13 (Nghi dinh 13/2023) PII-redacted
  free-text sanitizer. Fails closed on invalid types.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

SPEAKING_PASS_MARK = 60.0
SAFE_MARGIN_POINTS = 15.0
SPEAKING_SAFE_MARK = 65.0
SPEAKING_NEAR_MISS = 10.0

_VALID_STANDARDS = (2.0, 3.0)

_SKILL_ORDER = ("listening", "reading", "writing", "speaking")

_DRILLS_VI: dict[str, list[str]] = {
    "listening": [
        "Luyện nghe mỗi ngày 20 phút với đề thi CTI chỉ được nghe một lần.",
        "Tập nghe chép chính tả (听写) các đoạn hội thoại ngắn.",
    ],
    "reading": [
        "Luyện đọc hiểu có bấm giờ theo đúng cấu trúc đề CTI.",
        "Ôn từ vựng và ngữ pháp trọng tâm theo cấp độ, bỏ pinyin khi đọc.",
    ],
    "writing": [
        "Luyện viết câu và đoạn văn ngắn theo rubric CTI: nhiệm vụ, ngữ pháp, từ vựng, mạch lạc.",
        "Luyện sắp xếp câu (完成句子) và viết lại bằng từ khóa cho trước.",
    ],
    "speaking": [
        "Luyện nghe-nhắc lại và trả lời câu hỏi nói HSKK, ghi âm thử để tự chấm.",
        "Luyện phát âm thanh điệu và nói trôi chảy; cần đạt tối thiểu 60 điểm kỹ năng Nói.",
    ],
}

_DRILL_CERTIFIED_VI = (
    "Duy trì nhịp ôn tập và làm thêm một đề thi thử đầy đủ trước ngày thi."
)
_DRILL_BORDERLINE_VI = (
    "Làm thêm đề thi thử có bấm giờ để nâng biên độ an toàn so với điểm đạt."
)


class InvalidInputError(ValueError, TypeError):
    """Raised for invalid input type or value (fail-closed)."""


def _validate_standard(standard: Any) -> float:
    if isinstance(standard, bool) or not isinstance(standard, (int, float)):
        raise InvalidInputError("standard must be 2.0 or 3.0")
    if isinstance(standard, float) and not math.isfinite(standard):
        raise InvalidInputError("standard must be 2.0 or 3.0")
    if standard not in _VALID_STANDARDS:
        raise InvalidInputError("standard must be 2.0 or 3.0")
    return float(standard)


def _validate_level(level: Any) -> int:
    if isinstance(level, bool) or not isinstance(level, int):
        raise InvalidInputError("level must be an int between 1 and 6")
    if not 1 <= level <= 6:
        raise InvalidInputError("level must be an int between 1 and 6")
    return level


def _validate_score(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidInputError(f"{name} score must be a number")
    score = float(value)
    if not math.isfinite(score):
        raise ValueError(f"{name} score must be finite")
    if score < 0.0 or score > 100.0:
        raise ValueError(f"{name} score must be within 0..100")
    return score


def _scale_for(standard: float, level: int) -> tuple[int, int]:
    """Return (max_score, pass_threshold) per official CTI scale."""
    if standard == 2.0:
        has_writing = level >= 3
    else:
        has_writing = level >= 2
    return (300, 180) if has_writing else (200, 120)


def evaluate_certificate_readiness(
    standard: Any,
    level: Any,
    listening: Any,
    reading: Any,
    writing: Any = None,
    speaking: Any = None,
) -> dict[str, Any]:
    """Evaluate readiness for an official CTI HSK certificate.

    Skill scores are each on a 0..100 scale. Writing is required (and only
    accepted) for exams whose scale is 300; speaking is separate from the
    total and mandatory (>= 60) for HSK 3.0 levels 3-6.
    """
    std = _validate_standard(standard)
    lvl = _validate_level(level)
    max_score, pass_threshold = _scale_for(std, lvl)

    skills: dict[str, float] = {
        "listening": _validate_score("listening", listening),
        "reading": _validate_score("reading", reading),
    }

    if max_score == 300:
        if writing is None:
            raise ValueError("writing score is required for this level")
        skills["writing"] = _validate_score("writing", writing)
    elif writing is not None:
        raise ValueError("writing is not part of this level's exam")

    speaking_required = std == 3.0 and lvl >= 3
    if speaking is not None:
        skills["speaking"] = _validate_score("speaking", speaking)
    elif speaking_required:
        raise ValueError("speaking score is required for HSK 3.0 levels 3-6")

    total = sum(
        skills[name] for name in ("listening", "reading", "writing") if name in skills
    )
    gap_to_pass = max(0.0, float(pass_threshold) - total)

    if speaking_required:
        speaking_score = skills["speaking"]
        speaking_passed = speaking_score >= SPEAKING_PASS_MARK
        speaking_gap = max(0.0, SPEAKING_PASS_MARK - speaking_score)
    else:
        speaking_passed = True
        speaking_gap = 0.0

    passed = total >= pass_threshold and speaking_passed

    if passed:
        safe_total = total - pass_threshold >= SAFE_MARGIN_POINTS
        safe_speaking = (
            not speaking_required or skills["speaking"] >= SPEAKING_SAFE_MARK
        )
        band = "CERTIFIED_READY" if safe_total and safe_speaking else "BORDERLINE_REVIEW"
    elif gap_to_pass <= SAFE_MARGIN_POINTS and speaking_gap <= SPEAKING_NEAR_MISS:
        band = "BORDERLINE_REVIEW"
    else:
        band = "NOT_READY"

    weakest_skill = min(
        (name for name in _SKILL_ORDER if name in skills),
        key=lambda name: skills[name],
    )

    drills: list[str] = []
    if band == "CERTIFIED_READY":
        drills.append(_DRILL_CERTIFIED_VI)
    else:
        drills.extend(_DRILLS_VI[weakest_skill])
        if speaking_required and not speaking_passed and weakest_skill != "speaking":
            drills.extend(_DRILLS_VI["speaking"])
        if band == "BORDERLINE_REVIEW":
            drills.append(_DRILL_BORDERLINE_VI)

    return {
        "standard": std,
        "level": lvl,
        "total_score": round(total, 2),
        "max_score": max_score,
        "pass_threshold": pass_threshold,
        "speaking_passed": speaking_passed,
        "passed": passed,
        "readiness_band": band,
        "weakest_skill": weakest_skill,
        "gap_to_pass": round(gap_to_pass, 2),
        "recommended_drills": drills,
    }


# --------------------------------------------------------------------------
# Sanitization
# --------------------------------------------------------------------------

_EMAIL_RE = re.compile(
    r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+"
)
_CCCD_RE = re.compile(
    r"(?<!\d)(?:\d{12}|\d{3}[\s.\-]\d{3}[\s.\-]\d{3}[\s.\-]\d{3})(?!\d)"
)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){9}(?!\d)")
_WS_RE = re.compile(r"\s+")


def sanitize_candidate_note(text: Any, max_len: int = 300) -> str:
    """Sanitize a free-text candidate note.

    Normalizes Unicode (NFKC, so full-width ``＜`` cannot bypass), strips
    control/format characters and HTML angle brackets, redacts emails,
    12-digit CCCD and Vietnam phone numbers (ND13), then truncates.
    Redaction happens before truncation so PII is never partially leaked.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    if isinstance(max_len, bool) or not isinstance(max_len, int) or max_len < 1:
        raise ValueError("max_len must be a positive int")

    cleaned = unicodedata.normalize("NFKC", text)
    chars = []
    for ch in cleaned:
        if ch in "\t\n\r\x0b\x0c\u2028\u2029":
            chars.append(" ")
        elif unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co", "Cn") or ch in "<>":
            continue
        else:
            chars.append(ch)
    cleaned = "".join(chars)

    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _CCCD_RE.sub("[REDACTED_CCCD]", cleaned)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    return cleaned[:max_len].strip()
