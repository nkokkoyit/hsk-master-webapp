"""Adversarial tests for certificate readiness + note sanitization."""

from __future__ import annotations

import pytest

from src.server.certificate_readiness import (
    evaluate_certificate_readiness,
    sanitize_candidate_note,
)

# ---------------------------------------------------------------- scales


@pytest.mark.parametrize(
    ("standard", "level", "max_score", "threshold"),
    [
        (2.0, 1, 200, 120),
        (2.0, 2, 200, 120),
        (2.0, 3, 300, 180),
        (2.0, 6, 300, 180),
        (3.0, 1, 200, 120),
        (3.0, 2, 300, 180),
        (3.0, 6, 300, 180),
    ],
)
def test_scales(standard: float, level: int, max_score: int, threshold: int) -> None:
    kwargs: dict = {}
    if max_score == 300:
        kwargs["writing"] = 60
    if standard == 3.0 and level >= 3:
        kwargs["speaking"] = 80
    res = evaluate_certificate_readiness(standard, level, 60, 60, **kwargs)
    assert res["max_score"] == max_score
    assert res["pass_threshold"] == threshold


def test_hsk20_l2_rejects_writing_and_l3_requires_it() -> None:
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(2.0, 2, 70, 70, writing=50)
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(2.0, 3, 70, 70)


def test_hsk20_l1_boundary_pass_and_fail() -> None:
    ok = evaluate_certificate_readiness(2.0, 1, 60, 60)
    assert ok["total_score"] == 120
    assert ok["passed"] is True
    assert ok["gap_to_pass"] == 0
    assert ok["speaking_passed"] is True
    bad = evaluate_certificate_readiness(2.0, 1, 60, 59)
    assert bad["passed"] is False
    assert bad["gap_to_pass"] == 1
    assert bad["readiness_band"] == "BORDERLINE_REVIEW"


def test_hsk20_l4_boundary_180() -> None:
    ok = evaluate_certificate_readiness(2.0, 4, 60, 60, writing=60)
    assert ok["passed"] is True
    assert ok["readiness_band"] == "BORDERLINE_REVIEW"
    bad = evaluate_certificate_readiness(2.0, 4, 60, 60, writing=59.5)
    assert bad["passed"] is False
    assert bad["gap_to_pass"] == 0.5


def test_hsk30_l2_has_writing_300() -> None:
    res = evaluate_certificate_readiness(3.0, 2, 90, 90, writing=90)
    assert res["max_score"] == 300
    assert res["total_score"] == 270
    assert res["passed"] is True
    assert res["readiness_band"] == "CERTIFIED_READY"
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(3.0, 2, 90, 90)


def test_hsk30_speaking_mandatory_gate() -> None:
    fail = evaluate_certificate_readiness(3.0, 4, 95, 95, writing=95, speaking=59)
    assert fail["total_score"] == 285
    assert fail["speaking_passed"] is False
    assert fail["passed"] is False
    assert fail["readiness_band"] != "CERTIFIED_READY"

    edge = evaluate_certificate_readiness(3.0, 4, 95, 95, writing=95, speaking=60)
    assert edge["speaking_passed"] is True
    assert edge["passed"] is True
    assert edge["readiness_band"] == "BORDERLINE_REVIEW"

    good = evaluate_certificate_readiness(3.0, 4, 95, 95, writing=95, speaking=90)
    assert good["readiness_band"] == "CERTIFIED_READY"


def test_hsk30_speaking_required_l3_to_l6_only() -> None:
    for lvl in (3, 4, 5, 6):
        with pytest.raises(ValueError):
            evaluate_certificate_readiness(3.0, lvl, 80, 80, writing=80)
    res = evaluate_certificate_readiness(3.0, 2, 80, 80, writing=80)
    assert res["speaking_passed"] is True


def test_hsk20_speaking_not_mandatory() -> None:
    res = evaluate_certificate_readiness(2.0, 5, 90, 90, writing=90)
    assert res["speaking_passed"] is True
    assert res["passed"] is True


def test_not_ready_band_weakest_and_vietnamese_drills() -> None:
    res = evaluate_certificate_readiness(3.0, 5, 40, 30, writing=20, speaking=70)
    assert res["readiness_band"] == "NOT_READY"
    assert res["passed"] is False
    assert res["weakest_skill"] == "writing"
    assert res["gap_to_pass"] == 90
    assert res["recommended_drills"]
    assert any("viết" in d.lower() for d in res["recommended_drills"])


def test_weakest_skill_speaking_and_drills() -> None:
    res = evaluate_certificate_readiness(3.0, 3, 80, 80, writing=80, speaking=30)
    assert res["weakest_skill"] == "speaking"
    assert res["passed"] is False
    assert any("Nói" in d or "nói" in d for d in res["recommended_drills"])


