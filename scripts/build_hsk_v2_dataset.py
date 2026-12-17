"""Build compact, gzipped HSK 3.0 + 2.0 (Levels 1-6) catalog & Hanzi SVG stroke datasets.

Sources (cloned to /tmp/hsk_sources/):
  - complete-hsk-vocabulary (MIT): HSK 3.0 (L1-6) & HSK 2.0 (L1-6)
  - uniunihan-db (Apache-2.0): Han-Viet readings per CJK codepoint
  - makemeahanzi (Arphic Public License / LGPL-3.0): SVG stroke paths, medians & decomposition
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any

SRC_ROOT = Path("/tmp/hsk_sources")
OUT_DIR = Path(__file__).resolve().parents[1] / "src" / "server" / "data"


def load_han_viet_map() -> dict[str, str]:
    """Load primary Vietnamese Han-Viet reading per CJK character from uniunihan-db."""
    hv_map: dict[str, list[str]] = {}
    raw_files = [
        SRC_ROOT / "uniunihan-db/data/included/vi/raw/han-viet-thanh-son-le-3.04.txt",
        SRC_ROOT / "uniunihan-db/data/included/vi/raw/han-viet-hoc-d-ngo.txt",
        SRC_ROOT / "uniunihan-db/data/included/vi/raw/han-viet-trad-supplement-2.02.txt",
    ]
    for path in raw_files:
        if not path.exists():
            continue
        for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                parts = line.split()
            if len(parts) < 2:
                continue
            key, reading = parts[0].strip(), parts[1].strip().split("#")[0].strip()
            if not reading:
                continue
            if key.upper().startswith("U+"):
                hex_part = key.removeprefix("U+").removeprefix("u+")
                try:
                    ch = chr(int(hex_part, 16))
                except ValueError:
                    continue
            elif len(key) == 1:
                ch = key
            else:
                continue
            readings = hv_map.setdefault(ch, [])
            if reading not in readings:
                readings.append(reading)
    # Use the first (most canonical) reading per character
    return {ch: vals[0].upper() for ch, vals in hv_map.items() if vals}


def compute_han_viet(simplified: str, traditional: str, hv_map: dict[str, str]) -> str:
    """Compute syllable-by-syllable Han-Viet reading using simplified then traditional fallback."""
    out: list[str] = []
    trad_chars = list(traditional) if len(traditional) == len(simplified) else []
    for idx, ch in enumerate(simplified):
        if not ("\u4e00" <= ch <= "\u9fff"):
            continue
        hv = hv_map.get(ch)
        if not hv and idx < len(trad_chars):
            hv = hv_map.get(trad_chars[idx])
        if hv:
            out.append(hv)
    return " ".join(out)


def build_datasets() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    hv_map = load_han_viet_map()

    complete_path = SRC_ROOT / "complete-hsk-vocabulary/complete.json"
    raw_words: list[dict[str, Any]] = json.loads(complete_path.read_text(encoding="utf-8"))

    # Keep all words appearing in HSK 3.0 L1-6 OR HSK 2.0 L1-6
    catalog: list[dict[str, Any]] = []
    unique_chars: set[str] = set()
    seen_simplified: set[str] = set()

    for idx, item in enumerate(raw_words):
        levels = item.get("level") or []
        hsk30_levels = sorted(int(lv.split("-")[1]) for lv in levels if lv.startswith("new-") and lv.split("-")[1].isdigit() and 1 <= int(lv.split("-")[1]) <= 6)
        hsk20_levels = sorted(int(lv.split("-")[1]) for lv in levels if lv.startswith("old-") and lv.split("-")[1].isdigit() and 1 <= int(lv.split("-")[1]) <= 6)
        if not hsk30_levels and not hsk20_levels:
            continue

        simplified = str(item.get("simplified", "")).strip()
        if not simplified or simplified in seen_simplified:
            continue
        seen_simplified.add(simplified)

        forms = item.get("forms") or []
        primary = forms[0] if forms else {}
        traditional = str(primary.get("traditional") or simplified).strip()
        trans = primary.get("transcriptions") or {}
        pinyin = str(trans.get("pinyin") or "").strip()
        pinyin_num = str(trans.get("numeric") or "").strip()
        meanings_en = [str(m).strip() for m in (primary.get("meanings") or []) if str(m).strip()][:3]
        pos_list = [str(p).strip() for p in (item.get("pos") or []) if str(p).strip()][:3]

        han_viet = compute_han_viet(simplified, traditional, hv_map)
        for ch in simplified:
            if "\u4e00" <= ch <= "\u9fff":
                unique_chars.add(ch)

        catalog.append(
            {
                "id": f"W{idx + 1:05d}",
                "hanzi": simplified,
                "traditional": traditional,
                "pinyin": pinyin,
                "pinyin_numeric": pinyin_num,
                "han_viet": han_viet,
                "radical": str(item.get("radical") or ""),
                "pos": ",".join(pos_list),
                "hsk30_level": hsk30_levels[0] if hsk30_levels else None,
                "hsk20_level": hsk20_levels[0] if hsk20_levels else None,
                "frequency": int(item.get("frequency") or 99999),
                "meaning_en": "; ".join(meanings_en),
                "meaning_vi": "",  # Enriched separately via cached CLIProxy pipeline & curated core
                "example_zh": "",
                "example_vi": "",
            }
        )

    # Sort cleanly by HSK 3.0 level (1..6, None last), then HSK 2.0 level, then frequency
    catalog.sort(key=lambda r: (r["hsk30_level"] or 99, r["hsk20_level"] or 99, r["frequency"], r["hanzi"]))

    # Load MakeMeAHanzi dictionary + graphics ONLY for characters in our HSK 1-6 catalog
    dict_meta: dict[str, dict[str, Any]] = {}
    mmh_dict = SRC_ROOT / "makemeahanzi/dictionary.txt"
    for line in mmh_dict.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        ch = obj.get("character", "")
        if ch in unique_chars:
            etym = obj.get("etymology") or {}
            dict_meta[ch] = {
                "radical": obj.get("radical", ""),
                "decomposition": obj.get("decomposition", ""),
                "definition": obj.get("definition", ""),
                "pinyin": (obj.get("pinyin") or [""])[0],
                "etymology": etym.get("hint", "") if isinstance(etym, dict) else "",
                "han_viet": hv_map.get(ch, ""),
            }

    strokes_out: dict[str, dict[str, Any]] = {}
    mmh_gfx = SRC_ROOT / "makemeahanzi/graphics.txt"
    for line in mmh_gfx.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        ch = obj.get("character", "")
        if ch in unique_chars:
            meta = dict_meta.get(ch, {})
            strokes = obj.get("strokes") or []
            medians = obj.get("medians") or []
            strokes_out[ch] = {
                "char": ch,
                "stroke_count": len(strokes),
                "radical": meta.get("radical", ""),
                "decomposition": meta.get("decomposition", ""),
                "pinyin": meta.get("pinyin", ""),
                "han_viet": meta.get("han_viet", hv_map.get(ch, "")),
                "definition": meta.get("definition", ""),
                "etymology": meta.get("etymology", ""),
                "strokes": strokes,
                "medians": medians,
            }

    vocab_gz = OUT_DIR / "hsk_catalog_v2.json.gz"
    with gzip.open(vocab_gz, "wt", encoding="utf-8", compresslevel=9) as fh:
        json.dump(catalog, fh, ensure_ascii=False, separators=(",", ":"))

    strokes_gz = OUT_DIR / "hanzi_strokes_v2.json.gz"
    with gzip.open(strokes_gz, "wt", encoding="utf-8", compresslevel=9) as fh:
        json.dump(strokes_out, fh, ensure_ascii=False, separators=(",", ":"))

    hv_covered = sum(1 for r in catalog if r["han_viet"])
    print(f"Built {vocab_gz.name}: {len(catalog)} words ({vocab_gz.stat().st_size / 1024:.1f} KB)")
    print(f"Han-Viet coverage: {hv_covered}/{len(catalog)} ({hv_covered * 100 / max(1, len(catalog)):.1f}%)")
    print(f"Built {strokes_gz.name}: {len(strokes_out)}/{len(unique_chars)} unique Hanzi SVG ({strokes_gz.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_datasets()
