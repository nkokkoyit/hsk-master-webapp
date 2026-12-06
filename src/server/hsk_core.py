"""Core HSK domain algorithms: Pinyin tone conversion and SM-2 spaced repetition.

Implements:
- GOTCHA-HSK-PINYIN:
  * Vowel priority: a > o > e
  * Special medial combinations: iu -> u, ui -> i
  * Normalize v / u: (and uppercase V / U:) to ü / Ü
  * Tone 5 (or 0 / absent) -> neutral tone (no diacritic, digit stripped)
  * Unicode NFC normalization on all outputs
- SM-2 spaced repetition algorithm matching docs/openapi_contract.md.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime, timedelta

_TONE_MARKS: dict[str, tuple[str, str, str, str, str]] = {
    "a": ("ā", "á", "ǎ", "à", "a"),
    "e": ("ē", "é", "ě", "è", "e"),
    "i": ("ī", "í", "ǐ", "ì", "i"),
    "o": ("ō", "ó", "ǒ", "ò", "o"),
    "u": ("ū", "ú", "ǔ", "ù", "u"),
    "ü": ("ǖ", "ǘ", "ǚ", "ǜ", "ü"),
    "A": ("Ā", "Á", "Ǎ", "À", "A"),
    "E": ("Ē", "É", "Ě", "È", "E"),
    "I": ("Ī", "Í", "Ǐ", "Ì", "I"),
    "O": ("Ō", "Ó", "Ǒ", "Ò", "O"),
    "U": ("Ū", "Ú", "Ǔ", "Ù", "U"),
    "Ü": ("Ǖ", "Ǘ", "Ǚ", "Ǜ", "Ü"),
}

_MARKED_CHAR_TO_TONE: dict[str, int] = {}
for _forms in _TONE_MARKS.values():
    for _idx in range(4):
        _MARKED_CHAR_TO_TONE[_forms[_idx]] = _idx + 1

_ALL_VOWELS = frozenset("aeiouüAEIOUÜ")
_SYLLABLE_TOKEN_RE = re.compile(r"([A-Za-züÜāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜĀÁǍÀĒÉĚÈĪÍǏÌŌÓǑÒŪÚǓÙǕǗǙǛ]+)([0-5])?")


def _normalize_umlaut(text: str) -> str:
    """Convert ASCII u:/U: and v/V representations into ü/Ü."""
    out = text.replace("u:", "ü").replace("U:", "Ü")
    out = out.replace("v", "ü").replace("V", "Ü")
    return out


def _select_tone_vowel_index(syllable: str) -> int | None:
    """Select vowel index per GOTCHA-HSK-PINYIN priority rules."""
    lower = syllable.lower()
    for priority_vowel in ("a", "o", "e"):
        idx = lower.find(priority_vowel)
        if idx != -1:
            return idx

    iu_idx = lower.find("iu")
    if iu_idx != -1:
        return iu_idx + 1

    ui_idx = lower.find("ui")
    if ui_idx != -1:
        return ui_idx + 1

    last_idx: int | None = None
    for i, ch in enumerate(lower):
        if ch in ("i", "u", "ü"):
            last_idx = i
    return last_idx


def _apply_tone_to_syllable(syllable: str, tone: int) -> str:
    """Apply tone mark (1..4) or neutral tone (0/5) to a normalized syllable."""
    if tone in (0, 5):
        return syllable
    target_idx = _select_tone_vowel_index(syllable)
    if target_idx is None:
        return syllable
    vowel = syllable[target_idx]
    forms = _TONE_MARKS.get(vowel)
    if forms is None:
        return syllable
    marked = forms[tone - 1]
    return syllable[:target_idx] + marked + syllable[target_idx + 1 :]


def to_tone_marks(text: str) -> str:
    """Convert numbered Pinyin text to Unicode NFC tone-marked Pinyin."""
    if not text:
        return ""
    prepared = _normalize_umlaut(unicodedata.normalize("NFC", text))

    def _replace(match: re.Match[str]) -> str:
        syllable = match.group(1)
        digit = match.group(2)
        if digit is None:
            return syllable
        tone = int(digit)
        return _apply_tone_to_syllable(syllable, tone)

    converted = _SYLLABLE_TOKEN_RE.sub(_replace, prepared)
    return unicodedata.normalize("NFC", converted)


def extract_tones(text: str) -> list[int]:
    """Extract tone numbers (1..5) for each Pinyin syllable in text."""
    if not text:
        return []
    prepared = _normalize_umlaut(unicodedata.normalize("NFC", text))
    tones: list[int] = []
    for match in _SYLLABLE_TOKEN_RE.finditer(prepared):
        syllable = match.group(1)
        digit = match.group(2)
        if digit is not None:
            tone_val = int(digit)
            tones.append(5 if tone_val == 0 else tone_val)
            continue

        detected: int | None = None
        for ch in syllable:
            if ch in _MARKED_CHAR_TO_TONE:
                detected = _MARKED_CHAR_TO_TONE[ch]
                break
        if detected is not None:
            tones.append(detected)
        elif any(ch in _ALL_VOWELS for ch in syllable):
            tones.append(5)
    return tones


def utc_now_iso(now: datetime | None = None) -> str:
    """Return UTC ISO-8601 timestamp with Z suffix."""
    dt = (now or datetime.now(UTC)).astimezone(UTC)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def sm2_next_review(
    interval_days: int,
    ease_factor: float,
    repetitions: int,
    quality: int,
    now: datetime | None = None,
) -> tuple[int, float, int, str]:
    """Compute next SM-2 scheduling state.

    Returns (new_interval_days, new_ease_factor, new_repetitions, next_due_iso).
    """
    if isinstance(quality, bool) or not isinstance(quality, int) or not (0 <= quality <= 5):
        raise ValueError("quality must be an integer between 0 and 5")

    if quality < 3:
        new_repetitions = 0
        new_interval = 1
    else:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = max(1, round(interval_days * ease_factor))
        new_repetitions = repetitions + 1

    ef = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    new_ease_factor = round(max(1.3, ef), 4)

    now_utc = (now or datetime.now(UTC)).astimezone(UTC)
    next_due = now_utc + timedelta(days=new_interval)
    next_due_iso = next_due.strftime("%Y-%m-%dT%H:%M:%SZ")
    return new_interval, new_ease_factor, new_repetitions, next_due_iso