def test_certified_ready_has_drill_and_zero_gap() -> None:
    res = evaluate_certificate_readiness(2.0, 1, 100, 100)
    assert res["readiness_band"] == "CERTIFIED_READY"
    assert res["gap_to_pass"] == 0
    assert len(res["recommended_drills"]) == 1


def test_fail_with_large_gap_not_borderline() -> None:
    res = evaluate_certificate_readiness(2.0, 1, 50, 54)
    assert res["gap_to_pass"] == 16
    assert res["readiness_band"] == "NOT_READY"


# ------------------------------------------------------------ validation


@pytest.mark.parametrize("standard", [1.0, 4.0, "3.0", None, True, float("nan"), 3.5])
def test_invalid_standard(standard: object) -> None:
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(standard, 1, 50, 50)


@pytest.mark.parametrize("level", [0, 7, -1, True, False, 1.0, "1", None])
def test_invalid_level(level: object) -> None:
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(3.0, level, 50, 50)


@pytest.mark.parametrize(
    "bad",
    [-0.1, 100.1, float("nan"), float("inf"), float("-inf"), True, "50", None],
)
def test_invalid_scores(bad: object) -> None:
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(2.0, 1, bad, 50)
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(2.0, 1, 50, bad)
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(2.0, 3, 50, 50, writing=bad)
    with pytest.raises(ValueError):
        evaluate_certificate_readiness(3.0, 3, 50, 50, writing=50, speaking=bad)


def test_score_bounds_inclusive() -> None:
    res = evaluate_certificate_readiness(2.0, 1, 0, 100)
    assert res["total_score"] == 100
    assert res["weakest_skill"] == "listening"
    assert res["passed"] is False


# ----------------------------------------------------------- sanitization


def test_sanitize_strips_html_and_xss() -> None:
    out = sanitize_candidate_note("<script>alert(1)</script>Xin chào<img src=x onerror=a()>")
    assert "<" not in out
    assert ">" not in out
    assert out.startswith("scriptalert(1)/script")
    assert "Xin chào" in out


def test_sanitize_fullwidth_angle_brackets() -> None:
    out = sanitize_candidate_note("＜script＞x＜/script＞")
    assert "<" not in out and ">" not in out
    assert "＜" not in out and "＞" not in out


def test_sanitize_control_chars() -> None:
    out = sanitize_candidate_note("a\x00b\x07c\x1b[31md\u202ee\u200bf\ng\th")
    assert out == "abc[31mdef g h"


def test_sanitize_redacts_email() -> None:
    out = sanitize_candidate_note("liên hệ nguyen.van+a@example.com.vn nhé")
    assert "@" not in out
    assert "[REDACTED_EMAIL]" in out
    assert "liên hệ" in out and "nhé" in out


@pytest.mark.parametrize(
    "phone",
    ["0912345678", "+84912345678", "84912345678", "0912 345 678", "091-234-5678", "+84 91 234 56 78"],
)
def test_sanitize_redacts_phone(phone: str) -> None:
    out = sanitize_candidate_note(f"gọi {phone} ngay")
    assert "[REDACTED_PHONE]" in out
    assert "345" not in out
    assert "5678" not in out
    assert "ngay" in out


def test_sanitize_redacts_cccd_12_digits() -> None:
    out = sanitize_candidate_note("CCCD 001234567890 của tôi")
    assert "[REDACTED_CCCD]" in out
    assert "001234567890" not in out
    assert "PHONE" not in out


def test_sanitize_cccd_spaced_and_not_matching_other_lengths() -> None:
    assert "[REDACTED_CCCD]" in sanitize_candidate_note("001 234 567 890")
    keep = sanitize_candidate_note("mã 12345 và 2027")
    assert keep == "mã 12345 và 2027"


def test_sanitize_pii_split_by_angle_brackets_still_redacted() -> None:
    out = sanitize_candidate_note("09<>12345678 và a@<b>c.com")
    assert "12345678" not in out
    assert "@" not in out


def test_sanitize_truncates_after_redaction() -> None:
    text = "x" * 295 + " 0912345678"
    out = sanitize_candidate_note(text, max_len=300)
    assert len(out) <= 300
    assert "0912" not in out
    assert "91234" not in out


def test_sanitize_max_len_and_empty() -> None:
    assert sanitize_candidate_note("abcdef", max_len=3) == "abc"
    assert sanitize_candidate_note("") == ""
    assert len(sanitize_candidate_note("a" * 1000)) == 300


@pytest.mark.parametrize("bad", [None, 123, b"abc", ["a"]])
def test_sanitize_rejects_non_str(bad: object) -> None:
    with pytest.raises(TypeError):
        sanitize_candidate_note(bad)


@pytest.mark.parametrize("bad_len", [0, -1, True, 1.5, "3"])
def test_sanitize_rejects_bad_max_len(bad_len: object) -> None:
    with pytest.raises(ValueError):
        sanitize_candidate_note("abc", max_len=bad_len)
